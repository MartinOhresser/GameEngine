#pragma once

// The maps of the influence module, for other modules to read (and to draw in colours). Header
// only, so that a module that depends on influence reads them without a call into it.

#include "ge/core/hash.hpp"
#include "ge/core/state.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/grid2d/cells.hpp"

#include <algorithm>
#include <cstdint>
#include <map>
#include <optional>
#include <vector>

namespace ge::mod::influence {

/// One map as it was last worked out: the board it lies on and a value per cell, row by row.
struct LayerMap {
    grid2d::Layout layout;
    std::vector<float> values;

    /// The value at a point of the world: that of its cell, or of the nearest cell when it is
    /// off the board (or in the space between two cells).
    [[nodiscard]] float at(float x, float y) const {
        if (values.empty()) {
            return 0.0F;
        }
        const std::int32_t col = std::clamp(layout.col_at(x), 0, layout.columns - 1);
        const std::int32_t row = std::clamp(layout.row_at(y), 0, layout.rows - 1);
        return values[layout.index(col, row)];
    }
};

/// The maps of the game, by layer. They are worked out from the entities (Sources, Mixes), so
/// they stay out of the fingerprint of the world.
struct Maps {
    static constexpr AfterLoad after_load = AfterLoad::Remade;

    std::map<std::uint32_t, LayerMap> layers;

    void hash(Hasher& /*hasher*/) const noexcept {}
};

/// The map of a layer, or nothing before it was first worked out.
[[nodiscard]] inline const LayerMap* map_of(const ecs::World& world, std::uint32_t layer) {
    const auto* maps = world.resource<Maps>();
    if (maps == nullptr) {
        return nullptr;
    }
    const auto found = maps->layers.find(layer);
    return found == maps->layers.end() ? nullptr : &found->second;
}

/// The value of a layer at a point of the world, or nothing before the map was worked out.
[[nodiscard]] inline std::optional<float> value_at(const ecs::World& world, std::uint32_t layer,
                                                   float x, float y) {
    const LayerMap* map = map_of(world, layer);
    if (map == nullptr || map->values.empty()) {
        return std::nullopt;
    }
    return map->at(x, y);
}

} // namespace ge::mod::influence
