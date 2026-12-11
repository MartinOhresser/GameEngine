// The pictures of the plants, painted from their shapes while the game runs (Renderer::set_image)
// and shown by their sprites (sprite2d's MadePictures). Presentation only: nothing here is part
// of the world's state.

#include "ge/app/render.hpp"
#include "ge/mod/cellbody2d/cellbody2d.gen.hpp"
#include "ge/mod/cellbody2d/cells.hpp"
#include "ge/mod/plant2d/plant2d.gen.hpp"
#include "ge/mod/plant2d/shape.hpp"
#include "paint.hpp"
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
        std::uint32_t colours = 0; ///< The colours it shows (colour_key).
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
    // The colours every plant shows at least (its Palettes).
    Palette palette;
    world.each<const Palette>([&palette](ecs::Entity /*entity*/, const Palette& one) {
        palette.wood_colour = std::max(palette.wood_colour, one.wood_colour);
        palette.leaf_colour = std::max(palette.leaf_colour, one.leaf_colour);
        palette.glow_colour = std::max(palette.glow_colour, one.glow_colour);
    });
    const auto shown = [&palette](const Plant& plant) {
        Plant seen = plant;
        seen.wood_colour = std::max(seen.wood_colour, palette.wood_colour);
        seen.leaf_colour = std::max(seen.leaf_colour, palette.leaf_colour);
        seen.glow_colour = std::max(seen.glow_colour, palette.glow_colour);
        return seen;
    };
    // The plants whose picture is not (or no longer) the one they grew: hidden until painted,
    // the nearest to the view first.
    const auto* view = world.resource<app::CameraView>();
    std::vector<std::pair<float, ecs::Entity>> waiting;
    world.each<const Plant, const transform2d::Position>(
        [&](ecs::Entity entity, const Plant& plant, const transform2d::Position& position) {
            const Painted::Entry& entry = painted.of[entity.to_link()];
            const bool new_shape = entry.grown != plant.grown;
            if (plant.grown == 0U || (!new_shape && entry.colours == colour_key(shown(plant)))) {
                return;
            }
            // (A new shape hides the old picture; new colours only show over it when painted.)
            if (new_shape && !world.has<cellbody2d::Body>(entity)) {
                made.of_entity[entity.to_link()] = 0;
            }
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
        const Plant plant = shown(*world.get<Plant>(entity));
        const Shape shape = grow_shape(plant, plant.grown);
        Painted::Entry& entry = painted.of[entity.to_link()];
        // Made of cells: its picture goes with them, as many pixels a cell side as they want.
        if (const auto* body = world.get<cellbody2d::Body>(entity); body != nullptr) {
            const auto detail = static_cast<int>(std::max(body->detail, 1U));
            Box box = box_of(shape, 1.0F / std::max(body->cell, 0.05F));
            box.unit /= static_cast<float>(detail);
            box.columns *= detail;
            box.rows *= detail;
            // (New colours on the same shape: over what is left of it, if it was cut.)
            if (entry.grown == plant.grown) {
                cellbody2d::show_again(world, entity, detail, paint(plant, shape, box), box.columns,
                                       box.left, box.top);
            } else {
                cellbody2d::show(world, entity, detail, paint(plant, shape, box));
            }
            entry.grown = plant.grown;
            entry.colours = colour_key(plant);
            continue;
        }
        const Box box = box_of(shape, plant.pixels);
        if (entry.image == 0) {
            entry.image = made.take();
        }
        renderer.set_image(entry.image, box.columns, box.rows, paint(plant, shape, box), true);
        entry.grown = plant.grown;
        entry.colours = colour_key(plant);
        made.of_entity[entity.to_link()] = entry.image;
    }
}

} // namespace ge::mod::plant2d
