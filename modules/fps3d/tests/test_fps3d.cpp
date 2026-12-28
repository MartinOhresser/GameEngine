#include "ge/app/app.hpp"
#include "ge/app/host.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/fps3d/fps3d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <numbers>
#include <utility>

namespace {

namespace collision3d = ge::mod::collision3d;
namespace fps3d = ge::mod::fps3d;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

ge::app::App game() {
    ge::app::App app;
    tag::install(app);
    transform2d::install(app);
    transform3d::install(app);
    collision3d::install(app);
    fps3d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    return app;
}

/// A solid box, turned by `pitch` degrees around X (a slope that rises towards -Z).
void box(ge::app::App& app, ge::Vec3 at, ge::Vec3 size, float pitch = 0.0F) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{at.x, at.y, at.z}));
    CHECK(app.world().insert(entity, transform3d::Rotation{0.0F, pitch, 0.0F}));
    CHECK(app.world().insert(entity, collision3d::Box{size.x, size.y, size.z}));
    CHECK(app.world().insert(entity, collision3d::Solid{0.0F, 0.5F}));
}

/// A floor whose top is at height `y`.
void floor(ge::app::App& app, float y = 0.0F) {
    box(app, {0.0F, y - 0.5F, 0.0F}, {60.0F, 1.0F, 60.0F});
}

/// A walking body standing at `at` (its feet), looking towards -Z.
ge::ecs::Entity walker(ge::app::App& app, ge::Vec3 at) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{at.x, at.y + 0.9F, at.z}));
    CHECK(app.world().insert(entity, transform3d::Velocity{}));
    CHECK(app.world().insert(entity, collision3d::Capsule{0.4F, 1.8F}));
    CHECK(app.world().insert(entity, collision3d::Contacts{}));
    CHECK(app.world().insert(entity, fps3d::Look{}));
    CHECK(app.world().insert(entity, fps3d::Walk{}));
    return entity;
}

ge::app::LiveInput& live(ge::app::App& app) {
    return *app.world().resource<ge::app::LiveInput>();
}

const transform3d::Position& where(ge::app::App& app, ge::ecs::Entity entity) {
    return *app.world().get<transform3d::Position>(entity);
}

const fps3d::Walk& walk_of(ge::app::App& app, ge::ecs::Entity entity) {
    return *app.world().get<fps3d::Walk>(entity);
}

} // namespace

TEST_CASE("fps3d: the mouse's motion turns the view, right to the right, up looks up") {
    ge::app::App app = game();
    const ge::ecs::Entity body = walker(app, {0.0F, 0.0F, 0.0F});
    live(app).add_motion("look_x", 100.0F); // 100 pixels to the right
    live(app).add_motion("look_y", -50.0F); // 50 up
    app.run_frames(3);
    const auto& look = *app.world().get<fps3d::Look>(body);
    CHECK(std::abs(look.yaw - (-12.0F)) < 1e-3F); // 0.12 degree a pixel, to the right
    CHECK(std::abs(look.pitch - 6.0F) < 1e-3F);
    // The body's Rotation follows the yaw.
    const auto* rotation = app.world().get<transform3d::Rotation>(body);
    REQUIRE(rotation != nullptr);
    CHECK(std::abs(rotation->yaw - look.yaw) < 1e-4F);
    CHECK(rotation->pitch == 0.0F);
}

TEST_CASE("fps3d: invert, the pitch's limits, a stick that turns at a speed") {
    ge::app::App app = game();
    const ge::ecs::Entity body = walker(app, {0.0F, 0.0F, 0.0F});
    auto& look = *app.world().get<fps3d::Look>(body);
    look.invert = true;
    live(app).add_motion("look_y", -50.0F);
    app.run_frames(1);
    CHECK(std::abs(look.pitch - (-6.0F)) < 1e-3F);
    live(app).add_motion("look_y", -5000.0F);
    app.run_frames(1);
    CHECK(look.pitch == -85.0F);

    look.invert = false;
    look.pitch = 0.0F;
    look.curve = 1.0F;
    look.turn_speed = 90.0F;
    live(app).set("turn_x", -1.0F); // a stick to the left, held one second
    app.run_frames(60);
    CHECK(std::abs(look.yaw - 90.0F) < 0.01F);
    // Half tilt with a curve of 2 is a quarter of the speed.
    live(app).set("turn_x", 0.0F);
    look.yaw = 0.0F;
    look.curve = 2.0F;
    live(app).set("turn_y", -0.5F);
    app.run_frames(60);
    CHECK(std::abs(look.pitch - 22.5F) < 0.01F);
}

TEST_CASE("fps3d: a motion turns once, whatever the number of ticks; a Disabled body does not") {
    ge::app::App app = game();
    const ge::ecs::Entity body = walker(app, {0.0F, 0.0F, 0.0F});
    live(app).add_motion("look_x", 10.0F);
    live(app).add_motion("look_x", 10.0F);
    app.run_frames(5);
    const auto& look = *app.world().get<fps3d::Look>(body);
    CHECK(std::abs(look.yaw - (-2.4F)) < 1e-3F);
    CHECK(app.world().resource<ge::app::Actions>()->value("look_x") == 0.0F);
    CHECK(app.world().insert(body, transform2d::Disabled{}));
    live(app).add_motion("look_x", 10.0F);
    app.run_frames(2);
    CHECK(std::abs(look.yaw - (-2.4F)) < 1e-3F);
}

TEST_CASE("fps3d: the body walks where it looks, speeds up, runs and stops") {
    ge::app::App app = game();
    floor(app);
    const ge::ecs::Entity body = walker(app, {0.0F, 0.0F, 0.0F});
    app.run_frames(10);
    CHECK(walk_of(app, body).grounded);
    live(app).set("move_y", -1.0F); // forward: -Z
    app.run_frames(60);
    const auto* velocity = app.world().get<transform3d::Velocity>(body);
    CHECK(std::abs(std::hypot(velocity->x, velocity->z) - 4.0F) < 0.1F);
    CHECK(velocity->z < -3.9F);
    CHECK(where(app, body).z < -3.0F);
    CHECK(std::abs(where(app, body).y - 0.9F) < 0.02F); // on the floor, not sinking
    live(app).set("run", 1.0F);
    app.run_frames(30);
    CHECK(std::hypot(velocity->x, velocity->z) > 6.8F);
    // Turned a quarter to the right, it goes towards +X.
    live(app).set("run", 0.0F);
    app.world().get<fps3d::Look>(body)->yaw = -90.0F;
    app.run_frames(60);
    CHECK(velocity->x > 3.9F);
    CHECK(std::abs(velocity->z) < 0.1F);
    live(app).set("move_y", 0.0F);
    app.run_frames(20);
    CHECK(std::hypot(velocity->x, velocity->z) < 0.01F);
    CHECK(walk_of(app, body).stride > 8.0F);
    // Disabled while walking (a pause), it stands still where it is.
    live(app).set("move_y", -1.0F);
    app.run_frames(10);
    CHECK(app.world().insert(body, transform2d::Disabled{}));
    const float frozen_x = where(app, body).x;
    app.run_frames(30);
    CHECK(where(app, body).x == frozen_x);
    CHECK(velocity->x == 0.0F);
}

TEST_CASE("fps3d: a jump goes jump_height high, lands, and counts") {
    ge::app::App app = game();
    floor(app);
    const ge::ecs::Entity body = walker(app, {0.0F, 0.0F, 0.0F});
    app.run_frames(5);
    app.world().resource<ge::app::Actions>()->raise("jump");
    float highest = 0.0F;
    for (int frame = 0; frame < 60; frame += 1) {
        app.run_frames(1);
        highest = std::max(highest, where(app, body).y - 0.9F);
    }
    CHECK(highest > 1.0F);
    CHECK(highest < 1.2F);
    CHECK(walk_of(app, body).jumps == 1U);
    CHECK(walk_of(app, body).grounded);
    CHECK(std::abs(where(app, body).y - 0.9F) < 0.02F);
}

TEST_CASE("fps3d: a jump just after walking off an edge, or pressed just before landing") {
    // Off an edge: a platform that ends at z = -1.
    ge::app::App app = game();
    box(app, {0.0F, -0.5F, 5.0F}, {10.0F, 1.0F, 12.0F});
    floor(app, -5.0F);
    const ge::ecs::Entity body = walker(app, {0.0F, 0.0F, 0.0F});
    app.run_frames(5);
    live(app).set("move_y", -1.0F);
    // Walk until the ground is gone under it, then jump at once.
    int frames = 0;
    while (walk_of(app, body).grounded && frames < 120) {
        app.run_frames(1);
        frames += 1;
    }
    CHECK(!walk_of(app, body).grounded);
    app.run_frames(3); // three ticks late: still within coyote
    app.world().resource<ge::app::Actions>()->raise("jump");
    app.run_frames(2);
    CHECK(walk_of(app, body).jumps == 1U);
    CHECK(app.world().get<transform3d::Velocity>(body)->y > 0.0F);

    // Pressed in the air just before landing.
    ge::app::App late = game();
    floor(late);
    const ge::ecs::Entity faller = walker(late, {0.0F, 0.0F, 0.0F});
    late.run_frames(5);
    late.world().get<transform3d::Position>(faller)->y = 0.9F + 0.08F; // 8 cm above the floor
    late.world().get<fps3d::Walk>(faller)->grounded = false;
    late.world().get<fps3d::Walk>(faller)->air_time = 1.0F; // long in the air: no coyote
    late.world().resource<ge::app::Actions>()->raise("jump");
    late.run_frames(12);
    CHECK(walk_of(late, faller).jumps == 1U);
}

TEST_CASE("fps3d: it stops where the ground gets lower than min_ground, and slides along it") {
    ge::app::App app = game();
    // A floor up to x = 2 (its top at 0), and beyond it a bed two units down.
    for (const auto& [x, y] : {std::pair{-8.0F, -0.5F}, std::pair{12.0F, -2.5F}}) {
        const ge::ecs::Entity slab = app.world().spawn();
        CHECK(app.world().insert(slab, transform3d::Position{x, y, 0.0F}));
        CHECK(app.world().insert(slab, collision3d::Box{20.0F, 1.0F, 40.0F}));
        CHECK(app.world().insert(slab, collision3d::Solid{}));
    }
    const ge::ecs::Entity body = walker(app, {0.0F, 0.0F, 0.0F});
    app.world().get<fps3d::Walk>(body)->min_ground = -1.0F;
    app.run_frames(10);
    // Towards +X and forward at once: it stops at the edge and goes on along it.
    live(app).set("move_x", 1.0F);
    live(app).set("move_y", -1.0F);
    app.run_frames(120);
    CHECK(where(app, body).x > 1.8F);
    CHECK(where(app, body).x <= 2.01F);
    CHECK(where(app, body).z < -5.0F);
    CHECK(std::abs(where(app, body).y - 0.9F) < 0.02F);
}

TEST_CASE("fps3d: the step's sway moves while walking, even with no head bob, and dies down") {
    ge::app::App app = game();
    const ge::ecs::Entity floor = app.world().spawn();
    CHECK(app.world().insert(floor, transform3d::Position{0.0F, -0.5F, 0.0F}));
    CHECK(app.world().insert(floor, collision3d::Box{60.0F, 1.0F, 60.0F}));
    CHECK(app.world().insert(floor, collision3d::Solid{}));
    walker(app, {0.0F, 0.0F, 0.0F});
    const ge::ecs::Entity eye = app.world().spawn();
    CHECK(app.world().insert(eye, transform3d::Position{}));
    fps3d::Eye looking;
    looking.bob = 0.0F;
    CHECK(app.world().insert(eye, looking));
    live(app).set("move_y", -1.0F);
    float widest = 0.0F;
    float deepest = 0.0F;
    for (int tick = 0; tick < 120; tick += 1) {
        app.run_frames(1);
        const auto* state = app.world().get<fps3d::Eye>(eye);
        widest = std::max(widest, std::abs(state->step_side));
        deepest = std::max(deepest, state->step_dip);
    }
    CHECK(widest > 0.8F);
    CHECK(deepest > 0.8F);
    CHECK(deepest <= 1.0F);
    live(app).set("move_y", 0.0F);
    app.run_frames(60);
    CHECK(std::abs(app.world().get<fps3d::Eye>(eye)->step_side) < 0.01F);
    CHECK(app.world().get<fps3d::Eye>(eye)->step_dip < 0.01F);
}

TEST_CASE("fps3d: it climbs a step, not a wall, and keeps to the ground going down stairs") {
    for (const bool sure : {false, true}) {
        ge::app::App app = game();
        floor(app);
        // A step 30 cm high from z = -1 to z = -3, then a wall 1 m high from z = -5.
        box(app, {0.0F, 0.15F, -3.0F}, {6.0F, 0.3F, 4.0F});
        box(app, {0.0F, 0.5F, -7.0F}, {6.0F, 1.0F, 4.0F});
        const ge::ecs::Entity body = walker(app, {0.0F, 0.0F, 0.0F});
        app.world().get<fps3d::Walk>(body)->sure_footed = sure;
        app.run_frames(5);
        live(app).set("move_y", -1.0F);
        app.run_frames(60);
        CHECK(std::abs(where(app, body).y - 1.2F) < 0.03F); // on the step
        CHECK(where(app, body).z < -1.5F);
        app.run_frames(90);
        CHECK(where(app, body).z > -4.7F); // stopped by the wall
        CHECK(std::abs(where(app, body).y - 1.2F) < 0.05F);

        // Stairs down towards -Z: a landing at 0 that ends at z = -0.3, then four steps of 20 cm,
        // 30 cm deep, and the floor at -1.
        ge::app::App stairs = game();
        floor(stairs, -1.0F);
        box(stairs, {0.0F, -0.5F, 1.35F}, {4.0F, 1.0F, 3.3F});
        for (int i = 1; i < 5; i += 1) {
            const float top = -0.2F * static_cast<float>(i);
            const float near = -0.3F * static_cast<float>(i);
            box(stairs, {0.0F, (top - 1.0F) * 0.5F, near - 0.15F}, {4.0F, top + 1.0F, 0.3F});
        }
        // (Started a little off, so that no tick puts it exactly over the joint of two steps.)
        const ge::ecs::Entity down = walker(stairs, {0.0F, 0.0F, 1.01F});
        stairs.world().get<fps3d::Walk>(down)->sure_footed = sure;
        stairs.run_frames(5);
        live(stairs).set("move_y", -1.0F);
        int airborne = 0;
        for (int frame = 0; frame < 60; frame += 1) {
            stairs.run_frames(1);
            airborne += walk_of(stairs, down).grounded ? 0 : 1;
        }
        CHECK(airborne == 0); // never in the air: it went down step by step
        CHECK(where(stairs, down).y < 0.0F);

        // And back up the same stairs, from the floor.
        live(stairs).set("move_y", 1.0F);
        stairs.run_frames(90);
        CHECK(std::abs(where(stairs, down).y - 0.9F) < 0.05F);
        CHECK(where(stairs, down).z > 0.0F);
    }
}

TEST_CASE("fps3d: it goes at its speed along the ground, up, down and across a slope") {
    for (const float angle : {10.0F, 25.0F, 35.0F, 45.0F}) {
        // Looking down -Z, the way the slope rises: up, back down, and across.
        for (const float yaw : {0.0F, 180.0F, 90.0F}) {
            ge::app::App app = game();
            const float rise = angle * std::numbers::pi_v<float> / 180.0F;
            box(app, {0.0F, -0.5F * std::cos(rise), -0.5F * std::sin(rise)}, {60.0F, 1.0F, 80.0F},
                angle);
            const ge::ecs::Entity body = walker(app, {0.0F, 0.3F, 0.0F});
            app.world().get<fps3d::Look>(body)->yaw = yaw;
            live(app).set("move_y", -1.0F);
            app.run_frames(60);
            const transform3d::Position from = where(app, body);
            app.run_frames(60);
            const transform3d::Position& to = where(app, body);
            const ge::Vec3 went{to.x - from.x, to.y - from.y, to.z - from.z};
            CHECK(std::abs(ge::length(went) - 4.0F) < 0.05F);
        }
    }
}

TEST_CASE("fps3d: it walks over the top of a slope without leaving the ground") {
    for (const bool sure : {false, true}) {
        ge::app::App app = game();
        // A ramp of 35 degrees that rises towards -Z from the floor, to a level top.
        floor(app);
        const float rise = 35.0F * std::numbers::pi_v<float> / 180.0F;
        const float top = 8.0F * std::sin(rise);
        const float end = -2.0F - (8.0F * std::cos(rise));
        box(app,
            {0.0F, (top * 0.5F) - (0.5F * std::cos(rise)),
             ((end - 2.0F) * 0.5F) - (0.5F * std::sin(rise))},
            {6.0F, 1.0F, 8.0F}, 35.0F);
        box(app, {0.0F, top - 0.5F, end - 5.0F}, {6.0F, 1.0F, 10.0F});
        const ge::ecs::Entity body = walker(app, {0.0F, 0.0F, 0.0F});
        app.world().get<fps3d::Walk>(body)->sure_footed = sure;
        app.run_frames(5);
        live(app).set("move_y", -1.0F);
        int airborne = 0;
        for (int frame = 0; frame < 180; frame += 1) {
            app.run_frames(1);
            airborne += walk_of(app, body).grounded ? 0 : 1;
        }
        CHECK(airborne == 0);
        CHECK(where(app, body).z < end - 0.5F);
        CHECK(std::abs(where(app, body).y - (top + 0.9F)) < 0.05F);
    }
}

TEST_CASE("fps3d: it stands on a gentle slope, and slides down a steep one it cannot walk up") {
    ge::app::App gentle = game();
    box(gentle, {0.0F, -0.5F, 0.0F}, {40.0F, 1.0F, 40.0F}, 25.0F);
    const ge::ecs::Entity still = walker(gentle, {0.0F, 0.2F, 0.0F});
    gentle.run_frames(120);
    const float z = where(gentle, still).z;
    gentle.run_frames(120);
    CHECK(walk_of(gentle, still).grounded);
    CHECK(std::abs(where(gentle, still).z - z) < 0.01F);

    ge::app::App steep = game();
    floor(steep, -20.0F);
    box(steep, {0.0F, -0.5F, 0.0F}, {40.0F, 1.0F, 40.0F}, 65.0F); // rises towards -Z
    const ge::ecs::Entity slider = walker(steep, {0.0F, 1.0F, 0.0F});
    steep.run_frames(10);
    const float start = where(steep, slider).y;
    live(steep).set("move_y", -1.0F); // tries to walk up
    steep.run_frames(60);
    CHECK(!walk_of(steep, slider).grounded);
    CHECK(where(steep, slider).y < start - 0.5F);
}

namespace {

/// A slope of `angle` degrees through the origin that rises towards -Z.
void slope(ge::app::App& app, float angle) {
    const float rise = angle * std::numbers::pi_v<float> / 180.0F;
    box(app, {0.0F, -0.5F * std::cos(rise), -0.5F * std::sin(rise)}, {80.0F, 1.0F, 80.0F}, angle);
}

/// A sure-footed walker, its feet at `at`, turned by `yaw`.
ge::ecs::Entity sure_walker(ge::app::App& app, ge::Vec3 at, float yaw) {
    const ge::ecs::Entity entity = walker(app, at);
    app.world().get<fps3d::Walk>(entity)->sure_footed = true;
    app.world().get<fps3d::Look>(entity)->yaw = yaw;
    return entity;
}

} // namespace

TEST_CASE("fps3d: a sure-footed body walks slopes, up, down and across, as it walks level ground") {
    for (const float angle : {10.0F, 25.0F, 40.0F, 49.0F}) {
        // Looking down -Z, the way the slope rises: up, down, across, and aslant.
        for (const float yaw : {0.0F, 180.0F, 90.0F, -90.0F, 35.0F, 150.0F}) {
            ge::app::App level = game();
            floor(level);
            ge::app::App hill = game();
            slope(hill, angle);
            const ge::ecs::Entity flat = sure_walker(level, {0.0F, 0.0F, 0.0F}, yaw);
            const ge::ecs::Entity body = sure_walker(hill, {0.0F, 0.3F, 0.0F}, yaw);
            level.run_frames(20);
            hill.run_frames(20);
            const transform3d::Position from_level = where(level, flat);
            const transform3d::Position from_hill = where(hill, body);
            float apart = 0.0F;
            int airborne = 0;
            // The keys pressed, held, then let go: the same way over the map, tick for tick.
            for (int tick = 0; tick < 110; tick += 1) {
                if (tick == 0 || tick == 80) {
                    live(level).set("move_y", tick == 0 ? -1.0F : 0.0F);
                    live(hill).set("move_y", tick == 0 ? -1.0F : 0.0F);
                }
                level.run_frames(1);
                hill.run_frames(1);
                const transform3d::Position& a = where(level, flat);
                const transform3d::Position& b = where(hill, body);
                apart = std::max({apart, std::abs((a.x - from_level.x) - (b.x - from_hill.x)),
                                  std::abs((a.z - from_level.z) - (b.z - from_hill.z))});
                airborne += walk_of(hill, body).grounded ? 0 : 1;
            }
            CHECK(apart < 0.01F);
            CHECK(airborne == 0);
            CHECK(std::hypot(where(level, flat).x - from_level.x,
                             where(level, flat).z - from_level.z) > 4.0F);
        }
    }
}

TEST_CASE("fps3d: a sure-footed body left alone on a slope does not creep") {
    for (const float angle : {20.0F, 45.0F, 49.0F}) {
        ge::app::App app = game();
        slope(app, angle);
        const ge::ecs::Entity body = sure_walker(app, {0.0F, 0.3F, 0.0F}, 0.0F);
        app.run_frames(30);
        const transform3d::Position from = where(app, body);
        app.run_frames(600);
        const transform3d::Position& to = where(app, body);
        CHECK(std::hypot(to.x - from.x, to.y - from.y, to.z - from.z) < 0.005F);
        CHECK(walk_of(app, body).grounded);
    }
}

TEST_CASE("fps3d: a sure-footed body does not get up what is too steep, head on or aslant") {
    for (const float angle : {52.0F, 60.0F, 75.0F}) {
        for (const float yaw : {0.0F, 45.0F, 75.0F}) {
            ge::app::App app = game();
            // A floor, and a ramp that leaves it at z = -2.
            floor(app);
            const float rise = angle * std::numbers::pi_v<float> / 180.0F;
            box(app,
                {0.0F, (10.0F * std::sin(rise)) - (0.5F * std::cos(rise)),
                 -2.0F - (10.0F * std::cos(rise)) - (0.5F * std::sin(rise))},
                {60.0F, 1.0F, 20.0F}, angle);
            const ge::ecs::Entity body = sure_walker(app, {0.0F, 0.0F, 0.0F}, yaw);
            app.run_frames(5);
            live(app).set("move_y", -1.0F);
            float highest = 0.0F;
            for (int tick = 0; tick < 150; tick += 1) {
                app.run_frames(1);
                highest = std::max(highest, where(app, body).y - 0.9F);
            }
            CHECK(highest < 0.1F);
            // Aslant, it goes on along the foot of it.
            CHECK((yaw == 0.0F || where(app, body).x < -3.0F));
        }
    }
    // Set down on it, it slides.
    ge::app::App steep = game();
    floor(steep, -20.0F);
    slope(steep, 65.0F);
    const ge::ecs::Entity slider = sure_walker(steep, {0.0F, 1.0F, 0.0F}, 0.0F);
    steep.run_frames(10);
    const float start = where(steep, slider).y;
    live(steep).set("move_y", -1.0F);
    steep.run_frames(60);
    CHECK(!walk_of(steep, slider).grounded);
    CHECK(where(steep, slider).y < start - 0.5F);
}

TEST_CASE("fps3d: a sure-footed body jumps, lands on a slope and stays on it") {
    ge::app::App app = game();
    slope(app, 35.0F);
    const ge::ecs::Entity body = sure_walker(app, {0.0F, 0.3F, 0.0F}, 90.0F);
    app.run_frames(30);
    live(app).set("move_y", -1.0F);
    live(app).set("run", 1.0F);
    app.run_frames(20);
    app.world().resource<ge::app::Actions>()->raise("jump");
    app.run_frames(10);
    CHECK(!walk_of(app, body).grounded);
    app.run_frames(60);
    CHECK(walk_of(app, body).jumps == 1U);
    CHECK(walk_of(app, body).grounded);
}

TEST_CASE("fps3d: the eye follows the body at its height and its look, and sways as it walks") {
    ge::app::App app = game();
    floor(app);
    const ge::ecs::Entity body = walker(app, {0.0F, 0.0F, 0.0F});
    CHECK(app.world().insert(body, tag::Tag{0U}));
    const ge::ecs::Entity eye = app.world().spawn();
    CHECK(app.world().insert(eye, transform3d::Position{}));
    fps3d::Eye placed;
    placed.body = 0U;
    CHECK(app.world().insert(eye, placed));
    const ge::ecs::Entity hand = app.world().spawn();
    CHECK(app.world().insert(hand, transform3d::Position{}));
    CHECK(app.world().insert(hand, fps3d::Carried{}));
    auto& look = *app.world().get<fps3d::Look>(body);
    look.yaw = 30.0F;
    look.pitch = -10.0F;
    app.run_frames(5);
    CHECK(std::abs(where(app, eye).y - 1.6F) < 0.02F);
    const auto* turned = app.world().get<transform3d::Rotation>(eye);
    REQUIRE(turned != nullptr);
    CHECK(turned->yaw == 30.0F);
    CHECK(turned->pitch == -10.0F);
    // The hand is in front of the eye, to its right and below.
    const ge::Quat facing = ge::Quat::euler_degrees(30.0F, -10.0F, 0.0F);
    const ge::Vec3 expected = ge::Vec3{where(app, eye).x, where(app, eye).y, where(app, eye).z} +
                              ge::rotate(facing, ge::Vec3{0.25F, -0.25F, -0.5F});
    CHECK(std::abs(where(app, hand).x - expected.x) < 1e-4F);
    CHECK(std::abs(where(app, hand).y - expected.y) < 1e-4F);
    CHECK(std::abs(where(app, hand).z - expected.z) < 1e-4F);

    // Walking, the eye goes up and down.
    live(app).set("move_y", -1.0F);
    float lowest = 10.0F;
    float highest = -10.0F;
    for (int frame = 0; frame < 90; frame += 1) {
        app.run_frames(1);
        const float height = where(app, eye).y - where(app, body).y;
        lowest = std::min(lowest, height);
        highest = std::max(highest, height);
    }
    CHECK(highest - lowest > 0.02F);
    // Without bob it does not.
    app.world().get<fps3d::Eye>(eye)->bob = 0.0F;
    app.run_frames(1);
    CHECK(std::abs(where(app, eye).y - where(app, body).y - 0.7F) < 1e-4F);
}

TEST_CASE("fps3d: a body with no speed of its own is carried, and starts its walk anew after") {
    ge::app::App app = game();
    floor(app);
    box(app, {0.0F, -0.1F, -2.5F}, {4.0F, 0.6F, 3.0F}); // a step up, 0.2 high, 1 ahead
    const ge::ecs::Entity body = walker(app, {0.0F, 0.0F, 0.0F});
    const ge::ecs::Entity eye = app.world().spawn();
    CHECK(app.world().insert(eye, transform3d::Position{}));
    CHECK(app.world().insert(eye, fps3d::Eye{}));
    const auto eye_height = [&] { return where(app, eye).y - where(app, body).y; };
    live(app).set("move_y", -1.0F);
    for (int i = 0; i < 200 && walk_of(app, body).stepped == 0.0F; ++i) {
        app.run_frames(1);
    }
    // It is seated on the very tick it climbs, its button held and a jump asked for.
    REQUIRE(walk_of(app, body).stepped > 0.1F);
    app.world().get<fps3d::Walk>(body)->held = 0.1F;
    CHECK(app.world().remove<transform3d::Velocity>(body));
    app.world().get<transform3d::Position>(body)->z -= 1.0F; // carried well onto the step
    const transform3d::Position seat = where(app, body);
    const float stride = walk_of(app, body).stride;
    app.run_frames(90);
    CHECK(where(app, body).x == seat.x);
    CHECK(where(app, body).y == seat.y);
    CHECK(where(app, body).z == seat.z);
    CHECK(walk_of(app, body).stride == stride); // no step is heard
    CHECK(!walk_of(app, body).grounded);
    const auto& view = *app.world().get<fps3d::Eye>(eye);
    CHECK(view.sway == 0.0F);
    CHECK(std::abs(eye_height() - view.height) < 1e-3F); // and the step is behind
    // Up again: it stands there, with neither a jump nor a start.
    live(app).set("move_y", 0.0F);
    CHECK(app.world().insert(body, transform3d::Velocity{}));
    for (int i = 0; i < 30; ++i) {
        app.run_frames(1);
        CHECK(std::abs(where(app, body).y - seat.y) < 0.02F);
        CHECK(std::abs(where(app, body).z - seat.z) < 0.02F);
    }
    CHECK(walk_of(app, body).grounded);
    CHECK(walk_of(app, body).jumps == 0U);
    live(app).set("move_y", -1.0F);
    app.run_frames(60);
    CHECK(walk_of(app, body).stride > stride + 0.5F);
}

TEST_CASE("fps3d: a body led somewhere walks there, whatever the keys, and says when it arrives") {
    ge::app::App app = game();
    app.world().insert_resource(ge::app::ActionNames{{"there"}});
    floor(app);
    const ge::ecs::Entity body = walker(app, {0.0F, 0.0F, 0.0F});
    app.world().get<fps3d::Walk>(body)->speed = 1.5F;
    const ge::ecs::Entity place = app.world().spawn();
    CHECK(app.world().insert(place, transform3d::Position{3.0F, 5.0F, 4.0F}));
    CHECK(app.world().insert(place, tag::Tag{7U}));
    fps3d::WalkTo goal;
    goal.target = 7U;
    goal.on = false;
    goal.arrived_action = 0U;
    CHECK(app.world().insert(body, goal));
    const auto away = [&] {
        return std::hypot(where(app, body).x - where(app, place).x,
                          where(app, body).z - where(app, place).z);
    };
    const auto& led = *app.world().get<fps3d::WalkTo>(body);
    int arrivals = 0;
    const auto run = [&](int ticks) {
        for (int i = 0; i < ticks; ++i) {
            app.run_frames(1);
            arrivals += app.world().resource<ge::app::Actions>()->pressed("there") ? 1 : 0;
        }
    };
    // Off: neither its goal nor the keys move it, and it does not jump.
    live(app).set("move_y", -1.0F);
    live(app).set("jump", 1.0F);
    run(60);
    CHECK(std::abs(away() - 5.0F) < 0.01F);
    CHECK(walk_of(app, body).jumps == 0U);
    // On: 4 units to go at 1.5 a second, straight, whatever the height of the place.
    app.world().get<fps3d::WalkTo>(body)->on = true;
    run(120);
    CHECK(std::abs(away() - 2.0F) < 0.15F);
    CHECK(std::abs((where(app, body).x * 4.0F) - (where(app, body).z * 3.0F)) < 0.01F);
    CHECK(!led.arrived);
    run(120);
    CHECK(led.arrived);
    CHECK(std::abs(away() - 1.0F) < 0.06F);
    CHECK(arrivals == 1);
    // It lets the place go a little further, then follows, and arrives again.
    app.world().get<transform3d::Position>(place)->z += 0.3F;
    const float stood = where(app, body).z;
    run(60);
    CHECK(std::abs(where(app, body).z - stood) < 0.01F);
    app.world().get<transform3d::Position>(place)->z += 1.0F;
    run(120);
    CHECK(where(app, body).z > stood + 0.5F);
    CHECK(led.arrived);
    CHECK(arrivals == 2);
    // Nothing answers to the name any more: it stands.
    CHECK(app.world().despawn(place));
    run(30);
    CHECK(!led.arrived);
    CHECK(arrivals == 2);
}

TEST_CASE("fps3d: a body led against a wall gives up, until its goal moves") {
    ge::app::App app = game();
    floor(app);
    app.world().insert_resource(ge::app::ActionNames{{"there"}});
    box(app, {2.0F, 1.0F, 0.0F}, {1.0F, 2.0F, 20.0F});
    const ge::ecs::Entity place = app.world().spawn();
    CHECK(app.world().insert(place, transform3d::Position{6.0F, 0.0F, 0.0F}));
    CHECK(app.world().insert(place, tag::Tag{7U}));
    const ge::ecs::Entity body = walker(app, {0.0F, 0.0F, 0.0F});
    fps3d::WalkTo goal;
    goal.target = 7U;
    goal.gave_up_action = 0U;
    CHECK(app.world().insert(body, goal));
    auto& led = *app.world().get<fps3d::WalkTo>(body);
    int times = 0;
    const auto run = [&](int ticks) {
        for (int i = 0; i < ticks; ++i) {
            app.run_frames(1);
            times += app.world().resource<ge::app::Actions>()->pressed("there") ? 1 : 0;
        }
    };
    // Without patience it pushes for ever.
    run(300);
    CHECK(!led.gave_up);
    CHECK(where(app, body).x < 1.5F);
    led.patience = 1.0F;
    run(90);
    CHECK(led.gave_up);
    CHECK(!led.arrived);
    CHECK(times == 1);
    CHECK(std::abs(app.world().get<transform3d::Velocity>(body)->x) < 0.01F);
    run(120);
    CHECK(times == 1); // said once
    // Creeping along the wall, far behind its pace, is no better.
    app.world().get<transform3d::Position>(place)->z = 0.8F;
    run(180);
    CHECK(led.gave_up);
    CHECK(times == 2);
    // Its goal comes on this side of the wall: it sets off, and arrives.
    app.world().get<transform3d::Position>(place)->x = -3.0F;
    run(240);
    CHECK(led.arrived);
    CHECK(!led.gave_up);
    CHECK(times == 2);
}

TEST_CASE("fps3d: the eye of a carried body takes its heave gently, and nothing else late") {
    ge::app::App app = game();
    floor(app);
    const ge::ecs::Entity body = walker(app, {0.0F, 0.0F, 0.0F});
    CHECK(app.world().remove<transform3d::Velocity>(body));
    const ge::ecs::Entity eye = app.world().spawn();
    CHECK(app.world().insert(eye, transform3d::Position{}));
    CHECK(app.world().insert(eye, fps3d::Eye{}));
    app.run_frames(2);
    CHECK(std::abs(where(app, eye).y - 1.6F) < 1e-4F); // carried from the start, it does not rise
    // A jolt up and to the side: the side at once, the height over a moment.
    app.world().get<transform3d::Position>(body)->y += 0.3F;
    app.world().get<transform3d::Position>(body)->x += 1.0F;
    app.run_frames(1);
    CHECK(std::abs(where(app, eye).x - 1.0F) < 1e-4F);
    CHECK(where(app, eye).y > 1.6F);
    CHECK(where(app, eye).y < 1.65F);
    app.run_frames(120);
    CHECK(std::abs(where(app, eye).y - 1.9F) < 0.01F);
    const auto* turned = app.world().get<transform3d::Rotation>(eye);
    REQUIRE(turned != nullptr);
    CHECK(turned->roll == 0.0F);
    // With no ease, the eye sticks to the body.
    app.world().get<fps3d::Eye>(eye)->heave_ease = 0.0F;
    app.world().get<transform3d::Position>(body)->y -= 0.3F;
    app.run_frames(1);
    CHECK(std::abs(where(app, eye).y - 1.6F) < 1e-4F);
    // Put down with the eye still on its way: it arrives without a jump.
    app.world().get<fps3d::Eye>(eye)->heave_ease = 0.2F;
    app.world().get<transform3d::Position>(body)->y += 0.5F;
    app.run_frames(60);
    app.world().get<transform3d::Position>(body)->y -= 0.5F;
    app.run_frames(1);
    const float held = where(app, eye).y;
    CHECK(held > 1.95F);
    CHECK(app.world().insert(body, transform3d::Velocity{}));
    app.run_frames(1);
    CHECK(where(app, eye).y < held);
    CHECK(where(app, eye).y > 1.85F);
    app.run_frames(60);
    CHECK(std::abs(where(app, eye).y - 1.6F) < 0.01F);
}

TEST_CASE("fps3d: the pointer is captured while a Look is there and not Disabled") {
    ge::app::App app = game();
    const ge::ecs::Entity body = walker(app, {0.0F, 0.0F, 0.0F});
    app.run_frames(1);
    const auto* request = app.world().resource<ge::app::PointerCapture>();
    REQUIRE(request != nullptr);
    CHECK(request->wanted);
    app.world().resource<ge::app::Time>()->paused = true; // a menu over the game
    app.run_frames(1);
    CHECK(!app.world().resource<ge::app::PointerCapture>()->wanted);
    app.world().resource<ge::app::Time>()->paused = false;
    app.run_frames(1);
    CHECK(app.world().resource<ge::app::PointerCapture>()->wanted);
    CHECK(app.world().insert(body, transform2d::Disabled{}));
    app.run_frames(1);
    CHECK(!app.world().resource<ge::app::PointerCapture>()->wanted);
}
