#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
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

namespace {

using ge::ecs::Entity;

std::uint32_t field_index(ge::app::App& app, const char* name) {
    const auto* table = app.world().resource<ge::app::FieldTable>();
    for (std::size_t i = 0; i < table->entries.size(); ++i) {
        if (table->entries[i].name == name) {
            return static_cast<std::uint32_t>(i);
        }
    }
    CHECK(false);
    return 0;
}

struct FieldScene {
    ge::app::App app;
    Entity zone;

    FieldScene() {
        transform2d::install(app);
        collision2d::install(app);
        area2d::install(app);
        CHECK(app.module_problems().empty());
        area2d::Area effect;
        effect.width = 200.0F;
        effect.height = 100.0F;
        effect.layers = 1U << 1U; // the things that grow
        effect.field = field_index(app, "transform2d.Scale.factor");
        effect.rate = 6.0F; // (a tenth a tick at 60 ticks a second)
        effect.min = 0.5F;
        effect.max = 2.0F;
        zone = app.world().spawn();
        CHECK(app.world().insert(zone, transform2d::Position{0.0F, 0.0F}));
        CHECK(app.world().insert(zone, effect));
    }

    Entity thing(float x, std::uint32_t layer) {
        const Entity made = app.world().spawn();
        CHECK(app.world().insert(made, transform2d::Position{x, 0.0F}));
        CHECK(app.world().insert(made, transform2d::Scale{1.0F}));
        collision2d::Collider collider;
        collider.layer = layer;
        CHECK(app.world().insert(made, collider));
        return made;
    }

    float scale(Entity entity) { return app.world().get<transform2d::Scale>(entity)->factor; }
};

} // namespace

TEST_CASE("area2d: what is inside, on its layers, changes at its rate, up to max") {
    FieldScene scene;
    const Entity inside = scene.thing(90.0F, 1U << 1U);
    const Entity outside = scene.thing(120.0F, 1U << 1U);
    const Entity other_layer = scene.thing(10.0F, 1U << 2U);
    scene.app.run_frames(5);
    CHECK(std::abs(scene.scale(inside) - 1.5F) < 0.01F);
    CHECK(scene.app.world().get<area2d::Area>(scene.zone)->touched == 1U);
    CHECK(scene.scale(outside) == 1.0F);
    CHECK(scene.scale(other_layer) == 1.0F);
    scene.app.run_frames(20);
    CHECK(scene.scale(inside) == 2.0F); // kept at max
    CHECK(scene.app.world().get<area2d::Area>(scene.zone)->touched == 0U);
}

TEST_CASE("area2d: a Disabled zone does nothing; a negative rate lowers down to min") {
    FieldScene scene;
    const Entity inside = scene.thing(0.0F, 1U << 1U);
    CHECK(scene.app.world().insert(scene.zone, transform2d::Disabled{}));
    scene.app.run_frames(5);
    CHECK(scene.scale(inside) == 1.0F);
    CHECK(scene.app.world().remove<transform2d::Disabled>(scene.zone));
    scene.app.world().get<area2d::Area>(scene.zone)->rate = -6.0F;
    scene.app.run_frames(20);
    CHECK(scene.scale(inside) == 0.5F);
}

TEST_CASE("area2d: a shield keeps what it holds from a zone outside it, not from one inside") {
    FieldScene scene;
    scene.app.world().get<area2d::Area>(scene.zone)->shields = 1U << 3U;
    const Entity kept = scene.thing(80.0F, 1U << 1U);
    const Entity bare = scene.thing(-80.0F, 1U << 1U);
    // A bubble around the first thing, not around the zone's middle.
    const Entity bubble = scene.app.world().spawn();
    CHECK(scene.app.world().insert(bubble, transform2d::Position{80.0F, 0.0F}));
    collision2d::Shape disc;
    disc.on = true;
    disc.round = true;
    disc.radius = 30.0F;
    disc.layer = 1U << 3U;
    CHECK(scene.app.world().insert(bubble, disc));
    scene.app.run_frames(5);
    CHECK(scene.scale(kept) == 1.0F);
    CHECK(scene.scale(bare) > 1.4F);
    // The bubble around the zone's middle too: what it holds is the zone's own.
    scene.app.world().get<collision2d::Shape>(bubble)->radius = 200.0F;
    scene.app.run_frames(5);
    CHECK(scene.scale(kept) > 1.4F);
}
