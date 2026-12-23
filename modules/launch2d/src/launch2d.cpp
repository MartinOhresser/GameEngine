#include "ge/app/input.hpp"
#include "ge/app/render.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/state.hpp"
#include "ge/mod/area2d/area2d.gen.hpp"
#include "ge/mod/area2d/zone.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/gravity2d/fall.hpp"
#include "ge/mod/gravity2d/gravity2d.gen.hpp"
#include "ge/mod/gravity2d/orbits.hpp"
#include "ge/mod/launch2d/launch2d.gen.hpp"
#include "ge/mod/sprite2d/layered.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform2d/world_speed.hpp"

#include "flight.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <utility>
#include <vector>

namespace ge::mod::launch2d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;
constexpr float touches = 3.0F; ///< A body placed this near a surface rests on it.

float step_of(ecs::World& world) {
    return world.resource<app::Time>()->fixed_delta * transform2d::world_speed(world);
}

void raise(ecs::World& world, std::uint32_t action) {
    const auto* names = world.resource<app::ActionNames>();
    auto* actions = world.resource<app::Actions>();
    if (names != nullptr && actions != nullptr && action < names->names.size()) {
        actions->raise(names->names[action]);
    }
}

bool pressed(const ecs::World& world, std::uint32_t action) {
    const auto* names = world.resource<app::ActionNames>();
    const auto* actions = world.resource<app::Actions>();
    return names != nullptr && actions != nullptr && action < names->names.size() &&
           actions->pressed(names->names[action]);
}

/// Puts a body at rest where it is, on an entity (or on nothing).
void rest(const ecs::World& world, Thrown& thrown, const transform2d::Position& at,
          ecs::Entity on) {
    const auto* under = on.is_null() ? nullptr : world.get<transform2d::Position>(on);
    thrown.resting = true;
    thrown.settled = true;
    thrown.on = under == nullptr ? 0U : on.to_link();
    thrown.rest_x = under == nullptr ? at.x : at.x - under->x;
    thrown.rest_y = under == nullptr ? at.y : at.y - under->y;
}

/// Where a body at rest is now: carried by what it rests on.
transform2d::Position resting_place(const ecs::World& world, const Thrown& thrown) {
    const auto* under = thrown.on == 0U
                            ? nullptr
                            : world.get<transform2d::Position>(ecs::Entity::from_link(thrown.on));
    if (under == nullptr) {
        return transform2d::Position{thrown.rest_x, thrown.rest_y};
    }
    return transform2d::Position{under->x + thrown.rest_x, under->y + thrown.rest_y};
}

/// The first tick of a body made at rest: it rests on the shape it was put against, if any.
void settle(const ecs::World& world, Thrown& thrown, const std::vector<Obstacle>& obstacles,
            transform2d::Position& at) {
    for (const Obstacle& obstacle : obstacles) {
        if ((obstacle.shape.layer & thrown.lands_on) == 0U) {
            continue;
        }
        const Gap gap = gap_to(obstacle, at.x, at.y);
        const float off = gap.distance - thrown.radius;
        if (std::abs(off) <= touches) {
            at.x -= gap.out_x * off;
            at.y -= gap.out_y * off;
            rest(world, thrown, at, obstacle.entity);
            return;
        }
    }
    rest(world, thrown, at, ecs::Entity{});
}

/// One tick of a caught body: it glides to the middle of what caught it.
void glide(const ecs::World& world, const Thrown& thrown, transform2d::Position& at) {
    const auto* to = world.get<transform2d::Position>(ecs::Entity::from_link(thrown.on));
    if (to != nullptr) {
        at.x += (to->x - at.x) * std::clamp(thrown.share, 0.0F, 1.0F);
        at.y += (to->y - at.y) * std::clamp(thrown.share, 0.0F, 1.0F);
    }
}

void lose(ecs::World& world, Thrown& thrown, transform2d::Velocity& velocity) {
    thrown.away = true;
    thrown.wait = thrown.back_ticks;
    thrown.losses += 1U;
    velocity = transform2d::Velocity{};
    raise(world, thrown.lost_action);
}

/// One tick of a body in flight.
void fly(ecs::World& world, Thrown& thrown, const std::vector<Obstacle>& obstacles, float step,
         transform2d::Position& at, transform2d::Velocity& velocity) {
    thrown.flown += step;
    ecs::Entity by;
    const Met met = meet(thrown, obstacles, at, velocity, by);
    if (met == Met::landed) {
        rest(world, thrown, at, by);
        thrown.landings += 1U;
        raise(world, thrown.landed_action);
        return;
    }
    if (met == Met::caught) {
        thrown.caught = true;
        thrown.on = by.to_link();
        velocity = transform2d::Velocity{};
        raise(world, thrown.caught_action);
        return;
    }
    if (met == Met::bounced) {
        thrown.bounces += 1U;
        raise(world, thrown.bounced_action);
    }
    if (met == Met::lost || (thrown.flight_max > 0.0F && thrown.flown >= thrown.flight_max)) {
        lose(world, thrown, velocity);
    }
}

/// One tick of a body that is not in flight: held where it rests, or on its way back there.
void stay(const ecs::World& world, Thrown& thrown, transform2d::Position& at) {
    if (thrown.away) {
        thrown.wait -= std::min(thrown.wait, 1U);
        if (thrown.wait > 0U) {
            return;
        }
        thrown.away = false;
        thrown.resting = true;
    }
    at = resting_place(world, thrown);
}

/// What a Forecast works out: where the body would be after each tick, and how it ends.
struct Path {
    std::vector<transform2d::Position> points;
    bool stops = false;
};

/// The zones that push a body of this layer.
std::vector<area2d::Zone> winds_for(ecs::World& world, ecs::Entity body) {
    std::vector<area2d::Zone> winds;
    const auto* collider = world.get<collision2d::Collider>(body);
    if (collider == nullptr) {
        return winds;
    }
    const std::uint32_t layer = collider->layer;
    world.each<area2d::Area, const transform2d::Position>(
        [&](ecs::Entity entity, area2d::Area& area, const transform2d::Position& at) {
            if ((area.layers & layer) == 0U || (area.push_x == 0.0F && area.push_y == 0.0F)) {
                return;
            }
            if (std::optional<area2d::Zone> zone = area2d::zone_of(world, entity, area, at)) {
                winds.push_back(std::move(*zone));
            }
        });
    return winds;
}

/// The flight the body would make if it were thrown now, step by step as the systems of a tick
/// make it: what goes round moves, gravity pulls, the body moves, the zones push, then it meets
/// what is in its way.
Path foreseen(ecs::World& world, ecs::Entity body, const Thrown& thrown, std::uint32_t ticks) {
    Path path;
    const auto* from = world.get<transform2d::Position>(body);
    std::vector<Obstacle> obstacles = obstacles_of(world);
    if (from == nullptr || !can_leave(thrown, obstacles, from->x, from->y)) {
        return path;
    }
    const float step = step_of(world);
    const float tick = area2d::tick_of(world);
    const auto* gravity = world.get<gravity2d::Gravity>(body);
    gravity2d::Orbits orbits(world);
    std::vector<gravity2d::WellAt> wells = gravity2d::wells_of(world);
    const std::vector<area2d::Zone> winds = winds_for(world, body);
    transform2d::Position at = *from;
    transform2d::Velocity velocity{thrown.dir_x * thrown.speed * thrown.power,
                                   thrown.dir_y * thrown.speed * thrown.power};
    path.points.reserve(ticks);
    for (std::uint32_t i = 0; i < ticks && !path.stops; i += 1U) {
        orbits.advance(step);
        gravity2d::follow_orbits(wells, orbits);
        follow_orbits(obstacles, orbits);
        if (i > 0U && gravity != nullptr) { // (the throw sets the speed of the first tick)
            static_cast<void>(gravity2d::fall(*gravity, wells, at.x, at.y, step, velocity));
        }
        at.x += velocity.x * step;
        at.y += velocity.y * step;
        for (const area2d::Zone& wind : winds) {
            if (wind.holds(body, at)) {
                area2d::push(*wind.area, tick, velocity);
            }
        }
        ecs::Entity by;
        const Met met = meet(thrown, obstacles, at, velocity, by);
        path.points.push_back(at);
        path.stops = met != Met::nothing && met != Met::bounced;
    }
    return path;
}

/// The last flight of every Trace: presentation, so no part of the fingerprint.
struct Flights {
    static constexpr AfterLoad after_load = AfterLoad::Remade;

    struct Flight {
        ecs::Entity entity;
        std::uint32_t throws = 0;
        std::uint32_t tick = 0;
        std::vector<transform2d::Position> points;
    };
    std::vector<Flight> flights;

    Flight& of(ecs::Entity entity) {
        const auto found = std::ranges::find_if(
            flights, [entity](const Flight& flight) { return flight.entity == entity; });
        if (found != flights.end()) {
            return *found;
        }
        flights.push_back(Flight{entity, 0U, 0U, {}});
        return flights.back();
    }

    void hash(Hasher& /*hasher*/) const noexcept {}
};

/// The look of the dots of a path.
struct Look {
    std::uint32_t atlas = none;
    std::uint32_t frame = 0;
    std::int32_t layer = 0;
    bool additive = false;
};

void dot(sprite2d::LayeredDraws& draws, const Look& look, const transform2d::Position& at,
         float size, std::uint32_t color) {
    app::DrawCommand command;
    command.x = at.x;
    command.y = at.y;
    if (look.atlas == none) {
        command.what = "glow";
        command.size = size / 2.0F;
    } else {
        command.what = "sprite";
        command.atlas = static_cast<int>(look.atlas);
        command.frame = look.frame;
        command.width = size;
        command.height = size;
    }
    command.color = color;
    command.lit = false;
    command.blend = look.additive ? app::Blend::Add : app::Blend::Alpha;
    draws.add(look.layer, command);
}

/// A colour with a share of its alpha.
std::uint32_t faded(std::uint32_t color, float share) {
    const float alpha = static_cast<float>(color & 0xFFU) * std::clamp(share, 0.0F, 1.0F);
    return (color & 0xFFFFFF00U) | static_cast<std::uint32_t>(alpha);
}

bool in_flight(const Thrown& thrown) {
    return !thrown.resting && !thrown.away && !thrown.caught;
}

bool foretells(const ecs::World& world, ecs::Entity entity, const Forecast& forecast,
               const Thrown& thrown) {
    return forecast.shown && thrown.resting && !world.has<transform2d::Disabled>(entity);
}

void draw_forecast(ecs::World& world, sprite2d::LayeredDraws& draws, ecs::Entity entity,
                   const Forecast& forecast, const Thrown& thrown) {
    if (world.has<transform2d::Hidden>(entity) || !foretells(world, entity, forecast, thrown)) {
        return;
    }
    const Path path = foreseen(world, entity, thrown, forecast.ticks);
    const Look look{forecast.atlas, forecast.frame, forecast.layer, forecast.additive};
    const std::uint32_t every = std::max(forecast.every, 1U);
    for (std::size_t i = every - 1U; i < path.points.size(); i += every) {
        const float share = static_cast<float>(i + 1U) / static_cast<float>(forecast.ticks);
        dot(draws, look, path.points[i],
            forecast.size + (forecast.end_size - forecast.size) * share,
            faded(forecast.color, 1.0F + (forecast.end_alpha - 1.0F) * share));
    }
}

std::vector<ecs::Entity> forecasts_of(ecs::World& world) {
    std::vector<ecs::Entity> bodies;
    world.each<const Forecast, const Thrown>(
        [&bodies](ecs::Entity entity, const Forecast& /*forecast*/, const Thrown& /*thrown*/) {
            bodies.push_back(entity);
        });
    return bodies;
}

} // namespace

void launch(ecs::World& world) {
    const std::vector<Obstacle> obstacles = obstacles_of(world);
    world.each<Thrown, transform2d::Velocity, const transform2d::Position>(
        [&](ecs::Entity entity, Thrown& thrown, transform2d::Velocity& velocity,
            const transform2d::Position& at) {
            if (in_flight(thrown)) {
                return;
            }
            velocity = transform2d::Velocity{};
            if (!thrown.resting || !thrown.settled || world.has<transform2d::Disabled>(entity) ||
                !pressed(world, thrown.action) || !can_leave(thrown, obstacles, at.x, at.y)) {
                return;
            }
            velocity.x = thrown.dir_x * thrown.speed * thrown.power;
            velocity.y = thrown.dir_y * thrown.speed * thrown.power;
            thrown.resting = false;
            thrown.flown = 0.0F;
            thrown.throws += 1U;
            raise(world, thrown.thrown_action);
        });
}

void land(ecs::World& world) {
    const std::vector<Obstacle> obstacles = obstacles_of(world);
    const float step = step_of(world);
    world.each<Thrown, transform2d::Position, transform2d::Velocity>(
        [&](ecs::Entity, Thrown& thrown, transform2d::Position& at,
            transform2d::Velocity& velocity) {
            if (!thrown.settled && thrown.resting) {
                settle(world, thrown, obstacles, at);
            } else if (!thrown.settled) { // made in flight: back here if it is lost
                rest(world, thrown, at, ecs::Entity{});
                thrown.resting = false;
            }
            if (thrown.caught) {
                glide(world, thrown, at);
            } else if (in_flight(thrown)) {
                fly(world, thrown, obstacles, step, at, velocity);
            } else {
                stay(world, thrown, at);
            }
        });
}

void foresee(ecs::World& world) {
    for (const ecs::Entity entity : forecasts_of(world)) {
        auto& forecast = *world.get<Forecast>(entity);
        const auto& thrown = *world.get<Thrown>(entity);
        const Path path = foretells(world, entity, forecast, thrown)
                              ? foreseen(world, entity, thrown, forecast.ticks)
                              : Path{};
        forecast.ahead = static_cast<std::uint32_t>(path.points.size());
        forecast.stops = path.stops;
        if (!path.points.empty()) {
            forecast.end_x = path.points.back().x;
            forecast.end_y = path.points.back().y;
        }
    }
}

void trace(ecs::World& world) {
    if (world.resource<Flights>() == nullptr) {
        world.insert_resource(Flights{});
    }
    auto& kept = *world.resource<Flights>();
    std::erase_if(kept.flights, [&world](const Flights::Flight& flight) {
        return !world.is_alive(flight.entity);
    });
    world.each<const Trace, const Thrown, const transform2d::Position>(
        [&kept](ecs::Entity entity, const Trace& traced, const Thrown& thrown,
                const transform2d::Position& at) {
            if (!in_flight(thrown)) {
                return;
            }
            Flights::Flight& flight = kept.of(entity);
            if (flight.throws != thrown.throws) {
                flight.throws = thrown.throws;
                flight.tick = 0U;
                flight.points.clear();
            }
            flight.tick += 1U;
            if (flight.tick % std::max(traced.every, 1U) == 0U &&
                flight.points.size() < traced.max) {
                flight.points.push_back(at);
            }
        });
}

void draw(ecs::World& world) {
    auto& draws = sprite2d::layered_draws(world);
    if (auto* kept = world.resource<Flights>(); kept != nullptr) {
        world.each<const Trace, const Thrown>(
            [&](ecs::Entity entity, const Trace& traced, const Thrown& thrown) {
                if (world.has<transform2d::Hidden>(entity) || thrown.caught || in_flight(thrown)) {
                    return;
                }
                const Look look{traced.atlas, traced.frame, traced.layer, traced.additive};
                for (const transform2d::Position& at : kept->of(entity).points) {
                    dot(draws, look, at, traced.size, traced.color);
                }
            });
    }
    for (const ecs::Entity entity : forecasts_of(world)) {
        draw_forecast(world, draws, entity, *world.get<Forecast>(entity),
                      *world.get<Thrown>(entity));
    }
}

} // namespace ge::mod::launch2d
