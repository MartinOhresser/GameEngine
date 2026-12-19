#include "ge/platform/pad.hpp"

#include <algorithm>
#include <cmath>
#include <iterator>

namespace ge::platform {

namespace {

constexpr std::array<std::string_view, 35> controls = {"south",
                                                       "east",
                                                       "west",
                                                       "north",
                                                       "back",
                                                       "guide",
                                                       "start",
                                                       "left_stick",
                                                       "right_stick",
                                                       "left_shoulder",
                                                       "right_shoulder",
                                                       "dpad_up",
                                                       "dpad_down",
                                                       "dpad_left",
                                                       "dpad_right",
                                                       "misc1",
                                                       "right_paddle1",
                                                       "left_paddle1",
                                                       "right_paddle2",
                                                       "left_paddle2",
                                                       "touchpad",
                                                       "left_x",
                                                       "left_y",
                                                       "right_x",
                                                       "right_y",
                                                       "left_trigger",
                                                       "right_trigger",
                                                       "left_stick_up",
                                                       "left_stick_down",
                                                       "left_stick_left",
                                                       "left_stick_right",
                                                       "right_stick_up",
                                                       "right_stick_down",
                                                       "right_stick_left",
                                                       "right_stick_right"};

/// Share of a stick's way around its centre that counts as rest, and where it counts as pushed
/// to the edge (a worn stick does not quite reach it).
constexpr float stick_rest = 0.2F;
constexpr float stick_edge = 0.95F;
constexpr float trigger_rest = 0.15F;
/// A stick used as a cross: it counts as pushed past the first, and as let go under the second,
/// so that a hand that trembles does not push twice.
constexpr float cross_on = 0.6F;
constexpr float cross_off = 0.4F;

float trigger_value(float value) {
    return std::clamp((value - trigger_rest) / (1.0F - trigger_rest), 0.0F, 1.0F);
}

} // namespace

std::span<const std::string_view> pad_controls() {
    return controls;
}

bool is_pad_kind(std::string_view kind) {
    if (!kind.starts_with("pad")) {
        return false;
    }
    const std::string_view number = kind.substr(3);
    return number.empty() || (number.size() == 1 && number.front() >= '1' &&
                              number.front() < static_cast<char>('1' + max_pads));
}

std::pair<float, float> past_dead_zone(float x, float y) {
    const float length = std::sqrt(x * x + y * y);
    if (length <= stick_rest) {
        return {0.0F, 0.0F};
    }
    const float pushed = std::min((length - stick_rest) / (stick_edge - stick_rest), 1.0F);
    return {x / length * pushed, y / length * pushed};
}

bool Pads::plug(std::uint32_t id) {
    if (slot_of(id) < max_pads) {
        return true;
    }
    const auto free = std::ranges::find_if(pads_, [](const Pad& pad) { return !pad.id; });
    if (free == pads_.end()) {
        return false;
    }
    free->id = id;
    return true;
}

void Pads::unplug(std::uint32_t id, std::vector<RawEvent>& events) {
    const std::size_t slot = slot_of(id);
    if (slot >= max_pads) {
        return;
    }
    std::vector<std::string> held;
    for (const auto& [name, value] : pads_.at(slot).values) {
        if (value != 0.0F) {
            held.push_back(name);
        }
    }
    for (const std::string& name : held) {
        set(slot, name, 0.0F, events);
    }
    pads_.at(slot) = Pad{};
}

void Pads::button(std::uint32_t id, std::string_view name, bool down,
                  std::vector<RawEvent>& events) {
    if (const std::size_t slot = slot_of(id); slot < max_pads) {
        set(slot, name, down ? 1.0F : 0.0F, events);
    }
}

void Pads::axes(std::uint32_t id, const PadAxes& state, std::vector<RawEvent>& events) {
    const std::size_t slot = slot_of(id);
    if (slot >= max_pads) {
        return;
    }
    stick(slot, true, state.left_x, state.left_y, events);
    stick(slot, false, state.right_x, state.right_y, events);
    set(slot, "left_trigger", trigger_value(state.left_trigger), events);
    set(slot, "right_trigger", trigger_value(state.right_trigger), events);
}

std::size_t Pads::slot_of(std::uint32_t id) const {
    const auto found = std::ranges::find_if(pads_, [id](const Pad& pad) { return pad.id == id; });
    return static_cast<std::size_t>(std::distance(pads_.begin(), found));
}

void Pads::set(std::size_t slot, std::string_view name, float value,
               std::vector<RawEvent>& events) {
    auto& values = pads_.at(slot).values;
    const auto known = values.find(name);
    if ((known == values.end() ? 0.0F : known->second) == value) {
        return;
    }
    values.insert_or_assign(std::string(name), value);
    events.push_back(RawEvent{"pad" + std::to_string(slot + 1U) + ":" + std::string(name), value});
    // The pads together: the one that is pushed the furthest.
    float strongest = 0.0F;
    for (const Pad& pad : pads_) {
        const auto found = pad.values.find(name);
        if (found != pad.values.end() && std::abs(found->second) > std::abs(strongest)) {
            strongest = found->second;
        }
    }
    const auto before = any_.find(name);
    if ((before == any_.end() ? 0.0F : before->second) != strongest) {
        any_.insert_or_assign(std::string(name), strongest);
        events.push_back(RawEvent{"pad:" + std::string(name), strongest});
    }
}

void Pads::stick(std::size_t slot, bool left, float x, float y, std::vector<RawEvent>& events) {
    const auto [to_x, to_y] = past_dead_zone(x, y);
    const std::string side = left ? "left_" : "right_";
    set(slot, side + "x", to_x, events);
    set(slot, side + "y", to_y, events);
    Direction& cross = left ? pads_.at(slot).left : pads_.at(slot).right;
    cross = direction_of(to_x, to_y, cross);
    const Direction now = cross;
    set(slot, side + "stick_up", now == Direction::Up ? 1.0F : 0.0F, events);
    set(slot, side + "stick_down", now == Direction::Down ? 1.0F : 0.0F, events);
    set(slot, side + "stick_left", now == Direction::Left ? 1.0F : 0.0F, events);
    set(slot, side + "stick_right", now == Direction::Right ? 1.0F : 0.0F, events);
}

Pads::Direction Pads::direction_of(float x, float y, Direction before) {
    const bool kept = (before == Direction::Up && y < -cross_off) ||
                      (before == Direction::Down && y > cross_off) ||
                      (before == Direction::Left && x < -cross_off) ||
                      (before == Direction::Right && x > cross_off);
    if (kept) {
        return before;
    }
    if (std::max(std::abs(x), std::abs(y)) < cross_on) {
        return Direction::None;
    }
    if (std::abs(x) > std::abs(y)) {
        return x < 0.0F ? Direction::Left : Direction::Right;
    }
    return y < 0.0F ? Direction::Up : Direction::Down;
}

} // namespace ge::platform
