// How the resources of the app are written in a copy of the world (`SavedState`).

#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/spawn.hpp"
#include "ge/app/time.hpp"

#include <algorithm>
#include <string>
#include <utility>

namespace ge::app {

namespace {

using Values = std::map<std::string, float, std::less<>>;

void save_values(StateWriter& writer, const Values& values) {
    writer.number(values.size());
    for (const auto& [name, value] : values) {
        writer.text(name);
        writer.real(value);
    }
}

Values load_values(StateReader& reader) {
    Values values;
    const std::size_t count = reader.count();
    for (std::size_t i = 0; i < count && reader.ok(); i += 1U) {
        const std::string_view name = reader.text();
        values.insert_or_assign(std::string(name), reader.real());
    }
    return values;
}

void save_names(StateWriter& writer, const std::vector<std::string>& names) {
    writer.number(names.size());
    for (const std::string& name : names) {
        writer.text(name);
    }
}

std::vector<std::string> load_names(StateReader& reader) {
    std::vector<std::string> names(reader.count());
    for (std::string& name : names) {
        name = std::string(reader.text());
    }
    return names;
}

using FieldNumbers = std::vector<std::pair<std::uint32_t, double>>;

void save_fields(StateWriter& writer, const FieldNumbers& fields) {
    writer.number(fields.size());
    for (const auto& [field, value] : fields) {
        writer.ref("field", field);
        writer.real(value);
    }
}

FieldNumbers load_fields(StateReader& reader) {
    FieldNumbers fields;
    const std::size_t count = reader.count();
    for (std::size_t i = 0; i < count && reader.ok(); i += 1U) {
        const std::optional<std::uint32_t> field = reader.ref("field");
        const double value = reader.real_double();
        if (field.has_value()) {
            fields.emplace_back(*field, value);
        }
    }
    return fields;
}

} // namespace

void Time::save(StateWriter& writer) const {
    writer.number(tick);
    writer.boolean(paused);
    writer.number(speed);
}

/// The rate and the real clock belong to the game that runs: they stay as they are.
void Time::load(StateReader& reader) {
    tick = reader.number();
    paused = reader.boolean();
    speed = reader.number_as<std::uint32_t>();
}

void Actions::save(StateWriter& writer) const {
    save_values(writer, current_);
    save_values(writer, previous_);
    save_names(writer, queued_);
    save_names(writer, lit_);
}

void Actions::load(StateReader& reader) {
    current_ = load_values(reader);
    previous_ = load_values(reader);
    queued_ = load_names(reader);
    lit_ = load_names(reader);
}

/// Only what is still to come, and what is held: the rest was applied.
/// In the saved tick of an event, what else it says (no game lasts that long).
constexpr std::uint64_t waits_bit = std::uint64_t{1} << 63U;
constexpr std::uint64_t fresh_bit = std::uint64_t{1} << 62U;

void ScriptedInput::save(StateWriter& writer) const {
    writer.number(events_.size() - next_);
    for (std::size_t i = next_; i < events_.size(); i += 1U) {
        const InputEvent& event = events_[i];
        writer.number(event.tick | (event.waits ? waits_bit : 0U) | (event.fresh ? fresh_bit : 0U));
        writer.text(events_[i].action);
        writer.real(events_[i].value);
    }
    save_values(writer, held_);
}

void ScriptedInput::load(StateReader& reader) {
    std::vector<InputEvent> events(reader.count(6U));
    for (InputEvent& event : events) {
        const std::uint64_t tick = reader.number();
        event.tick = tick & ~(waits_bit | fresh_bit);
        event.waits = (tick & waits_bit) != 0U;
        event.fresh = (tick & fresh_bit) != 0U;
        event.action = std::string(reader.text());
        event.value = reader.real();
    }
    if (!std::ranges::is_sorted(events, {}, &InputEvent::tick)) {
        reader.fail();
    }
    events_ = std::move(events);
    next_ = 0U;
    held_ = load_values(reader);
}

void SceneRequest::save(StateWriter& writer) const {
    writer.boolean(scene.has_value());
    writer.ref("scene", scene.value_or(0U));
    writer.boolean(fresh);
}

void SceneRequest::load(StateReader& reader) {
    const bool asked = reader.boolean();
    const std::optional<std::uint32_t> place = reader.ref("scene");
    scene = asked ? place : std::nullopt;
    fresh = reader.boolean();
}

void CurrentScene::save(StateWriter& writer) const {
    writer.ref("scene", index);
}

void CurrentScene::load(StateReader& reader) {
    index = reader.ref("scene").value_or(0U);
}

void EntityNames::save(StateWriter& writer) const {
    writer.number(named_.size());
    for (const auto& [name, entity] : named_) {
        writer.text(name);
        writer.number(entity.to_link());
    }
}

void EntityNames::load(StateReader& reader) {
    named_.clear();
    const std::size_t count = reader.count(2U);
    for (std::size_t i = 0; i < count && reader.ok(); i += 1U) {
        const std::string_view name = reader.text();
        named_.emplace_back(std::string(name), ecs::Entity::from_link(reader.number()));
    }
}

void SpawnRequests::save(StateWriter& writer) const {
    writer.number(queue.size());
    for (const SpawnRequest& request : queue) {
        writer.ref("prefab", request.prefab);
        writer.real(request.x);
        writer.real(request.y);
        writer.boolean(request.has_velocity);
        writer.real(request.vx);
        writer.real(request.vy);
        writer.number(request.owner);
        save_fields(writer, request.fields);
        save_fields(writer, request.factors);
    }
}

void SpawnRequests::load(StateReader& reader) {
    queue.clear();
    const std::size_t count = reader.count(21U);
    for (std::size_t i = 0; i < count && reader.ok(); i += 1U) {
        const std::optional<std::uint32_t> prefab = reader.ref("prefab");
        SpawnRequest request;
        request.x = reader.real();
        request.y = reader.real();
        request.has_velocity = reader.boolean();
        request.vx = reader.real();
        request.vy = reader.real();
        request.owner = reader.number();
        request.fields = load_fields(reader);
        request.factors = load_fields(reader);
        if (prefab.has_value()) {
            request.prefab = *prefab;
            queue.push_back(std::move(request));
        }
    }
}

} // namespace ge::app
