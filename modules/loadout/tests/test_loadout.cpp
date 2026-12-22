#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/loadout/loadout.gen.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/ui/ui.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>
#include <string>

namespace {

namespace loadout = ge::mod::loadout;
namespace reserve = ge::mod::reserve;
namespace transform2d = ge::mod::transform2d;

constexpr std::uint32_t none = 0xFFFFFFFFU;
// The powers of these tests, as in a game's power list.
constexpr std::uint32_t fire = 0U;
constexpr std::uint32_t ice = 1U;
constexpr std::uint32_t wind = 2U;
constexpr std::uint32_t steam = 3U;
// The actions, as in a game's action list.
constexpr std::uint32_t left_button = 0U;
constexpr std::uint32_t right_button = 1U;
constexpr std::uint32_t mana = 0U;

struct Table {
    ge::app::App app;
    std::uint64_t tick = 0;
    ge::ecs::Entity left;
    ge::ecs::Entity right;
    ge::ecs::Entity kit;

    explicit Table(std::uint32_t unlocked = 0b0111U, std::uint32_t offered = 0U) {
        transform2d::install(app);
        reserve::install(app);
        ge::mod::sprite2d::install(app);
        ge::mod::text2d::install(app);
        ge::mod::tag::install(app);
        ge::mod::ui::install(app);
        loadout::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::ActionNames{
            {"left", "right", "change", "pointer_x", "pointer_y", "third", "fourth"}});
        loadout::Kit rules;
        rules.unlocked = unlocked;
        rules.offered = offered;
        kit = app.world().spawn();
        CHECK(app.world().insert(kit, rules));
        ge::mod::ui::Wheel ring; // the ring of choices, held on change
        ring.action = 2U;
        ring.pointer_x = 3U;
        ring.pointer_y = 4U;
        CHECK(app.world().insert(kit, ring));
        left = hand(0U, left_button);
        right = hand(1U, right_button);
    }

    ge::ecs::Entity hand(std::uint32_t slot, std::uint32_t trigger) {
        const ge::ecs::Entity entity = app.world().spawn();
        loadout::Slot made;
        made.order = slot;
        made.trigger = trigger;
        CHECK(app.world().insert(entity, made));
        return entity;
    }

    ge::ecs::Entity ability(std::uint32_t power, float per_use = 0.0F, float per_second = 0.0F) {
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, loadout::Ability{power, mana, per_use, per_second}));
        CHECK(app.world().insert(entity, transform2d::Disabled{}));
        return entity;
    }

    void set(const char* action, float value, std::uint64_t later = 0) {
        app.world().resource<ge::app::ScriptedInput>()->add(tick + later, action, value);
    }
    void run(std::uint64_t ticks) {
        app.run_frames(static_cast<std::uint32_t>(ticks));
        tick += ticks;
    }
    /// Presses and lets go of an action.
    void tap(const char* action) {
        set(action, 1.0F);
        set(action, 0.0F, 1);
        run(2);
    }
    loadout::Slot& hand_of(ge::ecs::Entity entity) {
        return *app.world().get<loadout::Slot>(entity);
    }
    loadout::Kit& rules() { return *app.world().get<loadout::Kit>(kit); }
    ge::mod::ui::Wheel& wheel() { return *app.world().get<ge::mod::ui::Wheel>(kit); }
    bool working(ge::ecs::Entity effect) { return !app.world().has<transform2d::Disabled>(effect); }
};

/// The right trigger goes through the powers, swapping with the left hand, without a wheel.
void swap_through_right(Table& table) {
    table.tap("right"); // fire, then ice: the left hand held it, it takes fire
    CHECK(table.hand_of(table.right).item == ice);
    CHECK(table.hand_of(table.left).item == fire);
    table.tap("right");
    table.tap("right"); // wind, then round to fire again: swapped with the left hand
    CHECK(table.hand_of(table.right).item == fire);
    CHECK(table.hand_of(table.left).item == wind);
    CHECK(table.rules().held == 0b101U); // fire and wind in the hands
    CHECK(!table.wheel().open);          // a trigger was used: no wheel during this hold
    table.set("change", 0.0F);
    table.run(30);
    CHECK(!table.wheel().open);
}

/// The open wheel chooses by the pointer's direction; a trigger takes the choice; it closes.
void choose_on_wheel(Table& table) {
    table.set("pointer_x", 300.0F);
    table.run(1);
    CHECK(table.wheel().choice == steam);
    table.set("pointer_x", 400.0F);
    table.set("pointer_y", 380.0F);
    table.run(1);
    CHECK(table.wheel().choice == wind);
    table.tap("left");
    CHECK(table.hand_of(table.left).item == wind);
    table.set("change", 0.0F);
    table.run(1);
    CHECK(!table.wheel().open);
    CHECK(table.app.world().resource<transform2d::Params>()->speed_scale == 1.0F);
}

/// Out of mana, the ability stops; with too little to start, it is refused.
void run_out_then_refused(Table& table, ge::ecs::Entity stock, ge::ecs::Entity flame) {
    table.run(120); // runs out of mana and stops
    CHECK(!table.working(flame));
    table.set("left", 0.0F);
    table.run(1);
    table.app.world().get<reserve::Reserve>(stock)->amount = 2.0F;
    table.tap("left"); // 5 to start: refused
    CHECK(!table.working(flame));
    CHECK(table.app.world().get<loadout::Ability>(flame)->refused == 1U);
    CHECK(table.app.world().get<loadout::Ability>(flame)->uses == 1U);
}

/// One hand lets go of the combined use: the other waits to be let go, then acts alone.
void let_go_of_combo(Table& table, ge::ecs::Entity gust, ge::ecs::Entity frost) {
    table.set("right", 0.0F);
    table.run(2);
    CHECK(!table.working(gust));
    CHECK(!table.working(frost)); // the left hand waits to be let go
    CHECK(table.hand_of(table.left).waiting);
    table.set("left", 0.0F);
    table.run(1);
    table.set("left", 1.0F);
    table.run(10); // alone: it acts once the tenth of a second has passed
    CHECK(table.working(frost));
}

/// The shortcut let go: the slots get their abilities back.
void let_go_of_shortcut(Table& table, ge::ecs::Entity cloud) {
    table.set("gather", 0.0F);
    table.run(2);
    CHECK(!table.working(cloud));
    CHECK(table.hand_of(table.left).item == wind);
    CHECK(table.hand_of(table.right).item == none);
}

} // namespace

TEST_CASE("loadout: change and a trigger give the next ability, swapping with the other slot") {
    Table table;
    CHECK(table.hand_of(table.left).item == none);
    table.set("change", 1.0F);
    table.run(1);
    table.tap("left");
    CHECK(table.hand_of(table.left).item == fire); // empty, then the first power
    table.tap("left");
    CHECK(table.hand_of(table.left).item == ice);
    table.tap("right");
    CHECK(table.hand_of(table.right).item == fire);
    swap_through_right(table);
}

TEST_CASE("loadout: holding change opens the wheel, which slows the game and chooses") {
    Table table(0b0111U, 0b1000U); // fire, ice and wind work; steam may only be held
    table.set("pointer_x", 400.0F);
    table.set("pointer_y", 300.0F);
    table.set("change", 1.0F);
    table.run(10);
    CHECK(!table.wheel().open);
    table.run(15); // past a third of a second
    CHECK(table.wheel().open);
    CHECK(std::abs(table.app.world().resource<transform2d::Params>()->speed_scale - 0.2F) < 1e-6F);
    CHECK(table.wheel().choice == none); // the pointer has not moved
    // Four powers around the circle: fire at the top, ice on the right, wind below, steam left.
    choose_on_wheel(table);
}

TEST_CASE("loadout: an ability works while its slot is held, and pays for it") {
    Table table;
    const ge::ecs::Entity stock = table.app.world().spawn();
    CHECK(table.app.world().insert(stock, reserve::Reserve{mana, 20.0F, 100.0F}));
    table.hand_of(table.left).item = fire;
    table.hand_of(table.right).item = wind;
    const ge::ecs::Entity flame = table.ability(fire, 5.0F, 6.0F);
    const ge::ecs::Entity gust = table.ability(wind);
    table.set("left", 1.0F);
    table.run(1);
    CHECK(table.working(flame));
    CHECK(!table.working(gust));
    table.run(60); // 5 to start, then 6 a second for a second
    CHECK(std::abs(table.app.world().get<reserve::Reserve>(stock)->amount - 9.0F) < 0.05F);
    CHECK(table.app.world().get<loadout::Ability>(flame)->time > 0.95F);
    run_out_then_refused(table, stock, flame);
}

TEST_CASE("loadout: with hide, an ability is hidden while it does not work") {
    Table table;
    table.hand_of(table.left).item = fire;
    const ge::ecs::Entity glow = table.ability(fire);
    const ge::ecs::Entity seen = table.ability(wind);
    table.app.world().get<loadout::Ability>(glow)->hide = true;
    table.run(1);
    CHECK(table.app.world().has<transform2d::Hidden>(glow));
    CHECK(!table.app.world().has<transform2d::Hidden>(seen)); // without hide: shown off too
    table.set("left", 1.0F);
    table.run(1);
    CHECK(table.working(glow));
    CHECK(!table.app.world().has<transform2d::Hidden>(glow));
    table.set("left", 0.0F);
    table.run(1);
    CHECK(table.app.world().has<transform2d::Hidden>(glow));
}

TEST_CASE("loadout: an ability held but not unlocked does nothing") {
    Table table(0b0001U, 0b0010U);
    table.hand_of(table.left).item = ice;
    const ge::ecs::Entity frost = table.ability(ice);
    table.set("left", 1.0F);
    table.run(10);
    CHECK(table.hand_of(table.left).acting);
    CHECK(!table.working(frost));
}

TEST_CASE("loadout: both triggers together make the combined ability, not the two alone") {
    Table table;
    const ge::ecs::Entity mix = table.app.world().spawn();
    CHECK(table.app.world().insert(mix, loadout::Combo{fire, ice, wind}));
    table.hand_of(table.left).item = ice;
    table.hand_of(table.right).item = fire;
    const ge::ecs::Entity flame = table.ability(fire);
    const ge::ecs::Entity frost = table.ability(ice);
    const ge::ecs::Entity gust = table.ability(wind);
    table.set("left", 1.0F);
    table.set("right", 1.0F, 3); // three ticks later: within a tenth of a second
    table.run(2);
    CHECK(!table.working(frost)); // the left hand waits for a possible second hand
    table.run(3);
    CHECK(table.working(gust));
    CHECK(!table.working(flame));
    CHECK(!table.working(frost));
    CHECK(table.hand_of(table.left).joined);
    let_go_of_combo(table, gust, frost);
}

TEST_CASE("loadout: with a late Kit, one hand starts at once, and the other joins it any time") {
    Table table;
    table.app.world().get<loadout::Kit>(table.kit)->late = true;
    const ge::ecs::Entity mix = table.app.world().spawn();
    CHECK(table.app.world().insert(mix, loadout::Combo{fire, ice, wind}));
    table.hand_of(table.left).item = ice;
    table.hand_of(table.right).item = fire;
    const ge::ecs::Entity frost = table.ability(ice);
    const ge::ecs::Entity gust = table.ability(wind);
    table.set("left", 1.0F);
    table.run(2);
    CHECK(table.working(frost)); // no waiting for a second hand
    table.set("right", 1.0F);
    table.run(40); // long after: still joined
    CHECK(table.working(gust));
    CHECK(!table.working(frost));
    CHECK(table.hand_of(table.left).joined);
}

TEST_CASE("loadout: a held shortcut uses two abilities together, then gives the slots back") {
    Table table;
    const ge::ecs::Entity mix = table.app.world().spawn();
    CHECK(table.app.world().insert(mix, loadout::Combo{fire, ice, steam}));
    table.app.world().insert_resource(ge::app::ActionNames{{"left", "right", "change", "gather"}});
    const ge::ecs::Entity key = table.app.world().spawn();
    CHECK(table.app.world().insert(key, loadout::Shortcut{3U, fire, ice}));
    table.hand_of(table.left).item = wind;
    const ge::ecs::Entity cloud = table.ability(steam);
    const ge::ecs::Entity gust = table.ability(wind);
    table.set("gather", 1.0F);
    table.run(2);
    CHECK(table.working(cloud));
    CHECK(!table.working(gust));
    CHECK(table.hand_of(table.left).item == fire);
    CHECK(table.hand_of(table.right).item == ice);
    let_go_of_shortcut(table, cloud);
}

TEST_CASE("loadout: a combo without by_triggers is made by its shortcut only") {
    Table table;
    loadout::Combo mix{fire, ice, steam};
    mix.by_triggers = false;
    const ge::ecs::Entity combo = table.app.world().spawn();
    CHECK(table.app.world().insert(combo, mix));
    table.app.world().insert_resource(ge::app::ActionNames{{"left", "right", "change", "gather"}});
    const ge::ecs::Entity key = table.app.world().spawn();
    CHECK(table.app.world().insert(key, loadout::Shortcut{3U, fire, ice}));
    table.hand_of(table.left).item = fire;
    table.hand_of(table.right).item = ice;
    const ge::ecs::Entity flame = table.ability(fire);
    const ge::ecs::Entity frost = table.ability(ice);
    const ge::ecs::Entity cloud = table.ability(steam);
    // Both buttons at once: each hand acts on its own, at once (no wait for a second hand).
    table.set("left", 1.0F);
    table.set("right", 1.0F);
    table.run(2);
    CHECK(table.working(flame));
    CHECK(table.working(frost));
    CHECK(!table.working(cloud));
    table.set("left", 0.0F);
    table.set("right", 0.0F);
    table.run(2);
    // The shortcut still makes it.
    table.set("gather", 1.0F);
    table.run(2);
    CHECK(table.working(cloud));
    CHECK(!table.working(flame));
}

TEST_CASE("loadout: a combo unlocked itself is made by its shortcut, its parts locked") {
    Table table(0b0000U);
    const ge::ecs::Entity mix = table.app.world().spawn();
    CHECK(table.app.world().insert(mix, loadout::Combo{fire, ice, steam}));
    table.rules().unlocked = 1U << steam; // the steam alone: neither fire nor ice
    table.app.world().insert_resource(ge::app::ActionNames{{"left", "right", "change", "gather"}});
    const ge::ecs::Entity key = table.app.world().spawn();
    CHECK(table.app.world().insert(key, loadout::Shortcut{3U, fire, ice}));
    const ge::ecs::Entity cloud = table.ability(steam);
    const ge::ecs::Entity flame = table.ability(fire);
    table.set("gather", 1.0F);
    table.run(2);
    CHECK(table.working(cloud));
    CHECK(!table.working(flame));
    table.set("gather", 0.0F);
    table.set("left", 1.0F); // fire alone stays locked
    table.run(2);
    CHECK(!table.working(flame));
}

TEST_CASE("loadout: an ability knows what the other slot holds while one of them holds it") {
    Table table;
    table.hand_of(table.left).item = wind;
    table.hand_of(table.right).item = fire;
    const ge::ecs::Entity sense = table.ability(wind);
    const ge::ecs::Entity frost = table.ability(ice);
    table.run(1);
    CHECK(table.app.world().get<loadout::Ability>(sense)->with == fire);
    CHECK(table.app.world().get<loadout::Ability>(frost)->with == none); // nobody holds it
    table.hand_of(table.right).item = ice; // the other hand changes: so does what it seeks
    table.run(1);
    CHECK(table.app.world().get<loadout::Ability>(sense)->with == ice);
    CHECK(table.app.world().get<loadout::Ability>(frost)->with == wind);
}

TEST_CASE("loadout: a slot never holds what it bars, even by a swap") {
    Table table;
    table.hand_of(table.left).item = fire;
    table.hand_of(table.left).barred = 1U << ice; // the left one never takes ice
    table.hand_of(table.right).item = ice;
    table.hand_of(table.right).barred = 1U << fire; // the right one never takes fire
    table.set("change", 1.0F);
    table.run(1);
    table.tap("left"); // fire, then wind (ice is barred)
    CHECK(table.hand_of(table.left).item == wind);
    table.tap("left"); // round to fire
    CHECK(table.hand_of(table.left).item == fire);
    table.tap("right"); // ice, then wind
    CHECK(table.hand_of(table.right).item == wind);
    table.tap("left"); // fire, then wind: the right one held it, but may not take fire
    CHECK(table.hand_of(table.left).item == wind);
    CHECK(table.hand_of(table.right).item == ice); // the next it may hold, not wind
}

TEST_CASE("loadout: a toggled ability is switched on by a press and off by the next one") {
    Table table;
    table.hand_of(table.left).item = fire;
    const ge::ecs::Entity lamp = table.ability(fire);
    table.app.world().get<loadout::Ability>(lamp)->toggle = true;
    table.tap("left");
    table.run(30);
    CHECK(table.working(lamp)); // on after it was let go
    CHECK(table.app.world().get<loadout::Ability>(lamp)->uses == 1U);
    table.tap("left");
    CHECK(!table.working(lamp)); // the next press switched it off
    table.tap("left");
    CHECK(table.working(lamp));
    table.hand_of(table.left).item = ice; // no slot holds it any more: off
    table.run(2);
    CHECK(!table.working(lamp));
    table.hand_of(table.left).item = fire; // held again: off until pressed
    table.run(2);
    CHECK(!table.working(lamp));
}

namespace {

constexpr std::uint32_t third_button = 5U;
constexpr std::uint32_t fourth_button = 6U;

} // namespace

TEST_CASE("loadout: any two slots make a Combo, and the others still act on their own") {
    Table table(0b1111U);
    const ge::ecs::Entity third = table.hand(2U, third_button);
    const ge::ecs::Entity fourth = table.hand(3U, fourth_button);
    const ge::ecs::Entity mix = table.app.world().spawn();
    CHECK(table.app.world().insert(mix, loadout::Combo{fire, ice, wind}));
    table.hand_of(table.left).item = steam;
    table.hand_of(third).item = fire;
    table.hand_of(fourth).item = ice;
    const ge::ecs::Entity cloud = table.ability(steam);
    const ge::ecs::Entity flame = table.ability(fire);
    const ge::ecs::Entity gust = table.ability(wind);
    table.set("left", 1.0F);
    table.set("third", 1.0F);
    table.set("fourth", 1.0F, 2);
    table.run(6);
    CHECK(table.working(gust));
    CHECK(!table.working(flame));
    CHECK(table.working(cloud)); // the first slot, alone, beside the joined pair
    CHECK(table.hand_of(third).joined);
    CHECK(table.hand_of(third).partner == fourth.to_link());
    CHECK(!table.hand_of(table.left).joined);
    table.set("fourth", 0.0F);
    table.run(2);
    CHECK(!table.working(gust));
    CHECK(!table.working(flame)); // the third waits to be let go
    CHECK(table.hand_of(third).waiting);
}

TEST_CASE("loadout: a Shortcut fills the slots it names") {
    Table table(0b1111U);
    const ge::ecs::Entity third = table.hand(2U, third_button);
    const ge::ecs::Entity fourth = table.hand(3U, fourth_button);
    const ge::ecs::Entity mix = table.app.world().spawn();
    CHECK(table.app.world().insert(mix, loadout::Combo{fire, ice, steam}));
    loadout::Shortcut cut{3U, fire, ice};
    cut.first_slot = 2U;
    cut.second_slot = 3U;
    const ge::ecs::Entity key = table.app.world().spawn();
    CHECK(table.app.world().insert(key, cut));
    table.hand_of(table.left).item = wind;
    const ge::ecs::Entity cloud = table.ability(steam);
    const ge::ecs::Entity gust = table.ability(wind);
    table.set("pointer_x", 1.0F);
    table.set("left", 1.0F);
    table.run(4);
    CHECK(table.working(cloud));
    CHECK(table.working(gust)); // the first slot is not the Shortcut's
    CHECK(table.hand_of(third).item == fire);
    CHECK(table.hand_of(fourth).item == ice);
    CHECK(table.hand_of(table.left).item == wind);
    table.set("pointer_x", 0.0F);
    table.run(2);
    CHECK(!table.working(cloud));
    CHECK(table.hand_of(third).item == none);
}

TEST_CASE("loadout: a slot's mate tells an ability what to go with") {
    Table table(0b1111U);
    const ge::ecs::Entity third = table.hand(2U, third_button);
    table.hand_of(third).mate = 0U; // the third slot goes with the first
    table.hand_of(table.left).item = ice;
    table.hand_of(table.right).item = wind;
    table.hand_of(third).item = fire;
    const ge::ecs::Entity flame = table.ability(fire);
    const ge::ecs::Entity gust = table.ability(wind);
    table.run(1);
    CHECK(table.app.world().get<loadout::Ability>(flame)->with == ice);
    CHECK(table.app.world().get<loadout::Ability>(gust)->with == ice); // the two first: each other
}

TEST_CASE("loadout: two characters, each with its Kit, its slots, its effects and its mana") {
    Table table;
    const ge::ecs::Entity shared = table.app.world().spawn();
    CHECK(table.app.world().insert(shared, reserve::Reserve{mana, 100.0F, 100.0F}));
    // A second character: its Kit, a slot and an effect that belong to it, and its own mana.
    const ge::ecs::Entity other = table.app.world().spawn();
    loadout::Kit rules;
    rules.unlocked = 0b0001U; // fire only
    CHECK(table.app.world().insert(other, rules));
    const ge::ecs::Entity its_slot = table.hand(0U, third_button);
    CHECK(table.app.world().insert(its_slot, transform2d::Owner{other.to_link()}));
    table.hand_of(its_slot).item = fire;
    const ge::ecs::Entity its_flame = table.ability(fire, 5.0F);
    CHECK(table.app.world().insert(its_flame, transform2d::Owner{other.to_link()}));
    const ge::ecs::Entity its_mana = table.app.world().spawn();
    CHECK(table.app.world().insert(its_mana, reserve::Reserve{mana, 20.0F, 20.0F}));
    CHECK(table.app.world().insert(its_mana, transform2d::Owner{other.to_link()}));
    // The first character's fire, in its left slot (its Kit is the oldest: it owns what no one
    // else does).
    table.hand_of(table.left).item = fire;
    const ge::ecs::Entity flame = table.ability(fire, 5.0F);
    table.set("third", 1.0F);
    table.run(2);
    CHECK(table.working(its_flame));
    CHECK(!table.working(flame)); // the first character did nothing
    CHECK(table.app.world().get<reserve::Reserve>(its_mana)->amount == 15.0F);
    CHECK(table.app.world().get<reserve::Reserve>(shared)->amount == 100.0F);
    CHECK(table.app.world().get<loadout::Kit>(other)->held == 0b0001U);
    // The second slot is the first character's: the second Kit's order 0 does not swap with it.
    CHECK(table.hand_of(table.left).item == fire);
    table.set("left", 1.0F);
    table.run(2);
    CHECK(table.working(flame));
    CHECK(table.app.world().get<reserve::Reserve>(shared)->amount == 95.0F);
}
