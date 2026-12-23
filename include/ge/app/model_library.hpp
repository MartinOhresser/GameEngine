#pragma once

// The models of the game as the simulation and the drawing modules know them (ADR 0023): their
// animations and their sockets by the names of the game's lists. The renderer has its own copies.

#include "ge/app/model.hpp"
#include "ge/core/hash.hpp"
#include "ge/core/state.hpp"

#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace ge::app {

/// The models of the game's "model" list, by index. A resource put in the world when the game
/// starts, never changed: the same for every run of the game, it takes no part in the
/// fingerprint.
class ModelLibrary {
public:
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    ModelLibrary() = default;
    /// `animations` and `sockets` are the game's "model_animation" and "model_socket" lists: what
    /// a field with one of these refs holds is an index into them, whatever the model.
    ModelLibrary(std::vector<std::shared_ptr<const ModelData>> models,
                 const std::vector<std::string>& animations,
                 const std::vector<std::string>& sockets)
        : models_(std::move(models)) {
        for (const std::shared_ptr<const ModelData>& model : models_) {
            std::vector<int>& own = animations_.emplace_back();
            for (const std::string& name : animations) {
                own.push_back(model == nullptr ? -1 : model->animation(name));
            }
            std::vector<const ModelSocket*>& points = sockets_.emplace_back();
            for (const std::string& name : sockets) {
                points.push_back(model == nullptr ? nullptr : model->socket(name));
            }
        }
    }

    /// The model number `model`, or null.
    [[nodiscard]] const ModelData* model(std::uint32_t model) const noexcept {
        return model < models_.size() ? models_[model].get() : nullptr;
    }

    /// Where the animation `name` (an item of "model_animation") is among those of `model`; -1
    /// when the model has none of that name.
    [[nodiscard]] int animation(std::uint32_t model, std::uint32_t name) const noexcept {
        return model < animations_.size() && name < animations_[model].size()
                   ? animations_[model][name]
                   : -1;
    }

    /// The same as the animation itself, or null.
    [[nodiscard]] const ModelAnimation* find(std::uint32_t model,
                                             std::uint32_t name) const noexcept {
        const int index = animation(model, name);
        return index < 0 ? nullptr : &models_[model]->animations[static_cast<std::size_t>(index)];
    }

    /// The socket `name` (an item of "model_socket") of `model`, or null.
    [[nodiscard]] const ModelSocket* socket(std::uint32_t model,
                                            std::uint32_t name) const noexcept {
        return model < sockets_.size() && name < sockets_[model].size() ? sockets_[model][name]
                                                                        : nullptr;
    }

    void hash(Hasher& /*hasher*/) const noexcept {}

private:
    std::vector<std::shared_ptr<const ModelData>> models_;
    std::vector<std::vector<int>> animations_; ///< By model, then by name.
    std::vector<std::vector<const ModelSocket*>> sockets_;
};

} // namespace ge::app
