#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/health/damage.hpp"
#include "ge/mod/path2d/path2d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <numbers>
#include <optional>
#include <span>
#include <vector>

namespace ge::mod::path2d {

namespace {

struct Point {
    std::uint32_t path = 0;
    std::uint32_t index = 0;
    float x = 0.0F;
    float y = 0.0F;
    float wait = 0.0F;
    std::uint32_t mark = 0;
    std::optional<float> angle; ///< Where a follower looks while it waits there.
};

using Route = std::span<const Point>;

/// Every waypoint of the world, by path and then by index.
std::vector<Point> waypoints(ecs::World& world) {
    std::vector<Point> points;
    world.each<const Waypoint, const transform2d::Position>(
        [&](ecs::Entity entity, const Waypoint& waypoint, const transform2d::Position& position) {
            const auto* rotation = world.get<transform2d::Rotation>(entity);
            points.push_back({waypoint.path, waypoint.index, position.x, position.y, waypoint.wait,
                              waypoint.mark,
                              rotation == nullptr ? std::nullopt : std::optional(rotation->angle)});
        });
    std::ranges::sort(points, [](const Point& a, const Point& b) {
        return a.path != b.path ? a.path < b.path : a.index < b.index;
    });
    return points;
}

/// The points of one path, in order, as a view into the sorted list.
Route path_of(const std::vector<Point>& points, std::uint32_t path) {
    const auto own = std::ranges::equal_range(points, path, {}, &Point::path);
    return {own.begin(), own.end()};
}

/// How far something that goes `speed` units a second goes in this tick: times the game's speed
/// and its own.
float reach_of(const ecs::World& world, ecs::Entity entity, float speed) {
    const auto* scale = world.get<transform2d::SpeedScale>(entity);
    const float own = scale == nullptr ? 1.0F : scale->factor;
    return speed * world.resource<app::Time>()->fixed_delta *
           world.resource<transform2d::Params>()->speed_scale * own;
}

/// Towards which angle a follower that goes by (dx, dy) looks.
void look_along(transform2d::Rotation* rotation, float dx, float dy) {
    if (rotation != nullptr && (dx != 0.0F || dy != 0.0F)) {
        rotation->angle = math::atan2(dy, dx) * 180.0F / std::numbers::pi_v<float>;
    }
}

/// Arrived at a point: on to the next one, after the time it asks to stay.
void arrive(const Point& point, PathFollower& follower, transform2d::Rotation* rotation) {
    follower.index += 1U;
    if (point.wait <= 0.0F) {
        return;
    }
    follower.waiting = point.wait;
    follower.mark = point.mark;
    if (rotation != nullptr && point.angle) {
        rotation->angle = *point.angle;
    }
}

/// Walks `reach` units along the path from the follower's position, up to a point where it
/// waits; true when it has gone past the last point.
bool walk(Route route, float reach, PathFollower& follower, transform2d::Position& position,
          transform2d::Rotation* rotation) {
    const std::size_t count = route.size();
    // At most once round: points that are all at one place must not hold a follower forever.
    std::size_t passed = 0;
    while (reach > 0.0F && follower.waiting <= 0.0F && passed <= count) {
        if (static_cast<std::size_t>(follower.index) >= count) {
            if (!follower.loop) {
                return true;
            }
            follower.index = 0U;
        }
        const Point& target = route[follower.index];
        const float dx = target.x - position.x;
        const float dy = target.y - position.y;
        const float distance = std::sqrt(dx * dx + dy * dy);
        look_along(rotation, dx, dy);
        if (distance <= reach) {
            position.x = target.x;
            position.y = target.y;
            reach -= distance;
            follower.progress += distance;
            passed += 1U;
            arrive(target, follower, rotation);
        } else {
            position.x += dx / distance * reach;
            position.y += dy / distance * reach;
            follower.progress += reach;
            reach = 0.0F;
        }
    }
    return follower.waiting <= 0.0F && !follower.loop &&
           static_cast<std::size_t>(follower.index) >= count;
}

/// Moves a follower by a tick: `reach` units along its path, or `delta` seconds of its waiting;
/// true when it has gone past the last point.
bool step(Route route, float reach, float delta, PathFollower& follower,
          transform2d::Position& position, transform2d::Rotation* rotation) {
    if (follower.waiting > 0.0F) {
        follower.waiting = std::max(follower.waiting - delta, 0.0F);
        if (follower.waiting > 0.0F) {
            return false;
        }
        follower.mark = 0U;
    }
    return walk(route, reach, follower, position, rotation);
}

} // namespace

void follow(ecs::World& world) {
    const std::vector<Point> points = waypoints(world);
    if (points.empty()) {
        return;
    }
    auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    std::vector<ecs::Entity> arrived;
    world.each<PathFollower, transform2d::Position>([&](ecs::Entity entity, PathFollower& follower,
                                                        transform2d::Position& position) {
        if (world.has<transform2d::Disabled>(entity)) {
            return;
        }
        const Route route = path_of(points, follower.path);
        auto* rotation = follower.turn ? world.get<transform2d::Rotation>(entity) : nullptr;
        if (!route.empty() && step(route, reach_of(world, entity, follower.speed),
                                   reach_of(world, entity, 1.0F), follower, position, rotation)) {
            arrived.push_back(entity);
        }
    });
    for (const ecs::Entity entity : arrived) {
        const auto* follower = world.get<PathFollower>(entity);
        const ecs::Entity target = tag::find(world, follower->end_target);
        if (!target.is_null()) {
            health::deal(world, target, follower->end_damage);
        }
        if (actions != nullptr && names != nullptr &&
            static_cast<std::size_t>(follower->reached_action) < names->names.size()) {
            actions->raise(names->names[follower->reached_action]);
        }
        world.resource<ecs::Commands>()->despawn(entity);
    }
}

} // namespace ge::mod::path2d
