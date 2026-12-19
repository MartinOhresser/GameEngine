#include "ge/app/time.hpp"
#include "ge/core/random.hpp"
#include "ge/mod/gravity2d/gravity2d.gen.hpp"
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

/// `speed` after one step of `pull` along an axis: at most `terminal` in the
/// direction of the pull (a terminal of 0 or less means no limit).
float pulled(float speed, float pull, float step, float terminal) {
    speed += pull * step;
    if (terminal <= 0.0F) {
        return speed;
    }
    if (pull > 0.0F) {
        return std::min(speed, terminal);
    }
    return pull < 0.0F ? std::max(speed, -terminal) : speed;
}

struct WellAt {
    float x = 0.0F;
    float y = 0.0F;
    float strength = 0.0F;
    float reach = 0.0F;
    float body = 0.0F;
};

/// Where an entity falls: a direction (unit length) and how hard, toward a Well or along x and y.
struct Fall {
    float dir_x = 0.0F;
    float dir_y = 0.0F;
    float strength = 0.0F;
    bool to_well = false;
    float share = 1.0F; ///< of its full pull: less inside the body of its Well
};

/// The nearest Well that reaches (x, y), or none (strength 0).
Fall toward_wells(const std::vector<WellAt>& wells, float x, float y) {
    Fall fall;
    float nearest = 0.0F;
    for (const WellAt& well : wells) {
        const float dx = well.x - x;
        const float dy = well.y - y;
        const float distance = std::sqrt((dx * dx) + (dy * dy));
        const bool reaches = well.reach <= 0.0F || distance <= well.reach;
        if (!reaches || distance <= 0.0F || (fall.to_well && distance >= nearest)) {
            continue;
        }
        nearest = distance;
        // Inside its body, less and less toward the middle.
        const float share = well.body > 0.0F ? std::min(distance / well.body, 1.0F) : 1.0F;
        fall = Fall{dx / distance, dy / distance, well.strength * share, true, share};
    }
    return fall;
}

/// The fall along x and y, as a direction and a strength.
Fall straight(const Gravity& gravity) {
    const float strength = std::sqrt((gravity.x * gravity.x) + (gravity.y * gravity.y));
    if (strength <= 0.0F) {
        return Fall{};
    }
    return Fall{gravity.x / strength, gravity.y / strength, strength, false};
}

/// Toward a Well: the pull, then at most terminal along it (the speed across it is kept).
void fall_toward(const Fall& fall, float terminal, float step, transform2d::Velocity& velocity) {
    velocity.x += fall.dir_x * fall.strength * step;
    velocity.y += fall.dir_y * fall.strength * step;
    const float along = (velocity.x * fall.dir_x) + (velocity.y * fall.dir_y);
    if (terminal > 0.0F && along > terminal) {
        velocity.x -= (along - terminal) * fall.dir_x;
        velocity.y -= (along - terminal) * fall.dir_y;
    }
}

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

std::vector<WellAt> wells_of(ecs::World& world) {
    std::vector<WellAt> wells;
    world.each<const Well, const transform2d::Position>(
        [&](ecs::Entity entity, const Well& well, const transform2d::Position& at) {
            // Off, or without any strength (a world dug away), it pulls nothing.
            if (!world.has<transform2d::Disabled>(entity) && well.strength > 0.0F) {
                wells.push_back(WellAt{at.x, at.y, well.strength, well.reach, well.body});
            }
        });
    return wells;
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
    topple.turning += topple.accel * (0.2F + std::sin(leaning)) * step;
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

void pull(ecs::World& world) {
    const float step = world.resource<app::Time>()->fixed_delta * transform2d::world_speed(world);
    const std::vector<WellAt> wells = wells_of(world);
    world.each<Gravity, transform2d::Velocity>([&](ecs::Entity entity, Gravity& gravity,
                                                   transform2d::Velocity& velocity) {
        // An entity slowed on its own (transform2d.SpeedScale) falls as slowly as it moves.
        const auto* own = world.get<transform2d::SpeedScale>(entity);
        const float scaled = own == nullptr ? step : step * own->factor;
        Fall fall;
        if (const auto* at = world.get<transform2d::Position>(entity);
            gravity.wells && at != nullptr) {
            fall = toward_wells(wells, at->x, at->y);
        }
        gravity.pulled = fall.to_well;
        if (fall.to_well) {
            fall_toward(fall, gravity.terminal_speed, scaled, velocity);
        } else {
            velocity.x = pulled(velocity.x, gravity.x, scaled, gravity.terminal_speed);
            velocity.y = pulled(velocity.y, gravity.y, scaled, gravity.terminal_speed);
            fall = straight(gravity);
        }
        if (auto* rotation = world.get<transform2d::Rotation>(entity);
            gravity.orient && rotation != nullptr) {
            // At the very middle the share is 0: barely turning, not at once.
            const float most =
                gravity.turn > 0.0F ? std::max(gravity.turn * scaled * fall.share, 1.0e-6F) : 0.0F;
            orient(*rotation, fall, most);
        }
    });
}

} // namespace ge::mod::gravity2d
