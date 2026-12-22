#include "ge/app/app.hpp"
#include "ge/app/render.hpp"
#include "ge/mod/model3d/model3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <memory>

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
    CHECK(app.world().insert(entity, model3d::Model{3U, 1.5F, 255U, 128U, 0U, 0.0F}));
    app.run_frames(1);
    REQUIRE(renderer->model_draws().size() == 1U);
    const ge::app::ModelCommand& drawn = renderer->model_draws()[0];
    CHECK(drawn.model == 3);
    CHECK(drawn.tint == 0xFF8000FFU);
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
