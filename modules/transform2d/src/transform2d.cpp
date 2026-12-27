#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/app/viewport.hpp"
#include "ge/core/math.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/transform2d/drawn.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform2d/world_speed.hpp"

#include <algorithm>
#include <cstdint>
#include <utility>

namespace ge::mod::transform2d {

void remember(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    if (time == nullptr || !time->interpolate) {
        return; // nothing to smooth: tests and scenarios draw the last tick as it is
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
    PositionsAt& now = trail->latest;
    now.tick = time->tick;
    now.taken = true;
    for (PositionsAt::Entry& entry : now.entries) {
        entry.present = false;
    }
    world.each<const Position>([&now](ecs::Entity entity, const Position& position) {
        if (entity.index() >= now.entries.size()) {
            now.entries.resize(static_cast<std::size_t>(entity.index()) + 1U);
        }
        now.entries[entity.index()] = {entity.generation(), true, position};
    });
}

void hold(ecs::World& world) {
    const auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    world.each<Hitstop>([&](ecs::Entity entity, Hitstop& stop) {
        const bool pressed = actions != nullptr && names != nullptr &&
                             stop.action < names->names.size() &&
                             actions->pressed(names->names[stop.action]);
        if (pressed && !world.has<Disabled>(entity)) {
            stop.left = stop.ticks;
        } else if (stop.left > 0U) {
            stop.left -= 1U;
        }
    });
}

void smooth(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    if (time == nullptr) {
        return;
    }
    world.each<const Position, Smooth>(
        [time](ecs::Entity /*entity*/, const Position& position, Smooth& smooth) {
            const float dx = position.x - smooth.x;
            const float dy = position.y - smooth.y;
            const std::uint64_t now = time->tick + 1U; // 0 is "never placed"
            if (smooth.tick == 0U || math::hypot(dx, dy) > smooth.snap) {
                smooth.x = position.x;
                smooth.y = position.y;
                smooth.tick = now;
                return;
            }
            if (now <= smooth.tick) {
                return; // no tick since the last look
            }
            const auto ticks = static_cast<float>(now - smooth.tick);
            const float kept = math::pow(1.0F - std::clamp(smooth.share, 0.0F, 1.0F), ticks);
            float behind_x = dx * kept;
            float behind_y = dy * kept;
            const float behind = math::hypot(behind_x, behind_y);
            if (behind > smooth.most && behind > 0.0F) {
                behind_x *= smooth.most / behind;
                behind_y *= smooth.most / behind;
            }
            smooth.x = position.x - behind_x;
            smooth.y = position.y - behind_y;
            smooth.tick = now;
        });
}

void integrate(ecs::World& world) {
    const float step = world.resource<app::Time>()->fixed_delta * world_speed(world);
    world.each<Position, const Velocity>(
        [&](ecs::Entity entity, Position& position, const Velocity& velocity) {
            const auto* scale = world.get<SpeedScale>(entity);
            const float own = scale == nullptr ? 1.0F : scale->factor;
            position.x += velocity.x * step * own;
            position.y += velocity.y * step * own;
        });
}

void wear_off(ecs::World& world) {
    auto& commands = *world.resource<ecs::Commands>();
    world.each<SpeedScale>([&commands](ecs::Entity entity, SpeedScale& scale) {
        if (scale.ticks == 0U) {
            return;
        }
        --scale.ticks;
        if (scale.ticks == 0U) {
            commands.remove<SpeedScale>(entity);
        }
    });
}

void attach(ecs::World& world) {
    auto& commands = *world.resource<ecs::Commands>();
    world.each<const Attach, const Owner>(
        [&](ecs::Entity entity, const Attach& attached, const Owner& owner) {
            const ecs::Entity target = ecs::Entity::from_link(owner.entity);
            if (!world.is_alive(target)) {
                if (owner.entity != 0U && attached.despawn_with_owner) {
                    commands.despawn(entity);
                }
                return;
            }
            const auto* at = world.get<Position>(target);
            auto* position = world.get<Position>(entity);
            if (at != nullptr && position != nullptr) {
                position->x = at->x + attached.offset_x;
                position->y = at->y + attached.offset_y;
            }
            if (auto* velocity = world.get<Velocity>(entity); velocity != nullptr) {
                const auto* carried = world.get<Velocity>(target);
                *velocity = carried != nullptr ? *carried : Velocity{};
            }
        });
}

void anchor(ecs::World& world) {
    const auto* view = world.resource<app::Viewport>();
    if (view == nullptr) {
        return;
    }
    const auto width = static_cast<float>(view->width);
    const auto height = static_cast<float>(view->height);
    world.each<const Anchor, Position>(
        [width, height](ecs::Entity, const Anchor& at, Position& position) {
            position.x = width * at.anchor_x + at.offset_x;
            position.y = height * at.anchor_y + at.offset_y;
        });
}

} // namespace ge::mod::transform2d
