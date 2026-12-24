#include "ge/app/app.hpp"
#include "ge/app/snapshot.hpp"
#include "ge/mod/cellbody2d/cellbody2d.gen.hpp"
#include "ge/mod/cellbody2d/cells.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/rigid2d/rigid2d.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/terrain2d/cells.hpp"
#include "ge/mod/terrain2d/terrain2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>

namespace {

namespace cellbody2d = ge::mod::cellbody2d;
namespace collision2d = ge::mod::collision2d;
namespace rigid2d = ge::mod::rigid2d;
namespace terrain2d = ge::mod::terrain2d;
namespace transform2d = ge::mod::transform2d;
using cellbody2d::Cell;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    collision2d::install(app);
    ge::mod::tag::install(app);
    ge::mod::sprite2d::install(app);
    terrain2d::install(app);
    cellbody2d::install(app);
    rigid2d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    return app;
}

/// A ground of 8-unit cells, 128 by 40, its top-left at (0, 0): flat at y 256 (row 32), or
/// sloping down to the right by `slope` cells a column.
void ground(ge::app::App& app, float slope = 0.0F) {
    terrain2d::Terrain terrain;
    terrain.columns = 128U;
    terrain.rows = 40U;
    terrain.cell = 8.0F;
    terrain.surface = 32.0F;
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(entity, terrain));
    app.run_frames(1);
    if (slope != 0.0F) {
        auto& grid = app.world().resource<terrain2d::Cells>()->grids.begin()->second;
        for (std::int64_t column = 0; column < 128; column += 1) {
            const auto top = static_cast<std::int64_t>(8.0F + (slope * static_cast<float>(column)));
            for (std::int64_t row = 0; row < 40; row += 1) {
                grid.solid[grid.index(column, row)] = row >= top ? 1U : 0U;
            }
        }
        grid.refresh(0, 0, 127, 39);
    }
}

/// A bar `columns` by `rows` cells of 2 units, its Position in its middle.
cellbody2d::Grid bar(int columns, int rows) {
    cellbody2d::Grid grid;
    grid.columns = columns;
    grid.rows = rows;
    grid.cell = 2.0F;
    grid.left = -static_cast<float>(columns);
    grid.top = -static_cast<float>(rows);
    grid.anchor = 1e30F;
    grid.cells.assign(static_cast<std::size_t>(columns) * static_cast<std::size_t>(rows),
                      Cell::Dense);
    return grid;
}

ge::ecs::Entity rigid_at(ge::app::App& app, const cellbody2d::Grid& grid, float x, float y,
                         rigid2d::Rigid rigid = {}) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{x, y}));
    CHECK(app.world().insert(entity, transform2d::Velocity{}));
    CHECK(app.world().insert(entity, transform2d::Rotation{}));
    cellbody2d::Body body;
    body.anchored = false;
    CHECK(app.world().insert(entity, body));
    CHECK(app.world().insert(entity, rigid));
    cellbody2d::give(app.world(), entity, grid);
    return entity;
}

} // namespace

TEST_CASE("rigid2d: a bar falls, lands on the ground, lies flat on it and rests") {
    auto app = game();
    ground(app);
    const auto log = rigid_at(app, bar(40, 6), 300.0F, 100.0F);
    app.run_frames(200);
    const auto* at = app.world().get<transform2d::Position>(log);
    CHECK(std::abs(at->y - (256.0F - 6.0F)) < 3.0F); // (on the ground, not in it)
    CHECK(std::abs(at->x - 300.0F) < 2.0F);
    CHECK(std::abs(app.world().get<transform2d::Rotation>(log)->angle) < 2.0F);
    CHECK(app.world().get<rigid2d::Rigid>(log)->asleep);
    CHECK(app.world().get<rigid2d::Rigid>(log)->mass == 40.0F * 6.0F * 4.0F);
}

TEST_CASE("rigid2d: a game taken up again leaves at rest what rests, and tips nothing twice") {
    auto whole = game();
    ground(whole);
    const auto log = rigid_at(whole, bar(40, 6), 300.0F, 100.0F);
    whole.run_frames(200);
    rigid2d::Rigid felled;
    felled.tip = true;
    const auto trunk = rigid_at(whole, bar(6, 40), 600.0F, 100.0F, felled);
    whole.world().get<transform2d::Velocity>(trunk)->x = 60.0F;
    whole.run_frames(10);
    const ge::app::Snapshot copy = ge::app::take_snapshot(whole);
    CHECK(copy.ok());
    auto again = game();
    CHECK(ge::app::restore_snapshot(again, copy.bytes).ok());
    whole.run_frames(1);
    again.run_frames(1);
    CHECK(again.world().get<rigid2d::Rigid>(log)->asleep);
    CHECK(again.world().fingerprint() == whole.world().fingerprint());
}

TEST_CASE("rigid2d: a post standing on a narrow foot, heavier on one side, topples to that side") {
    auto app = game();
    ground(app);
    // An L: a tall post, a heavy arm to the right at its top.
    cellbody2d::Grid l = bar(30, 60);
    for (int row = 0; row < 60; row += 1) {
        for (int column = 0; column < 30; column += 1) {
            const bool post = column < 6;
            const bool arm = row < 10;
            l.cells[cellbody2d::place(column, row, 30)] = post || arm ? Cell::Dense : Cell::Empty;
        }
    }
    const auto post = rigid_at(app, l, 300.0F, 256.0F - 61.0F);
    app.run_frames(240);
    const float angle = app.world().get<transform2d::Rotation>(post)->angle;
    CHECK(angle > 45.0F); // (clockwise: to the right)
    CHECK(app.world().get<transform2d::Position>(post)->y < 256.0F);
}

TEST_CASE("rigid2d: on a slope, a smooth bar slides down; a rough one stays") {
    auto app = game();
    ground(app, 0.35F);
    rigid2d::Rigid ice;
    ice.friction = 0.02F;
    const auto slick = rigid_at(app, bar(20, 4), 300.0F, 100.0F, ice);
    rigid2d::Rigid rough;
    rough.friction = 1.0F;
    const auto stuck = rigid_at(app, bar(20, 4), 600.0F, 150.0F, rough);
    app.run_frames(120);
    const float slid = app.world().get<transform2d::Position>(slick)->x - 300.0F;
    const float held = app.world().get<transform2d::Position>(stuck)->x - 600.0F;
    CHECK(slid > 40.0F);
    CHECK(held < slid * 0.5F);
}

TEST_CASE("rigid2d: a bar dropped on another lies on it") {
    auto app = game();
    ground(app);
    const auto under = rigid_at(app, bar(40, 6), 300.0F, 240.0F);
    const auto over = rigid_at(app, bar(20, 6), 300.0F, 150.0F);
    app.run_frames(200);
    const float low = app.world().get<transform2d::Position>(under)->y;
    const float high = app.world().get<transform2d::Position>(over)->y;
    CHECK(std::abs(low - 250.0F) < 3.0F);
    CHECK(std::abs(high - (250.0F - 12.0F)) < 4.0F);
}

TEST_CASE("rigid2d: a stake falling fast point first plants itself in the ground") {
    auto app = game();
    ground(app);
    rigid2d::Rigid rigid;
    rigid.plant_speed = 500.0F;
    const cellbody2d::Grid stake = bar(3, 40);
    const auto thing = rigid_at(app, stake, 300.0F, 0.0F, rigid);
    app.world().get<transform2d::Velocity>(thing)->y = 900.0F;
    app.run_frames(60);
    const auto* got = app.world().get<rigid2d::Rigid>(thing);
    CHECK(got->planted);
    CHECK(app.world().get<transform2d::Position>(thing)->y > 256.0F - 40.0F + 4.0F); // (in it)
    CHECK(std::abs(app.world().get<transform2d::Rotation>(thing)->angle) < 1.0F);
}

TEST_CASE("rigid2d: its collision2d.Shape lies along its dense cells") {
    auto app = game();
    ground(app);
    const auto log = rigid_at(app, bar(40, 6), 300.0F, 100.0F);
    CHECK(app.world().insert(log, collision2d::Shape{}));
    app.run_frames(1);
    const auto* shape = app.world().get<collision2d::Shape>(log);
    const auto* at = app.world().get<transform2d::Position>(log);
    CHECK(shape->on);
    CHECK(!shape->round);
    CHECK(std::abs(shape->thickness - 6.0F * 1.6F * 2.0F * 0.2886F * 2.0F) < 2.5F);
    const float x0 = at->x + shape->start_x;
    CHECK(std::abs(std::abs(shape->end_x - x0) - (80.0F - shape->thickness)) < 3.0F);
    CHECK(std::abs(shape->end_y - at->y) < 1.0F);
}

TEST_CASE("rigid2d: what falls fast does not go through a thin limb that holds (anchored)") {
    auto app = game();
    ground(app);
    // A thin limb across, 4 units thick, held where it is (no Rigid: it never moves).
    const ge::ecs::Entity limb = app.world().spawn();
    CHECK(app.world().insert(limb, transform2d::Position{300.0F, 120.0F}));
    cellbody2d::Body held;
    held.anchored = true;
    CHECK(app.world().insert(limb, held));
    cellbody2d::give(app.world(), limb, bar(60, 2));
    // A heavy log dropped fast onto it from above.
    const auto log = rigid_at(app, bar(30, 8), 300.0F, 20.0F);
    app.world().get<transform2d::Velocity>(log)->y = 1500.0F;
    app.run_frames(90);
    const float y = app.world().get<transform2d::Position>(log)->y;
    CHECK(y < 120.0F); // (on the limb, not through it to the ground)
}

TEST_CASE("rigid2d: a big piece falling on a small one at rest lies on it, not through it") {
    auto app = game();
    ground(app);
    // A thin stick at rest on the ground.
    const auto stick = rigid_at(app, bar(60, 3), 300.0F, 253.0F);
    app.run_frames(60);
    CHECK(app.world().get<rigid2d::Rigid>(stick)->asleep);
    // A wide slab whose few edge points fall either side of the stick.
    const rigid2d::Rigid rigid;
    const auto slab = rigid_at(app, bar(120, 30), 300.0F, 100.0F, rigid);
    app.world().get<transform2d::Velocity>(slab)->y = 1200.0F;
    app.run_frames(120);
    const float y = app.world().get<transform2d::Position>(slab)->y;
    // (Resting on the stick, 6 units thick: on the ground alone it would lie at about 227.)
    CHECK(y < 225.0F);
}

TEST_CASE(
    "rigid2d: through_kin, a piece falls through what was cut from the same body, not the rest") {
    auto app = game();
    ground(app);
    const auto cut_from = [](std::uint64_t kin) {
        cellbody2d::Grid grid = bar(40, 6);
        grid.kin = kin;
        return grid;
    };
    rigid2d::Rigid through;
    through.through_kin = true;
    // Under each, a piece lying on the ground: of the same body, of another.
    static_cast<void>(rigid_at(app, cut_from(7U), 300.0F, 240.0F));
    static_cast<void>(rigid_at(app, cut_from(8U), 600.0F, 240.0F));
    const auto kin = rigid_at(app, cut_from(7U), 300.0F, 150.0F, through);
    const auto other = rigid_at(app, cut_from(9U), 600.0F, 150.0F, through);
    app.run_frames(200);
    CHECK(std::abs(app.world().get<transform2d::Position>(kin)->y - 250.0F) < 3.0F);
    CHECK(std::abs(app.world().get<transform2d::Position>(other)->y - (250.0F - 12.0F)) < 4.0F);
}

TEST_CASE("rigid2d: light_ground, a crown turned over lies on its leaves, not in the ground") {
    // A trunk (dense) over a crown (light), 40 units wide, the crown down.
    const auto turned = [] {
        cellbody2d::Grid grid = bar(20, 30);
        for (int row = 0; row < 30; row += 1) {
            for (int column = 0; column < 20; column += 1) {
                Cell cell = row < 10 ? Cell::Empty : Cell::Light;
                if (row < 10 && column >= 8 && column < 12) {
                    cell = Cell::Dense; // the trunk
                }
                grid.cells[cellbody2d::place(column, row, 20)] = cell;
            }
        }
        return grid;
    };
    auto app = game();
    ground(app);
    rigid2d::Rigid on_leaves;
    on_leaves.light_ground = true;
    const auto held = rigid_at(app, turned(), 200.0F, 200.0F, on_leaves);
    const auto sunk = rigid_at(app, turned(), 500.0F, 200.0F);
    app.run_frames(180);
    // (Its crown's foot, 30 under its middle, on the ground at 256; without, only its trunk holds.)
    CHECK(app.world().get<transform2d::Position>(held)->y < 230.0F);
    CHECK(app.world().get<transform2d::Position>(sunk)->y > 250.0F);
}

TEST_CASE("rigid2d: a round thing tilted on the ground settles, it does not rock on") {
    // A half disc, flat side up, round side down, 40 units across.
    cellbody2d::Grid bowl = bar(20, 10);
    for (int row = 0; row < 10; row += 1) {
        for (int column = 0; column < 20; column += 1) {
            const float dx = static_cast<float>(column) - 9.5F;
            const float dy = static_cast<float>(row) + 0.5F;
            bowl.cells[cellbody2d::place(column, row, 20)] =
                (dx * dx) + (dy * dy) <= 100.0F ? Cell::Dense : Cell::Empty;
        }
    }
    auto app = game();
    ground(app);
    const auto thing = rigid_at(app, bowl, 300.0F, 246.0F);
    app.world().get<transform2d::Rotation>(thing)->angle = 30.0F;
    // Back upright within half a second (one swing, no more), then at rest.
    app.run_frames(30);
    CHECK(std::abs(app.world().get<transform2d::Rotation>(thing)->angle) < 4.0F);
    app.run_frames(90);
    CHECK(std::abs(app.world().get<transform2d::Rotation>(thing)->angle) < 4.0F);
    CHECK(app.world().get<rigid2d::Rigid>(thing)->asleep);
}
