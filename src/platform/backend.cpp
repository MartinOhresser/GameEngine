#include "ge/platform/backend.hpp"

#include "ge/app/host.hpp"
#include "ge/app/runtime_lists.hpp"
#include "ge/app/settings.hpp"
#include "ge/app/viewport.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <ostream>
#include <string>
#include <thread>
#include <utility>
#include <vector>

namespace ge::platform {

ScriptedBackend::ScriptedBackend(std::uint32_t tick_rate, std::uint64_t frames)
    : step_ns_(1'000'000'000 / static_cast<std::int64_t>(std::max<std::uint32_t>(tick_rate, 1U))),
      frames_(frames), renderer_(std::make_shared<app::RecordingRenderer>()),
      audio_(std::make_shared<app::RecordingAudio>()) {}

void ScriptedBackend::at(std::uint64_t frame, std::string source, float value) {
    script_.emplace(frame, RawEvent{std::move(source), value});
}

bool ScriptedBackend::poll(std::vector<RawEvent>& events) {
    if (frame_ >= frames_) {
        return false;
    }
    const auto [first, last] = script_.equal_range(frame_);
    for (auto it = first; it != last; ++it) {
        events.push_back(it->second);
    }
    ++frame_;
    return true;
}

std::chrono::nanoseconds ScriptedBackend::now() {
    return std::chrono::nanoseconds(step_ns_ * static_cast<std::int64_t>(frame_));
}

bool ScriptedBackend::resize(int width, int height) {
    width_ = width;
    height_ = height;
    adapt_ = false;
    return true;
}

void ScriptedBackend::adapt_view(float min_aspect, float max_aspect) {
    adapt_ = true;
    min_aspect_ = min_aspect;
    max_aspect_ = max_aspect;
}

std::pair<int, int> ScriptedBackend::view_size() const {
    if (!adapt_) {
        return {0, 0};
    }
    return adapted_view(scaled_side(width_, scale_), scaled_side(height_, scale_), min_aspect_,
                        max_aspect_, screen_width_, screen_height_);
}

void ScriptedBackend::scale_view(float scale) {
    scale_ = scale;
}

void ScriptedBackend::reset_assets() {
    ++resets_;
    renderer_ = std::make_shared<app::RecordingRenderer>();
    audio_ = std::make_shared<app::RecordingAudio>();
    sounds_.clear();
}

bool ScriptedBackend::load_sound(const std::string& name, const std::string& /*path*/,
                                 std::string& /*error*/) {
    sounds_.push_back(name);
    return true;
}

int scaled_side(int side, float scale) {
    return static_cast<int>(std::lround(static_cast<float>(side) / std::clamp(scale, 0.5F, 2.0F)));
}

std::pair<int, int> adapted_view(int width, int height, float min_aspect, float max_aspect,
                                 int screen_width, int screen_height) {
    if (width <= 0 || height <= 0 || screen_width <= 0 || screen_height <= 0) {
        return {width, height};
    }
    const float aspect =
        std::clamp(static_cast<float>(screen_width) / static_cast<float>(screen_height), min_aspect,
                   max_aspect);
    if (width <= height) {
        return {width,
                std::max(1, static_cast<int>(std::lround(static_cast<float>(width) / aspect)))};
    }
    return {std::max(1, static_cast<int>(std::lround(static_cast<float>(height) * aspect))),
            height};
}

void Backend::wait(std::chrono::nanoseconds duration) {
    if (duration.count() > 0) {
        std::this_thread::sleep_for(duration);
    }
}

std::string size_label(int width, int height) {
    return std::to_string(width) + " x " + std::to_string(height);
}

std::pair<int, int> parse_size_label(std::string_view label) {
    const auto number = [](std::string_view text) {
        int value = 0;
        if (text.empty() || text.size() > 5) {
            return 0;
        }
        for (const char c : text) {
            if (c < '0' || c > '9') {
                return 0;
            }
            value = value * 10 + (c - '0');
        }
        return value;
    };
    const std::size_t cross = label.find(" x ");
    if (cross == std::string_view::npos) {
        return {0, 0};
    }
    const int width = number(label.substr(0, cross));
    const int height = number(label.substr(cross + 3));
    return width > 0 && height > 0 ? std::pair<int, int>{width, height} : std::pair<int, int>{0, 0};
}

DisplaySettings display_settings_of(const app::Settings& settings) {
    DisplaySettings display;
    const std::int64_t mode = settings.get_int(app::setting::display_mode, 1);
    if (mode == 0) {
        display.mode = DisplayMode::Fullscreen;
    } else if (mode == 2) {
        display.mode = DisplayMode::Borderless;
    }
    const auto [width, height] = parse_size_label(settings.get(app::setting::display_size));
    display.width = width;
    display.height = height;
    display.vsync = settings.get_int(app::setting::vsync, 1) != 0;
    return display;
}

namespace {

/// Makes the viewport the size of the drawing area, when the backend lets it follow the screen:
/// the interface anchors itself to its edges, so it moves with them.
void follow_view(app::App& app, const Backend& backend) {
    const auto [width, height] = backend.view_size();
    auto* view = app.world().resource<app::Viewport>();
    if (width > 0 && height > 0 && view != nullptr &&
        (view->width != static_cast<std::uint32_t>(width) ||
         view->height != static_cast<std::uint32_t>(height))) {
        view->width = static_cast<std::uint32_t>(width);
        view->height = static_cast<std::uint32_t>(height);
    }
}

/// True when one of the back sources just went from released to pressed.
bool back_pressed(const std::vector<std::string>& sources, const std::vector<RawEvent>& events,
                  const RawState& before) {
    return std::any_of(events.begin(), events.end(), [&](const RawEvent& event) {
        return event.value > 0.5F && before.value(event.source) <= 0.5F &&
               std::find(sources.begin(), sources.end(), event.source) != sources.end();
    });
}

/// A pointer coordinate, not a button.
bool is_position(const std::string& source) {
    return source.ends_with(":x") || source.ends_with(":y");
}

/// Puts the events of a frame into `raw`. A button that is pressed and released in the same
/// frame (a quick tap on a slow device) would never be seen down: its release waits for the next
/// frame, so that the game sees the press for one tick.
/// A motion (the mouse moved) is added up over the frame, from 0.
void apply_events(RawState& raw, const std::vector<RawEvent>& events, std::vector<RawEvent>& held) {
    for (const RawEvent& release : held) {
        raw.set(release.source, release.value);
    }
    held.clear();
    raw.clear_motions();
    std::vector<std::string> pressed_now; // buttons that went down in this frame
    for (const RawEvent& event : events) {
        if (is_motion_source(event.source)) {
            raw.add(event.source, event.value);
            continue;
        }
        const bool down = event.value > 0.5F;
        const bool button = !is_position(event.source);
        if (button && down && raw.value(event.source) <= 0.5F) {
            pressed_now.push_back(event.source);
        }
        const bool tapped =
            button && !down &&
            std::find(pressed_now.begin(), pressed_now.end(), event.source) != pressed_now.end();
        if (tapped) {
            held.push_back(event);
        } else {
            raw.set(event.source, event.value);
        }
    }
}

/// While the game waits for a key (`Settings::capture`), the first key or mouse button pressed
/// becomes the key of the control, Escape or a pad gives up; no press reaches the game meanwhile.
void take_capture(app::Settings& settings, std::vector<RawEvent>& events, const RawState& raw) {
    if (settings.capture().empty()) {
        return;
    }
    std::vector<RawEvent> kept;
    for (RawEvent& event : events) {
        const bool press = event.value > 0.5F && !is_position(event.source) &&
                           !is_motion_source(event.source) && raw.value(event.source) <= 0.5F;
        if (!press) {
            kept.push_back(std::move(event));
            continue;
        }
        if (settings.capture().empty()) {
            continue; // the rest of the frame's presses go too: they were meant for the capture
        }
        if (event.source == "key:escape" || event.source.starts_with("pad")) {
            settings.clear_capture();
        } else if (is_choosable_source(event.source)) {
            settings.set(app::control_key(settings.capture()), event.source);
            settings.clear_capture();
        }
    }
    events = std::move(kept);
}

/// What the loop applies of the player's options, and when it did last.
class AppliedSettings {
public:
    AppliedSettings(const InputMap& base, bool apply_display)
        : base_(&base), active_(base), apply_display_(apply_display) {}

    /// Applies the settings again if they changed since the last time.
    void update(app::App& app, Backend& backend) {
        auto* settings = app.world().resource<app::Settings>();
        if (settings == nullptr || (applied_ && settings->revision() == revision_)) {
            return;
        }
        revision_ = settings->revision();
        active_ = rebound(*base_, *settings);
        publish_controls(active_, *settings);
        frame_rate_ = std::max<std::int64_t>(settings->get_int(app::setting::frame_rate, 0), 0);
        if (const auto* audio = app.world().resource<app::AudioBackend>(); audio != nullptr) {
            const auto share = [&settings](std::string_view key) {
                return static_cast<float>(
                           std::clamp<std::int64_t>(settings->get_int(key, 100), 0, 100)) /
                       100.0F;
            };
            audio->device().set_mix(share(app::setting::volume_master),
                                    share(app::setting::volume_music),
                                    share(app::setting::volume_effects));
        }
        backend.scale_view(
            static_cast<float>(settings->get_int(app::setting::interface_size, 100)) / 100.0F);
        if (settings->has(app::setting::graphics_quality)) {
            backend.set_graphics_quality(static_cast<int>(std::clamp<std::int64_t>(
                settings->get_int(app::setting::graphics_quality, 2), 0, 3)));
        }
        const bool shows = settings->has(app::setting::display_mode) ||
                           settings->has(app::setting::display_size) ||
                           settings->has(app::setting::vsync);
        if (apply_display_ && shows) {
            const DisplaySettings display = display_settings_of(*settings);
            if (!displayed_ || display != display_) {
                backend.apply_display(display);
                display_ = display;
                displayed_ = true;
            }
        }
        if (!applied_) {
            fill_sizes(app, backend);
        }
        applied_ = true;
    }

    [[nodiscard]] const InputMap& map() const noexcept { return active_; }

    /// The time of one frame at the most frames a second the player allowed; 0 without limit.
    [[nodiscard]] std::chrono::nanoseconds frame_time() const noexcept {
        return frame_rate_ > 0 ? std::chrono::nanoseconds(1'000'000'000 / frame_rate_)
                               : std::chrono::nanoseconds(0);
    }

private:
    static void fill_sizes(app::App& app, const Backend& backend) {
        auto* lists = app.world().resource<app::RuntimeLists>();
        if (lists == nullptr) {
            return;
        }
        std::vector<std::string> labels;
        for (const auto& [width, height] : backend.display_sizes()) {
            labels.push_back(size_label(width, height));
        }
        lists->set(app::setting::display_sizes_list, std::move(labels));
    }

    const InputMap* base_;
    InputMap active_;
    bool apply_display_;
    bool applied_ = false;
    std::uint64_t revision_ = 0;
    std::int64_t frame_rate_ = 0;
    DisplaySettings display_;
    bool displayed_ = false;
};

/// Captures the pointer, or lets it go, when what the game asks (`app::PointerCapture`) changed.
void capture_pointer(app::App& app, Backend& backend, bool& captured) {
    const auto* request = app.world().resource<app::PointerCapture>();
    const bool wanted = request != nullptr && request->wanted;
    if (wanted != captured) {
        backend.capture_pointer(wanted);
        captured = wanted;
    }
}

/// Waits until the next frame is due, at the most frames a second the player allowed.
void keep_pace(Backend& backend, std::chrono::nanoseconds frame_time,
               std::chrono::nanoseconds& due) {
    if (frame_time.count() <= 0) {
        return;
    }
    const std::chrono::nanoseconds now = backend.now();
    due += frame_time;
    if (due < now - frame_time) {
        due = now; // far behind (a slow frame): start counting again from now
    }
    if (due > now) {
        backend.wait(due - now);
    }
}

/// Adds up what frames take and writes their mean every `every` of them
/// (LoopOptions::stats).
class FrameTimes {
public:
    using Clock = std::chrono::steady_clock;

    void add(std::ostream& out, std::uint32_t every, Clock::time_point before,
             Clock::time_point simulated) {
        const Clock::time_point drawn = Clock::now();
        simulated_ms_ += std::chrono::duration<double, std::milli>(simulated - before).count();
        drawn_ms_ += std::chrono::duration<double, std::milli>(drawn - simulated).count();
        measured_ += 1;
        if (measured_ < every) {
            return;
        }
        const double seconds = std::chrono::duration<double>(drawn - since_).count();
        out << "frame: simulation " << simulated_ms_ / measured_ << " ms, drawing "
            << drawn_ms_ / measured_ << " ms, " << measured_ / seconds << " frames a second\n";
        simulated_ms_ = 0.0;
        drawn_ms_ = 0.0;
        measured_ = 0;
        since_ = drawn;
    }

private:
    double simulated_ms_ = 0.0;
    double drawn_ms_ = 0.0;
    std::uint32_t measured_ = 0;
    Clock::time_point since_ = Clock::now();
};

/// The back sources that leave the game. One the game binds to one of its own actions is the game's
/// (Escape for its pause menu): it no longer leaves.
std::vector<std::string> leaving_sources(const InputMap& map, const LoopOptions& options) {
    std::vector<std::string> sources;
    for (const std::string& source : options.back_sources) {
        const auto& bound = map.bindings();
        if (std::none_of(bound.begin(), bound.end(),
                         [&source](const auto& binding) { return binding.source == source; })) {
            sources.push_back(source);
        }
    }
    return sources;
}

/// Shows the picture of the frame. A scene that has not run its first ticks keeps the previous
/// one on the screen (see `App::scene_ready`): the loop then sleeps until the next tick, so that
/// it does not spin without the screen to wait for.
void show_frame(app::App& app, Backend& backend, const LoopOptions& options) {
    app::Renderer& renderer = app.world().resource<app::RenderBackend>()->renderer();
    if (app.scene_ready()) {
        if (options.before_draw) {
            options.before_draw(app);
        }
        renderer.end_frame();
        return;
    }
    renderer.drop_frame();
    if (const auto* time = app.world().resource<app::Time>(); time != nullptr) {
        const float seconds = (1.0F - time->alpha) * time->fixed_delta /
                              static_cast<float>(std::max<std::uint32_t>(time->speed, 1U));
        backend.wait(std::chrono::duration_cast<std::chrono::nanoseconds>(
            std::chrono::duration<float>(seconds)));
    }
}

} // namespace

LoopResult run_loop(app::App& app, Backend& backend, const InputMap& map,
                    const LoopOptions& options) {
    app.world().insert_resource(app::RenderBackend{backend.renderer()});
    app.world().insert_resource(app::AudioBackend{backend.audio()});
    if (auto* time = app.world().resource<app::Time>(); time != nullptr) {
        time->interpolate = true; // real time: draw between ticks
    }

    const std::vector<std::string> back_sources = leaving_sources(map, options);
    AppliedSettings settings(map, options.apply_display);
    LoopResult result;
    RawState raw;
    std::vector<RawEvent> events;
    std::vector<RawEvent> held; // releases that wait for the next frame
    std::chrono::nanoseconds last = backend.now();
    using Clock = std::chrono::steady_clock;
    FrameTimes times;
    std::chrono::nanoseconds due = last;
    bool captured = false; // whether the backend was asked to capture the pointer
    while (options.max_frames == 0 || result.frames < options.max_frames) {
        settings.update(app, backend);
        events.clear();
        if (!backend.poll(events)) {
            result.backend_stopped = true;
            break;
        }
        if (auto* chosen = app.world().resource<app::Settings>(); chosen != nullptr) {
            take_capture(*chosen, events, raw);
            settings.update(app, backend); // a key just taken counts from this frame
        }
        if (back_pressed(back_sources, events, raw)) {
            result.back_requested = true;
            break;
        }
        apply_events(raw, events, held);
        follow_view(app, backend);
        if (auto* live = app.world().resource<app::LiveInput>(); live != nullptr) {
            settings.map().apply(raw, *live);
        }
        const std::chrono::nanoseconds now = backend.now();
        const Clock::time_point before = Clock::now();
        app.advance(now - last);
        const Clock::time_point simulated = Clock::now();
        show_frame(app, backend, options);
        if (options.stats != nullptr) {
            times.add(*options.stats, options.stats_every, before, simulated);
        }
        last = now;
        ++result.frames;
        keep_pace(backend, settings.frame_time(), due);
        capture_pointer(app, backend, captured);
        if (options.after_frame) {
            options.after_frame(app);
        }
        if (options.leave && options.leave(app)) {
            break;
        }
        if (const auto* quit = app.world().resource<app::QuitRequest>();
            quit != nullptr && quit->requested) {
            result.quit_requested = true;
            break;
        }
    }
    if (captured) {
        backend.capture_pointer(false); // the pointer is free again, whatever comes next
    }
    return result;
}

} // namespace ge::platform
