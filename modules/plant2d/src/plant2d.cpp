#include "ge/core/random.hpp"
#include "ge/mod/cellbody2d/cellbody2d.gen.hpp"
#include "ge/mod/cellbody2d/cells.hpp"
#include "ge/mod/plant2d/plant2d.gen.hpp"
#include "ge/mod/plant2d/shape.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <utility>
#include <vector>

namespace ge::mod::plant2d {

namespace {

/// The cells of a plant: wood (and knots) dense, foliage and leaves light; its foot holds it.
cellbody2d::Grid cells_of(const Shape& shape, float cell) {
    const Box box = box_of(shape, 1.0F / std::max(cell, 0.05F));
    cellbody2d::Grid grid;
    grid.columns = box.columns;
    grid.rows = box.rows;
    grid.cell = box.unit;
    grid.left = box.left;
    grid.top = box.top;
    grid.anchor = 0.0F;
    grid.cells.assign(static_cast<std::size_t>(box.columns) * static_cast<std::size_t>(box.rows),
                      cellbody2d::Cell::empty);
    for (const Stroke& stroke : shape.strokes) {
        const bool dense = stroke.matter == Matter::wood || stroke.matter == Matter::knot;
        const float reach = (std::max(stroke.w0, stroke.w1) * 0.5F) + box.unit;
        const int first_column = std::max(
            static_cast<int>(std::floor((std::min(stroke.x0, stroke.x1) - reach - box.left) / box.unit)), 0);
        const int last_column = std::min(
            static_cast<int>(std::floor((std::max(stroke.x0, stroke.x1) + reach - box.left) / box.unit)),
            box.columns - 1);
        const int first_row = std::max(
            static_cast<int>(std::floor((std::min(stroke.y0, stroke.y1) - reach - box.top) / box.unit)), 0);
        const int last_row = std::min(
            static_cast<int>(std::floor((std::max(stroke.y0, stroke.y1) + reach - box.top) / box.unit)),
            box.rows - 1);
        for (int row = first_row; row <= last_row; row += 1) {
            const float y = box.top + ((static_cast<float>(row) + 0.5F) * box.unit);
            if (y > shape.depth) {
                break; // (deeper than its roots go, nothing shows)
            }
            for (int column = first_column; column <= last_column; column += 1) {
                const float x = box.left + ((static_cast<float>(column) + 0.5F) * box.unit);
                if (coverage(stroke, x, y, box.unit) < 0.5F) {
                    continue;
                }
                auto& at = grid.cells[static_cast<std::size_t>((row * box.columns) + column)];
                if (dense || at == cellbody2d::Cell::empty) {
                    at = dense ? cellbody2d::Cell::dense : cellbody2d::Cell::light;
                }
            }
        }
    }
    return grid;
}

} // namespace

void grow(ecs::World& world) {
    std::vector<std::pair<ecs::Entity, cellbody2d::Grid>> bodies;
    world.each<Plant>([&world, &bodies](ecs::Entity entity, Plant& plant) {
        if (plant.seed == 0U) {
            auto* random = world.resource<Random>();
            plant.seed = random != nullptr ? std::max(random->next_u32(), 1U) : 1U;
        }
        if (plant.grown == plant.seed) {
            return;
        }
        const Shape shape = grow_shape(plant, plant.seed);
        plant.grown = plant.seed;
        plant.width = shape.right - shape.left;
        plant.tall = shape.height;
        plant.big = shape.big;
        // Made of cells: they are its shape (and its sprite is sized to them).
        if (const auto* body = world.get<cellbody2d::Body>(entity); body != nullptr) {
            bodies.emplace_back(entity, cells_of(shape, body->cell));
            return;
        }
        // Its sprite shows its picture: as big as it, its foot on the Position.
        if (auto* sprite = world.get<sprite2d::Sprite>(entity); sprite != nullptr) {
            const Box box = box_of(shape, plant.pixels);
            sprite->width = static_cast<float>(box.columns) * box.unit;
            sprite->height = static_cast<float>(box.rows) * box.unit;
            sprite->pivot_x = -box.left / sprite->width;
            sprite->pivot_y = -box.top / sprite->height;
        }
    });
    for (auto& [entity, grid] : bodies) {
        cellbody2d::give(world, entity, std::move(grid));
    }
}

} // namespace ge::mod::plant2d
