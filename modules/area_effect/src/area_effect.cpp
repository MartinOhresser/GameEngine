#include "ge/app/fields.hpp"
#include "ge/app/time.hpp"
#include "ge/mod/area_effect/area_effect.gen.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/collision2d/shields.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <optional>
#include <vector>

namespace ge::mod::area_effect {

namespace {

struct Zone {
    ecs::Entity entity;
    float x = 0.0F;
    float y = 0.0F;
    AreaEffect* effect = nullptr;
};

/// The number after one tick of the effect: moved by `change`, kept between min and max (a
/// number already past one of them is left alone on that side).
double changed(double value, float change, const AreaEffect& effect) {
    const double next = value + static_cast<double>(change);
    const auto high = static_cast<double>(effect.max);
    const auto low = static_cast<double>(effect.min);
    if (change > 0.0F) {
        return value >= high ? value : std::min(next, high);
    }
    return value <= low ? value : std::max(next, low);
}

void act(ecs::World& world, const app::FieldEntry& field, Zone& zone, float tick) {
    AreaEffect& effect = *zone.effect;
    const float change = effect.rate * tick;
    const std::vector<collision2d::Shield> shields = collision2d::shields_of(world, effect.shields);
    std::vector<ecs::Entity> inside;
    world.each<const transform2d::Position, const collision2d::Collider>(
        [&](ecs::Entity entity, const transform2d::Position& at,
            const collision2d::Collider& collider) {
            if (entity == zone.entity || (collider.layer & effect.layers) == 0U ||
                std::abs(at.x - zone.x) > effect.width * 0.5F ||
                std::abs(at.y - zone.y) > effect.height * 0.5F ||
                collision2d::kept_from(shields, zone.x, zone.y, at.x, at.y)) {
                return;
            }
            inside.push_back(entity);
        });
    for (const ecs::Entity entity : inside) {
        const std::optional<app::Scalar> value = field.component->read(world, entity, field.field);
        if (!value) {
            continue;
        }
        const double before = app::scalar_as<double>(*value);
        const double after = changed(before, change, effect);
        if (after != before &&
            field.component->write(world, entity, field.field, app::Scalar{after})) {
            effect.touched += 1U;
        }
    }
}

} // namespace

void apply(ecs::World& world) {
    const auto* table = world.resource<app::FieldTable>();
    const auto* time = world.resource<app::Time>();
    if (table == nullptr || time == nullptr) {
        return;
    }
    const auto* params = world.resource<transform2d::Params>();
    const float tick = time->fixed_delta * (params != nullptr ? params->speed_scale : 1.0F);
    std::vector<Zone> zones;
    world.each<AreaEffect, const transform2d::Position>(
        [&](ecs::Entity entity, AreaEffect& effect, const transform2d::Position& at) {
            effect.touched = 0U;
            if (effect.rate != 0.0F && !world.has<transform2d::Disabled>(entity)) {
                zones.push_back(Zone{entity, at.x, at.y, &effect});
            }
        });
    for (Zone& zone : zones) {
        const std::uint32_t index = zone.effect->field;
        if (index >= table->entries.size()) {
            continue;
        }
        const app::FieldEntry& field = table->entries[index];
        if (field.component == nullptr || field.component->read == nullptr ||
            field.component->write == nullptr) {
            continue;
        }
        act(world, field, zone, tick);
    }
}

} // namespace ge::mod::area_effect
