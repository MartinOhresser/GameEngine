#include "ge/app/input.hpp"
#include "ge/app/render.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/mod/follow2d/follow2d.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/frame.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <numbers>

namespace ge::mod::follow2d {

namespace {

/// The entity a Follow goes after: its owner, or the one that answers to its tag.
ecs::Entity target_of(const ecs::World& world, const tag::Tagged& tagged, ecs::Entity entity,
                      const Follow& follow) {
    if (!follow.owner) {
        return tagged.find(follow.target);
    }
    const auto* owner = world.get<transform2d::Owner>(entity);
    return owner == nullptr ? ecs::Entity{} : ecs::Entity::from_link(owner->entity);
}

/// The way the target goes along x (1 right, -1 left), kept while it stands still.
void track_side(const ecs::World& world, ecs::Entity target, Follow& follow) {
    constexpr float still = 1.0F;
    if (const auto* velocity = world.get<transform2d::Velocity>(target); velocity != nullptr) {
        if (velocity->x > still) {
            follow.side = 1;
        } else if (velocity->x < -still) {
            follow.side = -1;
        }
    }
}

constexpr std::uint32_t no_action = 0xFFFFFFFFU;

/// The value of an action, 0 when it names none.
float action_value(const ecs::World& world, std::uint32_t action) {
    const auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    if (action == no_action || actions == nullptr || names == nullptr ||
        action >= names->names.size()) {
        return 0.0F;
    }
    return actions->value(names->names[action]);
}

/// Turns the way (dir_x, dir_y) towards (x, y), a length of 1, by at most `most` radians.
void turn_towards(Follow& follow, float x, float y, float most) {
    const float now = math::atan2(follow.dir_y, follow.dir_x);
    float apart = math::atan2(y, x) - now;
    constexpr float pi = std::numbers::pi_v<float>;
    while (apart > pi) {
        apart -= 2.0F * pi;
    }
    while (apart < -pi) {
        apart += 2.0F * pi;
    }
    const float turned = now + std::clamp(apart, -most, most);
    follow.dir_x = math::cos(turned);
    follow.dir_y = math::sin(turned);
}

/// The entity that answers to the tag nearest to (x, y), or the null entity.
ecs::Entity nearest_to(ecs::World& world, std::uint32_t name, float x, float y) {
    ecs::Entity found;
    float best = 0.0F;
    world.each<const tag::Tag, const transform2d::Position>(
        [&](ecs::Entity entity, const tag::Tag& item, const transform2d::Position& at) {
            if (item.tag != name) {
                return;
            }
            const float apart = ((at.x - x) * (at.x - x)) + ((at.y - y) * (at.y - y));
            if (found.is_null() || apart < best) {
                found = entity;
                best = apart;
            }
        });
    return found;
}

/// The entity the way points to: the one that answers to toward (the oldest, or the nearest).
ecs::Entity goal_of(ecs::World& world, const tag::Tagged& tagged, const Follow& follow,
                    const transform2d::Position* from) {
    if (follow.toward == no_action) {
        return ecs::Entity{};
    }
    if (follow.nearest && from != nullptr) {
        return nearest_to(world, follow.toward, from->x, from->y);
    }
    return tagged.find(follow.toward);
}

/// How fast the target goes, and the way it last went (kept while it stands still), or the way
/// the actions point; turned round at most way_turn degrees a second.
void track_way(ecs::World& world, const tag::Tagged& tagged, ecs::Entity target, Follow& follow,
               float step) {
    constexpr float still = 1.0F;
    constexpr float pointing = 0.2F;
    const auto* velocity = world.get<transform2d::Velocity>(target);
    follow.speed = velocity == nullptr ? 0.0F : math::hypot(velocity->x, velocity->y);
    float x = 0.0F;
    float y = 0.0F;
    const auto* from = world.get<transform2d::Position>(target);
    const ecs::Entity goal = goal_of(world, tagged, follow, from);
    const auto* to = goal.is_null() ? nullptr : world.get<transform2d::Position>(goal);
    follow.distance = -1.0F;
    if (from != nullptr && to != nullptr) {
        x = to->x - from->x;
        y = to->y - from->y;
        follow.distance = math::hypot(x, y);
    } else if (follow.way_x != no_action || follow.way_y != no_action) {
        x = action_value(world, follow.way_x);
        y = action_value(world, follow.way_y);
    } else if (velocity != nullptr) {
        x = velocity->x;
        y = velocity->y;
    }
    const float length = math::hypot(x, y);
    const bool actions = follow.way_x != no_action || follow.way_y != no_action;
    if (length <= (actions ? pointing : still)) {
        return;
    }
    x /= length;
    y /= length;
    if (follow.way_turn <= 0.0F) {
        follow.dir_x = x;
        follow.dir_y = y;
        return;
    }
    turn_towards(follow, x, y, follow.way_turn * std::numbers::pi_v<float> / 180.0F * step);
}

/// The named point of the picture the target shows, from its Position, as it is drawn (size,
/// pivot, flip, turn); false when its atlas does not give it.
bool point_of(const ecs::World& world, ecs::Entity target, std::uint32_t point, float& x,
              float& y) {
    const auto* points = world.resource<app::AtlasPoints>();
    const auto* sprite = world.get<sprite2d::Sprite>(target);
    if (points == nullptr || sprite == nullptr) {
        return false;
    }
    const auto* at = points->at(sprite->atlas, point, sprite->frame);
    if (at == nullptr) {
        return false;
    }
    const auto& atlas = points->atlases[sprite->atlas];
    if (atlas.cell_width <= 0 || atlas.cell_height <= 0) {
        return false;
    }
    const auto* scale = world.get<transform2d::Scale>(target);
    const float factor = scale == nullptr ? 1.0F : scale->factor;
    // A size of 0 is the cell's own: one unit a pixel.
    const float width =
        (sprite->width > 0.0F ? sprite->width : static_cast<float>(atlas.cell_width)) * factor;
    const float height =
        (sprite->height > 0.0F ? sprite->height : static_cast<float>(atlas.cell_height)) * factor;
    // A flipped picture is mirrored around its middle.
    const float along = sprite->flip_x ? -at->first : at->first;
    // From the Position (the pivot) to the middle of the picture (as sprite2d puts it: by its
    // own size, not scaled), then to the point (in the picture as drawn, scaled).
    const float right = ((0.5F - sprite->pivot_x) * sprite->width) +
                        (along * width / static_cast<float>(atlas.cell_width));
    const float down = ((0.5F - sprite->pivot_y) * sprite->height) +
                       (at->second * height / static_cast<float>(atlas.cell_height));
    const transform2d::Velocity turned =
        transform2d::Frame::of(world, target).to_world(right, down);
    x = turned.x;
    y = turned.y;
    return true;
}

/// Where the follower goes from its target: its point, else its offset (turned with the target
/// when asked).
void offset_of(const ecs::World& world, ecs::Entity target, Follow& follow, float& x, float& y) {
    if (follow.point != no_action && point_of(world, target, follow.point, x, y)) {
        return;
    }
    x = follow.offset_x;
    y = follow.offset_y;
    if (follow.turn) {
        track_side(world, target, follow);
        x *= follow.side < 0 ? -1.0F : 1.0F;
    }
    if (follow.turned) {
        const transform2d::Velocity turned = transform2d::Frame::of(world, target).to_world(x, y);
        x = turned.x;
        y = turned.y;
    }
}

/// Moves the place it goes to out of the reach of the nearest entity it keeps clear of (away),
/// on its own side.
void keep_clear(ecs::World& world, const Follow& follow, const transform2d::Position& position,
                float& aim_x, float& aim_y) {
    if (follow.away == no_action || follow.away_reach <= 0.0F) {
        return;
    }
    const ecs::Entity threat = nearest_to(world, follow.away, position.x, position.y);
    const auto* at = threat.is_null() ? nullptr : world.get<transform2d::Position>(threat);
    if (at == nullptr) {
        return;
    }
    const float reach = follow.away_reach;
    const bool near_aim = math::hypot(aim_x - at->x, aim_y - at->y) < reach;
    float x = position.x - at->x;
    float y = position.y - at->y;
    const float apart = math::hypot(x, y);
    if (!near_aim && apart >= reach) {
        return;
    }
    if (follow.away_level) {
        // (Sideways only, at the height it goes to: as far as keeps it out of the reach.)
        const float side = x < 0.0F ? -1.0F : 1.0F;
        const float down = aim_y - at->y;
        aim_x = at->x + (side * std::sqrt(std::max((reach * reach) - (down * down), 0.0F)));
        return;
    }
    if (apart < 1e-3F) {
        x = 0.0F;
        y = -1.0F;
    } else {
        x /= apart;
        y /= apart;
    }
    aim_x = at->x + (x * reach);
    aim_y = at->y + (y * reach);
}

} // namespace

void follow(ecs::World& world) {
    const tag::Tagged tagged = tag::tagged(world);
    const float step = world.resource<app::Time>()->fixed_delta;
    world.each<Follow, transform2d::Position>(
        [&](ecs::Entity entity, Follow& follow, transform2d::Position& position) {
            const ecs::Entity target = target_of(world, tagged, entity, follow);
            const auto* place = target.is_null() || !world.is_alive(target)
                                    ? nullptr
                                    : world.get<transform2d::Position>(target);
            if (place == nullptr) {
                return;
            }
            float offset_x = 0.0F;
            float offset_y = 0.0F;
            offset_of(world, target, follow, offset_x, offset_y);
            track_way(world, tagged, target, follow, step);
            constexpr float degrees = 180.0F / std::numbers::pi_v<float>;
            follow.angle = math::atan2(follow.dir_y, follow.dir_x) * degrees;
            float aim_x = place->x + offset_x + follow.ahead * follow.dir_x;
            float aim_y = place->y + offset_y + follow.ahead * follow.dir_y;
            if (follow.wave_period > 0.0F && (follow.wave_x != 0.0F || follow.wave_y != 0.0F)) {
                follow.time = std::fmod(follow.time + step, follow.wave_period);
                const float turn_angle =
                    2.0F * std::numbers::pi_v<float> * follow.time / follow.wave_period;
                aim_x += follow.wave_x * math::sin(turn_angle);
                aim_y += follow.wave_y * math::sin(2.0F * turn_angle);
            }
            keep_clear(world, follow, position, aim_x, aim_y);
            const float share = std::clamp(follow.stiffness, 0.0F, 1.0F);
            position.x += (aim_x - position.x) * share;
            position.y += (aim_y - position.y) * share;
        });
}

} // namespace ge::mod::follow2d
