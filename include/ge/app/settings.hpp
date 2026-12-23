#pragma once

#include "ge/core/state.hpp"

#include <cstdint>
#include <map>
#include <string>
#include <string_view>

namespace ge::app {

/// What the player chose in the options of a game (the size of the window, the volume of the
/// music, the keys), as a resource of the world: values under a name, kept in their own file
/// between two runs of the program, apart from the save data (a new game forgets the save, not
/// the options).
///
/// The simulation reads and writes them (an options menu, module `settings`) and the host
/// applies them between two frames: the backend's window, frame rate and sound, the keys of the
/// input map. They are not part of the world's state (not hashed): a scenario starts with the
/// manifest's `settings` and nothing else.
///
/// A value is a text; most are whole numbers. What the player chose is kept apart from the
/// defaults of the game (the manifest's `settings`): only the choices are saved, so a new version
/// of the game can change its defaults.
class Settings {
public:
    /// They have their own file.
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    /// The value under `key`: the player's choice, else the game's default, else empty.
    [[nodiscard]] std::string_view get(std::string_view key) const;

    /// The value under `key` as a whole number, `fallback` when there is none or it is not one.
    [[nodiscard]] std::int64_t get_int(std::string_view key, std::int64_t fallback = 0) const;

    /// True when the player chose a value, or the game gave a default.
    [[nodiscard]] bool has(std::string_view key) const;

    /// True only when the player chose a value.
    [[nodiscard]] bool chosen(std::string_view key) const;

    /// The player chooses `value`. Settings become dirty (to be saved) and change revision
    /// (to be applied) only when the value really changes.
    void set(std::string_view key, std::string_view value);
    void set_int(std::string_view key, std::int64_t value);

    /// Forgets the player's choice: the default counts again.
    void forget(std::string_view key);

    /// Forgets every choice whose name starts with `prefix` (all of them for an empty prefix).
    void forget_all(std::string_view prefix = {});

    /// The value used when the player chose nothing. Not saved; changes the revision.
    void set_default(std::string_view key, std::string_view value);

    /// True when a choice changed since the last `mark_clean`: the file must be written.
    [[nodiscard]] bool dirty() const noexcept { return dirty_; }
    void mark_clean() noexcept { dirty_ = false; }

    /// Grows each time a value (a choice or a default) changes: the host applies the settings
    /// again when it differs from the revision it applied last.
    [[nodiscard]] std::uint64_t revision() const noexcept { return revision_; }

    /// The player's choices, one "name value" line each, sorted by name.
    [[nodiscard]] std::string to_text() const;

    /// Replaces the choices with what `to_text` wrote (the defaults stay). Lines that make no
    /// sense are skipped. The result is clean, and has a new revision.
    void from_text(std::string_view text);

    // --- The controls (keys and buttons) of the game ---

    /// Asks the host to take the next key or button the player presses as the new key of the
    /// control `control` (see `control_key`); Escape gives up. Empty: no request.
    void request_capture(std::string_view control) { capture_ = std::string(control); }
    [[nodiscard]] std::string_view capture() const noexcept { return capture_; }
    void clear_capture() { capture_.clear(); }

    /// What drives the control `control` right now, as the host knows it: its sources joined by
    /// commas ("key:left,key:q"), for an options menu to show. Empty when the control is unknown.
    /// Not a choice of the player: not saved, does not change the revision.
    void set_bound(std::string_view control, std::string_view sources);
    [[nodiscard]] std::string_view bound(std::string_view control) const;

private:
    std::map<std::string, std::string, std::less<>> chosen_;
    std::map<std::string, std::string, std::less<>> defaults_;
    std::map<std::string, std::string, std::less<>> bound_;
    std::string capture_;
    std::uint64_t revision_ = 0;
    bool dirty_ = false;
};

/// The names of the settings the hosts of the engine understand. A game may keep others of its
/// own: the host leaves them alone.
namespace setting {
/// How the game is shown on a computer: 0 full screen (the screen takes the size of
/// `display_size`), 1 in a window (of the size `display_size`), 2 a window without border that
/// covers the whole screen at its own size. Phones always fill the screen.
inline constexpr std::string_view display_mode = "display_mode";
/// The size, "1920 x 1080": an item of the runtime list `display_sizes`, which the host fills
/// with the sizes the screen offers. Empty or unknown: the screen's own size in full screen, the
/// game's size (made to fit the screen) in a window.
inline constexpr std::string_view display_size = "display_size";
/// 1: wait for the screen's refresh before showing a frame (no tearing); 0: do not.
inline constexpr std::string_view vsync = "vsync";
/// The most frames drawn in a second; 0 (or nothing): no limit. The simulation does not change:
/// it always runs at the game's tick rate.
inline constexpr std::string_view frame_rate = "frame_rate";
/// How large the interface is shown, in hundredths (from 50 to 200, 100 by default), in a game
/// whose drawing area follows the screen (`window.adapt` of the manifest).
inline constexpr std::string_view interface_size = "interface_size";
/// How fine the 3D picture is (ADR 0018): 0 no shadows and no glow, 1 light shadows, 2 sharp
/// shadows (the default on a computer), 3 the finest; a phone starts at 1.
inline constexpr std::string_view graphics_quality = "graphics_quality";
/// Volumes, from 0 (silent) to 100 (full, the default): of everything, of the music, of the
/// other sounds (`AudioDevice::set_mix`).
inline constexpr std::string_view volume_master = "volume_master";
inline constexpr std::string_view volume_music = "volume_music";
inline constexpr std::string_view volume_effects = "volume_effects";
/// The language: the number of one of the manifest's strings files, in the manifest's order.
inline constexpr std::string_view language = "language";
/// The runtime list (see `RuntimeLists`) the host fills with the sizes of the screen, largest
/// first, written as `display_size` wants them.
inline constexpr std::string_view display_sizes_list = "display_sizes";
} // namespace setting

/// The name of a control: an action of the game and the way it is pushed. A button, and the
/// positive side of an axis, is the action's name ("jump", "move_x"); the negative side of an
/// axis ends with "-" ("move_x-"). The keys chosen for it are kept under "input." + this name.
[[nodiscard]] std::string control_name(std::string_view action, bool negative);

/// The name the player's keys for the control are kept under: "input.move_x-".
[[nodiscard]] std::string control_key(std::string_view control);

} // namespace ge::app
