#pragma once

// Questions about the shapes of collision3d, asked by a module that moves a body itself (a
// character controller that climbs a step or keeps to the ground going down a slope) or looks
// along a line (what the player aims at, a line of sight, a shot): what a shape placed somewhere
// would go into, and what a ray meets first. Header only.

#include "ge/core/math3d.hpp"
#include "ge/ecs/entity.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/collision3d/touch.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <optional>
#include <vector>

namespace ge::mod::collision3d {

/// A Solid that a shape goes into, and how (the direction out of it, towards the shape).
struct Overlap {
    ecs::Entity solid;
    Hit hit;
};

/// Whether `entity` takes part in collisions: neither Hidden nor Disabled.
[[nodiscard]] inline bool takes_part(const ecs::World& world, ecs::Entity entity) {
    return !world.has<transform2d::Hidden>(entity) && !world.has<transform2d::Disabled>(entity);
}

/// The Solids (that take part) that the rounded shape `body` (a sphere or a capsule, from
/// `Shape::sphere`, `Shape::capsule` or `body_of`) would go into where it is, but `ignore` (the
/// body's own entity).
[[nodiscard]] inline std::vector<Overlap> overlaps(const ecs::World& world, const Shape& body,
                                                   ecs::Entity ignore = {}) {
    std::vector<Overlap> found;
    world.each<const Solid, const transform3d::Position>(
        [&](ecs::Entity entity, const Solid& /*solid*/, const transform3d::Position& /*at*/) {
            if (entity == ignore || !takes_part(world, entity)) {
                return;
            }
            if (const auto* group = obstacles_of(world, entity); group != nullptr) {
                touch_obstacles(*group, body, [&](std::size_t /*index*/, const Hit& hit) {
                    found.push_back(Overlap{entity, hit});
                });
            }
            const std::optional<Shape> shape = shape_of(world, entity);
            if (!shape.has_value()) {
                return;
            }
            if (const std::optional<Hit> hit = touch(*shape, body); hit.has_value()) {
                found.push_back(Overlap{entity, *hit});
            }
        });
    return found;
}

/// The Solids' shapes (of those that take part, but `ignore`'s) that the rounded shape `space` goes
/// into: gathered once, to try many places within `space` against them alone (with `touch`).
[[nodiscard]] inline std::vector<Shape> shapes_in(const ecs::World& world, const Shape& space,
                                                  ecs::Entity ignore = {}) {
    std::vector<Shape> found;
    const auto keep = [&found, &space](const Shape& shape) {
        if (touch(shape, space).has_value()) {
            found.push_back(shape);
        }
    };
    world.each<const Solid, const transform3d::Position>(
        [&](ecs::Entity entity, const Solid& /*solid*/, const transform3d::Position& /*at*/) {
            if (entity == ignore || !takes_part(world, entity)) {
                return;
            }
            if (const auto* group = obstacles_of(world, entity); group != nullptr) {
                group->near(space.center.x - space.radius, space.center.z - space.radius,
                            space.center.x + space.radius, space.center.z + space.radius,
                            [&keep](std::size_t /*index*/, const transform3d::Obstacle& obstacle) {
                                keep(shape_of(obstacle));
                            });
            }
            if (const std::optional<Shape> shape = shape_of(world, entity); shape.has_value()) {
                keep(*shape);
            }
        });
    return found;
}

/// Whether the rounded shape `body` would go into no Solid but `ignore`'s, sinking less than
/// `slack` into any (a shape resting on a floor touches it by a hair).
[[nodiscard]] inline bool is_free(const ecs::World& world, const Shape& body,
                                  ecs::Entity ignore = {}, float slack = 0.0F) {
    return std::ranges::all_of(overlaps(world, body, ignore), [slack](const Overlap& overlap) {
        return overlap.hit.depth <= slack;
    });
}

/// Where a ray meets a surface: how far along it, and the direction the surface faces there.
struct RayEntry {
    float distance = 0.0F;
    Vec3 normal;
};

/// Where the ray from `origin` going `way` (of length 1) enters the turned box `box`; nothing
/// when it misses it, or starts inside it.
[[nodiscard]] inline std::optional<RayEntry> ray_into_box(const Shape& box, Vec3 origin,
                                                          Vec3 way) noexcept {
    const Quat back = conjugate(box.orientation);
    const Vec3 from = rotate(back, origin - box.center);
    const Vec3 dir = rotate(back, way);
    const std::array<float, 3> start{from.x, from.y, from.z};
    const std::array<float, 3> step{dir.x, dir.y, dir.z};
    const std::array<float, 3> half{box.half.x, box.half.y, box.half.z};
    float enter = -1e30F;
    float leave = 1e30F;
    std::array<float, 3> face{};
    // NOLINTBEGIN(cppcoreguidelines-pro-bounds-constant-array-index): i is below 3, the size
    // of the arrays.
    for (std::size_t i = 0; i < 3U; i += 1U) {
        if (std::abs(step[i]) < 1e-9F) {
            if (std::abs(start[i]) > half[i]) {
                return std::nullopt; // alongside the slab, outside it
            }
            continue;
        }
        const float first = (-half[i] - start[i]) / step[i];
        const float second = (half[i] - start[i]) / step[i];
        const float nearer = std::min(first, second);
        if (nearer > enter) {
            enter = nearer;
            face = {};
            face[i] = step[i] > 0.0F ? -1.0F : 1.0F;
        }
        leave = std::min(leave, std::max(first, second));
    }
    // NOLINTEND(cppcoreguidelines-pro-bounds-constant-array-index)
    if (enter > leave || enter < 0.0F) {
        return std::nullopt; // missed, behind, or from inside
    }
    return RayEntry{enter, rotate(box.orientation, Vec3{face[0], face[1], face[2]})};
}

/// Where the ray enters the sphere of radius `radius` around `center` (from outside).
[[nodiscard]] inline std::optional<RayEntry> ray_into_ball(Vec3 center, float radius, Vec3 origin,
                                                           Vec3 way) noexcept {
    const Vec3 gap = origin - center;
    const float along = dot(gap, way);
    const float outside = dot(gap, gap) - (radius * radius);
    const float room = (along * along) - outside;
    if (outside <= 0.0F || room < 0.0F) {
        return std::nullopt;
    }
    const float distance = -along - std::sqrt(room);
    if (distance < 0.0F) {
        return std::nullopt;
    }
    return RayEntry{distance, normalize((origin + (way * distance)) - center)};
}

/// Where the ray enters the rounded shape `shape` (a sphere or an upright capsule: the union of
/// an upright cylinder and a sphere at each end), from outside.
[[nodiscard]] inline std::optional<RayEntry> ray_into_round(const Shape& shape, Vec3 origin,
                                                            Vec3 way) noexcept {
    const Vec3 core = shape.core_at(origin.y);
    if (length(origin - core) <= shape.radius) {
        return std::nullopt; // from inside
    }
    std::optional<RayEntry> best;
    const auto keep = [&best](std::optional<RayEntry> entry) {
        if (entry.has_value() && (!best.has_value() || entry->distance < best->distance)) {
            best = entry;
        }
    };
    keep(ray_into_ball(shape.core_at(shape.center.y + shape.reach), shape.radius, origin, way));
    if (shape.reach > 0.0F) {
        keep(ray_into_ball(shape.core_at(shape.center.y - shape.reach), shape.radius, origin, way));
        // The side of the cylinder, seen from above.
        const float gap_x = origin.x - shape.center.x;
        const float gap_z = origin.z - shape.center.z;
        const float flat = (way.x * way.x) + (way.z * way.z);
        const float along = (gap_x * way.x) + (gap_z * way.z);
        const float outside = (gap_x * gap_x) + (gap_z * gap_z) - (shape.radius * shape.radius);
        const float room = (along * along) - (flat * outside);
        if (flat > 1e-12F && room >= 0.0F) {
            const float distance = (-along - std::sqrt(room)) / flat;
            const float y = origin.y + (way.y * distance);
            if (distance >= 0.0F && std::abs(y - shape.center.y) <= shape.reach) {
                keep(RayEntry{distance, normalize(Vec3{gap_x + (way.x * distance), 0.0F,
                                                       gap_z + (way.z * distance)})});
            }
        }
    }
    return best;
}

/// Where the ray from `origin` going `way` (of length 1) enters `shape` within `reach`: a relief is
/// met from above only.
[[nodiscard]] inline std::optional<RayEntry> ray_into(const Shape& shape, Vec3 origin, Vec3 way,
                                                      float reach) noexcept {
    if (shape.relief != nullptr) {
        const auto met = shape.relief->ray(origin, way, reach);
        return met.has_value() ? std::optional(RayEntry{met->distance, met->normal}) : std::nullopt;
    }
    return shape.box ? ray_into_box(shape, origin, way) : ray_into_round(shape, origin, way);
}

/// What a ray meets first.
struct RayHit {
    ecs::Entity entity;
    float distance = 0.0F; ///< From the ray's origin.
    Vec3 point;
    Vec3 normal; ///< The direction the surface faces there.
};

/// The first shape (a Box, Capsule, Sphere or relief of an entity that takes part, Solid or not)
/// that the ray from `origin` towards `way` meets within `reach`, among the entities
/// `accept(entity)` takes: a look, a shot, a line of sight. A shape the ray starts inside is not
/// seen (the body of whoever looks).
template <typename Accept>
[[nodiscard]] std::optional<RayHit> raycast(const ecs::World& world, Vec3 origin, Vec3 way,
                                            float reach, Accept accept) {
    if (dot(way, way) <= 1e-12F) {
        return std::nullopt;
    }
    way = normalize(way);
    std::optional<RayHit> best;
    world.each<const transform3d::Position>(
        [&](ecs::Entity entity, const transform3d::Position& /*at*/) {
            if (!takes_part(world, entity) || !accept(entity)) {
                return;
            }
            const auto look_at = [&](const Shape& shape) {
                const std::optional<RayEntry> entry = ray_into(shape, origin, way, reach);
                if (entry.has_value() && entry->distance <= reach &&
                    (!best.has_value() || entry->distance < best->distance)) {
                    best = RayHit{entity, entry->distance, origin + (way * entry->distance),
                                  entry->normal};
                }
            };
            if (const auto* group = obstacles_of(world, entity); group != nullptr) {
                const Vec3 end = origin + (way * reach);
                group->near(std::min(origin.x, end.x), std::min(origin.z, end.z),
                            std::max(origin.x, end.x), std::max(origin.z, end.z),
                            [&](std::size_t /*index*/, const transform3d::Obstacle& obstacle) {
                                look_at(shape_of(obstacle));
                            });
            }
            if (const std::optional<Shape> shape = shape_of(world, entity); shape.has_value()) {
                look_at(*shape);
            }
        });
    return best;
}

/// The first shape of any entity that the ray meets within `reach`.
[[nodiscard]] inline std::optional<RayHit> raycast(const ecs::World& world, Vec3 origin, Vec3 way,
                                                   float reach) {
    return raycast(world, origin, way, reach, [](ecs::Entity /*entity*/) { return true; });
}

} // namespace ge::mod::collision3d
