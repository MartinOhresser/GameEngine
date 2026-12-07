#include "ge/app/input.hpp"

#include <algorithm>
#include <utility>

namespace ge::app {

namespace {

float find_or_zero(const std::map<std::string, float, std::less<>>& values,
                   std::string_view action) {
    const auto found = values.find(action);
    return found == values.end() ? 0.0F : found->second;
}

} // namespace

void Actions::set(std::string_view action, float value) {
    const auto found = current_.find(action);
    if (found == current_.end()) {
        current_.emplace(std::string(action), value);
    } else {
        found->second = value;
    }
}

float Actions::value(std::string_view action) const {
    return find_or_zero(current_, action);
}

bool Actions::pressed(std::string_view action) const {
    return value(action) != 0.0F && find_or_zero(previous_, action) == 0.0F;
}

bool Actions::released(std::string_view action) const {
    return value(action) == 0.0F && find_or_zero(previous_, action) != 0.0F;
}

void Actions::raise(std::string_view action) {
    if (std::find(queued_.begin(), queued_.end(), action) == queued_.end()) {
        queued_.emplace_back(action);
    }
}

void Actions::begin_tick() {
    previous_ = current_;
    for (const std::string& action : lit_) {
        set(action, 0.0F); // the press lasted one tick
    }
    lit_ = std::move(queued_);
    queued_.clear();
}

void Actions::apply_raised() {
    for (const std::string& action : lit_) {
        set(action, 1.0F);
    }
}

void Actions::hash(Hasher& hasher) const {
    hasher.add(static_cast<std::uint64_t>(current_.size()));
    for (const auto& [action, value] : current_) {
        hasher.add(std::string_view(action));
        hasher.add(value);
    }
    hasher.add(static_cast<std::uint64_t>(queued_.size()));
    for (const std::string& action : queued_) {
        hasher.add(std::string_view(action));
    }
}

void ScriptedInput::add(std::uint64_t tick, std::string action, float value) {
    // Keep the events sorted by tick, and in insertion order within a tick. An
    // event added for a tick already passed is applied at the next call.
    const auto position =
        std::upper_bound(events_.begin() + static_cast<std::ptrdiff_t>(next_), events_.end(), tick,
                         [](std::uint64_t at, const InputEvent& event) { return at < event.tick; });
    events_.insert(position, InputEvent{tick, std::move(action), value});
}

void ScriptedInput::apply(std::uint64_t tick, Actions& actions) {
    while (next_ < events_.size() && events_[next_].tick <= tick) {
        const InputEvent& event = events_[next_];
        actions.set(event.action, event.value); // a 0 still counts on its tick
        if (event.value != 0.0F) {
            held_.insert_or_assign(event.action, event.value);
        } else if (const auto found = held_.find(event.action); found != held_.end()) {
            held_.erase(found);
        }
        ++next_;
    }
    for (const auto& [action, value] : held_) {
        actions.set(action, value);
    }
}

void ScriptedInput::hash(Hasher& hasher) const {
    hasher.add(static_cast<std::uint64_t>(events_.size()));
    hasher.add(static_cast<std::uint64_t>(next_));
}

void LiveInput::set(std::string_view action, float value) {
    const auto found = values_.find(action);
    if (found == values_.end()) {
        values_.emplace(std::string(action), value);
    } else {
        found->second = value;
    }
}

float LiveInput::value(std::string_view action) const {
    const auto found = values_.find(action);
    return found == values_.end() ? 0.0F : found->second;
}

} // namespace ge::app
