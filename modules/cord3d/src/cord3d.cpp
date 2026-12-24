#include "ge/app/render.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/cord3d/cord3d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <cstdint>
#include <optional>

namespace ge::mod::cord3d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;
constexpr std::uint32_t most_parts = 64;

/// Where the point `local` of the frame of `entity` is drawn; nothing when it is not shown.
std::optional<Vec3> end_of(const ecs::World& world, ecs::Entity entity, Vec3 local) {
    const auto* position = entity.is_null() ? nullptr : world.get<transform3d::Position>(entity);
    if (position == nullptr || world.has<transform2d::Hidden>(entity)) {
        return std::nullopt;
    }
    const transform3d::Pose pose = transform3d::drawn_pose(world, entity, *position);
    return pose.position + rotate(pose.orientation, local);
}

/// The rotation that turns the Y axis towards `way` (of length 1).
Quat along(Vec3 way) {
    const Vec3 axis{way.z, 0.0F, -way.x}; // Y x way
    if (dot(axis, axis) < 1e-10F) {
        return {}; // straight up or down: a straight piece looks the same either way
    }
    return Quat::axis_angle(axis, math::acos(std::clamp(way.y, -1.0F, 1.0F)));
}

std::uint32_t color_of(const Cord& cord) {
    const auto channel = [](std::uint32_t value) { return std::min<std::uint32_t>(value, 255U); };
    return (channel(cord.red) << 24U) | (channel(cord.green) << 16U) | (channel(cord.blue) << 8U) |
           0xFFU;
}

/// Draws the cord between two points of the world.
void hang(app::Renderer& renderer, const Cord& cord, Vec3 from, Vec3 to) {
    const std::uint32_t parts = std::clamp<std::uint32_t>(cord.parts, 1U, most_parts);
    const float drop = cord.sag * length(to - from) * (1.0F - std::clamp(cord.tight, 0.0F, 1.0F));
    const float end = cord.end_thickness > 0.0F ? cord.end_thickness : cord.thickness;
    const auto point = [&](float t) {
        Vec3 at = lerp(from, to, t);
        // On the floor at the lowest; where the straight line is under it, on the line.
        at.y = std::max(at.y - (4.0F * drop * t * (1.0F - t)), std::min(at.y, cord.floor));
        return at;
    };
    app::MeshCommand mesh;
    mesh.shape = app::Shape3D::Box;
    mesh.color = color_of(cord);
    mesh.lit = cord.lit;
    Vec3 start = from;
    for (std::uint32_t i = 1; i <= parts; i += 1U) {
        const float t = static_cast<float>(i) / static_cast<float>(parts);
        const Vec3 stop = point(t);
        const Vec3 gap = stop - start;
        const float size = length(gap);
        if (size > 1e-5F) {
            const float wide = cord.thickness + ((end - cord.thickness) * t);
            mesh.model =
                Mat4::compose(lerp(start, stop, 0.5F), along(gap / size), {wide, size, wide});
            renderer.draw_mesh(mesh);
        }
        start = stop;
    }
}

} // namespace

void draw(ecs::World& world) {
    auto* backend = world.resource<app::RenderBackend>();
    if (backend == nullptr) {
        return;
    }
    app::Renderer& renderer = backend->renderer();
    const tag::Tagged tagged = tag::tagged(world);
    world.each<const Cord>([&](ecs::Entity entity, const Cord& cord) {
        if (world.has<transform2d::Hidden>(entity)) {
            return;
        }
        const ecs::Entity first = cord.from == none ? entity : tagged.find(cord.from);
        const std::optional<Vec3> from =
            end_of(world, first, {cord.from_x, cord.from_y, cord.from_z});
        const std::optional<Vec3> to =
            end_of(world, tagged.find(cord.to), {cord.to_x, cord.to_y, cord.to_z});
        if (from && to) {
            hang(renderer, cord, *from, *to);
        }
    });
}

} // namespace ge::mod::cord3d
