#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/rigid3d/rigid3d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform2d/world_speed.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::mod::rigid3d {

namespace {

/// The value of the action an entity names, or of the default one when it names none.
float value_of(const app::Actions& actions, const app::ActionNames* names, std::uint32_t action,
               std::string_view fallback) {
    if (names != nullptr && action < names->names.size()) {
        return actions.value(names->names[action]);
    }
    return actions.value(fallback);
}

/// The flat front and right of the entity that answers to `frame`: the world's -Z and X without
/// one. An entity that looks straight down has the top of its view as its front.
std::pair<Vec3, Vec3> flat_axes(ecs::World& world, std::uint32_t frame) {
    const ecs::Entity holder = tag::find(world, frame);
    if (holder.is_null()) {
        return {{0.0F, 0.0F, -1.0F}, {1.0F, 0.0F, 0.0F}};
    }
    const Quat turned = transform3d::orientation_of(world, holder);
    Vec3 front = rotate(turned, Vec3{0.0F, 0.0F, -1.0F});
    front.y = 0.0F;
    if (dot(front, front) < 1e-6F) {
        front = rotate(turned, Vec3{0.0F, 1.0F, 0.0F});
        front.y = 0.0F;
    }
    front = normalize(front);
    return {front, cross(front, Vec3{0.0F, 1.0F, 0.0F})};
}

/// The direction an entity's ground faces, and whether it stands on any (flat ground for an
/// entity without Contacts).
std::pair<Vec3, bool> ground_of(const ecs::World& world, ecs::Entity entity) {
    const auto* contacts = world.get<collision3d::Contacts>(entity);
    if (contacts == nullptr) {
        return {{0.0F, 1.0F, 0.0F}, true};
    }
    return {normalize(Vec3{contacts->ground_x, contacts->ground_y, contacts->ground_z}),
            contacts->grounded};
}

/// The part of `v` along the plane that faces `normal`.
Vec3 along_plane(Vec3 v, Vec3 normal) {
    return v - (normal * dot(v, normal));
}

} // namespace

void push(ecs::World& world) {
    const auto* actions = world.resource<app::Actions>();
    if (actions == nullptr) {
        return;
    }
    const auto* names = world.resource<app::ActionNames>();
    const float step = world.resource<app::Time>()->fixed_delta * transform2d::world_speed(world);
    world.each<const Push, transform3d::Velocity>(
        [&](ecs::Entity entity, const Push& push, transform3d::Velocity& speed) {
            if (world.has<transform2d::Disabled>(entity)) {
                return;
            }
            const float x = value_of(*actions, names, push.action_x, "move_x");
            const float y = value_of(*actions, names, push.action_y, "move_y");
            if (x == 0.0F && y == 0.0F) {
                return;
            }
            const auto [front, right] = flat_axes(world, push.frame);
            const auto [normal, grounded] = ground_of(world, entity);
            Vec3 wanted = ((right * x) + (front * -y)) * push.force;
            wanted = grounded ? along_plane(wanted, normal) : wanted * push.air;
            const Vec3 before{speed.x, speed.y, speed.z};
            Vec3 after = before + (wanted * step);
            if (push.max_speed > 0.0F) {
                // Along the ground, never faster than max_speed by pushing (nor slower than it
                // already went).
                const Vec3 flat_before = along_plane(before, normal);
                const Vec3 flat_after = along_plane(after, normal);
                const float most = std::max(push.max_speed, length(flat_before));
                const float now = length(flat_after);
                if (now > most) {
                    after = (after - flat_after) + (flat_after * (most / now));
                }
            }
            speed = {after.x, after.y, after.z};
        });
}

void fall(ecs::World& world) {
    const float step = world.resource<app::Time>()->fixed_delta * transform2d::world_speed(world);
    world.each<const Body, transform3d::Velocity>(
        [&](ecs::Entity entity, const Body& body, transform3d::Velocity& speed) {
            if (world.has<transform2d::Disabled>(entity)) {
                return;
            }
            speed.y -= body.gravity * step;
            const float kept = std::max(0.0F, 1.0F - (body.drag * step));
            speed = {speed.x * kept, speed.y * kept, speed.z * kept};
        });
}

void roll(ecs::World& world) {
    const float step = world.resource<app::Time>()->fixed_delta * transform2d::world_speed(world);
    std::vector<std::pair<ecs::Entity, transform3d::Orientation>> unturned;
    world.each<Roll, const transform3d::Velocity>([&](ecs::Entity entity, Roll& roll,
                                                      const transform3d::Velocity& speed) {
        const auto [normal, grounded] = ground_of(world, entity);
        if (grounded && roll.radius > 0.0F) {
            // Rolling without sliding: the spin that moves the contact point at the speed.
            const Vec3 spin =
                cross(normal, along_plane(Vec3{speed.x, speed.y, speed.z}, normal)) / roll.radius;
            roll.spin_x = spin.x;
            roll.spin_y = spin.y;
            roll.spin_z = spin.z;
        }
        const Vec3 spin{roll.spin_x, roll.spin_y, roll.spin_z};
        if (auto* turned = world.get<transform3d::Orientation>(entity); turned != nullptr) {
            const Quat next =
                integrate(Quat{turned->x, turned->y, turned->z, turned->w}, spin, step);
            *turned = {next.x, next.y, next.z, next.w};
        } else {
            const Quat next = integrate(Quat{}, spin, step);
            unturned.emplace_back(entity, transform3d::Orientation{next.x, next.y, next.z, next.w});
        }
    });
    for (const auto& [entity, orientation] : unturned) {
        static_cast<void>(world.insert(entity, orientation));
    }
}

} // namespace ge::mod::rigid3d
