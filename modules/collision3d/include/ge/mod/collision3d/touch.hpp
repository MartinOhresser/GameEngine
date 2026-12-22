#pragma once

// The shapes of collision3d and how a moving body touches them: header only, for the module
// and for whatever else needs to know whether a body is in a zone (a module that places things on
// ground, a test).

#include "ge/core/height_field.hpp"
#include "ge/core/math3d.hpp"
#include "ge/ecs/entity.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/ground.hpp"
#include "ge/mod/transform3d/obstacles.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <optional>

namespace ge::mod::collision3d {

/// A relief (the ground of the entity, see transform3d/ground.hpp), a turned box, or a rounded
/// shape: an upright core (a segment along Y, `reach` above and below the centre) and everything
/// within `radius` of it. A sphere has no core (`reach` 0), a capsule stands on one.
struct Shape {
    bool box = false;
    Vec3 center;
    Quat orientation;
    Vec3 half;           ///< A box's half sizes.
    float radius = 0.0F; ///< A rounded shape's radius.
    float reach = 0.0F;  ///< Half the length of a rounded shape's upright core.
    /// A relief: owned by the world's Ground, as long as it does not change.
    const HeightField* relief = nullptr;

    [[nodiscard]] static Shape sphere(Vec3 center, float radius) noexcept {
        Shape shape;
        shape.center = center;
        shape.radius = radius;
        return shape;
    }

    /// An upright capsule `height` tall from end to end (a sphere when that is no more than
    /// twice its radius).
    [[nodiscard]] static Shape capsule(Vec3 center, float radius, float height) noexcept {
        Shape shape = sphere(center, radius);
        shape.reach = std::max(0.0F, (height * 0.5F) - radius);
        return shape;
    }

    /// The point of the upright core at height `y`, or of its nearest end.
    [[nodiscard]] Vec3 core_at(float y) const noexcept {
        return {center.x, std::clamp(y, center.y - reach, center.y + reach), center.z};
    }
};

/// How a body goes into a shape: the direction to push it out (from the shape towards the
/// body), and how far.
struct Hit {
    Vec3 normal;
    float depth = 0.0F;
};

/// The shape of an entity: its collision3d Box (turned with it), or else its Capsule, or else its
/// Sphere, where its transform3d.Position is, or else the relief it makes (a terrain); nothing
/// when it has none.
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
    if (const auto* capsule = world.get<Capsule>(entity); capsule != nullptr) {
        return Shape::capsule(shape.center, capsule->radius, capsule->height);
    }
    if (const auto* sphere = world.get<Sphere>(entity); sphere != nullptr) {
        return Shape::sphere(shape.center, sphere->radius);
    }
    const auto* ground = world.resource<transform3d::Ground>();
    shape.relief = ground == nullptr ? nullptr : ground->of(entity);
    if (shape.relief == nullptr) {
        return std::nullopt;
    }
    return shape;
}

/// The shape of one of the things that stand in the world without being entities.
[[nodiscard]] inline Shape shape_of(const transform3d::Obstacle& obstacle) noexcept {
    Shape shape = Shape::sphere(obstacle.center, obstacle.radius);
    shape.reach = obstacle.reach;
    return shape;
}

/// Those of `entity` (the trees a Scatter sowed), or null.
[[nodiscard]] inline const transform3d::Obstacles::Group* obstacles_of(const ecs::World& world,
                                                                       ecs::Entity entity) {
    const auto* obstacles = world.resource<transform3d::Obstacles>();
    return obstacles == nullptr ? nullptr : obstacles->of(entity);
}

/// The shape of a body that can move: its Capsule, or else its Sphere (a Box does not move by
/// collisions); nothing when it has neither or no transform3d.Position.
[[nodiscard]] inline std::optional<Shape> body_of(const ecs::World& world, ecs::Entity entity) {
    const auto* position = world.get<transform3d::Position>(entity);
    if (position == nullptr) {
        return std::nullopt;
    }
    const Vec3 center = transform3d::vec(*position);
    if (const auto* capsule = world.get<Capsule>(entity); capsule != nullptr) {
        return Shape::capsule(center, capsule->radius, capsule->height);
    }
    if (const auto* sphere = world.get<Sphere>(entity); sphere != nullptr) {
        return Shape::sphere(center, sphere->radius);
    }
    return std::nullopt;
}

/// How a sphere of radius `radius` centred on `center` goes into the turned box `box`.
[[nodiscard]] inline std::optional<Hit> into_box(const Shape& box, Vec3 center,
                                                 float radius) noexcept {
    // In the box's own frame, the point of the box nearest to the centre.
    const Vec3 local = rotate(conjugate(box.orientation), center - box.center);
    const Vec3 nearest{std::clamp(local.x, -box.half.x, box.half.x),
                       std::clamp(local.y, -box.half.y, box.half.y),
                       std::clamp(local.z, -box.half.z, box.half.z)};
    const Vec3 gap = local - nearest;
    const float squared = dot(gap, gap);
    if (squared >= radius * radius) {
        return std::nullopt;
    }
    if (squared > 1e-12F) {
        const float distance = std::sqrt(squared);
        return Hit{rotate(box.orientation, gap / distance), radius - distance};
    }
    // The centre is inside the box: out by the nearest face.
    const std::array<float, 3> position{local.x, local.y, local.z};
    const std::array<float, 3> half{box.half.x, box.half.y, box.half.z};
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
    return Hit{rotate(box.orientation, Vec3{out[0], out[1], out[2]}), least + radius};
}

/// The point of the turned box `box` nearest to `point`.
[[nodiscard]] inline Vec3 nearest_in_box(const Shape& box, Vec3 point) noexcept {
    const Vec3 local = rotate(conjugate(box.orientation), point - box.center);
    const Vec3 nearest{std::clamp(local.x, -box.half.x, box.half.x),
                       std::clamp(local.y, -box.half.y, box.half.y),
                       std::clamp(local.z, -box.half.z, box.half.z)};
    return box.center + rotate(box.orientation, nearest);
}

/// Whether the rounded body `body` (a sphere or a capsule) goes into `shape`, and how.
[[nodiscard]] inline std::optional<Hit> touch(const Shape& shape, const Shape& body) noexcept {
    if (shape.relief != nullptr) {
        // All that is under a relief is full: the lowest end of an upright body is the deepest.
        const std::optional<HeightField::Meeting> met =
            shape.relief->touch(body.core_at(body.center.y - body.reach), body.radius);
        return met.has_value() ? std::optional<Hit>(Hit{met->normal, met->distance}) : std::nullopt;
    }
    if (shape.box) {
        // The point of the body's core nearest to the box: going back and forth between the two
        // nearest points settles on it (both are convex).
        Vec3 core = body.center;
        for (int round = 0; round < 4 && body.reach > 0.0F; round += 1) {
            core = body.core_at(nearest_in_box(shape, core).y);
        }
        return into_box(shape, core, body.radius);
    }
    // Two upright cores: at the same height where their heights overlap, else their nearest
    // ends.
    const float low = std::max(shape.center.y - shape.reach, body.center.y - body.reach);
    const float high = std::min(shape.center.y + shape.reach, body.center.y + body.reach);
    const float middle = (low + high) * 0.5F;
    const Vec3 from = shape.core_at(low <= high ? middle : body.center.y);
    const Vec3 to = body.core_at(low <= high ? middle : from.y);
    const Vec3 gap = to - from;
    const float reach = shape.radius + body.radius;
    const float distance = length(gap);
    if (distance >= reach) {
        return std::nullopt;
    }
    const Vec3 normal = distance > 1e-6F ? gap / distance : Vec3{0.0F, 1.0F, 0.0F};
    return Hit{normal, reach - distance};
}

/// Calls `met(index, hit)` for each of the obstacles of `group` that `body` goes into.
template <typename Met>
void touch_obstacles(const transform3d::Obstacles::Group& group, const Shape& body, Met met) {
    group.near(
        body.center.x - body.radius, body.center.z - body.radius, body.center.x + body.radius,
        body.center.z + body.radius, [&](std::size_t index, const transform3d::Obstacle& obstacle) {
            if (const std::optional<Hit> hit = touch(shape_of(obstacle), body); hit.has_value()) {
                met(index, *hit);
            }
        });
}

} // namespace ge::mod::collision3d
