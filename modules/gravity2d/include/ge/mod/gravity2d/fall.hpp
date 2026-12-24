#pragma once

// The fall of a body toward the Wells: which ones pull it, which way and how hard. Header only,
// so that a module that looks ahead (a path shown before a throw) falls exactly as the world does.

#include "ge/core/math.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/gravity2d/gravity2d.gen.hpp"
#include "ge/mod/gravity2d/orbits.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <vector>

namespace ge::mod::gravity2d {

/// A working Well and where it is.
struct WellAt {
    ecs::Entity entity;
    float x = 0.0F;
    float y = 0.0F;
    Well well;
};

/// Where an entity falls: a direction (unit length) and how hard, toward Wells or along x and y.
struct Fall {
    float dir_x = 0.0F;
    float dir_y = 0.0F;
    float strength = 0.0F;
    bool to_well = false;
    float share = 1.0F; ///< of its full pull: less inside the body of its Well
};

/// The Wells that work: not Disabled, and with some strength (a world dug away pulls nothing).
[[nodiscard]] inline std::vector<WellAt> wells_of(ecs::World& world) {
    std::vector<WellAt> wells;
    world.each<const Well, const transform2d::Position>(
        [&](ecs::Entity entity, const Well& well, const transform2d::Position& at) {
            if (!world.has<transform2d::Disabled>(entity) && well.strength > 0.0F) {
                wells.push_back(WellAt{entity, at.x, at.y, well});
            }
        });
    return wells;
}

/// Puts the Wells that go round where their Orbit has brought them.
inline void follow_orbits(std::vector<WellAt>& wells, const Orbits& orbits) {
    for (WellAt& well : wells) {
        if (const auto* at = orbits.find(well.entity); at != nullptr) {
            well.x = at->x;
            well.y = at->y;
        }
    }
}

/// The share of a Well's strength at a distance: less and less toward the middle inside its body,
/// and outside, (body / distance) to the power fade.
[[nodiscard]] inline float share_at(const Well& well, float distance) {
    if (well.body <= 0.0F) {
        return 1.0F;
    }
    if (distance <= well.body) {
        return distance / well.body;
    }
    return well.fade > 0.0F ? math::pow(well.body / distance, well.fade) : 1.0F;
}

/// The pull of one Well at (x, y): nothing (to_well off) when it does not reach there.
[[nodiscard]] inline Fall toward(const WellAt& at, float x, float y, float& distance) {
    const float dx = at.x - x;
    const float dy = at.y - y;
    distance = std::sqrt((dx * dx) + (dy * dy));
    if ((at.well.reach > 0.0F && distance > at.well.reach) || distance <= 0.0F) {
        return Fall{};
    }
    const float share = share_at(at.well, distance);
    const float turning = distance < at.well.body ? share : 1.0F;
    return Fall{dx / distance, dy / distance, at.well.strength * share, true, turning};
}

/// The fall at (x, y): toward the nearest Well that reaches it, or with all, the pulls of every
/// Well that reaches it added up; to_well is off when none does.
[[nodiscard]] inline Fall toward_wells(const std::vector<WellAt>& wells, float x, float y,
                                       bool all) {
    Fall fall;
    float nearest = 0.0F;
    float sum_x = 0.0F;
    float sum_y = 0.0F;
    for (const WellAt& well : wells) {
        float distance = 0.0F;
        const Fall one = toward(well, x, y, distance);
        if (!one.to_well) {
            continue;
        }
        sum_x += one.dir_x * one.strength;
        sum_y += one.dir_y * one.strength;
        if (!fall.to_well || distance < nearest) {
            nearest = distance;
            fall = one;
        }
    }
    if (!all || !fall.to_well) {
        return fall;
    }
    const float strength = std::sqrt((sum_x * sum_x) + (sum_y * sum_y));
    if (strength <= 0.0F) {
        return Fall{0.0F, 0.0F, 0.0F, true, fall.share}; // (between two equal pulls)
    }
    return Fall{sum_x / strength, sum_y / strength, strength, true, fall.share};
}

/// The fall along x and y, as a direction and a strength.
[[nodiscard]] inline Fall straight(const Gravity& gravity) {
    const float strength = std::sqrt((gravity.x * gravity.x) + (gravity.y * gravity.y));
    if (strength <= 0.0F) {
        return Fall{};
    }
    return Fall{gravity.x / strength, gravity.y / strength, strength, false};
}

/// `speed` after one step of `pull` along an axis: at most `terminal` in the direction of the
/// pull (a terminal of 0 or less means no limit).
[[nodiscard]] inline float pulled(float speed, float pull, float step, float terminal) {
    speed += pull * step;
    if (terminal <= 0.0F) {
        return speed;
    }
    if (pull > 0.0F) {
        return std::min(speed, terminal);
    }
    return pull < 0.0F ? std::max(speed, -terminal) : speed;
}

/// Toward a Well: the pull, then at most terminal along it (the speed across it is kept).
inline void fall_toward(const Fall& fall, float terminal, float step,
                        transform2d::Velocity& velocity) {
    velocity.x += fall.dir_x * fall.strength * step;
    velocity.y += fall.dir_y * fall.strength * step;
    const float along = (velocity.x * fall.dir_x) + (velocity.y * fall.dir_y);
    if (terminal > 0.0F && along > terminal) {
        velocity.x -= (along - terminal) * fall.dir_x;
        velocity.y -= (along - terminal) * fall.dir_y;
    }
}

/// One step of gravity on the velocity of a body at (x, y), and the fall it made (its to_well is
/// on while a Well pulls the body).
inline Fall fall(const Gravity& gravity, const std::vector<WellAt>& wells, float x, float y,
                 float step, transform2d::Velocity& velocity) {
    if (gravity.wells) {
        const Fall toward = toward_wells(wells, x, y, gravity.all);
        if (toward.to_well) {
            fall_toward(toward, gravity.terminal_speed, step, velocity);
            return toward;
        }
    }
    velocity.x = pulled(velocity.x, gravity.x, step, gravity.terminal_speed);
    velocity.y = pulled(velocity.y, gravity.y, step, gravity.terminal_speed);
    return straight(gravity);
}

} // namespace ge::mod::gravity2d
