#include "ge/app/input.hpp"
#include "ge/app/render.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/app/viewport.hpp"
#include "ge/core/math.hpp"
#include "ge/mod/aim2d/aim2d.gen.hpp"
#include "ge/mod/camera2d/camera2d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string_view>

namespace ge::mod::aim2d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

/// Where the window's centre is in the world and how enlarged: the oldest camera.
struct View {
    bool has_camera = false;
    float x = 0.0F;
    float y = 0.0F;
    float zoom = 1.0F;
    float angle = 0.0F;
    float width = 0.0F;
    float height = 0.0F;

    explicit View(ecs::World& world) {
        if (const auto* viewport = world.resource<app::Viewport>(); viewport != nullptr) {
            width = static_cast<float>(viewport->width);
            height = static_cast<float>(viewport->height);
        }
        world.each<const camera2d::Camera, const transform2d::Position>(
            [this](ecs::Entity, const camera2d::Camera& camera,
                   const transform2d::Position& position) {
                if (!has_camera) {
                    has_camera = true;
                    x = position.x;
                    y = position.y;
                    zoom = camera.zoom > 0.0F ? camera.zoom : 1.0F;
                    angle = camera.angle;
                }
            });
    }

    /// The world point under a point of the window.
    void to_world(float& px, float& py) const {
        if (!has_camera) {
            return; // without a camera, one unit is one pixel from the top left corner
        }
        px -= width / 2.0F;
        py -= height / 2.0F;
        app::CameraView{x, y, zoom, angle}.screen_to_world(px, py);
        px += x;
        py += y;
    }
};

float pointer(const app::Actions& actions, const app::ActionNames* names, std::uint32_t action,
              std::string_view fallback) {
    if (action != none && names != nullptr && action < names->names.size()) {
        return actions.value(names->names[action]);
    }
    return actions.value(fallback);
}

/// The name of an action of the game, empty when the field holds none.
std::string_view name_of(const app::ActionNames* names, std::uint32_t action) {
    return names != nullptr && action < names->names.size() ? std::string_view{names->names[action]}
                                                            : std::string_view{};
}

/// The point of the window that is aimed at: the pointer, or the point a stick moves once it is
/// pushed, until the pointer moves again.
void steer(Aim& aimed, const app::Actions& actions, const app::ActionNames* names, const View& view,
           float tick, float& px, float& py) {
    if (px != aimed.seen_x || py != aimed.seen_y) {
        aimed.seen_x = px;
        aimed.seen_y = py;
        aimed.steered = false;
    }
    const std::string_view across = name_of(names, aimed.stick_x);
    const std::string_view down = name_of(names, aimed.stick_y);
    float push_x = across.empty() ? 0.0F : actions.value(across);
    float push_y = down.empty() ? 0.0F : actions.value(down);
    const float push = math::hypot(push_x, push_y);
    if (push > 1.0F) { // two keys at once are no faster than one
        push_x /= push;
        push_y /= push;
    }
    if (push > 0.0F && !aimed.steered) {
        const bool seen = px != 0.0F || py != 0.0F;
        aimed.steered = true;
        aimed.stick_at_x = seen ? px : view.width / 2.0F;
        aimed.stick_at_y = seen ? py : view.height / 2.0F;
    }
    if (!aimed.steered) {
        return;
    }
    const float step = aimed.stick_speed * tick;
    aimed.stick_at_x = std::clamp(aimed.stick_at_x + push_x * step, 0.0F, view.width);
    aimed.stick_at_y = std::clamp(aimed.stick_at_y + push_y * step, 0.0F, view.height);
    px = aimed.stick_at_x;
    py = aimed.stick_at_y;
}

/// Where the pointer is compared with where it was pressed: the direction of the throw in the
/// world, and its power.
void measure(Pull& pull, const View& view, float px, float py) {
    const float length = math::hypot(px - pull.start_x, py - pull.start_y);
    pull.on = length > pull.dead;
    if (!pull.on) {
        pull.power = 0.0F;
        return;
    }
    float from_x = pull.start_x;
    float from_y = pull.start_y;
    view.to_world(from_x, from_y);
    view.to_world(px, py);
    const float dx = pull.forward ? px - from_x : from_x - px;
    const float dy = pull.forward ? py - from_y : from_y - py;
    const float far = math::hypot(dx, dy);
    pull.dir_x = far > 0.0F ? dx / far : 1.0F;
    pull.dir_y = far > 0.0F ? dy / far : 0.0F;
    const float span = pull.full - pull.dead;
    const float share = span > 0.0F ? std::min((length - pull.dead) / span, 1.0F) : 1.0F;
    pull.power = pull.curve == 1.0F ? share : math::pow(share, std::max(pull.curve, 0.0F));
}

/// One tick of a Pull; whether it was let go past its dead zone.
bool follow_pull(Pull& pull, const app::Actions& actions, const app::ActionNames* names,
                 const View& view) {
    const std::string_view press = name_of(names, pull.press);
    const std::string_view cancel = name_of(names, pull.cancel);
    if (press.empty()) {
        return false;
    }
    const float px = pointer(actions, names, pull.pointer_x, "pointer_x");
    const float py = pointer(actions, names, pull.pointer_y, "pointer_y");
    if (actions.pressed(press)) {
        pull.held = true;
        pull.start_x = px;
        pull.start_y = py;
    }
    if (!pull.held) {
        return false;
    }
    if (!cancel.empty() && actions.pressed(cancel)) {
        pull.held = false;
        pull.on = false;
        return false;
    }
    if (actions.down(press)) {
        measure(pull, view, px, py);
        return false;
    }
    // Let go: at the last place it was held (a finger lifted has no place any more).
    const bool thrown = pull.on;
    pull.held = false;
    pull.on = false;
    return thrown;
}

} // namespace

void pull(ecs::World& world) {
    auto* actions = world.resource<app::Actions>();
    if (actions == nullptr) {
        return;
    }
    const auto* names = world.resource<app::ActionNames>();
    const View view(world);
    world.each<Pull>([&](ecs::Entity entity, Pull& pulled) {
        if (world.has<transform2d::Disabled>(entity)) {
            pulled.held = false;
            pulled.on = false;
            return;
        }
        if (follow_pull(pulled, *actions, names, view)) {
            pulled.pulls += 1U;
            if (const std::string_view released = name_of(names, pulled.released);
                !released.empty()) {
                actions->raise(released);
            }
        }
    });
}

void aim(ecs::World& world) {
    const auto* actions = world.resource<app::Actions>();
    if (actions == nullptr) {
        return;
    }
    const auto* names = world.resource<app::ActionNames>();
    const View view(world);
    const tag::Tagged tags(world);
    const float tick = world.resource<app::Time>()->fixed_delta;
    world.each<Aim, transform2d::Position>([&](ecs::Entity entity, Aim& aimed,
                                               transform2d::Position& position) {
        float px = pointer(*actions, names, aimed.pointer_x, "pointer_x");
        float py = pointer(*actions, names, aimed.pointer_y, "pointer_y");
        steer(aimed, *actions, names, view, tick, px, py);
        view.to_world(px, py);
        aimed.x = px;
        aimed.y = py;
        float target_x = px;
        float target_y = py;
        const ecs::Entity origin = aimed.from == none ? ecs::Entity{} : tags.find(aimed.from);
        const auto* from = origin.is_null() ? nullptr : world.get<transform2d::Position>(origin);
        if (from != nullptr) {
            const float dx = px - from->x;
            const float dy = py - from->y;
            const float distance = std::sqrt(dx * dx + dy * dy);
            aimed.distance = distance;
            aimed.dir_x = distance > 0.0F ? dx / distance : 1.0F;
            aimed.dir_y = distance > 0.0F ? dy / distance : 0.0F;
            if (aimed.range > 0.0F && distance > aimed.range) {
                target_x = from->x + aimed.dir_x * aimed.range;
                target_y = from->y + aimed.dir_y * aimed.range;
            }
        }
        aimed.reach_x = target_x;
        aimed.reach_y = target_y;
        // Locked, it follows the pointer only once it has stopped working for a whole tick: the
        // tick it stops, what it raises is still placed where it was locked.
        const bool working = !world.has<transform2d::Disabled>(entity);
        if (!aimed.lock || (!working && !aimed.working)) {
            position.x = target_x;
            position.y = target_y;
        }
        aimed.working = working;
    });
}

} // namespace ge::mod::aim2d
