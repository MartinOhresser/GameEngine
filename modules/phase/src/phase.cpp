#include "ge/app/input.hpp"
#include "ge/app/lists.hpp"
#include "ge/app/save.hpp"
#include "ge/app/scene.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/phase/phase.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <string_view>
#include <tuple>
#include <vector>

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

/// Writes the current phase, on the Phase entity that holds it.
void set_phase(ecs::World& world, std::uint32_t phase) {
    bool done = false;
    world.each<Phase>([&](ecs::Entity, Phase& holder) {
        if (!done) {
            holder.current = phase;
            done = true;
        }
    });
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
    if (next) {
        set_phase(world, *next);
    }
}

namespace {

/// A phase a Wheel may go to, and whether one of its choices is on offer.
struct Offer {
    std::int32_t order = 0;
    std::uint32_t phase = 0;
    bool open = false;
};

/// The choices, one for each phase, in the order the wheel goes through them.
std::vector<Offer> offers_of(ecs::World& world) {
    std::vector<Offer> offers;
    world.each<const Choice>([&](ecs::Entity entity, const Choice& choice) {
        const bool open = !world.has<transform2d::Disabled>(entity);
        const auto same = std::ranges::find(offers, choice.phase, &Offer::phase);
        if (same == offers.end()) {
            offers.push_back({choice.order, choice.phase, open});
        } else {
            same->order = std::min(same->order, choice.order);
            same->open = same->open || open;
        }
    });
    std::ranges::sort(offers, [](const Offer& one, const Offer& other) {
        return std::tie(one.order, one.phase) < std::tie(other.order, other.phase);
    });
    return offers;
}

/// The first one on offer after `at` (before it when step is -1), round the wheel; from none,
/// the first one (the last).
std::optional<std::uint32_t> along(const std::vector<Offer>& offers, std::optional<std::size_t> at,
                                   int step) {
    const std::size_t count = offers.size();
    const std::size_t stride = step > 0 ? 1U : count - 1U;
    std::size_t index = step > 0 ? count - 1U : 0U; // one step before the first one to look at
    std::size_t looks = count;
    if (at) {
        index = *at;
        looks = count - 1U;
    }
    for (std::size_t i = 0; i < looks; ++i) {
        index = (index + stride) % count;
        if (offers[index].open) {
            return offers[index].phase;
        }
    }
    return std::nullopt;
}

std::optional<std::size_t> place_of(const std::vector<Offer>& offers, std::uint32_t phase) {
    const auto found = std::ranges::find(offers, phase, &Offer::phase);
    if (found == offers.end()) {
        return std::nullopt;
    }
    return static_cast<std::size_t>(found - offers.begin());
}

/// +1 when the wheel's next action is pressed, -1 for its previous one, 0 for neither.
int turned(ecs::World& world, const Wheel& wheel) {
    const auto* names = world.resource<app::ActionNames>();
    const auto* actions = world.resource<app::Actions>();
    if (names == nullptr || actions == nullptr) {
        return 0;
    }
    const auto pressed = [&](std::uint32_t action) {
        return action < names->names.size() && actions->pressed(names->names[action]);
    };
    if (pressed(wheel.next)) {
        return 1;
    }
    return pressed(wheel.previous) ? -1 : 0;
}

/// One tick of the wheel: the phase it moves the game to, when it does.
std::optional<std::uint32_t> turn(ecs::World& world, Wheel& wheel, std::uint32_t current) {
    const std::vector<Offer> offers = offers_of(world);
    const std::optional<std::size_t> at = place_of(offers, current);
    std::optional<std::uint32_t> next;
    const int step = offers.empty() ? 0 : turned(world, wheel);
    if (step != 0 && (at || in_set(wheel.from, current))) {
        next = along(offers, at, step);
    } else if (at && wheel.had && wheel.seen == current && !offers[*at].open) {
        next = along(offers, at, 1).value_or(wheel.rest);
    }
    wheel.seen = next.value_or(current);
    const std::optional<std::size_t> now = place_of(offers, wheel.seen);
    wheel.had = now && offers[*now].open;
    return next;
}

} // namespace

void wheel(ecs::World& world) {
    std::optional<std::uint32_t> current = current_phase(world);
    if (!current) {
        return;
    }
    std::optional<std::uint32_t> next;
    bool turned_one = false;
    world.each<Wheel>([&](ecs::Entity entity, Wheel& wheel) {
        if (!turned_one && !world.has<transform2d::Disabled>(entity)) {
            next = turn(world, wheel, *current);
            turned_one = true;
        }
    });
    if (next) {
        set_phase(world, *next);
        current = next;
    }
    world.each<Choice>([&](ecs::Entity, Choice& choice) {
        choice.chosen = choice.phase == *current || in_set(choice.also, *current);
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
