#include "ge/app/render.hpp"
#include "ge/app/viewport.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/pin3d/pin3d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <array>
#include <cmath>
#include <optional>

namespace ge::mod::pin3d {

namespace {

/// Where an entity that is not to be seen is put: far off any window.
constexpr float away = -100000.0F;

/// The window pixel where `point` of the world appears, or nothing behind the eye.
std::optional<transform2d::Position> pixel_of(const app::View3D& view,
                                              const app::Viewport& viewport, Vec3 point) {
    const auto width = static_cast<float>(viewport.width);
    const auto height = static_cast<float>(viewport.height);
    if (width <= 0.0F || height <= 0.0F) {
        return std::nullopt;
    }
    const std::array<float, 4> clip = view.view_projection(width / height).clip(point);
    if (clip[3] <= 1e-5F) {
        return std::nullopt;
    }
    return transform2d::Position{(clip[0] / clip[3] + 1.0F) * 0.5F * width,
                                 (1.0F - clip[1] / clip[3]) * 0.5F * height};
}

} // namespace

void pin(ecs::World& world) {
    const auto* view = world.resource<app::View3D>();
    const auto* viewport = world.resource<app::Viewport>();
    const tag::Tagged tags = tag::tagged(world);
    world.each<const Pin, transform2d::Position>(
        [&](ecs::Entity /*entity*/, const Pin& pin, transform2d::Position& position) {
            position = {away, away};
            if (view == nullptr || viewport == nullptr) {
                return;
            }
            const ecs::Entity target = tags.find(pin.target);
            const auto* at = target.is_null() ? nullptr : world.get<transform3d::Position>(target);
            if (at == nullptr) {
                return;
            }
            const float dx = at->x - view->target.x;
            const float dz = at->z - view->target.z;
            if (pin.range > 0.0F && std::sqrt(dx * dx + dz * dz) > pin.range) {
                return;
            }
            const auto pixel = pixel_of(*view, *viewport, {at->x, at->y + pin.height, at->z});
            if (pixel) {
                position = {pixel->x + pin.offset_x, pixel->y + pin.offset_y};
            }
        });
}

} // namespace ge::mod::pin3d
