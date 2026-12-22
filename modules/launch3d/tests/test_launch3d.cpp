#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/launch3d/launch3d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>
#include <map>
#include <string>

namespace {

namespace collision3d = ge::mod::collision3d;
namespace launch3d = ge::mod::launch3d;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

constexpr std::uint32_t hand_tag = 0;
constexpr std::uint32_t eye_tag = 1;

/// A hand 2 above the ground that looks towards -Z, and what it throws, over a surface at 0.
struct Scene {
    ge::app::App app;
    ge::ecs::Entity hand;
    ge::ecs::Entity thing;
    std::map<std::string, int> heard;

    Scene() {
        tag::install(app);
        transform2d::install(app);
        transform3d::install(app);
        collision3d::install(app);
        launch3d::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(
            ge::app::ActionNames{{"throw", "back", "thrown", "landed", "surface", "held"}});
        add_hand();
        thing = app.world().spawn();
        CHECK(app.world().insert(thing, transform3d::Position{}));
        CHECK(app.world().insert(thing, transform3d::Velocity{}));
        CHECK(app.world().insert(thing, collision3d::Sphere{0.1F}));
        CHECK(app.world().insert(thing, collision3d::Contacts{}));
        launch3d::Thrown item;
        item.action = 0;
        item.back = 1;
        item.from = hand_tag;
        item.surface = 0.0F;
        item.thrown_action = 2;
        item.landed_action = 3;
        item.surface_action = 4;
        item.held_action = 5;
        CHECK(app.world().insert(thing, item));
    }

    void add_hand() {
        hand = app.world().spawn();
        CHECK(app.world().insert(hand, tag::Tag{hand_tag}));
        CHECK(app.world().insert(hand, transform3d::Position{0.0F, 2.0F, 0.0F}));
    }

    [[nodiscard]] launch3d::Thrown& item() { return *app.world().get<launch3d::Thrown>(thing); }
    [[nodiscard]] transform3d::Position& at() {
        return *app.world().get<transform3d::Position>(thing);
    }

    void run(int ticks) {
        for (int i = 0; i < ticks; ++i) {
            app.run_frames(1);
            const auto* actions = app.world().resource<ge::app::Actions>();
            for (const char* name : {"thrown", "landed", "surface", "held"}) {
                heard[name] += actions->pressed(name) ? 1 : 0;
            }
        }
    }

    void tap(const char* action) {
        app.world().resource<ge::app::Actions>()->raise(action);
        run(1);
    }

    /// Throws with this power; how far it comes to rest. It is then called back.
    float distance_at(float power) {
        item().power = power;
        tap("throw");
        run(200);
        CHECK(item().state == 3U);
        const float distance = item().distance;
        tap("back");
        run(200);
        CHECK(item().state == 0U);
        return distance;
    }

    ge::ecs::Entity eye(float yaw) {
        const auto entity = app.world().spawn();
        CHECK(app.world().insert(entity, tag::Tag{eye_tag}));
        CHECK(app.world().insert(entity, transform3d::Position{}));
        CHECK(app.world().insert(entity, transform3d::Rotation{yaw, 0.0F, 0.0F}));
        item().aim = eye_tag;
        return entity;
    }
};

} // namespace

TEST_CASE("launch3d: held, it follows the hand; thrown, it flies ahead and stops at the surface") {
    Scene scene;
    scene.app.world().get<transform3d::Position>(scene.hand)->x = 3.0F;
    scene.run(1);
    CHECK(scene.at().x == 3.0F);
    CHECK(scene.at().y == 2.0F);
    scene.item().lift = 0.0F;
    scene.item().power = 0.5F; // 8.5 units a second
    scene.tap("throw");
    CHECK(scene.item().state == 1U);
    scene.run(90);
    CHECK(scene.item().state == 3U);
    CHECK(scene.at().y == 0.0F);
    CHECK(scene.at().x == 3.0F);
    // It falls 2 units: sqrt(2 x 2 / 9.81) = 0.64 s, at 8.5 a second.
    CHECK(std::abs(scene.at().z + 5.4F) < 0.25F);
    CHECK(std::abs(scene.item().distance - std::abs(scene.at().z)) < 1e-4F);
    CHECK(scene.heard["thrown"] == 1);
    CHECK(scene.heard["surface"] == 1);
    CHECK(scene.heard["landed"] == 0);
    CHECK(scene.item().throws == 1U);
}

TEST_CASE("launch3d: more power goes further, no further than its reach") {
    Scene scene;
    const float near = scene.distance_at(0.0F);
    CHECK(scene.distance_at(1.0F) > near + 5.0F);
    scene.item().reach = 6.0F;
    CHECK(std::abs(scene.distance_at(1.0F) - 6.0F) < 1e-3F);
}

TEST_CASE("launch3d: a solid stops it before the surface under it") {
    Scene scene;
    const auto jetty = scene.app.world().spawn(); // its top at 1
    CHECK(scene.app.world().insert(jetty, transform3d::Position{0.0F, 0.5F, -5.0F}));
    CHECK(scene.app.world().insert(jetty, collision3d::Box{4.0F, 1.0F, 9.0F}));
    CHECK(scene.app.world().insert(jetty, collision3d::Solid{}));
    scene.item().lift = 0.0F;
    scene.item().power = 0.2F;
    scene.tap("throw");
    scene.run(120);
    CHECK(scene.item().state == 2U);
    CHECK(std::abs(scene.at().y - 1.1F) < 0.02F);
    CHECK(scene.heard["landed"] == 1);
    CHECK(scene.heard["surface"] == 0);
}

TEST_CASE("launch3d: it goes where the eye looks, and never backwards for being raised") {
    Scene scene;
    const auto eye = scene.eye(90.0F); // towards -X
    scene.tap("throw");
    scene.run(200);
    CHECK(scene.at().x < -5.0F);
    CHECK(std::abs(scene.at().z) < 1e-2F);
    scene.tap("back");
    scene.run(300);
    scene.app.world().get<transform3d::Rotation>(eye)->pitch = 85.0F;
    scene.tap("throw");
    scene.run(5);
    CHECK(scene.at().y > 2.5F);
    CHECK(std::abs(scene.at().x) < 1e-3F);
}

TEST_CASE("launch3d: at rest it is drawn in and dipped, then comes back and is held again") {
    Scene scene;
    scene.tap("throw");
    scene.run(200);
    const float far = scene.item().distance;
    scene.item().drawn = 0.5F;
    scene.item().dip = 0.2F;
    scene.run(1);
    CHECK(std::abs(scene.item().distance - (far / 2.0F)) < 1e-3F);
    CHECK(std::abs(scene.at().y + 0.2F) < 1e-4F);
    scene.tap("back");
    CHECK(scene.item().state == 4U);
    scene.run(2);
    CHECK(scene.at().y > -0.2F);
    scene.run(200);
    CHECK(scene.item().state == 0U);
    CHECK(scene.heard["held"] == 1);
    CHECK(scene.at().y == 2.0F);
}

TEST_CASE("launch3d: a flight too long comes back by itself, a Disabled one is not thrown") {
    Scene scene;
    scene.item().surface = -100000.0F;
    scene.item().flight_max = 0.5F;
    scene.tap("throw");
    scene.run(28);
    CHECK(scene.item().state == 1U);
    scene.run(200);
    CHECK(scene.item().state == 0U);
    CHECK(scene.heard["held"] == 1);
    CHECK(scene.app.world().insert(scene.thing, transform2d::Disabled{}));
    scene.tap("throw");
    CHECK(scene.item().state == 0U);
}

TEST_CASE("launch3d: with no hand to come back to, it stays where it is") {
    Scene scene;
    scene.item().from = 9;
    scene.at() = transform3d::Position{1.0F, 1.0F, 1.0F};
    scene.item().drag = 0.5F;
    scene.tap("throw");
    scene.run(3);
    CHECK(scene.at().z < 1.0F);
    scene.tap("back");
    scene.run(2);
    CHECK(scene.item().state == 0U);
    CHECK(scene.item().distance == 0.0F);
}
