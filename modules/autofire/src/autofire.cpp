#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/spawn.hpp"
#include "ge/core/math.hpp"
#include "ge/core/random.hpp"
#include "ge/mod/autofire/autofire.gen.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/health/health.gen.hpp"
#include "ge/mod/path2d/path2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <numbers>
#include <optional>
#include <utility>
#include <vector>

namespace ge::mod::autofire {

namespace {

// 0 (the default) is the closest: what no other mode picks.
constexpr std::uint32_t by_first = 1;
constexpr std::uint32_t by_last = 2;
constexpr std::uint32_t by_strength = 3;
constexpr std::uint32_t by_weakness = 4;
constexpr std::uint32_t by_chance = 5;

// Where a shooter aims: 0 (the default) is at its target.
constexpr std::uint32_t aim_target = 0;
constexpr std::uint32_t aim_way = 1;
constexpr std::uint32_t aim_random = 2;

constexpr float degrees = 180.0F / std::numbers::pi_v<float>;

/// What a shooter could shoot at.
struct Candidate {
    float x = 0.0F;
    float y = 0.0F;
    float distance = 0.0F;
    float progress = 0.0F;
    std::int32_t health = 0;
    std::uint32_t layer = 0;
};

std::vector<Candidate> candidates(ecs::World& world) {
    std::vector<Candidate> list;
    world.each<const health::Health, const collision2d::Collider, const transform2d::Position>(
        [&](ecs::Entity entity, const health::Health& life, const collision2d::Collider& collider,
            const transform2d::Position& position) {
            if (world.has<health::Dead>(entity) || world.has<transform2d::Disabled>(entity)) {
                return;
            }
            const auto* follower = world.get<path2d::PathFollower>(entity);
            list.push_back({position.x, position.y, 0.0F,
                            follower == nullptr ? 0.0F : follower->progress, life.amount,
                            collider.layer});
        });
    return list;
}

/// Whether `a` is a better target than `b` for the way of choosing (both in range).
bool better(std::uint32_t targeting, const Candidate& a, const Candidate& b) {
    switch (targeting) {
    case by_first:
        return a.progress != b.progress ? a.progress > b.progress : a.distance < b.distance;
    case by_last:
        return a.progress != b.progress ? a.progress < b.progress : a.distance < b.distance;
    case by_strength:
        return a.health != b.health ? a.health > b.health : a.distance < b.distance;
    case by_weakness:
        return a.health != b.health ? a.health < b.health : a.distance < b.distance;
    default:
        return a.distance < b.distance;
    }
}

/// What the gun could shoot at from there, with its distance.
std::vector<Candidate> in_range(const std::vector<Candidate>& list, const AutoFire& gun,
                                const transform2d::Position& from) {
    std::vector<Candidate> near;
    for (const Candidate& item : list) {
        Candidate seen = item;
        const float dx = item.x - from.x;
        const float dy = item.y - from.y;
        seen.distance = std::sqrt(dx * dx + dy * dy);
        if ((item.layer & gun.target_layer) != 0U && seen.distance <= gun.range) {
            near.push_back(seen);
        }
    }
    return near;
}

/// Takes the target the gun prefers out of the list (nothing when it is empty).
std::optional<Candidate> choose(std::vector<Candidate>& list, const AutoFire& gun, Random& random) {
    if (list.empty()) {
        return std::nullopt;
    }
    std::size_t best = 0;
    if (gun.targeting == by_chance) {
        best = random.below(static_cast<std::uint32_t>(list.size()));
    } else {
        for (std::size_t i = 1; i < list.size(); ++i) {
            best = better(gun.targeting, list[i], list[best]) ? i : best;
        }
    }
    const Candidate chosen = list[best];
    list.erase(list.begin() + static_cast<std::ptrdiff_t>(best));
    return chosen;
}

/// The numbers the Gives of every shooter set on what it makes.
struct Gift {
    ecs::Entity shooter;
    std::uint32_t field = 0;
    float value = 0.0F;
};

std::vector<Gift> gifts_of(ecs::World& world) {
    std::vector<Gift> gifts;
    world.each<const Give>([&](ecs::Entity entity, const Give& give) {
        const auto* owner = world.get<transform2d::Owner>(entity);
        const bool own = world.has<AutoFire>(entity) || owner == nullptr;
        gifts.push_back(
            {own ? entity : ecs::Entity::from_link(owner->entity), give.field, give.value});
    });
    return gifts;
}

/// One shooter that fires this tick, and what it needs for it.
struct Shot {
    app::SpawnRequests* requests = nullptr;
    Random* random = nullptr;
    const std::vector<Gift>* gifts = nullptr;
    ecs::Entity shooter;
    transform2d::Position from;

    void make(const AutoFire& gun, float x, float y, float way) const {
        app::SpawnRequest request;
        request.prefab = gun.prefab;
        request.x = x;
        request.y = y;
        request.has_velocity = true;
        request.vx = math::cos(way / degrees) * gun.projectile_speed;
        request.vy = math::sin(way / degrees) * gun.projectile_speed;
        request.owner = gun.owned ? shooter.to_link() : 0U;
        for (const Gift& gift : *gifts) {
            if (gift.shooter == shooter) {
                request.fields.emplace_back(gift.field, static_cast<double>(gift.value));
            }
        }
        requests->queue.push_back(std::move(request));
    }
};

/// The way an entity goes, in degrees; `still` while it does not move.
float way_of(const ecs::World& world, ecs::Entity entity, float still) {
    const auto* velocity = world.get<transform2d::Velocity>(entity);
    if (velocity == nullptr || math::hypot(velocity->x, velocity->y) < 1.0F) {
        return still;
    }
    return math::atan2(velocity->y, velocity->x) * degrees;
}

/// Fires once if it can: whether it did.
bool fire(const ecs::World& world, AutoFire& gun, const Shot& shot,
          const std::vector<Candidate>& list) {
    std::vector<Candidate> near = in_range(list, gun, shot.from);
    if (near.empty() && (gun.range > 0.0F || gun.aim == aim_target || gun.place)) {
        return false;
    }
    if (gun.place) {
        for (std::uint32_t i = 0; i < gun.count; ++i) {
            if (const auto target = choose(near, gun, *shot.random); target) {
                shot.make(gun, target->x, target->y, gun.angle);
            }
        }
        return true;
    }
    if (gun.aim == aim_target) {
        const auto target = choose(near, gun, *shot.random);
        if (!target || target->distance <= 0.0F) {
            return false;
        }
        gun.angle = math::atan2(target->y - shot.from.y, target->x - shot.from.x) * degrees;
    } else if (gun.aim == aim_way) {
        gun.angle = way_of(world, shot.shooter, gun.angle);
    } else if (gun.aim == aim_random) {
        gun.angle = shot.random->unit_float() * 360.0F - 180.0F;
    } else {
        gun.angle = std::remainder(gun.angle + gun.turn, 360.0F);
    }
    for (std::uint32_t i = 0; i < gun.count; ++i) {
        const float middle = static_cast<float>(gun.count - 1U) / 2.0F;
        shot.make(gun, shot.from.x, shot.from.y,
                  gun.angle + (static_cast<float>(i) - middle) * gun.spread);
    }
    return true;
}

/// The wait after a shot: between two of a burst, or the cooldown after the last one.
std::uint32_t wait_after(AutoFire& gun) {
    if (gun.left == 0U) {
        gun.left = std::max(gun.burst, 1U);
    }
    --gun.left;
    return gun.left > 0U ? gun.burst_ticks : gun.cooldown;
}

} // namespace

void aim_and_fire(ecs::World& world) {
    auto* requests = world.resource<app::SpawnRequests>();
    auto* random = world.resource<Random>();
    if (requests == nullptr || random == nullptr) {
        return;
    }
    const auto* names = world.resource<app::ActionNames>();
    auto* actions = world.resource<app::Actions>();
    const std::vector<Candidate> list = candidates(world);
    const std::vector<Gift> gifts = gifts_of(world);
    world.each<AutoFire, const transform2d::Position>(
        [&](ecs::Entity entity, AutoFire& gun, const transform2d::Position& position) {
            if (world.has<transform2d::Disabled>(entity)) {
                return;
            }
            if (gun.wait > 0U) {
                --gun.wait;
                return;
            }
            if (!fire(world, gun, Shot{requests, random, &gifts, entity, position}, list)) {
                return;
            }
            ++gun.shots;
            gun.wait = wait_after(gun);
            if (actions != nullptr && names != nullptr &&
                static_cast<std::size_t>(gun.action) < names->names.size()) {
                actions->raise(names->names[gun.action]);
            }
        });
}

} // namespace ge::mod::autofire
