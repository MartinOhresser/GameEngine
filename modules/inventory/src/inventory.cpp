#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/grid2d/cells.hpp"
#include "ge/mod/grid2d/grid2d.gen.hpp"
#include "ge/mod/inventory/inventory.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <utility>
#include <vector>

namespace ge::mod::inventory {

namespace {

constexpr std::uint32_t pending = 0;
constexpr std::uint32_t done = 1;
constexpr std::uint32_t refused = 2;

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
    if (!other) {
        if (item->quantity > capacity(*target, *item)) {
            return refused; // a stack is moved whole: it must fit
        }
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
            std::max(capacity(*target, *item), there->quantity) - there->quantity;
        if (room == 0U) {
            return refused;
        }
        const std::uint32_t moved = std::min(room, item->quantity);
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
    there->container = request.from_container;
    there->slot = request.from_slot;
    item->container = request.to_container;
    item->slot = request.to_slot;
    return done;
}

bool pressed(const app::Actions& actions, const app::ActionNames* names, std::uint32_t action) {
    return names != nullptr && action < names->names.size() &&
           actions.pressed(names->names[action]);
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

/// Picks up the item of a slot, or puts the held one down there.
void use_slot(ecs::World& world, Hand& hand, const Slot& slot) {
    if (!hand.holding) {
        hand.holding = !slot.locked && item_in(world, slot.container, slot.index).has_value();
        hand.held_container = slot.container;
        hand.held_slot = slot.index;
        return;
    }
    Transfer request;
    request.from_container = hand.held_container;
    request.from_slot = hand.held_slot;
    request.to_container = slot.container;
    request.to_slot = slot.index;
    static_cast<void>(move_item(world, request));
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

} // namespace

void hand(ecs::World& world) {
    const auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    if (actions == nullptr) {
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
        if (mine == nullptr || on == nullptr || world.has<transform2d::Disabled>(entity)) {
            continue;
        }
        Hand state = *mine;
        const grid2d::GridCursor cursor = *on;
        if (pressed(*actions, names, state.cancel)) {
            state.holding = false;
        }
        if (cursor.clicked || pressed(*actions, names, state.select)) {
            if (const auto slot = slot_at(world, cursor); slot) {
                use_slot(world, state, *slot);
            }
        }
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
    struct Reach {
        std::uint32_t container;
        float radius;
        transform2d::Position at;
    };
    std::vector<Reach> gatherers;
    world.each<const Gatherer, const transform2d::Position>(
        [&gatherers](ecs::Entity, const Gatherer& gatherer, const transform2d::Position& position) {
            gatherers.push_back(Reach{gatherer.container, gatherer.radius, position});
        });
    if (gatherers.empty()) {
        return;
    }
    std::vector<std::pair<ecs::Entity, std::uint32_t>> candidates; // loose item, container
    world.each<const Item, const transform2d::Position>(
        [&](ecs::Entity entity, const Item& item, const transform2d::Position& position) {
            if (item.stored) {
                return;
            }
            for (const Reach& reach : gatherers) {
                const float dx = position.x - reach.at.x;
                const float dy = position.y - reach.at.y;
                if (dx * dx + dy * dy <= reach.radius * reach.radius) {
                    candidates.emplace_back(entity, reach.container);
                    return;
                }
            }
        });
    for (const auto& [entity, container] : candidates) {
        bool placed = false;
        if (add_to(world, container, entity, placed)) {
            static_cast<void>(world.despawn(entity));
        }
    }
}

void show(ecs::World& world) {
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
    });
}

} // namespace ge::mod::inventory
