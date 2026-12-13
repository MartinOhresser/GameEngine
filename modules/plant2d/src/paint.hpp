#pragma once

#include "ge/mod/plant2d/plant2d.gen.hpp"
#include "ge/mod/plant2d/shape.hpp"

#include <cstdint>
#include <vector>

namespace ge::mod::plant2d {

/// The picture of a plant grown into `shape`, `box` big: colours 0xRRGGBBAA, row after row.
[[nodiscard]] std::vector<std::uint32_t> paint(const Plant& plant, const Shape& shape,
                                               const Box& box);

/// What colours its picture shows (as many of each as its steps let show): a new key, a new
/// picture.
[[nodiscard]] std::uint32_t colour_key(const Plant& plant);

} // namespace ge::mod::plant2d
