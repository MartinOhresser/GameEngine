#pragma once

// The sides of a Body that something stopped (collision2d.Blocked), seen in the body's own frame
// when it is local (collision2d.Body.local: turned by its transform2d.Rotation), else in the
// world's. Header only, so that the modules that stop bodies (shapes, terrains) name the sides
// the same way.

#include "ge/ecs/world.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/transform2d/frame.hpp"

namespace ge::mod::collision2d {

/// The frame the sides of a body are named in.
[[nodiscard]] inline transform2d::Frame sides_frame(const ecs::World& world, ecs::Entity body) {
    const auto* made = world.get<Body>(body);
    return made != nullptr && made->local ? transform2d::Frame::of(world, body)
                                          : transform2d::Frame{};
}

/// Notes the side a push came from: (nx, ny) points from what stopped the body toward it (of
/// length 1). A push up is a floor below; more than 60 degrees from every axis, no side.
inline void note_side(Blocked& blocked, const transform2d::Frame& frame, float nx, float ny) {
    const transform2d::Velocity n = frame.to_local(nx, ny);
    blocked.below = blocked.below || n.y < -0.5F;
    blocked.above = blocked.above || n.y > 0.5F;
    blocked.left = blocked.left || n.x > 0.5F;
    blocked.right = blocked.right || n.x < -0.5F;
}

} // namespace ge::mod::collision2d
