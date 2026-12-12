#include "ge/app/app.hpp"
#include "ge/mod/beam2d/beam2d.gen.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/terrain2d/terrain2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>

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
