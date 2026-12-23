#pragma once

#include "ge/app/render.hpp"
#include "ge/core/hash.hpp"
#include "ge/core/state.hpp"
#include "ge/ecs/world.hpp"

#include <cstdint>
#include <map>

namespace ge::mod::sprite2d {

/// Pictures made while the game runs (app::Renderer::set_image).
///
/// Every module that makes some takes their numbers here (`take`), so that two of them never
/// give the same number to two pictures. A module that makes the picture of one entity (a plant
/// grown from its seed, a thing cut into pieces) puts it in `of_entity`: that entity's Sprite
/// then shows it in place of its atlas and frame, with all the rest of the Sprite (its size,
/// pivot, layer, colour, turn). An entity listed with 0 is not drawn: its picture is not made yet.
///
/// Presentation only: it takes no part in the world fingerprint.
struct MadePictures {
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    int next = app::Renderer::first_made_image;
    std::map<std::uint64_t, int> of_entity; ///< By the entity's link.

    /// A number no picture made while the game runs had before.
    [[nodiscard]] int take() noexcept {
        const int number = next;
        next += 1;
        return number;
    }

    void hash(Hasher& /*hasher*/) const noexcept {}
};

/// The world's list of made pictures, made on first use.
inline MadePictures& made_pictures(ecs::World& world) {
    if (auto* made = world.resource<MadePictures>(); made != nullptr) {
        return *made;
    }
    return world.insert_resource(MadePictures{});
}

} // namespace ge::mod::sprite2d
