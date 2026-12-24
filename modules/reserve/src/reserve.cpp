#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/reserve/stock.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <optional>
#include <vector>

namespace ge::mod::reserve {

namespace {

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
        amount = std::min(amount, std::max(to->max - to->amount, 0.0F) / move.ratio);
    }
    const float taken = drain(world, move.from, amount, entity);
    give(world, move.to, taken * move.ratio, entity);
    move.moved += taken;
}

/// The Reserves of a Stash: the one on it, and those on the entities that belong to it.
std::vector<Reserve*> held_by(ecs::World& world, ecs::Entity stash) {
    std::vector<Reserve*> held;
    world.each<Reserve>([&](ecs::Entity entity, Reserve& stock) {
        if (entity == stash || detail::owner_of(world, entity) == stash) {
            held.push_back(&stock);
        }
    });
    return held;
}

/// Moves what there is above the floor of from into to, as far as it has room; returns how much.
/// (Not a gift: what comes back from a Stash was not gathered, `gained` stays as it is.)
float move_stock(Reserve& from, Reserve& to) {
    const float amount = std::max(std::min(from.amount - from.floor, to.max - to.amount), 0.0F);
    from.amount -= amount;
    to.amount += amount;
    return amount;
}

void stow_one(ecs::World& world, ecs::Entity entity, Stash& stash) {
    const std::vector<Reserve*> held = held_by(world, entity);
    const ecs::Entity owner = detail::owner_of(world, entity);
    const bool put = pressed(world, stash.put);
    const bool take = pressed(world, stash.take);
    float moved_in = 0.0F;
    float moved_out = 0.0F;
    for (Reserve* mine : held) {
        Reserve* theirs = stock_of(world, mine->kind, owner);
        if (theirs == nullptr || theirs == mine) {
            continue;
        }
        if (put) {
            moved_in += move_stock(*theirs, *mine);
        } else if (take) {
            moved_out += move_stock(*mine, *theirs);
        }
    }
    stash.held = 0.0F;
    for (const Reserve* mine : held) {
        stash.held += mine->amount;
    }
    if (moved_in > 0.0F) {
        press(world, stash.put_action);
    }
    if (moved_out > 0.0F) {
        press(world, stash.take_action);
    }
}

} // namespace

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
