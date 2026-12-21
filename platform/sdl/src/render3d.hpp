#pragma once

// The 3D drawing of the window backend (ADR 0016), used by SdlRenderer: the shapes of the
// frame, painted under its 2D world. Two ways: on the graphics card through SDL GPU (`Gpu3D`),
// or projected by the processor and drawn as coloured triangles by SDL_RenderGeometry
// (`paint_3d`), which works wherever SDL_Renderer does (WebAssembly, software rendering, tests).

#include "ge/app/render.hpp"
#include "ge/core/math3d.hpp"

#include <SDL3/SDL.h>
#include <cstdint>
#include <map>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace ge::platform::sdl {

/// A corner of a triangle of a shape: where it is and which way its surface faces.
struct Vertex3 {
    Vec3 position;
    Vec3 normal;
};

/// The triangles of a unit shape (see `app::Shape3D`), counter-clockwise seen from outside. The
/// flat faces of boxes and ramps are cut into `cuts` by `cuts` squares (lights shaded at the
/// corners only need them small); curved shapes are always cut finely.
[[nodiscard]] std::vector<Vertex3> unit_shape(app::Shape3D shape, int cuts = 1);

/// A colour 0xRRGGBBAA as red, green and blue from 0 to 1.
[[nodiscard]] Vec3 rgb_of(std::uint32_t color) noexcept;

/// The colour of the sky looking along `direction`.
[[nodiscard]] Vec3 sky_color(const app::Scene3D& scene, Vec3 direction) noexcept;

/// The colour of a point `world` of a shape whose surface faces `normal` there, seen from `eye`:
/// lit by the scene, glowing, fogged; what the shaders compute for each pixel.
[[nodiscard]] Vec3 shade(const app::Scene3D& scene, const app::MeshCommand& mesh, Vec3 world,
                         Vec3 normal, Vec3 eye) noexcept;

/// Paints the sky and the shapes with SDL_RenderGeometry into the renderer's current target,
/// `width` by `height` pixels: each triangle lit at its corners, the farthest first.
void paint_3d(SDL_Renderer* renderer, const std::vector<app::MeshCommand>& meshes,
              const app::View3D& view, const app::Scene3D& scene, float width, float height);

/// The 3D drawing on the graphics card, on the GPU device of a GPU renderer: it paints the frame
/// into a picture of the renderer (`render`), drawn under the 2D world.
class Gpu3D {
public:
    /// Null, with `error` filled, when the renderer has no GPU device or the shaders cannot be
    /// made for it.
    [[nodiscard]] static std::unique_ptr<Gpu3D> create(SDL_Renderer* renderer, std::string& error);

    ~Gpu3D();
    Gpu3D(const Gpu3D&) = delete;
    Gpu3D& operator=(const Gpu3D&) = delete;
    Gpu3D(Gpu3D&&) = delete;
    Gpu3D& operator=(Gpu3D&&) = delete;

    /// Paints the sky and the shapes into a picture `width` by `height` pixels and returns it
    /// (a texture of the renderer), or null when it could not.
    SDL_Texture* render(const std::vector<app::MeshCommand>& meshes, const app::View3D& view,
                        const app::Scene3D& scene, int width, int height);

    /// Forgets the GPU objects without releasing them: their device is already gone.
    void abandon() noexcept { abandoned_ = true; }

    /// The GPU API under it ("direct3d12", "vulkan", "metal").
    [[nodiscard]] std::string driver() const;

private:
    Gpu3D() = default;
    bool make_pipelines(std::string& error);
    bool upload_shapes(std::string& error);
    bool make_targets(int width, int height);
    void release_targets();

    struct Shape {
        SDL_GPUBuffer* buffer = nullptr;
        std::uint32_t vertices = 0;
    };

    SDL_Renderer* renderer_ = nullptr;
    SDL_GPUDevice* device_ = nullptr;
    SDL_GPUGraphicsPipeline* mesh_pipeline_ = nullptr;
    SDL_GPUGraphicsPipeline* sky_pipeline_ = nullptr;
    std::map<app::Shape3D, Shape> shapes_;
    SDL_GPUTextureFormat depth_format_ = SDL_GPU_TEXTUREFORMAT_INVALID;
    SDL_GPUSampleCount samples_ = SDL_GPU_SAMPLECOUNT_1;
    SDL_GPUTexture* color_ = nullptr;   ///< What is drawn, many samples a pixel.
    SDL_GPUTexture* picture_ = nullptr; ///< One sample a pixel: what the renderer shows.
    SDL_GPUTexture* depth_ = nullptr;
    SDL_Texture* texture_ = nullptr; ///< `picture_` as a texture of the renderer.
    int width_ = 0;
    int height_ = 0;
    bool abandoned_ = false;
};

} // namespace ge::platform::sdl
