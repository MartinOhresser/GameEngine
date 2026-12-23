#include "ge/app/model_library.hpp"
#include "ge/app/pose.hpp"
#include "ge/app/render.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/model3d/lod.hpp"
#include "ge/mod/model3d/model3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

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

namespace {

/// The drawing of one frame: what it draws with, and the matrices of the copy being sent.
struct Sender {
    const ecs::World* world = nullptr;
    app::Renderer* renderer = nullptr;
    const app::ModelLibrary* library = nullptr;
    /// How much of the last tick is still to come at the moment drawn: 0 in tests and scenarios,
    /// which see exactly the last tick.
    float behind = 0.0F;
    std::vector<Mat4> pose;

    /// Fills `pose` with where the entity's Pose puts the nodes of its model; false when they
    /// stay where the file puts them.
    bool move_nodes(ecs::Entity entity, std::uint32_t model) {
        pose.clear();
        const auto* moment = world->get<Pose>(entity);
        const app::ModelData* data = library == nullptr ? nullptr : library->model(model);
        if (moment == nullptr || data == nullptr) {
            return false;
        }
        const app::AnimationMoment now{library->animation(model, moment->animation),
                                       moment->time - (moment->step * behind)};
        const app::AnimationMoment before{library->animation(model, moment->before),
                                          moment->before_time - (moment->before_step * behind)};
        const float share = std::clamp(moment->share - (moment->share_step * behind), 0.0F, 1.0F);
        if (now.animation < 0 && (before.animation < 0 || share >= 1.0F)) {
            return false;
        }
        app::add_pose(*data, before, now, share, pose);
        return true;
    }

    /// Sends the entity's model, and the one it holds.
    void send(ecs::Entity entity, app::ModelCommand command) {
        const auto model = static_cast<std::uint32_t>(command.model);
        const bool moved = move_nodes(entity, model);
        const auto* held = world->get<Held>(entity);
        if (held != nullptr && held->shown && library != nullptr) {
            send_held(*held, model, command, moved);
        }
        if (moved) {
            renderer->draw_posed_model(command, pose);
        } else {
            renderer->draw_model(command);
        }
    }

    void send_held(const Held& held, std::uint32_t model, app::ModelCommand command,
                   bool moved) const {
        const app::ModelSocket* socket = library->socket(model, held.socket);
        if (socket == nullptr || library->model(held.model) == nullptr) {
            return;
        }
        Mat4 place = command.transform;
        if (moved && socket->node < pose.size()) {
            place = place * pose[socket->node];
        }
        place = place * socket->transform * Mat4::scaling(Vec3{held.scale, held.scale, held.scale});
        if (const app::ModelSocket* grip = library->socket(held.model, held.grip);
            grip != nullptr) {
            place = place * inverse(grip->transform);
        }
        command.model = static_cast<int>(held.model);
        command.transform = place;
        command.tint = 0xFFFFFFFFU;
        command.hidden = 0U;
        command.glow = 0.0F;
        renderer->draw_model(command);
    }
};

} // namespace

void draw(ecs::World& world) {
    auto* backend = world.resource<app::RenderBackend>();
    if (backend == nullptr) {
        return;
    }
    Sender sender;
    sender.world = &world;
    sender.renderer = &backend->renderer();
    sender.library = world.resource<app::ModelLibrary>();
    const auto* time = world.resource<app::Time>();
    if (time != nullptr && time->interpolate && !time->paused) {
        sender.behind = 1.0F - time->alpha;
    }
    // Kept from the last frame where the camera is drawn after: close enough to choose by.
    const auto* seen = world.resource<app::View3D>();
    const app::View3D view = seen != nullptr ? *seen : app::View3D{};
    const ModelLevels& levels = ModelLevels::of(world);
    world.each<const Model, const transform3d::Position>(
        [&](ecs::Entity entity, const Model& model, const transform3d::Position& position) {
            if (world.has<transform2d::Hidden>(entity) || world.has<InView>(entity)) {
                return;
            }
            const transform3d::Pose pose = transform3d::drawn_pose(world, entity, position);
            app::ModelCommand command;
            command.model = static_cast<int>(
                levels.at(model.model, length(pose.position - view.eye), model.lod));
            command.transform = Mat4::compose(pose.position, pose.orientation,
                                              transform3d::scale_of(world, entity) * model.scale);
            command.tint = tint_of(model, entity);
            command.hidden = hidden_of(world, entity);
            command.opacity = std::clamp(model.opacity, 0.0F, 1.0F);
            command.glow = std::max(model.glow, 0.0F);
            command.shadow = model.opacity >= 1.0F;
            sender.send(entity, command);
        });
    // What is held in view: placed in the eye's frame, where the camera was last drawn from.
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
            command.opacity = std::clamp(model.opacity, 0.0F, 1.0F);
            command.glow = std::max(model.glow, 0.0F);
            command.shadow = model.opacity >= 1.0F;
            command.in_view = true;
            command.view_fov = std::max(held.fov, 0.0F);
            sender.send(entity, command);
        });
}

} // namespace ge::mod::model3d
