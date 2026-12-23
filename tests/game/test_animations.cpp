// The animations of the models (ADR 0023): how the reader of glTF files takes them, where they put
// the nodes, and how the game names them.
#include "ge/app/model_library.hpp"
#include "ge/app/pose.hpp"
#include "ge/game/game.hpp"
#include "ge/game/gltf.hpp"
#include "ge/game/runtime.hpp"

#include "../support/glb_maker.hpp"
#include "../support/mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <map>
#include <optional>
#include <string>
#include <vector>

using ge::Mat4;
using ge::Vec3;
using ge::app::AnimationMoment;
using ge::app::ModelData;
using ge::test::animated_glb;

namespace {

bool near(float a, float b) {
    return std::abs(a - b) < 1e-4F;
}

bool near(Vec3 a, Vec3 b) {
    return near(a.x, b.x) && near(a.y, b.y) && near(a.z, b.z);
}

ModelData animated() {
    std::string error;
    ModelData model = ge::game::read_glb(animated_glb(), error).value_or(ModelData{});
    CHECK(error.empty());
    return model;
}

std::string error_of(const char* from, const char* to) {
    std::string error;
    const std::optional<ModelData> model = ge::game::read_glb(animated_glb({from, to}), error);
    CHECK(!model.has_value());
    return error;
}

/// Where the hand of the model is at a moment.
Vec3 hand_at(const ModelData& model, AnimationMoment before, AnimationMoment now, float share) {
    std::vector<Mat4> pose;
    ge::app::add_pose(model, before, now, share, pose);
    const ge::app::ModelSocket* hand = model.socket("hand");
    if (hand == nullptr || pose.size() != model.nodes.size()) {
        return {-99.0F, -99.0F, -99.0F};
    }
    return (pose[hand->node] * hand->transform).point({});
}

} // namespace

TEST_CASE("animations: a file's animations are read with their tracks and what they say") {
    const ModelData model = animated();
    REQUIRE(model.animations.size() == 3U);
    const ge::app::ModelAnimation& swing = model.animations[0];
    CHECK(swing.name == "swing");
    CHECK(!swing.loops);
    CHECK(near(swing.hit, 0.5F));
    CHECK(near(swing.duration, 1.0F));
    REQUIRE(swing.tracks.size() == 1U);
    CHECK(swing.tracks[0].node == 1U);
    CHECK(swing.tracks[0].moves == ge::app::ModelTrack::Moves::Rotation);
    const ge::app::ModelAnimation& walk = model.animations[1];
    CHECK(walk.loops);
    CHECK(near(walk.speed, 2.0F));
    CHECK(walk.hit < 0.0F);
    CHECK(walk.tracks.size() == 1U); // a channel without a node moves nothing
    CHECK(model.animation("run") == 2);
    CHECK(model.animation("fly") == -1);
}

TEST_CASE("animations: what the engine does not read is refused with a reason") {
    CHECK(error_of("\"LINEAR\"", "\"CUBICSPLINE\"").find("CUBICSPLINE") != std::string::npos);
    CHECK(error_of("\"rotation\"", "\"weights\"").find("weights") != std::string::npos);
    CHECK(error_of("\"mesh\": 0", "\"mesh\": 0, \"skin\": 0").find("skins") != std::string::npos);
    CHECK(error_of("\"name\": \"walk\"", "\"name\": \"swing\"").find("name of its own") !=
          std::string::npos);
    CHECK(error_of("\"input\": 3, \"output\": 4", "\"input\": 3, \"output\": 9").find("accessor") !=
          std::string::npos);
    CHECK(error_of("\"input\": 3, \"output\": 4", "\"input\": 3, \"output\": 5").find("type") !=
          std::string::npos);
    CHECK(error_of("\"sampler\": 0", "\"sampler\": 7").find("sampler") != std::string::npos);
    CHECK(error_of("\"translation\": [0, 1, 0]",
                   "\"matrix\": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 1, 0, 1]")
              .find("matrix") != std::string::npos);
}

TEST_CASE("animations: moments that do not grow, or too few values, are refused") {
    // The run's moments read four bytes too early: 0 twice.
    CHECK(
        error_of("\"byteOffset\": 144, \"byteLength\": 8", "\"byteOffset\": 140, \"byteLength\": 8")
            .find("grow") != std::string::npos);
    CHECK(error_of("{\"bufferView\": 4, \"componentType\": 5126, \"count\": 2",
                   "{\"bufferView\": 4, \"componentType\": 5126, \"count\": 1")
              .find("one value a moment") != std::string::npos);
}

TEST_CASE("animations: a pose moves the nodes and what they hold, and a loop starts again") {
    const ModelData model = animated();
    const AnimationMoment rest;
    CHECK(near(hand_at(model, rest, rest, 1.0F), {1.0F, 1.0F, 0.0F}));
    // The arm turned a quarter turn around Z: the hand is above the shoulder.
    CHECK(near(hand_at(model, rest, {0, 1.0F}, 1.0F), {0.0F, 2.0F, 0.0F}));
    const float half = std::sqrt(0.5F);
    CHECK(near(hand_at(model, rest, {0, 0.5F}, 1.0F), {half, 1.0F + half, 0.0F}));
    // Once: it stays on its last moment. Over and over: 1.25 is 0.25.
    CHECK(near(hand_at(model, rest, {0, 7.0F}, 1.0F), {0.0F, 2.0F, 0.0F}));
    CHECK(near(hand_at(model, rest, {1, 1.25F}, 1.0F), {1.0F, 1.5F, 0.0F}));
    CHECK(near(hand_at(model, rest, {1, -0.25F}, 1.0F), {1.0F, 2.5F, 0.0F}));
}

TEST_CASE("animations: a pose goes from one animation to another part by part") {
    const ModelData model = animated();
    // Half way from the end of the swing to the walk at half its height: lifted by half of one
    // metre, turned by half of a quarter turn.
    const float half = std::sqrt(0.5F);
    CHECK(near(hand_at(model, {0, 1.0F}, {1, 0.5F}, 0.5F), {half, 1.5F + half, 0.0F}));
    CHECK(near(hand_at(model, {0, 1.0F}, {1, 0.5F}, 0.0F), {0.0F, 2.0F, 0.0F}));
}

TEST_CASE("animations: STEP holds each value until the next moment") {
    std::string error;
    const ModelData model =
        ge::game::read_glb(animated_glb({"\"LINEAR\"", "\"STEP\""}), error).value_or(ModelData{});
    REQUIRE(model.animations.size() == 3U);
    CHECK(near(hand_at(model, {}, {0, 0.9F}, 1.0F), {1.0F, 1.0F, 0.0F}));
    CHECK(near(hand_at(model, {}, {0, 1.0F}, 1.0F), {0.0F, 2.0F, 0.0F}));
}

TEST_CASE("animations: the game lists the names of its models' animations and sockets") {
    const std::map<std::string, std::string> files = {
        {"g/game.json", R"({"schema_version": 1, "name": "moves", "modules": [],
                             "models": ["models/stone.glb", "models/arm.glb"],
                             "scenes": ["main.json"], "start_scene": "main"})"},
        {"g/models/stone.glb", ge::test::triangle_glb()},
        {"g/models/arm.glb", animated_glb()},
        {"g/main.json", R"({"schema_version": 1, "name": "main", "entities": []})"},
    };
    const auto reader = [&files](const std::string& path) -> std::optional<std::string> {
        const auto found = files.find(path);
        return found == files.end() ? std::nullopt : std::optional<std::string>(found->second);
    };
    const ge::game::LoadedGame loaded =
        ge::game::load_game("g/game.json", reader, ge::game::Catalog{});
    REQUIRE(loaded.diagnostics.empty());
    CHECK(loaded.game.ref_names("model_animation") ==
          (std::vector<std::string>{"swing", "walk", "run"}));
    CHECK(loaded.game.ref_names("model_socket") == (std::vector<std::string>{"hand"}));
    ge::app::App app;
    static_cast<void>(ge::game::setup_game(app, loaded.game, {}));
    const auto* library = app.world().resource<ge::app::ModelLibrary>();
    REQUIRE(library != nullptr);
    CHECK(library->animation(1U, 2U) == 2);
    CHECK(library->animation(0U, 2U) == -1); // the stone does not run
    CHECK(library->find(1U, 9U) == nullptr);
    CHECK(library->socket(1U, 0U) != nullptr);
    CHECK(library->socket(0U, 0U) == nullptr);
    CHECK(library->model(7U) == nullptr);
}
