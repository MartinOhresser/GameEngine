#include "ge/app/input.hpp"
#include "ge/app/lists.hpp"
#include "ge/app/render.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/settings.hpp"
#include "ge/app/time.hpp"
#include "ge/app/viewport.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/camera3d/camera3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <numbers>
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
    const float flat = math::cos(p) * distance;
    return center + Vec3{math::sin(y) * flat, math::sin(p) * distance, math::cos(y) * flat};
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

/// How much of a Shake the player wants, from 0 to 1.
float wanted(const ecs::World& world, const Shake& shake) {
    const auto* lists = world.resource<app::ListNames>();
    const auto* settings = world.resource<app::Settings>();
    if (lists == nullptr || settings == nullptr) {
        return 1.0F;
    }
    const std::string_view key = lists->name("setting", shake.setting);
    if (key.empty()) {
        return 1.0F;
    }
    return static_cast<float>(std::clamp<std::int64_t>(settings->get_int(key, 100), 0, 100)) /
           100.0F;
}

/// How much of a Shake reaches the eye, from 0 to 1.
float felt(const ecs::World& world, ecs::Entity entity, const Shake& shake, Vec3 eye) {
    const auto* position = world.get<transform3d::Position>(entity);
    if (shake.reach <= 0.0F || position == nullptr) {
        return 1.0F;
    }
    const float away = length(transform3d::vec(*position) - eye);
    return std::clamp(1.0F - (away / shake.reach), 0.0F, 1.0F);
}

/// A wave in [-1, 1] at `seconds`: two rates out of step, so that it never looks regular.
/// `phase` tells the axes apart.
float tremble(float seconds, float speed, float phase) {
    const float a = seconds * speed * 2.0F * std::numbers::pi_v<float>;
    return (0.6F * math::sin(a + phase)) + (0.4F * math::sin((2.37F * a) + (1.9F * phase)));
}

/// The view, trembling by every Shake under way.
void shaken(ecs::World& world, app::View3D& view) {
    const auto* time = world.resource<app::Time>();
    const float ticks =
        time == nullptr ? 0.0F
                        : static_cast<float>(time->tick) + (time->interpolate ? time->alpha : 0.0F);
    const float seconds = time == nullptr ? 0.0F : ticks * time->fixed_delta;
    Vec3 turn;
    Vec3 move;
    world.each<const Shake>([&](ecs::Entity entity, const Shake& shake) {
        const float level = std::clamp(shake.now, 0.0F, 1.0F);
        const float share =
            level * level * wanted(world, shake) * felt(world, entity, shake, view.eye);
        if (share <= 0.0F) {
            return;
        }
        const auto wave = [&](float phase) { return tremble(seconds, shake.speed, phase); };
        turn += Vec3{wave(0.0F), wave(2.1F), wave(4.4F)} * (share * radians(shake.turn));
        move += Vec3{wave(1.3F), wave(3.5F), wave(5.2F)} * (share * shake.move);
    });
    if (turn == Vec3{} && move == Vec3{}) {
        return;
    }
    // In the axes of the eye: pitch around its right, yaw around its up, roll around its way.
    const Vec3 ahead = normalize(view.target - view.eye);
    const Vec3 right = normalize(cross(ahead, view.up));
    const Vec3 up = cross(right, ahead);
    const Quat turned = Quat::axis_angle(right, turn.x) * Quat::axis_angle(up, turn.y) *
                        Quat::axis_angle(ahead, turn.z);
    const float distance = length(view.target - view.eye);
    view.eye += (right * move.x) + (up * move.y) + (ahead * move.z);
    view.target = view.eye + (rotate(turned, ahead) * distance);
    view.up = rotate(turned, up);
}

} // namespace

void jolt(ecs::World& world) {
    const auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    const float step = world.resource<app::Time>()->fixed_delta;
    world.each<Shake>([&](ecs::Entity entity, Shake& shake) {
        shake.now = std::max(shake.now - (shake.decay * step), 0.0F);
        const bool pressed = actions != nullptr && names != nullptr &&
                             shake.action < names->names.size() &&
                             actions->pressed(names->names[shake.action]);
        if (pressed && !world.has<transform2d::Disabled>(entity)) {
            shake.now = std::min(shake.now + shake.amount, 1.0F);
        }
    });
}

void view(ecs::World& world) {
    std::optional<app::View3D> seen = view_of(world, true);
    if (!seen.has_value()) {
        return;
    }
    shaken(world, *seen);
    if (auto* kept = world.resource<app::View3D>(); kept != nullptr) {
        *kept = *seen;
    } else {
        world.insert_resource(*seen);
    }
    if (auto* backend = world.resource<app::RenderBackend>(); backend != nullptr) {
        backend->renderer().set_view3d(*seen);
    }
}

void recall(ecs::World& world) {
    // (A new game is heard and seen as it is until its view is first drawn; one taken up again
    // had a view already, which a copy of the world does not hold.)
    const auto* time = world.resource<app::Time>();
    if (time != nullptr && time->tick > 0 && world.resource<app::View3D>() == nullptr) {
        view(world);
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
