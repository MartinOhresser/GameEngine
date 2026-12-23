#pragma once

// The ground of the 3D world, for whoever stands on it: a module that makes a relief publishes it
// here, and those that place, stop or grow things on it ask how high it is and which way it faces,
// without knowing which module made it. Header only.

#include "ge/core/hash.hpp"
#include "ge/core/height_field.hpp"
#include "ge/core/math3d.hpp"
#include "ge/core/state.hpp"
#include "ge/ecs/entity.hpp"
#include "ge/ecs/world.hpp"

#include <algorithm>
#include <cstdint>
#include <memory>
#include <optional>
#include <vector>

namespace ge::mod::transform3d {

/// The reliefs of the world, each with the entity it belongs to. A resource made again from the
/// components of its entities whenever they change: it takes no part in the fingerprint.
struct Ground {
    static constexpr AfterLoad after_load = AfterLoad::Remade;

    struct Relief {
        ecs::Entity entity;
        std::shared_ptr<const HeightField> field;
    };
    std::vector<Relief> reliefs;
    /// Goes up every time a relief changes: what was computed from the ground is then out of date.
    std::uint64_t version = 0;

    /// The relief of `entity`, or null.
    [[nodiscard]] const HeightField* of(ecs::Entity entity) const noexcept {
        const auto found = std::ranges::find_if(
            reliefs, [entity](const Relief& relief) { return relief.entity == entity; });
        return found == reliefs.end() ? nullptr : found->field.get();
    }

    /// The highest relief at (x, z) in world units, or null where there is none.
    [[nodiscard]] const HeightField* at(float x, float z) const noexcept {
        const HeightField* best = nullptr;
        float highest = 0.0F;
        for (const Relief& relief : reliefs) {
            const std::optional<float> height = relief.field->height(x, z);
            if (height.has_value() && (best == nullptr || *height > highest)) {
                best = relief.field.get();
                highest = *height;
            }
        }
        return best;
    }

    void hash(Hasher& /*hasher*/) const noexcept {}
};

/// How high the ground is at (x, z) in world units; nothing where there is no relief.
[[nodiscard]] inline std::optional<float> ground_height(const ecs::World& world, float x, float z) {
    const auto* ground = world.resource<Ground>();
    const HeightField* field = ground == nullptr ? nullptr : ground->at(x, z);
    return field == nullptr ? std::nullopt : field->height(x, z);
}

/// The direction the ground faces at (x, z): straight up where there is no relief.
[[nodiscard]] inline Vec3 ground_normal(const ecs::World& world, float x, float z) {
    const auto* ground = world.resource<Ground>();
    const HeightField* field = ground == nullptr ? nullptr : ground->at(x, z);
    return field == nullptr ? Vec3{0.0F, 1.0F, 0.0F} : field->normal(x, z);
}

} // namespace ge::mod::transform3d
