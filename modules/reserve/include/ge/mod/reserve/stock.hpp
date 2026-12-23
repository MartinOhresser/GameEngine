#pragma once

// Spending from and giving to the reserves of a game. Header only, so that a module that depends
// on reserve (an ability that costs, a gatherer that gives) uses it without a call into another
// module.
//
// Each function takes the entity that spends or gathers (by). The Reserve it uses is the one of
// that entity: on the entity itself, or on an entity that belongs to it (transform2d.Owner), and
// failing that the one of the entity it belongs to, and so on up the line of owners. When none of
// them has a Reserve of the kind (or by is the null entity), the oldest Reserve of the kind is
// used: a game with one stock of each kind shares it with everyone. The Reserves of a Stash are
// left out of all this: they serve no one until they are taken back.

#include "ge/ecs/world.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>

namespace ge::mod::reserve {

namespace detail {

/// How far up a line of owners a Reserve is looked for (a loop of owners stops there too).
inline constexpr std::size_t most_owners = 8;

/// The entity a link names, when it is alive; the null entity else.
[[nodiscard]] inline ecs::Entity owner_of(const ecs::World& world, ecs::Entity entity) {
    const auto* owner = world.get<transform2d::Owner>(entity);
    if (owner == nullptr) {
        return ecs::Entity{};
    }
    const ecs::Entity found = ecs::Entity::from_link(owner->entity);
    return world.is_alive(found) ? found : ecs::Entity{};
}

} // namespace detail

/// The Reserve of a kind that serves by (see above); null when the game keeps none of that kind.
[[nodiscard]] inline Reserve* stock_of(ecs::World& world, std::uint32_t kind,
                                       ecs::Entity by = ecs::Entity{}) {
    std::array<ecs::Entity, detail::most_owners> line{};
    std::size_t length = 0;
    for (ecs::Entity at = by; !at.is_null() && length < line.size();
         at = detail::owner_of(world, at)) {
        line.at(length) = at;
        length += 1;
    }
    Reserve* found = nullptr;
    std::size_t rank = line.size(); // the oldest of the kind, when no one of the line holds one
    world.each<Reserve>([&](ecs::Entity entity, Reserve& stock) {
        if (stock.kind != kind) {
            return;
        }
        const ecs::Entity owner = detail::owner_of(world, entity);
        std::size_t level = line.size();
        for (std::size_t i = 0; i < length && level == line.size(); i += 1) {
            if (line.at(i) == entity || line.at(i) == owner) {
                level = i;
            }
        }
        if (level == line.size() && (world.has<Stash>(entity) || world.has<Stash>(owner))) {
            return; // what is stashed serves nobody else
        }
        if (found == nullptr || level < rank) {
            found = &stock;
            rank = level;
        }
    });
    return found;
}

/// Whether amount can be taken from the Reserve without going below its floor. A kind with no
/// Reserve costs nothing, so a game that does not count it lets everything through.
[[nodiscard]] inline bool can_spend(ecs::World& world, std::uint32_t kind, float amount,
                                    ecs::Entity by = ecs::Entity{}) {
    const Reserve* stock = stock_of(world, kind, by);
    return stock == nullptr || amount <= 0.0F || stock->amount - amount >= stock->floor;
}

/// Takes amount from the Reserve if it can (see can_spend); returns whether it did.
inline bool spend(ecs::World& world, std::uint32_t kind, float amount,
                  ecs::Entity by = ecs::Entity{}) {
    Reserve* stock = stock_of(world, kind, by);
    if (stock == nullptr || amount <= 0.0F) {
        return true;
    }
    if (stock->amount - amount < stock->floor) {
        return false;
    }
    stock->amount -= amount;
    return true;
}

/// Takes up to amount, never below the floor; returns what was taken.
inline float drain(ecs::World& world, std::uint32_t kind, float amount,
                   ecs::Entity by = ecs::Entity{}) {
    Reserve* stock = stock_of(world, kind, by);
    if (stock == nullptr || amount <= 0.0F) {
        return 0.0F;
    }
    const float taken = std::clamp(stock->amount - stock->floor, 0.0F, amount);
    stock->amount -= taken;
    return taken;
}

/// Gives amount to the Reserve, up to its max; returns what it took in.
inline float give(ecs::World& world, std::uint32_t kind, float amount,
                  ecs::Entity by = ecs::Entity{}) {
    Reserve* stock = stock_of(world, kind, by);
    if (stock == nullptr || amount <= 0.0F) {
        return 0.0F;
    }
    const float taken = std::clamp(stock->max - stock->amount, 0.0F, amount);
    stock->amount += taken;
    stock->gained += amount; // all it was given, even what did not fit
    return taken;
}

} // namespace ge::mod::reserve
