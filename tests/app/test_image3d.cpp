#include "ge/app/shadow_cascades.hpp"
#include "ge/app/tone.hpp"

#include "mini_test.hpp"

#include <cmath>

namespace {

ge::app::View3D looking_north(float x) {
    ge::app::View3D view;
    view.eye = {x, 2.0F, 0.0F};
    view.target = {x, 2.0F, -10.0F};
    return view;
}

const ge::Vec3 sun{0.4F, -0.5F, -0.3F};

} // namespace

TEST_CASE("image3d: the shadow cascades follow one another out to the distance asked for") {
    const auto cascades =
        ge::app::shadow_cascades(looking_north(0.0F), 16.0F / 9.0F, sun, {3, 2048, 120.0F});
    REQUIRE(cascades.size() == 3U);
    CHECK(cascades[0].far_distance < cascades[1].far_distance);
    CHECK(cascades[1].far_distance < cascades[2].far_distance);
    CHECK(std::abs(cascades[2].far_distance - 120.0F) < 0.01F);
    CHECK(cascades[0].texel < cascades[2].texel);
    // What is straight ahead, at the end of each slice, falls inside that slice's map.
    for (const auto& cascade : cascades) {
        const ge::Vec3 ahead{0.0F, 0.0F, -cascade.far_distance};
        const ge::Vec3 in_map = cascade.matrix.point(ahead);
        CHECK(std::abs(in_map.x) <= 1.0F);
        CHECK(std::abs(in_map.y) <= 1.0F);
        CHECK(in_map.z >= 0.0F);
        CHECK(in_map.z <= 1.0F);
    }
    CHECK(ge::app::shadow_cascades(looking_north(0.0F), 1.0F, sun, {0, 2048, 120.0F}).empty());
    CHECK(ge::app::shadow_cascades(looking_north(0.0F), 1.0F, {}, {3, 2048, 120.0F}).empty());
}

TEST_CASE("image3d: a shadow map moves by whole pixels as the eye moves") {
    const ge::app::ShadowSettings settings{2, 1024, 80.0F};
    const auto before = ge::app::shadow_cascades(looking_north(0.0F), 1.5F, sun, settings);
    const auto after = ge::app::shadow_cascades(looking_north(0.0137F), 1.5F, sun, settings);
    REQUIRE(before.size() == 2U);
    REQUIRE(after.size() == 2U);
    const ge::Vec3 fixed{1.0F, 0.0F, -6.0F};
    for (std::size_t i = 0; i < 2U; i += 1U) {
        // In pixels of the map: the same world point moved by a whole number of them.
        const float moved_x =
            (after[i].matrix.point(fixed).x - before[i].matrix.point(fixed).x) * 512.0F;
        const float moved_y =
            (after[i].matrix.point(fixed).y - before[i].matrix.point(fixed).y) * 512.0F;
        CHECK(std::abs(moved_x - std::round(moved_x)) < 0.01F);
        CHECK(std::abs(moved_y - std::round(moved_y)) < 0.01F);
    }
}

TEST_CASE("image3d: light becomes screen colours, bright things rolling off") {
    CHECK(std::abs(ge::app::srgb_from_linear(ge::app::linear_from_srgb(0.5F)) - 0.5F) < 1e-4F);
    CHECK(ge::app::aces({}, 1.0F).x < 0.001F);
    const float middle = ge::app::aces({0.18F, 0.18F, 0.18F}, 1.0F).x;
    const float bright = ge::app::aces({4.0F, 4.0F, 4.0F}, 1.0F).x;
    CHECK(middle > 0.1F);
    CHECK(middle < 0.4F);
    CHECK(bright > 0.9F);
    CHECK(bright <= 1.0F);
    CHECK(ge::app::aces({0.18F, 0.18F, 0.18F}, 2.0F).x > middle);
}
