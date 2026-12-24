#pragma once

// The frame of an entity that is turned (transform2d.Rotation): its own right and its own down,
// as directions of the world. Header only, so that the modules that move a body along its own
// axes (walking around a round world, jumping away from it) share the same arithmetic.

#include "ge/core/math.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <numbers>

namespace ge::mod::transform2d {

/// The axes of an entity turned by angle degrees, clockwise on the screen (y grows downwards).
struct Frame {
    float right_x = 1.0F;
    float right_y = 0.0F;
    float down_x = 0.0F;
    float down_y = 1.0F;

    /// The frame of a turn of angle degrees.
    [[nodiscard]] static Frame turned(float angle) {
        const double radians = static_cast<double>(angle) * std::numbers::pi / 180.0;
        const auto c = static_cast<float>(math::cos(radians));
        const auto s = static_cast<float>(math::sin(radians));
        return Frame{c, s, -s, c};
    }

    /// The frame of an entity: turned by its Rotation, upright without one.
    [[nodiscard]] static Frame of(const ecs::World& world, ecs::Entity entity) {
        const auto* rotation = world.get<Rotation>(entity);
        return rotation == nullptr ? Frame{} : turned(rotation->angle);
    }

    /// A world vector seen in this frame: along its right (x) and its down (y).
    [[nodiscard]] Velocity to_local(float x, float y) const {
        return Velocity{(x * right_x) + (y * right_y), (x * down_x) + (y * down_y)};
    }

    /// A vector of this frame (along its right, along its down) as a world vector.
    [[nodiscard]] Velocity to_world(float along_right, float along_down) const {
        return Velocity{(along_right * right_x) + (along_down * down_x),
                        (along_right * right_y) + (along_down * down_y)};
    }
};

/// The turn, in degrees, whose down points along (x, y) (any length but 0).
[[nodiscard]] inline float angle_down_to(float x, float y) {
    return static_cast<float>(math::atan2(static_cast<double>(-x), static_cast<double>(y)) * 180.0 /
                              std::numbers::pi);
}

} // namespace ge::mod::transform2d
