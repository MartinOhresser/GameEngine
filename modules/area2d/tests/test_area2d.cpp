#include "ge/app/app.hpp"
#include "ge/mod/area2d/area2d.gen.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>

namespace {

namespace area2d = ge::mod::area2d;
namespace collision2d = ge::mod::collision2d;
namespace transform2d = ge::mod::transform2d;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    collision2d::install(app);
    area2d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    return app;
}

ge::ecs::Entity mover(ge::app::App& app, float x, float speed, std::uint32_t layer) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{x, 0.0F}));
    CHECK(app.world().insert(entity, transform2d::Velocity{speed, 0.0F}));
    CHECK(app.world().insert(entity, collision2d::Collider{10.0F, 10.0F, layer, 0U}));
    return entity;
}

/// The area at half speed, then off: what was frozen in it moves at half, then at full speed.
void slow_then_off(ge::app::App& app, ge::ecs::Entity zone, ge::ecs::Entity frozen) {
    app.world().get<area2d::Area>(zone)->speed = 0.5F;
    app.run_frames(60); // half speed while inside
    const float x = app.world().get<transform2d::Position>(frozen)->x;
    CHECK(x > 13.0F);
    CHECK(x < 17.0F);
    app.world().get<area2d::Area>(zone)->on = false;
    app.run_frames(60);
    CHECK(app.world().get<transform2d::Position>(frozen)->x > x + 28.0F);
}

} // namespace

TEST_CASE("area2d: what is inside goes at the area's speed: 0 freezes, 0.5 halves") {
    ge::app::App app = game();
    const ge::ecs::Entity zone = app.world().spawn();
    CHECK(app.world().insert(zone, transform2d::Position{0.0F, 0.0F}));
    area2d::Area area;
    area.radius = 50.0F;
    area.layers = 2U;
    area.speed = 0.0F;
    CHECK(app.world().insert(zone, area));
    const ge::ecs::Entity frozen = mover(app, 0.0F, 30.0F, 2U);
    const ge::ecs::Entity other = mover(app, 0.0F, 30.0F, 4U); // not of its layers
    const ge::ecs::Entity outside = mover(app, 200.0F, 30.0F, 2U);
    app.run_frames(60);
    CHECK(std::abs(app.world().get<transform2d::Position>(frozen)->x) < 1.0F);
    CHECK(app.world().get<transform2d::Velocity>(frozen)->x == 30.0F); // kept for later
    CHECK(app.world().get<transform2d::Position>(other)->x > 29.0F);
    CHECK(app.world().get<transform2d::Position>(outside)->x > 229.0F);
    slow_then_off(app, zone, frozen);
}

TEST_CASE("area2d: held counts the seconds something stays inside, without a break") {
    ge::app::App app = game();
    const ge::ecs::Entity zone = app.world().spawn();
    CHECK(app.world().insert(zone, transform2d::Position{0.0F, 0.0F}));
    area2d::Area area;
    area.shape = true; // the disc of its collision2d.Shape
    area.holds = 4U;
    CHECK(app.world().insert(zone, area));
    collision2d::Shape shape;
    shape.radius = 50.0F;
    CHECK(app.world().insert(zone, shape));
    const ge::ecs::Entity walker = mover(app, 10.0F, 0.0F, 4U);
    app.run_frames(60);
    CHECK(app.world().get<area2d::Area>(zone)->held == 0.0F); // the shape is off
    app.world().get<collision2d::Shape>(zone)->on = true;
    app.run_frames(60);
    CHECK(std::abs(app.world().get<area2d::Area>(zone)->held - 1.0F) < 0.05F);
    CHECK(app.world().get<area2d::Area>(zone)->inside == 1U);
    app.world().get<transform2d::Position>(walker)->x = 80.0F; // out: back to 0
    app.run_frames(2);
    CHECK(app.world().get<area2d::Area>(zone)->held == 0.0F);
    app.world().get<collision2d::Shape>(zone)->round = false; // a segment has no inside
    app.world().get<transform2d::Position>(walker)->x = 10.0F;
    app.run_frames(10);
    CHECK(app.world().get<area2d::Area>(zone)->held == 0.0F);
}

TEST_CASE("area2d: an area pushes what is inside it, not what is outside") {
    ge::app::App app = game();
    const ge::ecs::Entity zone = app.world().spawn();
    CHECK(app.world().insert(zone, transform2d::Position{0.0F, 0.0F}));
    area2d::Area jet;
    jet.radius = 50.0F;
    jet.layers = 1U;
    jet.push_y = -600.0F;
    CHECK(app.world().insert(zone, jet));
    const ge::ecs::Entity inside = mover(app, 0.0F, 0.0F, 1U);
    const ge::ecs::Entity outside = mover(app, 200.0F, 0.0F, 1U);
    app.run_frames(1);
    CHECK(app.world().get<transform2d::Velocity>(inside)->y < -5.0F);
    CHECK(app.world().get<transform2d::Velocity>(outside)->y == 0.0F);
    CHECK(!app.world().has<transform2d::SpeedScale>(inside)); // pushed, not slowed
}
