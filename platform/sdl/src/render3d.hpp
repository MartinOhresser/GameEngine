#pragma once

// The 3D drawing of the window backend (ADR 0016), used by SdlRenderer: the shapes of the
// frame, painted under its 2D world. Two ways: on the graphics card through SDL GPU (`Gpu3D`),
// or projected by the processor and drawn as coloured triangles by SDL_RenderGeometry
// (`paint_3d`), which works wherever SDL_Renderer does (WebAssembly, software rendering, tests).

#include "ge/app/render.hpp"
#include "ge/app/shadow_cascades.hpp"
#include "ge/app/tone.hpp"
#include "ge/core/math3d.hpp"

#include "render3d_water.hpp"

#include <SDL3/SDL.h>
#include <array>
#include <cstddef>
#include <cstdint>
#include <map>
#include <memory>
#include <span>
#include <string>
#include <utility>
#include <vector>

namespace ge::platform::sdl {

/// A corner of a triangle of a shape: where it is and which way its surface faces.
struct Vertex3 {
    Vec3 position;
    Vec3 normal;
};

/// A picture decoded into red, green, blue, alpha bytes, row after row from the top left.
struct Picture {
    int width = 0;
    int height = 0;
    std::vector<std::uint8_t> rgba;
};

/// A model of the game (ADR 0017) as the window backend keeps it: its data, its pictures
/// decoded, and the mean colour of each material (base colour times the mean of its texture),
/// which is all the drawing by the processor uses of a texture.
struct ModelAsset {
    std::shared_ptr<const app::ModelData> data;
    std::vector<Picture> pictures;
    std::vector<Vec3> mean_colors; ///< By material.
};

/// The models of the game by index (a slot without data was never loaded).
using ModelAssets = std::vector<ModelAsset>;

/// The triangles of a unit shape (see `app::Shape3D`), counter-clockwise seen from outside. The
/// flat faces of boxes and ramps are cut into `cuts` by `cuts` squares (lights shaded at the
/// corners only need them small); curved shapes are always cut finely.
[[nodiscard]] std::vector<Vertex3> unit_shape(app::Shape3D shape, int cuts = 1);

/// A colour 0xRRGGBBAA as red, green and blue from 0 to 1.
[[nodiscard]] Vec3 rgb_of(std::uint32_t color) noexcept;

/// A colour of the data (0xRRGGBBAA) as the world computes with it: an amount of light for the
/// film image (app::ScreenEffects::film), the screen colour itself without.
[[nodiscard]] Vec3 light_of(std::uint32_t color, bool film) noexcept;

/// The light of the sky looking along `direction`.
[[nodiscard]] Vec3 sky_color(const app::Scene3D& scene, Vec3 direction, bool film) noexcept;

/// The colour of a point `world` of a surface of colour `color` (red, green, blue from 0 to 1)
/// that faces `normal` there, seen from `eye`: lit by the scene when `lit`, glowing by `glow`,
/// fogged; what the shaders compute for each pixel.
[[nodiscard]] Vec3 shade(const app::Scene3D& scene, Vec3 color, Vec3 glow, bool lit, Vec3 world,
                         Vec3 normal, Vec3 eye, bool film) noexcept;

/// The same for a point of a basic shape.
[[nodiscard]] Vec3 shade(const app::Scene3D& scene, const app::MeshCommand& mesh, Vec3 world,
                         Vec3 normal, Vec3 eye, bool film) noexcept;

/// What a frame draws in 3D.
struct Frame3D {
    const std::vector<app::MeshCommand>* meshes = nullptr;
    const std::vector<app::ModelCommand>* models = nullptr;
    const ModelAssets* assets = nullptr;
    app::View3D view;
    app::Scene3D scene;
    app::ScreenEffects effects; ///< Its exposure, grade and glow (ADR 0018).
    int quality = 2;            ///< `app::setting::graphics_quality`.
    const std::vector<app::WaterCommand>* waters = nullptr;
    const std::vector<Mat4>* poses =
        nullptr; ///< Of the copies whose nodes move (ModelCommand::pose).
};

/// Paints the sky, the shapes and the models with SDL_RenderGeometry into the renderer's current
/// target, `width` by `height` pixels: each triangle lit at its corners, the farthest first.
/// Models have their materials' colours, their textures only as their mean colour.
void paint_3d(SDL_Renderer* renderer, const Frame3D& frame, float width, float height);

/// The size of a picture, in pixels.
struct Size {
    float width = 0.0F;
    float height = 0.0F;
};

struct Instance; // One copy of a model (render3d.cpp).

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

    /// Paints the sky, the shapes and the models into a picture `width` by `height` pixels and
    /// returns it (a texture of the renderer), or null when it could not.
    SDL_Texture* render(const Frame3D& frame, int width, int height);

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
    bool make_model_pipelines(std::string& error);
    bool make_defaults(std::string& error);
    /// Sends to the graphics card what this frame needs and does not have yet (the models it
    /// draws) and the places of their copies; false when it could not.
    bool upload(SDL_GPUCommandBuffer* command, const Frame3D& frame);
    /// The shadow maps (render3d_shadows.cpp): their pipelines, the atlas of the size the
    /// quality asks for, and the pass that draws the casters into it.
    bool make_shadow_pipelines(std::string& error);
    bool make_shadow_atlas(int resolution);
    void draw_shadows(SDL_GPUCommandBuffer* command, const Frame3D& frame,
                      const std::vector<app::ShadowCascade>& cascades);
    /// The finished picture (render3d_image.cpp): the glow out of the scene's light, then the
    /// film curve and the grade into the picture the renderer shows.
    bool make_image_pipelines(std::string& error);
    bool make_bloom_targets(int width, int height);
    void release_bloom_targets();
    void draw_bloom(SDL_GPUCommandBuffer* command, const app::ScreenEffects& effects);
    void draw_final(SDL_GPUCommandBuffer* command, const app::ScreenEffects& effects, float bloom);
    struct Shape {
        SDL_GPUBuffer* buffer = nullptr;
        std::uint32_t vertices = 0;
    };

    /// A model on the graphics card.
    struct GpuModel {
        SDL_GPUBuffer* vertices = nullptr;
        SDL_GPUBuffer* indices = nullptr;
        std::vector<SDL_GPUTexture*> textures; ///< By picture of the model.
        /// The data it was made from: a slot given another model is made again.
        std::shared_ptr<const app::ModelData> source;
    };

    /// The copies of one model this frame: where their places start in the instance buffer.
    struct Batch {
        int model = -1;
        std::uint32_t first = 0;
        std::uint32_t count = 0;
        bool in_view = false; ///< Held in view: drawn last, over the world.
        float fov = 0.0F;     ///< With in_view: its angle of view, 0 for the view's.
        std::uint64_t hidden = 0;
        bool shadow = true;
        bool blended = false; ///< Seen through: blended after what is solid.
        int node = -1;        ///< Above -1: the copies' nodes move, and it draws one of them.

        /// Whether `next` can be drawn in the same go.
        [[nodiscard]] bool joins(const Batch& next) const noexcept {
            return model == next.model && in_view == next.in_view && fov == next.fov &&
                   hidden == next.hidden && shadow == next.shadow && blended == next.blended &&
                   node == next.node;
        }
    };

    /// One thing seen through, in the order it is drawn: a shape, or else a batch of copies.
    struct Through {
        const app::MeshCommand* mesh = nullptr;
        std::size_t batch = 0;
        bool in_view = false;
    };

    /// The shapes and copies of a frame, in the order of their drawing (render3d.cpp): what is
    /// solid, then what is seen through, the farthest first; what is held in view after the world.
    void draw_meshes(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass, const Frame3D& frame,
                     const Mat4& view_projection) const;
    void draw_models(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass, const Frame3D& frame,
                     const Mat4& view_projection, Size size, bool in_view) const;
    void draw_blended(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass, const Frame3D& frame,
                      const Mat4& view_projection, Size size, bool in_view) const;
    void draw_waters(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass, const Frame3D& frame,
                     const Mat4& view_projection) const;
    void draw_batch(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass, const Frame3D& frame,
                    const Batch& batch, const Mat4& view_projection, float aspect) const;
    void draw_mesh(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass,
                   const app::MeshCommand& mesh, const Mat4& view_projection) const;
    void bind_shapes(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass,
                     SDL_GPUGraphicsPipeline* pipeline) const;

    /// The copies of a frame, model after model, and the batches that draw them.
    [[nodiscard]] std::vector<Instance> gather(const Frame3D& frame);
    /// Adds copies of one model drawn alike: in one batch (the last one when it `joins` it), or in
    /// one a node when their nodes move.
    void gather_alike(const Frame3D& frame, std::span<const app::ModelCommand* const> alike,
                      bool blended, bool joins, std::vector<Instance>& copies);
    /// Makes room on the GPU for `count` copies.
    [[nodiscard]] bool reserve_instances(std::size_t count);
    /// The casters of a cascade, seen from the sun (render3d_shadows.cpp).
    void draw_shape_shadows(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass,
                            const Frame3D& frame, const Mat4& light);
    void draw_model_shadows(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass,
                            const Mat4& light);
    /// The texture of a model's picture, white for none.
    [[nodiscard]] SDL_GPUTexture* texture_of(const GpuModel& model, int picture) const noexcept;

    void release_model(GpuModel& model);
    bool make_model(GpuModel& made, const ModelAsset& asset, SDL_GPUCopyPass* copy,
                    std::vector<SDL_GPUTransferBuffer*>& transfers);

    SDL_Renderer* renderer_ = nullptr;
    SDL_GPUDevice* device_ = nullptr;
    SDL_GPUGraphicsPipeline* mesh_pipeline_ = nullptr;
    SDL_GPUGraphicsPipeline* sky_pipeline_ = nullptr;
    SDL_GPUGraphicsPipeline* model_pipeline_ = nullptr;  ///< Front faces only.
    SDL_GPUGraphicsPipeline* model_two_sided_ = nullptr; ///< Both faces.
    SDL_GPUGraphicsPipeline* mesh_blended_ = nullptr;    ///< For what is seen through.
    SDL_GPUGraphicsPipeline* model_blended_ = nullptr;
    SDL_GPUGraphicsPipeline* model_blended_two_sided_ = nullptr;
    WaterDrawer water_;
    SDL_GPUSampler* sampler_ = nullptr;
    SDL_GPUTexture* white_ = nullptr; ///< What a material without a texture samples.
    std::map<app::Shape3D, Shape> shapes_;
    std::vector<GpuModel> models_; ///< By model index.
    std::vector<Batch> batches_;
    std::vector<Through> blended_;
    SDL_GPUBuffer* instances_ = nullptr;
    SDL_GPUTransferBuffer* instance_transfer_ = nullptr;
    std::uint32_t instance_capacity_ = 0;                   ///< In copies.
    std::vector<SDL_GPUTransferBuffer*> pending_transfers_; ///< Released once the frame is sent.
    SDL_GPUGraphicsPipeline* shadow_mesh_ = nullptr;
    SDL_GPUGraphicsPipeline* shadow_model_ = nullptr;
    SDL_GPUSampler* shadow_sampler_ = nullptr; ///< Compares depths, smoothly.
    SDL_GPUTexture* shadow_atlas_ = nullptr;   ///< The cascades, side by side.
    int shadow_resolution_ = 0;                ///< Of each cascade's map.
    SDL_GPUTextureFormat shadow_format_ = SDL_GPU_TEXTUREFORMAT_INVALID;
    SDL_GPUGraphicsPipeline* bloom_down_ = nullptr;
    SDL_GPUGraphicsPipeline* bloom_up_ = nullptr;
    SDL_GPUGraphicsPipeline* final_pipeline_ = nullptr;
    SDL_GPUSampler* clamp_sampler_ = nullptr; ///< For whole pictures.
    SDL_GPUTexture* black_ = nullptr;         ///< The glow of a picture without one.
    std::vector<SDL_GPUTexture*> bloom_;      ///< Smaller and smaller, from half the size.
    /// The frame as scene.hlsli reads it (`SceneUniforms`), for the models.
    std::array<float, 212> scene_{};
    bool film_ = false; ///< Whether this frame is the film image (`app::ScreenEffects::film`).
    SDL_GPUTextureFormat depth_format_ = SDL_GPU_TEXTUREFORMAT_INVALID;
    SDL_GPUSampleCount samples_ = SDL_GPU_SAMPLECOUNT_1;
    SDL_GPUTexture* color_ = nullptr;   ///< The light drawn, many samples a pixel.
    SDL_GPUTexture* light_ = nullptr;   ///< The light of the scene, one sample a pixel.
    SDL_GPUTexture* picture_ = nullptr; ///< The finished picture: what the renderer shows.
    SDL_GPUTexture* depth_ = nullptr;
    SDL_Texture* texture_ = nullptr; ///< `picture_` as a texture of the renderer.
    int width_ = 0;
    int height_ = 0;
    bool abandoned_ = false;
};

} // namespace ge::platform::sdl
