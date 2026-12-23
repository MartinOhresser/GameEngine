// The reader of binary glTF models (ADR 0017) and the manifest's "models".
#include "ge/app/render.hpp"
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

using ge::test::GlbBytes;
using ge::test::make_glb;

namespace {

bool near(float a, float b) {
    return std::abs(a - b) < 1e-5F;
}

bool near(ge::Vec3 a, ge::Vec3 b) {
    return near(a.x, b.x) && near(a.y, b.y) && near(a.z, b.z);
}

/// One triangle under a parent node moved up 2 and a child turned a quarter around Y, with
/// vertex colours, texture coordinates, a socket and a double-sided masked material.
std::string nested_glb() {
    GlbBytes bin;
    bin.floats({0.0F, 0.0F, 0.0F, 1.0F, 0.0F, 0.0F, 0.0F, 1.0F, 0.0F});   // 0: positions, 36
    bin.floats({0.0F, 0.0F, 1.0F, 0.0F, 0.0F, 1.0F, 0.0F, 0.0F, 1.0F});   // 36: normals, 36
    bin.floats({0.0F, 0.0F, 1.0F, 0.0F, 0.0F, 1.0F});                     // 72: uv, 24
    bin.u8({255U, 0U, 0U, 255U, 0U, 255U, 0U, 255U, 0U, 0U, 255U, 128U}); // 96: colours, 12
    bin.u8({0U, 1U, 2U}).align();                                         // 108: indices
    const std::string json = R"({
        "asset": {"version": "2.0"},
        "nodes": [
            {"name": "root", "translation": [0, 2, 0], "children": [1, 2]},
            {"name": "blade", "mesh": 0, "rotation": [0, 0.70710678, 0, 0.70710678]},
            {"name": "socket_hand", "translation": [0.5, 0, 0]}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2,
                                                    "COLOR_0": 3}, "indices": 4, "material": 0}]}],
        "materials": [{"alphaMode": "MASK", "alphaCutoff": 0.3, "doubleSided": true,
                       "emissiveFactor": [1, 0.5, 0],
                       "extensions": {"KHR_materials_emissive_strength": {"emissiveStrength": 4},
                                      "KHR_materials_diffuse_transmission":
                                          {"diffuseTransmissionFactor": 0.4}}}],
        "buffers": [{"byteLength": 112}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 36},
                        {"buffer": 0, "byteOffset": 36, "byteLength": 36},
                        {"buffer": 0, "byteOffset": 72, "byteLength": 24},
                        {"buffer": 0, "byteOffset": 96, "byteLength": 12},
                        {"buffer": 0, "byteOffset": 108, "byteLength": 3}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
            {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": 3, "type": "VEC2"},
            {"bufferView": 3, "componentType": 5121, "normalized": true, "count": 3, "type": "VEC4"},
            {"bufferView": 4, "componentType": 5121, "count": 3, "type": "SCALAR"}]
    })";
    return make_glb(json, bin.bytes());
}

std::string error_of(const std::string& bytes) {
    std::string error;
    const std::optional<ge::app::ModelData> model = ge::game::read_glb(bytes, error);
    CHECK(!model.has_value());
    return error;
}

} // namespace

TEST_CASE("gltf: a triangle is read with its normals, indices and material") {
    std::string error;
    const ge::app::ModelData model =
        ge::game::read_glb(ge::test::triangle_glb(), error).value_or(ge::app::ModelData{});
    REQUIRE(!model.parts.empty());
    CHECK(error.empty());
    REQUIRE(model.vertices.size() == 3U);
    CHECK(near(model.vertices[1].position, {1.0F, 0.0F, 0.0F}));
    CHECK(near(model.vertices[2].normal, {0.0F, 1.0F, 0.0F}));
    CHECK(model.vertices[0].color == (std::array<std::uint8_t, 4>{255U, 255U, 255U, 255U}));
    CHECK(model.indices == (std::vector<std::uint32_t>{0U, 1U, 2U}));
    REQUIRE(model.parts.size() == 1U);
    CHECK(model.parts[0].count == 3U);
    REQUIRE(model.materials.size() == 1U);
    CHECK(near(model.materials[0].base_color[0], 1.0F));
    CHECK(near(model.materials[0].base_color[1], 0.0F));
    CHECK(near(model.materials[0].metallic, 0.0F));
    CHECK(near(model.materials[0].roughness, 0.5F));
    CHECK(!model.materials[0].mask);
    CHECK(near(model.low, {0.0F, 0.0F, -1.0F}));
    CHECK(near(model.high, {1.0F, 0.0F, 0.0F}));
}

TEST_CASE("gltf: nodes place their meshes, sockets are kept, colours and uv are read") {
    std::string error;
    const ge::app::ModelData model =
        ge::game::read_glb(nested_glb(), error).value_or(ge::app::ModelData{});
    REQUIRE(!model.parts.empty());
    REQUIRE(model.vertices.size() == 3U);
    // (1, 0, 0) turned a quarter around Y is (0, 0, -1), then moved up 2.
    CHECK(near(model.vertices[1].position, {0.0F, 2.0F, -1.0F}));
    // The normal (0, 0, 1) turns to (1, 0, 0).
    CHECK(near(model.vertices[0].normal, {1.0F, 0.0F, 0.0F}));
    CHECK(near(model.vertices[1].u, 1.0F));
    CHECK(near(model.vertices[2].v, 1.0F));
    CHECK(model.vertices[0].color == (std::array<std::uint8_t, 4>{255U, 0U, 0U, 255U}));
    CHECK(model.vertices[2].color[3] == 128U);
    const ge::app::ModelSocket* hand = model.socket("hand");
    REQUIRE(hand != nullptr);
    CHECK(near(hand->transform.point({0.0F, 0.0F, 0.0F}), {0.5F, 2.0F, 0.0F}));
    CHECK(model.socket("foot") == nullptr);
    const ge::app::ModelMaterial& material = model.materials[0];
    CHECK(material.mask);
    CHECK(near(material.alpha_cutoff, 0.3F));
    CHECK(material.double_sided);
    CHECK(near(material.through, 0.4F));
    CHECK(near(material.emissive, {4.0F, 2.0F, 0.0F}));
    CHECK(material.tintable); // the file marks none, so all take the tint
}

TEST_CASE("gltf: the nodes are kept, and their names hide the parts under them") {
    std::string error;
    ge::app::ModelData model =
        ge::game::read_glb(nested_glb(), error).value_or(ge::app::ModelData{});
    REQUIRE(model.nodes.size() == 3U);
    CHECK(model.nodes[1].name == "blade");
    CHECK(model.nodes[1].parent == 0);
    CHECK(near(model.nodes[0].translation, {0.0F, 2.0F, 0.0F}));
    REQUIRE(model.parts.size() == 1U);
    CHECK(model.parts[0].node == 1U);
    CHECK(model.drawn_parts(1U).size() == 1U);
    model.mark_switches({"lamp", "root"}); // the blade is under the root
    CHECK(model.parts[0].switches == 2U);
    CHECK(model.drawn_parts(1U).size() == 1U);
    CHECK(model.drawn_parts(2U).empty());
}

TEST_CASE("gltf: what the engine does not read is refused with a reason") {
    CHECK(error_of("not a model at all, not even close").find("binary glTF") != std::string::npos);
    std::string bad = ge::test::triangle_glb();
    CHECK(error_of(make_glb(R"({"asset": {"version": "2.0"}})", "")).find("no triangle") !=
          std::string::npos);
    CHECK(
        error_of(
            make_glb(
                R"({"asset": {"version": "2.0"}, "extensionsRequired": ["KHR_draco_mesh_compression"]})",
                ""))
            .find("KHR_draco_mesh_compression") != std::string::npos);
    const std::string no_normal = make_glb(R"({
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
        "buffers": [{"byteLength": 36}],
        "bufferViews": [{"buffer": 0, "byteLength": 36}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"}]
    })",
                                           std::string(36, '\0'));
    CHECK(error_of(no_normal).find("NORMAL") != std::string::npos);
    const std::string outside = make_glb(R"({
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 0}}]}],
        "buffers": [{"byteLength": 36, "uri": "model.bin"}],
        "bufferViews": [{"buffer": 0, "byteLength": 36}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"}]
    })",
                                         "");
    CHECK(error_of(outside).find("binary chunk") != std::string::npos);
    const std::string past = make_glb(R"({
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 0}}]}],
        "buffers": [{"byteLength": 12}],
        "bufferViews": [{"buffer": 0, "byteLength": 12}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"}]
    })",
                                      std::string(12, '\0'));
    CHECK(error_of(past).find("past") != std::string::npos);
    // A stride so large that offset + stride * (count - 1) wraps around to inside the view.
    const std::string wraps = make_glb(R"({
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 0}}]}],
        "buffers": [{"byteLength": 36}],
        "bufferViews": [{"buffer": 0, "byteLength": 36, "byteStride": 4611686018427387904}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": 5, "type": "VEC3"}]
    })",
                                       std::string(36, '\0'));
    CHECK(error_of(wraps).find("past") != std::string::npos);
    const std::string twice = make_glb(R"({
        "nodes": [{"children": [1, 1]}, {}]
    })",
                                       "");
    CHECK(error_of(twice).find("held twice") != std::string::npos);
    const std::string float_indices = make_glb(R"({
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 0}, "indices": 1}]}],
        "buffers": [{"byteLength": 48}],
        "bufferViews": [{"buffer": 0, "byteLength": 36},
                        {"buffer": 0, "byteOffset": 36, "byteLength": 12}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
                      {"bufferView": 1, "componentType": 5126, "count": 3, "type": "SCALAR"}]
    })",
                                               std::string(48, '\0'));
    CHECK(error_of(float_indices).find("unsigned integers") != std::string::npos);
    bad[0] = 'x';
    CHECK(!error_of(bad).empty());
}

TEST_CASE("gltf: the manifest's models are read, named after their files, and given to the "
          "renderer") {
    const std::map<std::string, std::string> files = {
        {"g/game.json", R"({"schema_version": 1, "name": "shapes", "modules": [],
                             "models": ["models/red_leaf.glb", "models/red_leaf.lod1.glb"], "scenes": ["main.json"],
                             "start_scene": "main"})"},
        {"g/models/red_leaf.glb", ge::test::triangle_glb()},
        {"g/models/red_leaf.lod1.glb", ge::test::triangle_glb()},
        {"g/main.json", R"({"schema_version": 1, "name": "main", "entities": []})"},
    };
    const auto reader = [&files](const std::string& path) -> std::optional<std::string> {
        const auto found = files.find(path);
        return found == files.end() ? std::nullopt : std::optional<std::string>(found->second);
    };
    const ge::game::LoadedGame loaded =
        ge::game::load_game("g/game.json", reader, ge::game::Catalog{});
    CHECK(loaded.diagnostics.empty());
    REQUIRE(loaded.game.models.size() == 2U);
    const std::vector<std::string> names = {"red_leaf", "red_leaf.lod1"};
    CHECK(loaded.game.ref_names("model") == names);
    ge::app::RecordingRenderer renderer;
    CHECK(ge::game::load_models(loaded.game, renderer).empty());
    REQUIRE(renderer.models().size() == 2U);
    CHECK(renderer.models().at(0)->vertices.size() == 3U);

    std::map<std::string, std::string> broken = files;
    broken["g/game.json"] = R"({"schema_version": 1, "name": "shapes", "modules": [],
        "models": ["models/Red Leaf.glb", "models/gone.glb", "models/leaf.lod9.glb"], "scenes": ["main.json"],
        "start_scene": "main"})";
    broken["g/models/Red Leaf.glb"] = ge::test::triangle_glb();
    const auto broken_reader = [&broken](const std::string& path) -> std::optional<std::string> {
        const auto found = broken.find(path);
        return found == broken.end() ? std::nullopt : std::optional<std::string>(found->second);
    };
    const ge::game::LoadedGame failed =
        ge::game::load_game("g/game.json", broken_reader, ge::game::Catalog{});
    const auto mentions = [&failed](const char* fragment) {
        return std::ranges::any_of(failed.diagnostics, [fragment](const auto& diagnostic) {
            return diagnostic.to_string().find(fragment) != std::string::npos;
        });
    };
    CHECK(mentions("lower_snake_case"));
    CHECK(mentions("models[2]"));
    CHECK(mentions("cannot read the model"));
}
