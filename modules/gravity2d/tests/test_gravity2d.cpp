#include "ge/app/app.hpp"
#include "ge/mod/gravity2d/gravity2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>

namespace {

namespace gravity2d = ge::mod::gravity2d;
namespace transform2d = ge::mod::transform2d;

ge::app::App game() {
    ge::app::App app;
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

TEST_CASE("gravity2d: inside the body of a Well the pull and the turning lessen toward the middle") {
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
