// The tables of numbers of the manifest ("grids"): read, checked, named, given to the modules.
#include "ge/app/app.hpp"
#include "ge/app/grid.hpp"
#include "ge/app/lists.hpp"
#include "ge/game/game.hpp"
#include "ge/game/package.hpp"
#include "ge/game/runtime.hpp"

#include "../support/mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <map>
#include <optional>
#include <string>
#include <vector>

namespace {

using Files = std::map<std::string, std::string>;

ge::game::LoadedGame load(const Files& files) {
    return ge::game::load_game(
        "g/game.json",
        [&files](const std::string& path) -> std::optional<std::string> {
            const auto found = files.find(path);
            return found == files.end() ? std::nullopt : std::optional<std::string>(found->second);
        },
        ge::game::Catalog{});
}

Files game_with(const std::string& grid) {
    return {{"g/game.json", R"({"schema_version": 1, "name": "hills", "modules": [],
                "grids": ["grids/hills.json"], "scenes": ["main.json"], "start_scene": "main"})"},
            {"g/main.json", R"({"schema_version": 1, "name": "main", "entities": []})"},
            {"g/grids/hills.json", grid}};
}

bool mentions(const ge::game::LoadedGame& loaded, const char* fragment) {
    return std::ranges::any_of(loaded.diagnostics, [fragment](const auto& diagnostic) {
        return diagnostic.to_string().find(fragment) != std::string::npos;
    });
}

} // namespace

TEST_CASE("grids: a table of numbers of the manifest reaches the world and the package") {
    const ge::game::LoadedGame loaded = load(
        game_with(R"({"schema_version": 1, "name": "hills", "rows": [[0, 1.5, 3], [4, 5, 6]]})"));
    CHECK(loaded.diagnostics.empty());
    CHECK(loaded.game.ref_names("grid") == std::vector<std::string>{"hills"});
    const std::vector<std::string> files = ge::game::package_files(loaded, "g/game.json");
    CHECK(std::ranges::find(files, "grids/hills.json") != files.end());
    ge::app::App app;
    CHECK(ge::game::setup_game(app, loaded.game, {}).ok());
    CHECK(app.world().resource<ge::app::ListNames>()->name("grid", 0U) == "hills");
    const auto* grids = app.world().resource<ge::app::NumberGrids>();
    REQUIRE(grids != nullptr);
    const ge::app::NumberGrid* grid = grids->find(0U);
    REQUIRE(grid != nullptr);
    CHECK(grid->columns == 3U);
    CHECK(grid->rows == 2U);
    CHECK(std::abs(grid->at(0.5F, 0.0F) - 1.5F) < 1e-5F);
    CHECK(std::abs(grid->at(1.0F, 1.0F) - 6.0F) < 1e-5F);
    CHECK(std::abs(grid->at(9.0F, -9.0F) - 3.0F) < 1e-5F);
    CHECK(grids->find(1U) == nullptr);
    CHECK(ge::app::NumberGrid{}.at(0.5F, 0.5F) == 0.0F);
}

TEST_CASE("grids: the boards of the manifest's list are named after its tables") {
    Files files = game_with(R"({"schema_version": 1, "name": "hills", "rows": [[0, 1]]})");
    files["g/game.json"] = R"({"schema_version": 1, "name": "hills", "modules": [],
        "grids": ["grids/hills.json"], "lists": {"grid": ["camp", "hills", "bag"]},
        "scenes": ["main.json"], "start_scene": "main"})";
    const ge::game::LoadedGame loaded = load(files);
    CHECK(loaded.diagnostics.empty());
    const std::vector<std::string> names{"hills", "camp", "bag"};
    CHECK(loaded.game.ref_names("grid") == names);
    ge::app::App app;
    CHECK(ge::game::setup_game(app, loaded.game, {}).ok());
    CHECK(app.world().resource<ge::app::ListNames>()->name("grid", 2U) == "bag");
    REQUIRE(app.world().resource<ge::app::NumberGrids>()->find(0U) != nullptr);
    CHECK(app.world().resource<ge::app::NumberGrids>()->find(1U) == nullptr);
}

TEST_CASE("grids: what is wrong in a table is said with its place") {
    CHECK(mentions(load(game_with(R"({"schema_version": 1, "name": "hills"})")), "list of rows"));
    CHECK(mentions(
        load(game_with(R"({"schema_version": 1, "name": "hills", "rows": [[1, 2], [3]]})")),
        "rows[1]"));
    CHECK(mentions(load(game_with(R"({"schema_version": 1, "name": "hills", "rows": [["a"]]})")),
                   "list of numbers"));
    CHECK(mentions(load(game_with(R"({"name": "hills", "rows": [[1]]})")), "schema_version"));
    CHECK(mentions(load(game_with(R"({"schema_version": 2, "name": "hills", "rows": [[1]]})")),
                   "version 1"));
    CHECK(mentions(load(game_with("[1]")), "object"));
    Files twice = game_with(R"({"schema_version": 1, "name": "hills", "rows": [[1]]})");
    twice["g/game.json"] = R"({"schema_version": 1, "name": "hills", "modules": [],
        "grids": ["grids/hills.json", "grids/hills.json"], "scenes": ["main.json"],
        "start_scene": "main"})";
    CHECK(mentions(load(twice), "two grids"));
}
