#pragma once

// The swell of a sea as four trochoidal (Gerstner) waves drawn from a few numbers. Whoever draws
// the water and whoever floats on it ask here, so that a boat rides the very waves that are seen;
// a shader that draws them does the same sum from the same numbers. Pure geometry, Y up.

#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <numbers>

namespace ge {

class Swell {
public:
    /// One wave: it goes towards (x, z), a direction of length 1; `number` is its crests along
    /// two pi units, `phase` where it is in its cycle now, in radians.
    struct Wave {
        float x = 0.0F;
        float z = 0.0F;
        float number = 1.0F;
        float height = 0.0F; ///< From the middle to a crest.
        float phase = 0.0F;
    };

    Swell() = default;

    /// Waves up to about `height` from a trough to a crest, the longest `length` from a crest to
    /// the next, that go to where `yaw` degrees looks (0: -Z, 90: -X), as they are after `seconds`
    /// at the pace deep water carries them. `chop` (0 to 1) sharpens their crests.
    Swell(float height, float length, float yaw, float chop, double seconds) {
        constexpr std::array<float, 4> turns{0.0F, 34.0F, -27.0F, 71.0F};
        constexpr std::array<float, 4> lengths{1.0F, 0.61F, 0.43F, 0.26F};
        constexpr std::array<float, 4> shares{0.52F, 0.25F, 0.15F, 0.08F};
        constexpr double gravity = 9.81;
        constexpr double turn = 2.0 * std::numbers::pi;
        const float longest = std::max(length, 0.1F);
        float steepness = 0.0F;
        for (std::size_t i = 0; i < count; i += 1U) {
            // NOLINTBEGIN(cppcoreguidelines-pro-bounds-constant-array-index): i is below count.
            Wave& wave = waves_[i];
            const float towards = radians(yaw + turns[i]);
            wave.x = -math::sin(towards);
            wave.z = -math::cos(towards);
            wave.number = static_cast<float>(turn) / (longest * lengths[i]);
            wave.height = std::max(height, 0.0F) * 0.5F * shares[i];
            // In double, and brought back into one cycle: as exact after a day as at the start.
            const double pace = std::sqrt(gravity * static_cast<double>(wave.number));
            wave.phase = static_cast<float>(
                std::fmod((pace * seconds) + static_cast<double>(i) * 1.7, turn));
            steepness += wave.number * wave.height;
            // NOLINTEND(cppcoreguidelines-pro-bounds-constant-array-index)
        }
        // Beyond 1 in all, the crests would fold over themselves.
        const float wanted = std::clamp(chop, 0.0F, 1.0F);
        sharpness_ = steepness * wanted > 0.9F ? 0.9F / steepness : wanted;
    }

    [[nodiscard]] const auto& waves() const noexcept { return waves_; }
    /// How far the surface is drawn towards the crests, for each unit of a wave's height.
    [[nodiscard]] float sharpness() const noexcept { return sharpness_; }

    /// Where the point of the still surface at (x, z) is now, from its place at rest: aside in x
    /// and z, up in y. `share` (0 to 1) of the waves is left there (they die over a shallow
    /// ground).
    [[nodiscard]] Vec3 shift(float x, float z, float share = 1.0F) const noexcept {
        Vec3 sum;
        for (const Wave& wave : waves_) {
            const float angle = angle_of(wave, x, z);
            const float aside = sharpness_ * wave.height * math::cos(angle);
            sum += Vec3{wave.x * aside, wave.height * math::sin(angle), wave.z * aside};
        }
        return sum * share;
    }

    /// How high the surface is above its rest over the world point (x, z).
    [[nodiscard]] float height(float x, float z, float share = 1.0F) const noexcept {
        const Vec3 rest = rest_of(x, z, share);
        return shift(rest.x, rest.z, share).y;
    }

    /// The direction the surface faces over the world point (x, z).
    [[nodiscard]] Vec3 normal(float x, float z, float share = 1.0F) const noexcept {
        const Vec3 rest = rest_of(x, z, share);
        Vec3 sum{0.0F, 1.0F, 0.0F};
        for (const Wave& wave : waves_) {
            const float angle = angle_of(wave, rest.x, rest.z);
            const float slope = wave.number * wave.height * share;
            sum += Vec3{-wave.x * slope * math::cos(angle), -sharpness_ * slope * math::sin(angle),
                        -wave.z * slope * math::cos(angle)};
        }
        return normalize(sum);
    }

private:
    static constexpr std::size_t count = 4U;

    [[nodiscard]] static float angle_of(const Wave& wave, float x, float z) noexcept {
        return (wave.number * ((wave.x * x) + (wave.z * z))) - wave.phase;
    }

    /// The point at rest that the waves bring over (x, z).
    [[nodiscard]] Vec3 rest_of(float x, float z, float share) const noexcept {
        Vec3 rest{x, 0.0F, z};
        for (int i = 0; i < 6; i += 1) {
            const Vec3 moved = shift(rest.x, rest.z, share);
            rest = Vec3{x - moved.x, 0.0F, z - moved.z};
        }
        return rest;
    }

    std::array<Wave, count> waves_{};
    float sharpness_ = 0.0F;
};

} // namespace ge
