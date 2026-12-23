#include "ge/app/app.hpp"
#include "ge/app/render.hpp"
#include "ge/mod/mesh3d/mesh3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <memory>

namespace {

namespace mesh3d = ge::mod::mesh3d;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

ge::app::App game(const std::shared_ptr<ge::app::RecordingRenderer>& renderer) {
    ge::app::App app;
    transform2d::install(app);
    transform3d::install(app);
    mesh3d::install(app);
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

TEST_CASE("mesh3d: a box is placed, sized and coloured as its entity says") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game(renderer);
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{1.0F, 2.0F, 3.0F}));
    CHECK(app.world().insert(entity, transform3d::Scale{2.0F, 1.0F, 1.0F}));
    CHECK(app.world().insert(entity, mesh3d::Box{4.0F, 1.0F, 2.0F}));
    CHECK(app.world().insert(entity, mesh3d::Material{255U, 0U, 128U, 0.0F, true, 128U}));
    app.run_frames(1);
    REQUIRE(renderer->meshes().size() == 1U);
    const ge::app::MeshCommand& mesh = renderer->meshes()[0];
    CHECK(mesh.shape == ge::app::Shape3D::Box);
    CHECK(mesh.color == 0xFF008080U);
    CHECK(mesh.glow == 0x000000FFU);
    CHECK(mesh.lit);
    // The corner (0.5, 0.5, 0.5) of the unit cube: 8 by 1 by 2 around (1, 2, 3).
    CHECK(near(mesh.model.point({0.5F, 0.5F, 0.5F}), {5.0F, 2.5F, 4.0F}));
}

TEST_CASE("mesh3d: every shape is sent, a hidden entity is not, glow brightens the colour") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game(renderer);
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{}));
    CHECK(app.world().insert(entity, mesh3d::Sphere{1.0F}));
    CHECK(app.world().insert(entity, mesh3d::Cylinder{}));
    CHECK(app.world().insert(entity, mesh3d::Cone{}));
    CHECK(app.world().insert(entity, mesh3d::Ramp{}));
    CHECK(app.world().insert(entity, mesh3d::Material{100U, 200U, 50U, 2.0F, false, 255U}));
    const ge::ecs::Entity hidden = app.world().spawn();
    CHECK(app.world().insert(hidden, transform3d::Position{}));
    CHECK(app.world().insert(hidden, mesh3d::Box{}));
    CHECK(app.world().insert(hidden, transform2d::Hidden{}));
    app.run_frames(1);
    REQUIRE(renderer->meshes().size() == 4U);
    CHECK(renderer->meshes()[0].shape == ge::app::Shape3D::Sphere);
    CHECK(near(renderer->meshes()[0].model.point({0.5F, 0.0F, 0.0F}), {1.0F, 0.0F, 0.0F}));
    CHECK(renderer->meshes()[3].shape == ge::app::Shape3D::Ramp);
    CHECK(renderer->meshes()[0].glow == 0xC8FF64FFU);
    CHECK(!renderer->meshes()[0].lit);
}
