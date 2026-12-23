// The water of the 3D world (see render3d_water.hpp and shaders/water.*.hlsl).
#include "render3d_water.hpp"

#include "../shaders/gen/water.frag.dxbc.h"
#include "../shaders/gen/water.frag.msl.h"
#include "../shaders/gen/water.frag.spv.h"
#include "../shaders/gen/water.vert.dxbc.h"
#include "../shaders/gen/water.vert.msl.h"
#include "../shaders/gen/water.vert.spv.h"
#include "render3d.hpp"
#include "render3d_gpu.hpp"

#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iterator>
#include <numeric>
#include <string>
#include <utility>
#include <vector>

namespace ge::platform::sdl {

namespace {

/// Half the cells of the grid along a side: it is finest in its middle, under the eye.
constexpr int half_cells = 120;
constexpr std::size_t most_foams = 48U;
/// A map serves waters this much higher or lower than when it was made: a tide sends nothing. Not
/// more, for the halves it is made of to stay exact near the shore.
constexpr float same_map = 16.0F;

using Four = std::array<float, 4>;

/// `WaterShape` of water.hlsli.
struct ShapeUniforms {
    std::array<Four, 4> waves{};
    Four phases{};
    Four surface{};
    Four bottom{};
    Four bottom_map{};
};

/// The `View` of water.vert.hlsl.
struct WaterView {
    Mat4 view_projection;
    Four grid{};
    Four edges{};
    ShapeUniforms shape;
};

/// The `Water` of water.frag.hlsl.
struct WaterLook {
    ShapeUniforms shape;
    Four shallow{};
    Four deepest{};
    Four land{};
    Four detail{};
    std::array<Four, most_foams> foam_place{};
    std::array<Four, most_foams> foam_size{};
    std::array<Four, most_foams> foam_ends{};
};
static_assert(sizeof(ShapeUniforms) == 128U && sizeof(WaterView) == 224U &&
                  sizeof(WaterLook) == 2496U,
              "the layouts of water.hlsli, water.vert.hlsl and water.frag.hlsl");

/// A corner of the grid, from -1 to 1, and how wide its cells are there.
struct GridPoint {
    float x = 0.0F;
    float z = 0.0F;
    float cell = 0.0F;
};

/// Where line `i` of the grid is (x) and how wide its cells are (y): even near the middle, wider
/// and wider to the edges.
std::array<float, 2> line_at(int i) {
    constexpr float even = 0.03F;
    const float t = static_cast<float>(i - half_cells) / static_cast<float>(half_cells);
    const float cube = std::abs(t * t * t);
    return {t * (even + ((1.0F - even) * cube)),
            (even + (4.0F * (1.0F - even) * cube)) / static_cast<float>(half_cells)};
}

/// A number as a 16-bit float; those too small for one are 0.
std::uint16_t half_of(float value) {
    const auto bits = std::bit_cast<std::uint32_t>(value);
    const std::uint32_t sign = (bits >> 16U) & 0x8000U;
    const std::uint32_t exponent = (bits >> 23U) & 0xFFU;
    if (exponent < 113U) {
        return static_cast<std::uint16_t>(sign);
    }
    if (exponent > 142U) {
        return static_cast<std::uint16_t>(sign | 0x7BFFU); // the largest there is
    }
    const std::uint32_t rounded = ((bits & 0x7FFFFFFFU) + 0x1000U) >> 13U;
    return static_cast<std::uint16_t>(sign | std::min(rounded - (112U << 10U), 0x7BFFU));
}

/// `level`: how high the water was when the map of its ground was made.
ShapeUniforms shape_of(const app::WaterCommand& water, float level) {
    ShapeUniforms u;
    std::size_t i = 0;
    for (const Swell::Wave& wave : water.swell.waves()) {
        // NOLINTBEGIN(cppcoreguidelines-pro-bounds-constant-array-index): a swell has 4 waves.
        u.waves[i] = {wave.x, wave.z, wave.number, wave.height};
        u.phases[i] = wave.phase;
        // NOLINTEND(cppcoreguidelines-pro-bounds-constant-array-index)
        i += 1U;
    }
    u.surface = {water.center.y, water.swell.sharpness(), std::max(water.calm, 0.01F),
                 water.seconds};
    if (water.ground != nullptr && !water.ground->empty()) {
        const HeightField& ground = *water.ground;
        const auto columns = static_cast<float>(ground.columns());
        const auto rows = static_cast<float>(ground.rows());
        const Vec3 first = ground.point(0U, 0U);
        u.bottom = {first.x, first.z, 1.0F / ((columns - 1.0F) * ground.cell()),
                    1.0F / ((rows - 1.0F) * ground.cell())};
        u.bottom_map = {(columns - 1.0F) / columns, (rows - 1.0F) / rows, water.center.y - level,
                        0.0F};
    }
    return u;
}

WaterView view_of(const app::WaterCommand& water, float level, const WaterFrame& frame) {
    constexpr float endless = 1.0e6F;
    WaterView u;
    u.view_projection = frame.view_projection;
    u.grid = {frame.eye.x, frame.eye.z, std::max(frame.z_far, 10.0F) * 1.05F, 0.0F};
    const float across = water.width > 0.0F ? water.width * 0.5F : endless;
    const float along = water.depth > 0.0F ? water.depth * 0.5F : endless;
    u.edges = {water.center.x - across, water.center.z - along, water.center.x + across,
               water.center.z + along};
    u.shape = shape_of(water, level);
    return u;
}

/// The shapes that foam nearest to the eye, as many as the shader takes.
std::vector<app::WaterFoam> nearest_foams(const app::WaterCommand& water, Vec3 eye) {
    std::vector<app::WaterFoam> foams = water.foams;
    if (foams.size() > most_foams) {
        const auto away = [eye](const app::WaterFoam& foam) {
            const float x = foam.x - eye.x;
            const float z = foam.z - eye.z;
            return (x * x) + (z * z);
        };
        const auto last = std::next(foams.begin(), static_cast<std::ptrdiff_t>(most_foams));
        std::ranges::nth_element(foams, last, {}, away);
        foams.resize(most_foams);
    }
    return foams;
}

WaterLook look_of(const app::WaterCommand& water, float level, const WaterFrame& frame) {
    WaterLook u;
    u.shape = shape_of(water, level);
    u.shallow = four(light_of(water.shallow, frame.film), water.clarity);
    u.deepest = four(light_of(water.deep, frame.film), water.roughness);
    const bool mirrors = frame.mirror_land && water.ground != nullptr;
    u.land = four(light_of(water.land, frame.film), mirrors ? 1.0F : 0.0F);
    const std::vector<app::WaterFoam> foams = nearest_foams(water, frame.eye);
    u.detail = {water.ripple, water.foam, static_cast<float>(foams.size()), 0.0F};
    for (std::size_t i = 0; i < foams.size(); i += 1U) {
        const app::WaterFoam& foam = foams[i];
        // NOLINTBEGIN(cppcoreguidelines-pro-bounds-constant-array-index): at most most_foams.
        u.foam_place[i] = {foam.x, foam.z, foam.cosine, foam.sine};
        u.foam_size[i] = {foam.half_width, foam.half_depth, foam.reach,
                          foam.round ? -foam.strength : foam.strength};
        u.foam_ends[i] = {foam.front, foam.back, foam.dry ? 1.0F : 0.0F, 0.0F};
        // NOLINTEND(cppcoreguidelines-pro-bounds-constant-array-index)
    }
    return u;
}

/// A buffer of the card holding `bytes`.
SDL_GPUBuffer* upload_buffer(SDL_GPUDevice* device, SDL_GPUCopyPass* copy,
                             SDL_GPUBufferUsageFlags usage, std::span<const std::byte> bytes,
                             std::vector<SDL_GPUTransferBuffer*>& transfers) {
    const auto size = static_cast<std::uint32_t>(bytes.size());
    const SDL_GPUTransferBufferCreateInfo transfer_info{SDL_GPU_TRANSFERBUFFERUSAGE_UPLOAD, size,
                                                        0U};
    const SDL_GPUBufferCreateInfo buffer_info{usage, size, 0U};
    SDL_GPUTransferBuffer* transfer = SDL_CreateGPUTransferBuffer(device, &transfer_info);
    if (transfer == nullptr) {
        return nullptr;
    }
    transfers.push_back(transfer);
    void* mapped = SDL_MapGPUTransferBuffer(device, transfer, false);
    SDL_GPUBuffer* buffer = mapped == nullptr ? nullptr : SDL_CreateGPUBuffer(device, &buffer_info);
    if (mapped != nullptr) {
        SDL_memcpy(mapped, bytes.data(), bytes.size());
        SDL_UnmapGPUTransferBuffer(device, transfer);
    }
    if (buffer != nullptr) {
        const SDL_GPUTransferBufferLocation from{transfer, 0U};
        const SDL_GPUBufferRegion to{buffer, 0U, size};
        SDL_UploadToGPUBuffer(copy, &from, &to, false);
    }
    return buffer;
}

} // namespace

bool WaterDrawer::create(SDL_GPUDevice* device, SDL_GPUTextureFormat color,
                         SDL_GPUTextureFormat depth, SDL_GPUSampleCount samples,
                         std::string& error) {
    SDL_GPUSamplerCreateInfo sampler{};
    sampler.min_filter = SDL_GPU_FILTER_LINEAR;
    sampler.mag_filter = SDL_GPU_FILTER_LINEAR;
    sampler.address_mode_u = SDL_GPU_SAMPLERADDRESSMODE_CLAMP_TO_EDGE;
    sampler.address_mode_v = SDL_GPU_SAMPLERADDRESSMODE_CLAMP_TO_EDGE;
    sampler.address_mode_w = SDL_GPU_SAMPLERADDRESSMODE_CLAMP_TO_EDGE;
    sampler_ = SDL_CreateGPUSampler(device, &sampler);

    SDL_GPUShader* vertex = make_shader(device, SDL_GPU_SHADERSTAGE_VERTEX, shaders::water_vert_spv,
                                        shaders::water_vert_dxbc, shaders::water_vert_msl, 1U, 1U);
    SDL_GPUShader* fragment =
        make_shader(device, SDL_GPU_SHADERSTAGE_FRAGMENT, shaders::water_frag_spv,
                    shaders::water_frag_dxbc, shaders::water_frag_msl, 2U, 2U);
    if (vertex != nullptr && fragment != nullptr) {
        SDL_GPUColorTargetDescription target{};
        target.format = color;
        // The light of the water is added to what shows through it.
        target.blend_state.enable_blend = true;
        target.blend_state.src_color_blendfactor = SDL_GPU_BLENDFACTOR_ONE;
        target.blend_state.dst_color_blendfactor = SDL_GPU_BLENDFACTOR_ONE_MINUS_SRC_ALPHA;
        target.blend_state.color_blend_op = SDL_GPU_BLENDOP_ADD;
        target.blend_state.src_alpha_blendfactor = SDL_GPU_BLENDFACTOR_ONE;
        target.blend_state.dst_alpha_blendfactor = SDL_GPU_BLENDFACTOR_ONE_MINUS_SRC_ALPHA;
        target.blend_state.alpha_blend_op = SDL_GPU_BLENDOP_ADD;
        const SDL_GPUVertexBufferDescription corners{0U, sizeof(GridPoint),
                                                     SDL_GPU_VERTEXINPUTRATE_VERTEX, 0U};
        const SDL_GPUVertexAttribute place{0U, 0U, SDL_GPU_VERTEXELEMENTFORMAT_FLOAT3, 0U};
        SDL_GPUGraphicsPipelineCreateInfo info{};
        info.vertex_shader = vertex;
        info.fragment_shader = fragment;
        info.vertex_input_state.vertex_buffer_descriptions = &corners;
        info.vertex_input_state.num_vertex_buffers = 1U;
        info.vertex_input_state.vertex_attributes = &place;
        info.vertex_input_state.num_vertex_attributes = 1U;
        info.primitive_type = SDL_GPU_PRIMITIVETYPE_TRIANGLELIST;
        info.rasterizer_state.cull_mode = SDL_GPU_CULLMODE_NONE; // also seen from under it
        info.multisample_state.sample_count = samples;
        info.depth_stencil_state.enable_depth_test = true;
        info.depth_stencil_state.enable_depth_write = true;
        info.depth_stencil_state.compare_op = SDL_GPU_COMPAREOP_LESS_OR_EQUAL;
        info.target_info.color_target_descriptions = &target;
        info.target_info.num_color_targets = 1U;
        info.target_info.depth_stencil_format = depth;
        info.target_info.has_depth_stencil_target = true;
        pipeline_ = SDL_CreateGPUGraphicsPipeline(device, &info);
    }
    for (SDL_GPUShader* shader : {vertex, fragment}) {
        if (shader != nullptr) {
            SDL_ReleaseGPUShader(device, shader);
        }
    }
    if (pipeline_ == nullptr || sampler_ == nullptr) {
        error = std::string("cannot make the pipeline of the water: ") + SDL_GetError();
        return false;
    }
    return true;
}

void WaterDrawer::release(SDL_GPUDevice* device) {
    for (const Map& map : maps_) {
        SDL_ReleaseGPUTexture(device, map.texture);
    }
    if (no_map_ != nullptr) {
        SDL_ReleaseGPUTexture(device, no_map_);
    }
    for (SDL_GPUBuffer* buffer : {vertices_, indices_}) {
        if (buffer != nullptr) {
            SDL_ReleaseGPUBuffer(device, buffer);
        }
    }
    if (sampler_ != nullptr) {
        SDL_ReleaseGPUSampler(device, sampler_);
    }
    if (pipeline_ != nullptr) {
        SDL_ReleaseGPUGraphicsPipeline(device, pipeline_);
    }
    *this = WaterDrawer{};
}

bool WaterDrawer::upload_grid(SDL_GPUDevice* device, SDL_GPUCopyPass* copy,
                              std::vector<SDL_GPUTransferBuffer*>& transfers) {
    constexpr int lines = (half_cells * 2) + 1;
    std::vector<GridPoint> points;
    points.reserve(static_cast<std::size_t>(lines) * static_cast<std::size_t>(lines));
    // Each cell by its first corner, and how far it is from the eye.
    std::vector<std::pair<float, std::uint32_t>> cells;
    for (int row = 0; row < lines; row += 1) {
        const auto [z, deep] = line_at(row);
        for (int column = 0; column < lines; column += 1) {
            const auto [x, wide] = line_at(column);
            points.push_back(GridPoint{x, z, std::max(wide, deep)});
            if (row + 1 < lines && column + 1 < lines) {
                cells.emplace_back(std::hypot(x, z),
                                   static_cast<std::uint32_t>((row * lines) + column));
            }
        }
    }
    // The nearest first: a wave then hides those behind it instead of being blended with them.
    std::ranges::stable_sort(cells, {}, &std::pair<float, std::uint32_t>::first);
    std::vector<std::uint32_t> corners;
    corners.reserve(cells.size() * 6U);
    for (const auto& [away, a] : cells) {
        const std::uint32_t c = a + static_cast<std::uint32_t>(lines);
        for (const std::uint32_t corner : {a, c, a + 1U, a + 1U, c, c + 1U}) {
            corners.push_back(corner);
        }
    }
    vertices_ = upload_buffer(device, copy, SDL_GPU_BUFFERUSAGE_VERTEX,
                              std::as_bytes(std::span(points)), transfers);
    indices_ = upload_buffer(device, copy, SDL_GPU_BUFFERUSAGE_INDEX,
                             std::as_bytes(std::span(corners)), transfers);
    index_count_ = static_cast<std::uint32_t>(corners.size());
    return vertices_ != nullptr && indices_ != nullptr;
}

SDL_GPUTexture* WaterDrawer::upload_map(SDL_GPUDevice* device, SDL_GPUCopyPass* copy,
                                        const HeightField* ground, float level,
                                        std::vector<SDL_GPUTransferBuffer*>& transfers) {
    std::vector<std::uint16_t> depths{half_of(1000.0F)};
    SDL_GPUTextureCreateInfo info{};
    info.type = SDL_GPU_TEXTURETYPE_2D;
    info.format = SDL_GPU_TEXTUREFORMAT_R16_FLOAT; // smoothed by every card, unlike 32 bits
    info.usage = SDL_GPU_TEXTUREUSAGE_SAMPLER;
    info.width = 1U;
    info.height = 1U;
    info.layer_count_or_depth = 1U;
    info.num_levels = 1U;
    if (ground != nullptr) {
        info.width = static_cast<std::uint32_t>(ground->columns());
        info.height = static_cast<std::uint32_t>(ground->rows());
        depths.clear();
        std::ranges::transform(ground->heights(), std::back_inserter(depths),
                               [level](float height) { return half_of(level - height); });
        depths.resize(ground->columns() * ground->rows());
    }
    const auto size = static_cast<std::uint32_t>(depths.size() * sizeof(std::uint16_t));
    const SDL_GPUTransferBufferCreateInfo transfer_info{SDL_GPU_TRANSFERBUFFERUSAGE_UPLOAD, size,
                                                        0U};
    SDL_GPUTransferBuffer* transfer = SDL_CreateGPUTransferBuffer(device, &transfer_info);
    if (transfer == nullptr) {
        return nullptr;
    }
    transfers.push_back(transfer);
    void* mapped = SDL_MapGPUTransferBuffer(device, transfer, false);
    if (mapped == nullptr) {
        return nullptr;
    }
    SDL_memcpy(mapped, depths.data(), size);
    SDL_UnmapGPUTransferBuffer(device, transfer);
    SDL_GPUTexture* texture = SDL_CreateGPUTexture(device, &info);
    if (texture != nullptr) {
        const SDL_GPUTextureTransferInfo from{transfer, 0U, 0U, 0U};
        SDL_GPUTextureRegion to{};
        to.texture = texture;
        to.w = info.width;
        to.h = info.height;
        to.d = 1U;
        SDL_UploadToGPUTexture(copy, &from, &to, false);
    }
    return texture;
}

const WaterDrawer::Map* WaterDrawer::map_of(const app::WaterCommand& water) const noexcept {
    const auto found = std::ranges::find_if(maps_, [&water](const Map& map) {
        return map.ground == water.ground && std::abs(map.level - water.center.y) <= same_map;
    });
    return found == maps_.end() ? nullptr : &*found;
}

bool WaterDrawer::upload(SDL_GPUDevice* device, SDL_GPUCommandBuffer* command,
                         std::span<const app::WaterCommand> waters,
                         std::vector<SDL_GPUTransferBuffer*>& transfers) {
    const auto wanted = [this, waters](const Map& map) {
        return std::ranges::any_of(
            waters, [this, &map](const app::WaterCommand& water) { return map_of(water) == &map; });
    };
    for (Map& map : maps_) {
        map.used = wanted(map);
    }
    // SDL keeps a released texture until the frames that use it are done.
    std::erase_if(maps_, [device](const Map& map) {
        if (!map.used) {
            SDL_ReleaseGPUTexture(device, map.texture);
        }
        return !map.used;
    });
    const bool complete =
        vertices_ != nullptr && no_map_ != nullptr &&
        std::ranges::all_of(waters, [this](const app::WaterCommand& water) {
            return water.ground == nullptr || water.ground->empty() || map_of(water) != nullptr;
        });
    if (waters.empty() || complete) {
        return true;
    }
    SDL_GPUCopyPass* copy = SDL_BeginGPUCopyPass(command);
    bool done = vertices_ != nullptr || upload_grid(device, copy, transfers);
    if (no_map_ == nullptr) {
        no_map_ = upload_map(device, copy, nullptr, 0.0F, transfers);
        done = done && no_map_ != nullptr;
    }
    for (const app::WaterCommand& water : waters) {
        if (water.ground == nullptr || water.ground->empty() || map_of(water) != nullptr) {
            continue;
        }
        SDL_GPUTexture* texture =
            upload_map(device, copy, water.ground.get(), water.center.y, transfers);
        if (texture == nullptr) {
            done = false;
            continue;
        }
        maps_.push_back(Map{water.ground, water.center.y, texture, true});
    }
    SDL_EndGPUCopyPass(copy);
    return done;
}

void WaterDrawer::draw(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass,
                       std::span<const app::WaterCommand> waters, const WaterFrame& frame) const {
    if (waters.empty() || pipeline_ == nullptr || vertices_ == nullptr || indices_ == nullptr ||
        no_map_ == nullptr) {
        return;
    }
    std::vector<std::size_t> order(waters.size());
    std::iota(order.begin(), order.end(), std::size_t{0});
    std::ranges::stable_sort(order, {}, [waters](std::size_t i) { return waters[i].center.y; });

    SDL_BindGPUGraphicsPipeline(pass, pipeline_);
    const SDL_GPUBufferBinding points{vertices_, 0U};
    const SDL_GPUBufferBinding corners{indices_, 0U};
    SDL_BindGPUVertexBuffers(pass, 0U, &points, 1U);
    SDL_BindGPUIndexBuffer(pass, &corners, SDL_GPU_INDEXELEMENTSIZE_32BIT);
    SDL_PushGPUFragmentUniformData(command, 0U, frame.scene.data(),
                                   static_cast<std::uint32_t>(frame.scene.size()));
    for (const std::size_t i : order) {
        app::WaterCommand water = waters[i];
        const Map* map = map_of(water);
        if (map == nullptr) {
            water.ground = nullptr; // its map could not be sent: deep everywhere
        }
        const SDL_GPUTextureSamplerBinding bottom{map == nullptr ? no_map_ : map->texture,
                                                  sampler_};
        const std::array<SDL_GPUTextureSamplerBinding, 2> seen{bottom, frame.shadow};
        SDL_BindGPUVertexSamplers(pass, 0U, &bottom, 1U);
        SDL_BindGPUFragmentSamplers(pass, 0U, seen.data(), 2U);
        const float level = map == nullptr ? water.center.y : map->level;
        const WaterView view = view_of(water, level, frame);
        const WaterLook look = look_of(water, level, frame);
        SDL_PushGPUVertexUniformData(command, 0U, &view, sizeof(view));
        SDL_PushGPUFragmentUniformData(command, 1U, &look, sizeof(look));
        SDL_DrawGPUIndexedPrimitives(pass, index_count_, 1U, 0U, 0, 0U);
    }
}

} // namespace ge::platform::sdl
