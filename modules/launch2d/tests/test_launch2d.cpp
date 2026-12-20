#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/area2d/area2d.gen.hpp"
#include "ge/mod/camera2d/camera2d.gen.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/gravity2d/gravity2d.gen.hpp"
#include "ge/mod/launch2d/launch2d.gen.hpp"
#include "ge/mod/sprite2d/layered.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>

namespace {

namespace area2d = ge::mod::area2d;
namespace collision2d = ge::mod::collision2d;
namespace gravity2d = ge::mod::gravity2d;
namespace launch2d = ge::mod::launch2d;
namespace transform2d = ge::mod::transform2d;
using ge::ecs::Entity;

constexpr std::uint32_t ground = 1U;
constexpr std::uint32_t rock = 2U;
constexpr std::uint32_t hazard = 4U;
constexpr std::uint32_t goal = 8U;
constexpr std::uint32_t ball_layer = 16U;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    ge::mod::tag::install(app);
    ge::mod::camera2d::install(app);
    collision2d::install(app);
    gravity2d::install(app);
    area2d::install(app);
    ge::mod::sprite2d::install(app);
    launch2d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    app.world().insert_resource(ge::app::ActionNames{{"throw", "thrown", "landed", "lost"}});
    app.set_tick_rate(10); // a tick lasts 0.1 s
    return app;
}

Entity disc(ge::app::App& app, float x, float y, float radius, std::uint32_t layer) {
    const Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{x, y}));
    collision2d::Shape shape;
    shape.on = true;
    shape.radius = radius;
    shape.layer = layer;
    CHECK(app.world().insert(entity, shape));
    return entity;
}

launch2d::Thrown ball_thrown_right() {
    launch2d::Thrown thrown;
    thrown.action = 0U;
    thrown.thrown_action = 1U;
    thrown.landed_action = 2U;
    thrown.lost_action = 3U;
    thrown.speed = 100.0F;
    thrown.radius = 5.0F;
    thrown.lands_on = ground;
    thrown.bounces_on = rock;
    thrown.lost_on = hazard;
    thrown.caught_by = goal;
    thrown.bounce = 0.5F;
    thrown.back_ticks = 3U;
    return thrown;
}

Entity ball(ge::app::App& app, const launch2d::Thrown& thrown) {
    const Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{}));
    CHECK(app.world().insert(entity, transform2d::Velocity{}));
    CHECK(app.world().insert(entity, thrown));
    collision2d::Collider collider;
    collider.layer = ball_layer;
    CHECK(app.world().insert(entity, collider));
    gravity2d::Gravity gravity{0.0F, 0.0F};
    gravity.wells = true;
    gravity.all = true;
    CHECK(app.world().insert(entity, gravity));
    return entity;
}

/// Presses the throw for one tick, after one tick that lets the ball settle.
void let_go(ge::app::App& app) {
    app.run_frames(1);
    app.world().resource<ge::app::Actions>()->raise("throw");
    app.run_frames(1);
}

const launch2d::Thrown& state(ge::app::App& app, Entity entity) {
    return *app.world().get<launch2d::Thrown>(entity);
}

transform2d::Position place(ge::app::App& app, Entity entity) {
    return *app.world().get<transform2d::Position>(entity);
}

bool close(float a, float b) {
    return std::abs(a - b) < 0.01F;
}

} // namespace

TEST_CASE("launch2d: a body at rest stays put, then leaves in its direction") {
    ge::app::App app = game();
    const Entity thrown = ball(app, ball_thrown_right());
    app.run_frames(3);
    CHECK(place(app, thrown).x == 0.0F);
    let_go(app);
    CHECK(close(place(app, thrown).x, 10.0F));
    CHECK(state(app, thrown).throws == 1U);
    CHECK(!state(app, thrown).resting);
    app.run_frames(1);
    CHECK(app.world().resource<ge::app::Actions>()->pressed("thrown"));
    app.run_frames(2);
    CHECK(close(place(app, thrown).x, 40.0F));
}

TEST_CASE("launch2d: too little power, or a switched off body, is no throw") {
    ge::app::App app = game();
    launch2d::Thrown weak = ball_thrown_right();
    weak.power = 0.1F;
    weak.min_power = 0.2F;
    const Entity thrown = ball(app, weak);
    const Entity off = ball(app, ball_thrown_right());
    CHECK(app.world().insert(off, transform2d::Disabled{}));
    let_go(app);
    CHECK(state(app, thrown).throws == 0U);
    CHECK(state(app, off).throws == 0U);
}

TEST_CASE("launch2d: it lands on a shape and leaves from there, not into it") {
    ge::app::App app = game();
    disc(app, 100.0F, 0.0F, 20.0F, ground);
    const Entity thrown = ball(app, ball_thrown_right());
    let_go(app);
    app.run_frames(10);
    CHECK(state(app, thrown).resting);
    CHECK(state(app, thrown).landings == 1U);
    CHECK(close(place(app, thrown).x, 75.0F)); // against it: 100 - 20 - 5
    let_go(app);                               // to the right is into the disc
    CHECK(state(app, thrown).throws == 1U);
    app.world().get<launch2d::Thrown>(thrown)->dir_x = -1.0F;
    let_go(app);
    CHECK(state(app, thrown).throws == 2U);
    CHECK(close(place(app, thrown).x, 65.0F));
}

TEST_CASE("launch2d: it rides on what it rests on") {
    ge::app::App app = game();
    const Entity planet = disc(app, 0.0F, 26.0F, 20.0F, ground); // a unit short of touching
    const Entity thrown = ball(app, ball_thrown_right());
    app.run_frames(1);
    CHECK(close(place(app, thrown).y, 1.0F)); // put against it
    app.world().get<transform2d::Position>(planet)->x = 50.0F;
    app.run_frames(1);
    CHECK(close(place(app, thrown).x, 50.0F));
}

TEST_CASE("launch2d: it bounces off a rock, losing some speed") {
    ge::app::App app = game();
    disc(app, 60.0F, 0.0F, 20.0F, rock);
    const Entity thrown = ball(app, ball_thrown_right());
    let_go(app);
    app.run_frames(3); // at 40, into the disc: back to 35
    CHECK(state(app, thrown).bounces == 1U);
    CHECK(close(place(app, thrown).x, 35.0F));
    CHECK(close(app.world().get<transform2d::Velocity>(thrown)->x, -50.0F));
    app.run_frames(1);
    CHECK(close(place(app, thrown).x, 30.0F));
}

TEST_CASE("launch2d: it bounces off a segment too") {
    ge::app::App app = game();
    const Entity wall = app.world().spawn();
    CHECK(app.world().insert(wall, transform2d::Position{50.0F, -40.0F}));
    collision2d::Shape shape;
    shape.on = true;
    shape.round = false;
    shape.end_x = 50.0F;
    shape.end_y = 40.0F;
    shape.thickness = 10.0F;
    shape.layer = rock;
    CHECK(app.world().insert(wall, shape));
    launch2d::Thrown slower = ball_thrown_right();
    slower.speed = 80.0F; // (at 100 a tick would end right on the line, with no side to bounce to)
    const Entity thrown = ball(app, slower);
    let_go(app);
    app.run_frames(5);
    CHECK(state(app, thrown).bounces == 1U);
    CHECK(app.world().get<transform2d::Velocity>(thrown)->x < 0.0F);
}

TEST_CASE("launch2d: lost on a hazard, it comes back where it was thrown from") {
    ge::app::App app = game();
    disc(app, 60.0F, 0.0F, 20.0F, hazard);
    const Entity thrown = ball(app, ball_thrown_right());
    let_go(app);
    app.run_frames(3);
    CHECK(state(app, thrown).away);
    CHECK(state(app, thrown).losses == 1U);
    app.run_frames(1);
    CHECK(app.world().resource<ge::app::Actions>()->pressed("lost"));
    app.run_frames(2);
    CHECK(state(app, thrown).resting);
    CHECK(place(app, thrown).x == 0.0F);
}

TEST_CASE("launch2d: lost out of its area, or after too long a flight") {
    ge::app::App app = game();
    launch2d::Thrown fenced = ball_thrown_right();
    fenced.left = -50.0F;
    fenced.right = 25.0F;
    fenced.top = -50.0F;
    fenced.bottom = 50.0F;
    const Entity out = ball(app, fenced);
    launch2d::Thrown brief = ball_thrown_right();
    brief.flight_max = 0.35F;
    const Entity late = ball(app, brief);
    let_go(app);
    app.run_frames(1);
    CHECK(state(app, out).losses == 0U);
    app.run_frames(1);
    CHECK(state(app, out).losses == 1U);
    CHECK(state(app, late).losses == 0U);
    app.run_frames(1);
    CHECK(state(app, late).losses == 1U);
}

TEST_CASE("launch2d: caught, it glides to the middle of the goal and flies no more") {
    ge::app::App app = game();
    disc(app, 60.0F, 10.0F, 20.0F, goal);
    const Entity thrown = ball(app, ball_thrown_right());
    let_go(app);
    app.run_frames(60);
    CHECK(state(app, thrown).caught);
    CHECK(close(place(app, thrown).x, 60.0F));
    CHECK(close(place(app, thrown).y, 10.0F));
    let_go(app);
    CHECK(state(app, thrown).throws == 1U);
}

TEST_CASE("launch2d: made in flight, it lands by itself") {
    ge::app::App app = game();
    disc(app, 60.0F, 0.0F, 20.0F, ground);
    launch2d::Thrown dropped = ball_thrown_right();
    dropped.resting = false;
    const Entity thrown = ball(app, dropped);
    app.world().get<transform2d::Velocity>(thrown)->x = 50.0F;
    app.run_frames(10);
    CHECK(state(app, thrown).resting);
    CHECK(close(place(app, thrown).x, 35.0F));
}

namespace {

/// A sky with everything that bends a path: two planets, a moon, a wind and a rock.
void furnish(ge::app::App& app) {
    const Entity planet = disc(app, 200.0F, 90.0F, 30.0F, ground);
    CHECK(app.world().insert(planet, gravity2d::Well{80.0F, 0.0F, 30.0F, 1.0F}));
    const Entity moon = disc(app, 0.0F, 0.0F, 10.0F, rock);
    CHECK(app.world().insert(moon, gravity2d::Well{30.0F, 0.0F, 10.0F, 1.0F}));
    gravity2d::Orbit orbit;
    orbit.center_x = 120.0F;
    orbit.center_y = -60.0F;
    orbit.radius = 40.0F;
    orbit.period = 3.0F;
    CHECK(app.world().insert(moon, orbit));
    disc(app, 90.0F, 12.0F, 8.0F, rock);
    const Entity wind = app.world().spawn();
    CHECK(app.world().insert(wind, transform2d::Position{60.0F, 0.0F}));
    area2d::Area area;
    area.width = 60.0F;
    area.height = 200.0F;
    area.layers = ball_layer;
    area.push_y = -40.0F;
    CHECK(app.world().insert(wind, area));
}

} // namespace

TEST_CASE("launch2d: the path foreseen is the path flown, to the last bit") {
    for (std::uint32_t ticks = 1U; ticks <= 40U; ticks += 1U) {
        ge::app::App app = game();
        furnish(app);
        const Entity thrown = ball(app, ball_thrown_right());
        launch2d::Forecast forecast;
        forecast.ticks = ticks;
        CHECK(app.world().insert(thrown, forecast));
        app.run_frames(1);
        const launch2d::Forecast seen = *app.world().get<launch2d::Forecast>(thrown);
        CHECK(seen.ahead > 0U);
        app.world().resource<ge::app::Actions>()->raise("throw");
        app.run_frames(static_cast<std::uint32_t>(seen.ahead));
        CHECK(place(app, thrown).x == seen.end_x);
        CHECK(place(app, thrown).y == seen.end_y);
        CHECK(seen.stops == !(seen.ahead == ticks && !state(app, thrown).resting));
    }
}

TEST_CASE("launch2d: nothing is foreseen in flight, nor when it is not shown") {
    ge::app::App app = game();
    const Entity thrown = ball(app, ball_thrown_right());
    launch2d::Forecast forecast;
    forecast.ticks = 10U;
    CHECK(app.world().insert(thrown, forecast));
    app.run_frames(1);
    CHECK(app.world().get<launch2d::Forecast>(thrown)->ahead == 10U);
    CHECK(close(app.world().get<launch2d::Forecast>(thrown)->end_x, 100.0F));
    app.world().get<launch2d::Forecast>(thrown)->shown = false;
    app.run_frames(1);
    CHECK(app.world().get<launch2d::Forecast>(thrown)->ahead == 0U);
    app.world().get<launch2d::Forecast>(thrown)->shown = true;
    let_go(app);
    CHECK(app.world().get<launch2d::Forecast>(thrown)->ahead == 0U);
}

TEST_CASE("launch2d: the paths are drawn as dots, the last flight at rest only") {
    ge::app::App app = game();
    const Entity thrown = ball(app, ball_thrown_right());
    launch2d::Forecast forecast;
    forecast.ticks = 8U;
    forecast.every = 4U;
    forecast.atlas = 0U;
    CHECK(app.world().insert(thrown, forecast));
    launch2d::Trace trace;
    trace.every = 1U;
    trace.max = 3U;
    CHECK(app.world().insert(thrown, trace));
    auto& draws = ge::mod::sprite2d::layered_draws(app.world());
    app.run_frames(1);
    draws.items.clear();
    launch2d::draw(app.world());
    CHECK(draws.items.size() == 2U);
    disc(app, 60.0F, 0.0F, 10.0F, ground);
    let_go(app);
    draws.items.clear();
    launch2d::draw(app.world());
    CHECK(draws.items.empty()); // in flight
    app.run_frames(6);
    app.world().get<launch2d::Forecast>(thrown)->shown = false;
    draws.items.clear();
    launch2d::draw(app.world());
    CHECK(draws.items.size() == 3U); // the trace, at most max dots
    CHECK(app.world().insert(thrown, transform2d::Hidden{}));
    draws.items.clear();
    launch2d::draw(app.world());
    CHECK(draws.items.empty());
}
