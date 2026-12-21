#pragma once

// A 3D model read from a file (ADR 0017): its triangles, with every node of the file already
// placed, grouped by material, ready for a renderer. Platform-neutral data: the core reads it
// (`game::read_glb`), the renderer turns it into whatever its screen needs.

#include "ge/core/math3d.hpp"

#include <array>
#include <cstdint>
#include <string>
#include <vector>

namespace ge::app {

/// A corner of a triangle of a model.
struct ModelVertex {
    Vec3 position;
    Vec3 normal{0.0F, 1.0F, 0.0F};
    float u = 0.0F; ///< Where it is on the textures (0 to 1, across).
    float v = 0.0F; ///< (0 to 1, down).
    /// Multiplies the base colour (red, green, blue, alpha from 0 to 255): white changes nothing.
    std::array<std::uint8_t, 4> color{255U, 255U, 255U, 255U};

    friend bool operator==(const ModelVertex&, const ModelVertex&) = default;
};

/// A picture of a model, as the file holds it (PNG or JPEG bytes): the renderer decodes it.
struct ModelImage {
    std::string mime; ///< "image/png" or "image/jpeg".
    std::vector<std::uint8_t> bytes;

    friend bool operator==(const ModelImage&, const ModelImage&) = default;
};

/// What a part of a model is made of: glTF's metal-roughness material. A texture is the index
/// of one of the model's images, -1 for none.
struct ModelMaterial {
    std::array<float, 4> base_color{1.0F, 1.0F, 1.0F, 1.0F}; ///< Linear red, green, blue, alpha.
    float metallic = 1.0F;
    float roughness = 1.0F;
    Vec3 emissive; ///< Light given off, linear, already times its strength.
    int base_texture = -1;
    int metal_rough_texture = -1; ///< Roughness in green, metalness in blue.
    int normal_texture = -1;
    float normal_scale = 1.0F;
    /// Alpha below `alpha_cutoff` is not drawn at all (leaves, grates); off, alpha is ignored.
    bool mask = false;
    float alpha_cutoff = 0.5F;
    /// Both faces of its triangles are drawn (a leaf, a sail); off, only the front ones.
    bool double_sided = false;

    friend bool operator==(const ModelMaterial&, const ModelMaterial&) = default;
};

/// The triangles of a model in one material: `count` indices from `first`, three a triangle.
struct ModelPart {
    std::uint32_t first = 0;
    std::uint32_t count = 0;
    std::uint32_t material = 0;

    friend bool operator==(const ModelPart&, const ModelPart&) = default;
};

/// A named point of a model (a node `socket_<name>` of the file): where something is held,
/// hung or attached, in the model's own space.
struct ModelSocket {
    std::string name; ///< Without "socket_".
    Mat4 transform;

    friend bool operator==(const ModelSocket&, const ModelSocket&) = default;
};

/// A whole model, in its own space (Y up, one unit a metre, the origin at the middle of its
/// base, by the contract of ADR 0017).
struct ModelData {
    std::vector<ModelVertex> vertices;
    std::vector<std::uint32_t> indices;
    std::vector<ModelPart> parts;
    std::vector<ModelMaterial> materials;
    std::vector<ModelImage> images;
    std::vector<ModelSocket> sockets;
    Vec3 low;  ///< The smallest corner of the box around it.
    Vec3 high; ///< The largest one.

    /// The socket with this name, or null.
    [[nodiscard]] const ModelSocket* socket(const std::string& name) const noexcept {
        for (const ModelSocket& socket : sockets) {
            if (socket.name == name) {
                return &socket;
            }
        }
        return nullptr;
    }

    friend bool operator==(const ModelData&, const ModelData&) = default;
};

} // namespace ge::app
