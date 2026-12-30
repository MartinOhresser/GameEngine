#include "ge/platform/sdl/geplay.hpp"

#include "ge/platform/sdl/play.hpp"
#include "ge/platform/sdl/sdl_backend.hpp"

#include <algorithm>
#include <charconv>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <optional>
#include <ostream>
#include <string>

namespace ge::platform::sdl {

namespace {

constexpr int exit_ok = 0;
constexpr int exit_invalid = 1;
constexpr int exit_usage = 2;

constexpr const char* usage_text =
    "geplay - play a game described by JSON files, in a window\n"
    "\n"
    "Usage: geplay GAME.json [--frames N] [--size WxH] [--window WxH] [--headless]\n"
    "                        [--screenshot FILE.bmp] [--save FILE] [--stats] [--no-vsync]\n"
    "                        [--scene NAME] [--scenario NAME] [--shots N]\n"
    "\n"
    "Keys and buttons act on the game through the game's input file. The\n"
    "game's sounds are the .wav files of its sounds/ directory. The window\n"
    "closes when you close it, or after N frames. --size fixes the game's area;\n"
    "--window gives the window itself that size, so that a game that follows the\n"
    "screen (\"adapt\" in its window) takes the shape of a phone, say 360x800.\n"
    "--headless opens no window\n"
    "and plays no sound; --screenshot saves the last frame as a .bmp file.\n"
    "What the game keeps between two runs (high scores) is read from and written\n"
    "to FILE; by default a file in your application-data folder, except with\n"
    "--headless, which keeps nothing unless --save is given.\n"
    "--scene starts in that scene of the game instead of its first one (to try a level).\n"
    "--scenario plays one of the game's scenarios (its scene and its scripted inputs) to see\n"
    "it happen; --shots N, with --screenshot FILE.bmp, also saves a frame every N ticks, as\n"
    "FILE_<tick>.bmp.\n"
    "--stats writes, every two seconds, how long the simulation and the drawing of a\n"
    "frame take; --no-vsync draws without waiting for the screen (to measure).\n"
    "Exit codes: 0 success, 1 invalid game or cannot start, 2 usage.\n";

struct Arguments {
    std::string game_path;
    std::uint64_t frames = 0; ///< 0: until the window closes.
    int width = 0;            ///< 0: the size the game asks for (`window` in game.json).
    int height = 0;
    int window_width = 0; ///< 0: the window has the size of the game's area.
    int window_height = 0;
    bool headless = false;
    bool stats = false;
    bool vsync = true;
    std::string screenshot;
    std::string save; ///< Empty: the application-data folder (a window) or nothing (headless).
    std::string scenario;
    std::string scene;
    std::uint64_t shots = 0; ///< With a screenshot: a frame every that many ticks, 0 none.
};

bool parse_number(const std::string& text, int& out) {
    const auto [end, error] = std::from_chars(text.data(), text.data() + text.size(), out);
    return error == std::errc{} && end == text.data() + text.size() && out > 0;
}

/// The value after an option, or an error message in `error`.
const std::string* value_of(const std::vector<std::string>& args, std::size_t& i,
                            const std::string& what, std::string& error) {
    if (i + 1 >= args.size()) {
        error = args[i] + " needs " + what;
        return nullptr;
    }
    return &args[++i];
}

std::string parse_frames(const std::string& text, std::uint64_t& out) {
    const auto [end, error] = std::from_chars(text.data(), text.data() + text.size(), out);
    if (error != std::errc{} || end != text.data() + text.size()) {
        return "--frames needs a whole number, not \"" + text + "\"";
    }
    return {};
}

std::string parse_size(const std::string& option, const std::string& text, int& width,
                       int& height) {
    const std::size_t x = text.find('x');
    if (x == std::string::npos || !parse_number(text.substr(0, x), width) ||
        !parse_number(text.substr(x + 1), height)) {
        return option + " needs WIDTHxHEIGHT, for example 800x600, not \"" + text + "\"";
    }
    return {};
}

/// An option whose value is kept as it is written.
void take_text(const std::vector<std::string>& args, std::size_t& i, const std::string& what,
               std::string& out, std::string& error) {
    const std::string* text = value_of(args, i, what, error);
    out = text != nullptr ? *text : out;
}

/// An option that takes a value: false when `arg` is not one, else the error (or empty) is in
/// `error`.
bool parse_valued(const std::vector<std::string>& args, std::size_t& i, Arguments& out,
                  std::string& error) {
    const std::string& arg = args[i];
    if (arg == "--frames") {
        const std::string* text = value_of(args, i, "a number", error);
        error = text != nullptr ? parse_frames(*text, out.frames) : error;
    } else if (arg == "--size" || arg == "--window") {
        const std::string* text = value_of(args, i, "WIDTHxHEIGHT, for example 800x600", error);
        if (text != nullptr) {
            const bool window = arg == "--window";
            error = window ? parse_size(arg, *text, out.window_width, out.window_height)
                           : parse_size(arg, *text, out.width, out.height);
        }
    } else if (arg == "--screenshot") {
        take_text(args, i, "a file name", out.screenshot, error);
    } else if (arg == "--scenario") {
        take_text(args, i, "a scenario name", out.scenario, error);
    } else if (arg == "--scene") {
        take_text(args, i, "a scene name", out.scene, error);
    } else if (arg == "--shots") {
        const std::string* text = value_of(args, i, "a number", error);
        error = text != nullptr ? parse_frames(*text, out.shots) : error;
    } else if (arg == "--save") {
        take_text(args, i, "a file name", out.save, error);
    } else {
        return false;
    }
    return true;
}

/// Returns an error message, or empty.
std::string parse(const std::vector<std::string>& args, Arguments& out) {
    std::string error;
    for (std::size_t i = 0; i < args.size() && error.empty(); ++i) {
        const std::string& arg = args[i];
        if (parse_valued(args, i, out, error)) {
            continue;
        }
        if (arg == "--headless") {
            out.headless = true;
        } else if (arg == "--stats") {
            out.stats = true;
        } else if (arg == "--no-vsync") {
            out.vsync = false;
        } else if (arg.starts_with("--")) {
            error = "unknown option " + arg;
        } else if (out.game_path.empty()) {
            out.game_path = arg;
        } else {
            error = "only one game file can be given";
        }
    }
    if (error.empty() && out.game_path.empty()) {
        error = "no game file given";
    }
    if (error.empty() && out.shots > 0 && out.screenshot.empty()) {
        error = "--shots needs --screenshot FILE.bmp (the frames are named after it)";
    }
    return error;
}

/// Where the save data lives: the file asked for, else the user's application-data folder
/// (not for a headless run, which must leave nothing behind), else nowhere.
std::string save_path_of(const Arguments& arguments, const std::string& game_name) {
    if (!arguments.save.empty() || arguments.headless) {
        return arguments.save;
    }
    const std::string directory = user_data_directory(game_name);
    return directory.empty() ? std::string() : directory + "save.txt";
}

/// Where the saved game is. A scenario leaves that of the player alone: it only takes up the one
/// beside --save.
std::string saved_game_of(const Arguments& arguments, const std::string& save_path) {
    return arguments.scenario.empty() || !arguments.save.empty() ? beside(save_path, "world.sav")
                                                                 : std::string();
}

} // namespace

int run_geplay(const std::vector<std::string>& args, std::span<const game::ModuleEntry> modules,
               std::ostream& out, std::ostream& err) {
    Arguments arguments;
    if (const std::string problem = parse(args, arguments); !problem.empty()) {
        err << problem << "\n\n" << usage_text;
        return exit_usage;
    }

    const game::LoadedGame loaded =
        game::load_game(arguments.game_path, game::disk_reader(), game::catalog_of(modules));
    for (const module::Diagnostic& diagnostic : loaded.diagnostics) {
        err << diagnostic.to_string() << '\n';
    }
    if (!loaded.ok()) {
        return exit_invalid;
    }

    PlayOptions play;
    play.max_frames = arguments.frames;
    play.width = arguments.width;
    play.height = arguments.height;
    play.window_width = arguments.window_width;
    play.window_height = arguments.window_height;
    play.save_path = save_path_of(arguments, loaded.game.manifest.name);
    play.settings_path = beside(play.save_path, "settings.txt");
    play.saved_game_path = saved_game_of(arguments, play.save_path);
    play.stats = arguments.stats ? &out : nullptr;
    const auto [width, height] = window_size_of(loaded, play);

    WindowOptions window;
    window.title = loaded.game.manifest.name;
    window.width = width;
    window.height = height;
    window.headless = arguments.headless;
    window.vsync = arguments.vsync;
    window.capture = !arguments.screenshot.empty();
    std::string error;
    const std::unique_ptr<SdlBackend> backend = SdlBackend::create(window, error);
    if (backend == nullptr) {
        err << "geplay: " << error << '\n';
        return exit_invalid;
    }
    play.scenario = arguments.scenario;
    play.scene = arguments.scene;
    // Reading a frame back slows it down: only the ones that are saved are.
    bool shot_due = false;
    if (window.capture) {
        backend->keep_frames(false);
        // The last frame is drawn once more, however the run ended, to be read back.
        play.at_end = [&backend](app::App& running) {
            backend->keep_frames(true);
            running.advance(std::chrono::nanoseconds{0});
            running.world().resource<app::RenderBackend>()->renderer().end_frame();
        };
    }
    if (arguments.shots > 0) {
        const std::string& shot = arguments.screenshot;
        const std::string stem = shot.ends_with(".bmp") ? shot.substr(0, shot.size() - 4) : shot;
        // A frame may run several ticks: the first frame past each multiple of `every`.
        play.before_draw = [&backend, &shot_due, every = arguments.shots,
                            last = std::uint64_t{0}](app::App& running) mutable {
            const std::uint64_t tick = running.tick_count();
            shot_due = tick / every != last / every;
            if (shot_due) {
                last = tick;
            }
            backend->keep_frames(shot_due);
        };
        play.after_frame = [&backend, &err, &shot_due, stem](app::App& running) {
            if (!shot_due) {
                return;
            }
            shot_due = false; // a frame that is not drawn has no picture of its own
            std::string number = std::to_string(running.tick_count());
            number.insert(0, number.size() < 6 ? 6 - number.size() : 0, '0');
            std::string problem;
            if (!backend->save_frame_bmp(stem + "_" + number + ".bmp", problem)) {
                err << "geplay: " << problem << '\n';
            }
        };
    }
    const PlayResult result =
        play_loaded(*backend, loaded, arguments.game_path, modules, play, err);
    if (!result.started) {
        return exit_invalid;
    }
    out << loaded.game.manifest.name << ": " << result.loop.frames << " frames, " << result.ticks
        << " ticks\n";

    if (!arguments.screenshot.empty() && !backend->save_frame_bmp(arguments.screenshot, error)) {
        err << "geplay: " << error << '\n';
        return exit_invalid;
    }
    return exit_ok;
}

} // namespace ge::platform::sdl
