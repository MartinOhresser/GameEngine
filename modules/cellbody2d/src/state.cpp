// How the cells of the bodies are written in a copy of the world.

#include "ge/core/state.hpp"

#include "ge/app/app.hpp"
#include "ge/mod/cellbody2d/cellbody2d.gen.hpp"
#include "ge/mod/cellbody2d/cells.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <span>
#include <vector>

namespace ge::mod::cellbody2d {

namespace {

void save_grid(StateWriter& writer, const Grid& grid) {
    writer.signed_number(grid.columns);
    writer.signed_number(grid.rows);
    writer.real(grid.cell);
    writer.real(grid.left);
    writer.real(grid.top);
    writer.real(grid.anchor);
    writer.runs(std::span<const Cell>(grid.cells));
    writer.signed_number(grid.detail);
    writer.runs(std::span<const std::uint32_t>(grid.pixels));
    writer.number(grid.changed);
    writer.runs(std::span<const std::uint32_t>(grid.first));
    writer.runs(std::span<const std::uint16_t>(grid.members));
    writer.number(grid.groups.size());
    for (const Group& group : grid.groups) {
        writer.number(group.parent);
        writer.signed_number(group.column);
        writer.signed_number(group.row);
        writer.signed_number(group.reach);
    }
    writer.number(grid.kin);
}

/// Every place the lists give to each other is in them: what goes through a grid relies on it.
bool holds_together(const Grid& grid) {
    if (grid.columns < 0 || grid.rows < 0 || grid.detail < 1 || !(grid.cell > 0.0F)) {
        return false;
    }
    const std::uint64_t cells =
        static_cast<std::uint64_t>(grid.columns) * static_cast<std::uint64_t>(grid.rows);
    const auto side = static_cast<std::uint64_t>(grid.detail);
    if (grid.cells.size() != cells ||
        (!grid.pixels.empty() &&
         (side > StateReader::many || grid.pixels.size() != cells * side * side))) {
        return false;
    }
    const std::size_t groups = grid.groups.size();
    return (grid.first.empty() || grid.first.size() == cells + 1U) &&
           std::ranges::is_sorted(grid.first) &&
           (grid.first.empty() || grid.first.back() <= grid.members.size()) &&
           std::ranges::all_of(grid.members,
                               [groups](std::uint16_t member) { return member < groups; }) &&
           std::ranges::all_of(grid.groups, [groups](const Group& group) {
               return group.parent == 0U || group.parent < groups;
           });
}

/// Its picture is drawn whole again: `picture_new` and the box of what was dug start afresh.
Grid load_grid(StateReader& reader) {
    Grid grid;
    grid.columns = reader.whole();
    grid.rows = reader.whole();
    grid.cell = reader.real();
    grid.left = reader.real();
    grid.top = reader.real();
    grid.anchor = reader.real();
    grid.cells = reader.runs<Cell>(StateReader::many, static_cast<std::uint64_t>(Cell::Light));
    grid.detail = reader.whole();
    grid.pixels = reader.runs<std::uint32_t>(StateReader::many);
    grid.changed = reader.number_as<std::uint32_t>();
    grid.first = reader.runs<std::uint32_t>(StateReader::many);
    grid.members = reader.runs<std::uint16_t>(StateReader::many);
    grid.groups.resize(reader.count(4U));
    for (Group& group : grid.groups) {
        group.parent = reader.number_as<std::uint16_t>();
        group.column = reader.whole();
        group.row = reader.whole();
        group.reach = reader.whole();
    }
    grid.kin = reader.number();
    if (!holds_together(grid)) {
        reader.fail();
    }
    return grid;
}

} // namespace

void Grids::save(StateWriter& writer) const {
    writer.number(of.size());
    for (const auto& [link, grid] : of) {
        writer.number(link);
        save_grid(writer, grid);
    }
    writer.number(waiting.size());
    for (const auto& [ticket, grid] : waiting) {
        writer.number(ticket);
        save_grid(writer, grid);
    }
    writer.number(next_ticket);
}

void Grids::load(StateReader& reader) {
    *this = Grids{};
    const std::size_t bodies = reader.count(20U);
    for (std::size_t i = 0; i < bodies && reader.ok(); i += 1U) {
        const std::uint64_t link = reader.number();
        of.insert_or_assign(link, load_grid(reader));
    }
    const std::size_t pieces = reader.count(20U);
    for (std::size_t i = 0; i < pieces && reader.ok(); i += 1U) {
        const auto ticket = reader.number_as<std::uint32_t>();
        waiting.insert_or_assign(ticket, load_grid(reader));
    }
    next_ticket = reader.number_as<std::uint32_t>();
}

void keep_state(app::App& app) {
    app.keep_state<Grids>();
}

} // namespace ge::mod::cellbody2d
