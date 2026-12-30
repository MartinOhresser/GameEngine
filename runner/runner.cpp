#include "runner.hpp"

#include "ge/game/scenario.hpp"

#include "play.hpp"
#include "registry.hpp"

#include <charconv>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <iterator>
#include <optional>
#include <ostream>
#include <string_view>
#include <system_error>

namespace ge::runner {

namespace {

constexpr int exit_ok = 0;
constexpr int exit_invalid = 1;
constexpr int exit_usage = 2;

constexpr const char* usage_text =
    "gerun - run a game described by JSON files, without a window\n"
    "\n"
    "Usage: gerun GAME.json [--ticks N] [--scene NAME]\n"
    "       gerun GAME.json --test [--scenario NAME] [--quick] [--part I/N]\n"
    "       gerun GAME.json --play [--scene NAME]\n"
    "\n"
    "Without --test, runs N ticks (default 60) and prints the number of\n"
    "entities and a fingerprint of the final state. With --test, runs the\n"
    "game's scenarios (scripted inputs and expectations) and reports each.\n"
    "With --quick, the scenarios marked long are left out (and counted).\n"
    "With --part, one scenario in N runs, starting at the I-th (from 0).\n"
    "With --play, obeys what it reads, one command a line, and answers each:\n"
    "\"set ACTION VALUE\", \"run N [FIELD...]\", \"see FIELD...\", a field being\n"
    "entity.module.Component.field (docs/TESTING.md).\n"
    "With --scene, the game starts in this scene instead of its first one.\n"
    "Exit codes: 0 success, 1 invalid game or failed scenario, 2 usage.\n";

struct Arguments {
    std::string game_path;
    std::uint32_t ticks = 60;
    bool test = false;
    bool play = false;       ///< Obeys the commands of the standard input.
    std::string scene;       ///< Without --test: where the game starts (empty: its first scene).
    std::string scenario;    ///< With --test: only this one.
    bool quick = false;      ///< With --test: leave out the long scenarios.
    std::uint32_t part = 0;  ///< With --test: which part of the scenarios runs,
    std::uint32_t parts = 1; ///< out of this many.
};

/// Reads the whole of `text` as a number.
bool read_number(std::string_view text, std::uint32_t& out) {
    const auto [end, error] = std::from_chars(text.data(), text.data() + text.size(), out);
    return error == std::errc{} && end == text.data() + text.size();
}

/// Reads "I/N", with I below N.
bool read_part(std::string_view text, Arguments& out) {
    const std::size_t slash = text.find('/');
    return slash != std::string_view::npos && read_number(text.substr(0, slash), out.part) &&
           read_number(text.substr(slash + 1), out.parts) && out.part < out.parts;
}

bool takes_value(std::string_view option) {
    return option == "--ticks" || option == "--scenario" || option == "--scene" ||
           option == "--part";
}

/// Reads an option and its value (null when nothing comes after it). Returns an error message, or
/// empty.
std::string read_option(const std::string& option, const std::string* value, Arguments& out) {
    if (option == "--ticks") {
        if (value == nullptr) {
            return "--ticks needs a number";
        }
        return read_number(*value, out.ticks)
                   ? ""
                   : "--ticks needs a whole number, not \"" + *value + "\"";
    }
    out.test = out.test || option != "--scene";
    if (option == "--part") {
        const bool read = value != nullptr && read_part(*value, out);
        return read ? "" : "--part needs I/N, with I from 0 to N - 1";
    }
    if (value == nullptr) {
        return option + " needs a name";
    }
    (option == "--scene" ? out.scene : out.scenario) = *value;
    return "";
}

/// Returns an error message, or empty.
std::string parse(const std::vector<std::string>& args, Arguments& out) {
    for (std::size_t i = 0; i < args.size(); ++i) {
        const std::string& arg = args[i];
        if (takes_value(arg)) {
            i += 1;
            const std::string* value = i < args.size() ? &args[i] : nullptr;
            if (std::string problem = read_option(arg, value, out); !problem.empty()) {
                return problem;
            }
        } else if (arg == "--test") {
            out.test = true;
        } else if (arg == "--play") {
            out.play = true;
        } else if (arg == "--quick") {
            out.quick = true;
            out.test = true;
        } else if (arg.starts_with("--")) {
            return "unknown option " + arg;
        } else if (out.game_path.empty()) {
            out.game_path = arg;
        } else {
            return "only one game file can be given";
        }
    }
    return out.game_path.empty() ? "no game file given" : "";
}

std::optional<std::string> read_file(const std::string& path) {
    std::ifstream stream(path, std::ios::binary);
    if (!stream) {
        return std::nullopt;
    }
    return std::string(std::istreambuf_iterator<char>(stream), std::istreambuf_iterator<char>());
}

/// Runs the scenarios asked for and prints one line each, then the problems of those that failed.
int run_tests(const game::Game& game, const Arguments& arguments,
              std::span<const game::ModuleEntry> modules, std::ostream& out, std::ostream& err) {
    std::vector<const game::ScenarioData*> selected;
    std::size_t left_out = 0;
    std::size_t index = 0;
    for (const game::ScenarioData& scenario : game.scenarios) {
        if (!arguments.scenario.empty() && scenario.name != arguments.scenario) {
            continue;
        }
        // A scenario asked for by name runs, long or not.
        if (arguments.quick && scenario.long_run && arguments.scenario.empty()) {
            left_out += 1U;
            continue;
        }
        if (index % arguments.parts == arguments.part) {
            selected.push_back(&scenario);
        }
        index += 1U;
    }
    if (selected.empty()) {
        if (!arguments.scenario.empty()) {
            err << arguments.game_path << ": no scenario named \"" << arguments.scenario << "\"\n";
            return exit_invalid;
        }
        out << game.manifest.name << ": no scenarios";
        if (left_out > 0U) {
            out << " (" << left_out << " long left out)";
        }
        out << "\n";
        return exit_ok;
    }
    std::size_t failed = 0;
    for (const game::ScenarioData* scenario : selected) {
        const game::ScenarioReport report = game::run_scenario(game, *scenario, modules);
        out << (report.passed() ? "PASS " : "FAIL ") << game.manifest.name << '/' << report.name
            << " (" << scenario->ticks << " ticks)\n";
        for (const std::string& failure : report.failures) {
            out << "     " << failure << '\n';
        }
        failed += report.passed() ? 0U : 1U;
    }
    out << selected.size() - failed << " passed, " << failed << " failed";
    if (left_out > 0U) {
        out << ", " << left_out << " long left out";
    }
    out << "\n";
    return failed == 0 ? exit_ok : exit_invalid;
}

} // namespace

int run_gerun(const std::vector<std::string>& args, std::ostream& out, std::ostream& err) {
    return run_gerun(args, linked_modules(), out, err);
}

int run_gerun(const std::vector<std::string>& args, std::span<const game::ModuleEntry> modules,
              std::ostream& out, std::ostream& err) {
    Arguments arguments;
    if (const std::string problem = parse(args, arguments); !problem.empty()) {
        err << problem << "\n\n" << usage_text;
        return exit_usage;
    }

    game::LoadedGame loaded =
        game::load_game(arguments.game_path, read_file, game::catalog_of(modules));
    for (const module::Diagnostic& diagnostic : loaded.diagnostics) {
        err << diagnostic.to_string() << '\n';
    }
    if (!loaded.ok()) {
        return exit_invalid;
    }

    if (arguments.test) {
        return run_tests(loaded.game, arguments, modules, out, err);
    }

    if (!arguments.scene.empty()) {
        if (loaded.game.find_scene(arguments.scene) == nullptr) {
            err << arguments.game_path << ": no scene is named \"" << arguments.scene << "\"\n";
            return exit_invalid;
        }
        loaded.game.manifest.start_scene = arguments.scene;
    }

    if (arguments.play) {
        return play_commands(loaded.game, modules, std::cin, out, err) ? exit_ok : exit_invalid;
    }

    app::App app;
    const game::SetupResult setup = game::setup_game(app, loaded.game, modules);
    for (const std::string& problem : setup.problems) {
        err << arguments.game_path << ": " << problem << '\n';
    }
    if (!setup.ok()) {
        return exit_invalid;
    }

    app.run_frames(arguments.ticks);
    out << loaded.game.manifest.name << ": " << arguments.ticks << " ticks, "
        << app.world().entity_count() << " entities, fingerprint "
        << game::format_fingerprint(app.world().fingerprint()) << '\n';
    return exit_ok;
}

} // namespace ge::runner
