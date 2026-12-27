// Going after something at a steady speed, and circling around it.

#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/follow2d/follow2d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <cmath>
#include <cstdint>
#include <numbers>

namespace ge::mod::follow2d {

namespace {

constexpr float radians = std::numbers::pi_v<float> / 180.0F;

/// The way and the speed a Chase wants this tick.
struct Want {
    float x = 0.0F;
    float y = 0.0F;
};

/// Turns (x, y) by `angle` radians.
void turned(float& x, float& y, float angle) {
    const float c = math::cos(angle);
    const float s = math::sin(angle);
    const float old_x = x;
    x = old_x * c - y * s;
    y = old_x * s + y * c;
}

/// How far the entity strays from its way now, in radians: each entity in its own time.
float stray(const Chase& chase, ecs::Entity entity, double seconds) {
    if (chase.sway == 0.0F || chase.sway_period <= 0.0F) {
        return 0.0F;
    }
    constexpr double golden = 0.618033988749895;
    const double turns = seconds / static_cast<double>(chase.sway_period) +
                         golden * static_cast<double>(entity.index());
    const double phase = (turns - std::floor(turns)) * 2.0 * std::numbers::pi;
    return chase.sway * radians * static_cast<float>(math::sin(phase));
}

/// Moves the clock of the charges on; whether the entity stands before one, and whether it
/// charges.
struct Rush {
    bool waiting = false;
    bool charging = false;
};

Rush rush_of(Chase& chase, float step) {
    if (chase.rush_every <= 0.0F) {
        return {};
    }
    const float start = chase.rush_every + chase.rush_pause;
    chase.clock += step;
    if (chase.clock >= start + chase.rush_time) {
        chase.clock = 0.0F;
    }
    return {chase.clock >= chase.rush_every && chase.clock < start, chase.clock >= start};
}

Want want_of(Chase& chase, ecs::Entity entity, float dx, float dy, const app::Time& time) {
    const float distance = math::hypot(dx, dy);
    const Rush rush = rush_of(chase, time.fixed_delta);
    const bool charged = chase.rushing;
    chase.rushing = rush.charging;
    if (rush.charging && charged) {
        return {chase.dir_x * chase.rush_speed, chase.dir_y * chase.rush_speed};
    }
    if (distance > 0.0F) {
        chase.dir_x = dx / distance;
        chase.dir_y = dy / distance;
    }
    if (rush.charging) {
        return {chase.dir_x * chase.rush_speed, chase.dir_y * chase.rush_speed};
    }
    if (rush.waiting || distance <= chase.stop || distance == 0.0F ||
        (chase.reach > 0.0F && distance > chase.reach)) {
        return {};
    }
    const double seconds = static_cast<double>(time.tick) * static_cast<double>(time.fixed_delta);
    turned(chase.dir_x, chase.dir_y, stray(chase, entity, seconds));
    return {chase.dir_x * chase.speed, chase.dir_y * chase.speed};
}

/// Takes the velocity to the one wanted, at once or by at most `accel` a second.
void steer(transform2d::Velocity& velocity, const Want& want, float most) {
    const float dx = want.x - velocity.x;
    const float dy = want.y - velocity.y;
    const float change = math::hypot(dx, dy);
    if (most <= 0.0F || change <= most) {
        velocity.x = want.x;
        velocity.y = want.y;
        return;
    }
    velocity.x += dx / change * most;
    velocity.y += dy / change * most;
}

/// The place of the entity a ring turns around, or null.
const transform2d::Position* middle_of(const ecs::World& world, const tag::Tagged& tagged,
                                       ecs::Entity entity, const Orbit& orbit) {
    ecs::Entity target;
    if (orbit.owner) {
        const auto* owner = world.get<transform2d::Owner>(entity);
        target = owner == nullptr ? ecs::Entity{} : ecs::Entity::from_link(owner->entity);
    } else {
        target = tagged.find(orbit.target);
    }
    return target.is_null() || !world.is_alive(target) ? nullptr
                                                       : world.get<transform2d::Position>(target);
}

/// Switches the entity off while it has no place on its ring, and on again when it gets one.
void seat(const ecs::World& world, ecs::Commands& commands, ecs::Entity entity, bool seated) {
    const bool off = world.has<transform2d::Disabled>(entity);
    if (seated == !off) {
        return;
    }
    if (seated) {
        commands.remove<transform2d::Disabled>(entity);
        commands.remove<transform2d::Hidden>(entity);
    } else {
        commands.insert(entity, transform2d::Disabled{});
        commands.insert(entity, transform2d::Hidden{});
    }
}

} // namespace

void chase(ecs::World& world) {
    const tag::Tagged tagged = tag::tagged(world);
    const app::Time& time = *world.resource<app::Time>();
    world.each<Chase, transform2d::Velocity, const transform2d::Position>(
        [&](ecs::Entity entity, Chase& chase, transform2d::Velocity& velocity,
            const transform2d::Position& position) {
            if (world.has<transform2d::Disabled>(entity)) {
                return;
            }
            const ecs::Entity target = tagged.find(chase.target);
            const auto* place =
                target.is_null() ? nullptr : world.get<transform2d::Position>(target);
            Want want;
            if (place != nullptr) {
                want = want_of(chase, entity, place->x - position.x, place->y - position.y, time);
            }
            steer(velocity, want, chase.accel * time.fixed_delta);
        });
}

void orbit(ecs::World& world) {
    const tag::Tagged tagged = tag::tagged(world);
    const float step = world.resource<app::Time>()->fixed_delta;
    auto& commands = *world.resource<ecs::Commands>();
    world.each<Orbit, transform2d::Position>(
        [&](ecs::Entity entity, Orbit& orbit, transform2d::Position& position) {
            constexpr float circle = 360.0F;
            orbit.angle = std::fmod(orbit.angle + orbit.speed * step, circle);
            const bool seated = orbit.rank < orbit.count;
            seat(world, commands, entity, seated);
            const auto* middle = middle_of(world, tagged, entity, orbit);
            if (middle == nullptr || !seated) {
                return;
            }
            const float share = static_cast<float>(orbit.rank) / static_cast<float>(orbit.count);
            const float angle = (orbit.angle + circle * share) * radians;
            position.x = middle->x + orbit.radius * math::cos(angle);
            position.y = middle->y + orbit.radius * math::sin(angle);
        });
}

} // namespace ge::mod::follow2d
