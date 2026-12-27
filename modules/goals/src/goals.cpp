#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/mod/goals/goals.gen.hpp"
#include "ge/mod/grid2d/cells.hpp"
#include "ge/mod/nav2d/nav2d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cstdint>
#include <optional>
#include <vector>

namespace ge::mod::goals {

namespace {

constexpr std::uint32_t none = 4294967295U;
constexpr std::uint32_t idle_state = 0U;
constexpr std::uint32_t on_way = 1U;
constexpr std::uint32_t there = 2U;
constexpr std::uint32_t walker_going = 1U;

/// The action names and the action values of the game, when it has both.
struct Acting {
    app::Actions* actions = nullptr;
    const app::ActionNames* names = nullptr;

    [[nodiscard]] bool knows(std::uint32_t action) const {
        return actions != nullptr && names != nullptr && action < names->names.size();
    }
    void raise(std::uint32_t action) const {
        if (knows(action)) {
            actions->raise(names->names[action]);
        }
    }
    void hold(std::uint32_t action, bool down) const {
        if (knows(action)) {
            actions->set(names->names[action], down ? 1.0F : 0.0F);
        }
    }
};

/// The number a field of the game names, on this entity; nothing when it has none.
std::optional<float> number_of(const ecs::World& world, ecs::Entity entity,
                               const app::FieldTable* table, std::uint32_t field) {
    if (entity.is_null() || table == nullptr || field >= table->entries.size()) {
        return std::nullopt;
    }
    const app::FieldEntry& entry = table->entries[field];
    if (entry.component == nullptr || entry.component->read == nullptr) {
        return std::nullopt;
    }
    const auto value = entry.component->read(world, entity, entry.field);
    return value ? std::optional<float>(app::scalar_as<float>(*value)) : std::nullopt;
}

ecs::Entity tagged_or(const tag::Tagged& tags, std::uint32_t name, ecs::Entity fallback) {
    return name == none ? fallback : tags.find(name);
}

/// Whether the goal is wanted now: it starts at from and stops at to, see Goal.
bool still_wanted(const Goal& goal, float value) {
    const bool rising = goal.from <= goal.to;
    if (goal.wanted) {
        return rising ? value < goal.to : value > goal.to;
    }
    return rising ? value <= goal.from : value >= goal.from;
}

/// The goal as the system sees it for one seeker this tick.
struct Option {
    ecs::Entity entity;
    Goal* goal = nullptr;
    bool open = false; ///< wanted, and its gate lets it be followed
};

struct Context {
    ecs::World* world = nullptr;
    const tag::Tagged* tags = nullptr;
    const app::FieldTable* table = nullptr;
    Acting acting{};
    float tick = 1.0F / 60.0F;
};

/// Updates whether every goal of this seeker is wanted, and lists them.
std::vector<Option> options_of(Context& context, ecs::Entity seeker,
                               const std::vector<ecs::Entity>& goals) {
    std::vector<Option> options;
    for (const ecs::Entity entity : goals) {
        Goal& goal = *context.world->get<Goal>(entity);
        if (goal.seeker != none && context.tags->find(goal.seeker) != seeker) {
            continue;
        }
        if (context.world->has<transform2d::Disabled>(entity)) {
            goal.wanted = false;
            continue;
        }
        if (goal.field == none) {
            goal.wanted = true;
        } else {
            const ecs::Entity source = tagged_or(*context.tags, goal.source, seeker);
            const std::optional<float> value =
                number_of(*context.world, source, context.table, goal.field);
            goal.wanted = value && still_wanted(goal, *value);
        }
        bool open = goal.wanted;
        if (open && goal.gate_field != none) {
            const ecs::Entity gate = tagged_or(*context.tags, goal.gate_source, seeker);
            const std::optional<float> value =
                number_of(*context.world, gate, context.table, goal.gate_field);
            open = value && *value >= goal.gate_min && *value <= goal.gate_max;
        }
        options.push_back({entity, &goal, open});
    }
    return options;
}

/// The goal to follow: the current one unless a more urgent one is open, else the most urgent.
const Option* choice_of(const std::vector<Option>& options, std::uint64_t current) {
    const Option* best = nullptr;
    for (const Option& option : options) {
        if (!option.open) {
            continue;
        }
        const bool better = best == nullptr || option.goal->priority > best->goal->priority;
        const bool kept = best != nullptr && option.goal->priority == best->goal->priority &&
                          option.entity.to_link() == current;
        if (better || kept) {
            best = &option;
        }
    }
    return best;
}

std::optional<transform2d::Position> place_of(Context& context, const Goal& goal,
                                              ecs::Entity seeker) {
    const ecs::Entity place = tagged_or(*context.tags, goal.place, seeker);
    const auto* at = place.is_null() ? nullptr : context.world->get<transform2d::Position>(place);
    return at != nullptr ? std::optional<transform2d::Position>(*at) : std::nullopt;
}

void send(ecs::World& world, ecs::Entity seeker, transform2d::Position to) {
    auto* walker = world.get<nav2d::Walker>(seeker);
    if (walker == nullptr) {
        return;
    }
    const std::optional<grid2d::Layout> layout = grid2d::layout_of(world, walker->grid);
    if (!layout) {
        return;
    }
    const std::int32_t col = std::clamp(layout->col_at(to.x), 0, layout->columns - 1);
    const std::int32_t row = std::clamp(layout->row_at(to.y), 0, layout->rows - 1);
    const bool sent_there = walker->goal_col == col && walker->goal_row == row &&
                            (walker->go || walker->state == walker_going);
    if (!sent_there) {
        walker->goal_col = col;
        walker->goal_row = row;
        walker->go = true;
    }
}

void stop(ecs::World& world, ecs::Entity seeker) {
    if (auto* walker = world.get<nav2d::Walker>(seeker); walker != nullptr) {
        walker->go = false;
        walker->state = idle_state;
    }
}

/// Lets go of the goal followed until now.
void leave(Context& context, Seeker& seeker) {
    auto* goal = context.world->get<Goal>(ecs::Entity::from_link(seeker.goal));
    if (goal != nullptr) {
        goal->followed = false;
        context.acting.hold(goal->hold, false);
    }
    seeker.goal = 0;
    seeker.state = idle_state;
}

void take(Context& context, ecs::Entity entity, Seeker& seeker, const Option& option) {
    if (seeker.goal == 0) {
        context.acting.raise(seeker.busy_action);
    }
    leave(context, seeker);
    seeker.goal = option.entity.to_link();
    seeker.state = on_way;
    seeker.switches += 1U;
    option.goal->followed = true;
    option.goal->times += 1U;
    stop(*context.world, entity);
}

/// Walks towards the goal followed, or acts there once within reach.
void pursue(Context& context, ecs::Entity entity, Seeker& seeker, Goal& goal) {
    const auto* at = context.world->get<transform2d::Position>(entity);
    const std::optional<transform2d::Position> place = place_of(context, goal, entity);
    if (at == nullptr || !place) {
        return;
    }
    const bool near = math::hypot(place->x - at->x, place->y - at->y) <= goal.reach;
    if (!near) {
        if (seeker.state == there) {
            context.acting.hold(goal.hold, false);
            seeker.state = on_way;
        }
        send(*context.world, entity, *place);
        return;
    }
    if (seeker.state != there) {
        stop(*context.world, entity);
        seeker.state = there;
        goal.waited = 0.0F;
        context.acting.raise(goal.press);
    } else if (goal.every > 0.0F) {
        goal.waited += context.tick;
        if (goal.waited >= goal.every) {
            goal.waited = 0.0F;
            context.acting.raise(goal.press);
        }
    }
    context.acting.hold(goal.hold, true);
}

void follow(Context& context, ecs::Entity entity, const std::vector<ecs::Entity>& goals) {
    Seeker& seeker = *context.world->get<Seeker>(entity);
    const std::vector<Option> options = options_of(context, entity, goals);
    const Option* chosen = choice_of(options, seeker.goal);
    if (chosen == nullptr) {
        if (seeker.goal != 0) {
            leave(context, seeker);
            stop(*context.world, entity);
            context.acting.raise(seeker.idle_action);
        }
        return;
    }
    if (chosen->entity.to_link() != seeker.goal) {
        take(context, entity, seeker, *chosen);
    }
    pursue(context, entity, seeker, *chosen->goal);
}

} // namespace

void seek(ecs::World& world) {
    const tag::Tagged tags(world);
    const auto* time = world.resource<app::Time>();
    Context context{&world,
                    &tags,
                    world.resource<app::FieldTable>(),
                    {world.resource<app::Actions>(), world.resource<app::ActionNames>()},
                    time != nullptr ? time->fixed_delta : 1.0F / 60.0F};
    const double tick = time != nullptr ? static_cast<double>(time->fixed_delta) : 1.0 / 60.0;
    const double speed = time != nullptr ? static_cast<double>(std::max(time->speed, 1U)) : 1.0;
    std::vector<ecs::Entity> goals;
    world.each<Goal>([&](ecs::Entity entity, Goal&) { goals.push_back(entity); });
    std::vector<ecs::Entity> seekers;
    world.each<Seeker>([&](ecs::Entity entity, Seeker&) { seekers.push_back(entity); });
    for (const ecs::Entity entity : seekers) {
        if (world.has<transform2d::Disabled>(entity)) {
            continue;
        }
        follow(context, entity, goals);
        Seeker& seeker = *world.get<Seeker>(entity);
        (seeker.goal != 0 ? seeker.busy : seeker.idle) += tick / speed;
    }
}

} // namespace ge::mod::goals
