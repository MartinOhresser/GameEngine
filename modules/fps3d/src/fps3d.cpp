#include "ge/app/host.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/ecs/entity.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/collision3d/query.hpp"
#include "ge/mod/collision3d/touch.hpp"
#include "ge/mod/fps3d/fps3d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <numbers>
#include <optional>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::mod::fps3d {

namespace {

constexpr Vec3 up{0.0F, 1.0F, 0.0F};
/// How far into a Solid a body may be and still count as free: resting on a floor touches it.
constexpr float slack = 0.002F;
/// How much bigger than the body the shape is that finds the steep surfaces it leans on.
constexpr float skin = 0.02F;
/// A Walk.min_ground this low is no limit at all.
constexpr float no_min_ground = -100000.0F;

/// The actions of the game, as the systems read them.
struct Input {
    const app::Actions* actions = nullptr;
    const app::ActionNames* names = nullptr;

    /// The name of the action number `action` of the game's list, else `fallback`.
    [[nodiscard]] std::string_view name(std::uint32_t action, std::string_view fallback) const {
        if (names != nullptr && action < names->names.size()) {
            return names->names[action];
        }
        return fallback;
    }

    [[nodiscard]] float value(std::uint32_t action, std::string_view fallback) const {
        return actions == nullptr ? 0.0F : actions->value(name(action, fallback));
    }

    [[nodiscard]] bool pressed(std::uint32_t action, std::string_view fallback) const {
        return actions != nullptr && actions->pressed(name(action, fallback));
    }
};

/// Raises actions of the game.
struct Raise {
    app::Actions* actions = nullptr;
    const app::ActionNames* names = nullptr;

    void operator()(std::uint32_t action) const {
        if (actions != nullptr && names != nullptr && action < names->names.size()) {
            actions->raise(names->names[action]);
        }
    }
};

Input input_of(const ecs::World& world) {
    return Input{world.resource<app::Actions>(), world.resource<app::ActionNames>()};
}

/// A stick's tilt raised to `power`, keeping its sign.
float curved(float tilt, float power) {
    const float kept = std::clamp(tilt, -1.0F, 1.0F);
    const float shaped = math::pow(std::abs(kept), std::max(power, 0.1F));
    return kept < 0.0F ? -shaped : shaped;
}

/// The flat front of something turned by `yaw` degrees (-Z at 0).
Vec3 front_of(float yaw) {
    return rotate(Quat::euler_degrees(yaw, 0.0F, 0.0F), Vec3{0.0F, 0.0F, -1.0F});
}

/// The yaw a body walks by: its Look's, else the one of its Rotation or Orientation.
float yaw_of(const ecs::World& world, ecs::Entity entity) {
    if (const auto* look = world.get<Look>(entity); look != nullptr) {
        return look->yaw;
    }
    const Vec3 front = rotate(transform3d::orientation_of(world, entity), {0.0F, 0.0F, -1.0F});
    return math::atan2(-front.x, -front.z) * (180.0F / std::numbers::pi_v<float>);
}

/// The steepest ground a body stands on, as the up part of its direction (collision3d's
/// ground_slope).
float ground_of(const ecs::World& world) {
    const auto* params = world.resource<collision3d::Params>();
    const float slope = params == nullptr ? 50.0F : params->ground_slope;
    return math::cos(radians(std::clamp(slope, 0.0F, 90.0F)));
}

/// `from` moved towards `to` by `most` at the most.
Vec3 approach(Vec3 from, Vec3 to, float most) {
    const Vec3 gap = to - from;
    const float distance = length(gap);
    if (distance <= most || distance <= 1e-6F) {
        return to;
    }
    return from + (gap * (most / distance));
}

/// `flat`, a velocity along the ground, without what would take the body up the surfaces too
/// steep to stand on that it leans on: it cannot walk up them.
Vec3 off_steep(const ecs::World& world, ecs::Entity entity, Vec3 flat, float ground) {
    std::optional<collision3d::Shape> body = collision3d::body_of(world, entity);
    if (!body.has_value()) {
        return flat;
    }
    body->radius += skin;
    for (const collision3d::Overlap& overlap : collision3d::overlaps(world, *body, entity)) {
        const Vec3 normal = overlap.hit.normal;
        if (normal.y >= ground || normal.y <= 0.0F) {
            continue; // ground, or a wall or a ceiling: the collisions see to them
        }
        const Vec3 side = normalize(Vec3{normal.x, 0.0F, normal.z});
        const float into = dot(flat, side);
        if (into < 0.0F) {
            flat -= side * into;
        }
    }
    return flat;
}

/// What the actions ask of the body this tick along the ground: its velocity there.
Vec3 wished(const Walk& walk, const Input& input, float yaw) {
    float x = input.value(walk.move_x, "move_x");
    float y = input.value(walk.move_y, "move_y");
    const float tilt = math::hypot(x, y);
    if (tilt > 1.0F) {
        x /= tilt;
        y /= tilt;
    }
    const Vec3 front = front_of(yaw);
    const Vec3 right = cross(front, up);
    const bool running = input.value(walk.run, "run") != 0.0F;
    return ((right * x) + (front * -y)) * (running ? walk.run_speed : walk.speed);
}

/// Under this share of its pace, a body gets nowhere: it trembles or creeps along what stops it.
constexpr float creep = 0.2F;

/// Whether the body has had enough of a way that is closed: it has got nowhere for as long as its
/// patience, at this pace. It then waits for its target, at `to`, to move.
bool gives_up(WalkTo& goal, const transform3d::Position& from, const transform3d::Position& to,
              float pace, float step, const Raise& raise) {
    if (goal.patience <= 0.0F) {
        return false;
    }
    const auto from_mark = [&goal](const transform3d::Position& at) {
        return math::hypot(at.x - goal.mark_x, at.z - goal.mark_z);
    };
    if (goal.gave_up) {
        if (from_mark(to) <= std::max(goal.slack, 0.0F)) {
            return true;
        }
        goal.gave_up = false;
        goal.stuck = 0.0F;
    }
    if (goal.stuck <= 0.0F || from_mark(from) > creep * pace * goal.patience) {
        goal.mark_x = from.x;
        goal.mark_z = from.z;
        goal.stuck = 0.0F;
    }
    goal.stuck += step;
    if (goal.stuck < goal.patience) {
        return false;
    }
    goal.gave_up = true;
    goal.mark_x = to.x;
    goal.mark_z = to.z;
    raise(goal.gave_up_action);
    return true;
}

/// The way to where `goal` leads this tick along the ground: the velocity there, none once it has
/// arrived or given up.
Vec3 led(const ecs::World& world, ecs::Entity entity, const Walk& walk, WalkTo& goal,
         const tag::Tagged& tagged, float step, const Raise& raise) {
    const auto* from = world.get<transform3d::Position>(entity);
    const ecs::Entity target = tagged.find(goal.target);
    const auto* to = goal.on && world.is_alive(target) && target != entity
                         ? world.get<transform3d::Position>(target)
                         : nullptr;
    if (from == nullptr || to == nullptr) {
        goal.arrived = false;
        goal.gave_up = false;
        goal.stuck = 0.0F;
        return {};
    }
    const Vec3 way{to->x - from->x, 0.0F, to->z - from->z};
    const float distance = length(way);
    const float near = std::max(goal.stop, 0.0F);
    if (distance <= near + (goal.arrived ? std::max(goal.slack, 0.0F) : slack)) {
        if (!goal.arrived) {
            goal.arrived = true;
            raise(goal.arrived_action);
        }
        goal.gave_up = false;
        goal.stuck = 0.0F;
        return {};
    }
    goal.arrived = false;
    const float pace = goal.run ? walk.run_speed : walk.speed;
    if (gives_up(goal, *from, *to, pace, step, raise)) {
        return {};
    }
    return way * (pace / distance);
}

/// Jumps if the press is kept and the ground is good (or was a moment ago).
bool try_jump(Walk& walk, Vec3& velocity, float step) {
    walk.held = std::max(0.0F, walk.held - step);
    const bool ground_ok = walk.grounded || (walk.air_time <= walk.coyote && velocity.y <= 0.0F);
    if (walk.held <= 0.0F || !ground_ok || walk.jump_height <= 0.0F) {
        return false;
    }
    velocity.y = std::sqrt(2.0F * std::max(walk.gravity, 0.0F) * walk.jump_height);
    walk.held = 0.0F;
    walk.grounded = false;
    walk.jumps += 1U;
    return true;
}

/// Whether there is ground (no steeper than `ground`) less than `depth` under `point`, the first
/// Solid straight down. Under the middle of a body that rolls over the edge of a step, it is the
/// next step.
bool ground_under(const ecs::World& world, Vec3 point, float depth, float ground,
                  ecs::Entity self) {
    const std::optional<collision3d::RayHit> hit = collision3d::raycast(
        world, point, Vec3{0.0F, -1.0F, 0.0F}, depth, [&world, self](ecs::Entity entity) {
            return entity != self && world.has<collision3d::Solid>(entity);
        });
    return hit.has_value() && hit->normal.y >= ground;
}

/// Whether some Solid but `self` lies under (x, z) of `from`, no lower than `lowest`.
bool ground_above(const ecs::World& world, Vec3 from, float lowest, ecs::Entity self) {
    return from.y > lowest && ground_under(world, from, from.y - lowest, -1.0F, self);
}

/// `flat`, the walker's way, without what would take it where the ground under its next step is
/// lower than min_ground (a water too deep, a pit): it slides along that edge. One already beyond
/// it walks as it likes. To be asked before the way is laid along the ground: a velocity cut after
/// that would leave the collisions to push the body down the slope.
Vec3 keep_above(const ecs::World& world, ecs::Entity entity, const Walk& walk, Vec3 flat,
                float step) {
    const auto* position = world.get<transform3d::Position>(entity);
    if (position == nullptr || walk.min_ground <= no_min_ground) {
        return flat;
    }
    const Vec3 center = transform3d::vec(*position);
    const Vec3 ahead{center.x + (flat.x * step), center.y, center.z + (flat.z * step)};
    if (!ground_above(world, center, walk.min_ground, entity) ||
        ground_above(world, ahead, walk.min_ground, entity)) {
        return flat;
    }
    if (ground_above(world, {ahead.x, center.y, center.z}, walk.min_ground, entity)) {
        return {flat.x, 0.0F, 0.0F};
    }
    if (ground_above(world, {center.x, center.y, ahead.z}, walk.min_ground, entity)) {
        return {0.0F, 0.0F, flat.z};
    }
    return {0.0F, 0.0F, 0.0F};
}

/// The normal of the ground the body stands on; straight up when it stands on none.
Vec3 footing_of(const ecs::World& world, ecs::Entity entity) {
    const auto* contacts = world.get<collision3d::Contacts>(entity);
    return contacts != nullptr && contacts->grounded
               ? normalize(Vec3{contacts->ground_x, contacts->ground_y, contacts->ground_z})
               : up;
}

/// The slope it walks on: `normal`, that of the ground it stands on, when the ground straight under
/// its middle leans the same way; level when it only rests on an edge (a step, a kerb), where
/// keeping its speed would throw it off.
Vec3 slope_under(const ecs::World& world, ecs::Entity entity, Vec3 normal) {
    const std::optional<collision3d::Shape> body = collision3d::body_of(world, entity);
    if (normal.y > 0.999F || !body.has_value()) {
        return up;
    }
    const Vec3 bottom = body->center - (up * (body->reach + body->radius - 0.06F));
    const std::optional<collision3d::RayHit> hit =
        collision3d::raycast(world, bottom, Vec3{0.0F, -1.0F, 0.0F}, body->radius + 0.1F,
                             [&world, entity](ecs::Entity other) {
                                 return other != entity && world.has<collision3d::Solid>(other);
                             });
    return hit.has_value() && dot(hit->normal, normal) > 0.995F ? normal : up;
}

/// How it walked, as a level vector as long as its speed along the ground: a slope keeps only a
/// part of that speed level, which must not be taken for the speed it walked at. Never shorter than
/// the level velocity itself (a step just climbed leaves it level, on ground that leans).
Vec3 walked(Vec3 velocity, Vec3 normal) {
    const Vec3 flat{velocity.x, 0.0F, velocity.z};
    const float level = length(flat);
    if (level <= 1e-6F) {
        return flat;
    }
    return flat * std::max(length(velocity - (normal * dot(velocity, normal))) / level, 1.0F);
}

/// How much the ground rises over a unit of the map where it is no steeper than `ground` (the up
/// part of its direction).
float rise_of(float ground) {
    return std::sqrt(std::max(1.0F - (ground * ground), 0.0F)) / std::max(ground, 0.1F);
}

/// The direction of the ground (a surface no steeper than `ground`) just under `body`, among
/// `solids`; nothing when there is none.
std::optional<Vec3> footing_under(const std::vector<collision3d::Shape>& solids,
                                  collision3d::Shape body, float ground) {
    body.center.y -= skin;
    std::optional<Vec3> found;
    for (const collision3d::Shape& solid : solids) {
        const std::optional<collision3d::Hit> hit = collision3d::touch(solid, body);
        if (hit.has_value() && hit->normal.y >= ground &&
            (!found.has_value() || hit->normal.y > found->y)) {
            found = hit->normal;
        }
    }
    return found;
}

/// Whether `body` goes into none of `solids` at all.
bool clear_of(const std::vector<collision3d::Shape>& solids, const collision3d::Shape& body) {
    return std::ranges::none_of(solids, [&body](const collision3d::Shape& solid) {
        return collision3d::touch(solid, body).has_value();
    });
}

/// How much higher (or lower) `body` rests once it has gone `way` over the map, on ground it can
/// walk: no more than that ground could rise or fall on the way. Nothing when it cannot rest so: a
/// wall, a step, a drop, ground too steep. It rests touching the ground without going into it at
/// all, so that the collisions have nothing to push it out of, and so nowhere to push it to.
std::optional<float> rise_along(const ecs::World& world, ecs::Entity entity,
                                collision3d::Shape body, Vec3 way, float ground) {
    constexpr float gap = 0.002F;
    const float most = (length(way) * rise_of(ground)) + gap;
    body.center += way;
    const float start = body.center.y;
    // Everything the body could meet between the lowest and the highest place it is tried at.
    collision3d::Shape space = body;
    space.reach += most + skin;
    space.center.y -= skin;
    space.radius += gap;
    const std::vector<collision3d::Shape> solids = collision3d::shapes_in(world, space, entity);
    float low = start - most - gap;
    float high = start + most;
    body.center.y = high;
    if (!clear_of(solids, body)) {
        return std::nullopt;
    }
    body.center.y = low;
    if (clear_of(solids, body)) {
        return std::nullopt;
    }
    for (int round = 0; round < 14; round += 1) {
        body.center.y = (low + high) * 0.5F;
        (clear_of(solids, body) ? high : low) = body.center.y;
    }
    body.center.y = high;
    if (!footing_under(solids, body, ground).has_value()) {
        return std::nullopt;
    }
    return high - start;
}

/// `flat` without what takes `body`, gone `way` over the map, into what is no ground: a wall, a
/// slope too steep, the edge of a step.
Vec3 along_what_bars(const ecs::World& world, ecs::Entity entity, collision3d::Shape body, Vec3 way,
                     Vec3 flat, float ground) {
    body.center += way;
    for (const collision3d::Overlap& overlap : collision3d::overlaps(world, body, entity)) {
        const Vec3 normal = overlap.hit.normal;
        if (normal.y >= ground) {
            continue;
        }
        const Vec3 side = normalize(Vec3{normal.x, 0.0F, normal.z});
        const float into = dot(flat, side);
        if (into < 0.0F) {
            flat -= side * into;
        }
    }
    return flat;
}

/// The velocity of a sure-footed body on ground: `flat` over the map, as on a level floor, and the
/// height the ground asks for.
Vec3 footed(const ecs::World& world, ecs::Entity entity, Vec3 flat, float step, float ground) {
    const std::optional<collision3d::Shape> body = collision3d::body_of(world, entity);
    if (!body.has_value() || step <= 0.0F) {
        return flat;
    }
    // Once as it is wished, then along what bars the way.
    for (int attempt = 0; attempt < 2 && dot(flat, flat) > 0.0F; attempt += 1) {
        const Vec3 way = flat * step;
        if (const std::optional<float> rise = rise_along(world, entity, *body, way, ground)) {
            return {flat.x, *rise / step, flat.z};
        }
        flat = along_what_bars(world, entity, *body, way, flat, ground);
    }
    return flat;
}

/// `flat`, a velocity along the ground it stands on, at the same speed, pressed onto it by a tick
/// of gravity so that it keeps touching it (the collisions take that part away).
Vec3 pressed_along(Vec3 flat, Vec3 normal, float gravity, float step) {
    Vec3 along = flat - (normal * dot(flat, normal));
    const float wanted = length(flat);
    const float got = length(along);
    if (got > 1e-6F) {
        along = along * (wanted / got);
    }
    return along - (normal * (std::max(gravity, 0.0F) * step));
}

/// The velocity of one Walk for this tick, which would go at `target` along the ground.
void steer(const ecs::World& world, ecs::Entity entity, Walk& walk, transform3d::Velocity& speed,
           Vec3 target, float step, float ground) {
    Vec3 velocity{speed.x, speed.y, speed.z};
    const bool asked = dot(target, target) > 0.0F;
    const Vec3 normal = footing_of(world, entity);
    Vec3 flat{velocity.x, 0.0F, velocity.z};
    if (walk.grounded) {
        // A sure-footed walker's speed is the one over the map: no slope to undo.
        flat =
            approach(walk.sure_footed ? flat : walked(velocity, slope_under(world, entity, normal)),
                     target, (asked ? walk.acceleration : walk.braking) * step);
    } else if (asked) {
        flat = approach(flat, target, walk.acceleration * std::max(walk.air, 0.0F) * step);
    }
    flat = keep_above(world, entity, walk, flat, step);
    walk.wish_x = flat.x;
    walk.wish_z = flat.z;
    flat = off_steep(world, entity, flat, ground);
    if (try_jump(walk, velocity, step)) {
        velocity = {flat.x, velocity.y, flat.z};
    } else if (walk.grounded) {
        velocity = walk.sure_footed ? footed(world, entity, flat, step, ground)
                                    : pressed_along(flat, normal, walk.gravity, step);
    } else {
        velocity = {flat.x, velocity.y - (walk.gravity * step), flat.z};
    }
    speed = {velocity.x, velocity.y, velocity.z};
}

/// The lowest height, from 0 to `top`, at which `body` placed above `base` goes into no Solid
/// (but `self`); nothing when it does even at `top`.
std::optional<float> lowest_free(const ecs::World& world, collision3d::Shape body, Vec3 base,
                                 float top, ecs::Entity self) {
    body.center = base + (up * top);
    if (!collision3d::is_free(world, body, self, slack)) {
        return std::nullopt;
    }
    body.center = base;
    if (collision3d::is_free(world, body, self, slack)) {
        return 0.0F;
    }
    float low = 0.0F;
    float high = top;
    for (int round = 0; round < 10; round += 1) {
        const float middle = (low + high) * 0.5F;
        body.center = base + (up * middle);
        if (collision3d::is_free(world, body, self, slack)) {
            high = middle;
        } else {
            low = middle;
        }
    }
    return high;
}

/// Whether `body` stands on ground (a surface no steeper than `ground`) just under it.
bool on_ground(const ecs::World& world, collision3d::Shape body, float ground, ecs::Entity self) {
    body.center.y -= skin;
    const std::vector<collision3d::Overlap> found = collision3d::overlaps(world, body, self);
    return std::ranges::any_of(found, [ground](const collision3d::Overlap& overlap) {
        return overlap.hit.normal.y >= ground;
    });
}

/// Lifts the body onto what stopped it if that is a step: something no higher than step_height
/// with ground on top, and room above it. True when it did.
bool climb_step(const ecs::World& world, ecs::Entity entity, Walk& walk, Vec3& center,
                Vec3& velocity, float ground) {
    const Vec3 wish{walk.wish_x, 0.0F, walk.wish_z};
    const float wanted = length(wish);
    if (!walk.grounded || walk.step_height <= 0.0F || wanted < 1e-3F) {
        return false;
    }
    const Vec3 way = wish / wanted;
    if (dot(Vec3{velocity.x, 0.0F, velocity.z}, way) >= wanted * 0.5F) {
        return false; // not stopped
    }
    std::optional<collision3d::Shape> body = collision3d::body_of(world, entity);
    if (!body.has_value()) {
        return false;
    }
    // Just past where it is stopped, its centre above what stopped it.
    const Vec3 ahead = center + (way * (body->radius + 0.05F));
    const std::optional<float> lift = lowest_free(world, *body, ahead, walk.step_height, entity);
    if (!lift.has_value() || *lift < 0.01F) {
        return false;
    }
    body->center = ahead + (up * *lift);
    if (!on_ground(world, *body, ground, entity)) {
        return false; // a steep slope, not a step
    }
    body->center = center + (up * *lift);
    if (!collision3d::is_free(world, *body, entity, slack)) {
        return false;
    }
    center.y += *lift;
    velocity = {wish.x, 0.0F, wish.z};
    walk.stepped = *lift;
    return true;
}

/// Whether a sure-footed body still stands: it rests on the ground without going into it, so that
/// the collisions do not see it there. Says so in its Contacts, as they would.
bool still_stands(ecs::World& world, ecs::Entity entity, const Walk& walk, float ground) {
    const std::optional<collision3d::Shape> body = collision3d::body_of(world, entity);
    if (!walk.sure_footed || !walk.grounded || !body.has_value()) {
        return false;
    }
    collision3d::Shape space = *body;
    space.center.y -= skin;
    const std::optional<Vec3> footing =
        footing_under(collision3d::shapes_in(world, space, entity), *body, ground);
    if (!footing.has_value()) {
        return false;
    }
    if (auto* contacts = world.get<collision3d::Contacts>(entity); contacts != nullptr) {
        contacts->grounded = true;
        contacts->ground_x = footing->x;
        contacts->ground_y = footing->y;
        contacts->ground_z = footing->z;
    }
    return true;
}

/// Keeps the body to the ground it walked off going down a slope or a step. True when it did.
bool keep_down(const ecs::World& world, ecs::Entity entity, Walk& walk, Vec3& center,
               Vec3& velocity, float ground) {
    // Rising no faster than walking up the steepest ground gives (the top of a hill, walked over at
    // speed); what throws it up (a spring, a blast) throws harder.
    const float walked_up = math::hypot(walk.wish_x, walk.wish_z) *
                            std::sqrt(std::max(1.0F - (ground * ground), 0.0F)) /
                            std::max(ground, 0.1F);
    if (!walk.grounded || walk.step_height <= 0.0F || velocity.y > walked_up + 0.01F) {
        return false;
    }
    std::optional<collision3d::Shape> body = collision3d::body_of(world, entity);
    if (!body.has_value()) {
        return false;
    }
    const Vec3 base = center - (up * walk.step_height);
    const std::optional<float> free = lowest_free(world, *body, base, walk.step_height, entity);
    if (!free.has_value() || *free <= 0.0F) {
        return false; // nothing under it within a step: it falls
    }
    const float drop = walk.step_height - *free;
    body->center = center - (up * drop);
    // Resting on an edge it rolls over, it keeps to the ground if there is some under its
    // middle (stairs whose steps are shorter than it is wide), but not on a steep slope. The
    // probe starts a hair above its lowest point.
    const Vec3 bottom = body->center - (up * (body->reach + body->radius - 0.06F));
    if (!on_ground(world, *body, ground, entity) &&
        !ground_under(world, bottom, walk.step_height * 1.5F, ground, entity)) {
        return false;
    }
    center.y -= drop;
    velocity.y = std::min(velocity.y, 0.0F);
    walk.stepped = -drop;
    return true;
}

/// The oldest entity with a component `C`.
template <typename C>
ecs::Entity oldest(ecs::World& world) {
    ecs::Entity found;
    world.each<const C>([&found](ecs::Entity entity, const C& /*component*/) {
        if (found.is_null()) {
            found = entity;
        }
    });
    return found;
}

/// The entity answering to `tag`, else the oldest with a `C`.
template <typename C>
ecs::Entity named_or_oldest(ecs::World& world, std::uint32_t tag) {
    const ecs::Entity named = tag::find(world, tag);
    return named.is_null() ? oldest<C>(world) : named;
}

/// Sets the Rotation of `entity`, or remembers to add it.
void turn(ecs::World& world, ecs::Entity entity, transform3d::Rotation rotation,
          std::vector<std::pair<ecs::Entity, transform3d::Rotation>>& unturned) {
    if (auto* now = world.get<transform3d::Rotation>(entity); now != nullptr) {
        *now = rotation;
    } else {
        unturned.emplace_back(entity, rotation);
    }
}

void add_rotations(ecs::World& world,
                   const std::vector<std::pair<ecs::Entity, transform3d::Rotation>>& unturned) {
    for (const auto& [entity, rotation] : unturned) {
        static_cast<void>(world.insert(entity, rotation));
    }
}

/// Holds the eye back from the height of a carried body; hands what is left to the offset that
/// settles once the body moves by itself.
void ride_out(Eye& eye, bool carried, float height, float step) {
    if (!carried) {
        eye.offset += eye.lag;
        eye.lag = 0.0F;
    } else if (eye.followed && eye.heave_ease > 0.0F) {
        eye.lag += eye.last_height - height;
        eye.lag *= 1.0F - std::min(step / eye.heave_ease, 1.0F);
    } else {
        eye.lag = 0.0F;
    }
    eye.last_height = height;
    eye.followed = true;
}

/// Puts one Eye at the eyes of its body.
void place_eye(ecs::World& world, ecs::Entity entity, Eye& eye, transform3d::Position& at,
               float step, std::vector<std::pair<ecs::Entity, transform3d::Rotation>>& unturned) {
    const ecs::Entity body = named_or_oldest<Look>(world, eye.body);
    const auto* position = body.is_null() ? nullptr : world.get<transform3d::Position>(body);
    if (position == nullptr) {
        return;
    }
    const auto* look = world.get<Look>(body);
    const auto* walk = world.get<Walk>(body);
    const auto* velocity = world.get<transform3d::Velocity>(body);
    // The sway grows while the body walks on ground, and fades when it stops.
    float walking = 0.0F;
    float pace = 0.0F;
    if (walk != nullptr && walk->grounded && velocity != nullptr) {
        pace = math::hypot(velocity->x, velocity->z);
        walking = walk->speed > 0.0F ? std::clamp(pace / walk->speed, 0.0F, 1.0F) : 0.0F;
    }
    eye.sway += std::clamp(walking - eye.sway, -5.0F * step, 5.0F * step);
    const float pi = std::numbers::pi_v<float>;
    eye.phase = std::remainder(eye.phase + (pi * pace * step / std::max(eye.step_length, 0.01F)),
                               2.0F * pi);
    eye.step_side = eye.sway * math::sin(eye.phase);
    eye.step_dip = eye.sway * (0.5F - (0.5F * math::cos(2.0F * eye.phase)));
    if (walk != nullptr) {
        eye.offset -= walk->stepped;
    }
    ride_out(eye, velocity == nullptr, position->y, step);
    eye.offset *= 1.0F - std::clamp(eye.settle, 0.0F, 1.0F);
    const float yaw = look != nullptr ? look->yaw : 0.0F;
    const float pitch = look != nullptr ? look->pitch : 0.0F;
    const float dip = eye.bob * eye.step_dip;
    const float side = 0.5F * eye.bob * eye.step_side;
    const Vec3 right = cross(front_of(yaw), up);
    const Vec3 place = transform3d::vec(*position) +
                       (up * (eye.height + eye.lag + eye.offset - dip)) + (right * side);
    at = {place.x, place.y, place.z};
    turn(world, entity, transform3d::Rotation{yaw, pitch, 0.0F}, unturned);
}

/// Puts one Carried entity in front of its eye.
void place_carried(ecs::World& world, ecs::Entity entity, const Carried& carried,
                   transform3d::Position& at,
                   std::vector<std::pair<ecs::Entity, transform3d::Rotation>>& unturned) {
    const ecs::Entity eye = named_or_oldest<Eye>(world, carried.eye);
    const auto* position = eye.is_null() ? nullptr : world.get<transform3d::Position>(eye);
    if (position == nullptr) {
        return;
    }
    float yaw = 0.0F;
    float pitch = 0.0F;
    if (const auto* rotation = world.get<transform3d::Rotation>(eye); rotation != nullptr) {
        yaw = rotation->yaw;
        pitch = rotation->pitch;
    }
    const Quat turned = Quat::euler_degrees(yaw, pitch, 0.0F);
    const Vec3 place =
        transform3d::vec(*position) + rotate(turned, Vec3{carried.x, carried.y, -carried.z});
    at = {place.x, place.y, place.z};
    turn(world, entity, transform3d::Rotation{yaw + carried.yaw, pitch + carried.pitch, 0.0F},
         unturned);
}

} // namespace

void look(ecs::World& world) {
    const Input input = input_of(world);
    const float step = world.resource<app::Time>()->fixed_delta;
    std::vector<std::pair<ecs::Entity, transform3d::Rotation>> unturned;
    world.each<Look>([&](ecs::Entity entity, Look& look) {
        if (!world.has<transform2d::Disabled>(entity)) {
            const float moved_x = input.value(look.look_x, "look_x");
            const float moved_y = input.value(look.look_y, "look_y");
            const float tilt_x = curved(input.value(look.turn_x, "turn_x"), look.curve);
            const float tilt_y = curved(input.value(look.turn_y, "turn_y"), look.curve);
            const float sign = look.invert ? -1.0F : 1.0F;
            look.yaw -= (moved_x * look.sensitivity) + (tilt_x * look.turn_speed * step);
            look.pitch -= sign * ((moved_y * look.sensitivity) + (tilt_y * look.turn_speed * step));
        }
        look.yaw = std::remainder(look.yaw, 360.0F);
        look.pitch = std::clamp(look.pitch, std::min(look.min_pitch, look.max_pitch),
                                std::max(look.min_pitch, look.max_pitch));
        turn(world, entity, transform3d::Rotation{look.yaw, 0.0F, 0.0F}, unturned);
    });
    add_rotations(world, unturned);
}

void walk(ecs::World& world) {
    const Input input = input_of(world);
    const float step = world.resource<app::Time>()->fixed_delta;
    const float ground = ground_of(world);
    const Raise raise{world.resource<app::Actions>(), world.resource<app::ActionNames>()};
    const tag::Tagged tagged = tag::tagged(world);
    world.each<Walk, transform3d::Velocity>([&](ecs::Entity entity, Walk& walk,
                                                transform3d::Velocity& speed) {
        if (world.has<transform2d::Disabled>(entity)) {
            // Frozen where it is: nothing stops a disabled body, so it must not drift.
            speed = transform3d::Velocity{};
            return;
        }
        if (auto* goal = world.get<WalkTo>(entity); goal != nullptr) {
            const Vec3 wish = led(world, entity, walk, *goal, tagged, step, raise);
            steer(world, entity, walk, speed, wish, step, ground);
            return;
        }
        if (input.pressed(walk.jump, "jump")) {
            walk.held = std::max(walk.buffer, step);
        }
        steer(world, entity, walk, speed, wished(walk, input, yaw_of(world, entity)), step, ground);
    });
    // Carried by something else, a body has no speed of its own: its walk starts anew after.
    world.each<Walk>([&](ecs::Entity entity, Walk& walk) {
        if (!world.has<transform3d::Velocity>(entity)) {
            walk.wish_x = 0.0F;
            walk.wish_z = 0.0F;
            walk.held = 0.0F;
            walk.air_time = 0.0F;
            walk.stepped = 0.0F;
            walk.grounded = false;
        }
    });
}

void climb(ecs::World& world) {
    const float step = world.resource<app::Time>()->fixed_delta;
    const float ground = ground_of(world);
    world.each<Walk, transform3d::Position, transform3d::Velocity>(
        [&](ecs::Entity entity, Walk& walk, transform3d::Position& position,
            transform3d::Velocity& speed) {
            walk.stepped = 0.0F;
            if (world.has<transform2d::Disabled>(entity)) {
                return;
            }
            Vec3 center = transform3d::vec(position);
            Vec3 velocity{speed.x, speed.y, speed.z};
            const auto* contacts = world.get<collision3d::Contacts>(entity);
            bool grounded = contacts != nullptr && contacts->grounded;
            // A step climbed, the ground a sure-footed body rests on, or the ground kept under the
            // feet going down.
            if (climb_step(world, entity, walk, center, velocity, ground) ||
                (!grounded && (still_stands(world, entity, walk, ground) ||
                               keep_down(world, entity, walk, center, velocity, ground)))) {
                grounded = true;
            }
            walk.grounded = grounded;
            walk.air_time = grounded ? 0.0F : walk.air_time + step;
            if (grounded) {
                walk.stride += math::hypot(velocity.x, velocity.z) * step;
            }
            position = {center.x, center.y, center.z};
            speed = {velocity.x, velocity.y, velocity.z};
        });
}

void follow(ecs::World& world) {
    const float step = world.resource<app::Time>()->fixed_delta;
    std::vector<std::pair<ecs::Entity, transform3d::Rotation>> unturned;
    world.each<Eye, transform3d::Position>(
        [&](ecs::Entity entity, Eye& eye, transform3d::Position& at) {
            place_eye(world, entity, eye, at, step, unturned);
        });
    add_rotations(world, unturned);
    unturned.clear();
    world.each<const Carried, transform3d::Position>(
        [&](ecs::Entity entity, const Carried& carried, transform3d::Position& at) {
            place_carried(world, entity, carried, at, unturned);
        });
    add_rotations(world, unturned);
}

void capture(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    const bool paused = time != nullptr && time->paused; // what is on the screen then is a menu
    bool wanted = false;
    world.each<const Look>([&](ecs::Entity entity, const Look& look) {
        if (look.capture && !paused && !world.has<transform2d::Disabled>(entity)) {
            wanted = true;
        }
    });
    if (auto* request = world.resource<app::PointerCapture>(); request != nullptr) {
        request->wanted = wanted;
    } else if (wanted) {
        world.insert_resource(app::PointerCapture{wanted});
    }
}

} // namespace ge::mod::fps3d
