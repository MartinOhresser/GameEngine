#pragma once

#include "ge/app/app.hpp"
#include "ge/app/audio.hpp"
#include "ge/app/render.hpp"
#include "ge/app/settings.hpp"
#include "ge/platform/input_map.hpp"

#include <chrono>
#include <cstdint>
#include <functional>
#include <iosfwd>
#include <map>
#include <memory>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::platform {

/// How the game is shown on a computer (`app::setting::display_mode`).
enum class DisplayMode : std::uint8_t {
    Fullscreen = 0, ///< The screen itself takes the size asked for.
    Windowed = 1,   ///< A window of the size asked for, with its border.
    Borderless = 2, ///< A window without border over the whole screen, at the screen's size.
};

/// What the options of the player ask of the screen, as the loop gives it to the backend.
struct DisplaySettings {
    DisplayMode mode = DisplayMode::Windowed;
    /// The size asked for, in pixels of the screen; 0 x 0: the screen's own size in full screen,
    /// the game's size (made to fit the screen) in a window.
    int width = 0;
    int height = 0;
    bool vsync = true;

    friend bool operator==(const DisplaySettings&, const DisplaySettings&) = default;
};

/// What the game needs from a machine: input, time, a screen, a speaker.
///
/// A window (SDL), a script and, later, a pad or a touch screen are all
/// backends. The game only sees actions, so it behaves the same with any of
/// them; that is what the tests of this layer check.
class Backend {
public:
    Backend() = default;
    Backend(const Backend&) = delete;
    Backend& operator=(const Backend&) = delete;
    Backend(Backend&&) = delete;
    Backend& operator=(Backend&&) = delete;
    virtual ~Backend() = default;

    /// Appends the raw input changes since the last call. Returns false when
    /// the player asked to stop (closed the window).
    virtual bool poll(std::vector<RawEvent>& events) = 0;

    /// Monotonic time since the backend started.
    [[nodiscard]] virtual std::chrono::nanoseconds now() = 0;

    /// Where the game draws.
    [[nodiscard]] virtual std::shared_ptr<app::Renderer> renderer() = 0;

    /// Where the game plays sounds.
    [[nodiscard]] virtual std::shared_ptr<app::AudioDevice> audio() = 0;

    /// Gives the window a new size (and the drawing the same view), as when a
    /// game asks for a different window than the launcher's. Backends without
    /// a window ignore it and return false.
    virtual bool resize(int width, int height) {
        (void)width;
        (void)height;
        return false;
    }

    /// Captures the pointer (`on`: hidden, kept in the window, only its motions reported, as
    /// `app::PointerCapture` asks) or lets it go. Backends without a mouse ignore it.
    virtual void capture_pointer(bool on) { (void)on; }

    /// Makes the drawing area follow the shape of the screen, from now on (until the next
    /// `resize`, which goes back to a fixed area): the short side keeps the size `resize` gave,
    /// the long one stretches (`adapted_view`) with aspects (width / height) from `min_aspect` to
    /// `max_aspect`. Backends without a window ignore it.
    virtual void adapt_view(float min_aspect, float max_aspect) {
        (void)min_aspect;
        (void)max_aspect;
    }

    /// Draws everything placed in the pixels of the game (the interface) `scale` times larger, by
    /// making the drawing area that follows the screen (`adapt_view`) that much smaller; kept from
    /// a half to twice, 1 until a call. A drawing area that does not follow the screen, and
    /// backends without a window, ignore it.
    virtual void scale_view(float scale) { (void)scale; }

    /// Gives the window itself this size in pixels, whatever the game's drawing area is: a game
    /// that follows the screen (`adapt_view`) then takes its shape, which is how a phone of any
    /// shape is tried on a computer. Backends without a window return false.
    virtual bool set_window_size(int width, int height) {
        (void)width;
        (void)height;
        return false;
    }

    /// The size of the drawing area right now, in the game's pixels, while it follows the screen
    /// (`adapt_view`); 0 x 0 when it does not.
    [[nodiscard]] virtual std::pair<int, int> view_size() const { return {0, 0}; }

    /// Starts again with an empty renderer and an empty sound bank, on the same
    /// window: what belongs to the window (and stays) is separated from what
    /// belongs to a game (atlases, sounds). A launcher calls it before each
    /// game and when it comes back. The previous renderer and audio keep
    /// working for whoever still holds them.
    virtual void reset_assets() {}

    /// Whether the next game draws in 3D (ADR 0016): called after `reset_assets`, before the game's
    /// atlases are loaded. A window backend then draws on the graphics card through SDL GPU when it
    /// can, and with its usual 2D renderer otherwise (the 3D projected by the processor); a game
    /// in 2D keeps the renderer it always had. Returns whether the 3D is drawn by the graphics
    /// card. Backends without a window remember it and return false.
    virtual bool use_3d(bool on) {
        (void)on;
        return false;
    }

    /// Loads a .wav or .mp3 file so that `AudioDevice::start` plays it under `name`. False, with
    /// `error` filled, when the backend has no sound or the file cannot be read.
    virtual bool load_sound(const std::string& name, const std::string& path, std::string& error) {
        (void)name;
        (void)path;
        error = "this backend plays no sound";
        return false;
    }

    /// How fine the 3D picture is drawn (`app::setting::graphics_quality`, 0 to 3). A backend
    /// that draws no 3D ignores it.
    virtual void set_graphics_quality(int /*level*/) {}

    /// Shows the game as the player's options say: full screen, in a window or without border,
    /// at a size, waiting for the screen's refresh or not. A phone always fills its screen.
    /// Backends without a window ignore it and return false.
    virtual bool apply_display(const DisplaySettings& display) {
        (void)display;
        return false;
    }

    /// The sizes the screen can take in full screen, largest first, each once; empty when the
    /// backend has no screen.
    [[nodiscard]] virtual std::vector<std::pair<int, int>> display_sizes() const { return {}; }

    /// Waits this long (a little less is fine, never much more): how the loop keeps to the most
    /// frames a second the player allowed.
    virtual void wait(std::chrono::nanoseconds duration);
};

/// "1920 x 1080": how a size is written in `app::setting::display_size` and in the runtime list
/// of the sizes of the screen.
[[nodiscard]] std::string size_label(int width, int height);

/// The size that `size_label` wrote; 0 x 0 when the text is not one.
[[nodiscard]] std::pair<int, int> parse_size_label(std::string_view label);

/// What the settings ask of the screen (`app::setting::display_mode`, `display_size`, `vsync`);
/// a mode that is not 0, 1 or 2 is a window.
[[nodiscard]] DisplaySettings display_settings_of(const app::Settings& settings);

/// The drawing area of a game of `width` x `height` on a screen of `screen_width` x
/// `screen_height` pixels, if it follows the screen: a game taller than wide keeps its width and
/// takes the height that fills the screen, a game wider than tall keeps its height; the shape is
/// kept between `min_aspect` and `max_aspect` (width / height), the screen has bars beyond. The
/// game's own size when the screen is not known.
[[nodiscard]] std::pair<int, int> adapted_view(int width, int height, float min_aspect,
                                               float max_aspect, int screen_width,
                                               int screen_height);

/// The side of a drawing area whose content is shown `scale` times larger (from a half to twice).
[[nodiscard]] int scaled_side(int side, float scale);

/// A backend driven by a script, with a clock that advances by exactly one
/// tick per frame: the "player" of tests, with the same interface as a window.
/// It records what was drawn and played.
class ScriptedBackend final : public Backend {
public:
    /// Stops after `frames` frames; time moves `1 / tick_rate` s per frame.
    ScriptedBackend(std::uint32_t tick_rate, std::uint64_t frames);

    /// At frame `frame` (the first is 0), `source` takes `value`.
    void at(std::uint64_t frame, std::string source, float value);

    bool poll(std::vector<RawEvent>& events) override;
    [[nodiscard]] std::chrono::nanoseconds now() override;
    [[nodiscard]] std::shared_ptr<app::Renderer> renderer() override { return renderer_; }
    [[nodiscard]] std::shared_ptr<app::AudioDevice> audio() override { return audio_; }

    [[nodiscard]] const app::RecordingRenderer& drawn() const noexcept { return *renderer_; }
    [[nodiscard]] const app::RecordingAudio& heard() const noexcept { return *audio_; }

    /// Remembers the size asked for (0 x 0 until a call), so tests can see it.
    bool resize(int width, int height) override;
    void adapt_view(float min_aspect, float max_aspect) override;
    void scale_view(float scale) override;
    [[nodiscard]] std::pair<int, int> view_size() const override;
    bool set_window_size(int width, int height) override {
        set_screen(width, height);
        return true;
    }
    /// Pretends the screen has this size (in pixels), so a test sees `view_size` follow it.
    void set_screen(int width, int height) noexcept {
        screen_width_ = width;
        screen_height_ = height;
    }
    void reset_assets() override;
    bool use_3d(bool on) override {
        uses_3d_ = on;
        return false;
    }
    /// What the last `use_3d` asked for (false until a call).
    [[nodiscard]] bool uses_3d() const noexcept { return uses_3d_; }
    /// Remembers what it was asked to show (no screen), so tests can see it.
    bool apply_display(const DisplaySettings& display) override {
        display_ = display;
        displays_ += 1;
        return true;
    }
    [[nodiscard]] const DisplaySettings& display() const noexcept { return display_; }
    /// How many times `apply_display` was called.
    [[nodiscard]] int displays() const noexcept { return displays_; }
    /// The sizes it pretends the screen offers (none until set).
    void set_display_sizes(std::vector<std::pair<int, int>> sizes) { sizes_ = std::move(sizes); }
    [[nodiscard]] std::vector<std::pair<int, int>> display_sizes() const override { return sizes_; }
    /// Its clock moves by itself, a tick a frame: waiting adds up the time only.
    void wait(std::chrono::nanoseconds duration) override { waited_ += duration; }
    [[nodiscard]] std::chrono::nanoseconds waited() const noexcept { return waited_; }
    /// Remembers the names it was asked to load (it plays nothing, but accepts them).
    bool load_sound(const std::string& name, const std::string& path, std::string& error) override;
    [[nodiscard]] const std::vector<std::string>& sounds() const noexcept { return sounds_; }
    /// How many times `reset_assets` was called.
    [[nodiscard]] int resets() const noexcept { return resets_; }
    [[nodiscard]] int width() const noexcept { return width_; }
    [[nodiscard]] int height() const noexcept { return height_; }

private:
    int width_ = 0;
    int height_ = 0;
    bool adapt_ = false;
    float min_aspect_ = 0.0F;
    float max_aspect_ = 0.0F;
    float scale_ = 1.0F;
    int screen_width_ = 0;
    int screen_height_ = 0;
    int resets_ = 0;
    bool uses_3d_ = false;
    DisplaySettings display_;
    int displays_ = 0;
    std::vector<std::pair<int, int>> sizes_;
    std::chrono::nanoseconds waited_{0};
    std::vector<std::string> sounds_;
    std::int64_t step_ns_;
    std::uint64_t frames_;
    std::uint64_t frame_ = 0;
    std::multimap<std::uint64_t, RawEvent> script_;
    std::shared_ptr<app::RecordingRenderer> renderer_;
    std::shared_ptr<app::RecordingAudio> audio_;
};

struct LoopOptions {
    /// Stop after this many frames; 0 means until the backend says to stop.
    std::uint64_t max_frames = 0;
    /// Called after every frame (drawing included): a player of the game uses it
    /// to write the save data when it changed. Nothing when empty.
    std::function<void(app::App&)> after_frame;
    /// Called after `after_frame`: true ends the loop there, for its caller to do something else
    /// (start another run of the game). Nothing when empty.
    std::function<bool(app::App&)> leave;
    /// Called once the ticks of a frame have run, before it is drawn on the screen: a caller that
    /// keeps only some frames chooses here. Nothing when empty.
    std::function<void(app::App&)> before_draw;
    /// Raw sources (for example "key:escape") that belong to the host, not to
    /// the game: pressing one ends the loop with `back_requested`, whatever the
    /// game does with its menus. The way back to a launcher. None by default. A source that the
    /// game's input map binds to one of its actions is left to the game (a game whose Escape opens
    /// its pause menu): leave such a game by its own menus.
    std::vector<std::string> back_sources;
    /// Every `stats_every` frames, writes to `stats` how long a frame took on average: the
    /// simulation, then the drawing (which waits for the screen when vsync is on). Nothing when
    /// it is null: what a developer looks at to see what a game costs.
    std::ostream* stats = nullptr;
    std::uint32_t stats_every = 120;
    /// Whether the player's options (`app::Settings`) decide how the game is shown: full screen
    /// or not, size, vsync. Off when the caller fixed the window (a phone tried on a computer).
    /// The frame rate, the keys and the rest of the options apply either way.
    bool apply_display = true;
};

struct LoopResult {
    std::uint64_t frames = 0;
    /// True when the backend stopped the loop (as opposed to `max_frames`).
    bool backend_stopped = false;
    /// True when the game asked to leave (`app::QuitRequest`, raised by a
    /// "Quit" button for instance).
    bool quit_requested = false;
    /// True when the player pressed one of `LoopOptions::back_sources`.
    bool back_requested = false;
};

/// Plays `app` on `backend` in real time: each frame reads the input, turns it
/// into actions with `map`, then advances the game by the time that really
/// passed. The backend's renderer and audio replace the app's. Game logic is
/// unchanged by this: ticks stay fixed (see `App::advance`).
///
/// Between two frames it applies the player's options (`app::Settings`) whenever they change:
/// the screen (`apply_display`), the most frames a second, and the keys (the player's keys
/// replace those of `map`, see `rebound`). It fills the runtime list of the sizes of the screen,
/// and when the game asks for a key (`Settings::request_capture`), it takes the next key or mouse
/// button pressed, which the game does not see (Escape gives up).
LoopResult run_loop(app::App& app, Backend& backend, const InputMap& map,
                    const LoopOptions& options = {});

} // namespace ge::platform
