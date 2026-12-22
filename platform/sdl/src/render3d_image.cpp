// The finished picture (ADR 0018): the glow grown out of the scene's light, step by step, then
// the exposure, the film curve and the grade into the picture the renderer shows.
#include "../shaders/gen/bloom_down.frag.dxbc.h"
#include "../shaders/gen/bloom_down.frag.msl.h"
#include "../shaders/gen/bloom_down.frag.spv.h"
#include "../shaders/gen/bloom_up.frag.dxbc.h"
#include "../shaders/gen/bloom_up.frag.msl.h"
#include "../shaders/gen/bloom_up.frag.spv.h"
#include "../shaders/gen/final.frag.dxbc.h"
#include "../shaders/gen/final.frag.msl.h"
#include "../shaders/gen/final.frag.spv.h"
#include "../shaders/gen/sky.vert.dxbc.h"
#include "../shaders/gen/sky.vert.msl.h"
#include "../shaders/gen/sky.vert.spv.h"
#include "render3d.hpp"
#include "render3d_gpu.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <span>
#include <string>

namespace ge::platform::sdl {

namespace {

/// The most steps of the glow.
constexpr int bloom_levels = 6;

/// What final.frag.hlsl is told.
struct PictureUniforms {
    std::array<float, 4> tone{}; ///< Exposure, glow strength, saturation, contrast.
    std::array<float, 4> gain{}; ///< Each channel; w: 1 for the film image.
};

/// A pass over a whole texture, drawn by one triangle.
void cover(SDL_GPUCommandBuffer* command, SDL_GPUTexture* target, SDL_GPULoadOp load,
           SDL_GPUGraphicsPipeline* pipeline, std::span<const SDL_GPUTextureSamplerBinding> sources,
           const void* uniforms, std::uint32_t size) {
    SDL_GPUColorTargetInfo color{};
    color.texture = target;
    color.load_op = load;
    color.store_op = SDL_GPU_STOREOP_STORE;
    SDL_GPURenderPass* pass = SDL_BeginGPURenderPass(command, &color, 1U, nullptr);
    if (pass == nullptr) {
        return;
    }
    SDL_BindGPUGraphicsPipeline(pass, pipeline);
    SDL_BindGPUFragmentSamplers(pass, 0U, sources.data(),
                                static_cast<std::uint32_t>(sources.size()));
    SDL_PushGPUFragmentUniformData(command, 0U, uniforms, size);
    SDL_DrawGPUPrimitives(pass, 3U, 1U, 0U, 0U);
    SDL_EndGPURenderPass(pass);
}

} // namespace

bool Gpu3D::make_image_pipelines(std::string& error) {
    SDL_GPUSamplerCreateInfo sampler{};
    sampler.min_filter = SDL_GPU_FILTER_LINEAR;
    sampler.mag_filter = SDL_GPU_FILTER_LINEAR;
    sampler.address_mode_u = SDL_GPU_SAMPLERADDRESSMODE_CLAMP_TO_EDGE;
    sampler.address_mode_v = SDL_GPU_SAMPLERADDRESSMODE_CLAMP_TO_EDGE;
    sampler.address_mode_w = SDL_GPU_SAMPLERADDRESSMODE_CLAMP_TO_EDGE;
    clamp_sampler_ = SDL_CreateGPUSampler(device_, &sampler);

    SDL_GPUShader* vertex = make_shader(device_, SDL_GPU_SHADERSTAGE_VERTEX, shaders::sky_vert_spv,
                                        shaders::sky_vert_dxbc, shaders::sky_vert_msl, 0U);
    SDL_GPUShader* down =
        make_shader(device_, SDL_GPU_SHADERSTAGE_FRAGMENT, shaders::bloom_down_frag_spv,
                    shaders::bloom_down_frag_dxbc, shaders::bloom_down_frag_msl, 1U, 1U);
    SDL_GPUShader* up =
        make_shader(device_, SDL_GPU_SHADERSTAGE_FRAGMENT, shaders::bloom_up_frag_spv,
                    shaders::bloom_up_frag_dxbc, shaders::bloom_up_frag_msl, 1U, 1U);
    SDL_GPUShader* last =
        make_shader(device_, SDL_GPU_SHADERSTAGE_FRAGMENT, shaders::final_frag_spv,
                    shaders::final_frag_dxbc, shaders::final_frag_msl, 1U, 2U);
    if (vertex != nullptr && down != nullptr && up != nullptr && last != nullptr) {
        SDL_GPUColorTargetDescription color{};
        color.format = light_format;
        SDL_GPUGraphicsPipelineCreateInfo info{};
        info.vertex_shader = vertex;
        info.fragment_shader = down;
        info.primitive_type = SDL_GPU_PRIMITIVETYPE_TRIANGLELIST;
        info.rasterizer_state.cull_mode = SDL_GPU_CULLMODE_NONE;
        info.target_info.color_target_descriptions = &color;
        info.target_info.num_color_targets = 1U;
        bloom_down_ = SDL_CreateGPUGraphicsPipeline(device_, &info);
        info.fragment_shader = last;
        color.format = SDL_GPU_TEXTUREFORMAT_R8G8B8A8_UNORM;
        final_pipeline_ = SDL_CreateGPUGraphicsPipeline(device_, &info);
        // Each step of the glow is added to the one below it.
        color.format = light_format;
        color.blend_state.enable_blend = true;
        color.blend_state.src_color_blendfactor = SDL_GPU_BLENDFACTOR_ONE;
        color.blend_state.dst_color_blendfactor = SDL_GPU_BLENDFACTOR_ONE;
        color.blend_state.color_blend_op = SDL_GPU_BLENDOP_ADD;
        color.blend_state.src_alpha_blendfactor = SDL_GPU_BLENDFACTOR_ONE;
        color.blend_state.dst_alpha_blendfactor = SDL_GPU_BLENDFACTOR_ONE;
        color.blend_state.alpha_blend_op = SDL_GPU_BLENDOP_ADD;
        info.fragment_shader = up;
        bloom_up_ = SDL_CreateGPUGraphicsPipeline(device_, &info);
    }
    for (SDL_GPUShader* shader : {vertex, down, up, last}) {
        if (shader != nullptr) {
            SDL_ReleaseGPUShader(device_, shader);
        }
    }

    // The glow of a picture without one: a black pixel.
    SDL_GPUTextureCreateInfo texture{};
    texture.type = SDL_GPU_TEXTURETYPE_2D;
    texture.format = light_format;
    texture.usage = SDL_GPU_TEXTUREUSAGE_SAMPLER | SDL_GPU_TEXTUREUSAGE_COLOR_TARGET;
    texture.width = 1U;
    texture.height = 1U;
    texture.layer_count_or_depth = 1U;
    texture.num_levels = 1U;
    black_ = SDL_CreateGPUTexture(device_, &texture);
    SDL_GPUCommandBuffer* command = SDL_AcquireGPUCommandBuffer(device_);
    if (black_ != nullptr && command != nullptr) {
        SDL_GPUColorTargetInfo color{};
        color.texture = black_;
        color.load_op = SDL_GPU_LOADOP_CLEAR;
        color.store_op = SDL_GPU_STOREOP_STORE;
        SDL_GPURenderPass* pass = SDL_BeginGPURenderPass(command, &color, 1U, nullptr);
        if (pass != nullptr) {
            SDL_EndGPURenderPass(pass);
        }
        SDL_SubmitGPUCommandBuffer(command);
    } else if (command != nullptr) {
        SDL_CancelGPUCommandBuffer(command);
    }
    if (clamp_sampler_ == nullptr || black_ == nullptr || bloom_down_ == nullptr ||
        bloom_up_ == nullptr || final_pipeline_ == nullptr) {
        error = std::string("cannot make the picture pipelines: ") + SDL_GetError();
        return false;
    }
    return true;
}

bool Gpu3D::make_bloom_targets(int width, int height) {
    release_bloom_targets();
    SDL_GPUTextureCreateInfo info{};
    info.type = SDL_GPU_TEXTURETYPE_2D;
    info.format = light_format;
    info.usage = SDL_GPU_TEXTUREUSAGE_SAMPLER | SDL_GPU_TEXTUREUSAGE_COLOR_TARGET;
    info.layer_count_or_depth = 1U;
    info.num_levels = 1U;
    for (int level = 0; level < bloom_levels; level += 1) {
        const int w = width >> (level + 1);
        const int h = height >> (level + 1);
        if (level > 0 && std::min(w, h) < 4) {
            break;
        }
        info.width = static_cast<std::uint32_t>(std::max(w, 1));
        info.height = static_cast<std::uint32_t>(std::max(h, 1));
        SDL_GPUTexture* texture = SDL_CreateGPUTexture(device_, &info);
        if (texture == nullptr) {
            return false;
        }
        bloom_.push_back(texture);
    }
    return true;
}

void Gpu3D::release_bloom_targets() {
    for (SDL_GPUTexture* texture : bloom_) {
        SDL_ReleaseGPUTexture(device_, texture);
    }
    bloom_.clear();
}

void Gpu3D::draw_bloom(SDL_GPUCommandBuffer* command, const app::ScreenEffects& effects) {
    // One texel of level `level` in uv; level -1 is the scene itself.
    const auto texel = [this](int level) {
        return std::array<float, 2>{1.0F / static_cast<float>(std::max(width_ >> (level + 1), 1)),
                                    1.0F / static_cast<float>(std::max(height_ >> (level + 1), 1))};
    };
    const auto levels = static_cast<int>(bloom_.size());
    for (int i = 0; i < levels; i += 1) {
        const std::array<float, 2> step = texel(i - 1);
        const std::array<float, 4> told{step[0], step[1], effects.bloom_threshold,
                                        i == 0 ? 1.0F : 0.0F};
        const SDL_GPUTextureSamplerBinding source{
            i == 0 ? light_ : bloom_[static_cast<std::size_t>(i - 1)], clamp_sampler_};
        cover(command, bloom_[static_cast<std::size_t>(i)], SDL_GPU_LOADOP_DONT_CARE, bloom_down_,
              {&source, 1U}, told.data(), sizeof(told));
    }
    for (int i = levels - 2; i >= 0; i -= 1) {
        const std::array<float, 2> step = texel(i + 1);
        const std::array<float, 4> told{step[0], step[1], effects.bloom_radius, 0.0F};
        const SDL_GPUTextureSamplerBinding source{bloom_[static_cast<std::size_t>(i) + 1U],
                                                  clamp_sampler_};
        cover(command, bloom_[static_cast<std::size_t>(i)], SDL_GPU_LOADOP_LOAD, bloom_up_,
              {&source, 1U}, told.data(), sizeof(told));
    }
}

void Gpu3D::draw_final(SDL_GPUCommandBuffer* command, const app::ScreenEffects& effects,
                       float bloom) {
    // The steps add up to 1 + r + r² + …: divided out, so that the radius spreads, not brightens.
    float total = 0.0F;
    float part = 1.0F;
    for (std::size_t i = 0; i < bloom_.size(); i += 1U) {
        total += part;
        part *= effects.bloom_radius;
    }
    const bool glows = bloom > 0.0F && !bloom_.empty();
    const PictureUniforms told{
        {effects.exposure, glows ? bloom / total : 0.0F, effects.saturation, effects.contrast},
        four(effects.gain, effects.film ? 1.0F : 0.0F)};
    const std::array<SDL_GPUTextureSamplerBinding, 2> sources{
        {{light_, clamp_sampler_}, {glows ? bloom_.front() : black_, clamp_sampler_}}};
    cover(command, picture_, SDL_GPU_LOADOP_DONT_CARE, final_pipeline_, sources, &told,
          sizeof(told));
}

} // namespace ge::platform::sdl
