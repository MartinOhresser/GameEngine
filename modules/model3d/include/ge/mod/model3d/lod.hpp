#pragma once

// The lighter versions of a model for when it is far: the files `<name>.lod1.glb` and
// `<name>.lod2.glb` of a game are the models `<name>.lod1` and `<name>.lod2` of its list. Whoever
// draws a model asks here which one to show at a distance. Header only.

#include "ge/app/lists.hpp"
#include "ge/core/hash.hpp"
#include "ge/core/state.hpp"
#include "ge/ecs/world.hpp"

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

namespace ge::mod::model3d {

/// For every model of the game, itself and its two lighter versions (the last one it has where
/// one is missing). A resource made once from the game's list; not part of the fingerprint.
struct ModelLevels {
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    std::vector<std::array<std::uint32_t, 3>> levels;

    void hash(Hasher& /*hasher*/) const noexcept {}

    /// The table of the world, made the first time.
    [[nodiscard]] static const ModelLevels& of(ecs::World& world) {
        if (const auto* made = world.resource<ModelLevels>(); made != nullptr) {
            return *made;
        }
        ModelLevels table;
        const auto* names = world.resource<app::ListNames>();
        if (names != nullptr) {
            const auto found = std::ranges::find_if(
                names->lists, [](const auto& list) { return list.first == "model"; });
            if (found != names->lists.end()) {
                table.fill(found->second);
            }
        }
        return world.insert_resource(std::move(table));
    }

    /// The version of `model` to draw `distance` away: itself nearer than `lod` (0: always), its
    /// first lighter version from there, its second from 2.5 times as far.
    [[nodiscard]] std::uint32_t at(std::uint32_t model, float distance, float lod) const noexcept {
        if (lod <= 0.0F || distance < lod || model >= levels.size()) {
            return model;
        }
        return distance < lod * 2.5F ? levels[model][1] : levels[model][2];
    }

private:
    void fill(const std::vector<std::string>& names) {
        const auto index_of = [&names](const std::string& name, std::uint32_t fallback) {
            const auto found = std::ranges::find(names, name);
            return found == names.end() ? fallback
                                        : static_cast<std::uint32_t>(found - names.begin());
        };
        for (std::size_t i = 0; i < names.size(); i += 1U) {
            const auto own = static_cast<std::uint32_t>(i);
            const std::uint32_t first = index_of(names[i] + ".lod1", own);
            levels.push_back({own, first, index_of(names[i] + ".lod2", first)});
        }
    }
};

} // namespace ge::mod::model3d
