#pragma once

// The wind at any point of a 3D world, for the modules that follow it. Header only, so that they
// read it without a call into another module.

#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/wind3d/wind3d.gen.hpp"

#include <algorithm>
#include <numbers>

namespace ge::mod::wind3d {

/// The wind of the world, read once, then asked for at as many points as needed.
struct Breeze {
    Vec3 towards;       ///< The way it blows, one unit long; zero in still air.
    float speed = 0.0F; ///< Metres a second, without its gusts.
    float gust = 0.0F;
    float gust_period = 6.0F;
    float gust_travel = 0.0F;

    [[nodiscard]] bool still() const noexcept { return speed == 0.0F && gust == 0.0F; }

    /// How hard it blows at `point` (metres a second), `seconds` after the start.
    [[nodiscard]] float strength(Vec3 point, float seconds) const noexcept {
        // What a gust reaches `d` metres downwind, it reached at the origin d / travel ago.
        const float late = gust_travel > 0.0F ? dot(point, towards) / gust_travel : 0.0F;
        return speed + (gust * gustiness(seconds - late));
    }

    /// The wind at `point`, `seconds` after the start: the way it blows times how hard.
    [[nodiscard]] Vec3 at(Vec3 point, float seconds) const noexcept {
        return still() ? Vec3{} : towards * strength(point, seconds);
    }

private:
    /// How gusty it is at a time, from 0 (calm) to 1 (the top of a gust): two waves out of step,
    /// so that no two gusts are alike, kept only where they rise together.
    [[nodiscard]] float gustiness(float seconds) const noexcept {
        const float turn = 2.0F * std::numbers::pi_v<float>;
        const float a = turn * seconds / std::max(gust_period, 0.1F);
        const float wave = (math::sin(a) + (0.6F * math::sin((2.7F * a) + 1.3F))) / 1.6F;
        const float up = std::max(wave, 0.0F);
        return up * up;
    }
};

/// The wind of the world: its oldest Wind, still air without one.
[[nodiscard]] inline Breeze breeze_of(ecs::World& world) {
    Breeze breeze;
    bool found = false;
    world.each<const Wind>([&](ecs::Entity /*entity*/, const Wind& wind) {
        if (found) {
            return;
        }
        found = true;
        breeze.towards = rotate(Quat::euler_degrees(wind.yaw, 0.0F, 0.0F), Vec3{0.0F, 0.0F, -1.0F});
        breeze.speed = wind.speed;
        breeze.gust = wind.gust;
        breeze.gust_period = wind.gust_period;
        breeze.gust_travel = wind.gust_travel;
    });
    return breeze;
}

} // namespace ge::mod::wind3d
