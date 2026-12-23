#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/lists.hpp"
#include "ge/app/made_models.hpp"
#include "ge/app/render.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/particles3d/particles3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"
#include "ge/mod/wind3d/wind3d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace {

namespace particles3d = ge::mod::particles3d;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;
namespace wind3d = ge::mod::wind3d;
using particles3d::Emitter;

struct Scene {
    std::shared_ptr<ge::app::RecordingRenderer> renderer =
        std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app;

    Scene() {
        transform2d::install(app);
        transform3d::install(app);
        wind3d::install(app);
        particles3d::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::RenderBackend{renderer});
        app.world().insert_resource(ge::app::ActionNames{{"strike"}});
        ge::app::ListNames lists;
        lists.lists.emplace_back("model", std::vector<std::string>{"leaf", "stone"});
        app.world().insert_resource(std::move(lists));
        app.set_tick_rate(10); // a tick lasts 0.1 s
    }

    ge::ecs::Entity spawn(const Emitter& emitter, transform3d::Position at = {}) {
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, at));
        CHECK(app.world().insert(entity, emitter));
        return entity;
    }

    /// The copies drawn in the last of `frames` frames.
    std::vector<ge::app::ModelCommand> after(std::uint32_t frames) {
        if (frames > 1U) {
            app.run_frames(frames - 1U);
        }
        renderer->clear();
        app.run_frames(1);
        return renderer->model_draws();
    }
};

/// Long-lived particles that leave straight up at 1 m/s, all alike, seen whole.
Emitter plain() {
    Emitter e;
    e.rate = 0.0F;
    e.lifetime = 100.0F;
    e.lifetime_spread = 0.0F;
    e.speed_spread = 0.0F;
    e.spread = 0.0F;
    e.size = 1.0F;
    e.end_size = 1.0F;
    e.size_spread = 0.0F;
    e.vary = 0.0F;
    e.appear = 0.0F;
    e.vanish = 0.0F;
    return e;
}

ge::Vec3 place(const ge::app::ModelCommand& drawn) {
    return drawn.transform.point({});
}

/// How long the shape is along its Y axis.
float tall(const ge::app::ModelCommand& drawn) {
    return ge::length(drawn.transform.direction({0.0F, 1.0F, 0.0F}));
}

bool near(ge::Vec3 a, ge::Vec3 b) {
    return ge::length(a - b) < 1e-3F;
}

} // namespace

TEST_CASE("particles3d: a steady emitter lets out its rate, up to its max") {
    Scene scene;
    Emitter steady = plain();
    steady.rate = 20.0F; // 2 a tick
    steady.max = 7U;
    const ge::ecs::Entity entity = scene.spawn(steady, {0.0F, 1.0F, 0.0F});
    CHECK(scene.after(1).size() == 2U);
    CHECK(scene.after(2).size() == 6U);
    CHECK(scene.after(3).size() == 7U);
    // Switched off, it lets out no more; gone, its particles live on.
    scene.app.world().get<Emitter>(entity)->active = false;
    CHECK(scene.app.world().despawn(entity));
    CHECK(scene.after(1).size() == 7U);
}

TEST_CASE("particles3d: a burst comes at once, once, or each time its action is pressed") {
    Scene scene;
    Emitter burst = plain();
    burst.burst = 3U;
    scene.spawn(burst);
    CHECK(scene.after(1).size() == 3U);
    CHECK(scene.after(5).size() == 3U);

    Scene other;
    burst.action = 0U;
    other.spawn(burst);
    auto* script = other.app.world().resource<ge::app::ScriptedInput>();
    script->add(3, "strike", 1.0F);
    script->add(4, "strike", 0.0F);
    script->add(6, "strike", 1.0F);
    CHECK(other.after(2).empty());
    CHECK(other.after(2).size() == 3U);
    CHECK(other.after(4).size() == 6U);
}

TEST_CASE("particles3d: particles leave the way the emitter is turned, and fall") {
    Scene scene;
    Emitter thrown = plain();
    thrown.burst = 1U;
    thrown.pitch = 0.0F;
    thrown.yaw = 0.0F;
    thrown.speed = 2.0F;
    const ge::ecs::Entity entity = scene.spawn(thrown);
    // Turned a quarter: what left towards -Z leaves towards -X.
    CHECK(scene.app.world().insert(entity, transform3d::Rotation{90.0F, 0.0F, 0.0F}));
    const auto drawn = scene.after(6); // let out at the first tick, moved by the five others
    REQUIRE(drawn.size() == 1U);
    CHECK(near(place(drawn[0]), {-1.0F, 0.0F, 0.0F}));

    Scene falling;
    thrown.speed = 0.0F;
    thrown.gravity = 10.0F;
    thrown.lands = true;
    thrown.floor = -0.5F;
    falling.spawn(thrown, {0.0F, 3.0F, 0.0F});
    CHECK(place(falling.after(3)[0]).y < 2.75F);
    CHECK(near(place(falling.after(10)[0]), {0.0F, 2.5F, 0.0F}));
}

TEST_CASE("particles3d: the wind carries what is light") {
    Scene scene;
    const ge::ecs::Entity wind = scene.app.world().spawn();
    CHECK(scene.app.world().insert(wind, wind3d::Wind{-90.0F, 4.0F, 0.0F, 6.0F, 0.0F, 0.0F}));
    Emitter smoke = plain();
    smoke.burst = 1U;
    smoke.wind = 5.0F;
    scene.spawn(smoke);
    const auto drawn = scene.after(11);
    REQUIRE(drawn.size() == 1U);
    CHECK(place(drawn[0]).x > 2.0F);
    CHECK(std::abs(place(drawn[0]).y - 1.0F) < 1e-3F); // it still rises as fast
}

TEST_CASE("particles3d: size and colour change over a life, which ends") {
    Scene scene;
    Emitter puff = plain();
    puff.burst = 1U;
    puff.lifetime = 1.0F;
    puff.size = 1.0F;
    puff.end_size = 3.0F;
    puff.red = 200U;
    puff.end_red = 100U;
    scene.spawn(puff);
    const auto young = scene.after(1);
    REQUIRE(young.size() == 1U);
    CHECK(std::abs(tall(young[0]) - 1.0F) < 1e-3F);
    CHECK((young[0].tint >> 24U) == 200U);
    const auto half = scene.after(5);
    REQUIRE(half.size() == 1U);
    CHECK(std::abs(tall(half[0]) - 2.0F) < 1e-2F);
    CHECK((half[0].tint >> 24U) == 150U);
    CHECK(scene.after(7).empty());
}

TEST_CASE("particles3d: shapes are models made after the game's own, or one of the game's") {
    Scene scene;
    Emitter chip = plain();
    chip.burst = 1U;
    chip.shape = 2U;
    scene.spawn(chip);
    auto drawn = scene.after(1);
    REQUIRE(drawn.size() == 1U);
    CHECK(drawn[0].model == 4); // the game has two models; the shapes follow: 2 to 7
    CHECK(scene.renderer->models().size() == 6U);
    CHECK(scene.renderer->models().contains(4));
    // They take the colour of each particle: a renderer leaves the other materials as they are.
    for (const auto& [index, made] : scene.renderer->models()) {
        for (const ge::app::ModelMaterial& matter : made->materials) {
            CHECK(matter.tintable);
        }
    }
    CHECK(scene.app.world().resource<ge::app::MadeModels>()->next == 8);
    chip.model = 1U;
    scene.spawn(chip);
    drawn = scene.after(1);
    REQUIRE(drawn.size() == 2U);
    CHECK(drawn[1].model == 1);
}

TEST_CASE("particles3d: what glows is a shape with its own light, stretched along its way") {
    Scene scene;
    Emitter spark = plain();
    spark.burst = 1U;
    spark.speed = 5.0F;
    spark.glow = 1.0F;
    spark.glow_end = 1.0F;
    spark.stretch = 0.2F;
    spark.green = 128U;
    spark.end_green = 128U;
    scene.spawn(spark);
    CHECK(scene.after(2).empty());
    REQUIRE(scene.renderer->meshes().size() == 1U);
    const ge::app::MeshCommand& drawn = scene.renderer->meshes()[0];
    CHECK(drawn.glow == 0xFF80FFFFU);
    // 1 m, and 0.2 m more for each of its 5 m a second, along the way up.
    CHECK(near(drawn.model.direction({0.0F, 1.0F, 0.0F}), {0.0F, 2.0F, 0.0F}));
}

TEST_CASE("particles3d: a particle thins out, and casts a shadow only when asked") {
    Scene scene;
    Emitter smoke = plain();
    smoke.burst = 1U;
    smoke.shape = 4U;
    smoke.lifetime = 1.0F;
    smoke.opacity = 0.8F;
    smoke.opacity_end = 0.0F;
    scene.spawn(smoke);
    const auto young = scene.after(1);
    REQUIRE(young.size() == 1U);
    CHECK(std::abs(young[0].opacity - 0.8F) < 1e-3F);
    CHECK(!young[0].shadow);
    const auto half = scene.after(5);
    REQUIRE(half.size() == 1U);
    CHECK(std::abs(half[0].opacity - 0.4F) < 1e-2F);

    // A basic shape that glows thins out by the alpha of its colour.
    Scene bright;
    Emitter spark = plain();
    spark.burst = 1U;
    spark.glow = 1.0F;
    spark.opacity = 0.5F;
    spark.opacity_end = 0.5F;
    spark.shadow = true;
    bright.spawn(spark);
    CHECK(bright.after(1).empty());
    REQUIRE(bright.renderer->meshes().size() == 1U);
    CHECK((bright.renderer->meshes()[0].color & 0xFFU) == 128U);
    CHECK(bright.renderer->meshes()[0].shadow);
}

TEST_CASE("particles3d: a flame is a closed drop that shows its own light, along its way") {
    Scene scene;
    Emitter flame = plain();
    flame.burst = 1U;
    flame.shape = 5U;
    flame.speed = 2.0F;
    flame.pitch = 0.0F; // along the ground, towards -Z
    flame.glow = 2.0F;
    flame.glow_end = 2.0F;
    scene.spawn(flame);
    const auto drawn = scene.after(1);
    REQUIRE(drawn.size() == 1U);
    CHECK(drawn[0].glow == 2.0F);
    CHECK(near(drawn[0].transform.direction({0.0F, 1.0F, 0.0F}), {0.0F, 0.0F, -1.0F}));
    const auto& made = *scene.renderer->models().at(drawn[0].model);
    CHECK(made.materials[0].base_color[0] == 0.0F);
    // It reddens and thins out from its foot to its point.
    for (const ge::app::ModelVertex& vertex : made.vertices) {
        CHECK((vertex.color[1] == 255U) == (vertex.position.y < -0.3F));
        CHECK((vertex.color[3] == 102U) == (vertex.position.y == 0.5F));
    }
    // Every face looks outward: the volume they close is a positive one.
    float volume = 0.0F;
    for (std::size_t i = 0; i + 2U < made.indices.size(); i += 3U) {
        const auto corner = [&made, i](std::size_t which) {
            return made.vertices[made.indices[i + which]].position;
        };
        const float part = ge::dot(corner(0U), ge::cross(corner(1U), corner(2U))) / 6.0F;
        CHECK(part > -1e-4F);
        volume += part;
    }
    CHECK(volume > 0.03F);
}

TEST_CASE("particles3d: gather draws particles in to the line through their emitter") {
    Scene scene;
    Emitter embers = plain();
    embers.burst = 1U;
    embers.offset_x = 2.0F;
    embers.gather = 5.0F;
    scene.spawn(embers);
    const float first = place(scene.after(1).at(0)).x;
    const float later = place(scene.after(5).at(0)).x;
    CHECK(first <= 2.0F);
    CHECK(later > 0.0F);
    CHECK(later < first * 0.5F);
    CHECK(place(scene.after(1).at(0)).y > 0.0F);
}

TEST_CASE("particles3d: a budget caps a pool, reach leaves out what is far") {
    Scene scene;
    Emitter burst = plain();
    burst.burst = 10U;
    burst.pool = 1U;
    scene.spawn(burst);
    scene.spawn(burst);
    burst.pool = 0U;
    scene.spawn(burst);
    const ge::ecs::Entity cap = scene.app.world().spawn();
    CHECK(scene.app.world().insert(cap, particles3d::Budget{1U, 12U}));
    CHECK(scene.after(1).size() == 22U);

    Scene far;
    burst.reach = 20.0F;
    far.spawn(burst, {0.0F, 0.0F, -30.0F});
    far.spawn(burst, {0.0F, 0.0F, -5.0F});
    far.app.world().insert_resource(ge::app::View3D{});
    CHECK(far.after(1).size() == 10U);
}

TEST_CASE("particles3d: hidden is not drawn, disabled lets out none, another scene has none") {
    Scene scene;
    Emitter steady = plain();
    steady.rate = 10.0F;
    const ge::ecs::Entity entity = scene.spawn(steady);
    CHECK(scene.after(2).size() == 2U);
    CHECK(scene.app.world().insert(entity, transform2d::Hidden{}));
    CHECK(scene.after(1).empty());
    CHECK(scene.app.world().remove<transform2d::Hidden>(entity));
    CHECK(scene.app.world().insert(entity, transform2d::Disabled{}));
    CHECK(scene.after(4).size() == 3U);
    scene.app.world().insert_resource(ge::app::CurrentScene{1U});
    CHECK(scene.after(1).empty());
}

TEST_CASE("particles3d: nothing of it is in the fingerprint of the world, and runs are alike") {
    const auto run = [] {
        Scene scene;
        Emitter wild;
        wild.rate = 50.0F;
        wild.spread = 360.0F;
        wild.wander = 2.0F;
        wild.spin = 200.0F;
        wild.blink = 0.7F;
        scene.spawn(wild);
        return scene.after(20);
    };
    const auto first = run();
    CHECK(!first.empty());
    CHECK(first == run());
}
