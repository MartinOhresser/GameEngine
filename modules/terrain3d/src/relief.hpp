#pragma once

// The heights and the colours of a relief: pure functions of its components.

#include "ge/app/grid.hpp"
#include "ge/app/model.hpp"
#include "ge/core/height_field.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/terrain3d/terrain3d.gen.hpp"

#include <cstddef>
#include <vector>

namespace ge::mod::terrain3d {

/// A Shape where it is laid.
struct PlacedShape {
    Shape shape;
    float x = 0.0F;
    float y = 0.0F;
    float z = 0.0F;
    float cos_yaw = 1.0F;
    float sin_yaw = 0.0F;
};

/// The relief of `terrain` centred on `center`, its Shapes applied in the order they are given.
/// `grid` may be null.
[[nodiscard]] HeightField make_relief(const Terrain& terrain, Vec3 center,
                                      const app::NumberGrid* grid,
                                      const std::vector<PlacedShape>& shapes);

/// A square piece of a relief: its cells from `column`, `row`, `columns` by `rows` of them.
struct Piece {
    std::size_t column = 0;
    std::size_t row = 0;
    std::size_t columns = 0;
    std::size_t rows = 0;
};

/// The pieces of a relief, `tile` cells a side at the most.
[[nodiscard]] std::vector<Piece> pieces_of(const HeightField& field, std::uint32_t tile);

/// The facets of a piece as a model, one material a Layer, each facet of one colour. Its origin
/// is the first corner of the piece at the height `base` (the height 0 of the layers), which
/// `origin` says. `layers` are sorted by order.
[[nodiscard]] app::ModelData make_piece(const HeightField& field, const Piece& piece, float base,
                                        const std::vector<Layer>& layers, std::uint32_t seed);

/// Where the model of a piece goes in the world.
[[nodiscard]] Vec3 origin_of(const HeightField& field, const Piece& piece, float base);

/// The Layer (its index) of a facet `height` high, that climbs by `slope` degrees, at (x, z);
/// `layers.size()` when none takes it.
[[nodiscard]] std::size_t layer_at(const std::vector<Layer>& layers, float height, float slope,
                                   float x, float z, std::uint32_t seed);

} // namespace ge::mod::terrain3d
