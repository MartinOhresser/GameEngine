#pragma once

#include "ge/mod/plant2d/plant2d.gen.hpp"
#include "ge/mod/plant2d/shape.hpp"

#include <cstdint>
#include <vector>

namespace ge::mod::plant2d {

/// The picture of a plant grown into `shape`, `box` big: colours 0xRRGGBBAA, row after row.
[[nodiscard]] std::vector<std::uint32_t> paint(const Plant& plant, const Shape& shape,
                                               const Box& box);

} // namespace ge::mod::plant2d
