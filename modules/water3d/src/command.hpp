#pragma once

// What the renderer is told of a Water: the drawing half of water3d.

#include "ge/app/water.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/water3d/surface.hpp"

#include <vector>

namespace ge::mod::water3d {

/// The Foam shapes of the world that are drawn.
[[nodiscard]] std::vector<app::WaterFoam> foams_of(const ecs::World& world);

/// How to draw `body`: its waves where they are between the last two ticks when the host draws in
/// real time, over the largest relief it covers.
[[nodiscard]] app::WaterCommand command_of(const ecs::World& world, const Body& body);

} // namespace ge::mod::water3d
