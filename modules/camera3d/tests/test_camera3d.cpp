#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/lists.hpp"
#include "ge/app/render.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/settings.hpp"
#include "ge/app/viewport.hpp"
#include "ge/mod/camera3d/camera3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace {

namespace camera3d = ge::mod::camera3d;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

ge::app::App game(const std::shared_ptr<ge::app::RecordingRenderer>& renderer) {
    ge::app::App app;
    transform2d::install(app);
    transform3d::install(app);
    camera3d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    app.world().insert_resource(ge::app::RenderBackend{renderer});
    return app;
}

bool near(float a, float b) {
    return std::abs(a - b) < 1e-3F;
}

ge::ecs::Entity camera(ge::app::App& app, const camera3d::Orbit& orbit) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{}));
    CHECK(app.world().insert(entity, camera3d::Camera{}));
    CHECK(app.world().insert(entity, orbit));
    return entity;
}

} // namespace

TEST_CASE("camera3d: an orbit stays behind its target, at its distance and pitch") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game(renderer);
    const ge::ecs::Entity ball = app.world().spawn();
    CHECK(app.world().insert(ball, transform3d::Position{5.0F, 1.0F, 0.0F}));
    CHECK(app.world().insert(ball, camera3d::Target{}));
    camera3d::Orbit orbit;
    orbit.distance = 10.0F;
    orbit.pitch = 0.0F;
    orbit.min_pitch = 0.0F;
    const ge::ecs::Entity eye = camera(app, orbit);
    app.run_frames(1);
    const auto& position = *app.world().get<transform3d::Position>(eye);
    CHECK(near(position.x, 5.0F));
    CHECK(near(position.y, 1.0F));
    CHECK(near(position.z, 10.0F));
    REQUIRE(renderer->view3d().has_value());
    const ge::app::View3D seen = renderer->view3d().value_or(ge::app::View3D{});
    CHECK(near(seen.target.x, 5.0F));
    CHECK(near(seen.eye.z, 10.0F));
    // Looking straight down from 90 degrees.
    app.world().get<camera3d::Orbit>(eye)->pitch = 90.0F;
    app.world().get<camera3d::Orbit>(eye)->max_pitch = 90.0F;
    app.run_frames(1);
    CHECK(near(app.world().get<transform3d::Position>(eye)->y, 11.0F));
}

TEST_CASE("camera3d: an action turns the orbit, and the camera's yaw follows") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game(renderer);
    app.world().insert_resource(ge::app::ActionNames{{"turn"}});
    const ge::ecs::Entity center = app.world().spawn();
    CHECK(app.world().insert(center, camera3d::LookAt{}));
    camera3d::Orbit orbit;
    orbit.yaw_action = 0U;
    orbit.yaw_speed = 90.0F;
    orbit.pitch = 30.0F;
    const ge::ecs::Entity eye = camera(app, orbit);
    CHECK(app.world().insert(eye, camera3d::LookAt{}));
    app.world().resource<ge::app::Actions>()->set("turn", 1.0F);
    app.run_frames(60); // a second at 90 degrees a second
    const auto& turned = *app.world().get<camera3d::Orbit>(eye);
    CHECK(near(turned.yaw, 90.0F));
    const auto& position = *app.world().get<transform3d::Position>(eye);
    CHECK(position.x > 8.0F); // a quarter turn counter-clockwise from +Z is +X
    const auto* rotation = app.world().get<transform3d::Rotation>(eye);
    REQUIRE(rotation != nullptr);
    CHECK(near(rotation->yaw, 90.0F));
    CHECK(near(rotation->pitch, -30.0F));
}

TEST_CASE("camera3d: the pointer is put on the ground, in the units of the 2D plane") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game(renderer);
    app.world().insert_resource(ge::app::Viewport{800U, 600U});
    app.world().insert_resource(
        ge::app::ActionNames{{"pointer_x", "pointer_y", "ground_x", "ground_y"}});
    // Straight above the origin, looking down: the top of the screen is towards -Z.
    const ge::ecs::Entity eye = app.world().spawn();
    CHECK(app.world().insert(eye, transform3d::Position{0.0F, 10.0F, 0.0F}));
    camera3d::Camera lens;
    lens.fov = 90.0F;
    CHECK(app.world().insert(eye, lens));
    CHECK(app.world().insert(eye, camera3d::LookAt{}));
    camera3d::Pointer pointer;
    pointer.ground_x = 2U;
    pointer.ground_y = 3U;
    pointer.scale = 0.5F;
    CHECK(app.world().insert(eye, pointer));
    auto& actions = *app.world().resource<ge::app::Actions>();
    actions.set("pointer_x", 400.0F);
    actions.set("pointer_y", 300.0F);
    app.run_frames(1);
    const auto& found = *app.world().get<camera3d::Pointer>(eye);
    CHECK(found.hit);
    CHECK(near(actions.value("ground_x"), 0.0F));
    CHECK(near(actions.value("ground_y"), 0.0F));
    // The top middle of the screen: 45 degrees up from straight down, 10 m away on the ground,
    // 20 units of the 2D plane at a scale of 0.5.
    actions.set("pointer_y", 0.0F);
    app.run_frames(1);
    CHECK(near(actions.value("ground_x"), 0.0F));
    CHECK(near(actions.value("ground_y"), -20.0F));
    CHECK(near(app.world().get<camera3d::Pointer>(eye)->y, -20.0F));
}

namespace {

/// A camera at the origin, and something that shakes it 10 m away when "blow" is pressed.
struct Shaken {
    std::shared_ptr<ge::app::RecordingRenderer> renderer =
        std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game(renderer);
    ge::ecs::Entity source;

    explicit Shaken(const camera3d::Shake& shake) {
        app.world().insert_resource(ge::app::ActionNames{{"blow"}});
        ge::app::ListNames lists;
        lists.lists.emplace_back("setting", std::vector<std::string>{"camera_shake"});
        app.world().insert_resource(std::move(lists));
        app.world().insert_resource(ge::app::Settings{});
        const ge::ecs::Entity eye = app.world().spawn();
        CHECK(app.world().insert(eye, transform3d::Position{}));
        CHECK(app.world().insert(eye, camera3d::Camera{}));
        source = app.world().spawn();
        CHECK(app.world().insert(source, transform3d::Position{0.0F, 0.0F, -10.0F}));
        CHECK(app.world().insert(source, shake));
        app.world().resource<ge::app::ScriptedInput>()->add(1, "blow", 1.0F);
    }

    /// How far the view turns away from straight ahead, at most, over `frames` frames.
    float most_turned(int frames) {
        float most = 0.0F;
        for (int i = 0; i < frames; i += 1) {
            app.run_frames(1);
            const ge::app::View3D view = renderer->view3d().value_or(ge::app::View3D{});
            const ge::Vec3 ahead = ge::normalize(view.target - view.eye);
            most = std::max(most, ge::length(ahead - ge::Vec3{0.0F, 0.0F, -1.0F}));
        }
        return most;
    }
};

} // namespace

TEST_CASE("camera3d: a Shake makes the view tremble on its action, then dies out") {
    camera3d::Shake shake;
    shake.action = 0U;
    shake.amount = 1.0F;
    shake.decay = 2.0F;
    Shaken scene(shake);
    CHECK(scene.most_turned(1) == 0.0F);
    const float most = scene.most_turned(15);
    CHECK(most > 0.01F);
    CHECK(most < 0.1F);
    scene.app.run_frames(20);
    CHECK(scene.most_turned(5) == 0.0F);
    CHECK(scene.app.world().get<camera3d::Shake>(scene.source)->now == 0.0F);
}

TEST_CASE("camera3d: the player's option turns a Shake off, and it is felt less from afar") {
    camera3d::Shake shake;
    shake.action = 0U;
    shake.amount = 1.0F;
    shake.setting = 0U;
    Shaken full(shake);
    const float most = full.most_turned(12);
    Shaken off(shake);
    off.app.world().resource<ge::app::Settings>()->set_int("camera_shake", 0);
    CHECK(off.most_turned(12) == 0.0F);
    shake.reach = 20.0F; // 10 m away: half of it
    Shaken half(shake);
    CHECK(std::abs(half.most_turned(12) - (most / 2.0F)) < most * 0.1F);
    shake.reach = 8.0F;
    Shaken far(shake);
    CHECK(far.most_turned(12) == 0.0F);
}
