#include "ge/app/render.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/collision2d/shields.hpp"
#include "ge/mod/sprite2d/layered.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/tether2d/tether2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cstdint>
#include <limits>
#include <numbers>
#include <optional>
#include <vector>

namespace ge::mod::tether2d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;
constexpr float degrees = 180.0F / std::numbers::pi_v<float>;

/// The entity of a link, while it exists.
std::optional<ecs::Entity> alive(ecs::World& world, std::uint64_t link) {
    if (link == 0U) {
        return std::nullopt;
    }
    const ecs::Entity entity = ecs::Entity::from_link(link);
    if (!world.is_alive(entity) || world.get<transform2d::Position>(entity) == nullptr) {
        return std::nullopt;
    }
    return entity;
}

/// The nearest entity on the layers within reach of (x, y), or 0.
std::uint64_t nearest(ecs::World& world, ecs::Entity self, const Linker& linker, float x, float y) {
    std::uint64_t best = 0U;
    float best_distance = std::numeric_limits<float>::max();
    const std::vector<collision2d::Shield> shields = collision2d::shields_of(world, linker.shields);
    world.each<const collision2d::Collider, const transform2d::Position>(
        [&](ecs::Entity entity, const collision2d::Collider& box, const transform2d::Position& at) {
            if (entity == self || (box.layer & linker.layers) == 0U ||
                collision2d::shielded(shields, at.x, at.y)) {
                return;
            }
            const float distance = math::hypot(at.x - x, at.y - y);
            if (distance <= linker.reach && distance < best_distance) {
                best_distance = distance;
                best = entity.to_link();
            }
        });
    return best;
}

void pick(ecs::World& world, ecs::Entity self, Linker& linker, const transform2d::Position& at) {
    const std::uint64_t taken = nearest(world, self, linker, at.x, at.y);
    if (taken == 0U) {
        return;
    }
    const ecs::Entity holder = tag::find(world, linker.tether);
    Tether* tether = holder.is_null() ? nullptr : world.get<Tether>(holder);
    if (tether == nullptr) {
        return;
    }
    if (linker.picked == 0U) {
        tether->a = 0U; // (one link at a time: the old one goes)
        tether->b = 0U;
        linker.first = taken;
        linker.picked = 1U;
        return;
    }
    linker.picked = 0U;
    const auto a = alive(world, linker.first);
    if (!a || taken == linker.first) {
        return;
    }
    const auto* from = world.get<transform2d::Position>(*a);
    const auto* to = world.get<transform2d::Position>(ecs::Entity::from_link(taken));
    tether->a = linker.first;
    tether->b = taken;
    tether->length = math::hypot(to->x - from->x, to->y - from->y);
    linker.made += 1U;
}

/// Pulls one end toward the other by its share of the extra distance, and takes away the speed
/// that took it away.
void pull(transform2d::Velocity& velocity, float way_x, float way_y, float extra, float share,
          float tick) {
    const float away = -((velocity.x * way_x) + (velocity.y * way_y));
    if (away > 0.0F) {
        velocity.x += away * way_x;
        velocity.y += away * way_y;
    }
    const float speed = extra * share / std::max(tick, 1e-4F);
    velocity.x += way_x * speed;
    velocity.y += way_y * speed;
}

float tick_of(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    return time == nullptr ? 1.0F / 60.0F : time->fixed_delta;
}

} // namespace

void link(ecs::World& world) {
    world.each<Linker, const transform2d::Position>(
        [&](ecs::Entity entity, Linker& linker, const transform2d::Position& at) {
            const bool on = !world.has<transform2d::Disabled>(entity);
            if (on && !linker.was_on) {
                pick(world, entity, linker, at);
            }
            linker.was_on = on;
        });
}

void hold(ecs::World& world) {
    const float tick = tick_of(world);
    world.each<Tether>([&](ecs::Entity, Tether& tether) {
        const auto a = alive(world, tether.a);
        const auto b = alive(world, tether.b);
        tether.holds = a.has_value() && b.has_value();
        if (!tether.holds) {
            tether.distance = 0.0F;
            return;
        }
        const auto* at_a = world.get<transform2d::Position>(*a);
        const auto* at_b = world.get<transform2d::Position>(*b);
        const float dx = at_b->x - at_a->x;
        const float dy = at_b->y - at_a->y;
        tether.distance = math::hypot(dx, dy);
        const float extra = tether.distance - tether.length;
        if (tether.breaks > 0.0F && extra > tether.breaks) {
            tether.a = 0U;
            tether.b = 0U;
            tether.holds = false;
            tether.broken += 1U;
            return;
        }
        if (extra <= 0.0F || tether.distance < 1e-3F) {
            return;
        }
        auto* velocity_a = world.get<transform2d::Velocity>(*a);
        auto* velocity_b = world.get<transform2d::Velocity>(*b);
        const float share = (velocity_a != nullptr && velocity_b != nullptr) ? 0.5F : 1.0F;
        const float way_x = dx / tether.distance;
        const float way_y = dy / tether.distance;
        if (velocity_a != nullptr) {
            pull(*velocity_a, way_x, way_y, extra, tether.stiffness * share, tick);
        }
        if (velocity_b != nullptr) {
            pull(*velocity_b, -way_x, -way_y, extra, tether.stiffness * share, tick);
        }
    });
}

void draw(ecs::World& world) {
    auto& draws = sprite2d::layered_draws(world);
    world.each<const Tether>([&](ecs::Entity, const Tether& tether) {
        if (!tether.holds || tether.atlas == none) {
            return;
        }
        const auto a = alive(world, tether.a);
        const auto b = alive(world, tether.b);
        if (!a || !b) {
            return;
        }
        const auto* from = world.get<transform2d::Position>(*a);
        const auto* to = world.get<transform2d::Position>(*b);
        app::DrawCommand command;
        command.what = "sprite";
        command.atlas = static_cast<int>(tether.atlas);
        command.frame = tether.frame;
        command.x = (from->x + to->x) * 0.5F;
        command.y = (from->y + to->y) * 0.5F;
        command.width = math::hypot(to->x - from->x, to->y - from->y);
        command.height = tether.thickness;
        command.angle = math::atan2(to->y - from->y, to->x - from->x) * degrees;
        command.color = tether.color;
        command.lit = false;
        command.blend = tether.additive ? app::Blend::Add : app::Blend::Alpha;
        draws.add(tether.layer, command);
    });
}

} // namespace ge::mod::tether2d
