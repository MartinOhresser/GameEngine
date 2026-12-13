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

/// The limbs of each cell, in order and once each (a counting sort by cell, then each cell's
/// few limbs sorted: as long as there are cells, not as long as a sort of every pair).
void gather_members(cellbody2d::Grid& grid,
                    const std::vector<std::pair<std::uint32_t, std::uint16_t>>& members) {
    std::vector<std::uint32_t> start(grid.cells.size() + 1U, 0U);
    for (const auto& [index, limb] : members) {
        start[index + 1U] += 1U;
    }
    for (std::size_t i = 1; i < start.size(); i += 1U) {
        start[i] += start[i - 1U];
    }
    std::vector<std::uint16_t> sorted(members.size(), 0U);
    std::vector<std::uint32_t> filled(start.begin(), start.end() - 1);
    for (const auto& [index, limb] : members) {
        sorted[filled[index]] = limb;
        filled[index] += 1U;
    }
    grid.first.assign(grid.cells.size() + 1U, 0U);
    grid.members.reserve(members.size());
    for (std::size_t at = 0; at < grid.cells.size(); at += 1U) {
        const auto from = sorted.begin() + static_cast<std::ptrdiff_t>(start[at]);
        const auto to = sorted.begin() + static_cast<std::ptrdiff_t>(start[at + 1U]);
        std::sort(from, to);
        const auto kept = std::unique(from, to);
        grid.members.insert(grid.members.end(), from, kept);
        grid.first[at + 1U] = static_cast<std::uint32_t>(grid.members.size());
    }
}

/// Lays a cell of a stroke: dense, or light where nothing dense is; its limb noted once for it.
void note(cellbody2d::Grid& grid, std::vector<std::uint32_t>& noted,
          std::vector<std::pair<std::uint32_t, std::uint16_t>>& members, int index, bool dense,
          std::uint16_t limb) {
    auto& at = grid.cells[static_cast<std::size_t>(index)];
    if (dense || at == cellbody2d::Cell::Empty) {
        at = dense ? cellbody2d::Cell::Dense : cellbody2d::Cell::Light;
    }
    std::uint32_t& last = noted[static_cast<std::size_t>(index)];
    if (last != static_cast<std::uint32_t>(limb) + 1U) {
        last = static_cast<std::uint32_t>(limb) + 1U;
        members.emplace_back(static_cast<std::uint32_t>(index), limb);
    }
}

/// The cells of a plant: wood (and knots) dense, foliage and leaves light; its foot holds it. Each
/// limb is a group of cells, held by the one it grows out of only where it joins it.
cellbody2d::Grid cells_of(const Shape& shape, float cell, float hard) {
    const Box box = box_of(shape, 1.0F / std::max(cell, 0.05F));
    cellbody2d::Grid grid;
    grid.columns = box.columns;
    grid.rows = box.rows;
    grid.cell = box.unit;
    grid.left = box.left;
    grid.top = box.top;
    grid.anchor = 0.0F;
    grid.cells.assign(static_cast<std::size_t>(box.columns) * static_cast<std::size_t>(box.rows),
                      cellbody2d::Cell::Empty);
    std::vector<std::pair<std::uint32_t, std::uint16_t>> members; // (cell, limb)
    // The last limb noted in each cell (limb + 1; 0: none): the strokes of a limb overlap, and a
    // cell is noted once for each limb that covers it in a row of strokes.
    std::vector<std::uint32_t> noted(grid.cells.size(), 0U);
    const auto lay = [&](const Stroke& stroke, bool dense) {
        const float reach = (std::max(stroke.w0, stroke.w1) * 0.5F) + box.unit;
        const int first_column =
            std::max(static_cast<int>(std::floor(
                         (std::min(stroke.x0, stroke.x1) - reach - box.left) / box.unit)),
                     0);
        const int last_column =
            std::min(static_cast<int>(std::floor(
                         (std::max(stroke.x0, stroke.x1) + reach - box.left) / box.unit)),
                     box.columns - 1);
        const int first_row =
            std::max(static_cast<int>(
                         std::floor((std::min(stroke.y0, stroke.y1) - reach - box.top) / box.unit)),
                     0);
        const int last_row =
            std::min(static_cast<int>(
                         std::floor((std::max(stroke.y0, stroke.y1) + reach - box.top) / box.unit)),
                     box.rows - 1);
        for (int row = first_row; row <= last_row; row += 1) {
            const float y = box.top + ((static_cast<float>(row) + 0.5F) * box.unit);
            if (y > shape.depth) {
                break; // (deeper than its roots go, nothing shows)
            }
            // (Only where it comes within reach on this row.)
            const auto [from, to] = row_span(stroke, y, reach);
            if (from > to) {
                continue;
            }
            const int row_first = std::max(
                first_column, static_cast<int>(std::floor((from - box.left) / box.unit)) - 1);
            const int row_last =
                std::min(last_column, static_cast<int>(std::floor((to - box.left) / box.unit)) + 1);
            for (int column = row_first; column <= row_last; column += 1) {
                const float x = box.left + ((static_cast<float>(column) + 0.5F) * box.unit);
                if (coverage(stroke, x, y, box.unit) < 0.5F) {
                    continue;
                }
                note(grid, noted, members, (row * box.columns) + column, dense, stroke.limb);
            }
        }
    };
    for (const Stroke& stroke : shape.strokes) {
        // (Wood thinner than hard gives, as leaves do.)
        lay(stroke, (stroke.matter == Matter::Wood || stroke.matter == Matter::Knot) &&
                        std::max(stroke.w0, stroke.w1) >= hard);
    }
    // (Its ties: a cell wide, light.)
    for (Stroke tie : shape.ties) {
        tie.w0 = std::max(tie.w0, box.unit * 1.5F);
        tie.w1 = std::max(tie.w1, box.unit * 1.5F);
        lay(tie, false);
    }
    gather_members(grid, members);
    grid.groups.reserve(shape.limbs.size());
    for (const Limb& limb : shape.limbs) {
        // (Where it joins: its foot, half its width around, and a cell more.)
        grid.groups.push_back(cellbody2d::Group{
            limb.parent, static_cast<int>(std::floor((limb.x - box.left) / box.unit)),
            static_cast<int>(std::floor((limb.y - box.top) / box.unit)),
            static_cast<int>(std::ceil(limb.width * 0.5F / box.unit)) + 1});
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
            bodies.emplace_back(entity, cells_of(shape, body->cell, plant.hard));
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
