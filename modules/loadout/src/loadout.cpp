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
#include <cstdint>
#include <string_view>
#include <vector>

namespace ge::mod::loadout {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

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

bool in(std::uint32_t set, std::uint32_t item) {
    return item < 32U && ((set >> item) & 1U) != 0U;
}

/// The powers a hand may hold, in the order of the list.
std::vector<std::uint32_t> choices(const Kit& kit) {
    std::vector<std::uint32_t> items;
    for (std::uint32_t item = 0; item < 32U; item += 1) {
        if (in(kit.unlocked | kit.offered, item)) {
            items.push_back(item);
        }
    }
    return items;
}

/// The hands, by slot (then by age).
std::vector<std::pair<ecs::Entity, Slot*>> hands_of(ecs::World& world) {
    std::vector<std::pair<ecs::Entity, Slot*>> hands;
    world.each<Slot>(
        [&hands](ecs::Entity entity, Slot& hand) { hands.emplace_back(entity, &hand); });
    std::ranges::stable_sort(
        hands, [](const auto& a, const auto& b) { return a.second->order < b.second->order; });
    return hands;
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

/// Gives a hand an item, swapping with whichever other hand held it.
void give(std::vector<std::pair<ecs::Entity, Slot*>>& hands, Slot& hand, std::uint32_t item,
          const Kit& kit) {
    for (auto& [entity, other] : hands) {
        if (other != &hand && other->item == item) {
            other->item = hand.item;
            if (in(other->barred, other->item)) {
                // (It may not hold that one: the next one it may, but not the one just given.)
                other->item = next_item(kit, other->item, other->barred | (1U << (item & 31U)));
            }
        }
    }
    hand.item = item;
}

/// Changes of power: with change held, a trigger gives its hand the next power, or the one
/// chosen on the wheel. Returns whether a hand changed.
bool change_powers(const Kit& kit, const ui::Wheel* wheel,
                   std::vector<std::pair<ecs::Entity, Slot*>>& hands, const Input& input) {
    if (!input.down(kit.change, "change")) {
        return false;
    }
    const bool open = wheel != nullptr && wheel->open;
    const std::vector<std::uint32_t> items = choices(kit);
    bool changed = false;
    for (auto& [entity, hand] : hands) {
        if (!input.pressed(hand->trigger)) {
            continue;
        }
        std::uint32_t item = next_item(kit, hand->item, hand->barred);
        if (open) {
            item = wheel->choice < items.size() ? items[wheel->choice] : none;
        }
        if (item != none && !in(hand->barred, item)) {
            give(hands, *hand, item, kit);
        }
        hand->waiting = true;
        changed = true;
    }
    return changed;
}

/// The power two items make together, or none; with by_hands, only the combos hands make.
std::uint32_t combined(ecs::World& world, const Kit& kit, std::uint32_t a, std::uint32_t b,
                       bool by_hands = false) {
    std::uint32_t result = none;
    world.each<const Combo>([&](ecs::Entity, const Combo& combo) {
        const bool pair = (combo.a == a && combo.b == b) || (combo.a == b && combo.b == a);
        // Made when both parts are unlocked, or when it is itself (it alone may be used).
        const bool open =
            (in(kit.unlocked, a) && in(kit.unlocked, b)) || in(kit.unlocked, combo.result);
        if (result == none && pair && (combo.by_hands || !by_hands) && open) {
            result = combo.result;
        }
    });
    return result;
}

/// Follows the triggers of the hands: who acts, alone or joined. Returns the power the two first
/// hands make together, or none.
/// The time since each trigger was pressed; a hand let go stops waiting and leaves a joined use,
/// and one held while the wheel is open waits to be let go.
void follow_triggers(bool wheel_open, std::vector<std::pair<ecs::Entity, Slot*>>& hands,
                     const Input& input, float tick) {
    for (auto& [entity, hand] : hands) {
        const bool down = input.down(hand->trigger);
        hand->since = input.pressed(hand->trigger) ? 0.0F : hand->since + tick;
        if (!down) {
            hand->waiting = false;
            hand->joined = false;
        }
        if (wheel_open && down) {
            hand->waiting = true;
        }
    }
}

std::uint32_t use_hands(ecs::World& world, const Kit& kit, bool wheel_open,
                        std::vector<std::pair<ecs::Entity, Slot*>>& hands, const Input& input,
                        float tick) {
    follow_triggers(wheel_open, hands, input, tick);
    if (hands.size() < 2U) {
        for (auto& [entity, hand] : hands) {
            hand->acting = input.down(hand->trigger) && !hand->waiting;
        }
        return none;
    }
    Slot& first = *hands[0].second;
    Slot& second = *hands[1].second;
    const std::uint32_t pair = combined(world, kit, first.item, second.item, true);
    const bool both = input.down(first.trigger) && input.down(second.trigger) && !first.waiting &&
                      !second.waiting;
    if (pair != none && both && !first.joined &&
        (kit.late || std::abs(first.since - second.since) <= kit.together)) {
        first.joined = true;
        second.joined = true;
    }
    if (first.joined != second.joined || (first.joined && !both)) {
        // One hand let go of a joined use: the other waits to be let go too.
        for (Slot* hand : {&first, &second}) {
            hand->waiting = hand->waiting || hand->joined || input.down(hand->trigger);
            hand->joined = false;
        }
    }
    for (auto& [entity, hand] : hands) {
        const bool may_join = pair != none && !kit.late && hand->since < kit.together;
        hand->acting = input.down(hand->trigger) && !hand->waiting && (hand->joined || !may_join);
    }
    return first.joined ? pair : none;
}

bool wanted(const Kit& kit, const std::vector<std::pair<ecs::Entity, Slot*>>& hands,
            std::uint32_t joined, std::uint32_t power) {
    if (joined != none) {
        return joined == power;
    }
    return in(kit.unlocked, power) && std::ranges::any_of(hands, [power](const auto& entry) {
               return entry.second->acting && !entry.second->joined && entry.second->item == power;
           });
}

/// Whether an unlocked slot holds the power.
bool held(const Kit& kit, const std::vector<std::pair<ecs::Entity, Slot*>>& hands,
          std::uint32_t power) {
    return in(kit.unlocked, power) && std::ranges::any_of(hands, [power](const auto& entry) {
               return entry.second->item == power;
           });
}

/// What the other of the two first slots holds while one of them holds the power (none else).
std::uint32_t partner_of(const std::vector<std::pair<ecs::Entity, Slot*>>& hands,
                         std::uint32_t power) {
    if (hands.size() < 2U) {
        return none;
    }
    if (hands[0].second->item == power) {
        return hands[1].second->item;
    }
    return hands[1].second->item == power ? hands[0].second->item : none;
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

/// Whether an ability that would be on is paid for: its cost to start, then its cost by second.
/// Not paid, it stops until it is asked again.
bool paid(ecs::World& world, Ability& ability, bool on, float tick) {
    if (!on) {
        return false;
    }
    const bool starts = !ability.active;
    if (reserve::spend(world, ability.kind, starts ? ability.per_use : ability.per_second * tick)) {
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

void run_abilities(ecs::World& world, const Kit& kit,
                   const std::vector<std::pair<ecs::Entity, Slot*>>& hands, std::uint32_t joined,
                   float tick) {
    auto* commands = world.resource<ecs::Commands>();
    world.each<Ability>([&](ecs::Entity entity, Ability& ability) {
        ability.with = partner_of(hands, ability.item);
        const bool asked = wanted(kit, hands, joined, ability.item);
        const bool want = wants(ability, asked, held(kit, hands, ability.item));
        ability.asked = asked;
        const bool on = paid(world, ability, want && !ability.stopped, tick);
        ability.time = on ? ability.time + (ability.active ? tick : 0.0F) : 0.0F;
        ability.active = on;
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
    });
}

/// A held Shortcut puts its powers in the two first hands and uses them together; let go, the
/// hands get back what they held. Returns whether a Shortcut is engaged, and the power it makes.
bool shortcut(ecs::World& world, const Kit& kit, std::vector<std::pair<ecs::Entity, Slot*>>& hands,
              const Input& input, std::uint32_t& joined) {
    if (hands.size() < 2U) {
        return false;
    }
    Slot& first = *hands[0].second;
    Slot& second = *hands[1].second;
    bool engaged = false;
    world.each<Shortcut>([&](ecs::Entity, Shortcut& cut) {
        const bool held = input.down(cut.action);
        if (held && !cut.engaged && !engaged) {
            cut.held_first = first.item;
            cut.held_second = second.item;
            first.item = cut.first;
            second.item = cut.second;
            cut.engaged = true;
        } else if (!held && cut.engaged) {
            first.item = cut.held_first;
            second.item = cut.held_second;
            cut.engaged = false;
            for (Slot* hand : {&first, &second}) {
                hand->waiting = input.down(hand->trigger);
                hand->joined = false;
                hand->acting = false;
            }
        }
        if (cut.engaged) {
            engaged = true;
            joined = combined(world, kit, cut.first, cut.second);
            for (Slot* hand : {&first, &second}) {
                hand->acting = true;
                hand->joined = true;
            }
        }
    });
    return engaged;
}

} // namespace

void select(ecs::World& world) {
    const auto* actions = world.resource<app::Actions>();
    if (actions == nullptr) {
        return;
    }
    const Input input{actions, world.resource<app::ActionNames>()};
    Kit* kit = nullptr;
    ecs::Entity holder;
    world.each<Kit>([&](ecs::Entity entity, Kit& found) {
        if (kit == nullptr) {
            kit = &found;
            holder = entity;
        }
    });
    if (kit == nullptr) {
        return;
    }
    // The wheel of the Kit, if it has one: its choices are the abilities that may be held.
    auto* wheel = world.get<ui::Wheel>(holder);
    if (wheel != nullptr) {
        wheel->count = static_cast<std::uint32_t>(choices(*kit).size());
    }
    // Input timings count real game time, not the slowed one of a wheel.
    const float real_tick = world.resource<app::Time>()->fixed_delta;
    std::vector<std::pair<ecs::Entity, Slot*>> hands = hands_of(world);
    std::uint32_t joined = none;
    if (!shortcut(world, *kit, hands, input, joined)) {
        const bool changed = change_powers(*kit, wheel, hands, input);
        if (changed && wheel != nullptr) {
            wheel->blocked = true; // an ability changed with a trigger: no wheel during this hold
        }
        joined = use_hands(world, *kit, wheel != nullptr && wheel->open, hands, input, real_tick);
    }
    const float tick = real_tick * world.resource<transform2d::Params>()->speed_scale;
    run_abilities(world, *kit, hands, joined, tick);
    kit->held = 0U;
    for (const auto& [entity, hand] : hands) {
        if (hand->item < 32U) {
            kit->held |= 1U << hand->item;
        }
    }
}

} // namespace ge::mod::loadout
