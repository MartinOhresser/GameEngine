#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/collision3d/touch.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform2d/world_speed.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/obstacles.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <utility>
#include <vector>

namespace ge::mod::collision3d {

namespace {

/// A Solid as the bodies meet it this tick.
struct SolidShape {
    ecs::Entity entity;
    std::optional<Shape> shape;
    /// What stands in the world in its name, or null.
    const transform3d::Obstacles::Group* obstacles = nullptr;
    Vec3 velocity;
    float bounce = 0.0F;
    float friction = 0.0F;
};

bool takes_part(const ecs::World& world, ecs::Entity entity) {
    return !world.has<transform2d::Hidden>(entity) && !world.has<transform2d::Disabled>(entity);
}

std::vector<SolidShape> solids_of(ecs::World& world) {
    std::vector<SolidShape> solids;
    world.each<const Solid, const transform3d::Position>(
        [&](ecs::Entity entity, const Solid& solid, const transform3d::Position& /*position*/) {
            if (!takes_part(world, entity)) {
                return;
            }
            const std::optional<Shape> shape = shape_of(world, entity);
            const transform3d::Obstacles::Group* obstacles = obstacles_of(world, entity);
            if (!shape.has_value() && obstacles == nullptr) {
                return;
            }
            const auto* velocity = world.get<transform3d::Velocity>(entity);
            solids.push_back(SolidShape{
                entity, shape, obstacles,
                velocity == nullptr ? Vec3{} : Vec3{velocity->x, velocity->y, velocity->z},
                std::clamp(solid.bounce, 0.0F, 1.0F), std::max(solid.friction, 0.0F)});
        });
    return solids;
}

/// What a body met during a tick.
struct Met {
    /// The solids, each with its place among the obstacles of its entity (0: its own shape).
    std::vector<std::pair<ecs::Entity, std::size_t>> touched;
    Vec3 ground_sum;
    float impact = 0.0F;
};

/// Pushes the body at `center` out of `solid` and changes its `velocity`, once a solid a tick
/// for the friction.
void meet(const SolidShape& solid, std::size_t part, const Hit& hit, Vec3& center, Vec3& velocity,
          Met& met, float step, float ground) {
    center += hit.normal * hit.depth;
    Vec3 relative = velocity - solid.velocity;
    const float into = dot(relative, hit.normal);
    if (into < 0.0F) {
        met.impact = std::max(met.impact, -into);
        relative -= hit.normal * (into * (1.0F + solid.bounce));
    }
    const std::pair<ecs::Entity, std::size_t> self{solid.entity, part};
    const bool first = std::ranges::find(met.touched, self) == met.touched.end();
    if (first) {
        met.touched.push_back(self);
        const Vec3 along = relative - (hit.normal * dot(relative, hit.normal));
        relative -= along * std::min(1.0F, solid.friction * step);
        if (hit.normal.y >= ground) {
            met.ground_sum += hit.normal;
        }
    }
    velocity = relative + solid.velocity;
}

/// Pushes `body`, at `center`, out of the shape of `solid` and of its obstacles.
void push_out(const SolidShape& solid, Shape body, Vec3& center, Vec3& velocity, Met& met,
              float step, float ground) {
    if (solid.shape.has_value()) {
        if (const std::optional<Hit> hit = touch(*solid.shape, body); hit.has_value()) {
            meet(solid, 0U, *hit, center, velocity, met, step, ground);
            body.center = center;
        }
    }
    if (solid.obstacles != nullptr) {
        touch_obstacles(*solid.obstacles, body, [&](std::size_t index, const Hit& hit) {
            meet(solid, index + 1U, hit, center, velocity, met, step, ground);
        });
    }
}

void fill_contacts(Contacts& contacts, const Met& met) {
    const bool was_grounded = contacts.grounded;
    contacts.touching = static_cast<std::uint32_t>(met.touched.size());
    contacts.grounded = dot(met.ground_sum, met.ground_sum) > 0.0F;
    const Vec3 up = contacts.grounded ? normalize(met.ground_sum) : Vec3{0.0F, 1.0F, 0.0F};
    contacts.ground_x = up.x;
    contacts.ground_y = up.y;
    contacts.ground_z = up.z;
    if (contacts.grounded && !was_grounded) {
        contacts.landed += 1U;
    }
    if (met.impact > 0.0F) {
        contacts.impact = met.impact;
    }
}

/// The value of the action number `action` of the game's list raised, if it names one.
void raise(ecs::World& world, std::uint32_t action) {
    const auto* names = world.resource<app::ActionNames>();
    auto* actions = world.resource<app::Actions>();
    if (names != nullptr && actions != nullptr && action < names->names.size()) {
        actions->raise(names->names[action]);
    }
}

/// Adds `value` to the field number `field` of `target`.
void add_to(ecs::World& world, ecs::Entity target, std::uint32_t field, float value) {
    const auto* table = world.resource<app::FieldTable>();
    if (table == nullptr || field >= table->entries.size() || !world.is_alive(target)) {
        return;
    }
    const app::FieldEntry& entry = table->entries[field];
    if (entry.component == nullptr || entry.component->read == nullptr ||
        entry.component->write == nullptr) {
        return;
    }
    const auto now = entry.component->read(world, target, entry.field);
    if (!now.has_value()) {
        return;
    }
    const double next = app::scalar_as<double>(*now) + static_cast<double>(value);
    static_cast<void>(entry.component->write(world, target, entry.field, app::Scalar{next}));
}

/// A body that moves (a Sphere or a Capsule with a Velocity, not Solid) and its shape.
struct Body {
    ecs::Entity entity;
    Shape shape;
};

/// The shape of `entity` if it is a moving body that takes part.
std::optional<Shape> moving(const ecs::World& world, ecs::Entity entity) {
    if (!takes_part(world, entity) || world.has<Solid>(entity)) {
        return std::nullopt;
    }
    return body_of(world, entity);
}

std::vector<Body> bodies_of(ecs::World& world) {
    std::vector<Body> bodies;
    world.each<const transform3d::Position, const transform3d::Velocity>(
        [&](ecs::Entity entity, const transform3d::Position& /*position*/,
            const transform3d::Velocity& /*velocity*/) {
            if (const std::optional<Shape> shape = moving(world, entity); shape.has_value()) {
                bodies.push_back(Body{entity, *shape});
            }
        });
    return bodies;
}

} // namespace

void resolve(ecs::World& world) {
    const std::vector<SolidShape> solids = solids_of(world);
    const auto* params = world.resource<Params>();
    const float ground = math::cos(radians(std::clamp(params->ground_slope, 0.0F, 90.0F)));
    const std::uint32_t passes = std::clamp(params->passes, 1U, 8U);
    const float step = world.resource<app::Time>()->fixed_delta * transform2d::world_speed(world);
    world.each<transform3d::Position, transform3d::Velocity>(
        [&](ecs::Entity entity, transform3d::Position& position, transform3d::Velocity& speed) {
            const std::optional<Shape> shape = moving(world, entity);
            if (!shape.has_value()) {
                return;
            }
            Shape body = *shape;
            Vec3 center = transform3d::vec(position);
            Vec3 velocity{speed.x, speed.y, speed.z};
            Met met;
            for (std::uint32_t pass = 0; pass < passes; pass += 1U) {
                for (const SolidShape& solid : solids) {
                    if (solid.entity == entity) {
                        continue;
                    }
                    body.center = center;
                    push_out(solid, body, center, velocity, met, step, ground);
                }
            }
            position = {center.x, center.y, center.z};
            speed = {velocity.x, velocity.y, velocity.z};
            if (auto* contacts = world.get<Contacts>(entity); contacts != nullptr) {
                fill_contacts(*contacts, met);
            }
        });
}

void sense(ecs::World& world) {
    const std::vector<Body> bodies = bodies_of(world);
    auto& commands = *world.resource<ecs::Commands>();
    world.each<Sensor, const transform3d::Position>(
        [&](ecs::Entity entity, Sensor& sensor, const transform3d::Position& /*position*/) {
            if (!takes_part(world, entity)) {
                return;
            }
            const std::optional<Shape> zone = shape_of(world, entity);
            if (!zone.has_value()) {
                return;
            }
            std::vector<ecs::Entity> in;
            for (const Body& body : bodies) {
                if (body.entity != entity && touch(*zone, body.shape).has_value()) {
                    in.push_back(body.entity);
                }
            }
            const auto now = static_cast<std::uint32_t>(in.size());
            // Each one more than last tick is a body that came in.
            const std::uint32_t came = now > sensor.inside ? now - sensor.inside : 0U;
            sensor.inside = now;
            for (std::uint32_t one = 0; one < came; one += 1U) {
                sensor.entered += 1U;
                raise(world, sensor.action);
                const ecs::Entity source = tag::find(world, sensor.source);
                add_to(world, source.is_null() ? in[one] : source, sensor.field, sensor.value);
            }
            if (came > 0U && sensor.vanish) {
                commands.despawn(entity);
            }
        });
}

} // namespace ge::mod::collision3d
