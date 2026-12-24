#pragma once

#include "ge/app/render.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <vector>

/// Where the sun's shadow maps are drawn from (ADR 0018): the view is cut into slices, near to
/// far, and each slice has its own map, so that shadows stay sharp close to the eye and still
/// reach far. Plain geometry: no graphics card needed.
namespace ge::app {

/// One slice of the view and its map.
struct ShadowCascade {
    /// From the world to the map's clip space: x and y from -1 to 1, depth from 0 (towards the
    /// sun) to 1.
    Mat4 matrix;
    float far_distance = 0.0F; ///< The slice ends this far from the eye, along the view.
    float texel = 0.0F;        ///< The world units one pixel of the map covers.
};

struct ShadowSettings {
    int count = 3;           ///< How many slices (1 to 4).
    int resolution = 2048;   ///< The pixels of each slice's map, each way.
    float distance = 150.0F; ///< No shadow farther than this from the eye.
};

inline constexpr int max_shadow_cascades = 4;

/// The cascades of `view` on a screen `aspect` (width / height) wide, for a sun whose light
/// travels along `sun_direction`. Each map covers the sphere around its slice, so that its size
/// does not change as the eye turns, and moves by whole pixels as the eye moves, so that the
/// edges of the shadows do not crawl.
[[nodiscard]] inline std::vector<ShadowCascade> shadow_cascades(const View3D& view, float aspect,
                                                                Vec3 sun_direction,
                                                                const ShadowSettings& settings) {
    std::vector<ShadowCascade> cascades;
    const int count = std::clamp(settings.count, 0, max_shadow_cascades);
    const bool flat = view.ortho_height > 0.0F;
    const Vec3 eye_to_target = view.target - view.eye;
    if (count == 0 || settings.resolution <= 0 || !(settings.distance > 0.0F) ||
        !(dot(sun_direction, sun_direction) > 0.0F) ||
        !(dot(eye_to_target, eye_to_target) > 0.0F)) {
        return cascades;
    }
    const float near = std::max(view.z_near, 0.5F);
    // Without perspective the eye may be far from what it shows: the shadows reach that far too.
    const float reach = flat ? length(eye_to_target) + settings.distance : settings.distance;
    const float far = std::max(std::min(reach, view.z_far), near + 1.0F);
    const Vec3 forward = normalize(eye_to_target);
    const Vec3 sun = normalize(sun_direction);
    // The sun's view, turned only: where each slice is moved to afterwards.
    const Mat4 turned = Mat4::look_at({}, sun, {0.0F, 1.0F, 0.0F});
    const float tangent = math::tan(radians(std::clamp(view.fov_y, 1.0F, 170.0F)) * 0.5F);
    float from = near;
    for (int i = 0; i < count; i += 1) {
        const float share = static_cast<float>(i + 1) / static_cast<float>(count);
        // Between even slices and slices that grow by a constant factor.
        const float even = near + ((far - near) * share);
        const float growing = near * math::pow(far / near, share);
        const float to = i + 1 == count ? far : even + ((growing - even) * 0.75F);
        // The smallest sphere on the axis of the view that holds the slice's eight corners.
        const float half_from = flat ? view.ortho_height * 0.5F : from * tangent;
        const float half_to = flat ? view.ortho_height * 0.5F : to * tangent;
        const float wide = 1.0F + (aspect * aspect);
        const float squared_from = half_from * half_from * wide;
        const float squared_to = half_to * half_to * wide;
        const float middle = std::clamp(((to * to) + squared_to - (from * from) - squared_from) /
                                            (2.0F * std::max(to - from, 0.001F)),
                                        from, to);
        const float radius_to = std::sqrt(((to - middle) * (to - middle)) + squared_to);
        const float radius_from = std::sqrt(((middle - from) * (middle - from)) + squared_from);
        // Rounded up, so that tiny changes of the view do not resize the map.
        const float radius = std::ceil(std::max(radius_to, radius_from) * 8.0F) / 8.0F;

        const float texel = 2.0F * radius / static_cast<float>(settings.resolution);
        Vec3 centre = turned.point(view.eye + (forward * middle));
        centre.x = std::floor(centre.x / texel) * texel;
        centre.y = std::floor(centre.y / texel) * texel;
        // What casts a shadow into the slice may stand well before it, towards the sun.
        const float before = radius + 80.0F;
        const Mat4 projection = Mat4::orthographic(2.0F * radius, 1.0F, -before, radius);
        cascades.push_back(
            ShadowCascade{projection * Mat4::translation(-centre) * turned, to, texel});
        from = to;
    }
    return cascades;
}

} // namespace ge::app
