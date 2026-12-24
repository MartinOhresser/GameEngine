#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/ecs/entity.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/ground.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"
#include "ge/mod/water3d/surface.hpp"
#include "ge/mod/water3d/water3d.gen.hpp"

#include <algorithm>
#include <cmath>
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

/// The foam a Wake leaves where it went in `since` seconds from its last mark to `position`, or
/// nothing when it is too slow to stir the water.
std::optional<Foam> foam_of(const Wake& wake, float gone) {
    const float speed = gone / std::max(wake.since, 1e-3F);
    const float share = std::min(speed / std::max(wake.full_speed, 1e-3F), 1.0F);
    Foam foam;
    foam.width = wake.width;
    foam.depth = gone * 1.5F; // each covers the end of the one before
    foam.round = true;
    foam.reach = std::max(wake.width * 0.5F, 0.15F);
    foam.strength = wake.strength * share;
    foam.life = wake.life;
    foam.grow = wake.grow;
    if (foam.strength < 0.05F || foam.life <= 0.0F) {
        return std::nullopt;
    }
    return foam;
}

/// A piece of foam to leave on the water.
struct Mark {
    transform3d::Position at;
    float yaw = 0.0F;
    Foam foam;
};

void leave_marks(ecs::World& world, const std::vector<Body>& bodies, float tick) {
    std::vector<Mark> marks;
    world.each<Wake, const transform3d::Position>(
        [&](ecs::Entity entity, Wake& wake, const transform3d::Position& place) {
            if (world.has<transform2d::Disabled>(entity)) {
                return;
            }
            const Vec3 position = Vec3{place.x, place.y, place.z} +
                                  rotate(transform3d::orientation_of(world, entity),
                                         Vec3{wake.offset_x, wake.offset_y, wake.offset_z});
            const std::optional<Surface> water = surface_of(world, bodies, position.x, position.z);
            const bool wet = water.has_value() && position.y <= water->height + wake.touch;
            wake.since += tick;
            const float dx = position.x - wake.x;
            const float dz = position.z - wake.z;
            const float gone = std::sqrt((dx * dx) + (dz * dz));
            const float step = std::max(wake.step, 0.05F);
            if (wet && wake.wet && gone < step) {
                return;
            }
            // Further than that in a tick, it was put there: it did not go through the water.
            if (wet && wake.wet && gone < step * 8.0F) {
                if (const std::optional<Foam> foam = foam_of(wake, gone); foam.has_value()) {
                    marks.push_back(
                        Mark{{position.x - (dx * 0.5F), water->height, position.z - (dz * 0.5F)},
                             degrees(math::atan2(dx, dz)),
                             *foam});
                }
            }
            wake.x = position.x;
            wake.z = position.z;
            wake.since = 0.0F;
            wake.wet = wet;
        });
    for (const Mark& mark : marks) {
        const ecs::Entity entity = world.spawn();
        static_cast<void>(world.insert(entity, mark.at));
        static_cast<void>(world.insert(entity, transform3d::Rotation{mark.yaw, 0.0F, 0.0F}));
        static_cast<void>(world.insert(entity, mark.foam));
    }
}

} // namespace

void trail(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    const float tick = time == nullptr ? 0.0F : time->fixed_delta;
    std::vector<ecs::Entity> gone;
    world.each<Foam>([&](ecs::Entity entity, Foam& foam) {
        if (foam.life <= 0.0F || world.has<transform2d::Disabled>(entity)) {
            return;
        }
        foam.age += tick;
        if (foam.age >= foam.life) {
            gone.push_back(entity);
        }
    });
    for (const ecs::Entity entity : gone) {
        static_cast<void>(world.despawn(entity));
    }
    const std::vector<Body> bodies = bodies_of(world);
    if (!bodies.empty()) {
        leave_marks(world, bodies, tick);
    }
}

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
