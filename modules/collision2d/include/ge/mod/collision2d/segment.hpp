#pragma once

// The two ends of a segment (a collision2d.Shape that is not round), in the world: as they are
// written, or turned and carried by the entity when the Shape is local. Header only, so that
// every module that meets shapes (bodies, rays) finds them at the same place.

#include "ge/core/math.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <numbers>

namespace ge::mod::collision2d {

struct Segment {
    float start_x = 0.0F;
    float start_y = 0.0F;
    float end_x = 0.0F;
    float end_y = 0.0F;
};

/// Where the ends of the entity's segment are, its Position being at.
[[nodiscard]] inline Segment segment_of(const ecs::World& world, ecs::Entity entity,
                                        const Shape& shape, const transform2d::Position& at) {
    if (!shape.local) {
        return Segment{at.x + shape.start_x, at.y + shape.start_y, shape.end_x, shape.end_y};
    }
    const auto* turned = world.get<transform2d::Rotation>(entity);
    const float radians =
        turned == nullptr ? 0.0F : turned->angle * std::numbers::pi_v<float> / 180.0F;
    const float c = math::cos(radians);
    const float s = math::sin(radians);
    return Segment{at.x + (shape.start_x * c) - (shape.start_y * s),
                   at.y + (shape.start_x * s) + (shape.start_y * c),
                   at.x + (shape.end_x * c) - (shape.end_y * s),
                   at.y + (shape.end_x * s) + (shape.end_y * c)};
}

} // namespace ge::mod::collision2d
