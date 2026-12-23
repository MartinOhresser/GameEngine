#pragma once

// The small shapes particles are copies of, as models made by code (ge/app/made_models.hpp):
// about one unit across, centred on the origin, white, so that a tint gives them any colour.

#include "ge/app/model.hpp"

#include <cstdint>
#include <memory>

namespace ge::mod::particles3d {

/// The values of `Emitter.shape`.
enum class Shape : std::uint32_t {
    Ball = 0,
    Cube = 1,
    Splinter = 2,
    Flake = 3,
    Puff = 4,
    Flame = 5
};
inline constexpr std::uint32_t shape_count = 6;

[[nodiscard]] std::shared_ptr<const app::ModelData> make_shape(Shape shape);

} // namespace ge::mod::particles3d
