#include "ge/app/app.hpp"
#include "ge/app/render.hpp"
#include "ge/app/time.hpp"
#include "ge/app/water.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/terrain3d/terrain3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/ground.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"
#include "ge/mod/water3d/surface.hpp"
#include "ge/mod/water3d/water3d.gen.hpp"

#include "../src/command.hpp"
#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <memory>
#include <optional>

namespace {

namespace terrain3d = ge::mod::terrain3d;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;
namespace water3d = ge::mod::water3d;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    transform3d::install(app);
    terrain3d::install(app);
    water3d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    return app;
}

bool near(float a, float b, float within = 1e-3F) {
    return std::abs(a - b) < within;
}

ge::ecs::Entity add_water(ge::app::App& app, const water3d::Water& water,
                          transform3d::Position at = {}) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, at));
    CHECK(app.world().insert(entity, water));
    return entity;
}

ge::ecs::Entity add_float(ge::app::App& app, const water3d::Floats& floats,
                          transform3d::Position at = {}) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, at));
    CHECK(app.world().insert(entity, floats));
    return entity;
}

/// A ground 60 by 60, `height` high everywhere.
void add_ground(ge::app::App& app, float height) {
    const ge::ecs::Entity entity = app.world().spawn();
    terrain3d::Terrain terrain;
    terrain.width = 60.0F;
    terrain.depth = 60.0F;
    CHECK(app.world().insert(entity, transform3d::Position{0.0F, height, 0.0F}));
    CHECK(app.world().insert(entity, terrain));
}

/// The surface over (x, z), that must be there.
water3d::Surface surface(const ge::app::App& app, float x, float z, double ahead = 0.0) {
    const std::optional<water3d::Surface> found = water3d::surface_at(app.world(), x, z, ahead);
    CHECK(found.has_value());
    return found.value_or(water3d::Surface{-1000.0F, -1000.0F, {}});
}

float height_of(ge::app::App& app, ge::ecs::Entity entity) {
    return app.world().get<transform3d::Position>(entity)->y;
}

} // namespace

TEST_CASE("water3d: still water is at the height of its entity, inside of its edges only") {
    ge::app::App app = game();
    water3d::Water pool;
    pool.width = 10.0F;
    pool.depth = 6.0F;
    pool.swell = 0.0F;
    const ge::ecs::Entity entity = add_water(app, pool, {5.0F, 2.0F, 0.0F});
    CHECK(near(surface(app, 9.0F, 2.0F).height, 2.0F));
    CHECK(!water3d::surface_at(app.world(), 11.0F, 0.0F).has_value());
    CHECK(!water3d::surface_at(app.world(), 5.0F, 3.5F).has_value());
    CHECK(app.world().insert(entity, transform2d::Disabled{}));
    CHECK(!water3d::surface_at(app.world(), 5.0F, 0.0F).has_value());
}

TEST_CASE("water3d: the highest water counts, and none where the ground is above it") {
    ge::app::App app = game();
    water3d::Water sea;
    sea.swell = 0.0F;
    add_water(app, sea);
    water3d::Water lake = sea;
    lake.width = 10.0F;
    lake.depth = 10.0F;
    add_water(app, lake, {0.0F, 4.0F, 0.0F});
    add_ground(app, 1.0F);
    app.run_frames(1);
    const water3d::Surface up = surface(app, 0.0F, 0.0F);
    CHECK(near(up.height, 4.0F));
    CHECK(near(up.deep, 3.0F));
    CHECK(!water3d::surface_at(app.world(), 20.0F, 0.0F).has_value());
    CHECK(surface(app, 500.0F, 0.0F).deep == water3d::Surface::bottomless);
}

TEST_CASE("water3d: waves die away over a shallow ground") {
    water3d::Water sea;
    sea.swell = 2.0F;
    const auto highest = [&sea](float ground) {
        ge::app::App app = game();
        add_water(app, sea);
        add_ground(app, ground);
        app.run_frames(1);
        float high = 0.0F;
        for (int i = -25; i < 25; i += 1) {
            const water3d::Surface there = surface(app, static_cast<float>(i), 3.0F);
            high = std::max(high, std::abs(there.height));
        }
        return high;
    };
    CHECK(highest(-20.0F) > 0.5F);
    CHECK(highest(-0.3F) < 0.15F);
}

TEST_CASE("water3d: what floats rides the waves and leans with them") {
    ge::app::App app = game();
    water3d::Water sea;
    sea.swell = 1.0F;
    add_water(app, sea);
    const ge::ecs::Entity cork = add_float(app, {-0.1F, 0.0F, 0.0F, 1.0F}, {3.0F, 9.0F, 4.0F});
    const ge::ecs::Entity ship = add_float(app, {0.0F, 0.0F, 18.0F, 0.0F}, {3.0F, 0.0F, 4.0F});
    float cork_low = 10.0F;
    float cork_high = -10.0F;
    float ship_low = 10.0F;
    float ship_high = -10.0F;
    for (int i = 0; i < 400; i += 1) {
        app.run_frames(1);
        cork_low = std::min(cork_low, height_of(app, cork));
        cork_high = std::max(cork_high, height_of(app, cork));
        ship_low = std::min(ship_low, height_of(app, ship));
        ship_high = std::max(ship_high, height_of(app, ship));
    }
    CHECK(cork_high - cork_low > 0.4F);
    CHECK(cork_high < 0.45F);
    CHECK(ship_high - ship_low < (cork_high - cork_low) * 0.8F);
    CHECK(app.world().has<transform3d::Orientation>(cork));
    CHECK(!app.world().has<transform3d::Orientation>(ship));
    // Deterministic: the same ticks give the same sea.
    ge::app::App again = game();
    add_water(again, sea);
    const ge::ecs::Entity twin = add_float(again, {-0.1F, 0.0F, 0.0F, 1.0F}, {3.0F, 9.0F, 4.0F});
    again.run_frames(400);
    CHECK(height_of(again, twin) == height_of(app, cork));
}

TEST_CASE("water3d: a boat runs aground, and stays where it is out of the water") {
    ge::app::App app = game();
    water3d::Water sea;
    sea.swell = 0.0F;
    add_water(app, sea);
    add_ground(app, -0.4F);
    const ge::ecs::Entity boat = add_float(app, {-0.6F, 0.1F, 2.0F, 0.5F});
    app.run_frames(2);
    CHECK(near(height_of(app, boat), -0.3F));
    ge::app::App dry = game();
    const ge::ecs::Entity alone = add_float(dry, {0.0F, 0.0F, 2.0F, 0.5F}, {0.0F, 7.0F, 0.0F});
    dry.run_frames(2);
    CHECK(near(height_of(dry, alone), 7.0F));
}

TEST_CASE("water3d: the waves stop with speed 0 and with a pause") {
    ge::app::App app = game();
    water3d::Water sea;
    sea.speed = 0.0F;
    const ge::ecs::Entity frozen = add_water(app, sea);
    sea.speed = 2.0F;
    const ge::ecs::Entity quick = add_water(app, sea);
    app.run_frames(60);
    CHECK(app.world().get<water3d::Water>(frozen)->time == 0.0);
    CHECK(near(static_cast<float>(app.world().get<water3d::Water>(quick)->time), 2.0F));
    app.world().resource<ge::app::Time>()->paused = true;
    app.run_frames(60);
    CHECK(near(static_cast<float>(app.world().get<water3d::Water>(quick)->time), 2.0F));
}

TEST_CASE("water3d: what is drawn: the relief under it, and foam around what stands in it") {
    ge::app::App app = game();
    water3d::Water sea;
    sea.red = 300U;
    sea.green = 16U;
    sea.blue = 0U;
    add_water(app, sea, {0.0F, 1.0F, 0.0F});
    add_ground(app, -2.0F);
    const ge::ecs::Entity rock = app.world().spawn();
    CHECK(app.world().insert(rock, transform3d::Position{4.0F, 0.0F, 5.0F}));
    CHECK(app.world().insert(rock, transform3d::Rotation{90.0F, 0.0F, 0.0F}));
    CHECK(app.world().insert(rock, transform3d::Scale{2.0F, 1.0F, 1.0F}));
    CHECK(app.world().insert(rock, water3d::Foam{3.0F, 1.0F, true, 0.5F, 0.8F}));
    const ge::ecs::Entity gone = app.world().spawn();
    CHECK(app.world().insert(gone, transform3d::Position{}));
    CHECK(app.world().insert(gone, water3d::Foam{}));
    CHECK(app.world().insert(gone, transform2d::Hidden{}));
    app.run_frames(1);
    const auto bodies = water3d::bodies_of(app.world());
    const ge::app::WaterCommand command = water3d::command_of(app.world(), bodies.front());
    CHECK(command.shallow == 0xFF1000FFU);
    CHECK(command.ground != nullptr);
    CHECK(command.center.y == 1.0F);
    const auto foams = water3d::foams_of(app.world());
    CHECK(foams.size() == 1U);
    CHECK(near(foams.front().half_width, 3.0F));
    CHECK(near(foams.front().half_depth, 0.5F));
    CHECK(near(foams.front().cosine, 0.0F));
    CHECK(near(foams.front().sine, 1.0F));
    CHECK(foams.front().round);
    // Drawn half way between two ticks, the waves are half a tick back.
    auto* time = app.world().resource<ge::app::Time>();
    time->interpolate = true;
    time->alpha = 0.5F;
    CHECK(command.seconds - water3d::command_of(app.world(), bodies.front()).seconds > 0.007F);
}

TEST_CASE("water3d: a Water is sent to the renderer with its foam, not when it is hidden") {
    ge::app::App app = game();
    const auto recorder = std::make_shared<ge::app::RecordingRenderer>();
    app.world().insert_resource(ge::app::RenderBackend{recorder});
    const ge::ecs::Entity sea = add_water(app, water3d::Water{}, {0.0F, 1.0F, 0.0F});
    const ge::ecs::Entity rock = app.world().spawn();
    CHECK(app.world().insert(rock, transform3d::Position{}));
    CHECK(app.world().insert(rock, water3d::Foam{}));
    app.run_frames(1);
    CHECK(recorder->water_draws().size() == 1U);
    CHECK(recorder->water_draws().front().foams.size() == 1U);
    recorder->clear();
    CHECK(app.world().insert(sea, transform2d::Hidden{}));
    app.run_frames(1);
    CHECK(recorder->water_draws().empty());
}

TEST_CASE("water3d: the surface can be asked for ahead of time, and is then where it was said") {
    ge::app::App app = game();
    water3d::Water sea;
    sea.swell = 1.0F;
    sea.speed = 1.5F;
    add_water(app, sea);
    app.run_frames(10);
    const water3d::Surface said = surface(app, 3.0F, 4.0F, 0.5);
    const water3d::Surface now = surface(app, 3.0F, 4.0F);
    app.run_frames(30);
    const water3d::Surface there = surface(app, 3.0F, 4.0F);
    CHECK(std::abs(said.height - there.height) < 1e-3F);
    CHECK(std::abs(now.height - there.height) > 0.01F);
}

TEST_CASE("water3d: what is attached to a hull follows it in the same tick") {
    ge::app::App app = game();
    water3d::Water sea;
    sea.swell = 1.0F;
    add_water(app, sea);
    const ge::ecs::Entity hull = add_float(app, {0.0F, 0.0F, 0.0F, 0.0F}, {3.0F, 0.0F, 4.0F});
    const ge::ecs::Entity oar = app.world().spawn();
    CHECK(app.world().insert(oar, transform3d::Position{}));
    CHECK(app.world().insert(oar, transform2d::Owner{hull.to_link()}));
    transform3d::Attach held;
    held.y = 0.5F;
    CHECK(app.world().insert(oar, held));
    for (int i = 0; i < 20; i += 1) {
        app.run_frames(1);
        CHECK(near(height_of(app, oar), height_of(app, hull) + 0.5F));
    }
}

TEST_CASE("water3d: what moves in the water leaves foam that spreads, fades and is gone") {
    ge::app::App app = game();
    water3d::Water sea;
    sea.swell = 0.0F;
    add_water(app, sea);
    const ge::ecs::Entity hull = app.world().spawn();
    CHECK(app.world().insert(hull, transform3d::Position{}));
    CHECK(app.world().insert(hull, transform3d::Velocity{0.0F, 0.0F, -2.0F}));
    water3d::Wake wake;
    wake.step = 0.5F;
    wake.life = 1.0F;
    wake.grow = 0.5F;
    CHECK(app.world().insert(hull, wake));
    app.run_frames(58);
    const auto behind = water3d::foams_of(app.world());
    CHECK(behind.size() == 3U);
    float widest = 0.0F;
    float narrowest = 10.0F;
    for (const ge::app::WaterFoam& foam : behind) {
        CHECK(foam.z < 0.0F);
        CHECK(foam.strength < 0.7F);
        widest = std::max(widest, foam.half_width);
        narrowest = std::min(narrowest, foam.half_width);
    }
    CHECK(widest > narrowest + 0.2F);
    // Put somewhere else, it did not swim there.
    app.world().get<transform3d::Position>(hull)->x = 50.0F;
    app.run_frames(1);
    for (const ge::app::WaterFoam& foam : water3d::foams_of(app.world())) {
        CHECK(foam.half_depth < 2.0F);
    }
    // Still, it leaves no more, and what it left goes.
    CHECK(app.world().insert(hull, transform3d::Velocity{}));
    app.run_frames(70);
    CHECK(water3d::foams_of(app.world()).empty());
}

TEST_CASE("water3d: a blade out of the water leaves no foam, nor where it was dipped again") {
    ge::app::App app = game();
    water3d::Water sea;
    sea.swell = 0.0F;
    add_water(app, sea);
    const ge::ecs::Entity blade = app.world().spawn();
    CHECK(app.world().insert(blade, transform3d::Position{0.0F, 0.5F, 0.0F}));
    CHECK(app.world().insert(blade, transform3d::Velocity{3.0F, 0.0F, 0.0F}));
    // At the end of an oar that is turned to the front.
    CHECK(app.world().insert(blade, transform3d::Rotation{90.0F, 0.0F, 0.0F}));
    water3d::Wake wake;
    wake.offset_x = 2.0F;
    CHECK(app.world().insert(blade, wake));
    app.run_frames(60);
    CHECK(water3d::foams_of(app.world()).empty());
    app.world().get<transform3d::Position>(blade)->y = -0.1F;
    app.run_frames(5);
    CHECK(water3d::foams_of(app.world()).empty());
    app.run_frames(15);
    const auto left = water3d::foams_of(app.world());
    CHECK(left.size() == 1U);
    CHECK(near(left.front().z, -2.0F));
}

TEST_CASE("water3d: the outline of an open hull keeps the water out, even without foam") {
    ge::app::App app = game();
    const ge::ecs::Entity hull = app.world().spawn();
    CHECK(app.world().insert(hull, transform3d::Position{}));
    water3d::Foam outline;
    outline.strength = 0.0F;
    CHECK(app.world().insert(hull, outline));
    CHECK(water3d::foams_of(app.world()).empty());
    outline.dry = true;
    outline.front = -1.0F;
    outline.back = 0.5F;
    CHECK(app.world().insert(hull, outline));
    const auto foams = water3d::foams_of(app.world());
    CHECK(foams.size() == 1U);
    CHECK(foams.front().dry);
    CHECK(foams.front().front == 0.0F);
    CHECK(foams.front().back == 0.5F);
}
