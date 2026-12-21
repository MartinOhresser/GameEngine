#pragma once

// The shapes of collision3d and how a ball touches them: header only, for the module and for
// whatever else needs to know whether a ball is in a box (a module that places things on ground,
// a test).

#include "ge/core/math3d.hpp"
#include "ge/ecs/entity.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <optional>

namespace ge::mod::collision3d {

/// A ball or a turned box, where it is.
struct Shape {
    bool box = false;
    Vec3 center;
    Quat orientation;
    Vec3 half;           ///< A box's half sizes.
    float radius = 0.0F; ///< A ball's radius.

    [[nodiscard]] static Shape ball(Vec3 center, float radius) noexcept {
        Shape shape;
        shape.center = center;
        shape.radius = radius;
        return shape;
    }
};

/// How a ball goes into a shape: the direction to push it out (from the shape towards the
/// ball), and how far.
struct Hit {
    Vec3 normal;
    float depth = 0.0F;
};

/// The shape of an entity: its collision3d Box (turned with it) or else its Sphere, where its
/// transform3d.Position is; nothing when it has neither.
[[nodiscard]] inline std::optional<Shape> shape_of(const ecs::World& world, ecs::Entity entity) {
    const auto* position = world.get<transform3d::Position>(entity);
    if (position == nullptr) {
        return std::nullopt;
    }
    Shape shape;
    shape.center = transform3d::vec(*position);
    if (const auto* box = world.get<Box>(entity); box != nullptr) {
        shape.box = true;
        shape.orientation = transform3d::orientation_of(world, entity);
        shape.half = Vec3{box->width, box->height, box->depth} * 0.5F;
        return shape;
    }
    if (const auto* sphere = world.get<Sphere>(entity); sphere != nullptr) {
        shape.radius = sphere->radius;
        return shape;
    }
    return std::nullopt;
}

/// Whether the ball `ball` goes into `shape`, and how.
[[nodiscard]] inline std::optional<Hit> touch(const Shape& shape, const Shape& ball) noexcept {
    if (!shape.box) {
        const Vec3 gap = ball.center - shape.center;
        const float reach = shape.radius + ball.radius;
        const float distance = length(gap);
        if (distance >= reach) {
            return std::nullopt;
        }
        const Vec3 normal = distance > 1e-6F ? gap / distance : Vec3{0.0F, 1.0F, 0.0F};
        return Hit{normal, reach - distance};
    }
    // In the box's own frame, the point of the box nearest to the ball's centre.
    const Vec3 local = rotate(conjugate(shape.orientation), ball.center - shape.center);
    const Vec3 nearest{std::clamp(local.x, -shape.half.x, shape.half.x),
                       std::clamp(local.y, -shape.half.y, shape.half.y),
                       std::clamp(local.z, -shape.half.z, shape.half.z)};
    const Vec3 gap = local - nearest;
    const float squared = dot(gap, gap);
    if (squared >= ball.radius * ball.radius) {
        return std::nullopt;
    }
    if (squared > 1e-12F) {
        const float distance = std::sqrt(squared);
        return Hit{rotate(shape.orientation, gap / distance), ball.radius - distance};
    }
    // The centre is inside the box: out by the nearest face.
    const std::array<float, 3> position{local.x, local.y, local.z};
    const std::array<float, 3> half{shape.half.x, shape.half.y, shape.half.z};
    // NOLINTBEGIN(cppcoreguidelines-pro-bounds-constant-array-index): i and axis are
    // below 3, the size of the three arrays.
    std::size_t axis = 0;
    float least = half[0] - std::abs(position[0]);
    for (std::size_t i = 1; i < 3U; i += 1U) {
        const float room = half[i] - std::abs(position[i]);
        if (room < least) {
            least = room;
            axis = i;
        }
    }
    std::array<float, 3> out{};
    out[axis] = position[axis] < 0.0F ? -1.0F : 1.0F;
    // NOLINTEND(cppcoreguidelines-pro-bounds-constant-array-index)
    return Hit{rotate(shape.orientation, Vec3{out[0], out[1], out[2]}), least + ball.radius};
}

} // namespace ge::mod::collision3d
