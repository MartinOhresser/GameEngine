#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/spawn.hpp"
#include "ge/mod/grid2d/cells.hpp"
#include "ge/mod/grid2d/grid2d.gen.hpp"
#include "ge/mod/inventory/inventory.gen.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <optional>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::mod::inventory {

namespace {

constexpr std::uint32_t pending = 0;
constexpr std::uint32_t done = 1;
constexpr std::uint32_t refused = 2;
constexpr std::uint32_t none = std::numeric_limits<std::uint32_t>::max();

/// The actions of the game.
struct Tools {
    app::Actions* actions = nullptr;
    const app::ActionNames* names = nullptr;

    [[nodiscard]] bool pressed(std::uint32_t action) const {
        return actions != nullptr && names != nullptr && action < names->names.size() &&
               actions->pressed(names->names[action]);
    }

    void raise(std::uint32_t action) const {
        if (actions != nullptr && names != nullptr && action < names->names.size()) {
            actions->raise(names->names[action]);
        }
    }
};

Tools tools_of(ecs::World& world) {
    return {world.resource<app::Actions>(), world.resource<app::ActionNames>()};
}

/// Where an item can be: the slot with this address, if the game made one.
std::optional<ecs::Entity> find_slot(ecs::World& world, std::uint32_t container,
                                     std::uint32_t index) {
    std::optional<ecs::Entity> found;
    world.each<const Slot>([&](ecs::Entity entity, const Slot& slot) {
        if (!found && slot.container == container && slot.index == index) {
            found = entity;
        }
    });
    return found;
}

/// The stored item that sits in the slot at this address, if any.
std::optional<ecs::Entity> item_in(ecs::World& world, std::uint32_t container,
                                   std::uint32_t index) {
    std::optional<ecs::Entity> found;
    world.each<const Item>([&](ecs::Entity entity, const Item& item) {
        if (!found && item.stored && item.container == container && item.slot == index) {
            found = entity;
        }
    });
    return found;
}

bool takes(const Slot& slot, const Item& item) {
    return !slot.locked && (slot.accepts == 0U || (slot.accepts & item.categories) != 0U);
}

/// The most this slot holds of this item: its own cap and the item's.
std::uint32_t capacity(const Slot& slot, const Item& item) {
    return slot.max_stack == 0U ? item.max_stack : std::min(slot.max_stack, item.max_stack);
}

/// The whole units that an amount makes.
std::uint32_t whole(float amount) {
    constexpr float most = 1.0e9F;
    constexpr float hair = 1.0e-3F; // what adding fractions may have lost
    return static_cast<std::uint32_t>(std::clamp(amount + hair, 0.0F, most));
}

/// A Stock and the Reserve it lays out.
struct Backing {
    Stock* stock = nullptr;
    reserve::Reserve* reserve = nullptr;

    explicit operator bool() const { return reserve != nullptr; }

    /// How many more units the Reserve takes, whatever the slots say.
    [[nodiscard]] std::uint32_t room() const {
        if (reserve == nullptr || stock->follow_room) {
            return none; // the slots alone decide
        }
        return whole(reserve->max - reserve->amount);
    }

    void add(std::uint32_t units) const {
        if (reserve != nullptr) {
            reserve->amount += static_cast<float>(units);
            reserve->max = std::max(reserve->max, reserve->amount);
        }
    }

    void remove(std::uint32_t units) const {
        if (reserve != nullptr) {
            reserve->amount = std::max(reserve->amount - static_cast<float>(units), 0.0F);
        }
    }
};

/// What counts the items of a kind in a container, when a Stock lays them out there.
Backing backing_of(ecs::World& world, std::uint32_t container, std::uint32_t kind) {
    Backing found;
    world.each<Stock, reserve::Reserve>(
        [&](ecs::Entity /*entity*/, Stock& stock, reserve::Reserve& reserve) {
            if (!found && stock.container == container && stock.kind == kind) {
                found = {&stock, &reserve};
            }
        });
    return found;
}

/// Takes units of a stored item away: from its stack, and from the Reserve that counts it.
void take_from(ecs::World& world, ecs::Entity entity, std::uint32_t units) {
    Item* item = world.get<Item>(entity);
    if (item == nullptr) {
        return;
    }
    const std::uint32_t taken = std::min(units, item->quantity);
    item->quantity -= taken;
    backing_of(world, item->container, item->kind).remove(taken);
    if (item->quantity == 0U) {
        static_cast<void>(world.despawn(entity));
    }
}

/// One slot, and what is in it.
struct Place {
    ecs::Entity slot;
    Slot data;
    ecs::Entity item;          // null: empty, or about to be filled
    std::uint32_t kind = none; // none: empty
    std::uint32_t quantity = 0U;

    [[nodiscard]] bool empty() const { return kind == none; }

    /// The most it can hold of what a Stock keeps, 0 when it does not take it.
    [[nodiscard]] std::uint32_t most(const Stock& stock) const {
        const bool fits =
            !data.locked && (data.accepts == 0U || (data.accepts & stock.categories) != 0U);
        if (!fits) {
            return 0U;
        }
        return data.max_stack == 0U ? stock.max_stack : std::min(data.max_stack, stock.max_stack);
    }

    /// How many more it can take of it.
    [[nodiscard]] std::uint32_t room(const Stock& stock) const {
        if (!empty() && kind != stock.kind) {
            return 0U;
        }
        const std::uint32_t top = most(stock);
        return top > quantity ? top - quantity : 0U;
    }
};

/// Every slot of the game, by container then index, with what it holds.
std::vector<Place> places_of(ecs::World& world) {
    std::vector<Place> places;
    world.each<const Slot>([&places](ecs::Entity entity, const Slot& slot) {
        places.push_back({entity, slot, {}, none, 0U});
    });
    std::ranges::stable_sort(places, [](const Place& a, const Place& b) {
        return std::pair(a.data.container, a.data.index) <
               std::pair(b.data.container, b.data.index);
    });
    world.each<const Item>([&places](ecs::Entity entity, const Item& item) {
        if (!item.stored) {
            return;
        }
        const auto at = std::ranges::find_if(places, [&item](const Place& place) {
            return place.data.container == item.container && place.data.index == item.slot;
        });
        if (at != places.end() && at->empty()) {
            at->item = entity;
            at->kind = item.kind;
            at->quantity = item.quantity;
        }
    });
    return places;
}

/// How many more units of a Stock its slots can take.
std::uint32_t room_in(const std::vector<Place>& places, const Stock& stock) {
    std::uint32_t room = 0;
    for (const Place& place : places) {
        if (place.data.container == stock.container) {
            room += std::min(place.room(stock), none - room);
        }
    }
    return room;
}

/// The slots of a container, in index order.
std::vector<std::pair<std::uint32_t, ecs::Entity>> slots_of(ecs::World& world,
                                                            std::uint32_t container) {
    std::vector<std::pair<std::uint32_t, ecs::Entity>> slots;
    world.each<const Slot>([&](ecs::Entity entity, const Slot& slot) {
        if (slot.container == container) {
            slots.emplace_back(slot.index, entity);
        }
    });
    std::sort(slots.begin(), slots.end(),
              [](const auto& a, const auto& b) { return a.first < b.first; });
    return slots;
}

/// Puts a loose item into the container. Returns true when nothing is left of
/// it (it joined stacks, or took a slot); otherwise what did not fit stays in
/// `quantity` and the item stays loose.
bool add_to(ecs::World& world, std::uint32_t container, ecs::Entity entity, bool& placed) {
    Item* item = world.get<Item>(entity);
    placed = false;
    if (item == nullptr) {
        return false;
    }
    const auto slots = slots_of(world, container);
    // First the stacks of the same kind that have room.
    for (const auto& [index, slot_entity] : slots) {
        const Slot* slot = world.get<Slot>(slot_entity);
        const auto other = item_in(world, container, index);
        if (slot == nullptr || !other || !takes(*slot, *item)) {
            continue;
        }
        Item* stack = world.get<Item>(*other);
        if (stack == nullptr || stack->kind != item->kind) {
            continue;
        }
        const std::uint32_t room =
            std::max(capacity(*slot, *item), stack->quantity) - stack->quantity;
        const std::uint32_t moved = std::min(room, item->quantity);
        stack->quantity += moved;
        item->quantity -= moved;
        if (item->quantity == 0U) {
            return true; // merged into an existing stack: this entity goes away
        }
    }
    // Then the first empty slot that takes it.
    for (const auto& [index, slot_entity] : slots) {
        const Slot* slot = world.get<Slot>(slot_entity);
        if (slot == nullptr || item_in(world, container, index) || !takes(*slot, *item) ||
            item->quantity > capacity(*slot, *item)) {
            continue;
        }
        item->stored = true;
        item->container = container;
        item->slot = index;
        placed = true;
        return false; // it lives on, in its slot
    }
    return false;
}

/// Carries out one move; returns `done` or `refused`.
std::uint32_t move_item(ecs::World& world, const Transfer& request) {
    const auto from = find_slot(world, request.from_container, request.from_slot);
    const auto to = find_slot(world, request.to_container, request.to_slot);
    const auto moving = item_in(world, request.from_container, request.from_slot);
    if (!from || !to || !moving || *from == *to) {
        return refused;
    }
    const Slot* source = world.get<Slot>(*from);
    const Slot* target = world.get<Slot>(*to);
    Item* item = world.get<Item>(*moving);
    if (source == nullptr || target == nullptr || item == nullptr || source->locked ||
        !takes(*target, *item)) {
        return refused;
    }
    const auto other = item_in(world, request.to_container, request.to_slot);
    // Between two containers, the Reserves that count them follow.
    const bool leaves = request.from_container != request.to_container;
    const Backing source_count =
        leaves ? backing_of(world, request.from_container, item->kind) : Backing{};
    const Backing target_count =
        leaves ? backing_of(world, request.to_container, item->kind) : Backing{};
    if (!other) {
        if (item->quantity > std::min(capacity(*target, *item), target_count.room())) {
            return refused; // a stack is moved whole: it must fit
        }
        source_count.remove(item->quantity);
        target_count.add(item->quantity);
        item->container = request.to_container;
        item->slot = request.to_slot;
        return done;
    }
    Item* there = world.get<Item>(*other);
    if (there == nullptr) {
        return refused;
    }
    if (there->kind == item->kind) {
        const std::uint32_t room =
            std::min(std::max(capacity(*target, *item), there->quantity) - there->quantity,
                     target_count.room());
        if (room == 0U) {
            return refused;
        }
        const std::uint32_t moved = std::min(room, item->quantity);
        source_count.remove(moved);
        target_count.add(moved);
        there->quantity += moved;
        item->quantity -= moved;
        if (item->quantity == 0U) {
            static_cast<void>(world.despawn(*moving));
        }
        return done;
    }
    // Another kind: the two swap, if each slot takes the other's item.
    if (!takes(*source, *there) || there->quantity > capacity(*source, *there) ||
        item->quantity > capacity(*target, *item)) {
        return refused;
    }
    if (leaves) {
        const Backing back_source = backing_of(world, request.to_container, there->kind);
        const Backing back_target = backing_of(world, request.from_container, there->kind);
        if (item->quantity > target_count.room() || there->quantity > back_target.room()) {
            return refused;
        }
        source_count.remove(item->quantity);
        target_count.add(item->quantity);
        back_source.remove(there->quantity);
        back_target.add(there->quantity);
    }
    there->container = request.from_container;
    there->slot = request.from_slot;
    item->container = request.to_container;
    item->slot = request.to_slot;
    return done;
}

/// The slot that sits on the cell a cursor is on, if any.
std::optional<Slot> slot_at(ecs::World& world, const grid2d::GridCursor& cursor) {
    std::optional<Slot> found;
    world.each<const Slot, const grid2d::GridPos>(
        [&](ecs::Entity entity, const Slot& slot, const grid2d::GridPos& at) {
            if (!found && at.grid == cursor.grid && at.col == cursor.col && at.row == cursor.row &&
                !world.has<transform2d::Disabled>(entity)) {
                found = slot;
            }
        });
    return found;
}

/// The item a Hand acts on: the held one, else the one of the slot under it.
ecs::Entity item_at_hand(ecs::World& world, const Hand& hand, const grid2d::GridCursor& cursor) {
    if (hand.holding) {
        return item_in(world, hand.held_container, hand.held_slot).value_or(ecs::Entity{});
    }
    const auto slot = slot_at(world, cursor);
    return slot ? item_in(world, slot->container, slot->index).value_or(ecs::Entity{})
                : ecs::Entity{};
}

/// Whether the slot an item is in lets it go.
bool is_free(ecs::World& world, const Item& item) {
    const auto entity = find_slot(world, item.container, item.slot);
    const Slot* slot = entity ? world.get<Slot>(*entity) : nullptr;
    return slot != nullptr && !slot->locked;
}

/// Uses an item: its action, and what using it spends.
void use_item(ecs::World& world, const Hand& hand, ecs::Entity entity, const Tools& tools) {
    const Item* item = world.get<Item>(entity);
    if (item == nullptr || item->use_action == none || item->quantity < item->use_spends ||
        !is_free(world, *item)) {
        tools.raise(hand.refused_action);
        return;
    }
    tools.raise(item->use_action);
    tools.raise(hand.used_action);
    if (item->use_spends > 0U) {
        take_from(world, entity, item->use_spends);
    }
}

/// The number of a field in the game's table.
std::optional<std::uint32_t> field_named(const app::FieldTable& table, std::string_view name) {
    const auto found = std::ranges::find_if(
        table.entries, [name](const app::FieldEntry& entry) { return entry.name == name; });
    return found == table.entries.end()
               ? std::nullopt
               : std::optional(static_cast<std::uint32_t>(found - table.entries.begin()));
}

using Fields = std::vector<std::pair<std::string_view, double>>;

/// Asks for an entity made from a prefab, with some of its fields set.
bool request_with(ecs::World& world, std::uint32_t prefab, transform2d::Position at,
                  const Fields& values) {
    auto* requests = world.resource<app::SpawnRequests>();
    const auto* table = world.resource<app::FieldTable>();
    if (requests == nullptr || table == nullptr || prefab == none) {
        return false;
    }
    std::vector<std::pair<std::uint32_t, double>> fields;
    for (const auto& [name, value] : values) {
        if (const auto field = field_named(*table, name)) {
            fields.emplace_back(*field, value);
        }
    }
    requests->spawn_with(prefab, at.x, at.y, std::move(fields));
    return true;
}

/// Puts an item, or its whole stack, into the world.
void drop_item(ecs::World& world, const Hand& hand, ecs::Entity entity, bool all,
               const Tools& tools) {
    const Item* item = world.get<Item>(entity);
    if (item == nullptr || !is_free(world, *item)) {
        tools.raise(hand.refused_action);
        return;
    }
    const std::uint32_t units = all ? item->quantity : 1U;
    const ecs::Entity from =
        hand.drop_from == none ? ecs::Entity{} : tag::find(world, hand.drop_from);
    const auto* place = from.is_null() ? nullptr : world.get<transform2d::Position>(from);
    const bool made =
        request_with(world, item->drop_prefab, place == nullptr ? transform2d::Position{} : *place,
                     {{"inventory.Item.kind", item->kind},
                      {"inventory.Item.categories", item->categories},
                      {"inventory.Item.max_stack", item->max_stack},
                      {"inventory.Item.quantity", units},
                      {"inventory.Item.dropped", 1.0}});
    if (!made) {
        tools.raise(hand.refused_action);
        return;
    }
    take_from(world, entity, units);
    tools.raise(hand.dropped_action);
}

/// Picks up the item of a slot, or puts the held one down there.
void use_slot(ecs::World& world, Hand& hand, const Slot& slot, const Tools& tools) {
    if (!hand.holding) {
        hand.holding = !slot.locked && item_in(world, slot.container, slot.index).has_value();
        hand.held_container = slot.container;
        hand.held_slot = slot.index;
        tools.raise(hand.holding ? hand.moved_action : none);
        return;
    }
    Transfer request;
    request.from_container = hand.held_container;
    request.from_slot = hand.held_slot;
    request.to_container = slot.container;
    request.to_slot = slot.index;
    const bool back = hand.held_container == slot.container && hand.held_slot == slot.index;
    const bool moved = back || move_item(world, request) == done; // back where it was: no harm
    tools.raise(moved ? hand.moved_action : hand.refused_action);
    hand.holding = false;
}

/// Puts the frame on the cell under the cursor and shows whether an item is held.
void show_hand(ecs::World& world, ecs::Entity entity, const Hand& hand,
               const grid2d::GridCursor& cursor) {
    const auto layout = grid2d::layout_of(world, cursor.grid);
    auto* position = world.get<transform2d::Position>(entity);
    if (layout && position != nullptr && layout->contains(cursor.col, cursor.row)) {
        position->x = layout->x_of(cursor.col);
        position->y = layout->y_of(cursor.row);
    }
    if (auto* sprite = world.get<sprite2d::Sprite>(entity); sprite != nullptr) {
        sprite->frame = hand.holding ? hand.holding_frame : hand.cursor_frame;
    }
}

/// What a Hand does this tick: lets go, moves, uses or drops.
void act(ecs::World& world, Hand& hand, const grid2d::GridCursor& cursor, const Tools& tools) {
    if (tools.pressed(hand.cancel)) {
        hand.holding = false;
    }
    if (cursor.clicked || tools.pressed(hand.select)) {
        if (const auto slot = slot_at(world, cursor); slot) {
            use_slot(world, hand, *slot, tools);
        }
    }
    const bool one = tools.pressed(hand.drop);
    const bool all = tools.pressed(hand.drop_all);
    if (!one && !all && !tools.pressed(hand.use)) {
        return;
    }
    const ecs::Entity item = item_at_hand(world, hand, cursor);
    if (item.is_null()) {
        return;
    }
    if (one || all) {
        drop_item(world, hand, item, all, tools);
    } else {
        use_item(world, hand, item, tools);
    }
    hand.holding = hand.holding && world.is_alive(item);
}

/// Whether this slot is of the container of a Stock, and holds some of what it keeps.
bool keeps(const Place& place, const Stock& stock) {
    return place.data.container == stock.container && place.kind == stock.kind;
}

/// Takes units away from the stacks of a Stock: the last ones lose first.
void shrink(std::vector<Place>& places, const Stock& stock, std::uint32_t units) {
    for (auto place = places.rbegin(); place != places.rend() && units > 0U; ++place) {
        if (!keeps(*place, stock)) {
            continue;
        }
        const std::uint32_t taken = std::min(place->quantity, units);
        units -= taken;
        place->quantity -= taken;
        place->kind = place->quantity == 0U ? none : place->kind;
    }
}

/// Asks for a new stack of a Stock, in an empty slot.
bool start_stack(ecs::World& world, Place& place, const Stock& stock, std::uint32_t units) {
    const auto* at = world.get<transform2d::Position>(place.slot);
    const bool made =
        request_with(world, stock.prefab, at == nullptr ? transform2d::Position{} : *at,
                     {{"inventory.Item.kind", stock.kind},
                      {"inventory.Item.categories", stock.categories},
                      {"inventory.Item.max_stack", stock.max_stack},
                      {"inventory.Item.quantity", units},
                      {"inventory.Item.container", stock.container},
                      {"inventory.Item.slot", place.data.index},
                      {"inventory.Item.stored", 1.0}});
    if (made) {
        place.kind = stock.kind;
        place.quantity = units;
    }
    return made;
}

/// Puts units into the stacks of a Stock, then into empty slots; returns what found no room.
std::uint32_t grow(ecs::World& world, std::vector<Place>& places, const Stock& stock,
                   std::uint32_t units) {
    for (Place& place : places) {
        if (keeps(place, stock)) {
            const std::uint32_t added = std::min(place.room(stock), units);
            place.quantity += added;
            units -= added;
        }
    }
    for (Place& place : places) {
        const bool free = place.data.container == stock.container && place.empty();
        const std::uint32_t added = free ? std::min(place.room(stock), units) : 0U;
        if (added > 0U && start_stack(world, place, stock, added)) {
            units -= added;
        }
    }
    return units;
}

/// Makes the stacks of one Stock agree with its Reserve; what they hold is kept up in places.
void agree(ecs::World& world, std::vector<Place>& places, Stock& stock, std::uint32_t wanted) {
    std::uint32_t placed = 0;
    for (const Place& place : places) {
        placed += keeps(place, stock) ? place.quantity : 0U;
    }
    stock.unplaced = 0U;
    if (placed > wanted) {
        shrink(places, stock, placed - wanted);
    } else {
        stock.unplaced = grow(world, places, stock, wanted - placed);
    }
    stock.placed = wanted - stock.unplaced;
}

/// Gives a loose item to the Reserve that counts its kind, as far as there is room; returns how
/// many units it took.
std::uint32_t put_by(ecs::World& world, const Backing& backing, const Item& item) {
    const std::uint32_t slots = room_in(places_of(world), *backing.stock);
    // What this tick already brought is not in the slots yet.
    const std::uint32_t held = whole(backing.reserve->amount);
    const std::uint32_t waiting = held > backing.stock->placed ? held - backing.stock->placed : 0U;
    const std::uint32_t room = std::min(slots > waiting ? slots - waiting : 0U, backing.room());
    const std::uint32_t taken = std::min(room, item.quantity);
    backing.add(taken);
    backing.reserve->gained += static_cast<float>(taken);
    return taken;
}

/// A Gatherer, and where it is.
struct Reach {
    Gatherer gatherer;
    transform2d::Position at;

    [[nodiscard]] bool has(const transform2d::Position& position) const {
        const float dx = position.x - at.x;
        const float dy = position.y - at.y;
        return dx * dx + dy * dy <= gatherer.radius * gatherer.radius;
    }
};

/// Picks one loose item up; whether something of it was taken.
bool pick_up(ecs::World& world, ecs::Entity entity, const Gatherer& gatherer) {
    Item* item = world.get<Item>(entity);
    if (item == nullptr) {
        return false;
    }
    const std::uint32_t before = item->quantity;
    if (const Backing backing = backing_of(world, gatherer.container, item->kind)) {
        item->quantity -= put_by(world, backing, *item);
        const bool some = item->quantity < before;
        if (item->quantity == 0U) {
            static_cast<void>(world.despawn(entity));
        }
        return some;
    }
    bool placed = false;
    if (add_to(world, gatherer.container, entity, placed)) {
        static_cast<void>(world.despawn(entity));
        return true;
    }
    item = world.get<Item>(entity);
    return placed || (item != nullptr && item->quantity < before);
}

/// Says on a Hand what can be done with the item it is on, and shows a held one over it; that item.
ecs::Entity look_at_item(ecs::World& world, ecs::Entity entity) {
    auto& hand = *world.get<Hand>(entity);
    hand.on_item = false;
    hand.can_use = false;
    hand.can_drop = false;
    const grid2d::GridCursor& cursor = *world.get<grid2d::GridCursor>(entity);
    if (world.has<transform2d::Disabled>(entity) || (!hand.holding && !cursor.over)) {
        return {};
    }
    const ecs::Entity found = item_at_hand(world, hand, cursor);
    const Item* item = found.is_null() ? nullptr : world.get<Item>(found);
    if (item == nullptr) {
        return {};
    }
    const bool free = is_free(world, *item);
    hand.on_item = true;
    hand.can_use = free && item->use_action != none && item->quantity >= item->use_spends;
    hand.can_drop = free && item->drop_prefab != none;
    const auto* over = world.get<transform2d::Position>(entity);
    auto* place = world.get<transform2d::Position>(found);
    if (hand.holding && hand.lift > 0.0F && over != nullptr && place != nullptr) {
        place->x = over->x;
        place->y = over->y - hand.lift;
    }
    return found;
}

} // namespace

void hand(ecs::World& world) {
    const Tools tools = tools_of(world);
    if (tools.actions == nullptr) {
        return;
    }
    // Listed first: putting an item down on its like removes an entity.
    std::vector<ecs::Entity> hands;
    world.each<const Hand, const grid2d::GridCursor>(
        [&hands](ecs::Entity entity, const Hand&, const grid2d::GridCursor&) {
            hands.push_back(entity);
        });
    for (const ecs::Entity entity : hands) {
        auto* mine = world.get<Hand>(entity);
        const auto* on = world.get<grid2d::GridCursor>(entity);
        if (mine == nullptr || on == nullptr) {
            continue;
        }
        if (world.has<transform2d::Disabled>(entity)) {
            mine->holding = false; // what was open is closed: nothing stays in hand
            continue;
        }
        Hand state = *mine;
        const grid2d::GridCursor cursor = *on;
        act(world, state, cursor, tools);
        if (auto* kept = world.get<Hand>(entity); kept != nullptr) {
            *kept = state;
        }
        show_hand(world, entity, state, cursor);
    }
}

void transfer(ecs::World& world) {
    std::vector<ecs::Entity> answered;
    std::vector<ecs::Entity> waiting;
    world.each<const Transfer>([&](ecs::Entity entity, const Transfer& request) {
        (request.status == pending ? waiting : answered).push_back(entity);
    });
    for (const ecs::Entity entity : answered) {
        static_cast<void>(world.despawn(entity)); // it was visible for a whole tick
    }
    for (const ecs::Entity entity : waiting) {
        const Transfer* request = world.get<Transfer>(entity);
        if (request == nullptr) {
            continue;
        }
        const std::uint32_t status = move_item(world, *request);
        if (auto* mine = world.get<Transfer>(entity); mine != nullptr) {
            mine->status = status;
        }
    }
}

void gather(ecs::World& world) {
    std::vector<Reach> gatherers;
    world.each<const Gatherer, const transform2d::Position>(
        [&gatherers](ecs::Entity, const Gatherer& gatherer, const transform2d::Position& position) {
            gatherers.push_back(Reach{gatherer, position});
        });
    if (gatherers.empty()) {
        return;
    }
    struct Candidate {
        ecs::Entity item;
        Gatherer gatherer;
        bool wanted = false;
    };
    std::vector<Candidate> candidates;
    world.each<Item>([&](ecs::Entity entity, Item& item) {
        if (item.stored) {
            return;
        }
        if (item.wanted) {
            item.wanted = false;
            candidates.push_back({entity, gatherers.front().gatherer, true});
            return;
        }
        const auto* position = world.get<transform2d::Position>(entity);
        const auto near = position == nullptr
                              ? gatherers.end()
                              : std::ranges::find_if(gatherers, [position](const Reach& reach) {
                                    return reach.has(*position);
                                });
        if (near == gatherers.end()) {
            item.dropped = false; // left behind: whoever comes back may take it
        } else if (!item.dropped) {
            candidates.push_back({entity, near->gatherer, false});
        }
    });
    const Tools tools = tools_of(world);
    for (const Candidate& candidate : candidates) {
        if (pick_up(world, candidate.item, candidate.gatherer)) {
            tools.raise(candidate.gatherer.gathered_action);
        } else if (candidate.wanted) {
            tools.raise(candidate.gatherer.full_action);
        }
    }
}

void lay_out(ecs::World& world) {
    std::vector<ecs::Entity> stocks;
    world.each<const Stock, const reserve::Reserve>(
        [&stocks](ecs::Entity entity, const Stock& /*stock*/, const reserve::Reserve& /*held*/) {
            stocks.push_back(entity);
        });
    if (stocks.empty()) {
        return;
    }
    std::vector<Place> places = places_of(world);
    for (const ecs::Entity entity : stocks) {
        agree(world, places, *world.get<Stock>(entity),
              whole(world.get<reserve::Reserve>(entity)->amount));
    }
    for (const Place& place : places) {
        if (Item* item = world.get<Item>(place.item); item != nullptr) {
            item->quantity = place.quantity;
            if (place.empty()) {
                static_cast<void>(world.despawn(place.item));
            }
        }
    }
    for (const ecs::Entity entity : stocks) {
        const Stock& stock = *world.get<Stock>(entity);
        auto& reserve = *world.get<reserve::Reserve>(entity);
        if (stock.follow_room) {
            const auto most =
                static_cast<float>(stock.placed) + static_cast<float>(room_in(places, stock));
            reserve.max = std::max(most, reserve.amount);
        }
    }
}

void show(ecs::World& world) {
    std::vector<ecs::Entity> seen;
    std::vector<ecs::Entity> unseen;
    world.each<const Item>([&](ecs::Entity entity, const Item& item) {
        if (auto* sprite = world.get<sprite2d::Sprite>(entity); sprite != nullptr) {
            sprite->screen = item.stored;
        }
        if (auto* text = world.get<text2d::Text>(entity); text != nullptr) {
            text->screen = item.stored;
            text->alpha = item.stored ? 255U : 0U; // the count is for the interface only
            text->value = static_cast<double>(item.quantity);
        }
        if (!item.stored) {
            return;
        }
        const auto slot = find_slot(world, item.container, item.slot);
        const auto* target = slot ? world.get<transform2d::Position>(*slot) : nullptr;
        auto* mine = world.get<transform2d::Position>(entity);
        if (target != nullptr && mine != nullptr) {
            *mine = *target;
        }
        // Behind a closed page, what is in the slots is not seen either.
        const bool hidden = slot && world.has<transform2d::Hidden>(*slot);
        if (hidden != world.has<transform2d::Hidden>(entity)) {
            (hidden ? unseen : seen).push_back(entity);
        }
    });
    for (const ecs::Entity entity : seen) {
        static_cast<void>(world.remove<transform2d::Hidden>(entity));
    }
    for (const ecs::Entity entity : unseen) {
        static_cast<void>(world.insert(entity, transform2d::Hidden{}));
    }
}

void tell(ecs::World& world) {
    std::vector<ecs::Entity> hands;
    world.each<const Hand, const grid2d::GridCursor>(
        [&hands](ecs::Entity entity, const Hand& /*hand*/, const grid2d::GridCursor& /*cursor*/) {
            hands.push_back(entity);
        });
    std::optional<ecs::Entity> told; // by the oldest Hand at work
    for (const ecs::Entity entity : hands) {
        const ecs::Entity item = look_at_item(world, entity);
        if (!told && !world.has<transform2d::Disabled>(entity)) {
            told = item;
        }
    }
    const Item* item = !told || told->is_null() ? nullptr : world.get<Item>(*told);
    world.each<const Caption, text2d::Text>(
        [item](ecs::Entity /*entity*/, const Caption& caption, text2d::Text& text) {
            std::uint32_t words = none;
            if (item != nullptr && caption.what != 1U) {
                words = item->name;
            } else if (item != nullptr && item->use_action != none) {
                words = item->use_text;
            }
            text.alpha = words == none ? 0U : caption.alpha;
            if (words != none) {
                text.string = words;
                text.value = static_cast<double>(item->quantity);
            }
        });
}

} // namespace ge::mod::inventory
