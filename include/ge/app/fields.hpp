#pragma once

#include "ge/app/module.hpp"
#include "ge/core/state.hpp"
#include "ge/ecs/entity.hpp"
#include "ge/ecs/world.hpp"

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace ge::app {

/// One field of one component, with the qualified name a game file uses for it:
/// "module.Component.field".
struct FieldEntry {
    std::string name;
    const ComponentInfo* component = nullptr;
    std::string field;
};

/// Every field of the installed modules, sorted by qualified name. A field with
/// `"ref": "field"` holds an index into it, and the game's own `field` list
/// (see `Game::ref_names`) has the same names in the same order: that is how a
/// text or a bar shows a number of the game (a score, a life) without code.
struct FieldTable {
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    std::vector<FieldEntry> entries;
};

/// The number in the field number `field` of `table`, on `entity` (a bool as 0 or 1); nothing
/// when there is no such field or the entity has not that component.
[[nodiscard]] inline std::optional<double> number_in(const ecs::World& world,
                                                     const FieldTable* table, ecs::Entity entity,
                                                     std::uint32_t field) {
    if (table == nullptr || field >= table->entries.size()) {
        return std::nullopt;
    }
    const FieldEntry& entry = table->entries[field];
    if (entry.component == nullptr || entry.component->read == nullptr) {
        return std::nullopt;
    }
    const auto value = entry.component->read(world, entity, entry.field);
    return value ? std::optional<double>(scalar_as<double>(*value)) : std::nullopt;
}

} // namespace ge::app
