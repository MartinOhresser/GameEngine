#include "ge/platform/input_map.hpp"

#include "ge/json/json.hpp"
#include "ge/platform/pad.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <set>
#include <utility>

namespace ge::platform {

namespace {

constexpr std::array<std::string_view, 3> source_kinds = {"key", "mouse", "touch"};

bool is_name_char(char c) {
    return (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_';
}

bool is_snake(std::string_view text) {
    return !text.empty() && text.front() >= 'a' && text.front() <= 'z' &&
           std::all_of(text.begin(), text.end(), is_name_char);
}

float clamp_axis(float value) {
    return std::clamp(value, -1.0F, 1.0F);
}

/// The pointer's position is in pixels, not an axis: it must not be clamped.
/// "mouse:x", "mouse:y", and the position of a finger: "touch:x", "touch:y2"...
bool is_pointer_position(std::string_view source) {
    if (source == "mouse:x" || source == "mouse:y") {
        return true;
    }
    constexpr std::string_view touch = "touch:";
    if (!source.starts_with(touch) || source.size() <= touch.size()) {
        return false;
    }
    const std::string_view name = source.substr(touch.size());
    return (name.front() == 'x' || name.front() == 'y') &&
           std::all_of(name.begin() + 1, name.end(), [](char c) { return c >= '0' && c <= '9'; });
}

/// The parts of a source: one, or several joined by '+' for a chord ("key:left_ctrl+key:f1").
std::vector<std::string_view> parts_of(std::string_view source) {
    std::vector<std::string_view> parts;
    while (true) {
        const std::size_t plus = source.find('+');
        parts.push_back(source.substr(0, plus));
        if (plus == std::string_view::npos) {
            return parts;
        }
        source = source.substr(plus + 1);
    }
}

bool is_single_source(std::string_view source) {
    const std::size_t colon = source.find(':');
    if (colon == std::string_view::npos) {
        return false;
    }
    const std::string_view kind = source.substr(0, colon);
    const std::string_view name = source.substr(colon + 1);
    if (is_pad_kind(kind)) {
        const auto controls = pad_controls();
        return std::find(controls.begin(), controls.end(), name) != controls.end();
    }
    return std::find(source_kinds.begin(), source_kinds.end(), kind) != source_kinds.end() &&
           !name.empty() && std::all_of(name.begin(), name.end(), is_name_char);
}

/// Why a source is refused: a pad has a known list of controls, the other kinds do not.
std::string source_problem(const std::string& source) {
    for (const std::string_view part : parts_of(source)) {
        const std::size_t colon = part.find(':');
        if (colon == std::string_view::npos || !is_pad_kind(part.substr(0, colon)) ||
            is_single_source(part)) {
            continue;
        }
        std::string message = "\"" + std::string(part) + "\" is not a control of a pad; expected ";
        for (const std::string_view control : pad_controls()) {
            message += control == pad_controls().front() ? "" : ", ";
            message += control;
        }
        return message;
    }
    return "\"" + source +
           "\" is not a source; write kind:name in lower case, with a kind among key, mouse, "
           "touch, pad, pad1 to pad4 (e.g. \"key:left\"), or a chord of them joined by + "
           "(\"key:left_ctrl+key:f1\")";
}

/// The last part of a chord whose other parts are all held, or nothing: the key the chord takes.
std::string_view chord_taking(std::string_view source, const RawState& raw) {
    const std::vector<std::string_view> parts = parts_of(source);
    if (parts.size() < 2) {
        return {};
    }
    const bool held = std::all_of(parts.begin(), parts.end() - 1, [&raw](std::string_view part) {
        return raw.value(part) != 0.0F;
    });
    return held ? parts.back() : std::string_view();
}

/// The control that drives a binding now: its source (unless a held chord took it), or the last
/// part of a chord whose other parts are held ("mouse:right+mouse:dx": the mouse turns while its
/// right button is held); nothing when none does.
std::string_view driving(std::string_view source, const RawState& raw,
                         const std::set<std::string_view>& taken) {
    if (source.find('+') != std::string_view::npos) {
        return chord_taking(source, raw);
    }
    return taken.contains(source) ? std::string_view() : source;
}

class Reader {
public:
    Reader(std::string_view file, std::vector<InputProblem>* problems)
        : file_(file), problems_(problems) {}

    void problem(const std::string& path, const std::string& message) {
        problems_->push_back(
            InputProblem{std::string(file_), path.empty() ? "<root>" : path, message});
    }

    void read_root(const json::Value& root, InputMap& map) {
        if (!root.is_object()) {
            problem("", "the file must contain an object");
            return;
        }
        for (const auto& [key, value] : root.members()) {
            if (key != "schema_version" && key != "bindings" && key != "$schema" &&
                key != "description") {
                problem(key, "unknown key \"" + key +
                                 "\"; expected schema_version, bindings, description");
            }
            (void)value;
        }
        const json::Value* version = root.find("schema_version");
        if (version == nullptr || !version->is_int() || version->as_int() != 1) {
            problem("schema_version", "must be the integer 1");
        }
        const json::Value* bindings = root.find("bindings");
        if (bindings == nullptr || !bindings->is_array()) {
            problem("bindings", "must be an array of {action, sources}");
            return;
        }
        for (std::size_t i = 0; i < bindings->items().size(); ++i) {
            read_binding("bindings[" + std::to_string(i) + "]", bindings->items()[i], map);
        }
    }

private:
    void read_binding(const std::string& path, const json::Value& entry, InputMap& map) {
        if (!entry.is_object()) {
            problem(path, "must be an object {action, sources}");
            return;
        }
        for (const auto& member : entry.members()) {
            if (member.first != "action" && member.first != "sources") {
                problem(path + "." + member.first,
                        "unknown key \"" + member.first + "\"; expected action, sources");
            }
        }
        const json::Value* action = entry.find("action");
        if (action == nullptr || !action->is_string() || !is_snake(action->as_string())) {
            problem(path + ".action", "must be a lower_snake_case name such as \"move_x\"");
            return;
        }
        if (!actions_.insert(action->as_string()).second) {
            problem(path + ".action", "the action \"" + action->as_string() +
                                          "\" is listed twice; put all its sources in one entry");
        }
        const json::Value* sources = entry.find("sources");
        if (sources == nullptr || !sources->is_object() || sources->members().empty()) {
            problem(path + ".sources",
                    "must be an object of source: scale, e.g. { \"key:space\": 1 }");
            return;
        }
        for (const auto& [source, scale] : sources->members()) {
            std::string where = path;
            where += ".sources.";
            where += source;
            if (!is_valid_source(source)) {
                problem(where, source_problem(source));
            } else if (!scale.is_number()) {
                problem(where, "the scale must be a number (1 or -1 for a button)");
            } else {
                map.bind(action->as_string(), source, static_cast<float>(scale.as_real()));
            }
        }
    }

    std::string_view file_;
    std::vector<InputProblem>* problems_;
    std::set<std::string> actions_;
};

} // namespace

void RawState::set(std::string_view source, float value) {
    const auto found = values_.find(source);
    if (found == values_.end()) {
        values_.emplace(std::string(source), value);
    } else {
        found->second = value;
    }
}

void RawState::add(std::string_view source, float amount) {
    set(source, value(source) + amount);
    // Each way the wheel turns is also a motion of its own, so that two actions can tell them
    // apart.
    if (source == "mouse:wheel" && amount != 0.0F) {
        add(amount > 0.0F ? "mouse:wheel_up" : "mouse:wheel_down", std::abs(amount));
    }
}

void RawState::clear_motions() {
    for (auto& [source, value] : values_) {
        if (is_motion_source(source)) {
            value = 0.0F;
        }
    }
}

float RawState::value(std::string_view source) const {
    const auto found = values_.find(source);
    return found == values_.end() ? 0.0F : found->second;
}

void InputMap::bind(std::string action, std::string source, float scale) {
    bindings_.push_back(Binding{std::move(action), std::move(source), scale});
}

void InputMap::apply(const RawState& raw, app::LiveInput& live) const {
    // Bindings of one action are written one after the other in the file, but
    // nothing relies on it: sum per action first, then set once.
    std::map<std::string, float, std::less<>> sums;
    std::set<std::string_view> positions;
    std::vector<const std::string*> order;
    // A chord whose modifiers are held takes its last key: that key alone drives nothing then
    // (Ctrl+F1 is not F1 as well).
    std::set<std::string_view> taken;
    for (const Binding& binding : bindings_) {
        const std::string_view key = chord_taking(binding.source, raw);
        if (!key.empty()) {
            taken.insert(key);
        }
    }
    for (const Binding& binding : bindings_) {
        const auto [slot, inserted] = sums.try_emplace(binding.action, 0.0F);
        if (inserted) {
            order.push_back(&slot->first);
        }
        const std::string_view key = driving(binding.source, raw, taken);
        if (!key.empty() && is_motion_source(key)) {
            const float moved = binding.scale * raw.value(key);
            if (moved != 0.0F) {
                live.add_motion(binding.action, moved);
            }
        } else if (!key.empty()) {
            slot->second += binding.scale * raw.value(key);
        }
        if (is_pointer_position(binding.source)) {
            positions.insert(binding.action);
        }
    }
    for (const std::string* action : order) {
        const float sum = sums.find(*action)->second;
        live.set(*action, positions.contains(*action) ? sum : clamp_axis(sum));
    }
}

bool is_motion_source(std::string_view source) {
    return source == "mouse:dx" || source == "mouse:dy" || source == "mouse:wheel" ||
           source == "mouse:wheel_up" || source == "mouse:wheel_down";
}

bool is_valid_source(std::string_view source) {
    const std::vector<std::string_view> parts = parts_of(source);
    return std::all_of(parts.begin(), parts.end(),
                       [](std::string_view part) {
                           return is_single_source(part) && !is_pointer_position(part);
                       }) ||
           (parts.size() == 1 && is_single_source(source));
}

InputMapResult parse_input_map(std::string_view text, std::string_view file) {
    InputMapResult result;
    const json::ParseResult parsed = json::parse(text, json::relaxed);
    if (parsed.error.has_value()) {
        result.problems.push_back(
            InputProblem{std::string(file), "", "invalid JSON at " + parsed.error->to_string()});
        return result;
    }
    Reader reader(file, &result.problems);
    reader.read_root(parsed.value, result.map);
    return result;
}

bool is_choosable_source(std::string_view source) {
    return is_valid_source(source) && !is_pointer_position(source) && !is_motion_source(source) &&
           source.find('+') == std::string_view::npos &&
           (source.starts_with("key:") || source.starts_with("mouse:"));
}

namespace {

/// The sources of a choice ("key:j,mouse:left"), split at the commas, the valid ones only.
std::vector<std::string> chosen_sources(std::string_view text) {
    std::vector<std::string> sources;
    while (!text.empty()) {
        const std::size_t comma = text.find(',');
        const std::string_view source = text.substr(0, comma);
        if (is_choosable_source(source)) {
            sources.emplace_back(source);
        }
        text = comma == std::string_view::npos ? std::string_view() : text.substr(comma + 1);
    }
    return sources;
}

/// The controls of a map (action and side), in the order they first appear.
std::vector<std::pair<std::string, bool>> controls_of(const InputMap& map) {
    std::vector<std::pair<std::string, bool>> controls;
    for (const Binding& binding : map.bindings()) {
        std::pair<std::string, bool> control{binding.action, binding.scale < 0.0F};
        if (std::find(controls.begin(), controls.end(), control) == controls.end()) {
            controls.push_back(std::move(control));
        }
    }
    return controls;
}

} // namespace

InputMap rebound(const InputMap& base, const app::Settings& settings) {
    InputMap map;
    const auto chosen_for = [&settings](const std::string& action, bool negative) {
        return settings.chosen(app::control_key(app::control_name(action, negative)));
    };
    for (const Binding& binding : base.bindings()) {
        const bool negative = binding.scale < 0.0F;
        if (!(chosen_for(binding.action, negative) && is_choosable_source(binding.source))) {
            map.bind(binding.action, binding.source, binding.scale);
        }
    }
    for (const auto& [action, negative] : controls_of(base)) {
        if (!chosen_for(action, negative)) {
            continue;
        }
        const std::string_view text =
            settings.get(app::control_key(app::control_name(action, negative)));
        for (std::string& source : chosen_sources(text)) {
            map.bind(action, std::move(source), negative ? -1.0F : 1.0F);
        }
    }
    return map;
}

namespace {

/// What a menu says of a control: what a player may choose for it, and the wheel, which stays its
/// own.
bool is_told(std::string_view source) {
    return is_choosable_source(source) || source.starts_with("mouse:wheel");
}

} // namespace

void publish_controls(const InputMap& map, app::Settings& settings) {
    for (const auto& [action, negative] : controls_of(map)) {
        std::string sources;
        for (const Binding& binding : map.bindings()) {
            if (binding.action == action && (binding.scale < 0.0F) == negative &&
                is_told(binding.source)) {
                if (!sources.empty()) {
                    sources += ',';
                }
                sources += binding.source;
            }
        }
        settings.set_bound(app::control_name(action, negative), sources);
    }
}

} // namespace ge::platform
