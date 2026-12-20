#include "ge/app/app.hpp"
#include "ge/app/render.hpp"
#include "ge/mod/beam2d/beam2d.gen.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/terrain2d/terrain2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <memory>

namespace {

namespace beam2d = ge::mod::beam2d;
namespace collision2d = ge::mod::collision2d;
namespace terrain2d = ge::mod::terrain2d;
namespace transform2d = ge::mod::transform2d;
using ge::ecs::Entity;

constexpr std::uint32_t wall_layer = 1U << 1U;
constexpr std::uint32_t mirror_layer = 1U << 2U;
constexpr std::uint32_t void_layer = 1U << 3U;
constexpr std::uint32_t ground_layer = 1U << 4U;

struct Scene {
    ge::app::App app;
    Entity ray;

    Scene() {
        transform2d::install(app);
        collision2d::install(app);
        ge::mod::sprite2d::install(app);
        ge::mod::tag::install(app);
        terrain2d::install(app);
        beam2d::install(app);
        CHECK(app.module_problems().empty());
        beam2d::Beam beam;
        beam.range = 500.0F;
        beam.mirrors = mirror_layer;
        beam.voids = void_layer;
        beam.stops = wall_layer;
        beam.ground = ground_layer;
        beam.heat = 6.0F; // (a tenth a tick)
        ray = app.world().spawn();
        CHECK(app.world().insert(ray, transform2d::Position{0.0F, 0.0F}));
        CHECK(app.world().insert(ray, beam));
    }

    Entity box(float x, float y, std::uint32_t layer) {
        const Entity made = app.world().spawn();
        CHECK(app.world().insert(made, transform2d::Position{x, y}));
        collision2d::Collider collider;
        collider.width = 20.0F;
        collider.height = 20.0F;
        collider.layer = layer;
        CHECK(app.world().insert(made, collider));
        return made;
    }

    Entity heated(float x, float y, float melts) {
        const Entity made = box(x, y, wall_layer);
        beam2d::Heat heat;
        heat.melts = melts;
        CHECK(app.world().insert(made, heat));
        return made;
    }

    void mirror(float x, float y, float end_x, float end_y) {
        const Entity made = app.world().spawn();
        CHECK(app.world().insert(made, transform2d::Position{x, y}));
        collision2d::Shape shape;
        shape.on = true;
        shape.round = false;
        shape.end_x = end_x;
        shape.end_y = end_y;
        shape.layer = mirror_layer;
        CHECK(app.world().insert(made, shape));
    }

    [[nodiscard]] const beam2d::Beam& beam() { return *app.world().get<beam2d::Beam>(ray); }
};

bool near(float a, float b) {
    return std::abs(a - b) < 0.5F;
}

} // namespace

TEST_CASE("beam2d: a beam goes its range, and stops on what it hits, heating it") {
    Scene scene;
    scene.app.run_frames(1);
    CHECK(near(scene.beam().end_x, 500.0F));
    CHECK(!scene.beam().hit);
    const Entity wall = scene.heated(200.0F, 0.0F, 0.0F);
    scene.box(150.0F, 50.0F, wall_layer); // (off its way)
    scene.app.run_frames(5);
    CHECK(near(scene.beam().end_x, 190.0F));
    CHECK(scene.beam().hit);
    CHECK(near(scene.beam().length, 190.0F));
    CHECK(std::abs(scene.app.world().get<beam2d::Heat>(wall)->amount - 0.5F) < 0.01F);
}

TEST_CASE("beam2d: it bounces off a mirror, at most bounces times") {
    Scene scene;
    // A slanted mirror at x 100 sends it down; another under it sends it right again.
    scene.mirror(90.0F, -10.0F, 110.0F, 10.0F);
    scene.mirror(90.0F, 190.0F, 110.0F, 210.0F);
    scene.app.run_frames(1);
    CHECK(scene.beam().bounced == 2U);
    CHECK(near(scene.beam().length, 500.0F));
    CHECK(near(scene.beam().end_x, 300.0F));
    CHECK(near(scene.beam().end_y, 200.0F));
    scene.app.world().get<beam2d::Beam>(scene.ray)->bounces = 1U;
    scene.app.run_frames(1);
    CHECK(scene.beam().bounced == 1U);
    CHECK(near(scene.beam().end_x, 100.0F)); // stopped where it would have bounced again
    CHECK(near(scene.beam().end_y, 200.0F));
}

TEST_CASE("beam2d: it bounces inside a bubble, and off one from outside") {
    Scene scene;
    const Entity bubble = scene.app.world().spawn();
    CHECK(scene.app.world().insert(bubble, transform2d::Position{0.0F, 0.0F}));
    collision2d::Shape shape;
    shape.on = true;
    shape.round = true;
    shape.radius = 100.0F;
    shape.layer = mirror_layer;
    CHECK(scene.app.world().insert(bubble, shape));
    scene.app.world().get<beam2d::Beam>(scene.ray)->bounces = 1U;
    scene.app.run_frames(1);
    // From its middle: out to its wall, back to the other side, and stopped there.
    CHECK(scene.beam().bounced == 1U);
    CHECK(near(scene.beam().end_x, -100.0F));
    scene.app.world().get<transform2d::Position>(bubble)->x = 300.0F;
    scene.app.run_frames(1);
    CHECK(near(scene.beam().end_x, -100.0F)); // off its near side at 200, back past where it left
    CHECK(scene.beam().bounced == 1U);
}

TEST_CASE("beam2d: it vanishes into a void, and stops on the ground") {
    Scene scene;
    scene.box(300.0F, 0.0F, void_layer);
    scene.app.run_frames(1);
    CHECK(scene.beam().vanished);
    CHECK(!scene.beam().hit);
    CHECK(near(scene.beam().end_x, 290.0F));
    const Entity ground = scene.app.world().spawn();
    CHECK(scene.app.world().insert(ground, transform2d::Position{100.0F, -50.0F}));
    terrain2d::Terrain terrain;
    terrain.columns = 10U;
    terrain.rows = 10U;
    terrain.cell = 10.0F;
    terrain.filled = true;
    terrain.layer = ground_layer;
    CHECK(scene.app.world().insert(ground, terrain));
    scene.app.run_frames(2);
    CHECK(scene.beam().hit);
    CHECK(!scene.beam().vanished);
    CHECK(std::abs(scene.beam().end_x - 100.0F) <= 5.0F);
}

TEST_CASE("beam2d: what melts goes, and a blast sets off what is near it") {
    Scene scene;
    const Entity wall = scene.heated(100.0F, 0.0F, 1.0F);
    scene.app.run_frames(12);
    CHECK(!scene.app.world().is_alive(wall));
    CHECK(near(scene.beam().end_x, 500.0F));
    // A blast at 0: what is 50 away gets half its heat, what is past its radius nothing.
    const Entity near_one = scene.heated(50.0F, 300.0F, 0.0F);
    const Entity far_one = scene.heated(200.0F, 300.0F, 0.0F);
    const Entity blast = scene.app.world().spawn();
    CHECK(scene.app.world().insert(blast, transform2d::Position{0.0F, 300.0F}));
    beam2d::Blast made;
    made.radius = 100.0F;
    made.heat = 2.0F;
    CHECK(scene.app.world().insert(blast, made));
    scene.app.run_frames(3);
    CHECK(std::abs(scene.app.world().get<beam2d::Heat>(near_one)->amount - 1.0F) < 0.01F);
    CHECK(scene.app.world().get<beam2d::Heat>(far_one)->amount == 0.0F);
    CHECK(scene.app.world().get<beam2d::Blast>(blast)->done);
}

TEST_CASE("beam2d: a disabled beam is nothing") {
    Scene scene;
    CHECK(scene.app.world().insert(scene.ray, transform2d::Disabled{}));
    scene.app.run_frames(1);
    CHECK(scene.beam().length == 0.0F);
    CHECK(!scene.beam().hit);
}

namespace {

constexpr std::uint32_t red = 1U << 0U;
constexpr std::uint32_t green = 1U << 1U;
constexpr std::uint32_t blue = 1U << 2U;

/// A second ray, that comes down on (200, 0) from above.
Entity second_ray(Scene& scene, std::uint32_t kinds) {
    beam2d::Beam beam = scene.beam();
    beam.angle = 90.0F;
    beam.kinds = kinds;
    const Entity made = scene.app.world().spawn();
    CHECK(scene.app.world().insert(made, transform2d::Position{200.0F, -100.0F}));
    CHECK(scene.app.world().insert(made, beam));
    return made;
}

/// A thing at (200, 0) that takes red and green; its heat after a few ticks of a ray of kinds,
/// and of a second one when second is not empty.
float heat_of(bool all, bool only, std::uint32_t kinds, std::uint32_t second) {
    Scene scene;
    scene.app.world().get<beam2d::Beam>(scene.ray)->kinds = kinds;
    const Entity thing = scene.heated(200.0F, 0.0F, 0.0F);
    auto* heat = scene.app.world().get<beam2d::Heat>(thing);
    heat->takes = red | green;
    heat->all = all;
    heat->only = only;
    heat->max = 0.3F;
    heat->hot_at = 0.3F;
    if (second != 0U) {
        static_cast<void>(second_ray(scene, second));
    }
    scene.app.run_frames(5);
    heat = scene.app.world().get<beam2d::Heat>(thing);
    CHECK(heat->kinds == (kinds | second));
    CHECK(heat->hot == (heat->amount >= 0.3F));
    return heat->amount;
}

} // namespace

TEST_CASE("beam2d: a thing is heated only by the kinds of ray it takes, up to its max") {
    CHECK(std::abs(heat_of(false, false, red, 0U) - 0.3F) < 0.001F);
    CHECK(heat_of(false, false, blue, 0U) == 0.0F);
    CHECK(heat_of(false, false, red | blue, 0U) > 0.0F);
}

TEST_CASE("beam2d: with all it takes every kind together, with only nothing else") {
    CHECK(heat_of(true, false, red, 0U) == 0.0F);
    CHECK(heat_of(true, false, red, green) > 0.0F);
    CHECK(heat_of(true, true, red | green, 0U) > 0.0F);
    CHECK(heat_of(true, true, red | green | blue, 0U) == 0.0F);
    CHECK(heat_of(false, true, red, blue) == 0.0F);
}

TEST_CASE("beam2d: a thing cools, and is no longer hot") {
    Scene scene;
    const Entity thing = scene.heated(200.0F, 0.0F, 0.0F);
    auto* heat = scene.app.world().get<beam2d::Heat>(thing);
    heat->max = 1.0F;
    heat->hot_at = 0.5F;
    heat->cool = 3.0F;
    scene.app.run_frames(30);
    CHECK(scene.app.world().get<beam2d::Heat>(thing)->hot);
    scene.app.world().get<beam2d::Beam>(scene.ray)->on = false;
    scene.app.run_frames(15);
    CHECK(scene.beam().length == 0.0F);
    CHECK(!scene.app.world().get<beam2d::Heat>(thing)->hot);
    CHECK(scene.app.world().get<beam2d::Heat>(thing)->kinds == 0U);
}

TEST_CASE("beam2d: a ray goes through glass, which keeps part of its kinds") {
    Scene scene;
    scene.app.world().get<beam2d::Beam>(scene.ray)->kinds = red | green;
    const Entity glass = scene.box(100.0F, 0.0F, wall_layer);
    CHECK(scene.app.world().insert(glass, beam2d::Filter{red | blue, 0xFF00FFFFU}));
    const Entity thing = scene.heated(200.0F, 0.0F, 0.0F);
    scene.app.run_frames(2);
    CHECK(near(scene.beam().end_x, 190.0F));
    CHECK(scene.app.world().get<beam2d::Heat>(thing)->kinds == red);
    // Nothing of the ray is left: it stops on the glass.
    scene.app.world().get<beam2d::Filter>(glass)->lets = blue;
    scene.app.run_frames(2);
    CHECK(near(scene.beam().end_x, 90.0F));
    CHECK(scene.app.world().get<beam2d::Heat>(thing)->kinds == 0U);
}

TEST_CASE("beam2d: a mirror that turns sends the ray elsewhere, and lets it pass edge on") {
    Scene scene;
    const Entity mirror = scene.app.world().spawn();
    CHECK(scene.app.world().insert(mirror, transform2d::Position{100.0F, 0.0F}));
    CHECK(scene.app.world().insert(mirror, transform2d::Rotation{45.0F}));
    collision2d::Shape shape;
    shape.on = true;
    shape.round = false;
    shape.local = true;
    shape.start_x = -20.0F;
    shape.end_x = 20.0F;
    shape.layer = mirror_layer;
    CHECK(scene.app.world().insert(mirror, shape));
    const auto turn_to = [&](float angle) {
        scene.app.world().get<transform2d::Rotation>(mirror)->angle = angle;
        scene.app.run_frames(1);
    };
    turn_to(45.0F);
    CHECK(near(scene.beam().end_x, 100.0F));
    CHECK(near(scene.beam().end_y, 400.0F));
    turn_to(135.0F);
    CHECK(near(scene.beam().end_y, -400.0F));
    turn_to(90.0F);
    CHECK(near(scene.beam().end_x, -300.0F));
    turn_to(180.0F);
    CHECK(near(scene.beam().end_x, 500.0F));
    CHECK(scene.beam().bounced == 0U);
}

TEST_CASE("beam2d: a ray sent back to its own entity stops there, without heating it") {
    Scene scene;
    collision2d::Collider box;
    box.width = 20.0F;
    box.height = 20.0F;
    box.layer = wall_layer;
    CHECK(scene.app.world().insert(scene.ray, box));
    CHECK(scene.app.world().insert(scene.ray, beam2d::Heat{}));
    scene.mirror(100.0F, -10.0F, 100.0F, 10.0F);
    scene.app.run_frames(1);
    CHECK(scene.beam().bounced == 1U);
    CHECK(near(scene.beam().end_x, 10.0F));
    CHECK(scene.app.world().get<beam2d::Heat>(scene.ray)->amount <= 0.0F);
}

TEST_CASE("beam2d: a ray is drawn stretch by stretch, with its core, its glints and its flare") {
    Scene scene;
    const auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    scene.app.world().insert_resource(ge::app::RenderBackend{renderer});
    auto* beam = scene.app.world().get<beam2d::Beam>(scene.ray);
    beam->atlas = 0U;
    beam->white_core = 0.5F;
    beam->light = 60.0F;
    beam->glint = 20.0F;
    beam->flare = 30.0F;
    scene.mirror(90.0F, -10.0F, 110.0F, 10.0F);
    scene.app.run_frames(1);
    std::size_t sprites = 0U;
    std::size_t glows = 0U;
    std::size_t lights = 0U;
    for (const auto& command : renderer->commands()) {
        sprites += command.what == "sprite" ? 1U : 0U;
        glows += command.what == "glow" ? 1U : 0U;
        lights += command.light ? 1U : 0U;
    }
    CHECK(sprites == 6U); // (two stretches, each a ray, its core and its light)
    CHECK(lights == 2U);
    CHECK(glows == 2U);
}
