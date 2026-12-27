#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/launch3d/launch3d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <cstdint>
#include <optional>

namespace ge::mod::launch3d {

namespace {

constexpr std::uint32_t held = 0;
constexpr std::uint32_t flying = 1;
constexpr std::uint32_t grounded = 2;
constexpr std::uint32_t afloat = 3;
constexpr std::uint32_t coming_back = 4;

/// The actions of the game.
struct Output {
    app::Actions* actions = nullptr;
    const app::ActionNames* names = nullptr;

    [[nodiscard]] bool pressed(std::uint32_t action) const {
        return actions != nullptr && names != nullptr && action < names->names.size() &&
               actions->pressed(names->names[action]);
    }

    void raise(std::uint32_t action) const {
        if (actions != nullptr && names != nullptr && action < names->names.size()) {
            actions->raise(names->names[action]);
        }
    }
};

Output output_of(ecs::World& world) {
    return {world.resource<app::Actions>(), world.resource<app::ActionNames>()};
}

/// Where the entity that answers to `name` is; nothing when there is none.
std::optional<Vec3> place_of(const ecs::World& world, const tag::Tagged& tagged,
                             std::uint32_t name) {
    const ecs::Entity entity = tagged.find(name);
    const auto* position = entity.is_null() ? nullptr : world.get<transform3d::Position>(entity);
    return position == nullptr ? std::nullopt : std::optional(transform3d::vec(*position));
}

void put(transform3d::Position& position, Vec3 at) {
    position.x = at.x;
    position.y = at.y;
    position.z = at.z;
}

void push(transform3d::Velocity& velocity, Vec3 speed) {
    velocity.x = speed.x;
    velocity.y = speed.y;
    velocity.z = speed.z;
}

/// How far apart two points are along the ground.
float flat_distance(Vec3 a, Vec3 b) {
    return math::hypot(a.x - b.x, a.z - b.z);
}

/// The velocity a throw starts with: where the thrower looks, raised by lift.
Vec3 thrown_speed(const ecs::World& world, const tag::Tagged& tagged, const Thrown& thrown) {
    ecs::Entity aim = tagged.find(thrown.aim);
    aim = aim.is_null() ? tagged.find(thrown.from) : aim;
    const Quat turned = aim.is_null() ? Quat{} : transform3d::orientation_of(world, aim);
    const Vec3 front = rotate(turned, {0.0F, 0.0F, -1.0F});
    const Vec3 side = rotate(turned, {1.0F, 0.0F, 0.0F});
    Vec3 way = rotate(Quat::axis_angle(side, radians(thrown.lift)), front);
    if (front.y > 0.0F && (front.x * way.x) + (front.z * way.z) < 0.0F) {
        way = {0.0F, 1.0F, 0.0F}; // raised past the vertical: straight up, not backwards
    }
    const float power = std::clamp(thrown.power, 0.0F, 1.0F);
    return way * (thrown.min_speed + ((thrown.max_speed - thrown.min_speed) * power));
}

/// Starts to come back from where it is.
void call_back(Thrown& thrown, const transform3d::Position& at) {
    thrown.state = coming_back;
    thrown.rest_x = at.x;
    thrown.rest_y = at.y;
    thrown.rest_z = at.z;
}

/// Comes to rest where it is.
void rest(Thrown& thrown, std::uint32_t state, transform3d::Position& at,
          transform3d::Velocity& velocity) {
    thrown.state = state;
    thrown.rest_x = at.x;
    thrown.rest_y = at.y;
    thrown.rest_z = at.z;
    push(velocity, {});
}

/// Keeps what flies within reach of the thrower: at the end of its line, it only falls.
void hold_in_reach(const Thrown& thrown, Vec3 home, transform3d::Position& at,
                   transform3d::Velocity& velocity) {
    const float distance = flat_distance(transform3d::vec(at), home);
    if (thrown.reach <= 0.0F || distance <= thrown.reach) {
        return;
    }
    const float share = thrown.reach / distance;
    at.x = home.x + ((at.x - home.x) * share);
    at.z = home.z + ((at.z - home.z) * share);
    velocity.x = 0.0F;
    velocity.z = 0.0F;
}

/// One tick of flight, once it has moved: what it meets stops it.
void meet(Thrown& thrown, const collision3d::Contacts* contacts, transform3d::Position& at,
          transform3d::Velocity& velocity, const Output& out) {
    if (contacts != nullptr && contacts->touching > 0U) {
        rest(thrown, grounded, at, velocity);
        out.raise(thrown.landed_action);
    } else if (at.y <= thrown.surface && velocity.y <= 0.0F) {
        at.y = thrown.surface;
        rest(thrown, afloat, at, velocity);
        out.raise(thrown.surface_action);
    } else if (thrown.flight_max > 0.0F && thrown.flown >= thrown.flight_max) {
        call_back(thrown, at);
        push(velocity, {});
    }
}

/// Where something at rest is now: drawn in towards the point under `home`, and dipped.
Vec3 drawn_place(const Thrown& thrown, Vec3 home) {
    const Vec3 from{thrown.rest_x, thrown.rest_y, thrown.rest_z};
    Vec3 at = lerp(from, {home.x, from.y, home.z}, std::clamp(thrown.drawn, 0.0F, 1.0F));
    at.y -= thrown.dip;
    return at;
}

/// One tick of the way back; true once it is home.
bool come_back(Thrown& thrown, Vec3 home, float step) {
    const Vec3 at{thrown.rest_x, thrown.rest_y, thrown.rest_z};
    const Vec3 gap = home - at;
    const float left = length(gap);
    const float most = std::max(thrown.back_speed, 0.1F) * step;
    const Vec3 next = left <= most ? home : at + (gap * (most / left));
    thrown.rest_x = next.x;
    thrown.rest_y = next.y;
    thrown.rest_z = next.z;
    return left <= most;
}

} // namespace

void launch(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    const float step = time == nullptr ? 0.0F : time->fixed_delta;
    const Output out = output_of(world);
    const tag::Tagged tagged = tag::tagged(world);
    world.each<Thrown, transform3d::Position, transform3d::Velocity>(
        [&](ecs::Entity entity, Thrown& thrown, transform3d::Position& at,
            transform3d::Velocity& velocity) {
            const bool idle = world.has<transform2d::Disabled>(entity);
            if (!idle && thrown.state == held && out.pressed(thrown.action)) {
                if (const std::optional<Vec3> from = place_of(world, tagged, thrown.from)) {
                    put(at, *from);
                }
                push(velocity, thrown_speed(world, tagged, thrown));
                thrown.state = flying;
                thrown.flown = 0.0F;
                thrown.throws += 1U;
                out.raise(thrown.thrown_action);
            } else if (!idle && thrown.state != held && thrown.state != coming_back &&
                       out.pressed(thrown.back)) {
                call_back(thrown, at);
            }
            if (thrown.state == flying) {
                velocity.y -= thrown.gravity * step;
                const float kept = std::max(1.0F - (thrown.drag * step), 0.0F);
                push(velocity, Vec3{velocity.x, velocity.y, velocity.z} * kept);
                thrown.flown += step;
            } else {
                push(velocity, {});
            }
        });
}

void land(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    const float step = time == nullptr ? 0.0F : time->fixed_delta;
    const Output out = output_of(world);
    const tag::Tagged tagged = tag::tagged(world);
    world.each<Thrown, transform3d::Position, transform3d::Velocity>(
        [&](ecs::Entity entity, Thrown& thrown, transform3d::Position& at,
            transform3d::Velocity& velocity) {
            // With no one to hold it, home is where it is.
            const Vec3 home = place_of(world, tagged, thrown.from).value_or(transform3d::vec(at));
            if (thrown.state == flying) {
                hold_in_reach(thrown, home, at, velocity);
                meet(thrown, world.get<collision3d::Contacts>(entity), at, velocity, out);
            } else if (thrown.state == grounded || thrown.state == afloat) {
                put(at, drawn_place(thrown, home));
            } else if (thrown.state == coming_back) {
                const bool back = come_back(thrown, home, step);
                put(at, {thrown.rest_x, thrown.rest_y, thrown.rest_z});
                if (back) {
                    thrown.state = held;
                    out.raise(thrown.held_action);
                }
            } else {
                put(at, home);
            }
            thrown.distance = flat_distance(transform3d::vec(at), home);
        });
}

} // namespace ge::mod::launch3d
