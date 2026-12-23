// How the cells are written in a copy of the world.

#include "ge/core/state.hpp"

#include "ge/app/app.hpp"
#include "ge/mod/terrain2d/cells.hpp"
#include "ge/mod/terrain2d/terrain2d.gen.hpp"

#include <cstddef>
#include <cstdint>
#include <span>

namespace ge::mod::terrain2d {

namespace {

void save_grid(StateWriter& writer, const Grid& grid) {
    writer.number(grid.columns);
    writer.number(grid.rows);
    writer.real(grid.cell);
    writer.real(grid.x);
    writer.real(grid.y);
    writer.number(grid.layer);
    writer.runs(std::span<const std::uint8_t>(grid.solid));
    writer.number(grid.blur);
    writer.reals(grid.field);
    writer.boolean(grid.edges_continue);
    writer.boolean(grid.rows_continue);
    writer.signed_number(grid.owned);
    writer.signed_number(grid.slid);
    writer.number(grid.seed);
    writer.reals(grid.water);
    writer.boolean(grid.still);
    writer.number(grid.quiet);
    writer.number(grid.flowed);
    writer.number(grid.counted);
    writer.number(grid.liquid);
    writer.number(grid.wet_revision);
}

/// Every list of the grid has one item a cell, or none: whatever reads a cell by its place relies
/// on it.
bool holds_together(const Grid& grid) {
    const std::uint64_t cells = static_cast<std::uint64_t>(grid.columns) * grid.rows;
    const auto fits = [cells](std::size_t size) { return size == 0U || size == cells; };
    return grid.solid.size() == cells && fits(grid.field.size()) && fits(grid.water.size()) &&
           grid.cell > 0.0F;
}

void load_grid(StateReader& reader, Grid& grid) {
    grid.columns = reader.number_as<std::uint32_t>();
    grid.rows = reader.number_as<std::uint32_t>();
    grid.cell = reader.real();
    grid.x = reader.real();
    grid.y = reader.real();
    grid.layer = reader.number_as<std::uint32_t>();
    grid.solid = reader.runs<std::uint8_t>(StateReader::many, sealed_cell);
    grid.blur = reader.number_as<std::uint32_t>();
    grid.field = reader.reals(StateReader::many);
    grid.edges_continue = reader.boolean();
    grid.rows_continue = reader.boolean();
    grid.owned = reader.signed_number();
    grid.slid = reader.signed_number();
    grid.seed = reader.number_as<std::uint32_t>();
    grid.water = reader.reals(StateReader::many);
    grid.still = reader.boolean();
    grid.quiet = reader.number_as<std::uint32_t>();
    grid.flowed = reader.number_as<std::uint32_t>();
    grid.counted = reader.number_as<std::uint32_t>();
    grid.liquid = reader.number();
    grid.wet_revision = reader.number_as<std::uint32_t>();
    if (!holds_together(grid)) {
        reader.fail();
    }
}

} // namespace

void Cells::save(StateWriter& writer) const {
    writer.number(grids.size());
    for (const auto& [link, grid] : grids) {
        writer.number(link);
        save_grid(writer, grid);
    }
    writer.number(free_at.size());
    for (const auto& [link, at] : free_at) {
        writer.number(link);
        writer.real(at.first);
        writer.real(at.second);
    }
    writer.number(pools.size());
    for (const auto& [link, pool] : pools) {
        writer.number(link);
        writer.number(pool.grid);
    }
}

void Cells::load(StateReader& reader) {
    *this = Cells{};
    const std::size_t grid_count = reader.count(20U);
    for (std::size_t i = 0; i < grid_count && reader.ok(); i += 1U) {
        load_grid(reader, grids[reader.number()]);
    }
    const std::size_t free_count = reader.count(9U);
    for (std::size_t i = 0; i < free_count && reader.ok(); i += 1U) {
        auto& at = free_at[reader.number()];
        at.first = reader.real();
        at.second = reader.real();
    }
    const std::size_t pool_count = reader.count(2U);
    for (std::size_t i = 0; i < pool_count && reader.ok(); i += 1U) {
        Pool& pool = pools[reader.number()];
        pool.grid = reader.number();
    }
}

void keep_state(app::App& app) {
    app.keep_state<Cells>();
}

} // namespace ge::mod::terrain2d
