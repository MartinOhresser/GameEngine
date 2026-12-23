#pragma once

// Small binary glTF files made by the tests (ADR 0017): a .glb is a JSON chunk and a binary
// chunk behind a 12-byte header. Header only.

#include <cstddef>
#include <cstdint>
#include <cstring>
#include <initializer_list>
#include <string>
#include <string_view>

namespace ge::test {

/// The binary chunk of a test model, written number after number (little-endian machines).
class GlbBytes {
public:
    GlbBytes& floats(std::initializer_list<float> values) {
        for (const float value : values) {
            put(&value, sizeof value);
        }
        return *this;
    }
    GlbBytes& u16(std::initializer_list<std::uint16_t> values) {
        for (const std::uint16_t value : values) {
            put(&value, sizeof value);
        }
        return *this;
    }
    GlbBytes& u8(std::initializer_list<std::uint8_t> values) {
        for (const std::uint8_t value : values) {
            put(&value, sizeof value);
        }
        return *this;
    }
    /// Zeros up to a multiple of four bytes (where glTF wants accessors to start).
    GlbBytes& align() {
        while (bytes_.size() % 4U != 0U) {
            bytes_.push_back('\0');
        }
        return *this;
    }
    [[nodiscard]] std::size_t size() const noexcept { return bytes_.size(); }
    [[nodiscard]] const std::string& bytes() const noexcept { return bytes_; }

private:
    void put(const void* data, std::size_t size) {
        std::string piece(size, '\0');
        std::memcpy(piece.data(), data, size);
        bytes_ += piece;
    }
    std::string bytes_;
};

inline void put_u32(std::string& out, std::uint32_t value) {
    for (unsigned shift = 0; shift < 32U; shift += 8U) {
        out.push_back(static_cast<char>((value >> shift) & 0xFFU));
    }
}

/// A .glb of this JSON and these binary bytes.
inline std::string make_glb(std::string json, std::string bin) {
    while (json.size() % 4U != 0U) {
        json.push_back(' ');
    }
    while (bin.size() % 4U != 0U) {
        bin.push_back('\0');
    }
    std::string out;
    put_u32(out, 0x46546C67U);
    put_u32(out, 2U);
    put_u32(out, static_cast<std::uint32_t>(12U + 8U + json.size() +
                                            (bin.empty() ? 0U : 8U + bin.size())));
    put_u32(out, static_cast<std::uint32_t>(json.size()));
    put_u32(out, 0x4E4F534AU);
    out += json;
    if (!bin.empty()) {
        put_u32(out, static_cast<std::uint32_t>(bin.size()));
        put_u32(out, 0x004E4942U);
        out += bin;
    }
    return out;
}

/// A model of one triangle facing up (+Y), one metre a side, in a red material: the smallest
/// model that follows the contract of ADR 0017.
inline std::string triangle_glb() {
    GlbBytes bin;
    bin.floats({0.0F, 0.0F, 0.0F, 1.0F, 0.0F, 0.0F, 0.0F, 0.0F, -1.0F}); // 36 bytes
    bin.floats({0.0F, 1.0F, 0.0F, 0.0F, 1.0F, 0.0F, 0.0F, 1.0F, 0.0F});  // 36 bytes
    bin.u16({0U, 1U, 2U}).align();                                       // 8 bytes
    const std::string json = R"({
        "asset": {"version": "2.0"},
        "scene": 0, "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "body"}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1}, "indices": 2,
                                     "material": 0}]}],
        "materials": [{"pbrMetallicRoughness": {"baseColorFactor": [1, 0, 0, 1],
                                                 "metallicFactor": 0, "roughnessFactor": 0.5}}],
        "buffers": [{"byteLength": 80}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 36},
                        {"buffer": 0, "byteOffset": 36, "byteLength": 36},
                        {"buffer": 0, "byteOffset": 72, "byteLength": 6}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3",
             "min": [0, 0, -1], "max": [1, 0, 0]},
            {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5123, "count": 3, "type": "SCALAR"}]
    })";
    return make_glb(json, bin.bytes());
}

/// What a test changes in the JSON of `animated_glb`: the first `from` becomes `to`.
struct GlbEdit {
    std::string from;
    std::string to;
};

/// A model that moves (ADR 0023): the triangle of `triangle_glb` in a node "arm", one metre above
/// the root, that holds a `socket_hand` one metre along X. Its animations: "swing" turns the arm
/// a quarter turn around Z in one second, once, with a blow at half a second; "walk" lifts the
/// arm two metres in one second, over and over, at 2 metres a second; "run" does the same in half
/// the time at 6 metres a second.
inline std::string animated_glb(const GlbEdit& edit = {}) {
    GlbBytes bin;
    bin.floats({0.0F, 0.0F, 0.0F, 1.0F, 0.0F, 0.0F, 0.0F, 0.0F, -1.0F});        // 0: positions, 36
    bin.floats({0.0F, 1.0F, 0.0F, 0.0F, 1.0F, 0.0F, 0.0F, 1.0F, 0.0F});         // 36: normals, 36
    bin.u16({0U, 1U, 2U}).align();                                              // 72: indices, 8
    bin.floats({0.0F, 1.0F});                                                   // 80: moments, 8
    bin.floats({0.0F, 0.0F, 0.0F, 1.0F, 0.0F, 0.0F, 0.70710678F, 0.70710678F}); // 88: turns, 32
    bin.floats({0.0F, 1.0F, 0.0F, 0.0F, 3.0F, 0.0F});                           // 120: moves, 24
    bin.floats({0.0F, 0.5F}); // 144: moments of the run, 8
    std::string json = R"({
        "asset": {"version": "2.0"},
        "scene": 0, "scenes": [{"nodes": [0]}],
        "nodes": [{"name": "root", "children": [1]},
                  {"name": "arm", "mesh": 0, "translation": [0, 1, 0], "children": [2]},
                  {"name": "socket_hand", "translation": [1, 0, 0]}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1}, "indices": 2}]}],
        "animations": [
            {"name": "swing", "extras": {"loop": false, "hit": 0.5},
             "samplers": [{"input": 3, "output": 4, "interpolation": "LINEAR"}],
             "channels": [{"sampler": 0, "target": {"node": 1, "path": "rotation"}}]},
            {"name": "walk", "extras": {"loop": true, "speed": 2},
             "samplers": [{"input": 3, "output": 5}],
             "channels": [{"sampler": 0, "target": {"node": 1, "path": "translation"}},
                          {"sampler": 0, "target": {"path": "translation"}}]},
            {"name": "run", "extras": {"speed": 6},
             "samplers": [{"input": 6, "output": 5}],
             "channels": [{"sampler": 0, "target": {"node": 1, "path": "translation"}}]}],
        "buffers": [{"byteLength": 152}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 36},
                        {"buffer": 0, "byteOffset": 36, "byteLength": 36},
                        {"buffer": 0, "byteOffset": 72, "byteLength": 6},
                        {"buffer": 0, "byteOffset": 80, "byteLength": 8},
                        {"buffer": 0, "byteOffset": 88, "byteLength": 32},
                        {"buffer": 0, "byteOffset": 120, "byteLength": 24},
                        {"buffer": 0, "byteOffset": 144, "byteLength": 8}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
            {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5123, "count": 3, "type": "SCALAR"},
            {"bufferView": 3, "componentType": 5126, "count": 2, "type": "SCALAR"},
            {"bufferView": 4, "componentType": 5126, "count": 2, "type": "VEC4"},
            {"bufferView": 5, "componentType": 5126, "count": 2, "type": "VEC3"},
            {"bufferView": 6, "componentType": 5126, "count": 2, "type": "SCALAR"}]
    })";
    if (!edit.from.empty()) {
        if (const std::size_t at = json.find(edit.from); at != std::string::npos) {
            json.replace(at, edit.from.size(), edit.to);
        } else {
            json.clear(); // the test names a text that is not there: nothing is read
        }
    }
    return make_glb(json, bin.bytes());
}

} // namespace ge::test
