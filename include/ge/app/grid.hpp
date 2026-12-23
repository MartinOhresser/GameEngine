#pragma once

// Tables of numbers made by a game's scripts and listed in its manifest ("grids"): the heights of
// a ground, where something grows and how densely, a painted map.

#include "ge/core/hash.hpp"
#include "ge/core/state.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <string>
#include <vector>

namespace ge::app {

/// A table of numbers, `columns` a row, row after row.
struct NumberGrid {
    std::string name;
    std::size_t columns = 0;
    std::size_t rows = 0;
    std::vector<float> values;

    /// The number at a place of the table, from 0 to 1 across (`u`) and down (`v`), between the
    /// numbers around it along a smooth curve (Catmull-Rom); past its edges, the edge's number.
    [[nodiscard]] float at(float u, float v) const noexcept {
        if (columns == 0U || rows == 0U || values.size() < columns * rows) {
            return 0.0F;
        }
        const float x = std::clamp(u, 0.0F, 1.0F) * static_cast<float>(columns - 1U);
        const float y = std::clamp(v, 0.0F, 1.0F) * static_cast<float>(rows - 1U);
        const auto column = static_cast<std::ptrdiff_t>(x);
        const auto row = static_cast<std::ptrdiff_t>(y);
        const float across = x - static_cast<float>(column);
        const float down = y - static_cast<float>(row);
        const auto along = [&](std::ptrdiff_t line) {
            return curve(cell(column - 1, line), cell(column, line), cell(column + 1, line),
                         cell(column + 2, line), across);
        };
        return curve(along(row - 1), along(row), along(row + 1), along(row + 2), down);
    }

    /// The number of a cell of the table, the nearest one past its edges.
    [[nodiscard]] float cell(std::ptrdiff_t column, std::ptrdiff_t row) const noexcept {
        const auto x =
            std::clamp<std::ptrdiff_t>(column, 0, static_cast<std::ptrdiff_t>(columns) - 1);
        const auto y = std::clamp<std::ptrdiff_t>(row, 0, static_cast<std::ptrdiff_t>(rows) - 1);
        return values[(static_cast<std::size_t>(y) * columns) + static_cast<std::size_t>(x)];
    }

private:
    [[nodiscard]] static float curve(float a, float b, float c, float d, float t) noexcept {
        const float bend = (3.0F * (b - c)) + d - a;
        const float turn = (2.0F * a) - (5.0F * b) + (4.0F * c) - d;
        return b + (0.5F * t * (c - a + (t * (turn + (t * bend)))));
    }
};

/// The game's tables, in the order of the manifest: the index a field with `"ref": "grid"` holds.
/// Data of the game, the same all along: not part of the fingerprint.
struct NumberGrids {
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    std::vector<NumberGrid> grids;

    [[nodiscard]] const NumberGrid* find(std::size_t index) const noexcept {
        return index < grids.size() ? &grids[index] : nullptr;
    }

    void hash(Hasher& /*hasher*/) const noexcept {}
};

} // namespace ge::app
