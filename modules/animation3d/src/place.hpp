#pragma once

// Where an entity stands on the ground, for the systems of this module. Header only.

#include "ge/ecs/entity.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <optional>

namespace ge::mod::animation3d {

struct Place {
    float x = 0.0F;
    float z = 0.0F;
};

/// Where `entity` is on the ground, in the units of the 3D world. For an entity of the 2D plane
/// it is its 2D position: the 3D one is only where it was last drawn, which differs from one
/// machine to the next.
[[nodiscard]] inline std::optional<Place> place_of(const ecs::World& world, ecs::Entity entity) {
    if (const auto* plane = world.get<transform3d::OnPlane>(entity); plane != nullptr) {
        const auto* flat = world.get<transform2d::Position>(entity);
        return flat == nullptr
                   ? std::nullopt
                   : std::optional(Place{flat->x * plane->scale, flat->y * plane->scale});
    }
    const auto* position = world.get<transform3d::Position>(entity);
    return position == nullptr ? std::nullopt : std::optional(Place{position->x, position->z});
}

/// Whether something takes `entity` along, or what it is a part of: it moves without a step.
[[nodiscard]] inline bool is_riding(const ecs::World& world, ecs::Entity entity) {
    if (world.has<transform3d::Riding>(entity)) {
        return true;
    }
    const auto* owner =
        world.has<transform3d::Attach>(entity) ? world.get<transform2d::Owner>(entity) : nullptr;
    return owner != nullptr &&
           world.has<transform3d::Riding>(ecs::Entity::from_link(owner->entity));
}

} // namespace ge::mod::animation3d
