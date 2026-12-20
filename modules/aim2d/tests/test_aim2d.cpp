#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/viewport.hpp"
#include "ge/mod/aim2d/aim2d.gen.hpp"
#include "ge/mod/camera2d/camera2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>

namespace {

namespace aim2d = ge::mod::aim2d;
namespace camera2d = ge::mod::camera2d;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;

constexpr std::uint32_t shooter = 0U;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    camera2d::install(app);
    tag::install(app);
    aim2d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    app.world().insert_resource(ge::app::Viewport{800U, 600U});
    return app;
}

/// Puts the pointer at a place of the window (an axis keeps its value from tick to tick).
void point(ge::app::App& app, float x, float y) {
    app.world().resource<ge::app::Actions>()->set("pointer_x", x);
    app.world().resource<ge::app::Actions>()->set("pointer_y", y);
}

bool near(float a, float b) {
    return std::abs(a - b) < 0.01F;
}

} // namespace

TEST_CASE("aim2d: the aim is the world point under the pointer, through the camera") {
    ge::app::App app = game();
    const ge::ecs::Entity camera = app.world().spawn();
    CHECK(app.world().insert(camera, transform2d::Position{1000.0F, 500.0F}));
    CHECK(app.world().insert(camera, camera2d::Camera{2.0F}));
    const ge::ecs::Entity mark = app.world().spawn();
    CHECK(app.world().insert(mark, transform2d::Position{}));
    CHECK(app.world().insert(mark, aim2d::Aim{}));
    point(app, 600.0F, 300.0F); // 200 pixels right of the middle: 100 units at zoom 2
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Position>(mark)->x, 1100.0F));
    CHECK(near(app.world().get<transform2d::Position>(mark)->y, 500.0F));
}

TEST_CASE("aim2d: through a turned camera, the pointer is turned back with the view") {
    ge::app::App app = game();
    const ge::ecs::Entity camera = app.world().spawn();
    CHECK(app.world().insert(camera, transform2d::Position{1000.0F, 500.0F}));
    camera2d::Camera turned{2.0F};
    turned.angle = 90.0F; // the screen's right is the world's down
    CHECK(app.world().insert(camera, turned));
    const ge::ecs::Entity mark = app.world().spawn();
    CHECK(app.world().insert(mark, transform2d::Position{}));
    CHECK(app.world().insert(mark, aim2d::Aim{}));
    point(app, 600.0F, 300.0F); // 200 pixels right of the middle: 100 units down at zoom 2
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Position>(mark)->x, 1000.0F));
    CHECK(near(app.world().get<transform2d::Position>(mark)->y, 600.0F));
}

namespace {

/// A mark that aims from the hero (at 100, 100) within 50 units, locked once it works; it starts
/// Disabled.
ge::ecs::Entity reach_mark(ge::app::App& app) {
    const ge::ecs::Entity hero = app.world().spawn();
    CHECK(app.world().insert(hero, transform2d::Position{100.0F, 100.0F}));
    CHECK(app.world().insert(hero, tag::Tag{shooter}));
    aim2d::Aim reach;
    reach.from = shooter;
    reach.range = 50.0F;
    reach.lock = true;
    const ge::ecs::Entity mark = app.world().spawn();
    CHECK(app.world().insert(mark, transform2d::Position{}));
    CHECK(app.world().insert(mark, reach));
    CHECK(app.world().insert(mark, transform2d::Disabled{}));
    return mark;
}

} // namespace

TEST_CASE("aim2d: within reach of who aims") {
    ge::app::App app = game();
    const ge::ecs::Entity mark = reach_mark(app);
    point(app, 400.0F, 100.0F); // no camera: 300 units to the right of the hero
    app.run_frames(1);
    const aim2d::Aim& aimed = *app.world().get<aim2d::Aim>(mark);
    CHECK(near(aimed.distance, 300.0F));
    CHECK(near(aimed.dir_x, 1.0F));
    CHECK(near(aimed.x, 400.0F));
    CHECK(near(app.world().get<transform2d::Position>(mark)->x, 150.0F)); // 50 units of reach
    CHECK(near(aimed.reach_x, 150.0F));
}

TEST_CASE("aim2d: locked once it works") {
    ge::app::App app = game();
    const ge::ecs::Entity mark = reach_mark(app);
    point(app, 400.0F, 100.0F);
    app.run_frames(1);
    CHECK(app.world().remove<transform2d::Disabled>(mark));
    point(app, 100.0F, 300.0F);
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Position>(mark)->x, 150.0F)); // it stays
    CHECK(near(app.world().get<aim2d::Aim>(mark)->dir_y, 1.0F));
    // It stops: still there that tick (a wall is raised from it), then it follows again.
    CHECK(app.world().insert(mark, transform2d::Disabled{}));
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Position>(mark)->x, 150.0F));
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Position>(mark)->x, 100.0F));
}

namespace {

constexpr std::uint32_t press = 0U;
constexpr std::uint32_t cancel = 1U;
constexpr std::uint32_t released = 2U;

/// A game with a Pull of 20 dead pixels and full power at 120.
ge::ecs::Entity puller(ge::app::App& app, bool forward = false) {
    app.world().insert_resource(ge::app::ActionNames{{"press", "cancel", "released"}});
    const ge::ecs::Entity entity = app.world().spawn();
    aim2d::Pull pull;
    pull.press = press;
    pull.cancel = cancel;
    pull.released = released;
    pull.dead = 20.0F;
    pull.full = 120.0F;
    pull.forward = forward;
    CHECK(app.world().insert(entity, pull));
    return entity;
}

void hold(ge::app::App& app, float down) {
    app.world().resource<ge::app::LiveInput>()->set("press", down);
}

} // namespace

TEST_CASE("aim2d: pulling back aims the other way, as far as it is pulled") {
    ge::app::App app = game();
    const ge::ecs::Entity entity = puller(app);
    point(app, 400.0F, 300.0F);
    hold(app, 1.0F);
    app.run_frames(1);
    const auto* pull = app.world().get<aim2d::Pull>(entity);
    CHECK(pull->held);
    CHECK(!pull->on); // not pulled yet
    point(app, 330.0F, 300.0F);
    app.run_frames(1);
    CHECK(pull->on);
    CHECK(near(pull->dir_x, 1.0F));
    CHECK(near(pull->dir_y, 0.0F));
    CHECK(near(pull->power, 0.5F)); // 70 pixels, between 20 and 120
    point(app, 0.0F, 300.0F);
    app.run_frames(1);
    CHECK(near(pull->power, 1.0F));
}

TEST_CASE("aim2d: letting go raises the action and keeps the aim") {
    ge::app::App app = game();
    const ge::ecs::Entity entity = puller(app, true);
    point(app, 400.0F, 300.0F);
    hold(app, 1.0F);
    app.run_frames(1);
    point(app, 400.0F, 370.0F);
    app.run_frames(1);
    hold(app, 0.0F);
    app.run_frames(1);
    const auto* pull = app.world().get<aim2d::Pull>(entity);
    CHECK(!pull->on);
    CHECK(pull->pulls == 1U);
    CHECK(near(pull->dir_y, 1.0F)); // forward: the way it was pulled
    CHECK(near(pull->power, 0.5F));
    app.run_frames(1);
    CHECK(app.world().resource<ge::app::Actions>()->pressed("released"));
}

TEST_CASE("aim2d: a tap, or a pull cancelled, throws nothing") {
    ge::app::App app = game();
    const ge::ecs::Entity entity = puller(app);
    point(app, 400.0F, 300.0F);
    hold(app, 1.0F);
    app.run_frames(1);
    point(app, 390.0F, 300.0F);
    app.run_frames(1);
    hold(app, 0.0F);
    app.run_frames(2);
    const auto* pull = app.world().get<aim2d::Pull>(entity);
    CHECK(pull->pulls == 0U);
    hold(app, 1.0F);
    app.run_frames(1);
    point(app, 200.0F, 300.0F);
    app.run_frames(1);
    CHECK(pull->on);
    app.world().resource<ge::app::LiveInput>()->set("cancel", 1.0F);
    app.run_frames(1);
    CHECK(!pull->on);
    hold(app, 0.0F);
    app.run_frames(1);
    CHECK(pull->pulls == 0U);
}

TEST_CASE("aim2d: a pull is seen through a turned camera, and a switched off one forgets") {
    ge::app::App app = game();
    const ge::ecs::Entity camera = app.world().spawn();
    CHECK(app.world().insert(camera, transform2d::Position{}));
    camera2d::Camera turned{1.0F};
    turned.angle = 90.0F;
    CHECK(app.world().insert(camera, turned));
    const ge::ecs::Entity entity = puller(app);
    point(app, 400.0F, 300.0F);
    hold(app, 1.0F);
    app.run_frames(1);
    point(app, 400.0F, 400.0F);
    app.run_frames(1);
    const auto* pull = app.world().get<aim2d::Pull>(entity);
    CHECK(near(std::abs(pull->dir_x), 1.0F));
    CHECK(near(pull->dir_y, 0.0F));
    CHECK(app.world().insert(entity, transform2d::Disabled{}));
    app.run_frames(1);
    CHECK(!app.world().get<aim2d::Pull>(entity)->held);
}

TEST_CASE("aim2d: a stick moves the aim from where it was, until the pointer moves again") {
    ge::app::App app = game();
    app.world().insert_resource(ge::app::ActionNames{{"look_x", "look_y"}});
    const ge::ecs::Entity camera = app.world().spawn();
    CHECK(app.world().insert(camera, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(camera, camera2d::Camera{1.0F}));
    const ge::ecs::Entity mark = app.world().spawn();
    CHECK(app.world().insert(mark, transform2d::Position{}));
    aim2d::Aim aim;
    aim.stick_x = 0U;
    aim.stick_y = 1U;
    aim.stick_speed = 600.0F;
    CHECK(app.world().insert(mark, aim));
    auto* actions = app.world().resource<ge::app::Actions>();
    actions->set("look_x", 1.0F);
    app.run_frames(10); // from the middle of the window, where the pointer was never seen
    const auto* at = app.world().get<transform2d::Position>(mark);
    CHECK(near(at->x, 100.0F));
    CHECK(near(at->y, 0.0F));
    actions->set("look_x", 0.0F);
    app.run_frames(5);
    CHECK(near(at->x, 100.0F)); // let go, it stays
    actions->set("look_y", -1.0F);
    app.run_frames(200);
    CHECK(near(at->y, -300.0F)); // not past the edge of the window
    actions->set("look_y", 0.0F);
    point(app, 500.0F, 300.0F);
    app.run_frames(1);
    CHECK(near(at->x, 100.0F));
    CHECK(near(at->y, 0.0F));
}
