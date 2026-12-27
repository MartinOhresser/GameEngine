#include "ge/core/math.hpp"

#include "../support/mini_test.hpp"

#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstdint>
#include <limits>
#include <numbers>

namespace {

constexpr float infinite = std::numeric_limits<float>::infinity();
constexpr float no_number = std::numeric_limits<float>::quiet_NaN();

/// How many floats apart two floats of the same sign are.
std::int64_t apart(float a, float b) {
    if (a == b) {
        return 0;
    }
    return std::abs(std::int64_t{std::bit_cast<std::int32_t>(a)} -
                    std::int64_t{std::bit_cast<std::int32_t>(b)});
}

/// The furthest that `ours` goes from `theirs`, in floats, over `steps` values from low to high.
template <typename Ours, typename Theirs>
std::int64_t furthest(float low, float high, Ours ours, Theirs theirs, int steps = 20000) {
    std::int64_t most = 0;
    for (int i = 0; i <= steps; i += 1) {
        const float x = low + ((high - low) * static_cast<float>(i) / static_cast<float>(steps));
        most = std::max(most, apart(ours(x), static_cast<float>(theirs(static_cast<double>(x)))));
    }
    return most;
}

} // namespace

TEST_CASE("math: a float is the nearest one, or next to it, against the library in double") {
    namespace m = ge::math;
    using D = double;
    for (const float range : {1.0F, 10.0F, 1000.0F}) {
        CHECK(furthest(
                  -range, range, [](float x) { return m::sin(x); },
                  [](D x) { return std::sin(x); }) <= 1);
        CHECK(furthest(
                  -range, range, [](float x) { return m::cos(x); },
                  [](D x) { return std::cos(x); }) <= 1);
        CHECK(furthest(
                  -range, range, [](float x) { return m::tan(x); },
                  [](D x) { return std::tan(x); }) <= 1);
        CHECK(furthest(
                  -range, range, [](float x) { return m::atan2(x, 3.0F); },
                  [](D x) { return std::atan2(x, 3.0); }) <= 1);
        CHECK(furthest(
                  -range, range, [](float x) { return m::atan2(-2.0F, x); },
                  [](D x) { return std::atan2(-2.0, x); }) <= 1);
        CHECK(furthest(
                  -range, range, [](float x) { return m::hypot(x, 0.7F); },
                  [](D x) { return std::hypot(x, static_cast<D>(0.7F)); }) <= 1);
    }
    CHECK(furthest(
              -1.0F, 1.0F, [](float x) { return m::asin(x); }, [](D x) { return std::asin(x); }) <=
          1);
    CHECK(furthest(
              -1.0F, 1.0F, [](float x) { return m::acos(x); }, [](D x) { return std::acos(x); }) <=
          1);
    CHECK(furthest(
              -87.0F, 88.0F, [](float x) { return m::exp(x); }, [](D x) { return std::exp(x); }) <=
          1);
    CHECK(furthest(
              1e-6F, 50.0F, [](float x) { return m::log(x); }, [](D x) { return std::log(x); }) <=
          1);
    for (const float power : {-3.0F, -0.5F, 0.3F, 1.0F, 1.5F, 2.0F, 2.4F, 7.0F}) {
        CHECK(furthest(
                  1e-4F, 60.0F, [power](float x) { return m::pow(x, power); },
                  [power](D x) { return std::pow(x, static_cast<D>(power)); }) <= 1);
    }
}

TEST_CASE("math: the double sine, cosine and angle are right to some 1e-15") {
    double worst = 0.0;
    for (int i = -40000; i <= 40000; i += 1) {
        const double x = static_cast<double>(i) * 0.0371;
        worst = std::max(worst, std::abs(ge::math::sin(x) - std::sin(x)));
        worst = std::max(worst, std::abs(ge::math::cos(x) - std::cos(x)));
        worst = std::max(worst, std::abs(ge::math::atan2(x, 11.0) - std::atan2(x, 11.0)));
        worst = std::max(worst, std::abs(ge::math::atan2(5.0, x) - std::atan2(5.0, x)));
    }
    CHECK(worst < 1e-15);
    // Far away the angle is known less well, and stays an angle.
    CHECK(std::abs(ge::math::sin(1.0e9) - std::sin(1.0e9)) < 1e-6);
    CHECK(std::abs(ge::math::cos(3.0e30F)) <= 1.0F);
}

TEST_CASE("math: the ends, the signs and what is no number") {
    namespace m = ge::math;
    constexpr float pi = std::numbers::pi_v<float>;
    CHECK(m::sin(0.0F) == 0.0F);
    CHECK(std::signbit(m::sin(-0.0F)));
    CHECK(m::cos(0.0F) == 1.0F);
    CHECK(std::isnan(m::sin(infinite)));
    CHECK(std::isnan(m::cos(no_number)));
    CHECK(m::atan2(0.0F, 0.0F) == 0.0F);
    CHECK(m::atan2(0.0F, 2.0F) == 0.0F);
    CHECK(m::atan2(0.0F, -2.0F) == pi);
    CHECK(m::atan2(-0.0F, -2.0F) == -pi);
    CHECK(m::atan2(3.0F, 0.0F) == 0.5F * pi);
    CHECK(m::atan2(-3.0F, 0.0F) == -0.5F * pi);
    CHECK(m::atan2(1.0F, infinite) == 0.0F);
    CHECK(m::atan2(infinite, infinite) == 0.25F * pi);
    CHECK(std::isnan(m::atan2(no_number, 1.0F)));
    CHECK(m::acos(1.0F) == 0.0F);
    CHECK(m::acos(-1.0F) == pi);
    CHECK(m::asin(1.0F) == 0.5F * pi);
    CHECK(std::isnan(m::acos(1.5F)));
    CHECK(m::hypot(3.0F, -4.0F) == 5.0F);
    CHECK(m::hypot(1e30F, 1e30F) < infinite); // (its squares do not fit in a float)
    CHECK(m::exp(0.0F) == 1.0F);
    CHECK(m::exp(200.0F) == infinite);
    CHECK(m::exp(-infinite) == 0.0F);
    CHECK(std::isnan(m::exp(no_number)));
    CHECK(m::log(1.0F) == 0.0F);
    CHECK(m::log(0.0F) == -infinite);
    CHECK(m::log(infinite) == infinite);
    CHECK(std::isnan(m::log(-1.0F)));
}

TEST_CASE("math: powers, as the library has them") {
    const std::array<float, 14> values{0.0F,  -0.0F, 0.5F,  1.0F,     -1.0F,     2.0F,      -2.0F,
                                       -0.5F, 3.0F,  -3.0F, infinite, -infinite, no_number, 0.25F};
    for (const float x : values) {
        for (const float y : values) {
            const float ours = ge::math::pow(x, y);
            const float theirs = std::pow(x, y);
            CHECK((std::isnan(theirs) ? std::isnan(ours) : ours == theirs));
            CHECK((std::isnan(theirs) || std::signbit(ours) == std::signbit(theirs)));
        }
    }
    CHECK(ge::math::pow(2.0F, 10.0F) == 1024.0F);
    CHECK(ge::math::pow(7.3F, 1.0F) == 7.3F);
    CHECK(ge::math::pow(10.0F, 60.0F) == infinite);
}

TEST_CASE("math: lerp ends where it should") {
    CHECK(ge::math::lerp(0.1F, 0.7F, 0.0F) == 0.1F);
    CHECK(ge::math::lerp(0.1F, 0.7F, 1.0F) == 0.7F);
    CHECK(ge::math::lerp(-2.0F, 4.0F, 0.5F) == 1.0F);
    CHECK(ge::math::lerp(1.0F, 3.0F, 2.0F) == 5.0F);
    CHECK(ge::math::lerp(5.0F, 5.0F, 0.3F) == 5.0F);
}

TEST_CASE("math: the very same bits on every system") {
    // The sum of everything, bit by bit. Every compiler, system and processor of the CI has to find
    // this one number: when it changes on one of them alone, a recorded game goes astray there.
    std::uint64_t sum = 0U;
    const auto add = [&sum](double value) {
        sum = (sum ^ std::bit_cast<std::uint64_t>(value)) * 0x100000001b3ULL;
        sum ^= sum >> 29U;
    };
    for (int i = -3000; i <= 3000; i += 1) {
        const float x = static_cast<float>(i) * 0.0371F;
        const float share = static_cast<float>(i) / 3000.0F;
        const auto wide = static_cast<double>(x) * 977.13;
        add(ge::math::sin(wide));
        add(ge::math::cos(wide));
        add(ge::math::atan2(wide, 41.7));
        for (const float value :
             {ge::math::sin(x), ge::math::cos(x), ge::math::tan(x), ge::math::atan2(x, 1.7F),
              ge::math::atan2(2.3F, x), ge::math::asin(share), ge::math::acos(share),
              ge::math::hypot(x, 1.3F), ge::math::exp(x * 0.5F), ge::math::log(std::abs(x) + 0.1F),
              ge::math::pow(std::abs(x), 1.7F), ge::math::lerp(x, 3.3F, share)}) {
            add(static_cast<double>(value));
        }
    }
    CHECK(sum == 0xe4789bc433d37c1bULL);
}
