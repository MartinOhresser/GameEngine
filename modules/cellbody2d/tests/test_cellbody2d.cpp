#include "ge/app/app.hpp"
#include "ge/app/render.hpp"
#include "ge/app/spawn.hpp"
#include "ge/mod/cellbody2d/cellbody2d.gen.hpp"
#include "ge/mod/cellbody2d/cells.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/terrain2d/terrain2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>
#include <memory>
#include <vector>

namespace {

namespace cellbody2d = ge::mod::cellbody2d;
namespace collision2d = ge::mod::collision2d;
namespace sprite2d = ge::mod::sprite2d;
namespace transform2d = ge::mod::transform2d;
using cellbody2d::Cell;

using Requests = std::shared_ptr<std::vector<ge::app::SpawnRequest>>;

ge::app::App game(const Requests& asked = std::make_shared<std::vector<ge::app::SpawnRequest>>()) {
    ge::app::App app;
    transform2d::install(app);
    sprite2d::install(app);
    collision2d::install(app);
    ge::mod::tag::install(app);
    ge::mod::terrain2d::install(app);
    cellbody2d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    app.set_prefab_spawner([asked](ge::app::App& /*app*/, const ge::app::SpawnRequest& request) {
        asked->push_back(request);
    });
    return app;
}

/// A post 4 cells wide and 20 tall over its foot (and 2 rows under it), with a light bar across
/// its top: 2 units a cell, its foot on its Position.
cellbody2d::Grid post() {
    cellbody2d::Grid grid;
    grid.columns = 12;
    grid.rows = 22;
    grid.cell = 2.0F;
    grid.left = -12.0F;
    grid.top = -40.0F;
    grid.anchor = 0.0F;
    grid.cells.assign(std::size_t{12} * 22U, Cell::Empty);
    for (int row = 0; row < 22; row += 1) {
        for (int column = 4; column < 8; column += 1) {
            grid.cells[cellbody2d::place(column, row, 12)] = Cell::Dense;
        }
    }
    for (int column = 0; column < 12; column += 1) {
        grid.cells[static_cast<std::size_t>(column)] = Cell::Light;
    }
    return grid;
}

ge::ecs::Entity body_at(ge::app::App& app, const cellbody2d::Body& body, float x, float y) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{x, y}));
    CHECK(app.world().insert(entity, sprite2d::Sprite{}));
    CHECK(app.world().insert(entity, collision2d::Collider{}));
    CHECK(app.world().insert(entity, body));
    return entity;
}

ge::ecs::Entity carver_at(ge::app::App& app, float x, float y, float radius) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{x, y}));
    CHECK(app.world().insert(entity, ge::mod::terrain2d::Digger{radius}));
    return entity;
}

} // namespace

TEST_CASE("cellbody2d: given cells, its sprite and its post's collider fit them") {
    auto app = game();
    cellbody2d::Body body;
    body.post = 8.0F;
    const auto thing = body_at(app, body, 100.0F, 50.0F);
    cellbody2d::give(app.world(), thing, post());
    const auto* sprite = app.world().get<sprite2d::Sprite>(thing);
    CHECK(sprite->width == 24.0F);
    CHECK(sprite->height == 44.0F);
    CHECK(std::abs(sprite->pivot_y - (40.0F / 44.0F)) < 1e-4F);
    const auto* got = app.world().get<cellbody2d::Body>(thing);
    CHECK(got->cells == 22U * 4U + 8U);
    CHECK(got->stands == 40.0F);
    CHECK(app.world().get<collision2d::Collider>(thing)->height == 80.0F);
}

TEST_CASE("cellbody2d: a carver digs the cells within its reach, and weighs them") {
    auto app = game();
    cellbody2d::Body body;
    body.weight = 1.0F;
    body.light_weight = 0.25F;
    const auto thing = body_at(app, body, 100.0F, 50.0F);
    cellbody2d::give(app.world(), thing, post());
    const auto before = app.world().get<cellbody2d::Body>(thing)->cells;
    // On the light bar's right end (no dense cell within 2.5 units): four light cells.
    const auto carver = carver_at(app, 100.0F + 10.0F, 50.0F - 39.0F, 2.5F);
    app.run_frames(1);
    const auto* dug = app.world().get<ge::mod::terrain2d::Digger>(carver);
    CHECK(app.world().get<cellbody2d::Body>(thing)->cells < before);
    CHECK(dug->weight_last > 0.0F);
    CHECK(std::abs(dug->weight_last -
                   (static_cast<float>(before - app.world().get<cellbody2d::Body>(thing)->cells) *
                    4.0F * 0.25F)) < 1e-3F);
    app.run_frames(1);
    CHECK(app.world().get<ge::mod::terrain2d::Digger>(carver)->weight_last ==
          0.0F); // (nothing left there)
    CHECK(app.world().get<ge::mod::terrain2d::Digger>(carver)->weight_dug == dug->weight_dug);
}

TEST_CASE("cellbody2d: dug through, what is above comes away as a piece; the stump stays") {
    const Requests asked = std::make_shared<std::vector<ge::app::SpawnRequest>>();
    auto app = game(asked);
    cellbody2d::Body body;
    body.post = 8.0F;
    body.piece = 3U;
    const auto thing = body_at(app, body, 0.0F, 0.0F);
    cellbody2d::give(app.world(), thing, post());
    // Through the post, 10 units over its foot.
    const auto carver = carver_at(app, 0.0F, -10.0F, 4.5F);
    app.run_frames(1);
    const auto* stump = app.world().get<cellbody2d::Body>(thing);
    CHECK(stump->stands < 10.0F);
    CHECK(stump->stands >= 6.0F);
    const auto& requests = *asked;
    CHECK(requests.size() == 1U);
    CHECK(requests[0].prefab == 3U);
    CHECK(requests[0].y < -10.0F); // (the middle of what came away, above the cut)
    const auto& waiting = cellbody2d::grids(app.world()).waiting;
    CHECK(waiting.size() == 1U);
    const cellbody2d::Grid& piece = waiting.begin()->second;
    CHECK(piece.columns == 12);
    CHECK(piece.left == -12.0F);
    CHECK(piece.kin == thing.to_link()); // (it knows the body it was cut from)
    // (What came away was taken out of the stump's grid where it is: not made again.)
    const cellbody2d::Grid& stays = cellbody2d::grids(app.world()).of.at(thing.to_link());
    CHECK(!stays.node_cell.empty());
    CHECK(stays.at(5, 0) == Cell::Empty);
    CHECK(stays.at(5, 21) == Cell::Dense);
    // A piece spawned with its ticket takes those cells, its Position in their middle.
    cellbody2d::Body loose;
    loose.anchored = false;
    loose.ticket = waiting.begin()->first;
    const auto fallen = body_at(app, loose, requests[0].x, requests[0].y);
    app.world().get<ge::mod::terrain2d::Digger>(carver)->radius = 0.0F;
    app.run_frames(1);
    CHECK(cellbody2d::grids(app.world()).waiting.empty());
    const auto* taken = app.world().get<cellbody2d::Body>(fallen);
    CHECK(taken->cells > 20U);
    CHECK(taken->ticket == 0U);
    CHECK(app.world().get<collision2d::Collider>(fallen)->width == 24.0F);
    CHECK(app.world().get<sprite2d::Sprite>(fallen)->pivot_x == 0.5F);
    CHECK(cellbody2d::grids(app.world()).of.at(fallen.to_link()).kin == thing.to_link());
}

TEST_CASE("cellbody2d: a piece cut in two keeps its biggest part, centred; crumbs are gone") {
    const Requests asked = std::make_shared<std::vector<ge::app::SpawnRequest>>();
    auto app = game(asked);
    cellbody2d::Body loose;
    loose.anchored = false;
    loose.piece = 5U;
    loose.crumbs = 6U;
    cellbody2d::Grid bar;
    bar.columns = 20;
    bar.rows = 2;
    bar.cell = 2.0F;
    bar.left = -20.0F;
    bar.top = -2.0F;
    bar.cells.assign(40U, Cell::Dense);
    const auto thing = body_at(app, loose, 0.0F, 0.0F);
    cellbody2d::give(app.world(), thing, bar);
    // A cut 3 cells from the right end: 17 columns stay, the 2 x 2 past it are crumbs.
    const auto carver = carver_at(app, 15.0F, 0.0F, 1.9F);
    app.run_frames(1);
    app.world().get<ge::mod::terrain2d::Digger>(carver)->radius = 0.0F;
    const auto* kept = app.world().get<cellbody2d::Body>(thing);
    CHECK(kept->cells == 34U);
    CHECK(app.world().get<transform2d::Position>(thing)->x == -3.0F);
    CHECK(app.world().get<collision2d::Collider>(thing)->width == 34.0F);
    CHECK(asked->empty());
    // Dug whole, it is gone.
    const auto all = carver_at(app, -3.0F, 0.0F, 40.0F);
    app.run_frames(1);
    CHECK(!app.world().is_alive(thing));
    static_cast<void>(all);
}

TEST_CASE("cellbody2d: a turned body is dug where the carver is in its own frame") {
    auto app = game();
    cellbody2d::Body loose;
    loose.anchored = false;
    cellbody2d::Grid bar;
    bar.columns = 20;
    bar.rows = 2;
    bar.cell = 2.0F;
    bar.left = -20.0F;
    bar.top = -2.0F;
    bar.cells.assign(40U, Cell::Dense);
    const auto thing = body_at(app, loose, 0.0F, 0.0F);
    CHECK(app.world().insert(thing, transform2d::Rotation{90.0F})); // (it stands up)
    cellbody2d::give(app.world(), thing, bar);
    carver_at(app, 0.0F, 19.0F, 1.2F); // (its right end, now down)
    app.run_frames(1);
    CHECK(app.world().get<cellbody2d::Body>(thing)->cells == 38U);
}

namespace {

/// Two blocks of 10 by 10 cells joined by a thread one cell thick: 2 units a cell, anchored by
/// its whole height (nothing comes away).
cellbody2d::Grid two_blocks() {
    cellbody2d::Grid grid;
    grid.columns = 30;
    grid.rows = 10;
    grid.cell = 2.0F;
    grid.left = 0.0F;
    grid.top = 0.0F;
    grid.anchor = 0.0F;
    grid.cells.assign(300U, Cell::Empty);
    for (int row = 0; row < 10; row += 1) {
        for (int column = 0; column < 30; column += 1) {
            const bool block = column < 10 || column >= 20;
            if (block || row == 5) {
                grid.cells[cellbody2d::place(column, row, 30)] = Cell::Dense;
            }
        }
    }
    return grid;
}

} // namespace

TEST_CASE("cellbody2d: with crumble, a dig takes what it leaves hanging by a thread") {
    for (const std::uint32_t crumble : {0U, 2U}) {
        auto app = game();
        cellbody2d::Body body;
        body.crumble = crumble;
        const auto thing = body_at(app, body, 0.0F, 0.0F);
        cellbody2d::give(app.world(), thing, two_blocks());
        // One cell of the thread, at column 12.
        const auto carver = carver_at(app, 25.0F, 11.0F, 1.0F);
        app.run_frames(1);
        const auto& grid = cellbody2d::grids(app.world()).of.at(thing.to_link());
        const bool thread_left = grid.at(13, 5) != Cell::Empty || grid.at(14, 5) != Cell::Empty;
        CHECK(thread_left == (crumble == 0U));
        CHECK(grid.at(5, 5) == Cell::Dense); // the blocks stay
        CHECK(grid.at(25, 5) == Cell::Dense);
        CHECK(grid.at(12, 5) == Cell::Empty);
        // What crumbles is taken with what is dug, and weighed with it.
        CHECK((app.world().get<ge::mod::terrain2d::Digger>(carver)->weight_last > 4.0F) ==
              (crumble != 0U));
    }
}

namespace {

/// A stem (group 1) 2 cells wide, 20 tall, its foot under row 19; a limb (group 2, out of the
/// stem) going right along row 8 from where it joins the stem, then up its right side and back
/// along the top row, into the stem's top cell (which it shares with the stem).
cellbody2d::Grid limbed() {
    cellbody2d::Grid grid;
    grid.columns = 20;
    grid.rows = 20;
    grid.cell = 2.0F;
    grid.left = -20.0F;
    grid.top = -38.0F;
    grid.anchor = 0.0F;
    grid.cells.assign(400U, Cell::Empty);
    std::vector<std::vector<std::uint16_t>> of(400U);
    const auto put = [&](int column, int row, std::uint16_t group) {
        const auto at = cellbody2d::place(column, row, 20);
        grid.cells[at] = Cell::Dense;
        of[at].push_back(group);
    };
    for (int row = 0; row < 20; row += 1) {
        put(9, row, 1U);
        put(10, row, 1U);
    }
    for (int column = 11; column < 20; column += 1) {
        put(column, 8, 2U);
        put(column, 0, 2U);
    }
    for (int row = 1; row < 8; row += 1) {
        put(19, row, 2U);
    }
    put(10, 0, 2U);
    grid.first.push_back(0U);
    for (const auto& groups : of) {
        for (const std::uint16_t group : groups) {
            grid.members.push_back(group);
        }
        grid.first.push_back(static_cast<std::uint32_t>(grid.members.size()));
    }
    grid.groups = {cellbody2d::Group{}, cellbody2d::Group{}, cellbody2d::Group{1U, 11, 8, 1}};
    return grid;
}

} // namespace

TEST_CASE("cellbody2d: a limb cut where it joins its parent comes away, though it touches it") {
    const Requests asked = std::make_shared<std::vector<ge::app::SpawnRequest>>();
    auto app = game(asked);
    cellbody2d::Body body;
    body.piece = 3U;
    body.crumbs = 4U;
    const auto thing = body_at(app, body, 0.0F, 0.0F);
    cellbody2d::give(app.world(), thing, limbed());
    const auto before = app.world().get<cellbody2d::Body>(thing)->cells;
    // Where the limb joins the stem (cells 11 to 13 of row 8).
    carver_at(app, 5.0F, -21.0F, 2.5F);
    app.run_frames(1);
    // The rest of the limb comes away, though it still lies against the stem's top.
    CHECK(asked->size() == 1U);
    const auto& waiting = cellbody2d::grids(app.world()).waiting;
    CHECK(waiting.size() == 1U);
    CHECK(waiting.begin()->second.columns == 10); // (with the top cell of the stem it shares)
    const auto* stem = app.world().get<cellbody2d::Body>(thing);
    CHECK(stem->cells == 40U); // the stem whole, its top cell too
    CHECK(before == 40U + 9U + 9U + 7U);
}

TEST_CASE("cellbody2d: a limb cut further out keeps its stub; without groups it would hold") {
    const Requests asked = std::make_shared<std::vector<ge::app::SpawnRequest>>();
    auto app = game(asked);
    cellbody2d::Body body;
    body.piece = 3U;
    body.crumbs = 4U;
    const auto thing = body_at(app, body, 0.0F, 0.0F);
    cellbody2d::give(app.world(), thing, limbed());
    // Halfway along row 8: the stub (11 to 13) stays on the stem, the rest falls.
    carver_at(app, 11.0F, -21.0F, 2.5F);
    app.run_frames(1);
    CHECK(asked->size() == 1U);
    CHECK(app.world().get<cellbody2d::Body>(thing)->cells >= 40U + 3U);
    // Without groups, the same cut takes nothing away: the limb lies against the stem.
    const Requests plain_asked = std::make_shared<std::vector<ge::app::SpawnRequest>>();
    auto plain = game(plain_asked);
    const auto other = body_at(plain, body, 0.0F, 0.0F);
    cellbody2d::Grid grid = limbed();
    grid.first.clear();
    grid.members.clear();
    grid.groups.clear();
    cellbody2d::give(plain.world(), other, std::move(grid));
    carver_at(plain, 11.0F, -21.0F, 2.5F);
    plain.run_frames(1);
    CHECK(plain_asked->empty());
}

TEST_CASE("cellbody2d: cut through near its foot, it still holds by a way far round; then not") {
    const Requests asked = std::make_shared<std::vector<ge::app::SpawnRequest>>();
    auto app = game(asked);
    // An arch: two legs 40 cells tall, far apart, a beam across their tops; its foot on y 0.
    cellbody2d::Grid arch;
    arch.columns = 80;
    arch.rows = 44;
    arch.cell = 2.0F;
    arch.left = -80.0F;
    arch.top = -80.0F;
    arch.anchor = 0.0F;
    arch.cells.assign(std::size_t{80} * 44U, Cell::Empty);
    for (int row = 0; row < 44; row += 1) {
        for (int column = 0; column < 80; column += 1) {
            const bool leg = (column >= 4 && column < 8) || (column >= 72 && column < 76);
            const bool beam = row < 4 && column >= 4 && column < 76;
            if (leg || beam) {
                arch.cells[cellbody2d::place(column, row, 80)] = Cell::Dense;
            }
        }
    }
    cellbody2d::Body body;
    body.piece = 3U;
    const auto thing = body_at(app, body, 0.0F, 0.0F);
    cellbody2d::give(app.world(), thing, arch);
    const auto whole = app.world().get<cellbody2d::Body>(thing)->cells;
    // Its left leg cut through 10 over its foot: it holds by the right one, nothing comes away.
    const auto carver = carver_at(app, -68.0F, -10.0F, 4.5F);
    app.run_frames(1);
    CHECK(asked->empty());
    const auto cut = app.world().get<cellbody2d::Body>(thing)->cells;
    CHECK(cut < whole);
    CHECK(cut > whole - 40U);
    // Its right leg too: all over the cuts comes away.
    app.world().get<transform2d::Position>(carver)->x = 68.0F;
    app.run_frames(1);
    CHECK(asked->size() == 1U);
    CHECK(app.world().get<cellbody2d::Body>(thing)->cells < cut / 4U);
}

TEST_CASE(
    "cellbody2d: dug, only the box dug of its picture is drawn again; buried, its foot hidden") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    auto app = game();
    app.world().insert_resource(ge::app::RenderBackend{renderer});
    cellbody2d::Body body;
    body.buried = true;
    const auto thing = body_at(app, body, 0.0F, 0.0F);
    cellbody2d::give(app.world(), thing, post());
    cellbody2d::show(app.world(), thing, 1,
                     std::vector<std::uint32_t>(std::size_t{12} * 22U, 0xFFFFFFFFU));
    app.run_frames(1);
    CHECK(renderer->image_updates() == 1U);
    CHECK(renderer->images().size() == 1U);
    const auto& picture = renderer->images().begin()->second;
    const auto at = [&picture](int column, int row) {
        return picture.pixels[cellbody2d::place(column, row, picture.width)];
    };
    CHECK(at(5, 10) == 0xFFFFFFFFU); // its post
    CHECK(at(0, 10) == 0U);          // (no cell there: not drawn)
    CHECK(at(5, 21) == 0U);          // under its anchor (buried)
    // Dug in its middle: only that box is drawn again.
    carver_at(app, 0.0F, -20.0F, 1.5F);
    app.run_frames(1);
    CHECK(renderer->image_updates() == 1U);
    CHECK(renderer->image_parts() >= 1U);
    CHECK(at(5, 9) == 0U);
    CHECK(at(4, 9) == 0xFFFFFFFFU);
    CHECK(at(5, 21) == 0U);
}
