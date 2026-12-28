#include "ge/app/input.hpp"
#include "ge/app/lists.hpp"
#include "ge/app/save.hpp"
#include "ge/app/scene.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/phase/phase.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <cstdint>
#include <optional>
#include <string_view>

namespace ge::mod::phase {

namespace {

/// The current phase: the one of the oldest Phase entity.
std::optional<std::uint32_t> current_phase(ecs::World& world) {
    std::optional<std::uint32_t> current;
    world.each<const Phase>([&current](ecs::Entity, const Phase& phase) {
        if (!current) {
            current = phase.current;
        }
    });
    return current;
}

bool in_set(std::uint32_t set, std::uint32_t phase) {
    return phase < 32U && ((set >> phase) & 1U) != 0U;
}

} // namespace

void transition(ecs::World& world) {
    const auto* names = world.resource<app::ActionNames>();
    const auto* actions = world.resource<app::Actions>();
    const std::optional<std::uint32_t> current = current_phase(world);
    if (names == nullptr || actions == nullptr || !current) {
        return;
    }
    std::optional<std::uint32_t> next;
    std::int32_t order = 0; // of the transition taken so far
    world.each<const Transition>([&](ecs::Entity entity, const Transition& change) {
        if ((next && change.order >= order) || world.has<transform2d::Disabled>(entity) ||
            change.action >= names->names.size() ||
            !actions->pressed(names->names[change.action])) {
            return;
        }
        if (change.from_any || in_set(change.from, *current)) {
            next = change.to;
            order = change.order;
        }
    });
    if (!next) {
        return;
    }
    bool done = false;
    world.each<Phase>([&](ecs::Entity, Phase& phase) {
        if (!done) {
            phase.current = *next;
            done = true;
        }
    });
}

void apply(ecs::World& world) {
    const std::optional<std::uint32_t> current = current_phase(world);
    if (!current) {
        return;
    }
    auto* commands = world.resource<ecs::Commands>();
    world.each<const ShowIn>([&](ecs::Entity entity, const ShowIn& shown) {
        const bool hidden = world.has<transform2d::Hidden>(entity);
        const bool should_show = in_set(shown.phases, *current);
        if (should_show && hidden) {
            commands->remove<transform2d::Hidden>(entity);
        } else if (!should_show && !hidden) {
            commands->insert(entity, transform2d::Hidden{});
        }
    });
    world.each<const ActiveIn>([&](ecs::Entity entity, const ActiveIn& active) {
        const bool disabled = world.has<transform2d::Disabled>(entity);
        const bool should_work = in_set(active.phases, *current);
        if (should_work && disabled) {
            commands->remove<transform2d::Disabled>(entity);
        } else if (!should_work && !disabled) {
            commands->insert(entity, transform2d::Disabled{});
        }
    });
}

namespace {

/// The action of the Transition that leads out of `current` (the first one, whose `from`
/// names it), or none.
std::optional<std::uint32_t> way_out(ecs::World& world, std::uint32_t current) {
    std::optional<std::uint32_t> action;
    world.each<const Transition>([&](ecs::Entity, const Transition& change) {
        if (!action && !change.from_any && in_set(change.from, current) && change.to != current) {
            action = change.action;
        }
    });
    return action;
}

/// One tick of a Keep that resumes: one more step towards the saved phase.
void walk_on(ecs::World& world, Keep& keep, std::optional<std::uint32_t> current,
             std::int64_t saved) {
    auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    // More steps than there are phases: the saved one cannot be reached; stop there.
    constexpr std::uint32_t most = 64;
    if (!current || saved == static_cast<std::int64_t>(*current) || keep.steps >= most ||
        actions == nullptr || names == nullptr) {
        keep.resumed = true;
        return;
    }
    const std::optional<std::uint32_t> action = way_out(world, *current);
    if (!action || *action >= names->names.size()) {
        keep.resumed = true;
        return;
    }
    actions->raise(names->names[*action]);
    keep.steps += 1;
}

} // namespace

void keep(ecs::World& world) {
    auto* save = world.resource<app::SaveData>();
    const auto* lists = world.resource<app::ListNames>();
    const auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    if (save == nullptr || lists == nullptr) {
        return;
    }
    const std::optional<std::uint32_t> current = current_phase(world);
    world.each<Keep>([&](ecs::Entity, Keep& keep) {
        const std::string_view key = lists->name("record", keep.key);
        if (key.empty()) {
            return;
        }
        const bool forget = actions != nullptr && names != nullptr &&
                            keep.forget < names->names.size() &&
                            actions->pressed(names->names[keep.forget]);
        if (forget) {
            save->erase(key);
        }
        if (actions != nullptr && names != nullptr && keep.skip < names->names.size() &&
            actions->pressed(names->names[keep.skip])) {
            // Only forward: from a phase that comes before skip_to in the game's phase list.
            keep.skipping = current && *current < keep.skip_to;
            keep.steps = 0;
        }
        if (keep.skipping) {
            // Toward skip_to as a resume goes toward the saved phase; then saved as usual.
            keep.resumed = false;
            walk_on(world, keep, current, static_cast<std::int64_t>(keep.skip_to));
            keep.skipping = !keep.resumed;
            keep.resumed = true;
        } else if (keep.resume && !keep.resumed) {
            if (save->has(key)) {
                walk_on(world, keep, current, save->get(key));
            } else {
                keep.resumed = true;
            }
        } else if (current && !forget) {
            save->set(key, static_cast<std::int64_t>(*current));
        }
        keep.saved = save->has(key);
        keep.stored = keep.saved ? static_cast<std::uint32_t>(save->get(key)) : 0U;
    });
}

} // namespace ge::mod::phase
