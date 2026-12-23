#pragma once

// The cells of the terrains, kept out of the components (a component holds scalars only). Header
// only, so that a module that depends on terrain2d reads and digs the ground without a call into
// another module.

#include "ge/core/hash.hpp"
#include "ge/core/state.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <map>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::mod::terrain2d {

/// i as a float between first and last; before first, low (the edge of a box), after last, high.
[[nodiscard]] inline float edge_or(std::int64_t i, std::int64_t first, std::int64_t last, float low,
                                   float high) {
    if (i < first) {
        return low;
    }
    return i > last ? high : static_cast<float>(i);
}

/// The value of a solid cell that cannot be dug (any other solid cell is 1).
inline constexpr std::uint8_t hard_cell = 2U;
/// A solid cell held for a moment as one that no dig empties (under a shield).
inline constexpr std::uint8_t sheltered = 3U;
/// A solid cell that cannot be dug, but stops bodies as the smoothed ground does (unlike a
/// hard_cell, which stops them whatever the average): the cells of a hard Terrain.
inline constexpr std::uint8_t sealed_cell = 4U;

/// The cells of one terrain: columns by rows squares of side `cell`, the top-left one at (x, y).
struct Grid {
    std::uint32_t columns = 0;
    std::uint32_t rows = 0;
    float cell = 8.0F;
    float x = 0.0F;
    float y = 0.0F;
    std::uint32_t layer = 1U;
    std::vector<std::uint8_t> solid; ///< 1 for a solid cell, hard_cell for one that stays.
    /// How many cells around each one the ground is smoothed over for blocks (0: the cells).
    std::uint32_t blur = 0U;
    /// The average of the cells within blur of each cell, kept by refresh (derived from solid).
    std::vector<float> field;
    /// Whether the ground goes on past the left and right edges (a piece of a wider ground, laid
    /// beside others): for smoothing and drawing, a cell beyond them is the edge cell of its row.
    bool edges_continue = false;
    /// Whether the ground goes on past the top and bottom edges too (grids laid one above the
    /// other): for smoothing and drawing, a cell beyond them is the edge cell of its column.
    bool rows_continue = false;
    /// The columns this grid stands for, from the left (all when -1): past them, a grid of the
    /// same layer laid further right overlaps it and stands for the ground there (drawn,
    /// stopping bodies, holding liquid), so that two never disagree where they overlap.
    std::int64_t owned = -1;

    /// How many columns it stands for.
    [[nodiscard]] std::int64_t owned_columns() const noexcept {
        return owned < 0 ? static_cast<std::int64_t>(columns) : owned;
    }
    /// How many columns its cells have moved along so far (a sliding ground, Terrain.slide):
    /// what is drawn moves with them.
    std::int64_t slid = 0;
    /// The seed its cells were made from (a sliding ground whose seed changes is made again).
    std::uint32_t seed = 0U;
    /// How much liquid each cell holds (terrain2d.Liquid), 0 to 1; empty without any.
    std::vector<float> water;
    /// Whether its liquid has stopped moving (it moves again when cells change).
    bool still = true;
    /// The ticks its liquid has barely moved.
    std::uint32_t quiet = 0U;
    /// The terrain's revision its liquid last knew.
    std::uint32_t flowed = 0xFFFFFFFFU;
    /// The terrain's revision its solid cells were counted at (Terrain.solid_cells).
    std::uint32_t counted = 0xFFFFFFFFU;
    /// The first liquid lying in it (the link of its entity): how what is in it is drawn and
    /// slowed.
    std::uint64_t liquid = 0U;
    /// One more each time wet changes.
    std::uint32_t wet_revision = 0U;

    /// How much liquid the cell holds (none outside the grid).
    [[nodiscard]] float water_at(std::int64_t column, std::int64_t row) const noexcept {
        return inside(column, row) && !water.empty() ? water[index(column, row)] : 0.0F;
    }

    /// Whether the liquid fills enough of the cell to be in (a body, its middle there).
    [[nodiscard]] bool wet_at(std::int64_t column, std::int64_t row) const noexcept {
        return water_at(column, row) > 0.25F;
    }

    /// Whether there is any liquid in a row.
    [[nodiscard]] bool wet_row(std::int64_t row) const noexcept {
        const float* cells = water.data() + index(0, row);
        float most = 0.0F;
        for (std::uint32_t column = 0; column < columns; column += 1) {
            most = cells[column] > most ? cells[column] : most;
        }
        return most > 0.0F;
    }

    /// Whether there is any liquid within radius (world units) of a point, or two cells further.
    [[nodiscard]] bool wet_near(float at_x, float at_y, float radius) const noexcept {
        const float reach = radius + (2.0F * cell);
        for (std::int64_t row = row_of(at_y - reach); row <= row_of(at_y + reach); row += 1) {
            for (std::int64_t column = column_of(at_x - reach); column <= column_of(at_x + reach);
                 column += 1) {
                if (water_at(column, row) > 0.0F) {
                    return true;
                }
            }
        }
        return false;
    }

    /// The cells volume cells of liquid fill, poured at (column, row): the lowest open cells it
    /// can reach first (a hollow fills from its bottom, then over its rim if there is more),
    /// none outside the grid. Poured into rock, it starts from the first open cell above.
    [[nodiscard]] std::vector<std::size_t> pour(std::int64_t column, std::int64_t row,
                                                std::uint32_t volume) const {
        std::vector<std::size_t> filled;
        if (!inside(column, row)) {
            return filled;
        }
        for (int up = 0; up < 64 && at(column, row); up += 1) {
            row -= 1;
        }
        if (!inside(column, row) || at(column, row)) {
            return filled;
        }
        // The open cells next to what is filled, deepest first (then nearest the start).
        struct Next {
            std::int64_t row;
            std::int64_t column;
            std::int64_t apart;
        };
        const auto shallower = [](const Next& a, const Next& b) {
            return a.row != b.row ? a.row < b.row : a.apart > b.apart;
        };
        std::vector<Next> frontier{{row, column, 0}};
        std::vector<std::uint8_t> seen(solid.size(), 0U);
        seen[index(column, row)] = 1U;
        const std::int64_t start = column;
        while (!frontier.empty() && filled.size() < volume) {
            std::pop_heap(frontier.begin(), frontier.end(), shallower);
            const Next next = frontier.back();
            frontier.pop_back();
            filled.push_back(index(next.column, next.row));
            for (const auto& [dc, dr] :
                 {std::pair{0, 1}, std::pair{-1, 0}, std::pair{1, 0}, std::pair{0, -1}}) {
                const std::int64_t c = next.column + dc;
                const std::int64_t r = next.row + dr;
                if (!inside(c, r) || at(c, r) || seen[index(c, r)] != 0U) {
                    continue;
                }
                seen[index(c, r)] = 1U;
                frontier.push_back(Next{r, c, std::abs(c - start)});
                std::push_heap(frontier.begin(), frontier.end(), shallower);
            }
        }
        return filled;
    }

    /// Moves the window of the grid by delta columns over the world (right when positive): its
    /// cells, liquid and smoothing move the other way, those that leave are gone, and the
    /// delta columns that come in are left open and dry (to be made). Returns the first and
    /// last columns that came in.
    std::pair<std::int64_t, std::int64_t> move_along(std::int64_t delta) {
        const auto width = static_cast<std::int64_t>(columns);
        const std::int64_t kept = std::clamp<std::int64_t>(delta, -width, width);
        const auto shift = [&](auto& values, auto open) {
            if (values.size() != solid.size()) {
                return;
            }
            for (std::int64_t row = 0; row < static_cast<std::int64_t>(rows); row += 1) {
                const auto begin = values.begin() + static_cast<std::ptrdiff_t>(index(0, row));
                const auto end = begin + static_cast<std::ptrdiff_t>(width);
                if (kept > 0) {
                    std::copy(begin + static_cast<std::ptrdiff_t>(kept), end, begin);
                    std::fill(end - static_cast<std::ptrdiff_t>(kept), end, open);
                } else if (kept < 0) {
                    std::copy_backward(begin, end + static_cast<std::ptrdiff_t>(kept), end);
                    std::fill(begin, begin - static_cast<std::ptrdiff_t>(kept), open);
                }
            }
        };
        shift(solid, std::uint8_t{0});
        shift(water, 0.0F);
        shift(field, 0.0F);
        x += static_cast<float>(delta) * cell;
        slid += delta;
        if (kept > 0) {
            return {width - kept, width - 1};
        }
        return {0, -kept - 1};
    }

    [[nodiscard]] bool inside(std::int64_t column, std::int64_t row) const noexcept {
        return column >= 0 && row >= 0 && column < static_cast<std::int64_t>(columns) &&
               row < static_cast<std::int64_t>(rows);
    }

    [[nodiscard]] std::size_t index(std::int64_t column, std::int64_t row) const noexcept {
        return static_cast<std::size_t>(row) * columns + static_cast<std::size_t>(column);
    }

    /// Whether the cell is solid; outside the grid nothing is.
    [[nodiscard]] bool at(std::int64_t column, std::int64_t row) const noexcept {
        return inside(column, row) && solid[index(column, row)] != 0U;
    }

    /// How far past its left and right edges a ground that goes on is taken to go on: enough for
    /// its smoothing (and a drawing's), no more (beyond, other grids hold the ground).
    static constexpr std::int64_t continued_cells = 8;

    /// The column, brought inside the grid when the ground goes on past its edges and it is just
    /// past them (further, it stays outside: nothing is there).
    [[nodiscard]] std::int64_t continued(std::int64_t column) const noexcept {
        const auto last = static_cast<std::int64_t>(columns) - 1;
        if (!edges_continue || columns == 0U || column < -continued_cells ||
            column > last + continued_cells) {
            return column;
        }
        return std::clamp<std::int64_t>(column, 0, last);
    }

    /// The row, brought inside the grid the same way when the ground goes on above and below.
    [[nodiscard]] std::int64_t continued_row(std::int64_t row) const noexcept {
        const auto last = static_cast<std::int64_t>(rows) - 1;
        if (!rows_continue || rows == 0U || row < -continued_cells ||
            row > last + continued_cells) {
            return row;
        }
        return std::clamp<std::int64_t>(row, 0, last);
    }

    /// Whether the cell is solid as smoothing sees it: past the edges of a ground that goes on,
    /// the edge cell of its row (of its column).
    [[nodiscard]] bool around(std::int64_t column, std::int64_t row) const noexcept {
        return at(continued(column), continued_row(row));
    }

    /// The column, or row, of a world coordinate (it may be outside the grid).
    [[nodiscard]] std::int64_t column_of(float world_x) const noexcept {
        return static_cast<std::int64_t>(std::floor((world_x - x) / cell));
    }
    [[nodiscard]] std::int64_t row_of(float world_y) const noexcept {
        return static_cast<std::int64_t>(std::floor((world_y - y) / cell));
    }

    /// Whether the ground stops a box: with blur 0, any solid cell overlapping it; with blur, the
    /// ground as a drawing smoothed over blur cells shows it (terrain2d.Look smooth): solid where
    /// the cells within blur of a cell's middle are more than half solid, bilinearly between the
    /// middles, so that steps of cells are slopes; hard cells stop it whatever the average (the
    /// edges of a world). The field must be up to date (refresh).
    [[nodiscard]] bool blocks(float left, float top, float right, float bottom) const noexcept {
        // (right is narrowed below to the columns it stands for.)
        // Past the columns it stands for, the grid beside stops what is there.
        right = std::min(right, x + static_cast<float>(owned_columns()) * cell);
        if (rows_continue) {
            // So do the grids above and below for the rows past its own.
            top = std::max(top, y);
            bottom = std::min(bottom, y + static_cast<float>(rows) * cell);
        }
        if (right <= left || bottom <= top) {
            return false;
        }
        if (blur == 0U || field.size() != solid.size()) {
            return any_in(left, top, right, bottom);
        }
        if (any_hard_in(left, top, right, bottom)) {
            return true;
        }
        // Bilinear between middles: its largest value over the box is at a corner of the box, a
        // middle inside it, or where its edges cross the lines through the middles.
        const float u0 = ((left - x) / cell) - 0.5F;
        const float u1 = ((right - x) / cell) - 0.5F;
        const float w0 = ((top - y) / cell) - 0.5F;
        const float w1 = ((bottom - y) / cell) - 0.5F;
        const auto first_u = static_cast<std::int64_t>(std::floor(u0)) + 1;
        const auto last_u = static_cast<std::int64_t>(std::ceil(u1)) - 1;
        const auto first_w = static_cast<std::int64_t>(std::floor(w0)) + 1;
        const auto last_w = static_cast<std::int64_t>(std::ceil(w1)) - 1;
        for (std::int64_t i = first_w - 1; i <= last_w + 1; i += 1) {
            const float w = edge_or(i, first_w, last_w, w0, w1);
            for (std::int64_t k = first_u - 1; k <= last_u + 1; k += 1) {
                const float u = edge_or(k, first_u, last_u, u0, u1);
                if (field_at(u, w) >= 0.5F) {
                    return true;
                }
            }
        }
        return false;
    }

    /// The smoothed ground at (u, w), in cells from the middle of the first one: 0 open, 1 solid.
    [[nodiscard]] float field_at(float u, float w) const noexcept {
        const auto c = static_cast<std::int64_t>(std::floor(u));
        const auto r = static_cast<std::int64_t>(std::floor(w));
        const float tu = u - static_cast<float>(c);
        const float tw = w - static_cast<float>(r);
        const float top = averaged(c, r) + ((averaged(c + 1, r) - averaged(c, r)) * tu);
        const float bottom =
            averaged(c, r + 1) + ((averaged(c + 1, r + 1) - averaged(c, r + 1)) * tu);
        return top + ((bottom - top) * tw);
    }

    /// The average of the cells within blur of a cell (0 outside the grid).
    [[nodiscard]] float averaged(std::int64_t column, std::int64_t row) const noexcept {
        const std::int64_t kept = continued(column);
        const std::int64_t kept_row = continued_row(row);
        return inside(kept, kept_row) ? field[index(kept, kept_row)] : 0.0F;
    }

    /// Recomputes the averages of the cells within blur of the columns and rows given (all the
    /// grid when they cover it), after cells changed.
    void refresh(std::int64_t first_column, std::int64_t first_row, std::int64_t last_column,
                 std::int64_t last_row) {
        if (blur == 0U) {
            return;
        }
        field.resize(solid.size(), 0.0F);
        const auto span = static_cast<std::int64_t>(blur);
        const auto count = static_cast<float>(((2 * span) + 1) * ((2 * span) + 1));
        const std::int64_t c0 = std::max<std::int64_t>(first_column - span, 0);
        const std::int64_t c1 =
            std::min<std::int64_t>(last_column + span, static_cast<std::int64_t>(columns) - 1);
        const std::int64_t r0 = std::max<std::int64_t>(first_row - span, 0);
        const std::int64_t r1 =
            std::min<std::int64_t>(last_row + span, static_cast<std::int64_t>(rows) - 1);
        // In two passes, down then across (a box blur): the solid cells of each column within
        // span of the row, for the columns within span of the region; then their sums along
        // the row.
        const std::int64_t wide = (c1 - c0) + 1 + (2 * span);
        std::vector<std::int64_t> down(static_cast<std::size_t>(wide), 0);
        for (std::int64_t row = r0; row <= r1; row += 1) {
            for (std::int64_t k = 0; k < wide; k += 1) {
                const std::int64_t column = c0 - span + k;
                std::int64_t sum = 0;
                for (std::int64_t r = row - span; r <= row + span; r += 1) {
                    sum += around(column, r) ? 1 : 0;
                }
                down[static_cast<std::size_t>(k)] = sum;
            }
            std::int64_t across = 0;
            for (std::int64_t k = 0; k < 2 * span; k += 1) {
                across += down[static_cast<std::size_t>(k)];
            }
            for (std::int64_t column = c0; column <= c1; column += 1) {
                const std::int64_t k = column - c0;
                across += down[static_cast<std::size_t>(k + (2 * span))];
                field[index(column, row)] = static_cast<float>(across) / count;
                across -= down[static_cast<std::size_t>(k)];
            }
        }
    }

    void refresh_all() {
        refresh(0, 0, static_cast<std::int64_t>(columns) - 1, static_cast<std::int64_t>(rows) - 1);
    }

    /// Whether a hard cell overlaps the box (its right and bottom edges excluded).
    [[nodiscard]] bool any_hard_in(float left, float top, float right,
                                   float bottom) const noexcept {
        const float shave = cell * 0.001F;
        const std::int64_t first_column = std::max<std::int64_t>(column_of(left), 0);
        const std::int64_t last_column = std::min<std::int64_t>(
            column_of(right - shave), static_cast<std::int64_t>(columns) - 1);
        const std::int64_t first_row = std::max<std::int64_t>(row_of(top), 0);
        const std::int64_t last_row =
            std::min<std::int64_t>(row_of(bottom - shave), static_cast<std::int64_t>(rows) - 1);
        for (std::int64_t row = first_row; row <= last_row; row += 1) {
            for (std::int64_t column = first_column; column <= last_column; column += 1) {
                if (solid[index(column, row)] == hard_cell) {
                    return true;
                }
            }
        }
        return false;
    }

    /// Whether any solid cell overlaps the box (its right and bottom edges excluded).
    [[nodiscard]] bool any_in(float left, float top, float right, float bottom) const noexcept {
        const float shave = cell * 0.001F;
        const std::int64_t first_column = std::max<std::int64_t>(column_of(left), 0);
        const std::int64_t last_column = std::min<std::int64_t>(
            column_of(right - shave), static_cast<std::int64_t>(columns) - 1);
        const std::int64_t first_row = std::max<std::int64_t>(row_of(top), 0);
        const std::int64_t last_row =
            std::min<std::int64_t>(row_of(bottom - shave), static_cast<std::int64_t>(rows) - 1);
        for (std::int64_t row = first_row; row <= last_row; row += 1) {
            for (std::int64_t column = first_column; column <= last_column; column += 1) {
                if (solid[index(column, row)] != 0U) {
                    return true;
                }
            }
        }
        return false;
    }

    /// Empties the cells whose middle is within radius of (cx, cy), but hard ones; returns how many
    /// it emptied.
    std::uint32_t carve(float cx, float cy, float radius) noexcept {
        if (radius <= 0.0F) {
            return 0U;
        }
        const std::int64_t first_column = std::max<std::int64_t>(column_of(cx - radius), 0);
        const std::int64_t last_column =
            std::min<std::int64_t>(column_of(cx + radius), static_cast<std::int64_t>(columns) - 1);
        const std::int64_t first_row = std::max<std::int64_t>(row_of(cy - radius), 0);
        const std::int64_t last_row =
            std::min<std::int64_t>(row_of(cy + radius), static_cast<std::int64_t>(rows) - 1);
        std::uint32_t carved = 0U;
        for (std::int64_t row = first_row; row <= last_row; row += 1) {
            for (std::int64_t column = first_column; column <= last_column; column += 1) {
                const float mx = x + (static_cast<float>(column) + 0.5F) * cell - cx;
                const float my = y + (static_cast<float>(row) + 0.5F) * cell - cy;
                std::uint8_t& value = solid[index(column, row)];
                if (value == 1U && mx * mx + my * my <= radius * radius) {
                    value = 0U;
                    carved += 1U;
                }
            }
        }
        if (carved > 0U) {
            refresh(first_column, first_row, last_column, last_row);
        }
        return carved;
    }

    /// The plain solid cells whose middle is within radius of (cx, cy), nearest first (then by
    /// their place in the grid).
    [[nodiscard]] std::vector<std::size_t> diggable_near(float cx, float cy, float radius) const {
        std::vector<std::pair<float, std::size_t>> found;
        const std::int64_t first_column = std::max<std::int64_t>(column_of(cx - radius), 0);
        const std::int64_t last_column =
            std::min<std::int64_t>(column_of(cx + radius), static_cast<std::int64_t>(columns) - 1);
        const std::int64_t first_row = std::max<std::int64_t>(row_of(cy - radius), 0);
        const std::int64_t last_row =
            std::min<std::int64_t>(row_of(cy + radius), static_cast<std::int64_t>(rows) - 1);
        for (std::int64_t row = first_row; row <= last_row; row += 1) {
            for (std::int64_t column = first_column; column <= last_column; column += 1) {
                const float mx = x + (static_cast<float>(column) + 0.5F) * cell - cx;
                const float my = y + (static_cast<float>(row) + 0.5F) * cell - cy;
                const float far = mx * mx + my * my;
                if (solid[index(column, row)] == 1U && far <= radius * radius) {
                    found.emplace_back(far, index(column, row));
                }
            }
        }
        std::ranges::sort(found);
        std::vector<std::size_t> cells;
        cells.reserve(found.size());
        for (const auto& [far, cell_index] : found) {
            cells.push_back(cell_index);
        }
        return cells;
    }

    /// Wears the cells carve would empty away, nearest first, each for toughness taken from
    /// budget, until it cannot pay for the next one: more is then set (there is something left to
    /// put the rest of the budget into). Returns how many it emptied.
    std::uint32_t wear(float cx, float cy, float radius, float toughness, float& budget,
                       bool& more) {
        std::uint32_t carved = 0U;
        for (const std::size_t cell_index : diggable_near(cx, cy, radius)) {
            if (budget < toughness) {
                more = true;
                break;
            }
            budget -= toughness;
            solid[cell_index] = 0U;
            carved += 1U;
        }
        if (carved > 0U) {
            refresh(column_of(cx - radius), row_of(cy - radius), column_of(cx + radius),
                    row_of(cy + radius));
        }
        return carved;
    }

    /// Holds the plain solid cells whose middle is within radius of (cx, cy) as sheltered (on),
    /// which neither carve nor crumble empties, or gives them back (off).
    void shelter(float cx, float cy, float radius, bool on) noexcept {
        if (radius <= 0.0F) {
            return;
        }
        const std::int64_t first_column = std::max<std::int64_t>(column_of(cx - radius), 0);
        const std::int64_t last_column =
            std::min<std::int64_t>(column_of(cx + radius), static_cast<std::int64_t>(columns) - 1);
        const std::int64_t first_row = std::max<std::int64_t>(row_of(cy - radius), 0);
        const std::int64_t last_row =
            std::min<std::int64_t>(row_of(cy + radius), static_cast<std::int64_t>(rows) - 1);
        const std::uint8_t from = on ? 1U : sheltered;
        const std::uint8_t to = on ? sheltered : 1U;
        for (std::int64_t row = first_row; row <= last_row; row += 1) {
            for (std::int64_t column = first_column; column <= last_column; column += 1) {
                const float mx = x + (static_cast<float>(column) + 0.5F) * cell - cx;
                const float my = y + (static_cast<float>(row) + 0.5F) * cell - cy;
                std::uint8_t& value = solid[index(column, row)];
                if (value == from && mx * mx + my * my <= radius * radius) {
                    value = to;
                }
            }
        }
    }

    /// After a dig around (cx, cy) within radius: the cells near it that are mostly surrounded by
    /// open ones (fewer than half of the cells within reach of them solid, the square a smoothed
    /// drawing averages) are carved too, as a drawing smoothed over reach cells would not show
    /// them and they must not stop anything. Hard cells stay. Returns how many went.
    std::uint32_t crumble(float cx, float cy, float radius, std::uint32_t reach) noexcept {
        if (reach == 0U || radius <= 0.0F) {
            return 0U;
        }
        const auto span = static_cast<std::int64_t>(reach);
        const float around = radius + static_cast<float>(span + 1) * cell;
        const std::int64_t first_column = std::max<std::int64_t>(column_of(cx - around), 0);
        const std::int64_t last_column =
            std::min<std::int64_t>(column_of(cx + around), static_cast<std::int64_t>(columns) - 1);
        const std::int64_t first_row = std::max<std::int64_t>(row_of(cy - around), 0);
        const std::int64_t last_row =
            std::min<std::int64_t>(row_of(cy + around), static_cast<std::int64_t>(rows) - 1);
        const std::int64_t side = (2 * span) + 1;
        const std::int64_t needed = (side * side + 1) / 2; // at least half of the square
        std::uint32_t removed = 0U;
        // Twice: what one crumb held up may crumble once it is gone.
        for (int pass = 0; pass < 2; pass += 1) {
            for (std::int64_t row = first_row; row <= last_row; row += 1) {
                for (std::int64_t column = first_column; column <= last_column; column += 1) {
                    std::uint8_t& value = solid[index(column, row)];
                    if (value != 1U || solid_around(column, row, span) >= needed) {
                        continue;
                    }
                    value = 0U;
                    removed += 1U;
                }
            }
        }
        if (removed > 0U) {
            refresh(first_column, first_row, last_column, last_row);
        }
        return removed;
    }

    /// How many cells are solid in the square of cells within span of (column, row).
    [[nodiscard]] std::int64_t solid_around(std::int64_t column, std::int64_t row,
                                            std::int64_t span) const noexcept {
        std::int64_t count = 0;
        for (std::int64_t r = row - span; r <= row + span; r += 1) {
            for (std::int64_t c = column - span; c <= column + span; c += 1) {
                count += around(c, r) ? 1 : 0;
            }
        }
        return count;
    }

    void hash(Hasher& hasher) const {
        hasher.add(columns);
        hasher.add(rows);
        hasher.add(cell);
        hasher.add(x);
        hasher.add(y);
        hasher.add(layer);
        hasher.add(slid);
        for (const std::uint8_t value : solid) {
            hasher.add(value);
        }
    }
};

/// Every terrain's cells, by the link of its entity (`Entity::to_link`). A world resource.
/// A liquid poured into a grid: which grid (the link of its entity); poured once, it lives in
/// the grid's water.
struct Pool {
    std::uint64_t grid = 0U;
};

struct Cells {
    static constexpr std::string_view saved_as = "terrain2d.Cells";
    void save(StateWriter& writer) const;
    void load(StateReader& reader);

    std::map<std::uint64_t, Grid> grids;
    /// The last place each body was free, by the link of its entity (a way out of the ground
    /// when it is pushed into it). Not part of the world's state.
    std::map<std::uint64_t, std::pair<float, float>> free_at;
    /// The liquids, by the link of their entity.
    std::map<std::uint64_t, Pool> pools;

    void hash(Hasher& hasher) const {
        for (const auto& [link, grid] : grids) {
            hasher.add(link);
            grid.hash(hasher);
        }
    }
};

} // namespace ge::mod::terrain2d
