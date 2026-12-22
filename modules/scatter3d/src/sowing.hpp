#pragma once

// Where the things of a Scatter grow: a pure function of its components, the ground and the
// game's tables.

#include "ge/app/grid.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/scatter3d/scatter3d.gen.hpp"
#include "ge/mod/transform3d/ground.hpp"

#include <cstdint>
#include <vector>

namespace ge::mod::scatter3d {

/// A Clearing where it is.
struct PlacedClearing {
    Clearing clearing;
    float x = 0.0F;
    float z = 0.0F;
    float cos_yaw = 1.0F;
    float sin_yaw = 0.0F;
};

/// A Scatter with what it sows, where it sows it and what keeps it away.
struct Sower {
    Scatter scatter;
    Vec3 center;
    std::vector<Choice> choices;
    std::vector<PlacedClearing> clearings;
};

/// A thing that grew.
struct Sown {
    Vec3 position;
    Vec3 up;          ///< The direction the ground faces under it.
    float yaw = 0.0F; ///< Degrees.
    float scale = 1.0F;
    float light = 0.0F;       ///< From -1 to 1, its own: how light or dark it is.
    float warm = 0.0F;        ///< From -1 to 1, its own: how warm or cold.
    float keep = 0.0F;        ///< From 0 to 1, its own: how far it is still drawn.
    std::uint32_t choice = 0; ///< Its place among the sower's choices.
};

/// The things of `sower` on `ground`; `grid` may be null.
[[nodiscard]] std::vector<Sown> sow_things(const Sower& sower, const transform3d::Ground& ground,
                                           const app::NumberGrid* grid);

} // namespace ge::mod::scatter3d
