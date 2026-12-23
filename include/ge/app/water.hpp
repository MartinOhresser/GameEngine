#pragma once

// What a renderer is told to draw water in 3D: a surface moved by a swell, over a ground it knows
// the depth of. The same swell carries what floats (ge/core/swell.hpp).

#include "ge/core/height_field.hpp"
#include "ge/core/math3d.hpp"
#include "ge/core/swell.hpp"

#include <cstdint>
#include <memory>
#include <vector>

namespace ge::app {

/// Foam around something that stands in the water: a rectangle or an ellipse seen from above.
struct WaterFoam {
    float x = 0.0F; ///< Its middle.
    float z = 0.0F;
    float half_width = 0.5F; ///< Along its own X.
    float half_depth = 0.5F; ///< Along its own Z.
    float cosine = 1.0F;     ///< Of its turn about Y.
    float sine = 0.0F;
    float reach = 0.5F;    ///< How far from its outline the foam goes.
    float strength = 1.0F; ///< 0 to 1.
    bool round = false;    ///< The ellipse in the rectangle.
    float front = 1.0F;    ///< How wide its end at -Z is, as a share of its width (not round).
    float back = 1.0F;     ///< The same at +Z.
    bool dry = false;      ///< No water inside of it.
};

/// Water to draw this frame. Colours are 0xRRGGBBAA, like those of shapes.
struct WaterCommand {
    Vec3 center;          ///< Of the still surface.
    float width = 0.0F;   ///< Along X; 0: as far as one sees.
    float depth = 0.0F;   ///< Along Z; 0: as far as one sees.
    Swell swell;          ///< The waves now.
    float calm = 0.5F;    ///< The waves are whole where the water is deeper than this, none at 0.
    float seconds = 0.0F; ///< Of the small waves and the foam: how long they have moved.
    std::uint32_t shallow = 0x56BEBAFFU; ///< The colour of water one sees the ground through.
    std::uint32_t deep = 0x0E3E5CFFU;    ///< The colour of water one does not.
    std::uint32_t land = 0x3E5436FFU;    ///< The colour of the ground mirrored in it.
    float clarity = 6.0F;                ///< How many units of water the ground shows through.
    float ripple = 0.5F;                 ///< The strength of the small waves, 0 to 1.
    float roughness = 0.08F;             ///< How wide the sun spreads on it, 0 to 1.
    float foam = 0.5F;                   ///< How deep the foam goes along a shore; 0: none.
    std::shared_ptr<const HeightField> ground; ///< Under it; null: deep everywhere.
    std::vector<WaterFoam> foams;              ///< Around what stands in it.
};

} // namespace ge::app
