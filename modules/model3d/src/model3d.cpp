#include "ge/app/render.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/model3d/model3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace ge::mod::model3d {

namespace {

/// A number from -1 to 1 that only depends on `value` and `salt`: the same entity always gets
/// the same variation, whatever the frame.
float spread(std::uint32_t value, std::uint32_t salt) {
    std::uint32_t h = (value * 0x9E3779B1U) ^ (salt * 0x85EBCA77U);
    h ^= h >> 15U;
    h *= 0x2C1B3C6DU;
    h ^= h >> 12U;
    h *= 0x297A2D39U;
    h ^= h >> 15U;
    return (static_cast<float>(h & 0xFFFFU) / 32767.5F) - 1.0F;
}

/// A colour channel from 0 to 255, times `factor`, at `shift` of 0xRRGGBBAA.
std::uint32_t channel(std::uint32_t value, float factor, unsigned shift) {
    const float scaled = static_cast<float>(std::min<std::uint32_t>(value, 255U)) * factor;
    return static_cast<std::uint32_t>(std::lround(std::clamp(scaled, 0.0F, 255.0F))) << shift;
}

/// The tint of a model's copy: its colour, varied for this entity.
std::uint32_t tint_of(const Model& model, ecs::Entity entity) {
    const float vary = std::clamp(model.vary, 0.0F, 1.0F);
    float light = 1.0F;
    float warm = 0.0F;
    if (vary > 0.0F) {
        light += 0.25F * vary * spread(entity.index(), 1U);
        warm = 0.12F * vary * spread(entity.index(), 2U);
    }
    return channel(model.red, light * (1.0F + warm), 24U) | channel(model.green, light, 16U) |
           channel(model.blue, light * (1.0F - warm), 8U) | 0xFFU;
}

} // namespace

/// The bit of one name of the "model_part" list, none for no name.
std::uint64_t part_bit(std::uint32_t part) {
    return part < 64U ? std::uint64_t{1} << part : 0U;
}

/// What the entity's Switch hides of its model.
std::uint64_t hidden_of(const ecs::World& world, ecs::Entity entity) {
    const auto* parts = world.get<Switch>(entity);
    if (parts == nullptr) {
        return 0U;
    }
    return parts->on ? part_bit(parts->off) : part_bit(parts->part) | part_bit(parts->part2);
}

void draw(ecs::World& world) {
    auto* backend = world.resource<app::RenderBackend>();
    if (backend == nullptr) {
        return;
    }
    app::Renderer& renderer = backend->renderer();
    world.each<const Model, const transform3d::Position>(
        [&](ecs::Entity entity, const Model& model, const transform3d::Position& position) {
            if (world.has<transform2d::Hidden>(entity) || world.has<InView>(entity)) {
                return;
            }
            const transform3d::Pose pose = transform3d::drawn_pose(world, entity, position);
            app::ModelCommand command;
            command.model = static_cast<int>(model.model);
            command.transform = Mat4::compose(pose.position, pose.orientation,
                                              transform3d::scale_of(world, entity) * model.scale);
            command.tint = tint_of(model, entity);
            command.hidden = hidden_of(world, entity);
            renderer.draw_model(command);
        });
    // What is held in view: placed in the eye's frame, where the camera was last drawn from.
    const auto* seen = world.resource<app::View3D>();
    const app::View3D view = seen != nullptr ? *seen : app::View3D{};
    const Mat4 eye_to_world = view.eye_to_world();
    world.each<const Model, const InView>(
        [&](ecs::Entity entity, const Model& model, const InView& held) {
            if (world.has<transform2d::Hidden>(entity)) {
                return;
            }
            app::ModelCommand command;
            command.model = static_cast<int>(model.model);
            const Quat turned = transform3d::lean_of(world, entity) *
                                Quat::euler_degrees(held.yaw, held.pitch, held.roll);
            command.transform =
                eye_to_world * Mat4::compose(Vec3{held.x, held.y, held.z}, turned,
                                             transform3d::scale_of(world, entity) * model.scale);
            command.tint = tint_of(model, entity);
            command.hidden = hidden_of(world, entity);
            command.in_view = true;
            command.view_fov = std::max(held.fov, 0.0F);
            renderer.draw_model(command);
        });
}

} // namespace ge::mod::model3d
