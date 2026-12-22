#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/random.hpp"
#include "ge/mod/reaction/reaction.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cstdint>

namespace ge::mod::reaction {

namespace {

constexpr std::uint32_t idle = 0;
constexpr std::uint32_t waiting = 1;
constexpr std::uint32_t open = 2;

/// What the system works with.
struct Tools {
    app::Actions* actions = nullptr;
    const app::ActionNames* names = nullptr;
    Random* random = nullptr;
    float step = 0.0F; ///< Seconds of a tick.

    [[nodiscard]] bool pressed(std::uint32_t action) const {
        return action < names->names.size() && actions->pressed(names->names[action]);
    }

    void raise(std::uint32_t action) const {
        if (action < names->names.size()) {
            actions->raise(names->names[action]);
        }
    }
};

/// Chooses how much of the wait will be left when the next false cue comes: somewhere in the
/// middle of what remains, so that none comes at once or together with the real one.
void place_feint(Cue& cue, Random& random) {
    cue.feint_at = cue.left * (0.25F + (0.55F * random.unit_float()));
}

/// Starts to wait, for a time drawn anew.
void begin(Cue& cue, const Tools& tools) {
    const float low = std::max(cue.wait_min, 0.0F);
    const float high = std::max(cue.wait_max, low);
    cue.state = waiting;
    cue.open = 0.0F;
    cue.left = low + ((high - low) * tools.random->unit_float());
    cue.feints_left = cue.feints == 0U ? 0U : tools.random->below(cue.feints + 1U);
    if (cue.feints_left > 0U) {
        place_feint(cue, *tools.random);
    }
}

void stand(Cue& cue) {
    cue.state = idle;
    cue.left = 0.0F;
    cue.open = 0.0F;
    cue.feints_left = 0U;
}

/// One tick of a wait: pressed too soon, a false cue, or the cue itself.
void wait_on(Cue& cue, const Tools& tools) {
    if (tools.pressed(cue.press)) {
        cue.early += 1U;
        tools.raise(cue.early_action);
        if (cue.early_ends) {
            stand(cue);
        } else {
            begin(cue, tools);
        }
        return;
    }
    if (cue.pace <= 0.0F) {
        return;
    }
    cue.left -= tools.step * cue.pace;
    if (cue.left <= 0.0F) {
        cue.left = 0.0F;
        cue.state = open;
        cue.open = 1.0F;
        tools.raise(cue.cue_action);
        return;
    }
    if (cue.feints_left > 0U && cue.left <= cue.feint_at) {
        cue.feints_left -= 1U;
        tools.raise(cue.feint_action);
        place_feint(cue, *tools.random);
    }
}

/// One tick of an open cue: answered, or closing.
void answer(Cue& cue, const Tools& tools) {
    if (tools.pressed(cue.press)) {
        const float sharp = cue.open;
        stand(cue);
        cue.sharp = sharp;
        cue.hits += 1U;
        tools.raise(cue.hit_action);
        return;
    }
    cue.open -= cue.window > 0.0F ? tools.step / cue.window : 1.0F;
    if (cue.open > 0.0F) {
        return;
    }
    cue.misses += 1U;
    tools.raise(cue.late_action);
    if (cue.again) {
        begin(cue, tools);
    } else {
        stand(cue);
    }
}

} // namespace

void wait(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    const Tools tools{world.resource<app::Actions>(), world.resource<app::ActionNames>(),
                      world.resource<Random>(), time == nullptr ? 0.0F : time->fixed_delta};
    if (tools.actions == nullptr || tools.names == nullptr || tools.random == nullptr) {
        return;
    }
    world.each<Cue>([&](ecs::Entity entity, Cue& cue) {
        if (world.has<transform2d::Disabled>(entity)) {
            return;
        }
        if (tools.pressed(cue.stop)) {
            stand(cue);
        } else if (tools.pressed(cue.start)) {
            begin(cue, tools);
        } else if (cue.state == waiting) {
            wait_on(cue, tools);
        } else if (cue.state == open) {
            answer(cue, tools);
        }
    });
}

} // namespace ge::mod::reaction
