#include "ge/core/swell.hpp"

#include "../support/mini_test.hpp"

#include <algorithm>
#include <cmath>

namespace {

bool near(float a, float b, float within) {
    return std::abs(a - b) < within;
}

} // namespace

TEST_CASE("swell: waves stay within their height, and a calm sea is flat") {
    const ge::Swell swell(1.0F, 20.0F, 30.0F, 0.7F, 12.5);
    float low = 0.0F;
    float high = 0.0F;
    for (int i = 0; i < 2000; i += 1) {
        const float at = swell.height(static_cast<float>(i) * 0.37F, static_cast<float>(i) * 0.11F);
        low = std::min(low, at);
        high = std::max(high, at);
    }
    CHECK(high > 0.3F);
    CHECK(high <= 0.5F);
    CHECK(low < -0.3F);
    CHECK(low >= -0.5F);
    CHECK(swell.height(3.0F, 4.0F, 0.0F) == 0.0F);
    const ge::Swell calm(0.0F, 20.0F, 0.0F, 1.0F, 3.0);
    CHECK(calm.height(5.0F, 6.0F) == 0.0F);
    CHECK(calm.normal(5.0F, 6.0F).y == 1.0F);
}

TEST_CASE("swell: the height over a place is that of the point the waves bring there") {
    const ge::Swell swell(1.6F, 14.0F, 100.0F, 1.0F, 40.0);
    for (int i = 0; i < 40; i += 1) {
        const float x = static_cast<float>(i) * 1.3F;
        const ge::Vec3 moved = swell.shift(x, 2.0F);
        CHECK(near(swell.height(x + moved.x, 2.0F + moved.z), moved.y, 0.03F));
    }
}

TEST_CASE("swell: the normal is that of the surface around") {
    const ge::Swell swell(1.0F, 16.0F, 200.0F, 0.6F, 7.0);
    constexpr float step = 0.05F;
    for (int i = 0; i < 20; i += 1) {
        const float x = static_cast<float>(i) * 2.1F;
        const ge::Vec3 normal = swell.normal(x, 1.0F);
        const float along_x =
            (swell.height(x + step, 1.0F) - swell.height(x - step, 1.0F)) / (2.0F * step);
        const float along_z =
            (swell.height(x, 1.0F + step) - swell.height(x, 1.0F - step)) / (2.0F * step);
        CHECK(near(-normal.x / normal.y, along_x, 0.03F));
        CHECK(near(-normal.z / normal.y, along_z, 0.03F));
    }
}

TEST_CASE("swell: waves go where they look, and a day later as smoothly") {
    // A long low swell towards -Z: a crest seen now is further along -Z a moment later.
    const auto crest = [](double seconds) {
        const ge::Swell swell(1.0F, 40.0F, 0.0F, 0.0F, seconds);
        const auto& wave = swell.waves().front();
        return (1.5707963F + wave.phase) / wave.number;
    };
    CHECK(crest(0.5) > crest(0.25)); // counted along the way the wave goes
    const ge::Swell swell(1.0F, 40.0F, 0.0F, 0.0F, 0.0);
    CHECK(near(swell.waves().front().z, -1.0F, 1e-6F));
    const ge::Swell late(1.0F, 40.0F, 0.0F, 0.5F, 86400.0);
    const ge::Swell later(1.0F, 40.0F, 0.0F, 0.5F, 86400.0 + (1.0 / 60.0));
    CHECK(near(late.height(3.0F, 3.0F), later.height(3.0F, 3.0F), 0.03F));
    CHECK(late.height(3.0F, 3.0F) != later.height(3.0F, 3.0F));
}
