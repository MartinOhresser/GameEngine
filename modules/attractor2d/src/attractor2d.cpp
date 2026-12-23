#include "ge/app/time.hpp"
#include "ge/core/hash.hpp"
#include "ge/core/state.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/attractor2d/attractor2d.gen.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/collision2d/shields.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/reserve/stock.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <map>
#include <optional>
#include <set>
#include <string_view>
#include <vector>

namespace ge::mod::attractor2d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

/// What the wells that give when they stop are keeping, by well and by kind.
struct Kept {
    static constexpr std::string_view saved_as = "attractor2d.Kept";

    void save(StateWriter& writer) const {
        writer.number(wells.size());
        for (const auto& [link, kinds] : wells) {
            writer.number(link);
            writer.number(kinds.size());
            for (const auto& [kind, amount] : kinds) {
                writer.ref("resource", kind);
                writer.real(amount);
            }
        }
    }

    void load(StateReader& reader) {
        wells.clear();
        const std::size_t count = reader.count(2U);
        for (std::size_t i = 0; i < count && reader.ok(); i += 1U) {
            auto& kinds = wells[reader.number()];
            const std::size_t size = reader.count(5U);
            for (std::size_t k = 0; k < size && reader.ok(); k += 1U) {
                const std::optional<std::uint32_t> kind = reader.ref("resource");
                const float amount = reader.real();
                if (kind.has_value()) {
                    kinds.insert_or_assign(*kind, amount);
                }
            }
        }
    }

    std::map<std::uint64_t, std::map<std::uint32_t, float>> wells;

    void hash(Hasher& hasher) const {
        for (const auto& [link, kinds] : wells) {
            hasher.add(link);
            for (const auto& [kind, amount] : kinds) {
                hasher.add(kind);
                hasher.add(amount);
            }
        }
    }
};

Kept& kept_of(ecs::World& world) {
    if (auto* kept = world.resource<Kept>(); kept != nullptr) {
        return *kept;
    }
    return world.emplace_resource<Kept>();
}

struct Well {
    ecs::Entity entity;
    float x = 0.0F;
    float y = 0.0F;
    Attractor* attractor = nullptr;
    std::vector<collision2d::Shield> shields;
};

void pull_around(ecs::World& world, const Well& well, float tick) {
    const float radius = well.attractor->radius;
    world.each<transform2d::Velocity, const transform2d::Position, const collision2d::Collider>(
        [&](ecs::Entity entity, transform2d::Velocity& velocity, const transform2d::Position& at,
            const collision2d::Collider& collider) {
            if (entity == well.entity || (collider.layer & well.attractor->pulls) == 0U ||
                collision2d::shielded(well.shields, at.x, at.y)) {
                return;
            }
            const float dx = well.x - at.x;
            const float dy = well.y - at.y;
            const float distance = std::sqrt(dx * dx + dy * dy);
            if (distance >= radius || distance <= 0.0F) {
                return;
            }
            const float strength = well.attractor->pull * (1.0F - distance / radius) * tick;
            velocity.x += dx / distance * strength;
            velocity.y += dy / distance * strength;
        });
}

void swallow(ecs::World& world, const Well& well, std::set<std::uint64_t>& gone, Kept& kept,
             float tick) {
    auto* commands = world.resource<ecs::Commands>();
    Attractor& attractor = *well.attractor;
    world.each<Absorbable, const transform2d::Position>(
        [&](ecs::Entity entity, Absorbable& absorbable, const transform2d::Position& at) {
            const float dx = well.x - at.x;
            const float dy = well.y - at.y;
            if (entity == well.entity || gone.contains(entity.to_link()) ||
                absorbable.mass > attractor.radius ||
                dx * dx + dy * dy > attractor.heart * attractor.heart ||
                collision2d::shielded(well.shields, at.x, at.y)) {
                return;
            }
            if (absorbable.toughness > 0.0F && absorbable.eaten < 1.0F) {
                // Eaten bit by bit: swallowed once it is all eaten.
                absorbable.eaten = std::min(absorbable.eaten + (tick / absorbable.toughness), 1.0F);
                if (absorbable.eaten < 1.0F) {
                    return;
                }
            }
            gone.insert(entity.to_link());
            commands->despawn(entity);
            attractor.swallowed += 1U;
            const auto* held = world.get<reserve::Yield>(entity);
            if (held == nullptr || attractor.wastes) {
                return;
            }
            const std::uint32_t kind = attractor.convert == none ? held->kind : attractor.convert;
            if (attractor.deferred) {
                kept.wells[well.entity.to_link()][kind] += held->amount;
                attractor.pending += held->amount;
            } else {
                reserve::give(world, kind, held->amount, well.entity);
            }
        });
}

/// A well that stops gives what it kept.
void release(ecs::World& world, const Well& well, Kept& kept) {
    const auto found = kept.wells.find(well.entity.to_link());
    if (found == kept.wells.end()) {
        return;
    }
    for (const auto& [kind, amount] : found->second) {
        reserve::give(world, kind, amount, well.entity);
    }
    kept.wells.erase(found);
    well.attractor->pending = 0.0F;
}

} // namespace

void keep_state(app::App& app) {
    app.keep_state<Kept>();
}

void pull(ecs::World& world) {
    const float tick = world.resource<app::Time>()->fixed_delta *
                       world.resource<transform2d::Params>()->speed_scale;
    Kept& kept = kept_of(world);
    std::vector<Well> wells;
    world.each<Attractor, const transform2d::Position>(
        [&](ecs::Entity entity, Attractor& attractor, const transform2d::Position& at) {
            wells.push_back(Well{entity, at.x, at.y, &attractor, {}});
        });
    for (Well& well : wells) {
        well.shields = collision2d::shields_of(world, well.attractor->shields);
    }
    std::set<std::uint64_t> gone;
    for (const Well& well : wells) {
        Attractor& attractor = *well.attractor;
        const bool working = !world.has<transform2d::Disabled>(well.entity);
        if (!working) {
            release(world, well, kept);
            attractor.radius = std::max(attractor.radius - attractor.shrink * tick, 0.0F);
            attractor.heart = attractor.radius * attractor.inner;
            continue;
        }
        attractor.radius = attractor.radius < attractor.start_radius
                               ? attractor.start_radius
                               : std::min(attractor.radius + attractor.grow * tick,
                                          std::max(attractor.max_radius, attractor.start_radius));
        attractor.heart = attractor.radius * attractor.inner;
        pull_around(world, well, tick);
        swallow(world, well, gone, kept, tick);
    }
    std::erase_if(kept.wells, [&world](const auto& entry) {
        return !world.is_alive(ecs::Entity::from_link(entry.first));
    });
}

} // namespace ge::mod::attractor2d
