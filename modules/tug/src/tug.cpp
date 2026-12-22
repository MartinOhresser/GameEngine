#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/random.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/tug/tug.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <optional>

namespace ge::mod::tug {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

/// What the system works with.
struct Tools {
    app::Actions* actions = nullptr;
    const app::ActionNames* names = nullptr;
    Random* random = nullptr;
    float step = 0.0F; ///< Seconds of a tick.

    [[nodiscard]] bool pressed(std::uint32_t action) const {
        return action < names->names.size() && actions->pressed(names->names[action]);
    }

    [[nodiscard]] float value(std::uint32_t action) const {
        return action < names->names.size() ? actions->value(names->names[action]) : 0.0F;
    }

    void raise(std::uint32_t action) const {
        if (action < names->names.size()) {
            actions->raise(names->names[action]);
        }
    }
};

/// The entity that `holder` points to with its field number `field`.
ecs::Entity linked(const ecs::World& world, ecs::Entity holder, std::uint32_t field) {
    const auto* table = world.resource<app::FieldTable>();
    if (table == nullptr || field >= table->entries.size() || !world.is_alive(holder)) {
        return ecs::Entity{};
    }
    const app::FieldEntry& entry = table->entries[field];
    if (entry.component == nullptr || entry.component->read == nullptr) {
        return ecs::Entity{};
    }
    const auto value = entry.component->read(world, holder, entry.field);
    return value ? ecs::Entity::from_link(app::scalar_as<std::uint64_t>(*value)) : ecs::Entity{};
}

/// How the other side of `tug` pulls: a Rival's defaults when it has none.
Rival rival_of(ecs::World& world, ecs::Entity self, const Tug& tug) {
    ecs::Entity entity = tug.rival == none ? self : tag::find(world, tug.rival);
    if (tug.link != none) {
        entity = linked(world, entity, tug.link);
    }
    const auto* rival =
        entity.is_null() || !world.is_alive(entity) ? nullptr : world.get<Rival>(entity);
    return rival == nullptr ? Rival{} : *rival;
}

float between(float low, float high, Random& random) {
    return low + ((std::max(high, low) - low) * random.unit_float());
}

/// `from` moved towards `to` by `most` at the most.
float approach(float from, float to, float most) {
    return from + std::clamp(to - from, -most, most);
}

/// What is left of the rival's force: 1 when fresh, worn when worn out.
float freshness(const Tug& tug, const Rival& rival) {
    return 1.0F - (tug.tired * (1.0F - std::clamp(rival.worn, 0.0F, 1.0F)));
}

/// Turns the rival from calm to surging or back, and sends the band to a new place.
void turn(Tug& tug, const Rival& rival, const Tools& tools, bool surging) {
    tug.surging = surging;
    tug.timer =
        surging ? between(rival.surge_min, rival.surge_max, *tools.random) * freshness(tug, rival)
                : between(rival.calm_min, rival.calm_max, *tools.random);
    const float half = std::clamp(tug.width, 0.0F, 1.0F) / 2.0F;
    const float side = (tools.random->unit_float() * 2.0F) - 1.0F;
    tug.goal = std::clamp(0.5F + (rival.wander * side), half, 1.0F - half);
    if (surging) {
        tools.raise(tug.surge_action);
    }
}

void set_edges(Tug& tug) {
    const float half = std::clamp(tug.width, 0.0F, 1.0F) / 2.0F;
    tug.low = std::max(tug.center - half, 0.0F);
    tug.high = std::min(tug.center + half, 1.0F);
    tug.inside = tug.tension >= tug.low && tug.tension <= tug.high;
}

void begin(Tug& tug, const Rival& rival, const Tools& tools) {
    tug.on = true;
    tug.progress = 0.0F;
    tug.strain = 0.0F;
    tug.slack = 0.0F;
    tug.tired = 0.0F;
    tug.center = 0.5F;
    tug.tension = 0.5F;
    turn(tug, rival, tools, false);
    set_edges(tug);
}

void end(Tug& tug) {
    tug.on = false;
    tug.tension = 0.0F;
    tug.inside = false;
    tug.surging = false;
}

/// Moves the tension and the band by one tick.
void pull(Tug& tug, const Rival& rival, const Tools& tools) {
    const float fresh = freshness(tug, rival);
    tug.timer -= tools.step;
    if (tug.timer <= 0.0F) {
        turn(tug, rival, tools, !tug.surging);
    }
    const float pulled = std::clamp(tools.value(tug.pull), 0.0F, 1.0F);
    float rate = (tug.tighten * pulled) - (tug.slacken * (1.0F - pulled));
    if (tug.surging) {
        rate += rival.strength * tug.effort * fresh;
    }
    tug.tension = std::clamp(tug.tension + (rate * tools.step), 0.0F, 1.0F);
    tug.center = approach(tug.center, tug.goal, std::max(rival.pace, 0.0F) * fresh * tools.step);
    set_edges(tug);
}

/// What the tension of this tick wins, loses and wears.
void weigh(Tug& tug, const Rival& rival, const Tools& tools) {
    const bool above = tug.tension > tug.high;
    if (tug.inside) {
        tug.progress += tug.gain * (tug.surging ? rival.yield : 1.0F) * tools.step;
        tug.tired += rival.stamina > 0.0F ? tools.step / rival.stamina : 0.0F;
        tug.tired = std::min(tug.tired, 1.0F);
    } else if (!above) {
        tug.progress = std::max(tug.progress - (tug.loss * tools.step), 0.0F);
    }
    tug.slack = tug.inside || above ? 0.0F : tug.slack + tools.step;
    if (above) {
        // From a third of the wear at the edge of the band to all of it at the top.
        const float room = std::max(1.0F - tug.high, 0.001F);
        const float over = (tug.tension - tug.high) / room;
        tug.strain += tug.wear * ((1.0F + (2.0F * over)) / 3.0F) * tools.step;
    } else {
        tug.strain = std::max(tug.strain - (tug.ease * tools.step), 0.0F);
    }
}

/// Ends a Tug that is won or lost.
void judge(Tug& tug, const Tools& tools) {
    if (tug.strain >= 1.0F) {
        tug.strain = 1.0F;
        tug.breaks += 1U;
        tools.raise(tug.broken_action);
    } else if (tug.progress >= 1.0F) {
        tug.progress = 1.0F;
        tug.wins += 1U;
        tools.raise(tug.won_action);
    } else if (tug.slack_time > 0.0F && tug.slack >= tug.slack_time) {
        tug.slips += 1U;
        tools.raise(tug.slipped_action);
    } else {
        return;
    }
    end(tug);
}

} // namespace

void strive(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    const Tools tools{world.resource<app::Actions>(), world.resource<app::ActionNames>(),
                      world.resource<Random>(), time == nullptr ? 0.0F : time->fixed_delta};
    if (tools.actions == nullptr || tools.names == nullptr || tools.random == nullptr) {
        return;
    }
    world.each<Tug>([&](ecs::Entity entity, Tug& tug) {
        if (world.has<transform2d::Disabled>(entity)) {
            return;
        }
        if (tools.pressed(tug.stop)) {
            end(tug);
            return;
        }
        if (tools.pressed(tug.start)) {
            begin(tug, rival_of(world, entity, tug), tools);
            return;
        }
        if (!tug.on) {
            return;
        }
        const Rival rival = rival_of(world, entity, tug);
        pull(tug, rival, tools);
        weigh(tug, rival, tools);
        judge(tug, tools);
    });
}

} // namespace ge::mod::tug
