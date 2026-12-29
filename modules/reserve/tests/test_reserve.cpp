#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/spawn.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/reserve/stock.hpp"
#include "ge/mod/stats/stats.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string>
#include <vector>

namespace {

namespace reserve = ge::mod::reserve;
namespace transform2d = ge::mod::transform2d;

constexpr std::uint32_t water = 0U;
constexpr std::uint32_t stone = 1U;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    ge::mod::tag::install(app);
    reserve::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    app.world().insert_resource(ge::app::ActionNames{{"dry"}});
    return app;
}

std::uint32_t field_index(const ge::app::App& app, const std::string& name) {
    const auto* table = app.world().resource<ge::app::FieldTable>();
    const auto found = std::find_if(table->entries.begin(), table->entries.end(),
                                    [&name](const auto& entry) { return entry.name == name; });
    CHECK(found != table->entries.end());
    return static_cast<std::uint32_t>(found - table->entries.begin());
}

ge::ecs::Entity stock(ge::app::App& app, const reserve::Reserve& made) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, made));
    return entity;
}

bool near(float a, float b) {
    return std::abs(a - b) < 0.01F;
}

} // namespace

TEST_CASE("reserve: a reserve drains by itself down to 0 and presses its action then") {
    ge::app::App app = game();
    // 30 a second: from 20 to 10 in 20 ticks, to 0 in 40.
    const ge::ecs::Entity tank = stock(app, reserve::Reserve{water, 20.0F, 40.0F, 30.0F, 0.0F, 0U});
    app.run_frames(20);
    CHECK(near(app.world().get<reserve::Reserve>(tank)->amount, 10.0F));
    CHECK(near(app.world().get<reserve::Reserve>(tank)->fill, 0.25F));
    bool pressed = false;
    for (int tick = 0; tick < 30; tick += 1) {
        app.run_frames(1);
        pressed = pressed || app.world().resource<ge::app::Actions>()->pressed("dry");
    }
    CHECK(pressed);
    CHECK(app.world().get<reserve::Reserve>(tank)->amount == 0.0F);
}

TEST_CASE("reserve: a floor stops the drain; a Disabled reserve does not drain") {
    ge::app::App spared = game();
    const ge::ecs::Entity kept = stock(spared, reserve::Reserve{water, 20.0F, 40.0F, 30.0F, 15.0F});
    spared.run_frames(60);
    CHECK(near(spared.world().get<reserve::Reserve>(kept)->amount, 15.0F));

    ge::app::App app = game();
    const ge::ecs::Entity tank = stock(app, reserve::Reserve{water, 50.0F, 100.0F, 60.0F, 10.0F});
    CHECK(app.world().insert(tank, transform2d::Disabled{}));
    app.run_frames(30);
    CHECK(app.world().get<reserve::Reserve>(tank)->amount == 50.0F);
}

TEST_CASE("reserve: spending respects the floor, giving the max") {
    ge::app::App app = game();
    stock(app, reserve::Reserve{water, 50.0F, 100.0F, 0.0F, 10.0F});
    CHECK(reserve::can_spend(app.world(), water, 40.0F));
    CHECK(!reserve::can_spend(app.world(), water, 41.0F));
    CHECK(!reserve::spend(app.world(), water, 41.0F));
    CHECK(reserve::spend(app.world(), water, 40.0F));
}

TEST_CASE("reserve: draining stops at the floor, giving at the max") {
    ge::app::App app = game();
    stock(app, reserve::Reserve{water, 10.0F, 100.0F, 0.0F, 10.0F});
    CHECK(near(reserve::drain(app.world(), water, 5.0F), 0.0F));        // already at its floor
    CHECK(near(reserve::give(app.world(), water, 500.0F), 90.0F));      // up to its max
    CHECK(near(reserve::stock_of(app.world(), water)->gained, 500.0F)); // all it was given
    CHECK(reserve::spend(app.world(), stone, 1000.0F)); // a kind nobody keeps costs nothing
    CHECK(reserve::give(app.world(), stone, 5.0F) == 0.0F);
}

TEST_CASE("reserve: a Drain follows a number, a Gain counts what was gathered") {
    ge::app::App app = game();
    const ge::ecs::Entity tank = stock(app, reserve::Reserve{water, 100.0F, 100.0F});
    const ge::ecs::Entity rocks = stock(app, reserve::Reserve{stone, 0.0F, 100.0F});
    const ge::ecs::Entity walker = app.world().spawn();
    CHECK(app.world().insert(walker, transform2d::Velocity{-120.0F, 0.0F}));
    // 1 a second, plus 0.05 a second for each unit of speed: 7 a second at -120.
    CHECK(app.world().insert(
        walker, reserve::Drain{water, 1.0F, field_index(app, "transform2d.Velocity.x"), 0.05F}));
    // 0.5 stone for each unit of y of the Velocity, every tick.
    CHECK(app.world().insert(
        walker, reserve::Gain{stone, field_index(app, "transform2d.Velocity.y"), 0.5F}));
    app.run_frames(60);
    CHECK(near(app.world().get<reserve::Reserve>(tank)->amount, 93.0F));
    CHECK(app.world().get<reserve::Reserve>(rocks)->amount == 0.0F);
    app.world().get<transform2d::Velocity>(walker)->y = -4.0F;
    app.run_frames(3);
    CHECK(near(app.world().get<reserve::Reserve>(rocks)->amount, 6.0F));
    CHECK(app.world().insert(walker, transform2d::Disabled{}));
    const float before = app.world().get<reserve::Reserve>(tank)->amount;
    app.run_frames(10);
    CHECK(app.world().get<reserve::Reserve>(tank)->amount == before);
}

namespace {

/// A Reserve on an entity of its own that belongs to owner (a character's mana, its strength).
ge::ecs::Entity owned_stock(ge::app::App& app, ge::ecs::Entity owner,
                            const reserve::Reserve& made) {
    const ge::ecs::Entity entity = stock(app, made);
    CHECK(app.world().insert(entity, transform2d::Owner{owner.to_link()}));
    return entity;
}

} // namespace

TEST_CASE("reserve: each character spends and gathers its own stock, the others share the oldest") {
    ge::app::App app = game();
    const ge::ecs::Entity shared = stock(app, reserve::Reserve{water, 50.0F, 100.0F});
    const ge::ecs::Entity first = app.world().spawn();
    const ge::ecs::Entity second = app.world().spawn();
    const ge::ecs::Entity first_water =
        owned_stock(app, first, reserve::Reserve{water, 30.0F, 100.0F});
    const ge::ecs::Entity first_stone =
        owned_stock(app, first, reserve::Reserve{stone, 0.0F, 100.0F});
    const ge::ecs::Entity second_water = stock(app, reserve::Reserve{water, 20.0F, 100.0F});
    CHECK(app.world().insert(second_water, transform2d::Owner{second.to_link()}));
    // A tool of the first character (owned by it) spends from the first character's water.
    const ge::ecs::Entity tool = app.world().spawn();
    CHECK(app.world().insert(tool, transform2d::Owner{first.to_link()}));
    CHECK(reserve::spend(app.world(), water, 10.0F, tool));
    CHECK(near(app.world().get<reserve::Reserve>(first_water)->amount, 20.0F));
    CHECK(!reserve::spend(app.world(), water, 21.0F, second)); // the second has only 20
    CHECK(near(reserve::give(app.world(), stone, 4.0F, first), 4.0F));
    CHECK(near(app.world().get<reserve::Reserve>(first_stone)->amount, 4.0F));
    // The second keeps no stone: what it gathers goes to the oldest stone, the first's.
    CHECK(reserve::stock_of(app.world(), stone, second) ==
          app.world().get<reserve::Reserve>(first_stone));
    // Nobody: the oldest of the kind. And the same for an entity that belongs to no one.
    CHECK(reserve::spend(app.world(), water, 5.0F));
    CHECK(reserve::spend(app.world(), water, 5.0F, app.world().spawn()));
    CHECK(near(app.world().get<reserve::Reserve>(shared)->amount, 40.0F));
    // A Drain on the second character takes from its own water.
    CHECK(app.world().insert(second, reserve::Drain{water, 60.0F}));
    app.run_frames(10);
    CHECK(near(app.world().get<reserve::Reserve>(second_water)->amount, 10.0F));
    CHECK(near(app.world().get<reserve::Reserve>(shared)->amount, 40.0F));
}

TEST_CASE("reserve: a Reserve on the entity itself serves it, and a loop of owners ends") {
    ge::app::App app = game();
    stock(app, reserve::Reserve{water, 50.0F, 100.0F});
    const ge::ecs::Entity ship = stock(app, reserve::Reserve{water, 10.0F, 100.0F});
    const ge::ecs::Entity pilot = app.world().spawn();
    CHECK(app.world().insert(pilot, transform2d::Owner{ship.to_link()}));
    CHECK(app.world().insert(ship, transform2d::Owner{pilot.to_link()})); // a loop
    CHECK(reserve::stock_of(app.world(), water, pilot) == app.world().get<reserve::Reserve>(ship));
    CHECK(reserve::stock_of(app.world(), water, ship) == app.world().get<reserve::Reserve>(ship));
}

TEST_CASE("reserve: a Ladder goes up a step when its stock is full, and keeps what is over") {
    ge::app::App app = game();
    const ge::ecs::Entity xp = stock(app, reserve::Reserve{water, 0.0F, 10.0F});
    reserve::Ladder ladder;
    ladder.kind = water;
    ladder.add = 5.0F;
    ladder.grow = 0.5F;
    ladder.action = 0U;
    ladder.wait = 3U;
    const ge::ecs::Entity steps = app.world().spawn();
    CHECK(app.world().insert(steps, ladder));
    const auto climbed = [&] { return app.world().get<reserve::Ladder>(steps)->step; };
    reserve::give(app.world(), water, 9.0F);
    app.run_frames(2);
    CHECK(climbed() == 0U);
    reserve::give(app.world(), water, 4.0F); // 13: one step of 10, 3 left
    app.run_frames(1);
    CHECK(climbed() == 1U);
    CHECK(near(app.world().get<reserve::Reserve>(xp)->amount, 3.0F));
    CHECK(near(app.world().get<reserve::Reserve>(xp)->max, 20.0F)); // 10 × 1.5 + 5
    app.run_frames(1);
    CHECK(app.world().resource<ge::app::Actions>()->pressed("dry"));
}

TEST_CASE("reserve: a big gift climbs several steps, one at a time") {
    ge::app::App app = game();
    const ge::ecs::Entity xp = stock(app, reserve::Reserve{water, 0.0F, 10.0F});
    reserve::Ladder ladder;
    ladder.add = 0.0F;
    ladder.wait = 3U;
    const ge::ecs::Entity steps = app.world().spawn();
    CHECK(app.world().insert(steps, ladder));
    reserve::give(app.world(), water, 35.0F);
    app.run_frames(1);
    CHECK(app.world().get<reserve::Ladder>(steps)->step == 1U);
    app.run_frames(2);
    CHECK(app.world().get<reserve::Ladder>(steps)->step == 1U); // it waits for an answer
    app.run_frames(20);
    CHECK(app.world().get<reserve::Ladder>(steps)->step == 3U);
    CHECK(near(app.world().get<reserve::Reserve>(xp)->amount, 5.0F));
}

TEST_CASE("reserve: a Transfer turns one kind into another, as far as there is and there is room") {
    ge::app::App app = game();
    const ge::ecs::Entity cargo = stock(app, reserve::Reserve{water, 10.0F, 40.0F});
    const ge::ecs::Entity money = stock(app, reserve::Reserve{stone, 0.0F, 100.0F});
    const ge::ecs::Entity sale = app.world().spawn();
    reserve::Transfer move;
    move.from = water;
    move.to = stone;
    move.per_second = 60.0F; // 1 a tick
    move.ratio = 3.0F;
    CHECK(app.world().insert(sale, move));
    app.run_frames(4);
    CHECK(near(app.world().get<reserve::Reserve>(cargo)->amount, 6.0F));
    CHECK(near(app.world().get<reserve::Reserve>(money)->amount, 12.0F));
    app.run_frames(20);
    CHECK(near(app.world().get<reserve::Reserve>(money)->amount, 30.0F));
    CHECK(near(app.world().get<reserve::Transfer>(sale)->moved, 10.0F));
    // At once, and no more than there is room for.
    app.world().get<reserve::Reserve>(cargo)->amount = 40.0F;
    app.world().get<reserve::Transfer>(sale)->per_second = 0.0F;
    app.run_frames(1);
    CHECK(near(app.world().get<reserve::Reserve>(money)->amount, 100.0F));
    CHECK(app.world().get<reserve::Reserve>(cargo)->amount > 16.0F); // 70 / 3 were taken
    // Switched off, or with nowhere to go, it moves nothing.
    app.world().get<reserve::Reserve>(money)->amount = 0.0F;
    CHECK(app.world().insert(sale, transform2d::Disabled{}));
    app.run_frames(1);
    CHECK(app.world().get<reserve::Reserve>(money)->amount == 0.0F);
    app.world().remove<transform2d::Disabled>(sale);
    app.world().get<reserve::Transfer>(sale)->to = 7U;
    app.run_frames(1);
    CHECK(app.world().get<reserve::Reserve>(cargo)->amount > 16.0F);
}

namespace {

/// Presses the action "buy" for one tick.
void buy(ge::app::App& app) {
    auto* actions = app.world().resource<ge::app::Actions>();
    actions->raise("buy");
    app.run_frames(2); // pressed, then let go
}

} // namespace

TEST_CASE("reserve: a Purchase is paid for, costs more each time, and ends at its limit") {
    ge::app::App app = game();
    app.world().insert_resource(ge::app::ActionNames{{"dry", "buy", "done", "refused"}});
    const ge::ecs::Entity money = stock(app, reserve::Reserve{stone, 100.0F, 1000.0F});
    const ge::ecs::Entity shop = app.world().spawn();
    reserve::Purchase offer;
    offer.action = 1U;
    offer.kind = stone;
    offer.price = 33.0F;
    offer.growth = 1.5F;
    offer.step = 10.0F;
    offer.limit = 2U;
    offer.done_action = 2U;
    offer.refused_action = 3U;
    CHECK(app.world().insert(shop, offer));
    app.run_frames(1);
    const auto* bought = app.world().get<reserve::Purchase>(shop);
    CHECK(bought->cost == 30.0F); // in whole steps
    CHECK(bought->affordable);
    buy(app);
    CHECK(bought->count == 1U);
    CHECK(near(app.world().get<reserve::Reserve>(money)->amount, 70.0F));
    CHECK(bought->cost == 50.0F); // 49.5
    app.world().get<reserve::Reserve>(money)->amount = 20.0F;
    buy(app);
    CHECK(bought->count == 1U); // too dear
    CHECK(!bought->affordable);
    CHECK(app.world().get<reserve::Reserve>(money)->amount == 20.0F);
    app.world().get<reserve::Reserve>(money)->amount = 500.0F;
    buy(app);
    buy(app);
    CHECK(bought->count == 2U);
    CHECK(bought->sold_out);
    CHECK(bought->cost == 0.0F);
    CHECK(near(app.world().get<reserve::Reserve>(money)->amount, 450.0F));
}

namespace {

/// A stock of a kind that belongs to owner.
ge::ecs::Entity owned(ge::app::App& app, ge::ecs::Entity owner, const reserve::Reserve& made) {
    const ge::ecs::Entity entity = stock(app, made);
    CHECK(app.world().insert(entity, transform2d::Owner{owner.to_link()}));
    return entity;
}

/// Raises the action of this number for one tick.
void raise(ge::app::App& app, const char* action) {
    app.world().resource<ge::app::Actions>()->raise(action);
    app.run_frames(2);
}

float amount_of(const ge::app::App& app, ge::ecs::Entity entity) {
    return app.world().get<reserve::Reserve>(entity)->amount;
}

} // namespace

TEST_CASE("reserve: a Stash takes what is carried, serves nobody and gives it all back") {
    ge::app::App app = game();
    app.world().resource<ge::app::ActionNames>()->names = {"put", "take", "stowed", "taken"};
    const ge::ecs::Entity bag = app.world().spawn();
    CHECK(app.world().insert(bag, reserve::Stash{0U, 1U, 2U, 3U}));
    // Made before the shared stock: what it holds must not become the shared one for all that.
    const ge::ecs::Entity kept = owned(app, bag, reserve::Reserve{water, 0.0F, 100.0F});
    const ge::ecs::Entity carried = stock(app, reserve::Reserve{water, 7.0F, 10.0F});
    const ge::ecs::Entity tool = stock(app, reserve::Reserve{stone, 3.0F, 10.0F}); // no room for it
    CHECK(reserve::stock_of(app.world(), water) == app.world().get<reserve::Reserve>(carried));

    raise(app, "put");
    CHECK(amount_of(app, carried) == 0.0F);
    CHECK(amount_of(app, kept) == 7.0F);
    CHECK(amount_of(app, tool) == 3.0F);
    CHECK(app.world().get<reserve::Stash>(bag)->held == 7.0F);
    // What is gathered next goes to the carried stock, and is added on the next put.
    CHECK(reserve::give(app.world(), water, 5.0F) == 5.0F);
    CHECK(amount_of(app, kept) == 7.0F);
    raise(app, "put");
    CHECK(amount_of(app, kept) == 12.0F);

    // Taking back: what does not fit stays, and it was not gathered a second time.
    const float gained = app.world().get<reserve::Reserve>(carried)->gained;
    raise(app, "take");
    CHECK(amount_of(app, carried) == 10.0F);
    CHECK(amount_of(app, kept) == 2.0F);
    CHECK(app.world().get<reserve::Stash>(bag)->held == 2.0F);
    CHECK(app.world().get<reserve::Reserve>(carried)->gained == gained);
}

TEST_CASE("reserve: a Stash takes from the stocks of its owner, and a Disabled one does nothing") {
    ge::app::App app = game();
    app.world().resource<ge::app::ActionNames>()->names = {"put", "take"};
    const ge::ecs::Entity hero = app.world().spawn();
    const ge::ecs::Entity bag = app.world().spawn();
    CHECK(app.world().insert(bag, reserve::Stash{0U, 1U}));
    CHECK(app.world().insert(bag, transform2d::Owner{hero.to_link()}));
    const ge::ecs::Entity shared = stock(app, reserve::Reserve{water, 9.0F, 10.0F});
    const ge::ecs::Entity his = owned(app, hero, reserve::Reserve{water, 4.0F, 10.0F});
    const ge::ecs::Entity kept = owned(app, bag, reserve::Reserve{water, 0.0F, 100.0F});
    CHECK(app.world().insert(bag, transform2d::Disabled{}));
    raise(app, "put");
    CHECK(amount_of(app, kept) == 0.0F);
    CHECK(app.world().remove<transform2d::Disabled>(bag));
    raise(app, "put");
    CHECK(amount_of(app, kept) == 4.0F);
    CHECK(amount_of(app, his) == 0.0F);
    CHECK(amount_of(app, shared) == 9.0F);
}

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

/// Someone who carries no more than max, in multiples of 1.
ge::ecs::Entity carrier(ge::app::App& app, float max) {
    const ge::ecs::Entity entity = app.world().spawn();
    reserve::Load load;
    load.max = max;
    load.refused_action = 0;
    CHECK(app.world().insert(entity, load));
    return entity;
}

/// A stock of a kind that weighs unit_weight each.
reserve::Reserve heavy(std::uint32_t kind, float amount, float unit_weight) {
    reserve::Reserve made;
    made.kind = kind;
    made.amount = amount;
    made.unit_weight = unit_weight;
    return made;
}

/// Whether the action is raised on the next tick.
bool said(ge::app::App& app, const char* action) {
    app.run_frames(1);
    return app.world().resource<ge::app::Actions>()->pressed(action);
}

} // namespace

TEST_CASE("reserve: a Load takes in no more than it may carry, and says what it leaves") {
    ge::app::App app = game();
    const ge::ecs::Entity hero = carrier(app, 40.0F);
    const ge::ecs::Entity logs = owned(app, hero, heavy(water, 0.0F, 8.0F));
    const ge::ecs::Entity leaves = owned(app, hero, heavy(stone, 0.0F, 0.5F));
    app.run_frames(2);

    CHECK(reserve::room_of(app.world(), water, hero) == 5.0F);
    CHECK(reserve::give(app.world(), water, 10.0F, hero) == 5.0F);
    app.run_frames(1);
    CHECK(said(app, "dry"));
    const reserve::Load* load = app.world().get<reserve::Load>(hero);
    CHECK(load->weight == 40.0F);
    CHECK(load->free == 0.0F);
    CHECK(load->full);
    CHECK(amount_of(app, logs) == 5.0F);
    CHECK(reserve::give(app.world(), stone, 1.0F, hero) == 0.0F);
    CHECK(amount_of(app, leaves) == 0.0F);
}

TEST_CASE("reserve: what is written past a Load is taken back, what was carried stays") {
    ge::app::App app = game();
    const ge::ecs::Entity hero = carrier(app, 40.0F);
    const ge::ecs::Entity logs = owned(app, hero, heavy(water, 3.0F, 8.0F));
    const ge::ecs::Entity leaves = owned(app, hero, heavy(stone, 4.0F, 0.5F));
    app.run_frames(2);

    app.world().get<reserve::Reserve>(logs)->amount = 9.0F; // a yield written straight in
    app.run_frames(1);
    CHECK(amount_of(app, logs) == 4.0F); // 32 + 2, and no room for a fifth
    CHECK(amount_of(app, leaves) == 4.0F);
    CHECK(said(app, "dry"));
    CHECK(!app.world().get<reserve::Load>(hero)->full); // twelve leaves would still fit

    app.world().get<reserve::Load>(hero)->max = 10.0F;
    app.run_frames(2);
    CHECK(amount_of(app, logs) == 4.0F);
    CHECK(app.world().get<reserve::Load>(hero)->full);
}

TEST_CASE("reserve: several Stashes give onto one store, a kind and a number at a time") {
    ge::app::App app = game();
    app.world().resource<ge::app::ActionNames>()->names = {"full", "put", "take", "take_one"};
    constexpr std::uint32_t hands = 0U;
    constexpr std::uint32_t store = 1U;
    const ge::ecs::Entity hero = carrier(app, 40.0F);
    CHECK(app.world().insert(hero, ge::mod::tag::Tag{hands}));
    const ge::ecs::Entity logs = owned(app, hero, heavy(water, 4.0F, 8.0F));
    const ge::ecs::Entity camp = app.world().spawn();
    CHECK(app.world().insert(camp, ge::mod::tag::Tag{store}));
    const ge::ecs::Entity kept = owned(app, camp, heavy(water, 20.0F, 8.0F));

    const auto door = [&](std::uint32_t put, std::uint32_t take, float amount) {
        reserve::Stash made;
        made.put = put;
        made.take = take;
        made.store = store;
        made.carrier = hands;
        made.take_amount = amount; // what is left is never limited here
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, made));
        return entity;
    };
    const ge::ecs::Entity near_door = door(1U, none, 0.0F);
    door(none, 2U, 0.0F);
    door(none, 3U, 1.0F);
    app.run_frames(2);

    raise(app, "put");
    CHECK(amount_of(app, logs) == 0.0F);
    CHECK(amount_of(app, kept) == 24.0F);
    CHECK(app.world().get<reserve::Stash>(near_door)->held == 24.0F);
    raise(app, "take_one");
    CHECK(amount_of(app, logs) == 1.0F);
    raise(app, "take"); // as much as can be carried
    CHECK(amount_of(app, logs) == 5.0F);
    CHECK(amount_of(app, kept) == 19.0F);

    // The store outlives a door.
    CHECK(app.world().despawn(near_door));
    app.run_frames(2);
    CHECK(amount_of(app, kept) == 19.0F);
}

TEST_CASE("reserve: a Wear breaks one unit after its uses, and then the next is new") {
    ge::app::App app = game();
    app.world().resource<ge::app::ActionNames>()->names = {"hit", "broke"};
    const ge::ecs::Entity axes = stock(app, reserve::Reserve{water, 2.0F, 5.0F});
    const ge::ecs::Entity worn = app.world().spawn();
    reserve::Wear made;
    made.kind = water;
    made.action = 0;
    made.broken_action = 1;
    made.uses = 3.0F;
    CHECK(app.world().insert(worn, made));
    const auto hit = [&] {
        app.world().resource<ge::app::Actions>()->raise("hit");
        app.run_frames(1);
        return said(app, "broke");
    };

    CHECK(!hit());
    CHECK(near(app.world().get<reserve::Wear>(worn)->left, 2.0F / 3.0F));
    CHECK(!hit());
    CHECK(hit());
    CHECK(amount_of(app, axes) == 1.0F);
    CHECK(app.world().get<reserve::Wear>(worn)->left == 1.0F);

    CHECK(app.world().insert(worn, transform2d::Disabled{}));
    CHECK(!hit());
    CHECK(app.world().get<reserve::Wear>(worn)->used == 0.0F);
    CHECK(app.world().remove<transform2d::Disabled>(worn));
    hit();
    hit();
    CHECK(hit());
    CHECK(amount_of(app, axes) == 0.0F);
    CHECK(app.world().get<reserve::Wear>(worn)->left == 0.0F);
    CHECK(!hit()); // nothing left to wear
}

namespace {

/// A game with a Drop of water in hand, and what its prefab was asked for.
struct Hands {
    ge::app::App app = game();
    ge::ecs::Entity hero;
    ge::ecs::Entity logs;
    ge::ecs::Entity drop;
    std::vector<ge::app::SpawnRequest> made;

    Hands() {
        app.world().resource<ge::app::ActionNames>()->names = {"one", "all", "done", "refused"};
        app.set_prefab_spawner([this](ge::app::App&, const ge::app::SpawnRequest& request) {
            made.push_back(request);
        });
        hero = carrier(app, 100.0F);
        CHECK(app.world().insert(hero, ge::mod::tag::Tag{0U}));
        CHECK(app.world().insert(hero, transform2d::Position{3.0F, 4.0F}));
        logs = owned(app, hero, heavy(water, 9.0F, 1.0F));
        reserve::Drop thrown;
        thrown.kind = water;
        thrown.action = 0U;
        thrown.all_action = 1U;
        thrown.prefab = 7U;
        thrown.carrier = 0U;
        thrown.from = 0U;
        thrown.done_action = 2U;
        thrown.refused_action = 3U;
        drop = app.world().spawn();
        CHECK(app.world().insert(drop, thrown));
        app.run_frames(2);
    }
    reserve::Drop& settings() { return *app.world().get<reserve::Drop>(drop); }
    /// Presses, and says what was answered.
    std::string press(const char* action) {
        app.world().resource<ge::app::Actions>()->raise(action);
        app.run_frames(1);
        app.run_frames(1);
        const auto* actions = app.world().resource<ge::app::Actions>();
        if (actions->pressed("done")) {
            return "done";
        }
        return actions->pressed("refused") ? "refused" : "nothing";
    }
};

} // namespace

TEST_CASE("reserve: a Drop puts one thing down where one stands, or all that there is") {
    Hands hands;
    CHECK(hands.press("one") == "done");
    CHECK(amount_of(hands.app, hands.logs) == 8.0F);
    CHECK(hands.made.size() == 1U);
    CHECK(hands.made[0].prefab == 7U);
    CHECK(hands.made[0].x == 3.0F);
    CHECK(hands.made[0].y == 4.0F);
    CHECK(hands.made[0].fields.empty());

    hands.settings().lot = 3.0F; // a thing is three of them: two left over stay in hand
    CHECK(hands.press("all") == "done");
    CHECK(hands.made.size() == 3U);
    CHECK(amount_of(hands.app, hands.logs) == 2.0F);
    CHECK(hands.press("one") == "refused");
    CHECK(amount_of(hands.app, hands.logs) == 2.0F);
}

TEST_CASE("reserve: a Drop may tell the thing how much it holds") {
    Hands hands;
    const std::uint32_t field = field_index(hands.app, "reserve.Yield.amount");
    hands.settings().field = field;
    hands.settings().lot = 4.0F;
    CHECK(hands.press("one") == "done");
    CHECK(hands.press("all") == "done"); // one thing for the five that are left
    CHECK(hands.made.size() == 2U);
    CHECK(hands.made[0].fields.size() == 1U);
    CHECK(hands.made[0].fields[0].first == field);
    CHECK(hands.made[0].fields[0].second == 4.0);
    CHECK(hands.made[1].fields[0].second == 5.0);
    CHECK(amount_of(hands.app, hands.logs) == 0.0F);
    CHECK(hands.press("all") == "refused");
}

TEST_CASE("reserve: a Drop of more than one lot in one thing makes its pile") {
    Hands hands;
    hands.settings().field = field_index(hands.app, "reserve.Yield.amount");
    hands.settings().pile = 9U;
    CHECK(hands.press("one") == "done"); // one of them: the thing itself
    CHECK(hands.press("all") == "done"); // eight: a heap
    CHECK(hands.made.size() == 2U);
    CHECK(hands.made[0].prefab == 7U);
    CHECK(hands.made[1].prefab == 9U);
    CHECK(hands.made[1].fields[0].second == 8.0);
}

TEST_CASE("reserve: a Drop loses nothing when there is nowhere to put it, or when Disabled") {
    Hands hands;
    hands.settings().from = 5U; // nobody answers to it
    CHECK(hands.press("all") == "refused");
    hands.settings().from = 0U;
    hands.settings().prefab = 0xFFFFFFFFU;
    CHECK(hands.press("one") == "refused");
    hands.settings().prefab = 7U;
    CHECK(hands.app.world().insert(hands.drop, transform2d::Disabled{}));
    CHECK(hands.press("one") == "nothing");
    CHECK(hands.made.empty());
    CHECK(amount_of(hands.app, hands.logs) == 9.0F);
}

TEST_CASE("reserve: a Load may grow: stats.Value writes its max") {
    ge::app::App app;
    transform2d::install(app);
    ge::mod::tag::install(app);
    reserve::install(app);
    ge::mod::stats::install(app);
    CHECK(app.module_problems().empty());
    const ge::ecs::Entity hero = carrier(app, 50.0F);
    ge::mod::stats::Value limit;
    limit.field = field_index(app, "reserve.Load.max");
    limit.base = 50.0F;
    limit.stat = 0U;
    CHECK(app.world().insert(hero, limit));
    const ge::ecs::Entity logs = owned(app, hero, heavy(water, 0.0F, 4.0F));
    const ge::ecs::Entity pack = app.world().spawn();
    ge::mod::stats::Modifier bigger;
    bigger.stat = 0U;
    bigger.add = 20.0F;
    CHECK(app.world().insert(pack, bigger));
    CHECK(app.world().insert(pack, transform2d::Disabled{})); // not made yet
    app.run_frames(2);
    CHECK(reserve::room_of(app.world(), water, hero) == 12.0F);

    CHECK(app.world().remove<transform2d::Disabled>(pack));
    app.run_frames(2);
    CHECK(app.world().get<reserve::Load>(hero)->max == 70.0F);
    CHECK(reserve::give(app.world(), water, 100.0F, hero) == 17.0F);
    app.run_frames(2);
    CHECK(amount_of(app, logs) == 17.0F);
}
