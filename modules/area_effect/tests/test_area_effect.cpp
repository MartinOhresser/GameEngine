#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/mod/area_effect/area_effect.gen.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>

namespace {

namespace area_effect = ge::mod::area_effect;
namespace collision2d = ge::mod::collision2d;
namespace transform2d = ge::mod::transform2d;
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

struct Scene {
    ge::app::App app;
    Entity zone;

    Scene() {
        transform2d::install(app);
        collision2d::install(app);
        area_effect::install(app);
        CHECK(app.module_problems().empty());
        area_effect::AreaEffect effect;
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

TEST_CASE("area_effect: what is inside, on its layers, changes at its rate, up to max") {
    Scene scene;
    const Entity inside = scene.thing(90.0F, 1U << 1U);
    const Entity outside = scene.thing(120.0F, 1U << 1U);
    const Entity other_layer = scene.thing(10.0F, 1U << 2U);
    scene.app.run_frames(5);
    CHECK(std::abs(scene.scale(inside) - 1.5F) < 0.01F);
    CHECK(scene.app.world().get<area_effect::AreaEffect>(scene.zone)->touched == 1U);
    CHECK(scene.scale(outside) == 1.0F);
    CHECK(scene.scale(other_layer) == 1.0F);
    scene.app.run_frames(20);
    CHECK(scene.scale(inside) == 2.0F); // kept at max
    CHECK(scene.app.world().get<area_effect::AreaEffect>(scene.zone)->touched == 0U);
}

TEST_CASE("area_effect: a Disabled zone does nothing; a negative rate lowers down to min") {
    Scene scene;
    const Entity inside = scene.thing(0.0F, 1U << 1U);
    CHECK(scene.app.world().insert(scene.zone, transform2d::Disabled{}));
    scene.app.run_frames(5);
    CHECK(scene.scale(inside) == 1.0F);
    CHECK(scene.app.world().remove<transform2d::Disabled>(scene.zone));
    scene.app.world().get<area_effect::AreaEffect>(scene.zone)->rate = -6.0F;
    scene.app.run_frames(20);
    CHECK(scene.scale(inside) == 0.5F);
}

TEST_CASE("area_effect: a shield keeps what it holds from a zone outside it, not from one inside") {
    Scene scene;
    scene.app.world().get<area_effect::AreaEffect>(scene.zone)->shields = 1U << 3U;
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
