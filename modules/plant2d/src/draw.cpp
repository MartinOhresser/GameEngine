// The pictures of the plants, painted from their shapes while the game runs (Renderer::set_image)
// and shown by their sprites (sprite2d's MadePictures). Presentation only: nothing here is part
// of the world's state.

#include "ge/app/render.hpp"
#include "ge/mod/plant2d/plant2d.gen.hpp"
#include "ge/mod/plant2d/shape.hpp"
#include "ge/mod/sprite2d/made.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <map>
#include <utility>
#include <vector>

namespace ge::mod::plant2d {

namespace {

/// The most plant pictures painted in one frame (each is long to make), and the time a frame may
/// spend on them (at least one is painted).
constexpr std::size_t paints_a_frame = 6;
constexpr auto paint_time = std::chrono::microseconds(4000);

/// The pictures painted, by the link of their plant: its number, and the seed it shows.
struct Painted {
    struct Entry {
        int image = 0;
        std::uint32_t grown = 0;
    };
    std::map<std::uint64_t, Entry> of;
    void hash(Hasher& /*hasher*/) const noexcept {}
};

Painted& painted_of(ecs::World& world) {
    if (auto* painted = world.resource<Painted>(); painted != nullptr) {
        return *painted;
    }
    return world.insert_resource(Painted{});
}

/// A fixed number in [-1, 1] for a point of a lattice.
float speckle(std::int64_t x, std::int64_t y, std::uint32_t seed) {
    std::uint64_t value = (static_cast<std::uint64_t>(x) * 0x9E3779B97F4A7C15ULL) ^
                          (static_cast<std::uint64_t>(y) * 0xC2B2AE3D27D4EB4FULL) ^
                          (static_cast<std::uint64_t>(seed) * 0x165667B19E3779F9ULL);
    value ^= value >> 29U;
    value *= 0xBF58476D1CE4E5B9ULL;
    value ^= value >> 32U;
    return (static_cast<float>(value & 0xFFFFU) / 32767.5F) - 1.0F;
}

/// Smooth noise in [-1, 1]: one bump a unit either way.
float smooth_noise(float x, float y, std::uint32_t seed) {
    const float fx = std::floor(x);
    const float fy = std::floor(y);
    const auto ix = static_cast<std::int64_t>(fx);
    const auto iy = static_cast<std::int64_t>(fy);
    const float tx = x - fx;
    const float ty = y - fy;
    const float sx = tx * tx * (3.0F - (2.0F * tx));
    const float sy = ty * ty * (3.0F - (2.0F * ty));
    const float top = speckle(ix, iy, seed) + ((speckle(ix + 1, iy, seed) - speckle(ix, iy, seed)) * sx);
    const float bottom =
        speckle(ix, iy + 1, seed) + ((speckle(ix + 1, iy + 1, seed) - speckle(ix, iy + 1, seed)) * sx);
    return top + ((bottom - top) * sy);
}

/// Each value the mean of those within radius of it along one axis (outside: 0).
void box_blur(std::vector<float>& values, int columns, int rows, int radius, bool across) {
    const int length = across ? columns : rows;
    const int lines = across ? rows : columns;
    std::vector<float> line(static_cast<std::size_t>(length));
    const float count = static_cast<float>((2 * radius) + 1);
    for (int which = 0; which < lines; which += 1) {
        const auto at = [&](int k) -> float& {
            return values[static_cast<std::size_t>(across ? (which * columns) + k
                                                          : (k * columns) + which)];
        };
        float sum = 0.0F;
        for (int k = 0; k <= std::min(radius, length - 1); k += 1) {
            sum += at(k);
        }
        for (int k = 0; k < length; k += 1) {
            line[static_cast<std::size_t>(k)] = sum / count;
            if (k + radius + 1 < length) {
                sum += at(k + radius + 1);
            }
            if (k - radius >= 0) {
                sum -= at(k - radius);
            }
        }
        for (int k = 0; k < length; k += 1) {
            at(k) = line[static_cast<std::size_t>(k)];
        }
    }
}

std::uint32_t grey(float value, float alpha) {
    const auto v = static_cast<std::uint32_t>(std::lround(std::clamp(value, 0.0F, 255.0F)));
    const auto a = static_cast<std::uint32_t>(std::lround(std::clamp(alpha, 0.0F, 1.0F) * 255.0F));
    return (v << 24U) | (v << 16U) | (v << 8U) | a;
}

/// How much of each pixel the shape covers (all of it, and its wood alone).
void cover(const Shape& shape, const Box& box, std::vector<float>& alpha, std::vector<float>& wood) {
    for (const Stroke& stroke : shape.strokes) {
        const float reach = (std::max(stroke.w0, stroke.w1) * 0.5F) + box.unit;
        const auto column_of = [&box](float x) { return static_cast<int>(std::floor((x - box.left) / box.unit)); };
        const auto row_of = [&box](float y) { return static_cast<int>(std::floor((y - box.top) / box.unit)); };
        const int first_column = std::max(column_of(std::min(stroke.x0, stroke.x1) - reach), 0);
        const int last_column = std::min(column_of(std::max(stroke.x0, stroke.x1) + reach), box.columns - 1);
        const int first_row = std::max(row_of(std::min(stroke.y0, stroke.y1) - reach), 0);
        const int last_row = std::min(row_of(std::max(stroke.y0, stroke.y1) + reach), box.rows - 1);
        for (int row = first_row; row <= last_row; row += 1) {
            const float y = box.top + ((static_cast<float>(row) + 0.5F) * box.unit);
            for (int column = first_column; column <= last_column; column += 1) {
                const float x = box.left + ((static_cast<float>(column) + 0.5F) * box.unit);
                const float covered = coverage(stroke, x, y, box.unit);
                if (covered <= 0.0F) {
                    continue;
                }
                const auto index = static_cast<std::size_t>((row * box.columns) + column);
                alpha[index] = std::max(alpha[index], covered);
                if (!stroke.leaf) {
                    wood[index] = std::max(wood[index], covered);
                }
            }
        }
    }
}

/// The picture of a plant: a silhouette, its edges lighter (the light catches them), its wood
/// streaked along its length, fading under its foot (its roots go into the ground).
std::vector<std::uint32_t> paint(const Plant& plant, const Shape& shape, const Box& box) {
    const auto size = static_cast<std::size_t>(box.columns) * static_cast<std::size_t>(box.rows);
    std::vector<float> alpha(size, 0.0F);
    std::vector<float> wood(size, 0.0F);
    cover(shape, box, alpha, wood);
    const float depth = std::max(shape.depth, box.unit);
    for (int row = 0; row < box.rows; row += 1) {
        const float y = box.top + ((static_cast<float>(row) + 0.5F) * box.unit);
        if (y <= 0.0F) {
            continue;
        }
        const float fade = std::pow(std::clamp(1.0F - (y / depth), 0.0F, 1.0F), 1.5F);
        for (int column = 0; column < box.columns; column += 1) {
            alpha[static_cast<std::size_t>((row * box.columns) + column)] *= fade;
        }
    }
    // Its edges: where it is more solid than around it (about two units in).
    std::vector<float> around = alpha;
    const int radius = std::max(1, static_cast<int>(std::lround(1.2F / box.unit)));
    for (int pass = 0; pass < 2; pass += 1) {
        box_blur(around, box.columns, box.rows, radius, true);
        box_blur(around, box.columns, box.rows, radius, false);
    }
    std::vector<std::uint32_t> out(size, 0U);
    for (int row = 0; row < box.rows; row += 1) {
        for (int column = 0; column < box.columns; column += 1) {
            const auto index = static_cast<std::size_t>((row * box.columns) + column);
            if (alpha[index] <= 0.0F) {
                continue;
            }
            const float rim = std::clamp((alpha[index] - around[index]) * 2.0F, 0.0F, 1.0F);
            // Bark: long streaks, a few units across, many along.
            const float x = box.left + (static_cast<float>(column) * box.unit);
            const float y = box.top + (static_cast<float>(row) * box.unit);
            const float grain = smooth_noise(x / 5.0F, y / 32.0F, plant.grown) * 1.5F;
            const float value = static_cast<float>(plant.shade) +
                                (static_cast<float>(plant.rim) * rim) +
                                (plant.grain * grain * wood[index] * (1.0F - rim));
            out[index] = grey(value, alpha[index]);
        }
    }
    return out;
}

/// Forgets the pictures of plants that are gone (or no longer plants).
void forget_gone(ecs::World& world, app::Renderer& renderer, Painted& painted,
                 sprite2d::MadePictures& made) {
    for (auto entry = painted.of.begin(); entry != painted.of.end();) {
        const ecs::Entity entity = ecs::Entity::from_link(entry->first);
        if (world.is_alive(entity) && world.has<Plant>(entity)) {
            ++entry;
            continue;
        }
        if (entry->second.image != 0) {
            renderer.drop_image(entry->second.image);
        }
        made.of_entity.erase(entry->first);
        entry = painted.of.erase(entry);
    }
}

} // namespace

void draw(ecs::World& world) {
    const auto* backend = world.resource<app::RenderBackend>();
    if (backend == nullptr || !backend->renderer().makes_images()) {
        return;
    }
    app::Renderer& renderer = backend->renderer();
    Painted& painted = painted_of(world);
    sprite2d::MadePictures& made = sprite2d::made_pictures(world);
    forget_gone(world, renderer, painted, made);
    // The plants whose picture is not (or no longer) the one they grew: hidden until painted,
    // the nearest to the view first.
    const auto* view = world.resource<app::CameraView>();
    std::vector<std::pair<float, ecs::Entity>> waiting;
    world.each<const Plant, const transform2d::Position>(
        [&](ecs::Entity entity, const Plant& plant, const transform2d::Position& position) {
            if (plant.grown == 0U || painted.of[entity.to_link()].grown == plant.grown) {
                return;
            }
            made.of_entity[entity.to_link()] = 0;
            const float dx = view == nullptr ? 0.0F : position.x - view->x;
            const float dy = view == nullptr ? 0.0F : position.y - view->y;
            waiting.emplace_back((dx * dx) + (dy * dy), entity);
        });
    std::stable_sort(waiting.begin(), waiting.end(),
                     [](const auto& a, const auto& b) { return a.first < b.first; });
    waiting.resize(std::min(waiting.size(), paints_a_frame));
    const auto start = std::chrono::steady_clock::now();
    for (std::size_t index = 0; index < waiting.size(); index += 1U) {
        if (index > 0U && std::chrono::steady_clock::now() - start > paint_time) {
            break;
        }
        const ecs::Entity entity = waiting[index].second;
        const Plant& plant = *world.get<Plant>(entity);
        const Shape shape = grow_shape(plant, plant.grown);
        const Box box = box_of(shape, plant.pixels);
        Painted::Entry& entry = painted.of[entity.to_link()];
        if (entry.image == 0) {
            entry.image = made.take();
        }
        renderer.set_image(entry.image, box.columns, box.rows, paint(plant, shape, box), true);
        entry.grown = plant.grown;
        made.of_entity[entity.to_link()] = entry.image;
    }
}

} // namespace ge::mod::plant2d
