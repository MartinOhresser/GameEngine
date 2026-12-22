#pragma once

// Small binary glTF files made by the tests (ADR 0017): a .glb is a JSON chunk and a binary
// chunk behind a 12-byte header. Header only.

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

} // namespace ge::test
