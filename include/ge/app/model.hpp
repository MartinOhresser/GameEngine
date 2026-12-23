#pragma once

// A 3D model read from a file (ADR 0017): its triangles, with every node of the file already
// placed, grouped by material, ready for a renderer. Platform-neutral data: the core reads it
// (`game::read_glb`), the renderer turns it into whatever its screen needs.

#include "ge/core/math3d.hpp"

#include <array>
#include <cstdint>
#include <string>
#include <string_view>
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
    /// How much of the sun a thin or leafy matter lets through to where it does not light it
    /// (a canopy seen against the sun, cloth): 0 none. glTF's KHR_materials_diffuse_transmission.
    float through = 0.0F;
    /// The tint of a copy colours it. A file marks such materials with `extras.tint` (leaves,
    /// cloth, roofs); when it marks none, every material takes the tint.
    bool tintable = false;

    friend bool operator==(const ModelMaterial&, const ModelMaterial&) = default;
};

/// The triangles of one node of a model in one material: `count` indices from `first`, three a
/// triangle. The parts follow each other material by material.
struct ModelPart {
    std::uint32_t first = 0;
    std::uint32_t count = 0;
    std::uint32_t material = 0;
    std::uint32_t node = 0; ///< Its index in the model's nodes.
    /// What may hide it: bit `i` for the name `i` of the game's "model_part" list, when its node
    /// or one above it bears that name (lit windows, the flames of a fire).
    std::uint64_t switches = 0;

    friend bool operator==(const ModelPart&, const ModelPart&) = default;
};

/// A node of the file: the model's hierarchy, kept for what moves or hides one of its pieces.
struct ModelNode {
    std::string name;
    int parent = -1; ///< Its index in the model's nodes, always smaller; -1 for none.
    /// Where it is in its parent, as the file says.
    Vec3 translation;
    std::array<float, 4> rotation{0.0F, 0.0F, 0.0F, 1.0F}; ///< x, y, z, w.
    Vec3 scale{1.0F, 1.0F, 1.0F};
    Mat4 local;      ///< The same as a matrix (a file may give only that one).
    Mat4 from_model; ///< From the model's space to the node's, as the file places it.

    friend bool operator==(const ModelNode&, const ModelNode&) = default;
};

/// A named point of a model (a node `socket_<name>` of the file): where something is held,
/// hung or attached, in the model's own space.
struct ModelSocket {
    std::string name; ///< Without "socket_".
    Mat4 transform;
    std::uint32_t node = 0; ///< Its index in the model's nodes: it moves with them.

    friend bool operator==(const ModelSocket&, const ModelSocket&) = default;
};

/// How one node moves during an animation: its translation, rotation or scale at given moments,
/// and straight on from one to the next.
struct ModelTrack {
    enum class Moves : std::uint8_t { Translation, Rotation, Scale };
    std::uint32_t node = 0; ///< Its index in the model's nodes.
    Moves moves = Moves::Rotation;
    bool steps = false;       ///< Holds each value until the next moment instead of going to it.
    std::vector<float> times; ///< Seconds, growing.
    /// By moment: x, y, z of a translation or a scale, x, y, z, w of a rotation.
    std::vector<std::array<float, 4>> values;

    friend bool operator==(const ModelTrack&, const ModelTrack&) = default;
};

/// An animation of a model (ADR 0023): how its nodes move together. What no track moves stays
/// where the file puts it.
struct ModelAnimation {
    std::string name;
    float duration = 0.0F; ///< Seconds.
    bool loops = true;     ///< `extras.loop` of the file; false: it stays on its last moment.
    float speed = 0.0F;    ///< `extras.speed`: units a second it walks at (0: it goes nowhere).
    float hit = -1.0F;     ///< `extras.hit`: the second of its blow, its landing; below 0: none.
    std::vector<ModelTrack> tracks;

    friend bool operator==(const ModelAnimation&, const ModelAnimation&) = default;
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
    std::vector<ModelNode> nodes;
    std::vector<ModelAnimation> animations;
    Vec3 low;  ///< The smallest corner of the box around it.
    Vec3 high; ///< The largest one.

    /// The index of the animation with this name, -1 for none.
    [[nodiscard]] int animation(std::string_view name) const noexcept {
        for (std::size_t i = 0; i < animations.size(); i += 1U) {
            if (animations[i].name == name) {
                return static_cast<int>(i);
            }
        }
        return -1;
    }

    /// The socket with this name, or null.
    [[nodiscard]] const ModelSocket* socket(const std::string& name) const noexcept {
        for (const ModelSocket& socket : sockets) {
            if (socket.name == name) {
                return &socket;
            }
        }
        return nullptr;
    }

    /// Marks the parts whose node, or one above it, is named `names[i]` with bit `i` of their
    /// `switches` (the first 64 names).
    void mark_switches(const std::vector<std::string>& names) {
        std::vector<std::uint64_t> marks(nodes.size(), 0U);
        for (std::size_t i = 0; i < nodes.size(); i += 1U) {
            const ModelNode& node = nodes[i];
            if (node.parent >= 0) {
                marks[i] = marks[static_cast<std::size_t>(node.parent)];
            }
            for (std::size_t name = 0; name < names.size() && name < 64U; name += 1U) {
                if (names[name] == node.name) {
                    marks[i] |= std::uint64_t{1} << name;
                }
            }
        }
        for (ModelPart& part : parts) {
            if (part.node < marks.size()) {
                part.switches = marks[part.node];
            }
        }
    }

    /// What is drawn of a copy that hides the parts marked by `hidden` (bits as in `switches`):
    /// the other parts, those of one material that follow each other joined into one. With a
    /// `node`, only the parts of that node (a copy whose nodes move is drawn node by node).
    [[nodiscard]] std::vector<ModelPart> drawn_parts(std::uint64_t hidden, int node = -1) const {
        std::vector<ModelPart> drawn;
        for (const ModelPart& part : parts) {
            if ((part.switches & hidden) != 0U ||
                (node >= 0 && part.node != static_cast<std::uint32_t>(node))) {
                continue;
            }
            if (!drawn.empty() && drawn.back().material == part.material &&
                drawn.back().first + drawn.back().count == part.first) {
                drawn.back().count += part.count;
            } else {
                drawn.push_back(part);
            }
        }
        return drawn;
    }

    friend bool operator==(const ModelData&, const ModelData&) = default;
};

} // namespace ge::app
