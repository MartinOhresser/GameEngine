#include "ge/app/render.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/light3d/light3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <cstdint>
#include <numbers>
#include <utility>
#include <vector>

namespace ge::mod::light3d {

namespace {

std::uint32_t channel(std::uint32_t value) {
    return std::min<std::uint32_t>(value, 255U);
}

std::uint32_t rgba(std::uint32_t red, std::uint32_t green, std::uint32_t blue) {
    return (channel(red) << 24U) | (channel(green) << 16U) | (channel(blue) << 8U) | 0xFFU;
}

/// How much of its intensity a flickering light has at `seconds`: between 1 - flicker and 1.
float wavering(const PointLight& light, float seconds, float phase) {
    if (light.flicker <= 0.0F) {
        return 1.0F;
    }
    const float turn = 2.0F * std::numbers::pi_v<float>;
    const float a = ((seconds * light.flicker_speed) + phase) * turn;
    const float wave = (0.5F * math::sin(a)) + (0.3F * math::sin((1.73F * a) + phase)) +
                       (0.2F * math::sin((2.91F * a) + (2.0F * phase)));
    return 1.0F - (std::clamp(light.flicker, 0.0F, 1.0F) * (1.0F - wave) / 2.0F);
}

/// The time the frame shows, in seconds.
float frame_seconds(const ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    if (time == nullptr) {
        return 0.0F;
    }
    const float ticks = static_cast<float>(time->tick) + (time->interpolate ? time->alpha : 0.0F);
    return ticks * time->fixed_delta;
}

/// The direction sunlight travels, from where the Sun says it comes from.
Vec3 sun_direction(const Sun& sun) {
    const float elevation = radians(std::clamp(sun.elevation, -89.0F, 89.0F));
    // Where the sun is, seen from the ground: yaw 0 is towards -Z, as a Rotation's forward.
    const Vec3 towards_sun = rotate(Quat::euler_degrees(sun.yaw, 0.0F, 0.0F),
                                    Vec3{0.0F, math::sin(elevation), -math::cos(elevation)});
    return -towards_sun;
}

void read_sky_sun_fog(ecs::World& world, app::Scene3D& scene) {
    bool sky_found = false;
    world.each<const Sky>([&](ecs::Entity /*entity*/, const Sky& sky) {
        if (!sky_found) {
            sky_found = true;
            scene.sky_top = rgba(sky.top_red, sky.top_green, sky.top_blue);
            scene.sky_horizon = rgba(sky.horizon_red, sky.horizon_green, sky.horizon_blue);
            scene.sky_bottom = sky.below ? rgba(sky.bottom_red, sky.bottom_green, sky.bottom_blue)
                                         : scene.sky_horizon;
            scene.clouds = std::clamp(sky.clouds, 0.0F, 1.0F);
            scene.cloud_color = rgba(sky.cloud_red, sky.cloud_green, sky.cloud_blue);
            scene.cloud_scale = std::clamp(sky.cloud_scale, 0.1F, 10.0F);
            scene.cloud_drift = frame_seconds(world) * sky.cloud_speed;
        }
    });
    bool sun_found = false;
    world.each<const Sun>([&](ecs::Entity /*entity*/, const Sun& sun) {
        if (!sun_found) {
            sun_found = true;
            scene.sun_direction = sun_direction(sun);
            scene.sun_color = rgba(sun.red, sun.green, sun.blue);
            scene.sun_intensity = sun.intensity;
            scene.ambient_sky = rgba(sun.ambient_red, sun.ambient_green, sun.ambient_blue);
            scene.ambient_ground = rgba(sun.ground_red, sun.ground_green, sun.ground_blue);
            scene.rim = sun.rim;
            scene.sun_disc = std::clamp(sun.disc, 0.0F, 4.0F);
            scene.shadows = sun.shadows;
            scene.shadow_distance = std::clamp(sun.shadow_distance, 1.0F, 2000.0F);
            scene.shadow_softness = std::clamp(sun.shadow_softness, 0.0F, 4.0F);
        }
    });
    bool fog_found = false;
    world.each<const Fog>([&](ecs::Entity /*entity*/, const Fog& fog) {
        if (!fog_found) {
            fog_found = true;
            scene.fog_color = rgba(fog.red, fog.green, fog.blue);
            scene.fog_start = fog.start;
            scene.fog_end = fog.end;
            scene.fog_sky = fog.sky;
        }
    });
}

} // namespace

void shine(ecs::World& world) {
    auto* backend = world.resource<app::RenderBackend>();
    if (backend == nullptr) {
        return;
    }
    app::Scene3D scene;
    read_sky_sun_fog(world, scene);

    const float seconds = frame_seconds(world);
    // The lights nearest to the eye count most: sorted by distance to it when there are too many.
    Vec3 eye{};
    if (const auto* view = world.resource<app::View3D>(); view != nullptr) {
        eye = view->eye;
    }
    std::vector<std::pair<float, app::PointLight3D>> lights;
    world.each<const PointLight, const transform3d::Position>(
        [&](ecs::Entity entity, const PointLight& light, const transform3d::Position& position) {
            if (world.has<transform2d::Hidden>(entity) || light.radius <= 0.0F) {
                return;
            }
            const transform3d::Pose pose = transform3d::drawn_pose(world, entity, position);
            app::PointLight3D shining;
            shining.position = pose.position + Vec3{light.offset_x, light.offset_y, light.offset_z};
            shining.color = rgba(light.red, light.green, light.blue);
            shining.radius = light.radius;
            const auto phase = static_cast<float>(entity.index() % 97U) * 0.61F;
            shining.intensity = light.intensity * wavering(light, seconds, phase);
            const Vec3 gap = shining.position - eye;
            lights.emplace_back(dot(gap, gap), shining);
        });
    std::stable_sort(lights.begin(), lights.end(),
                     [](const auto& a, const auto& b) { return a.first < b.first; });
    for (const auto& [distance, light] : lights) {
        if (scene.lights.size() >= app::Scene3D::max_lights) {
            break;
        }
        scene.lights.push_back(light);
    }
    backend->renderer().set_scene3d(scene);
}

} // namespace ge::mod::light3d
