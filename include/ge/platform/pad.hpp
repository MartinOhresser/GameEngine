#pragma once

#include "ge/platform/input_map.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <map>
#include <optional>
#include <span>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::platform {

/// How many pads are followed at once.
inline constexpr std::size_t max_pads = 4;

/// The names a pad's sources may have after "pad:" (or "pad1:" to "pad4:").
///
/// Buttons, 0 or 1, named by their place so that they mean the same on every pad: `south` (A on an
/// Xbox pad, the cross on a PlayStation one), `east`, `west`, `north`, `back`, `start`, `guide`,
/// `left_shoulder`, `right_shoulder`, `left_stick` and `right_stick` (the stick pushed in),
/// `dpad_up`, `dpad_down`, `dpad_left`, `dpad_right`, `left_paddle1`... `touchpad`, `misc1`.
/// Axes: `left_x`, `left_y`, `right_x`, `right_y` from -1 to 1 (y grows downwards), and
/// `left_trigger`, `right_trigger` from 0 to 1. A stick as a cross: `left_stick_up`,
/// `left_stick_down`, `left_stick_left`, `left_stick_right` (and `right_stick_...`), 0 or 1, one
/// at a time: for a menu or a board, where a push is one step.
[[nodiscard]] std::span<const std::string_view> pad_controls();

/// Whether `kind` is "pad" (any pad) or "pad1" to "pad4" (the pad of one player).
[[nodiscard]] bool is_pad_kind(std::string_view kind);

/// The axes of a pad as the machine reports them: sticks from -1 to 1, triggers from 0 to 1.
struct PadAxes {
    float left_x = 0.0F;
    float left_y = 0.0F;
    float right_x = 0.0F;
    float right_y = 0.0F;
    float left_trigger = 0.0F;
    float right_trigger = 0.0F;
};

/// A stick without its dead zone: 0 while it is near its centre (a stick at rest is never quite
/// at 0), then growing from 0 to 1 at the edge, in the direction it is pushed.
[[nodiscard]] std::pair<float, float> past_dead_zone(float x, float y);

/// Turns what the pads of a machine report into raw events, whatever library reads them.
///
/// Each pad takes the first free number, from 1, and keeps it until it is unplugged. A change on
/// pad 2 gives "pad2:south", and "pad:south" for the games that take any pad: a button is down
/// while one pad holds it, an axis is the one pushed the furthest. Only changes are reported, and
/// an unplugged pad lets everything go.
class Pads {
public:
    /// A pad arrives, known by the machine as `id`. False when all the numbers are taken.
    bool plug(std::uint32_t id);
    /// A pad leaves: everything it held is released.
    void unplug(std::uint32_t id, std::vector<RawEvent>& events);
    /// A button of a pad changes; `name` is one of `pad_controls`.
    void button(std::uint32_t id, std::string_view name, bool down, std::vector<RawEvent>& events);
    /// Where the sticks and triggers of a pad are now. Call it once a frame, with the last state.
    void axes(std::uint32_t id, const PadAxes& state, std::vector<RawEvent>& events);

private:
    enum class Direction : std::uint8_t { None, Up, Down, Left, Right };
    struct Pad {
        std::optional<std::uint32_t> id;
        std::map<std::string, float, std::less<>> values;
        Direction left = Direction::None;
        Direction right = Direction::None;
    };

    /// The number of the pad from 0, or `max_pads` when it is not followed.
    [[nodiscard]] std::size_t slot_of(std::uint32_t id) const;
    void set(std::size_t slot, std::string_view name, float value, std::vector<RawEvent>& events);
    void stick(std::size_t slot, bool left, float x, float y, std::vector<RawEvent>& events);
    [[nodiscard]] static Direction direction_of(float x, float y, Direction before);

    std::array<Pad, max_pads> pads_;
    /// The values of "pad:": the pads together.
    std::map<std::string, float, std::less<>> any_;
};

} // namespace ge::platform
