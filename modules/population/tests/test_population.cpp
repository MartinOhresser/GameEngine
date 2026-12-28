#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/spawn.hpp"
#include "ge/mod/clock/clock.gen.hpp"
#include "ge/mod/population/population.gen.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>
#include <vector>

namespace {

namespace clock = ge::mod::clock;
namespace population = ge::mod::population;
namespace reserve = ge::mod::reserve;
namespace transform2d = ge::mod::transform2d;

constexpr std::uint32_t food = 0U;
constexpr std::uint32_t comfort = 1U;

// A day lasts a second (60 ticks), and people live once a day.
struct Town {
    ge::app::App app;

    Town() {
        transform2d::install(app);
        clock::install(app);
        ge::mod::tag::install(app);
        reserve::install(app);
        population::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::ActionNames{{"left", "came"}});
        const auto calendar = app.world().spawn();
        clock::Clock made;
        made.day_seconds = 1.0F;
        CHECK(app.world().insert(calendar, made));
        census = app.world().spawn();
        population::Census settings;
        settings.mood = 1.0F; // all the way in a day
        settings.patience = 2.0F;
        settings.left_action = 0U;
        CHECK(app.world().insert(census, settings));
    }

    ge::ecs::Entity census;

    void need(std::uint32_t tier, std::uint32_t kind, float per_day, bool roof) {
        const auto entity = app.world().spawn();
        CHECK(app.world().insert(entity, population::Need{tier, kind, per_day, roof}));
    }

    ge::ecs::Entity stock(std::uint32_t kind, float amount) {
        const auto entity = app.world().spawn();
        reserve::Reserve made;
        made.kind = kind;
        made.amount = amount;
        made.max = 100000.0F;
        CHECK(app.world().insert(entity, made));
        return entity;
    }

    ge::ecs::Entity home(float x, std::uint32_t capacity) {
        const auto entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Position{x, 0.0F}));
        CHECK(app.world().insert(entity, population::Home{capacity, 0U}));
        return entity;
    }

    ge::ecs::Entity person(float x) {
        const auto entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Position{x, 0.0F}));
        CHECK(app.world().insert(entity, population::Person{}));
        return entity;
    }

    [[nodiscard]] const population::Census& counted() {
        return *app.world().get<population::Census>(census);
    }
};

bool near(float a, float b) {
    return std::abs(a - b) < 0.001F;
}

} // namespace

TEST_CASE("population: people eat, take the nearest home, and are as happy as their tiers") {
    Town town;
    town.need(1U, food, 2.0F, false);
    town.need(1U, 0U, 0.0F, true);
    town.need(2U, comfort, 1.0F, false); // nothing to give: the second tier is unmet
    const auto meals = town.stock(food, 100.0F);
    const auto far_home = town.home(10.0F, 1U);
    const auto near_home = town.home(1.0F, 1U);
    const auto anna = town.person(0.0F);
    const auto ben = town.person(0.0F);
    const auto carl = town.person(0.0F);
    town.app.run_frames(1);
    CHECK(town.app.world().get<population::Person>(anna)->home == near_home.to_link());
    CHECK(town.app.world().get<population::Person>(ben)->home == far_home.to_link());
    CHECK(town.app.world().get<population::Person>(carl)->home == 0U);
    CHECK(near(town.app.world().get<reserve::Reserve>(meals)->amount, 94.0F));
    // anna: the first tier met, the second not: 1/2; carl: half the first tier: 0.5/2
    CHECK(near(town.app.world().get<population::Person>(anna)->happiness, 0.5F));
    CHECK(town.app.world().get<population::Person>(anna)->level == 1U);
    CHECK(near(town.app.world().get<population::Person>(carl)->happiness, 0.25F));
    CHECK(town.counted().persons == 3U);
    CHECK(town.counted().homeless == 1U);
    CHECK(near(town.counted().people, 3.0F));
    CHECK(town.app.world().get<population::Home>(near_home)->residents == 1U);
}

TEST_CASE("population: a tier counts only above a half-met tier below; the unhappy leave") {
    Town town;
    town.need(1U, food, 1.0F, false);
    town.need(2U, comfort, 1.0F, false);
    town.stock(comfort, 100.0F); // comfort but no food: the second tier does not count
    const auto dora = town.person(0.0F);
    town.app.run_frames(1);
    CHECK(near(town.app.world().get<population::Person>(dora)->happiness, 0.0F));
    CHECK(town.app.world().get<population::Person>(dora)->level == 0U);
    bool left = false;
    for (int tick = 0; tick < 3 * 60; tick += 1) {
        town.app.run_frames(1);
        left = left || town.app.world().resource<ge::app::Actions>()->pressed("left");
    }
    CHECK(left);
    CHECK(!town.app.world().is_alive(dora));
    CHECK(town.counted().left == 1U);
    CHECK(town.counted().persons == 0U);
}

TEST_CASE("population: arrivals come while there is room, then fill the blocks") {
    Town town;
    town.home(0.0F, 2U);
    const auto block = town.app.world().spawn();
    population::Block district;
    district.count = 10.0F;
    district.capacity = 11.0F;
    CHECK(town.app.world().insert(block, district));
    const auto gate = town.app.world().spawn();
    CHECK(town.app.world().insert(gate, transform2d::Position{5.0F, 6.0F}));
    population::Arrivals arrivals;
    arrivals.prefab = 3U;
    arrivals.rate = 2.0F;
    arrivals.most_people = 2U;
    arrivals.action = 1U;
    CHECK(town.app.world().insert(gate, arrivals));
    std::vector<ge::app::SpawnRequest> made;
    town.app.set_prefab_spawner(
        [&made](ge::app::App&, const ge::app::SpawnRequest& request) { made.push_back(request); });
    town.app.run_frames(1); // two a day, a day at once: only two can be housed
    CHECK(made.size() == 2U);
    CHECK(made.front().prefab == 3U);
    CHECK(near(made.front().x, 5.0F));
    town.person(0.0F); // as the game would have made them
    town.person(0.0F);
    town.app.run_frames(60);
    CHECK(made.size() == 2U); // the homes are full: one goes to the block, which is then full
    CHECK(near(town.app.world().get<population::Block>(block)->count, 11.0F));
    CHECK(town.app.world().get<population::Arrivals>(gate)->arrived == 3U);
    CHECK(near(town.app.world().get<population::Block>(block)->workforce, 5.0F));
}

TEST_CASE("population: a block eats as many times as it counts people, and dwindles unhappy") {
    Town town;
    town.need(1U, food, 1.0F, false);
    const auto meals = town.stock(food, 30.0F);
    const auto block = town.app.world().spawn();
    population::Block district;
    district.count = 20.0F;
    district.capacity = 100.0F;
    district.leave_per_day = 0.5F;
    CHECK(town.app.world().insert(block, district));
    town.app.run_frames(1);
    CHECK(near(town.app.world().get<reserve::Reserve>(meals)->amount, 10.0F));
    CHECK(near(town.app.world().get<population::Block>(block)->happiness, 1.0F));
    town.app.run_frames(60); // 10 for 20: half met, happiness 0.5
    CHECK(near(town.app.world().get<population::Block>(block)->happiness, 0.5F));
    town.app.run_frames(60); // nothing left: 0, and half of them leave
    CHECK(near(town.app.world().get<population::Block>(block)->happiness, 0.0F));
    CHECK(near(town.app.world().get<population::Block>(block)->count, 10.0F));
    CHECK(near(town.counted().people, 10.0F));
}
