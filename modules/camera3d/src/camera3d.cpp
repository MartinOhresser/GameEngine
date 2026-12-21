#include "ge/app/input.hpp"
#include "ge/app/render.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/app/viewport.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/camera3d/camera3d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <optional>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::mod::camera3d {

namespace {

/// The value of the action number `action` of the game's list, or 0 when it names none.
float value_of(const app::Actions* actions, const app::ActionNames* names, std::uint32_t action) {
    if (actions == nullptr || names == nullptr || action >= names->names.size()) {
        return 0.0F;
    }
    return actions->value(names->names[action]);
}

/// The oldest entity with a Target and a Position.
ecs::Entity target_of(ecs::World& world) {
    ecs::Entity found;
    world.each<const Target, const transform3d::Position>(
        [&found](ecs::Entity entity, const Target& /*target*/,
                 const transform3d::Position& /*position*/) {
            if (found.is_null()) {
                found = entity;
            }
        });
    return found;
}

/// The point the camera looks at now (the Target's Position, the LookAt point of `camera`), or
/// nothing.
std::optional<Vec3> aim_of(ecs::World& world, ecs::Entity camera, bool drawn) {
    const ecs::Entity target = target_of(world);
    if (!target.is_null()) {
        const auto& position = *world.get<transform3d::Position>(target);
        return drawn ? transform3d::drawn_pose(world, target, position).position
                     : transform3d::vec(position);
    }
    if (const auto* look = world.get<LookAt>(camera); look != nullptr) {
        return Vec3{look->x, look->y, look->z};
    }
    return std::nullopt;
}

/// Where an orbit at `yaw` and `pitch` degrees, `distance` from `center`, puts the eye.
Vec3 orbit_eye(Vec3 center, float yaw, float pitch, float distance) {
    const float y = radians(yaw);
    const float p = radians(pitch);
    const float flat = std::cos(p) * distance;
    return center + Vec3{std::sin(y) * flat, std::sin(p) * distance, std::cos(y) * flat};
}

} // namespace

void orbit(ecs::World& world) {
    const auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    const float step = world.resource<app::Time>()->fixed_delta;
    std::vector<std::pair<ecs::Entity, transform3d::Rotation>> unturned;
    world.each<Orbit, transform3d::Position>(
        [&](ecs::Entity entity, Orbit& orbit, transform3d::Position& position) {
            orbit.yaw += value_of(actions, names, orbit.yaw_action) * orbit.yaw_speed * step;
            orbit.yaw = std::remainder(orbit.yaw, 360.0F);
            orbit.pitch += value_of(actions, names, orbit.pitch_action) * orbit.pitch_speed * step;
            orbit.pitch = std::clamp(orbit.pitch, std::min(orbit.min_pitch, orbit.max_pitch),
                                     std::max(orbit.min_pitch, orbit.max_pitch));
            orbit.distance += value_of(actions, names, orbit.zoom_action) * orbit.zoom_speed * step;
            orbit.distance =
                std::clamp(orbit.distance, std::min(orbit.min_distance, orbit.max_distance),
                           std::max(orbit.min_distance, orbit.max_distance));
            const std::optional<Vec3> aim = aim_of(world, entity, false);
            if (aim.has_value()) {
                const Vec3 center{orbit.center_x, orbit.center_y, orbit.center_z};
                const float follow = orbit.placed ? std::clamp(orbit.follow, 0.0F, 1.0F) : 1.0F;
                const Vec3 moved = lerp(center, *aim, follow);
                orbit.center_x = moved.x;
                orbit.center_y = moved.y;
                orbit.center_z = moved.z;
                orbit.placed = true;
            }
            const Vec3 eye = orbit_eye({orbit.center_x, orbit.center_y, orbit.center_z}, orbit.yaw,
                                       orbit.pitch, orbit.distance);
            position = {eye.x, eye.y, eye.z};
            const transform3d::Rotation turned{orbit.yaw, -orbit.pitch, 0.0F};
            if (auto* rotation = world.get<transform3d::Rotation>(entity); rotation != nullptr) {
                *rotation = turned;
            } else {
                unturned.emplace_back(entity, turned);
            }
        });
    for (const auto& [entity, rotation] : unturned) {
        static_cast<void>(world.insert(entity, rotation));
    }
}

namespace {

/// What the oldest Camera sees: between two ticks with `drawn` (what is drawn), else at this tick
/// (what the simulation knows). Nothing without a Camera.
std::optional<app::View3D> view_of(ecs::World& world, bool drawn) {
    ecs::Entity camera;
    world.each<const Camera, const transform3d::Position>(
        [&camera](ecs::Entity entity, const Camera& /*camera*/,
                  const transform3d::Position& /*position*/) {
            if (camera.is_null()) {
                camera = entity;
            }
        });
    if (camera.is_null()) {
        return std::nullopt;
    }
    const Camera& lens = *world.get<Camera>(camera);
    app::View3D view;
    view.fov_y = lens.fov;
    view.z_near = lens.near_clip;
    view.z_far = lens.far_clip;
    view.ortho_height = lens.ortho_height;
    const auto* orbit = world.get<Orbit>(camera);
    const std::optional<Vec3> aim = aim_of(world, camera, drawn);
    if (orbit != nullptr && orbit->placed) {
        // Between two ticks, the orbit goes round the drawn target at its own angles.
        const Vec3 center = orbit->follow >= 1.0F && aim.has_value()
                                ? *aim
                                : Vec3{orbit->center_x, orbit->center_y, orbit->center_z};
        view.eye = orbit_eye(center, orbit->yaw, orbit->pitch, orbit->distance);
        view.target = center + Vec3{0.0F, lens.look_y, 0.0F};
    } else {
        const auto& position = *world.get<transform3d::Position>(camera);
        const transform3d::Pose pose =
            drawn ? transform3d::drawn_pose(world, camera, position)
                  : transform3d::Pose{transform3d::vec(position),
                                      transform3d::orientation_of(world, camera)};
        view.eye = pose.position;
        view.target = aim.has_value()
                          ? *aim + Vec3{0.0F, lens.look_y, 0.0F}
                          : pose.position + rotate(pose.orientation, {0.0F, 0.0F, -1.0F});
    }
    if (length(view.target - view.eye) <= 1e-5F) {
        view.target = view.eye + Vec3{0.0F, 0.0F, -1.0F};
    }
    return view;
}

/// Where the ray through the pixel (`x`, `y`) of a `width` by `height` view meets the plane
/// at `height_of_plane`, if it does in front of the eye.
std::optional<Vec3> ground_under(const app::View3D& view, float width, float height, float x,
                                 float y, float height_of_plane) {
    if (width <= 0.0F || height <= 0.0F) {
        return std::nullopt;
    }
    const Mat4 unproject = inverse(view.view_projection(width / height));
    const float nx = ((2.0F * x) / width) - 1.0F;
    const float ny = 1.0F - ((2.0F * y) / height);
    const auto at_depth = [&](float depth) {
        const std::array<float, 4> clip = unproject.clip({nx, ny, depth});
        return Vec3{clip[0], clip[1], clip[2]} / clip[3];
    };
    const Vec3 from = at_depth(0.0F);
    const Vec3 way = at_depth(1.0F) - from;
    if (std::abs(way.y) < 1e-6F) {
        return std::nullopt;
    }
    const float t = (height_of_plane - from.y) / way.y;
    if (t < 0.0F) {
        return std::nullopt;
    }
    return from + (way * t);
}

} // namespace

void view(ecs::World& world) {
    const std::optional<app::View3D> seen = view_of(world, true);
    if (!seen.has_value()) {
        return;
    }
    if (auto* kept = world.resource<app::View3D>(); kept != nullptr) {
        *kept = *seen;
    } else {
        world.insert_resource(*seen);
    }
    if (auto* backend = world.resource<app::RenderBackend>(); backend != nullptr) {
        backend->renderer().set_view3d(*seen);
    }
}

void point(ecs::World& world) {
    auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    const auto* viewport = world.resource<app::Viewport>();
    if (actions == nullptr || names == nullptr || viewport == nullptr) {
        return;
    }
    const std::optional<app::View3D> seen = view_of(world, false);
    world.each<Pointer>([&](ecs::Entity /*entity*/, Pointer& pointer) {
        pointer.hit = false;
        if (!seen.has_value() || pointer.ground_x >= names->names.size() ||
            pointer.ground_y >= names->names.size()) {
            return;
        }
        const auto read = [&](std::uint32_t action, std::string_view fallback) {
            return actions->value(
                action < names->names.size() ? std::string_view(names->names[action]) : fallback);
        };
        const std::optional<Vec3> ground =
            ground_under(*seen, static_cast<float>(viewport->width),
                         static_cast<float>(viewport->height), read(pointer.x_action, "pointer_x"),
                         read(pointer.y_action, "pointer_y"), pointer.height);
        if (!ground.has_value()) {
            return;
        }
        const float scale = pointer.scale != 0.0F ? pointer.scale : 1.0F;
        pointer.hit = true;
        pointer.x = ground->x / scale;
        pointer.y = ground->z / scale;
        actions->set(names->names[pointer.ground_x], pointer.x);
        actions->set(names->names[pointer.ground_y], pointer.y);
    });
}

} // namespace ge::mod::camera3d
