#include "ge/app/snapshot.hpp"

#include "ge/app/lists.hpp"
#include "ge/core/hash.hpp"
#include "ge/core/state.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <limits>
#include <map>
#include <optional>
#include <string_view>
#include <utility>

namespace ge::app {

namespace {

constexpr std::string_view magic = "GEWORLD\n";
/// Goes up when the bytes change in a way the reader below does not follow. The reader keeps
/// reading the versions from `oldest_version` on.
constexpr std::uint32_t version = 1U;
constexpr std::uint32_t oldest_version = 1U;
constexpr std::size_t header_size = 28U; // the magic, the version, the size, the checksum

enum class Kind : std::uint8_t { Bool, I32, U32, I64, U64, F32, F64, Ref, RefSet, Last = RefSet };

Kind kind_of(const FieldInfo& field) {
    if (!field.ref.empty()) {
        return field.ref_set ? Kind::RefSet : Kind::Ref;
    }
    constexpr std::array<std::pair<std::string_view, Kind>, 7> kinds{{{"bool", Kind::Bool},
                                                                      {"i32", Kind::I32},
                                                                      {"u32", Kind::U32},
                                                                      {"i64", Kind::I64},
                                                                      {"u64", Kind::U64},
                                                                      {"f32", Kind::F32},
                                                                      {"f64", Kind::F64}}};
    for (const auto& [name, kind] : kinds) {
        if (name == field.type) {
            return kind;
        }
    }
    return Kind::F64;
}

std::uint64_t checksum_of(std::span<const std::byte> bytes) {
    Hasher hasher;
    hasher.add_bytes(bytes);
    return hasher.value();
}

template <typename T>
void put(std::vector<std::byte>& bytes, T value) {
    for (std::size_t i = 0; i < sizeof(T); i += 1U) {
        bytes.push_back(static_cast<std::byte>((value >> (8U * i)) & 0xFFU));
    }
}

template <typename T>
T get(std::span<const std::byte> bytes, std::size_t at) {
    T value = 0;
    for (std::size_t i = 0; i < sizeof(T); i += 1U) {
        value |= static_cast<T>(std::to_integer<T>(bytes[at + i]) << (8U * i));
    }
    return value;
}

// ---- writing ---------------------------------------------------------------

void write_value(StateWriter& writer, const FieldInfo& field, Kind kind, const Scalar& value) {
    switch (kind) {
    case Kind::Bool:
        writer.boolean(scalar_as<bool>(value));
        break;
    case Kind::I32:
    case Kind::I64:
        writer.signed_number(scalar_as<std::int64_t>(value));
        break;
    case Kind::U32:
    case Kind::U64:
        writer.number(static_cast<std::uint64_t>(scalar_as<std::int64_t>(value)));
        break;
    case Kind::F32:
        writer.real(static_cast<float>(scalar_as<double>(value)));
        break;
    case Kind::F64:
        writer.real(scalar_as<double>(value));
        break;
    case Kind::Ref:
        writer.ref(field.ref, static_cast<std::uint32_t>(scalar_as<std::int64_t>(value)));
        break;
    case Kind::RefSet:
        writer.ref_set(field.ref, static_cast<std::uint64_t>(scalar_as<std::int64_t>(value)));
        break;
    }
}

/// A field of every entity that has the component; only one when they are all the same.
void write_column(StateWriter& writer, const ecs::World& world, const ComponentInfo& component,
                  const FieldInfo& field, std::span<const ecs::Entity> entities) {
    const Kind kind = kind_of(field);
    const std::vector<std::byte> before = writer.take();
    bool same = true;
    std::size_t first = 0U; // the size of the first value
    for (const ecs::Entity entity : entities) {
        const std::size_t from = writer.bytes().size();
        write_value(writer, field, kind,
                    component.read(world, entity, field.name).value_or(Scalar{false}));
        const std::span<const std::byte> all(writer.bytes());
        if (from == 0U) {
            first = all.size();
        }
        same = same && std::ranges::equal(all.subspan(from), all.first(first));
    }
    std::vector<std::byte> column = writer.take();
    if (same) {
        column.resize(first);
    }
    writer.append(before);
    writer.text(field.name);
    writer.byte(static_cast<std::uint8_t>(kind));
    writer.text(field.ref);
    writer.boolean(same);
    writer.block([&](StateWriter& out) { out.append(column); });
}

void write_component(StateWriter& writer, const ecs::World& world, const ComponentInfo& component,
                     std::span<const ecs::Entity> entities) {
    writer.number(entities.size());
    for (const ecs::Entity entity : entities) {
        writer.number(entity.index());
    }
    writer.number(component.fields.size());
    for (const FieldInfo& field : component.fields) {
        write_column(writer, world, component, field, entities);
    }
}

std::string qualified(const ModuleInfo& module, const ComponentInfo& component) {
    return std::string(module.name) + "." + std::string(component.name);
}

void write_components(StateWriter& writer, const App& app, std::vector<std::string>& problems) {
    std::size_t written = 0U;
    for (const ModuleInfo& module : app.modules()) {
        for (const ComponentInfo& component : module.components) {
            if (component.entities == nullptr || component.read == nullptr) {
                problems.push_back(qualified(module, component) +
                                   " cannot be written: its module was generated by an older "
                                   "gectl (run `gectl generate`)");
                continue;
            }
            const std::span<const ecs::Entity> entities = component.entities(app.world());
            if (entities.empty()) {
                continue;
            }
            written += 1U;
            writer.boolean(true);
            writer.text(qualified(module, component));
            writer.block(
                [&](StateWriter& out) { write_component(out, app.world(), component, entities); });
        }
    }
    writer.boolean(false);
    if (const std::size_t all = app.world().component_type_count(); all != written) {
        problems.push_back(std::to_string(all - written) +
                           " component type(s) of the world are not declared by a module");
    }
}

void write_resources(StateWriter& writer, const App& app, std::vector<std::string>& problems) {
    app.world().each_resource(
        [&](std::string_view name, AfterLoad after_load, const auto& resource) {
            if (name.empty()) {
                if (after_load == AfterLoad::Unwritable) {
                    problems.emplace_back("the world has a resource that cannot be written "
                                          "(AfterLoad::Unwritable)");
                }
                return;
            }
            if (app.saved_state(name) == nullptr) {
                problems.push_back("nothing would read the resource \"" + std::string(name) +
                                   "\" back: its module does not give it to `App::keep_state`");
                return;
            }
            writer.boolean(true);
            writer.text(name);
            writer.block([&resource](StateWriter& out) { resource.save(out); });
        });
    writer.boolean(false);
}

// ---- reading ---------------------------------------------------------------

/// The places of the names of the game's lists.
class Places {
public:
    explicit Places(const ListNames* names) : names_(names) {}

    std::optional<std::uint32_t> of(std::string_view list, std::string_view name) {
        auto known = lists_.find(list);
        if (known == lists_.end()) {
            known = lists_.emplace(std::string(list), indexed(list)).first;
        }
        const auto found = known->second.find(name);
        return found == known->second.end() ? std::nullopt : std::optional(found->second);
    }

private:
    using Index = std::map<std::string_view, std::uint32_t>;

    [[nodiscard]] Index indexed(std::string_view list) const {
        Index index;
        if (names_ == nullptr) {
            return index;
        }
        for (const auto& [name, items] : names_->lists) {
            for (std::uint32_t i = 0; name == list && i < items.size(); i += 1U) {
                index.emplace(items[i], i);
            }
        }
        return index;
    }

    const ListNames* names_;
    std::map<std::string, Index, std::less<>> lists_;
};

/// The number of a field with a `ref` that names nothing.
constexpr std::int64_t names_nothing = 4294967295;

/// The value of a field; `gone` becomes true when what it named is no longer in the list.
Scalar read_value(StateReader& reader, Kind kind, std::string_view list, bool& gone) {
    switch (kind) {
    case Kind::Bool:
        return Scalar{reader.boolean()};
    case Kind::I32:
    case Kind::I64:
        return Scalar{reader.signed_number()};
    case Kind::U32:
    case Kind::U64:
        return Scalar{static_cast<std::int64_t>(reader.number())};
    case Kind::F32:
        return Scalar{static_cast<double>(reader.real())};
    case Kind::F64:
        return Scalar{reader.real_double()};
    case Kind::Ref: {
        const std::optional<std::uint32_t> place = reader.ref(list);
        gone = gone || !place.has_value();
        return Scalar{place ? static_cast<std::int64_t>(*place) : names_nothing};
    }
    case Kind::RefSet:
        return Scalar{static_cast<std::int64_t>(reader.ref_set(list))};
    }
    return Scalar{false}; // GCOVR_EXCL_LINE: the kind was checked
}

/// A real number as a whole one that holds in 64 bits.
std::int64_t whole(double value) {
    constexpr double most = 9.0e18;
    return std::isnan(value) ? 0 : static_cast<std::int64_t>(std::clamp(value, -most, most));
}

/// The value as a field of type `type` can hold it: the type of the field may have changed
/// since, and a number that does not fit goes to the nearest that does.
Scalar fitted(const Scalar& value, std::string_view type) {
    if (type == "f32" || type == "f64" || type == "bool") {
        return value;
    }
    const auto* real = std::get_if<double>(&value);
    const std::int64_t number = real != nullptr ? whole(*real) : scalar_as<std::int64_t>(value);
    if (type == "i32") {
        return std::clamp<std::int64_t>(number, std::numeric_limits<std::int32_t>::min(),
                                        std::numeric_limits<std::int32_t>::max());
    }
    if (type == "u32") {
        return std::clamp<std::int64_t>(number, 0, std::numeric_limits<std::uint32_t>::max());
    }
    return number;
}

/// A field of the copy that the game still has, with its value for each entity (or the one they
/// all have).
struct Column {
    const FieldInfo* field = nullptr;
    std::vector<Scalar> values;

    [[nodiscard]] const Scalar& of(std::size_t entity) const {
        return values.size() == 1U ? values.front() : values[entity];
    }
};

/// What the copy and the game do not have in common.
class Notes {
public:
    void add(std::string note) {
        if (std::ranges::find(lines, note) == lines.end()) {
            lines.push_back(std::move(note));
        }
    }

    std::vector<std::string> lines;
};

Column read_column(StateReader& reader, const ComponentInfo* component, std::string_view owner,
                   std::size_t entities, Notes& notes) {
    Column column;
    const std::string_view name = reader.text();
    const auto kind = reader.number_as<Kind>(static_cast<std::uint64_t>(Kind::Last));
    const std::string_view list = reader.text();
    const bool same = reader.boolean();
    StateReader values = reader.block();
    if (!reader.ok() || component == nullptr) {
        return column;
    }
    const auto field = std::ranges::find(component->fields, name, &FieldInfo::name);
    if (field == component->fields.end()) {
        notes.add("the field " + std::string(owner) + "." + std::string(name) + " is gone");
        return column;
    }
    column.field = &*field;
    const std::size_t count = same ? 1U : entities;
    column.values.reserve(count);
    bool gone = false;
    for (std::size_t i = 0; i < count && values.ok(); i += 1U) {
        column.values.push_back(fitted(read_value(values, kind, list, gone), field->type));
    }
    if (gone && values.ok()) {
        notes.add("something that " + std::string(owner) + "." + std::string(name) +
                  " named is gone from the list \"" + std::string(list) + "\"");
    }
    if (!values.ok() || !values.done()) {
        reader.fail();
    }
    return column;
}

const ComponentInfo* find_component(const App& app, std::string_view name) {
    const std::size_t dot = name.find('.');
    if (dot == std::string_view::npos) {
        return nullptr;
    }
    for (const ModuleInfo& module : app.modules()) {
        if (module.name != name.substr(0U, dot)) {
            continue;
        }
        const auto found =
            std::ranges::find(module.components, name.substr(dot + 1U), &ComponentInfo::name);
        return found == module.components.end() ? nullptr : &*found;
    }
    return nullptr;
}

std::vector<ecs::Entity> read_entities(StateReader& reader, const ecs::World& world) {
    std::vector<ecs::Entity> entities(reader.count());
    std::vector<bool> seen;
    for (ecs::Entity& entity : entities) {
        entity = world.entity_at(reader.number_as<std::uint32_t>());
        if (!reader.ok() || entity.is_null()) {
            reader.fail();
            return {};
        }
        if (entity.index() >= seen.size()) {
            seen.resize(static_cast<std::size_t>(entity.index()) + 1U, false);
        }
        if (seen[entity.index()]) {
            reader.fail();
            return {};
        }
        seen[entity.index()] = true;
    }
    return entities;
}

void read_component(StateReader& reader, const App& app, std::string_view name, ecs::World& world,
                    Notes& notes) {
    const ComponentInfo* component = find_component(app, name);
    if (component == nullptr || component->insert == nullptr) {
        notes.add("the component " + std::string(name) + " is gone");
        return;
    }
    const std::vector<ecs::Entity> entities = read_entities(reader, world);
    std::vector<Column> columns;
    const std::size_t fields = reader.count();
    for (std::size_t i = 0; i < fields && reader.ok(); i += 1U) {
        Column column = read_column(reader, component, name, entities.size(), notes);
        if (column.field != nullptr) {
            columns.push_back(std::move(column));
        }
    }
    if (!reader.ok() || !reader.done()) {
        reader.fail();
        return;
    }
    std::vector<FieldValue> values;
    for (std::size_t i = 0; i < entities.size(); i += 1U) {
        values.clear();
        for (const Column& column : columns) {
            values.push_back(FieldValue{column.field->name, column.of(i)});
        }
        component->insert(world, entities[i], values);
    }
}

void read_world(StateReader& reader, const App& app, ecs::World& world, Notes& notes) {
    StateReader entities = reader.block();
    world.load_entities(entities);
    if (!entities.ok() || !entities.done()) {
        reader.fail();
    }
    while (reader.boolean()) {
        const std::string_view name = reader.text();
        StateReader component = reader.block();
        read_component(component, app, name, world, notes);
        if (!component.ok()) {
            reader.fail();
        }
    }
    while (reader.boolean()) {
        const std::string_view name = reader.text();
        StateReader resource = reader.block();
        const SavedStateType* type = app.saved_state(name);
        if (type == nullptr) {
            notes.add("the resource " + std::string(name) + " is gone");
            continue;
        }
        type->load(world, app.world(), resource);
        if (!resource.ok() || !resource.done()) {
            reader.fail();
        }
    }
}

/// The payload of the bytes, once its header, its size and its checksum were looked at.
SnapshotRefusal refusal_of(std::span<const std::byte> bytes) {
    const auto starts = [&bytes]() {
        return std::ranges::equal(bytes.first(magic.size()), std::as_bytes(std::span(magic)));
    };
    if (bytes.size() < header_size || !starts()) {
        return SnapshotRefusal::Damaged;
    }
    const auto written = get<std::uint32_t>(bytes, 8U);
    if (written < oldest_version || written > version) {
        return written > version ? SnapshotRefusal::Newer : SnapshotRefusal::TooOld;
    }
    const std::span<const std::byte> payload = bytes.subspan(header_size);
    if (get<std::uint64_t>(bytes, 12U) != payload.size() ||
        get<std::uint64_t>(bytes, 20U) != checksum_of(payload)) {
        return SnapshotRefusal::Damaged;
    }
    return SnapshotRefusal::None;
}

std::string_view reason_of(SnapshotRefusal refusal) {
    switch (refusal) {
    case SnapshotRefusal::Damaged:
        return "it is not a saved world, or it is damaged or cut short";
    case SnapshotRefusal::Newer:
        return "it was written by a newer version of the game";
    case SnapshotRefusal::TooOld:
        return "it was written by a version of the game that is too old";
    case SnapshotRefusal::None:
        break;
    }
    return {};
}

/// The texts, which come first; `at` is where the rest begins.
std::vector<std::string> read_texts(std::span<const std::byte> payload, std::size_t& at) {
    StateReader reader(payload);
    std::vector<std::string> texts;
    const std::size_t count = reader.count();
    for (std::size_t i = 0; i < count && reader.ok(); i += 1U) {
        const std::size_t size = reader.count();
        std::string& text = texts.emplace_back();
        text.reserve(size);
        for (std::size_t c = 0; c < size; c += 1U) {
            text.push_back(static_cast<char>(reader.byte()));
        }
    }
    at = reader.ok() ? payload.size() - reader.left() : payload.size();
    return texts;
}

} // namespace

Snapshot take_snapshot(const App& app) {
    Snapshot snapshot;
    const auto* names = app.world().resource<ListNames>();
    StateWriter writer([names](std::string_view list, std::size_t index) {
        return names == nullptr ? std::string_view{} : names->name(list, index);
    });
    writer.block([&app](StateWriter& out) { app.world().save_entities(out); });
    write_components(writer, app, snapshot.problems);
    write_resources(writer, app, snapshot.problems);

    StateWriter texts;
    texts.number(writer.texts().size());
    for (const std::string& text : writer.texts()) {
        texts.number(text.size());
        texts.append(std::as_bytes(std::span<const char>(text)));
    }
    texts.append(writer.bytes());

    std::vector<std::byte>& bytes = snapshot.bytes;
    bytes.reserve(header_size + texts.bytes().size());
    std::ranges::copy(std::as_bytes(std::span(magic)), std::back_inserter(bytes));
    put(bytes, version);
    put(bytes, static_cast<std::uint64_t>(texts.bytes().size()));
    put(bytes, checksum_of(texts.bytes()));
    bytes.insert(bytes.end(), texts.bytes().begin(), texts.bytes().end());
    return snapshot;
}

SnapshotRefusal check_snapshot(std::span<const std::byte> bytes) {
    return refusal_of(bytes);
}

SnapshotRead restore_snapshot(App& app, std::span<const std::byte> bytes) {
    SnapshotRead result;
    if (const SnapshotRefusal refusal = refusal_of(bytes); refusal != SnapshotRefusal::None) {
        result.error = reason_of(refusal);
        return result;
    }
    const std::span<const std::byte> payload = bytes.subspan(header_size);
    std::size_t at = 0U;
    const std::vector<std::string> texts = read_texts(payload, at);
    Places places(app.world().resource<ListNames>());
    const StateReader::PlaceOf place_of = [&places](std::string_view list, std::string_view name) {
        return places.of(list, name);
    };
    StateReader reader(payload.subspan(at), texts, &place_of);
    ecs::World next;
    Notes notes;
    read_world(reader, app, next, notes);
    if (!reader.ok() || !reader.done()) {
        result.error = "it is damaged";
        return result;
    }
    app.world().become(std::move(next));
    result.notes = std::move(notes.lines);
    return result;
}

} // namespace ge::app
