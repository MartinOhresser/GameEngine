#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/loadout/loadout.gen.hpp"
#include "ge/mod/reserve/stock.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/ui/ui.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::mod::loadout {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

/// How far up a line of owners a Kit is looked for (a loop of owners stops there too).
constexpr std::size_t most_owners = 8;

struct Input {
    const app::Actions* actions = nullptr;
    const app::ActionNames* names = nullptr;

    [[nodiscard]] std::string_view name(std::uint32_t action, std::string_view fallback) const {
        if (action != none && names != nullptr && action < names->names.size()) {
            return names->names[action];
        }
        return fallback;
    }
    [[nodiscard]] bool down(std::uint32_t action, std::string_view fallback = {}) const {
        const std::string_view named = name(action, fallback);
        return !named.empty() && actions->down(named);
    }
    [[nodiscard]] bool pressed(std::uint32_t action) const {
        const std::string_view named = name(action, {});
        return !named.empty() && actions->pressed(named);
    }
    [[nodiscard]] float value(std::uint32_t action, std::string_view fallback) const {
        return actions->value(name(action, fallback));
    }
};

using Slots = std::vector<std::pair<ecs::Entity, Slot*>>;

/// One Kit and what belongs to it: its slots (by order, then by age), Shortcuts and Abilities.
struct Gear {
    ecs::Entity holder;
    Kit* kit = nullptr;
    ecs::Entity owner; // the entity the Kit's own entity belongs to, if any
    Slots slots;
    std::vector<Shortcut*> shortcuts;
    std::vector<std::pair<ecs::Entity, Ability*>> abilities;
};

bool in(std::uint32_t set, std::uint32_t item) {
    return item < 32U && ((set >> item) & 1U) != 0U;
}

/// The entity this one belongs to (transform2d.Owner), when it is alive; the null entity else.
ecs::Entity owner_of(const ecs::World& world, ecs::Entity entity) {
    const auto* owner = world.get<transform2d::Owner>(entity);
    if (owner == nullptr) {
        return ecs::Entity{};
    }
    const ecs::Entity found = ecs::Entity::from_link(owner->entity);
    return world.is_alive(found) ? found : ecs::Entity{};
}

/// The Gear an entity belongs to: the Kit on itself or on an entity that belongs to it, else the
/// one of its owner, and so on up the line of owners; the oldest Kit when there is none.
Gear& gear_of(const ecs::World& world, std::vector<Gear>& gears, ecs::Entity entity) {
    ecs::Entity at = entity;
    for (std::size_t depth = 0; depth < most_owners && !at.is_null(); depth += 1) {
        for (Gear& gear : gears) {
            if (gear.holder == at || gear.owner == at) {
                return gear;
            }
        }
        at = owner_of(world, at);
    }
    return gears.front();
}

/// Every Kit, oldest first, with what belongs to it.
std::vector<Gear> gather(ecs::World& world) {
    std::vector<Gear> gears;
    world.each<Kit>([&](ecs::Entity entity, Kit& kit) {
        gears.push_back(Gear{entity, &kit, owner_of(world, entity), {}, {}, {}});
    });
    if (gears.empty()) {
        return gears;
    }
    world.each<Slot>([&](ecs::Entity entity, Slot& slot) {
        gear_of(world, gears, entity).slots.emplace_back(entity, &slot);
    });
    world.each<Shortcut>([&](ecs::Entity entity, Shortcut& cut) {
        gear_of(world, gears, entity).shortcuts.push_back(&cut);
    });
    world.each<Ability>([&](ecs::Entity entity, Ability& ability) {
        gear_of(world, gears, entity).abilities.emplace_back(entity, &ability);
    });
    for (Gear& gear : gears) {
        std::ranges::stable_sort(gear.slots, [](const auto& a, const auto& b) {
            return a.second->order < b.second->order;
        });
    }
    return gears;
}

/// The abilities a slot may hold, in the order of the list.
std::vector<std::uint32_t> choices(const Kit& kit) {
    std::vector<std::uint32_t> items;
    for (std::uint32_t item = 0; item < 32U; item += 1) {
        if (in(kit.unlocked | kit.offered, item)) {
            items.push_back(item);
        }
    }
    return items;
}

/// The slot a link names among these slots; null when it is not one of them.
Slot* slot_linked(const Slots& slots, std::uint64_t link) {
    if (link == 0U) {
        return nullptr;
    }
    const auto found = std::ranges::find_if(
        slots, [link](const auto& entry) { return entry.first.to_link() == link; });
    return found == slots.end() ? nullptr : found->second;
}

std::uint32_t next_item(const Kit& kit, std::uint32_t current, std::uint32_t barred = 0U) {
    std::vector<std::uint32_t> items = choices(kit);
    std::erase_if(items, [barred](std::uint32_t item) { return in(barred, item); });
    if (items.empty()) {
        return current;
    }
    const auto after = std::ranges::upper_bound(items, current == none ? 0U : current);
    if (current == none) {
        return items.front();
    }
    return after == items.end() ? items.front() : *after;
}

/// Gives a slot an item, swapping with whichever other slot held it.
void give(Slots& slots, Slot& slot, std::uint32_t item, const Kit& kit) {
    for (auto& [entity, other] : slots) {
        if (other != &slot && other->item == item) {
            other->item = slot.item;
            if (in(other->barred, other->item)) {
                // (It may not hold that one: the next one it may, but not the one just given.)
                other->item = next_item(kit, other->item, other->barred | (1U << (item & 31U)));
            }
        }
    }
    slot.item = item;
}

/// Changes of item: with change held, a trigger gives its slot the next ability, or the one
/// chosen on the wheel. Returns whether a slot changed.
bool change_items(const Kit& kit, const ui::Wheel* wheel, Slots& slots, const Input& input) {
    if (!input.down(kit.change, "change")) {
        return false;
    }
    const bool open = wheel != nullptr && wheel->open;
    const std::vector<std::uint32_t> items = choices(kit);
    bool changed = false;
    for (auto& [entity, slot] : slots) {
        if (!input.pressed(slot->trigger)) {
            continue;
        }
        std::uint32_t item = next_item(kit, slot->item, slot->barred);
        if (open) {
            item = wheel->choice < items.size() ? items[wheel->choice] : none;
        }
        if (item != none && !in(slot->barred, item)) {
            give(slots, *slot, item, kit);
        }
        slot->waiting = true;
        changed = true;
    }
    return changed;
}

/// The ability two items make together, or none; with by_triggers, only the combos slots make.
std::uint32_t combined(ecs::World& world, const Kit& kit, std::uint32_t a, std::uint32_t b,
                       bool by_triggers = false) {
    std::uint32_t result = none;
    world.each<const Combo>([&](ecs::Entity, const Combo& combo) {
        const bool pair = (combo.a == a && combo.b == b) || (combo.a == b && combo.b == a);
        // Made when both parts are unlocked, or when it is itself (it alone may be used).
        const bool open =
            (in(kit.unlocked, a) && in(kit.unlocked, b)) || in(kit.unlocked, combo.result);
        if (result == none && pair && (combo.by_triggers || !by_triggers) && open) {
            result = combo.result;
        }
    });
    return result;
}

/// The time since each trigger was pressed; a slot let go stops waiting and leaves a joined use,
/// and one held while the wheel is open waits to be let go.
void follow_triggers(bool wheel_open, Slots& slots, const Input& input, float tick) {
    for (auto& [entity, slot] : slots) {
        const bool down = input.down(slot->trigger);
        slot->since = input.pressed(slot->trigger) ? 0.0F : slot->since + tick;
        if (!down) {
            slot->waiting = false;
            slot->joined = false;
        }
        if (wheel_open && down) {
            slot->waiting = true;
        }
    }
}

bool both_held(const Slot& a, const Slot& b, const Input& input) {
    return input.down(a.trigger) && input.down(b.trigger) && !a.waiting && !b.waiting;
}

/// Two slots whose triggers are pressed together (within together seconds, or at any time with
/// late) are joined when their abilities make a Combo.
void join_pairs(ecs::World& world, const Kit& kit, Slots& slots, const Input& input) {
    for (std::size_t i = 0; i < slots.size(); i += 1) {
        for (std::size_t j = i + 1; j < slots.size(); j += 1) {
            Slot& a = *slots[i].second;
            Slot& b = *slots[j].second;
            if (a.joined || b.joined || !both_held(a, b, input)) {
                continue;
            }
            const bool in_time = kit.late || std::abs(a.since - b.since) <= kit.together;
            if (in_time && combined(world, kit, a.item, b.item, true) != none) {
                a.joined = true;
                b.joined = true;
                a.partner = slots[j].first.to_link();
                b.partner = slots[i].first.to_link();
            }
        }
    }
}

/// A slot leaves a joined use: it waits until its trigger is let go.
void leave(Slot& slot, const Input& input) {
    slot.waiting = slot.waiting || slot.joined || input.down(slot.trigger);
    slot.joined = false;
    slot.partner = 0U;
}

/// A joined use ends when one of its two slots lets go: the other waits to be let go too.
void break_pairs(Slots& slots, const Input& input) {
    for (auto& [entity, slot] : slots) {
        if (!slot->joined) {
            continue;
        }
        Slot* other = slot_linked(slots, slot->partner);
        const bool kept = other != nullptr && other->joined && other->partner == entity.to_link() &&
                          both_held(*slot, *other, input);
        if (!kept) {
            leave(*slot, input);
            if (other != nullptr) {
                leave(*other, input);
            }
        }
    }
}

/// Whether a Combo could join the slot to another one.
bool could_join(ecs::World& world, const Kit& kit, const Slots& slots, const Slot& slot) {
    return std::ranges::any_of(slots, [&](const auto& entry) {
        return entry.second != &slot &&
               combined(world, kit, slot.item, entry.second->item, true) != none;
    });
}

/// Follows the triggers of the slots: who acts, alone or joined. Adds to joined the abilities
/// the joined pairs make.
void use_slots(ecs::World& world, const Kit& kit, bool wheel_open, Slots& slots, const Input& input,
               float tick, std::vector<std::uint32_t>& joined) {
    follow_triggers(wheel_open, slots, input, tick);
    join_pairs(world, kit, slots, input);
    break_pairs(slots, input);
    for (auto& [entity, slot] : slots) {
        // A slot used alone waits a moment when a Combo could join it to another one.
        const bool may_join =
            !kit.late && slot->since < kit.together && could_join(world, kit, slots, *slot);
        slot->acting = input.down(slot->trigger) && !slot->waiting && (slot->joined || !may_join);
    }
    for (std::size_t i = 0; i < slots.size(); i += 1) {
        const Slot& slot = *slots[i].second;
        const Slot* other = slot_linked(slots, slot.partner);
        const auto later = [&other](const auto& entry) { return entry.second == other; };
        if (slot.joined && other != nullptr &&
            std::find_if(slots.begin() + static_cast<std::ptrdiff_t>(i) + 1, slots.end(), later) !=
                slots.end()) {
            joined.push_back(combined(world, kit, slot.item, other->item, true));
        }
    }
}

bool wanted(const Kit& kit, const Slots& slots, const std::vector<std::uint32_t>& joined,
            std::uint32_t ability) {
    if (std::ranges::find(joined, ability) != joined.end()) {
        return true;
    }
    return in(kit.unlocked, ability) && std::ranges::any_of(slots, [ability](const auto& entry) {
               return entry.second->acting && !entry.second->joined &&
                      entry.second->item == ability;
           });
}

/// Whether an unlocked slot holds the ability.
bool held(const Kit& kit, const Slots& slots, std::uint32_t ability) {
    return in(kit.unlocked, ability) && std::ranges::any_of(slots, [ability](const auto& entry) {
               return entry.second->item == ability;
           });
}

/// What the mate of the slot that holds the ability holds: the slot it is joined with, else the
/// slot of order mate, else (for the two first slots) the other one of them. None else.
std::uint32_t partner_of(const Slots& slots, std::uint32_t ability) {
    const auto holder = std::ranges::find_if(
        slots, [ability](const auto& entry) { return entry.second->item == ability; });
    if (holder == slots.end()) {
        return none;
    }
    const Slot& slot = *holder->second;
    if (const Slot* other = slot_linked(slots, slot.partner); slot.joined && other != nullptr) {
        return other->item;
    }
    if (slot.mate != none) {
        const auto mate = std::ranges::find_if(slots, [&slot](const auto& entry) {
            return entry.second != &slot && entry.second->order == slot.mate;
        });
        return mate == slots.end() ? none : mate->second->item;
    }
    const auto place = holder - slots.begin();
    if (slots.size() < 2U || place > 1) {
        return none;
    }
    return slots[place == 0 ? 1U : 0U].second->item;
}

/// Whether an ability is wanted on: while asked, or (toggle) since a press switched it on.
bool wants(Ability& ability, bool asked, bool is_held) {
    if (!ability.toggle) {
        if (!asked) {
            ability.stopped = false;
        }
        return asked;
    }
    // A press switches it on or off; it stays so between presses, while a slot holds it.
    if (asked && !ability.asked) {
        ability.latched = !ability.latched;
        ability.stopped = false;
    }
    if (!is_held) {
        ability.latched = false;
    }
    return ability.latched;
}

/// Whether an ability that would be on is paid for: its cost to start, then its cost by second,
/// from the Reserve that serves its entity. Not paid, it stops until it is asked again.
bool paid(ecs::World& world, ecs::Entity entity, Ability& ability, bool on, float tick) {
    if (!on) {
        return false;
    }
    const bool starts = !ability.active;
    const float cost = starts ? ability.per_use : ability.per_second * tick;
    if (reserve::spend(world, ability.kind, cost, entity)) {
        if (starts) {
            ability.uses += 1U;
            ability.time = 0.0F;
        }
        return true;
    }
    if (starts) {
        ability.refused += 1U;
    }
    ability.stopped = true;
    ability.latched = false;
    return false;
}

void show(ecs::World& world, ecs::Entity entity, const Ability& ability, bool on) {
    auto* commands = world.resource<ecs::Commands>();
    const bool disabled = world.has<transform2d::Disabled>(entity);
    if (on && disabled) {
        commands->remove<transform2d::Disabled>(entity);
    } else if (!on && !disabled) {
        commands->insert(entity, transform2d::Disabled{});
    }
    const bool hidden = world.has<transform2d::Hidden>(entity);
    if (ability.hide && !on && !hidden) {
        commands->insert(entity, transform2d::Hidden{});
    } else if (hidden && (on || !ability.hide)) {
        commands->remove<transform2d::Hidden>(entity);
    }
}

void run_abilities(ecs::World& world, const Gear& gear, const std::vector<std::uint32_t>& joined,
                   float tick) {
    const Kit& kit = *gear.kit;
    for (const auto& [entity, ability] : gear.abilities) {
        ability->with = partner_of(gear.slots, ability->item);
        const bool asked = wanted(kit, gear.slots, joined, ability->item);
        const bool want = wants(*ability, asked, held(kit, gear.slots, ability->item));
        ability->asked = asked;
        const bool on = paid(world, entity, *ability, want && !ability->stopped, tick);
        ability->time = on ? ability->time + (ability->active ? tick : 0.0F) : 0.0F;
        ability->active = on;
        show(world, entity, *ability, on);
    }
}

/// The two slots of a Shortcut (its first_slot and second_slot among the Kit's, by order); none
/// when the Kit does not have them.
std::pair<Slot*, Slot*> slots_of(const Shortcut& cut, const Slots& slots) {
    if (cut.first_slot >= slots.size() || cut.second_slot >= slots.size() ||
        cut.first_slot == cut.second_slot) {
        return {nullptr, nullptr};
    }
    return {slots[cut.first_slot].second, slots[cut.second_slot].second};
}

/// Puts a Shortcut's abilities in its slots, or gives the slots back what they held.
void engage(Shortcut& cut, Slot& first, Slot& second, bool on, const Input& input) {
    if (on) {
        cut.held_first = first.item;
        cut.held_second = second.item;
        first.item = cut.first;
        second.item = cut.second;
        cut.engaged = true;
        return;
    }
    first.item = cut.held_first;
    second.item = cut.held_second;
    cut.engaged = false;
    for (Slot* slot : {&first, &second}) {
        slot->waiting = input.down(slot->trigger);
        slot->joined = false;
        slot->acting = false;
        slot->partner = 0U;
    }
}

/// A held Shortcut puts its abilities in its two slots and uses them together; let go, the slots
/// get back what they held. Adds to joined the ability it makes, and returns the slots that no
/// engaged Shortcut holds.
Slots shortcut(ecs::World& world, Gear& gear, const Input& input,
               std::vector<std::uint32_t>& joined) {
    std::pair<Slot*, Slot*> taken{nullptr, nullptr};
    for (Shortcut* cut : gear.shortcuts) {
        const auto [first, second] = slots_of(*cut, gear.slots);
        if (first == nullptr) {
            continue;
        }
        const bool held = input.down(cut->action);
        if (held != cut->engaged && (!held || taken.first == nullptr)) {
            engage(*cut, *first, *second, held, input);
        }
        if (!cut->engaged) {
            continue;
        }
        taken = {first, second};
        const std::uint32_t made = combined(world, *gear.kit, cut->first, cut->second);
        if (made != none) {
            joined.push_back(made);
        }
        first->partner = 0U;
        second->partner = 0U;
        for (Slot* slot : {first, second}) {
            slot->acting = true;
            slot->joined = true;
        }
    }
    Slots rest;
    for (const auto& entry : gear.slots) {
        if (entry.second != taken.first && entry.second != taken.second) {
            rest.push_back(entry);
        }
    }
    return rest;
}

void run_gear(ecs::World& world, Gear& gear, const Input& input) {
    Kit& kit = *gear.kit;
    // The wheel of the Kit, if it has one: its choices are the abilities that may be held.
    auto* wheel = world.get<ui::Wheel>(gear.holder);
    if (wheel != nullptr) {
        wheel->count = static_cast<std::uint32_t>(choices(kit).size());
    }
    // Input timings count real game time, not the slowed one of a wheel.
    const float real_tick = world.resource<app::Time>()->fixed_delta;
    std::vector<std::uint32_t> joined;
    Slots rest = shortcut(world, gear, input, joined);
    if (rest.size() == gear.slots.size()) {
        const bool changed = change_items(kit, wheel, gear.slots, input);
        if (changed && wheel != nullptr) {
            wheel->blocked = true; // an ability changed with a trigger: no wheel during this hold
        }
    }
    use_slots(world, kit, wheel != nullptr && wheel->open, rest, input, real_tick, joined);
    const float tick = real_tick * world.resource<transform2d::Params>()->speed_scale;
    run_abilities(world, gear, joined, tick);
    kit.held = 0U;
    for (const auto& [entity, slot] : gear.slots) {
        if (slot->item < 32U) {
            kit.held |= 1U << slot->item;
        }
    }
}

} // namespace

void select(ecs::World& world) {
    const auto* actions = world.resource<app::Actions>();
    if (actions == nullptr) {
        return;
    }
    const Input input{actions, world.resource<app::ActionNames>()};
    std::vector<Gear> gears = gather(world);
    for (Gear& gear : gears) {
        run_gear(world, gear, input);
    }
}

} // namespace ge::mod::loadout
