#pragma once

// Models made while the game runs (a piece of ground, a surface of water) rather than read from
// its files: which numbers `Renderer::load_model` gets for them.

#include "ge/app/lists.hpp"
#include "ge/core/hash.hpp"
#include "ge/core/state.hpp"
#include "ge/ecs/world.hpp"

#include <algorithm>
#include <string_view>
#include <vector>

namespace ge::app {

/// Gives out the numbers after those of the game's own models. Every module that makes models
/// takes its numbers here (`take`), so that two of them never use the same one, and gives them
/// back when it is done (`give_back`). A resource of the world; presentation only: not part of
/// the fingerprint.
struct MadeModels {
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    int next = -1;
    std::vector<int> free;

    [[nodiscard]] static int take(ecs::World& world) {
        auto* made = world.resource<MadeModels>();
        if (made == nullptr) {
            made = &world.insert_resource(MadeModels{});
        }
        if (made->next < 0) {
            made->next = count_of(world);
        }
        if (!made->free.empty()) {
            const int number = made->free.back();
            made->free.pop_back();
            return number;
        }
        made->next += 1;
        return made->next - 1;
    }

    static void give_back(ecs::World& world, int number) {
        if (auto* made = world.resource<MadeModels>(); made != nullptr && number >= 0) {
            made->free.push_back(number);
        }
    }

    void hash(Hasher& /*hasher*/) const noexcept {}

private:
    /// How many models the game's manifest lists.
    [[nodiscard]] static int count_of(const ecs::World& world) {
        const auto* names = world.resource<ListNames>();
        if (names == nullptr) {
            return 0;
        }
        const auto found = std::ranges::find_if(
            names->lists, [](const auto& list) { return list.first == "model"; });
        return found == names->lists.end() ? 0 : static_cast<int>(found->second.size());
    }
};

} // namespace ge::app
