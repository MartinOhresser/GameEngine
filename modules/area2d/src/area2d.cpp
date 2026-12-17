#include "ge/app/time.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/area2d/area2d.gen.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <cstdint>
#include <optional>
#include <vector>

namespace ge::mod::area2d {

namespace {

/// The disc of an Area right now, or nothing when it is off.
struct Disc {
    float x = 0.0F;
    float y = 0.0F;
    float radius = 0.0F;

    [[nodiscard]] bool holds(const transform2d::Position& at) const {
        const float dx = at.x - x;
        const float dy = at.y - y;
        return dx * dx + dy * dy < radius * radius;
    }
};

std::optional<Disc> disc_of(ecs::World& world, ecs::Entity entity, const Area& area,
                            const transform2d::Position& at) {
    if (!area.on) {
        return std::nullopt;
    }
    if (!area.shape) {
        return area.radius > 0.0F ? std::optional<Disc>{Disc{at.x, at.y, area.radius}}
                                  : std::nullopt;
    }
    const auto* shape = world.get<collision2d::Shape>(entity);
    if (shape == nullptr || !shape->on || !shape->round || shape->radius <= 0.0F) {
        return std::nullopt;
    }
    return Disc{at.x, at.y, shape->radius};
}

/// A zone that slows what is inside it.
struct Slowing {
    Disc disc;
    std::uint32_t layers = 0;
    float speed = 1.0F;
    float push_x = 0.0F;
    float push_y = 0.0F;
};

/// How many bodies of the `holds` layers are inside the disc.
std::uint32_t count_held(ecs::World& world, const Disc& disc, std::uint32_t holds) {
    std::uint32_t count = 0U;
    if (holds == 0U) {
        return count;
    }
    world.each<const collision2d::Collider, const transform2d::Position>(
        [&](ecs::Entity, const collision2d::Collider& collider,
            const transform2d::Position& where) {
            if ((collider.layer & holds) != 0U && disc.holds(where)) {
                count += 1U;
            }
        });
    return count;
}

} // namespace

void apply(ecs::World& world) {
    const float tick = world.resource<app::Time>()->fixed_delta *
                       world.resource<transform2d::Params>()->speed_scale;
    std::vector<Slowing> slowing;
    world.each<Area, const transform2d::Position>([&](ecs::Entity entity, Area& area,
                                                      const transform2d::Position& at) {
        const std::optional<Disc> disc = disc_of(world, entity, area, at);
        area.inside = 0U;
        if (!disc) {
            area.held = 0.0F;
            return;
        }
        area.inside = count_held(world, *disc, area.holds);
        area.held = area.inside > 0U ? area.held + tick : 0.0F;
        if (area.layers != 0U &&
            (area.speed != 1.0F || area.push_x != 0.0F || area.push_y != 0.0F)) {
            slowing.push_back(Slowing{*disc, area.layers, area.speed, area.push_x, area.push_y});
        }
    });
    if (slowing.empty()) {
        return;
    }
    auto* commands = world.resource<ecs::Commands>();
    world.each<transform2d::Velocity, const transform2d::Position, const collision2d::Collider>(
        [&](ecs::Entity entity, transform2d::Velocity& velocity, const transform2d::Position& at,
            const collision2d::Collider& collider) {
            bool slowed = false;
            for (const Slowing& zone : slowing) {
                if ((collider.layer & zone.layers) == 0U || !zone.disc.holds(at)) {
                    continue;
                }
                velocity.x += zone.push_x * tick;
                velocity.y += zone.push_y * tick;
                if (!slowed && zone.speed != 1.0F) {
                    // Renewed every tick: it ends one tick after the zone goes.
                    commands->insert(entity, transform2d::SpeedScale{zone.speed, 2U});
                    slowed = true;
                }
            }
        });
}

} // namespace ge::mod::area2d
