#pragma once

#include "ge/core/state.hpp"

#include <cstdint>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::app {

/// One entity to create from a prefab of the game while it runs.
struct SpawnRequest {
    /// The prefab: its index in the game's `prefab` list (a `"ref": "prefab"` field holds it).
    std::uint32_t prefab = 0;
    /// Where it appears (its `transform2d.Position`, when the game uses that module).
    float x = 0.0F;
    float y = 0.0F;
    /// Replaces the prefab's `transform2d.Velocity` when `has_velocity` is true.
    bool has_velocity = false;
    float vx = 0.0F;
    float vy = 0.0F;
    /// The entity that asks for this one (`Entity::to_link`), 0 for none. The new
    /// entity gets it as its `transform2d.Owner` when the game uses that module: a bar
    /// that belongs to a monster, a bullet that belongs to its gun.
    std::uint64_t owner = 0;
    /// Fields set once it is made, on it and on its parts that have them: (a field of the
    /// `FieldTable`, its value). A world laid out at random gets its own seed, size or colour.
    std::vector<std::pair<std::uint32_t, double>> fields;
    /// Number fields multiplied once it is made (after `fields`), on it and on its parts that have
    /// them: (a field of the `FieldTable`, the factor). Whole numbers are rounded. The same prefab,
    /// stronger, larger or faster.
    std::vector<std::pair<std::uint32_t, double>> factors;
};

/// Entities that systems want created from prefabs: a generator of platforms,
/// a gun, an explosion. The app creates them between two ticks through its
/// prefab spawner, so nothing appears in the middle of a tick; a scene change
/// drops the requests that were not served yet.
struct SpawnRequests {
    static constexpr std::string_view saved_as = "app.SpawnRequests";
    void save(StateWriter& writer) const;
    void load(StateReader& reader);

    std::vector<SpawnRequest> queue;

    void spawn(std::uint32_t prefab, float x, float y) {
        queue.push_back(SpawnRequest{prefab, x, y, false, 0.0F, 0.0F, 0U, {}, {}});
    }

    /// Like `spawn`, for an entity that belongs to `owner` (a link, see `Entity::to_link`).
    void spawn_owned(std::uint32_t prefab, float x, float y, std::uint64_t owner) {
        queue.push_back(SpawnRequest{prefab, x, y, false, 0.0F, 0.0F, owner, {}, {}});
    }

    void spawn_moving(std::uint32_t prefab, float x, float y, float vx, float vy) {
        queue.push_back(SpawnRequest{prefab, x, y, true, vx, vy, 0U, {}, {}});
    }

    /// Like `spawn`, with fields set on it (and its parts) once it is made.
    void spawn_with(std::uint32_t prefab, float x, float y,
                    std::vector<std::pair<std::uint32_t, double>> fields) {
        queue.push_back(SpawnRequest{prefab, x, y, false, 0.0F, 0.0F, 0U, std::move(fields), {}});
    }
};

} // namespace ge::app
