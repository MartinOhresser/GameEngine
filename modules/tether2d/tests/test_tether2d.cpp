#include "ge/app/app.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/tether2d/tether2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>

namespace {

namespace tether2d = ge::mod::tether2d;
namespace collision2d = ge::mod::collision2d;
namespace transform2d = ge::mod::transform2d;
using ge::ecs::Entity;

constexpr std::uint32_t thing_layer = 1U << 1U;

struct Scene {
    ge::app::App app;
    Entity bond;

    Scene() {
        transform2d::install(app);
        collision2d::install(app);
        ge::mod::sprite2d::install(app);
        ge::mod::tag::install(app);
        tether2d::install(app);
        CHECK(app.module_problems().empty());
        bond = app.world().spawn();
        CHECK(app.world().insert(bond, tether2d::Tether{}));
    }

    Entity thing(float x, float y, bool moves) {
        const Entity made = app.world().spawn();
        CHECK(app.world().insert(made, transform2d::Position{x, y}));
        collision2d::Collider collider;
        collider.width = 20.0F;
        collider.height = 20.0F;
        collider.layer = thing_layer;
        CHECK(app.world().insert(made, collider));
        if (moves) {
            CHECK(app.world().insert(made, transform2d::Velocity{}));
        }
        return made;
    }

    void link(Entity a, Entity b, float length) {
        auto* tether = app.world().get<tether2d::Tether>(bond);
        tether->a = a.to_link();
        tether->b = b.to_link();
        tether->length = length;
    }

    tether2d::Tether& tether() { return *app.world().get<tether2d::Tether>(bond); }
};

} // namespace

TEST_CASE("tether2d: a linker takes two things where it points, one after the other") {
    Scene scene;
    const Entity first = scene.thing(0.0F, 0.0F, false);
    const Entity second = scene.thing(300.0F, 0.0F, true);
    scene.thing(1000.0F, 0.0F, false); // (out of reach)
    // The tag of the Tether, for the linker to find it.
    // (tag::Tag holds an index in the game's tag list; the test sets it by hand.)
    ge::mod::tag::Tag named;
    named.tag = 0U;
    CHECK(scene.app.world().insert(scene.bond, named));
    tether2d::Linker made;
    made.tether = 0U;
    made.layers = thing_layer;
    made.reach = 50.0F;
    const Entity tool = scene.app.world().spawn();
    CHECK(scene.app.world().insert(tool, transform2d::Position{10.0F, 5.0F}));
    CHECK(scene.app.world().insert(tool, made));
    scene.app.run_frames(1); // works from the start: takes the first
    CHECK(scene.app.world().get<tether2d::Linker>(tool)->picked == 1U);
    CHECK(!scene.tether().holds);
    CHECK(scene.app.world().insert(tool, transform2d::Disabled{}));
    scene.app.world().get<transform2d::Position>(tool)->x = 290.0F;
    scene.app.run_frames(1);
    CHECK(scene.app.world().remove<transform2d::Disabled>(tool));
    scene.app.run_frames(1); // starts again: takes the second, and links them
    CHECK(scene.tether().holds);
    CHECK(scene.tether().a == first.to_link());
    CHECK(scene.tether().b == second.to_link());
    CHECK(std::abs(scene.tether().length - 300.0F) < 0.5F);
    CHECK(scene.app.world().get<tether2d::Linker>(tool)->made == 1U);
}

TEST_CASE("tether2d: what moves is held within the length of its link") {
    Scene scene;
    const Entity anchor = scene.thing(0.0F, 0.0F, false);
    const Entity weight = scene.thing(0.0F, 100.0F, true);
    scene.link(anchor, weight, 100.0F);
    scene.tether().stiffness = 1.0F;
    for (int tick = 0; tick < 60; tick += 1) {
        scene.app.world().get<transform2d::Velocity>(weight)->y += 20.0F; // (it falls)
        scene.app.run_frames(1);
    }
    const auto* at = scene.app.world().get<transform2d::Position>(weight);
    CHECK(std::abs(at->y - 100.0F) < 15.0F);
    CHECK(scene.tether().holds);
    CHECK(std::abs(scene.app.world().get<transform2d::Position>(anchor)->y) < 0.01F);
}

TEST_CASE("tether2d: a link pulled too far breaks") {
    Scene scene;
    const Entity a = scene.thing(0.0F, 0.0F, false);
    const Entity b = scene.thing(100.0F, 0.0F, false);
    scene.link(a, b, 100.0F);
    scene.tether().breaks = 50.0F;
    scene.app.run_frames(1);
    CHECK(scene.tether().holds);
    scene.app.world().get<transform2d::Position>(b)->x = 200.0F;
    scene.app.run_frames(1);
    CHECK(!scene.tether().holds);
    CHECK(scene.tether().broken == 1U);
    CHECK(scene.tether().a == 0U);
}

TEST_CASE("tether2d: a linker never takes what a shield holds") {
    Scene scene;
    const Entity kept = scene.thing(0.0F, 0.0F, false);
    const Entity bubble = scene.app.world().spawn();
    CHECK(scene.app.world().insert(bubble, transform2d::Position{0.0F, 0.0F}));
    collision2d::Shape disc;
    disc.on = true;
    disc.round = true;
    disc.radius = 40.0F;
    disc.layer = 1U << 4U;
    CHECK(scene.app.world().insert(bubble, disc));
    ge::mod::tag::Tag named;
    named.tag = 0U;
    CHECK(scene.app.world().insert(scene.bond, named));
    tether2d::Linker made;
    made.tether = 0U;
    made.layers = thing_layer;
    made.reach = 50.0F;
    made.shields = 1U << 4U;
    const Entity tool = scene.app.world().spawn();
    CHECK(scene.app.world().insert(tool, transform2d::Position{10.0F, 5.0F}));
    CHECK(scene.app.world().insert(tool, made));
    scene.app.run_frames(1);
    CHECK(scene.app.world().get<tether2d::Linker>(tool)->picked == 0U);
    CHECK(scene.app.world().is_alive(kept));
}
