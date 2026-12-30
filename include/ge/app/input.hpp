#pragma once

#include "ge/core/hash.hpp"
#include "ge/core/state.hpp"

#include <cstddef>
#include <cstdint>
#include <map>
#include <string>
#include <string_view>
#include <vector>

namespace ge::app {

/// What the player is doing right now, as named actions with a value.
///
/// Game logic never reads a keyboard, a mouse or a pad: it reads actions
/// ("move_x", "jump"). A backend (a window, a pad, a touch screen, a script)
/// turns raw input into action values; the same game runs with any of them.
/// A button is 0 or 1, an axis is any value, typically in [-1, 1]. An action
/// nobody has set is 0.
///
/// `App` stores an `Actions` resource and, at the start of every fixed tick,
/// remembers the previous values so `pressed` and `released` know what changed.
class Actions {
public:
    static constexpr std::string_view saved_as = "app.Actions";
    void save(StateWriter& writer) const;
    void load(StateReader& reader);

    /// Sets the value of an action. A name is lower_snake_case by convention.
    void set(std::string_view action, float value);

    /// The current value of the action, 0 if it was never set.
    [[nodiscard]] float value(std::string_view action) const;

    /// True while the value is not 0.
    [[nodiscard]] bool down(std::string_view action) const { return value(action) != 0.0F; }

    /// True during the tick when the action went from 0 to not 0.
    [[nodiscard]] bool pressed(std::string_view action) const;

    /// True during the tick when the action went from not 0 to 0.
    [[nodiscard]] bool released(std::string_view action) const;

    /// Asks for the action to be pressed for one whole tick, starting with the
    /// next one: every system sees it as `pressed` during that tick, whatever
    /// the order the systems run in. A button of an interface raises its action
    /// this way. The action goes back to 0 on the tick after.
    void raise(std::string_view action);

    /// Remembers the current values as the previous ones. `App` calls it once
    /// per fixed tick, before the tick's input is applied.
    void begin_tick();

    /// Presses the raised actions that are due this tick. `App` calls it once
    /// per tick, after the tick's input is applied.
    void apply_raised();

    [[nodiscard]] const std::map<std::string, float, std::less<>>& values() const noexcept {
        return current_;
    }

    void hash(Hasher& hasher) const;

private:
    std::map<std::string, float, std::less<>> current_;
    std::map<std::string, float, std::less<>> previous_;
    std::vector<std::string> queued_; ///< Raised during this tick: pressed on the next.
    std::vector<std::string> lit_;    ///< Pressed during this tick by a `raise`.
};

/// One change of an action, at a fixed tick.
struct InputEvent {
    std::uint64_t tick = 0;
    std::string action;
    float value = 0.0F;
    /// Its tick counts only while the game runs (see `ScriptedInput::add`).
    bool waits = false;
    /// Just added: not yet seen by a tick.
    bool fresh = false;
};

/// A recorded or hand-written input: action changes at given ticks. It is the
/// input backend of tests and scenarios, so a "player" can be replayed exactly.
///
/// `App` applies the events of tick N at the start of tick N (the first tick
/// is tick 0), after `begin_tick`.
class ScriptedInput {
public:
    static constexpr std::string_view saved_as = "app.ScriptedInput";
    void save(StateWriter& writer) const;
    void load(StateReader& reader);

    /// Adds an event. Events may be added in any order; ties keep insertion order. With
    /// `waits`, what the game presses for itself: every tick of a pause (`Time::paused`) puts it
    /// off by one, so that it is not spent where nothing hears it. One asked on the very tick
    /// the pause begins belongs to it (what will close it): it goes through.
    void add(std::uint64_t tick, std::string action, float value, bool waits = false);

    /// Sets, in `actions`, every event of `tick` that was not applied yet. A value other than 0
    /// is held, tick after tick, until an event of the script puts the action back to 0: it
    /// wins over what the player holds (`LiveInput`, set before it), so that "hold this for N
    /// ticks" (a cutscene that walks the hero) lasts N ticks in a window too.
    void apply(std::uint64_t tick, Actions& actions, bool paused = false);

    /// Lets go of what is held with no event to come that puts it back to 0: what a hand held as
    /// the game was saved. What the game holds for a time, and what it will press, stay.
    void let_go();

    [[nodiscard]] std::size_t size() const noexcept { return events_.size(); }

    void hash(Hasher& hasher) const;

private:
    std::vector<InputEvent> events_;
    std::size_t next_ = 0;
    std::map<std::string, float, std::less<>> held_; ///< what the script holds other than 0
};

/// The input of a live backend (a window, a pad): what the player holds right
/// now, as action values. `App` sets these actions at the start of every tick,
/// after `begin_tick` and before the script of `ScriptedInput`, so `pressed`
/// and `released` see a key on the tick it changed, exactly as with a script.
class LiveInput {
public:
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    /// The value the player is giving to this action.
    void set(std::string_view action, float value);

    /// The value of the action, 0 if it was never set.
    [[nodiscard]] float value(std::string_view action) const;

    [[nodiscard]] const std::map<std::string, float, std::less<>>& values() const noexcept {
        return values_;
    }

    /// Adds `amount` to how far the player moved this action since the last tick (the mouse
    /// moved by so many pixels, a finger dragged): a motion, not a value that is held. `App`
    /// gives the whole motion to the next tick only, on top of the action's held value, and the
    /// action is back to its held value on the tick after: every bit of motion reaches exactly
    /// one tick, however many ticks a frame runs (none, one or several).
    void add_motion(std::string_view action, float amount);

    /// The motions gathered since the last tick, to give to this one: the actions that moved and
    /// how much, and the actions that moved on the previous tick only, with 0 (so that they go
    /// back to their held value). Forgets them.
    [[nodiscard]] std::map<std::string, float, std::less<>> take_motions();

    /// Live input is not simulation state: its effect is in `Actions`, which
    /// is hashed, so nothing is added here.
    void hash(Hasher& /*hasher*/) const noexcept {}

private:
    std::map<std::string, float, std::less<>> values_;
    std::map<std::string, float, std::less<>> motions_;
};

} // namespace ge::app
