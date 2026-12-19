#pragma once

// What a zone holds, and how it pushes what is in it: header only, so that a module that looks
// ahead (a path shown before a throw) is pushed exactly as the world pushes.

#include "ge/app/time.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/area2d/area2d.gen.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/collision2d/shields.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <cmath>
#include <cstdint>
#include <optional>
#include <vector>

namespace ge::mod::area2d {

/// The zone of an Area right now: a box, or a disc.
struct Zone {
    ecs::Entity entity;
    float x = 0.0F;
    float y = 0.0F;
    float radius = 0.0F;
    float half_width = 0.0F; ///< (A box when above 0.)
    float half_height = 0.0F;
    std::vector<collision2d::Shield> shields;
    Area* area = nullptr;

    /// Whether the middle of another entity is in the zone, not kept from it by a shield.
    [[nodiscard]] bool holds(ecs::Entity other, const transform2d::Position& at) const {
        if (other == entity) {
            return false;
        }
        const float dx = at.x - x;
        const float dy = at.y - y;
        const bool in = half_width > 0.0F
                            ? std::abs(dx) <= half_width && std::abs(dy) <= half_height
                            : dx * dx + dy * dy < radius * radius;
        return in && !collision2d::kept_from(shields, x, y, at.x, at.y);
    }
};

/// The zone of an Area right now, or nothing when it is off.
[[nodiscard]] inline std::optional<Zone> zone_of(ecs::World& world, ecs::Entity entity, Area& area,
                                                 const transform2d::Position& at) {
    if (!area.on || world.has<transform2d::Disabled>(entity)) {
        return std::nullopt;
    }
    Zone zone;
    zone.entity = entity;
    zone.x = at.x;
    zone.y = at.y;
    zone.area = &area;
    if (area.width > 0.0F && area.height > 0.0F) {
        zone.half_width = area.width * 0.5F;
        zone.half_height = area.height * 0.5F;
    } else if (!area.shape) {
        zone.radius = area.radius;
    } else {
        const auto* shape = world.get<collision2d::Shape>(entity);
        if (shape == nullptr || !shape->on || !shape->round) {
            return std::nullopt;
        }
        zone.radius = shape->radius;
    }
    if (zone.half_width <= 0.0F && zone.radius <= 0.0F) {
        return std::nullopt;
    }
    zone.shields = collision2d::shields_of(world, area.shields);
    return zone;
}

/// The seconds of one tick, at the speed of the world.
[[nodiscard]] inline float tick_of(ecs::World& world) {
    const auto* params = world.resource<transform2d::Params>();
    return world.resource<app::Time>()->fixed_delta *
           (params != nullptr ? params->speed_scale : 1.0F);
}

/// One tick of the push of a zone on the velocity of what is in it.
inline void push(const Area& area, float tick, transform2d::Velocity& velocity) {
    velocity.x += area.push_x * tick;
    velocity.y += area.push_y * tick;
}

} // namespace ge::mod::area2d
