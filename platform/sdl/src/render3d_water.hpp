#pragma once

// The water of the 3D drawing on the graphics card: drawn after what is solid and the sky, before
// what is sorted and seen through (particles), testing depths without writing them.

#include "ge/app/water.hpp"
#include "ge/core/height_field.hpp"
#include "ge/core/math3d.hpp"

#include <SDL3/SDL.h>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <span>
#include <string>
#include <vector>

namespace ge::platform::sdl {

/// What the waters of a frame share with the rest of it.
struct WaterFrame {
    Mat4 view_projection;
    Vec3 eye;
    float z_far = 500.0F;
    bool film = false; ///< The film image is asked for: colours are light, not screen colours.
    bool mirror_land = true;             ///< Whether the ground is mirrored in the water.
    std::span<const std::byte> scene;    ///< The scene as scene.hlsli reads it.
    SDL_GPUTextureSamplerBinding shadow; ///< The shadow maps.
};

/// The water on the graphics card: its pipeline, its grid, the maps of the grounds under it.
class WaterDrawer {
public:
    WaterDrawer() = default;
    /// Makes the pipeline for a target of these formats; false, with `error` filled, when it
    /// cannot be made. `release` frees what was made, also after a failure.
    bool create(SDL_GPUDevice* device, SDL_GPUTextureFormat color, SDL_GPUTextureFormat depth,
                SDL_GPUSampleCount samples, std::string& error);
    void release(SDL_GPUDevice* device);

    /// Sends the maps that `waters` need and the card does not have; before the drawing pass.
    /// The transfer buffers it adds to `transfers` are to be released once the frame is sent.
    bool upload(SDL_GPUDevice* device, SDL_GPUCommandBuffer* command,
                std::span<const app::WaterCommand> waters,
                std::vector<SDL_GPUTransferBuffer*>& transfers);
    /// Draws `waters`, the lowest first. It pushes the uniforms of both shaders and binds its own
    /// pipeline, buffers and samplers: whoever draws next binds theirs again.
    void draw(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass,
              std::span<const app::WaterCommand> waters, const WaterFrame& frame) const;

private:
    /// How deep the ground is under still water at one height.
    struct Map {
        std::shared_ptr<const HeightField> ground;
        float level = 0.0F;
        SDL_GPUTexture* texture = nullptr;
        bool used = false;
    };

    bool upload_grid(SDL_GPUDevice* device, SDL_GPUCopyPass* copy,
                     std::vector<SDL_GPUTransferBuffer*>& transfers);
    static SDL_GPUTexture* upload_map(SDL_GPUDevice* device, SDL_GPUCopyPass* copy,
                                      const HeightField* ground, float level,
                                      std::vector<SDL_GPUTransferBuffer*>& transfers);
    [[nodiscard]] const Map* map_of(const app::WaterCommand& water) const noexcept;

    SDL_GPUGraphicsPipeline* pipeline_ = nullptr;
    SDL_GPUSampler* sampler_ = nullptr;
    SDL_GPUBuffer* vertices_ = nullptr;
    SDL_GPUBuffer* indices_ = nullptr;
    std::uint32_t index_count_ = 0;
    SDL_GPUTexture* no_map_ = nullptr; ///< For water without a ground.
    std::vector<Map> maps_;
};

} // namespace ge::platform::sdl
