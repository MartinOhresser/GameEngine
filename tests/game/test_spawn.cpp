// Creating entities from prefabs while the game runs, the names of the game's
// lists, and the data that outlives a run.
#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/lists.hpp"
#include "ge/app/save.hpp"
#include "ge/app/spawn.hpp"
#include "ge/game/game.hpp"
#include "ge/game/runtime.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/scene_switch/scene_switch.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "../support/mini_test.hpp"

#include <algorithm>
#include <array>
#include <cstdint>
#include <map>
#include <string>

using ge::game::FileReader;
using ge::game::ModuleEntry;

namespace {

namespace transform2d = ge::mod::transform2d;

const std::array<ModuleEntry, 3> linked = {{
    {&transform2d::info, &transform2d::install},
    {&ge::mod::collision2d::info, &ge::mod::collision2d::install},
    {&ge::mod::scene_switch::info, &ge::mod::scene_switch::install},
}};

using Files = std::map<std::string, std::string>;

Files sample() {
    return {
        {"g/game.json", R"({
            "schema_version": 1, "name": "spawning",
            "modules": ["transform2d", "collision2d", "scene_switch"],
            "lists": {"record": ["best"]},
            "prefabs": ["prefabs/rock.json", "prefabs/arrow.json"],
            "scenes": ["scenes/a.json", "scenes/b.json"],
            "start_scene": "a",
        })"},
        {"g/prefabs/rock.json", R"({"schema_version": 1, "name": "rock", "components": {
            "transform2d.Position": {"x": 1, "y": 2}}})"},
        {"g/prefabs/arrow.json", R"({"schema_version": 1, "name": "arrow", "components": {
            "transform2d.Velocity": {"x": 5}}})"},
        {"g/scenes/a.json", R"({"schema_version": 1, "name": "a", "entities": []})"},
        {"g/scenes/b.json", R"({"schema_version": 1, "name": "b", "entities": []})"},
    };
}

ge::game::LoadedGame load(const Files& files) {
    const FileReader reader = [&files](const std::string& path) -> std::optional<std::string> {
        const auto found = files.find(path);
        if (found == files.end()) {
            return std::nullopt;
        }
        return found->second;
    };
    return ge::game::load_game("g/game.json", reader, ge::game::catalog_of(linked));
}

} // namespace

TEST_CASE("spawn: a request creates the prefab at the given place, between two ticks") {
    const auto loaded = load(sample());
    REQUIRE(loaded.ok());
    ge::app::App app;
    REQUIRE(ge::game::setup_game(app, loaded.game, linked).ok());
    CHECK(loaded.game.ref_names("prefab") == (std::vector<std::string>{"rock", "arrow"}));

    auto* requests = app.world().resource<ge::app::SpawnRequests>();
    requests->spawn(0, 40.0F, 50.0F);
    requests->spawn_moving(1, 3.0F, 4.0F, 0.0F, -7.0F);
    CHECK(app.world().entities().empty());
    app.run_frames(1);

    CHECK(requests->queue.empty());
    const auto entities = app.world().entities();
    REQUIRE(entities.size() == 2);
    const auto* rock = app.world().get<transform2d::Position>(entities[0]);
    REQUIRE(rock != nullptr);
    CHECK(rock->x == 40.0F); // the request's place wins over the prefab's
    CHECK(rock->y == 50.0F);
    const auto* arrow = app.world().get<transform2d::Velocity>(entities[1]);
    REQUIRE(arrow != nullptr);
    CHECK(arrow->x == 0.0F); // so does the request's velocity
    CHECK(arrow->y == -7.0F);
}

TEST_CASE("spawn: a scene change drops the requests that were not served") {
    const auto loaded = load(sample());
    REQUIRE(loaded.ok());
    ge::app::App app;
    REQUIRE(ge::game::setup_game(app, loaded.game, linked).ok());
    app.world().resource<ge::app::SpawnRequests>()->spawn(0, 1.0F, 1.0F);
    ge::game::change_scene(app, loaded.game, 1);
    CHECK(app.world().resource<ge::app::SpawnRequests>()->queue.empty());
    app.run_frames(2);
    CHECK(app.world().entities().empty());
}

TEST_CASE("spawn: the game's lists are available by name") {
    const auto loaded = load(sample());
    REQUIRE(loaded.ok());
    ge::app::App app;
    REQUIRE(ge::game::setup_game(app, loaded.game, linked).ok());
    const auto* lists = app.world().resource<ge::app::ListNames>();
    REQUIRE(lists != nullptr);
    CHECK(lists->name("record", 0) == "best");
    CHECK(lists->name("prefab", 1) == "arrow");
    CHECK(lists->name("scene", 1) == "b");
    CHECK(lists->name("record", 5).empty());
    CHECK(lists->name("nothing", 0).empty());
}

TEST_CASE("spawn: prefab is a built-in list, so a game cannot declare one") {
    Files files = sample();
    files["g/game.json"] = R"({
        "schema_version": 1, "name": "spawning", "modules": ["transform2d"],
        "lists": {"prefab": ["rock"]},
        "scenes": ["scenes/a.json"], "start_scene": "a"})";
    const auto loaded = load(files);
    CHECK(!loaded.ok());
    const bool says_why = std::ranges::any_of(loaded.diagnostics, [](const auto& diagnostic) {
        return diagnostic.to_string().find("built by the engine") != std::string::npos;
    });
    CHECK(says_why);
}

TEST_CASE("save: values are kept by name, and only a real change makes the data dirty") {
    ge::app::SaveData save;
    CHECK(!save.dirty());
    CHECK(save.get("best", 7) == 7);
    CHECK(!save.has("best"));
    save.set("best", 120);
    CHECK(save.dirty());
    CHECK(save.get("best") == 120);
    save.mark_clean();
    save.set("best", 120);
    CHECK(!save.dirty());
    save.set("best", 130);
    CHECK(save.dirty());
}

TEST_CASE("save: the text form round-trips and ignores nonsense lines") {
    ge::app::SaveData save;
    save.set("best height", 1234);
    save.set("coins", -5);
    ge::app::SaveData loaded;
    loaded.from_text(save.to_text());
    CHECK(loaded.get("best height") == 1234);
    CHECK(loaded.get("coins") == -5);
    CHECK(!loaded.dirty());

    loaded.from_text("good 3\nnonsense\n 4\nbad notanumber\nlast 9");
    CHECK(loaded.get("good") == 3);
    CHECK(loaded.get("last") == 9);
    CHECK(!loaded.has("nonsense"));
    CHECK(!loaded.has("bad"));
    CHECK(!loaded.has("coins")); // replaced, not merged
}

TEST_CASE("save: lines that end with a carriage return are read like the others") {
    ge::app::SaveData loaded;
    loaded.from_text("best 100\r\nother 7\r\nlast 9\r");
    CHECK(loaded.get("best") == 100);
    CHECK(loaded.get("other") == 7);
    CHECK(loaded.get("last") == 9);
    CHECK(!loaded.dirty());
}

namespace {

Files with_parts() {
    Files files = sample();
    files["g/game.json"] = R"({
        "schema_version": 1, "name": "spawning",
        "modules": ["transform2d", "collision2d", "scene_switch"],
        "prefabs": ["prefabs/rock.json", "prefabs/pair.json"],
        "scenes": ["scenes/a.json", "scenes/b.json"],
        "start_scene": "a",
    })";
    files["g/prefabs/pair.json"] = R"({"schema_version": 1, "name": "pair",
        "components": {"transform2d.Velocity": {"x": 1}},
        "parts": [
            {"components": {"transform2d.Position": {"x": 10, "y": -5},
                            "transform2d.Velocity": {"x": 2}}},
            {"components": {"transform2d.Position": {"x": -3}}}
        ]})";
    return files;
}

std::uint32_t field_index(const ge::app::App& app, const std::string& name) {
    const auto* table = app.world().resource<ge::app::FieldTable>();
    const auto found = std::find_if(table->entries.begin(), table->entries.end(),
                                    [&name](const auto& entry) { return entry.name == name; });
    CHECK(found != table->entries.end());
    return static_cast<std::uint32_t>(found - table->entries.begin());
}

} // namespace

TEST_CASE("spawn: a prefab's parts come with it, placed from it and owned by it") {
    const auto loaded = load(with_parts());
    REQUIRE(loaded.ok());
    REQUIRE(loaded.game.prefabs[1].parts.size() == 2U);
    ge::app::App app;
    REQUIRE(ge::game::setup_game(app, loaded.game, linked).ok());
    const std::uint32_t speed = field_index(app, "transform2d.Velocity.x");
    app.world().resource<ge::app::SpawnRequests>()->spawn_with(1, 100.0F, 200.0F, {{speed, 9.0}});
    app.run_frames(1);
    const auto entities = app.world().entities();
    REQUIRE(entities.size() == 3U);
    const auto root = entities[0];
    const auto& world = app.world();
    CHECK(world.get<transform2d::Velocity>(root)->x == 9.0F); // the asked field, on the root
    const auto* first = world.get<transform2d::Position>(entities[1]);
    CHECK(first->x == 110.0F);
    CHECK(first->y == 195.0F);
    CHECK(world.get<transform2d::Velocity>(entities[1])->x == 9.0F); // and on a part that has it
    CHECK(world.get<transform2d::Position>(entities[2])->x == 97.0F);
    CHECK(!world.has<transform2d::Velocity>(entities[2])); // not given to a part without it
    CHECK(world.get<transform2d::Owner>(entities[1])->entity == root.to_link());
    CHECK(world.get<transform2d::Owner>(entities[2])->entity == root.to_link());
}

TEST_CASE("spawn: a request can multiply the numbers of a prefab and of its parts") {
    const auto loaded = load(with_parts());
    REQUIRE(loaded.ok());
    ge::app::App app;
    REQUIRE(ge::game::setup_game(app, loaded.game, linked).ok());
    auto* requests = app.world().resource<ge::app::SpawnRequests>();
    requests->spawn_with(1, 0.0F, 0.0F, {});
    requests->queue.back().factors = {{field_index(app, "transform2d.Velocity.x"), 2.5}};
    app.run_frames(1);
    const auto entities = app.world().entities();
    REQUIRE(entities.size() == 3U);
    CHECK(app.world().get<transform2d::Velocity>(entities[1])->x == 5.0F); // 2 in the prefab
    CHECK(!app.world().has<transform2d::Velocity>(entities[2]));
}

TEST_CASE("spawn: parts must be objects with components") {
    Files files = with_parts();
    files["g/prefabs/pair.json"] = R"({"schema_version": 1, "name": "pair",
        "components": {}, "parts": [{"stuff": 1}]})";
    CHECK(!load(files).ok());
}

TEST_CASE("spawn: an entity of a scene made from a prefab gets its parts too") {
    Files files = with_parts();
    files["g/scenes/a.json"] = R"({"schema_version": 1, "name": "a", "entities": [
        {"name": "one", "prefab": "pair", "components": {"transform2d.Position": {"x": 50}}}]})";
    const auto loaded = load(files);
    REQUIRE(loaded.ok());
    ge::app::App app;
    REQUIRE(ge::game::setup_game(app, loaded.game, linked).ok());
    const auto entities = app.world().entities();
    REQUIRE(entities.size() == 3U);
    CHECK(app.world().get<transform2d::Position>(entities[1])->x == 60.0F);
    CHECK(app.world().get<transform2d::Owner>(entities[2])->entity == entities[0].to_link());
}

TEST_CASE("spawn: a kept entity stands in for the new scene's entity of the same name") {
    Files files = sample();
    files["g/scenes/a.json"] = R"({"schema_version": 1, "name": "a", "entities": [
        {"name": "player", "components": {"transform2d.Position": {"x": 7},
                                          "scene_switch.Persistent": {}}},
        {"name": "door", "components": {"transform2d.Position": {"x": 1}}}]})";
    files["g/scenes/b.json"] = R"({"schema_version": 1, "name": "b", "entities": [
        {"name": "player", "components": {"transform2d.Position": {"x": 99}}},
        {"name": "door", "components": {"transform2d.Position": {"x": 2}}}]})";
    const auto loaded = load(files);
    REQUIRE(loaded.ok());
    ge::app::App app;
    REQUIRE(ge::game::setup_game(app, loaded.game, linked).ok());
    app.world().get<transform2d::Position>(app.world().entities()[0])->x = 8.0F;
    ge::game::change_scene(app, loaded.game, 1);
    const auto entities = app.world().entities();
    REQUIRE(entities.size() == 2U); // the kept player and the new door, no second player
    float player = 0.0F;
    float door = 0.0F;
    for (const auto entity : entities) {
        const float x = app.world().get<transform2d::Position>(entity)->x;
        (app.world().has<ge::mod::scene_switch::Persistent>(entity) ? player : door) = x;
    }
    CHECK(player == 8.0F);
    CHECK(door == 2.0F);
}

TEST_CASE("spawn: a named part of a scene's entity is named after it") {
    Files files = with_parts();
    files["g/prefabs/pair.json"] = R"({"schema_version": 1, "name": "pair",
        "components": {"transform2d.Velocity": {"x": 1}},
        "parts": [{"name": "top", "components": {"transform2d.Position": {"y": -5}}}]})";
    files["g/scenes/a.json"] = R"({"schema_version": 1, "name": "a", "entities": [
        {"name": "one", "prefab": "pair", "components": {"transform2d.Position": {"x": 50}}}]})";
    const auto loaded = load(files);
    REQUIRE(loaded.ok());
    CHECK(loaded.game.prefabs[1].part_names.front() == "top");
    ge::app::App app;
    REQUIRE(ge::game::setup_game(app, loaded.game, linked).ok());
    const auto top = app.world().resource<ge::app::EntityNames>()->find("one_top");
    REQUIRE(app.world().is_alive(top));
    CHECK(app.world().get<transform2d::Position>(top)->y == -5.0F);
}
