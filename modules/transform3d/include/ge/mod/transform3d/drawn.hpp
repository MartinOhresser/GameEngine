#pragma once

// Where and how to draw an entity in 3D between two ticks, as transform2d/drawn.hpp does in 2D:
// a host that draws in real time sets `app::Time::interpolate`, and the drawing modules place each
// entity between where it was one tick before and where it is now, by `app::Time::alpha`.
// Presentation only: the simulation never reads it. Header only.

#include "ge/app/time.hpp"
#include "ge/core/hash.hpp"
#include "ge/core/math3d.hpp"
#include "ge/core/state.hpp"
#include "ge/ecs/entity.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <cstdint>
#include <vector>

namespace ge::mod::transform3d {

/// Where an entity is and how it is turned.
struct Pose {
    Vec3 position;
    Quat orientation;
};

/// The pose an entity has now, from its Position and its Orientation (or else its Rotation).
[[nodiscard]] inline Quat orientation_of(const ecs::World& world, ecs::Entity entity) {
    if (const auto* turned = world.get<Orientation>(entity); turned != nullptr) {
        return normalize(Quat{turned->x, turned->y, turned->z, turned->w});
    }
    if (const auto* rotation = world.get<Rotation>(entity); rotation != nullptr) {
        return Quat::euler_degrees(rotation->yaw, rotation->pitch, rotation->roll);
    }
    return {};
}

[[nodiscard]] inline Vec3 vec(const Position& position) noexcept {
    return {position.x, position.y, position.z};
}

/// The poses of every entity at a tick, by slot index (the generation tells a reused slot apart).
struct PosesAt {
    struct Entry {
        std::uint32_t generation = 0;
        bool present = false;
        Pose pose;
    };
    std::uint64_t tick = 0;
    bool taken = false;
    std::vector<Entry> entries;

    [[nodiscard]] const Pose* find(ecs::Entity entity) const noexcept {
        if (!taken || entity.index() >= entries.size()) {
            return nullptr;
        }
        const Entry& entry = entries[entity.index()];
        return entry.present && entry.generation == entity.generation() ? &entry.pose : nullptr;
    }
};

/// The poses of the last two ticks the drawing saw, kept by the `remember` system. A resource
/// that takes no part in the fingerprint (presentation).
struct Trail {
    static constexpr AfterLoad after_load = AfterLoad::Remade;

    PosesAt latest;
    PosesAt older;
    /// A move longer than this in one tick is a jump (a respawn): drawn at once.
    float snap_distance = 0.0F;

    void hash(Hasher& /*hasher*/) const noexcept {}

    [[nodiscard]] const PosesAt& before(std::uint64_t tick) const noexcept {
        return latest.taken && latest.tick < tick ? latest : older;
    }
};

namespace detail {

[[nodiscard]] inline Pose between_ticks(const ecs::World& world, ecs::Entity entity,
                                        const Position& position) {
    const Pose now{vec(position), orientation_of(world, entity)};
    const auto* time = world.resource<app::Time>();
    const auto* trail = world.resource<Trail>();
    if (time == nullptr || trail == nullptr || !time->interpolate || world.has<OnPlane>(entity)) {
        return now;
    }
    const PosesAt& before = trail->before(time->tick);
    if (before.tick + 1U != time->tick) {
        return now; // several ticks ran at once: no single previous pose
    }
    const Pose* previous = before.find(entity);
    if (previous == nullptr) {
        return now;
    }
    if (trail->snap_distance > 0.0F &&
        length(now.position - previous->position) > trail->snap_distance) {
        return now;
    }
    return Pose{lerp(previous->position, now.position, time->alpha),
                slerp(previous->orientation, now.orientation, time->alpha)};
}

} // namespace detail

/// How far an entity leans out of its true orientation (its Flex), in the axes of the world.
[[nodiscard]] inline Quat lean_of(const ecs::World& world, ecs::Entity entity) {
    const auto* flex = world.get<Flex>(entity);
    if (flex == nullptr || (flex->lean_x == 0.0F && flex->lean_z == 0.0F)) {
        return {};
    }
    // One turn around one axis: leaning both ways at once is leaning in between.
    const Vec3 axis{radians(flex->lean_x), 0.0F, radians(flex->lean_z)};
    return Quat::axis_angle(axis, length(axis));
}

/// Where to draw `entity` and how it is turned: its pose now, or, when the host draws in real
/// time, the pose between the previous tick's and this one, `app::Time::alpha` of the way; leaned
/// over by its Flex. An entity placed from the 2D plane (OnPlane) is already where the 2D drawing
/// puts it.
[[nodiscard]] inline Pose drawn_pose(const ecs::World& world, ecs::Entity entity,
                                     const Position& position) {
    Pose pose = detail::between_ticks(world, entity, position);
    if (world.has<Flex>(entity)) {
        pose.orientation = lean_of(world, entity) * pose.orientation;
    }
    return pose;
}

/// How big an entity is drawn per axis: its Scale (or 1, 1, 1), stretched by its Flex.
[[nodiscard]] inline Vec3 scale_of(const ecs::World& world, ecs::Entity entity) {
    Vec3 size{1.0F, 1.0F, 1.0F};
    if (const auto* scale = world.get<Scale>(entity); scale != nullptr) {
        size = {scale->x, scale->y, scale->z};
    }
    if (const auto* flex = world.get<Flex>(entity); flex != nullptr) {
        size = scaled(size, {flex->wide, flex->tall, flex->wide});
    }
    return size;
}

} // namespace ge::mod::transform3d
