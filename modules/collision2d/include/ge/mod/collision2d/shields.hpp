#pragma once

// Shields: the discs of collision2d.Shape (on, round) whose layer meets a set of layers. What is
// inside one is kept from what would carve, swallow or destroy it (a bubble that holds its
// contents safe). Header only, so that the modules that destroy (wells, diggers, carvers) agree
// on what a shield keeps.

#include "ge/ecs/world.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <cstdint>
#include <vector>

namespace ge::mod::collision2d {

struct Shield {
    float x = 0.0F;
    float y = 0.0F;
    float radius = 0.0F;
};

/// The shields whose layer meets layers (none when layers is empty).
[[nodiscard]] inline std::vector<Shield> shields_of(ecs::World& world, std::uint32_t layers) {
    std::vector<Shield> found;
    if (layers == 0U) {
        return found;
    }
    world.each<const Shape, const transform2d::Position>(
        [&](ecs::Entity, const Shape& shape, const transform2d::Position& at) {
            if (shape.on && shape.round && shape.radius > 0.0F && (shape.layer & layers) != 0U) {
                found.push_back(Shield{at.x, at.y, shape.radius});
            }
        });
    return found;
}

/// Whether (x, y) is inside one of the shields.
[[nodiscard]] inline bool shielded(const std::vector<Shield>& shields, float x, float y) noexcept {
    for (const Shield& shield : shields) {
        const float dx = x - shield.x;
        const float dy = y - shield.y;
        if (dx * dx + dy * dy <= shield.radius * shield.radius) {
            return true;
        }
    }
    return false;
}

/// Whether (x, y) is kept from what comes from (from_x, from_y): it is inside a shield that does
/// not hold that place too (a bubble keeps out what comes from outside it, not what is in it).
[[nodiscard]] inline bool kept_from(const std::vector<Shield>& shields, float from_x, float from_y,
                                    float x, float y) noexcept {
    for (const Shield& shield : shields) {
        const auto inside = [&shield](float px, float py) {
            const float dx = px - shield.x;
            const float dy = py - shield.y;
            return dx * dx + dy * dy <= shield.radius * shield.radius;
        };
        if (inside(x, y) && !inside(from_x, from_y)) {
            return true;
        }
    }
    return false;
}

} // namespace ge::mod::collision2d
