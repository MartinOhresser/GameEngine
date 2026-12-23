#pragma once

// Playing one game on a backend that already has a window: what `geplay` does for
// the game it was given, and what the launcher does for the game that was chosen.

#include "ge/game/runtime.hpp"
#include "ge/platform/backend.hpp"

#include <cstdint>
#include <functional>
#include <iosfwd>
#include <span>
#include <string>
#include <vector>

namespace ge::platform::sdl {

struct PlayOptions {
    /// Stop after this many frames; 0 means until the player leaves.
    std::uint64_t max_frames = 0;
    /// A window size other than the one of the manifest's `window`; 0 keeps it.
    int width = 0;
    int height = 0;
    /// The size of the window itself, whatever the game's drawing area: a game that follows the
    /// screen takes its shape (`geplay --window 360x800` tries a phone). 0 leaves the window as it
    /// is.
    int window_width = 0;
    int window_height = 0;
    /// The file the game keeps what must last between two runs in (high scores);
    /// nothing is read or written when empty.
    std::string save_path;
    /// The file the player's options are kept in (`app::Settings`): the size of the window, the
    /// volumes, the keys. Nothing is read or written when empty.
    std::string settings_path;
    /// The file the saved game is kept in (`app::SavedGame`), the one before beside it. Nothing is
    /// kept when empty: it lasts as long as the program.
    std::string saved_game_path;
    /// A scenario of the game (its name) to play instead of the start: its scene, and its
    /// scripted inputs at their ticks (the player's own still count). Its checks are not run:
    /// `gerun --test` does that; this is to see it happen. Empty: the game as it starts.
    std::string scenario;
    /// A scene of the game (its name) to start in instead of the manifest's, to try a level.
    /// Empty: as the game (or the scenario) says.
    std::string scene;
    /// Called after every frame, once it is drawn (a caller that captures frames). Nothing when
    /// empty.
    std::function<void(app::App&)> after_frame;
    /// Called once the ticks of a frame have run, before it is drawn (LoopOptions::before_draw).
    std::function<void(app::App&)> before_draw;
    /// Called once the run is over, the game still there, after what it saves is written.
    std::function<void(app::App&)> at_end;
    /// Where to write how long frames take (LoopOptions::stats); nowhere when null.
    std::ostream* stats = nullptr;
    /// Raw sources that leave the game for the host (the way back to a launcher): Escape, the
    /// Back button of Android, and the back button of a gamepad.
    std::vector<std::string> back_sources = {"key:escape", "key:ac_back", "pad:back"};
    /// Whether the host is a phone or a tablet: closing a game is then the system's job, so the
    /// "Quit" buttons of the game do nothing (module `host`).
#ifdef __ANDROID__
    bool mobile = true;
#else
    bool mobile = false;
#endif
};

struct PlayResult {
    /// False when the game could not start (problems were written to `err`).
    bool started = false;
    LoopResult loop;
    std::uint64_t ticks = 0;
};

/// The file `name` in the folder of the file `path`; nowhere (empty) when `path` is.
[[nodiscard]] std::string beside(const std::string& path, const std::string& name);

/// The size of the window a game asks for, `options` first.
[[nodiscard]] std::pair<int, int> window_size_of(const game::LoadedGame& loaded,
                                                 const PlayOptions& options);

/// Starts `loaded` (a valid game read from `manifest_path`) on `backend` and plays it
/// until the player leaves, closes the window, or `max_frames` is reached. It starts
/// the backend's assets afresh, gives the window the game's size, loads the sounds
/// (the .wav and .mp3 files of the game's `sounds/` directory) and the atlases, and keeps the
/// save data. It does not restore the window afterwards: that is the host's business.
PlayResult play_loaded(Backend& backend, const game::LoadedGame& loaded,
                       const std::string& manifest_path, std::span<const game::ModuleEntry> modules,
                       const PlayOptions& options, std::ostream& err);

} // namespace ge::platform::sdl
