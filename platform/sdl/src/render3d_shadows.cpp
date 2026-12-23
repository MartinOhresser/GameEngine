// The sun's shadow maps (ADR 0018): the casters drawn from the sun, one cascade after another,
// into the tiles of one depth texture.
#include "../shaders/gen/shadow.frag.dxbc.h"
#include "../shaders/gen/shadow.frag.msl.h"
#include "../shaders/gen/shadow.frag.spv.h"
#include "../shaders/gen/shadow.vert.dxbc.h"
#include "../shaders/gen/shadow.vert.msl.h"
#include "../shaders/gen/shadow.vert.spv.h"
#include "../shaders/gen/shadow_model.frag.dxbc.h"
#include "../shaders/gen/shadow_model.frag.msl.h"
#include "../shaders/gen/shadow_model.frag.spv.h"
#include "../shaders/gen/shadow_model.vert.dxbc.h"
#include "../shaders/gen/shadow_model.vert.msl.h"
#include "../shaders/gen/shadow_model.vert.spv.h"
#include "render3d.hpp"
#include "render3d_gpu.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace ge::platform::sdl {

namespace {

/// What shadow.vert.hlsl is told about a shape.
struct ShadowObject {
    Mat4 light_projection;
    Mat4 model;
};

/// What shadow_model.frag.hlsl is told about a material.
struct Cut {
    std::array<float, 4> cut{}; ///< The material's alpha, and the alpha below which nothing is.
};

/// A pipeline that keeps depths only.
SDL_GPUGraphicsPipeline* depth_pipeline(SDL_GPUDevice* device, SDL_GPUShader* vertex,
                                        SDL_GPUShader* fragment, SDL_GPUTextureFormat format,
                                        const SDL_GPUVertexInputState& input) {
    SDL_GPUGraphicsPipelineCreateInfo info{};
    info.vertex_shader = vertex;
    info.fragment_shader = fragment;
    info.vertex_input_state = input;
    info.primitive_type = SDL_GPU_PRIMITIVETYPE_TRIANGLELIST;
    info.rasterizer_state.cull_mode = SDL_GPU_CULLMODE_NONE;
    info.rasterizer_state.front_face = SDL_GPU_FRONTFACE_COUNTER_CLOCKWISE;
    info.rasterizer_state.enable_depth_bias = true;
    info.rasterizer_state.depth_bias_slope_factor = 1.5F;
    info.depth_stencil_state.enable_depth_test = true;
    info.depth_stencil_state.enable_depth_write = true;
    info.depth_stencil_state.compare_op = SDL_GPU_COMPAREOP_LESS_OR_EQUAL;
    info.target_info.depth_stencil_format = format;
    info.target_info.has_depth_stencil_target = true;
    return SDL_CreateGPUGraphicsPipeline(device, &info);
}

} // namespace

bool Gpu3D::make_shadow_pipelines(std::string& error) {
    constexpr std::array<SDL_GPUTextureFormat, 2> formats{SDL_GPU_TEXTUREFORMAT_D32_FLOAT,
                                                          SDL_GPU_TEXTUREFORMAT_D16_UNORM};
    for (const SDL_GPUTextureFormat format : formats) {
        if (SDL_GPUTextureSupportsFormat(device_, format, SDL_GPU_TEXTURETYPE_2D,
                                         SDL_GPU_TEXTUREUSAGE_DEPTH_STENCIL_TARGET |
                                             SDL_GPU_TEXTUREUSAGE_SAMPLER)) {
            shadow_format_ = format;
            break;
        }
    }
    if (shadow_format_ == SDL_GPU_TEXTUREFORMAT_INVALID) {
        error = "the GPU has no depth format it can read back";
        return false;
    }
    SDL_GPUSamplerCreateInfo sampler{};
    sampler.min_filter = SDL_GPU_FILTER_LINEAR;
    sampler.mag_filter = SDL_GPU_FILTER_LINEAR;
    sampler.address_mode_u = SDL_GPU_SAMPLERADDRESSMODE_CLAMP_TO_EDGE;
    sampler.address_mode_v = SDL_GPU_SAMPLERADDRESSMODE_CLAMP_TO_EDGE;
    sampler.address_mode_w = SDL_GPU_SAMPLERADDRESSMODE_CLAMP_TO_EDGE;
    sampler.enable_compare = true;
    sampler.compare_op = SDL_GPU_COMPAREOP_LESS_OR_EQUAL;
    shadow_sampler_ = SDL_CreateGPUSampler(device_, &sampler);

    SDL_GPUShader* shape_vertex =
        make_shader(device_, SDL_GPU_SHADERSTAGE_VERTEX, shaders::shadow_vert_spv,
                    shaders::shadow_vert_dxbc, shaders::shadow_vert_msl, 1U);
    SDL_GPUShader* nothing =
        make_shader(device_, SDL_GPU_SHADERSTAGE_FRAGMENT, shaders::shadow_frag_spv,
                    shaders::shadow_frag_dxbc, shaders::shadow_frag_msl, 0U);
    SDL_GPUShader* model_vertex =
        make_shader(device_, SDL_GPU_SHADERSTAGE_VERTEX, shaders::shadow_model_vert_spv,
                    shaders::shadow_model_vert_dxbc, shaders::shadow_model_vert_msl, 1U);
    SDL_GPUShader* cut_out =
        make_shader(device_, SDL_GPU_SHADERSTAGE_FRAGMENT, shaders::shadow_model_frag_spv,
                    shaders::shadow_model_frag_dxbc, shaders::shadow_model_frag_msl, 1U, 1U);
    if (shape_vertex != nullptr && nothing != nullptr && model_vertex != nullptr &&
        cut_out != nullptr) {
        const SDL_GPUVertexBufferDescription corners{0U, sizeof(Vertex3),
                                                     SDL_GPU_VERTEXINPUTRATE_VERTEX, 0U};
        const std::array<SDL_GPUVertexAttribute, 2> places{
            {{0U, 0U, SDL_GPU_VERTEXELEMENTFORMAT_FLOAT3, 0U},
             {1U, 0U, SDL_GPU_VERTEXELEMENTFORMAT_FLOAT3,
              static_cast<std::uint32_t>(offsetof(Vertex3, normal))}}};
        SDL_GPUVertexInputState shape_input{};
        shape_input.vertex_buffer_descriptions = &corners;
        shape_input.num_vertex_buffers = 1U;
        shape_input.vertex_attributes = places.data();
        shape_input.num_vertex_attributes = static_cast<std::uint32_t>(places.size());
        shadow_mesh_ = depth_pipeline(device_, shape_vertex, nothing, shadow_format_, shape_input);
        const ModelInput model_input;
        shadow_model_ =
            depth_pipeline(device_, model_vertex, cut_out, shadow_format_, model_input.state());
    }
    for (SDL_GPUShader* shader : {shape_vertex, nothing, model_vertex, cut_out}) {
        if (shader != nullptr) {
            SDL_ReleaseGPUShader(device_, shader);
        }
    }
    if (shadow_sampler_ == nullptr || shadow_mesh_ == nullptr || shadow_model_ == nullptr) {
        error = std::string("cannot make the shadow pipelines: ") + SDL_GetError();
        return false;
    }
    return true;
}

bool Gpu3D::make_shadow_atlas(int resolution) {
    if (shadow_atlas_ != nullptr && resolution == shadow_resolution_) {
        return true;
    }
    if (shadow_atlas_ != nullptr) {
        SDL_ReleaseGPUTexture(device_, shadow_atlas_);
    }
    shadow_resolution_ = resolution;
    SDL_GPUTextureCreateInfo info{};
    info.type = SDL_GPU_TEXTURETYPE_2D;
    info.format = shadow_format_;
    info.usage = SDL_GPU_TEXTUREUSAGE_DEPTH_STENCIL_TARGET | SDL_GPU_TEXTUREUSAGE_SAMPLER;
    info.width = static_cast<std::uint32_t>(resolution) * 2U;
    info.height = info.width;
    info.layer_count_or_depth = 1U;
    info.num_levels = 1U;
    shadow_atlas_ = SDL_CreateGPUTexture(device_, &info);
    return shadow_atlas_ != nullptr;
}

void Gpu3D::draw_shadows(SDL_GPUCommandBuffer* command, const Frame3D& frame,
                         const std::vector<app::ShadowCascade>& cascades) {
    SDL_GPUDepthStencilTargetInfo depth{};
    depth.texture = shadow_atlas_;
    depth.clear_depth = 1.0F;
    depth.load_op = SDL_GPU_LOADOP_CLEAR;
    depth.store_op = SDL_GPU_STOREOP_STORE;
    depth.stencil_load_op = SDL_GPU_LOADOP_DONT_CARE;
    depth.stencil_store_op = SDL_GPU_STOREOP_DONT_CARE;
    SDL_GPURenderPass* pass = SDL_BeginGPURenderPass(command, nullptr, 0U, &depth);
    if (pass == nullptr) {
        return;
    }
    for (std::size_t i = 0; i < cascades.size(); i += 1U) {
        const AtlasTile tile = atlas_tile(static_cast<int>(i));
        const auto size = static_cast<float>(shadow_resolution_);
        const SDL_GPUViewport viewport{
            tile.left * 2.0F * size, tile.top * 2.0F * size, size, size, 0.0F, 1.0F};
        const SDL_Rect scissor{static_cast<int>(viewport.x), static_cast<int>(viewport.y),
                               shadow_resolution_, shadow_resolution_};
        SDL_SetGPUViewport(pass, &viewport);
        SDL_SetGPUScissor(pass, &scissor);
        draw_shape_shadows(command, pass, frame, cascades[i].matrix);
        draw_model_shadows(command, pass, cascades[i].matrix);
    }
    SDL_EndGPURenderPass(pass);
}

void Gpu3D::draw_shape_shadows(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass,
                               const Frame3D& frame, const Mat4& light) {
    if (frame.meshes == nullptr) {
        return;
    }
    SDL_BindGPUGraphicsPipeline(pass, shadow_mesh_);
    for (const app::MeshCommand& mesh : *frame.meshes) {
        const auto found = shapes_.find(mesh.shape);
        // What gives its own colour (a flame, a screen) casts no shadow.
        if (!mesh.lit || !mesh.shadow || (mesh.color & 0xFFU) == 0U || found == shapes_.end()) {
            continue;
        }
        const SDL_GPUBufferBinding binding{found->second.buffer, 0U};
        SDL_BindGPUVertexBuffers(pass, 0U, &binding, 1U);
        const ShadowObject object{light, mesh.model};
        SDL_PushGPUVertexUniformData(command, 0U, &object, sizeof(object));
        SDL_DrawGPUPrimitives(pass, found->second.vertices, 1U, 0U, 0U);
    }
}

void Gpu3D::draw_model_shadows(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass,
                               const Mat4& light) {
    if (batches_.empty()) {
        return;
    }
    SDL_BindGPUGraphicsPipeline(pass, shadow_model_);
    const ViewUniforms view{light};
    SDL_PushGPUVertexUniformData(command, 0U, &view, sizeof(view));
    for (const Batch& batch : batches_) {
        const GpuModel& made = models_[static_cast<std::size_t>(batch.model)];
        // What is held in view casts no shadow into the world.
        if (batch.in_view || !batch.shadow || made.vertices == nullptr || made.indices == nullptr) {
            continue;
        }
        const std::array<SDL_GPUBufferBinding, 2> buffers{
            {{made.vertices, 0U},
             {instances_, batch.first * static_cast<std::uint32_t>(sizeof(Instance))}}};
        SDL_BindGPUVertexBuffers(pass, 0U, buffers.data(), 2U);
        const SDL_GPUBufferBinding indices{made.indices, 0U};
        SDL_BindGPUIndexBuffer(pass, &indices, SDL_GPU_INDEXELEMENTSIZE_32BIT);
        for (const app::ModelPart& part : made.source->drawn_parts(batch.hidden, batch.node)) {
            const app::ModelMaterial& material = made.source->materials[part.material];
            const SDL_GPUTextureSamplerBinding base{texture_of(made, material.base_texture),
                                                    sampler_};
            SDL_BindGPUFragmentSamplers(pass, 0U, &base, 1U);
            const Cut cut{
                {material.base_color[3], material.mask ? material.alpha_cutoff : 0.0F, 0.0F, 0.0F}};
            SDL_PushGPUFragmentUniformData(command, 0U, &cut, sizeof(cut));
            SDL_DrawGPUIndexedPrimitives(pass, part.count, batch.count, part.first, 0, 0U);
        }
    }
}

} // namespace ge::platform::sdl
