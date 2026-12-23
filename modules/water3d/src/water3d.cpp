#include "ge/app/time.hpp"
#include "ge/core/math3d.hpp"
#include "ge/ecs/entity.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/ground.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"
#include "ge/mod/water3d/surface.hpp"
#include "ge/mod/water3d/water3d.gen.hpp"

#include <algorithm>
#include <optional>
#include <utility>
#include <vector>

namespace ge::mod::water3d {

namespace {

/// Where a thing that floats is: the height of the water under it and the way it leans.
struct Afloat {
    float height = 0.0F;
    Vec3 up{0.0F, 1.0F, 0.0F};
};

/// The water under a thing `span` wide at (x, z): the plane through its four sides, so that a
/// short wave passes under a large hull. Nothing where there is no water.
std::optional<Afloat> water_under(const ecs::World& world, const std::vector<Body>& bodies, float x,
                                  float z, float span) {
    const std::optional<Surface> middle = surface_of(world, bodies, x, z);
    if (!middle.has_value()) {
        return std::nullopt;
    }
    if (span <= 0.0F) {
        return Afloat{middle->height, middle->normal};
    }
    const float half = span * 0.5F;
    // A side over the beach is as high as the middle.
    const auto side = [&](float dx, float dz) {
        const std::optional<Surface> there = surface_of(world, bodies, x + dx, z + dz);
        return there.has_value() ? there->height : middle->height;
    };
    const float left = side(-half, 0.0F);
    const float right = side(half, 0.0F);
    const float far_side = side(0.0F, -half);
    const float near_side = side(0.0F, half);
    return Afloat{(left + right + far_side + near_side) * 0.25F,
                  normalize(Vec3{(left - right) / span, 1.0F, (far_side - near_side) / span})};
}

} // namespace

void bob(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    const double tick = time == nullptr ? 0.0 : static_cast<double>(time->fixed_delta);
    world.each<Water>([&](ecs::Entity entity, Water& water) {
        if (!world.has<transform2d::Disabled>(entity)) {
            water.time += tick * static_cast<double>(water.speed);
        }
    });
    const std::vector<Body> bodies = bodies_of(world);
    if (bodies.empty()) {
        return;
    }
    std::vector<std::pair<ecs::Entity, transform3d::Orientation>> unturned;
    world.each<const Floats, transform3d::Position>([&](ecs::Entity entity, const Floats& floats,
                                                        transform3d::Position& position) {
        if (world.has<transform2d::Disabled>(entity)) {
            return;
        }
        std::optional<Afloat> water =
            water_under(world, bodies, position.x, position.z, floats.span);
        if (!water.has_value()) {
            return;
        }
        position.y = water->height + floats.offset;
        const std::optional<float> ground =
            transform3d::ground_height(world, position.x, position.z);
        if (ground.has_value() && position.y < *ground + floats.draft) {
            position.y = *ground + floats.draft; // aground
        }
        if (floats.lean <= 0.0F) {
            return;
        }
        const auto* rotation = world.get<transform3d::Rotation>(entity);
        const Quat own = rotation == nullptr
                             ? Quat{}
                             : Quat::euler_degrees(rotation->yaw, rotation->pitch, rotation->roll);
        const Quat leaning = lean_towards(water->up, std::min(floats.lean, 1.0F)) * own;
        const transform3d::Orientation turned{leaning.x, leaning.y, leaning.z, leaning.w};
        if (auto* now = world.get<transform3d::Orientation>(entity); now != nullptr) {
            *now = turned;
        } else {
            unturned.emplace_back(entity, turned);
        }
    });
    for (const auto& [entity, turned] : unturned) {
        static_cast<void>(world.insert(entity, turned));
    }
}

} // namespace ge::mod::water3d
