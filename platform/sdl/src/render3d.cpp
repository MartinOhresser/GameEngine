#include "render3d.hpp"

#include "../shaders/gen/mesh.frag.dxbc.h"
#include "../shaders/gen/mesh.frag.msl.h"
#include "../shaders/gen/mesh.frag.spv.h"
#include "../shaders/gen/mesh.vert.dxbc.h"
#include "../shaders/gen/mesh.vert.msl.h"
#include "../shaders/gen/mesh.vert.spv.h"
#include "../shaders/gen/model.frag.dxbc.h"
#include "../shaders/gen/model.frag.msl.h"
#include "../shaders/gen/model.frag.spv.h"
#include "../shaders/gen/model.vert.dxbc.h"
#include "../shaders/gen/model.vert.msl.h"
#include "../shaders/gen/model.vert.spv.h"
#include "../shaders/gen/sky.frag.dxbc.h"
#include "../shaders/gen/sky.frag.msl.h"
#include "../shaders/gen/sky.frag.spv.h"
#include "../shaders/gen/sky.vert.dxbc.h"
#include "../shaders/gen/sky.vert.msl.h"
#include "../shaders/gen/sky.vert.spv.h"
#include "render3d_gpu.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <numbers>
#include <optional>
#include <span>
#include <tuple>

namespace ge::platform::sdl {

namespace {

constexpr float two_pi = 2.0F * std::numbers::pi_v<float>;
constexpr int round_cuts = 32; ///< Pieces around a curved shape.
constexpr int ring_cuts = 16;  ///< Pieces from pole to pole of a ball.

/// Adds the triangle a, b, c, turned so that it faces the way its normals do.
void add_triangle(std::vector<Vertex3>& out, const Vertex3& a, const Vertex3& b, const Vertex3& c) {
    const Vec3 face = cross(b.position - a.position, c.position - a.position);
    if (dot(face, face) <= 1e-14F) {
        return; // a point of a pole: nothing to draw
    }
    if (dot(face, a.normal + b.normal + c.normal) < 0.0F) {
        out.insert(out.end(), {a, c, b});
    } else {
        out.insert(out.end(), {a, b, c});
    }
}

/// A flat face from `origin` along `along` and `up` (cross(along, up) points outside), cut in
/// `cuts` by `cuts` squares.
void add_face(std::vector<Vertex3>& out, Vec3 origin, Vec3 along, Vec3 up, int cuts) {
    const Vec3 normal = normalize(cross(along, up));
    const auto step = 1.0F / static_cast<float>(cuts);
    for (int row = 0; row < cuts; row += 1) {
        for (int column = 0; column < cuts; column += 1) {
            const float a0 = static_cast<float>(column) * step;
            const float b0 = static_cast<float>(row) * step;
            const Vertex3 p00{origin + (along * a0) + (up * b0), normal};
            const Vertex3 p10{origin + (along * (a0 + step)) + (up * b0), normal};
            const Vertex3 p11{origin + (along * (a0 + step)) + (up * (b0 + step)), normal};
            const Vertex3 p01{origin + (along * a0) + (up * (b0 + step)), normal};
            out.insert(out.end(), {p00, p10, p11, p00, p11, p01});
        }
    }
}

void add_box(std::vector<Vertex3>& out, int cuts) {
    struct Face {
        Vec3 normal;
        Vec3 along;
        Vec3 up;
    };
    const std::array<Face, 6> faces{{
        {{1.0F, 0.0F, 0.0F}, {0.0F, 0.0F, -1.0F}, {0.0F, 1.0F, 0.0F}},
        {{-1.0F, 0.0F, 0.0F}, {0.0F, 0.0F, 1.0F}, {0.0F, 1.0F, 0.0F}},
        {{0.0F, 1.0F, 0.0F}, {1.0F, 0.0F, 0.0F}, {0.0F, 0.0F, -1.0F}},
        {{0.0F, -1.0F, 0.0F}, {1.0F, 0.0F, 0.0F}, {0.0F, 0.0F, 1.0F}},
        {{0.0F, 0.0F, 1.0F}, {1.0F, 0.0F, 0.0F}, {0.0F, 1.0F, 0.0F}},
        {{0.0F, 0.0F, -1.0F}, {-1.0F, 0.0F, 0.0F}, {0.0F, 1.0F, 0.0F}},
    }};
    for (const Face& face : faces) {
        add_face(out, (face.normal - face.along - face.up) * 0.5F, face.along, face.up, cuts);
    }
}

void add_ramp(std::vector<Vertex3>& out, int cuts) {
    // The bottom, the back and the slope, from the front bottom edge up to the back top one.
    add_face(out, {-0.5F, -0.5F, 0.5F}, {1.0F, 0.0F, 0.0F}, {0.0F, 0.0F, -1.0F}, cuts);
    add_face(out, {0.5F, -0.5F, -0.5F}, {-1.0F, 0.0F, 0.0F}, {0.0F, 1.0F, 0.0F}, cuts);
    add_face(out, {-0.5F, -0.5F, 0.5F}, {1.0F, 0.0F, 0.0F}, {0.0F, 1.0F, -1.0F}, cuts);
    for (const float x : {-0.5F, 0.5F}) {
        const Vec3 normal{x * 2.0F, 0.0F, 0.0F};
        add_triangle(out, {{x, -0.5F, -0.5F}, normal}, {{x, -0.5F, 0.5F}, normal},
                     {{x, 0.5F, -0.5F}, normal});
    }
}

/// A point of the circle of radius 0.5 at `turn` (0 to 1) around Y.
Vec3 around(float turn, float y) {
    return {0.5F * std::cos(turn * two_pi), y, -0.5F * std::sin(turn * two_pi)};
}

void add_sphere(std::vector<Vertex3>& out) {
    const auto point = [](int ring, int column) {
        const float polar =
            std::numbers::pi_v<float> * static_cast<float>(ring) / static_cast<float>(ring_cuts);
        const float turn = static_cast<float>(column) / static_cast<float>(round_cuts);
        const Vec3 normal{std::sin(polar) * std::cos(turn * two_pi), std::cos(polar),
                          -std::sin(polar) * std::sin(turn * two_pi)};
        return Vertex3{normal * 0.5F, normal};
    };
    for (int ring = 0; ring < ring_cuts; ring += 1) {
        for (int column = 0; column < round_cuts; column += 1) {
            const Vertex3 a = point(ring, column);
            const Vertex3 b = point(ring + 1, column);
            const Vertex3 c = point(ring + 1, column + 1);
            const Vertex3 d = point(ring, column + 1);
            add_triangle(out, a, b, c);
            add_triangle(out, a, c, d);
        }
    }
}

/// The side of a cylinder (top radius 0.5) or a cone (top radius 0), and its caps.
void add_round(std::vector<Vertex3>& out, bool cone) {
    const Vec3 top_centre{0.0F, 0.5F, 0.0F};
    const Vec3 bottom_centre{0.0F, -0.5F, 0.0F};
    for (int column = 0; column < round_cuts; column += 1) {
        const float t0 = static_cast<float>(column) / static_cast<float>(round_cuts);
        const float t1 = static_cast<float>(column + 1) / static_cast<float>(round_cuts);
        const Vec3 b0 = around(t0, -0.5F);
        const Vec3 b1 = around(t1, -0.5F);
        // A cone's side leans: its normal rises by radius / height.
        const float lean = cone ? 0.5F : 0.0F;
        const Vec3 n0 = normalize(Vec3{b0.x * 2.0F, lean, b0.z * 2.0F});
        const Vec3 n1 = normalize(Vec3{b1.x * 2.0F, lean, b1.z * 2.0F});
        if (cone) {
            const Vec3 middle = normalize(n0 + n1);
            add_triangle(out, {b0, n0}, {b1, n1}, {top_centre, middle});
        } else {
            const Vec3 t0p = around(t0, 0.5F);
            const Vec3 t1p = around(t1, 0.5F);
            add_triangle(out, {b0, n0}, {b1, n1}, {t1p, n1});
            add_triangle(out, {b0, n0}, {t1p, n1}, {t0p, n0});
            const Vec3 up{0.0F, 1.0F, 0.0F};
            add_triangle(out, {top_centre, up}, {t0p, up}, {t1p, up});
        }
        const Vec3 down{0.0F, -1.0F, 0.0F};
        add_triangle(out, {bottom_centre, down}, {b1, down}, {b0, down});
    }
}

/// Shapes already made, by shape and number of cuts.
std::map<std::pair<app::Shape3D, int>, std::vector<Vertex3>>& shape_cache() {
    static std::map<std::pair<app::Shape3D, int>, std::vector<Vertex3>> cache;
    return cache;
}

const std::vector<Vertex3>& cached_shape(app::Shape3D shape, int cuts) {
    const bool flat = shape == app::Shape3D::Box || shape == app::Shape3D::Ramp;
    auto& cache = shape_cache();
    const auto key = std::make_pair(shape, flat ? cuts : 1);
    auto found = cache.find(key);
    if (found == cache.end()) {
        found = cache.emplace(key, unit_shape(shape, key.second)).first;
    }
    return found->second;
}

Vec3 clamp01(Vec3 color) {
    return {std::clamp(color.x, 0.0F, 1.0F), std::clamp(color.y, 0.0F, 1.0F),
            std::clamp(color.z, 0.0F, 1.0F)};
}

/// A corner of a triangle once projected: where it is on the clip space, and its colour.
struct Corner {
    std::array<float, 4> clip{};
    Vec3 color;
};

Corner between(const Corner& a, const Corner& b, float t) {
    Corner c;
    for (std::size_t i = 0; i < 4U; i += 1U) {
        // NOLINTNEXTLINE(cppcoreguidelines-pro-bounds-constant-array-index): i is below 4.
        c.clip[i] = a.clip[i] + ((b.clip[i] - a.clip[i]) * t);
    }
    c.color = lerp(a.color, b.color, t);
    return c;
}

/// The part of the triangle in front of the near plane (clip z >= 0): none, a triangle or a
/// quadrangle.
std::vector<Corner> clip_near(const std::array<Corner, 3>& triangle) {
    std::vector<Corner> kept;
    for (std::size_t i = 0; i < 3U; i += 1U) {
        // NOLINTBEGIN(cppcoreguidelines-pro-bounds-constant-array-index): both are below 3.
        const Corner& now = triangle[i];
        const Corner& next = triangle[(i + 1U) % 3U];
        // NOLINTEND(cppcoreguidelines-pro-bounds-constant-array-index)
        const bool now_in = now.clip[2] >= 0.0F;
        const bool next_in = next.clip[2] >= 0.0F;
        if (now_in) {
            kept.push_back(now);
        }
        if (now_in != next_in) {
            const float t = now.clip[2] / (now.clip[2] - next.clip[2]);
            kept.push_back(between(now, next, t));
        }
    }
    return kept;
}

/// A triangle ready to paint, and how far it is (the farthest are painted first).
struct Painted {
    float depth = 0.0F;
    std::array<SDL_Vertex, 3> corners{};
};

SDL_Vertex on_screen(const Corner& corner, float width, float height, float alpha) {
    const float w = corner.clip[3] > 1e-6F ? corner.clip[3] : 1e-6F;
    SDL_Vertex vertex{};
    vertex.position.x = ((corner.clip[0] / w) * 0.5F + 0.5F) * width;
    vertex.position.y = (0.5F - ((corner.clip[1] / w) * 0.5F)) * height;
    const Vec3 color = clamp01(corner.color);
    vertex.color = SDL_FColor{color.x, color.y, color.z, alpha};
    return vertex;
}

/// Whether the three corners all lie beyond the same edge of the screen.
bool off_screen(const std::array<Corner, 3>& t) {
    for (std::size_t axis = 0; axis < 2U; axis += 1U) {
        const auto beyond = [&](float side) {
            return std::ranges::all_of(t, [&](const Corner& c) {
                const float along = axis == 0U ? c.clip[0] : c.clip[1];
                return side * along > c.clip[3];
            });
        };
        if (beyond(1.0F) || beyond(-1.0F)) {
            return true;
        }
    }
    return false;
}

/// How many cuts a box or ramp placed by `model` needs on its faces, so that lights shaded at
/// the corners still show as pools on a large platform.
int cuts_for(const Mat4& model) {
    const float most = std::max({length(model.direction({1.0F, 0.0F, 0.0F})),
                                 length(model.direction({0.0F, 1.0F, 0.0F})),
                                 length(model.direction({0.0F, 0.0F, 1.0F}))});
    return std::clamp(static_cast<int>(std::ceil(most / 2.0F)), 1, 10);
}

/// The colour of the screen of an amount of light, as final.frag.hlsl makes it.
Vec3 develop(Vec3 light, const app::ScreenEffects& effects) {
    const Vec3 screen = effects.film ? app::srgb_from_linear(app::aces(light, effects.exposure))
                                     : clamp01(light * effects.exposure);
    // Nothing to grade: the colour as it is, not rounded once more.
    if (effects.saturation == 1.0F && effects.contrast == 1.0F) {
        return clamp01(scaled(screen, effects.gain));
    }
    return app::grade(screen, effects.gain, effects.saturation, effects.contrast);
}

/// What paints triangles by the processor: the view, its projection and the triangles so far.
struct Painter {
    std::vector<Painted>* out = nullptr;
    Mat4 view_projection;
    const app::View3D* view = nullptr;
    const app::Scene3D* scene = nullptr;
    const app::ScreenEffects* effects = nullptr;
    float width = 0.0F;
    float height = 0.0F;
    float alpha = 1.0F; ///< The opacity of what is painted.

    /// The colour of the screen of an amount of light.
    [[nodiscard]] Vec3 developed(Vec3 light) const { return develop(light, *effects); }

    /// Whether the triangle `world` (counter-clockwise from its front) shows its back.
    [[nodiscard]] bool facing_away(const std::array<Vec3, 3>& world) const {
        const Vec3 face = cross(world[1] - world[0], world[2] - world[0]);
        const Vec3 sight =
            view->ortho_height > 0.0F ? normalize(view->target - view->eye) : world[0] - view->eye;
        return dot(face, sight) >= 0.0F;
    }

    /// Projects, clips and keeps a triangle whose corners have these colours.
    void add(const std::array<Vec3, 3>& world, const std::array<Vec3, 3>& colors) const {
        std::array<Corner, 3> corners{};
        for (std::size_t i = 0; i < 3U; i += 1U) {
            // NOLINTBEGIN(cppcoreguidelines-pro-bounds-constant-array-index): i is below 3.
            corners[i].clip = view_projection.clip(world[i]);
            corners[i].color = colors[i];
            // NOLINTEND(cppcoreguidelines-pro-bounds-constant-array-index)
        }
        if (off_screen(corners)) {
            return;
        }
        const bool ortho = view->ortho_height > 0.0F;
        const std::vector<Corner> kept = clip_near(corners);
        float depth = 0.0F;
        for (const Corner& corner : kept) {
            depth += ortho ? corner.clip[2] : corner.clip[3];
        }
        depth /= static_cast<float>(std::max<std::size_t>(kept.size(), 1U));
        for (std::size_t i = 1; i + 1U < kept.size(); i += 1U) {
            out->push_back(Painted{depth,
                                   {on_screen(kept[0], width, height, alpha),
                                    on_screen(kept[i], width, height, alpha),
                                    on_screen(kept[i + 1U], width, height, alpha)}});
        }
    }
};

/// The triangles of one shape, lit at their corners, projected, clipped and culled.
void paint_mesh(const Painter& painter, const app::MeshCommand& mesh) {
    const std::vector<Vertex3>& shape = cached_shape(mesh.shape, cuts_for(mesh.model));
    const Mat4 normals = normal_matrix(mesh.model);
    for (std::size_t first = 0; first + 2U < shape.size(); first += 3U) {
        std::array<Vec3, 3> world{};
        for (std::size_t i = 0; i < 3U; i += 1U) {
            // NOLINTNEXTLINE(cppcoreguidelines-pro-bounds-constant-array-index): i is below 3.
            world[i] = mesh.model.point(shape[first + i].position);
        }
        if (painter.facing_away(world)) {
            continue;
        }
        std::array<Vec3, 3> colors{};
        for (std::size_t i = 0; i < 3U; i += 1U) {
            const Vec3 normal = normalize(normals.direction(shape[first + i].normal));
            // NOLINTBEGIN(cppcoreguidelines-pro-bounds-constant-array-index): i is below 3.
            colors[i] = painter.developed(shade(*painter.scene, mesh, world[i], normal,
                                                painter.view->eye, painter.effects->film));
            // NOLINTEND(cppcoreguidelines-pro-bounds-constant-array-index)
        }
        painter.add(world, colors);
    }
}

Vec3 rgb_of_bytes(const std::array<std::uint8_t, 4>& color) {
    return Vec3{static_cast<float>(color[0]), static_cast<float>(color[1]),
                static_cast<float>(color[2])} /
           255.0F;
}

/// A linear colour (glTF's factors, the mean of a texture) as the world computes with it: itself
/// for the film image, the screen colour it stands for without.
Vec3 from_linear(Vec3 color, bool film) {
    return film ? color : app::srgb_from_linear(color);
}

/// What a thin or leafy matter of colour `albedo` lets through of the sun where the sun does not
/// light it, as `surface_light` of scene.hlsli adds it.
Vec3 let_through(const app::Scene3D& scene, Vec3 albedo, float through, Vec3 normal,
                 bool film) noexcept {
    const float facing = dot(normalize(normal), -normalize(scene.sun_direction));
    const float share =
        through * (1.0F - std::max(facing, 0.0F)) * (0.6F + (0.4F * std::abs(facing)));
    return scaled(albedo, light_of(scene.sun_color, film) * (scene.sun_intensity * share));
}

/// Where the nodes of a copy are moved, or null when they stay where the file puts them.
const Mat4* pose_of(const Frame3D& frame, const app::ModelCommand& command,
                    const app::ModelData& model) {
    const auto first = static_cast<std::size_t>(std::max(command.pose, 0));
    if (command.pose < 0 || frame.poses == nullptr ||
        first + model.nodes.size() > frame.poses->size()) {
        return nullptr;
    }
    return &(*frame.poses)[first];
}

/// The triangles of the node `node` (all of them: -1) of a copy of a model, placed by `place`, in
/// the colours of its materials, lit at their corners.
void paint_model(const Painter& painter, const app::ModelCommand& command, const Mat4& place,
                 int node, const ModelAsset& asset) {
    const app::ModelData& model = *asset.data;
    const Mat4 normals = normal_matrix(place);
    const bool film = painter.effects->film;
    const Vec3 tint = light_of(command.tint, film);
    const Vec3 glow = tint * std::max(command.glow, 0.0F);
    for (const app::ModelPart& part : model.drawn_parts(command.hidden, node)) {
        const app::ModelMaterial& material = model.materials[part.material];
        const Vec3 painted = material.tintable ? tint : Vec3{1.0F, 1.0F, 1.0F};
        const Vec3 average = part.material < asset.mean_colors.size()
                                 ? asset.mean_colors[part.material]
                                 : Vec3{1.0F, 1.0F, 1.0F};
        const Vec3 base = from_linear(average, film);
        const Vec3 emissive = from_linear(material.emissive, film);
        for (std::uint32_t first = part.first; first + 2U < part.first + part.count; first += 3U) {
            std::array<Vec3, 3> world{};
            std::array<const app::ModelVertex*, 3> corner{};
            for (std::size_t i = 0; i < 3U; i += 1U) {
                // NOLINTBEGIN(cppcoreguidelines-pro-bounds-constant-array-index): i is below 3.
                corner[i] = &model.vertices[model.indices[first + i]];
                world[i] = place.point(corner[i]->position);
                // NOLINTEND(cppcoreguidelines-pro-bounds-constant-array-index)
            }
            const bool back = painter.facing_away(world);
            if (back && !material.double_sided) {
                continue;
            }
            std::array<Vec3, 3> colors{};
            for (std::size_t i = 0; i < 3U; i += 1U) {
                // NOLINTBEGIN(cppcoreguidelines-pro-bounds-constant-array-index): i is below 3.
                Vec3 normal = normalize(normals.direction(corner[i]->normal));
                normal = back ? -normal : normal;
                const Vec3 color = scaled(scaled(base, rgb_of_bytes(corner[i]->color)), painted);
                const Vec3 passed =
                    let_through(*painter.scene, color, material.through, normal, film);
                const Vec3 lamp = emissive + scaled(glow, rgb_of_bytes(corner[i]->color));
                colors[i] = painter.developed(shade(*painter.scene, color, lamp + passed, true,
                                                    world[i], normal, painter.view->eye, film));
                // NOLINTEND(cppcoreguidelines-pro-bounds-constant-array-index)
            }
            if (back) {
                std::swap(world[1], world[2]);
                std::swap(colors[1], colors[2]);
            }
            painter.add(world, colors);
        }
    }
}

/// The water, by the processor: flat squares at its level, each with the colour and the opacity
/// of the depth of the ground under it; no waves, no reflections.
void paint_water(const Painter& painter, const app::WaterCommand& water) {
    constexpr int cells = 32;
    const float endless = std::min(painter.view->z_far, 200.0F);
    const float half_x = water.width > 0.0F ? water.width * 0.5F : endless;
    const float half_z = water.depth > 0.0F ? water.depth * 0.5F : endless;
    const float left = (water.width > 0.0F ? water.center.x : painter.view->eye.x) - half_x;
    const float back = (water.depth > 0.0F ? water.center.z : painter.view->eye.z) - half_z;
    const float step_x = half_x * 2.0F / static_cast<float>(cells);
    const float step_z = half_z * 2.0F / static_cast<float>(cells);
    for (int cell = 0; cell < cells * cells; cell += 1) {
        const int row = cell / cells;
        const Vec3 corner{left + (static_cast<float>(cell % cells) * step_x), water.center.y,
                          back + (static_cast<float>(row) * step_z)};
        const Vec3 middle = corner + Vec3{step_x * 0.5F, 0.0F, step_z * 0.5F};
        const std::optional<float> ground =
            water.ground != nullptr ? water.ground->height(middle.x, middle.z) : std::nullopt;
        const float depth = ground ? water.center.y - *ground : water.clarity * 4.0F;
        if (depth <= 0.0F) {
            continue;
        }
        const float deep = 1.0F - std::exp(-depth / std::max(water.clarity, 0.1F));
        const bool film = painter.effects->film;
        const Vec3 color = lerp(light_of(water.shallow, film), light_of(water.deep, film), deep);
        const Vec3 lit = painter.developed(shade(*painter.scene, color, Vec3{}, true, middle,
                                                 Vec3{0.0F, 1.0F, 0.0F}, painter.view->eye, film));
        Painter through = painter;
        through.alpha = 0.35F + (0.6F * deep);
        const Vec3 across = corner + Vec3{step_x, 0.0F, step_z};
        through.add({corner, corner + Vec3{0.0F, 0.0F, step_z}, across}, {lit, lit, lit});
        through.add({corner, across, corner + Vec3{step_x, 0.0F, 0.0F}}, {lit, lit, lit});
    }
}

/// A copy of a model: whole, or node by node when its nodes move.
void paint_copy(const Painter& painter, const Frame3D& frame, const app::ModelCommand& command,
                const ModelAsset& asset) {
    const Mat4* pose = pose_of(frame, command, *asset.data);
    if (pose == nullptr) {
        paint_model(painter, command, command.transform, -1, asset);
        return;
    }
    const std::span<const Mat4> moved(pose, asset.data->nodes.size());
    for (std::size_t node = 0; node < moved.size(); node += 1U) {
        paint_model(painter, command, command.transform * moved[node], static_cast<int>(node),
                    asset);
    }
}

/// The sky as horizontal bands, each coloured by the direction the view looks there.
void paint_sky(SDL_Renderer* renderer, const Mat4& inverse_view_projection,
               const app::Scene3D& scene, const app::ScreenEffects& effects, float width,
               float height) {
    constexpr int bands = 24;
    std::vector<SDL_Vertex> vertices;
    std::vector<int> indices;
    for (int band = 0; band <= bands; band += 1) {
        const float ndc_y = 1.0F - (2.0F * static_cast<float>(band) / static_cast<float>(bands));
        const auto unproject = [&](float depth) {
            const auto p = inverse_view_projection.clip({0.0F, ndc_y, depth});
            return Vec3{p[0], p[1], p[2]} / (std::abs(p[3]) > 1e-12F ? p[3] : 1e-12F);
        };
        const Vec3 color = develop(
            sky_color(scene, normalize(unproject(1.0F) - unproject(0.0F)), effects.film), effects);
        const float y = height * static_cast<float>(band) / static_cast<float>(bands);
        for (const float x : {0.0F, width}) {
            SDL_Vertex vertex{};
            vertex.position = SDL_FPoint{x, y};
            vertex.color = SDL_FColor{color.x, color.y, color.z, 1.0F};
            vertices.push_back(vertex);
        }
        if (band > 0) {
            const int base = (band - 1) * 2;
            indices.insert(indices.end(), {base, base + 1, base + 3, base, base + 3, base + 2});
        }
    }
    SDL_RenderGeometry(renderer, nullptr, vertices.data(), static_cast<int>(vertices.size()),
                       indices.data(), static_cast<int>(indices.size()));
}

/// What the shaders call the frame (scene.hlsli): change both together.
struct SceneUniforms {
    std::array<float, 4> sun_direction{};
    std::array<float, 4> sun_color{};
    std::array<float, 4> ambient_sky{};
    std::array<float, 4> ambient_ground{};
    std::array<float, 4> fog_color{};
    std::array<float, 4> fog{};
    std::array<float, 4> eye{};
    std::array<float, 4> sky_horizon{};
    std::array<float, 4> sky_top{};
    std::array<float, 4> sky_bottom{};
    Mat4 inverse_view_projection;
    std::array<std::array<float, 4>, app::Scene3D::max_lights> light_position{};
    std::array<std::array<float, 4>, app::Scene3D::max_lights> light_color{};
    std::array<Mat4, app::max_shadow_cascades> shadow_matrix{};
    std::array<float, 4> shadow_splits{};
    std::array<float, 4> shadow_texels{};
    std::array<float, 4> shadow{};
    std::array<float, 4> view_forward{};
    std::array<float, 4> cloud_color{};
    std::array<float, 4> cloud_shape{};
    std::array<float, 4> mode{}; ///< x: 1 for the film image.
};

/// What the mesh vertex shader is told about a shape (mesh.vert.hlsl).
struct ObjectUniforms {
    Mat4 view_projection;
    Mat4 model;
    Mat4 normal;
};

/// What the mesh fragment shader is told about a shape's matter (mesh.frag.hlsl).
struct MaterialUniforms {
    std::array<float, 4> base_color{};
    std::array<float, 4> glow{};
};

/// What the model fragment shader is told about a material (model.frag.hlsl).
struct ModelMaterialUniforms {
    std::array<float, 4> base_color{};
    std::array<float, 4> emissive{};
    std::array<float, 4> surface{};
    std::array<float, 4> matter{};
};

static_assert(sizeof(app::ModelVertex) == 36U, "the vertex layout of model.vert.hlsl");

/// The world's depths start here: those before are kept for what is held in view.
constexpr float world_depth_from = 0.005F;

Instance instance_of(const app::ModelCommand& command, const Mat4& place, bool film) {
    Instance made;
    made.place = place;
    const Mat4 turn = normal_matrix(place);
    for (std::size_t column = 0; column < 3U; column += 1U) {
        for (std::size_t row = 0; row < 3U; row += 1U) {
            // NOLINTNEXTLINE(cppcoreguidelines-pro-bounds-constant-array-index): below 12.
            made.turn[(column * 4U) + row] = turn.at(row, column);
        }
    }
    const Vec3 tint = light_of(command.tint, film);
    made.tint = four(tint);
    made.light = four(tint * std::max(command.glow, 0.0F), std::clamp(command.opacity, 0.0F, 1.0F));
    return made;
}

ModelMaterialUniforms material_uniforms(const app::ModelMaterial& material, bool film) {
    ModelMaterialUniforms made;
    // glTF's factors are linear: without the film image, screen colours.
    const Vec3 base{material.base_color[0], material.base_color[1], material.base_color[2]};
    made.base_color = four(film ? base : app::srgb_from_linear(base), material.base_color[3]);
    made.emissive = four(film ? material.emissive : app::srgb_from_linear(material.emissive), 1.0F);
    made.surface = {material.metallic, material.roughness,
                    material.mask ? material.alpha_cutoff : 0.0F, material.tintable ? 1.0F : 0.0F};
    made.matter = {material.through, 0.0F, 0.0F, 0.0F};
    return made;
}

/// How many sizes a texture of this size has, down to one pixel.
std::uint32_t levels_of(int width, int height) {
    std::uint32_t levels = 1U;
    for (int side = std::max(width, height); side > 1; side /= 2) {
        levels += 1U;
    }
    return levels;
}

/// Where each cascade's map is, and how far it reaches, as scene.hlsli reads it.
void fill_shadows(SceneUniforms& u, const app::View3D& view,
                  const std::vector<app::ShadowCascade>& cascades, float softness_u,
                  float softness_v) {
    u.view_forward = four(normalize(view.target - view.eye), 0.0F);
    const auto count = static_cast<int>(cascades.size());
    u.shadow = {static_cast<float>(count), softness_u, softness_v,
                cascades.empty() ? 0.0F : cascades.back().far_distance};
    for (int i = 0; i < count; i += 1) {
        const auto index = static_cast<std::size_t>(i);
        // From the map's clip space to its tile of the atlas, whose v goes down.
        const AtlasTile tile = atlas_tile(i);
        Mat4 place;
        place.at(0, 0) = 0.5F * tile.width;
        place.at(0, 3) = (0.5F * tile.width) + tile.left;
        place.at(1, 1) = -0.5F * tile.height;
        place.at(1, 3) = (0.5F * tile.height) + tile.top;
        // NOLINTBEGIN(cppcoreguidelines-pro-bounds-constant-array-index): at most 4.
        u.shadow_matrix[index] = place * cascades[index].matrix;
        u.shadow_splits[index] = cascades[index].far_distance;
        u.shadow_texels[index] = cascades[index].texel;
        // NOLINTEND(cppcoreguidelines-pro-bounds-constant-array-index)
    }
}

SceneUniforms scene_uniforms(const app::Scene3D& scene, bool film, const app::View3D& view,
                             const Mat4& view_projection,
                             const std::vector<app::ShadowCascade>& cascades, float softness_u,
                             float softness_v) {
    SceneUniforms u;
    u.sun_direction = four(normalize(scene.sun_direction), scene.sun_intensity);
    // With the film image every colour of a scene, lights included, is a screen colour turned
    // into light here (ADR 0018): one light on a surface looks as the two colours multiplied.
    u.mode = {film ? 1.0F : 0.0F, 0.0F, 0.0F, 0.0F};
    u.sun_color = four(light_of(scene.sun_color, film), scene.sun_disc);
    u.ambient_sky = four(light_of(scene.ambient_sky, film));
    u.ambient_ground = four(light_of(scene.ambient_ground, film));
    u.fog_color = four(light_of(scene.fog_color, film));
    const std::size_t lights = std::min(scene.lights.size(), app::Scene3D::max_lights);
    u.fog = {scene.fog_start, scene.fog_end, scene.rim, static_cast<float>(lights)};
    u.eye = four(view.eye);
    u.sky_horizon = four(light_of(scene.sky_horizon, film));
    u.sky_top = four(light_of(scene.sky_top, film));
    u.sky_bottom = four(light_of(scene.sky_bottom, film), scene.fog_sky ? 1.0F : 0.0F);
    u.inverse_view_projection = inverse(view_projection);
    for (std::size_t i = 0; i < lights; i += 1U) {
        const app::PointLight3D& light = scene.lights[i];
        // NOLINTBEGIN(cppcoreguidelines-pro-bounds-constant-array-index): i is below
        // max_lights, the size of both arrays.
        u.light_position[i] = four(light.position, light.radius);
        u.light_color[i] = four(light_of(light.color, film) * light.intensity);
        // NOLINTEND(cppcoreguidelines-pro-bounds-constant-array-index)
    }
    u.cloud_color = four(light_of(scene.cloud_color, film), scene.clouds);
    u.cloud_shape = {scene.cloud_scale, scene.cloud_drift, 0.0F, 0.0F};
    fill_shadows(u, view, cascades, softness_u, softness_v);
    return u;
}

} // namespace

std::vector<Vertex3> unit_shape(app::Shape3D shape, int cuts) {
    std::vector<Vertex3> out;
    const int pieces = std::max(cuts, 1);
    switch (shape) {
    case app::Shape3D::Box:
        add_box(out, pieces);
        break;
    case app::Shape3D::Sphere:
        add_sphere(out);
        break;
    case app::Shape3D::Cylinder:
        add_round(out, false);
        break;
    case app::Shape3D::Cone:
        add_round(out, true);
        break;
    case app::Shape3D::Ramp:
        add_ramp(out, pieces);
        break;
    }
    return out;
}

Vec3 rgb_of(std::uint32_t color) noexcept {
    return {static_cast<float>((color >> 24U) & 0xFFU) / 255.0F,
            static_cast<float>((color >> 16U) & 0xFFU) / 255.0F,
            static_cast<float>((color >> 8U) & 0xFFU) / 255.0F};
}

Vec3 light_of(std::uint32_t color, bool film) noexcept {
    if (!film) {
        return rgb_of(color);
    }
    // Looked up: the processor's fallback converts colours at every corner it paints.
    static const std::array<float, 256> light = [] {
        std::array<float, 256> made{};
        float value = 0.0F;
        for (float& entry : made) {
            entry = app::linear_from_srgb(value / 255.0F);
            value += 1.0F;
        }
        return made;
    }();
    // NOLINTBEGIN(cppcoreguidelines-pro-bounds-constant-array-index): a byte is below 256.
    return {light[(color >> 24U) & 0xFFU], light[(color >> 16U) & 0xFFU],
            light[(color >> 8U) & 0xFFU]};
    // NOLINTEND(cppcoreguidelines-pro-bounds-constant-array-index)
}

Vec3 sky_color(const app::Scene3D& scene, Vec3 direction, bool film) noexcept {
    const float up = std::sqrt(std::clamp(direction.y, 0.0F, 1.0F));
    const float down = std::sqrt(std::clamp(-direction.y, 0.0F, 1.0F));
    return lerp(lerp(light_of(scene.sky_horizon, film), light_of(scene.sky_top, film), up),
                light_of(scene.sky_bottom, film), down);
}

Vec3 shade(const app::Scene3D& scene, const app::MeshCommand& mesh, Vec3 world, Vec3 normal,
           Vec3 eye, bool film) noexcept {
    return shade(scene, light_of(mesh.color, film), light_of(mesh.glow, film), mesh.lit, world,
                 normal, eye, film);
}

Vec3 shade(const app::Scene3D& scene, Vec3 color, Vec3 glow, bool lit, Vec3 world, Vec3 normal,
           Vec3 eye, bool film) noexcept {
    if (lit) {
        const Vec3 n = normalize(normal);
        Vec3 light = lerp(light_of(scene.ambient_ground, film), light_of(scene.ambient_sky, film),
                          (n.y * 0.5F) + 0.5F);
        light += light_of(scene.sun_color, film) * scene.sun_intensity *
                 std::max(0.0F, dot(n, -normalize(scene.sun_direction)));
        const std::size_t lights = std::min(scene.lights.size(), app::Scene3D::max_lights);
        for (std::size_t i = 0; i < lights; i += 1U) {
            const app::PointLight3D& point = scene.lights[i];
            const Vec3 gap = point.position - world;
            const float distance = length(gap);
            const float reach =
                std::clamp(1.0F - (distance / std::max(point.radius, 0.001F)), 0.0F, 1.0F);
            const float facing = std::max(0.0F, dot(n, gap / std::max(distance, 0.0001F)));
            light += light_of(point.color, film) * point.intensity * reach * reach *
                     (0.25F + (0.75F * facing));
        }
        const float edge =
            std::pow(1.0F - std::clamp(dot(n, normalize(eye - world)), 0.0F, 1.0F), 3.0F);
        color = scaled(color, light) + (light_of(scene.sky_horizon, film) * (edge * scene.rim));
    }
    color += glow;
    if (scene.fog_end > scene.fog_start) {
        const float amount =
            std::clamp((length(world - eye) - scene.fog_start) / (scene.fog_end - scene.fog_start),
                       0.0F, 1.0F);
        const Vec3 far_color = scene.fog_sky ? sky_color(scene, normalize(world - eye), film)
                                             : light_of(scene.fog_color, film);
        color = lerp(color, far_color, amount);
    }
    return color;
}

void paint_3d(SDL_Renderer* renderer, const Frame3D& frame, float width, float height) {
    const float aspect = height > 0.0F ? width / height : 1.0F;
    std::vector<Painted> triangles;
    const Painter painter{&triangles,     frame.view.view_projection(aspect),
                          &frame.view,    &frame.scene,
                          &frame.effects, width,
                          height};
    paint_sky(renderer, inverse(painter.view_projection), frame.scene, frame.effects, width,
              height);
    if (frame.meshes != nullptr) {
        for (const app::MeshCommand& mesh : *frame.meshes) {
            Painter through = painter;
            through.alpha = static_cast<float>(mesh.color & 0xFFU) / 255.0F;
            if (through.alpha > 0.0F) {
                paint_mesh(through, mesh);
            }
        }
    }
    if (frame.waters != nullptr) {
        for (const app::WaterCommand& water : *frame.waters) {
            paint_water(painter, water);
        }
    }
    // What is held in view is painted after the world, over it, through its own angle of view.
    std::vector<Painted> held;
    app::View3D in_perspective = frame.view; // held things are always seen in perspective
    in_perspective.ortho_height = 0.0F;
    if (frame.models != nullptr && frame.assets != nullptr) {
        for (const app::ModelCommand& command : *frame.models) {
            const auto index = static_cast<std::size_t>(command.model);
            if (command.model < 0 || index >= frame.assets->size() ||
                (*frame.assets)[index].data == nullptr || command.opacity <= 0.0F) {
                continue;
            }
            Painter through = painter;
            through.alpha = std::min(command.opacity, 1.0F);
            if (command.in_view) {
                Painter near_eye = through;
                near_eye.out = &held;
                near_eye.view = &in_perspective;
                near_eye.view_projection = frame.view.in_view_projection(aspect, command.view_fov);
                paint_copy(near_eye, frame, command, (*frame.assets)[index]);
            } else {
                paint_copy(through, frame, command, (*frame.assets)[index]);
            }
        }
    }
    const auto farther = [](const Painted& a, const Painted& b) { return a.depth > b.depth; };
    std::ranges::stable_sort(triangles, farther);
    std::ranges::stable_sort(held, farther);
    triangles.insert(triangles.end(), held.begin(), held.end());
    std::vector<SDL_Vertex> vertices;
    vertices.reserve(triangles.size() * 3U);
    for (const Painted& triangle : triangles) {
        vertices.insert(vertices.end(), triangle.corners.begin(), triangle.corners.end());
    }
    if (!vertices.empty()) {
        SDL_BlendMode before = SDL_BLENDMODE_NONE;
        SDL_GetRenderDrawBlendMode(renderer, &before);
        SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND);
        SDL_RenderGeometry(renderer, nullptr, vertices.data(), static_cast<int>(vertices.size()),
                           nullptr, 0);
        SDL_SetRenderDrawBlendMode(renderer, before);
    }
}

std::unique_ptr<Gpu3D> Gpu3D::create(SDL_Renderer* renderer, std::string& error) {
    SDL_GPUDevice* device = SDL_GetGPURendererDevice(renderer);
    if (device == nullptr) {
        error = SDL_GetError();
        return nullptr;
    }
    std::unique_ptr<Gpu3D> gpu(new Gpu3D());
    gpu->renderer_ = renderer;
    gpu->device_ = device;
    constexpr std::array<SDL_GPUTextureFormat, 3> depths{SDL_GPU_TEXTUREFORMAT_D24_UNORM,
                                                         SDL_GPU_TEXTUREFORMAT_D32_FLOAT,
                                                         SDL_GPU_TEXTUREFORMAT_D16_UNORM};
    for (const SDL_GPUTextureFormat format : depths) {
        if (SDL_GPUTextureSupportsFormat(device, format, SDL_GPU_TEXTURETYPE_2D,
                                         SDL_GPU_TEXTUREUSAGE_DEPTH_STENCIL_TARGET)) {
            gpu->depth_format_ = format;
            break;
        }
    }
    if (gpu->depth_format_ == SDL_GPU_TEXTUREFORMAT_INVALID) {
        error = "the GPU has no depth format";
        return nullptr;
    }
    if (!SDL_GPUTextureSupportsFormat(device, light_format, SDL_GPU_TEXTURETYPE_2D,
                                      SDL_GPU_TEXTUREUSAGE_COLOR_TARGET |
                                          SDL_GPU_TEXTUREUSAGE_SAMPLER)) {
        error = "the GPU cannot draw light in 16-bit floats";
        return nullptr;
    }
    if (SDL_GPUTextureSupportsSampleCount(device, light_format, SDL_GPU_SAMPLECOUNT_4) &&
        SDL_GPUTextureSupportsSampleCount(device, gpu->depth_format_, SDL_GPU_SAMPLECOUNT_4)) {
        gpu->samples_ = SDL_GPU_SAMPLECOUNT_4;
    }
    if (!gpu->make_pipelines(error) || !gpu->upload_shapes(error) ||
        !gpu->make_model_pipelines(error) || !gpu->make_defaults(error) ||
        !gpu->make_shadow_pipelines(error) || !gpu->make_image_pipelines(error) ||
        !gpu->water_.create(device, light_format, gpu->depth_format_, gpu->samples_, error)) {
        return nullptr;
    }
    return gpu;
}

Gpu3D::~Gpu3D() {
    if (abandoned_ || device_ == nullptr) {
        return;
    }
    release_targets();
    water_.release(device_);
    for (const auto& [shape, kept] : shapes_) {
        SDL_ReleaseGPUBuffer(device_, kept.buffer);
    }
    for (GpuModel& model : models_) {
        release_model(model);
    }
    for (SDL_GPUGraphicsPipeline* pipeline :
         {mesh_pipeline_, mesh_blended_, sky_pipeline_, model_pipeline_, model_two_sided_,
          model_blended_, model_blended_two_sided_, shadow_mesh_, shadow_model_, bloom_down_,
          bloom_up_, final_pipeline_}) {
        if (pipeline != nullptr) {
            SDL_ReleaseGPUGraphicsPipeline(device_, pipeline);
        }
    }
    for (SDL_GPUSampler* sampler : {sampler_, shadow_sampler_, clamp_sampler_}) {
        if (sampler != nullptr) {
            SDL_ReleaseGPUSampler(device_, sampler);
        }
    }
    for (SDL_GPUTexture* texture : {white_, black_, shadow_atlas_}) {
        if (texture != nullptr) {
            SDL_ReleaseGPUTexture(device_, texture);
        }
    }
    if (instances_ != nullptr) {
        SDL_ReleaseGPUBuffer(device_, instances_);
    }
    if (instance_transfer_ != nullptr) {
        SDL_ReleaseGPUTransferBuffer(device_, instance_transfer_);
    }
}

void Gpu3D::release_model(GpuModel& model) {
    for (SDL_GPUBuffer* buffer : {model.vertices, model.indices}) {
        if (buffer != nullptr) {
            SDL_ReleaseGPUBuffer(device_, buffer);
        }
    }
    for (SDL_GPUTexture* texture : model.textures) {
        if (texture != nullptr) {
            SDL_ReleaseGPUTexture(device_, texture);
        }
    }
    model = GpuModel{};
}

bool Gpu3D::make_model_pipelines(std::string& error) {
    SDL_GPUShader* vertex =
        make_shader(device_, SDL_GPU_SHADERSTAGE_VERTEX, shaders::model_vert_spv,
                    shaders::model_vert_dxbc, shaders::model_vert_msl, 1U);
    SDL_GPUShader* fragment =
        make_shader(device_, SDL_GPU_SHADERSTAGE_FRAGMENT, shaders::model_frag_spv,
                    shaders::model_frag_dxbc, shaders::model_frag_msl, 2U, 3U);
    if (vertex == nullptr || fragment == nullptr) {
        error = std::string("cannot make the model shaders: ") + SDL_GetError();
        for (SDL_GPUShader* shader : {vertex, fragment}) {
            if (shader != nullptr) {
                SDL_ReleaseGPUShader(device_, shader);
            }
        }
        return false;
    }
    const ModelInput input;
    SDL_GPUColorTargetDescription color{};
    color.format = light_format;
    SDL_GPUGraphicsPipelineCreateInfo info{};
    info.vertex_shader = vertex;
    info.fragment_shader = fragment;
    info.primitive_type = SDL_GPU_PRIMITIVETYPE_TRIANGLELIST;
    info.multisample_state.sample_count = samples_;
    info.target_info.color_target_descriptions = &color;
    info.target_info.num_color_targets = 1U;
    info.target_info.depth_stencil_format = depth_format_;
    info.target_info.has_depth_stencil_target = true;
    info.vertex_input_state = input.state();
    info.rasterizer_state.front_face = SDL_GPU_FRONTFACE_COUNTER_CLOCKWISE;
    info.depth_stencil_state.enable_depth_test = true;
    info.depth_stencil_state.enable_depth_write = true;
    info.depth_stencil_state.compare_op = SDL_GPU_COMPAREOP_LESS_OR_EQUAL;
    info.rasterizer_state.cull_mode = SDL_GPU_CULLMODE_BACK;
    model_pipeline_ = SDL_CreateGPUGraphicsPipeline(device_, &info);
    info.rasterizer_state.cull_mode = SDL_GPU_CULLMODE_NONE;
    model_two_sided_ = SDL_CreateGPUGraphicsPipeline(device_, &info);
    see_through(color, info);
    model_blended_two_sided_ = SDL_CreateGPUGraphicsPipeline(device_, &info);
    info.rasterizer_state.cull_mode = SDL_GPU_CULLMODE_BACK;
    model_blended_ = SDL_CreateGPUGraphicsPipeline(device_, &info);
    SDL_ReleaseGPUShader(device_, vertex);
    SDL_ReleaseGPUShader(device_, fragment);
    if (model_pipeline_ == nullptr || model_two_sided_ == nullptr || model_blended_ == nullptr ||
        model_blended_two_sided_ == nullptr) {
        error = std::string("cannot make the model pipelines: ") + SDL_GetError();
        return false;
    }
    return true;
}

bool Gpu3D::make_defaults(std::string& error) {
    SDL_GPUSamplerCreateInfo sampler{};
    sampler.min_filter = SDL_GPU_FILTER_LINEAR;
    sampler.mag_filter = SDL_GPU_FILTER_LINEAR;
    sampler.mipmap_mode = SDL_GPU_SAMPLERMIPMAPMODE_LINEAR;
    sampler.address_mode_u = SDL_GPU_SAMPLERADDRESSMODE_REPEAT;
    sampler.address_mode_v = SDL_GPU_SAMPLERADDRESSMODE_REPEAT;
    sampler.address_mode_w = SDL_GPU_SAMPLERADDRESSMODE_REPEAT;
    sampler.max_lod = 1000.0F;
    sampler_ = SDL_CreateGPUSampler(device_, &sampler);
    SDL_GPUTextureCreateInfo info{};
    info.type = SDL_GPU_TEXTURETYPE_2D;
    info.format = SDL_GPU_TEXTUREFORMAT_R8G8B8A8_UNORM;
    info.usage = SDL_GPU_TEXTUREUSAGE_SAMPLER;
    info.width = 1U;
    info.height = 1U;
    info.layer_count_or_depth = 1U;
    info.num_levels = 1U;
    white_ = SDL_CreateGPUTexture(device_, &info);
    const SDL_GPUTransferBufferCreateInfo transfer_info{SDL_GPU_TRANSFERBUFFERUSAGE_UPLOAD, 4U, 0U};
    SDL_GPUTransferBuffer* transfer = SDL_CreateGPUTransferBuffer(device_, &transfer_info);
    SDL_GPUCommandBuffer* command = SDL_AcquireGPUCommandBuffer(device_);
    void* bytes =
        transfer != nullptr ? SDL_MapGPUTransferBuffer(device_, transfer, false) : nullptr;
    bool done = sampler_ != nullptr && white_ != nullptr && command != nullptr && bytes != nullptr;
    if (bytes != nullptr) {
        const std::uint32_t white = 0xFFFFFFFFU;
        SDL_memcpy(bytes, &white, sizeof white);
        SDL_UnmapGPUTransferBuffer(device_, transfer);
    }
    if (done) {
        SDL_GPUCopyPass* copy = SDL_BeginGPUCopyPass(command);
        const SDL_GPUTextureTransferInfo from{transfer, 0U, 1U, 1U};
        SDL_GPUTextureRegion to{};
        to.texture = white_;
        to.w = 1U;
        to.h = 1U;
        to.d = 1U;
        SDL_UploadToGPUTexture(copy, &from, &to, false);
        SDL_EndGPUCopyPass(copy);
        done = SDL_SubmitGPUCommandBuffer(command);
    } else if (command != nullptr) {
        SDL_CancelGPUCommandBuffer(command);
    }
    if (transfer != nullptr) {
        SDL_ReleaseGPUTransferBuffer(device_, transfer);
    }
    if (!done) {
        error = std::string("cannot make the model textures: ") + SDL_GetError();
    }
    return done;
}

bool Gpu3D::make_model(GpuModel& made, const ModelAsset& asset, SDL_GPUCopyPass* copy,
                       std::vector<SDL_GPUTransferBuffer*>& transfers) {
    const app::ModelData& model = *asset.data;
    const auto vertex_bytes =
        static_cast<std::uint32_t>(model.vertices.size() * sizeof(app::ModelVertex));
    const auto index_bytes =
        static_cast<std::uint32_t>(model.indices.size() * sizeof(std::uint32_t));
    std::uint32_t picture_bytes = 0U;
    for (const Picture& picture : asset.pictures) {
        picture_bytes += static_cast<std::uint32_t>(picture.rgba.size());
    }
    const SDL_GPUTransferBufferCreateInfo transfer_info{
        SDL_GPU_TRANSFERBUFFERUSAGE_UPLOAD, vertex_bytes + index_bytes + picture_bytes, 0U};
    SDL_GPUTransferBuffer* transfer = SDL_CreateGPUTransferBuffer(device_, &transfer_info);
    if (transfer == nullptr) {
        return false;
    }
    transfers.push_back(transfer);
    auto* bytes = static_cast<std::uint8_t*>(SDL_MapGPUTransferBuffer(device_, transfer, false));
    const SDL_GPUBufferCreateInfo vertex_info{SDL_GPU_BUFFERUSAGE_VERTEX, vertex_bytes, 0U};
    const SDL_GPUBufferCreateInfo index_info{SDL_GPU_BUFFERUSAGE_INDEX, index_bytes, 0U};
    made.vertices = SDL_CreateGPUBuffer(device_, &vertex_info);
    made.indices = SDL_CreateGPUBuffer(device_, &index_info);
    if (bytes == nullptr || made.vertices == nullptr || made.indices == nullptr) {
        return false;
    }
    SDL_memcpy(bytes, model.vertices.data(), vertex_bytes);
    SDL_memcpy(bytes + vertex_bytes, model.indices.data(), index_bytes);
    std::uint32_t offset = vertex_bytes + index_bytes;
    for (const Picture& picture : asset.pictures) {
        SDL_memcpy(bytes + offset, picture.rgba.data(), picture.rgba.size());
        offset += static_cast<std::uint32_t>(picture.rgba.size());
    }
    SDL_UnmapGPUTransferBuffer(device_, transfer);
    const SDL_GPUTransferBufferLocation vertex_from{transfer, 0U};
    const SDL_GPUBufferRegion vertex_to{made.vertices, 0U, vertex_bytes};
    SDL_UploadToGPUBuffer(copy, &vertex_from, &vertex_to, false);
    const SDL_GPUTransferBufferLocation index_from{transfer, vertex_bytes};
    const SDL_GPUBufferRegion index_to{made.indices, 0U, index_bytes};
    SDL_UploadToGPUBuffer(copy, &index_from, &index_to, false);
    offset = vertex_bytes + index_bytes;
    std::size_t index = 0;
    for (const Picture& picture : asset.pictures) {
        // A base colour is written as screen colours, read as light; the rest is numbers.
        const bool colours = std::ranges::any_of(model.materials, [index](const auto& material) {
            return material.base_texture == static_cast<int>(index);
        });
        index += 1U;
        SDL_GPUTextureCreateInfo info{};
        info.type = SDL_GPU_TEXTURETYPE_2D;
        info.format = colours ? SDL_GPU_TEXTUREFORMAT_R8G8B8A8_UNORM_SRGB
                              : SDL_GPU_TEXTUREFORMAT_R8G8B8A8_UNORM;
        info.usage = SDL_GPU_TEXTUREUSAGE_SAMPLER | SDL_GPU_TEXTUREUSAGE_COLOR_TARGET;
        info.width = static_cast<std::uint32_t>(picture.width);
        info.height = static_cast<std::uint32_t>(picture.height);
        info.layer_count_or_depth = 1U;
        info.num_levels = levels_of(picture.width, picture.height);
        SDL_GPUTexture* texture = SDL_CreateGPUTexture(device_, &info);
        made.textures.push_back(texture);
        if (texture != nullptr) {
            const SDL_GPUTextureTransferInfo from{transfer, offset, 0U, 0U};
            SDL_GPUTextureRegion to{};
            to.texture = texture;
            to.w = info.width;
            to.h = info.height;
            to.d = 1U;
            SDL_UploadToGPUTexture(copy, &from, &to, false);
        }
        offset += static_cast<std::uint32_t>(picture.rgba.size());
    }
    made.source = asset.data;
    return true;
}

bool Gpu3D::reserve_instances(std::size_t count) {
    if (count <= instance_capacity_) {
        return true;
    }
    while (instance_capacity_ < count) {
        instance_capacity_ = std::max(instance_capacity_ * 2U, 256U);
    }
    if (instances_ != nullptr) {
        SDL_ReleaseGPUBuffer(device_, instances_);
    }
    if (instance_transfer_ != nullptr) {
        SDL_ReleaseGPUTransferBuffer(device_, instance_transfer_);
    }
    const std::uint32_t size = instance_capacity_ * static_cast<std::uint32_t>(sizeof(Instance));
    const SDL_GPUBufferCreateInfo buffer_info{SDL_GPU_BUFFERUSAGE_VERTEX, size, 0U};
    const SDL_GPUTransferBufferCreateInfo transfer_info{SDL_GPU_TRANSFERBUFFERUSAGE_UPLOAD, size,
                                                        0U};
    instances_ = SDL_CreateGPUBuffer(device_, &buffer_info);
    instance_transfer_ = SDL_CreateGPUTransferBuffer(device_, &transfer_info);
    if (instances_ == nullptr || instance_transfer_ == nullptr) {
        instance_capacity_ = 0U;
        return false;
    }
    return true;
}

bool Gpu3D::upload(SDL_GPUCommandBuffer* command, const Frame3D& frame) {
    const std::vector<Instance> copies = gather(frame);
    if (copies.empty()) {
        return true;
    }
    const ModelAssets& assets = *frame.assets;
    if (models_.size() < assets.size()) {
        models_.resize(assets.size());
    }
    if (!reserve_instances(copies.size())) {
        return false;
    }
    const auto copy_bytes = static_cast<std::uint32_t>(copies.size() * sizeof(Instance));
    void* bytes = SDL_MapGPUTransferBuffer(device_, instance_transfer_, true);
    if (bytes == nullptr) {
        return false;
    }
    SDL_memcpy(bytes, copies.data(), copy_bytes);
    SDL_UnmapGPUTransferBuffer(device_, instance_transfer_);

    SDL_GPUCopyPass* copy = SDL_BeginGPUCopyPass(command);
    std::vector<SDL_GPUTexture*> to_shrink;
    bool made_all = true;
    for (const Batch& batch : batches_) {
        GpuModel& made = models_[static_cast<std::size_t>(batch.model)];
        const ModelAsset& asset = assets[static_cast<std::size_t>(batch.model)];
        if (made.source == asset.data) {
            continue;
        }
        release_model(made);
        made_all = make_model(made, asset, copy, pending_transfers_) && made_all;
        for (SDL_GPUTexture* texture : made.textures) {
            if (texture != nullptr) {
                to_shrink.push_back(texture);
            }
        }
    }
    const SDL_GPUTransferBufferLocation from{instance_transfer_, 0U};
    const SDL_GPUBufferRegion to{instances_, 0U, copy_bytes};
    SDL_UploadToGPUBuffer(copy, &from, &to, true);
    SDL_EndGPUCopyPass(copy);
    for (SDL_GPUTexture* texture : to_shrink) {
        SDL_GenerateMipmapsForGPUTexture(command, texture);
    }
    return made_all;
}

namespace {

/// A shape or a copy of a model seen through, and how far from the eye it is.
struct Far {
    bool in_view = false;
    float distance = 0.0F;
    const app::MeshCommand* mesh = nullptr;
    const app::ModelCommand* copy = nullptr;
};

/// What a frame draws, in the order it is drawn.
struct Sorted {
    /// The solid copies, model after model, each model's in the order they were asked for; what
    /// is held in view after the world, by angle of view.
    std::vector<const app::ModelCommand*> solid;
    /// What is seen through, shapes and copies together: the world's then what is held in view,
    /// each the farthest first.
    std::vector<Far> through;
};

float distance_of(const Mat4& place, const Frame3D& frame) {
    return length(Vec3{place.at(0, 3), place.at(1, 3), place.at(2, 3)} - frame.view.eye);
}

/// The shapes partly seen through: the alpha of their colour is below the whole and above none.
void sort_meshes(const Frame3D& frame, Sorted& sorted) {
    if (frame.meshes == nullptr) {
        return;
    }
    for (const app::MeshCommand& mesh : *frame.meshes) {
        const std::uint32_t alpha = mesh.color & 0xFFU;
        if (alpha > 0U && alpha < 0xFFU) {
            sorted.through.push_back({false, distance_of(mesh.model, frame), &mesh, nullptr});
        }
    }
}

/// The copies that can be drawn, solid or seen through.
void sort_models(const Frame3D& frame, Sorted& sorted) {
    if (frame.models == nullptr || frame.assets == nullptr) {
        return;
    }
    for (const app::ModelCommand& drawn : *frame.models) {
        const auto index = static_cast<std::size_t>(drawn.model);
        if (drawn.model < 0 || index >= frame.assets->size() ||
            (*frame.assets)[index].data == nullptr || drawn.opacity <= 0.0F) {
            continue;
        }
        if (drawn.opacity < 1.0F) {
            sorted.through.push_back(
                {drawn.in_view, distance_of(drawn.transform, frame), nullptr, &drawn});
        } else {
            sorted.solid.push_back(&drawn);
        }
    }
}

/// Solid copies whose keys are equal are drawn together, by the order of the keys.
auto solid_key(const app::ModelCommand& drawn) {
    return std::tuple{drawn.in_view, drawn.in_view ? drawn.view_fov : 0.0F,
                      drawn.model,   drawn.hidden,
                      drawn.shadow,  drawn.pose >= 0};
}

Sorted sorted_of(const Frame3D& frame) {
    Sorted sorted;
    sort_meshes(frame, sorted);
    sort_models(frame, sorted);
    std::ranges::stable_sort(sorted.solid,
                             [](const app::ModelCommand* a, const app::ModelCommand* b) {
                                 return solid_key(*a) < solid_key(*b);
                             });
    std::ranges::stable_sort(sorted.through, [](const Far& a, const Far& b) {
        return a.in_view != b.in_view ? b.in_view : a.distance > b.distance;
    });
    return sorted;
}

} // namespace

void Gpu3D::gather_alike(const Frame3D& frame, std::span<const app::ModelCommand* const> alike,
                         bool blended, bool joins, std::vector<Instance>& copies) {
    const app::ModelCommand& drawn = *alike.front();
    const app::ModelData& model = *(*frame.assets)[static_cast<std::size_t>(drawn.model)].data;
    Batch batch{drawn.model,
                static_cast<std::uint32_t>(copies.size()),
                static_cast<std::uint32_t>(alike.size()),
                drawn.in_view,
                drawn.in_view ? drawn.view_fov : 0.0F,
                drawn.hidden,
                drawn.shadow,
                blended};
    if (pose_of(frame, drawn, model) == nullptr) {
        if (joins && !batches_.empty() && batches_.back().joins(batch)) {
            batches_.back().count += batch.count;
        } else {
            batches_.push_back(batch);
        }
        for (const app::ModelCommand* copy : alike) {
            copies.push_back(instance_of(*copy, copy->transform, film_));
        }
        return;
    }
    // Node after node, each drawn once for all the copies.
    for (std::size_t node = 0; node < model.nodes.size(); node += 1U) {
        batch.node = static_cast<int>(node);
        if (model.drawn_parts(batch.hidden, batch.node).empty()) {
            continue;
        }
        batch.first = static_cast<std::uint32_t>(copies.size());
        for (const app::ModelCommand* copy : alike) {
            const Mat4* pose = pose_of(frame, *copy, model);
            const Mat4 place = pose == nullptr
                                   ? copy->transform
                                   : copy->transform * std::span(pose, model.nodes.size())[node];
            copies.push_back(instance_of(*copy, place, film_));
        }
        batches_.push_back(batch);
    }
}

std::vector<Instance> Gpu3D::gather(const Frame3D& frame) {
    batches_.clear();
    blended_.clear();
    const Sorted sorted = sorted_of(frame);

    std::vector<Instance> copies;
    copies.reserve(sorted.solid.size() + sorted.through.size());
    const std::span<const app::ModelCommand* const> solid(sorted.solid);
    for (std::size_t first = 0; first < solid.size();) {
        std::size_t last = first + 1U;
        while (last < solid.size() && solid_key(*solid[last]) == solid_key(*solid[first])) {
            last += 1U;
        }
        gather_alike(frame, solid.subspan(first, last - first), false, false, copies);
        first = last;
    }
    // Copies that follow each other in the order of distance are still drawn together.
    bool after_copy = false;
    for (const Far& seen : sorted.through) {
        if (seen.mesh != nullptr) {
            blended_.push_back({seen.mesh, 0U, false});
            after_copy = false;
            continue;
        }
        const std::size_t before = batches_.size();
        gather_alike(frame, std::span(&seen.copy, 1U), true, after_copy, copies);
        for (std::size_t made = before; made < batches_.size(); made += 1U) {
            blended_.push_back({nullptr, made, seen.in_view});
        }
        after_copy = true;
    }
    return copies;
}

void Gpu3D::draw_mesh(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass,
                      const app::MeshCommand& mesh, const Mat4& view_projection) const {
    const auto found = shapes_.find(mesh.shape);
    if (found == shapes_.end()) {
        return;
    }
    const SDL_GPUBufferBinding binding{found->second.buffer, 0U};
    SDL_BindGPUVertexBuffers(pass, 0U, &binding, 1U);
    const ObjectUniforms object{view_projection, mesh.model, normal_matrix(mesh.model)};
    SDL_PushGPUVertexUniformData(command, 0U, &object, sizeof(object));
    const float opacity = static_cast<float>(mesh.color & 0xFFU) / 255.0F;
    const MaterialUniforms material{four(light_of(mesh.color, film_), opacity),
                                    four(light_of(mesh.glow, film_), mesh.lit ? 1.0F : 0.0F)};
    SDL_PushGPUFragmentUniformData(command, 1U, &material, sizeof(material));
    SDL_DrawGPUPrimitives(pass, found->second.vertices, 1U, 0U, 0U);
}

void Gpu3D::bind_shapes(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass,
                        SDL_GPUGraphicsPipeline* pipeline) const {
    SDL_BindGPUGraphicsPipeline(pass, pipeline);
    SDL_PushGPUFragmentUniformData(command, 0U, scene_.data(),
                                   static_cast<std::uint32_t>(sizeof(scene_)));
    const SDL_GPUTextureSamplerBinding shade_map{shadow_atlas_, shadow_sampler_};
    SDL_BindGPUFragmentSamplers(pass, 0U, &shade_map, 1U);
}

void Gpu3D::draw_meshes(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass,
                        const Frame3D& frame, const Mat4& view_projection) const {
    if (frame.meshes == nullptr) {
        return;
    }
    bind_shapes(command, pass, mesh_pipeline_);
    for (const app::MeshCommand& mesh : *frame.meshes) {
        if ((mesh.color & 0xFFU) == 0xFFU) {
            draw_mesh(command, pass, mesh, view_projection);
        }
    }
}

void Gpu3D::draw_batch(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass, const Frame3D& frame,
                       const Batch& batch, const Mat4& view_projection, float aspect) const {
    const GpuModel& made = models_[static_cast<std::size_t>(batch.model)];
    if (made.vertices == nullptr || made.indices == nullptr) {
        return;
    }
    const ViewUniforms view{batch.in_view ? frame.view.in_view_projection(aspect, batch.fov)
                                          : view_projection};
    const app::ModelData& model = *made.source;
    const std::array<SDL_GPUBufferBinding, 2> buffers{
        {{made.vertices, 0U},
         {instances_, batch.first * static_cast<std::uint32_t>(sizeof(Instance))}}};
    SDL_GPUGraphicsPipeline* bound = nullptr;
    for (const app::ModelPart& part : model.drawn_parts(batch.hidden, batch.node)) {
        const app::ModelMaterial& material = model.materials[part.material];
        SDL_GPUGraphicsPipeline* const solid =
            material.double_sided ? model_two_sided_ : model_pipeline_;
        SDL_GPUGraphicsPipeline* const through =
            material.double_sided ? model_blended_two_sided_ : model_blended_;
        SDL_GPUGraphicsPipeline* const pipeline = batch.blended ? through : solid;
        if (pipeline != bound) {
            SDL_BindGPUGraphicsPipeline(pass, pipeline);
            SDL_PushGPUFragmentUniformData(command, 0U, scene_.data(),
                                           static_cast<std::uint32_t>(sizeof(scene_)));
            bound = pipeline;
        }
        SDL_PushGPUVertexUniformData(command, 0U, &view, sizeof(view));
        SDL_BindGPUVertexBuffers(pass, 0U, buffers.data(), 2U);
        const SDL_GPUBufferBinding indices{made.indices, 0U};
        SDL_BindGPUIndexBuffer(pass, &indices, SDL_GPU_INDEXELEMENTSIZE_32BIT);
        const std::array<SDL_GPUTextureSamplerBinding, 3> samplers{
            {{texture_of(made, material.base_texture), sampler_},
             {texture_of(made, material.metal_rough_texture), sampler_},
             {shadow_atlas_, shadow_sampler_}}};
        SDL_BindGPUFragmentSamplers(pass, 0U, samplers.data(), 3U);
        const ModelMaterialUniforms uniforms = material_uniforms(material, film_);
        SDL_PushGPUFragmentUniformData(command, 1U, &uniforms, sizeof(uniforms));
        SDL_DrawGPUIndexedPrimitives(pass, part.count, batch.count, part.first, 0, 0U);
    }
}

namespace {

/// What is held in view has the nearest depths to itself: always over the world.
void hold_in_view(SDL_GPURenderPass* pass, Size size) {
    const SDL_GPUViewport held{0.0F, 0.0F, size.width, size.height, 0.0F, world_depth_from};
    SDL_SetGPUViewport(pass, &held);
}

} // namespace

void Gpu3D::draw_models(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass,
                        const Frame3D& frame, const Mat4& view_projection, Size size,
                        bool in_view) const {
    for (const Batch& batch : batches_) {
        if (batch.blended || batch.in_view != in_view) {
            continue;
        }
        if (in_view) {
            hold_in_view(pass, size);
        }
        draw_batch(command, pass, frame, batch, view_projection, size.width / size.height);
    }
}

void Gpu3D::draw_blended(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass,
                         const Frame3D& frame, const Mat4& view_projection, Size size,
                         bool in_view) const {
    bool shapes_bound = false;
    for (const Through& seen : blended_) {
        if (seen.in_view != in_view) {
            continue;
        }
        if (in_view) {
            hold_in_view(pass, size);
        }
        if (seen.mesh == nullptr) {
            draw_batch(command, pass, frame, batches_[seen.batch], view_projection,
                       size.width / size.height);
            shapes_bound = false;
            continue;
        }
        if (!shapes_bound) {
            bind_shapes(command, pass, mesh_blended_);
            shapes_bound = true;
        }
        draw_mesh(command, pass, *seen.mesh, view_projection);
    }
}

std::string Gpu3D::driver() const {
    const char* name = SDL_GetGPUDeviceDriver(device_);
    return name == nullptr ? std::string() : std::string(name);
}

SDL_GPUTexture* Gpu3D::texture_of(const GpuModel& model, int picture) const noexcept {
    const auto index = static_cast<std::size_t>(picture);
    return picture >= 0 && index < model.textures.size() && model.textures[index] != nullptr
               ? model.textures[index]
               : white_;
}

void Gpu3D::draw_waters(SDL_GPUCommandBuffer* command, SDL_GPURenderPass* pass,
                        const Frame3D& frame, const Mat4& view_projection) const {
    if (frame.waters == nullptr || frame.waters->empty()) {
        return;
    }
    WaterFrame water;
    water.view_projection = view_projection;
    water.eye = frame.view.eye;
    water.z_far = frame.view.z_far;
    water.film = film_;
    water.mirror_land = frame.quality >= 2;
    water.scene = std::as_bytes(std::span(scene_));
    water.shadow = {shadow_atlas_, shadow_sampler_};
    water_.draw(command, pass, *frame.waters, water);
}

bool Gpu3D::make_pipelines(std::string& error) {
    SDL_GPUShader* mesh_vertex =
        make_shader(device_, SDL_GPU_SHADERSTAGE_VERTEX, shaders::mesh_vert_spv,
                    shaders::mesh_vert_dxbc, shaders::mesh_vert_msl, 1U);
    SDL_GPUShader* mesh_fragment =
        make_shader(device_, SDL_GPU_SHADERSTAGE_FRAGMENT, shaders::mesh_frag_spv,
                    shaders::mesh_frag_dxbc, shaders::mesh_frag_msl, 2U, 1U);
    SDL_GPUShader* sky_vertex =
        make_shader(device_, SDL_GPU_SHADERSTAGE_VERTEX, shaders::sky_vert_spv,
                    shaders::sky_vert_dxbc, shaders::sky_vert_msl, 0U);
    SDL_GPUShader* sky_fragment =
        make_shader(device_, SDL_GPU_SHADERSTAGE_FRAGMENT, shaders::sky_frag_spv,
                    shaders::sky_frag_dxbc, shaders::sky_frag_msl, 1U);
    const auto release = [this](SDL_GPUShader* shader) {
        if (shader != nullptr) {
            SDL_ReleaseGPUShader(device_, shader);
        }
    };
    if (mesh_vertex == nullptr || mesh_fragment == nullptr || sky_vertex == nullptr ||
        sky_fragment == nullptr) {
        error = std::string("cannot make the 3D shaders: ") + SDL_GetError();
        for (SDL_GPUShader* shader : {mesh_vertex, mesh_fragment, sky_vertex, sky_fragment}) {
            release(shader);
        }
        return false;
    }

    SDL_GPUColorTargetDescription color{};
    color.format = light_format;
    SDL_GPUGraphicsPipelineCreateInfo info{};
    info.primitive_type = SDL_GPU_PRIMITIVETYPE_TRIANGLELIST;
    info.multisample_state.sample_count = samples_;
    info.target_info.color_target_descriptions = &color;
    info.target_info.num_color_targets = 1U;
    info.target_info.depth_stencil_format = depth_format_;
    info.target_info.has_depth_stencil_target = true;

    // The sky: no vertex buffer, behind everything, never culled.
    info.vertex_shader = sky_vertex;
    info.fragment_shader = sky_fragment;
    info.rasterizer_state.cull_mode = SDL_GPU_CULLMODE_NONE;
    info.depth_stencil_state.enable_depth_test = false;
    info.depth_stencil_state.enable_depth_write = false;
    sky_pipeline_ = SDL_CreateGPUGraphicsPipeline(device_, &info);

    // The shapes: a position and a normal a corner, back faces culled, a depth test.
    SDL_GPUVertexBufferDescription buffer{};
    buffer.slot = 0U;
    buffer.pitch = sizeof(Vertex3);
    buffer.input_rate = SDL_GPU_VERTEXINPUTRATE_VERTEX;
    std::array<SDL_GPUVertexAttribute, 2> attributes{};
    attributes[0] = {0U, 0U, SDL_GPU_VERTEXELEMENTFORMAT_FLOAT3, 0U};
    attributes[1] = {1U, 0U, SDL_GPU_VERTEXELEMENTFORMAT_FLOAT3,
                     static_cast<std::uint32_t>(offsetof(Vertex3, normal))};
    info.vertex_shader = mesh_vertex;
    info.fragment_shader = mesh_fragment;
    info.vertex_input_state.vertex_buffer_descriptions = &buffer;
    info.vertex_input_state.num_vertex_buffers = 1U;
    info.vertex_input_state.vertex_attributes = attributes.data();
    info.vertex_input_state.num_vertex_attributes = static_cast<std::uint32_t>(attributes.size());
    info.rasterizer_state.cull_mode = SDL_GPU_CULLMODE_BACK;
    info.rasterizer_state.front_face = SDL_GPU_FRONTFACE_COUNTER_CLOCKWISE;
    info.depth_stencil_state.enable_depth_test = true;
    info.depth_stencil_state.enable_depth_write = true;
    info.depth_stencil_state.compare_op = SDL_GPU_COMPAREOP_LESS_OR_EQUAL;
    mesh_pipeline_ = SDL_CreateGPUGraphicsPipeline(device_, &info);
    see_through(color, info);
    mesh_blended_ = SDL_CreateGPUGraphicsPipeline(device_, &info);

    for (SDL_GPUShader* shader : {mesh_vertex, mesh_fragment, sky_vertex, sky_fragment}) {
        release(shader);
    }
    if (sky_pipeline_ == nullptr || mesh_pipeline_ == nullptr || mesh_blended_ == nullptr) {
        error = std::string("cannot make the 3D pipelines: ") + SDL_GetError();
        return false;
    }
    return true;
}

bool Gpu3D::upload_shapes(std::string& error) {
    constexpr std::array<app::Shape3D, 5> all{app::Shape3D::Box, app::Shape3D::Sphere,
                                              app::Shape3D::Cylinder, app::Shape3D::Cone,
                                              app::Shape3D::Ramp};
    std::vector<std::vector<Vertex3>> made;
    std::uint32_t total = 0;
    for (const app::Shape3D shape : all) {
        made.push_back(unit_shape(shape, 1));
        total += static_cast<std::uint32_t>(made.back().size() * sizeof(Vertex3));
    }
    SDL_GPUTransferBufferCreateInfo transfer_info{};
    transfer_info.usage = SDL_GPU_TRANSFERBUFFERUSAGE_UPLOAD;
    transfer_info.size = total;
    SDL_GPUTransferBuffer* transfer = SDL_CreateGPUTransferBuffer(device_, &transfer_info);
    if (transfer == nullptr) {
        error = std::string("cannot upload the 3D shapes: ") + SDL_GetError();
        return false;
    }
    auto* bytes = static_cast<std::uint8_t*>(SDL_MapGPUTransferBuffer(device_, transfer, false));
    SDL_GPUCommandBuffer* command = SDL_AcquireGPUCommandBuffer(device_);
    if (bytes == nullptr || command == nullptr) {
        error = std::string("cannot upload the 3D shapes: ") + SDL_GetError();
        SDL_ReleaseGPUTransferBuffer(device_, transfer);
        return false;
    }
    SDL_GPUCopyPass* copy = SDL_BeginGPUCopyPass(command);
    std::uint32_t offset = 0;
    for (std::size_t i = 0; i < all.size(); i += 1U) {
        const auto size = static_cast<std::uint32_t>(made[i].size() * sizeof(Vertex3));
        SDL_memcpy(bytes + offset, made[i].data(), size);
        SDL_GPUBufferCreateInfo buffer_info{};
        buffer_info.usage = SDL_GPU_BUFFERUSAGE_VERTEX;
        buffer_info.size = size;
        SDL_GPUBuffer* buffer = SDL_CreateGPUBuffer(device_, &buffer_info);
        if (buffer != nullptr) {
            const SDL_GPUTransferBufferLocation from{transfer, offset};
            const SDL_GPUBufferRegion to{buffer, 0U, size};
            SDL_UploadToGPUBuffer(copy, &from, &to, false);
            // NOLINTNEXTLINE(cppcoreguidelines-pro-bounds-constant-array-index): i is in range.
            shapes_[all[i]] = Shape{buffer, static_cast<std::uint32_t>(made[i].size())};
        }
        offset += size;
    }
    SDL_UnmapGPUTransferBuffer(device_, transfer);
    SDL_EndGPUCopyPass(copy);
    const bool sent = SDL_SubmitGPUCommandBuffer(command);
    SDL_ReleaseGPUTransferBuffer(device_, transfer);
    if (!sent || shapes_.size() != all.size()) {
        error = std::string("cannot upload the 3D shapes: ") + SDL_GetError();
        return false;
    }
    return true;
}

void Gpu3D::release_targets() {
    if (texture_ != nullptr) {
        SDL_DestroyTexture(texture_);
        texture_ = nullptr;
    }
    release_bloom_targets();
    for (SDL_GPUTexture** texture : {&color_, &light_, &picture_, &depth_}) {
        if (*texture != nullptr) {
            SDL_ReleaseGPUTexture(device_, *texture);
            *texture = nullptr;
        }
    }
    width_ = 0;
    height_ = 0;
}

bool Gpu3D::make_targets(int width, int height) {
    if (width == width_ && height == height_ && texture_ != nullptr) {
        return true;
    }
    release_targets();
    SDL_GPUTextureCreateInfo info{};
    info.type = SDL_GPU_TEXTURETYPE_2D;
    info.width = static_cast<std::uint32_t>(width);
    info.height = static_cast<std::uint32_t>(height);
    info.layer_count_or_depth = 1U;
    info.num_levels = 1U;
    info.format = SDL_GPU_TEXTUREFORMAT_R8G8B8A8_UNORM;
    info.usage = SDL_GPU_TEXTUREUSAGE_COLOR_TARGET | SDL_GPU_TEXTUREUSAGE_SAMPLER;
    info.sample_count = SDL_GPU_SAMPLECOUNT_1;
    picture_ = SDL_CreateGPUTexture(device_, &info);
    info.format = light_format;
    light_ = SDL_CreateGPUTexture(device_, &info);
    if (samples_ != SDL_GPU_SAMPLECOUNT_1) {
        info.usage = SDL_GPU_TEXTUREUSAGE_COLOR_TARGET;
        info.sample_count = samples_;
        color_ = SDL_CreateGPUTexture(device_, &info);
    }
    info.format = depth_format_;
    info.usage = SDL_GPU_TEXTUREUSAGE_DEPTH_STENCIL_TARGET;
    info.sample_count = samples_;
    depth_ = SDL_CreateGPUTexture(device_, &info);
    if (picture_ == nullptr || light_ == nullptr || depth_ == nullptr ||
        !make_bloom_targets(width, height) ||
        (samples_ != SDL_GPU_SAMPLECOUNT_1 && color_ == nullptr)) {
        release_targets();
        return false;
    }
    // The picture, as a texture the 2D renderer draws: R8G8B8A8 is ABGR8888 as a 32-bit number.
    const SDL_PropertiesID props = SDL_CreateProperties();
    SDL_SetPointerProperty(props, SDL_PROP_TEXTURE_CREATE_GPU_TEXTURE_POINTER, picture_);
    SDL_SetNumberProperty(props, SDL_PROP_TEXTURE_CREATE_FORMAT_NUMBER, SDL_PIXELFORMAT_ABGR8888);
    SDL_SetNumberProperty(props, SDL_PROP_TEXTURE_CREATE_ACCESS_NUMBER, SDL_TEXTUREACCESS_STATIC);
    SDL_SetNumberProperty(props, SDL_PROP_TEXTURE_CREATE_WIDTH_NUMBER, width);
    SDL_SetNumberProperty(props, SDL_PROP_TEXTURE_CREATE_HEIGHT_NUMBER, height);
    texture_ = SDL_CreateTextureWithProperties(renderer_, props);
    SDL_DestroyProperties(props);
    if (texture_ == nullptr) {
        release_targets();
        return false;
    }
    SDL_SetTextureBlendMode(texture_, SDL_BLENDMODE_NONE);
    SDL_SetTextureScaleMode(texture_, SDL_SCALEMODE_LINEAR);
    width_ = width;
    height_ = height;
    return true;
}

SDL_Texture* Gpu3D::render(const Frame3D& frame3d, int width, int height) {
    if (width <= 0 || height <= 0 || !make_targets(width, height)) {
        return nullptr;
    }
    SDL_GPUCommandBuffer* command = SDL_AcquireGPUCommandBuffer(device_);
    if (command == nullptr) {
        return nullptr;
    }
    const app::View3D& view = frame3d.view;
    const app::Scene3D& scene = frame3d.scene;
    const float aspect = static_cast<float>(width) / static_cast<float>(height);
    const Mat4 view_projection = view.view_projection(aspect);
    // The sun's shadows, as fine as the player's quality asks.
    const Quality quality = quality_of(frame3d.quality);
    const bool shadows = quality.cascades > 0 && scene.shadows && scene.sun_intensity > 0.0F;
    const int cascade_count = shadows ? quality.cascades : 0;
    if (!make_shadow_atlas(shadows ? quality.resolution : 1)) {
        SDL_CancelGPUCommandBuffer(command);
        return nullptr;
    }
    const std::vector<app::ShadowCascade> cascades = app::shadow_cascades(
        view, aspect, scene.sun_direction,
        app::ShadowSettings{cascade_count, shadow_resolution_, scene.shadow_distance});
    const SceneUniforms frame =
        scene_uniforms(scene, frame3d.effects.film, view, view_projection, cascades,
                       scene.shadow_softness / static_cast<float>(shadow_resolution_ * 2),
                       scene.shadow_softness / static_cast<float>(shadow_resolution_ * 2));
    static_assert(sizeof(SceneUniforms) == 848U, "the layout of scene.hlsli");
    static_assert(sizeof(SceneUniforms) == sizeof(scene_), "the copy kept for the models");
    SDL_memcpy(scene_.data(), &frame, sizeof(frame));
    film_ = frame3d.effects.film;
    const Size size{static_cast<float>(width), static_cast<float>(height)};
    if (frame3d.waters != nullptr &&
        !water_.upload(device_, command, *frame3d.waters, pending_transfers_)) {
        // NOLINTNEXTLINE(cppcoreguidelines-pro-type-vararg): how SDL writes its log.
        SDL_Log("3D: the grounds under the water could not be sent (%s)", SDL_GetError());
    }
    if (!upload(command, frame3d)) {
        // A model that could not be sent is not drawn; the rest of the frame still is.
        // NOLINTNEXTLINE(cppcoreguidelines-pro-type-vararg): how SDL writes its log.
        SDL_Log("3D: a model could not be sent to the graphics card (%s)", SDL_GetError());
    }

    draw_shadows(command, frame3d, cascades);

    SDL_GPUColorTargetInfo color{};
    const Vec3 horizon = light_of(scene.sky_horizon, frame3d.effects.film);
    color.clear_color = SDL_FColor{horizon.x, horizon.y, horizon.z, 1.0F};
    color.load_op = SDL_GPU_LOADOP_CLEAR;
    if (color_ != nullptr) {
        color.texture = color_;
        color.store_op = SDL_GPU_STOREOP_RESOLVE;
        color.resolve_texture = light_;
    } else {
        color.texture = light_;
        color.store_op = SDL_GPU_STOREOP_STORE;
    }
    SDL_GPUDepthStencilTargetInfo depth{};
    depth.texture = depth_;
    depth.clear_depth = 1.0F;
    depth.load_op = SDL_GPU_LOADOP_CLEAR;
    depth.store_op = SDL_GPU_STOREOP_DONT_CARE;
    depth.stencil_load_op = SDL_GPU_LOADOP_DONT_CARE;
    depth.stencil_store_op = SDL_GPU_STOREOP_DONT_CARE;
    SDL_GPURenderPass* pass = SDL_BeginGPURenderPass(command, &color, 1U, &depth);
    if (pass == nullptr) {
        SDL_CancelGPUCommandBuffer(command);
        return nullptr;
    }
    const SDL_GPUViewport world{
        0.0F, 0.0F, static_cast<float>(width), static_cast<float>(height), world_depth_from, 1.0F};
    SDL_SetGPUViewport(pass, &world);
    SDL_BindGPUGraphicsPipeline(pass, sky_pipeline_);
    SDL_PushGPUFragmentUniformData(command, 0U, &frame, sizeof(frame));
    SDL_DrawGPUPrimitives(pass, 3U, 1U, 0U, 0U);

    // What is solid, then the water, then what is seen through, the farthest first; last what is
    // held in view, over all of it.
    draw_meshes(command, pass, frame3d, view_projection);
    draw_models(command, pass, frame3d, view_projection, size, false);
    draw_waters(command, pass, frame3d, view_projection);
    draw_blended(command, pass, frame3d, view_projection, size, false);
    draw_models(command, pass, frame3d, view_projection, size, true);
    draw_blended(command, pass, frame3d, view_projection, size, true);
    SDL_EndGPURenderPass(pass);
    // Without the film image the glow is the whole picture's, as in 2D.
    const bool bloom = quality.bloom && frame3d.effects.film && frame3d.effects.bloom > 0.0F;
    if (bloom) {
        draw_bloom(command, frame3d.effects);
    }
    draw_final(command, frame3d.effects, bloom ? frame3d.effects.bloom : 0.0F);
    const bool sent = SDL_SubmitGPUCommandBuffer(command);
    for (SDL_GPUTransferBuffer* transfer : pending_transfers_) {
        SDL_ReleaseGPUTransferBuffer(device_, transfer);
    }
    pending_transfers_.clear();
    return sent ? texture_ : nullptr;
}

} // namespace ge::platform::sdl
