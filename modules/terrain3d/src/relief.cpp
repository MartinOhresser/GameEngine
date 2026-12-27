#include "relief.hpp"

#include "ge/core/math.hpp"
#include "ge/core/noise.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <functional>
#include <optional>
#include <utility>
#include <vector>

namespace ge::mod::terrain3d {

namespace {

/// The most points a side of a relief may have.
constexpr float most_points = 4097.0F;

std::size_t points_along(float length, float cell) {
    return static_cast<std::size_t>(
        std::clamp(std::round(length / cell) + 1.0F, 2.0F, most_points));
}

/// Bumps from -1 to 1, about `scale` wide.
float bumps(float x, float z, float scale, std::uint32_t seed, std::uint32_t octaves) {
    const float size = std::max(scale, 0.001F);
    return (2.0F * fractal_noise(x / size, z / size, seed, octaves)) - 1.0F;
}

/// The height at (x, z) once `placed` is applied to `height`; `base` is the relief's height 0.
float shaped(const PlacedShape& placed, float x, float z, float height) {
    const Shape& shape = placed.shape;
    const float dx = x - placed.x;
    const float dz = z - placed.z;
    const float across = std::abs((dx * placed.cos_yaw) - (dz * placed.sin_yaw)) /
                         std::max(shape.length_x * 0.5F, 0.001F);
    const float along = std::abs((dx * placed.sin_yaw) + (dz * placed.cos_yaw)) /
                        std::max(shape.length_z * 0.5F, 0.001F);
    const float far = shape.square ? std::max(across, along) : math::hypot(across, along);
    if (far >= 1.0F) {
        return height;
    }
    const float weight = 1.0F - smooth_step(std::clamp(shape.flat, 0.0F, 1.0F), 1.0F, far);
    if (shape.mode == 0U) {
        return height + (shape.height * weight);
    }
    const float moved = math::lerp(height, shape.height, weight);
    if (shape.mode == 1U) {
        return std::max(height, moved);
    }
    return shape.mode == 2U ? std::min(height, moved) : moved;
}

float linear(float value) {
    return value <= 0.04045F ? value / 12.92F : math::pow((value + 0.055F) / 1.055F, 2.4F);
}

/// A colour of a component (0 to 255 a channel, as a drawing program shows it) in linear light.
Vec3 linear_color(std::uint32_t red, std::uint32_t green, std::uint32_t blue) {
    const auto channel = [](std::uint32_t value) {
        return linear(static_cast<float>(std::min(value, 255U)) / 255.0F);
    };
    return {channel(red), channel(green), channel(blue)};
}

/// The colours of a Layer, and what its material multiplies: as bright as its brightest facet,
/// so that the facets' own colours, on 8 bits, keep all their precision.
struct Paint {
    Vec3 first;
    Vec3 second;
    Vec3 brightest;
    float vary = 0.0F;
};

Paint paint_of(const Layer& layer) {
    Paint paint;
    paint.first = linear_color(layer.red, layer.green, layer.blue);
    paint.second =
        layer.share > 0.0F ? linear_color(layer.red2, layer.green2, layer.blue2) : paint.first;
    paint.vary = std::clamp(layer.vary, 0.0F, 1.0F);
    const auto top = [&paint](float a, float b) {
        return std::clamp(std::max(a, b) * (1.0F + paint.vary), 0.001F, 1.0F);
    };
    paint.brightest = {top(paint.first.x, paint.second.x), top(paint.first.y, paint.second.y),
                       top(paint.first.z, paint.second.z)};
    return paint;
}

std::uint8_t share_of(float value, float whole) {
    return static_cast<std::uint8_t>(std::lround(std::clamp(value / whole, 0.0F, 1.0F) * 255.0F));
}

/// The colour of a Layer at (x, z), in linear light. `own` (-1 to 1) is the number of the facet or
/// of the corner it is for.
Vec3 color_of(const Layer& layer, const Paint& paint, float x, float z, float own,
              std::uint32_t seed) {
    bool other = layer.share >= 1.0F;
    if (!other && layer.share > 0.0F) {
        // Spread wider than the noise, which stays near its middle: a share is about that share.
        const float patch = 0.5F + (bumps(x, z, layer.patch, seed + 71U, 3U) * 0.9F);
        other = patch < layer.share;
    }
    return (other ? paint.second : paint.first) * (1.0F + (paint.vary * own));
}

/// `color` as a part of the brightest of `paint`.
std::array<std::uint8_t, 4> part_of(Vec3 color, const Paint& paint) {
    return {share_of(color.x, paint.brightest.x), share_of(color.y, paint.brightest.y),
            share_of(color.z, paint.brightest.z), 255U};
}

app::ModelMaterial material_of(const Layer& layer, const Paint& paint) {
    app::ModelMaterial material;
    material.base_color = {paint.brightest.x, paint.brightest.y, paint.brightest.z, 1.0F};
    material.metallic = 0.0F;
    material.roughness = std::clamp(layer.roughness, 0.0F, 1.0F);
    return material;
}

float softness(const Layer& layer) {
    return std::clamp(layer.smooth, 0.0F, 1.0F);
}

/// What each Layer is painted with, and last a plain one. The soft ones share their brightest
/// colour, as each fades into the next.
std::vector<Paint> paints_of(const std::vector<Layer>& layers) {
    std::vector<Paint> paints;
    paints.reserve(layers.size() + 1U);
    Vec3 brightest;
    for (const Layer& layer : layers) {
        paints.push_back(paint_of(layer));
        if (softness(layer) > 0.0F) {
            const Vec3 own = paints.back().brightest;
            brightest = {std::max(brightest.x, own.x), std::max(brightest.y, own.y),
                         std::max(brightest.z, own.z)};
        }
    }
    for (std::size_t i = 0; i < layers.size(); i += 1U) {
        if (softness(layers[i]) > 0.0F) {
            paints[i].brightest = brightest;
        }
    }
    paints.push_back(paint_of(Layer{}));
    return paints;
}

/// The ground as it is right at the corners of the cells of a piece, for the soft Layers: each
/// corner is looked at once, when a facet first asks for it.
class Corners {
public:
    struct Look {
        Vec3 normal;
        Vec3 color;
        bool soft = false; ///< Whether a soft Layer takes the corner: else it has no colour.
    };

    Corners(const HeightField& field, const Piece& piece, float base,
            const std::vector<Layer>& layers, const std::vector<Paint>& paints, std::uint32_t seed)
        : field_(field), piece_(piece), base_(base), layers_(layers), paints_(paints), seed_(seed),
          looks_((piece.columns + 1U) * (piece.rows + 1U)) {}

    /// The corner at `place`, one of those of the piece.
    [[nodiscard]] Look at(Vec3 place) {
        const Vec3 first = field_.get().point(piece_.column, piece_.row);
        const auto along = [this](float distance, std::size_t most) {
            return std::min(static_cast<std::size_t>(
                                std::lround(std::max(distance, 0.0F) / field_.get().cell())),
                            most);
        };
        const std::size_t column = along(place.x - first.x, piece_.columns);
        const std::size_t row = along(place.z - first.z, piece_.rows);
        std::optional<Look>& look = looks_[(row * (piece_.columns + 1U)) + column];
        if (!look.has_value()) {
            look = look_at(piece_.column + column, piece_.row + row);
        }
        return look.value_or(Look{});
    }

private:
    [[nodiscard]] Look look_at(std::size_t column, std::size_t row) const {
        const HeightField& field = field_.get();
        const std::size_t left = column == 0U ? 0U : column - 1U;
        const std::size_t right = std::min(column + 1U, field.columns() - 1U);
        const std::size_t far = row == 0U ? 0U : row - 1U;
        const std::size_t near = std::min(row + 1U, field.rows() - 1U);
        Look look;
        look.normal = normalize(cross(field.point(column, near) - field.point(column, far),
                                      field.point(right, row) - field.point(left, row)));
        const Vec3 place = field.point(column, row);
        const float slope = degrees(math::acos(std::clamp(look.normal.y, 0.0F, 1.0F)));
        const std::vector<Layer>& layers = layers_.get();
        const std::size_t index = layer_at(layers, place.y - base_, slope, place.x, place.z, seed_);
        if (index < layers.size() && softness(layers[index]) > 0.0F) {
            const float own = (2.0F * hash_noise(static_cast<std::int32_t>(column),
                                                 static_cast<std::int32_t>(row), seed_ + 7U)) -
                              1.0F;
            look.soft = true;
            look.color =
                color_of(layers[index], paints_.get()[index], place.x, place.z, own, seed_);
        }
        return look;
    }

    std::reference_wrapper<const HeightField> field_;
    Piece piece_;
    float base_;
    std::reference_wrapper<const std::vector<Layer>> layers_;
    std::reference_wrapper<const std::vector<Paint>> paints_;
    std::uint32_t seed_;
    std::vector<std::optional<Look>> looks_;
};

} // namespace

HeightField make_relief(const Terrain& terrain, Vec3 center, const app::NumberGrid* grid,
                        const std::vector<PlacedShape>& placed_shapes) {
    std::vector<PlacedShape> shapes = placed_shapes;
    for (PlacedShape& placed : shapes) {
        // The heights below are counted from the Terrain's Position.
        placed.shape.height +=
            placed.shape.from_self && placed.shape.mode != 0U ? placed.y - center.y : 0.0F;
    }
    const float cell = std::max(terrain.cell, 0.05F);
    const std::size_t columns = points_along(terrain.width, cell);
    const std::size_t rows = points_along(terrain.depth, cell);
    const float left = center.x - (static_cast<float>(columns - 1U) * cell * 0.5F);
    const float top = center.z - (static_cast<float>(rows - 1U) * cell * 0.5F);
    std::vector<float> heights;
    heights.reserve(columns * rows);
    for (std::size_t row = 0; row < rows; row += 1U) {
        const float z = top + (static_cast<float>(row) * cell);
        for (std::size_t column = 0; column < columns; column += 1U) {
            const float x = left + (static_cast<float>(column) * cell);
            float height = 0.0F;
            if (grid != nullptr) {
                height = terrain.height *
                         grid->at(static_cast<float>(column) / static_cast<float>(columns - 1U),
                                  static_cast<float>(row) / static_cast<float>(rows - 1U));
            }
            const float rough = terrain.noise_full <= terrain.noise_from
                                    ? 1.0F
                                    : smooth_step(terrain.noise_from, terrain.noise_full, height);
            if (rough > 0.0F && terrain.noise != 0.0F) {
                height += rough * terrain.noise *
                          bumps(x, z, terrain.noise_scale, terrain.seed, terrain.octaves);
            }
            if (rough > 0.0F && terrain.detail != 0.0F) {
                height += rough * terrain.detail *
                          bumps(x, z, terrain.detail_scale, terrain.seed + 37U, 2U);
            }
            for (const PlacedShape& placed : shapes) {
                height = shaped(placed, x, z, height);
            }
            heights.push_back(center.y + height);
        }
    }
    return {left, top, cell, columns, rows, std::move(heights)};
}

std::vector<Piece> pieces_of(const HeightField& field, std::uint32_t tile) {
    std::vector<Piece> pieces;
    if (field.empty()) {
        return pieces;
    }
    const std::size_t side = std::clamp<std::size_t>(tile, 4U, 256U);
    for (std::size_t row = 0; row + 1U < field.rows(); row += side) {
        for (std::size_t column = 0; column + 1U < field.columns(); column += side) {
            pieces.push_back(Piece{column, row, std::min(side, field.columns() - 1U - column),
                                   std::min(side, field.rows() - 1U - row)});
        }
    }
    return pieces;
}

Vec3 origin_of(const HeightField& field, const Piece& piece, float base) {
    const Vec3 corner = field.point(piece.column, piece.row);
    return {corner.x, base, corner.z};
}

std::size_t layer_at(const std::vector<Layer>& layers, float height, float slope, float x, float z,
                     std::uint32_t seed) {
    std::size_t best = layers.size();
    for (std::size_t i = 0; i < layers.size(); i += 1U) {
        const Layer& layer = layers[i];
        const float limit =
            layer.ragged == 0.0F
                ? height
                : height + (layer.ragged * bumps(x, z, layer.patch, seed + 113U, 3U));
        if (limit >= layer.from && limit <= layer.to && slope >= layer.slope_from &&
            slope <= layer.slope_to) {
            best = i;
        }
    }
    return best;
}

namespace {

/// The corners of the facet `triangle`, whose Layer is `layer` and whose own colour is `color`:
/// all alike, or, for a soft Layer, each as the ground is right there.
std::array<app::ModelVertex, 3> corners_of(const HeightField::Triangle& triangle, Vec3 origin,
                                           const Layer& layer, const Paint& paint, Vec3 color,
                                           Corners& corners) {
    const Vec3 normal = HeightField::normal_of(triangle);
    const float soft = softness(layer);
    const auto vertex_at = [&](Vec3 corner) {
        app::ModelVertex vertex;
        vertex.position = corner - origin;
        vertex.normal = normal;
        Vec3 own = color;
        if (soft > 0.0F) {
            const Corners::Look look = corners.at(corner);
            vertex.normal = normalize(normal + ((look.normal - normal) * soft));
            own = look.soft ? color + ((look.color - color) * soft) : color;
        }
        vertex.color = part_of(own, paint);
        return vertex;
    };
    return {vertex_at(triangle[0]), vertex_at(triangle[1]), vertex_at(triangle[2])};
}

/// Adds the facets of one Layer to `model`, with its material.
void add_part(app::ModelData& model, const std::vector<app::ModelVertex>& facets,
              const app::ModelMaterial& material) {
    if (facets.empty()) {
        return;
    }
    app::ModelPart part;
    part.first = static_cast<std::uint32_t>(model.indices.size());
    part.count = static_cast<std::uint32_t>(facets.size());
    part.material = static_cast<std::uint32_t>(model.materials.size());
    model.parts.push_back(part);
    model.materials.push_back(material);
    for (const app::ModelVertex& vertex : facets) {
        model.indices.push_back(static_cast<std::uint32_t>(model.vertices.size()));
        model.vertices.push_back(vertex);
    }
}

} // namespace

app::ModelData make_piece(const HeightField& field, const Piece& piece, float base,
                          const std::vector<Layer>& layers, std::uint32_t seed) {
    const Vec3 origin = origin_of(field, piece, base);
    // The facets of each Layer apart; one more list for those that no Layer takes.
    std::vector<std::vector<app::ModelVertex>> facets(layers.size() + 1U);
    const std::vector<Paint> paints = paints_of(layers);
    Corners corners(field, piece, base, layers, paints, seed);
    app::ModelData model;
    model.low = Vec3{0.0F, 1e30F, 0.0F};
    model.high = Vec3{static_cast<float>(piece.columns) * field.cell(), -1e30F,
                      static_cast<float>(piece.rows) * field.cell()};
    for (std::size_t row = piece.row; row < piece.row + piece.rows; row += 1U) {
        for (std::size_t column = piece.column; column < piece.column + piece.columns;
             column += 1U) {
            std::int32_t side = 0;
            for (const HeightField::Triangle& triangle : field.cell_at(column, row)) {
                const Vec3 normal = HeightField::normal_of(triangle);
                const Vec3 middle = (triangle[0] + triangle[1] + triangle[2]) / 3.0F;
                const float slope = degrees(math::acos(std::clamp(normal.y, 0.0F, 1.0F)));
                const std::size_t index =
                    layer_at(layers, middle.y - base, slope, middle.x, middle.z, seed);
                const Layer layer = index < layers.size() ? layers[index] : Layer{};
                const float own = (2.0F * hash_noise((static_cast<std::int32_t>(column) * 2) + side,
                                                     static_cast<std::int32_t>(row), seed)) -
                                  1.0F;
                side += 1;
                const Vec3 color = color_of(layer, paints[index], middle.x, middle.z, own, seed);
                for (const app::ModelVertex& vertex :
                     corners_of(triangle, origin, layer, paints[index], color, corners)) {
                    model.low.y = std::min(model.low.y, vertex.position.y);
                    model.high.y = std::max(model.high.y, vertex.position.y);
                    facets[index].push_back(vertex);
                }
            }
        }
    }
    for (std::size_t i = 0; i < facets.size(); i += 1U) {
        add_part(model, facets[i], material_of(i < layers.size() ? layers[i] : Layer{}, paints[i]));
    }
    return model;
}

} // namespace ge::mod::terrain3d
