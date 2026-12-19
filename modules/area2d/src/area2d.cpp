#include "ge/app/fields.hpp"
#include "ge/app/time.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/area2d/area2d.gen.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/collision2d/shields.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <optional>
#include <utility>
#include <vector>

namespace ge::mod::area2d {

namespace {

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
std::optional<Zone> zone_of(ecs::World& world, ecs::Entity entity, Area& area,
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

/// How many bodies of the `holds` layers are inside the zone.
std::uint32_t count_held(ecs::World& world, const Zone& zone) {
    std::uint32_t count = 0U;
    if (zone.area->holds == 0U) {
        return count;
    }
    world.each<const collision2d::Collider, const transform2d::Position>(
        [&](ecs::Entity entity, const collision2d::Collider& collider,
            const transform2d::Position& where) {
            if ((collider.layer & zone.area->holds) != 0U && zone.holds(entity, where)) {
                count += 1U;
            }
        });
    return count;
}

bool moves(const Area& area) {
    return area.layers != 0U && (area.speed != 1.0F || area.push_x != 0.0F || area.push_y != 0.0F);
}

/// Slows, freezes or pushes what moves inside the zones.
void move(ecs::World& world, const std::vector<const Zone*>& zones, float tick) {
    if (zones.empty()) {
        return;
    }
    auto* commands = world.resource<ecs::Commands>();
    world.each<transform2d::Velocity, const transform2d::Position, const collision2d::Collider>(
        [&](ecs::Entity entity, transform2d::Velocity& velocity, const transform2d::Position& at,
            const collision2d::Collider& collider) {
            bool slowed = false;
            for (const Zone* zone : zones) {
                const Area& area = *zone->area;
                if ((collider.layer & area.layers) == 0U || !zone->holds(entity, at)) {
                    continue;
                }
                velocity.x += area.push_x * tick;
                velocity.y += area.push_y * tick;
                if (!slowed && area.speed != 1.0F) {
                    // Renewed every tick: it ends one tick after the zone goes.
                    commands->insert(entity, transform2d::SpeedScale{area.speed, 2U});
                    slowed = true;
                }
            }
        });
}

/// The number after one tick of the zone: moved by `change`, kept between min and max (a number
/// already past one of them is left alone on that side).
double changed(double value, float change, const Area& area) {
    const double next = value + static_cast<double>(change);
    const auto high = static_cast<double>(area.max);
    const auto low = static_cast<double>(area.min);
    if (change > 0.0F) {
        return value >= high ? value : std::min(next, high);
    }
    return value <= low ? value : std::max(next, low);
}

/// The entry of a zone's field, when it can be read and written.
const app::FieldEntry* field_of(const app::FieldTable* table, const Area& area) {
    if (table == nullptr || area.layers == 0U || area.rate == 0.0F ||
        area.field >= table->entries.size()) {
        return nullptr;
    }
    const app::FieldEntry& field = table->entries[area.field];
    const bool usable = field.component != nullptr && field.component->read != nullptr &&
                        field.component->write != nullptr;
    return usable ? &field : nullptr;
}

/// Changes the number of what is inside the zone, one tick's worth.
void change_numbers(ecs::World& world, const app::FieldEntry& field, const Zone& zone, float tick) {
    Area& area = *zone.area;
    const float by = area.rate * tick;
    std::vector<ecs::Entity> inside;
    world.each<const transform2d::Position, const collision2d::Collider>(
        [&](ecs::Entity entity, const transform2d::Position& at,
            const collision2d::Collider& collider) {
            if ((collider.layer & area.layers) != 0U && zone.holds(entity, at)) {
                inside.push_back(entity);
            }
        });
    for (const ecs::Entity entity : inside) {
        const std::optional<app::Scalar> value = field.component->read(world, entity, field.field);
        if (!value) {
            continue;
        }
        const auto before = app::scalar_as<double>(*value);
        const double after = changed(before, by, area);
        if (after != before &&
            field.component->write(world, entity, field.field, app::Scalar{after})) {
            area.touched += 1U;
        }
    }
}

/// The seconds of one tick, at the speed of the world.
float tick_of(ecs::World& world) {
    const auto* params = world.resource<transform2d::Params>();
    return world.resource<app::Time>()->fixed_delta *
           (params != nullptr ? params->speed_scale : 1.0F);
}

/// The zones of the Areas that work now; `off` is called for the others.
template <typename Off>
std::vector<Zone> zones_of(ecs::World& world, Off off) {
    std::vector<Zone> zones;
    world.each<Area, const transform2d::Position>(
        [&](ecs::Entity entity, Area& area, const transform2d::Position& at) {
            std::optional<Zone> zone = zone_of(world, entity, area, at);
            if (zone) {
                zones.push_back(std::move(*zone));
            } else {
                off(area);
            }
        });
    return zones;
}

} // namespace

void change(ecs::World& world) {
    const float tick = tick_of(world);
    world.each<Area>([](ecs::Entity, Area& area) { area.touched = 0U; });
    const std::vector<Zone> zones = zones_of(world, [](Area&) {});
    const auto* table = world.resource<app::FieldTable>();
    for (const Zone& zone : zones) {
        if (const app::FieldEntry* field = field_of(table, *zone.area)) {
            change_numbers(world, *field, zone, tick);
        }
    }
}

void apply(ecs::World& world) {
    const float tick = tick_of(world);
    const std::vector<Zone> zones = zones_of(world, [](Area& area) {
        area.inside = 0U;
        area.held = 0.0F;
    });
    std::vector<const Zone*> moving;
    for (const Zone& zone : zones) {
        Area& area = *zone.area;
        area.inside = count_held(world, zone);
        area.held = area.inside > 0U ? area.held + tick : 0.0F;
        if (moves(area)) {
            moving.push_back(&zone);
        }
    }
    move(world, moving, tick);
}

} // namespace ge::mod::area2d
