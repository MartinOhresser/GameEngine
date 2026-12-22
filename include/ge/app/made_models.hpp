#pragma once

// 3D models made by code while the game runs (a small shape for particles, a piece of terrain, a
// surface of water), next to those of the game's files. They are drawn like any other
// (`Renderer::draw_model`), with the same instancing.

#include "ge/app/lists.hpp"
#include "ge/app/model.hpp"
#include "ge/app/render.hpp"
#include "ge/core/hash.hpp"
#include "ge/ecs/world.hpp"

#include <memory>
#include <string>
#include <utility>

namespace ge::app {

/// Which indices the models made while the game runs took, so that two modules never take the
/// same: they follow the game's own models (its "model" list). A resource of the world,
/// presentation only.
struct MadeModels {
    int count = 0; ///< How many were made.

    void hash(Hasher& /*hasher*/) const noexcept {}
};

/// Gives the renderer a model made by code, and the index `ModelCommand::model` draws it by; -1
/// when there is no renderer or it cannot use it. Make a model once and keep its index: to change
/// it, give the new one to `Renderer::load_model` under the same index.
[[nodiscard]] inline int add_made_model(ecs::World& world, std::shared_ptr<const ModelData> model) {
    auto* backend = world.resource<RenderBackend>();
    if (backend == nullptr) {
        return -1;
    }
    int first = 0;
    if (const auto* names = world.resource<ListNames>(); names != nullptr) {
        for (const auto& [list, items] : names->lists) {
            if (list == "model") {
                first = static_cast<int>(items.size());
            }
        }
    }
    auto* made = world.resource<MadeModels>();
    if (made == nullptr) {
        made = &world.insert_resource(MadeModels{});
    }
    const int index = first + made->count;
    std::string error;
    if (!backend->renderer().load_model(index, std::move(model), error)) {
        return -1;
    }
    made->count += 1;
    return index;
}

} // namespace ge::app
