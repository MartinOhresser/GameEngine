#pragma once

// The functions of <cmath> whose last digits the system's library is free to choose (sin, pow,
// hypot...), written with + - * /, std::sqrt and std::fmod alone. Those are exact to the last bit
// by the floating point standard (IEEE 754), so that the same inputs give the same simulation, bit
// for bit, on every compiler, system and processor. The engine and the modules call these, never
// their std:: namesakes (checked by scripts/check_modules.py). std::sqrt, abs, floor, round, fmod
// and remainder are exact everywhere already: use them as they are.
//
// The float functions work in double, and are right to about half a unit in the last place.
//
// The coefficients and the way exp and log are cut are those of FDLIBM (msun for sin and cos):
//   Copyright (C) 1993 by Sun Microsystems, Inc. All rights reserved.
//   Developed at SunPro, a Sun Microsystems, Inc. business.
//   Permission to use, copy, modify, and distribute this software is freely granted, provided
//   that this notice is preserved.

#include <algorithm>
#include <bit>
#include <cmath>
#include <cstdint>
#include <limits>
#include <numbers>

namespace ge::math {

namespace detail {

/// c0 + c1 x + c2 x^2..., from the inside out.
template <typename... More>
[[nodiscard]] constexpr double series(double x, double first, More... more) noexcept {
    if constexpr (sizeof...(more) == 0U) {
        return first;
    } else {
        return first + (x * series(x, more...));
    }
}

/// A number and the whole number nearest to it, of which `low` holds the last bits.
struct Nearest {
    double whole = 0.0;
    std::uint64_t low = 0U;

    /// `x` is less than 2 to the power 50 away from 0.
    explicit Nearest(double x) noexcept {
        // Next to 3 times 2 to the power 51, a double has no room left for a fraction.
        constexpr double far = 6755399441055744.0;
        const double moved = x + far;
        whole = moved - far;
        low = std::bit_cast<std::uint64_t>(moved);
    }
};

/// How many quarters of a turn an angle is, to the nearest whole number of them.
[[nodiscard]] inline Nearest quarters_in(double angle) noexcept {
    return Nearest(angle * (2.0 * std::numbers::inv_pi));
}

/// The same angle, less than a million away from 0 (not a number for an infinite one): beyond, the
/// number of quarters times the first piece of pi/2 would no longer be exact.
[[nodiscard]] inline double within_reach(double angle) noexcept {
    return std::abs(angle) < 1.0e6 ? angle : std::fmod(angle, 2.0 * std::numbers::pi);
}

/// An angle brought to [-pi/4, pi/4] by quarters of a turn: angle + rest, `rest` being what a
/// double has no room for.
struct Reduced {
    double angle = 0.0;
    double rest = 0.0;
    std::uint64_t quarters = 0U;
};

[[nodiscard]] inline Reduced reduce(double far) noexcept {
    // pi/2 in three pieces, the first two of 33 bits.
    constexpr double piece_1 = 1.57079632673412561417e+00;
    constexpr double piece_2 = 6.07710050630396597660e-11;
    constexpr double piece_3 = 2.02226624879595063154e-21;
    const double x = within_reach(far);
    const Nearest n = quarters_in(x);
    const double first = x - (n.whole * piece_1);
    const double second = n.whole * piece_2;
    const double left = first - second;
    const double last = (n.whole * piece_3) - ((first - left) - second);
    const double angle = left - last;
    return {angle, (left - angle) - last, n.low};
}

/// The sine of a reduced angle.
[[nodiscard]] inline double small_sin(const Reduced& at) noexcept {
    const double x = at.angle;
    const double z = x * x;
    const double cube = z * x;
    const double sum =
        series(z, 8.33333333332248946124e-03, -1.98412698298579493134e-04,
               2.75573137070700676789e-06, -2.50507602534068634195e-08, 1.58969099521155010221e-10);
    return x - (((z * ((0.5 * at.rest) - (cube * sum))) - at.rest) -
                (cube * -1.66666666666666324348e-01));
}

/// The cosine of a reduced angle.
[[nodiscard]] inline double small_cos(const Reduced& at) noexcept {
    const double z = at.angle * at.angle;
    const double sum = z * series(z, 4.16666666666666019037e-02, -1.38888888888741095749e-03,
                                  2.48015872894767294178e-05, -2.75573143513906633035e-07,
                                  2.08757232129817482790e-09, -1.13596475577881948265e-11);
    const double half = 0.5 * z;
    const double near = 1.0 - half;
    return near + (((1.0 - near) - half) + ((z * sum) - (at.angle * at.rest)));
}

/// The sine of a float `more` quarters of a turn further, before it is rounded to a float.
[[nodiscard]] inline double quick_sin(float far, std::uint64_t more) noexcept {
    const double x = within_reach(static_cast<double>(far));
    const Nearest n = quarters_in(x);
    // pi/2 in two pieces, the first of 25 bits.
    const double r =
        (x - (n.whole * 1.57079631090164184570e+00)) - (n.whole * 1.58932547735281966916e-08);
    const double z = r * r;
    const double sine = r * series(z, 1.0, -0.166666666416265235595, 0.0083333293858894631756,
                                   -0.000198393348360966317347, 0.0000027183114939898219064);
    const double cosine = series(z, 1.0, -0.499999997251031003120, 0.0416666233237390631894,
                                 -0.00138867637746099294692, 0.0000243904487962774090654);
    // Both are worked out, and one is taken: quicker than a jump that no processor can foresee.
    const std::uint64_t quarters = n.low + more;
    const double size = (quarters & 1U) != 0U ? cosine : sine;
    return (quarters & 2U) != 0U ? -size : size;
}

/// The arc tangent of low / high, both at least 0 and low at most high, high above 0.
[[nodiscard]] inline double small_atan(double low, double high) noexcept {
    double base = 0.0; // the arc tangent the ratio is brought near to: of 0, 1/2 or 1
    double rest = 0.0;
    double x = 0.0;
    if (16.0 * low < 7.0 * high) {
        x = low / high;
    } else if (16.0 * low < 11.0 * high) {
        base = 4.63647609000806093515e-01;
        rest = 2.26987774529616870924e-17;
        x = ((2.0 * low) - high) / ((2.0 * high) + low);
    } else {
        base = 7.85398163397448278999e-01;
        rest = 3.06161699786838301793e-17;
        x = (low - high) / (low + high);
    }
    const double z = x * x;
    const double w = z * z;
    const double odd = z * series(w, 3.33333333333329318027e-01, 1.42857142725034663711e-01,
                                  9.09088713343650656196e-02, 6.66107313738753120669e-02,
                                  4.97687799461593236017e-02, 1.62858201153657823623e-02);
    const double even = w * series(w, -1.99999999998764832476e-01, -1.11111104054623557880e-01,
                                   -7.69187620504482999495e-02, -5.83357013379057348645e-02,
                                   -3.65315727442169155270e-02);
    return base - (((x * (odd + even)) - rest) - x);
}

// The logarithm of 2 in two pieces, the first with its last bits at 0.
// NOLINTNEXTLINE(modernize-use-std-numbers)
constexpr double ln2_high = 6.93147180369123816490e-01;
constexpr double ln2_low = 1.90821492927058770002e-10;

/// e to the power x, for a result that a float can hold (0 below, infinite above).
[[nodiscard]] inline double exp(double x) noexcept {
    if (!(std::abs(x) < 110.0)) {
        if (x < 0.0) {
            return 0.0;
        }
        return x > 0.0 ? std::numeric_limits<double>::infinity() : x;
    }
    const Nearest n(x * std::numbers::log2e);
    const double high = x - (n.whole * ln2_high);
    const double low = n.whole * ln2_low;
    const double r = high - low;
    const double z = r * r;
    const double c = r - (z * series(z, 1.66666666666666019037e-01, -2.77777777770155933842e-03,
                                     6.61375632143793436117e-05, -1.65339022054652515390e-06,
                                     4.13813679705723846039e-08));
    const double one = 1.0 - ((low - ((r * c) / (2.0 - c))) - high);
    // Times 2 to the power n, written straight into an exponent (the shift drops all but 12 bits).
    return one * std::bit_cast<double>((n.low + 1023U) << 52U);
}

/// The natural logarithm of a float (above 0 and finite), held in a double.
[[nodiscard]] inline double log(double x) noexcept {
    // x = 2 to the power count, times a number near 1 (from sqrt(1/2) to sqrt(2)).
    const auto bits = std::bit_cast<std::uint64_t>(x);
    auto count = static_cast<std::int64_t>(bits >> 52U) - 1023;
    auto near = std::bit_cast<double>((bits & 0x000fffffffffffffULL) | 0x3ff0000000000000ULL);
    if (near > std::numbers::sqrt2) {
        near *= 0.5;
        count += 1;
    }
    const auto n = static_cast<double>(count);
    const double f = near - 1.0;
    const double s = f / (2.0 + f);
    const double z = s * s;
    const double w = z * z;
    const double even =
        w * series(w, 3.999999999940941908e-01, 2.222219843214978396e-01, 1.531383769920937332e-01);
    const double odd = z * series(w, 6.666666666666735130e-01, 2.857142874366239149e-01,
                                  1.818357216161805012e-01, 1.479819860511658591e-01);
    const double half = 0.5 * f * f;
    return (n * ln2_high) - ((half - ((s * (half + even + odd)) + (n * ln2_low))) - f);
}

} // namespace detail

/// The sine of an angle in radians.
[[nodiscard]] inline double sin(double x) noexcept {
    const detail::Reduced at = detail::reduce(x);
    const double size = (at.quarters & 1U) != 0U ? detail::small_cos(at) : detail::small_sin(at);
    return (at.quarters & 2U) != 0U ? -size : size;
}
[[nodiscard]] inline float sin(float x) noexcept {
    return static_cast<float>(detail::quick_sin(x, 0U));
}

/// The cosine of an angle in radians.
[[nodiscard]] inline double cos(double x) noexcept {
    const detail::Reduced at = detail::reduce(x);
    const double size = (at.quarters & 1U) != 0U ? detail::small_sin(at) : detail::small_cos(at);
    return ((at.quarters + 1U) & 2U) != 0U ? -size : size;
}
[[nodiscard]] inline float cos(float x) noexcept {
    return static_cast<float>(detail::quick_sin(x, 1U));
}

/// The tangent of an angle in radians.
[[nodiscard]] inline float tan(float x) noexcept {
    const detail::Reduced at = detail::reduce(static_cast<double>(x));
    const double sine = detail::small_sin(at);
    const double cosine = detail::small_cos(at);
    return static_cast<float>((at.quarters & 1U) != 0U ? -cosine / sine : sine / cosine);
}

/// The angle of the point (x, y) seen from the origin, from -pi to pi: 0 along x, pi/2 along y.
[[nodiscard]] inline double atan2(double y, double x) noexcept {
    if (std::isnan(x) || std::isnan(y)) {
        return x + y;
    }
    double across = std::abs(x);
    double up = std::abs(y);
    if (std::isinf(across) || std::isinf(up)) {
        across = std::isinf(across) ? 1.0 : 0.0;
        up = std::isinf(up) ? 1.0 : 0.0;
    }
    const double high = std::max(across, up);
    double angle = high > 0.0 ? detail::small_atan(std::min(across, up), high) : 0.0;
    if (up > across) {
        angle = (0.5 * std::numbers::pi) - angle;
    }
    if (std::signbit(x)) {
        angle = std::numbers::pi - angle;
    }
    return std::signbit(y) ? -angle : angle;
}
[[nodiscard]] inline float atan2(float y, float x) noexcept {
    return static_cast<float>(atan2(static_cast<double>(y), static_cast<double>(x)));
}

/// The angle, from -pi/2 to pi/2, whose sine is x (from -1 to 1).
[[nodiscard]] inline float asin(float x) noexcept {
    const auto sine = static_cast<double>(x);
    return static_cast<float>(atan2(sine, std::sqrt((1.0 - sine) * (1.0 + sine))));
}

/// The angle, from 0 to pi, whose cosine is x (from -1 to 1).
[[nodiscard]] inline float acos(float x) noexcept {
    const auto cosine = static_cast<double>(x);
    return static_cast<float>(atan2(std::sqrt((1.0 - cosine) * (1.0 + cosine)), cosine));
}

/// The length of (x, y).
[[nodiscard]] inline float hypot(float x, float y) noexcept {
    const auto across = static_cast<double>(x);
    const auto up = static_cast<double>(y);
    return static_cast<float>(std::sqrt((across * across) + (up * up)));
}

/// e to the power x.
[[nodiscard]] inline float exp(float x) noexcept {
    return static_cast<float>(detail::exp(static_cast<double>(x)));
}

/// The natural logarithm of x: minus infinity at 0, not a number below.
[[nodiscard]] inline float log(float x) noexcept {
    if (!(x > 0.0F)) {
        return x == 0.0F ? -std::numeric_limits<float>::infinity()
                         : std::numeric_limits<float>::quiet_NaN();
    }
    return std::isinf(x) ? x : static_cast<float>(detail::log(static_cast<double>(x)));
}

/// x to the power y. Below 0, x takes whole powers only (not a number otherwise).
[[nodiscard]] inline float pow(float x, float y) noexcept {
    constexpr float infinite = std::numeric_limits<float>::infinity();
    if (x > 0.0F && x < infinite && std::abs(y) < infinite) {
        return static_cast<float>(
            detail::exp(static_cast<double>(y) * detail::log(static_cast<double>(x))));
    }
    if (y == 0.0F || x == 1.0F) {
        return 1.0F;
    }
    if (std::isnan(x) || std::isnan(y)) {
        return x + y;
    }
    const float size = std::abs(x);
    const bool odd = std::abs(std::fmod(y, 2.0F)) == 1.0F;
    const float sign = std::signbit(x) && odd ? -1.0F : 1.0F;
    if (size == 1.0F) { // (-1 to a whole power, or to an infinite one)
        return std::floor(y) == y ? sign : std::numeric_limits<float>::quiet_NaN();
    }
    if (size == 0.0F || size == infinite || std::abs(y) == infinite) {
        return (size > 1.0F) == (y > 0.0F) ? sign * infinite : sign * 0.0F;
    }
    return std::floor(y) == y ? sign * pow(size, y) : std::numeric_limits<float>::quiet_NaN();
}

/// From a (at t = 0) to b (at t = 1), exactly at both ends and never back in between.
[[nodiscard]] constexpr float lerp(float a, float b, float t) noexcept {
    if ((a <= 0.0F && b >= 0.0F) || (a >= 0.0F && b <= 0.0F)) {
        return (t * b) + ((1.0F - t) * a);
    }
    if (t == 1.0F) {
        return b;
    }
    const float at = a + (t * (b - a));
    return (t > 1.0F) == (b > a) ? std::max(at, b) : std::min(at, b);
}

} // namespace ge::math
