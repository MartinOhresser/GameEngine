#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/spawn.hpp"
#include "ge/core/math.hpp"
#include "ge/core/random.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/waves/waves.gen.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <numbers>
#include <utility>
#include <vector>

namespace ge::mod::waves {

namespace {

/// Ticks to wait, after the last thing of a wave is created, before looking whether any is left:
/// a request is served at the end of the tick, and a thing exists from the next one.
constexpr std::uint32_t settle_ticks = 3;

constexpr std::uint32_t none = 0xFFFFFFFFU;

struct Output {
    app::Actions* actions = nullptr;
    const app::ActionNames* names = nullptr;

    void raise(std::uint32_t action) const {
        if (actions != nullptr && names != nullptr &&
            static_cast<std::size_t>(action) < names->names.size()) {
            actions->raise(names->names[action]);
        }
    }
    [[nodiscard]] bool pressed(std::uint32_t action) const {
        return actions != nullptr && names != nullptr &&
               static_cast<std::size_t>(action) < names->names.size() &&
               actions->pressed(names->names[action]);
    }
};

std::vector<ecs::Entity> groups_of(ecs::World& world, std::uint32_t wave) {
    std::vector<ecs::Entity> groups;
    world.each<const WaveGroup>([&](ecs::Entity entity, const WaveGroup& group) {
        if (group.wave == wave) {
            groups.push_back(entity);
        }
    });
    return groups;
}

std::uint32_t last_wave(ecs::World& world) {
    std::uint32_t last = 0;
    world.each<const WaveGroup>(
        [&last](ecs::Entity, const WaveGroup& group) { last = std::max(last, group.wave); });
    return last;
}

void start(ecs::World& world, WaveController& controller, const Output& out) {
    ++controller.current;
    controller.running = true;
    controller.elapsed = 0;
    controller.quiet = 0;
    for (const ecs::Entity entity : groups_of(world, controller.current)) {
        world.get<WaveGroup>(entity)->spawned = 0;
    }
    out.raise(controller.started_action);
}

struct Point {
    float x = 0.0F;
    float y = 0.0F;
};

/// Where the controller creates things around, or null when it does at its fixed point.
const transform2d::Position* middle_of(ecs::World& world, const WaveController& controller) {
    if (controller.around == none) {
        return nullptr;
    }
    const ecs::Entity target = tag::find(world, controller.around);
    return target.is_null() ? nullptr : world.get<transform2d::Position>(target);
}

/// The entity a group comes from (its from tag), or null when it comes from the controller.
const transform2d::Position* gate_of(ecs::World& world, const WaveGroup& group) {
    if (group.from == none) {
        return nullptr;
    }
    const ecs::Entity gate = tag::find(world, group.from);
    return gate.is_null() ? nullptr : world.get<transform2d::Position>(gate);
}

constexpr float full_turn = 2.0F * std::numbers::pi_v<float>;

Point around(const Point& middle, float angle, float distance) {
    return {middle.x + distance * math::cos(angle), middle.y + distance * math::sin(angle)};
}

/// A point of the ring of the controller, in the direction `angle`.
Point on_ring(const WaveController& controller, const Point& middle, float angle, Random& random) {
    const float low = std::min(controller.ring_min, controller.ring_max);
    const float high = std::max(controller.ring_min, controller.ring_max);
    return around(middle, angle, low + (high - low) * random.unit_float());
}

using Factors = std::vector<std::pair<std::uint32_t, double>>;

/// How many steps of a Growth the wave that is on has gone through.
float steps_of(const WaveController& controller, const Growth& growth) {
    if (growth.by_wave) {
        return static_cast<float>(std::max(controller.current, 1U) - 1U);
    }
    const std::uint32_t gone = controller.elapsed - std::min(controller.elapsed, growth.from_ticks);
    return static_cast<float>(gone) / static_cast<float>(std::max(growth.every_ticks, 1U));
}

/// What the numbers of the things created now are multiplied by.
Factors factors_of(ecs::World& world, const WaveController& controller) {
    Factors factors;
    world.each<Growth>([&](ecs::Entity entity, Growth& growth) {
        if ((growth.wave != 0U && growth.wave != controller.current) ||
            world.has<transform2d::Disabled>(entity)) {
            return;
        }
        const float steps = steps_of(controller, growth);
        const float factor = growth.compound ? math::pow(std::max(1.0F + growth.share, 0.0F), steps)
                                             : std::max(1.0F + growth.share * steps, 0.0F);
        growth.factor = growth.most > 0.0F ? std::min(factor, growth.most) : factor;
        factors.emplace_back(growth.field, static_cast<double>(growth.factor));
    });
    return factors;
}

/// Creates the next things of a group: `amount` of them, at the controller's point or on its ring,
/// or at the entity the group comes from.
void spawn_pack(ecs::World& world, const WaveController& controller, ecs::Entity entity,
                const WaveGroup& group, std::uint32_t amount, const Factors& factors) {
    auto* requests = world.resource<app::SpawnRequests>();
    auto* random = world.resource<Random>();
    if (requests == nullptr || random == nullptr) {
        return;
    }
    const transform2d::Position* gate = gate_of(world, group);
    const transform2d::Position* middle = gate == nullptr ? middle_of(world, controller) : nullptr;
    const float side = middle == nullptr ? 0.0F : random->unit_float() * full_turn;
    // (Over a whole turn the last one would stand on the first one.)
    const bool round = group.arc >= 360.0F;
    const auto gaps = static_cast<float>(std::max(round ? amount : amount - 1U, 1U));
    const float arc = std::min(group.arc, 360.0F) * full_turn / 360.0F;
    for (std::uint32_t i = 0; i < amount; ++i) {
        Point place{controller.spawn_x, controller.spawn_y};
        if (gate != nullptr) {
            place = {gate->x, gate->y};
        } else if (middle != nullptr) {
            const float angle =
                amount == 1U ? side : side - arc / 2.0F + arc * static_cast<float>(i) / gaps;
            place = on_ring(controller, {middle->x, middle->y}, angle, *random);
        }
        if (group.scatter > 0.0F) {
            const float angle = random->unit_float() * full_turn;
            place = around(place, angle, random->unit_float() * group.scatter);
        }
        requests->spawn_owned(group.prefab, place.x, place.y, entity.to_link());
        requests->queue.back().factors = factors;
    }
}

/// How many times a group has created a pack so far.
std::uint32_t packs_made(const WaveGroup& group) {
    const std::uint32_t batch = std::max(group.batch, 1U);
    return (group.spawned + batch - 1U) / batch;
}

/// Creates what is due; true when every group of the wave has created everything. `room` is how
/// many more things may be there.
bool spawn_due(ecs::World& world, const WaveController& controller,
               const std::vector<ecs::Entity>& groups, std::uint32_t room) {
    bool all_done = true;
    const Factors factors = factors_of(world, controller);
    for (const ecs::Entity entity : groups) {
        auto* group = world.get<WaveGroup>(entity);
        while (group->spawned < group->count && room > 0U &&
               controller.elapsed >=
                   group->delay_ticks + packs_made(*group) * group->interval_ticks) {
            const std::uint32_t amount =
                std::min({std::max(group->batch, 1U), group->count - group->spawned, room});
            spawn_pack(world, controller, entity, *group, amount, factors);
            group->spawned += amount;
            room -= amount;
        }
        all_done = all_done && group->spawned >= group->count;
    }
    return all_done;
}

/// Whether the controller keeps an eye on the things it created.
bool watches(const WaveController& controller) {
    return controller.around != none || controller.most > 0U || controller.recall > 0.0F;
}

/// Counts the things of every group that are there, and brings back on the ring those that are
/// too far.
void tend(ecs::World& world, WaveController& controller) {
    controller.alive = 0;
    const transform2d::Position* middle = middle_of(world, controller);
    auto* random = world.resource<Random>();
    const bool recalls = controller.recall > 0.0F && middle != nullptr && random != nullptr;
    const Point at = middle == nullptr ? Point{} : Point{middle->x, middle->y};
    world.each<const transform2d::Owner, transform2d::Position>(
        [&](ecs::Entity, const transform2d::Owner& owner, transform2d::Position& position) {
            const ecs::Entity group = ecs::Entity::from_link(owner.entity);
            if (!world.is_alive(group) || !world.has<WaveGroup>(group)) {
                return;
            }
            ++controller.alive;
            if (recalls && math::hypot(position.x - at.x, position.y - at.y) > controller.recall) {
                const Point back =
                    on_ring(controller, at, random->unit_float() * full_turn, *random);
                position.x = back.x;
                position.y = back.y;
            }
        });
}

bool any_alive(ecs::World& world, const std::vector<ecs::Entity>& groups) {
    bool alive = false;
    world.each<const transform2d::Owner>([&](ecs::Entity, const transform2d::Owner& owner) {
        for (const ecs::Entity group : groups) {
            alive = alive || owner.entity == group.to_link();
        }
    });
    return alive;
}

void step(ecs::World& world, ecs::Entity entity, const Output& out) {
    auto* controller = world.get<WaveController>(entity);
    if (controller == nullptr || world.has<transform2d::Disabled>(entity)) {
        return;
    }
    controller->last = last_wave(world);
    if (watches(*controller)) {
        tend(world, *controller);
    }
    if (!controller->running) {
        bool rested = false;
        if (controller->rest > 0U) {
            --controller->rest;
            rested = controller->rest == 0U;
        }
        if (controller->finished || controller->current >= controller->last) {
            return;
        }
        if (out.pressed(controller->start_action) || (controller->auto_next && rested)) {
            start(world, *controller, out);
        }
        return;
    }
    ++controller->elapsed;
    const std::vector<ecs::Entity> groups = groups_of(world, controller->current);
    std::uint32_t room = none;
    if (controller->most > 0U) {
        room = controller->most - std::min(controller->most, controller->alive);
    }
    if (!spawn_due(world, *controller, groups, room)) {
        return;
    }
    ++controller->quiet;
    if (controller->quiet < settle_ticks || any_alive(world, groups)) {
        return;
    }
    controller->running = false;
    out.raise(controller->cleared_action);
    if (controller->current >= controller->last) {
        controller->finished = true;
        out.raise(controller->all_cleared_action);
    } else {
        controller->rest = controller->auto_next ? std::max(controller->rest_ticks, 1U) : 0U;
    }
}

} // namespace

void run(ecs::World& world) {
    const Output out{world.resource<app::Actions>(), world.resource<app::ActionNames>()};
    std::vector<ecs::Entity> controllers;
    world.each<const WaveController>([&controllers](ecs::Entity entity, const WaveController&) {
        controllers.push_back(entity);
    });
    for (const ecs::Entity entity : controllers) {
        step(world, entity, out);
    }
}

} // namespace ge::mod::waves
