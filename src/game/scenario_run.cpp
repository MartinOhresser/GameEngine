#include "ge/app/host.hpp"
#include "ge/app/input.hpp"
#include "ge/app/lists.hpp"
#include "ge/app/runtime_lists.hpp"
#include "ge/app/save.hpp"
#include "ge/app/saved_game.hpp"
#include "ge/app/settings.hpp"
#include "ge/app/snapshot.hpp"
#include "ge/app/viewport.hpp"
#include "ge/game/scenario.hpp"
#include "ge/platform/backend.hpp"

#include <algorithm>
#include <cmath>
#include <map>
#include <memory>
#include <optional>
#include <utility>

namespace ge::game {

namespace {

/// Numbers that differ by less than this (relative to their size) are equal:
/// game values are floats, so "== 0.1" must not depend on the last bit.
constexpr double tolerance = 1e-4;

bool holds(Compare compare, double actual, double expected) {
    const double scale = std::max(1.0, std::abs(expected));
    const bool equal = std::abs(actual - expected) <= tolerance * scale;
    switch (compare) {
    case Compare::Eq:
        return equal;
    case Compare::Ne:
        return !equal;
    case Compare::Lt:
        return actual < expected && !equal;
    case Compare::Le:
        return actual < expected || equal;
    case Compare::Gt:
        return actual > expected && !equal;
    case Compare::Ge:
        return actual > expected || equal;
    }
    return false; // GCOVR_EXCL_LINE: unreachable for valid enum values
}

double as_number(const json::Value& value) {
    if (value.is_bool()) {
        return value.as_bool() ? 1.0 : 0.0;
    }
    return value.as_real();
}

double scalar_number(const app::Scalar& scalar) {
    return app::scalar_as<double>(scalar);
}

/// 20 rather than 20.0 for whole numbers.
std::string show(double number) {
    if (std::abs(number) < 1e15 && number == std::floor(number)) {
        return std::to_string(static_cast<long long>(number));
    }
    return json::dump(json::Value::real(number), 0);
}

/// One scenario run: the app, and the entities named by the start scene.
struct Run {
    app::App app;
    SetupResult setup;
    const Game* game = nullptr; ///< The game being played, for the names of its scenes.
};

/// The entity a scenario names: looked up in the running world, so that a
/// scene change is followed, with the start scene's names as a fallback.
ecs::Entity find_named(const Run& run, std::string_view name) {
    if (const auto* names = run.app.world().resource<app::EntityNames>(); names != nullptr) {
        const ecs::Entity found = names->find(name);
        if (run.app.world().is_alive(found)) {
            return found;
        }
    }
    return run.setup.find(name);
}

std::string failure(const Check& check, const std::string& detail) {
    return "tick " + std::to_string(check.at) + ": \"" + check.text + "\" is false (" + detail +
           ")";
}

void check_field(const Run& run, const Check& check, std::vector<std::string>& failures) {
    const ecs::Entity entity = find_named(run, check.entity);
    if (!run.app.world().is_alive(entity)) {
        failures.push_back(failure(check, "\"" + check.entity + "\" no longer exists"));
        return;
    }
    const app::ComponentInfo* component = find_component_info(run.app, check.component);
    const std::optional<app::Scalar> actual =
        component != nullptr && component->read != nullptr
            ? component->read(run.app.world(), entity, check.field)
            : std::nullopt;
    if (!actual) {
        failures.push_back(failure(check, "\"" + check.entity + "\" has no " + check.component));
        return;
    }
    const double number = scalar_number(*actual);
    if (!holds(check.compare, number, as_number(check.value))) {
        failures.push_back(failure(check, "the value is " + show(number)));
    }
}

/// A host command is "called" when it is waiting in the queue: no host drains it in a scenario.
void check_host_call(const Run& run, const Check& check, std::vector<std::string>& failures) {
    const std::vector<std::string> commands = run.game->ref_names("host_command");
    const auto found = std::find(commands.begin(), commands.end(), check.entity);
    const auto* requests = run.app.world().resource<app::HostRequests>();
    const auto index = static_cast<std::uint32_t>(found - commands.begin());
    const bool called =
        found != commands.end() && requests != nullptr &&
        std::any_of(requests->pending.begin(), requests->pending.end(),
                    [index](const app::HostRequest& request) { return request.command == index; });
    if (!called) {
        failures.push_back(failure(check, "the game did not call it"));
    }
}

void evaluate(const Run& run, const Check& check, std::vector<std::string>& failures) {
    switch (check.kind) {
    case CheckKind::Field:
        check_field(run, check, failures);
        break;
    case CheckKind::EntityCount: {
        const auto count = static_cast<double>(run.app.world().entity_count());
        if (!holds(check.compare, count, as_number(check.value))) {
            failures.push_back(failure(check, "there are " + show(count) + " entities"));
        }
        break;
    }
    case CheckKind::Alive:
    case CheckKind::Gone: {
        const bool alive = run.app.world().is_alive(find_named(run, check.entity));
        if (alive != (check.kind == CheckKind::Alive)) {
            failures.push_back(failure(
                check, "\"" + check.entity + (alive ? "\" still exists" : "\" no longer exists")));
        }
        break;
    }
    case CheckKind::Scene: {
        const auto* current = run.app.world().resource<app::CurrentScene>();
        const std::string actual = current != nullptr && current->index < run.game->scenes.size()
                                       ? run.game->scenes[current->index].name
                                       : std::string("(none)");
        if (actual != check.entity) {
            failures.push_back(failure(check, "the game is in the scene \"" + actual + "\""));
        }
        break;
    }
    case CheckKind::Quit: {
        const auto* quit = run.app.world().resource<app::QuitRequest>();
        if (quit == nullptr || !quit->requested) {
            failures.push_back(failure(check, "the game did not ask to quit"));
        }
        break;
    }
    case CheckKind::HostCall:
        check_host_call(run, check, failures);
        break;
    case CheckKind::ListSelected: {
        const auto* lists = run.app.world().resource<app::RuntimeLists>();
        const auto actual = static_cast<double>(lists == nullptr ? app::RuntimeLists::none
                                                                 : lists->selected(check.entity));
        if (!holds(check.compare, actual, as_number(check.value))) {
            failures.push_back(failure(check, "the selected item is " + show(actual)));
        }
        break;
    }
    case CheckKind::Fingerprint: {
        const std::uint64_t actual = run.app.world().fingerprint();
        if ((actual == check.fingerprint) != (check.compare == Compare::Eq)) {
            failures.push_back(failure(check, "the fingerprint is " + format_fingerprint(actual)));
        }
        break;
    }
    }
}

/// The game as the scenario starts it: its scene, its screen, its lists.
bool set_up(Run& run, const Game& started, const ScenarioData& scenario,
            std::span<const ModuleEntry> modules) {
    run.game = &started;
    run.setup = setup_game(run.app, started, modules);
    if (!run.setup.ok()) {
        return false;
    }
    if (scenario.screen_width > 0 && started.manifest.window_adapt) {
        // The drawing area takes the shape of the screen, as the window of a player does.
        auto* view = run.app.world().resource<app::Viewport>();
        const Manifest& manifest = started.manifest;
        const auto [width, height] = platform::adapted_view(
            static_cast<int>(manifest.window_width), static_cast<int>(manifest.window_height),
            manifest.window_min_aspect, manifest.window_max_aspect, scenario.screen_width,
            scenario.screen_height);
        view->width = static_cast<std::uint32_t>(width);
        view->height = static_cast<std::uint32_t>(height);
    }
    if (auto* lists = run.app.world().resource<app::RuntimeLists>(); lists != nullptr) {
        for (const auto& list : scenario.lists) {
            lists->set(list.first, list.second);
        }
    }
    return true;
}

/// Gives `to` what the program around the game keeps from one run to the next, which is not in a
/// copy of the world.
template <typename... Rs>
void hand_over(const app::App& from, app::App& to) {
    const auto one = [&from, &to]<typename R>(const R* kept) {
        static_cast<void>(from);
        if (kept != nullptr) {
            to.world().insert_resource(R(*kept));
        }
    };
    (one(from.world().resource<Rs>()), ...);
}

/// The first field of a component that is not the same in two worlds, or nothing.
std::string different_in(const app::ModuleInfo& module, const app::ComponentInfo& component,
                         const ecs::World& a, const ecs::World& b) {
    const std::string name = std::string(module.name) + "." + std::string(component.name);
    if (component.entities(a).size() != component.entities(b).size()) {
        return name + ", which not as many entities have";
    }
    for (const ecs::Entity entity : component.entities(a)) {
        for (const app::FieldInfo& field : component.fields) {
            if (component.read(a, entity, field.name) != component.read(b, entity, field.name)) {
                return name + "." + std::string(field.name);
            }
        }
    }
    return {};
}

/// The fingerprint of every resource, by the name it is saved under; those that are not saved
/// count together.
std::map<std::string_view, std::uint64_t> resources_of(const ecs::World& world) {
    std::map<std::string_view, std::uint64_t> found;
    world.each_resource([&found](std::string_view name, AfterLoad fate, const auto& resource) {
        const std::string_view remade =
            fate == AfterLoad::Remade ? "a resource that is Remade" : "a resource that is Outside";
        if (name.empty()) {
            const std::uint64_t nothing = Hasher{}.value();
            const std::uint64_t digest = resource.digest().value_or(nothing);
            found[remade] += digest == nothing ? 0U : digest;
            return;
        }
        StateWriter writer; // what it writes: some give nothing to hash
        resource.save(writer);
        Hasher hasher;
        hasher.add_bytes(writer.bytes());
        found[name] = hasher.value();
    });
    return found;
}

/// What two worlds that should be the same first differ by, to tell where to look.
std::string difference_of(const app::App& a, const app::App& b) {
    for (const app::ModuleInfo& module : a.modules()) {
        for (const app::ComponentInfo& component : module.components) {
            std::string found = different_in(module, component, a.world(), b.world());
            if (!found.empty()) {
                return found;
            }
        }
    }
    if (a.world().entities() != b.world().entities()) {
        return "the entities alive";
    }
    const auto in_b = resources_of(b.world());
    for (const auto& [name, digest] : resources_of(a.world())) {
        const auto other = in_b.find(name);
        if (other == in_b.end() || other->second != digest) {
            return std::string(name);
        }
    }
    return "the free entities";
}

/// Goes on with a new run of the game, started from nothing and given a copy of the world of this
/// one, as a player who takes a saved game up again. Returns what went wrong, or nothing.
std::string take_up_again(std::unique_ptr<Run>& run, const Game& started,
                          const ScenarioData& scenario, std::span<const ModuleEntry> modules) {
    const app::Snapshot copy = app::take_snapshot(run->app);
    if (!copy.ok()) {
        return "the world cannot be copied: " + copy.problems.front();
    }
    auto next = std::make_unique<Run>();
    if (!set_up(*next, started, scenario, modules)) {
        return "the game does not start a second time"; // GCOVR_EXCL_LINE
    }
    hand_over<app::SaveData, app::SavedGame, app::Settings, app::RuntimeLists, app::QuitRequest,
              app::HostRequests>(run->app, next->app);
    const app::SnapshotRead read = app::restore_snapshot(next->app, copy.bytes);
    if (!read.ok() || !read.notes.empty()) {
        return "the copy of the world cannot be read back: " +
               (read.ok() ? read.notes.front() : read.error);
    }
    if (app::take_snapshot(next->app).bytes != copy.bytes) {
        return "the copy of the world is not the same world, by " +
               difference_of(run->app, next->app);
    }
    next->setup.named = run->setup.named;
    run = std::move(next);
    return {};
}

/// What a run of a scenario is given and gives back.
struct Outcome {
    /// The fingerprint at the end, or nothing if the game did not start.
    std::optional<std::uint64_t> fingerprint;
    std::vector<std::string> setup_problems;
    /// What went wrong when the world was copied and taken up again.
    std::string cut_problem;
    /// The game as the run left it.
    std::unique_ptr<Run> run;
};

/// Goes on from the saved game the play asked for, `done` ticks after the start of the scenario:
/// what the scenario presses after that comes at the same moment all the same.
void load_saved_game(std::unique_ptr<Run>& run, const Game& started, const ScenarioData& scenario,
                     std::span<const ModuleEntry> modules, std::span<const std::byte> copy,
                     std::uint64_t done) {
    auto next = std::make_unique<Run>();
    if (!set_up(*next, started, scenario, modules) || !app::take_up(next->app, run->app, copy)) {
        return;
    }
    next->app.world().insert_resource(inputs_after(scenario, done, next->app.tick_count()));
    run = std::move(next);
}

/// Runs the scenario once. Checks are only evaluated when `failures` is given. With `cut_at`, the
/// game is stopped at that tick and taken up again by a new one, from a copy of its world.
Outcome run_once(const Game& game, const ScenarioData& scenario,
                 std::span<const ModuleEntry> modules, std::vector<std::string>* failures,
                 std::optional<std::uint64_t> cut_at) {
    Outcome outcome;
    auto run = std::make_unique<Run>();
    Game started = game;
    if (!scenario.scene.empty()) {
        started.manifest.start_scene = scenario.scene;
    }
    if (!set_up(*run, started, scenario, modules)) {
        outcome.setup_problems = run->setup.problems;
        return outcome;
    }
    if (auto* save = run->app.world().resource<app::SaveData>(); save != nullptr) {
        for (const auto& [key, value] : scenario.save) {
            save->set(key, value);
        }
        save->mark_clean();
    }
    run->app.world().insert_resource(inputs_after(scenario, 0U, 0U));
    std::vector<const Check*> ordered;
    ordered.reserve(scenario.checks.size());
    for (const Check& check : scenario.checks) {
        ordered.push_back(&check);
    }
    std::stable_sort(ordered.begin(), ordered.end(),
                     [](const Check* a, const Check* b) { return a->at < b->at; });

    std::uint64_t done = 0;
    app::MemoryStore store; // the scenario's own saved game
    if (!scenario.saved_game.empty()) {
        const auto bytes = std::as_bytes(std::span(scenario.saved_game));
        store.write({bytes.begin(), bytes.end()});
        static_cast<void>(store.written()); // it is not this play that wrote it
    }
    const auto run_until = [&](std::uint64_t tick) {
        while (true) {
            if (cut_at == done) {
                cut_at.reset();
                outcome.cut_problem = take_up_again(run, started, scenario, modules);
            }
            if (done >= tick) {
                return;
            }
            run->app.run_frames(1);
            done += 1U;
            if (const auto copy = app::serve_saved_game(run->app, store); copy.has_value()) {
                load_saved_game(run, started, scenario, modules, *copy, done);
            }
        }
    };
    for (const Check* check : ordered) {
        run_until(check->at);
        if (failures != nullptr) {
            evaluate(*run, *check, *failures);
        }
    }
    run_until(scenario.ticks);
    outcome.fingerprint = run->app.world().fingerprint();
    outcome.run = std::move(run);
    return outcome;
}

} // namespace

app::ScriptedInput inputs_after(const ScenarioData& scenario, std::uint64_t done,
                                std::uint64_t now) {
    app::ScriptedInput script;
    for (const ScenarioInput& input : scenario.inputs) {
        if (input.tick >= done) {
            script.add(input.tick - done + now, input.action, input.value);
        }
    }
    return script;
}

ScenarioReport run_scenario(const Game& game, const ScenarioData& scenario,
                            std::span<const ModuleEntry> modules) {
    ScenarioReport report;
    report.name = scenario.name;
    Outcome first = run_once(game, scenario, modules, &report.failures, std::nullopt);
    if (!first.fingerprint) {
        report.failures = std::move(first.setup_problems);
        return report;
    }
    report.fingerprint = *first.fingerprint;
    first.run.reset(); // one world at a time in memory
    // The second run is stopped in the middle and taken up again from a copy of its world: it
    // must end in the same state all the same.
    const Outcome second = run_once(game, scenario, modules, nullptr, scenario.ticks / 2U);
    if (second.fingerprint == first.fingerprint && second.cut_problem.empty()) {
        return report;
    }
    // Is it the copy, or the game itself?
    const Outcome whole = run_once(game, scenario, modules, nullptr, std::nullopt);
    if (whole.fingerprint != first.fingerprint) {
        report.failures.push_back("not deterministic: two runs of the scenario ended in "
                                  "different states (" +
                                  format_fingerprint(*first.fingerprint) + " and " +
                                  format_fingerprint(whole.fingerprint.value_or(0)) + ")");
        return report;
    }
    report.failures.push_back(
        "stopped at tick " + std::to_string(scenario.ticks / 2U) + " and taken up again, " +
        (second.cut_problem.empty()
             ? "it ended in another state, by " + difference_of(whole.run->app, second.run->app) +
                   ": something that is not in the copy of the world counts"
             : second.cut_problem));
    return report;
}

} // namespace ge::game
