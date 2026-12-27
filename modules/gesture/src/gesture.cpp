#include "ge/app/direction.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/mod/gesture/gesture.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace ge::mod::gesture {

namespace {

float value_of(const app::Actions& actions, const app::ActionNames& names, std::uint32_t action) {
    return action < names.names.size() ? actions.value(names.names[action]) : 0.0F;
}

/// The action of the direction the movement (dx, dy) went in.
std::uint32_t action_of(const Swipe& swipe, float dx, float dy) {
    const app::Direction direction = app::Direction::of(dx, dy);
    if (direction.vertical) {
        return direction.sign < 0.0F ? swipe.up : swipe.down;
    }
    return direction.sign < 0.0F ? swipe.left : swipe.right;
}

/// Whether a movement lasting `elapsed` ticks counts as a swipe.
bool is_swipe(const Swipe& swipe, float dx, float dy) {
    const bool far_enough = math::hypot(dx, dy) >= swipe.min_distance;
    const bool quick_enough = swipe.max_ticks == 0U || swipe.elapsed <= swipe.max_ticks;
    return far_enough && quick_enough;
}

bool is_raised(const app::Actions& actions, const app::ActionNames& names, std::uint32_t action,
               bool released) {
    if (action >= names.names.size()) {
        return false;
    }
    return released ? actions.released(names.names[action]) : actions.pressed(names.names[action]);
}

} // namespace

void detect(ecs::World& world) {
    auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    if (actions == nullptr || names == nullptr) {
        return;
    }
    world.each<Swipe>([&](ecs::Entity entity, Swipe& swipe) {
        if (world.has<transform2d::Disabled>(entity)) {
            swipe.active = false;
            return;
        }
        const float x = value_of(*actions, *names, swipe.pointer_x);
        const float y = value_of(*actions, *names, swipe.pointer_y);
        if (is_raised(*actions, *names, swipe.press, false)) {
            swipe = Swipe{swipe.pointer_x,
                          swipe.pointer_y,
                          swipe.press,
                          swipe.min_distance,
                          swipe.max_ticks,
                          swipe.left,
                          swipe.right,
                          swipe.up,
                          swipe.down,
                          true,
                          x,
                          y,
                          0U};
            return;
        }
        if (!swipe.active) {
            return;
        }
        ++swipe.elapsed;
        if (!is_raised(*actions, *names, swipe.press, true)) {
            return;
        }
        swipe.active = false;
        const float dx = x - swipe.start_x;
        const float dy = y - swipe.start_y;
        const std::uint32_t action = action_of(swipe, dx, dy);
        if (is_swipe(swipe, dx, dy) && action < names->names.size()) {
            actions->raise(names->names[action]);
        }
    });
}

namespace {

/// The power of a press held for `held` seconds.
float power_of(const Charge& charge) {
    const float share = charge.full > 0.0F ? charge.held / charge.full : 1.0F;
    if (!charge.swing || charge.full <= 0.0F) {
        return std::min(share, 1.0F);
    }
    const float round = std::fmod(share, 2.0F); // up from 0 to 1, then down from 1 to 2
    return round <= 1.0F ? round : 2.0F - round;
}

/// Lets go of a loaded press: raises what it gives.
void let_go(Charge& charge, app::Actions& actions, const app::ActionNames& names) {
    charge.charging = false;
    const bool enough = charge.power >= charge.min;
    charge.times += enough ? 1U : 0U;
    const std::uint32_t action = enough ? charge.released : charge.short_action;
    if (action < names.names.size()) {
        actions.raise(names.names[action]);
    }
}

} // namespace

void load(ecs::World& world) {
    auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    const auto* time = world.resource<app::Time>();
    if (actions == nullptr || names == nullptr || time == nullptr) {
        return;
    }
    world.each<Charge>([&](ecs::Entity entity, Charge& charge) {
        charge.load = 0.0F; // set again below while it loads
        if (world.has<transform2d::Disabled>(entity)) {
            charge.charging = false;
            return;
        }
        if (is_raised(*actions, *names, charge.action, false)) {
            charge.charging = true;
            charge.held = 0.0F;
            charge.power = 0.0F;
            return;
        }
        if (!charge.charging) {
            return;
        }
        if (is_raised(*actions, *names, charge.cancel, false)) {
            charge.charging = false;
            charge.power = 0.0F;
            return;
        }
        if (is_raised(*actions, *names, charge.action, true)) {
            let_go(charge, *actions, *names);
            return;
        }
        charge.held += time->fixed_delta;
        charge.power = power_of(charge);
        charge.load = charge.power;
    });
}

} // namespace ge::mod::gesture
