#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/snapshot.hpp"
#include "ge/mod/camera2d/camera2d.gen.hpp"
#include "ge/mod/clock/clock.gen.hpp"
#include "ge/mod/grid2d/grid2d.gen.hpp"
#include "ge/mod/jobs/jobs.gen.hpp"
#include "ge/mod/nav2d/nav2d.gen.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>

namespace {

namespace camera2d = ge::mod::camera2d;
namespace clock = ge::mod::clock;
namespace grid2d = ge::mod::grid2d;
namespace jobs = ge::mod::jobs;
namespace nav2d = ge::mod::nav2d;
namespace reserve = ge::mod::reserve;
namespace transform2d = ge::mod::transform2d;

constexpr std::uint32_t fishing = 0U;
constexpr std::uint32_t woodcutting = 1U;
constexpr std::uint32_t none = 4294967295U;
constexpr std::uint32_t fish = 0U;
constexpr std::uint32_t gold = 1U;

// A board of 20 by 5 cells of 1 unit: the cell (col, row) is centred on (col, row).
struct Colony {
    ge::app::App app;

    Colony() {
        transform2d::install(app);
        camera2d::install(app);
        grid2d::install(app);
        nav2d::install(app);
        clock::install(app);
        ge::mod::tag::install(app);
        reserve::install(app);
        jobs::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::ActionNames{{"work", "show", "shown", "nobody"}});
        const auto board = app.world().spawn();
        CHECK(app.world().insert(board, transform2d::Position{9.5F, 2.0F}));
        grid2d::Grid grid;
        grid.columns = 20;
        grid.rows = 5;
        grid.cell_width = 1.0F;
        grid.cell_height = 1.0F;
        CHECK(app.world().insert(board, grid));
    }

    ge::ecs::Entity worker(float x, std::uint32_t trade, float skill = 1.0F) {
        const auto entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Position{x, 2.0F}));
        nav2d::Walker walker;
        walker.speed = 6.0F;
        CHECK(app.world().insert(entity, walker));
        jobs::Worker made;
        made.trade = trade;
        made.skill = skill;
        CHECK(app.world().insert(entity, made));
        return entity;
    }

    ge::ecs::Entity workplace(float x, std::uint32_t trade, std::uint32_t slots = 1U,
                              float teach = 0.0F) {
        const auto entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Position{x, 2.0F}));
        jobs::Workplace made;
        made.trade = trade;
        made.slots = slots;
        made.teach = teach;
        CHECK(app.world().insert(entity, made));
        return entity;
    }

    ge::ecs::Entity stock(float x, std::uint32_t kind, float amount, float max = 100.0F) {
        const auto entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Position{x, 2.0F}));
        reserve::Reserve made;
        made.kind = kind;
        made.amount = amount;
        made.max = max;
        CHECK(app.world().insert(entity, made));
        return entity;
    }

    void hold(const char* action, bool down) {
        app.world().resource<ge::app::LiveInput>()->set(action, down ? 1.0F : 0.0F);
    }

    [[nodiscard]] const jobs::Worker& who(ge::ecs::Entity entity) {
        return *app.world().get<jobs::Worker>(entity);
    }
    [[nodiscard]] jobs::Workplace& where(ge::ecs::Entity entity) {
        return *app.world().get<jobs::Workplace>(entity);
    }
    [[nodiscard]] float amount(ge::ecs::Entity entity) {
        return app.world().get<reserve::Reserve>(entity)->amount;
    }
};

bool near(float a, float b) {
    return std::abs(a - b) < 0.01F;
}

} // namespace

TEST_CASE("jobs: a worker takes the open workplace of its trade, walks there and works") {
    Colony colony;
    const auto other_trade = colony.workplace(2.0F, woodcutting);
    const auto far = colony.workplace(15.0F, fishing);
    const auto close = colony.workplace(10.0F, fishing);
    const auto anna = colony.worker(0.0F, fishing, 1.5F);
    colony.app.run_frames(1);
    CHECK(colony.who(anna).state == 1U);
    CHECK(colony.who(anna).place == close.to_link());
    CHECK(colony.where(close).taken == 1U);
    CHECK(colony.where(far).taken == 0U);
    CHECK(colony.where(other_trade).taken == 0U);
    colony.app.run_frames(120);
    CHECK(colony.who(anna).state == 2U);
    CHECK(colony.where(close).working == 1U);
    CHECK(near(colony.where(close).effort, 1.5F));
    CHECK(colony.where(far).effort == 0.0F);
}

TEST_CASE("jobs: the highest priority first; a workplace that hires teaches its trade") {
    Colony colony;
    const auto near_one = colony.workplace(1.0F, none);
    const auto urgent = colony.workplace(8.0F, none);
    colony.where(urgent).priority = 2;
    const auto school = colony.workplace(12.0F, woodcutting);
    colony.where(school).hires = true;
    const auto first = colony.worker(0.0F, none);
    colony.app.run_frames(1);
    CHECK(colony.who(first).place == urgent.to_link());
    colony.where(near_one).slots = 0U;
    colony.where(urgent).slots = 1U;
    const auto second = colony.worker(0.0F, none);
    colony.app.run_frames(1);
    CHECK(colony.who(second).place == school.to_link());
    CHECK(colony.who(second).trade == woodcutting);
}

TEST_CASE("jobs: a workplace stays closed until a hand has done its work there") {
    Colony colony;
    const auto hut = colony.workplace(3.0F, fishing, 1U, 1.0F); // a second of work by hand
    const auto anna = colony.worker(0.0F, fishing);
    const auto player = colony.app.world().spawn();
    CHECK(colony.app.world().insert(player, transform2d::Position{4.0F, 2.0F}));
    jobs::Hand hand;
    hand.action = 0U;
    hand.power = 2.0F;
    CHECK(colony.app.world().insert(player, hand));
    colony.app.run_frames(10);
    CHECK(!colony.where(hut).open);
    CHECK(colony.who(anna).state == 0U);
    colony.hold("work", true);
    colony.app.run_frames(1);
    CHECK(near(colony.where(hut).effort, 2.0F));
    CHECK(colony.app.world().get<jobs::Hand>(player)->working);
    CHECK(colony.app.world().get<jobs::Hand>(player)->place == hut.to_link());
    colony.app.run_frames(30);
    colony.hold("work", false);
    colony.app.run_frames(40); // the worker was waiting: it tries again and comes
    CHECK(colony.where(hut).open);
    CHECK(!colony.app.world().get<jobs::Hand>(player)->working);
    CHECK(colony.who(anna).state == 2U);
}

TEST_CASE("jobs: the eye of the one in charge and a team leader make the work go better") {
    Colony colony;
    const auto mill = colony.workplace(1.0F, none, 2U);
    colony.worker(0.0F, none);
    const auto lead = colony.worker(0.0F, none);
    colony.app.run_frames(30);
    CHECK(near(colony.where(mill).effort, 2.0F));
    CHECK(colony.app.world().insert(lead, jobs::Lead{0.5F}));
    colony.app.run_frames(1);
    CHECK(near(colony.where(mill).effort, 3.0F));
    const auto boss = colony.app.world().spawn();
    CHECK(colony.app.world().insert(boss, transform2d::Position{5.0F, 2.0F}));
    CHECK(colony.app.world().insert(boss, jobs::Overseer{8.0F, 0.25F}));
    colony.app.run_frames(1);
    CHECK(near(colony.where(mill).effort, 3.75F));
    colony.app.world().get<transform2d::Position>(boss)->x = 19.0F; // too far
    colony.app.run_frames(1);
    CHECK(near(colony.where(mill).effort, 3.0F));
}

TEST_CASE("jobs: showing gives the nearest free worker the trade of the nearest workplace") {
    Colony colony;
    const auto hut = colony.workplace(3.0F, fishing);
    const auto anna = colony.worker(2.0F, none);
    colony.worker(12.0F, none); // too far
    const auto player = colony.app.world().spawn();
    CHECK(colony.app.world().insert(player, transform2d::Position{3.0F, 2.0F}));
    jobs::Teacher teacher;
    teacher.action = 1U;
    teacher.reach = 4.0F;
    teacher.done = 2U;
    teacher.refused = 3U;
    CHECK(colony.app.world().insert(player, teacher));
    colony.app.run_frames(5);
    CHECK(colony.who(anna).state == 0U); // it knows nothing: no workplace takes it
    CHECK(colony.app.world().get<jobs::Teacher>(player)->free == 1U); // the other is too far
    colony.hold("show", true);
    colony.app.run_frames(2); // a raised action is pressed on the tick after
    CHECK(colony.app.world().resource<ge::app::Actions>()->pressed("shown"));
    CHECK(colony.who(anna).trade == fishing);
    CHECK(colony.who(anna).place == hut.to_link());
    CHECK(colony.app.world().get<jobs::Teacher>(player)->shown == 1U);
    colony.hold("show", false);
    colony.app.run_frames(1);
    colony.hold("show", true); // the hut is full now
    colony.app.run_frames(2);
    CHECK(colony.app.world().resource<ge::app::Actions>()->pressed("nobody"));
}

TEST_CASE("jobs: workers keep their hours, and get better as they practise") {
    Colony colony;
    const auto calendar = colony.app.world().spawn();
    clock::Clock made;
    made.day_seconds = 24.0F; // an hour a second
    made.start_hour = 8.0F;
    CHECK(colony.app.world().insert(calendar, made));
    const auto mill = colony.workplace(1.0F, none);
    const auto anna = colony.worker(0.0F, none);
    auto& worker = *colony.app.world().get<jobs::Worker>(anna);
    worker.start_hour = 9.0F;
    worker.end_hour = 11.0F;
    worker.learn = 0.5F;
    colony.app.run_frames(30); // half past eight
    CHECK(colony.who(anna).state == 5U);
    colony.app.run_frames(60); // half past nine
    CHECK(colony.who(anna).state == 2U);
    colony.app.run_frames(120); // half past eleven
    CHECK(colony.who(anna).state == 5U);
    CHECK(colony.where(mill).taken == 0U);
    CHECK(colony.who(anna).hours > 1.7F);
    CHECK(near(colony.who(anna).skill, 1.0F + 0.5F * colony.who(anna).hours));
}

TEST_CASE("jobs: haulers carry what a stock has too much of to the stock that wants it") {
    Colony colony;
    const auto pond = colony.stock(2.0F, fish, 25.0F);
    CHECK(colony.app.world().insert(pond, jobs::Supply{5.0F, 0.0F}));
    const auto store = colony.stock(12.0F, fish, 0.0F);
    CHECK(colony.app.world().insert(store, jobs::Demand{15.0F, 0, 0.0F}));
    const auto carrier = colony.worker(0.0F, none);
    colony.app.world().get<jobs::Worker>(carrier)->hauls = true;
    colony.app.run_frames(1);
    CHECK(colony.who(carrier).state == 3U);
    CHECK(near(colony.who(carrier).load, 10.0F));
    colony.app.run_frames(1);
    CHECK(near(colony.app.world().get<jobs::Supply>(pond)->promised, 10.0F));
    CHECK(near(colony.app.world().get<jobs::Demand>(store)->coming, 10.0F));
    colony.app.run_frames(1000);
    CHECK(near(colony.amount(store), 15.0F));
    CHECK(near(colony.amount(pond), 10.0F));
    CHECK(colony.who(carrier).state == 0U);
}

TEST_CASE("jobs: wages are paid for every hour worked; unpaid workers leave") {
    Colony colony;
    const auto purse = colony.stock(0.0F, gold, 0.05F);
    const auto mill = colony.workplace(1.0F, none);
    colony.where(mill).wage = 3600.0F; // without a clock, an hour is 3600 s: 1 a second
    colony.where(mill).wage_kind = gold;
    const auto anna = colony.worker(0.0F, none);
    colony.app.run_frames(2);
    CHECK(colony.who(anna).state == 2U);
    CHECK(colony.amount(purse) < 0.05F);
    colony.app.run_frames(5);
    CHECK(colony.where(mill).unpaid);
    CHECK(colony.who(anna).state == 0U); // and it does not come back to work for nothing
    CHECK(colony.where(mill).taken == 0U);
}

TEST_CASE("jobs: a halted workplace takes nobody and lets its workers go") {
    Colony colony;
    const auto near_hut = colony.workplace(3.0F, fishing);
    const auto far_hut = colony.workplace(12.0F, fishing);
    const auto anna = colony.worker(2.0F, fishing);
    const auto* table = colony.app.world().resource<ge::app::FieldTable>();
    std::uint32_t field = 0U;
    while (table->entries.at(field).name != "jobs.Workplace.wage") {
        field += 1U;
    }
    auto* made = colony.app.world().get<jobs::Workplace>(near_hut);
    made->halt = field; // any number of the entity: here its own wage
    made->halt_at = 100.0F;
    colony.app.run_frames(5);
    CHECK(colony.who(anna).place == near_hut.to_link());
    made = colony.app.world().get<jobs::Workplace>(near_hut);
    made->wage = 100.0F;
    colony.app.run_frames(5);
    CHECK(!colony.where(near_hut).open);
    CHECK(colony.who(anna).place == far_hut.to_link());
}

TEST_CASE("jobs: a worker brings what its workplace made, until no stock has room") {
    Colony colony;
    const auto store = colony.stock(2.0F, fish, 0.0F, 5.0F);
    CHECK(colony.app.world().insert(store, jobs::Demand{}));
    const auto spot = colony.workplace(10.0F, fishing);
    reserve::Reserve pile;
    pile.kind = fish;
    pile.amount = 0.0F;
    pile.max = 10.0F;
    CHECK(colony.app.world().insert(spot, pile));
    colony.where(spot).bring = 3.0F;
    const auto anna = colony.worker(9.0F, fishing);
    colony.app.run_frames(60);
    CHECK(colony.who(anna).state == 2U);

    colony.app.world().get<reserve::Reserve>(spot)->amount = 3.0F;
    colony.app.run_frames(1);
    CHECK(colony.who(anna).state == 4U);
    CHECK(near(colony.who(anna).carry, 3.0F));
    CHECK(near(colony.amount(spot), 0.0F));
    CHECK(colony.where(spot).taken == 1U); // the slot is kept while it is away
    colony.app.run_frames(200);
    CHECK(near(colony.amount(store), 3.0F));
    CHECK(colony.who(anna).state == 2U); // back at work
    CHECK(colony.who(anna).place == spot.to_link());

    colony.app.world().get<reserve::Reserve>(spot)->amount = 4.0F;
    colony.app.run_frames(200);
    CHECK(near(colony.amount(store), 5.0F)); // only what fits
    CHECK(near(colony.amount(spot), 2.0F));
    CHECK(!colony.where(spot).open);
    CHECK(colony.who(anna).state == 0U);

    colony.app.world().get<reserve::Reserve>(store)->amount = 0.0F;
    colony.app.run_frames(60);
    CHECK(colony.where(spot).open);
    CHECK(colony.who(anna).place == spot.to_link());
}

TEST_CASE("jobs: a worker whose trade changes leaves its work and takes another") {
    Colony colony;
    const auto wood = colony.workplace(2.0F, woodcutting);
    const auto water = colony.workplace(8.0F, fishing);
    const auto anna = colony.worker(1.0F, woodcutting);
    colony.app.run_frames(60);
    CHECK(colony.who(anna).state == 2U);
    colony.app.world().get<jobs::Worker>(anna)->trade = fishing;
    colony.app.run_frames(2);
    CHECK(colony.where(wood).taken == 0U);
    CHECK(colony.who(anna).place == water.to_link());
}

TEST_CASE("jobs: with reassigns, showing gives someone busy another work") {
    Colony colony;
    colony.workplace(2.0F, woodcutting);
    const auto water = colony.workplace(4.0F, fishing);
    const auto anna = colony.worker(1.0F, woodcutting);
    const auto player = colony.app.world().spawn();
    CHECK(colony.app.world().insert(player, transform2d::Position{3.0F, 2.0F}));
    jobs::Teacher teacher;
    teacher.action = 1U;
    teacher.refused = 3U;
    CHECK(colony.app.world().insert(player, teacher));
    colony.app.run_frames(60);
    CHECK(colony.who(anna).state == 2U);
    colony.hold("show", true);
    colony.app.run_frames(2);
    CHECK(colony.app.world().resource<ge::app::Actions>()->pressed("nobody"));
    CHECK(colony.who(anna).trade == woodcutting);

    colony.hold("show", false);
    colony.app.run_frames(1);
    colony.app.world().get<jobs::Teacher>(player)->reassigns = true;
    colony.hold("show", true);
    colony.app.run_frames(2);
    CHECK(colony.who(anna).trade == fishing);
    CHECK(colony.who(anna).place == water.to_link());
}

namespace {

/// Someone who fishes at a place and brings the fish to a store, caught on the way there.
struct Trip {
    ge::ecs::Entity store;
    ge::ecs::Entity spot;
    ge::ecs::Entity anna;

    explicit Trip(Colony& colony)
        : store(colony.stock(2.0F, fish, 0.0F, 20.0F)), spot(colony.workplace(10.0F, fishing)),
          anna(colony.worker(10.0F, fishing)) {
        CHECK(colony.app.world().insert(store, jobs::Demand{}));
        reserve::Reserve pile;
        pile.kind = fish;
        pile.amount = 3.0F;
        pile.max = 10.0F;
        CHECK(colony.app.world().insert(spot, pile));
        colony.where(spot).bring = 3.0F;
        colony.app.run_frames(10);
        CHECK(colony.who(anna).state == 4U);
        CHECK(near(colony.who(anna).carry, 3.0F));
    }
};

} // namespace

TEST_CASE("jobs: given other work while carrying, a worker delivers first") {
    Colony colony;
    const Trip trip(colony);
    const auto wood = colony.workplace(6.0F, woodcutting);
    colony.app.world().get<jobs::Worker>(trip.anna)->trade = woodcutting;
    colony.app.run_frames(2);
    CHECK(colony.who(trip.anna).state == 4U);
    CHECK(colony.where(trip.spot).taken == 0U); // its slot is free for another
    colony.app.run_frames(200);
    CHECK(near(colony.amount(trip.store), 3.0F));
    CHECK(near(colony.amount(trip.spot), 0.0F));
    CHECK(colony.who(trip.anna).place == wood.to_link());
}

TEST_CASE("jobs: a store taken away on the way loses nothing of what is brought") {
    Colony colony;
    const Trip trip(colony);
    const auto other = colony.stock(15.0F, fish, 0.0F);
    CHECK(colony.app.world().insert(other, jobs::Demand{}));
    CHECK(colony.app.world().despawn(trip.store));
    colony.app.run_frames(2);
    CHECK(colony.who(trip.anna).target == other.to_link());
    colony.app.world().remove<jobs::Demand>(other);
    colony.app.run_frames(2);
    CHECK(colony.who(trip.anna).carry == 0.0F);
    CHECK(near(colony.amount(trip.spot), 3.0F)); // back where it was made
}

TEST_CASE("jobs: a trip is the same once the game is taken up again") {
    Colony whole;
    const Trip trip(whole);
    const ge::app::Snapshot copy = ge::app::take_snapshot(whole.app);
    CHECK(copy.ok());
    Colony again;
    CHECK(ge::app::restore_snapshot(again.app, copy.bytes).ok());
    whole.app.run_frames(300);
    again.app.run_frames(300);
    CHECK(near(again.amount(trip.store), 3.0F));
    CHECK(again.who(trip.anna).state == 2U);
    CHECK(again.app.world().fingerprint() == whole.app.world().fingerprint());
}
