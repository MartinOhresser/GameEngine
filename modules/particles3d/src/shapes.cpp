#include "shapes.hpp"

#include "ge/core/math3d.hpp"

#include <array>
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

/// How a shape takes the light.
enum class Shading : std::uint8_t {
    Flat,  ///< Each face in its own light.
    Round, ///< As a ball.
    Soft,  ///< As a ball that faces up more than it does: puffs that overlap melt into one mass.
};

Vec3 facing(Shading shading, Vec3 corner, Vec3 flat) {
    switch (shading) {
    case Shading::Round:
        return normalize(corner);
    case Shading::Soft:
        // (Turned enough to the side to face who looks: a surface seen edge-on takes the glow
        // of the horizon, which would whiten a dark smoke.)
        return normalize((normalize(corner) * 0.8F) + Vec3{0.0F, 1.0F, 0.0F});
    case Shading::Flat:
        break;
    }
    return flat;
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
            model.indices.push_back(static_cast<std::uint32_t>(model.vertices.size()));
            model.vertices.push_back(vertex);
        }
    }
    app::ModelMaterial matter;
    matter.metallic = 0.0F;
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
    case Shape::Ball:
        break;
    }
    return model_of(ball(), Shading::Round);
}

} // namespace ge::mod::particles3d
