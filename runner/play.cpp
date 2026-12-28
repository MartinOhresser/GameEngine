#include "play.hpp"

#include "ge/app/input.hpp"
#include "ge/app/saved_game.hpp"
#include "ge/game/scenario.hpp"
#include "ge/json/json.hpp"

#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <istream>
#include <iterator>
#include <memory>
#include <optional>
#include <ostream>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

namespace ge::runner {

namespace {

/// The game being played, and how many ticks of it.
struct Played {
    const game::Game* game;
    std::span<const game::ModuleEntry> modules;
    std::unique_ptr<app::App> app = std::make_unique<app::App>();
    game::SetupResult setup;
    app::MemoryStore store; ///< The saved game of this play, none at first.
    std::uint64_t ticks = 0;
};

/// More at once is a mistake (a number below zero reads as billions).
constexpr std::uint32_t most_ticks = 1'000'000U;

/// Runs a tick; the play may be saved after it, or replaced by the one that was saved.
void run_tick(Played& played) {
    played.app->run_frames(1U);
    played.ticks += 1U;
    const auto copy = app::serve_saved_game(*played.app, played.store);
    if (!copy) {
        return;
    }
    auto next = std::make_unique<app::App>();
    game::SetupResult setup = game::setup_game(*next, *played.game, played.modules);
    if (setup.ok() && app::take_up(*next, *played.app, *copy)) {
        next->world().resource<app::ScriptedInput>()->let_go();
        played.app = std::move(next);
        played.setup = std::move(setup);
    }
}

ecs::Entity entity_named(const Played& played, std::string_view name) {
    if (const auto* names = played.app->world().resource<app::EntityNames>(); names != nullptr) {
        const ecs::Entity found = names->find(name);
        if (played.app->world().is_alive(found)) {
            return found;
        }
    }
    return played.setup.find(name);
}

/// Reads the rest of a line as fields. Empty with a problem if one is not "entity.module.C.field".
std::vector<game::Check> fields_of(std::istream& words, std::string& problem) {
    std::vector<game::Check> fields;
    std::string word;
    while (words >> word) {
        game::Check field;
        problem = game::parse_check(word + " == 0", field);
        if (problem.empty() && field.kind != game::CheckKind::Field) {
            problem = "\"" + word + "\" is not entity.module.Component.field";
        }
        if (!problem.empty()) {
            return {};
        }
        fields.push_back(std::move(field));
    }
    return fields;
}

void tell(const Played& played, const std::vector<game::Check>& fields, std::ostream& out) {
    out << played.ticks;
    for (const game::Check& field : fields) {
        const ecs::Entity entity = entity_named(played, field.entity);
        const app::ComponentInfo* component =
            game::find_component_info(*played.app, field.component);
        std::optional<app::Scalar> value;
        if (component != nullptr && component->read != nullptr &&
            played.app->world().is_alive(entity)) {
            value = component->read(played.app->world(), entity, field.field);
        }
        out << ' '
            << (value ? json::dump(json::Value::real(app::scalar_as<double>(*value)), 0) : "none");
    }
    out << '\n';
}

/// Writes the saved game of this play to a file, for another play to take it up.
std::string keep_saved(Played& played, const std::string& path) {
    const std::vector<std::vector<std::byte>> saved = played.store.read();
    if (saved.empty()) {
        return "nothing was saved yet";
    }
    std::string bytes;
    for (const std::byte one : saved.front()) {
        bytes.push_back(static_cast<char>(one));
    }
    std::ofstream file(std::filesystem::path(path), std::ios::binary);
    file.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
    file.close();
    return file ? std::string{} : "cannot write " + path;
}

/// The saved game of this play is the one of a file, from now on: the game may go on with it.
std::string take_saved(Played& played, const std::string& path) {
    std::ifstream file(std::filesystem::path(path), std::ios::binary);
    if (!file) {
        return "cannot read " + path;
    }
    std::vector<std::byte> bytes;
    for (auto one = std::istreambuf_iterator<char>(file); one != std::istreambuf_iterator<char>();
         ++one) {
        bytes.push_back(static_cast<std::byte>(*one));
    }
    played.store.write(std::move(bytes));
    return {};
}

/// Obeys a line; returns what is wrong with it, or nothing.
std::string obey(Played& played, const std::string& line, std::ostream& out) {
    std::istringstream words(line);
    std::string order;
    words >> order;
    if (order == "set") {
        std::string action;
        float value = 0.0F;
        if (!(words >> action >> value)) {
            return "set needs an action and a number";
        }
        played.app->world().resource<app::ScriptedInput>()->add(played.app->tick_count(), action,
                                                                value);
        out << played.ticks << '\n';
        return {};
    }
    if (order == "keep" || order == "take") {
        std::string path;
        if (!std::getline(words >> std::ws, path)) {
            return order + " needs a file";
        }
        std::string problem =
            order == "keep" ? keep_saved(played, path) : take_saved(played, path);
        if (problem.empty()) {
            out << played.ticks << '\n';
        }
        return problem;
    }
    std::uint32_t count = 0;
    if (order == "run" && !(words >> count)) {
        return "run needs a number of ticks";
    }
    if (count > most_ticks) {
        return "run takes at most " + std::to_string(most_ticks) + " ticks";
    }
    if (order != "run" && order != "see") {
        return "unknown command \"" + order + "\"";
    }
    std::string problem;
    const std::vector<game::Check> fields = fields_of(words, problem);
    if (!problem.empty()) {
        return problem;
    }
    if (order == "see" || fields.empty()) {
        for (std::uint32_t i = 0; i < count; i += 1U) {
            run_tick(played);
        }
        tell(played, fields, out);
        return {};
    }
    for (std::uint32_t i = 0; i < count; i += 1U) {
        run_tick(played);
        tell(played, fields, out);
    }
    return {};
}

} // namespace

bool play_commands(const game::Game& game, std::span<const game::ModuleEntry> modules,
                   std::istream& in, std::ostream& out, std::ostream& err) {
    Played played{.game = &game, .modules = modules, .setup = {}, .store = {}};
    played.setup = game::setup_game(*played.app, game, modules);
    for (const std::string& problem : played.setup.problems) {
        err << problem << '\n';
    }
    if (!played.setup.ok()) {
        return false;
    }
    std::string line;
    while (std::getline(in, line)) {
        if (!line.empty() && line.back() == '\r') {
            line.pop_back();
        }
        if (line.empty()) {
            continue;
        }
        if (const std::string problem = obey(played, line, out); !problem.empty()) {
            out << "error " << problem << '\n';
        }
        out.flush();
    }
    return true;
}

} // namespace ge::runner
