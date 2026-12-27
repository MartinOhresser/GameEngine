#pragma once

// Smooth pseudo-random relief: the same place and seed give the same number on every platform.
// Value noise (a number drawn at each whole point, smoothed between them) and its sum over
// several sizes (fractal noise), for grounds, patches of colour, densities.

#include "ge/core/math.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace ge {

/// A number from 0 to 1 that only depends on the whole point (x, y) and the seed.
[[nodiscard]] constexpr float hash_noise(std::int32_t x, std::int32_t y,
                                         std::uint32_t seed) noexcept {
    std::uint32_t h = (static_cast<std::uint32_t>(x) * 0x9E3779B1U) ^
                      (static_cast<std::uint32_t>(y) * 0x85EBCA77U) ^ (seed * 0xC2B2AE3DU);
    h ^= h >> 15U;
    h *= 0x2C1B3C6DU;
    h ^= h >> 12U;
    h *= 0x297A2D39U;
    h ^= h >> 15U;
    return static_cast<float>(h >> 8U) / 16777215.0F;
}

/// Smooth noise from 0 to 1, one bump about every unit.
[[nodiscard]] inline float value_noise(float x, float y, std::uint32_t seed) noexcept {
    const float left = std::floor(x);
    const float top = std::floor(y);
    const auto column = static_cast<std::int32_t>(left);
    const auto row = static_cast<std::int32_t>(top);
    const auto eased = [](float t) { return t * t * t * ((t * ((t * 6.0F) - 15.0F)) + 10.0F); };
    const float u = eased(x - left);
    const float v = eased(y - top);
    const float above =
        math::lerp(hash_noise(column, row, seed), hash_noise(column + 1, row, seed), u);
    const float below =
        math::lerp(hash_noise(column, row + 1, seed), hash_noise(column + 1, row + 1, seed), u);
    return math::lerp(above, below, v);
}

/// Noise from 0 to 1 with `octaves` sizes of bumps, each half as wide and half as strong as the
/// one before: rolling hills with smaller ones on them.
[[nodiscard]] inline float fractal_noise(float x, float y, std::uint32_t seed,
                                         std::uint32_t octaves) noexcept {
    float sum = 0.0F;
    float total = 0.0F;
    float strength = 1.0F;
    float finer = 1.0F;
    for (std::uint32_t octave = 0; octave < std::clamp(octaves, 1U, 10U); octave += 1U) {
        sum += strength * value_noise(x * finer, y * finer, seed + octave);
        total += strength;
        strength *= 0.5F;
        finer *= 2.03F;
    }
    return sum / total;
}

/// 0 below `from`, 1 above `to`, smooth between them (a step when they are equal).
[[nodiscard]] inline float smooth_step(float from, float to, float value) noexcept {
    if (to <= from) {
        return value < from ? 0.0F : 1.0F;
    }
    const float t = std::clamp((value - from) / (to - from), 0.0F, 1.0F);
    return t * t * (3.0F - (2.0F * t));
}

} // namespace ge
