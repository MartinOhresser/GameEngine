#include "ge/app/time.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/pickup/pickup.gen.hpp"
#include "ge/mod/reserve/stock.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cstdint>
#include <vector>

namespace ge::mod::pickup {

namespace {

struct Candidate {
    ecs::Entity entity;
    float x = 0.0F;
    float y = 0.0F;
    float radius = 0.0F;
    std::uint32_t kind = 0;
    float value = 0.0F;
    float rate = 0.0F;
    /// Who touches it this tick (none: nobody).
    ecs::Entity by;
};

bool touching(float dx, float dy, float reach) {
    return dx * dx + dy * dy <= reach * reach;
}

/// What a touched Pickup gives this tick, and whether it is all taken (then gone).
struct Taken {
    float given = 0.0F;
    bool emptied = false;
};

Taken take(ecs::World& world, const Candidate& pickup, float step) {
    if (pickup.rate <= 0.0F) {
        return Taken{pickup.value, true};
    }
    auto* own = world.get<Pickup>(pickup.entity);
    const float given = std::min(own->value, pickup.rate * step);
    own->value -= given;
    return Taken{given, own->value <= 0.0F};
}

/// Whether the Reserve of the one who touches it has no room for a Pickup that needs some (noted on
/// the Pickup).
bool refused(ecs::World& world, const Candidate& pickup) {
    auto* own = world.get<Pickup>(pickup.entity);
    const reserve::Reserve* stock =
        own->needs_room ? reserve::stock_of(world, pickup.kind, pickup.by) : nullptr;
    own->refused = stock != nullptr && stock->max - stock->amount < pickup.value;
    return own->refused;
}

} // namespace

void collect(ecs::World& world) {
    // Entities cannot be removed while iterating, so the pickups are gathered
    // first (in entity order, which is the same on every run), then matched.
    std::vector<Candidate> pickups;
    world.each<const Pickup, const transform2d::Position>(
        [&pickups](ecs::Entity entity, const Pickup& pickup,
                   const transform2d::Position& position) {
            pickups.push_back(Candidate{entity, position.x, position.y, pickup.radius, pickup.kind,
                                        pickup.value, pickup.rate, ecs::Entity{}});
        });
    if (pickups.empty()) {
        return;
    }
    world.each<const Collector, const transform2d::Position>(
        [&](ecs::Entity entity, const Collector& collector, const transform2d::Position& position) {
            for (Candidate& pickup : pickups) {
                if (pickup.by.is_null() && touching(position.x - pickup.x, position.y - pickup.y,
                                                    collector.radius + pickup.radius)) {
                    pickup.by = entity;
                }
            }
        });
    // Given after: giving looks the Reserves up, which is not done inside another `each`.
    const float step = world.resource<app::Time>()->fixed_delta;
    auto* commands = world.resource<ecs::Commands>();
    for (const Candidate& pickup : pickups) {
        if (pickup.by.is_null()) {
            world.get<Pickup>(pickup.entity)->refused = false;
            continue;
        }
        if (refused(world, pickup)) {
            continue;
        }
        const Taken taken = take(world, pickup, step);
        reserve::give(world, pickup.kind, taken.given, pickup.by);
        if (taken.emptied) {
            if (const auto* more = world.get<reserve::Yield>(pickup.entity); more != nullptr) {
                reserve::give(world, more->kind, more->amount, pickup.by);
            }
            world.get<Collector>(pickup.by)->count += 1U;
            commands->despawn(pickup.entity);
        }
    }
}

} // namespace ge::mod::pickup
