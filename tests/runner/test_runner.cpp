#include "../support/mini_test.hpp"
#include "runner.hpp"

#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <streambuf>
#include <string>
#include <vector>

namespace {

struct Run {
    int code = 0;
    std::string out;
    std::string err;
};

Run gerun(const std::vector<std::string>& args) {
    std::ostringstream out;
    std::ostringstream err;
    Run run;
    run.code = ge::runner::run_gerun(args, out, err);
    run.out = out.str();
    run.err = err.str();
    return run;
}

bool has(const std::string& text, const char* fragment) {
    return text.find(fragment) != std::string::npos;
}

const std::string sparks = std::string(GE_SOURCE_DIR) + "/games/sparks/game.json";
const std::string pilot = std::string(GE_SOURCE_DIR) + "/games/pilot/game.json";

/// A scratch game directory, removed when the test ends.
class Scratch {
public:
    explicit Scratch(const std::string& name)
        : root_(std::filesystem::temp_directory_path() / ("ge_runner_test_" + name)) {
        std::error_code error;
        std::filesystem::remove_all(root_, error);
        std::filesystem::create_directories(root_, error);
    }
    Scratch(const Scratch&) = delete;
    Scratch& operator=(const Scratch&) = delete;
    Scratch(Scratch&&) = delete;
    Scratch& operator=(Scratch&&) = delete;
    ~Scratch() {
        std::error_code error;
        std::filesystem::remove_all(root_, error);
    }
    void write(const std::string& name, const std::string& content) const {
        std::ofstream(root_ / name, std::ios::binary) << content;
    }
    [[nodiscard]] std::string path(const std::string& name) const {
        return (root_ / name).generic_string();
    }

private:
    std::filesystem::path root_;
};

const char* const tiny_game = R"({
    "schema_version": 1, "name": "tiny", "modules": ["transform2d"],
    "prefabs": [], "scenes": ["main.json"], "start_scene": "main" %s
})";

std::string tiny(const char* extra) {
    std::string text = tiny_game;
    text.replace(text.find("%s"), 2, extra);
    return text;
}

/// The value of an environment variable, empty when it is not set.
std::string environment(const char* name) {
#ifdef _WIN32
    char* value = nullptr;
    std::size_t size = 0;
    if (_dupenv_s(&value, &size, name) != 0 || value == nullptr) {
        return {};
    }
    std::string out = value;
    std::free(value); // NOLINT(cppcoreguidelines-no-malloc,cppcoreguidelines-owning-memory)
    return out;
#else
    // NOLINTNEXTLINE(concurrency-mt-unsafe)
    const char* value = std::getenv(name);
    return value == nullptr ? std::string() : std::string(value);
#endif
}

} // namespace

TEST_CASE("runner: a game made only of JSON files runs") {
    const Run run = gerun({sparks, "--ticks", "60"});
    CHECK(run.code == 0);
    CHECK(run.err.empty());
    CHECK(has(run.out, "sparks: 60 ticks, 4 entities, fingerprint "));
}

TEST_CASE("runner: entities live and die by the data alone") {
    // The embers have 90 ticks of life; the two drifters never expire.
    CHECK(has(gerun({sparks, "--ticks", "89"}).out, "4 entities"));
    CHECK(has(gerun({sparks, "--ticks", "120"}).out, "2 entities"));
}

TEST_CASE("runner: the same game gives the same state, a longer run another") {
    const Run first = gerun({sparks, "--ticks", "100"});
    const Run second = gerun({sparks, "--ticks", "100"});
    const Run longer = gerun({sparks, "--ticks", "101"});
    CHECK(first.out == second.out);
    CHECK(first.out != longer.out);
}

TEST_CASE("runner: usage problems") {
    CHECK(gerun({}).code == 2);
    CHECK(has(gerun({}).err, "no game file given"));
    CHECK(gerun({sparks, "--ticks"}).code == 2);
    CHECK(gerun({sparks, "--ticks", "ten"}).code == 2);
    CHECK(has(gerun({sparks, "--ticks", "10x"}).err, "whole number"));
    CHECK(gerun({sparks, "--speed"}).code == 2);
    for (const char* part : {"1", "2/2", "x/2", "0/", "0/0"}) {
        CHECK(has(gerun({sparks, "--part", part}).err, "--part needs I/N"));
    }
    CHECK(gerun({sparks, "--part"}).code == 2);
    CHECK(has(gerun({sparks, sparks}).err, "only one game file"));
}

TEST_CASE("runner: the parts of a game's scenarios share them out") {
    // sparks has two scenarios: each part plays one, and a part beyond them plays none.
    const Run first = gerun({sparks, "--part", "0/2"});
    const Run second = gerun({sparks, "--part", "1/2"});
    CHECK(has(first.out, "1 passed, 0 failed"));
    CHECK(has(second.out, "1 passed, 0 failed"));
    CHECK(first.out != second.out);
    const Run none = gerun({sparks, "--part", "2/3"});
    CHECK(none.code == 0);
    CHECK(has(none.out, "no scenarios"));
}

TEST_CASE("runner: --play obeys what it reads, one answer a command") {
    std::stringbuf said("see ship.transform2d.Position.x\nset move_x 1\n"
                        "run 2 ship.transform2d.Velocity.x\nrun 28\n\n"
                        "see ship.transform2d.Velocity.x nobody.transform2d.Position.x\r\n"
                        "dance\nset move_x\nrun\nrun -1\nsee ship\n");
    std::streambuf* before = std::cin.rdbuf(&said);
    const Run run = gerun({pilot, "--play"});
    std::cin.rdbuf(before);
    CHECK(run.code == 0);
    CHECK(has(run.out, "0 100.0\n0\n1 120.0\n2 120.0\n30\n"));
    CHECK(has(run.out, "\n30 120.0 none\nerror unknown command \"dance\"\n"));
    CHECK(has(run.out, "error set needs an action and a number\nerror run needs a number"));
    CHECK(has(run.out, "error run takes at most 1000000 ticks\n"));
    CHECK(has(run.out, "error \"ship\" is not"));
}

TEST_CASE("runner: --scene starts the game in another scene") {
    const std::string treasure = std::string(GE_SOURCE_DIR) + "/games/treasure_run/game.json";
    const Run first = gerun({treasure, "--ticks", "1"});
    const Run credits = gerun({treasure, "--ticks", "1", "--scene", "credits"});
    CHECK(first.code == 0);
    CHECK(credits.code == 0);
    CHECK(first.out != credits.out);
    const Run nowhere = gerun({treasure, "--play", "--scene", "nowhere"});
    CHECK(nowhere.code == 1);
    CHECK(has(nowhere.err, "no scene is named \"nowhere\""));
    CHECK(gerun({treasure, "--scene"}).code == 2);
}

TEST_CASE("runner: an invalid game is reported with its problems") {
    const Run missing = gerun({"/definitely/not/here/game.json"});
    CHECK(missing.code == 1);
    CHECK(has(missing.err, "cannot read the file"));
    CHECK(missing.out.empty());
}

TEST_CASE("runner: --test runs the scenarios of the reference games") {
    const Run sparks_run = gerun({sparks, "--test"});
    CHECK(sparks_run.code == 0);
    CHECK(has(sparks_run.out, "PASS sparks/embers_burn_out (120 ticks)"));
    CHECK(has(sparks_run.out, "2 passed, 0 failed"));
    const Run pilot_run = gerun({pilot, "--test"});
    CHECK(pilot_run.code == 0);
    CHECK(has(pilot_run.out, "PASS pilot/fly_right_then_stop (180 ticks)"));
    CHECK(has(pilot_run.out, "3 passed, 0 failed"));
}

TEST_CASE("runner: --scenario picks one") {
    const Run one = gerun({pilot, "--scenario", "idle"});
    CHECK(one.code == 0);
    CHECK(has(one.out, "PASS pilot/idle"));
    CHECK(has(one.out, "1 passed, 0 failed"));
    CHECK(!has(one.out, "wraps"));
    const Run unknown = gerun({pilot, "--scenario", "nope"});
    CHECK(unknown.code == 1);
    CHECK(has(unknown.err, "no scenario named \"nope\""));
    CHECK(gerun({pilot, "--scenario"}).code == 2);
}

TEST_CASE("runner: a failing scenario is reported and fails the run") {
    const Scratch scratch("failing");
    scratch.write("game.json", R"({
        "schema_version": 1, "name": "tiny", "modules": ["transform2d"],
        "scenes": ["main.json"], "scenarios": ["check.json"], "start_scene": "main"
    })");
    scratch.write("main.json", R"({"schema_version": 1, "name": "main", "entities": [
        {"name": "ball", "components": {"transform2d.Position": {"x": 1}}}]})");
    scratch.write("check.json", R"({"schema_version": 1, "name": "ball_moves", "ticks": 10,
        "expect": ["ball.transform2d.Position.x == 5"]})");
    const Run run = gerun({scratch.path("game.json"), "--test"});
    CHECK(run.code == 1);
    CHECK(has(run.out, "FAIL tiny/ball_moves (10 ticks)"));
    CHECK(has(run.out, "\"ball.transform2d.Position.x == 5\" is false (the value is 1)"));
    CHECK(has(run.out, "0 passed, 1 failed"));
}

TEST_CASE("runner: a game without scenarios has nothing to test") {
    const Scratch scratch("none");
    scratch.write("game.json", tiny(""));
    scratch.write("main.json", R"({"schema_version": 1, "name": "main", "entities": [
        {"components": {"transform2d.Position": {}}}]})");
    const Run run = gerun({scratch.path("game.json"), "--test"});
    CHECK(run.code == 0);
    CHECK(has(run.out, "tiny: no scenarios"));
}

TEST_CASE("runner: a scenario that does not match the game stops the run") {
    const Scratch scratch("invalid");
    scratch.write("game.json", tiny(R"(, "scenarios": ["s.json"])"));
    scratch.write("main.json", R"({"schema_version": 1, "name": "main", "entities": [
        {"name": "ball", "components": {"transform2d.Position": {}}}]})");
    scratch.write("s.json", R"({"schema_version": 1, "name": "s", "ticks": 5,
        "expect": ["bal gone"]})");
    const Run run = gerun({scratch.path("game.json"), "--test"});
    CHECK(run.code == 1);
    CHECK(has(run.err, "no entity named \"bal\" (did you mean \"ball\"?)"));
}

TEST_CASE("runner: --quick leaves out the long scenarios, unless one is asked for by name") {
    const Scratch scratch("quick");
    scratch.write("game.json", tiny(R"(, "scenarios": ["short.json", "long.json"])"));
    scratch.write("main.json", R"({"schema_version": 1, "name": "main", "entities": [
        {"name": "ball", "components": {"transform2d.Position": {"x": 1}}}]})");
    scratch.write("short.json", R"({"schema_version": 1, "name": "short", "ticks": 5,
        "expect": ["ball.transform2d.Position.x == 1"]})");
    scratch.write("long.json", R"({"schema_version": 1, "name": "long", "ticks": 50, "long": true,
        "expect": ["ball.transform2d.Position.x == 1"]})");
    const Run all = gerun({scratch.path("game.json"), "--test"});
    CHECK(all.code == 0);
    CHECK(has(all.out, "2 passed, 0 failed\n"));
    const Run quick = gerun({scratch.path("game.json"), "--test", "--quick"});
    CHECK(quick.code == 0);
    CHECK(has(quick.out, "PASS tiny/short"));
    CHECK(!has(quick.out, "tiny/long"));
    CHECK(has(quick.out, "1 passed, 0 failed, 1 long left out"));
    const Run named = gerun({scratch.path("game.json"), "--quick", "--scenario", "long"});
    CHECK(has(named.out, "PASS tiny/long"));
    scratch.write("long.json", R"({"schema_version": 1, "name": "long", "ticks": 50, "long": 1})");
    CHECK(has(gerun({scratch.path("game.json"), "--test"}).err, "expected true or false"));
}

TEST_CASE("runner: the scenarios of every game of the repository pass") {
    // CTest runs this test once per game, side by side, and a big game in several parts
    // (tests/CMakeLists.txt). Without these variables, all the games run here.
    const std::string only = environment("GE_SCENARIO_GAME");
    const std::string part = environment("GE_SCENARIO_PART");
    // The continuous integration asks to be quick: the long scenarios are left out, and the few
    // that remain run together, as loading the game is then most of the work.
    const bool quick = !environment("GE_QUICK_SCENARIOS").empty();
    if (quick && !part.empty() && !part.starts_with("0/")) {
        return;
    }
    int games = 0;
    for (const auto& entry :
         std::filesystem::directory_iterator(std::string(GE_SOURCE_DIR) + "/games")) {
        const std::string manifest = (entry.path() / "game.json").generic_string();
        if (!std::filesystem::exists(manifest) ||
            (!only.empty() && entry.path().filename() != only)) {
            continue;
        }
        ++games;
        std::vector<std::string> args{manifest, "--test"};
        if (quick) {
            args.emplace_back("--quick");
        } else if (!part.empty()) {
            args.insert(args.end(), {"--part", part});
        }
        const Run run = gerun(args);
        CHECK(run.err.empty());
        CHECK(run.code == 0);
        if (run.code != 0) {
            std::fputs(run.out.c_str(), stderr);
        }
    }
    CHECK(games >= (only.empty() ? 2 : 1));
}

TEST_CASE("runner: the launcher is a game whose scenarios pass") {
    const Run run = gerun({std::string(GE_SOURCE_DIR) + "/tools/launcher/game.json", "--test"});
    CHECK(run.err.empty());
    CHECK(run.code == 0);
    if (run.code != 0) {
        std::fputs(run.out.c_str(), stderr);
    }
}
