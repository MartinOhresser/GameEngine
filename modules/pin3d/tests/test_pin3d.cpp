#include "ge/app/app.hpp"
#include "ge/app/render.hpp"
#include "ge/mod/pin3d/pin3d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>

namespace {

namespace pin3d = ge::mod::pin3d;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

// A view from (0, 0, 10) towards the origin, drawn in a window of 800 by 600.
struct Window {
    ge::app::App app;

    Window() {
        transform2d::install(app);
        transform3d::install(app);
        tag::install(app);
        pin3d::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::View3D{});
    }

    void thing(std::uint32_t name, float x, float z) {
        const auto entity = app.world().spawn();
        CHECK(app.world().insert(entity, tag::Tag{name}));
        CHECK(app.world().insert(entity, transform3d::Position{x, 0.0F, z}));
    }

    ge::ecs::Entity pinned(const pin3d::Pin& pin) {
        const auto entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Position{}));
        CHECK(app.world().insert(entity, pin));
        return entity;
    }

    const transform2d::Position& at(ge::ecs::Entity entity) {
        return *app.world().get<transform2d::Position>(entity);
    }
};

TEST_CASE("pin3d: a pin sits where its thing appears, raised and offset") {
    Window window;
    window.thing(1U, 0.0F, 0.0F);
    const auto flat = window.pinned({1U, 0.0F, 0.0F, 0.0F, 0.0F});
    const auto raised = window.pinned({1U, 1.0F, 10.0F, -5.0F, 0.0F});
    window.app.run_frames(1);
    CHECK(std::abs(window.at(flat).x - 400.0F) < 0.5F);
    CHECK(std::abs(window.at(flat).y - 300.0F) < 0.5F);
    CHECK(std::abs(window.at(raised).x - 410.0F) < 0.5F);
    CHECK(window.at(raised).y < 290.0F); // above the middle
}

TEST_CASE("pin3d: off the window when behind the eye, too far, or missing") {
    Window window;
    window.thing(1U, 0.0F, 30.0F); // behind the eye
    window.thing(2U, 20.0F, 0.0F); // far from what is looked at
    const auto behind = window.pinned({1U, 0.0F, 0.0F, 0.0F, 0.0F});
    const auto far = window.pinned({2U, 0.0F, 0.0F, 0.0F, 5.0F});
    const auto near = window.pinned({2U, 0.0F, 0.0F, 0.0F, 25.0F});
    const auto missing = window.pinned({3U, 0.0F, 0.0F, 0.0F, 0.0F});
    window.app.run_frames(1);
    CHECK(window.at(behind).x < -1000.0F);
    CHECK(window.at(far).x < -1000.0F);
    CHECK(window.at(missing).x < -1000.0F);
    CHECK(window.at(near).x > 400.0F);
}

} // namespace
