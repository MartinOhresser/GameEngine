#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/core/height_field.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/boat3d/boat3d.gen.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/ground.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"
#include "ge/mod/water3d/water3d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <map>
#include <memory>
#include <string>
#include <vector>

namespace {

namespace boat3d = ge::mod::boat3d;
namespace collision3d = ge::mod::collision3d;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;
namespace water3d = ge::mod::water3d;

/// A boat on a calm sea without an end, that looks towards -Z.
struct Scene {
    ge::app::App app;
    ge::ecs::Entity boat;
    std::map<std::string, int> heard;

    Scene() {
        tag::install(app);
        transform2d::install(app);
        transform3d::install(app);
        collision3d::install(app);
        water3d::install(app);
        boat3d::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(
            ge::app::ActionNames{{"stroke", "aground", "bump", "splash", "beat", "limit"}});
        const ge::ecs::Entity sea = app.world().spawn();
        water3d::Water water;
        water.swell = 0.0F;
        CHECK(app.world().insert(sea, water));
        CHECK(app.world().insert(sea, transform3d::Position{}));
        boat = app.world().spawn();
        CHECK(app.world().insert(boat, transform3d::Position{}));
        water3d::Floats floats;
        floats.draft = 0.3F;
        CHECK(app.world().insert(boat, floats));
        boat3d::Hull hull;
        hull.aground_action = 1;
        hull.bump_action = 2;
        CHECK(app.world().insert(boat, hull));
        run(1);
    }

    void give_oars() {
        boat3d::Oars oars;
        oars.action = 0;
        oars.stroke_action = 3;
        oars.beat_action = 4;
        CHECK(app.world().insert(boat, oars));
    }

    template <typename C>
    [[nodiscard]] C& of(ge::ecs::Entity entity) {
        return *app.world().get<C>(entity);
    }
    [[nodiscard]] boat3d::Hull& hull() { return of<boat3d::Hull>(boat); }
    [[nodiscard]] boat3d::Oars& oars() { return of<boat3d::Oars>(boat); }
    [[nodiscard]] transform3d::Position& at() { return of<transform3d::Position>(boat); }
    [[nodiscard]] float yaw() { return of<transform3d::Rotation>(boat).yaw; }

    void hold(float x, float y) {
        auto& actions = *app.world().resource<ge::app::Actions>();
        actions.set("move_x", x);
        actions.set("move_y", y);
    }

    void run(int ticks) {
        for (int i = 0; i < ticks; ++i) {
            app.run_frames(1);
            const auto* actions = app.world().resource<ge::app::Actions>();
            for (const char* name : {"aground", "bump", "splash", "beat", "limit"}) {
                heard[name] += actions->pressed(name) ? 1 : 0;
            }
        }
    }

    /// How fast it goes on the whole over `ticks`.
    float pace(int ticks) {
        const transform3d::Position from = at();
        run(ticks);
        return std::hypot(at().x - from.x, at().z - from.z) / (static_cast<float>(ticks) / 60.0F);
    }

    /// A ground whose height goes from `far` at z = -40 to `near` at z = 40.
    void slope(float far, float near) {
        ge::mod::transform3d::Ground ground;
        ground.reliefs.push_back(
            {app.world().spawn(),
             std::make_shared<const ge::HeightField>(-40.0F, -40.0F, 80.0F, 2U, 2U,
                                                     std::vector<float>{far, far, near, near})});
        app.world().insert_resource(std::move(ground));
    }
};

} // namespace

TEST_CASE("boat3d: held, the oars take the hull ahead, and it glides on once they rest") {
    Scene scene;
    scene.give_oars();
    scene.hold(0.0F, -1.0F);
    scene.run(480);
    const float pace = scene.pace(96 * 4);
    CHECK(pace > 1.4F && pace < 1.8F);
    CHECK(std::abs(scene.at().x) < 0.01F && scene.at().z < -10.0F);
    CHECK(std::abs(scene.yaw()) < 0.01F);
    CHECK(scene.oars().combo == 0);
    CHECK(scene.heard["splash"] == 9 || scene.heard["splash"] == 10);
    scene.hold(0.0F, 0.0F);
    scene.run(96); // the stroke that was begun is finished
    const float let_go = scene.hull().speed;
    scene.run(60);
    CHECK(scene.hull().speed > let_go * 0.5F && scene.hull().speed < let_go * 0.8F);
    CHECK(scene.oars().left == 0.0F && scene.oars().left_dip == 0.0F);
    scene.run(600);
    CHECK(scene.hull().speed < 0.05F);
}

TEST_CASE("boat3d: pressed in rhythm it goes faster, out of rhythm it does not") {
    Scene scene;
    scene.give_oars();
    scene.hold(0.0F, -1.0F);
    const auto press = [&scene] {
        scene.app.world().resource<ge::app::Actions>()->raise("stroke");
    };
    scene.run(10);
    // A little early, then a little late.
    for (int i = 0; i < 6; ++i) {
        while (scene.oars().time < 1.5F) {
            scene.run(1);
        }
        press();
        scene.run(20);
        while (scene.oars().time < 1.3F) {
            scene.run(1);
        }
        while (scene.oars().time > 0.5F) {
            scene.run(1);
        }
        scene.run(6);
        press();
        scene.run(20);
    }
    CHECK(scene.oars().combo == 3);
    CHECK(scene.heard["beat"] >= 11);
    const float fast = scene.hull().speed;
    CHECK(fast > 2.0F && fast < 3.2F);
    // Hit without counting: nothing comes of it.
    for (int i = 0; i < 60; ++i) {
        press();
        scene.run(7);
        CHECK(i < 30 || scene.oars().combo == 0);
    }
    CHECK(scene.hull().speed < fast * 0.9F);
}

TEST_CASE("boat3d: it turns with the oar on the outside, and on the spot with both") {
    Scene scene;
    scene.give_oars();
    scene.hold(1.0F, -1.0F);
    scene.run(300);
    CHECK(scene.yaw() < -30.0F);
    CHECK(scene.at().x > 0.5F);
    // Its way follows its keel.
    CHECK(std::abs(scene.hull().drift) < 0.4F * scene.hull().speed);
    Scene spot;
    spot.give_oars();
    spot.hold(-1.0F, 0.0F);
    spot.run(240);
    CHECK(spot.yaw() > 40.0F);
    CHECK(std::hypot(spot.at().x, spot.at().z) < 0.3F);
    CHECK(spot.oars().left * spot.oars().right <= 0.0F);
}

TEST_CASE("boat3d: backing takes it astern, less strongly") {
    Scene scene;
    scene.give_oars();
    scene.hold(0.0F, 1.0F);
    scene.run(480);
    const float pace = scene.pace(96 * 4);
    CHECK(scene.at().z > 5.0F);
    CHECK(pace > 0.7F && pace < 1.2F);
}

TEST_CASE("boat3d: a paddle changes sides and keeps nearly straight") {
    Scene scene;
    scene.give_oars();
    scene.oars().paddle = true;
    scene.hold(0.0F, -1.0F);
    float most = 0.0F;
    bool both = false;
    for (int i = 0; i < 600; ++i) {
        scene.run(1);
        most = std::max(most, std::abs(scene.yaw()));
        both = both || (scene.oars().left_dip > 0.5F && scene.oars().right_dip > 0.5F);
    }
    CHECK(!both);
    CHECK(most > 0.1F && most < 12.0F);
    CHECK(scene.at().z < -8.0F);
    scene.hold(1.0F, -1.0F); // to the right: it stays on the left
    scene.run(200);
    CHECK(scene.oars().side == 1.0F);
    CHECK(scene.yaw() < -15.0F);
}

TEST_CASE("boat3d: with no one to row, the oars rest") {
    Scene scene;
    scene.give_oars();
    scene.oars().manned = false;
    scene.hold(0.0F, -1.0F);
    scene.run(120);
    CHECK(scene.oars().strokes == 0U && scene.hull().speed == 0.0F);
}

TEST_CASE("boat3d: it runs aground by the bow, slides along the shore, and backs off") {
    Scene scene;
    scene.slope(2.0F, -6.0F); // the shore, at the draft, near z = -23
    scene.give_oars();
    scene.hold(0.0F, -1.0F);
    scene.run(1500);
    CHECK(scene.hull().aground);
    CHECK(scene.heard["aground"] == 1);
    const float bow = scene.at().z - 2.0F;
    CHECK(bow < -16.5F && bow > -17.6F);
    const float held = scene.at().z;
    scene.run(200);
    CHECK(std::abs(scene.at().z - held) < 0.02F);
    scene.hold(0.0F, 1.0F);
    scene.run(200);
    CHECK(!scene.hull().aground);
    CHECK(scene.at().z > held + 0.5F);
}

TEST_CASE("boat3d: what is under its Position under the surface counts too") {
    Scene scene;
    scene.slope(2.0F, -6.0F);
    scene.of<water3d::Floats>(scene.boat).draft = 0.1F;
    scene.of<water3d::Floats>(scene.boat).offset = -0.4F; // 0.5 in all: 5 further from the shore
    scene.give_oars();
    scene.hold(0.0F, -1.0F);
    scene.run(1500);
    CHECK(scene.hull().aground);
    CHECK(std::abs(scene.at().z - 2.0F + 15.0F) < 0.1F);
}

TEST_CASE("boat3d: a rock stops it, and turns it aside when it is not right ahead") {
    for (const float aside : {0.0F, 0.9F}) {
        Scene scene;
        scene.give_oars();
        const ge::ecs::Entity rock = scene.app.world().spawn();
        CHECK(scene.app.world().insert(rock, transform3d::Position{aside, 0.0F, -12.0F}));
        CHECK(scene.app.world().insert(rock, collision3d::Sphere{1.0F}));
        CHECK(scene.app.world().insert(rock, collision3d::Solid{}));
        scene.hold(0.0F, -1.0F);
        float nearest = 100.0F;
        for (int i = 0; i < 1500; ++i) {
            scene.run(1);
            const float yaw = ge::radians(scene.yaw());
            for (const float along : {-1.2F, 0.0F, 1.2F}) {
                nearest =
                    std::min(nearest, std::hypot(scene.at().x - (std::sin(yaw) * along) - aside,
                                                 scene.at().z - (std::cos(yaw) * along) + 12.0F));
            }
        }
        CHECK(scene.heard["bump"] >= 1);
        CHECK(scene.hull().bump > 0.5F);
        CHECK(nearest > 1.7F);
        if (aside > 0.0F) {
            CHECK(scene.at().z < -13.0F); // it went round
            CHECK(scene.yaw() > 5.0F);
        } else {
            CHECK(scene.at().z > -10.5F);
        }
    }
}

TEST_CASE("boat3d: its own parts do not stop it") {
    Scene scene;
    scene.give_oars();
    auto& world = scene.app.world();
    CHECK(world.insert(scene.boat, collision3d::Box{1.6F, 0.6F, 4.0F}));
    CHECK(world.insert(scene.boat, collision3d::Solid{}));
    const ge::ecs::Entity bench = world.spawn();
    CHECK(world.insert(bench, transform2d::Owner{scene.boat.to_link()}));
    CHECK(world.insert(bench, transform3d::Position{}));
    CHECK(world.insert(bench, transform3d::Attach{}));
    CHECK(world.insert(bench, collision3d::Box{1.0F, 0.2F, 0.4F}));
    CHECK(world.insert(bench, collision3d::Solid{}));
    scene.hold(0.0F, -1.0F);
    scene.run(300);
    CHECK(scene.at().z < -4.0F);
    CHECK(scene.heard["bump"] == 0);
}

TEST_CASE("boat3d: a motor on a part reaches its speed, steers with its way on, and stops alone") {
    Scene scene;
    auto& world = scene.app.world();
    const ge::ecs::Entity engine = world.spawn();
    CHECK(world.insert(engine, transform2d::Owner{scene.boat.to_link()}));
    CHECK(world.insert(engine, boat3d::Motor{}));
    scene.hold(0.0F, -1.0F);
    scene.run(1200);
    CHECK(std::abs(scene.hull().speed - 5.0F) < 0.1F); // 2 over 0.4
    CHECK(scene.of<transform3d::Rotation>(scene.boat).pitch > 1.0F);
    scene.hold(1.0F, -1.0F);
    scene.run(60);
    CHECK(scene.yaw() < -10.0F);
    CHECK(scene.of<transform3d::Rotation>(scene.boat).roll > 0.5F); // out of the turn
    scene.of<boat3d::Motor>(engine).manned = false;
    scene.run(1200);
    CHECK(std::abs(scene.hull().speed) < 0.05F);
}

TEST_CASE("boat3d: past its limit a current brings it back") {
    Scene scene;
    CHECK(scene.app.world().insert(scene.boat, boat3d::Motor{}));
    boat3d::Within within;
    within.radius = 30.0F;
    within.soft = 10.0F;
    within.limit_action = 5;
    CHECK(scene.app.world().insert(scene.boat, within));
    scene.hold(0.0F, -1.0F);
    float furthest = 0.0F;
    for (int i = 0; i < 1800; ++i) {
        scene.run(1);
        furthest = std::max(furthest, std::hypot(scene.at().x, scene.at().z));
    }
    CHECK(furthest > 30.0F && furthest < 42.0F);
    CHECK(scene.heard["limit"] >= 1 && scene.heard["limit"] < 4);
    scene.hold(0.0F, 0.0F);
    scene.run(1200);
    CHECK(std::hypot(scene.at().x, scene.at().z) < 31.0F);
}

TEST_CASE("boat3d: it rides the waves, and a Disabled one stays where it is") {
    Scene scene;
    scene.app.world().each<water3d::Water>(
        [](ge::ecs::Entity /*entity*/, water3d::Water& water) { water.swell = 0.6F; });
    CHECK(scene.app.world().insert(scene.boat, boat3d::Motor{}));
    scene.hold(0.0F, -1.0F);
    float low = 10.0F;
    float high = -10.0F;
    for (int i = 0; i < 600; ++i) {
        scene.run(1);
        low = std::min(low, scene.at().y);
        high = std::max(high, scene.at().y);
    }
    CHECK(high - low > 0.1F);
    CHECK(scene.app.world().insert(scene.boat, transform2d::Disabled{}));
    const float before = scene.at().z;
    scene.run(60);
    CHECK(std::abs(scene.at().z - before) < 0.1F);
}
