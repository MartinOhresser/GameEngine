#pragma once

#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"

#include <algorithm>

/// How the light computed for the 3D world becomes the colours of the screen (ADR 0018). The
/// graphics card does this in final.frag.hlsl; the processor's fallback does it here.
namespace ge::app {

/// A channel as a painting program writes it (sRGB, 0 to 1) as an amount of light.
[[nodiscard]] inline float linear_from_srgb(float value) noexcept {
    return value <= 0.04045F ? value / 12.92F : math::pow((value + 0.055F) / 1.055F, 2.4F);
}

/// An amount of light as a painting program writes it (sRGB).
[[nodiscard]] inline float srgb_from_linear(float value) noexcept {
    return value <= 0.0031308F ? value * 12.92F : (1.055F * math::pow(value, 1.0F / 2.4F)) - 0.055F;
}

[[nodiscard]] inline Vec3 linear_from_srgb(Vec3 c) noexcept {
    return {linear_from_srgb(c.x), linear_from_srgb(c.y), linear_from_srgb(c.z)};
}

[[nodiscard]] inline Vec3 srgb_from_linear(Vec3 c) noexcept {
    return {srgb_from_linear(c.x), srgb_from_linear(c.y), srgb_from_linear(c.z)};
}

/// The film curve of ACES, as three.js fits it: any amount of light to 0 to 1, bright things
/// rolling off instead of clipping. `exposure` scales the light first (1: as it is).
[[nodiscard]] inline Vec3 aces(Vec3 light, float exposure) noexcept {
    const Vec3 c = light * (exposure / 0.6F);
    const Vec3 in{(0.59719F * c.x) + (0.35458F * c.y) + (0.04823F * c.z),
                  (0.07600F * c.x) + (0.90834F * c.y) + (0.01566F * c.z),
                  (0.02840F * c.x) + (0.13383F * c.y) + (0.83777F * c.z)};
    const auto fit = [](float v) {
        const float a = (v * (v + 0.0245786F)) - 0.000090537F;
        const float b = (v * ((0.983729F * v) + 0.4329510F)) + 0.238081F;
        return a / b;
    };
    const Vec3 v{fit(in.x), fit(in.y), fit(in.z)};
    const auto unit = [](float x) { return std::clamp(x, 0.0F, 1.0F); };
    return {unit((1.60475F * v.x) - (0.53108F * v.y) - (0.07367F * v.z)),
            unit((-0.10208F * v.x) + (1.10813F * v.y) - (0.00605F * v.z)),
            unit((-0.00327F * v.x) - (0.07276F * v.y) + (1.07602F * v.z))};
}

/// The grade of the finished picture, on screen colours: each channel times `gain`, then the
/// saturation around its grey and the contrast around the middle, kept from 0 to 1.
[[nodiscard]] inline Vec3 grade(Vec3 color, Vec3 gain, float saturation, float contrast) noexcept {
    const Vec3 c{color.x * gain.x, color.y * gain.y, color.z * gain.z};
    const float grey = (0.2126F * c.x) + (0.7152F * c.y) + (0.0722F * c.z);
    const auto unit = [grey, saturation, contrast](float x) {
        const float saturated = grey + ((x - grey) * saturation);
        return std::clamp(((saturated - 0.5F) * contrast) + 0.5F, 0.0F, 1.0F);
    };
    return {unit(c.x), unit(c.y), unit(c.z)};
}

} // namespace ge::app
