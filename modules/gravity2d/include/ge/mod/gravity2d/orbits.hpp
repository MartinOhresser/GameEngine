#pragma once

// What goes round (gravity2d.Orbit), read once and moved tick by tick: the orbit system moves the
// world with it, and a module that looks ahead (a path shown before a throw) moves a copy of it
// the very same way. Header only, so that both agree to the last bit.

#include "ge/core/math.hpp"
#include "ge/ecs/entity.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/gravity2d/gravity2d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <numbers>
#include <vector>

namespace ge::mod::gravity2d {

/// Every working Orbit of the world and where it has brought its entity.
class Orbits {
public:
    struct Body {
        ecs::Entity entity;
        ecs::Entity around; ///< null: around center_x, center_y
        Orbit orbit;
        transform2d::Position at;
        transform2d::Position middle; ///< where what it goes round is, when that has no Orbit
    };

    explicit Orbits(ecs::World& world) {
        const tag::Tagged tags(world);
        world.each<const Orbit, const transform2d::Position>(
            [&](ecs::Entity entity, const Orbit& orbit, const transform2d::Position& at) {
                if (world.has<transform2d::Disabled>(entity)) {
                    return;
                }
                const ecs::Entity named = tags.find(orbit.around);
                const ecs::Entity around = named == entity ? ecs::Entity{} : named;
                transform2d::Position middle{orbit.center_x, orbit.center_y};
                if (const auto* there =
                        around.is_null() ? nullptr : world.get<transform2d::Position>(around);
                    there != nullptr) {
                    middle = *there;
                }
                bodies_.push_back(Body{entity, around, orbit, at, middle});
            });
    }

    /// One tick of step seconds: each goes on along its orbit, the oldest first (so a moon made
    /// after its planet goes round where the planet has just come).
    void advance(float step) {
        for (Body& body : bodies_) {
            const transform2d::Position* moved = find(body.around);
            const transform2d::Position middle = moved != nullptr ? *moved : body.middle;
            Orbit& orbit = body.orbit;
            if (orbit.period != 0.0F) {
                orbit.angle = std::remainder(orbit.angle + 360.0F * step / orbit.period, 360.0F);
            }
            constexpr float degrees = std::numbers::pi_v<float> / 180.0F;
            const float along = math::cos(orbit.angle * degrees) * orbit.radius;
            const float across = math::sin(orbit.angle * degrees) * orbit.radius * orbit.flat;
            const float cos_tilt = math::cos(orbit.tilt * degrees);
            const float sin_tilt = math::sin(orbit.tilt * degrees);
            body.at.x = middle.x + along * cos_tilt - across * sin_tilt;
            body.at.y = middle.y + along * sin_tilt + across * cos_tilt;
        }
    }

    /// Where the orbit has brought an entity, or null when it has none (it stays where it is).
    [[nodiscard]] const transform2d::Position* find(ecs::Entity entity) const {
        const auto body = std::ranges::find_if(
            bodies_, [entity](const Body& item) { return item.entity == entity; });
        return body == bodies_.end() ? nullptr : &body->at;
    }

    [[nodiscard]] const std::vector<Body>& bodies() const noexcept { return bodies_; }

private:
    std::vector<Body> bodies_;
};

} // namespace ge::mod::gravity2d
