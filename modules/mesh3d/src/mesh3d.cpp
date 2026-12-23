#include "ge/app/render.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/mesh3d/mesh3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace ge::mod::mesh3d {

namespace {

std::uint32_t channel(std::uint32_t value) {
    return std::min<std::uint32_t>(value, 255U);
}

std::uint32_t rgba(std::uint32_t red, std::uint32_t green, std::uint32_t blue) {
    return (channel(red) << 24U) | (channel(green) << 16U) | (channel(blue) << 8U) | 0xFFU;
}

/// A colour channel of 0xRRGGBBAA at `shift`, times `factor`, kept within a byte.
std::uint32_t times(std::uint32_t color, unsigned shift, float factor) {
    const auto value = static_cast<float>((color >> shift) & 0xFFU) * std::max(factor, 0.0F);
    return static_cast<std::uint32_t>(std::lround(std::min(value, 255.0F))) << shift;
}

/// What the shapes of `entity` look like: its Material, or a light grey lit by everything.
app::MeshCommand material_of(const ecs::World& world, ecs::Entity entity) {
    app::MeshCommand mesh;
    const auto* material = world.get<Material>(entity);
    if (material == nullptr) {
        mesh.color = rgba(200U, 200U, 200U);
        return mesh;
    }
    mesh.color =
        (rgba(material->red, material->green, material->blue) & ~0xFFU) | channel(material->alpha);
    mesh.lit = material->lit;
    if (material->glow > 0.0F) {
        mesh.glow = times(mesh.color, 24U, material->glow) |
                    times(mesh.color, 16U, material->glow) | times(mesh.color, 8U, material->glow) |
                    0xFFU;
    }
    return mesh;
}

/// Sends one shape of `entity`, `size` big before its Scale, to the renderer.
void send(app::Renderer& renderer, const ecs::World& world, ecs::Entity entity,
          const transform3d::Position& position, app::Shape3D shape, Vec3 size) {
    if (world.has<transform2d::Hidden>(entity)) {
        return;
    }
    const transform3d::Pose pose = transform3d::drawn_pose(world, entity, position);
    app::MeshCommand mesh = material_of(world, entity);
    mesh.shape = shape;
    mesh.model = Mat4::compose(pose.position, pose.orientation,
                               scaled(size, transform3d::scale_of(world, entity)));
    renderer.draw_mesh(mesh);
}

} // namespace

void draw(ecs::World& world) {
    auto* backend = world.resource<app::RenderBackend>();
    if (backend == nullptr) {
        return;
    }
    app::Renderer& renderer = backend->renderer();
    world.each<const Box, const transform3d::Position>(
        [&](ecs::Entity entity, const Box& box, const transform3d::Position& position) {
            send(renderer, world, entity, position, app::Shape3D::Box,
                 {box.width, box.height, box.depth});
        });
    world.each<const Sphere, const transform3d::Position>(
        [&](ecs::Entity entity, const Sphere& sphere, const transform3d::Position& position) {
            const float diameter = sphere.radius * 2.0F;
            send(renderer, world, entity, position, app::Shape3D::Sphere,
                 {diameter, diameter, diameter});
        });
    world.each<const Cylinder, const transform3d::Position>(
        [&](ecs::Entity entity, const Cylinder& cylinder, const transform3d::Position& position) {
            const float diameter = cylinder.radius * 2.0F;
            send(renderer, world, entity, position, app::Shape3D::Cylinder,
                 {diameter, cylinder.height, diameter});
        });
    world.each<const Cone, const transform3d::Position>(
        [&](ecs::Entity entity, const Cone& cone, const transform3d::Position& position) {
            const float diameter = cone.radius * 2.0F;
            send(renderer, world, entity, position, app::Shape3D::Cone,
                 {diameter, cone.height, diameter});
        });
    world.each<const Ramp, const transform3d::Position>(
        [&](ecs::Entity entity, const Ramp& ramp, const transform3d::Position& position) {
            send(renderer, world, entity, position, app::Shape3D::Ramp,
                 {ramp.width, ramp.height, ramp.depth});
        });
}

} // namespace ge::mod::mesh3d
