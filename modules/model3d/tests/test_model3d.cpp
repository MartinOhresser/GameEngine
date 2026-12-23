#include "ge/app/app.hpp"
#include "ge/app/lists.hpp"
#include "ge/app/model_library.hpp"
#include "ge/app/render.hpp"
#include "ge/app/time.hpp"
#include "ge/game/gltf.hpp"
#include "ge/mod/model3d/model3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "glb_maker.hpp"
#include "mini_test.hpp"

#include <cmath>
#include <cstdint>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace {

namespace model3d = ge::mod::model3d;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

ge::app::App game(const std::shared_ptr<ge::app::RecordingRenderer>& renderer) {
    ge::app::App app;
    transform2d::install(app);
    transform3d::install(app);
    model3d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    app.world().insert_resource(ge::app::RenderBackend{renderer});
    return app;
}

bool near(ge::Vec3 a, ge::Vec3 b) {
    return std::abs(a.x - b.x) < 1e-4F && std::abs(a.y - b.y) < 1e-4F &&
           std::abs(a.z - b.z) < 1e-4F;
}

} // namespace

TEST_CASE("model3d: a model is placed, turned, sized and tinted as its entity says") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game(renderer);
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{1.0F, 2.0F, 3.0F}));
    CHECK(app.world().insert(entity, transform3d::Rotation{90.0F, 0.0F, 0.0F}));
    CHECK(app.world().insert(entity, transform3d::Scale{2.0F, 2.0F, 2.0F}));
    CHECK(app.world().insert(entity, model3d::Model{3U, 1.5F, 255U, 128U, 0U, 0.0F, 0.4F, 2.0F}));
    app.run_frames(1);
    REQUIRE(renderer->model_draws().size() == 1U);
    const ge::app::ModelCommand& drawn = renderer->model_draws()[0];
    CHECK(drawn.model == 3);
    CHECK(drawn.tint == 0xFF8000FFU);
    CHECK(drawn.opacity == 0.4F);
    CHECK(drawn.glow == 2.0F);
    CHECK(!drawn.shadow);
    // (1, 0, 0) of the model: three times longer, a quarter turn towards -Z, then moved.
    CHECK(near(drawn.transform.point({1.0F, 0.0F, 0.0F}), {1.0F, 2.0F, 0.0F}));
}

TEST_CASE("model3d: a hidden entity is not drawn, vary changes copies but not one copy") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game(renderer);
    for (int i = 0; i < 8; i += 1) {
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform3d::Position{}));
        CHECK(app.world().insert(entity, model3d::Model{0U, 1.0F, 200U, 200U, 200U, 1.0F}));
    }
    const ge::ecs::Entity hidden = app.world().spawn();
    CHECK(app.world().insert(hidden, transform3d::Position{}));
    CHECK(app.world().insert(hidden, model3d::Model{}));
    CHECK(app.world().insert(hidden, transform2d::Hidden{}));
    app.run_frames(1);
    REQUIRE(renderer->model_draws().size() == 8U);
    const std::vector<ge::app::ModelCommand> first = renderer->model_draws();
    bool differ = false;
    for (const ge::app::ModelCommand& drawn : first) {
        differ = differ || drawn.tint != first[0].tint;
    }
    CHECK(differ);
    renderer->clear();
    app.run_frames(1);
    CHECK(renderer->model_draws() == first);
}

TEST_CASE("model3d: what is held in view follows the eye, once, over the world") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game(renderer);
    ge::app::View3D view;
    view.eye = {0.0F, 0.0F, 0.0F};
    view.target = {1.0F, 0.0F, 0.0F}; // looking along +X: its right is +Z
    app.world().insert_resource(view);
    const ge::ecs::Entity held = app.world().spawn();
    CHECK(app.world().insert(held, model3d::Model{2U, 1.0F, 255U, 255U, 255U, 0.0F}));
    CHECK(app.world().insert(held, model3d::InView{0.3F, -0.3F, -0.6F, 0.0F, 0.0F, 0.0F, 50.0F}));
    // A Position does not put it in the world too.
    CHECK(app.world().insert(held, transform3d::Position{9.0F, 9.0F, 9.0F}));
    app.run_frames(1);
    REQUIRE(renderer->model_draws().size() == 1U);
    const ge::app::ModelCommand& drawn = renderer->model_draws()[0];
    CHECK(drawn.in_view);
    CHECK(drawn.view_fov == 50.0F);
    CHECK(near(drawn.transform.point({0.0F, 0.0F, 0.0F}), {0.6F, -0.3F, 0.3F}));

    // The eye moves and turns: the held model goes with it.
    auto* moved = app.world().resource<ge::app::View3D>();
    REQUIRE(moved != nullptr);
    moved->eye = {0.0F, 1.0F, 5.0F};
    moved->target = {0.0F, 1.0F, 0.0F};
    renderer->clear();
    app.run_frames(1);
    REQUIRE(renderer->model_draws().size() == 1U);
    CHECK(near(renderer->model_draws()[0].transform.point({0.0F, 0.0F, 0.0F}), {0.3F, 0.7F, 4.4F}));
}

TEST_CASE("model3d: a Switch shows its parts while on, the other one while off") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game(renderer);
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{}));
    CHECK(app.world().insert(entity, model3d::Model{}));
    CHECK(app.world().insert(entity, model3d::Switch{false, 0U, 3U, 1U}));
    app.run_frames(1);
    REQUIRE(renderer->model_draws().size() == 1U);
    CHECK(renderer->model_draws()[0].hidden == 0b1001U);
    renderer->clear();
    app.world().get<model3d::Switch>(entity)->on = true;
    app.run_frames(1);
    REQUIRE(renderer->model_draws().size() == 1U);
    CHECK(renderer->model_draws()[0].hidden == 0b10U);
}

namespace {

/// The game with the animated model of the tests as models 0 and 1.
ge::app::App animated_game(const std::shared_ptr<ge::app::RecordingRenderer>& renderer) {
    ge::app::App app = game(renderer);
    std::string error;
    auto model = std::make_shared<ge::app::ModelData>(
        ge::game::read_glb(ge::test::animated_glb(), error).value_or(ge::app::ModelData{}));
    CHECK(error.empty());
    app.world().insert_resource(
        ge::app::ModelLibrary({model, model}, {"swing", "walk", "run"}, {"hand"}));
    return app;
}

} // namespace

TEST_CASE("model3d: a Pose moves the nodes, a Held is where the hand of the pose is") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = animated_game(renderer);
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{5.0F, 0.0F, 0.0F}));
    CHECK(app.world().insert(entity, model3d::Model{}));
    model3d::Pose pose;
    pose.animation = 0U;
    pose.time = 1.0F; // the arm up: the hand is one metre above the shoulder
    CHECK(app.world().insert(entity, pose));
    model3d::Held held;
    held.model = 1U;
    held.socket = 0U;
    CHECK(app.world().insert(entity, held));
    app.run_frames(1);
    REQUIRE(renderer->model_draws().size() == 2U);
    const ge::app::ModelCommand& tool = renderer->model_draws()[0];
    CHECK(tool.model == 1);
    CHECK(tool.pose == -1);
    CHECK(near(tool.transform.point({0.0F, 0.0F, 0.0F}), {5.0F, 2.0F, 0.0F}));
    CHECK(near(tool.transform.point({1.0F, 0.0F, 0.0F}), {5.0F, 3.0F, 0.0F})); // turned with it
    const ge::app::ModelCommand& body = renderer->model_draws()[1];
    CHECK(body.pose == 0);
    REQUIRE(renderer->poses().size() == 3U);
    CHECK(near(renderer->poses()[1].point({1.0F, 1.0F, 0.0F}), {0.0F, 2.0F, 0.0F}));

    // By its own socket: that point of the tool is in the hand.
    app.world().get<model3d::Held>(entity)->grip = 0U;
    renderer->clear();
    app.run_frames(1);
    REQUIRE(renderer->model_draws().size() == 2U);
    CHECK(near(renderer->model_draws()[0].transform.point({1.0F, 1.0F, 0.0F}), {5.0F, 2.0F, 0.0F}));
    app.world().get<model3d::Held>(entity)->shown = false;
    renderer->clear();
    app.run_frames(1);
    CHECK(renderer->model_draws().size() == 1U);
}

TEST_CASE("model3d: a Pose of no animation the model has draws it as its file places it") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = animated_game(renderer);
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{}));
    CHECK(app.world().insert(entity, model3d::Model{}));
    CHECK(app.world().insert(entity, model3d::Pose{}));
    model3d::Held held;
    held.model = 1U;
    held.socket = 0U;
    CHECK(app.world().insert(entity, held));
    app.run_frames(1);
    REQUIRE(renderer->model_draws().size() == 2U);
    CHECK(near(renderer->model_draws()[0].transform.point({0.0F, 0.0F, 0.0F}), {1.0F, 1.0F, 0.0F}));
    CHECK(renderer->model_draws()[1].pose == -1);
}

TEST_CASE("model3d: between two ticks a Pose is drawn where it was on its way") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = animated_game(renderer);
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{}));
    CHECK(app.world().insert(entity, model3d::Model{}));
    model3d::Pose pose;
    pose.animation = 1U; // rises two metres in a second
    pose.time = 0.5F;
    pose.step = 0.25F;
    CHECK(app.world().insert(entity, pose));
    auto* time = app.world().resource<ge::app::Time>();
    REQUIRE(time != nullptr);
    time->interpolate = true;
    app.run_frames(1);
    REQUIRE(renderer->poses().size() == 3U);
    const float alpha = app.world().resource<ge::app::Time>()->alpha;
    const float at = 0.5F - (0.25F * (1.0F - alpha));
    CHECK(near(renderer->poses()[1].point({0.0F, 1.0F, 0.0F}), {0.0F, 1.0F + (2.0F * at), 0.0F}));
}

TEST_CASE("model3d: far away a model is drawn by its lighter version, where it has one") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game(renderer);
    ge::app::ListNames names;
    names.lists.emplace_back("model", std::vector<std::string>{"tree", "tree.lod1", "rock"});
    app.world().insert_resource(std::move(names));
    ge::app::View3D view;
    view.eye = {0.0F, 0.0F, 0.0F};
    app.world().insert_resource(view);
    const auto put = [&app](std::uint32_t name, float z, float lod) {
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform3d::Position{0.0F, 0.0F, z}));
        model3d::Model model;
        model.model = name;
        model.lod = lod;
        CHECK(app.world().insert(entity, model));
    };
    put(0U, -5.0F, 10.0F);
    put(0U, -15.0F, 10.0F);
    put(0U, -40.0F, 10.0F); // no second version: the first one
    put(0U, -40.0F, 0.0F);  // never lighter
    put(2U, -40.0F, 10.0F); // has no lighter version
    app.run_frames(1);
    const auto& draws = renderer->model_draws();
    REQUIRE(draws.size() == 5U);
    CHECK(draws[0].model == 0);
    CHECK(draws[1].model == 1);
    CHECK(draws[2].model == 1);
    CHECK(draws[3].model == 0);
    CHECK(draws[4].model == 2);
}
