#pragma once

#include "ge/core/hash.hpp"
#include "ge/core/state.hpp"
#include "ge/ecs/world.hpp"

#include <cstddef>
#include <cstdint>
#include <map>
#include <string_view>
#include <vector>

namespace ge::mod::cellbody2d {

/// The place of (column, row) in an array laid out row by row, `width` to a row (both never
/// negative): counted in std::size_t, so that a big picture does not overflow an int.
[[nodiscard]] inline std::size_t place(int column, int row, int width) noexcept {
    return (static_cast<std::size_t>(row) * static_cast<std::size_t>(width)) +
           static_cast<std::size_t>(column);
}

/// What a cell is: nothing, dense (wood, stone) or light (leaves, moss).
enum class Cell : std::uint8_t { Empty = 0, Dense = 1, Light = 2 };

/// A group of cells (a limb of a plant, a beam of a frame) and how it holds to its parent group:
/// only where it joins it, the cells within `reach` cells of (`column`, `row`) (its foot on its
/// parent). Elsewhere the two may touch, or overlap, without holding each other: a limb cut off
/// where it joins the stem falls, even if its leaves lie against another limb.
struct Group {
    std::uint16_t parent = 0; ///< 0: none (held only by its own cells).
    int column = 0;
    int row = 0;
    int reach = 0;
};

/// The cells of a Body, row after row, from the top left: the corner `left`, `top` units from its
/// Position (in its own frame: turned with it), each `cell` units a side. Cells under `anchor`
/// (units down from the Position) hold an anchored body. Its picture, when it has one, is
/// `detail` pixels a cell side (colours 0xRRGGBBAA, row after row); its dug cells are not shown.
///
/// Without groups, cells that touch side by side hold each other. With groups (`first` has a
/// number more than `cells`), each cell belongs to the groups `members[first[i]]` up to
/// `members[first[i + 1]]` (one or more where groups overlap; group numbers index `groups`, from
/// 1), and two cells hold each other through a group they share, or where a group joins its
/// parent (Group).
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
    std::vector<std::uint32_t> first;
    std::vector<std::uint16_t> members;
    std::vector<Group> groups; ///< By number (0 is not one).
    /// The link of the body it was first part of, for a piece (cut from a piece: the same); 0
    /// for a body that is not a piece.
    std::uint64_t kin = 0;
    /// (Kept by cellbody2d: the cell of each of its nodes, made when it is first looked through;
    /// digging does not change it, a new grid has its own.)
    std::vector<int> node_cell;
    /// (Kept by cellbody2d: whether its whole picture is new since it was drawn (a new grid's
    /// is), else the box of cells dug since: only that is drawn again.)
    bool picture_new = true;
    int dug_left = 0;
    int dug_top = 0;
    int dug_right = -1;
    int dug_bottom = -1;

    [[nodiscard]] Cell at(int column, int row) const { return cells[place(column, row, columns)]; }
    [[nodiscard]] bool grouped() const noexcept { return first.size() == cells.size() + 1U; }
};

/// The cells of every Body, by the link of its entity; those of pieces asked for and not spawned
/// yet, by their ticket.
struct Grids {
    static constexpr std::string_view saved_as = "cellbody2d.Grids";
    void save(StateWriter& writer) const;
    void load(StateReader& reader);

    std::map<std::uint64_t, Grid> of;
    std::map<std::uint32_t, Grid> waiting;
    std::uint32_t next_ticket = 1;

    void hash(Hasher& hasher) const noexcept {
        for (const auto& [link, grid] : of) {
            hasher.add(link);
            std::uint64_t count = 0;
            for (const Cell cell : grid.cells) {
                count += cell == Cell::Empty ? 0U : 1U;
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

/// Gives again the picture of a Body's cells, painted for them as they were given (`give`): `width`
/// pixels a row, `detail` a cell side, its top left corner at `left`, `top` (in its frame). Only
/// the part over its cells now is kept (a body cut since keeps what is left of it). Presentation
/// only.
void show_again(ecs::World& world, ecs::Entity entity, int detail,
                const std::vector<std::uint32_t>& pixels, int width, float left, float top);

} // namespace ge::mod::cellbody2d
