#pragma once

#include "ge/app/model.hpp"
#include "ge/app/water.hpp"
#include "ge/core/hash.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/core/state.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <map>
#include <memory>
#include <numbers>
#include <optional>
#include <span>
#include <string>
#include <utility>
#include <vector>

namespace ge::app {

/// How a drawing is mixed with what is already on the screen.
enum class Blend : std::uint8_t {
    Alpha,    ///< Covers it, as much as its transparency says (the usual).
    Add,      ///< Adds its light: glows, sparks, rays; black adds nothing.
    Multiply, ///< Darkens it by its colour: shadows, tints; white changes nothing.
};

/// What a game asks the screen to show. The direction of the dependency is the
/// point: game logic decides what exists, a separate system turns that into
/// draw commands, and a `Renderer` is the only thing that knows what a screen
/// is. Positions and sizes are in world units, seen through the camera.
struct DrawCommand {
    /// What is drawn: "square" (a flat square), "rect" (a flat rectangle, `width` by `height`),
    /// "circle" (`size` is its radius), "line" (from x, y to `x2`, `y2`), "glow" (a soft disc of
    /// radius `size`, bright in the middle and fading to nothing at its edge: a halo, a light) or
    /// "sprite" (a cell of an atlas). Flat shapes are filled when `thickness` is 0 and drawn as an
    /// outline of that thickness otherwise (a line is always `thickness` thick, at least one
    /// pixel).
    std::string what;
    float x = 0.0F; ///< Centre, in world units.
    float y = 0.0F;
    float size = 0.0F;                 ///< Side of a square; 0 when the thing has its own size.
    std::uint32_t color = 0xFFFFFFFFU; ///< 0xRRGGBBAA; tints a sprite.
    /// Sprites: the atlas (its index in the game's list) and the cell of it.
    int atlas = -1;
    std::uint32_t frame = 0;
    /// Sprites: size in world units; 0 means the size of one cell.
    float width = 0.0F;
    float height = 0.0F;
    bool flip_x = false;
    /// The position and size are pixels of the window and the camera does not
    /// apply: for the interface, which stays put while the world scrolls.
    bool screen = false;
    /// Placed in the world, but drawn after the screen effects with the interface: never
    /// blurred nor darkened by them.
    bool over_effects = false;
    /// Lines: the end point, in world units.
    float x2 = 0.0F;
    float y2 = 0.0F;
    /// How much bigger than its size it is drawn, around its centre (1: as it is). A sprite
    /// of size 0 is drawn at its cell's size times this.
    float scale = 1.0F;
    /// Outline or line thickness, in world units; 0 fills a shape.
    float thickness = 0.0F;
    /// Sprites: turned by this many degrees around their centre, clockwise on the screen.
    float angle = 0.0F;
    /// Sprites: bent sideways, their bottom edge in place and their top edge moved this many world
    /// units to the right (left when negative), the shift growing with the square of the height
    /// above the bottom (a plant in the wind). 0: straight.
    float bend = 0.0F;
    /// Sprites: how they mix with what is under them.
    Blend blend = Blend::Alpha;
    /// How much of the camera's movement applies, per axis: 1 moves with the world, 0.5 moves
    /// half as much (a far plane of a parallax background), 0 stays put on the screen. The zoom
    /// applies the same to all. No effect without a camera or on `screen` drawings.
    float parallax_x = 1.0F;
    float parallax_y = 1.0F;
    /// The zoom it is drawn at: 0 (the default) is the camera's; above 0, this one whatever the
    /// camera's, so that it keeps its size and its place on the screen as the camera zooms (a sky
    /// of stars infinitely far: going back shows more of the world, never less of the sky). The
    /// view still turns it.
    float zoom = 0.0F;
    /// Sprites: drawn again side by side, every `width`, across the whole width of the view, so
    /// one picture makes an endless band (a sky, a row of hills, a ground).
    bool repeat_x = false;
    /// With lighting on (`Renderer::set_lighting`): darkened by the light map, so that it shows
    /// only as much as the lights around it allow. Off, it keeps its own colours (a sky, a far
    /// plane painted with its own light, a glow). `screen` drawings are never lit.
    bool lit = true;
    /// Not drawn in the world but added to the light map: it lights the `lit` drawings under it
    /// (a lamp, a shaft of sunlight). Ignored without lighting.
    bool light = false;
    /// Drawn after everything else of the frame, texts included: a curtain that falls on the
    /// screen between two scenes.
    bool over_all = false;

    friend bool operator==(const DrawCommand&, const DrawCommand&) = default;
};

/// The light of a frame. Off (the default), every drawing keeps its own colours. On, the frame
/// has a light map: the `ambient` colour everywhere (what the dark looks like), plus every
/// `light` drawing added on top; the `lit` drawings are multiplied by it.
struct Lighting {
    bool on = false;
    std::uint32_t ambient = 0xFFFFFFFFU; ///< 0xRRGGBBAA; the alpha is not used.

    friend bool operator==(const Lighting&, const Lighting&) = default;
};

/// Effects on the whole picture of the world, applied after it is drawn and before the
/// interface (`screen` drawings), which they never touch. The defaults change nothing.
struct ScreenEffects {
    /// Bright parts glow softly over what is around them (0: none, 1: strong).
    float bloom = 0.0F;
    /// The edges and corners of the picture darken (0: none, 1: black corners).
    float vignette = 0.0F;
    /// How far from the middle the darkening starts, as a share of the half diagonal.
    /// Below 0 it reaches the middle too (-4 covers almost the whole picture).
    float vignette_size = 0.6F;
    /// The colour of the vignette (0xRRGGBBAA): black darkens the edges, white whitens them.
    std::uint32_t vignette_color = 0x000000FFU;
    /// A second vignette laid over the first, the same way (0: none, 1: strong): edges that
    /// light up while the first darkens them, or the other way round.
    float edge_glow = 0.0F;
    float edge_glow_size = 0.6F;
    std::uint32_t edge_glow_color = 0xFFFFFFFFU;
    /// A fine moving grain, as on film (0: none, 1: strong).
    float grain = 0.0F;
    /// Every colour is multiplied by this one (0xRRGGBBAA; white changes nothing): a cold night,
    /// a warm evening.
    std::uint32_t tint = 0xFFFFFFFFU;
    /// This colour is added everywhere (0xRRGGBBAA; black changes nothing): shadows lifted
    /// towards a colour.
    std::uint32_t lift = 0x000000FFU;
    /// Black bars at the top and bottom, as in a film: the share of the height they cover
    /// together (0 to 1).
    float letterbox = 0.0F;
    /// Shafts of light out of the bright parts, away from a point of the screen (0: none, 1:
    /// strong). The point is a share of the width and height; the length a share of the screen.
    float rays = 0.0F;
    float rays_x = 0.5F;
    float rays_y = 0.35F;
    float rays_length = 0.3F;
    /// The whole picture softened (0: sharp, 1: a few soft blots): what is behind a pause menu.
    float blur = 0.0F;
    // The 3D world's picture (ADR 0018); the rest of the picture is left as it is.
    /// The film image: the light of the 3D world adds up in linear and in high range, comes to
    /// the screen through the ACES film curve and glows where it passes white. Off: its colours
    /// are those of the data, multiplied and added as they are, cut at white.
    bool film = false;
    /// The light of the 3D world is scaled by this (before the film curve; 1: as it is).
    float exposure = 1.0F;
    float saturation = 1.0F;     ///< 0: grey; 1: as it is.
    float contrast = 1.0F;       ///< Around the middle grey; 1: as it is.
    Vec3 gain{1.0F, 1.0F, 1.0F}; ///< Multiplies each channel: a warm evening.
    /// With `film`, the bloom of the 3D world grows out of what is brighter than this (1: the
    /// screen's white).
    float bloom_threshold = 0.9F;
    float bloom_radius = 0.55F; ///< How wide its glow spreads (0 to 1).

    /// Whether any effect of the whole picture is asked for.
    [[nodiscard]] bool any() const noexcept {
        return bloom > 0.0F || vignette > 0.0F || edge_glow > 0.0F || grain > 0.0F ||
               (tint | 0xFFU) != 0xFFFFFFFFU || (lift & 0xFFFFFF00U) != 0U || letterbox > 0.0F ||
               rays > 0.0F || blur > 0.0F;
    }

    friend bool operator==(const ScreenEffects&, const ScreenEffects&) = default;
};

/// A picture cut into equal cells, as a renderer was told about it.
struct AtlasInfo {
    std::string image; ///< Path of the image file.
    int cell_width = 0;
    int cell_height = 0;
    /// Smoothed when enlarged, shrunk or turned (painted pictures). Without it each pixel stays a
    /// sharp square (pixel art).
    bool smooth = false;

    friend bool operator==(const AtlasInfo&, const AtlasInfo&) = default;
};

/// Named points of the cells of the game's atlases (a hand, the mouth of a gun, a foot), read
/// from the atlas files: for each atlas, for each name of the game's "point" list, one point a
/// cell, in pixels from the middle of the cell (x to the right, y down). A resource of the world,
/// made from the game's files: what follows a point of a picture reads it.
struct AtlasPoints {
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    struct Atlas {
        int cell_width = 0;
        int cell_height = 0;
        std::vector<std::vector<std::pair<float, float>>> points; ///< [point][cell]
    };
    std::vector<Atlas> atlases;

    /// The point of a cell of an atlas, or null when the atlas does not give it.
    [[nodiscard]] const std::pair<float, float>* at(std::size_t atlas, std::size_t point,
                                                    std::size_t cell) const noexcept {
        if (atlas >= atlases.size() || point >= atlases[atlas].points.size() ||
            cell >= atlases[atlas].points[point].size()) {
            return nullptr;
        }
        return &atlases[atlas].points[point][cell];
    }

    /// Data of the game's files, the same on every run: not part of the fingerprint.
    void hash(Hasher& /*hasher*/) const noexcept {}
};

/// Where the view is looking: the world point at the centre of the screen, and
/// how much it is enlarged. Without a camera, one world unit is one pixel and
/// the world's origin is the top left corner of the screen.
struct CameraView {
    static constexpr AfterLoad after_load = AfterLoad::Remade;

    float x = 0.0F;
    float y = 0.0F;
    float zoom = 1.0F;
    /// How much the view is turned, in degrees, clockwise: what is turned this much (a
    /// transform2d.Rotation of the same angle) looks upright on the screen.
    float angle = 0.0F;

    /// A gap in the world, from the camera's point (dx, dy), as pixels on the screen from its
    /// middle: enlarged by the zoom and turned back by the angle.
    void world_to_screen(float& dx, float& dy) const noexcept {
        turn(dx, dy, -angle);
        dx *= zoom;
        dy *= zoom;
    }

    /// The other way: pixels from the middle of the screen as a gap in the world.
    void screen_to_world(float& dx, float& dy) const noexcept {
        const float scale = zoom > 0.0F ? zoom : 1.0F;
        dx /= scale;
        dy /= scale;
        turn(dx, dy, angle);
    }

    /// (dx, dy) turned by degrees, clockwise on the screen (y grows downwards).
    static void turn(float& dx, float& dy, float degrees) noexcept {
        if (degrees == 0.0F) {
            return;
        }
        const double radians = static_cast<double>(degrees) * std::numbers::pi / 180.0;
        const auto c = static_cast<float>(math::cos(radians));
        const auto s = static_cast<float>(math::sin(radians));
        const float x = (dx * c) - (dy * s);
        dy = (dx * s) + (dy * c);
        dx = x;
    }

    /// Also a resource of the world, kept by the camera (module camera2d): where the view was last
    /// drawn, for what draws only what can be seen. Presentation: not part of the fingerprint.
    void hash(Hasher& /*hasher*/) const noexcept {}

    friend bool operator==(const CameraView&, const CameraView&) = default;
};

/// The basic shapes of the 3D drawing (ADR 0016), each one unit across, centred on the origin
/// before the placement of its `MeshCommand` stretches, turns and moves it.
enum class Shape3D : std::uint8_t {
    Box,      ///< A cube from -0.5 to 0.5 on each axis.
    Sphere,   ///< A ball of diameter 1.
    Cylinder, ///< Upright (along Y), diameter 1, from y -0.5 to 0.5.
    Cone,     ///< Upright, its round base at y -0.5, its tip at y 0.5.
    Ramp,     ///< A wedge: the cube's bottom and back (-Z) faces, its top sloping from the back
              ///< edge (y 0.5) down to the front one (y -0.5).
};

/// A shape drawn in 3D.
struct MeshCommand {
    Shape3D shape = Shape3D::Box;
    /// Where the unit shape goes in the world: scaled, turned and moved (column-major).
    Mat4 model;
    /// 0xRRGGBBAA; the alpha is its opacity: below 255 the shape is blended after what is solid,
    /// seen through (smoke, a force field).
    std::uint32_t color = 0xFFFFFFFFU;
    /// Light the shape gives off whatever lights it (0xRRGGBBAA, the alpha unused; black: none):
    /// an ember, a lamp, a ball of light.
    std::uint32_t glow = 0x000000FFU;
    /// Lit by the sun, the sky and the lights. Off, it shows its colour as it is (still fogged).
    bool lit = true;
    /// Whether it casts the sun's shadow (ADR 0018).
    bool shadow = true;

    friend bool operator==(const MeshCommand&, const MeshCommand&) = default;
};

/// A copy of a model drawn in 3D (ADR 0017). Many copies of one model are drawn together, in
/// one go on the graphics card.
struct ModelCommand {
    int model = -1; ///< Its index in the game's "models", as given to `Renderer::load_model`.
    /// Where the model goes in the world: scaled, turned and moved (column-major).
    Mat4 transform;
    /// Multiplies the colours of the model (0xRRGGBBAA, the alpha unused): white changes nothing.
    std::uint32_t tint = 0xFFFFFFFFU;
    /// Held in view (a tool in the hand of a first-person view): drawn after the world and over
    /// it, never behind a wall it would go into, seen through its own angle of view.
    bool in_view = false;
    /// With in_view: the angle of view it is seen through, in degrees; 0 is the view's own.
    float view_fov = 0.0F;
    /// The parts not drawn: bit `i` hides what the game's "model_part" name `i` marks.
    std::uint64_t hidden = 0;
    /// Below 1 the copy is blended after what is solid, the farthest first, hiding nothing behind
    /// it for the depth test (soft smoke, a ghost); at 0 it is not drawn.
    float opacity = 1.0F;
    /// Light the copy gives off, its tint times this, whatever lights it; above 1 it blooms (an
    /// ember, a firefly).
    float glow = 0.0F;
    /// Whether it casts the sun's shadow (ADR 0018): false for a particle.
    bool shadow = true;
    /// Where its nodes are moved (ADR 0023): the first of its matrices among those given to
    /// `Renderer::draw_posed_model` this frame, one a node of the model; -1: as the file places
    /// them. Filled by the renderer.
    int pose = -1;

    friend bool operator==(const ModelCommand&, const ModelCommand&) = default;
};

/// Where the 3D view looks from and how.
struct View3D {
    static constexpr AfterLoad after_load = AfterLoad::Remade;

    Vec3 eye{0.0F, 0.0F, 10.0F};
    Vec3 target{};
    Vec3 up{0.0F, 1.0F, 0.0F};
    float fov_y = 60.0F; ///< Degrees, from the bottom of the screen to its top.
    float z_near = 0.1F;
    float z_far = 500.0F;
    /// Above 0: no perspective, and this many world units from the bottom to the top.
    float ortho_height = 0.0F;

    /// The world as this view sees it, then on a screen `aspect` (width / height) wide: clip
    /// space, with depth from 0 to 1.
    [[nodiscard]] Mat4 view_projection(float aspect) const noexcept {
        const float safe_near = z_near > 0.0F ? z_near : 0.1F;
        const float safe_far = z_far > safe_near ? z_far : safe_near + 1.0F;
        const Mat4 projection = ortho_height > 0.0F
                                    ? Mat4::orthographic(ortho_height, aspect, safe_near, safe_far)
                                    : Mat4::perspective(radians(std::clamp(fov_y, 1.0F, 170.0F)),
                                                        aspect, safe_near, safe_far);
        return projection * Mat4::look_at(eye, target, up);
    }

    /// What is held in view (`ModelCommand::in_view`) as this view sees it: from the same eye,
    /// always in perspective, through `fov` degrees (0: fov_y), with near things kept (from
    /// `in_view_near` to `in_view_far`).
    [[nodiscard]] Mat4 in_view_projection(float aspect, float fov) const noexcept {
        float angle = ortho_height > 0.0F ? 60.0F : fov_y;
        if (fov > 0.0F) {
            angle = fov;
        }
        return Mat4::perspective(radians(std::clamp(angle, 1.0F, 170.0F)), aspect, in_view_near,
                                 in_view_far) *
               Mat4::look_at(eye, target, up);
    }

    /// From the eye to the world: x to the right of the view, y up, -z where it looks.
    [[nodiscard]] Mat4 eye_to_world() const noexcept {
        return inverse(Mat4::look_at(eye, target, up));
    }

    static constexpr float in_view_near = 0.01F;
    static constexpr float in_view_far = 100.0F;

    /// Also a resource of the world, kept by the camera (module camera3d): where the view was
    /// last drawn from. Presentation: not part of the fingerprint.
    void hash(Hasher& /*hasher*/) const noexcept {}

    friend bool operator==(const View3D&, const View3D&) = default;
};

/// A light at a point of the 3D world, fading to nothing at `radius`.
struct PointLight3D {
    Vec3 position;
    std::uint32_t color = 0xFFFFFFFFU; ///< 0xRRGGBBAA; the alpha is not used.
    float radius = 5.0F;
    float intensity = 1.0F;

    friend bool operator==(const PointLight3D&, const PointLight3D&) = default;
};

/// The sky, the light and the air of the 3D world of a frame. Colours are 0xRRGGBBAA, their
/// alpha unused. A frame with no call has these defaults: a clear day sky, a white sun from
/// above and a neutral grey ambient light.
struct Scene3D {
    std::uint32_t sky_top = 0x4F86C6FFU;     ///< The sky straight up.
    std::uint32_t sky_horizon = 0xBFD5E6FFU; ///< The sky at the horizon.
    std::uint32_t sky_bottom = 0xBFD5E6FFU;  ///< The sky straight down (under floating ground).
    /// The direction the sunlight travels (towards the ground: its y below 0).
    Vec3 sun_direction{-0.3F, -1.0F, -0.4F};
    std::uint32_t sun_color = 0xFFFFFFFFU;
    float sun_intensity = 0.8F;
    std::uint32_t ambient_sky = 0x6E7682FFU;    ///< Light on what faces up.
    std::uint32_t ambient_ground = 0x4A4641FFU; ///< Light on what faces down.
    /// Fog: what is `fog_end` away from the eye or more is all `fog_color`, what is nearer than
    /// `fog_start` has none. No fog when `fog_end` is not above `fog_start`.
    std::uint32_t fog_color = 0xBFD5E6FFU;
    float fog_start = 0.0F;
    float fog_end = 0.0F;
    /// The fog takes the colour of the sky behind what it covers rather than `fog_color`: far
    /// things fade into the sky, whichever way they are seen.
    bool fog_sky = false;
    /// A light along the outline of lit shapes, of the sky's horizon colour (0: none, 1: strong):
    /// it detaches dark silhouettes from a misty background.
    float rim = 0.0F;
    /// How bright the sun's disc and its glow show in the sky (0: none, 1: a low sun).
    float sun_disc = 0.0F;
    /// Clouds in the sky (ADR 0018), drawn by the graphics card: how much of it they cover (0:
    /// none, 1: all), their colour, their size (1 as they come) and how far they have drifted.
    float clouds = 0.0F;
    std::uint32_t cloud_color = 0xFFF0E8FFU;
    float cloud_scale = 1.0F;
    float cloud_drift = 0.0F;
    /// The sun's shadows (ADR 0018), drawn by the graphics card, out to `shadow_distance` from
    /// the eye, their edges as soft as `shadow_softness` (0 to 4, 1 as it comes).
    bool shadows = false;
    float shadow_distance = 150.0F;
    float shadow_softness = 1.0F;
    /// At most `max_lights` are used, the first ones.
    std::vector<PointLight3D> lights;
    static constexpr std::size_t max_lights = 8;

    friend bool operator==(const Scene3D&, const Scene3D&) = default;
};

/// Where draw commands go. A window backend draws them; the two below let a
/// game run with no screen at all.
class Renderer {
public:
    Renderer() = default;
    Renderer(const Renderer&) = delete;
    Renderer& operator=(const Renderer&) = delete;
    Renderer(Renderer&&) = delete;
    Renderer& operator=(Renderer&&) = delete;
    virtual ~Renderer() = default;

    virtual void draw(const DrawCommand& command) = 0;
    /// Called once per frame, after the frame's commands.
    virtual void end_frame() = 0;
    /// Called instead of `end_frame` for a frame that must not be shown (a scene that has not
    /// run its first ticks): forgets its commands, and what was last shown stays.
    virtual void drop_frame() {}

    /// Tells the renderer about the picture of atlas number `index` so that
    /// sprites can use it. Returns false, with `error` filled, if it cannot be
    /// loaded. A renderer with no screen has nothing to load and says yes.
    virtual bool load_atlas(int /*index*/, const AtlasInfo& /*atlas*/, std::string& /*error*/) {
        return true;
    }

    /// The atlas index of the first picture made while the game runs (`set_image`): far above
    /// the game's own atlases, which are numbered from 0.
    static constexpr int first_made_image = 1 << 24;

    /// Whether this renderer shows pictures made while the game runs. A module that makes them
    /// (a terrain that is dug, a map that is explored) skips the work when it does not.
    [[nodiscard]] virtual bool makes_images() const noexcept { return false; }

    /// Makes, or replaces, the picture of atlas number `index` (from `first_made_image`) out of
    /// `pixels`: width by height colours 0xRRGGBBAA, row after row from the top left. One cell
    /// covers the whole picture; `smooth` as for an atlas. Returns false if it cannot.
    virtual bool set_image(int /*index*/, int /*width*/, int /*height*/,
                           const std::vector<std::uint32_t>& /*pixels*/, bool /*smooth*/) {
        return true;
    }

    /// Replaces a part of a picture made by `set_image`: width by height pixels from (x, y) of
    /// it, `pixels` row after row (a big picture of which little changed). Returns false if it
    /// cannot: then it is set whole.
    virtual bool update_image(int /*index*/, int /*x*/, int /*y*/, int /*width*/, int /*height*/,
                              const std::vector<std::uint32_t>& /*pixels*/) {
        return false;
    }

    /// Forgets a picture made by `set_image`.
    virtual void drop_image(int /*index*/) {}

    /// Sets the camera for the commands of this frame. A frame with no call has
    /// no camera.
    virtual void set_camera(const CameraView& /*camera*/) {}

    /// Sets the light of this frame. A frame with no call has no lighting.
    virtual void set_lighting(const Lighting& /*lighting*/) {}

    /// Sets the screen effects of this frame. A frame with no call has none.
    virtual void set_effects(const ScreenEffects& /*effects*/) {}

    /// Draws a shape in 3D this frame (ADR 0016). The 3D world is painted first, under every
    /// drawing of the 2D world; a renderer without 3D ignores it.
    virtual void draw_mesh(const MeshCommand& /*mesh*/) {}

    /// Tells the renderer about the model number `index` (its place in the game's "models"), so
    /// that `draw_model` can draw it. Returns false, with `error` filled, if it cannot use it. A
    /// renderer with no screen has nothing to prepare and says yes.
    virtual bool load_model(int /*index*/, const std::shared_ptr<const ModelData>& /*model*/,
                            std::string& /*error*/) {
        return true;
    }

    /// Draws a copy of a model in 3D this frame (ADR 0017), with the shapes of `draw_mesh`.
    virtual void draw_model(const ModelCommand& /*model*/) {}
    /// Water on the 3D world of this frame, drawn after what is solid (ADR 0018).
    virtual void draw_water(const WaterCommand& /*water*/) {}

    /// The same with its nodes moved: `pose` has a matrix a node of the model, in the model's own
    /// space (`app::add_pose`). A renderer that cannot move them draws the model as its file
    /// places it.
    virtual void draw_posed_model(const ModelCommand& model, std::span<const Mat4> /*pose*/) {
        draw_model(model);
    }

    /// Sets the 3D view of this frame. A frame with no call keeps the default `View3D`.
    virtual void set_view3d(const View3D& /*view*/) {}

    /// Sets the sky, light and fog of the 3D world of this frame. A frame with no call has the
    /// default `Scene3D`.
    virtual void set_scene3d(const Scene3D& /*scene*/) {}
};

/// Draws nothing. The default: a game with no window still runs.
class NullRenderer final : public Renderer {
public:
    void draw(const DrawCommand& /*command*/) override {}
    void end_frame() override {}
};

/// Draws nothing but remembers every command, so a test can check what the
/// game asked for ("a ship was drawn at 100, 300") without a screen.
class RecordingRenderer final : public Renderer {
public:
    void draw(const DrawCommand& command) override { commands_.push_back(command); }
    void end_frame() override {
        ++frames_;
        kept_ = drawn();
    }
    /// Takes back what was drawn since the last frame: `commands` and the other lists hold what
    /// was shown.
    void drop_frame() override {
        commands_.resize(kept_.commands);
        meshes_.resize(kept_.meshes);
        model_draws_.resize(kept_.model_draws);
        water_draws_.resize(kept_.water_draws);
        poses_.resize(kept_.poses);
    }
    bool load_atlas(int index, const AtlasInfo& atlas, std::string& /*error*/) override {
        if (static_cast<std::size_t>(index) >= atlases_.size()) {
            atlases_.resize(static_cast<std::size_t>(index) + 1U);
        }
        atlases_[static_cast<std::size_t>(index)] = atlas;
        return true;
    }
    void set_camera(const CameraView& camera) override { camera_ = camera; }
    void set_lighting(const Lighting& lighting) override { lighting_ = lighting; }
    void set_effects(const ScreenEffects& effects) override { effects_ = effects; }
    void draw_mesh(const MeshCommand& mesh) override { meshes_.push_back(mesh); }
    bool load_model(int index, const std::shared_ptr<const ModelData>& model,
                    std::string& /*error*/) override {
        models_[index] = model;
        return true;
    }
    void draw_model(const ModelCommand& model) override { model_draws_.push_back(model); }
    void draw_water(const WaterCommand& water) override { water_draws_.push_back(water); }
    void draw_posed_model(const ModelCommand& model, std::span<const Mat4> pose) override {
        model_draws_.push_back(model);
        model_draws_.back().pose = static_cast<int>(poses_.size());
        poses_.insert(poses_.end(), pose.begin(), pose.end());
    }
    void set_view3d(const View3D& view) override { view3d_ = view; }
    void set_scene3d(const Scene3D& scene) override { scene3d_ = scene; }
    [[nodiscard]] bool makes_images() const noexcept override { return true; }
    bool set_image(int index, int width, int height, const std::vector<std::uint32_t>& pixels,
                   bool /*smooth*/) override {
        images_[index] = MadeImage{width, height, pixels};
        image_updates_ += 1U;
        return true;
    }
    bool update_image(int index, int x, int y, int width, int height,
                      const std::vector<std::uint32_t>& pixels) override {
        const auto found = images_.find(index);
        if (found == images_.end() || x < 0 || y < 0 || width <= 0 || height <= 0 ||
            x + width > found->second.width || y + height > found->second.height ||
            pixels.size() < static_cast<std::size_t>(width) * static_cast<std::size_t>(height)) {
            return false;
        }
        for (int row = 0; row < height; row += 1) {
            std::copy_n(pixels.begin() +
                            (static_cast<std::ptrdiff_t>(row) * static_cast<std::ptrdiff_t>(width)),
                        width,
                        found->second.pixels.begin() +
                            (static_cast<std::ptrdiff_t>(y + row) *
                             static_cast<std::ptrdiff_t>(found->second.width)) +
                            static_cast<std::ptrdiff_t>(x));
        }
        image_parts_ += 1U;
        return true;
    }
    void drop_image(int index) override { images_.erase(index); }

    /// A picture made by `set_image`.
    struct MadeImage {
        int width = 0;
        int height = 0;
        std::vector<std::uint32_t> pixels;
    };
    /// The pictures made while the game runs, by index, and how many times one was set.
    [[nodiscard]] const std::map<int, MadeImage>& images() const noexcept { return images_; }
    [[nodiscard]] std::size_t image_updates() const noexcept { return image_updates_; }
    /// How many times a part of a picture was replaced (`update_image`).
    [[nodiscard]] std::size_t image_parts() const noexcept { return image_parts_; }

    [[nodiscard]] const std::vector<DrawCommand>& commands() const noexcept { return commands_; }
    [[nodiscard]] std::size_t frames() const noexcept { return frames_; }
    [[nodiscard]] const std::vector<AtlasInfo>& atlases() const noexcept { return atlases_; }
    /// The last camera set, or nothing if none was.
    [[nodiscard]] const std::optional<CameraView>& camera() const noexcept { return camera_; }
    /// The last lighting set, or nothing if none was.
    [[nodiscard]] const std::optional<Lighting>& lighting() const noexcept { return lighting_; }
    /// The last screen effects set, or nothing if none were.
    [[nodiscard]] const std::optional<ScreenEffects>& effects() const noexcept { return effects_; }
    /// The 3D shapes drawn, in order.
    [[nodiscard]] const std::vector<MeshCommand>& meshes() const noexcept { return meshes_; }
    /// The models given by `load_model`, by index.
    [[nodiscard]] const std::map<int, std::shared_ptr<const ModelData>>& models() const noexcept {
        return models_;
    }
    /// The copies of models drawn, in order.
    [[nodiscard]] const std::vector<ModelCommand>& model_draws() const noexcept {
        return model_draws_;
    }
    [[nodiscard]] const std::vector<WaterCommand>& water_draws() const noexcept {
        return water_draws_;
    }
    /// The matrices of the posed copies, one after the other (see `ModelCommand::pose`).
    [[nodiscard]] const std::vector<Mat4>& poses() const noexcept { return poses_; }
    /// The last 3D view set, or nothing if none was.
    [[nodiscard]] const std::optional<View3D>& view3d() const noexcept { return view3d_; }
    /// The last 3D scene set, or nothing if none was.
    [[nodiscard]] const std::optional<Scene3D>& scene3d() const noexcept { return scene3d_; }
    void clear() {
        commands_.clear();
        meshes_.clear();
        model_draws_.clear();
        water_draws_.clear();
        poses_.clear();
        kept_ = {};
    }

private:
    /// How long each list of the drawing is.
    struct Lengths {
        std::size_t commands = 0;
        std::size_t meshes = 0;
        std::size_t model_draws = 0;
        std::size_t water_draws = 0;
        std::size_t poses = 0;
    };
    [[nodiscard]] Lengths drawn() const noexcept {
        return {commands_.size(), meshes_.size(), model_draws_.size(), water_draws_.size(),
                poses_.size()};
    }

    Lengths kept_; ///< at the last frame shown
    std::vector<DrawCommand> commands_;
    std::size_t frames_ = 0;
    std::vector<AtlasInfo> atlases_;
    std::map<int, MadeImage> images_;
    std::size_t image_updates_ = 0;
    std::size_t image_parts_ = 0;
    std::optional<CameraView> camera_;
    std::optional<Lighting> lighting_;
    std::optional<ScreenEffects> effects_;
    std::vector<MeshCommand> meshes_;
    std::map<int, std::shared_ptr<const ModelData>> models_;
    std::vector<ModelCommand> model_draws_;
    std::vector<WaterCommand> water_draws_;
    std::vector<Mat4> poses_;
    std::optional<View3D> view3d_;
    std::optional<Scene3D> scene3d_;
};

/// The renderer of an app, stored in the world as a resource. `App` installs a
/// `NullRenderer`; a window or a test replaces it.
///
/// Rendering is presentation, never simulation state, so it takes no part in
/// the world fingerprint: the same game must end in the same state whatever
/// renderer is attached.
class RenderBackend {
public:
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    RenderBackend() : renderer_(std::make_shared<NullRenderer>()) {}
    explicit RenderBackend(std::shared_ptr<Renderer> renderer) : renderer_(std::move(renderer)) {}

    [[nodiscard]] Renderer& renderer() const noexcept { return *renderer_; }

    void hash(Hasher& /*hasher*/) const noexcept {}

private:
    std::shared_ptr<Renderer> renderer_;
};

} // namespace ge::app
