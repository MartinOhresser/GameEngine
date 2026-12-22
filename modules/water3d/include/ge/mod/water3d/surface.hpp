#pragma once

// The water of the 3D world, for whoever floats on it, swims in it or listens to it: how high its
// surface is somewhere at this tick, which way it faces, how deep it is. Header only.

#include "ge/core/math3d.hpp"
#include "ge/core/noise.hpp"
#include "ge/core/swell.hpp"
#include "ge/ecs/entity.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/ground.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"
#include "ge/mod/water3d/water3d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <optional>
#include <vector>

namespace ge::mod::water3d {

/// A Water where it is, with its waves at one moment.
struct Body {
    ecs::Entity entity;
    Water water;
    Vec3 center;
    Swell swell;

    [[nodiscard]] bool covers(float x, float z) const noexcept {
        return (water.width <= 0.0F || std::abs(x - center.x) <= water.width * 0.5F) &&
               (water.depth <= 0.0F || std::abs(z - center.z) <= water.depth * 0.5F);
    }

    /// The share of the waves left where the still water is `deep`.
    [[nodiscard]] float share_at(float deep) const noexcept {
        return smooth_step(0.0F, calm_depth(water), deep);
    }

    /// The waves are whole where the water is deeper than this.
    [[nodiscard]] static float calm_depth(const Water& water) noexcept {
        return std::max(water.swell * 1.5F, 0.3F);
    }
};

/// The waves of `water` after it has run for `seconds`.
[[nodiscard]] inline Swell swell_of(const Water& water, double seconds) {
    return {water.swell, water.length, water.yaw, water.chop, seconds};
}

/// The waters of the world that are there, with their waves `ahead` seconds after this tick (0:
/// now; below 0: before).
[[nodiscard]] inline std::vector<Body> bodies_of(const ecs::World& world, double ahead = 0.0) {
    std::vector<Body> bodies;
    world.each<const Water, const transform3d::Position>(
        [&](ecs::Entity entity, const Water& water, const transform3d::Position& position) {
            if (!world.has<transform2d::Disabled>(entity)) {
                bodies.push_back(
                    Body{entity, water, Vec3{position.x, position.y, position.z},
                         swell_of(water, water.time + (ahead * static_cast<double>(water.speed)))});
            }
        });
    return bodies;
}

/// The surface of the water somewhere.
struct Surface {
    float height = 0.0F; ///< Of the surface, waves included, in world units.
    float deep = 0.0F;   ///< From the still surface to the ground; `bottomless` without a relief.
    Vec3 normal{0.0F, 1.0F, 0.0F};

    static constexpr float bottomless = 100000.0F;
};

/// The surface of the highest of `bodies` over (x, z); nothing where there is no water, or where
/// the ground is above it.
[[nodiscard]] inline std::optional<Surface>
surface_of(const ecs::World& world, const std::vector<Body>& bodies, float x, float z) {
    const Body* best = nullptr;
    for (const Body& body : bodies) {
        if (body.covers(x, z) && (best == nullptr || body.center.y > best->center.y)) {
            best = &body;
        }
    }
    if (best == nullptr) {
        return std::nullopt;
    }
    const std::optional<float> ground = transform3d::ground_height(world, x, z);
    const float deep = ground.has_value() ? best->center.y - *ground : Surface::bottomless;
    if (deep <= 0.0F) {
        return std::nullopt;
    }
    const float share = best->share_at(deep);
    return Surface{best->center.y + best->swell.height(x, z, share), deep,
                   best->swell.normal(x, z, share)};
}

/// The surface of the water over (x, z), `ahead` seconds after this tick; nothing where there is
/// none. It is the one that is drawn. To ask for many places at once, make the bodies once
/// (`bodies_of`) and give them to `surface_of`.
[[nodiscard]] inline std::optional<Surface> surface_at(const ecs::World& world, float x, float z,
                                                       double ahead = 0.0) {
    return surface_of(world, bodies_of(world, ahead), x, z);
}

} // namespace ge::mod::water3d
