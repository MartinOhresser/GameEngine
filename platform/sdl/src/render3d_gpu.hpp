#pragma once

// What the files of the 3D drawing on the graphics card share (render3d*.cpp).

#include "ge/app/model.hpp"
#include "ge/core/math3d.hpp"

#include <SDL3/SDL.h>
#include <array>
#include <cstddef>
#include <cstdint>
#include <span>

namespace ge::platform::sdl {

/// The format the light of the scene and its glow are drawn in: more than white (ADR 0018).
inline constexpr SDL_GPUTextureFormat light_format = SDL_GPU_TEXTUREFORMAT_R16G16B16A16_FLOAT;

/// What a level of `app::setting::graphics_quality` draws.
struct Quality {
    int cascades = 0;   ///< Of the sun's shadows.
    int resolution = 0; ///< Of each cascade's map.
    bool bloom = false;
};

inline constexpr Quality quality_of(int level) noexcept {
    if (level <= 0) {
        return {0, 0, false};
    }
    if (level == 1) {
        return {2, 1024, true};
    }
    return level == 2 ? Quality{3, 2048, true} : Quality{4, 3072, true};
}

/// Where the map of cascade `index` is in the shadow atlas (two maps by two), in shares of it.
struct AtlasTile {
    float left = 0.0F;
    float top = 0.0F;
    float width = 0.5F;
    float height = 0.5F;
};

inline constexpr AtlasTile atlas_tile(int index) noexcept {
    return {0.5F * static_cast<float>(index % 2), 0.5F * static_cast<float>(index / 2), 0.5F, 0.5F};
}

inline std::array<float, 4> four(Vec3 v, float w = 1.0F) noexcept {
    return {v.x, v.y, v.z, w};
}

/// One copy of a model, as the model vertex shaders read it (model.vert.hlsl).
struct Instance {
    Mat4 place;
    std::array<float, 12> turn{}; ///< The three columns of the normal matrix, four floats each.
    std::array<float, 4> tint{};
    std::array<float, 4> light{0.0F, 0.0F, 0.0F, 1.0F}; ///< rgb: light given off; w: opacity.
};
static_assert(sizeof(Instance) == 144U, "the instance layout of model.vert.hlsl");

/// What a model vertex shader is told about the frame.
struct ViewUniforms {
    Mat4 view_projection;
};

/// How the corners and the copies of models reach their vertex shaders: slot 0 the corners of
/// the model, slot 1 one copy (an `Instance`) after another.
struct ModelInput {
    std::array<SDL_GPUVertexBufferDescription, 2> buffers{
        {{0U, sizeof(app::ModelVertex), SDL_GPU_VERTEXINPUTRATE_VERTEX, 0U},
         {1U, sizeof(Instance), SDL_GPU_VERTEXINPUTRATE_INSTANCE, 0U}}};
    std::array<SDL_GPUVertexAttribute, 13> attributes = model_attributes();

    [[nodiscard]] static std::array<SDL_GPUVertexAttribute, 13> model_attributes() noexcept {
        std::array<SDL_GPUVertexAttribute, 13> made{
            {{0U, 0U, SDL_GPU_VERTEXELEMENTFORMAT_FLOAT3,
              static_cast<std::uint32_t>(offsetof(app::ModelVertex, position))},
             {1U, 0U, SDL_GPU_VERTEXELEMENTFORMAT_FLOAT3,
              static_cast<std::uint32_t>(offsetof(app::ModelVertex, normal))},
             {2U, 0U, SDL_GPU_VERTEXELEMENTFORMAT_FLOAT2,
              static_cast<std::uint32_t>(offsetof(app::ModelVertex, u))},
             {3U, 0U, SDL_GPU_VERTEXELEMENTFORMAT_UBYTE4_NORM,
              static_cast<std::uint32_t>(offsetof(app::ModelVertex, color))}}};
        for (std::uint32_t i = 0; i < 9U; i += 1U) {
            // NOLINTNEXTLINE(cppcoreguidelines-pro-bounds-constant-array-index): below 13.
            made[4U + i] = {4U + i, 1U, SDL_GPU_VERTEXELEMENTFORMAT_FLOAT4, i * 16U};
        }
        return made;
    }

    /// Points into this: keep it while the state is used.
    [[nodiscard]] SDL_GPUVertexInputState state() const noexcept {
        SDL_GPUVertexInputState input{};
        input.vertex_buffer_descriptions = buffers.data();
        input.num_vertex_buffers = static_cast<std::uint32_t>(buffers.size());
        input.vertex_attributes = attributes.data();
        input.num_vertex_attributes = static_cast<std::uint32_t>(attributes.size());
        return input;
    }
};

/// Makes a pipeline blend what it draws over what is there, by its alpha, and leave the depths as
/// they are: what is seen through hides nothing behind it.
inline void see_through(SDL_GPUColorTargetDescription& color,
                        SDL_GPUGraphicsPipelineCreateInfo& info) noexcept {
    color.blend_state.enable_blend = true;
    color.blend_state.src_color_blendfactor = SDL_GPU_BLENDFACTOR_SRC_ALPHA;
    color.blend_state.dst_color_blendfactor = SDL_GPU_BLENDFACTOR_ONE_MINUS_SRC_ALPHA;
    color.blend_state.color_blend_op = SDL_GPU_BLENDOP_ADD;
    color.blend_state.src_alpha_blendfactor = SDL_GPU_BLENDFACTOR_ONE;
    color.blend_state.dst_alpha_blendfactor = SDL_GPU_BLENDFACTOR_ONE_MINUS_SRC_ALPHA;
    color.blend_state.alpha_blend_op = SDL_GPU_BLENDOP_ADD;
    info.depth_stencil_state.enable_depth_write = false;
}

/// A shader of the device's format, from the compiled ones.
inline SDL_GPUShader* make_shader(SDL_GPUDevice* device, SDL_GPUShaderStage stage,
                                  std::span<const std::uint8_t> spirv,
                                  std::span<const std::uint8_t> dxbc,
                                  std::span<const std::uint8_t> msl, std::uint32_t uniform_buffers,
                                  std::uint32_t samplers = 0U) {
    const SDL_GPUShaderFormat formats = SDL_GetGPUShaderFormats(device);
    SDL_GPUShaderCreateInfo info{};
    info.stage = stage;
    info.num_uniform_buffers = uniform_buffers;
    info.num_samplers = samplers;
    if ((formats & SDL_GPU_SHADERFORMAT_SPIRV) != 0U) {
        info.format = SDL_GPU_SHADERFORMAT_SPIRV;
        info.code = spirv.data();
        info.code_size = spirv.size();
        info.entrypoint = "main";
    } else if ((formats & SDL_GPU_SHADERFORMAT_DXBC) != 0U) {
        info.format = SDL_GPU_SHADERFORMAT_DXBC;
        info.code = dxbc.data();
        info.code_size = dxbc.size();
        info.entrypoint = "main";
    } else if ((formats & SDL_GPU_SHADERFORMAT_MSL) != 0U) {
        info.format = SDL_GPU_SHADERFORMAT_MSL;
        info.code = msl.data();
        info.code_size = msl.size() - 1U; // without the final zero
        info.entrypoint = "main0";
    } else {
        return nullptr;
    }
    return SDL_CreateGPUShader(device, &info);
}

} // namespace ge::platform::sdl
