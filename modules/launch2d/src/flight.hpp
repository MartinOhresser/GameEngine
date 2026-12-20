#pragma once

// The steps of a flight, shared by the world's systems and by the Forecast that looks ahead: what
// a thrown body meets, and what each meeting does to it.

#include "ge/ecs/world.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/gravity2d/orbits.hpp"
#include "ge/mod/launch2d/launch2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

namespace ge::mod::launch2d {

/// A collision2d.Shape that is on, and where it is.
struct Obstacle {
    ecs::Entity entity;
    float x = 0.0F;
    float y = 0.0F;
    collision2d::Shape shape;
};

[[nodiscard]] inline std::vector<Obstacle> obstacles_of(ecs::World& world) {
    std::vector<Obstacle> found;
    world.each<const collision2d::Shape, const transform2d::Position>(
        [&](ecs::Entity entity, const collision2d::Shape& shape, const transform2d::Position& at) {
            if (shape.on) {
                found.push_back(Obstacle{entity, at.x, at.y, shape});
            }
        });
    return found;
}

/// Puts the obstacles that go round where their Orbit has brought them.
inline void follow_orbits(std::vector<Obstacle>& obstacles, const gravity2d::Orbits& orbits) {
    for (Obstacle& obstacle : obstacles) {
        if (const auto* at = orbits.find(obstacle.entity); at != nullptr) {
            obstacle.x = at->x;
            obstacle.y = at->y;
        }
    }
}

/// Where a point is from the surface of an obstacle: the direction out of it (a length of 1), and
/// how far (negative: inside).
struct Gap {
    float out_x = 0.0F;
    float out_y = -1.0F;
    float distance = 0.0F;
};

[[nodiscard]] inline Gap gap_to(const Obstacle& obstacle, float x, float y) {
    const collision2d::Shape& shape = obstacle.shape;
    float near_x = obstacle.x;
    float near_y = obstacle.y;
    float reach = shape.radius;
    if (!shape.round) {
        near_x += shape.start_x;
        near_y += shape.start_y;
        const float along_x = shape.end_x - near_x;
        const float along_y = shape.end_y - near_y;
        const float squared = along_x * along_x + along_y * along_y;
        const float t =
            squared > 0.0F ? std::clamp(((x - near_x) * along_x + (y - near_y) * along_y) / squared,
                                        0.0F, 1.0F)
                           : 0.0F;
        near_x += along_x * t;
        near_y += along_y * t;
        reach = shape.thickness / 2.0F;
    }
    const float dx = x - near_x;
    const float dy = y - near_y;
    const float distance = std::sqrt(dx * dx + dy * dy);
    if (distance <= 0.0F) {
        return Gap{0.0F, -1.0F, -reach};
    }
    return Gap{dx / distance, dy / distance, distance - reach};
}

/// What ends or bends a flight.
enum class Met : std::uint8_t { nothing, bounced, landed, lost, caught };

/// Whether the body is out of the area it may fly in.
[[nodiscard]] inline bool outside(const Thrown& thrown, float x, float y) {
    return thrown.right > thrown.left &&
           (x < thrown.left || x > thrown.right || y < thrown.top || y > thrown.bottom);
}

/// Makes a body meet one obstacle: moves it back to the surface and turns its velocity when it
/// bounces or lands.
inline Met meet_one(const Thrown& thrown, const Obstacle& obstacle, transform2d::Position& at,
                    transform2d::Velocity& velocity) {
    const std::uint32_t layer = obstacle.shape.layer;
    if ((layer & (thrown.caught_by | thrown.lost_on | thrown.lands_on | thrown.bounces_on)) == 0U) {
        return Met::nothing;
    }
    const Gap gap = gap_to(obstacle, at.x, at.y);
    const float deep = thrown.radius - gap.distance;
    if (deep <= 0.0F) {
        return Met::nothing;
    }
    if ((layer & thrown.caught_by) != 0U) {
        return Met::caught;
    }
    if ((layer & thrown.lost_on) != 0U) {
        return Met::lost;
    }
    const float into = velocity.x * gap.out_x + velocity.y * gap.out_y;
    if (into >= 0.0F && deep < thrown.radius * 0.5F) {
        return Met::nothing; // on its way out: it has just left it
    }
    at.x += gap.out_x * deep;
    at.y += gap.out_y * deep;
    if ((layer & thrown.lands_on) != 0U) {
        velocity = transform2d::Velocity{};
        return Met::landed;
    }
    if (into < 0.0F) {
        velocity.x -= (1.0F + thrown.bounce) * into * gap.out_x;
        velocity.y -= (1.0F + thrown.bounce) * into * gap.out_y;
    }
    return Met::bounced;
}

/// Makes a body in flight meet what is in its way: the first obstacle that ends the flight (which
/// is then in by), else a bounce, else the edge of the area it may fly in.
inline Met meet(const Thrown& thrown, const std::vector<Obstacle>& obstacles,
                transform2d::Position& at, transform2d::Velocity& velocity, ecs::Entity& by) {
    Met met = Met::nothing;
    for (const Obstacle& obstacle : obstacles) {
        const Met one = meet_one(thrown, obstacle, at, velocity);
        if (one == Met::nothing) {
            continue;
        }
        met = one;
        by = obstacle.entity;
        if (one != Met::bounced) {
            return met;
        }
    }
    return outside(thrown, at.x, at.y) ? Met::lost : met;
}

/// Whether a throw can be made: some power, and not into what the body rests on.
[[nodiscard]] inline bool can_leave(const Thrown& thrown, const std::vector<Obstacle>& obstacles,
                                    float x, float y) {
    if (thrown.power <= 0.0F || thrown.power < thrown.min_power) {
        return false;
    }
    const ecs::Entity on = ecs::Entity::from_link(thrown.on);
    return std::ranges::none_of(obstacles, [&](const Obstacle& obstacle) {
        if (thrown.on == 0U || obstacle.entity != on) {
            return false;
        }
        const Gap gap = gap_to(obstacle, x, y);
        return gap.out_x * thrown.dir_x + gap.out_y * thrown.dir_y <= 0.05F;
    });
}

} // namespace ge::mod::launch2d
