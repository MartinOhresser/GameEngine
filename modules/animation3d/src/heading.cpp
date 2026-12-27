#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/animation3d/animation3d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform2d/world_speed.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "place.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <optional>
#include <utility>
#include <vector>

namespace ge::mod::animation3d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;
/// Below this many units a second, an entity stands still.
constexpr float still = 0.05F;

/// The yaw of something that faces +Z and looks along (x, z).
float yaw_along(float x, float z) {
    return degrees(math::atan2(x, z));
}

/// `degrees` between -180 and 180.
float nearest_turn(float angle) {
    const float turned = std::fmod(angle, 360.0F);
    if (turned > 180.0F) {
        return turned - 360.0F;
    }
    return turned < -180.0F ? turned + 360.0F : turned;
}

/// Where the entity wants to look, from what moves it; nothing to stay as it is.
std::optional<float> wished(const ecs::World& world, ecs::Entity entity, float dx, float dz,
                            float least) {
    if (const auto* flat = world.get<transform2d::Rotation>(entity);
        flat != nullptr && world.has<transform3d::OnPlane>(entity)) {
        const float angle = radians(flat->angle);
        return yaw_along(math::cos(angle), math::sin(angle));
    }
    if ((dx * dx) + (dz * dz) <= least * least) {
        return std::nullopt;
    }
    return yaw_along(dx, dz);
}

/// Where what the entity looks at stands from it, when it is near enough.
std::optional<float> toward(const ecs::World& world, const tag::Tagged& tagged, ecs::Entity entity,
                            const Place& place, Heading& heading) {
    heading.near = false;
    const ecs::Entity seen = heading.toward == none ? ecs::Entity{} : tagged.find(heading.toward);
    if (seen.is_null() || seen == entity) {
        return std::nullopt;
    }
    const std::optional<Place> there = place_of(world, seen);
    if (!there) {
        return std::nullopt;
    }
    const float x = there->x - place.x;
    const float z = there->z - place.z;
    const float away = std::sqrt((x * x) + (z * z));
    heading.near = away <= heading.within;
    return heading.near && away > 0.0F ? std::optional(yaw_along(x, z)) : std::nullopt;
}

} // namespace

void head(ecs::World& world) {
    const float delta = world.resource<app::Time>()->fixed_delta;
    const float speed = transform2d::world_speed(world);
    const float least = still * delta;
    const tag::Tagged tagged = tag::tagged(world);
    std::vector<std::pair<ecs::Entity, transform3d::Rotation>> unturned;
    world.each<Heading>([&](ecs::Entity entity, Heading& heading) {
        const std::optional<Place> place = place_of(world, entity);
        if (!place || world.has<transform2d::Disabled>(entity)) {
            return;
        }
        const bool goes = heading.known && !is_riding(world, entity);
        const float dx = goes ? place->x - heading.last_x : 0.0F;
        const float dz = goes ? place->z - heading.last_z : 0.0F;
        heading.last_x = place->x;
        heading.last_z = place->z;
        std::optional<float> wish = wished(world, entity, dx, dz, least);
        const std::optional<float> look = toward(world, tagged, entity, *place, heading);
        if (look && (dx * dx) + (dz * dz) <= least * least) {
            wish = look;
        }
        auto* rotation = world.get<transform3d::Rotation>(entity);
        transform3d::Rotation turned = rotation == nullptr ? transform3d::Rotation{} : *rotation;
        if (wish) {
            const float left = nearest_turn(*wish + heading.yaw - turned.yaw);
            const float most =
                heading.known ? std::max(heading.turn, 0.0F) * delta * speed : 360.0F;
            turned.yaw = nearest_turn(turned.yaw + std::clamp(left, -most, most));
        }
        heading.known = true;
        if (rotation == nullptr) {
            unturned.emplace_back(entity, turned);
        } else {
            *rotation = turned;
        }
    });
    for (const auto& [entity, rotation] : unturned) {
        static_cast<void>(world.insert(entity, rotation));
    }
}

} // namespace ge::mod::animation3d
