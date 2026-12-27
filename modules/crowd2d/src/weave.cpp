#include "ge/core/math.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/crowd2d/crowd2d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <numbers>
#include <vector>

namespace ge::mod::crowd2d {

namespace {

constexpr std::size_t ways = 16;

/// How good each direction is: below 0 it leads into danger.
using Scores = std::array<float, ways>;

struct Thing {
    ecs::Entity entity;
    float x = 0.0F;
    float y = 0.0F;
    std::uint32_t layer = 0;
};

struct Way {
    float x = 0.0F;
    float y = 0.0F;
};

Way way(std::size_t index) {
    const float angle =
        2.0F * std::numbers::pi_v<float> * static_cast<float>(index) / static_cast<float>(ways);
    return {math::cos(angle), math::sin(angle)};
}

/// Adds to every direction `amount` times how much it leads along (x, y), a length of 1.
void favour(Scores& scores, float x, float y, float amount) {
    for (std::size_t i = 0; i < ways; ++i) {
        const Way to = way(i);
        scores.at(i) += amount * (to.x * x + to.y * y);
    }
}

/// Counts what is near against the directions that lead to it; returns how much threatens.
float shun(Scores& scores, const std::vector<Thing>& things, ecs::Entity self, const Weave& weave,
           const transform2d::Position& at) {
    float danger = 0.0F;
    for (const Thing& thing : things) {
        const float dx = thing.x - at.x;
        const float dy = thing.y - at.y;
        const float distance = math::hypot(dx, dy);
        if ((thing.layer & weave.away) == 0U || thing.entity == self || distance <= 0.0F ||
            distance >= weave.away_reach) {
            continue;
        }
        const float near = 1.0F - distance / weave.away_reach;
        danger += near * near;
        for (std::size_t i = 0; i < ways; ++i) {
            const Way to = way(i);
            const float facing = (to.x * dx + to.y * dy) / distance;
            // Straight at it is bad, straight away from it a little good: going past is free.
            scores.at(i) -= near * near * (facing > 0.0F ? facing : facing * 0.5F);
        }
    }
    return danger;
}

/// The way to the nearest entity of the tag within reach (nothing: 0, 0).
Way nearest(const std::vector<Thing>& goals, const Weave& weave, const transform2d::Position& at) {
    Way best;
    float least = weave.toward_reach;
    for (const Thing& goal : goals) {
        const float dx = goal.x - at.x;
        const float dy = goal.y - at.y;
        const float distance = math::hypot(dx, dy);
        if (goal.layer == weave.toward && distance < least && distance > 0.0F) {
            least = distance;
            best = {dx / distance, dy / distance};
        }
    }
    return best;
}

void go_home(Scores& scores, const ecs::World& world, const tag::Tagged& tagged, const Weave& weave,
             const transform2d::Position& at) {
    const ecs::Entity home = tagged.find(weave.home);
    const auto* place = home.is_null() ? nullptr : world.get<transform2d::Position>(home);
    if (place == nullptr) {
        return;
    }
    const float dx = place->x - at.x;
    const float dy = place->y - at.y;
    const float distance = math::hypot(dx, dy);
    if (distance > weave.leash && distance > 0.0F) {
        favour(scores, dx / distance, dy / distance, 4.0F * (distance / weave.leash - 1.0F) + 1.0F);
    }
}

Way best_of(const Scores& scores) {
    std::size_t best = 0;
    float worst = scores.front();
    for (std::size_t i = 1; i < ways; ++i) {
        best = scores.at(i) > scores.at(best) ? i : best;
        worst = std::min(worst, scores.at(i));
    }
    return scores.at(best) - worst > 1e-5F ? way(best) : Way{};
}

} // namespace

void weave(ecs::World& world) {
    if (world.count<Weave>() == 0U) {
        return;
    }
    std::vector<Thing> things;
    world.each<const collision2d::Collider, const transform2d::Position>(
        [&](ecs::Entity entity, const collision2d::Collider& box,
            const transform2d::Position& position) {
            if (!world.has<transform2d::Disabled>(entity)) {
                things.push_back({entity, position.x, position.y, box.layer});
            }
        });
    std::vector<Thing> goals;
    world.each<const tag::Tag, const transform2d::Position>(
        [&goals](ecs::Entity entity, const tag::Tag& name, const transform2d::Position& position) {
            goals.push_back({entity, position.x, position.y, name.tag});
        });
    const tag::Tagged tagged = tag::tagged(world);
    world.each<Weave, transform2d::Velocity, const transform2d::Position>(
        [&](ecs::Entity entity, Weave& weave, transform2d::Velocity& velocity,
            const transform2d::Position& position) {
            if (world.has<transform2d::Disabled>(entity)) {
                return;
            }
            Scores scores{};
            weave.danger = shun(scores, things, entity, weave, position);
            const Way goal = nearest(goals, weave, position);
            favour(scores, goal.x, goal.y, weave.pull);
            go_home(scores, world, tagged, weave, position);
            const Way to = best_of(scores);
            const float turn = std::clamp(weave.turn, 0.0F, 1.0F);
            velocity.x += (to.x * weave.speed - velocity.x) * turn;
            velocity.y += (to.y * weave.speed - velocity.y) * turn;
        });
}

} // namespace ge::mod::crowd2d
