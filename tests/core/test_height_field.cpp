// The grid of heights of a relief and the noise that shapes it.
#include "ge/core/height_field.hpp"
#include "ge/core/noise.hpp"

#include "../support/mini_test.hpp"

#include <cmath>
#include <vector>

namespace {

bool near(float a, float b, float within = 1e-3F) {
    return std::abs(a - b) < within;
}

/// 3 by 3 points, 2 apart, from (-2, -2), rising by 1 a unit along X.
ge::HeightField slope() {
    return ge::HeightField(-2.0F, -2.0F, 2.0F, 3U, 3U,
                           {-2.0F, 0.0F, 2.0F, -2.0F, 0.0F, 2.0F, -2.0F, 0.0F, 2.0F});
}

/// Flat but for its middle point, 1 high.
ge::HeightField pyramid() {
    return ge::HeightField(-1.0F, -1.0F, 1.0F, 3U, 3U,
                           {0.0F, 0.0F, 0.0F, 0.0F, 1.0F, 0.0F, 0.0F, 0.0F, 0.0F});
}

} // namespace

TEST_CASE("height field: heights and directions between the points of the grid") {
    const ge::HeightField field = slope();
    CHECK(near(field.height(0.5F, 0.3F).value_or(9.0F), 0.5F));
    CHECK(near(field.height(-2.0F, -2.0F).value_or(9.0F), -2.0F));
    CHECK(near(field.height(2.0F, 2.0F).value_or(9.0F), 2.0F));
    CHECK(!field.height(2.1F, 0.0F).has_value());
    CHECK(!field.height(0.0F, -2.1F).has_value());
    CHECK(near(field.normal(0.4F, -1.0F).x, -std::sqrt(0.5F)));
    CHECK(near(field.normal(0.4F, -1.0F).y, std::sqrt(0.5F)));
    CHECK(near(field.normal(9.0F, 9.0F).y, 1.0F));
    CHECK(near(field.low(), -2.0F));
    CHECK(near(field.high(), 2.0F));
}

TEST_CASE("height field: a grid too small or without all its heights is empty") {
    CHECK(ge::HeightField(0.0F, 0.0F, 1.0F, 1U, 5U, {0.0F, 0.0F, 0.0F, 0.0F, 0.0F}).empty());
    CHECK(ge::HeightField(0.0F, 0.0F, 1.0F, 2U, 2U, {0.0F}).empty());
    const ge::HeightField none;
    CHECK(!none.height(0.0F, 0.0F).has_value());
    CHECK(!none.touch({0.0F, 0.0F, 0.0F}, 1.0F).has_value());
    CHECK(!none.ray({0.0F, 1.0F, 0.0F}, {0.0F, -1.0F, 0.0F}, 9.0F).has_value());
}

TEST_CASE("height field: a cell is cut along the diagonal that climbs the least") {
    const ge::HeightField field(0.0F, 0.0F, 1.0F, 2U, 2U, {0.0F, 1.0F, 1.0F, 0.0F});
    CHECK(near(field.height(0.5F, 0.5F).value_or(9.0F), 0.0F));
    const ge::HeightField other(0.0F, 0.0F, 1.0F, 2U, 2U, {1.0F, 0.0F, 0.0F, 1.0F});
    CHECK(near(other.height(0.5F, 0.5F).value_or(9.0F), 1.0F));
}

TEST_CASE("height field: a ball is pushed out along the way the ground faces") {
    const ge::HeightField field = slope();
    // 0.5 over the surface, straight out of it.
    const float side = std::sqrt(0.5F) * 0.5F;
    const auto met = field.touch({-side, side, 0.0F}, 0.75F).value_or(ge::HeightField::Meeting{});
    CHECK(near(met.distance, 0.25F));
    CHECK(near(met.normal.x, -std::sqrt(0.5F)));
    CHECK(!field.touch({-side, side, 0.0F}, 0.4F).has_value());
    CHECK(!field.touch({0.0F, 9.0F, 0.0F}, 1.0F).has_value());
    CHECK(!field.touch({8.0F, 0.0F, 0.0F}, 1.0F).has_value());
}

TEST_CASE("height field: a ball under the ground comes back over it") {
    const ge::HeightField field = slope();
    const auto met = field.touch({0.0F, -1.0F, 0.0F}, 0.5F).value_or(ge::HeightField::Meeting{});
    CHECK(near(met.distance, 0.5F + std::sqrt(0.5F)));
    // A centre right on the surface has a way out too.
    const auto on = field.touch({0.5F, 0.5F, 0.1F}, 0.5F).value_or(ge::HeightField::Meeting{});
    CHECK(near(on.distance, 0.5F));
}

TEST_CASE("height field: a ball leans on a tip and on an edge") {
    const ge::HeightField field = pyramid();
    const auto tip = field.touch({0.0F, 1.4F, 0.0F}, 0.5F).value_or(ge::HeightField::Meeting{});
    CHECK(near(tip.normal.y, 1.0F));
    CHECK(near(tip.distance, 0.1F));
    // Beyond the last points, the border still stops it.
    const auto border = field.touch({1.2F, 0.0F, 0.1F}, 0.5F).value_or(ge::HeightField::Meeting{});
    CHECK(near(border.normal.x, 1.0F));
}

TEST_CASE("height field: a ray finds the ground from above, and nothing from under it") {
    const ge::HeightField field = slope();
    const auto down = field.ray({1.0F, 5.0F, 0.3F}, {0.0F, -1.0F, 0.0F}, 50.0F)
                          .value_or(ge::HeightField::Meeting{});
    CHECK(near(down.distance, 4.0F));
    CHECK(!field.ray({1.0F, 5.0F, 0.3F}, {0.0F, -1.0F, 0.0F}, 3.0F).has_value());
    CHECK(!field.ray({1.0F, -5.0F, 0.3F}, {0.0F, 1.0F, 0.0F}, 50.0F).has_value());
    CHECK(!field.ray({9.0F, 5.0F, 0.3F}, {0.0F, -1.0F, 0.0F}, 50.0F).has_value());
    // Across the whole grid, from outside of it, both ways.
    const auto flat = field.ray({-6.0F, 1.5F, 0.3F}, {1.0F, 0.0F, 0.0F}, 50.0F)
                          .value_or(ge::HeightField::Meeting{});
    CHECK(near(flat.distance, 7.5F));
    const ge::Vec3 way = ge::normalize(ge::Vec3{-1.0F, -1.0F, -0.4F});
    const auto aslant = field.ray({3.0F, 3.0F, 1.0F}, way, 50.0F);
    CHECK(!aslant.has_value()); // along the slope: it never comes down on it
    const ge::Vec3 steep = ge::normalize(ge::Vec3{-1.0F, -2.0F, -0.4F});
    const auto met = field.ray({3.0F, 3.0F, 1.0F}, steep, 50.0F);
    CHECK(!met.has_value()); // over the grid it would already be under the ground
}

TEST_CASE("height field: a ray crosses many cells to a far crest") {
    std::vector<float> heights(std::size_t{64} * 64U, 0.0F);
    heights[(std::size_t{32} * 64U) + 50U] = 4.0F;
    const ge::HeightField field(0.0F, 0.0F, 1.0F, 64U, 64U, std::move(heights));
    const ge::Vec3 from{2.0F, 2.0F, 5.0F};
    const ge::Vec3 way = ge::normalize(ge::Vec3{49.8F, 3.0F, 32.0F} - from);
    const auto met = field.ray(from, way, 200.0F).value_or(ge::HeightField::Meeting{});
    const ge::Vec3 at = from + (way * met.distance);
    CHECK(near(at.y, field.height(at.x, at.z).value_or(-9.0F), 1e-2F));
    CHECK(at.x > 48.0F);
}

TEST_CASE("noise: smooth, from 0 to 1, the same for the same place and seed") {
    float low = 1.0F;
    float high = 0.0F;
    for (int i = 0; i < 400; i += 1) {
        const float x = static_cast<float>(i) * 0.37F;
        const float value = ge::fractal_noise(x, -x * 0.5F, 7U, 4U);
        low = std::fmin(low, value);
        high = std::fmax(high, value);
        CHECK(std::abs(value - ge::fractal_noise(x + 0.001F, -x * 0.5F, 7U, 4U)) < 0.05F);
    }
    CHECK(low >= 0.0F);
    CHECK(high <= 1.0F);
    CHECK(high - low > 0.4F);
    CHECK(ge::value_noise(3.2F, 4.1F, 1U) == ge::value_noise(3.2F, 4.1F, 1U));
    CHECK(ge::value_noise(3.2F, 4.1F, 1U) != ge::value_noise(3.2F, 4.1F, 2U));
    CHECK(near(ge::smooth_step(0.0F, 2.0F, 1.0F), 0.5F));
    CHECK(ge::smooth_step(1.0F, 1.0F, 0.9F) == 0.0F);
    CHECK(ge::smooth_step(1.0F, 1.0F, 1.0F) == 1.0F);
}
