#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/mod/camera2d/camera2d.gen.hpp"
#include "ge/mod/goals/goals.gen.hpp"
#include "ge/mod/grid2d/grid2d.gen.hpp"
#include "ge/mod/nav2d/nav2d.gen.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string>

namespace {

namespace camera2d = ge::mod::camera2d;
namespace goals = ge::mod::goals;
namespace grid2d = ge::mod::grid2d;
namespace nav2d = ge::mod::nav2d;
namespace reserve = ge::mod::reserve;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;

constexpr std::uint32_t none = 4294967295U;
// Tags.
constexpr std::uint32_t me = 0U;
constexpr std::uint32_t well = 1U;
constexpr std::uint32_t field = 2U;
constexpr std::uint32_t water = 3U;
constexpr std::uint32_t grain = 4U;
// Actions.
constexpr std::uint32_t drink = 0U;
constexpr std::uint32_t reap = 1U;
constexpr std::uint32_t arrive = 2U;
constexpr std::uint32_t busy = 3U;
constexpr std::uint32_t idle = 4U;

bool near(float a, float b) {
    return std::fabs(a - b) < 0.01F;
}

// A board of 20 by 5 cells of 1 unit, the cell (col, row) centred on (col, row); a well at
// x 2, a field at x 16, and the villager who goes from one to the other.
struct Village {
    ge::app::App app;
    ge::ecs::Entity villager;

    Village() {
        transform2d::install(app);
        camera2d::install(app);
        grid2d::install(app);
        nav2d::install(app);
        ge::mod::tag::install(app);
        reserve::install(app);
        goals::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(
            ge::app::ActionNames{{"drink", "reap", "arrive", "busy", "idle"}});
        const auto board = app.world().spawn();
        CHECK(app.world().insert(board, transform2d::Position{9.5F, 2.0F}));
        grid2d::Grid grid;
        grid.columns = 20;
        grid.rows = 5;
        grid.cell_width = 1.0F;
        grid.cell_height = 1.0F;
        CHECK(app.world().insert(board, grid));
        place(well, 2.0F);
        place(field, 16.0F);
        villager = app.world().spawn();
        CHECK(app.world().insert(villager, transform2d::Position{9.0F, 2.0F}));
        nav2d::Walker walker;
        walker.speed = 10.0F;
        CHECK(app.world().insert(villager, walker));
        goals::Seeker seeker;
        seeker.busy_action = busy;
        seeker.idle_action = idle;
        CHECK(app.world().insert(villager, seeker));
        CHECK(app.world().insert(villager, tag::Tag{me}));
    }

    void place(std::uint32_t name, float x) {
        const auto entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Position{x, 2.0F}));
        CHECK(app.world().insert(entity, tag::Tag{name}));
    }

    ge::ecs::Entity stock(std::uint32_t name, float amount) {
        const auto entity = app.world().spawn();
        reserve::Reserve made;
        made.amount = amount;
        made.max = 100.0F;
        CHECK(app.world().insert(entity, made));
        CHECK(app.world().insert(entity, tag::Tag{name}));
        return entity;
    }

    [[nodiscard]] std::uint32_t index(const std::string& name) const {
        const auto* table = app.world().resource<ge::app::FieldTable>();
        const auto found = std::find_if(table->entries.begin(), table->entries.end(),
                                        [&name](const auto& entry) { return entry.name == name; });
        CHECK(found != table->entries.end());
        return static_cast<std::uint32_t>(found - table->entries.begin());
    }

    ge::ecs::Entity goal(std::uint32_t source, float from, float to, std::uint32_t where,
                         std::int32_t priority, std::uint32_t hold) {
        const auto entity = app.world().spawn();
        goals::Goal made;
        made.seeker = me;
        made.source = source;
        made.field = source == none ? none : index("reserve.Reserve.amount");
        made.from = from;
        made.to = to;
        made.place = where;
        made.priority = priority;
        made.hold = hold;
        CHECK(app.world().insert(entity, made));
        return entity;
    }

    [[nodiscard]] const goals::Seeker& seeker() const {
        return *app.world().get<goals::Seeker>(villager);
    }
    [[nodiscard]] float x() const { return app.world().get<transform2d::Position>(villager)->x; }
    [[nodiscard]] bool down(const char* action) const {
        return app.world().resource<ge::app::Actions>()->down(action);
    }
    void set(ge::ecs::Entity stock, float amount) {
        app.world().get<reserve::Reserve>(stock)->amount = amount;
    }
};

} // namespace

TEST_CASE("goals: a seeker walks to its goal and holds its action there") {
    Village village;
    const auto grain_stock = village.stock(grain, 0.0F);
    const auto reaping = village.goal(grain, 0.0F, 10.0F, field, 0, reap);
    village.app.run_frames(2);
    CHECK(village.app.world().get<goals::Goal>(reaping)->wanted);
    CHECK(village.seeker().goal == reaping.to_link());
    CHECK(village.seeker().state == 1U);
    CHECK(!village.down("reap"));
    village.app.run_frames(120);
    CHECK(village.seeker().state == 2U);
    CHECK(std::fabs(village.x() - 16.0F) <= 1.5F);
    CHECK(village.down("reap"));
    village.set(grain_stock, 10.0F); // reaped enough: the goal is no longer wanted
    village.app.run_frames(1);
    CHECK(!village.app.world().get<goals::Goal>(reaping)->wanted);
    CHECK(village.seeker().goal == 0U);
    CHECK(!village.down("reap"));
    village.set(grain_stock, 5.0F); // between from and to: it does not start again
    village.app.run_frames(1);
    CHECK(village.seeker().goal == 0U);
    village.set(grain_stock, 0.0F);
    village.app.run_frames(1);
    CHECK(village.seeker().goal == reaping.to_link());
    CHECK(village.app.world().get<goals::Goal>(reaping)->times == 2U);
}

TEST_CASE("goals: the most urgent goal wins, and is kept until it is met") {
    Village village;
    const auto water_stock = village.stock(water, 10.0F);
    village.stock(grain, 0.0F);
    const auto drinking = village.goal(water, 2.0F, 8.0F, well, 5, drink);
    const auto reaping = village.goal(grain, 0.0F, 10.0F, field, 0, reap);
    village.app.run_frames(2);
    CHECK(village.seeker().goal == reaping.to_link());
    village.set(water_stock, 2.0F); // thirsty: off to the well
    village.app.run_frames(1);
    CHECK(village.seeker().goal == drinking.to_link());
    CHECK(village.app.world().get<goals::Goal>(drinking)->followed);
    CHECK(!village.app.world().get<goals::Goal>(reaping)->followed);
    village.app.run_frames(120);
    CHECK(village.down("drink"));
    CHECK(!village.down("reap"));
    village.set(water_stock, 5.0F); // not yet back to 8: it keeps drinking
    village.app.run_frames(1);
    CHECK(village.seeker().goal == drinking.to_link());
    village.set(water_stock, 8.0F);
    village.app.run_frames(1);
    CHECK(village.seeker().goal == reaping.to_link());
    CHECK(!village.down("drink"));
    CHECK(village.seeker().switches == 3U);
}

TEST_CASE("goals: a spending goal, a gate, a press on arrival, and busy and idle time") {
    Village village;
    const auto grain_stock = village.stock(grain, 0.0F);
    const auto water_stock = village.stock(water, 0.0F);
    // Take the grain to the well once there are 6 or more, until none is left; only with water.
    const auto carrying = village.goal(grain, 6.0F, 0.0F, well, 0, none);
    auto& made = *village.app.world().get<goals::Goal>(carrying);
    made.press = arrive;
    made.gate_source = water;
    made.gate_field = village.index("reserve.Reserve.amount");
    made.gate_min = 1.0F;
    village.app.run_frames(2);
    CHECK(village.seeker().goal == 0U);
    village.set(grain_stock, 6.0F);
    village.app.run_frames(2);
    CHECK(village.app.world().get<goals::Goal>(carrying)->wanted);
    CHECK(village.seeker().goal == 0U); // no water: the gate stays shut
    village.set(water_stock, 1.0F);
    village.app.run_frames(1);
    CHECK(village.seeker().goal == carrying.to_link());
    bool arrived = false;
    for (int tick = 0; tick < 120 && !arrived; tick += 1) {
        village.app.run_frames(1);
        arrived = village.app.world().resource<ge::app::Actions>()->pressed("arrive");
    }
    CHECK(arrived);
    village.set(grain_stock, 3.0F); // still some left: kept
    village.app.run_frames(1);
    CHECK(village.seeker().goal == carrying.to_link());
    village.set(grain_stock, 0.0F);
    village.app.run_frames(2);
    CHECK(village.seeker().goal == 0U);
    CHECK(village.app.world().resource<ge::app::Actions>()->pressed("idle"));
    const goals::Seeker& seeker = village.seeker();
    CHECK(seeker.busy > 0.0);
    CHECK(seeker.idle > 0.0);
    const double before = seeker.idle;
    village.app.world().resource<ge::app::Time>()->speed = 4U; // a quicker game: less real time
    village.app.run_frames(60);
    CHECK(std::fabs(village.seeker().idle - before - 0.25) < 0.01);
}

TEST_CASE("goals: a goal with no field is always wanted; Disabled goals and seekers rest") {
    Village village;
    const auto wandering = village.goal(none, 0.0F, 1.0F, field, -1, none);
    const auto water_stock = village.stock(water, 0.0F);
    const auto drinking = village.goal(water, 2.0F, 8.0F, well, 1, drink);
    village.app.run_frames(1);
    CHECK(village.seeker().goal == drinking.to_link());
    CHECK(village.app.world().insert(drinking, transform2d::Disabled{}));
    village.app.run_frames(1);
    CHECK(village.seeker().goal == wandering.to_link());
    CHECK(village.app.world().insert(village.villager, transform2d::Disabled{}));
    village.set(water_stock, 0.0F);
    CHECK(village.app.world().remove<transform2d::Disabled>(drinking));
    village.app.run_frames(1);
    CHECK(village.seeker().goal == wandering.to_link()); // a Disabled seeker keeps still
    CHECK(near(static_cast<float>(village.seeker().switches), 2.0F));
}

TEST_CASE("goals: with every, the press comes again while the seeker stays") {
    Village village;
    village.stock(grain, 0.0F);
    const auto reaping = village.goal(grain, 0.0F, 10.0F, field, 0, none);
    auto& made = *village.app.world().get<goals::Goal>(reaping);
    made.press = arrive;
    made.every = 0.5F;
    int presses = 0;
    for (int tick = 0; tick < 300; tick += 1) {
        village.app.run_frames(1);
        if (village.app.world().resource<ge::app::Actions>()->pressed("arrive")) {
            presses += 1;
        }
    }
    CHECK(village.seeker().state == 2U);
    CHECK(presses >= 6); // there after about 0.7 s, then a press every half second
    CHECK(presses <= 10);
}
