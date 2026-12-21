#include "ge/app/app.hpp"
#include "ge/app/render.hpp"
#include "ge/mod/light3d/light3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <memory>

namespace {

namespace light3d = ge::mod::light3d;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

ge::app::App game(const std::shared_ptr<ge::app::RecordingRenderer>& renderer) {
    ge::app::App app;
    transform2d::install(app);
    transform3d::install(app);
    light3d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    app.world().insert_resource(ge::app::RenderBackend{renderer});
    return app;
}

} // namespace

TEST_CASE("light3d: sky, sun and fog reach the renderer") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game(renderer);
    const ge::ecs::Entity world = app.world().spawn();
    CHECK(app.world().insert(world, light3d::Sky{10U, 20U, 30U, 200U, 100U, 50U}));
    light3d::Sun sun;
    sun.yaw = 0.0F;
    sun.elevation = 0.0F;
    sun.rim = 0.5F;
    CHECK(app.world().insert(world, sun));
    CHECK(app.world().insert(world, light3d::Fog{1U, 2U, 3U, 5.0F, 50.0F}));
    app.run_frames(1);
    REQUIRE(renderer->scene3d().has_value());
    const ge::app::Scene3D scene = renderer->scene3d().value_or(ge::app::Scene3D{});
    CHECK(scene.sky_top == 0x0A141EFFU);
    CHECK(scene.sky_horizon == 0xC86432FFU);
    // A sun on the horizon towards -Z shines towards +Z.
    CHECK(std::abs(scene.sun_direction.z - 1.0F) < 1e-4F);
    CHECK(std::abs(scene.sun_direction.y) < 1e-4F);
    CHECK(scene.rim == 0.5F);
    CHECK(scene.fog_color == 0x010203FFU);
    CHECK(scene.fog_end == 50.0F);
    // Without below, the horizon goes on down; the fog keeps its own colour.
    CHECK(scene.sky_bottom == scene.sky_horizon);
    CHECK(!scene.fog_sky);
}

TEST_CASE("light3d: a sky can be dark below the horizon, a fog can take its colour") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game(renderer);
    const ge::ecs::Entity world = app.world().spawn();
    light3d::Sky sky;
    sky.below = true;
    sky.bottom_red = 4U;
    sky.bottom_green = 5U;
    sky.bottom_blue = 6U;
    CHECK(app.world().insert(world, sky));
    light3d::Fog fog;
    fog.sky = true;
    CHECK(app.world().insert(world, fog));
    app.run_frames(1);
    REQUIRE(renderer->scene3d().has_value());
    const ge::app::Scene3D scene = renderer->scene3d().value_or(ge::app::Scene3D{});
    CHECK(scene.sky_bottom == 0x040506FFU);
    CHECK(scene.fog_sky);
}

TEST_CASE("light3d: point lights follow their entity, hidden ones give no light") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game(renderer);
    const ge::ecs::Entity lamp = app.world().spawn();
    CHECK(app.world().insert(lamp, transform3d::Position{1.0F, 2.0F, 3.0F}));
    light3d::PointLight light;
    light.offset_y = 1.0F;
    light.radius = 4.0F;
    CHECK(app.world().insert(lamp, light));
    const ge::ecs::Entity off = app.world().spawn();
    CHECK(app.world().insert(off, transform3d::Position{}));
    CHECK(app.world().insert(off, light3d::PointLight{}));
    CHECK(app.world().insert(off, transform2d::Hidden{}));
    app.run_frames(1);
    REQUIRE(renderer->scene3d().has_value());
    const ge::app::Scene3D scene = renderer->scene3d().value_or(ge::app::Scene3D{});
    REQUIRE(scene.lights.size() == 1U);
    const ge::app::PointLight3D& shining = scene.lights[0];
    CHECK(shining.position == (ge::Vec3{1.0F, 3.0F, 3.0F}));
    CHECK(shining.radius == 4.0F);
    CHECK(shining.color == 0xFFDCA0FFU);
}
