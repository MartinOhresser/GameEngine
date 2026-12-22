#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/mod/clock/clock.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace ge::mod::clock {

namespace {

void press(ecs::World& world, std::uint32_t action) {
    auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    if (actions != nullptr && names != nullptr && action < names->names.size()) {
        actions->raise(names->names[action]);
    }
}

bool pressed(const ecs::World& world, std::uint32_t action) {
    const auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    return actions != nullptr && names != nullptr && action < names->names.size() &&
           actions->pressed(names->names[action]);
}

/// The speed the actions ask for, within 1 and most: doubled or halved.
std::uint32_t steered(const ecs::World& world, const Clock& clock) {
    const std::uint32_t most = std::max(clock.most, 1U);
    std::uint32_t speed = std::clamp(clock.speed, 1U, most);
    if (pressed(world, clock.faster)) {
        speed = std::min(speed * 2U, most);
    }
    if (pressed(world, clock.slower)) {
        speed = std::max(speed / 2U, 1U);
    }
    return speed;
}

/// Moves a clock on by seconds of simulated time, lived at speed.
void move_on(ecs::World& world, Clock& clock, float seconds) {
    clock.game_seconds += static_cast<double>(seconds);
    clock.real_seconds += static_cast<double>(seconds) / static_cast<double>(clock.speed);
    const double day_length =
        clock.day_seconds > 0.0F ? static_cast<double>(clock.day_seconds) : 1.0;
    const double days =
        clock.game_seconds / day_length + static_cast<double>(clock.start_hour) / 24.0;
    const double whole = std::floor(days);
    clock.hour = static_cast<float>((days - whole) * 24.0);
    const auto day = static_cast<std::uint32_t>(whole);
    if (day == clock.day) {
        return;
    }
    clock.day = day;
    press(world, clock.day_action);
    const std::uint32_t per_season = std::max(clock.days_per_season, 1U);
    const std::uint32_t seasons = std::max(clock.seasons, 1U);
    const std::uint32_t season_count = day / per_season;
    clock.season = season_count % seasons;
    clock.year = season_count / seasons;
    if (day % per_season == 0U) {
        press(world, clock.season_action);
    }
}

} // namespace

void tick(ecs::World& world) {
    auto* time = world.resource<app::Time>();
    const float seconds = time != nullptr ? time->fixed_delta : 1.0F / 60.0F;
    bool first = true;
    world.each<Clock>([&](ecs::Entity, Clock& clock) {
        clock.speed = steered(world, clock);
        if (first && time != nullptr) {
            time->speed = clock.speed;
        }
        first = false;
        move_on(world, clock, seconds);
    });
}

} // namespace ge::mod::clock
