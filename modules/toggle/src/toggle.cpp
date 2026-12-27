#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/toggle/toggle.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cstdint>
#include <string_view>
#include <vector>

namespace ge::mod::toggle {

namespace {

constexpr std::uint32_t none = 4294967295U;

/// The groups with a Toggle on, before any of them listens: what one press closes still holds back.
std::vector<std::uint32_t> groups_on(ecs::World& world) {
    std::vector<std::uint32_t> found;
    world.each<const Toggle>([&](ecs::Entity, const Toggle& toggle) {
        if (toggle.on && toggle.group != none) {
            found.push_back(toggle.group);
        }
    });
    return found;
}

/// A Toggle that was just switched on in a group.
struct Taken {
    std::uint32_t group = 0;
    ecs::Entity by;
};

/// Switches off what shares a group with a Toggle just switched on (the first of the tick wins).
void make_room(ecs::World& world, app::Actions& actions, const app::ActionNames& names,
               const std::vector<Taken>& taken) {
    world.each<Toggle>([&](ecs::Entity entity, Toggle& toggle) {
        const auto page = std::ranges::find(taken, toggle.group, &Taken::group);
        if (!toggle.on || page == taken.end() || page->by == entity) {
            return;
        }
        toggle.on = false;
        if (toggle.replaced_action < names.names.size()) {
            actions.raise(names.names[toggle.replaced_action]);
        }
    });
}

/// A toggle follows its action (held, or flipped by a press), its turn_on and its off actions.
/// While the game is paused, only what pauses or asks for it (while_paused) listens: the rest of
/// the game is stopped.
void listen(ecs::World& world, app::Actions& actions, const app::ActionNames& names,
            bool was_paused) {
    const auto pressed = [&](std::uint32_t action) {
        return action < names.names.size() && actions.pressed(names.names[action]);
    };
    const std::vector<std::uint32_t> held = groups_on(world);
    std::vector<Taken> taken;
    world.each<Toggle>([&](ecs::Entity entity, Toggle& toggle) {
        if (world.has<transform2d::Disabled>(entity) ||
            std::ranges::find(held, toggle.unless) != held.end()) {
            return; // switched off (ActiveBy), or a page of the group unless is on: it does not listen
        }
        const bool listens = toggle.pauses || toggle.while_paused || !was_paused;
        const bool was_on = toggle.on;
        if (toggle.action < names.names.size() && listens) {
            const std::string_view action = names.names[toggle.action];
            if (toggle.hold) {
                toggle.on = actions.down(action);
            } else if (actions.pressed(action)) {
                toggle.on = !toggle.on;
            }
        }
        toggle.on = toggle.on || (listens && pressed(toggle.turn_on));
        if (toggle.on && !was_on) {
            toggle.times += 1U;
        }
        if (listens && pressed(toggle.off)) {
            toggle.on = false;
        }
        if (toggle.on && !was_on && toggle.group != none) {
            taken.push_back({toggle.group, entity});
        }
    });
    if (!taken.empty()) {
        make_room(world, actions, names, taken);
    }
}

/// Hides or shows, disables or enables what follows a toggle.
void follow(ecs::World& world) {
    const tag::Tagged tags(world);
    auto* commands = world.resource<ecs::Commands>();
    const auto on_of = [&](std::uint32_t name) {
        const ecs::Entity holder = tags.find(name);
        const auto* toggle = holder.is_null() ? nullptr : world.get<Toggle>(holder);
        return toggle != nullptr && toggle->on;
    };
    // Both conditions: the toggle (or its inverse), and the second one when there is one.
    const auto holds = [&](std::uint32_t first, bool inverse, std::uint32_t also,
                           bool also_inverse) {
        return (on_of(first) != inverse) && (also == none || on_of(also) != also_inverse);
    };
    world.each<const ShownBy>([&](ecs::Entity entity, const ShownBy& shown) {
        const bool show = holds(shown.toggle, shown.inverse, shown.also, shown.also_inverse);
        const bool hidden = world.has<transform2d::Hidden>(entity);
        if (show && hidden) {
            commands->remove<transform2d::Hidden>(entity);
        } else if (!show && !hidden) {
            commands->insert(entity, transform2d::Hidden{});
        }
    });
    world.each<const ActiveBy>([&](ecs::Entity entity, const ActiveBy& active) {
        const bool work = holds(active.toggle, active.inverse, active.also, active.also_inverse);
        const bool disabled = world.has<transform2d::Disabled>(entity);
        if (work && disabled) {
            commands->remove<transform2d::Disabled>(entity);
        } else if (!work && !disabled) {
            commands->insert(entity, transform2d::Disabled{});
        }
    });
}

} // namespace

void flip(ecs::World& world) {
    auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    auto* time = world.resource<app::Time>();
    const bool was_paused = time != nullptr && time->paused;
    if (actions != nullptr && names != nullptr) {
        listen(world, *actions, *names, was_paused);
    }
    bool pausing = false;
    world.each<const Toggle>([&](ecs::Entity, const Toggle& toggle) {
        pausing = pausing || (toggle.pauses && toggle.on);
    });
    if (time != nullptr) {
        time->paused = pausing;
    }
    follow(world);
}

} // namespace ge::mod::toggle
