#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/transform2d/drawn.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform2d/world_speed.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/ground.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <utility>
#include <vector>

namespace ge::mod::transform3d {

void integrate(ecs::World& world) {
    const float step = world.resource<app::Time>()->fixed_delta * transform2d::world_speed(world);
    world.each<Position, const Velocity>(
        [step](ecs::Entity /*entity*/, Position& position, const Velocity& velocity) {
            position.x += velocity.x * step;
            position.y += velocity.y * step;
            position.z += velocity.z * step;
        });
}

namespace {

/// Tipped over towards lean_yaw, without spinning.
Quat leaning(const Attach& part) {
    const float yaw = radians(part.lean_yaw);
    // Front is -Z turned by yaw; what tips towards it turns around its right, clockwise.
    const Vec3 right{math::cos(yaw), 0.0F, -math::sin(yaw)};
    return Quat::axis_angle(right, -radians(part.lean));
}

} // namespace

void attach(ecs::World& world) {
    auto* commands = world.resource<ecs::Commands>();
    if (commands == nullptr) {
        return;
    }
    world.each<const Attach, const transform2d::Owner>([&](ecs::Entity entity, const Attach& part,
                                                           const transform2d::Owner& owner) {
        const ecs::Entity whole = ecs::Entity::from_link(owner.entity);
        if (!world.is_alive(whole)) {
            if (owner.entity != 0U && part.despawn_with_owner) {
                commands->despawn(entity);
            }
            return;
        }
        const auto* at = world.get<Position>(whole);
        auto* position = world.get<Position>(entity);
        if (at == nullptr || position == nullptr) {
            return;
        }
        const Quat base = orientation_of(world, whole);
        const Quat turned =
            normalize(base * leaning(part) * Quat::euler_degrees(part.yaw, part.pitch, part.roll));
        const Vec3 offset = rotate(part.around ? turned : base, {part.x, part.y, part.z});
        position->x = at->x + offset.x;
        position->y = at->y + offset.y;
        position->z = at->z + offset.z;
        const Orientation now{turned.x, turned.y, turned.z, turned.w};
        if (auto* orientation = world.get<Orientation>(entity); orientation != nullptr) {
            *orientation = now;
        } else {
            commands->insert(entity, now);
        }
    });
}

void bring_to_plane(ecs::World& world) {
    std::vector<std::pair<ecs::Entity, transform2d::Position>> missing;
    world.each<const ToPlane, const Position>(
        [&](ecs::Entity entity, const ToPlane& plane, const Position& position) {
            if (plane.scale == 0.0F) {
                return;
            }
            const transform2d::Position flat{position.x / plane.scale, position.z / plane.scale};
            if (auto* now = world.get<transform2d::Position>(entity); now != nullptr) {
                *now = flat;
            } else {
                missing.emplace_back(entity, flat);
            }
        });
    for (const auto& [entity, position] : missing) {
        static_cast<void>(world.insert(entity, position));
    }
}

void remember(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    if (time == nullptr || !time->interpolate) {
        return; // tests and scenarios draw the last tick as it is
    }
    auto* trail = world.resource<Trail>();
    if (trail == nullptr) {
        trail = &world.insert_resource(Trail{});
    }
    trail->snap_distance = world.resource<Params>()->snap_distance;
    if (trail->latest.taken && trail->latest.tick == time->tick) {
        return; // no tick ran since the last look
    }
    std::swap(trail->older, trail->latest);
    PosesAt& now = trail->latest;
    now.tick = time->tick;
    now.taken = true;
    for (PosesAt::Entry& entry : now.entries) {
        entry.present = false;
    }
    world.each<const Position>([&](ecs::Entity entity, const Position& position) {
        if (entity.index() >= now.entries.size()) {
            now.entries.resize(static_cast<std::size_t>(entity.index()) + 1U);
        }
        now.entries[entity.index()] = {entity.generation(), true,
                                       Pose{vec(position), orientation_of(world, entity)}};
    });
}

void place_on_plane(ecs::World& world) {
    std::vector<std::pair<ecs::Entity, Position>> missing;
    std::vector<std::pair<ecs::Entity, Rotation>> unturned;
    world.each<const OnPlane, const transform2d::Position>(
        [&](ecs::Entity entity, const OnPlane& plane, const transform2d::Position& now) {
            if (world.get<ToPlane>(entity) != nullptr) {
                return; // its 3D Position leads
            }
            const transform2d::Position flat = transform2d::drawn_position(world, entity, now);
            Position placed{flat.x * plane.scale, plane.height, flat.y * plane.scale};
            if (plane.ground) {
                placed.y += ground_height(world, placed.x, placed.z).value_or(0.0F);
            }
            if (auto* position = world.get<Position>(entity); position != nullptr) {
                *position = placed;
            } else {
                missing.emplace_back(entity, placed);
            }
            if (!plane.turn) {
                return;
            }
            const auto* angle = world.get<transform2d::Rotation>(entity);
            // Clockwise on a 2D screen is clockwise seen from above: a negative yaw.
            const float yaw = plane.yaw - (angle == nullptr ? 0.0F : angle->angle);
            if (auto* rotation = world.get<Rotation>(entity); rotation != nullptr) {
                rotation->yaw = yaw;
            } else {
                unturned.emplace_back(entity, Rotation{yaw, 0.0F, 0.0F});
            }
        });
    for (const auto& [entity, position] : missing) {
        static_cast<void>(world.insert(entity, position));
    }
    for (const auto& [entity, rotation] : unturned) {
        static_cast<void>(world.insert(entity, rotation));
    }
}

} // namespace ge::mod::transform3d
