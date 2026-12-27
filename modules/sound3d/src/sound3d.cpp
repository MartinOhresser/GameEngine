// Sounds that come from somewhere in a 3D world.

#include "ge/app/render.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/sound/sound.gen.hpp"
#include "ge/mod/sound3d/sound3d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <utility>
#include <vector>

namespace ge::mod::sound3d {

namespace {

/// Where the player hears from, and what is on the right.
struct Ear {
    Vec3 at;
    Vec3 right;
};

Ear ear_of(const app::View3D& view) {
    const Mat4 frame = view.eye_to_world();
    return Ear{view.eye, frame.direction({1.0F, 0.0F, 0.0F})};
}

/// From the ear to the nearest point of what makes the sound, in the world.
Vec3 way_to(const ecs::World& world, ecs::Entity entity, const Source& source, Vec3 at, Vec3 ear) {
    const Quat turned = transform3d::orientation_of(world, entity);
    const Vec3 inside = rotate(conjugate(turned), ear - at);
    const auto within = [](float value, float half) {
        const float most = std::max(half, 0.0F);
        return std::clamp(value, -most, most);
    };
    const Vec3 nearest{within(inside.x, source.half_x), within(inside.y, source.half_y),
                       within(inside.z, source.half_z)};
    return rotate(turned, nearest - inside);
}

sound::Heard heard_from(const Source& source, const Ear& ear, Vec3 way) {
    const float distance = length(way);
    const float full = std::max(source.full, 0.0F);
    if (distance >= source.reach) {
        return sound::Heard{0.0F, 0.0F};
    }
    sound::Heard heard;
    if (distance > full) {
        const float left = (source.reach - distance) / (source.reach - full);
        heard.volume = math::pow(left, std::max(source.falloff, 0.0F));
    }
    if (distance > 0.0F) {
        // (Under `full`, less and less of a side: 1 / full instead of 1 / distance.)
        const float side = dot(way, ear.right) / std::max(distance, full);
        heard.pan = std::clamp(side * source.width, -1.0F, 1.0F);
    }
    return heard;
}

} // namespace

void place(ecs::World& world) {
    // (Until the view is first drawn, a source is heard as it is: from both sides.)
    const auto* view = world.resource<app::View3D>();
    const Ear ear = view == nullptr ? Ear{} : ear_of(*view);
    std::vector<std::pair<ecs::Entity, sound::Heard>> missing;
    world.each<const Source, const transform3d::Position>(
        [&](ecs::Entity entity, const Source& source, const transform3d::Position& position) {
            sound::Heard made;
            if (view != nullptr) {
                made = heard_from(
                    source, ear, way_to(world, entity, source, transform3d::vec(position), ear.at));
            }
            if (auto* heard = world.get<sound::Heard>(entity); heard != nullptr) {
                *heard = made;
            } else {
                missing.emplace_back(entity, made);
            }
        });
    for (const auto& [entity, heard] : missing) {
        static_cast<void>(world.insert(entity, heard));
    }
}

} // namespace ge::mod::sound3d
