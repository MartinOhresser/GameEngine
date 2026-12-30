#pragma once

#include "ge/app/input.hpp"
#include "ge/app/settings.hpp"

#include <map>
#include <string>
#include <string_view>
#include <vector>

namespace ge::platform {

/// A raw input change, as a backend reports it: which control, and its value.
///
/// A source is "kind:name" in lower case: "key:space", "key:left",
/// "mouse:left". A button is 0 (up) or 1 (down). "mouse:x" and "mouse:y" are
/// the pointer's position in pixels of the game (not clamped to [-1, 1]). "mouse:dx" and
/// "mouse:dy" are motions: how far the mouse moved, in pixels, also while the pointer is captured
/// (`app::PointerCapture`); "mouse:wheel" is how far its wheel turned (up is positive), and
/// "mouse:wheel_up" and "mouse:wheel_down" how far it turned that way alone (both positive). A
/// motion event says how much was moved since the previous one: the loop adds up those of a frame,
/// and the action they drive gets them as a motion (`app::LiveInput::add_motion`, not clamped).
/// "touch:down", "touch:x" and "touch:y" are the first finger, "touch:down2" and so on the next
/// ones. Kinds: `key`, `mouse`, `touch`, `pad` (any gamepad) and `pad1` to `pad4` (the gamepad of
/// one player): the names of a pad's controls are in pad.hpp ("pad:south", "pad:left_x"). In an
/// input file, a source may also be a chord: sources joined by '+'
/// ("key:left_ctrl+key:f1"), which drives its action with the value of its last part while all
/// the others are held; that last part alone then drives nothing (Ctrl+F1 is not F1 too).
struct RawEvent {
    std::string source;
    float value = 0.0F;
};

/// The latest value of every raw source seen so far.
class RawState {
public:
    void set(std::string_view source, float value);
    /// Adds `amount` to the value of a source (a motion).
    void add(std::string_view source, float amount);
    /// Puts every motion source (`is_motion_source`) back to 0: a new frame starts.
    void clear_motions();
    /// The value of the source, 0 if it was never set.
    [[nodiscard]] float value(std::string_view source) const;

private:
    std::map<std::string, float, std::less<>> values_;
};

/// One line of the input file: this source drives this action, scaled.
struct Binding {
    std::string action;
    std::string source;
    float scale = 1.0F;
};

/// Which raw controls drive which actions: the only place that knows keys.
///
/// An action takes the sum of `scale * value` over its bindings, kept within
/// [-1, 1] (a motion source adds `scale * value` to the action's motion instead, not clamped):
/// "right" with scale 1 and "left" with scale -1 on `move_x` make an axis; two keys bound the same
/// way never go beyond 1. Game logic reads the actions and never learns which backend or which key
/// produced them.
class InputMap {
public:
    void bind(std::string action, std::string source, float scale);

    [[nodiscard]] const std::vector<Binding>& bindings() const noexcept { return bindings_; }

    /// Sets, in `live`, every action that has a binding.
    void apply(const RawState& raw, app::LiveInput& live) const;

private:
    std::vector<Binding> bindings_;
};

/// Whether `source` is a motion: "mouse:dx", "mouse:dy", "mouse:wheel", "mouse:wheel_up",
/// "mouse:wheel_down".
[[nodiscard]] bool is_motion_source(std::string_view source);

/// Whether `source` has the "kind:name" form with a known kind (and, for a pad, a name of
/// `pad_controls`), or is a chord of such sources
/// joined by '+' (none of them a pointer's position).
[[nodiscard]] bool is_valid_source(std::string_view source);

/// Whether a player may choose `source` as the key of a control in an options menu: a key or a
/// button of the mouse; not where the pointer is nor how it moves, nor a finger, a pad or a chord.
[[nodiscard]] bool is_choosable_source(std::string_view source);

/// `base` with the keys the player chose (`app::Settings`, "input." + `app::control_name`): for
/// each control (an action, and the side of the axis for a negative scale) the player chose keys
/// for, its keys and mouse buttons are replaced by the chosen sources (separated by commas,
/// scale 1, or -1 for the negative side); its other sources (pad, touch) stay. A chosen source
/// that is not a valid one is left out.
[[nodiscard]] InputMap rebound(const InputMap& base, const app::Settings& settings);

/// Tells `settings` (`Settings::set_bound`) what drives each control of `map` that has a key or a
/// mouse button: its choosable sources and the wheel of the mouse (which a choice does not
/// replace), in the order of the map, separated by commas.
void publish_controls(const InputMap& map, app::Settings& settings);

/// A problem in an input file: where (`path` inside the document) and why.
struct InputProblem {
    std::string file;
    std::string path;
    std::string message;

    /// "file: path: message".
    [[nodiscard]] std::string to_string() const { return file + ": " + path + ": " + message; }
};

struct InputMapResult {
    InputMap map;
    /// Empty when the file is valid.
    std::vector<InputProblem> problems;

    [[nodiscard]] bool ok() const noexcept { return problems.empty(); }
};

/// Reads the text of an input file (relaxed JSON):
///
///     { "schema_version": 1,
///       "bindings": [ { "action": "move_x", "sources": { "key:right": 1, "key:left": -1 } } ] }
///
/// `file` labels the problems.
[[nodiscard]] InputMapResult parse_input_map(std::string_view text, std::string_view file);

} // namespace ge::platform
