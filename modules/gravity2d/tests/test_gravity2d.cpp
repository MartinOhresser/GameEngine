#include "ge/app/app.hpp"
#include "ge/mod/gravity2d/gravity2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>

namespace {

namespace gravity2d = ge::mod::gravity2d;
namespace transform2d = ge::mod::transform2d;
namespace tag = ge::mod::tag;

ge::app::App game() {
    ge::app::App app;
    tag::install(app);
    transform2d::install(app);
    gravity2d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    app.set_tick_rate(10); // a tick lasts 0.1 s
    return app;
}

ge::ecs::Entity spawn(ge::app::App& app, float vy, gravity2d::Gravity gravity) {
    const auto entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{}));
    CHECK(app.world().insert(entity, transform2d::Velocity{0.0F, vy}));
    CHECK(app.world().insert(entity, gravity));
    return entity;
}

float speed_y(ge::app::App& app, ge::ecs::Entity entity) {
    const auto* velocity = app.world().get<transform2d::Velocity>(entity);
    CHECK(velocity != nullptr);
    return velocity != nullptr ? velocity->y : 0.0F;
}

} // namespace

TEST_CASE("gravity2d: a body speeds up by gravity times the tick, and moves the same tick") {
    auto app = game();
    const auto ball = spawn(app, 0.0F, gravity2d::Gravity{0.0F, 100.0F, 0.0F});
    app.run_frames(1);
    CHECK(speed_y(app, ball) == 10.0F);
    CHECK(app.world().get<transform2d::Position>(ball)->y == 1.0F); // 10 * 0.1
    app.run_frames(1);
    CHECK(speed_y(app, ball) == 20.0F);
}

TEST_CASE("gravity2d: a jump slows down, stops at the top and comes back") {
    auto app = game();
    const auto jumper = spawn(app, -50.0F, gravity2d::Gravity{0.0F, 100.0F, 0.0F});
    app.run_frames(5);
    CHECK(speed_y(app, jumper) == 0.0F); // 5 ticks of 10: the top of the jump
    app.run_frames(2);
    CHECK(speed_y(app, jumper) == 20.0F);
}

TEST_CASE("gravity2d: the terminal speed limits the fall but not the way up") {
    auto app = game();
    const auto faller = spawn(app, 0.0F, gravity2d::Gravity{0.0F, 100.0F, 25.0F});
    app.run_frames(10);
    CHECK(speed_y(app, faller) == 25.0F);

    const auto rocket = spawn(app, -500.0F, gravity2d::Gravity{0.0F, 100.0F, 25.0F});
    app.run_frames(1);
    CHECK(speed_y(app, rocket) == -490.0F); // a fast jump is not cut short
}

TEST_CASE("gravity2d: the speed_scale of transform2d slows gravity down too") {
    auto app = game();
    app.world().resource<transform2d::Params>()->speed_scale = 0.5F;
    const auto ball = spawn(app, 0.0F, gravity2d::Gravity{0.0F, 100.0F, 0.0F});
    app.run_frames(1);
    CHECK(speed_y(app, ball) == 5.0F);
}

TEST_CASE("gravity2d: gravity may pull sideways") {
    auto app = game();
    const auto leaf = app.world().spawn();
    CHECK(app.world().insert(leaf, transform2d::Position{}));
    CHECK(app.world().insert(leaf, transform2d::Velocity{}));
    CHECK(app.world().insert(leaf, gravity2d::Gravity{-40.0F, 0.0F, 0.0F}));
    app.run_frames(2);
    CHECK(app.world().get<transform2d::Velocity>(leaf)->x == -8.0F);
    CHECK(app.world().get<transform2d::Velocity>(leaf)->y == 0.0F);
}

namespace {

/// A Well at (x, y).
ge::ecs::Entity well_at(ge::app::App& app, float x, float y, gravity2d::Well well) {
    const auto entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{x, y}));
    CHECK(app.world().insert(entity, well));
    return entity;
}

/// A body at (x, y), at rest, that falls toward Wells (and by gravity x and y when none reaches).
ge::ecs::Entity faller(ge::app::App& app, float x, float y, gravity2d::Gravity gravity = {}) {
    gravity.wells = true;
    const auto entity = spawn(app, 0.0F, gravity);
    app.world().get<transform2d::Position>(entity)->x = x;
    app.world().get<transform2d::Position>(entity)->y = y;
    return entity;
}

bool near(float a, float b) {
    return std::abs(a - b) < 0.01F;
}

} // namespace

TEST_CASE("gravity2d: a body falls toward the nearest Well that reaches it, else by x and y") {
    auto app = game();
    static_cast<void>(well_at(app, 0.0F, 0.0F, gravity2d::Well{100.0F, 0.0F}));
    static_cast<void>(well_at(app, 300.0F, 0.0F, gravity2d::Well{50.0F, 50.0F}));
    const auto first = faller(app, 100.0F, 0.0F);
    const auto second = faller(app, 260.0F, 0.0F);             // nearer the other, which reaches it
    const auto beyond = faller(app, 0.0F, 0.0F);               // on the Well itself: no direction
    const auto plain = spawn(app, 0.0F, gravity2d::Gravity{}); // without wells: down
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Velocity>(first)->x, -10.0F)); // 100 × 0.1 s
    CHECK(near(app.world().get<transform2d::Velocity>(second)->x, 5.0F));
    CHECK(near(speed_y(app, beyond), 90.0F)); // no Well to fall toward: gravity's y
    CHECK(near(speed_y(app, plain), 90.0F));
}

TEST_CASE("gravity2d: terminal_speed limits the fall toward a Well, not the speed across it") {
    auto app = game();
    static_cast<void>(well_at(app, 0.0F, 0.0F, gravity2d::Well{1000.0F, 0.0F}));
    gravity2d::Gravity limited;
    limited.terminal_speed = 50.0F;
    const auto body = faller(app, 0.0F, -500.0F, limited);
    app.world().get<transform2d::Velocity>(body)->x = 30.0F; // across the fall
    app.run_frames(1);
    CHECK(near(speed_y(app, body), 50.0F));
    CHECK(near(app.world().get<transform2d::Velocity>(body)->x, 30.0F));
}

TEST_CASE(
    "gravity2d: with orient, the body turns its down toward its Well, at most turn a second") {
    auto app = game();
    static_cast<void>(well_at(app, 0.0F, 0.0F, gravity2d::Well{100.0F, 0.0F}));
    gravity2d::Gravity turning;
    turning.orient = true;
    const auto at_once = faller(app, 100.0F, 0.0F, turning); // the Well on its left
    CHECK(app.world().insert(at_once, transform2d::Rotation{0.0F}));
    turning.turn = 30.0F;                                  // 3 degrees a tick
    const auto slow = faller(app, 0.0F, -100.0F, turning); // the Well under it: upright
    CHECK(app.world().insert(slow, transform2d::Rotation{20.0F}));
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Rotation>(at_once)->angle, 90.0F));
    CHECK(near(app.world().get<transform2d::Rotation>(slow)->angle, 17.0F));
}

TEST_CASE("gravity2d: a Topple held stands; let go, it falls over faster and faster, lies") {
    ge::app::App app = game();
    const auto stump = app.world().spawn();
    CHECK(app.world().insert(stump, transform2d::Position{}));
    const auto tree = app.world().spawn();
    CHECK(app.world().insert(tree, transform2d::Position{}));
    CHECK(app.world().insert(tree, transform2d::Rotation{}));
    CHECK(app.world().insert(tree, transform2d::Owner{stump.to_link()}));
    transform2d::Attach stays; // (it outlives what holds it up)
    stays.despawn_with_owner = false;
    CHECK(app.world().insert(tree, stays));
    gravity2d::Topple falls;
    falls.side = -1;
    CHECK(app.world().insert(tree, falls));
    app.run_frames(5);
    CHECK(app.world().get<transform2d::Rotation>(tree)->angle == 0.0F); // held up
    CHECK(app.world().despawn(stump));
    app.run_frames(2);
    const float early = app.world().get<transform2d::Rotation>(tree)->angle;
    app.run_frames(2);
    const float later = app.world().get<transform2d::Rotation>(tree)->angle;
    CHECK(early < 0.0F);          // to the left
    CHECK(later - early < early); // turning faster
    const auto* fell = app.world().get<gravity2d::Topple>(tree);
    CHECK(fell->falling);
    app.run_frames(60);
    CHECK(fell->lying);
    CHECK(std::abs(app.world().get<transform2d::Rotation>(tree)->angle + 85.0F) < 0.01F);
}

TEST_CASE("gravity2d: a Topple of either side picks one, and falls that way") {
    ge::app::App app = game();
    const auto thing = app.world().spawn();
    CHECK(app.world().insert(thing, transform2d::Rotation{}));
    CHECK(app.world().insert(thing, gravity2d::Topple{}));
    app.run_frames(1);
    const int side = app.world().get<gravity2d::Topple>(thing)->side;
    CHECK(std::abs(side) == 1);
    CHECK(app.world().get<transform2d::Rotation>(thing)->angle * static_cast<float>(side) > 0.0F);
}

TEST_CASE("gravity2d: a Disabled Well pulls nothing, and one out of reach neither") {
    auto app = game();
    const auto off = well_at(app, 0.0F, 0.0F, gravity2d::Well{100.0F, 0.0F});
    CHECK(app.world().insert(off, transform2d::Disabled{}));
    static_cast<void>(well_at(app, 1000.0F, 0.0F, gravity2d::Well{100.0F, 50.0F}));
    const auto body = faller(app, 100.0F, 0.0F, gravity2d::Gravity{0.0F, 0.0F, 0.0F});
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Velocity>(body)->x, 0.0F));
    CHECK(near(speed_y(app, body), 0.0F));
}

TEST_CASE("gravity2d: pulled tells a Well pulls; without one, an oriented body turns upright") {
    auto app = game();
    const auto well = well_at(app, 0.0F, 0.0F, gravity2d::Well{100.0F, 150.0F});
    gravity2d::Gravity turning{0.0F, 0.0F, 0.0F};
    turning.orient = true;
    turning.turn = 100.0F; // 10 degrees a tick
    const auto body = faller(app, 100.0F, 0.0F, turning);
    CHECK(app.world().insert(body, transform2d::Rotation{0.0F}));
    app.run_frames(1);
    CHECK(app.world().get<gravity2d::Gravity>(body)->pulled);
    CHECK(app.world().insert(well, transform2d::Disabled{}));
    app.world().get<transform2d::Rotation>(body)->angle = 25.0F;
    app.run_frames(1);
    CHECK(!app.world().get<gravity2d::Gravity>(body)->pulled);
    CHECK(near(app.world().get<transform2d::Rotation>(body)->angle, 15.0F));
}

TEST_CASE(
    "gravity2d: inside the body of a Well the pull and the turning lessen toward the middle") {
    auto app = game();
    gravity2d::Well world{100.0F, 0.0F};
    world.body = 200.0F;
    static_cast<void>(well_at(app, 0.0F, 0.0F, world));
    gravity2d::Gravity turning{0.0F, 0.0F, 0.0F};
    turning.orient = true;
    turning.turn = 100.0F; // 10 degrees a tick, at the edge of the body
    const auto inside = faller(app, 50.0F, 0.0F, turning); // a quarter of the way out
    CHECK(app.world().insert(inside, transform2d::Rotation{0.0F}));
    const auto outside = faller(app, 300.0F, 0.0F);
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Velocity>(inside)->x, -2.5F)); // 100 / 4 × 0.1 s
    CHECK(near(app.world().get<transform2d::Velocity>(outside)->x, -10.0F));
    CHECK(near(app.world().get<transform2d::Rotation>(inside)->angle, 2.5F)); // 10 / 4
}

TEST_CASE("gravity2d: a Topple falls away from the entity it names, wherever that one stands") {
    ge::app::App app = game();
    const auto cutter = app.world().spawn();
    CHECK(app.world().insert(cutter, transform2d::Position{50.0F, 0.0F}));
    CHECK(app.world().insert(cutter, tag::Tag{7U}));
    gravity2d::Topple away;
    away.away_from = 7U;
    const auto left = app.world().spawn(); // to the left of it: falls to the left
    CHECK(app.world().insert(left, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(left, transform2d::Rotation{}));
    CHECK(app.world().insert(left, away));
    const auto right = app.world().spawn();
    CHECK(app.world().insert(right, transform2d::Position{90.0F, 0.0F}));
    CHECK(app.world().insert(right, transform2d::Rotation{}));
    CHECK(app.world().insert(right, away));
    app.run_frames(1);
    CHECK(app.world().get<gravity2d::Topple>(left)->side == -1);
    CHECK(app.world().get<gravity2d::Topple>(right)->side == 1);
    CHECK(app.world().get<transform2d::Rotation>(right)->angle > 0.0F);
}

namespace {

ge::ecs::Entity well(ge::app::App& app, float x, float y, gravity2d::Well made) {
    const auto entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{x, y}));
    CHECK(app.world().insert(entity, made));
    return entity;
}

gravity2d::Gravity pulled_by_all() {
    gravity2d::Gravity gravity{0.0F, 0.0F};
    gravity.wells = true;
    gravity.all = true;
    return gravity;
}

bool close(float a, float b) {
    return std::abs(a - b) < 0.01F;
}

} // namespace

TEST_CASE("gravity2d: with all, every well that reaches pulls at once") {
    auto app = game();
    well(app, 100.0F, 0.0F, gravity2d::Well{100.0F, 0.0F, 0.0F});
    well(app, 0.0F, 200.0F, gravity2d::Well{50.0F, 0.0F, 0.0F});
    well(app, -300.0F, 0.0F, gravity2d::Well{900.0F, 250.0F, 0.0F}); // out of reach
    const auto ball = spawn(app, 0.0F, pulled_by_all());
    app.run_frames(1);
    CHECK(close(app.world().get<transform2d::Velocity>(ball)->x, 10.0F));
    CHECK(close(app.world().get<transform2d::Velocity>(ball)->y, 5.0F));
    CHECK(app.world().get<gravity2d::Gravity>(ball)->pulled);
}

TEST_CASE("gravity2d: between two equal wells, with all, nothing moves") {
    auto app = game();
    well(app, 100.0F, 0.0F, gravity2d::Well{100.0F, 0.0F, 0.0F});
    well(app, -100.0F, 0.0F, gravity2d::Well{100.0F, 0.0F, 0.0F});
    const auto ball = spawn(app, 0.0F, pulled_by_all());
    app.run_frames(3);
    CHECK(app.world().get<transform2d::Velocity>(ball)->x == 0.0F);
    CHECK(app.world().get<gravity2d::Gravity>(ball)->pulled);
}

TEST_CASE("gravity2d: a well with fade pulls less from further away") {
    auto app = game();
    well(app, 200.0F, 0.0F, gravity2d::Well{100.0F, 0.0F, 50.0F, 2.0F});
    const auto ball = spawn(app, 0.0F, pulled_by_all());
    app.run_frames(1);
    // (50 / 200) squared of 100, for a tenth of a second.
    CHECK(close(app.world().get<transform2d::Velocity>(ball)->x, 0.625F));
}

TEST_CASE("gravity2d: an orbit goes round its center, once every period") {
    auto app = game();
    gravity2d::Orbit round;
    round.center_x = 100.0F;
    round.radius = 50.0F;
    round.period = 4.0F;
    const auto moon = app.world().spawn();
    CHECK(app.world().insert(moon, transform2d::Position{}));
    CHECK(app.world().insert(moon, round));
    app.run_frames(10); // a quarter: below, as it goes clockwise
    CHECK(close(app.world().get<transform2d::Position>(moon)->x, 100.0F));
    CHECK(close(app.world().get<transform2d::Position>(moon)->y, 50.0F));
    app.run_frames(10);
    CHECK(close(app.world().get<transform2d::Position>(moon)->x, 50.0F));
    CHECK(app.world().insert(moon, transform2d::Disabled{}));
    app.run_frames(5);
    CHECK(close(app.world().get<transform2d::Position>(moon)->x, 50.0F));
}

TEST_CASE("gravity2d: an orbit follows what it goes round, which may orbit too") {
    auto app = game();
    const auto planet = app.world().spawn();
    CHECK(app.world().insert(planet, tag::Tag{7U}));
    CHECK(app.world().insert(planet, transform2d::Position{}));
    gravity2d::Orbit still;
    still.radius = 100.0F;
    still.period = 0.0F; // stays at its angle
    still.angle = 90.0F;
    CHECK(app.world().insert(planet, still));
    gravity2d::Orbit around;
    around.around = 7U;
    around.radius = 10.0F;
    around.period = 0.0F;
    const auto moon = app.world().spawn();
    CHECK(app.world().insert(moon, transform2d::Position{}));
    CHECK(app.world().insert(moon, around));
    app.run_frames(1);
    CHECK(close(app.world().get<transform2d::Position>(moon)->x, 10.0F));
    CHECK(close(app.world().get<transform2d::Position>(moon)->y, 100.0F));
}

TEST_CASE("gravity2d: a flat orbit goes back and forth along its tilt") {
    auto app = game();
    gravity2d::Orbit line;
    line.radius = 100.0F;
    line.period = 4.0F;
    line.flat = 0.0F;
    line.tilt = 90.0F;
    const auto rock = app.world().spawn();
    CHECK(app.world().insert(rock, transform2d::Position{}));
    CHECK(app.world().insert(rock, line));
    app.run_frames(5);
    CHECK(close(app.world().get<transform2d::Position>(rock)->x, 0.0F));
    CHECK(close(app.world().get<transform2d::Position>(rock)->y, 70.711F));
    app.run_frames(15);
    CHECK(close(app.world().get<transform2d::Position>(rock)->y, -100.0F));
}
