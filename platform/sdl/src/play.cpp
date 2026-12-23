#include "ge/platform/sdl/play.hpp"

#include "ge/app/host.hpp"
#include "ge/app/input.hpp"
#include "ge/app/save.hpp"
#include "ge/app/settings.hpp"
#include "ge/app/viewport.hpp"
#include "ge/core/path.hpp"
#include "ge/platform/sdl/assets.hpp"

#include <algorithm>
#include <chrono>
#include <fstream>
#include <iterator>
#include <optional>
#include <ostream>
#include <string_view>
#include <utility>

namespace ge::platform::sdl {

namespace {

std::optional<std::string> read_text(const std::string& path) {
    std::ifstream stream(core::path_from_utf8(path), std::ios::binary);
    if (!stream) {
        return std::nullopt;
    }
    return std::string(std::istreambuf_iterator<char>(stream), std::istreambuf_iterator<char>());
}

void write_text(const std::string& path, const std::string& text, std::ostream& err) {
    std::ofstream stream(core::path_from_utf8(path), std::ios::binary | std::ios::trunc);
    stream << text;
    if (!stream) {
        err << "cannot write the save file " << path << '\n';
    }
}

/// The .wav and .mp3 files of `<game directory>/sounds`, each named by its file name without
/// extension.
void load_sounds(Backend& backend, const std::string& manifest_path, std::ostream& err) {
    const std::size_t slash = manifest_path.find_last_of("/\\");
    const std::string folder =
        slash == std::string::npos ? std::string() : manifest_path.substr(0, slash + 1);
    for (const std::string& file : list_game_files(folder)) {
        constexpr std::string_view directory = "sounds/";
        constexpr std::size_t extension = 4; // ".wav", ".mp3"
        const bool is_sound = file.starts_with(directory) &&
                              (file.ends_with(".wav") || file.ends_with(".mp3")) &&
                              file.find('/', directory.size()) == std::string::npos;
        if (!is_sound) {
            continue;
        }
        const std::string name =
            file.substr(directory.size(), file.size() - directory.size() - extension);
        std::string error;
        if (!backend.load_sound(name, folder + file, error)) {
            err << manifest_path << ": " << error << '\n';
        }
    }
}

/// A window that stays black is baffling, so say why when nothing can draw.
void warn_if_nothing_draws(const game::LoadedGame& loaded, const std::string& manifest_path,
                           std::ostream& err) {
    const auto& used = loaded.game.manifest.modules;
    const bool can_draw = std::ranges::any_of(used, [](const std::string& name) {
        return name == "debug_draw" || name == "sprite2d" || name == "mesh3d";
    });
    if (!can_draw) {
        err << manifest_path << ": note: the game uses no drawing module (debug_draw, "
            << "sprite2d or mesh3d), so the window will stay empty\n";
    }
}

/// Writes the save if it changed since it was last written.
void write_save(app::App& app, const std::string& path, std::ostream& err) {
    auto* save = app.world().resource<app::SaveData>();
    if (!path.empty() && save != nullptr && save->dirty()) {
        write_text(path, save->to_text(), err);
        save->mark_clean();
    }
}

/// How often, at most, the save goes to the disk while a game runs: a game whose numbers change
/// every frame (a score that keeps counting) would otherwise write it sixty times a second. What
/// is left is written when the loop ends.
constexpr std::chrono::milliseconds save_every{1000};

/// Reads the save file and the file of the options into the game, and arranges for each to be
/// written when it changes.
void keep_save_data(app::App& app, const std::string& path, const std::string& settings_path,
                    LoopOptions& options, std::ostream& err) {
    if (!path.empty()) {
        if (const std::optional<std::string> text = read_text(path); text) {
            app.world().resource<app::SaveData>()->from_text(*text);
        }
    }
    if (!settings_path.empty()) {
        if (const std::optional<std::string> text = read_text(settings_path); text) {
            app.world().resource<app::Settings>()->from_text(*text);
        }
    }
    if (path.empty() && settings_path.empty()) {
        return;
    }
    options.after_frame = [path, settings_path, &err,
                           last =
                               std::chrono::steady_clock::time_point{}](app::App& running) mutable {
        if (const auto now = std::chrono::steady_clock::now(); now - last >= save_every) {
            auto* save = running.world().resource<app::SaveData>();
            if (save != nullptr && save->dirty()) {
                last = now;
            }
            write_save(running, path, err);
        }
        auto* settings = running.world().resource<app::Settings>();
        if (!settings_path.empty() && settings != nullptr && settings->dirty()) {
            write_text(settings_path, settings->to_text(), err);
            settings->mark_clean();
        }
    };
}

/// A scenario starts from what it says was saved (as gerun --test plays it).
void fill_save(app::App& app, const game::ScenarioData* scenario) {
    auto* save = app.world().resource<app::SaveData>();
    if (save == nullptr || scenario == nullptr) {
        return;
    }
    for (const auto& [key, value] : scenario->save) {
        save->set(key, value);
    }
}

/// What the scenario presses, tick after tick (nothing without one).
void script_inputs(app::App& app, const game::ScenarioData* scenario) {
    auto* script = app.world().resource<app::ScriptedInput>();
    if (script == nullptr || scenario == nullptr) {
        return;
    }
    for (const auto& input : scenario->inputs) {
        script->add(input.tick, input.action, input.value);
    }
}

} // namespace

std::pair<int, int> window_size_of(const game::LoadedGame& loaded, const PlayOptions& options) {
    const int width =
        options.width > 0 ? options.width : static_cast<int>(loaded.game.manifest.window_width);
    const int height =
        options.height > 0 ? options.height : static_cast<int>(loaded.game.manifest.window_height);
    return {width, height};
}

/// Makes `game` start in `scene`, through the copy `started`; false when it has no such scene.
bool start_in(const std::string& scene, const game::Game*& game, game::Game& started) {
    if (game->find_scene(scene) == nullptr) {
        return false;
    }
    if (game != &started) {
        started = *game;
    }
    started.manifest.start_scene = scene;
    game = &started;
    return true;
}

/// Loads the atlases and the models of a game; false, with their problems written, when one fails.
bool load_pictures(Backend& backend, const game::LoadedGame& loaded,
                   const std::string& manifest_path, std::ostream& err) {
    std::vector<std::string> problems = game::load_atlases(loaded.game, *backend.renderer());
    for (std::string& problem : game::load_models(loaded.game, *backend.renderer())) {
        problems.push_back(std::move(problem));
    }
    for (const std::string& problem : problems) {
        err << manifest_path << ": " << problem << '\n';
    }
    return problems.empty();
}

PlayResult play_loaded(Backend& backend, const game::LoadedGame& loaded,
                       const std::string& manifest_path, std::span<const game::ModuleEntry> modules,
                       const PlayOptions& options, std::ostream& err) {
    PlayResult result;
    app::App app;
    // A scenario starts the game in its own scene.
    const game::ScenarioData* scenario = nullptr;
    game::Game started;
    const game::Game* game = &loaded.game;
    if (!options.scenario.empty()) {
        const auto& all = loaded.game.scenarios;
        const auto found = std::ranges::find_if(
            all, [&options](const auto& one) { return one.name == options.scenario; });
        if (found == all.end()) {
            err << manifest_path << ": no scenario is named \"" << options.scenario << "\"\n";
            return result;
        }
        scenario = &*found;
        started = loaded.game;
        if (!scenario->scene.empty()) {
            started.manifest.start_scene = scenario->scene;
        }
        game = &started;
    }
    if (!options.scene.empty() && !start_in(options.scene, game, started)) {
        err << manifest_path << ": no scene is named \"" << options.scene << "\"\n";
        return result;
    }
    const game::SetupResult setup = game::setup_game(app, *game, modules);
    for (const std::string& problem : setup.problems) {
        err << manifest_path << ": " << problem << '\n';
    }
    if (!setup.ok()) {
        return result;
    }
    script_inputs(app, scenario);
    if (auto* host = app.world().resource<app::HostInfo>(); host != nullptr) {
        host->mobile = options.mobile;
    }
    const auto [width, height] = window_size_of(loaded, options);
    // The interface anchors itself to the real size of the window.
    app.world().insert_resource(
        app::Viewport{static_cast<std::uint32_t>(width), static_cast<std::uint32_t>(height)});

    backend.reset_assets();
    // A game that draws in 3D (ADR 0016) asks for it before its pictures are loaded; a 2D game
    // keeps the renderer it always had.
    const auto& used = loaded.game.manifest.modules;
    backend.use_3d(std::ranges::find(used, std::string_view("mesh3d")) != used.end() ||
                   std::ranges::find(used, std::string_view("model3d")) != used.end());
    backend.resize(width, height);
    // A game that asked for it fills any screen, unless the caller fixed the size (`--size`).
    const game::Manifest& manifest = loaded.game.manifest;
    if (manifest.window_adapt && options.width <= 0 && options.height <= 0) {
        backend.adapt_view(manifest.window_min_aspect, manifest.window_max_aspect);
    }
    if (options.window_width > 0 && options.window_height > 0) {
        backend.set_window_size(options.window_width, options.window_height);
    }
    load_sounds(backend, manifest_path, err);
    warn_if_nothing_draws(loaded, manifest_path, err);
    if (!load_pictures(backend, loaded, manifest_path, err)) {
        return result;
    }

    LoopOptions loop;
    loop.max_frames = options.max_frames;
    loop.back_sources = options.back_sources;
    loop.stats = options.stats;
    // A window whose size the caller fixed (a phone tried on a computer) stays as it was asked.
    loop.apply_display = options.width <= 0 && options.height <= 0 && options.window_width <= 0 &&
                         options.window_height <= 0;
    keep_save_data(app, options.save_path, options.settings_path, loop, err);
    fill_save(app, scenario);
    if (options.after_frame) {
        loop.after_frame = [kept = std::move(loop.after_frame),
                            extra = options.after_frame](app::App& running) {
            if (kept) {
                kept(running);
            }
            extra(running);
        };
    }
    loop.before_draw = options.before_draw;
    result.started = true;
    // A scenario is played as it was written: the mouse that passes over the window, say, would
    // turn the eyes of its player.
    const InputMap untouched;
    result.loop = run_loop(app, backend, scenario != nullptr ? untouched : loaded.game.input, loop);
    write_save(app, options.save_path, err);
    result.ticks = app.tick_count();
    if (options.at_end) {
        options.at_end(app);
    }
    return result;
}

} // namespace ge::platform::sdl
