#pragma once

#include "ge/core/hash.hpp"
#include "ge/ecs/world.hpp"

#include <cstdint>
#include <map>
#include <vector>

namespace ge::mod::cellbody2d {

/// What a cell is: nothing, dense (wood, stone) or light (leaves, moss).
enum class Cell : std::uint8_t { empty = 0, dense = 1, light = 2 };

/// The cells of a Body, row after row, from the top left: the corner `left`, `top` units from its
/// Position (in its own frame: turned with it), each `cell` units a side. Cells under `anchor`
/// (units down from the Position) hold an anchored body. Its picture, when it has one, is
/// `detail` pixels a cell side (colours 0xRRGGBBAA, row after row); its dug cells are not shown.
struct Grid {
    int columns = 0;
    int rows = 0;
    float cell = 2.0F;
    float left = 0.0F;
    float top = 0.0F;
    float anchor = 0.0F;
    std::vector<Cell> cells;
    int detail = 1;
    std::vector<std::uint32_t> pixels;
    std::uint32_t changed = 1; ///< Grows each time its cells or its picture change.

    [[nodiscard]] Cell at(int column, int row) const {
        return cells[static_cast<std::size_t>((row * columns) + column)];
    }
};

/// The cells of every Body, by the link of its entity; those of pieces asked for and not spawned
/// yet, by their ticket.
struct Grids {
    std::map<std::uint64_t, Grid> of;
    std::map<std::uint32_t, Grid> waiting;
    std::uint32_t next_ticket = 1;

    void hash(Hasher& hasher) const noexcept {
        for (const auto& [link, grid] : of) {
            hasher.add(link);
            std::uint64_t count = 0;
            for (const Cell cell : grid.cells) {
                count += cell == Cell::empty ? 0U : 1U;
            }
            hasher.add(count);
        }
    }
};

/// The world's cells of bodies, made on first use.
Grids& grids(ecs::World& world);

/// Gives an entity with a Body its cells (its picture may come later, `show`): its Sprite is
/// sized to them, its pivot at its Position.
void give(ecs::World& world, ecs::Entity entity, Grid grid);

/// Gives the picture of a Body's cells: `detail` pixels a cell side. Presentation only.
void show(ecs::World& world, ecs::Entity entity, int detail, std::vector<std::uint32_t> pixels);

} // namespace ge::mod::cellbody2d
