#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/spawn.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/camera2d/camera2d.gen.hpp"
#include "ge/mod/grid2d/grid2d.gen.hpp"
#include "ge/mod/inventory/inventory.gen.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/reserve/stock.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <string>
#include <utility>
#include <vector>

namespace {

namespace camera2d = ge::mod::camera2d;
namespace grid2d = ge::mod::grid2d;
namespace inventory = ge::mod::inventory;
namespace reserve = ge::mod::reserve;
namespace sprite2d = ge::mod::sprite2d;
namespace tag = ge::mod::tag;
namespace text2d = ge::mod::text2d;
namespace transform2d = ge::mod::transform2d;

// The game's lists, as its manifest would give them.
constexpr std::uint32_t backpack = 0;
constexpr std::uint32_t chest = 1;
constexpr std::uint32_t sword = 0;
constexpr std::uint32_t potion = 1;
constexpr std::uint32_t key = 2;
constexpr std::uint32_t weapon = 1U << 0U;
constexpr std::uint32_t consumable = 1U << 1U;
constexpr std::uint32_t tool = 1U << 2U;

struct World {
    ge::app::App app;

    World() {
        transform2d::install(app);
        sprite2d::install(app);
        text2d::install(app);
        camera2d::install(app);
        grid2d::install(app);
        reserve::install(app);
        tag::install(app);
        inventory::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(
            ge::app::ActionNames{{"left", "right", "up", "down", "select", "cancel", "pointer_x",
                                  "pointer_y", "click", "use", "drop", "drop_all", "eaten", "moved",
                                  "used", "dropped", "refused", "gathered", "full"}});
    }

    ge::ecs::Entity slot(std::uint32_t container, std::uint32_t index, std::uint32_t accepts = 0,
                         std::uint32_t max_stack = 0, bool locked = false) {
        const auto entity = app.world().spawn();
        CHECK(app.world().insert(entity,
                                 inventory::Slot{container, index, accepts, max_stack, locked}));
        CHECK(app.world().insert(entity,
                                 transform2d::Position{10.0F * static_cast<float>(index) +
                                                           100.0F * static_cast<float>(container),
                                                       5.0F}));
        return entity;
    }

    /// An item lying at the origin.
    ge::ecs::Entity item(std::uint32_t kind, std::uint32_t categories, std::uint32_t quantity = 1,
                         std::uint32_t max_stack = 99) {
        const auto entity = app.world().spawn();
        inventory::Item data;
        data.kind = kind;
        data.categories = categories;
        data.quantity = quantity;
        data.max_stack = max_stack;
        CHECK(app.world().insert(entity, data));
        CHECK(app.world().insert(entity, transform2d::Position{}));
        return entity;
    }

    void gatherer(std::uint32_t container) {
        const auto entity = app.world().spawn();
        CHECK(app.world().insert(entity, inventory::Gatherer{container, 16.0F}));
        CHECK(app.world().insert(entity, transform2d::Position{}));
    }

    [[nodiscard]] const inventory::Item* get(ge::ecs::Entity entity) const {
        return app.world().get<inventory::Item>(entity);
    }

    /// A request to move an item; returns the request.
    ge::ecs::Entity request(std::uint32_t from_container, std::uint32_t from_slot,
                            std::uint32_t to_container, std::uint32_t to_slot) {
        const auto entity = app.world().spawn();
        inventory::Transfer data;
        data.from_container = from_container;
        data.from_slot = from_slot;
        data.to_container = to_container;
        data.to_slot = to_slot;
        CHECK(app.world().insert(entity, data));
        return entity;
    }
};

bool in_slot(const inventory::Item* item, std::uint32_t container, std::uint32_t slot) {
    return item != nullptr && item->stored && item->container == container && item->slot == slot;
}

} // namespace

TEST_CASE("inventory: a gatherer takes what lies near it into the first slot that accepts it") {
    World w;
    w.slot(backpack, 0, weapon); // only weapons
    w.slot(backpack, 1, consumable);
    w.slot(backpack, 2);
    w.gatherer(backpack);
    const auto flask = w.item(potion, consumable);
    const auto blade = w.item(sword, weapon);
    const auto lockpick = w.item(key, tool);
    w.app.run_frames(1);
    CHECK(in_slot(w.get(flask), backpack, 1U)); // slot 0 refuses it: not a weapon
    CHECK(in_slot(w.get(blade), backpack, 0U));
    CHECK(in_slot(w.get(lockpick), backpack, 2U)); // the only one left that takes anything
}

TEST_CASE("inventory: items far from every gatherer stay where they are") {
    World w;
    w.slot(backpack, 0);
    w.gatherer(backpack);
    const auto far = w.item(potion, consumable);
    w.app.world().get<transform2d::Position>(far)->x = 500.0F;
    w.app.run_frames(2);
    CHECK(!w.get(far)->stored);
}

TEST_CASE("inventory: stacks of one kind merge up to what slot and item allow") {
    World w;
    w.slot(backpack, 0, 0, 2); // this slot never holds more than 2
    w.slot(backpack, 1);
    w.gatherer(backpack);
    const auto first = w.item(potion, consumable, 1, 10);
    w.app.run_frames(1);
    const auto second = w.item(potion, consumable, 1, 10);
    w.app.run_frames(1);
    CHECK(w.get(first)->quantity == 2U); // merged, the second entity is gone
    CHECK(!w.app.world().is_alive(second));
    const auto third = w.item(potion, consumable, 1, 10);
    w.app.run_frames(1);
    CHECK(w.get(first)->quantity == 2U);        // the slot is at its cap
    CHECK(in_slot(w.get(third), backpack, 1U)); // so the third takes the next slot
}

TEST_CASE("inventory: an unstackable kind takes one slot each, and a full bag refuses") {
    World w;
    w.slot(backpack, 0);
    w.slot(backpack, 1);
    w.gatherer(backpack);
    const auto a = w.item(sword, weapon, 1, 1);
    const auto b = w.item(sword, weapon, 1, 1);
    const auto c = w.item(sword, weapon, 1, 1);
    w.app.run_frames(2);
    CHECK(in_slot(w.get(a), backpack, 0U));
    CHECK(in_slot(w.get(b), backpack, 1U));
    CHECK(!w.get(c)->stored); // nowhere left: it stays in the world
    CHECK(w.app.world().is_alive(c));
}

TEST_CASE("inventory: a locked slot receives nothing, and each container is its own") {
    World w;
    w.slot(backpack, 0, 0, 0, true);
    w.slot(backpack, 1);
    w.slot(chest, 0);
    w.gatherer(chest);
    const auto in_chest = w.item(potion, consumable);
    w.app.run_frames(1);
    CHECK(in_slot(w.get(in_chest), chest, 0U));
    World locked;
    locked.slot(backpack, 0, 0, 0, true);
    locked.slot(backpack, 1);
    locked.gatherer(backpack);
    const auto skipped = locked.item(potion, consumable);
    locked.app.run_frames(1);
    CHECK(in_slot(locked.get(skipped), backpack, 1U));
}

TEST_CASE("inventory: a transfer moves an item, answers, then disappears") {
    World w;
    w.slot(backpack, 0);
    w.slot(backpack, 1);
    w.slot(chest, 0, weapon); // a chest slot for weapons only
    w.gatherer(backpack);
    const auto blade = w.item(sword, weapon);
    w.app.run_frames(1);
    REQUIRE(in_slot(w.get(blade), backpack, 0U));
    const auto request = w.request(backpack, 0, chest, 0);
    w.app.run_frames(1);
    CHECK(in_slot(w.get(blade), chest, 0U));
    CHECK(w.app.world().get<inventory::Transfer>(request)->status == 1U); // done
    w.app.run_frames(1);
    CHECK(!w.app.world().is_alive(request)); // answered a tick ago: gone
}

TEST_CASE("inventory: a transfer is refused when the slot does not suit the item") {
    World w;
    w.slot(backpack, 0);
    w.slot(chest, 0, weapon);
    w.gatherer(backpack);
    const auto flask = w.item(potion, consumable);
    w.app.run_frames(1);
    const auto request = w.request(backpack, 0, chest, 0);
    w.app.run_frames(1);
    CHECK(in_slot(w.get(flask), backpack, 0U)); // a potion is no weapon
    CHECK(w.app.world().get<inventory::Transfer>(request)->status == 2U);
    const auto nothing = w.request(backpack, 3, chest, 0); // no such slot
    w.app.run_frames(1);
    CHECK(w.app.world().get<inventory::Transfer>(nothing)->status == 2U);
}

TEST_CASE("inventory: different kinds swap only when both slots take the other item") {
    World w;
    w.slot(backpack, 0);         // anything
    w.slot(backpack, 1, weapon); // weapons only
    w.gatherer(backpack);
    const auto flask = w.item(potion, consumable);
    const auto blade = w.item(sword, weapon);
    w.app.run_frames(1);
    REQUIRE(in_slot(w.get(flask), backpack, 0U));
    REQUIRE(in_slot(w.get(blade), backpack, 1U));
    w.request(backpack, 1, backpack,
              0); // the sword onto the potion: the potion cannot go to slot 1
    w.app.run_frames(1);
    CHECK(in_slot(w.get(flask), backpack, 0U));
    CHECK(in_slot(w.get(blade), backpack, 1U));

    World open;
    open.slot(backpack, 0);
    open.slot(backpack, 1);
    open.gatherer(backpack);
    const auto a = open.item(potion, consumable);
    const auto b = open.item(sword, weapon);
    open.app.run_frames(1);
    open.request(backpack, 0, backpack, 1);
    open.app.run_frames(1);
    CHECK(in_slot(open.get(a), backpack, 1U)); // swapped
    CHECK(in_slot(open.get(b), backpack, 0U));
}

TEST_CASE("inventory: a transfer onto the same kind merges as far as there is room") {
    World w;
    w.slot(backpack, 0, 0, 5);
    w.slot(backpack, 1, 0, 5);
    const auto left = w.item(potion, consumable, 4, 99);
    const auto right = w.item(potion, consumable, 3, 99);
    for (const auto& [entity, slot] : {std::pair{left, 0U}, std::pair{right, 1U}}) {
        auto* data = w.app.world().get<inventory::Item>(entity);
        data->stored = true;
        data->container = backpack;
        data->slot = slot;
    }
    w.request(backpack, 1, backpack, 0);
    w.app.run_frames(1);
    CHECK(w.get(left)->quantity == 5U);  // the slot holds 5 at most
    CHECK(w.get(right)->quantity == 2U); // what did not fit stays behind
    CHECK(in_slot(w.get(right), backpack, 1U));
}

TEST_CASE("inventory: a stored item is shown on its slot, as part of the interface") {
    World w;
    w.slot(backpack, 0);
    const auto slot_two = w.slot(backpack, 1);
    w.gatherer(backpack);
    const auto flask = w.item(potion, consumable, 3);
    CHECK(w.app.world().insert(flask, sprite2d::Sprite{}));
    CHECK(w.app.world().insert(flask, text2d::Text{}));
    w.app.run_frames(1);
    const auto* sprite = w.app.world().get<sprite2d::Sprite>(flask);
    CHECK(sprite->screen); // stored: drawn over the window, not in the world
    CHECK(w.app.world().get<text2d::Text>(flask)->screen);
    CHECK(w.app.world().get<text2d::Text>(flask)->value == 3.0);       // the quantity
    CHECK(w.app.world().get<transform2d::Position>(flask)->x == 0.0F); // slot 0
    w.request(backpack, 0, backpack, 1);
    w.app.run_frames(1);
    CHECK(w.app.world().get<transform2d::Position>(flask)->x ==
          w.app.world().get<transform2d::Position>(slot_two)->x);
}

/// A board on the screen, two columns of 10 by 10 cells centred on (100, 50), with a Hand over it:
/// the four slots of the backpack (a potion in slot 0, slot 2 for weapons only), then a row with
/// the slot of a chest and a cell without a slot.
struct HandWorld {
    World w;
    ge::ecs::Entity flask;
    ge::ecs::Entity cursor;
    std::uint64_t at = 0;

    HandWorld() {
        const auto board = w.app.world().spawn();
        grid2d::Grid grid;
        grid.columns = 2;
        grid.rows = 3;
        grid.cell_width = 10.0F;
        grid.cell_height = 10.0F;
        grid.screen = true;
        CHECK(w.app.world().insert(board, grid));
        CHECK(w.app.world().insert(board, transform2d::Position{100.0F, 50.0F}));
        put(w.slot(backpack, 0), 0, 0);
        put(w.slot(backpack, 1), 1, 0);
        put(w.slot(backpack, 2, weapon), 0, 1);
        put(w.slot(backpack, 3), 1, 1);
        put(w.slot(chest, 0), 0, 2);
        w.gatherer(backpack);
        flask = w.item(potion, consumable);
        w.app.run_frames(1);
        cursor = w.app.world().spawn();
        grid2d::GridCursor moves;
        moves.left = 0;
        moves.right = 1;
        moves.up = 2;
        moves.down = 3;
        moves.pointer_x = 6;
        moves.pointer_y = 7;
        moves.click = 8;
        CHECK(w.app.world().insert(cursor, moves));
        inventory::Hand hand;
        hand.select = 4;
        hand.cancel = 5;
        hand.cursor_frame = 2;
        hand.holding_frame = 3;
        CHECK(w.app.world().insert(cursor, hand));
        CHECK(w.app.world().insert(cursor, transform2d::Position{}));
        CHECK(w.app.world().insert(cursor, sprite2d::Sprite{}));
        at = w.app.tick_count();
    }

    void put(ge::ecs::Entity slot, std::int32_t col, std::int32_t row) {
        grid2d::GridPos on;
        on.col = col;
        on.row = row;
        CHECK(w.app.world().insert(slot, on));
    }

    /// Clicks with the pointer at a place of the window.
    void click(float x, float y) {
        auto* script = w.app.world().resource<ge::app::ScriptedInput>();
        script->add(at, "pointer_x", x);
        script->add(at, "pointer_y", y);
        press("click");
    }

    /// Presses an action for one tick, then lets a tick of rest follow.
    void press(const char* action) {
        auto* script = w.app.world().resource<ge::app::ScriptedInput>();
        script->add(at, action, 1.0F);
        script->add(at + 1, action, 0.0F);
        at += 2;
    }

    [[nodiscard]] const inventory::Hand& hand() const {
        return *w.app.world().get<inventory::Hand>(cursor);
    }
};

TEST_CASE("inventory: a hand picks an item up and puts it down") {
    HandWorld h;
    REQUIRE(in_slot(h.w.get(h.flask), backpack, 0U));
    h.press("select"); // pick up the potion at slot 0
    h.press("right");  // to slot 1
    h.press("down");   // to slot 3 (two to a row)
    h.w.app.run_frames(6);
    CHECK(h.hand().holding);
    h.press("select"); // put it there
    h.w.app.run_frames(2);
    CHECK(!h.hand().holding);
    CHECK(in_slot(h.w.get(h.flask), backpack, 3U));
    // The frame sits on the cell of slot 3.
    CHECK(h.w.app.world().get<transform2d::Position>(h.cursor)->x == 105.0F);
    CHECK(h.w.app.world().get<transform2d::Position>(h.cursor)->y == 50.0F);
}

TEST_CASE("inventory: a hand obeys the slots' rules, and can let go") {
    HandWorld h;
    h.press("select");
    h.press("down"); // slot 2, which takes weapons only
    h.press("select");
    h.w.app.run_frames(6);
    CHECK(!h.hand().holding);
    CHECK(in_slot(h.w.get(h.flask), backpack, 0U)); // refused: still where it was
    h.press("select");
    h.press("cancel"); // let go without putting down
    h.w.app.run_frames(4);
    CHECK(!h.hand().holding);
    CHECK(in_slot(h.w.get(h.flask), backpack, 0U));
}

TEST_CASE("inventory: a hand moves an item with the pointer, from one container to another") {
    HandWorld h;
    h.click(95.0F, 40.0F); // the potion, in slot 0 of the backpack
    h.w.app.run_frames(2);
    CHECK(h.hand().holding);
    CHECK(h.w.app.world().get<sprite2d::Sprite>(h.cursor)->frame == 3U);
    h.click(95.0F, 60.0F); // the slot of the chest, on the same board
    h.w.app.run_frames(2);
    CHECK(!h.hand().holding);
    CHECK(in_slot(h.w.get(h.flask), chest, 0U));
    CHECK(h.w.app.world().get<sprite2d::Sprite>(h.cursor)->frame == 2U);
}

TEST_CASE("inventory: a hand does nothing on a cell without a slot, nor off the board") {
    HandWorld h;
    h.click(95.0F, 40.0F);
    h.click(105.0F, 60.0F); // a cell of the board, but no slot sits there
    h.click(500.0F, 500.0F);
    h.w.app.run_frames(6);
    CHECK(h.hand().holding); // still in hand
    CHECK(in_slot(h.w.get(h.flask), backpack, 0U));
}

TEST_CASE("inventory: select acts on the last cell when the pointer has left the board") {
    HandWorld h;
    h.click(95.0F, 40.0F);
    h.click(105.0F, 40.0F); // put down on slot 1
    h.click(500.0F, 500.0F);
    h.press("select"); // picks it up again
    h.w.app.run_frames(8);
    CHECK(h.hand().holding);
    CHECK(h.hand().held_slot == 1U);
}

TEST_CASE("inventory: a Disabled hand does nothing") {
    HandWorld h;
    CHECK(h.w.app.world().insert(h.cursor, transform2d::Disabled{}));
    h.press("select");
    h.w.app.run_frames(2);
    CHECK(!h.hand().holding);
}

namespace {

constexpr std::uint32_t wood = 0; // the game's resources
constexpr std::uint32_t meat = 1;
constexpr std::uint32_t stack_prefab = 0;  // the game's prefabs: what lies in a slot,
constexpr std::uint32_t bundle_prefab = 1; // and in the world
constexpr std::uint32_t use_action = 9;
constexpr std::uint32_t drop_action = 10;
constexpr std::uint32_t drop_all_action = 11;
constexpr std::uint32_t eaten_action = 12;
constexpr std::uint32_t moved_action = 13;

/// A HandWorld whose backpack lays out reserves, with prefabs for what is made on the way.
struct StockWorld {
    HandWorld h;
    ge::ecs::Entity logs;
    ge::ecs::Entity food;
    std::vector<std::string> raised;

    StockWorld() {
        auto& app = h.w.app;
        app.set_prefab_spawner([](ge::app::App& made, const ge::app::SpawnRequest& request) {
            const auto entity = made.world().spawn();
            inventory::Item item;
            if (request.prefab == stack_prefab) {
                item.name = 40U;
                item.use_text = 41U;
                item.use_action = eaten_action;
                item.use_spends = 1U;
                item.drop_prefab = bundle_prefab;
            }
            CHECK(made.world().insert(entity, item));
            CHECK(made.world().insert(entity, transform2d::Position{request.x, request.y}));
            const auto& table = *made.world().resource<ge::app::FieldTable>();
            for (const auto& [index, value] : request.fields) {
                const auto& entry = table.entries.at(index);
                CHECK(entry.component->write(made.world(), entity, entry.field,
                                             ge::app::Scalar{value}));
            }
        });
        app.add_system(ge::app::Stage::FixedUpdate, [this](ge::ecs::World& world) {
            const auto* actions = world.resource<ge::app::Actions>();
            for (const char* name :
                 {"eaten", "moved", "used", "dropped", "refused", "gathered", "full"}) {
                if (actions->pressed(name)) {
                    raised.emplace_back(name);
                }
            }
        });
        CHECK(app.world().despawn(h.flask));
        auto& hand = *app.world().get<inventory::Hand>(h.cursor);
        hand.use = use_action;
        hand.drop = drop_action;
        hand.drop_all = drop_all_action;
        hand.moved_action = moved_action;
        hand.used_action = moved_action + 1U;
        hand.dropped_action = moved_action + 2U;
        hand.refused_action = moved_action + 3U;
        app.world().each<inventory::Gatherer>(
            [](ge::ecs::Entity /*entity*/, inventory::Gatherer& gatherer) {
                gatherer.gathered_action = moved_action + 4U;
                gatherer.full_action = moved_action + 5U;
            });
        logs = stock(wood, backpack, potion, 5);
        food = stock(meat, backpack, key, 5);
        app.run_frames(1);
        h.at = app.tick_count();
    }

    ge::ecs::Entity stock(std::uint32_t resource, std::uint32_t container, std::uint32_t kind,
                          std::uint32_t max_stack, bool follow_room = true) {
        auto& world = h.w.app.world();
        const auto entity = world.spawn();
        reserve::Reserve held;
        held.kind = resource;
        held.amount = 0.0F;
        held.max = 20.0F;
        CHECK(world.insert(entity, held));
        inventory::Stock stock;
        stock.container = container;
        stock.kind = kind;
        stock.max_stack = max_stack;
        stock.prefab = stack_prefab;
        stock.follow_room = follow_room;
        CHECK(world.insert(entity, stock));
        return entity;
    }

    void run(std::uint32_t frames = 2) {
        h.w.app.run_frames(frames);
        h.at = h.w.app.tick_count();
    }

    [[nodiscard]] reserve::Reserve& held(ge::ecs::Entity entity) {
        return *h.w.app.world().get<reserve::Reserve>(entity);
    }

    /// What the slots of a container hold: "kind:quantity" at each index, "-" when empty.
    [[nodiscard]] std::string slots(std::uint32_t container = backpack, std::uint32_t count = 4) {
        std::vector<std::string> seen(count, "-");
        h.w.app.world().each<const inventory::Item>(
            [&](ge::ecs::Entity /*entity*/, const inventory::Item& item) {
                if (item.stored && item.container == container) {
                    seen.at(item.slot) =
                        std::to_string(item.kind) + ":" + std::to_string(item.quantity);
                }
            });
        std::string all;
        for (const std::string& one : seen) {
            all += (all.empty() ? "" : " ") + one;
        }
        return all;
    }

    /// The loose items there are, and how much they hold.
    [[nodiscard]] std::vector<ge::ecs::Entity> loose() {
        std::vector<ge::ecs::Entity> found;
        h.w.app.world().each<const inventory::Item>(
            [&](ge::ecs::Entity entity, const inventory::Item& item) {
                if (!item.stored) {
                    found.push_back(entity);
                }
            });
        return found;
    }

    [[nodiscard]] bool heard(const std::string& action) const {
        return std::ranges::find(raised, action) != raised.end();
    }
};

} // namespace

TEST_CASE("inventory: a Stock lays out in slots what a Reserve holds, and follows it") {
    StockWorld w;
    CHECK(w.slots() == "- - - -");
    CHECK(w.held(w.logs).max == 15.0F); // three slots of five: the fourth only takes weapons
    CHECK(reserve::give(w.h.w.app.world(), wood, 7.0F) == 7.0F);
    w.run();
    CHECK(w.slots() == "1:5 1:2 - -");
    // Another module spends: the last stack loses first.
    CHECK(reserve::spend(w.h.w.app.world(), wood, 3.0F));
    w.run();
    CHECK(w.slots() == "1:4 - - -");
    CHECK(reserve::give(w.h.w.app.world(), meat, 1.5F) == 1.5F);
    w.run();
    CHECK(w.slots() == "1:4 2:1 - -"); // half a one is not seen
    CHECK(w.held(w.food).amount == 1.5F);
}

TEST_CASE("inventory: a full bag is a full Reserve, and nothing is lost") {
    StockWorld w;
    CHECK(reserve::give(w.h.w.app.world(), wood, 12.0F) == 12.0F);
    w.run();
    CHECK(w.slots() == "1:5 1:5 - 1:2");
    CHECK(w.held(w.logs).max == 15.0F);
    CHECK(w.held(w.food).max == 0.0F);                           // no slot left for it
    CHECK(reserve::give(w.h.w.app.world(), meat, 1.0F) == 0.0F); // so it is refused
    CHECK(reserve::give(w.h.w.app.world(), wood, 9.0F) == 3.0F);
    // Written past what the slots hold, it waits for room.
    w.held(w.food).max = 4.0F;
    w.held(w.food).amount = 4.0F;
    w.run();
    CHECK(w.held(w.food).amount == 4.0F);
    CHECK(w.h.w.app.world().get<inventory::Stock>(w.food)->unplaced == 4U);
    CHECK(reserve::spend(w.h.w.app.world(), wood, 6.0F));
    w.run();
    CHECK(w.slots() == "1:5 1:4 - 2:4");
    CHECK(w.h.w.app.world().get<inventory::Stock>(w.food)->unplaced == 0U);
}

TEST_CASE("inventory: moving stacks about changes nothing to the Reserve") {
    StockWorld w;
    w.held(w.logs).amount = 7.0F;
    w.run();
    w.h.click(105.0F, 40.0F); // the stack of two, in slot 1
    w.h.click(105.0F, 50.0F); // to slot 3
    w.run(5);
    CHECK(w.slots() == "1:5 - - 1:2");
    CHECK(w.held(w.logs).amount == 7.0F);
    CHECK(w.heard("moved"));
    // The slot it left is the first empty one, but the stacks there are fill first.
    w.held(w.logs).amount = 9.0F;
    w.run();
    CHECK(w.slots() == "1:5 - - 1:4");
}

TEST_CASE("inventory: what goes to another container leaves the Reserve for the one there") {
    StockWorld w;
    const auto put_by = w.stock(wood, chest, potion, 5, false);
    w.held(put_by).max = 4.0F;
    w.held(w.logs).amount = 5.0F;
    w.run();
    w.h.w.request(backpack, 0, chest, 0);
    w.run();
    CHECK(w.slots(chest, 1) == "-"); // that chest holds four at most: a stack moves whole
    w.held(put_by).max = 8.0F;
    w.h.w.request(backpack, 0, chest, 0);
    w.run();
    CHECK(w.slots(chest, 1) == "1:5");
    CHECK(w.slots() == "- - - -");
    CHECK(w.held(w.logs).amount == 0.0F);
    CHECK(w.held(put_by).amount == 5.0F);
    // Onto another kind, the two swap, and both are counted where they go.
    w.held(w.food).amount = 2.0F;
    w.run();
    w.h.w.request(backpack, 0, chest, 0);
    w.run();
    CHECK(w.slots(chest, 1) == "2:2"); // nothing counts it there: it is its own count
    CHECK(w.slots() == "1:5 - - -");
    CHECK(w.held(w.food).amount == 0.0F);
    CHECK(w.held(w.logs).amount == 5.0F);
    CHECK(w.held(put_by).amount == 0.0F);
}

TEST_CASE("inventory: an item is used from its slot, and is spent") {
    StockWorld w;
    w.held(w.food).amount = 2.0F;
    w.run();
    w.h.click(95.0F, 40.0F);
    w.h.press("cancel");
    w.h.press("use");
    w.run(7);
    CHECK(w.heard("eaten"));
    CHECK(w.heard("used"));
    CHECK(w.held(w.food).amount == 1.0F);
    CHECK(w.slots() == "2:1 - - -");
    w.h.press("use");
    w.h.press("use"); // nothing is left there: nothing happens
    w.run(5);
    CHECK(w.held(w.food).amount == 0.0F);
    CHECK(std::ranges::count(w.raised, std::string("eaten")) == 2);
}

TEST_CASE("inventory: what is dropped lies in the world, and is picked up again once wanted") {
    StockWorld w;
    w.held(w.logs).amount = 4.0F;
    w.run();
    w.h.click(95.0F, 40.0F);
    w.h.press("cancel");
    w.h.press("drop");
    w.run(7);
    CHECK(w.heard("dropped"));
    CHECK(w.held(w.logs).amount == 3.0F);
    REQUIRE(w.loose().size() == 1U); // a Gatherer is right there: it does not take it back
    CHECK(w.h.w.get(w.loose()[0])->quantity == 1U);
    CHECK(w.h.w.get(w.loose()[0])->kind == potion);
    // The held stack goes whole.
    w.h.press("select");
    w.h.press("drop_all");
    w.run(5);
    CHECK(!w.h.hand().holding);
    CHECK(w.held(w.logs).amount == 0.0F);
    REQUIRE(w.loose().size() == 2U);
    // Wanted, it comes back wherever it is.
    for (const auto entity : w.loose()) {
        w.h.w.app.world().get<transform2d::Position>(entity)->x = 900.0F;
        w.h.w.app.world().get<inventory::Item>(entity)->wanted = true;
    }
    w.run();
    CHECK(w.heard("gathered"));
    CHECK(w.loose().empty());
    CHECK(w.held(w.logs).amount == 4.0F);
    CHECK(w.held(w.logs).gained == 4.0F);
    CHECK(w.slots() == "1:4 - - -");
}

TEST_CASE("inventory: a dropped item is taken again by who comes back to it") {
    StockWorld w;
    w.held(w.logs).amount = 1.0F;
    w.run();
    w.h.click(95.0F, 40.0F);
    w.h.press("drop");
    w.run(5);
    REQUIRE(w.loose().size() == 1U);
    auto& at = *w.h.w.app.world().get<transform2d::Position>(w.loose()[0]);
    at.x = 100.0F;
    w.run();
    w.h.w.app.world().get<transform2d::Position>(w.loose()[0])->x = 0.0F;
    w.run();
    CHECK(w.loose().empty());
    CHECK(w.held(w.logs).amount == 1.0F);
}

TEST_CASE("inventory: a wanted item that finds no room stays where it is, and says so") {
    StockWorld w;
    w.held(w.food).amount = 15.0F;
    w.held(w.food).max = 15.0F;
    w.run();
    const auto log = w.h.w.item(potion, 0, 3, 5);
    // Out of reach: it is taken when it is asked for only.
    w.h.w.app.world().get<transform2d::Position>(log)->x = 500.0F;
    auto& item = *w.h.w.app.world().get<inventory::Item>(log);
    item.wanted = true;
    w.run();
    CHECK(w.heard("full"));
    CHECK(w.h.w.app.world().is_alive(log));
    CHECK(!w.h.w.get(log)->wanted);
    // Room for a part of it: that part is taken, the rest stays.
    CHECK(reserve::spend(w.h.w.app.world(), meat, 5.0F));
    w.run();
    w.held(w.logs).amount = 3.0F;
    w.run();
    w.h.w.app.world().get<inventory::Item>(log)->wanted = true;
    w.run();
    CHECK(w.held(w.logs).amount == 5.0F);
    CHECK(w.h.w.get(log)->quantity == 1U);
}

TEST_CASE("inventory: captions tell about the item under the hand") {
    StockWorld w;
    std::vector<ge::ecs::Entity> words;
    for (const std::uint32_t what : {0U, 1U}) {
        words.push_back(w.h.w.app.world().spawn());
        text2d::Text text;
        text.string = 7U;
        CHECK(w.h.w.app.world().insert(words.back(), text));
        CHECK(w.h.w.app.world().insert(words.back(), inventory::Caption{what, 200U}));
    }
    const auto told = [&](std::size_t i) { return *w.h.w.app.world().get<text2d::Text>(words[i]); };
    w.held(w.food).amount = 3.0F;
    w.run();
    CHECK(told(0).alpha == 0U); // over nothing
    w.h.click(95.0F, 40.0F);
    w.run(3);
    CHECK(told(0).alpha == 200U);
    CHECK(told(0).string == 40U);
    CHECK(told(0).value == 3.0);
    CHECK(told(1).string == 41U);
    CHECK(w.h.hand().on_item);
    CHECK(w.h.hand().can_use);
    CHECK(w.h.hand().can_drop);
    // Held, it is shown over the hand wherever that goes.
    w.h.w.app.world().get<inventory::Hand>(w.h.cursor)->lift = 6.0F;
    w.h.press("down");
    w.run(3);
    w.h.w.app.world().each<const inventory::Item, const transform2d::Position>(
        [](ge::ecs::Entity /*entity*/, const auto& /*item*/, const transform2d::Position& at) {
            CHECK(at.x == 95.0F);
            CHECK(at.y == 44.0F);
        });
    // Closed, the bag tells nothing, and its items go with their slots.
    CHECK(w.h.w.app.world().insert(w.h.cursor, transform2d::Disabled{}));
    w.h.w.app.world().each<const inventory::Slot>([&](ge::ecs::Entity slot, const auto& /*s*/) {
        w.h.w.app.world().resource<ge::ecs::Commands>()->insert(slot, transform2d::Hidden{});
    });
    w.run(3);
    CHECK(told(0).alpha == 0U);
    CHECK(!w.h.hand().holding);
    std::size_t seen = 0;
    w.h.w.app.world().each<const inventory::Item>([&](ge::ecs::Entity item, const auto& /*i*/) {
        seen += w.h.w.app.world().has<transform2d::Hidden>(item) ? 0U : 1U;
    });
    CHECK(seen == 0U);
}
