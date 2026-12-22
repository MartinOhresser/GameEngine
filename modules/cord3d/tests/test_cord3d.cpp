#include "ge/app/app.hpp"
#include "ge/app/render.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/cord3d/cord3d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <memory>
#include <vector>

namespace {

namespace cord3d = ge::mod::cord3d;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

/// Where a piece starts and stops.
ge::Vec3 start_of(const ge::app::MeshCommand& piece) {
    return piece.model.point({0.0F, -0.5F, 0.0F});
}
ge::Vec3 stop_of(const ge::app::MeshCommand& piece) {
    return piece.model.point({0.0F, 0.5F, 0.0F});
}

/// The height of the lowest end of a piece.
float lowest(const std::vector<ge::app::MeshCommand>& pieces) {
    float low = 1000.0F;
    for (const auto& piece : pieces) {
        low = std::min({low, start_of(piece).y, stop_of(piece).y});
    }
    return low;
}

bool near(ge::Vec3 a, ge::Vec3 b) {
    return ge::length(a - b) < 1e-3F;
}

/// A cord from a pole at (0, 3, 0) to a ring at (10, 3, 0).
struct Scene {
    ge::app::App app;
    ge::ecs::Entity pole;
    ge::ecs::Entity ring;

    Scene() {
        tag::install(app);
        transform2d::install(app);
        transform3d::install(app);
        cord3d::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        pole = app.world().spawn();
        CHECK(app.world().insert(pole, transform3d::Position{0.0F, 3.0F, 0.0F}));
        ring = app.world().spawn();
        CHECK(app.world().insert(ring, transform3d::Position{10.0F, 3.0F, 0.0F}));
        CHECK(app.world().insert(ring, tag::Tag{5}));
        cord3d::Cord cord;
        cord.to = 5;
        cord.sag = 0.1F;
        cord.parts = 10;
        CHECK(app.world().insert(pole, cord));
    }

    [[nodiscard]] cord3d::Cord& cord() { return *app.world().get<cord3d::Cord>(pole); }

    /// The pieces drawn in one frame.
    std::vector<ge::app::MeshCommand> drawn() {
        auto renderer = std::make_shared<ge::app::RecordingRenderer>();
        app.world().insert_resource(ge::app::RenderBackend{renderer});
        app.run_frames(1);
        return renderer->meshes();
    }
};

} // namespace

TEST_CASE("cord3d: a cord goes from one end to the other, each piece where the last one stops") {
    Scene scene;
    const auto pieces = scene.drawn();
    REQUIRE(pieces.size() == 10U);
    CHECK(near(start_of(pieces.front()), {0.0F, 3.0F, 0.0F}));
    CHECK(near(stop_of(pieces.back()), {10.0F, 3.0F, 0.0F}));
    bool joined = true;
    for (std::size_t i = 1; i < pieces.size(); ++i) {
        joined = joined && near(stop_of(pieces[i - 1U]), start_of(pieces[i]));
    }
    CHECK(joined);
    CHECK(std::abs(lowest(pieces) - 2.0F) < 1e-3F); // a tenth of 10 below
    CHECK(pieces.front().color == 0xF0F0EBFFU);
}

TEST_CASE("cord3d: pulled tight it is straight, and it lies on its floor") {
    Scene scene;
    scene.cord().tight = 1.0F;
    CHECK(std::abs(lowest(scene.drawn()) - 3.0F) < 1e-3F);
    scene.cord().tight = 0.0F;
    scene.cord().floor = 2.5F;
    CHECK(std::abs(lowest(scene.drawn()) - 2.5F) < 1e-3F);
    // An end below the floor is still reached.
    scene.app.world().get<transform3d::Position>(scene.ring)->y = 0.0F;
    CHECK(near(stop_of(scene.drawn().back()), {10.0F, 0.0F, 0.0F}));
}

TEST_CASE("cord3d: its ends are points of the frames of the things it links") {
    Scene scene;
    CHECK(scene.app.world().insert(scene.pole, transform3d::Rotation{90.0F, 0.0F, 0.0F}));
    scene.cord().from_x = 2.0F; // its +X now points towards -Z
    scene.cord().to_y = 1.0F;
    scene.cord().thickness = 0.2F;
    scene.cord().end_thickness = 0.1F;
    const auto pieces = scene.drawn();
    CHECK(near(start_of(pieces.front()), {0.0F, 3.0F, -2.0F}));
    CHECK(near(stop_of(pieces.back()), {10.0F, 4.0F, 0.0F}));
    const ge::Vec3 across = pieces.back().model.direction({1.0F, 0.0F, 0.0F});
    CHECK(std::abs(ge::length(across) - 0.1F) < 1e-3F);
}

TEST_CASE("cord3d: a vertical cord is drawn, a missing or hidden end draws nothing") {
    Scene scene;
    *scene.app.world().get<transform3d::Position>(scene.ring) = {0.0F, 0.0F, 0.0F};
    CHECK(std::abs(lowest(scene.drawn())) < 1e-3F);
    CHECK(scene.app.world().insert(scene.ring, transform2d::Hidden{}));
    CHECK(scene.drawn().empty());
    CHECK(scene.app.world().remove<transform2d::Hidden>(scene.ring));
    CHECK(!scene.drawn().empty());
    scene.cord().to = 6;
    CHECK(scene.drawn().empty());
    scene.cord().to = 5;
    CHECK(scene.app.world().insert(scene.pole, transform2d::Hidden{}));
    CHECK(scene.drawn().empty());
}
