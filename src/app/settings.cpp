#include "ge/app/settings.hpp"

#include <charconv>
#include <system_error>

namespace ge::app {

std::string_view Settings::get(std::string_view key) const {
    if (const auto found = chosen_.find(key); found != chosen_.end()) {
        return found->second;
    }
    if (const auto found = defaults_.find(key); found != defaults_.end()) {
        return found->second;
    }
    return {};
}

std::int64_t Settings::get_int(std::string_view key, std::int64_t fallback) const {
    const std::string_view text = get(key);
    std::int64_t value = 0;
    const auto [stop, error] = std::from_chars(text.data(), text.data() + text.size(), value);
    if (text.empty() || error != std::errc{} || stop != text.data() + text.size()) {
        return fallback;
    }
    return value;
}

bool Settings::has(std::string_view key) const {
    return chosen_.find(key) != chosen_.end() || defaults_.find(key) != defaults_.end();
}

bool Settings::chosen(std::string_view key) const {
    return chosen_.find(key) != chosen_.end();
}

void Settings::set(std::string_view key, std::string_view value) {
    const auto found = chosen_.find(key);
    if (found != chosen_.end() && found->second == value) {
        return;
    }
    if (found == chosen_.end()) {
        chosen_.emplace(std::string(key), std::string(value));
    } else {
        found->second = std::string(value);
    }
    dirty_ = true;
    revision_ += 1;
}

void Settings::set_int(std::string_view key, std::int64_t value) {
    set(key, std::to_string(value));
}

void Settings::forget(std::string_view key) {
    const auto found = chosen_.find(key);
    if (found == chosen_.end()) {
        return;
    }
    chosen_.erase(found);
    dirty_ = true;
    revision_ += 1;
}

void Settings::forget_all(std::string_view prefix) {
    bool changed = false;
    for (auto it = chosen_.begin(); it != chosen_.end();) {
        if (std::string_view(it->first).starts_with(prefix)) {
            it = chosen_.erase(it);
            changed = true;
        } else {
            ++it;
        }
    }
    if (changed) {
        dirty_ = true;
        revision_ += 1;
    }
}

void Settings::set_default(std::string_view key, std::string_view value) {
    const auto found = defaults_.find(key);
    if (found != defaults_.end() && found->second == value) {
        return;
    }
    defaults_[std::string(key)] = std::string(value);
    revision_ += 1;
}

std::string Settings::to_text() const {
    std::string text;
    for (const auto& [key, value] : chosen_) {
        text += key;
        text += ' ';
        text += value;
        text += '\n';
    }
    return text;
}

void Settings::from_text(std::string_view text) {
    chosen_.clear();
    while (!text.empty()) {
        const std::size_t end = text.find('\n');
        std::string_view line = text.substr(0, end);
        if (!line.empty() && line.back() == '\r') {
            line.remove_suffix(1); // a file saved on Windows or edited in Notepad
        }
        text = end == std::string_view::npos ? std::string_view() : text.substr(end + 1);
        const std::size_t space = line.find(' ');
        if (space == std::string_view::npos || space == 0) {
            continue;
        }
        chosen_[std::string(line.substr(0, space))] = std::string(line.substr(space + 1));
    }
    dirty_ = false;
    revision_ += 1;
}

void Settings::set_bound(std::string_view control, std::string_view sources) {
    bound_[std::string(control)] = std::string(sources);
}

std::string_view Settings::bound(std::string_view control) const {
    const auto found = bound_.find(control);
    return found == bound_.end() ? std::string_view{} : std::string_view(found->second);
}

std::string control_name(std::string_view action, bool negative) {
    std::string name(action);
    if (negative) {
        name += '-';
    }
    return name;
}

std::string control_key(std::string_view control) {
    return "input." + std::string(control);
}

} // namespace ge::app
