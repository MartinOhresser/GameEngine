#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/health/health.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace ge::mod::health {

namespace {

void raise(app::Actions* actions, const app::ActionNames* names, std::uint32_t action) {
    if (actions != nullptr && names != nullptr &&
        static_cast<std::size_t>(action) < names->names.size()) {
        actions->raise(names->names[action]);
    }
}

/// What a Damage takes off: the armor lessens it, but a wound is at least 1; an entity still safe
/// from the last one takes none.
std::int32_t lost_to(Health& life, std::int32_t amount) {
    if (amount <= 0) {
        return amount;
    }
    if (life.safe > 0U) {
        return 0;
    }
    ++life.hurts;
    life.safe = life.grace;
    return std::max(amount - std::max(life.armor, 0), 1);
}

} // namespace

void mend(ecs::World& world) {
    const float step = world.resource<app::Time>()->fixed_delta;
    world.each<Mend, Health>([&world, step](ecs::Entity entity, Mend& mend, Health& life) {
        if (world.has<Dead>(entity)) {
            return;
        }
        mend.carry += mend.per_second * step;
        const float whole = std::trunc(mend.carry);
        mend.carry -= whole;
        const std::int32_t wanted = life.amount + static_cast<std::int32_t>(whole);
        if (wanted > life.amount) {
            life.amount = std::max(std::min(wanted, life.max), life.amount);
        } else if (wanted < life.amount) {
            life.amount = std::min(std::max(wanted, 1), life.amount);
        }
    });
}

void apply_damage(ecs::World& world) {
    auto* commands = world.resource<ecs::Commands>();
    auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    world.each<Health>([](ecs::Entity, Health& life) {
        if (life.safe > 0U) {
            --life.safe;
        }
    });
    std::vector<ecs::Entity> hurt;
    world.each<const Damage>(
        [&hurt](ecs::Entity entity, const Damage&) { hurt.push_back(entity); });
    for (const ecs::Entity entity : hurt) {
        const std::int32_t amount = world.get<Damage>(entity)->amount;
        commands->remove<Damage>(entity);
        auto* life = world.get<Health>(entity);
        if (life == nullptr || world.has<Dead>(entity)) {
            continue;
        }
        life->amount = std::min(life->amount - lost_to(*life, amount), life->max);
        if (life->amount <= 0) {
            life->amount = 0;
            commands->insert(entity, Dead{});
            raise(actions, names, life->on_zero);
        }
    }
    world.each<Health>([](ecs::Entity, Health& life) {
        life.share =
            life.max > 0 ? static_cast<float>(life.amount) / static_cast<float>(life.max) : 0.0F;
    });
}

void reap(ecs::World& world) {
    auto* commands = world.resource<ecs::Commands>();
    world.each<const Health, const Dead>(
        [commands](ecs::Entity entity, const Health& life, const Dead&) {
            if (life.despawn_on_zero) {
                commands->despawn(entity);
            }
        });
}

} // namespace ge::mod::health
