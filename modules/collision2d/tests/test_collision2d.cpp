#include "ge/app/app.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/gravity2d/gravity2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>

namespace {

namespace collision2d = ge::mod::collision2d;
namespace transform2d = ge::mod::transform2d;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    collision2d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    return app;
}

ge::ecs::Entity box(ge::app::App& app, float x, float y, float width, float height) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{x, y}));
    CHECK(app.world().insert(entity, collision2d::Collider{width, height, 1U, 0xFFFFFFFFU, false}));
    return entity;
}

ge::ecs::Entity wall(ge::app::App& app, float x, float y, float width, float height) {
    const ge::ecs::Entity entity = box(app, x, y, width, height);
    app.world().get<collision2d::Collider>(entity)->solid = true;
    return entity;
}

ge::ecs::Entity mover(ge::app::App& app, float x, float y, float vx, float vy) {
    const ge::ecs::Entity entity = box(app, x, y, 10.0F, 10.0F);
    CHECK(app.world().insert(entity, collision2d::Body{}));
    CHECK(app.world().insert(entity, transform2d::Velocity{vx, vy}));
    return entity;
}

transform2d::Position position_of(ge::app::App& app, ge::ecs::Entity entity) {
    const auto* position = app.world().get<transform2d::Position>(entity);
    CHECK(position != nullptr);
    return position != nullptr ? *position : transform2d::Position{};
}

std::uint32_t count_of(ge::app::App& app, ge::ecs::Entity entity) {
    const auto* contacts = app.world().get<collision2d::Contacts>(entity);
    CHECK(contacts != nullptr);
    return contacts != nullptr ? contacts->count : 0xFFFFFFFFU;
}

} // namespace

TEST_CASE("collision2d: a body stops against a wall and loses the speed that went into it") {
    ge::app::App app = game();
    app.set_tick_rate(1);                   // one tick is one second: velocity is the step
    wall(app, 100.0F, 0.0F, 20.0F, 100.0F); // spans x 90..110
    const ge::ecs::Entity body = mover(app, 70.0F, 0.0F, 20.0F, 3.0F);
    app.run_frames(1); // moves to x 90, its right edge at 95: inside the wall
    const transform2d::Position position = position_of(app, body);
    CHECK(position.x == 85.0F); // its right edge rests on the wall's left edge
    CHECK(position.y == 3.0F);  // sliding along the wall is free
    const auto* velocity = app.world().get<transform2d::Velocity>(body);
    REQUIRE(velocity != nullptr);
    CHECK(velocity->x == 0.0F);
    CHECK(velocity->y == 3.0F);
}

TEST_CASE("collision2d: a bouncing body is thrown back, until its bounce is too slow") {
    ge::app::App app = game();
    app.set_tick_rate(10); // a tick lasts 0.1 s
    wall(app, 100.0F, 0.0F, 20.0F, 100.0F);
    const ge::ecs::Entity ball = mover(app, 70.0F, 0.0F, 200.0F, 0.0F); // to x 90: in the wall
    app.world().get<collision2d::Body>(ball)->bounce = 0.5F;
    app.run_frames(1);
    CHECK(app.world().get<transform2d::Velocity>(ball)->x == -100.0F); // half of it, back
    const ge::ecs::Entity slow = mover(app, 80.0F, 30.0F, 60.0F, 0.0F);
    app.world().get<collision2d::Body>(slow)->bounce = 0.5F;
    app.run_frames(1);
    CHECK(app.world().get<transform2d::Velocity>(slow)->x == 0.0F); // 30 back: it rests
}

TEST_CASE("collision2d: bodies are pushed out of floors, ceilings and right-hand walls too") {
    ge::app::App app = game();
    app.set_tick_rate(1);
    wall(app, 0.0F, 100.0F, 200.0F, 20.0F); // a floor: y 90..110
    const ge::ecs::Entity falling = mover(app, 0.0F, 80.0F, 0.0F, 8.0F);
    app.run_frames(1); // y 88, bottom edge 93: 3 into the floor
    CHECK(position_of(app, falling).y == 85.0F);
    CHECK(app.world().get<transform2d::Velocity>(falling)->y == 0.0F);

    ge::app::App other = game();
    other.set_tick_rate(1);
    wall(other, 100.0F, 0.0F, 20.0F, 100.0F);
    const ge::ecs::Entity from_right = mover(other, 130.0F, 0.0F, -25.0F, 0.0F);
    other.run_frames(1); // x 105, left edge 100: 10 into the wall (right face 110)
    CHECK(position_of(other, from_right).x == 115.0F);
}

TEST_CASE("collision2d: blocked tells on which sides walls stopped a body this tick") {
    ge::app::App app = game();
    app.set_tick_rate(1);
    wall(app, 0.0F, 100.0F, 200.0F, 20.0F);  // a floor: y 90..110
    wall(app, 100.0F, 50.0F, 20.0F, 100.0F); // a wall on the right: x 90..110
    const ge::ecs::Entity body = mover(app, 70.0F, 80.0F, 20.0F, 8.0F);
    CHECK(app.world().insert(body, collision2d::Blocked{}));
    app.run_frames(1); // into the floor and into the wall
    const auto* blocked = app.world().get<collision2d::Blocked>(body);
    REQUIRE(blocked != nullptr);
    CHECK(blocked->below);
    CHECK(blocked->right);
    CHECK(!blocked->above);
    CHECK(!blocked->left);

    // Thrown up and to the left, away from everything: nothing stops it any more.
    app.world().get<transform2d::Velocity>(body)->x = -20.0F;
    app.world().get<transform2d::Velocity>(body)->y = -30.0F;
    app.run_frames(1);
    CHECK(!blocked->below);
    CHECK(!blocked->right);
}

TEST_CASE("collision2d: blocked above tells a body hit a ceiling") {
    ge::app::App app = game();
    app.set_tick_rate(1);
    wall(app, 0.0F, 0.0F, 200.0F, 20.0F); // a ceiling: y -10..10
    const ge::ecs::Entity rising = mover(app, 0.0F, 20.0F, 0.0F, -8.0F);
    CHECK(app.world().insert(rising, collision2d::Blocked{}));
    app.run_frames(1); // y 12, top edge 7: 3 into the ceiling
    CHECK(app.world().get<collision2d::Blocked>(rising)->above);
    CHECK(!app.world().get<collision2d::Blocked>(rising)->below);
}

TEST_CASE("collision2d: only bodies are stopped, and only by layers in their mask") {
    ge::app::App app = game();
    app.set_tick_rate(1);
    wall(app, 100.0F, 0.0F, 20.0F, 100.0F);
    const ge::ecs::Entity ghost = box(app, 95.0F, 0.0F, 10.0F, 10.0F); // no Body
    CHECK(app.world().insert(ghost, transform2d::Velocity{0.0F, 0.0F}));
    const ge::ecs::Entity ignoring = mover(app, 95.0F, 50.0F, 0.0F, 0.0F);
    app.world().get<collision2d::Collider>(ignoring)->mask = 2U; // wall is layer 1
    app.run_frames(1);
    CHECK(position_of(app, ghost).x == 95.0F);
    CHECK(position_of(app, ignoring).x == 95.0F);
}

TEST_CASE("collision2d: a body between two walls ends up in a valid place, every run") {
    const auto run = [] {
        ge::app::App app = game();
        app.set_tick_rate(1);
        wall(app, 100.0F, 0.0F, 20.0F, 100.0F);
        wall(app, 100.0F, 20.0F, 20.0F, 100.0F); // overlapping walls
        const ge::ecs::Entity body = mover(app, 70.0F, 10.0F, 20.0F, 0.0F);
        app.run_frames(5);
        CHECK(position_of(app, body).x <= 85.0F);
        return app.world().fingerprint();
    };
    CHECK(run() == run());
}

TEST_CASE("collision2d: contacts count the overlapping colliders and their layers") {
    ge::app::App app = game();
    const ge::ecs::Entity player = box(app, 0.0F, 0.0F, 10.0F, 10.0F);
    CHECK(app.world().insert(player, collision2d::Contacts{}));
    const ge::ecs::Entity coin = box(app, 8.0F, 0.0F, 10.0F, 10.0F); // overlaps by 2
    app.world().get<collision2d::Collider>(coin)->layer = 2U;
    const ge::ecs::Entity spikes = box(app, 0.0F, 9.0F, 10.0F, 10.0F); // overlaps by 1
    app.world().get<collision2d::Collider>(spikes)->layer = 4U;
    box(app, 100.0F, 100.0F, 10.0F, 10.0F); // far away
    app.run_frames(1);
    CHECK(count_of(app, player) == 2U); // the coin and the spikes, not the far box
    const auto* contacts = app.world().get<collision2d::Contacts>(player);
    CHECK(contacts->layers == 6U);
}

TEST_CASE("collision2d: boxes that only share an edge do not touch") {
    ge::app::App app = game();
    const ge::ecs::Entity left = box(app, 0.0F, 0.0F, 10.0F, 10.0F);
    CHECK(app.world().insert(left, collision2d::Contacts{}));
    box(app, 10.0F, 0.0F, 10.0F, 10.0F); // x 5..15 against 5..-5: the edges meet at 5
    app.run_frames(1);
    CHECK(count_of(app, left) == 0U);
}

TEST_CASE("collision2d: the mask picks what an entity notices, one side at a time") {
    ge::app::App app = game();
    const ge::ecs::Entity picky = box(app, 0.0F, 0.0F, 10.0F, 10.0F);
    CHECK(app.world().insert(picky, collision2d::Contacts{}));
    app.world().get<collision2d::Collider>(picky)->mask = 2U;
    const ge::ecs::Entity other = box(app, 3.0F, 0.0F, 10.0F, 10.0F); // layer 1
    CHECK(app.world().insert(other, collision2d::Contacts{}));
    app.run_frames(1);
    CHECK(count_of(app, picky) == 0U); // it only reacts to layer 2
    CHECK(count_of(app, other) == 1U); // the other one reacts to everything
}

TEST_CASE("collision2d: contacts drop back to zero when the boxes separate") {
    ge::app::App app = game();
    app.set_tick_rate(1);
    const ge::ecs::Entity a = box(app, 0.0F, 0.0F, 10.0F, 10.0F);
    CHECK(app.world().insert(a, collision2d::Contacts{}));
    const ge::ecs::Entity b = box(app, 5.0F, 0.0F, 10.0F, 10.0F);
    CHECK(app.world().insert(b, transform2d::Velocity{20.0F, 0.0F}));
    app.run_frames(1);
    CHECK(count_of(app, a) == 0U); // b moved to x 25 before detection
    app.world().get<transform2d::Position>(b)->x = 0.0F;
    app.world().get<transform2d::Velocity>(b)->x = 0.0F;
    app.run_frames(1);
    CHECK(count_of(app, a) == 1U);
}

namespace {

/// A 20 by 20 crate centred on (x, 0).
ge::ecs::Entity crate(ge::app::App& app, float x, float speed) {
    const ge::ecs::Entity entity = wall(app, x, 0.0F, 20.0F, 20.0F);
    CHECK(app.world().insert(entity, collision2d::Pushable{speed}));
    return entity;
}

float speed_of(ge::app::App& app, ge::ecs::Entity entity) {
    return app.world().get<transform2d::Velocity>(entity)->x;
}

} // namespace

TEST_CASE("collision2d: a body that walks into a pushable moves it along") {
    ge::app::App app = game();
    app.set_tick_rate(1);
    const ge::ecs::Entity pushed = crate(app, 50.0F, 0.0F); // x 40..60
    const ge::ecs::Entity body = mover(app, 25.0F, 0.0F, 20.0F, 0.0F);
    app.run_frames(1); // the body comes 10 into the crate: the crate goes 10 further
    CHECK(position_of(app, pushed).x == 60.0F);
    CHECK(position_of(app, body).x == 45.0F);
    CHECK(speed_of(app, body) == 20.0F);
    app.world().get<transform2d::Velocity>(body)->x = -20.0F; // walking away leaves it
    app.run_frames(1);
    CHECK(position_of(app, pushed).x == 60.0F);
}

TEST_CASE("collision2d: a pushable stops at a wall, and the body that pushes it with it") {
    ge::app::App app = game();
    app.set_tick_rate(1);
    const ge::ecs::Entity pushed = crate(app, 50.0F, 0.0F); // x 40..60
    wall(app, 66.0F, 0.0F, 10.0F, 40.0F);                   // x 61..71: room for 1
    const ge::ecs::Entity body = mover(app, 25.0F, 0.0F, 15.0F, 0.0F);
    CHECK(app.world().insert(body, collision2d::Blocked{}));
    app.run_frames(1);
    CHECK(position_of(app, pushed).x == 51.0F);
    CHECK(position_of(app, body).x == 36.0F);
    CHECK(speed_of(app, body) == 1.0F); // it went along at the crate's pace
    app.run_frames(1);
    CHECK(position_of(app, pushed).x == 51.0F);
    CHECK(position_of(app, body).x == 36.0F);
    CHECK(speed_of(app, body) == 0.0F);
    CHECK(app.world().get<collision2d::Blocked>(body)->right);
}

TEST_CASE("collision2d: a heavy pushable is pushed at its own speed, and stood on from above") {
    ge::app::App app = game();
    app.set_tick_rate(1);
    const ge::ecs::Entity pushed = crate(app, 50.0F, 5.0F);
    const ge::ecs::Entity body = mover(app, 25.0F, 0.0F, 20.0F, 0.0F);
    app.run_frames(1);
    CHECK(position_of(app, pushed).x == 55.0F);
    CHECK(position_of(app, body).x == 40.0F);
    CHECK(speed_of(app, body) == 5.0F);
    app.world().get<transform2d::Velocity>(body)->x = 0.0F;
    const ge::ecs::Entity rider = mover(app, 55.0F, -16.0F, 0.0F, 4.0F); // lands on its top
    app.run_frames(1);
    CHECK(position_of(app, rider).y == -15.0F);
    CHECK(position_of(app, pushed).x == 55.0F);
}

namespace {

ge::app::App with_gravity() {
    ge::app::App app;
    ge::mod::tag::install(app);
    transform2d::install(app);
    collision2d::install(app);
    ge::mod::gravity2d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    return app;
}

ge::ecs::Entity falling_body(ge::app::App& app, float x, float y) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{x, y}));
    CHECK(app.world().insert(entity, transform2d::Velocity{}));
    CHECK(app.world().insert(entity, collision2d::Collider{10.0F, 10.0F}));
    CHECK(app.world().insert(entity, collision2d::Body{}));
    CHECK(app.world().insert(entity, collision2d::Blocked{}));
    CHECK(app.world().insert(entity, ge::mod::gravity2d::Gravity{0.0F, 600.0F}));
    return entity;
}

ge::ecs::Entity shape_at(ge::app::App& app, float x, float y, const collision2d::Shape& shape) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{x, y}));
    CHECK(app.world().insert(entity, shape));
    return entity;
}

collision2d::Shape segment(float end_x, float end_y, float thickness) {
    collision2d::Shape made;
    made.on = true;
    made.round = false;
    made.end_x = end_x;
    made.end_y = end_y;
    made.thickness = thickness;
    return made;
}

} // namespace

TEST_CASE("collision2d: bodies stand on a segment and on a disc; one inside a disc stays") {
    ge::app::App app = with_gravity();
    shape_at(app, -100.0F, 100.0F, segment(100.0F, 100.0F, 12.0F));
    const ge::ecs::Entity falling = falling_body(app, 0.0F, 0.0F);
    app.run_frames(90);
    // On the segment: its top is 6 above its line (12 thick), the body is 10 high.
    CHECK(std::abs(app.world().get<transform2d::Position>(falling)->y - 89.0F) < 0.5F);
    CHECK(app.world().get<collision2d::Blocked>(falling)->below);

    ge::app::App bubble = with_gravity();
    collision2d::Shape disc;
    disc.on = true;
    disc.radius = 20.0F;
    const ge::ecs::Entity round = shape_at(bubble, 0.0F, 100.0F, disc);
    const ge::ecs::Entity above = falling_body(bubble, 0.0F, 0.0F);
    const ge::ecs::Entity inside = falling_body(bubble, 0.0F, 95.0F);
    bubble.run_frames(90);
    // On top of the disc: 20 above its middle, and half the body (5).
    CHECK(std::abs(bubble.world().get<transform2d::Position>(above)->y - 75.0F) < 0.5F);
    CHECK(bubble.world().get<collision2d::Blocked>(above)->below);
    // Inside it from the start: not pushed out, it falls through.
    CHECK(bubble.world().get<transform2d::Position>(inside)->y > 120.0F);
    // A shape that is off stops nothing.
    bubble.world().get<collision2d::Shape>(round)->on = false;
    bubble.run_frames(60);
    CHECK(bubble.world().get<transform2d::Position>(above)->y > 100.0F);
}

namespace {

/// Where a body that walks right for two seconds ends, with climb, against a low wall.
transform2d::Position walk_against_low_wall(float climb) {
    ge::app::App app = with_gravity();
    app.world().resource<collision2d::Params>()->climb = climb;
    shape_at(app, -500.0F, 110.0F, segment(500.0F, 110.0F, 20.0F)); // a floor, its top at 100
    shape_at(app, 60.0F, 96.0F, segment(300.0F, 96.0F, 12.0F));     // a low wall, top at 90
    const ge::ecs::Entity walker = falling_body(app, 0.0F, 95.0F);
    app.run_frames(10);
    for (int tick = 0; tick < 120; tick += 1) {
        app.world().get<transform2d::Velocity>(walker)->x = 60.0F;
        app.run_frames(1);
    }
    return *app.world().get<transform2d::Position>(walker);
}

} // namespace

TEST_CASE("collision2d: with climb, a body steps up onto a low shape instead of being stopped") {
    const transform2d::Position climbed = walk_against_low_wall(12.0F);
    CHECK(climbed.x > 90.0F); // up on it, and on along it
    CHECK(climbed.y < 86.0F);
    CHECK(walk_against_low_wall(0.0F).x < 60.0F); // without climb: stopped against its end
}

TEST_CASE("collision2d: a local body names the sides of its own frame, on a Shape too") {
    ge::app::App app = with_gravity();
    collision2d::Shape disc;
    disc.on = true;
    disc.radius = 50.0F;
    shape_at(app, 0.0F, 0.0F, disc);
    // On the right of the disc, pulled toward it, turned so that its down points left.
    const ge::ecs::Entity side = falling_body(app, 56.0F, 0.0F);
    *app.world().get<ge::mod::gravity2d::Gravity>(side) =
        ge::mod::gravity2d::Gravity{-600.0F, 0.0F};
    CHECK(app.world().insert(side, transform2d::Rotation{90.0F}));
    app.world().get<collision2d::Body>(side)->local = true;
    app.run_frames(10);
    const collision2d::Blocked& sides = *app.world().get<collision2d::Blocked>(side);
    CHECK(sides.below);
    CHECK(!sides.left);
    CHECK(!sides.right);
}

TEST_CASE("collision2d: a local segment goes and turns with its entity") {
    ge::app::App app = with_gravity();
    collision2d::Shape bar = segment(40.0F, 0.0F, 10.0F);
    bar.start_x = -40.0F;
    bar.local = true;
    const ge::ecs::Entity held = shape_at(app, 200.0F, 100.0F, bar);
    const ge::ecs::Entity body = falling_body(app, 230.0F, 60.0F);
    app.run_frames(60);
    // Level: the body stands on it, half the bar (5) and half the body (5) above its middle.
    CHECK(std::abs(app.world().get<transform2d::Position>(body)->y - 90.0F) < 0.5F);
    // Upright, it is no longer under the body.
    CHECK(app.world().insert(held, transform2d::Rotation{90.0F}));
    app.run_frames(60);
    CHECK(app.world().get<transform2d::Position>(body)->y > 120.0F);
}

TEST_CASE("collision2d: what stands on a Carries goes with it, along x and down") {
    ge::app::App app = game();
    app.set_tick_rate(10);
    const ge::ecs::Entity raft = wall(app, 0.0F, 100.0F, 60.0F, 20.0F); // its top at 90
    CHECK(app.world().insert(raft, collision2d::Carries{}));
    CHECK(app.world().insert(raft, transform2d::Velocity{0.0F, 0.0F}));
    const ge::ecs::Entity rider = mover(app, 0.0F, 85.0F, 0.0F, 0.0F);
    const ge::ecs::Entity beside = mover(app, 200.0F, 85.0F, 0.0F, 0.0F);
    const ge::ecs::Entity above = mover(app, 0.0F, 60.0F, 0.0F, 0.0F);
    app.run_frames(1); // where it is, is known from the first tick on
    *app.world().get<transform2d::Velocity>(raft) = transform2d::Velocity{30.0F, 20.0F};
    app.run_frames(10); // 10 ticks of 3 and 2 units
    CHECK(std::abs(position_of(app, rider).x - 30.0F) < 0.01F);
    CHECK(std::abs(position_of(app, rider).y - 105.0F) < 2.01F);
    CHECK(position_of(app, beside).x == 200.0F);
    CHECK(position_of(app, above).x == 0.0F);
}

TEST_CASE("collision2d: a Carries put back to its start carries nothing, nor one that leaps") {
    ge::app::App app = game();
    app.set_tick_rate(10);
    const ge::ecs::Entity raft = wall(app, 0.0F, 100.0F, 60.0F, 20.0F);
    CHECK(app.world().insert(raft, collision2d::Carries{}));
    const ge::ecs::Entity rider = mover(app, 0.0F, 85.0F, 0.0F, 0.0F);
    app.run_frames(2);
    app.world().get<transform2d::Position>(raft)->x = 500.0F; // past most (64)
    app.run_frames(1);
    CHECK(position_of(app, rider).x == 0.0F);
    app.world().get<transform2d::Position>(raft)->x = 0.0F;
    app.run_frames(1);
    app.world().get<transform2d::Position>(raft)->x = 10.0F;
    app.world().get<transform2d::Velocity>(rider)->y = -50.0F; // it jumps as the raft moves
    app.run_frames(1);
    CHECK(position_of(app, rider).x == 0.0F);
}
