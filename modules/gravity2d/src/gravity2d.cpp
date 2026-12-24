#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/core/random.hpp"
#include "ge/mod/gravity2d/fall.hpp"
#include "ge/mod/gravity2d/gravity2d.gen.hpp"
#include "ge/mod/gravity2d/orbits.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/frame.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform2d/world_speed.hpp"

#include <algorithm>
#include <cmath>
#include <numbers>
#include <vector>

namespace ge::mod::gravity2d {

namespace {

/// Turns the Rotation so that the entity's down points along the fall, by at most most degrees
/// (0 or less: at once), the shortest way.
void orient(transform2d::Rotation& rotation, const Fall& fall, float most) {
    // Nothing pulls it: back upright.
    const float wanted =
        fall.strength <= 0.0F ? 0.0F : transform2d::angle_down_to(fall.dir_x, fall.dir_y);
    float gap = std::remainder(wanted - rotation.angle, 360.0F); // from -180 to 180
    if (most > 0.0F) {
        gap = std::clamp(gap, -most, most);
    }
    rotation.angle = std::remainder(rotation.angle + gap, 360.0F);
}

/// Whether something holds it up: an Attach that follows an Owner still there.
bool held(const ecs::World& world, ecs::Entity entity) {
    const auto* attach = world.get<transform2d::Attach>(entity);
    const auto* owner = world.get<transform2d::Owner>(entity);
    return attach != nullptr && owner != nullptr &&
           world.is_alive(ecs::Entity::from_link(owner->entity));
}

/// The side a Topple falls to: its own, else away from what it names (to the right of it: to the
/// right), else by chance.
int side_of(ecs::World& world, const tag::Tagged& tags, ecs::Entity entity, const Topple& topple) {
    if (topple.side != 0) {
        return topple.side < 0 ? -1 : 1;
    }
    const ecs::Entity from = tags.find(topple.away_from);
    const auto* there = from.is_null() ? nullptr : world.get<transform2d::Position>(from);
    const auto* here = world.get<transform2d::Position>(entity);
    if (there != nullptr && here != nullptr && there->x != here->x) {
        return here->x > there->x ? 1 : -1;
    }
    auto* random = world.resource<Random>();
    return random != nullptr && random->below(2U) == 0U ? -1 : 1;
}

constexpr float degrees = std::numbers::pi_v<float> / 180.0F;
constexpr float rests_below = 20.0F; // a bounce slower than this (degrees a second): it lies

/// One step of a falling Topple: its lean (degrees toward its side) and turning, landed at rest.
void fall_over(Topple& topple, float& lean, float step) {
    const float leaning = std::clamp(lean, 0.0F, 90.0F) * degrees;
    topple.turning += topple.accel * (0.2F + math::sin(leaning)) * step;
    lean += topple.turning * step;
    if (lean < topple.rest) {
        return;
    }
    lean = topple.rest;
    if (topple.turning * topple.bounce > rests_below) {
        topple.turning = -topple.turning * topple.bounce;
    } else {
        topple.turning = 0.0F;
        topple.lying = true;
    }
}

} // namespace

void topple(ecs::World& world) {
    const float step = world.resource<app::Time>()->fixed_delta * transform2d::world_speed(world);
    const tag::Tagged tags(world);
    world.each<Topple, transform2d::Rotation>(
        [&](ecs::Entity entity, Topple& topple, transform2d::Rotation& rotation) {
            if (topple.lying || (!topple.falling && held(world, entity))) {
                return;
            }
            if (!topple.falling) {
                topple.falling = true;
                topple.side = side_of(world, tags, entity, topple);
            }
            const float way = topple.side < 0 ? -1.0F : 1.0F;
            const auto* own = world.get<transform2d::SpeedScale>(entity);
            float lean = rotation.angle * way;
            fall_over(topple, lean, own == nullptr ? step : step * own->factor);
            rotation.angle = lean * way;
        });
}

void orbit(ecs::World& world) {
    const float step = world.resource<app::Time>()->fixed_delta * transform2d::world_speed(world);
    Orbits orbits(world);
    orbits.advance(step);
    for (const Orbits::Body& body : orbits.bodies()) {
        if (auto* at = world.get<transform2d::Position>(body.entity); at != nullptr) {
            *at = body.at;
        }
        if (auto* moved = world.get<Orbit>(body.entity); moved != nullptr) {
            moved->angle = body.orbit.angle;
        }
    }
}

void pull(ecs::World& world) {
    const float step = world.resource<app::Time>()->fixed_delta * transform2d::world_speed(world);
    const std::vector<WellAt> wells = wells_of(world);
    world.each<Gravity, transform2d::Velocity>([&](ecs::Entity entity, Gravity& gravity,
                                                   transform2d::Velocity& velocity) {
        // An entity slowed on its own (transform2d.SpeedScale) falls as slowly as it moves.
        const auto* own = world.get<transform2d::SpeedScale>(entity);
        const float scaled = own == nullptr ? step : step * own->factor;
        const auto* at = world.get<transform2d::Position>(entity);
        const Fall made = at == nullptr ? fall(gravity, {}, 0.0F, 0.0F, scaled, velocity)
                                        : fall(gravity, wells, at->x, at->y, scaled, velocity);
        gravity.pulled = made.to_well;
        if (auto* rotation = world.get<transform2d::Rotation>(entity);
            gravity.orient && rotation != nullptr) {
            // At the very middle the share is 0: barely turning, not at once.
            const float most =
                gravity.turn > 0.0F ? std::max(gravity.turn * scaled * made.share, 1.0e-6F) : 0.0F;
            orient(*rotation, made, most);
        }
    });
}

} // namespace ge::mod::gravity2d
