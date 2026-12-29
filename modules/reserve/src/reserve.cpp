#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/spawn.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/reserve/stock.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <optional>
#include <utility>
#include <vector>

namespace ge::mod::reserve {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

/// The number a field of the game names, on this entity; nothing when it has no such field.
std::optional<float> number_of(const ecs::World& world, ecs::Entity entity,
                               const app::FieldTable* table, std::uint32_t field) {
    if (table == nullptr || field >= table->entries.size()) {
        return std::nullopt;
    }
    const app::FieldEntry& entry = table->entries[field];
    if (entry.component == nullptr || entry.component->read == nullptr) {
        return std::nullopt;
    }
    const auto value = entry.component->read(world, entity, entry.field);
    return value ? std::optional<float>(app::scalar_as<float>(*value)) : std::nullopt;
}

void press(ecs::World& world, std::uint32_t action) {
    auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    if (actions != nullptr && names != nullptr && action < names->names.size()) {
        actions->raise(names->names[action]);
    }
}

bool pressed(const ecs::World& world, std::uint32_t action) {
    const auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    return actions != nullptr && names != nullptr && action < names->names.size() &&
           actions->pressed(names->names[action]);
}

/// What one more costs, once count are bought: growth times more each time, in whole steps.
float cost_of(const Purchase& offer) {
    const float raw = offer.price * math::pow(offer.growth, static_cast<float>(offer.count));
    return offer.step > 0.0F ? std::round(raw / offer.step) * offer.step : raw;
}

/// What a Purchase shows: its cost, and whether it can be made now.
void show(ecs::World& world, ecs::Entity entity, Purchase& offer) {
    offer.sold_out = offer.limit > 0U && offer.count >= offer.limit;
    offer.cost = offer.sold_out ? 0.0F : cost_of(offer);
    offer.affordable = !offer.sold_out && can_spend(world, offer.kind, offer.cost, entity);
}

/// Moves one tick of a Transfer: no more than there is, nor than there is room for.
void transfer(ecs::World& world, ecs::Entity entity, Transfer& move, float tick) {
    const Reserve* from = stock_of(world, move.from, entity);
    const Reserve* to = stock_of(world, move.to, entity);
    if (from == nullptr || to == nullptr) {
        return;
    }
    float amount = std::max(from->amount - from->floor, 0.0F);
    if (move.per_second > 0.0F) {
        amount = std::min(amount, move.per_second * tick);
    }
    if (move.ratio > 0.0F) {
        amount = std::min(amount, room_of(world, move.to, entity) / move.ratio);
    }
    const float taken = drain(world, move.from, amount, entity);
    give(world, move.to, taken * move.ratio, entity);
    move.moved += taken;
}

/// The Reserves of an entity: the one on it, and those on the entities that belong to it.
std::vector<detail::Found> held_by(ecs::World& world, ecs::Entity holder) {
    std::vector<detail::Found> held;
    world.each<Reserve>([&](ecs::Entity entity, Reserve& stock) {
        if (entity == holder || detail::owner_of(world, entity) == holder) {
            held.push_back({entity, &stock});
        }
    });
    return held;
}

/// Moves what there is above the floor of from into to, at most `most` (0: all), as far as to has
/// room; returns how much. (Not a gift: what comes back from a Stash was not gathered, `gained`
/// stays as it is.)
float move_stock(ecs::World& world, detail::Found from, detail::Found to, float most) {
    float there = std::max(from.stock->amount - from.stock->floor, 0.0F);
    if (most > 0.0F) {
        there = std::min(there, most);
    }
    const float amount = std::min(there, room_in(world, to.entity, *to.stock));
    if (amount < std::min(there, std::max(to.stock->max - to.stock->amount, 0.0F))) {
        refuse(world, to.entity);
    }
    from.stock->amount -= amount;
    to.stock->amount += amount;
    return amount;
}

void stow_one(ecs::World& world, ecs::Entity entity, Stash& stash) {
    const ecs::Entity store = stash.store == none ? entity : tag::find(world, stash.store);
    if (store.is_null()) {
        stash.held = 0.0F;
        return;
    }
    const std::vector<detail::Found> held = held_by(world, store);
    const ecs::Entity carrier =
        stash.carrier == none ? detail::owner_of(world, entity) : tag::find(world, stash.carrier);
    const bool put = pressed(world, stash.put);
    const bool take = pressed(world, stash.take);
    float moved_in = 0.0F;
    float moved_out = 0.0F;
    for (const detail::Found mine : held) {
        const bool meant = stash.kind == none || mine.stock->kind == stash.kind;
        const detail::Found theirs = detail::find_stock(world, mine.stock->kind, carrier);
        if (!meant || theirs.stock == nullptr || theirs.stock == mine.stock) {
            continue;
        }
        if (put) {
            moved_in += move_stock(world, theirs, mine, stash.put_amount);
        } else if (take) {
            moved_out += move_stock(world, mine, theirs, stash.take_amount);
        }
    }
    stash.held = 0.0F;
    for (const detail::Found mine : held) {
        stash.held += mine.stock->amount;
    }
    if (moved_in > 0.0F) {
        press(world, stash.put_action);
    }
    if (moved_out > 0.0F) {
        press(world, stash.take_action);
    }
}

/// Takes back what was written into the stocks of a carrier past what its Load allows.
void cut_excess(const std::vector<detail::Found>& held, Load& load) {
    float excess = -load.max;
    for (const detail::Found one : held) {
        excess += one.stock->amount * one.stock->unit_weight;
    }
    for (const detail::Found one : held) {
        Reserve& stock = *one.stock;
        const float added = stock.amount - stock.weighed;
        if (excess <= 1e-4F || added <= 0.0F || stock.unit_weight <= 0.0F) {
            continue;
        }
        float cut = excess / stock.unit_weight;
        if (load.step > 0.0F) {
            cut = std::ceil((cut / load.step) - 1e-4F) * load.step;
        }
        cut = std::min(cut, added);
        stock.amount -= cut;
        stock.fill = stock.max > 0.0F ? stock.amount / stock.max : 0.0F;
        excess -= cut * stock.unit_weight;
        load.refused = true;
    }
}

void weigh_one(ecs::World& world, ecs::Entity carrier, Load& load) {
    const std::vector<detail::Found> held = held_by(world, carrier);
    cut_excess(held, load);
    load.weight = 0.0F;
    float lightest = 0.0F;
    for (const detail::Found one : held) {
        Reserve& stock = *one.stock;
        stock.weighed = stock.amount;
        load.weight += stock.amount * stock.unit_weight;
        if (stock.unit_weight > 0.0F && (lightest <= 0.0F || stock.unit_weight < lightest)) {
            lightest = stock.unit_weight;
        }
    }
    load.free = std::max(load.max - load.weight, 0.0F);
    load.full = load.free < std::max(lightest * std::max(load.step, 0.0F), 1e-4F);
    if (load.refused) {
        load.refused = false;
        press(world, load.refused_action);
    }
}

/// Wears the unit in use of a Wear by one press; takes it away once worn out.
void wear_one(ecs::World& world, ecs::Entity entity, Wear& worn) {
    Reserve* stock = stock_of(world, worn.kind, entity);
    const bool any = stock == nullptr || stock->amount >= 1.0F - 1e-4F;
    if (any && !world.has<transform2d::Disabled>(entity) && pressed(world, worn.action)) {
        worn.used += std::max(worn.per, 0.0F);
        if (worn.uses > 0.0F && worn.used >= worn.uses - 1e-4F) {
            worn.used = 0.0F;
            if (stock != nullptr) {
                stock->amount = std::max(stock->amount - 1.0F, 0.0F);
            }
            press(world, worn.broken_action);
        }
    }
    const bool left_some = stock == nullptr || stock->amount >= 1.0F - 1e-4F;
    worn.left = 0.0F;
    if (left_some) {
        worn.left =
            worn.uses > 0.0F ? std::clamp(1.0F - (worn.used / worn.uses), 0.0F, 1.0F) : 1.0F;
    }
}

/// How many things one press of a Drop may make.
constexpr float most_things = 64.0F;

/// What a press of a Drop makes: so many things, of so many units each.
struct Lots {
    int things = 0;
    float units = 0.0F;
};

/// What of `there` leaves the stock: one lot, or everything in whole lots (with a field of the
/// thing to say how much it holds, a smaller one, or one thing for all).
Lots lots_of(const Drop& drop, float there, bool all) {
    const float lot = drop.lot > 0.0F ? drop.lot : 1.0F;
    if (drop.field != none) {
        const float units = all ? there : std::min(there, lot);
        return units > 1e-4F ? Lots{1, units} : Lots{};
    }
    const float whole = std::floor((there / lot) + 1e-4F);
    const float things = std::min(whole, all ? most_things : 1.0F);
    return {static_cast<int>(things), lot};
}

/// Puts down what a press of this Drop asks for; false when nothing could be.
bool put_down_one(ecs::World& world, ecs::Entity entity, const Drop& drop, bool all) {
    auto* requests = world.resource<app::SpawnRequests>();
    const ecs::Entity who = drop.carrier == none ? entity : tag::find(world, drop.carrier);
    const ecs::Entity from = drop.from == none ? ecs::Entity{} : tag::find(world, drop.from);
    if (requests == nullptr || drop.prefab == none || who.is_null() ||
        (drop.from != none && from.is_null())) {
        return false; // nowhere to put it: it stays
    }
    Reserve* stock = stock_of(world, drop.kind, who);
    if (stock == nullptr) {
        return false;
    }
    const Lots lots = lots_of(drop, std::max(stock->amount - stock->floor, 0.0F), all);
    const auto* at = from.is_null() ? nullptr : world.get<transform2d::Position>(from);
    for (int made = 0; made < lots.things; made += 1) {
        std::vector<std::pair<std::uint32_t, double>> fields;
        if (drop.field != none) {
            fields.emplace_back(drop.field, static_cast<double>(lots.units));
        }
        const bool heap = drop.pile != none && drop.field != none &&
                          lots.units > (drop.lot > 0.0F ? drop.lot : 1.0F) + 1e-4F;
        requests->spawn_with(heap ? drop.pile : drop.prefab, at == nullptr ? 0.0F : at->x,
                             at == nullptr ? 0.0F : at->y, std::move(fields));
        stock->amount = std::max(stock->amount - lots.units, 0.0F);
    }
    stock->fill = stock->max > 0.0F ? stock->amount / stock->max : 0.0F;
    return lots.things > 0;
}

} // namespace

void put_down(ecs::World& world) {
    // (stock_of goes through the Reserves: the Drops are listed first.)
    std::vector<ecs::Entity> drops;
    world.each<const Drop>([&drops](ecs::Entity entity, const Drop&) { drops.push_back(entity); });
    for (const ecs::Entity entity : drops) {
        const Drop drop = *world.get<Drop>(entity);
        const bool all = pressed(world, drop.all_action);
        if (world.has<transform2d::Disabled>(entity) || (!all && !pressed(world, drop.action))) {
            continue;
        }
        press(world,
              put_down_one(world, entity, drop, all) ? drop.done_action : drop.refused_action);
    }
}

void weigh(ecs::World& world) {
    // (held_by goes through the Reserves: the Loads are listed first.)
    std::vector<ecs::Entity> carriers;
    world.each<const Load>(
        [&carriers](ecs::Entity entity, const Load&) { carriers.push_back(entity); });
    for (const ecs::Entity entity : carriers) {
        weigh_one(world, entity, *world.get<Load>(entity));
    }
}

void wear(ecs::World& world) {
    // (stock_of goes through the Reserves: the Wears are listed first.)
    std::vector<ecs::Entity> worn;
    world.each<const Wear>([&worn](ecs::Entity entity, const Wear&) { worn.push_back(entity); });
    for (const ecs::Entity entity : worn) {
        wear_one(world, entity, *world.get<Wear>(entity));
    }
}

void stow(ecs::World& world) {
    // (held_by and stock_of go through the Reserves: the Stashes are listed first.)
    std::vector<ecs::Entity> stashes;
    world.each<const Stash>(
        [&stashes](ecs::Entity entity, const Stash&) { stashes.push_back(entity); });
    for (const ecs::Entity entity : stashes) {
        if (!world.has<transform2d::Disabled>(entity)) {
            stow_one(world, entity, *world.get<Stash>(entity));
        }
    }
}

void trade(ecs::World& world) {
    const float tick = world.resource<app::Time>()->fixed_delta *
                       world.resource<transform2d::Params>()->speed_scale;
    world.each<Transfer>([&](ecs::Entity entity, Transfer& move) {
        if (!world.has<transform2d::Disabled>(entity)) {
            transfer(world, entity, move, tick);
        }
    });
    world.each<Purchase>([&](ecs::Entity entity, Purchase& offer) {
        show(world, entity, offer);
        if (!pressed(world, offer.action) || world.has<transform2d::Disabled>(entity)) {
            return;
        }
        if (!offer.affordable || !spend(world, offer.kind, offer.cost, entity)) {
            press(world, offer.refused_action);
            return;
        }
        offer.count += 1U;
        press(world, offer.done_action);
        show(world, entity, offer);
    });
}

void flow(ecs::World& world) {
    const float tick = world.resource<app::Time>()->fixed_delta *
                       world.resource<transform2d::Params>()->speed_scale;
    const auto* table = world.resource<app::FieldTable>();
    world.each<const Gain>([&](ecs::Entity entity, const Gain& gain) {
        const std::optional<float> count = number_of(world, entity, table, gain.field);
        if (count) {
            give(world, gain.kind, std::abs(*count) * gain.per_unit, entity);
        }
    });
    world.each<const Drain>([&](ecs::Entity entity, const Drain& use) {
        if (world.has<transform2d::Disabled>(entity)) {
            return;
        }
        const float units = std::abs(number_of(world, entity, table, use.field).value_or(0.0F));
        drain(world, use.kind, (use.per_second + units * use.per_unit) * tick, entity);
    });
    world.each<Reserve>([&](ecs::Entity entity, Reserve& stock) {
        const bool had_some = stock.fill > 0.0F;
        if (!world.has<transform2d::Disabled>(entity)) {
            const float lowest = std::min(stock.floor, stock.amount);
            stock.amount = std::max(stock.amount - stock.drain * tick, lowest);
        }
        stock.amount = std::clamp(stock.amount, 0.0F, std::max(stock.max, 0.0F));
        stock.fill = stock.max > 0.0F ? stock.amount / stock.max : 0.0F;
        if (had_some && stock.amount <= 0.0F) {
            press(world, stock.empty_action);
        }
    });
}

void climb(ecs::World& world) {
    // (stock_of goes through the Reserves: the Ladders are listed first.)
    std::vector<ecs::Entity> ladders;
    world.each<const Ladder>(
        [&ladders](ecs::Entity entity, const Ladder&) { ladders.push_back(entity); });
    for (const ecs::Entity entity : ladders) {
        Ladder& ladder = *world.get<Ladder>(entity);
        Reserve* stock = stock_of(world, ladder.kind, entity);
        if (stock == nullptr || stock->max <= 0.0F) {
            continue;
        }
        const auto gained = static_cast<double>(stock->gained);
        const bool filled = stock->amount >= stock->max;
        if (!filled) {
            ladder.paid = gained - static_cast<double>(stock->amount);
        }
        if (ladder.rest > 0U) {
            --ladder.rest;
            continue;
        }
        if (!filled) {
            continue;
        }
        // What was given past the max is in `gained`: it counts for the steps that follow.
        const auto full = static_cast<double>(stock->max);
        const double over = std::max(gained - ladder.paid - full, 0.0);
        ladder.paid += full;
        stock->max = std::max(stock->max * (1.0F + ladder.grow) + ladder.add, 1e-3F);
        stock->amount = std::min(static_cast<float>(over), stock->max);
        stock->fill = stock->amount / stock->max;
        ++ladder.step;
        ladder.rest = ladder.wait;
        press(world, ladder.action);
    }
}

} // namespace ge::mod::reserve
