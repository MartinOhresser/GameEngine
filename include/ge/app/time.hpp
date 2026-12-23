#pragma once

#include "ge/core/hash.hpp"
#include "ge/core/state.hpp"

#include <cstdint>
#include <string_view>

namespace ge::app {

/// Clock state, stored in the world as a resource by `App`.
///
/// Gameplay reads `fixed_delta` and `tick`, which are the same on every run.
/// `frame_delta` and `alpha` depend on the real clock: they are for
/// presentation (smooth movement, animation) and must not influence the
/// simulation.
struct Time {
    static constexpr std::string_view saved_as = "app.Time";
    void save(StateWriter& writer) const;
    void load(StateReader& reader);

    /// Fixed ticks completed so far.
    std::uint64_t tick = 0;
    /// Fixed ticks per second. Change it with `App::set_tick_rate`.
    std::uint32_t tick_rate = 60;
    /// Seconds simulated by one fixed tick.
    float fixed_delta = 1.0F / 60.0F;
    /// Real seconds that passed since the previous frame.
    float frame_delta = 0.0F;
    /// How far the next tick is, in [0, 1): for interpolating what is drawn.
    float alpha = 0.0F;
    /// Set by a host that draws in real time (`platform::run_loop`): the drawing then places
    /// things between the last two ticks by `alpha`, so that they move smoothly on any screen.
    /// Off in tests and scenarios, which see exactly the last tick.
    bool interpolate = false;
    /// The game is paused: the `FixedUpdate` systems do not run, except those added with
    /// `Order::while_paused` (a pause menu, a change of scene). Ticks still count. Set by the
    /// game (module `pause`); the other stages run as usual, so what is drawn stays on screen.
    bool paused = false;
    /// How many times faster than real time the game runs (1: as it is, 8: eight ticks for
    /// the real time of one). Set by the game (module `clock`); a host that draws in real
    /// time (`App::advance`) runs that many more ticks a frame. A tick stays a tick: the
    /// simulation, and scenarios, which go tick by tick, are the same at any speed.
    std::uint32_t speed = 1;

    /// Hashes only what the simulation depends on: `frame_delta`, `alpha` and
    /// `interpolate` follow the real clock or the host, so they are left out.
    void hash(Hasher& hasher) const {
        hasher.add(tick);
        hasher.add(tick_rate);
        hasher.add(fixed_delta);
        hasher.add(paused);
        hasher.add(speed);
    }
};

} // namespace ge::app
