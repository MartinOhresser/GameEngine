#pragma once

#include "ge/app/app.hpp"
#include "ge/app/lists.hpp"
#include "ge/app/render.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/text.hpp"
#include "ge/game/game.hpp"

#include <span>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::game {

/// A module that is linked into the program: what its generated code offers.
struct ModuleEntry {
    const app::ModuleInfo& (*info)();
    void (*install)(app::App&);
};

/// The catalog of the linked modules, for validating a game inside the program.
[[nodiscard]] Catalog catalog_of(std::span<const ModuleEntry> modules);

/// The installed component named "module.Component", or null.
[[nodiscard]] const app::ComponentInfo* find_component_info(const app::App& app,
                                                            std::string_view qualified);

struct SetupResult {
    /// The named entities of the scene, in file order.
    std::vector<std::pair<std::string, ecs::Entity>> named;
    /// Anything that went wrong; empty when the game is ready to run.
    std::vector<std::string> problems;

    [[nodiscard]] bool ok() const noexcept { return problems.empty(); }

    /// The entity with this name in the scene, or a null entity.
    [[nodiscard]] ecs::Entity find(std::string_view name) const;
};

/// Replaces the entities of the running game with those of scene number
/// `scene` (its index in the manifest's order), except the ones with a
/// `scene_switch.Persistent` (all of them go too when the `SceneRequest` is
/// `fresh`). The app does this by itself, between two ticks, when a system
/// leaves a `SceneRequest`.
void change_scene(app::App& app, const Game& game, std::uint32_t scene);

/// Creates the entity a `SpawnRequest` asks for: the components of the prefab,
/// then the position (and velocity) of the request. The app does this by
/// itself, between two ticks, for the requests that systems leave in
/// `SpawnRequests`.
void spawn_prefab(app::App& app, const Game& game, const app::SpawnRequest& request);

/// The game's lists (the built-in ones and its own `lists`), by name.
[[nodiscard]] app::ListNames list_names_of(const Game& game);

/// The words of the language in use and the fonts of the game's atlases.
[[nodiscard]] app::TextTable text_table_of(const Game& game);

/// Prepares `app` to run a validated game: sets the tick rate and the seed,
/// installs the modules the manifest lists (dependencies first, whatever order
/// the manifest gives), applies the manifest's params, and creates the entities
/// of the start scene.
[[nodiscard]] SetupResult setup_game(app::App& app, const Game& game,
                                     std::span<const ModuleEntry> available);

/// Creates the entities of a scene, with the prefabs applied. The modules the
/// game uses must be installed in `app`.
[[nodiscard]] SetupResult spawn_scene(app::App& app, const Game& game, std::string_view scene);

/// Gives the renderer the pictures of the game's atlases, in manifest order (an
/// atlas's position is the index that `Sprite.atlas` holds). Returns what went
/// wrong, one message per atlas it could not load; an empty list means all
/// loaded.
[[nodiscard]] std::vector<std::string> load_atlases(const Game& game, app::Renderer& renderer);

/// Gives the renderer the game's 3D models, in manifest order (a model's position is the index
/// that `model3d.Model.model` holds). Returns what went wrong, one message per model it could not
/// use; an empty list means all are ready.
[[nodiscard]] std::vector<std::string> load_models(const Game& game, app::Renderer& renderer);

} // namespace ge::game
