#include "command.hpp"

#include "ge/app/render.hpp"
#include "ge/app/time.hpp"
#include "ge/app/water.hpp"
#include "ge/core/height_field.hpp"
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
#include <cstdint>
#include <memory>
#include <vector>

namespace ge::mod::water3d {

namespace {

/// The small waves start again after this long: beyond, a float has no smooth seconds left.
constexpr double ripple_cycle = 8.0 * 3600.0;

std::uint32_t rgba(std::uint32_t red, std::uint32_t green, std::uint32_t blue) {
    const auto channel = [](std::uint32_t value) { return std::min<std::uint32_t>(value, 255U); };
    return (channel(red) << 24U) | (channel(green) << 16U) | (channel(blue) << 8U) | 0xFFU;
}

/// How long the waves of `water` have run at the moment that is drawn: what floats is drawn
/// between its last two ticks, so are they.
double drawn_time(const ecs::World& world, const Water& water) {
    const auto* time = world.resource<app::Time>();
    if (time == nullptr || !time->interpolate || time->paused) {
        return water.time;
    }
    const float back = (1.0F - time->alpha) * time->fixed_delta * water.speed;
    return std::max(water.time - static_cast<double>(back), 0.0);
}

/// The relief with the most points under `body`, or null.
std::shared_ptr<const HeightField> ground_of(const ecs::World& world, const Body& body) {
    const auto* ground = world.resource<transform3d::Ground>();
    if (ground == nullptr) {
        return nullptr;
    }
    std::shared_ptr<const HeightField> best;
    for (const transform3d::Ground::Relief& relief : ground->reliefs) {
        if (relief.field == nullptr || relief.field->empty() ||
            relief.field->low() >= body.center.y + body.water.swell) {
            continue;
        }
        if (best == nullptr || relief.field->heights().size() > best->heights().size()) {
            best = relief.field;
        }
    }
    return best;
}

} // namespace

std::vector<app::WaterFoam> foams_of(const ecs::World& world) {
    std::vector<app::WaterFoam> foams;
    world.each<const Foam, const transform3d::Position>([&](ecs::Entity entity, const Foam& foam,
                                                            const transform3d::Position& position) {
        const float left = foam.life > 0.0F ? 1.0F - (foam.age / foam.life) : 1.0F;
        if ((foam.strength * left <= 0.0F && !foam.dry) || world.has<transform2d::Hidden>(entity) ||
            world.has<transform2d::Disabled>(entity)) {
            return;
        }
        const transform3d::Pose pose = transform3d::drawn_pose(world, entity, position);
        const Vec3 scale = transform3d::scale_of(world, entity);
        Vec3 aside = rotate(pose.orientation, Vec3{1.0F, 0.0F, 0.0F});
        aside.y = 0.0F;
        // Stood on its side, it has no yaw of its own.
        aside = length(aside) > 1e-3F ? normalize(aside) : Vec3{1.0F, 0.0F, 0.0F};
        app::WaterFoam made;
        made.x = pose.position.x;
        made.z = pose.position.z;
        const float spread = std::max(foam.grow * foam.age, 0.0F);
        made.half_width = (std::abs(foam.width * scale.x) * 0.5F) + spread;
        made.half_depth = (std::abs(foam.depth * scale.z) * 0.5F) + spread;
        made.cosine = aside.x;
        made.sine = -aside.z;
        made.reach = std::max(foam.reach, 0.0F);
        made.strength = std::min(foam.strength, 1.0F) * left;
        made.round = foam.round;
        made.front = std::clamp(foam.front, 0.0F, 1.0F);
        made.back = std::clamp(foam.back, 0.0F, 1.0F);
        made.dry = foam.dry;
        foams.push_back(made);
    });
    return foams;
}

app::WaterCommand command_of(const ecs::World& world, const Body& body) {
    const Water& water = body.water;
    const double seconds = drawn_time(world, water);
    app::WaterCommand command;
    command.center = body.center;
    command.width = std::max(water.width, 0.0F);
    command.depth = std::max(water.depth, 0.0F);
    command.swell = swell_of(water, seconds);
    command.calm = Body::calm_depth(water);
    command.seconds = static_cast<float>(std::fmod(seconds, ripple_cycle));
    command.shallow = rgba(water.red, water.green, water.blue);
    command.deep = rgba(water.red2, water.green2, water.blue2);
    command.land = rgba(water.land_red, water.land_green, water.land_blue);
    command.clarity = std::max(water.clarity, 0.0F);
    command.ripple = std::clamp(water.ripple, 0.0F, 1.0F);
    command.roughness = std::clamp(water.roughness, 0.0F, 1.0F);
    command.foam = std::max(water.foam, 0.0F);
    command.ground = ground_of(world, body);
    return command;
}

void draw(ecs::World& world) {
    auto* backend = world.resource<app::RenderBackend>();
    if (backend == nullptr) {
        return;
    }
    app::Renderer& renderer = backend->renderer();
    const std::vector<Body> bodies = bodies_of(world);
    if (bodies.empty()) {
        return;
    }
    const std::vector<app::WaterFoam> foams = foams_of(world);
    for (const Body& body : bodies) {
        if (world.has<transform2d::Hidden>(body.entity)) {
            continue;
        }
        app::WaterCommand command = command_of(world, body);
        command.foams = foams;
        renderer.draw_water(command);
    }
}

} // namespace ge::mod::water3d
