#include "ge/app/app.hpp"
#include "ge/app/render.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/spawn.hpp"
#include "ge/app/viewport.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/gravity2d/gravity2d.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/terrain2d/cells.hpp"
#include "ge/mod/terrain2d/terrain2d.gen.hpp"
#include "ge/mod/transform2d/frame.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <memory>
#include <numbers>
#include <utility>
#include <vector>

namespace {

namespace collision2d = ge::mod::collision2d;
namespace gravity2d = ge::mod::gravity2d;
namespace sprite2d = ge::mod::sprite2d;
namespace terrain2d = ge::mod::terrain2d;
namespace transform2d = ge::mod::transform2d;
namespace tag = ge::mod::tag;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    collision2d::install(app);
    tag::install(app);
    gravity2d::install(app);
    sprite2d::install(app);
    terrain2d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    return app;
}

/// A flat ground of 8-unit cells, 64 by 32, its top-left at (0, 0), solid from row 16 (y 128).
ge::ecs::Entity ground(ge::app::App& app, terrain2d::Terrain terrain = {}) {
    terrain.columns = 64U;
    terrain.rows = 32U;
    terrain.cell = 8.0F;
    terrain.surface = 16.0F;
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(entity, terrain));
    return entity;
}

/// A 10 by 20 body at (x, y), pulled down.
ge::ecs::Entity body(ge::app::App& app, float x, float y) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{x, y}));
    CHECK(app.world().insert(entity, transform2d::Velocity{}));
    CHECK(app.world().insert(entity, collision2d::Collider{10.0F, 20.0F, 2U, 0xFFFFFFFFU}));
    CHECK(app.world().insert(entity, collision2d::Body{}));
    CHECK(app.world().insert(entity, collision2d::Blocked{}));
    CHECK(app.world().insert(entity, gravity2d::Gravity{0.0F, 1000.0F, 0.0F}));
    return entity;
}

ge::ecs::Entity shape(ge::app::App& app, float x, float y, const terrain2d::Shape& made) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{x, y}));
    CHECK(app.world().insert(entity, made));
    return entity;
}

bool near(float a, float b) {
    return std::abs(a - b) < 0.05F;
}

} // namespace

TEST_CASE("terrain2d: a flat ground is solid below its surface, and a body lands on it") {
    ge::app::App app = game();
    const ge::ecs::Entity land = ground(app);
    const ge::ecs::Entity hero = body(app, 100.0F, 40.0F);
    app.run_frames(1);
    // 64 columns by the 16 rows under the surface.
    CHECK(app.world().get<terrain2d::Terrain>(land)->solid_cells == 64U * 16U);
    CHECK(app.world().get<terrain2d::Terrain>(land)->generated);
    app.run_frames(60);
    // The ground's top is y 128, the body is 20 tall: its middle rests at 118.
    CHECK(near(app.world().get<transform2d::Position>(hero)->y, 118.0F));
    CHECK(app.world().get<collision2d::Blocked>(hero)->below);
    CHECK(app.world().get<transform2d::Velocity>(hero)->y == 0.0F);
}

TEST_CASE("terrain2d: a bouncing body bounces on the ground, lower each time, then rests") {
    ge::app::App app = game();
    static_cast<void>(ground(app)); // its top at y 128
    const ge::ecs::Entity ball = body(app, 100.0F, 40.0F);
    app.world().get<collision2d::Body>(ball)->bounce = 0.5F;
    bool thrown_back = false;
    for (int frame = 0; frame < 60; frame += 1) {
        app.run_frames(1);
        thrown_back = thrown_back || app.world().get<transform2d::Velocity>(ball)->y < -100.0F;
    }
    CHECK(thrown_back);
    app.run_frames(120);
    CHECK(near(app.world().get<transform2d::Position>(ball)->y, 118.0F)); // at rest on it
    CHECK(app.world().get<transform2d::Velocity>(ball)->y == 0.0F);
}

TEST_CASE("terrain2d: a wall stops a walking body, a low step is climbed") {
    ge::app::App app = game();
    ground(app);
    // A wall 40 high at x 200..216, a step 8 high at x 300..400.
    shape(app, 208.0F, 108.0F, terrain2d::Shape{16.0F, 40.0F, 0.0F, true});
    const ge::ecs::Entity hero = body(app, 150.0F, 118.0F);
    for (int tick = 0; tick < 60; tick += 1) {
        app.world().get<transform2d::Velocity>(hero)->x = 120.0F;
        app.run_frames(1);
    }
    // Stopped against the wall's left side (x 200), its own half width (5) away.
    CHECK(near(app.world().get<transform2d::Position>(hero)->x, 195.0F));
    CHECK(app.world().get<collision2d::Blocked>(hero)->right);

    ge::app::App flat = game();
    ground(flat);
    shape(flat, 350.0F, 124.0F, terrain2d::Shape{100.0F, 8.0F, 0.0F, true});
    const ge::ecs::Entity walker = body(flat, 280.0F, 118.0F);
    for (int tick = 0; tick < 60; tick += 1) {
        flat.world().get<transform2d::Velocity>(walker)->x = 120.0F;
        flat.run_frames(1);
    }
    CHECK(flat.world().get<transform2d::Position>(walker)->x > 330.0F);
    CHECK(near(flat.world().get<transform2d::Position>(walker)->y, 110.0F));
}

namespace {

/// The dig of a tick: cells taken from the ground, then the body falls into the hole.
void check_carved(ge::app::App& app, ge::ecs::Entity land, ge::ecs::Entity drill,
                  ge::ecs::Entity hero) {
    const std::uint32_t carved = app.world().get<terrain2d::Digger>(drill)->removed;
    CHECK(carved > 10U);
    CHECK(app.world().get<terrain2d::Digger>(drill)->last == carved);
    CHECK(app.world().get<terrain2d::Terrain>(land)->solid_cells == 64U * 16U - carved);
    app.run_frames(30);
    CHECK(app.world().get<terrain2d::Digger>(drill)->last == 0U);
    CHECK(app.world().get<transform2d::Position>(hero)->y > 130.0F);
}

/// The first picture of a ground 20 cells deep: clear above, the ground's colour deep under, and
/// one sprite a part.
void check_first_picture(const ge::app::RecordingRenderer& renderer) {
    const auto& picture = renderer.images().begin()->second;
    // 64 cells of 4 pixels, and a pixel more on each side.
    CHECK(picture.width == 258);
    // Above the surface the picture is clear; deep under it, it is the ground's own colour.
    CHECK((picture.pixels[static_cast<std::size_t>(10 * 258 + 10)] & 0xFFU) == 0U);
    const std::uint32_t deep = picture.pixels[static_cast<std::size_t>(150 * 258 + 10)];
    const bool ground_colour = deep == 0x0E0E10FFU || (deep & 0xFFU) == 0xFFU;
    CHECK(ground_colour);
    std::size_t sprites = 0;
    for (const auto& command : renderer.commands()) {
        sprites += command.atlas >= ge::app::Renderer::first_made_image ? 1U : 0U;
    }
    CHECK(sprites == 2U);
}

/// The alpha of the cell just after a step of one cell, drawn smoothed over smooth cells.
std::uint32_t open_after_step(std::uint32_t smooth) {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game();
    app.world().insert_resource(ge::app::RenderBackend{renderer});
    terrain2d::Terrain terrain;
    terrain.columns = 64U;
    terrain.rows = 32U;
    terrain.surface = 10.0F;
    const ge::ecs::Entity land = app.world().spawn();
    CHECK(app.world().insert(land, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(land, terrain));
    terrain2d::Look look;
    look.smooth = smooth;
    CHECK(app.world().insert(land, look));
    terrain2d::Shape step;
    step.width = 32.0F * 8.0F;
    step.height = 8.0F;
    step.fill = false;
    shape(app, 48.0F * 8.0F, 10.5F * 8.0F, step);
    app.run_frames(1);
    CHECK(renderer->images().size() == 1U);
    const auto& picture = renderer->images().begin()->second;
    // The middle of cell (33, 10): 4 pixels a cell, a pixel more on the left and the top.
    const std::size_t at = (std::size_t{10 * 4 + 2 + 1} * static_cast<std::size_t>(picture.width)) +
                           std::size_t{33 * 4 + 2 + 1};
    return picture.pixels[at] & 0xFFU;
}

/// How many pixels of the row of cells just over the ground are drawn, with tufts that tall.
std::size_t drawn_over_ground(float tufts) {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game();
    app.world().insert_resource(ge::app::RenderBackend{renderer});
    terrain2d::Terrain terrain;
    terrain.columns = 64U;
    terrain.rows = 32U;
    terrain.surface = 10.0F;
    const ge::ecs::Entity land = app.world().spawn();
    CHECK(app.world().insert(land, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(land, terrain));
    terrain2d::Look look;
    look.tufts = tufts;
    CHECK(app.world().insert(land, look));
    app.run_frames(1);
    const auto& picture = renderer->images().begin()->second;
    std::size_t drawn = 0;
    // Row 9 of cells, its middle (4 pixels a cell, a pixel more at the top).
    const std::size_t row = std::size_t{9 * 4 + 2 + 1} * static_cast<std::size_t>(picture.width);
    for (std::size_t x = 0; x < static_cast<std::size_t>(picture.width); x += 1) {
        drawn += (picture.pixels[row + x] & 0xFFU) > 0U ? 1U : 0U;
    }
    return drawn;
}

/// How many shades the body of a ground 20 cells deep is drawn in, deep under its top, with
/// this look (one when it has no pattern; grain off).
std::size_t shades_deep(const terrain2d::Look& made, bool hard = false) {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game();
    app.world().insert_resource(ge::app::RenderBackend{renderer});
    terrain2d::Terrain terrain;
    terrain.columns = 64U;
    terrain.rows = 64U;
    terrain.surface = 4.0F;
    terrain.hard = hard;
    const ge::ecs::Entity land = app.world().spawn();
    CHECK(app.world().insert(land, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(land, terrain));
    terrain2d::Look look = made;
    look.grain = 0.0F;
    CHECK(app.world().insert(land, look));
    app.run_frames(1);
    std::vector<std::uint32_t> seen;
    for (const auto& [image, picture] : renderer->images()) {
        // Rows 20 to 60 of cells: deep under the top, away from the lit lip.
        const auto height = static_cast<std::size_t>(picture.height);
        for (std::size_t y = 80U; y < std::min<std::size_t>(240U, height);
             y += 1) { // rows 20 to 60
            for (std::size_t x = 1; x + 1 < static_cast<std::size_t>(picture.width); x += 1) {
                const std::uint32_t pixel =
                    picture.pixels[(y * static_cast<std::size_t>(picture.width)) + x];
                if ((pixel & 0xFFU) == 0xFFU &&
                    std::find(seen.begin(), seen.end(), pixel) == seen.end()) {
                    seen.push_back(pixel);
                }
            }
        }
        static_cast<void>(image);
    }
    return seen.size();
}

/// A dig under four cells in the air, with crumble reach.
void dig_under_crumbs(std::uint32_t reach) {
    ge::app::App app = game();
    terrain2d::Terrain made;
    made.crumble = reach;
    ground(app, made);
    // Four cells in the air just over the ground, too few to be drawn smoothed over 2 cells.
    shape(app, 200.0F, 104.0F, terrain2d::Shape{16.0F, 16.0F, 0.0F, true});
    app.run_frames(1);
    const ge::ecs::Entity drill = app.world().spawn();
    CHECK(app.world().insert(drill, transform2d::Position{200.0F, 130.0F}));
    CHECK(app.world().insert(drill, terrain2d::Digger{10.0F}));
    app.run_frames(1);
    const terrain2d::Grid& grid = app.world().resource<terrain2d::Cells>()->grids.begin()->second;
    CHECK(grid.at(grid.column_of(200.0F), grid.row_of(104.0F)) == (reach == 0U));
    CHECK(grid.at(grid.column_of(400.0F), grid.row_of(140.0F))); // far from the dig: kept
    CHECK(grid.at(grid.column_of(200.0F), grid.row_of(180.0F))); // deep in the ground: kept
}
/// A tick with nothing changed remakes nothing; a dig remakes only the part that was dug.
void remade_where_dug(ge::app::App& app, const ge::app::RecordingRenderer& renderer,
                      std::size_t made) {
    app.run_frames(1);
    CHECK(renderer.image_updates() == made); // nothing changed: nothing remade
    const ge::ecs::Entity drill = app.world().spawn();
    CHECK(app.world().insert(drill, transform2d::Position{40.0F, 170.0F}));
    CHECK(app.world().insert(drill, terrain2d::Digger{12.0F}));
    app.run_frames(1);
    // Only the part that was dug, and only round its hole.
    CHECK(renderer.image_updates() + renderer.image_parts() == made + 1U);
}

} // namespace

TEST_CASE("terrain2d: a digger carves a hole and the body falls into it") {
    ge::app::App app = game();
    const ge::ecs::Entity land = ground(app);
    const ge::ecs::Entity hero = body(app, 100.0F, 118.0F);
    app.run_frames(5);
    const ge::ecs::Entity drill = app.world().spawn();
    CHECK(app.world().insert(drill, transform2d::Position{100.0F, 140.0F}));
    CHECK(app.world().insert(drill, terrain2d::Digger{24.0F}));
    CHECK(app.world().insert(drill, transform2d::Disabled{}));
    app.run_frames(1);
    CHECK(app.world().get<terrain2d::Digger>(drill)->removed == 0U);
    CHECK(app.world().remove<transform2d::Disabled>(drill));
    app.run_frames(1);
    check_carved(app, land, drill, hero);
}

TEST_CASE("terrain2d: a round terrain is a disc, and a body stands on its top") {
    ge::app::App app = game();
    terrain2d::Terrain rock;
    rock.round = true;
    const ge::ecs::Entity land = app.world().spawn();
    rock.columns = 40U;
    rock.rows = 40U;
    rock.cell = 8.0F;
    rock.surface = 4.0F; // a disc of radius 16 cells: its top at row 4, y 32
    CHECK(app.world().insert(land, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(land, rock));
    const ge::ecs::Entity hero = body(app, 160.0F, 0.0F);
    app.run_frames(60);
    const std::uint32_t solid = app.world().get<terrain2d::Terrain>(land)->solid_cells;
    // About pi × 16², give or take the cells along the edge.
    CHECK(solid > 760U);
    CHECK(solid < 850U);
    CHECK(near(app.world().get<transform2d::Position>(hero)->y, 22.0F));
}

TEST_CASE("terrain2d: a carved shape opens a gap; a removed terrain is forgotten") {
    ge::app::App app = game();
    const ge::ecs::Entity land = ground(app);
    const ge::ecs::Entity gap =
        shape(app, 100.0F, 160.0F, terrain2d::Shape{32.0F, 64.0F, 0.0F, false});
    const ge::ecs::Entity hero = body(app, 100.0F, 100.0F);
    app.run_frames(40);
    CHECK(app.world().get<terrain2d::Shape>(gap)->applied);
    CHECK(app.world().get<transform2d::Position>(hero)->y > 150.0F);
    CHECK(app.world().resource<terrain2d::Cells>()->grids.size() == 1U);
    app.world().despawn(land);
    app.run_frames(1);
    CHECK(app.world().resource<terrain2d::Cells>()->grids.empty());
}

TEST_CASE("terrain2d: a sloped shape leans its sides: a cut opening upward, a mound widening") {
    ge::app::App app = game();
    const ge::ecs::Entity land = ground(app);
    terrain2d::Shape cut{96.0F, 96.0F, 0.0F, false};
    cut.slope = -1.0F; // 192 wide at its top (y 152), 0 at its bottom (y 248)
    shape(app, 256.0F, 200.0F, cut);
    terrain2d::Shape mound{32.0F, 64.0F, 0.0F, true};
    mound.slope = 1.0F; // 0 wide at its top (y 32), 64 at its bottom (y 96), in the air
    shape(app, 64.0F, 64.0F, mound);
    app.run_frames(2);
    const auto& grid = app.world().resource<terrain2d::Cells>()->grids.at(land.to_link());
    const auto solid = [&grid](float x, float y) {
        return grid.at(grid.column_of(x), grid.row_of(y));
    };
    CHECK(!solid(172.0F, 156.0F)); // wide at the top
    CHECK(solid(172.0F, 236.0F));  // left alone lower down: a leaning bank
    CHECK(!solid(252.0F, 236.0F)); // its middle carved down to the bottom
    CHECK(solid(196.0F, 196.0F));  // halfway down, 48 from its middle: outside
    CHECK(!solid(212.0F, 196.0F));
    CHECK(solid(36.0F, 92.0F));  // the mound wide at its foot
    CHECK(!solid(36.0F, 44.0F)); // narrow at its top
    CHECK(solid(64.0F, 60.0F));
}

TEST_CASE("terrain2d: a Look terrain is drawn as pictures, remade only where it is dug") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game();
    app.world().insert_resource(ge::app::RenderBackend{renderer});
    terrain2d::Terrain terrain;
    terrain.columns = 128U; // two parts across, one down
    terrain.rows = 40U;
    terrain.surface = 20.0F;
    const ge::ecs::Entity land = app.world().spawn();
    CHECK(app.world().insert(land, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(land, terrain));
    CHECK(app.world().insert(land, terrain2d::Look{}));
    app.run_frames(1);
    CHECK(renderer->images().size() == 2U);
    const std::size_t made = renderer->image_updates();
    check_first_picture(*renderer);
    remade_where_dug(app, *renderer, made);
    app.world().despawn(land);
    app.run_frames(2);
    CHECK(renderer->images().empty());
}

TEST_CASE("terrain2d: dug, a picture made again round its hole is the one made whole") {
    // The same ground dug in two games: one drawn before (its picture made again only round the
    // hole), one drawn only after (made whole). Lit tops, smoothing, tufts and patterns alike.
    terrain2d::Look look;
    look.pixels = 3U;
    look.smooth = 2U;
    look.lip = 20.0F;
    look.tufts = 14.0F;
    look.strata = 0.5F;
    look.pebbles = 0.4F;
    look.cracks = 0.6F;
    const auto pictures = [&look](bool drawn_before) {
        auto renderer = std::make_shared<ge::app::RecordingRenderer>();
        ge::app::App app = game();
        app.world().insert_resource(ge::app::RenderBackend{renderer});
        terrain2d::Terrain terrain;
        terrain.columns = 128U;
        terrain.rows = 40U;
        terrain.surface = 20.0F;
        const ge::ecs::Entity land = app.world().spawn();
        CHECK(app.world().insert(land, transform2d::Position{0.0F, 0.0F}));
        CHECK(app.world().insert(land, terrain));
        CHECK(app.world().insert(land, look));
        if (drawn_before) {
            app.run_frames(1);
        }
        const ge::ecs::Entity drill = app.world().spawn();
        CHECK(app.world().insert(drill, transform2d::Position{300.0F, 165.0F}));
        CHECK(app.world().insert(drill, terrain2d::Digger{30.0F}));
        app.run_frames(1);
        CHECK(app.world().despawn(drill));
        app.run_frames(1);
        return std::make_pair(renderer->images(), renderer->image_parts());
    };
    const auto [remade, parts] = pictures(true);
    const auto [whole, none] = pictures(false);
    CHECK(parts >= 1U);
    CHECK(none == 0U);
    CHECK(remade.size() == whole.size());
    for (const auto& [index, picture] : whole) {
        const auto found = remade.find(index);
        CHECK(found != remade.end());
        CHECK(found->second.pixels == picture.pixels);
    }
}

TEST_CASE("terrain2d: a smoothed Look draws a step of one cell as a slope") {
    // A ground solid from row 10 on its left half, from row 11 on its right half: a step of one
    // cell at column 32. Drawn as it is, the cell just after the step, in row 10, is open; drawn
    // smoothed over 3 cells, the step becomes a slope that reaches into it.
    CHECK(open_after_step(0U) == 0U);
    CHECK(open_after_step(3U) > 0U);
}

TEST_CASE("terrain2d: a Look with tufts grows blades over the surfaces that face up") {
    CHECK(drawn_over_ground(0.0F) == 0U);
    const std::size_t blades = drawn_over_ground(16.0F);
    CHECK(blades > 20U);
    CHECK(blades < 256U); // not every column: tuft_density of them
}

TEST_CASE("terrain2d: strata, pebbles and cracks pattern the body of the ground") {
    const terrain2d::Look plain;
    CHECK(shades_deep(plain) == 1U); // off by default: one colour
    terrain2d::Look strata;
    strata.strata = 1.0F;
    CHECK(shades_deep(strata) > 8U);
    terrain2d::Look pebbles;
    pebbles.pebbles = 0.6F;
    CHECK(shades_deep(pebbles) > 3U);
    terrain2d::Look cracks;
    cracks.cracks = 1.0F;
    CHECK(shades_deep(cracks) > 3U);
}

TEST_CASE("terrain2d: veins show only in the ground that cannot be dug") {
    terrain2d::Look veins;
    veins.veins = 1.0F;
    CHECK(shades_deep(veins) == 1U);      // soft ground: no veins
    CHECK(shades_deep(veins, true) > 3U); // a hard terrain shows them
}

TEST_CASE("terrain2d: a hard terrain cannot be dug") {
    ge::app::App app = game();
    terrain2d::Terrain made;
    made.hard = true;
    ground(app, made);
    app.run_frames(1);
    const ge::ecs::Entity drill = app.world().spawn();
    CHECK(app.world().insert(drill, transform2d::Position{100.0F, 160.0F}));
    CHECK(app.world().insert(drill, terrain2d::Digger{24.0F}));
    app.run_frames(2);
    CHECK(app.world().get<terrain2d::Digger>(drill)->removed == 0U);
}

TEST_CASE("terrain2d: the cells of a hard shape cannot be dug") {
    ge::app::App app = game();
    const ge::ecs::Entity land = ground(app);
    terrain2d::Shape bedrock{64.0F, 64.0F, 0.0F, true};
    bedrock.hard = true;
    shape(app, 100.0F, 160.0F, bedrock);
    app.run_frames(1);
    const ge::ecs::Entity drill = app.world().spawn();
    CHECK(app.world().insert(drill, transform2d::Position{100.0F, 140.0F}));
    CHECK(app.world().insert(drill, terrain2d::Digger{24.0F}));
    app.run_frames(1);
    CHECK(app.world().get<terrain2d::Digger>(drill)->removed == 0U);
    // Beside it, the ground is dug as before.
    app.world().get<transform2d::Position>(drill)->x = 300.0F;
    app.run_frames(1);
    CHECK(app.world().get<terrain2d::Digger>(drill)->removed > 10U);
    const terrain2d::Grid& grid = app.world().resource<terrain2d::Cells>()->grids.begin()->second;
    CHECK(grid.at(grid.column_of(100.0F), grid.row_of(140.0F)));
    static_cast<void>(land);
}

TEST_CASE("terrain2d: with crumble, a dig takes the crumbs a smoothed drawing would not show") {
    dig_under_crumbs(0U);
    dig_under_crumbs(2U);
}

TEST_CASE("terrain2d: with stick, a walking body stays on the ground down a low step") {
    for (const bool stick : {false, true}) {
        ge::app::App app = game();
        terrain2d::Terrain made;
        made.stick = stick;
        ground(app, made);
        shape(app, 300.0F, 132.0F, terrain2d::Shape{200.0F, 8.0F, 0.0F, false}); // one cell lower
        const ge::ecs::Entity walker = body(app, 150.0F, 118.0F);
        app.run_frames(10);
        bool left_the_ground = false;
        for (int tick = 0; tick < 100; tick += 1) {
            app.world().get<transform2d::Velocity>(walker)->x = 120.0F;
            app.run_frames(1);
            left_the_ground =
                left_the_ground || !app.world().get<collision2d::Blocked>(walker)->below;
        }
        CHECK(left_the_ground == !stick); // without stick, it falls off the step
        CHECK(near(app.world().get<transform2d::Position>(walker)->y, 126.0F));
    }
}

TEST_CASE("terrain2d: with smooth, a body walks up steps of cells as an even slope") {
    for (const std::uint32_t blur : {0U, 2U}) {
        ge::app::App app = game();
        terrain2d::Terrain made;
        made.smooth = blur;
        made.stick = true;
        ground(app, made);
        // A stair: one cell higher every two columns, from x 160.
        for (int step = 0; step < 8; step += 1) {
            const terrain2d::Shape stair{16.0F, 8.0F * static_cast<float>(step + 1), 0.0F, true};
            shape(app, 168.0F + (16.0F * static_cast<float>(step)),
                  128.0F - (4.0F * static_cast<float>(step + 1)), stair);
        }
        const ge::ecs::Entity walker = body(app, 100.0F, 118.0F);
        app.run_frames(10);
        float biggest = 0.0F; // the largest move up in one tick while it climbs
        float before = app.world().get<transform2d::Position>(walker)->y;
        for (int tick = 0; tick < 40; tick += 1) {
            app.world().get<transform2d::Velocity>(walker)->x = 120.0F;
            app.run_frames(1);
            const float now = app.world().get<transform2d::Position>(walker)->y;
            biggest = std::max(biggest, before - now);
            before = now;
        }
        CHECK(app.world().get<transform2d::Position>(walker)->x > 160.0F); // it went up
        // Cells: a whole step at once; smoothed: a little each tick (2 units forward, 1 up).
        CHECK((biggest > 6.0F) == (blur == 0U));
    }
}

TEST_CASE("terrain2d: with a view, only what can be seen is painted, one more part a frame") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game();
    app.world().insert_resource(ge::app::RenderBackend{renderer});
    // A small view (100 by 100 pixels) on the left of a ground of eight parts across.
    app.world().insert_resource(ge::app::Viewport{100, 100});
    app.world().insert_resource(ge::app::CameraView{50.0F, 150.0F, 1.0F});
    terrain2d::Terrain terrain;
    terrain.columns = 512U; // eight parts of 64 cells (512 units) across, one down
    terrain.rows = 40U;
    terrain.surface = 20.0F;
    const ge::ecs::Entity land = app.world().spawn();
    CHECK(app.world().insert(land, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(land, terrain));
    CHECK(app.world().insert(land, terrain2d::Look{}));
    app.run_frames(1);
    CHECK(renderer->images().size() == 2U); // the part seen and the one beside it
    app.run_frames(3);
    CHECK(renderer->images().size() == 2U);                   // not the far ones
    app.world().resource<ge::app::CameraView>()->x = 2000.0F; // looking further on
    app.run_frames(1);
    // The two parts it sees at once (never shown unpainted), and one more around them a frame.
    CHECK(renderer->images().size() == 5U);
    app.run_frames(1);
    CHECK(renderer->images().size() == 6U); // ... until the view and around it are covered
}

namespace {

/// What a walk around a round terrain went through: the turn made around it (degrees), and how
/// near and how far from its middle the body went.
struct Round {
    float turned = 0.0F;
    float nearest = 1.0e9F;
    float furthest = 0.0F;
    bool always_on_ground = true;
};

/// A local body that falls toward the middle of a round terrain (a disc of radius 128 around
/// (160, 160)), stands on its top and walks along its own right for ticks ticks.
Round walk_around(std::uint32_t ticks) {
    ge::app::App app = game();
    terrain2d::Terrain rock;
    rock.round = true;
    rock.columns = 40U;
    rock.rows = 40U;
    rock.cell = 8.0F;
    rock.surface = 4.0F;
    rock.climb = 8.0F; // a cell: a step of the edge, seen aslant
    rock.stick = true;
    const ge::ecs::Entity land = app.world().spawn();
    CHECK(app.world().insert(land, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(land, rock));
    const ge::ecs::Entity middle = app.world().spawn();
    CHECK(app.world().insert(middle, transform2d::Position{160.0F, 160.0F}));
    CHECK(app.world().insert(middle, gravity2d::Well{1000.0F, 0.0F}));
    const ge::ecs::Entity hero = body(app, 160.0F, 20.0F);
    gravity2d::Gravity fall{0.0F, 0.0F, 0.0F};
    fall.wells = true;
    fall.orient = true;
    *app.world().get<gravity2d::Gravity>(hero) = fall;
    app.world().get<collision2d::Body>(hero)->local = true;
    // A square box: it is not turned with the body, so a long one would dig in aslant.
    app.world().get<collision2d::Collider>(hero)->height = 10.0F;
    CHECK(app.world().insert(hero, transform2d::Rotation{0.0F}));
    app.run_frames(30); // lands on its top
    Round round;
    float before = std::atan2(app.world().get<transform2d::Position>(hero)->y - 160.0F,
                              app.world().get<transform2d::Position>(hero)->x - 160.0F);
    for (std::uint32_t tick = 0; tick < ticks; tick += 1) {
        auto& speed = *app.world().get<transform2d::Velocity>(hero);
        const auto frame = transform2d::Frame::of(app.world(), hero);
        transform2d::Velocity own = frame.to_local(speed.x, speed.y);
        own.x = 120.0F; // walks along its own right
        speed = frame.to_world(own.x, own.y);
        app.run_frames(1);
        const transform2d::Position at = *app.world().get<transform2d::Position>(hero);
        const float distance = std::hypot(at.x - 160.0F, at.y - 160.0F);
        round.nearest = std::min(round.nearest, distance);
        round.furthest = std::max(round.furthest, distance);
        round.always_on_ground =
            round.always_on_ground && app.world().get<collision2d::Blocked>(hero)->below;
        const float now = std::atan2(at.y - 160.0F, at.x - 160.0F);
        round.turned += std::remainder(now - before, 2.0F * std::numbers::pi_v<float>) * 180.0F /
                        std::numbers::pi_v<float>;
        before = now;
    }
    return round;
}

} // namespace

TEST_CASE("terrain2d: a local body walks all the way around a round terrain, on its ground") {
    const Round round = walk_around(480U); // 8 s at 120: more than once around
    CHECK(round.turned > 360.0F);
    CHECK(round.always_on_ground);
    CHECK(round.nearest > 125.0F);  // never inside it (its feet stay on the edge, radius 128)
    CHECK(round.furthest < 150.0F); // never off it
}

TEST_CASE("terrain2d: a terrain whose entity moves takes its cells along") {
    ge::app::App app = game();
    const ge::ecs::Entity land = ground(app);
    app.run_frames(1);
    app.world().get<transform2d::Position>(land)->x = 1000.0F;
    app.run_frames(1);
    const terrain2d::Grid& grid = app.world().resource<terrain2d::Cells>()->grids.begin()->second;
    CHECK(grid.x == 1000.0F);
    CHECK(grid.at(grid.column_of(1100.0F), grid.row_of(200.0F)));               // its ground, moved
    CHECK(app.world().get<terrain2d::Terrain>(land)->solid_cells == 64U * 16U); // not remade
}

TEST_CASE("terrain2d: grids of the world, side by side, make one ground") {
    ge::app::App app = game();
    terrain2d::Terrain made;
    made.columns = 40U;
    made.rows = 60U;
    made.cell = 8.0F;
    made.world = true;
    made.surface = 20.0F; // world y 160
    made.amplitude = 6.0F;
    made.wavelength = 10.0F;
    made.relief = 4.0F;
    made.seed = 5U;
    made.hard_rows = 2U;
    const auto piece = [&](float x) {
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Position{x, -80.0F}));
        CHECK(app.world().insert(entity, made));
        return entity;
    };
    const ge::ecs::Entity left = piece(0.0F);
    const ge::ecs::Entity right = piece(32.0F * 8.0F); // overlaps the left one by 8 columns
    app.run_frames(1);
    const auto& cells = app.world().resource<terrain2d::Cells>()->grids;
    const auto& a = cells.at(left.to_link());
    const auto& b = cells.at(right.to_link());
    for (std::int64_t column = 32; column < 40; column += 1) {
        for (std::int64_t row = 0; row < 58; row += 1) {
            CHECK(a.at(column, row) == b.at(column - 32, row));
        }
    }
    CHECK(a.solid[a.index(3, 59)] == terrain2d::hard_cell);
}

TEST_CASE("terrain2d: caves and galleries open the rock under the surface only") {
    ge::app::App app = game();
    terrain2d::Terrain made;
    made.columns = 200U;
    made.rows = 120U;
    made.cell = 8.0F;
    made.surface = 10.0F;
    made.caves = 0.4F;
    made.cave_size = 12.0F;
    made.cave_depth = 6.0F;
    made.tunnels = 0.5F;
    made.tunnel_size = 30.0F;
    made.seed = 9U;
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(entity, made));
    app.run_frames(1);
    const auto& grid = app.world().resource<terrain2d::Cells>()->grids.at(entity.to_link());
    std::uint32_t open = 0U;
    for (std::int64_t column = 0; column < 200; column += 1) {
        for (std::int64_t row = 10; row < 16; row += 1) {
            CHECK(grid.at(column, row)); // the first rows under the surface stay whole
        }
        for (std::int64_t row = 16; row < 120; row += 1) {
            open += grid.at(column, row) ? 0U : 1U;
        }
    }
    CHECK(open > 2000U);  // hollows
    CHECK(open < 15000U); // but rock remains
}

TEST_CASE("terrain2d: a Settle puts its entity on the ground, from above or from inside it") {
    ge::app::App app = game();
    static_cast<void>(ground(app)); // solid from y 128
    const auto settled = [&](float y, float offset) {
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Position{100.0F, y}));
        terrain2d::Settle settle;
        settle.offset_y = offset;
        CHECK(app.world().insert(entity, settle));
        return entity;
    };
    const ge::ecs::Entity above = settled(10.0F, 0.0F);
    const ge::ecs::Entity inside = settled(200.0F, -20.0F);
    const ge::ecs::Entity away = settled(-500.0F, 0.0F);
    app.world().get<transform2d::Position>(away)->x = 5000.0F; // no ground in its column
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Position>(above)->y, 128.0F));
    CHECK(near(app.world().get<transform2d::Position>(inside)->y, 108.0F));
    CHECK(app.world().get<terrain2d::Settle>(above)->settled);
    CHECK(!app.world().get<terrain2d::Settle>(away)->settled);
}

TEST_CASE("terrain2d: a lasting Shape is made in the terrains built after it") {
    ge::app::App app = game();
    terrain2d::Shape hole;
    hole.radius = 20.0F;
    hole.fill = false;
    hole.lasting = true;
    static_cast<void>(shape(app, 100.0F, 140.0F, hole));
    app.run_frames(1);
    const ge::ecs::Entity later = ground(app);
    app.run_frames(1);
    const auto& grid = app.world().resource<terrain2d::Cells>()->grids.at(later.to_link());
    CHECK(!grid.at(grid.column_of(100.0F), grid.row_of(140.0F)));
    CHECK(grid.at(grid.column_of(300.0F), grid.row_of(140.0F)));
}

TEST_CASE("terrain2d: a Settle far above or below the grid is looked for from its top") {
    ge::app::App app = game();
    static_cast<void>(ground(app)); // rows 0 to 31 from y 0, solid from y 128
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{100.0F, 9000.0F}));
    CHECK(app.world().insert(entity, terrain2d::Settle{}));
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Position>(entity)->y, 128.0F));
}

TEST_CASE(
    "terrain2d: a Liquid fills the bottom of its hollow, and pours into what is dug under it") {
    ge::app::App app = game();
    const ge::ecs::Entity land = ground(app); // solid from y 128
    terrain2d::Shape hollow;                  // a basin: 10 columns, 4 rows deep
    hollow.width = 80.0F;
    hollow.height = 32.0F;
    hollow.fill = false;
    static_cast<void>(shape(app, 200.0F, 144.0F, hollow));
    const ge::ecs::Entity pond = app.world().spawn();
    CHECK(app.world().insert(pond, transform2d::Position{200.0F, 140.0F}));
    terrain2d::Liquid water;
    water.volume = 20U; // two rows of the basin
    CHECK(app.world().insert(pond, water));
    app.run_frames(1);
    const auto& grid = app.world().resource<terrain2d::Cells>()->grids.at(land.to_link());
    CHECK(app.world().get<terrain2d::Liquid>(pond)->cells == 20U);
    CHECK(grid.wet_at(grid.column_of(200.0F), grid.row_of(156.0F)));  // its bottom row
    CHECK(grid.wet_at(grid.column_of(170.0F), grid.row_of(148.0F)));  // the row over it
    CHECK(!grid.wet_at(grid.column_of(200.0F), grid.row_of(132.0F))); // the top of the basin
    // A body in it: slowed and lifted, and it knows how deep it is.
    const ge::ecs::Entity swimmer = body(app, 200.0F, 154.0F);
    app.world().get<gravity2d::Gravity>(swimmer)->y = 0.0F;
    app.world().get<transform2d::Velocity>(swimmer)->x = 100.0F;
    CHECK(app.world().insert(swimmer, terrain2d::Immersed{}));
    app.world().get<terrain2d::Liquid>(pond)->lift = 600.0F;
    app.run_frames(1);
    CHECK(app.world().get<terrain2d::Immersed>(swimmer)->inside);
    CHECK(app.world().get<terrain2d::Immersed>(swimmer)->depth > 5.0F);
    CHECK(app.world().get<transform2d::Velocity>(swimmer)->x < 100.0F);
    // A well dug under it: the water runs down into it, little by little, as much as there
    // was; the basin above empties.
    app.world().despawn(swimmer);
    terrain2d::Shape well;
    well.width = 32.0F;
    well.height = 80.0F;
    well.fill = false;
    static_cast<void>(shape(app, 200.0F, 200.0F, well));
    app.run_frames(2);
    const auto& after = app.world().resource<terrain2d::Cells>()->grids.at(land.to_link());
    CHECK(!after.wet_at(after.column_of(200.0F), after.row_of(230.0F))); // not there at once
    app.run_frames(400);
    CHECK(after.wet_at(after.column_of(200.0F), after.row_of(230.0F)));  // down the well
    CHECK(!after.wet_at(after.column_of(170.0F), after.row_of(156.0F))); // the basin empty
    const std::uint32_t left = app.world().get<terrain2d::Liquid>(pond)->cells;
    CHECK(left >= 19U && left <= 20U); // as much as there was
}

TEST_CASE("terrain2d: a kept Settle settles again when the ground under it is gone") {
    ge::app::App app = game();
    static_cast<void>(ground(app)); // solid from y 128
    const ge::ecs::Entity tree = app.world().spawn();
    CHECK(app.world().insert(tree, transform2d::Position{100.0F, 10.0F}));
    terrain2d::Settle settle;
    settle.keep = true;
    CHECK(app.world().insert(tree, settle));
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Position>(tree)->y, 128.0F));
    terrain2d::Shape pit;
    pit.width = 48.0F;
    pit.height = 48.0F;
    pit.fill = false;
    static_cast<void>(shape(app, 100.0F, 152.0F, pit)); // open from y 128 to 176
    app.run_frames(3);
    CHECK(near(app.world().get<transform2d::Position>(tree)->y, 176.0F));
}

TEST_CASE("terrain2d: a Clearance is how far the nearest ground is, in any direction") {
    ge::app::App app = game();
    static_cast<void>(ground(app)); // solid from y 128, x 0 to 512
    const ge::ecs::Entity flier = app.world().spawn();
    CHECK(app.world().insert(flier, transform2d::Position{100.0F, 28.0F}));
    CHECK(app.world().insert(flier, terrain2d::Clearance{}));
    app.run_frames(1);
    const float distance = app.world().get<terrain2d::Clearance>(flier)->distance;
    CHECK(distance > 95.0F && distance < 110.0F);
    app.world().get<transform2d::Position>(flier)->x = 5000.0F;
    app.run_frames(1);
    CHECK(near(app.world().get<terrain2d::Clearance>(flier)->distance, 600.0F));
}

TEST_CASE("terrain2d: a Settle looks for its ground where its top would be, not where it is") {
    ge::app::App app = game();
    static_cast<void>(ground(app)); // solid from y 128
    terrain2d::Shape cave;
    cave.width = 64.0F;
    cave.height = 48.0F;
    cave.fill = false;
    static_cast<void>(shape(app, 100.0F, 184.0F, cave)); // open from y 160 to 208
    // A part held 100 under the top, put in the cave: the top over it is the surface, not the
    // cave's floor (the parts of one thing settle on the same ground).
    const ge::ecs::Entity part = app.world().spawn();
    CHECK(app.world().insert(part, transform2d::Position{100.0F, 184.0F}));
    terrain2d::Settle settle;
    settle.offset_y = 100.0F;
    CHECK(app.world().insert(part, settle));
    app.run_frames(2);
    CHECK(near(app.world().get<transform2d::Position>(part)->y, 228.0F));
}

TEST_CASE("terrain2d: an embedded Settle under a cave goes into the rock") {
    ge::app::App app = game();
    static_cast<void>(ground(app)); // solid from y 128
    terrain2d::Shape cave;
    cave.width = 64.0F;
    cave.height = 48.0F;
    cave.fill = false;
    static_cast<void>(shape(app, 100.0F, 184.0F, cave)); // open from y 160 to 208
    const ge::ecs::Entity stone = app.world().spawn();
    CHECK(app.world().insert(stone, transform2d::Position{100.0F, 10.0F}));
    terrain2d::Settle settle;
    settle.offset_y = 50.0F; // y 178: in the cave
    settle.embed = true;
    CHECK(app.world().insert(stone, settle));
    app.run_frames(2);
    CHECK(app.world().get<transform2d::Position>(stone)->y >= 208.0F); // in the rock under it
}

TEST_CASE("terrain2d: a ground that goes on past its edges does not stop what is far beyond them") {
    ge::app::App app = game();
    terrain2d::Terrain made;
    made.columns = 40U;
    made.rows = 60U;
    made.cell = 8.0F;
    made.world = true;
    made.surface = 20.0F;
    made.smooth = 2U;
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{0.0F, -80.0F}));
    CHECK(app.world().insert(entity, made));
    app.run_frames(1);
    const auto& grid = app.world().resource<terrain2d::Cells>()->grids.at(entity.to_link());
    CHECK(grid.blocks(-20.0F, 200.0F, -10.0F, 210.0F));    // just past its edge: smoothing
    CHECK(!grid.blocks(-900.0F, 200.0F, -880.0F, 210.0F)); // far beyond: nothing
    CHECK(!grid.blocks(1200.0F, 200.0F, 1220.0F, 210.0F));
}

TEST_CASE("terrain2d: a clinging Settle in a cave holds to its nearest side, turned to it") {
    ge::app::App app = game();
    static_cast<void>(ground(app)); // solid from y 128
    terrain2d::Shape cave;
    cave.width = 64.0F;
    cave.height = 48.0F;
    cave.fill = false;
    static_cast<void>(shape(app, 100.0F, 184.0F, cave)); // open from y 160 to 208
    const ge::ecs::Entity crystal = app.world().spawn();
    CHECK(app.world().insert(crystal, transform2d::Position{100.0F, 10.0F}));
    CHECK(app.world().insert(crystal, transform2d::Rotation{}));
    terrain2d::Settle settle;
    settle.offset_y = 40.0F; // y 168: in the cave, nearest its ceiling
    settle.cling = true;
    CHECK(app.world().insert(crystal, settle));
    app.run_frames(2);
    CHECK(near(app.world().get<transform2d::Position>(crystal)->y, 160.0F)); // on the ceiling
    CHECK(std::abs(std::abs(app.world().get<transform2d::Rotation>(crystal)->angle) - 180.0F) <
          1.0F); // upside down
}

TEST_CASE("terrain2d: settling again, a thing falls to its new ground at its speed") {
    ge::app::App app = game();
    static_cast<void>(ground(app)); // solid from y 128
    const ge::ecs::Entity tree = app.world().spawn();
    CHECK(app.world().insert(tree, transform2d::Position{100.0F, 10.0F}));
    terrain2d::Settle settle;
    settle.keep = true;
    settle.fall = 60.0F; // a unit a tick
    CHECK(app.world().insert(tree, settle));
    app.run_frames(1);
    terrain2d::Shape pit;
    pit.width = 48.0F;
    pit.height = 48.0F;
    pit.fill = false;
    static_cast<void>(shape(app, 100.0F, 152.0F, pit)); // open from y 128 to 176
    app.run_frames(10);
    const float y = app.world().get<transform2d::Position>(tree)->y;
    CHECK(y > 129.0F && y < 145.0F); // on its way down
    app.run_frames(60);
    CHECK(near(app.world().get<transform2d::Position>(tree)->y, 176.0F));
}

TEST_CASE("terrain2d: where grids of a ground overlap, the one laid further right stands for it") {
    ge::app::App app = game();
    terrain2d::Terrain made;
    made.columns = 40U;
    made.rows = 30U;
    made.cell = 8.0F;
    made.world = true;
    made.surface = 20.0F; // world y 160
    made.smooth = 2U;
    const auto piece = [&](float x) {
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Position{x, 0.0F}));
        CHECK(app.world().insert(entity, made));
        return entity;
    };
    const ge::ecs::Entity left = piece(0.0F);
    const ge::ecs::Entity right = piece(256.0F); // overlaps the left one by 8 columns
    app.run_frames(1);
    auto& cells = app.world().resource<terrain2d::Cells>()->grids;
    CHECK(cells.at(left.to_link()).owned_columns() == 32);
    CHECK(cells.at(right.to_link()).owned_columns() == 40);
    // A pit dug in the left grid only, where the right one stands for the ground: nothing open.
    auto& left_grid = cells.at(left.to_link());
    for (std::int64_t row = 20; row < 26; row += 1) {
        left_grid.solid[left_grid.index(36, row)] = 0U;
    }
    left_grid.refresh_all();
    CHECK(!left_grid.blocks(290.0F, 170.0F, 298.0F, 178.0F)); // not its column any more
    CHECK(cells.at(right.to_link()).blocks(290.0F, 170.0F, 298.0F, 178.0F));
}

TEST_CASE("terrain2d: liquid runs from one grid of a ground into the grid beside it") {
    ge::app::App app = game();
    terrain2d::Terrain made;
    made.columns = 40U;
    made.rows = 30U;
    made.cell = 8.0F;
    made.world = true;
    made.surface = 20.0F; // world y 160
    const auto piece = [&](float x) {
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Position{x, 0.0F}));
        CHECK(app.world().insert(entity, made));
        return entity;
    };
    const ge::ecs::Entity left = piece(0.0F);
    const ge::ecs::Entity right = piece(256.0F);
    terrain2d::Shape trench; // a long trench across both, 2 rows deep
    trench.width = 400.0F;
    trench.height = 16.0F;
    trench.fill = false;
    static_cast<void>(shape(app, 300.0F, 168.0F, trench));
    const ge::ecs::Entity pond = app.world().spawn();
    CHECK(app.world().insert(pond, transform2d::Position{120.0F, 168.0F}));
    terrain2d::Liquid water;
    water.volume = 40U;
    CHECK(app.world().insert(pond, water));
    app.run_frames(600);
    const auto& cells = app.world().resource<terrain2d::Cells>()->grids;
    const auto& beyond = cells.at(right.to_link());
    CHECK(beyond.water_at(beyond.column_of(400.0F), beyond.row_of(172.0F)) > 0.05F); // it ran on
    const auto& start = cells.at(left.to_link());
    float total = 0.0F;
    for (const auto* grid : {&start, &beyond}) {
        for (const float cell : grid->water) {
            total += cell;
        }
    }
    CHECK(total > 38.0F && total < 41.0F); // as much as there was
}

namespace {

/// A ground of the world 64 columns wide, laid at x, that slides with the entity tagged 1 when
/// slide is above 0.
terrain2d::Terrain world_ground(std::uint32_t columns, std::uint32_t slide) {
    terrain2d::Terrain made;
    made.columns = columns;
    made.rows = 40U;
    made.cell = 8.0F;
    made.world = true;
    made.surface = 16.0F;
    made.amplitude = 6.0F;
    made.wavelength = 10.0F;
    made.caves = 0.3F;
    made.cave_size = 6.0F;
    made.cave_depth = 4.0F;
    made.seed = 9U;
    made.follow = slide > 0U ? 1U : 0xFFFFFFFFU;
    made.slide = slide;
    return made;
}

/// Whether the sliding grid holds the same cells as the fixed one where both are.
bool same_as_fixed(const terrain2d::Grid& sliding, const terrain2d::Grid& fixed) {
    const std::int64_t offset = fixed.column_of(sliding.x + 4.0F);
    for (std::int64_t column = 0; column < static_cast<std::int64_t>(sliding.columns);
         column += 1) {
        for (std::int64_t row = 0; row < 40; row += 1) {
            if (fixed.inside(column + offset, row) &&
                sliding.at(column, row) != fixed.at(column + offset, row)) {
                return false;
            }
        }
    }
    return true;
}

} // namespace

TEST_CASE("terrain2d: a sliding ground goes with its entity, the same ground all along") {
    ge::app::App app = game();
    const ge::ecs::Entity walker = app.world().spawn();
    CHECK(app.world().insert(walker, transform2d::Position{200.0F, 0.0F}));
    CHECK(app.world().insert(walker, tag::Tag{1U}));
    const ge::ecs::Entity reference = app.world().spawn(); // the whole stretch, fixed
    CHECK(app.world().insert(reference, transform2d::Position{0.0F, 0.0F}));
    terrain2d::Terrain wide = world_ground(400U, 0U);
    wide.layer = 2U;
    CHECK(app.world().insert(reference, wide));
    const ge::ecs::Entity sliding = app.world().spawn();
    CHECK(app.world().insert(sliding, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(sliding, world_ground(64U, 16U)));
    app.run_frames(1);
    app.world().get<transform2d::Position>(walker)->x = 1000.0F; // column 125
    app.run_frames(1);
    const auto& cells = app.world().resource<terrain2d::Cells>()->grids;
    const auto& grid = cells.at(sliding.to_link());
    CHECK(grid.x == 640.0F); // moved by 80 columns: he is within 16 of its middle
    CHECK(app.world().get<transform2d::Position>(sliding)->x == 640.0F);
    CHECK(grid.slid == 80);
    CHECK(same_as_fixed(grid, cells.at(reference.to_link())));
    // Back: the ground of the start is made again, the same.
    app.world().get<transform2d::Position>(walker)->x = 100.0F;
    app.run_frames(1);
    CHECK(grid.x < 100.0F);
    CHECK(same_as_fixed(cells.at(sliding.to_link()), cells.at(reference.to_link())));
}

TEST_CASE("terrain2d: a lasting Shape is made again in the columns a sliding ground brings") {
    ge::app::App app = game();
    const ge::ecs::Entity walker = app.world().spawn();
    CHECK(app.world().insert(walker, transform2d::Position{200.0F, 0.0F}));
    CHECK(app.world().insert(walker, tag::Tag{1U}));
    const ge::ecs::Entity sliding = app.world().spawn();
    CHECK(app.world().insert(sliding, transform2d::Position{0.0F, 0.0F}));
    terrain2d::Terrain made = world_ground(64U, 16U);
    made.caves = 0.0F;
    CHECK(app.world().insert(sliding, made));
    terrain2d::Shape pit; // far right, out of the grid at first
    pit.width = 40.0F;
    pit.height = 40.0F;
    pit.fill = false;
    pit.lasting = true;
    static_cast<void>(shape(app, 1200.0F, 200.0F, pit));
    app.run_frames(1);
    app.world().get<transform2d::Position>(walker)->x = 1150.0F;
    app.run_frames(1);
    const auto& grid = app.world().resource<terrain2d::Cells>()->grids.at(sliding.to_link());
    CHECK(!grid.at(grid.column_of(1200.0F), grid.row_of(200.0F))); // carved where it is
    CHECK(grid.at(grid.column_of(1260.0F), grid.row_of(200.0F)));  // the rock beside it
}

TEST_CASE("terrain2d: a sliding ground given another seed is made again, what lay on it too") {
    ge::app::App app = game();
    const ge::ecs::Entity walker = app.world().spawn();
    CHECK(app.world().insert(walker, transform2d::Position{200.0F, 0.0F}));
    CHECK(app.world().insert(walker, tag::Tag{1U}));
    const ge::ecs::Entity sliding = app.world().spawn();
    CHECK(app.world().insert(sliding, transform2d::Position{0.0F, 0.0F}));
    terrain2d::Terrain made = world_ground(64U, 16U);
    made.caves = 0.0F;
    made.amplitude = 12.0F;
    CHECK(app.world().insert(sliding, made));
    const ge::ecs::Entity stone = app.world().spawn();
    CHECK(app.world().insert(stone, transform2d::Position{300.0F, 0.0F}));
    const terrain2d::Settle settle;
    CHECK(app.world().insert(stone, settle));
    app.run_frames(2);
    const auto top_of = [&app, sliding](float x) {
        const auto& grid = app.world().resource<terrain2d::Cells>()->grids.at(sliding.to_link());
        std::int64_t row = 0;
        while (row < 40 && !grid.at(grid.column_of(x), row)) {
            row += 1;
        }
        return grid.y + static_cast<float>(row) * grid.cell;
    };
    const float before = top_of(300.0F);
    CHECK(std::abs(app.world().get<transform2d::Position>(stone)->y - before) < 9.0F);
    app.world().get<terrain2d::Terrain>(sliding)->seed = 77U;
    app.run_frames(3);
    const float after = top_of(300.0F);
    CHECK(after != before); // another ground
    CHECK(std::abs(app.world().get<transform2d::Position>(stone)->y - after) < 9.0F); // on it
}

TEST_CASE("terrain2d: a terrain whose layer changes stops what its new layer stops") {
    ge::app::App app = game();
    terrain2d::Terrain made;
    made.layer = 2U;
    const ge::ecs::Entity land = ground(app, made);
    const ge::ecs::Entity hero = body(app, 100.0F, 100.0F);
    app.world().get<collision2d::Collider>(hero)->mask = 2U;
    app.run_frames(40);
    CHECK(app.world().get<transform2d::Position>(hero)->y < 130.0F); // stands on it
    app.world().get<terrain2d::Terrain>(land)->layer = 4U;           // a ghost of another world
    app.run_frames(40);
    CHECK(app.world().resource<terrain2d::Cells>()->grids.begin()->second.layer == 4U);
    CHECK(app.world().get<transform2d::Position>(hero)->y > 200.0F); // fell through it
}

TEST_CASE("terrain2d: a layer changed after the ground was built counts in the same tick") {
    ge::app::App app = game();
    terrain2d::Terrain made;
    made.layer = 2U;
    const ge::ecs::Entity land = ground(app, made);
    const ge::ecs::Entity hero = body(app, 100.0F, 100.0F);
    app.world().get<collision2d::Collider>(hero)->mask = 4U;
    app.run_frames(1);
    // The ground and the body change their layers together, after the ground was built this
    // tick (as another module would): the body now stands in a ground of its layer, and is
    // put out of it at once, not a tick later.
    app.world().get<terrain2d::Terrain>(land)->layer = 4U;
    app.world().get<transform2d::Position>(hero)->y = 140.0F; // its middle in the ground
    terrain2d::collide(app.world());
    CHECK(app.world().resource<terrain2d::Cells>()->grids.begin()->second.layer == 4U);
    CHECK(app.world().get<transform2d::Position>(hero)->y <= 118.5F); // on top of it
}

TEST_CASE("terrain2d: a digger does not carve what a shield covers") {
    ge::app::App app = game();
    const ge::ecs::Entity land = ground(app);
    app.run_frames(1);
    const std::uint32_t before = app.world().get<terrain2d::Terrain>(land)->solid_cells;
    // A bubble on the layer 2 (a shield) over the ground where the digger is.
    const ge::ecs::Entity bubble = app.world().spawn();
    CHECK(app.world().insert(bubble, transform2d::Position{100.0F, 140.0F}));
    collision2d::Shape disc;
    disc.radius = 40.0F;
    disc.on = true;
    disc.layer = 2U;
    CHECK(app.world().insert(bubble, disc));
    const ge::ecs::Entity drill = app.world().spawn();
    CHECK(app.world().insert(drill, transform2d::Position{100.0F, 140.0F}));
    terrain2d::Digger digger{24.0F};
    digger.shields = 2U;
    CHECK(app.world().insert(drill, digger));
    app.run_frames(3);
    CHECK(app.world().get<terrain2d::Digger>(drill)->removed == 0U);
    CHECK(app.world().get<terrain2d::Terrain>(land)->solid_cells == before);
    // A digger that does not heed that layer carves; the shield gone, so does this one.
    app.world().get<collision2d::Shape>(bubble)->on = false;
    app.run_frames(1);
    CHECK(app.world().get<terrain2d::Digger>(drill)->removed > 10U);
}

namespace {

/// Digs at (x, y), 16 units around, rate units of toughness a second.
ge::ecs::Entity digger(ge::app::App& app, float x, float y, float rate) {
    const ge::ecs::Entity entity = app.world().spawn();
    terrain2d::Digger made;
    made.radius = 16.0F;
    made.rate = rate;
    CHECK(app.world().insert(entity, transform2d::Position{x, y}));
    CHECK(app.world().insert(entity, made));
    return entity;
}

/// A second grid of the same ground, 16 rows tall, right under the one `ground` makes.
ge::ecs::Entity under(ge::app::App& app, terrain2d::Terrain terrain) {
    terrain.columns = 64U;
    terrain.rows = 16U;
    terrain.cell = 8.0F;
    terrain.surface = 16.0F; // of the world: all of this grid is under it
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{0.0F, 256.0F}));
    CHECK(app.world().insert(entity, terrain));
    return entity;
}

const terrain2d::Grid& grid_of(const ge::app::App& app, ge::ecs::Entity land) {
    return app.world().resource<terrain2d::Cells>()->grids.at(land.to_link());
}

} // namespace

TEST_CASE("terrain2d: a Digger with a rate wears the ground away, longer in a tougher one") {
    ge::app::App app = game();
    terrain2d::Terrain tough;
    tough.toughness = 3.0F;
    const ge::ecs::Entity land = ground(app, tough); // solid from y 128
    const ge::ecs::Entity drill = digger(app, 200.0F, 180.0F, 90.0F);
    app.run_frames(1); // 1.5 a tick: the first cell goes with the second
    CHECK(app.world().get<terrain2d::Digger>(drill)->last == 0U);
    CHECK(near(app.world().get<terrain2d::Digger>(drill)->worn, 1.5F));
    app.run_frames(1);
    CHECK(app.world().get<terrain2d::Digger>(drill)->last == 1U);
    CHECK(near(app.world().get<terrain2d::Digger>(drill)->effort, 3.0F));
    // The one nearest its middle first.
    const terrain2d::Grid& grid = grid_of(app, land);
    CHECK(!grid.at(grid.column_of(200.0F), grid.row_of(180.0F)) ||
          !grid.at(grid.column_of(199.0F), grid.row_of(180.0F)));
    app.run_frames(100);
    const auto* dug = app.world().get<terrain2d::Digger>(drill);
    CHECK(dug->removed >= 10U); // every cell it reaches, and then nothing more
    CHECK(dug->last == 0U);
    CHECK(dug->worn == 0.0F);
    CHECK(dug->effort == 0.0F);
    CHECK(!grid.any_in(190.0F, 170.0F, 210.0F, 190.0F));
}

TEST_CASE("terrain2d: grids stacked join into one ground, with no seam to walk or dig through") {
    ge::app::App app = game();
    terrain2d::Terrain layer;
    layer.world = true;
    layer.stacked = true;
    layer.smooth = 2U;
    const ge::ecs::Entity upper = ground(app, layer); // y 0 to 256, solid from 128
    const ge::ecs::Entity lower = under(app, layer);  // y 256 to 384
    app.run_frames(1);
    const terrain2d::Grid& over = grid_of(app, upper);
    const terrain2d::Grid& below = grid_of(app, lower);
    // Smoothed, the rock is whole at the seam, on both sides of it.
    CHECK(over.averaged(20, 31) == 1.0F);
    CHECK(below.averaged(20, 0) == 1.0F);
    CHECK(below.blocks(150.0F, 250.0F, 160.0F, 270.0F));
    CHECK(!below.blocks(150.0F, 100.0F, 160.0F, 120.0F)); // not past the rows it stands for
    // A shaft through both: a body falls down it to its bottom, in the lower one.
    terrain2d::Shape shaft;
    shaft.width = 48.0F;
    shaft.height = 220.0F;
    shaft.fill = false;
    static_cast<void>(shape(app, 200.0F, 230.0F, shaft)); // y 120 to 340
    const ge::ecs::Entity hero = body(app, 200.0F, 100.0F);
    app.run_frames(120);
    const float y = app.world().get<transform2d::Position>(hero)->y;
    CHECK(y > 315.0F);
    CHECK(y < 335.0F);
    CHECK(app.world().get<collision2d::Blocked>(hero)->below);
}

TEST_CASE("terrain2d: a liquid runs from a grid into the one stacked under it") {
    ge::app::App app = game();
    terrain2d::Terrain layer;
    layer.world = true;
    layer.stacked = true;
    const ge::ecs::Entity upper = ground(app, layer);
    const ge::ecs::Entity lower = under(app, layer);
    terrain2d::Shape shaft;
    shaft.width = 32.0F;
    shaft.height = 180.0F;
    shaft.fill = false;
    static_cast<void>(shape(app, 200.0F, 230.0F, shaft)); // y 140 to 320
    const ge::ecs::Entity pond = app.world().spawn();
    CHECK(app.world().insert(pond, transform2d::Position{200.0F, 200.0F}));
    terrain2d::Liquid water;
    water.volume = 12U;
    water.harm = 4.0F;
    CHECK(app.world().insert(pond, water));
    app.run_frames(400);
    const terrain2d::Grid& below = grid_of(app, lower);
    CHECK(below.wet_at(below.column_of(200.0F), below.row_of(316.0F))); // the shaft's bottom
    const terrain2d::Grid& over = grid_of(app, upper);
    CHECK(!over.wet_at(over.column_of(200.0F), over.row_of(252.0F)));
    // What is in it knows how much it harms, there too.
    const ge::ecs::Entity swimmer = body(app, 200.0F, 305.0F);
    CHECK(app.world().insert(swimmer, terrain2d::Immersed{}));
    app.run_frames(30);
    CHECK(app.world().get<terrain2d::Immersed>(swimmer)->harm == 4.0F);
}

TEST_CASE("terrain2d: an Embedded keeps to where it belongs, and gives way once opened") {
    ge::app::App app = game();
    const auto asked = std::make_shared<std::vector<std::uint32_t>>();
    app.set_prefab_spawner([asked](ge::app::App&, const ge::app::SpawnRequest& request) {
        asked->push_back(request.prefab);
    });
    static_cast<void>(ground(app)); // solid from y 128
    const auto put = [&app](float y, std::uint32_t needs) {
        const ge::ecs::Entity entity = app.world().spawn();
        terrain2d::Embedded embedded;
        embedded.needs = needs;
        embedded.opened = 5U;
        CHECK(app.world().insert(entity, transform2d::Position{200.0F, y}));
        CHECK(app.world().insert(entity, embedded));
        return entity;
    };
    const ge::ecs::Entity ore = put(180.0F, 1U);
    const ge::ecs::Entity ore_in_the_air = put(60.0F, 1U);
    const ge::ecs::Entity bat = put(60.0F, 2U);
    const ge::ecs::Entity bat_in_rock = put(180.0F, 2U);
    const ge::ecs::Entity anywhere = put(60.0F, 0U);
    app.run_frames(2);
    CHECK(app.world().is_alive(ore));
    CHECK(!app.world().is_alive(ore_in_the_air));
    CHECK(app.world().is_alive(bat));
    CHECK(!app.world().is_alive(bat_in_rock));
    CHECK(app.world().is_alive(anywhere)); // open from the start: not opened
    CHECK(app.world().get<terrain2d::Embedded>(bat)->open);
    CHECK(!app.world().get<terrain2d::Embedded>(ore)->open);
    static_cast<void>(digger(app, 200.0F, 180.0F, 0.0F));
    app.run_frames(1);
    CHECK(!app.world().is_alive(ore));
    CHECK(asked->size() == 1U);
    CHECK(asked->front() == 5U);
}
