#include "ge/app/app.hpp"
#include "ge/app/render.hpp"
#include "ge/app/viewport.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/starfield2d/starfield2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <memory>
#include <vector>

namespace {

namespace starfield2d = ge::mod::starfield2d;
namespace transform2d = ge::mod::transform2d;

struct Sky {
    std::shared_ptr<ge::app::RecordingRenderer> renderer =
        std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app;

    Sky() {
        transform2d::install(app);
        ge::mod::sprite2d::install(app);
        starfield2d::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::RenderBackend{renderer});
        app.world().insert_resource(ge::app::Viewport{800, 600});
    }

    ge::ecs::Entity plane(const starfield2d::Starfield& field) {
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, field));
        return entity;
    }

    /// The glows of the last frame.
    std::vector<ge::app::DrawCommand> lights() {
        renderer->clear();
        app.run_frames(1);
        std::vector<ge::app::DrawCommand> found;
        for (const auto& command : renderer->commands()) {
            if (command.what == "glow") {
                found.push_back(command);
            }
        }
        return found;
    }
};

starfield2d::Starfield stars(std::uint32_t seed) {
    starfield2d::Starfield field;
    field.seed = seed;
    field.cell = 100.0F;
    field.count = 3U;
    field.parallax = 0.5F;
    return field;
}

/// How far the farthest light is from (x, y).
float farthest(const std::vector<ge::app::DrawCommand>& lights, float x, float y) {
    float most = 0.0F;
    for (const auto& light : lights) {
        most = std::max(most, std::hypot(light.x - x, light.y - y));
    }
    return most;
}

} // namespace

TEST_CASE("starfield2d: a plane lights the whole view, the same for the same seed") {
    Sky sky;
    static_cast<void>(sky.plane(stars(7U)));
    const auto first = sky.lights();
    const auto again = sky.lights();
    // 800 by 600 seen whole (no camera), as far as its corners: 10 by 10 squares or so.
    CHECK(first.size() > 200U);
    CHECK(first.size() == again.size());
    CHECK(first.front().x == again.front().x);
    CHECK(first.front().parallax_x == 0.5F);
    CHECK(farthest(first, 400.0F, 300.0F) > 500.0F); // past the half diagonal
}

TEST_CASE("starfield2d: another seed makes another sky; a Hidden plane is not drawn") {
    Sky sky;
    const ge::ecs::Entity plane = sky.plane(stars(7U));
    const float before = sky.lights().front().x;
    sky.app.world().get<starfield2d::Starfield>(plane)->seed = 8U;
    CHECK(sky.lights().front().x != before);
    CHECK(sky.app.world().insert(plane, transform2d::Hidden{}));
    CHECK(sky.lights().empty());
}

TEST_CASE("starfield2d: through a camera, the plane is seen around the camera times parallax") {
    Sky sky;
    static_cast<void>(sky.plane(stars(3U)));
    sky.app.world().insert_resource(ge::app::CameraView{10000.0F, 0.0F, 2.0F, 45.0F});
    const auto seen = sky.lights();
    CHECK(!seen.empty());
    // Around 5000 (half the camera's way): within the half diagonal at zoom 2, and a square.
    for (const auto& light : seen) {
        CHECK(std::abs(light.x - 5000.0F) < 250.0F + 105.0F);
    }
}
