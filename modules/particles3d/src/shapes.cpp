#include "shapes.hpp"

#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <numbers>
#include <utility>
#include <vector>

namespace ge::mod::particles3d {

namespace {

using Triangle = std::array<Vec3, 3>;

/// The faces of a shape whose corners are `corners`, three indices a face.
std::vector<Triangle> faces(const std::vector<Vec3>& corners,
                            const std::vector<std::array<std::size_t, 3>>& indices) {
    std::vector<Triangle> made;
    made.reserve(indices.size());
    for (const auto& [a, b, c] : indices) {
        made.push_back({corners[a], corners[b], corners[c]});
    }
    return made;
}

/// A ball of radius 0.5: an icosahedron, each face cut in four.
std::vector<Triangle> ball() {
    const auto g = std::numbers::phi_v<float>;
    const std::vector<Vec3> corners{{-1.0F, g, 0.0F},  {1.0F, g, 0.0F},   {-1.0F, -g, 0.0F},
                                    {1.0F, -g, 0.0F},  {0.0F, -1.0F, g},  {0.0F, 1.0F, g},
                                    {0.0F, -1.0F, -g}, {0.0F, 1.0F, -g},  {g, 0.0F, -1.0F},
                                    {g, 0.0F, 1.0F},   {-g, 0.0F, -1.0F}, {-g, 0.0F, 1.0F}};
    const std::vector<Triangle> coarse =
        faces(corners,
              {{0, 11, 5},  {0, 5, 1},  {0, 1, 7},  {0, 7, 10}, {0, 10, 11}, {1, 5, 9}, {5, 11, 4},
               {11, 10, 2}, {10, 7, 6}, {7, 1, 8},  {3, 9, 4},  {3, 4, 2},   {3, 2, 6}, {3, 6, 8},
               {3, 8, 9},   {4, 9, 5},  {2, 4, 11}, {6, 2, 10}, {8, 6, 7},   {9, 8, 1}});
    std::vector<Triangle> fine;
    fine.reserve(coarse.size() * 4U);
    for (const auto& [a, b, c] : coarse) {
        const auto out = [](Vec3 v) { return normalize(v) * 0.5F; };
        const Vec3 ab = out(a + b);
        const Vec3 bc = out(b + c);
        const Vec3 ca = out(c + a);
        fine.push_back({out(a), ab, ca});
        fine.push_back({ab, out(b), bc});
        fine.push_back({ca, bc, out(c)});
        fine.push_back({ab, bc, ca});
    }
    return fine;
}

/// A box `size` big.
std::vector<Triangle> box(Vec3 size) {
    std::vector<Vec3> corners;
    for (std::size_t i = 0; i < 8U; i += 1U) {
        const Vec3 corner{(i & 1U) != 0U ? 0.5F : -0.5F, (i & 2U) != 0U ? 0.5F : -0.5F,
                          (i & 4U) != 0U ? 0.5F : -0.5F};
        corners.push_back(scaled(corner, size));
    }
    return faces(corners, {{0, 2, 3},
                           {0, 3, 1},
                           {4, 5, 7},
                           {4, 7, 6},
                           {0, 1, 5},
                           {0, 5, 4},
                           {2, 6, 7},
                           {2, 7, 3},
                           {0, 4, 6},
                           {0, 6, 2},
                           {1, 3, 7},
                           {1, 7, 5}});
}

/// A long, uneven splinter along Y: what breaks off wood or stone.
std::vector<Triangle> splinter() {
    const std::vector<Vec3> corners{{0.05F, 0.5F, 0.0F},
                                    {-0.03F, -0.5F, 0.04F},
                                    {0.2F, 0.05F, 0.06F},
                                    {-0.14F, 0.1F, 0.12F},
                                    {-0.02F, -0.08F, -0.14F}};
    return faces(corners, {{0, 3, 2}, {0, 4, 3}, {0, 2, 4}, {1, 2, 3}, {1, 3, 4}, {1, 4, 2}});
}

/// A drop along Y, round below and drawn out to a point above, that turns about itself and leans a
/// little as it goes up, so that no two sides of it look the same.
std::vector<Triangle> flame() {
    struct Ring {
        float height;
        float radius;
        float aside;
    };
    constexpr std::array<Ring, 5> rings{{{-0.42F, 0.13F, 0.0F},
                                         {-0.26F, 0.22F, 0.0F},
                                         {-0.04F, 0.2F, 0.015F},
                                         {0.2F, 0.11F, 0.045F},
                                         {0.38F, 0.045F, 0.05F}}};
    constexpr std::size_t sides = 7;
    std::vector<Vec3> corners{{0.0F, -0.5F, 0.0F}, {0.03F, 0.5F, 0.0F}};
    for (std::size_t ring = 0; ring < rings.size(); ring += 1U) {
        const auto [height, radius, aside] = rings.at(ring);
        for (std::size_t side = 0; side < sides; side += 1U) {
            const float turn = (static_cast<float>(side) + (0.5F * static_cast<float>(ring))) *
                               2.0F * std::numbers::pi_v<float> / static_cast<float>(sides);
            corners.push_back(
                {aside + (math::cos(turn) * radius), height, math::sin(turn) * radius});
        }
    }
    const auto corner = [](std::size_t ring, std::size_t side) {
        return 2U + (ring * sides) + (side % sides);
    };
    std::vector<std::array<std::size_t, 3>> indices;
    for (std::size_t side = 0; side < sides; side += 1U) {
        indices.push_back({0U, corner(0U, side), corner(0U, side + 1U)});
        for (std::size_t ring = 0; ring + 1U < rings.size(); ring += 1U) {
            const std::size_t low = corner(ring, side);
            const std::size_t next = corner(ring, side + 1U);
            const std::size_t high = corner(ring + 1U, side);
            indices.push_back({low, high, next});
            indices.push_back({next, high, corner(ring + 1U, side + 1U)});
        }
        indices.push_back(
            {corner(rings.size() - 1U, side), 1U, corner(rings.size() - 1U, side + 1U)});
    }
    return faces(corners, indices);
}

/// How a shape takes the light.
enum class Shading : std::uint8_t {
    Flat,  ///< Each face in its own light.
    Round, ///< As a ball.
    None,  ///< Not at all: only what it gives off is seen.
    Soft,  ///< Almost as if it all faced up: puffs that overlap melt into one mass.
};

Vec3 facing(Shading shading, Vec3 corner, Vec3 flat) {
    switch (shading) {
    case Shading::Round:
        return normalize(corner);
    case Shading::Soft:
        return normalize((normalize(corner) * 0.15F) + Vec3{0.0F, 1.0F, 0.0F});
    case Shading::Flat:
    case Shading::None:
        break;
    }
    return flat;
}

/// What a flame keeps of its colour at a height (-0.5 to 0.5): all of it below, then redder, and
/// seen through more and more, up to its point.
std::array<std::uint8_t, 4> burnt(float height) {
    const float up = std::clamp((height + 0.3F) / 0.8F, 0.0F, 1.0F);
    const auto left = [up](float at_point) {
        return static_cast<std::uint8_t>(std::lround(255.0F * (1.0F + ((at_point - 1.0F) * up))));
    };
    return {255U, left(0.35F), left(0.25F), left(0.4F)};
}

/// Its triangles in one white, rough material.
std::shared_ptr<const app::ModelData> model_of(const std::vector<Triangle>& triangles,
                                               Shading shading) {
    app::ModelData model;
    for (const Triangle& triangle : triangles) {
        const Vec3 flat = normalize(cross(triangle[1] - triangle[0], triangle[2] - triangle[0]));
        for (const Vec3 corner : triangle) {
            app::ModelVertex vertex;
            vertex.position = corner;
            vertex.normal = facing(shading, corner, flat);
            if (shading == Shading::None) {
                vertex.color = burnt(corner.y);
            }
            model.indices.push_back(static_cast<std::uint32_t>(model.vertices.size()));
            model.vertices.push_back(vertex);
        }
    }
    app::ModelMaterial matter;
    matter.metallic = 0.0F;
    if (shading == Shading::None) {
        matter.base_color = {0.0F, 0.0F, 0.0F, 1.0F}; // (Its glow is not in its matter.)
    }
    matter.tintable = true; // (White without it, whatever the colour of the particle.)
    model.materials.push_back(matter);
    model.parts.push_back(app::ModelPart{0U, static_cast<std::uint32_t>(model.indices.size()), 0U});
    model.low = {-0.5F, -0.5F, -0.5F};
    model.high = {0.5F, 0.5F, 0.5F};
    return std::make_shared<const app::ModelData>(std::move(model));
}

} // namespace

std::shared_ptr<const app::ModelData> make_shape(Shape shape) {
    switch (shape) {
    case Shape::Cube:
        return model_of(box({0.8F, 0.8F, 0.8F}), Shading::Flat);
    case Shape::Splinter:
        return model_of(splinter(), Shading::Flat);
    case Shape::Flake:
        return model_of(box({1.0F, 0.08F, 0.7F}), Shading::Flat);
    case Shape::Puff:
        return model_of(ball(), Shading::Soft);
    case Shape::Flame:
        return model_of(flame(), Shading::None);
    case Shape::Ball:
        break;
    }
    return model_of(ball(), Shading::Round);
}

} // namespace ge::mod::particles3d
