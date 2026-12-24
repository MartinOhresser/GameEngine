#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform2d/world_speed.hpp"
#include "ge/mod/wind2d/wind2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <numbers>
#include <utility>
#include <vector>

namespace ge::mod::wind2d {

namespace {

constexpr float turn = 2.0F * std::numbers::pi_v<float>;

/// How gusty it is at a time, from 0 (calm) to 1 (the top of a gust): two waves out of step, so
/// that no two gusts are alike, kept only where they rise together.
float gustiness(float seconds, float period) {
    const float p = std::max(period, 0.1F);
    const float wave = (math::sin(turn * seconds / p) +
                        (0.6F * math::sin((turn * seconds / (p * 0.37F)) + 1.3F))) /
                       1.6F;
    const float up = std::max(wave, 0.0F);
    return up * up;
}

/// How far the Parters inside it push its top, away from them.
float parted(const Sway& sway, const sprite2d::Sprite& sprite, const transform2d::Position& at,
             const std::vector<std::pair<transform2d::Position, float>>& parters) {
    if (sway.part == 0.0F) {
        return 0.0F;
    }
    const float half = std::abs(sprite.width) * sway.part_width / 2.0F;
    const float top = at.y - (sprite.pivot_y * sprite.height);
    const float bottom = top + sprite.height;
    float push = 0.0F;
    for (const auto& [where, reach] : parters) {
        const float dx = at.x - where.x;
        const float room = half + reach;
        if (room <= 0.0F || std::abs(dx) >= room || where.y + reach < top ||
            where.y - reach > bottom) {
            continue;
        }
        const float near = 1.0F - (std::abs(dx) / room);
        push += (dx >= 0.0F ? 1.0F : -1.0F) * sway.part * near;
    }
    return push;
}

} // namespace

void blow(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    const float dt = time->fixed_delta * transform2d::world_speed(world);
    const float seconds = static_cast<float>(time->tick) * time->fixed_delta;
    // The wind now, from the oldest Wind.
    float wind = 0.0F;
    bool found = false;
    world.each<Wind>([&](ecs::Entity, Wind& item) {
        const float way = item.strength < 0.0F ? -1.0F : 1.0F;
        item.now = item.strength + (way * item.gust * gustiness(seconds, item.gust_period));
        if (!found) {
            wind = item.now;
            found = true;
        }
    });
    std::vector<std::pair<transform2d::Position, float>> parters;
    world.each<const Parter, const transform2d::Position>(
        [&parters](ecs::Entity, const Parter& parter, const transform2d::Position& at) {
            parters.emplace_back(at, parter.reach);
        });
    const float strong = std::abs(wind);
    world.each<Sway, sprite2d::Sprite, const transform2d::Position>(
        [&](ecs::Entity, Sway& sway, sprite2d::Sprite& sprite, const transform2d::Position& at) {
            // (Each thing in its own time, from where it stands.)
            const float phase = (at.x * 0.0137F) + (at.y * 0.0071F);
            const float to_and_fro =
                sway.flutter * (0.3F + strong) * math::sin((turn * sway.speed * seconds) + phase);
            const float wanted =
                (wind * sway.reach) + to_and_fro + parted(sway, sprite, at, parters);
            const float share = std::clamp(sway.give * dt, 0.0F, 1.0F);
            sway.bend += (wanted - sway.bend) * share;
            sprite.bend = sway.bend;
        });
}

} // namespace ge::mod::wind2d
