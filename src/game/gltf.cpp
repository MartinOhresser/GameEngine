#include "ge/game/gltf.hpp"

#include "ge/json/json.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <functional>
#include <limits>
#include <map>
#include <string>
#include <utility>
#include <vector>

namespace ge::game {

namespace {

constexpr std::uint32_t glb_magic = 0x46546C67U; // "glTF"
constexpr std::uint32_t chunk_json = 0x4E4F534AU;
constexpr std::uint32_t chunk_bin = 0x004E4942U;
constexpr int max_depth = 64; ///< Deepest node hierarchy read (a loop in the file stops there).

std::uint32_t u32_at(std::string_view bytes, std::size_t at) {
    std::uint32_t value = 0;
    for (std::size_t i = 0; i < 4U; i += 1U) {
        value |= static_cast<std::uint32_t>(static_cast<unsigned char>(bytes[at + i])) << (8U * i);
    }
    return value;
}

/// The two chunks of a binary glTF: its JSON and its binary data (possibly empty).
bool split_glb(std::string_view bytes, std::string_view& text, std::string_view& bin,
               std::string& error) {
    if (bytes.size() < 20U || u32_at(bytes, 0U) != glb_magic) {
        error = "not a binary glTF file (.glb)";
        return false;
    }
    if (u32_at(bytes, 4U) != 2U) {
        error = "only glTF 2.0 is read";
        return false;
    }
    const std::size_t total = std::min<std::size_t>(u32_at(bytes, 8U), bytes.size());
    std::size_t at = 12U;
    while (at + 8U <= total) {
        const std::size_t length = u32_at(bytes, at);
        const std::uint32_t type = u32_at(bytes, at + 4U);
        if (at + 8U + length > total) {
            error = "a chunk of the file goes past its end";
            return false;
        }
        const std::string_view data = bytes.substr(at + 8U, length);
        if (type == chunk_json && text.empty()) {
            text = data;
        } else if (type == chunk_bin && bin.empty()) {
            bin = data;
        }
        at += 8U + length;
    }
    if (text.empty()) {
        error = "the file has no JSON chunk";
        return false;
    }
    return true;
}

std::int64_t int_of(const json::Value& object, std::string_view key, std::int64_t fallback) {
    const json::Value* value = object.find(key);
    return value != nullptr && value->is_int() ? value->as_int() : fallback;
}

float real_of(const json::Value& object, std::string_view key, float fallback) {
    const json::Value* value = object.find(key);
    return value != nullptr && value->is_number() ? static_cast<float>(value->as_real()) : fallback;
}

/// `count` numbers of an array member, or nothing when it is not such an array.
template <std::size_t Count>
bool reals_of(const json::Value& object, std::string_view key, std::array<float, Count>& out) {
    const json::Value* value = object.find(key);
    if (value == nullptr || !value->is_array() || value->items().size() != Count) {
        return false;
    }
    for (std::size_t i = 0; i < Count; i += 1U) {
        // NOLINTNEXTLINE(cppcoreguidelines-pro-bounds-constant-array-index): i is below Count.
        out[i] = static_cast<float>(value->items()[i].as_real());
    }
    return true;
}

std::size_t components_of(const std::string& type) {
    if (type == "SCALAR") {
        return 1U;
    }
    if (type == "VEC2") {
        return 2U;
    }
    if (type == "VEC3") {
        return 3U;
    }
    if (type == "VEC4" || type == "MAT2") {
        return 4U;
    }
    if (type == "MAT3") {
        return 9U;
    }
    return type == "MAT4" ? 16U : 0U;
}

std::size_t size_of(std::int64_t component) {
    switch (component) {
    case 5120: // byte
    case 5121: // unsigned byte
        return 1U;
    case 5122: // short
    case 5123: // unsigned short
        return 2U;
    case 5125: // unsigned int
    case 5126: // float
        return 4U;
    default:
        return 0U;
    }
}

/// An unsigned integer of 1, 2 or 4 bytes (glTF's 5121, 5123 and 5125).
std::size_t index_at(std::string_view data, std::size_t at, std::int64_t component) {
    if (component == 5121) {
        return static_cast<unsigned char>(data[at]);
    }
    if (component == 5123) {
        std::uint16_t raw = 0;
        std::memcpy(&raw, data.data() + at, sizeof raw);
        return raw;
    }
    std::uint32_t raw = 0;
    std::memcpy(&raw, data.data() + at, sizeof raw);
    return raw;
}

/// One number of an accessor, as a float: normalised integers from 0 (or -1) to 1.
float number_at(std::string_view data, std::size_t at, std::int64_t component, bool normalized) {
    switch (component) {
    case 5126: {
        float value = 0.0F;
        std::memcpy(&value, data.data() + at, sizeof value);
        return value;
    }
    case 5121: {
        const auto value = static_cast<float>(static_cast<unsigned char>(data[at]));
        return normalized ? value / 255.0F : value;
    }
    case 5120: {
        const auto value = static_cast<float>(static_cast<signed char>(data[at]));
        return normalized ? std::max(value / 127.0F, -1.0F) : value;
    }
    case 5123: {
        std::uint16_t raw = 0;
        std::memcpy(&raw, data.data() + at, sizeof raw);
        return normalized ? static_cast<float>(raw) / 65535.0F : static_cast<float>(raw);
    }
    case 5122: {
        std::int16_t raw = 0;
        std::memcpy(&raw, data.data() + at, sizeof raw);
        const auto value = static_cast<float>(raw);
        return normalized ? std::max(value / 32767.0F, -1.0F) : value;
    }
    default: {
        std::uint32_t raw = 0;
        std::memcpy(&raw, data.data() + at, sizeof raw);
        return static_cast<float>(raw);
    }
    }
}

/// What reads the file: its JSON, its binary chunk, and the first problem met.
struct Reader {
    const json::Value* root = nullptr;
    std::string_view bin;
    std::string error;

    bool fail(std::string message) {
        if (error.empty()) {
            error = std::move(message);
        }
        return false;
    }

    /// Item `index` of the top-level array `list`, or null.
    [[nodiscard]] const json::Value* item(std::string_view list, std::int64_t index) const {
        const json::Value* array = root->find(list);
        if (array == nullptr || !array->is_array() || index < 0 ||
            static_cast<std::size_t>(index) >= array->items().size()) {
            return nullptr;
        }
        return &array->items()[static_cast<std::size_t>(index)];
    }

    /// The bytes of buffer view `index` and its stride (0: packed).
    bool view(std::int64_t index, std::string_view& data, std::size_t& stride) {
        const json::Value* view = item("bufferViews", index);
        if (view == nullptr) {
            return fail("a buffer view is missing");
        }
        const json::Value* buffer = item("buffers", int_of(*view, "buffer", -1));
        if (buffer == nullptr || int_of(*view, "buffer", -1) != 0 ||
            buffer->find("uri") != nullptr) {
            return fail("only the binary chunk of the .glb is read: pack every buffer into it");
        }
        const auto offset =
            static_cast<std::size_t>(std::max<std::int64_t>(int_of(*view, "byteOffset", 0), 0));
        const auto length =
            static_cast<std::size_t>(std::max<std::int64_t>(int_of(*view, "byteLength", 0), 0));
        if (offset > bin.size() || length > bin.size() - offset) {
            return fail("a buffer view goes past the binary chunk");
        }
        data = bin.substr(offset, length);
        stride =
            static_cast<std::size_t>(std::max<std::int64_t>(int_of(*view, "byteStride", 0), 0));
        return true;
    }

    /// Where the elements of an accessor lie, checked to be inside their buffer view.
    struct Elements {
        std::string_view data;
        std::size_t offset = 0;
        std::size_t stride = 0;
        std::size_t count = 0;
        std::size_t components = 0; ///< Numbers an element.
        std::size_t size = 0;       ///< Bytes a number.
        std::int64_t component = 0; ///< glTF's componentType.
        bool normalized = false;
    };

    /// The elements of accessor `index`, `width` numbers each (its own count when `width` is 0).
    bool locate(std::int64_t index, std::size_t width, Elements& out) {
        const json::Value* accessor = item("accessors", index);
        if (accessor == nullptr) {
            return fail("an accessor is missing");
        }
        if (accessor->find("sparse") != nullptr) {
            return fail("sparse accessors are not read");
        }
        const json::Value* type = accessor->find("type");
        out.components = components_of(type != nullptr ? type->as_string() : "");
        out.component = int_of(*accessor, "componentType", 0);
        out.size = size_of(out.component);
        const std::int64_t count = int_of(*accessor, "count", -1);
        if (out.components == 0U || out.size == 0U || count < 0 ||
            (width != 0U && width != out.components)) {
            return fail("an accessor has a type the engine does not expect");
        }
        if (!view(int_of(*accessor, "bufferView", -1), out.data, out.stride)) {
            return false;
        }
        const std::size_t element = out.size * out.components;
        out.stride = out.stride == 0U ? element : out.stride;
        out.offset =
            static_cast<std::size_t>(std::max<std::int64_t>(int_of(*accessor, "byteOffset", 0), 0));
        out.count = static_cast<std::size_t>(count);
        // By division: a huge count or stride must not wrap around and look inside.
        if (out.count > 0U &&
            (out.offset > out.data.size() || element > out.data.size() - out.offset ||
             out.count - 1U > (out.data.size() - out.offset - element) / out.stride)) {
            return fail("an accessor goes past its buffer view");
        }
        const json::Value* normalized = accessor->find("normalized");
        out.normalized = normalized != nullptr && normalized->as_bool();
        return true;
    }

    /// The values of accessor `index`, `width` numbers an element (its own count when 0, given
    /// back in `width`).
    bool accessor(std::int64_t index, std::size_t& width, std::vector<float>& out) {
        Elements found;
        if (!locate(index, width, found)) {
            return false;
        }
        width = found.components;
        out.resize(found.count * found.components);
        for (std::size_t e = 0; e < found.count; e += 1U) {
            for (std::size_t c = 0; c < found.components; c += 1U) {
                out[(e * found.components) + c] =
                    number_at(found.data, found.offset + (e * found.stride) + (c * found.size),
                              found.component, found.normalized);
            }
        }
        return true;
    }

    /// The indices of accessor `index`: unsigned integers, read as such.
    bool indices(std::int64_t index, std::vector<std::size_t>& out) {
        Elements found;
        if (!locate(index, 1U, found)) {
            return false;
        }
        if (found.component != 5121 && found.component != 5123 && found.component != 5125) {
            return fail("indices must be unsigned integers");
        }
        out.resize(found.count);
        for (std::size_t e = 0; e < found.count; e += 1U) {
            out[e] = index_at(found.data, found.offset + (e * found.stride), found.component);
        }
        return true;
    }

    /// The image under texture `index` (a texture info's "index"), -1 for none.
    [[nodiscard]] int image_of(const json::Value* info) const {
        if (info == nullptr) {
            return -1;
        }
        const json::Value* texture = item("textures", int_of(*info, "index", -1));
        if (texture == nullptr) {
            return -1;
        }
        const std::int64_t source = int_of(*texture, "source", -1);
        return item("images", source) != nullptr ? static_cast<int>(source) : -1;
    }
};

app::ModelMaterial read_material(const Reader& reader, const json::Value& object) {
    app::ModelMaterial material;
    if (const json::Value* pbr = object.find("pbrMetallicRoughness"); pbr != nullptr) {
        static_cast<void>(reals_of(*pbr, "baseColorFactor", material.base_color));
        material.metallic = std::clamp(real_of(*pbr, "metallicFactor", 1.0F), 0.0F, 1.0F);
        material.roughness = std::clamp(real_of(*pbr, "roughnessFactor", 1.0F), 0.0F, 1.0F);
        material.base_texture = reader.image_of(pbr->find("baseColorTexture"));
        material.metal_rough_texture = reader.image_of(pbr->find("metallicRoughnessTexture"));
    }
    if (const json::Value* normal = object.find("normalTexture"); normal != nullptr) {
        material.normal_texture = reader.image_of(normal);
        material.normal_scale = real_of(*normal, "scale", 1.0F);
    }
    std::array<float, 3> emissive{};
    if (reals_of(object, "emissiveFactor", emissive)) {
        float strength = 1.0F;
        if (const json::Value* extensions = object.find("extensions"); extensions != nullptr) {
            if (const json::Value* more = extensions->find("KHR_materials_emissive_strength");
                more != nullptr) {
                strength = std::max(real_of(*more, "emissiveStrength", 1.0F), 0.0F);
            }
        }
        material.emissive = Vec3{emissive[0], emissive[1], emissive[2]} * strength;
    }
    const json::Value* mode = object.find("alphaMode");
    // BLEND is drawn as MASK: the engine sorts no transparent surface (ADR 0017).
    material.mask = mode != nullptr && mode->is_string() && mode->as_string() != "OPAQUE";
    material.alpha_cutoff = real_of(object, "alphaCutoff", 0.5F);
    if (const json::Value* extras = object.find("extras"); extras != nullptr) {
        const json::Value* tint = extras->find("tint");
        material.tintable = tint != nullptr && tint->is_bool() && tint->as_bool();
    }
    const json::Value* sides = object.find("doubleSided");
    material.double_sided = sides != nullptr && sides->as_bool();
    if (const json::Value* extensions = object.find("extensions"); extensions != nullptr) {
        if (const json::Value* thin = extensions->find("KHR_materials_diffuse_transmission");
            thin != nullptr) {
            material.through =
                std::clamp(real_of(*thin, "diffuseTransmissionFactor", 0.0F), 0.0F, 1.0F);
        }
    }
    return material;
}

bool read_images(Reader& reader, app::ModelData& model) {
    const json::Value* images = reader.root->find("images");
    if (images == nullptr) {
        return true;
    }
    for (const json::Value& image : images->items()) {
        if (image.find("uri") != nullptr) {
            return reader.fail("images must be inside the .glb (a buffer view), not beside it");
        }
        std::string_view data;
        std::size_t stride = 0;
        if (!reader.view(int_of(image, "bufferView", -1), data, stride)) {
            return false;
        }
        const json::Value* mime = image.find("mimeType");
        app::ModelImage made;
        made.mime = mime != nullptr ? mime->as_string() : std::string();
        if (made.mime != "image/png" && made.mime != "image/jpeg") {
            return reader.fail("images must be PNG or JPEG");
        }
        made.bytes.assign(data.begin(), data.end());
        model.images.push_back(std::move(made));
    }
    return true;
}

bool check_extensions(Reader& reader) {
    const json::Value* required = reader.root->find("extensionsRequired");
    if (required == nullptr) {
        return true;
    }
    for (const json::Value& name : required->items()) {
        if (name.as_string() != "KHR_materials_emissive_strength" &&
            name.as_string() != "KHR_materials_diffuse_transmission" &&
            name.as_string() != "KHR_mesh_quantization") {
            return reader.fail("the file requires the extension " + name.as_string() +
                               ", which the engine does not read");
        }
    }
    return true;
}

/// Where node `node` is placed relative to its parent.
Mat4 local_of(const json::Value& node) {
    std::array<float, 16> matrix{};
    if (reals_of(node, "matrix", matrix)) {
        Mat4 made;
        made.m = matrix;
        return made;
    }
    std::array<float, 3> t{0.0F, 0.0F, 0.0F};
    std::array<float, 4> r{0.0F, 0.0F, 0.0F, 1.0F};
    std::array<float, 3> s{1.0F, 1.0F, 1.0F};
    static_cast<void>(reals_of(node, "translation", t));
    static_cast<void>(reals_of(node, "rotation", r));
    static_cast<void>(reals_of(node, "scale", s));
    return Mat4::compose({t[0], t[1], t[2]}, normalize(Quat{r[0], r[1], r[2], r[3]}),
                         {s[0], s[1], s[2]});
}

/// Whether `matrix` mirrors what it places (its triangles must then be turned around).
bool mirrors(const Mat4& matrix) {
    const Vec3 x{matrix.at(0, 0), matrix.at(1, 0), matrix.at(2, 0)};
    const Vec3 y{matrix.at(0, 1), matrix.at(1, 1), matrix.at(2, 1)};
    const Vec3 z{matrix.at(0, 2), matrix.at(1, 2), matrix.at(2, 2)};
    return dot(cross(x, y), z) < 0.0F;
}

/// What the model keeps of a node: its name and where it is in its parent.
app::ModelNode node_of(const json::Value& node, int parent, const Mat4& local, const Mat4& place) {
    app::ModelNode made;
    if (const json::Value* name = node.find("name"); name != nullptr) {
        made.name = name->as_string();
    }
    made.parent = parent;
    std::array<float, 3> t{0.0F, 0.0F, 0.0F};
    std::array<float, 3> s{1.0F, 1.0F, 1.0F};
    static_cast<void>(reals_of(node, "translation", t));
    static_cast<void>(reals_of(node, "rotation", made.rotation));
    static_cast<void>(reals_of(node, "scale", s));
    made.translation = {t[0], t[1], t[2]};
    made.scale = {s[0], s[1], s[2]};
    made.local = local;
    made.from_model = inverse(place);
    return made;
}

/// Gathers the triangles of a model, material by material and node by node, as they are visited.
struct Builder {
    Reader* reader = nullptr;
    app::ModelData* model = nullptr;
    /// The indices, by (material, node).
    std::map<std::pair<std::size_t, std::uint32_t>, std::vector<std::uint32_t>>
        by_material_and_node;
    std::size_t plain = std::numeric_limits<std::size_t>::max(); ///< The default material.
    /// The nodes already placed: by number in the file, their index in the model.
    std::map<std::int64_t, std::uint32_t> placed;

    /// The material of a primitive: one of the file, or a plain white one made once.
    std::size_t material_of(const json::Value& primitive) {
        const std::int64_t index = int_of(primitive, "material", -1);
        if (reader->item("materials", index) != nullptr) {
            return static_cast<std::size_t>(index);
        }
        if (plain == std::numeric_limits<std::size_t>::max()) {
            plain = model->materials.size();
            app::ModelMaterial white;
            white.metallic = 0.0F;
            model->materials.push_back(white);
        }
        return plain;
    }

    bool vertices(const json::Value& attributes, const Mat4& place, std::size_t& first,
                  std::size_t& count) const {
        const json::Value* position = attributes.find("POSITION");
        const json::Value* normal = attributes.find("NORMAL");
        if (position == nullptr || normal == nullptr) {
            return reader->fail("every primitive needs POSITION and NORMAL");
        }
        std::size_t three = 3U;
        std::vector<float> positions;
        std::vector<float> normals;
        if (!reader->accessor(position->as_int(), three, positions) ||
            !reader->accessor(normal->as_int(), three, normals)) {
            return false;
        }
        count = positions.size() / 3U;
        if (normals.size() != positions.size()) {
            return reader->fail("NORMAL and POSITION have different counts");
        }
        std::vector<float> uvs;
        std::vector<float> colors;
        std::size_t two = 2U;
        std::size_t color_width = 0U;
        if (const json::Value* uv = attributes.find("TEXCOORD_0");
            uv != nullptr &&
            (!reader->accessor(uv->as_int(), two, uvs) || uvs.size() != count * 2U)) {
            return reader->fail("TEXCOORD_0 is not a VEC2 a vertex");
        }
        if (const json::Value* color = attributes.find("COLOR_0");
            color != nullptr &&
            (!reader->accessor(color->as_int(), color_width, colors) ||
             (color_width != 3U && color_width != 4U) || colors.size() != count * color_width)) {
            return reader->fail("COLOR_0 is not a VEC3 or VEC4 a vertex");
        }
        const Mat4 turn = normal_matrix(place);
        first = model->vertices.size();
        for (std::size_t i = 0; i < count; i += 1U) {
            app::ModelVertex vertex;
            vertex.position = place.point(
                {positions[i * 3U], positions[(i * 3U) + 1U], positions[(i * 3U) + 2U]});
            vertex.normal = normalize(
                turn.direction({normals[i * 3U], normals[(i * 3U) + 1U], normals[(i * 3U) + 2U]}));
            if (!uvs.empty()) {
                vertex.u = uvs[i * 2U];
                vertex.v = uvs[(i * 2U) + 1U];
            }
            for (std::size_t c = 0; c < color_width; c += 1U) {
                const float value = std::clamp(colors[(i * color_width) + c], 0.0F, 1.0F);
                // NOLINTNEXTLINE(cppcoreguidelines-pro-bounds-constant-array-index): c is below 4.
                vertex.color[c] = static_cast<std::uint8_t>(std::lround(value * 255.0F));
            }
            model->vertices.push_back(vertex);
        }
        return true;
    }

    bool primitive(const json::Value& primitive, const Mat4& place, std::uint32_t index) {
        if (int_of(primitive, "mode", 4) != 4) {
            return reader->fail("only triangle lists are read (primitive mode 4)");
        }
        const json::Value* attributes = primitive.find("attributes");
        std::size_t first = 0;
        std::size_t count = 0;
        if (attributes == nullptr || !vertices(*attributes, place, first, count)) {
            return reader->fail("a primitive has no attributes");
        }
        std::vector<std::size_t> indices;
        if (const json::Value* found = primitive.find("indices"); found != nullptr) {
            if (!reader->indices(found->as_int(), indices)) {
                return false;
            }
        } else {
            for (std::size_t i = 0; i < count; i += 1U) {
                indices.push_back(i);
            }
        }
        const std::size_t material = material_of(primitive);
        std::vector<std::uint32_t>& out = by_material_and_node[{material, index}];
        const bool flip = mirrors(place);
        for (std::size_t i = 0; i + 2U < indices.size(); i += 3U) {
            std::array<std::size_t, 3> corner{indices[i], indices[i + 1U], indices[i + 2U]};
            if (std::ranges::any_of(corner, [count](std::size_t c) { return c >= count; })) {
                return reader->fail("an index points past the vertices");
            }
            if (flip) {
                std::swap(corner[1], corner[2]);
            }
            for (const std::size_t c : corner) {
                out.push_back(static_cast<std::uint32_t>(first + c));
            }
        }
        return true;
    }

    bool node(std::int64_t index, const Mat4& parent, int up, int depth) {
        const json::Value* node = reader->item("nodes", index);
        if (node == nullptr || depth > max_depth) {
            return reader->fail("a node is missing, or the nodes loop");
        }
        // glTF's nodes are a tree: a node held twice would be visited without end.
        const auto own = static_cast<std::uint32_t>(model->nodes.size());
        if (!placed.emplace(index, own).second) {
            return reader->fail("a node is held twice: the nodes must form a tree");
        }
        const Mat4 local = local_of(*node);
        const Mat4 place = parent * local;
        model->nodes.push_back(node_of(*node, up, local, place));
        if (node->find("skin") != nullptr) {
            return reader->fail("skins are not read: give each bone its own rigid mesh (ADR 0020)");
        }
        if (const json::Value* name = node->find("name");
            name != nullptr && name->as_string().starts_with("socket_")) {
            model->sockets.push_back(app::ModelSocket{name->as_string().substr(7), place, own});
        }
        const json::Value* mesh = reader->item("meshes", int_of(*node, "mesh", -1));
        const json::Value* primitives = mesh != nullptr ? mesh->find("primitives") : nullptr;
        if (primitives != nullptr) {
            for (const json::Value& primitive : primitives->items()) {
                if (!this->primitive(primitive, place, own)) {
                    return false;
                }
            }
        }
        if (const json::Value* children = node->find("children"); children != nullptr) {
            for (const json::Value& child : children->items()) {
                if (!this->node(child.as_int(), place, static_cast<int>(own), depth + 1)) {
                    return false;
                }
            }
        }
        return true;
    }
};

/// The moments and values of a track, from its sampler.
bool read_sampler(Reader& reader, const json::Value& sampler, app::ModelTrack& track) {
    const json::Value* way = sampler.find("interpolation");
    const std::string kind = way != nullptr && way->is_string() ? way->as_string() : "LINEAR";
    if (kind != "LINEAR" && kind != "STEP") {
        return reader.fail("an animation goes from key to key by " + kind +
                           ": only LINEAR and STEP are read, bake it");
    }
    track.steps = kind == "STEP";
    const std::size_t width = track.moves == app::ModelTrack::Moves::Rotation ? 4U : 3U;
    std::size_t one = 1U;
    std::size_t numbers = width;
    std::vector<float> values;
    if (!reader.accessor(int_of(sampler, "input", -1), one, track.times) ||
        !reader.accessor(int_of(sampler, "output", -1), numbers, values)) {
        return false;
    }
    if (track.times.empty() || values.size() != track.times.size() * width) {
        return reader.fail("an animation needs one value a moment");
    }
    if (track.times.front() < 0.0F ||
        std::ranges::adjacent_find(track.times, std::greater_equal<>{}) != track.times.end()) {
        return reader.fail("the moments of an animation must grow from 0");
    }
    for (std::size_t i = 0; i < track.times.size(); i += 1U) {
        std::array<float, 4> value{};
        for (std::size_t c = 0; c < width; c += 1U) {
            // NOLINTNEXTLINE(cppcoreguidelines-pro-bounds-constant-array-index): c is below 4.
            value[c] = values[(i * width) + c];
        }
        track.values.push_back(value);
    }
    return true;
}

/// One channel of an animation: a track of the node it moves, none when it moves no node of the
/// model (glTF then says to leave it).
bool read_channel(Reader& reader, const Builder& builder, const json::Value& channel,
                  const json::Value* samplers, app::ModelAnimation& animation) {
    const json::Value* target = channel.find("target");
    const std::int64_t number = target != nullptr ? int_of(*target, "node", -1) : -1;
    const auto node = builder.placed.find(number);
    if (node == builder.placed.end()) {
        return true;
    }
    const json::Value* path = target->find("path");
    const std::string moves = path != nullptr && path->is_string() ? path->as_string() : "";
    app::ModelTrack track;
    track.node = node->second;
    if (moves == "translation") {
        track.moves = app::ModelTrack::Moves::Translation;
    } else if (moves == "scale") {
        track.moves = app::ModelTrack::Moves::Scale;
    } else if (moves != "rotation") {
        return reader.fail("an animation moves \"" + moves +
                           "\": only translation, rotation and scale are read");
    }
    if (reader.item("nodes", number)->find("matrix") != nullptr) {
        return reader.fail("an animated node must be placed by translation, rotation and scale, "
                           "not by a matrix");
    }
    const std::int64_t sampler = int_of(channel, "sampler", -1);
    if (samplers == nullptr || !samplers->is_array() || sampler < 0 ||
        static_cast<std::size_t>(sampler) >= samplers->items().size()) {
        return reader.fail("a sampler of an animation is missing");
    }
    if (!read_sampler(reader, samplers->items()[static_cast<std::size_t>(sampler)], track)) {
        return false;
    }
    animation.duration = std::max(animation.duration, track.times.back());
    animation.tracks.push_back(std::move(track));
    return true;
}

/// The animations of the file (ADR 0023), by the names it gives them.
bool read_animations(Reader& reader, const Builder& builder, app::ModelData& model) {
    const json::Value* animations = reader.root->find("animations");
    if (animations == nullptr) {
        return true;
    }
    for (const json::Value& object : animations->items()) {
        app::ModelAnimation animation;
        const json::Value* name = object.find("name");
        animation.name = name != nullptr && name->is_string() ? name->as_string() : "";
        if (animation.name.empty() || model.animation(animation.name) >= 0) {
            return reader.fail("every animation needs a name of its own");
        }
        if (const json::Value* extras = object.find("extras"); extras != nullptr) {
            const json::Value* loop = extras->find("loop");
            animation.loops = loop == nullptr || !loop->is_bool() || loop->as_bool();
            animation.speed = std::max(real_of(*extras, "speed", 0.0F), 0.0F);
            animation.hit = real_of(*extras, "hit", -1.0F);
        }
        if (const json::Value* channels = object.find("channels"); channels != nullptr) {
            for (const json::Value& channel : channels->items()) {
                if (!read_channel(reader, builder, channel, object.find("samplers"), animation)) {
                    return false;
                }
            }
        }
        model.animations.push_back(std::move(animation));
    }
    return true;
}

/// The nodes a model starts from: those of its scene, or else every node nobody holds.
std::vector<std::int64_t> roots_of(const Reader& reader) {
    std::vector<std::int64_t> roots;
    const json::Value* scene = reader.item("scenes", int_of(*reader.root, "scene", 0));
    if (const json::Value* nodes = scene != nullptr ? scene->find("nodes") : nullptr;
        nodes != nullptr) {
        for (const json::Value& node : nodes->items()) {
            roots.push_back(node.as_int());
        }
        return roots;
    }
    const json::Value* nodes = reader.root->find("nodes");
    const std::size_t count = nodes != nullptr ? nodes->items().size() : 0U;
    std::vector<bool> held(count, false);
    for (std::size_t i = 0; i < count; i += 1U) {
        const json::Value* children = nodes->items()[i].find("children");
        if (children == nullptr) {
            continue;
        }
        for (const json::Value& child : children->items()) {
            if (child.as_int() >= 0 && static_cast<std::size_t>(child.as_int()) < count) {
                held[static_cast<std::size_t>(child.as_int())] = true;
            }
        }
    }
    for (std::size_t i = 0; i < count; i += 1U) {
        if (!held[i]) {
            roots.push_back(static_cast<std::int64_t>(i));
        }
    }
    return roots;
}

/// The parts, material by material and node by node, and the box around the model.
bool finish(Reader& reader, Builder& builder, app::ModelData& model) {
    for (const auto& [key, indices] : builder.by_material_and_node) {
        if (indices.empty()) {
            continue;
        }
        app::ModelPart part;
        part.first = static_cast<std::uint32_t>(model.indices.size());
        part.count = static_cast<std::uint32_t>(indices.size());
        part.material = static_cast<std::uint32_t>(key.first);
        part.node = key.second;
        model.parts.push_back(part);
        model.indices.insert(model.indices.end(), indices.begin(), indices.end());
    }
    // A file that marks no material as tintable lets the tint colour them all.
    if (std::ranges::none_of(model.materials, &app::ModelMaterial::tintable)) {
        for (app::ModelMaterial& material : model.materials) {
            material.tintable = true;
        }
    }
    if (model.indices.empty()) {
        return reader.fail("the model has no triangle");
    }
    model.low = model.high = model.vertices.front().position;
    for (const app::ModelVertex& vertex : model.vertices) {
        model.low = {std::min(model.low.x, vertex.position.x),
                     std::min(model.low.y, vertex.position.y),
                     std::min(model.low.z, vertex.position.z)};
        model.high = {std::max(model.high.x, vertex.position.x),
                      std::max(model.high.y, vertex.position.y),
                      std::max(model.high.z, vertex.position.z)};
    }
    return true;
}

} // namespace

std::optional<app::ModelData> read_glb(std::string_view bytes, std::string& error) {
    std::string_view text;
    std::string_view bin;
    if (!split_glb(bytes, text, bin, error)) {
        return std::nullopt;
    }
    const json::ParseResult parsed = json::parse(text);
    if (!parsed.ok() || !parsed.value.is_object()) {
        error = "the JSON of the file cannot be read";
        return std::nullopt;
    }
    Reader reader{&parsed.value, bin, {}};
    app::ModelData model;
    if (check_extensions(reader) && read_images(reader, model)) {
        if (const json::Value* materials = parsed.value.find("materials"); materials != nullptr) {
            for (const json::Value& material : materials->items()) {
                model.materials.push_back(read_material(reader, material));
            }
        }
        Builder builder;
        builder.reader = &reader;
        builder.model = &model;
        for (const std::int64_t root : roots_of(reader)) {
            if (!builder.node(root, Mat4{}, -1, 0)) {
                break;
            }
        }
        if (reader.error.empty()) {
            static_cast<void>(finish(reader, builder, model) &&
                              read_animations(reader, builder, model));
        }
    }
    if (!reader.error.empty()) {
        error = reader.error;
        return std::nullopt;
    }
    return model;
}

} // namespace ge::game
