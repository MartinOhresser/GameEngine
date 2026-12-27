#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/flex3d/flex3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"
#include "ge/mod/wind3d/breeze.hpp"

#include <algorithm>
#include <cstdint>
#include <numbers>
#include <utility>
#include <vector>

namespace ge::mod::flex3d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;
constexpr float whole_turn = 2.0F * std::numbers::pi_v<float>;

/// Leans `flex` over by `angle` degrees towards the flat direction `way`.
void lean(transform3d::Flex& flex, Vec3 way, float angle) {
    flex.lean_x += way.z * angle;
    flex.lean_z -= way.x * angle;
}

/// How `sway` stands at `seconds`.
transform3d::Flex swayed(const Sway& sway, Vec3 at, const wind3d::Breeze& breeze, float seconds) {
    transform3d::Flex flex;
    if (breeze.still()) {
        return flex;
    }
    const float wind = breeze.strength(at, seconds);
    // (Each thing in its own time, from where it stands.)
    const float phase = (at.x * 1.37F) + (at.z * 0.71F);
    const float turn = whole_turn * sway.speed * seconds;
    const float along =
        (0.7F * math::sin(turn + phase)) + (0.3F * math::sin((2.3F * turn) + phase));
    const float across = math::sin((0.8F * turn) + (1.7F * phase));
    const float most = std::max(sway.most, 0.0F);
    lean(flex, breeze.towards,
         std::clamp(wind * (sway.give + (sway.flutter * along)), -most, most));
    lean(flex, {-breeze.towards.z, 0.0F, breeze.towards.x},
         std::clamp(wind * sway.flutter * 0.5F * across, -most, most));
    return flex;
}

/// Bounces `flex` as `pop` does `alpha` of a tick after its last one.
void popped(const Pop& pop, float alpha, transform3d::Flex& flex) {
    if (pop.elapsed == none || pop.ticks == 0U) {
        return;
    }
    const float t =
        std::min((static_cast<float>(pop.elapsed) + alpha) / static_cast<float>(pop.ticks), 1.0F);
    const float left = 1.0F - t;
    const float swing = math::sin(whole_turn * pop.swings * t) * left * left;
    // (Never inside out.)
    flex.tall *= std::max(1.0F + (pop.tall * swing), 0.05F);
    flex.wide *= std::max(1.0F + (pop.wide * swing), 0.05F);
    lean(flex, rotate(Quat::euler_degrees(pop.lean_yaw, 0.0F, 0.0F), Vec3{0.0F, 0.0F, -1.0F}),
         pop.lean * swing);
}

} // namespace

void touch(ecs::World& world) {
    const auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    world.each<Pop>([&](ecs::Entity entity, Pop& pop) {
        const bool pressed = actions != nullptr && names != nullptr &&
                             pop.action < names->names.size() &&
                             actions->pressed(names->names[pop.action]);
        if ((pressed || pop.go) && !world.has<transform2d::Disabled>(entity)) {
            pop.elapsed = 0U;
        } else if (pop.elapsed != none) {
            pop.elapsed = pop.elapsed + 1U >= pop.ticks ? none : pop.elapsed + 1U;
        }
        pop.go = false;
    });
}

void bend(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    const float alpha = time != nullptr && time->interpolate ? time->alpha : 0.0F;
    const float seconds =
        time == nullptr ? 0.0F : (static_cast<float>(time->tick) + alpha) * time->fixed_delta;
    const wind3d::Breeze breeze = wind3d::breeze_of(world);
    std::vector<std::pair<ecs::Entity, transform3d::Flex>> missing;
    const auto give = [&](ecs::Entity entity, const transform3d::Flex& made) {
        if (auto* flex = world.get<transform3d::Flex>(entity); flex != nullptr) {
            *flex = made;
        } else {
            missing.emplace_back(entity, made);
        }
    };
    world.each<const Sway>([&](ecs::Entity entity, const Sway& sway) {
        const auto* position = world.get<transform3d::Position>(entity);
        const Vec3 at = position == nullptr ? Vec3{} : transform3d::vec(*position);
        transform3d::Flex flex = swayed(sway, at, breeze, seconds);
        if (const auto* pop = world.get<Pop>(entity); pop != nullptr) {
            popped(*pop, alpha, flex);
        }
        give(entity, flex);
    });
    world.each<const Pop>([&](ecs::Entity entity, const Pop& pop) {
        if (world.has<Sway>(entity)) {
            return; // done with its sway
        }
        transform3d::Flex flex;
        popped(pop, alpha, flex);
        give(entity, flex);
    });
    for (const auto& [entity, flex] : missing) {
        static_cast<void>(world.insert(entity, flex));
    }
}

} // namespace ge::mod::flex3d
