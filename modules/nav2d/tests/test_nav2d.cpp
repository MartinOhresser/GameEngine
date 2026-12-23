#include "ge/app/app.hpp"
#include "ge/app/snapshot.hpp"
#include "ge/mod/camera2d/camera2d.gen.hpp"
#include "ge/mod/grid2d/grid2d.gen.hpp"
#include "ge/mod/nav2d/nav2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>

namespace {

namespace camera2d = ge::mod::camera2d;
namespace grid2d = ge::mod::grid2d;
namespace nav2d = ge::mod::nav2d;
namespace transform2d = ge::mod::transform2d;

// A board of 10 by 5 cells of 1 by 1 unit whose top left cell is centred on (0, 0): the cell
// (col, row) is at (col, row).
struct Board {
    ge::app::App app;

    Board() {
        transform2d::install(app);
        camera2d::install(app);
        grid2d::install(app);
        nav2d::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        const auto board = app.world().spawn();
        CHECK(app.world().insert(board, transform2d::Position{4.5F, 2.0F}));
        grid2d::Grid grid;
        grid.columns = 10;
        grid.rows = 5;
        grid.cell_width = 1.0F;
        grid.cell_height = 1.0F;
        CHECK(app.world().insert(board, grid));
    }

    ge::ecs::Entity walker(float x, float y, std::int32_t col, std::int32_t row) {
        const auto entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Position{x, y}));
        nav2d::Walker walker;
        walker.speed = 6.0F; // a cell in 10 ticks
        walker.goal_col = col;
        walker.goal_row = row;
        walker.go = true;
        CHECK(app.world().insert(entity, walker));
        return entity;
    }

    void region(std::int32_t col, std::int32_t row, std::uint32_t columns, std::uint32_t rows,
                float cost) {
        const auto entity = app.world().spawn();
        CHECK(app.world().insert(entity, nav2d::Region{0U, col, row, columns, rows, cost}));
    }

    ge::ecs::Entity on_cell(std::int32_t col, std::int32_t row) {
        const auto entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Position{0.0F, 0.0F}));
        grid2d::GridPos at;
        at.col = col;
        at.row = row;
        CHECK(app.world().insert(entity, at));
        return entity;
    }

    [[nodiscard]] const nav2d::Walker& state(ge::ecs::Entity entity) {
        return *app.world().get<nav2d::Walker>(entity);
    }
    [[nodiscard]] const transform2d::Position& at(ge::ecs::Entity entity) {
        return *app.world().get<transform2d::Position>(entity);
    }

    /// Ticks until the walker is no longer on its way (at most limit).
    int ticks_to_arrive(ge::ecs::Entity entity, int limit = 1000) {
        int ticks = 0;
        do {
            app.run_frames(1);
            ticks += 1;
        } while (state(entity).state == 1U && ticks < limit);
        return ticks;
    }
};

bool near(float a, float b) {
    return std::abs(a - b) < 0.01F;
}

} // namespace

TEST_CASE("nav2d: a walker goes straight across an open board, facing where it goes") {
    Board board;
    const auto walker = board.walker(0.0F, 2.0F, 4, 2);
    CHECK(board.app.world().insert(walker, transform2d::Rotation{90.0F}));
    board.app.run_frames(1);
    CHECK(board.state(walker).state == 1U);
    CHECK(!board.state(walker).go);
    CHECK(board.state(walker).steps == 4U);
    CHECK(near(board.app.world().get<transform2d::Rotation>(walker)->angle, 0.0F));
    const int ticks = 1 + board.ticks_to_arrive(walker);
    CHECK(ticks >= 40);
    CHECK(ticks <= 41);
    CHECK(board.state(walker).state == 2U);
    CHECK(near(board.at(walker).x, 4.0F));
    CHECK(near(board.at(walker).y, 2.0F));
    board.app.run_frames(5); // at rest: nothing moves
    CHECK(near(board.at(walker).x, 4.0F));
}

TEST_CASE("nav2d: a walker goes round a wall through its gap, never cutting a corner") {
    Board board;
    board.region(5, 0, 1, 4, 0.0F); // a wall at col 5, open only at row 4
    const auto walker = board.walker(2.0F, 0.0F, 8, 0);
    board.app.run_frames(1);
    CHECK(board.state(walker).state == 1U);
    CHECK(board.state(walker).steps >= 8U);
    bool crossed_the_wall = false;
    for (int tick = 0; tick < 400 && board.state(walker).state == 1U; tick += 1) {
        board.app.run_frames(1);
        const auto& at = board.at(walker);
        crossed_the_wall = crossed_the_wall || (at.x > 4.5F && at.x < 5.5F && at.y < 3.5F);
    }
    CHECK(!crossed_the_wall);
    CHECK(board.state(walker).state == 2U);
    CHECK(near(board.at(walker).x, 8.0F));
}

TEST_CASE("nav2d: cheaper cells are quicker, and a road is taken even if longer") {
    Board slow;
    const auto plain = slow.walker(0.0F, 0.0F, 6, 0);
    const int plain_ticks = slow.ticks_to_arrive(plain);

    Board quick;
    for (std::int32_t col = 0; col <= 6; col += 1) {
        const auto road = quick.on_cell(col, 1);
        CHECK(quick.app.world().insert(road, nav2d::Cost{0.25F, 1U, 1U}));
    }
    const auto walker = quick.walker(0.0F, 0.0F, 6, 0);
    const int road_ticks = quick.ticks_to_arrive(walker);
    CHECK(road_ticks < plain_ticks);
    CHECK(near(quick.at(walker).x, 6.0F));
    CHECK(near(quick.at(walker).y, 0.0F));
}

TEST_CASE("nav2d: a goal that cannot be crossed brings the walker to the nearest cell that can") {
    Board board;
    const auto house = board.on_cell(6, 2);
    CHECK(board.app.world().insert(house, grid2d::Blocked{}));
    CHECK(board.app.world().insert(house, nav2d::Cost{0.0F, 2U, 1U})); // and the cell at 7
    const auto walker = board.walker(0.0F, 2.0F, 6, 2);
    board.ticks_to_arrive(walker);
    CHECK(board.state(walker).state == 2U);
    CHECK(near(board.at(walker).x, 5.0F));
}

TEST_CASE("nav2d: no way when the goal is walled off; a Ground of 0 leaves only the regions") {
    Board walled;
    walled.region(5, 0, 1, 5, 0.0F);
    const auto walker = walled.walker(0.0F, 0.0F, 8, 0);
    walled.app.run_frames(1);
    CHECK(walled.state(walker).state == 3U);
    CHECK(walled.state(walker).steps == 0U);

    Board sea;
    const auto ground = sea.app.world().spawn();
    CHECK(sea.app.world().insert(ground, nav2d::Ground{0U, 0.0F}));
    sea.region(0, 0, 4, 1, 1.0F); // an island of 4 cells
    const auto swimmer = sea.walker(0.0F, 0.0F, 9, 4);
    sea.ticks_to_arrive(swimmer);
    CHECK(sea.state(swimmer).state == 2U);
    CHECK(near(sea.at(swimmer).x, 3.0F)); // the nearest cell of the island
    CHECK(near(sea.at(swimmer).y, 0.0F));
}

TEST_CASE("nav2d: a way that something new blocks is found again; Disabled stops a walker") {
    Board board;
    const auto walker = board.walker(0.0F, 2.0F, 8, 2);
    board.app.run_frames(5);
    const auto rock = board.on_cell(4, 2);
    CHECK(board.app.world().insert(rock, grid2d::Blocked{}));
    bool stepped_on_rock = false;
    for (int tick = 0; tick < 300 && board.state(walker).state != 2U; tick += 1) {
        board.app.run_frames(1);
        const auto& at = board.at(walker);
        stepped_on_rock = stepped_on_rock || (near(at.x, 4.0F) && near(at.y, 2.0F));
    }
    CHECK(!stepped_on_rock);
    CHECK(board.state(walker).state == 2U);

    nav2d::Walker& again = *board.app.world().get<nav2d::Walker>(walker);
    again.goal_col = 0;
    again.go = true;
    CHECK(board.app.world().insert(walker, transform2d::Disabled{}));
    board.app.run_frames(20);
    CHECK(board.state(walker).state == 1U);
    CHECK(near(board.at(walker).x, 8.0F));
}

TEST_CASE("nav2d: a walker driven by a velocity gives up its way and stays on the ground") {
    Board board;
    const auto ground = board.app.world().spawn();
    CHECK(board.app.world().insert(ground, nav2d::Ground{0U, 0.0F}));
    board.region(0, 0, 4, 2, 1.0F); // a ledge: columns 0 to 3, rows 0 and 1
    const auto walker = board.walker(0.0F, 0.0F, 3, 0);
    board.app.run_frames(5);
    CHECK(board.state(walker).state == 1U);

    // Pushed right and down: the way is given up, and it slides along the bottom edge.
    CHECK(board.app.world().insert(walker, transform2d::Velocity{3.0F, 3.0F}));
    board.app.run_frames(40);
    CHECK(board.state(walker).state == 0U);
    CHECK(board.at(walker).y < 1.5F);
    CHECK(board.at(walker).x > 1.5F);
    board.app.run_frames(200);
    CHECK(board.at(walker).x < 3.5F);
    CHECK(board.at(walker).y < 1.5F);
}

TEST_CASE("nav2d: a way being followed is the same once the game is taken up again") {
    Board whole;
    const auto entity = whole.walker(0.0F, 0.0F, 9, 4);
    whole.region(3, 0, 1, 4, 0.0F);
    const auto stopped_in = whole.app.world().spawn();
    CHECK(whole.app.world().insert(stopped_in, transform2d::Position{1.0F, 1.0F}));
    whole.app.run_frames(37); // between two cells

    const ge::app::Snapshot copy = ge::app::take_snapshot(whole.app);
    CHECK(copy.ok());
    Board again;
    CHECK(ge::app::restore_snapshot(again.app, copy.bytes).ok());
    for (int tick = 0; tick < 200; tick += 1) {
        whole.app.run_frames(1);
        again.app.run_frames(1);
        CHECK(again.at(entity) == whole.at(entity));
    }
    CHECK(again.app.world().fingerprint() == whole.app.world().fingerprint());
}
