// The pictures of the terrains: each terrain is cut into square parts of cells, and each part
// becomes a picture made while the game runs (Renderer::set_image), remade only when one of the
// cells it shows changes. Presentation only: nothing here is part of the world's state.

#include "ge/app/render.hpp"
#include "ge/app/viewport.hpp"
#include "ge/core/math.hpp"
#include "ge/core/state.hpp"
#include "ge/mod/sprite2d/layered.hpp"
#include "ge/mod/sprite2d/made.hpp"
#include "ge/mod/terrain2d/cells.hpp"
#include "ge/mod/terrain2d/terrain2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <map>
#include <numbers>
#include <vector>

namespace ge::mod::terrain2d {

namespace {

/// The side of a part, in cells.
constexpr std::int64_t part_cells = 64;

struct Part {
    int image = 0;
    std::vector<std::uint8_t> seen; ///< The cells the picture was made from (with a border).
    bool empty = true;
    std::uint32_t revision = 0xFFFFFFFFU; ///< The terrain's revision it was checked against.
};

/// The parts to look at this frame (columns and rows, both ends included), and how many may be
/// painted (a picture of a part is long to make: a few a frame, not a whole world at once).
struct Window {
    std::int64_t first_column = 0;
    std::int64_t last_column = 0;
    std::int64_t first_row = 0;
    std::int64_t last_row = 0;
    int budget = 0; ///< Pictures that may still be painted this frame; negative: no limit.
    /// The parts actually in view (the window has one more all round): one never painted
    /// there is painted whatever the budget, so that nothing seen is missing.
    std::int64_t seen_first_column = 0;
    std::int64_t seen_last_column = -1;
    std::int64_t seen_first_row = 0;
    std::int64_t seen_last_row = -1;

    /// Takes a picture from the budget; false when none is left.
    bool spend() {
        if (budget == 0) {
            return false;
        }
        budget -= budget > 0 ? 1 : 0;
        return true;
    }

    [[nodiscard]] bool sees(std::int64_t column, std::int64_t row) const {
        return column >= seen_first_column && column <= seen_last_column && row >= seen_first_row &&
               row <= seen_last_row;
    }
};

/// The most part pictures painted in one frame when the view is known.
constexpr int paints_a_frame = 1;

struct Drawn {
    std::int64_t columns = 0; ///< Parts across, and down.
    std::int64_t rows = 0;
    std::vector<Part> parts;
    std::int64_t slid = 0;     ///< The Grid's slid its parts were laid out for.
    std::uint64_t colours = 0; ///< The Look's colours its parts were painted in.
    bool coloured = false;     ///< Whether colours is known yet.
};

/// The colours of a Look, as one number: when they change, the pictures are painted again.
std::uint64_t colours_of(const Look& look) {
    const auto pack = [](std::uint32_t r, std::uint32_t g, std::uint32_t b) {
        const auto byte = [](std::uint32_t value) {
            return static_cast<std::uint64_t>(std::min(value, 255U));
        };
        return (byte(r) << 16U) | (byte(g) << 8U) | byte(b);
    };
    const std::uint64_t low = pack(look.low_red, look.low_green, look.low_blue);
    return ((pack(look.red, look.green, look.blue) << 24U) |
            pack(look.top_red, look.top_green, look.top_blue)) ^
           (look.blend > 0.0F ? low * 0x9E3779B97F4A7C15ULL : 0U);
}

/// A Look whose colours changed (a ground that freezes, burns, or takes its colours back): every
/// picture of it is painted again, at once.
void repaint_if_recoloured(Drawn& drawn, const Look& look, Window& window) {
    const std::uint64_t colours = colours_of(look);
    if (!drawn.coloured || colours == drawn.colours) {
        drawn.colours = colours; // (the first time: painted as usual, a few a frame)
        drawn.coloured = true;
        return;
    }
    drawn.colours = colours;
    for (Part& part : drawn.parts) {
        part.revision = 0xFFFFFFFFU;
        part.seen.clear();
    }
    window.budget = -1;
}

/// The pictures of every terrain, by the link of its entity. Presentation: not hashed.
struct Pictures {
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    std::map<std::uint64_t, Drawn> drawn;
    std::map<std::uint64_t, Drawn> wet; ///< The pictures of the liquids.
    void hash(Hasher& /*hasher*/) const noexcept {}
};

Pictures& pictures_of(ecs::World& world) {
    if (auto* pictures = world.resource<Pictures>(); pictures != nullptr) {
        return *pictures;
    }
    return world.emplace_resource<Pictures>();
}

std::uint32_t channel(std::uint32_t value) {
    return std::min(value, 255U);
}

/// The cells around a part as numbers, 1 solid and 0 open, each averaged with the cells within
/// smooth of it (a square of 2 * smooth + 1 cells): steps of one cell along a gentle slope become
/// a slope. Outside what it keeps, a cell counts as open.
class Solid {
public:
    Solid(const Grid& grid, std::int64_t first_column, std::int64_t first_row, std::int64_t columns,
          std::int64_t rows, std::int64_t smooth)
        : first_column_(first_column), first_row_(first_row), columns_(columns), rows_(rows),
          values_(static_cast<std::size_t>(columns * rows), 0.0F) {
        // The cells themselves, with smooth more around, then averaged across and down.
        const std::int64_t wide = columns + 2 * smooth;
        const std::int64_t tall = rows + 2 * smooth;
        std::vector<float> raw(static_cast<std::size_t>(wide * tall), 0.0F);
        for (std::int64_t row = 0; row < tall; row += 1) {
            for (std::int64_t column = 0; column < wide; column += 1) {
                raw[static_cast<std::size_t>(row * wide + column)] =
                    grid.around(first_column - smooth + column, first_row - smooth + row) ? 1.0F
                                                                                          : 0.0F;
            }
        }
        const auto count = static_cast<float>(2 * smooth + 1);
        std::vector<float> across(static_cast<std::size_t>(columns * tall), 0.0F);
        for (std::int64_t row = 0; row < tall; row += 1) {
            for (std::int64_t column = 0; column < columns; column += 1) {
                float sum = 0.0F;
                for (std::int64_t k = 0; k <= 2 * smooth; k += 1) {
                    sum += raw[static_cast<std::size_t>(row * wide + column + k)];
                }
                across[static_cast<std::size_t>(row * columns + column)] = sum / count;
            }
        }
        for (std::int64_t row = 0; row < rows; row += 1) {
            for (std::int64_t column = 0; column < columns; column += 1) {
                float sum = 0.0F;
                for (std::int64_t k = 0; k <= 2 * smooth; k += 1) {
                    sum += across[static_cast<std::size_t>((row + k) * columns + column)];
                }
                values_[static_cast<std::size_t>(row * columns + column)] = sum / count;
            }
        }
    }

    [[nodiscard]] float at(std::int64_t column, std::int64_t row) const noexcept {
        const std::int64_t c = column - first_column_;
        const std::int64_t r = row - first_row_;
        if (c < 0 || r < 0 || c >= columns_ || r >= rows_) {
            return 0.0F;
        }
        return values_[static_cast<std::size_t>(r * columns_ + c)];
    }

private:
    std::int64_t first_column_;
    std::int64_t first_row_;
    std::int64_t columns_;
    std::int64_t rows_;
    std::vector<float> values_;
};

/// How solid the ground is around a point, in cells (the middle of cell i is at i + 0.5):
/// 0 in the open, 1 inside, smoothly in between.
float field(const Solid& solid, float u, float w) {
    const float fu = u - 0.5F;
    const float fw = w - 0.5F;
    const auto c = static_cast<std::int64_t>(std::floor(fu));
    const auto r = static_cast<std::int64_t>(std::floor(fw));
    const float tu = fu - static_cast<float>(c);
    const float tw = fw - static_cast<float>(r);
    const float top = solid.at(c, r) + (solid.at(c + 1, r) - solid.at(c, r)) * tu;
    const float bottom = solid.at(c, r + 1) + (solid.at(c + 1, r + 1) - solid.at(c, r + 1)) * tu;
    return top + (bottom - top) * tw;
}

/// A fixed speckle in [-1, 1] for a pixel of the world.
float speckle(std::int64_t x, std::int64_t y) {
    std::uint64_t value = static_cast<std::uint64_t>(x) * 0x9E3779B97F4A7C15ULL ^
                          static_cast<std::uint64_t>(y) * 0xC2B2AE3D27D4EB4FULL;
    value ^= value >> 29U;
    value *= 0xBF58476D1CE4E5B9ULL;
    value ^= value >> 32U;
    return static_cast<float>(value & 0xFFFFU) / 32767.5F - 1.0F;
}

/// The cells a part's picture depends on: its own, one around it (and the ones it is smoothed
/// with), those above it that its lit tops look up to, and those below whose tufts reach it.
std::vector<std::uint8_t> cells_seen(const Grid& grid, std::int64_t c0, std::int64_t r0,
                                     std::int64_t above, std::int64_t below, std::int64_t smooth) {
    std::vector<std::uint8_t> seen;
    for (std::int64_t row = r0 - above - 1 - smooth; row <= r0 + part_cells + below + smooth;
         row += 1) {
        for (std::int64_t column = c0 - 1 - smooth; column <= c0 + part_cells + smooth;
             column += 1) {
            seen.push_back(grid.around(column, row) ? 1U : 0U);
        }
    }
    return seen;
}

/// Whether (u, w) (in cells) is past the edges of a ground that goes on: the grid beside (above,
/// below) draws it (drawn here, its rounded end would show over that one's).
bool beyond(const Grid& grid, float u, float w, float pixels) {
    // (One pixel more each side: the edge of its picture is not left see-through.)
    const float margin = 1.5F / pixels;
    return (grid.edges_continue &&
            (u < -margin || u >= static_cast<float>(grid.owned_columns()) + margin)) ||
           (grid.rows_continue && (w < -margin || w >= static_cast<float>(grid.rows) + margin));
}

/// A fixed number in [0, 1] for a point of a lattice (and a seed telling uses apart).
float roll(std::int64_t x, std::int64_t y, std::int64_t seed) {
    return (speckle(x + (seed * 7919), y - (seed * 104729)) + 1.0F) * 0.5F;
}

/// Smooth noise along one axis, in [-1, 1]: one bump a unit.
float wave(float x, std::int64_t seed) {
    const float floor_x = std::floor(x);
    const auto i = static_cast<std::int64_t>(floor_x);
    const float t = x - floor_x;
    const float eased = t * t * (3.0F - (2.0F * t));
    const float a = speckle(i, seed);
    return a + ((speckle(i + 1, seed) - a) * eased);
}

/// Bands of rock: lighter and darker, wavy, `size` apart (in [-1, 1]).
float strata_at(float x, float y, float size) {
    const float wobble = wave(x / (size * 5.0F), 41) * size * 0.45F;
    const float band = math::sin((y + wobble) / size * 2.0F * std::numbers::pi_v<float>);
    // Some bands stronger than others.
    return band * (0.55F + (0.45F * wave((y + wobble) / size, 43)));
}

/// The points of the patterns round the last pixel painted: a pixel's are mostly those of the one
/// before it (they are found again only when it is in another cell of their lattice).
struct Patterns {
    struct Stone {
        bool here = false;
        float x = 0.0F;
        float y = 0.0F;
        float radius = 0.0F;
    };
    std::int64_t stone_cx = std::numeric_limits<std::int64_t>::min();
    std::int64_t stone_cy = 0;
    float stone_size = -1.0F;
    float stone_density = -1.0F;
    std::array<Stone, 9> stones{};
    std::int64_t crack_cx = std::numeric_limits<std::int64_t>::min();
    std::int64_t crack_cy = 0;
    float crack_size = -1.0F;
    std::array<std::pair<float, float>, 9> plates{};
};

/// A stone, if the point is on one, about `size` wide on a share `density` of the places (in
/// [-1, 1]: lit on top, dark at its rim, 0 off a stone).
float pebble_at(Patterns& patterns, float x, float y, float size, float density) {
    const float cell = size * 1.4F;
    const auto cx = static_cast<std::int64_t>(std::floor(x / cell));
    const auto cy = static_cast<std::int64_t>(std::floor(y / cell));
    if (cx != patterns.stone_cx || cy != patterns.stone_cy || size != patterns.stone_size ||
        density != patterns.stone_density) {
        patterns.stone_cx = cx;
        patterns.stone_cy = cy;
        patterns.stone_size = size;
        patterns.stone_density = density;
        std::int64_t made = 0; // the cells of the lattice around, row by row
        std::ranges::generate(patterns.stones, [&] {
            const std::int64_t i = cx - 1 + (made % 3);
            const std::int64_t j = cy - 1 + (made / 3);
            made += 1;
            Patterns::Stone stone;
            stone.here = roll(i, j, 5) < density;
            if (stone.here) {
                stone.x = (static_cast<float>(i) + 0.2F + (0.6F * roll(i, j, 6))) * cell;
                stone.y = (static_cast<float>(j) + 0.2F + (0.6F * roll(i, j, 7))) * cell;
                stone.radius = size * (0.3F + (0.3F * roll(i, j, 8)));
            }
            return stone;
        });
    }
    for (const Patterns::Stone& stone : patterns.stones) {
        if (!stone.here) {
            continue;
        }
        const float dx = (x - stone.x) / stone.radius;
        const float dy = (y - stone.y) / (stone.radius * 0.75F); // a little flat, as lying
        const float d = std::sqrt((dx * dx) + (dy * dy));
        if (d < 1.0F) {
            return 0.35F + (0.65F * std::clamp(-dy, 0.0F, 1.0F)) - (d > 0.8F ? 1.0F : 0.0F);
        }
    }
    return 0.0F;
}

/// Cracks between plates about `size` wide, `width` units thick (in [0, 1]: 1 in a crack).
float crack_at(Patterns& patterns, float x, float y, float size, float width) {
    const auto cx = static_cast<std::int64_t>(std::floor(x / size));
    const auto cy = static_cast<std::int64_t>(std::floor(y / size));
    if (cx != patterns.crack_cx || cy != patterns.crack_cy || size != patterns.crack_size) {
        patterns.crack_cx = cx;
        patterns.crack_cy = cy;
        patterns.crack_size = size;
        std::int64_t made = 0; // the cells of the lattice around, row by row
        std::ranges::generate(patterns.plates, [&] {
            const std::int64_t i = cx - 1 + (made % 3);
            const std::int64_t j = cy - 1 + (made / 3);
            made += 1;
            return std::pair{(static_cast<float>(i) + roll(i, j, 11)) * size,
                             (static_cast<float>(j) + roll(i, j, 12)) * size};
        });
    }
    float nearest = 1e9F;
    float second = 1e9F;
    for (const auto& [mx, my] : patterns.plates) {
        const float d = math::hypot(x - mx, y - my);
        if (d < nearest) {
            second = nearest;
            nearest = d;
        } else if (d < second) {
            second = d;
        }
    }
    const float edge = (second - nearest) * 0.5F;
    return edge < width ? 1.0F - (edge / width) : 0.0F;
}

/// What the body of the ground is made of at (x, y) of the world: how much lighter (or darker,
/// below 0) its patterns make it, in colour steps.
float material(const Look& look, float x, float y, float unit, Patterns& patterns) {
    float change = 0.0F;
    if (look.strata > 0.0F) {
        change += look.strata * 22.0F * strata_at(x, y, std::max(look.strata_size, unit * 4.0F));
    }
    if (look.pebbles > 0.0F) {
        change += 30.0F * pebble_at(patterns, x, y, std::max(look.pebble_size, unit * 3.0F),
                                    std::clamp(look.pebbles, 0.0F, 1.0F));
    }
    if (look.cracks > 0.0F) {
        change -= look.cracks * 40.0F *
                  crack_at(patterns, x, y, std::max(look.crack_size, unit * 6.0F), unit * 1.2F);
    }
    return change;
}

/// Whether the cell under (u, w) (in cells of the grid) cannot be dug.
bool hard_at(const Grid& grid, float u, float w) {
    const auto column = static_cast<std::int64_t>(std::floor(u));
    const auto row = static_cast<std::int64_t>(std::floor(w));
    if (column < 0 || row < 0 || column >= static_cast<std::int64_t>(grid.columns) ||
        row >= static_cast<std::int64_t>(grid.rows)) {
        return false;
    }
    const std::uint8_t value = grid.solid[grid.index(column, row)];
    return value == hard_cell || value == sealed_cell;
}

/// `colour` (0xRRGGBBAA) taken `share` (0 to 1) of the way to the colour of the Look's veins.
std::uint32_t veined(const Look& look, std::uint32_t colour, float share) {
    const auto mix = [share](std::uint32_t from, std::uint32_t to) {
        const float value = static_cast<float>(from) +
                            ((static_cast<float>(std::min(to, 255U)) - static_cast<float>(from)) *
                             std::clamp(share, 0.0F, 1.0F));
        return static_cast<std::uint32_t>(std::lround(value));
    };
    const std::uint32_t red = mix((colour >> 24U) & 0xFFU, look.vein_red);
    const std::uint32_t green = mix((colour >> 16U) & 0xFFU, look.vein_green);
    const std::uint32_t blue = mix((colour >> 8U) & 0xFFU, look.vein_blue);
    return (red << 24U) | (green << 16U) | (blue << 8U) | (colour & 0xFFU);
}

/// How far the ground at row w (in cells) is on its way to its lower colour (Look.blend): 0 above
/// the last blend units of its grid, 1 at its bottom edge.
float lowness(const Grid& grid, const Look& look, float w) {
    if (look.blend <= 0.0F) {
        return 0.0F;
    }
    const float above = (static_cast<float>(grid.rows) - w) * grid.cell;
    const float t = std::clamp(1.0F - (above / look.blend), 0.0F, 1.0F);
    return t * t * (3.0F - (2.0F * t));
}

/// The colour of one pixel of the ground, from how deep under an open sky it is, and how far on
/// its way to its lower colour (low).
std::uint32_t ground_colour(const Look& look, float alpha, float depth, float grain, float made_of,
                            float low) {
    const float top = depth < 1.0F ? math::pow(1.0F - depth, 1.6F) : 0.0F;
    const auto mixed = [&](std::uint32_t own, std::uint32_t lower, std::uint32_t lit) {
        const float body =
            static_cast<float>(channel(own)) +
            (static_cast<float>(channel(lower)) - static_cast<float>(channel(own))) * low;
        const float value = body + (static_cast<float>(channel(lit)) - body) * top +
                            grain * 40.0F * look.grain + made_of * (1.0F - top);
        return static_cast<std::uint32_t>(std::clamp(value, 0.0F, 255.0F));
    };
    const std::uint32_t red = mixed(look.red, look.low_red, look.top_red);
    const std::uint32_t green = mixed(look.green, look.low_green, look.top_green);
    const std::uint32_t blue = mixed(look.blue, look.low_blue, look.top_blue);
    const auto a = static_cast<std::uint32_t>(std::lround(std::clamp(alpha, 0.0F, 1.0F) * 255.0F));
    return (red << 24U) | (green << 16U) | (blue << 8U) | a;
}

/// The rows of cells under a part that the tufts of their tops reach into it from.
std::int64_t tuft_rows(const Grid& grid, const Look& look) {
    return look.tufts > 0.0F ? static_cast<std::int64_t>(std::ceil(look.tufts / grid.cell)) + 1 : 0;
}

/// How much of a tuft is at an open point (u, w) of the ground, in cells (0 to 1): the blade of
/// its column of pixels (x, in the world: the same across grids side by side), if that column
/// has one, rising from the surface under the point when it is near enough.
float tuft_at(const Solid& solid, const Look& look, float u, float w, float pixels, std::int64_t x,
              float tall) {
    const float roll = (speckle(x, 7919) + 1.0F) * 0.5F;
    if (roll >= look.tuft_density) {
        return 0.0F;
    }
    const float height = tall * (0.35F + 0.65F * (speckle(x, 104729) + 1.0F) * 0.5F);
    const int steps = static_cast<int>(std::ceil(height));
    for (int step = 1; step <= steps; step += 1) {
        if (field(solid, u, w + static_cast<float>(step) / pixels) >= 0.5F) {
            // Opaque at its foot, thinning out to its tip.
            return std::clamp((height - static_cast<float>(step) + 1.0F) / (height * 0.6F), 0.0F,
                              1.0F);
        }
    }
    return 0.0F;
}

/// The picture of the part whose top-left cell is (c0, r0), with one pixel more on each side
/// so that parts side by side join without a seam.
/// A box of pixels of a part's picture.
struct PixelBox {
    int left = 0;
    int top = 0;
    int width = 0;
    int height = 0;
};

/// The last row of pixels in the open over `top`, looking up to `steps` rows (`field_at` of a
/// row under 0.5: open); `none` when all of them are in the ground.
template <typename Field>
int open_above(int top, int steps, int none, const Field& field_at) {
    int open = none;
    for (int step = steps; step >= 1; step -= 1) {
        if (field_at(top - step) < 0.5F) {
            open = top - step;
        }
    }
    return open;
}

/// What the ground is made of at (u, w) (strata, pebbles, cracks), when it is patterned there.
float material_where(bool patterned, const Grid& grid, const Look& look, float u, float w,
                     float pixels, Patterns& patterns) {
    return patterned ? material(look, (u * grid.cell) + grid.x, (w * grid.cell) + grid.y,
                                grid.cell / pixels, patterns)
                     : 0.0F;
}

/// The colour of a pixel at (u, w), veined when it is inside the ground and its cell cannot be
/// dug.
std::uint32_t with_veins(const Grid& grid, const Look& look, bool inside, float u, float w,
                         float pixels, std::uint32_t colour, Patterns& vein_patterns) {
    if (!inside || look.veins <= 0.0F || !hard_at(grid, u, w)) {
        return colour;
    }
    const float unit = grid.cell / pixels;
    return veined(look, colour,
                  look.veins * crack_at(vein_patterns, (u * grid.cell) + grid.x,
                                        (w * grid.cell) + grid.y,
                                        std::max(look.vein_size, unit * 6.0F), unit * 1.5F));
}

std::vector<std::uint32_t> paint(const Grid& grid, const Look& look, std::int64_t c0,
                                 std::int64_t r0, std::int64_t above, const PixelBox& box) {
    const auto pixels = static_cast<float>(std::max(look.pixels, 1U));
    const float lip_pixels = std::max(look.lip, 0.0F) / grid.cell * pixels;
    const std::int64_t below = tuft_rows(grid, look);
    const Solid solid(grid, c0 - 1, r0 - above - 1, part_cells + 2, part_cells + above + below + 2,
                      static_cast<std::int64_t>(look.smooth));
    const float tall = std::max(look.tufts, 0.0F) / grid.cell * pixels;
    const bool patterned = look.strata > 0.0F || look.pebbles > 0.0F || look.cracks > 0.0F;
    std::vector<std::uint32_t> out(
        static_cast<std::size_t>(box.width) * static_cast<std::size_t>(box.height), 0U);
    const auto u_of = [&](int px) {
        return static_cast<float>(c0) + (static_cast<float>(px) - 0.5F) / pixels;
    };
    const auto w_of = [&](int py) {
        return static_cast<float>(r0) + (static_cast<float>(py) - 0.5F) / pixels;
    };
    // By column, the last row of pixels found in the open, over the box first: how far under an
    // open sky a pixel is (up to its lip) is how far below that it is.
    const int lip_steps = static_cast<int>(std::floor(lip_pixels));
    std::vector<int> sky(static_cast<std::size_t>(box.width), std::numeric_limits<int>::min() / 2);
    for (int x = 0; x < box.width; x += 1) {
        sky[static_cast<std::size_t>(x)] =
            open_above(box.top, lip_steps, sky[static_cast<std::size_t>(x)],
                       [&](int row) { return field(solid, u_of(box.left + x), w_of(row)); });
    }
    Patterns patterns;
    Patterns vein_patterns;
    for (int py = box.top; py < box.top + box.height; py += 1) {
        const float w = w_of(py);
        for (int px = box.left; px < box.left + box.width; px += 1) {
            const float u = u_of(px);
            if (beyond(grid, u, w, pixels)) {
                continue;
            }
            const float value = field(solid, u, w);
            int& open = sky[static_cast<std::size_t>(px - box.left)];
            const int under = py - open;
            if (value < 0.5F) {
                open = py;
            }
            const auto column =
                static_cast<std::int64_t>(std::floor((u + grid.x / grid.cell) * pixels));
            float alpha = (value - 0.5F) * pixels + 0.5F;
            if (alpha <= 0.0F && tall > 0.0F) {
                alpha = tuft_at(solid, look, u, w, pixels, column, tall);
            }
            if (alpha <= 0.0F) {
                continue;
            }
            // How far up, in pixels, the open sky is (up to the lip).
            const float depth =
                under <= lip_steps ? static_cast<float>(under) / std::max(lip_pixels, 1.0F) : 1.0F;
            // Its speckle where it is in the world: the same across grids side by side.
            const float grain = speckle(
                column, static_cast<std::int64_t>(std::floor((w + grid.y / grid.cell) * pixels)));
            const bool inside = value >= 0.5F;
            const float made_of =
                material_where(patterned && inside, grid, look, u, w, pixels, patterns);
            const std::uint32_t colour = with_veins(
                grid, look, inside, u, w, pixels,
                ground_colour(look, alpha, depth, grain, made_of, lowness(grid, look, w)),
                vein_patterns);
            out[static_cast<std::size_t>(py - box.top) * static_cast<std::size_t>(box.width) +
                static_cast<std::size_t>(px - box.left)] = colour;
        }
    }
    return out;
}

/// The box of a part's picture that cells changed since it was made reach: the cells it was made
/// from (`before`) and those it shows now (`now`, laid as cells_seen lays them), their pixels and
/// those they are smoothed with, lit from or grow tufts into. Empty when they reach none.
PixelBox changed_box(const std::vector<std::uint8_t>& before, const std::vector<std::uint8_t>& now,
                     std::int64_t above, std::int64_t below, std::int64_t smooth, int pixels,
                     int side) {
    const std::int64_t wide = part_cells + 2 + (2 * smooth);
    std::int64_t first_column = wide;
    std::int64_t last_column = -1;
    std::int64_t first_row = std::numeric_limits<std::int64_t>::max();
    std::int64_t last_row = -1;
    for (std::size_t i = 0; i < now.size(); i += 1U) {
        if (now[i] != before[i]) {
            const auto row = static_cast<std::int64_t>(i) / wide;
            const auto column = static_cast<std::int64_t>(i) % wide;
            first_column = std::min(first_column, column);
            last_column = std::max(last_column, column);
            first_row = std::min(first_row, row);
            last_row = std::max(last_row, row);
        }
    }
    if (last_column < 0) {
        return {};
    }
    // (In cells of the part, from its top-left: seen starts 1 + smooth left of it, and above + 1
    // + smooth over it.)
    const std::int64_t margin = smooth + 2;
    const std::int64_t c_from = first_column - 1 - smooth - margin;
    const std::int64_t c_to = last_column - 1 - smooth + margin + 1;
    const std::int64_t r_from = first_row - above - 1 - smooth - margin - below;
    const std::int64_t r_to = last_row - above - 1 - smooth + margin + above + 1;
    const auto to_pixel = [pixels, side](std::int64_t cells, int extra) {
        return static_cast<int>(std::clamp<std::int64_t>((cells * pixels) + extra, 0, side));
    };
    PixelBox box;
    box.left = to_pixel(c_from, 0);
    box.top = to_pixel(r_from, 0);
    box.width = to_pixel(c_to, 2) - box.left;
    box.height = to_pixel(r_to, 2) - box.top;
    if (box.width <= 0 || box.height <= 0) {
        return {};
    }
    return box;
}

/// Where a part's picture lies: its first cell, the rows over it it shows, its side in pixels.
struct PartAt {
    std::int64_t c0 = 0;
    std::int64_t r0 = 0;
    std::int64_t above = 0;
    int side = 0;
};

/// Paints a part's picture again: only the `changed` box of one already painted (nothing when
/// what changed reaches none of its pixels), else the whole picture.
void repaint(app::Renderer& renderer, int image, const Grid& grid, const Look& look,
             const PartAt& at, const PixelBox* changed) {
    if (changed != nullptr &&
        (changed->width == 0 ||
         renderer.update_image(image, changed->left, changed->top, changed->width, changed->height,
                               paint(grid, look, at.c0, at.r0, at.above, *changed)))) {
        return;
    }
    renderer.set_image(image, at.side, at.side,
                       paint(grid, look, at.c0, at.r0, at.above, PixelBox{0, 0, at.side, at.side}),
                       true);
}

/// Makes a part's picture again from the cells it now shows (`seen`): only where they changed
/// when it was `painted` whole before.
void redo(app::Renderer& renderer, sprite2d::MadePictures& made, const Grid& grid, const Look& look,
          Part& part, std::vector<std::uint8_t> seen, bool painted, const PartAt& at) {
    const auto pixels = static_cast<int>(std::max(look.pixels, 1U));
    const std::int64_t below = tuft_rows(grid, look);
    const PixelBox changed =
        painted ? changed_box(part.seen, seen, at.above, below,
                              static_cast<std::int64_t>(look.smooth), pixels, at.side)
                : PixelBox{};
    part.empty = !grid.any_in(grid.x + static_cast<float>(at.c0) * grid.cell,
                              grid.y + static_cast<float>(at.r0) * grid.cell,
                              grid.x + static_cast<float>(at.c0 + part_cells) * grid.cell,
                              grid.y + static_cast<float>(at.r0 + part_cells + below) * grid.cell);
    if (part.image == 0) {
        part.image = made.take();
    }
    part.seen = std::move(seen);
    if (!part.empty) {
        repaint(renderer, part.image, grid, look, at, painted ? &changed : nullptr);
    }
}

/// Makes again, within the window, the pictures of the parts whose cells changed since they
/// were made, and of those never made, as far as the window's budget goes. A picture already
/// made is made again only in the box its changed cells reach (digging: a few cells).
void remake(app::Renderer& renderer, sprite2d::MadePictures& made, const Grid& grid,
            const Look& look, Drawn& drawn, std::uint32_t revision, Window& window) {
    const auto pixels = static_cast<int>(std::max(look.pixels, 1U));
    const int side = static_cast<int>(part_cells) * pixels + 2;
    const auto above =
        static_cast<std::int64_t>(std::ceil(std::max(look.lip, 0.0F) / grid.cell)) + 1;
    for (std::int64_t pr = window.first_row; pr <= window.last_row; pr += 1) {
        for (std::int64_t pc = window.first_column; pc <= window.last_column; pc += 1) {
            Part& part = drawn.parts[static_cast<std::size_t>(pr * drawn.columns + pc)];
            if (part.revision == revision) {
                continue;
            }
            const std::int64_t c0 = pc * part_cells;
            const std::int64_t r0 = pr * part_cells;
            const std::int64_t below = tuft_rows(grid, look);
            std::vector<std::uint8_t> seen =
                cells_seen(grid, c0, r0, above, below, static_cast<std::int64_t>(look.smooth));
            if (part.image != 0 && seen == part.seen) {
                part.revision = revision;
                continue;
            }
            // Only whole pictures count against the budget: a dug few cells are painted at once.
            const bool painted = part.image != 0 && !part.empty && part.seen.size() == seen.size();
            const bool must = window.sees(pc, pr) && part.image == 0;
            if (!painted && !must && !window.spend()) {
                continue; // (the next frame)
            }
            part.revision = revision;
            redo(renderer, made, grid, look, part, std::move(seen), painted, {c0, r0, above, side});
        }
    }
}

void forget_gone(app::Renderer& renderer, std::map<std::uint64_t, Drawn>& drawn,
                 const Cells& cells) {
    for (auto entry = drawn.begin(); entry != drawn.end();) {
        if (cells.grids.contains(entry->first)) {
            ++entry;
            continue;
        }
        for (const Part& part : entry->second.parts) {
            if (part.image != 0) {
                renderer.drop_image(part.image);
            }
        }
        entry = drawn.erase(entry);
    }
}

/// The cells a liquid's part depends on: how much liquid they hold (in sixteenths), and the
/// ground around (its banks).
std::vector<std::uint8_t> wet_seen(const Grid& grid, std::int64_t c0, std::int64_t r0,
                                   std::int64_t smooth) {
    std::vector<std::uint8_t> seen;
    for (std::int64_t row = r0 - 2 - smooth; row <= r0 + part_cells + 1 + smooth; row += 1) {
        for (std::int64_t column = c0 - 2 - smooth; column <= c0 + part_cells + 1 + smooth;
             column += 1) {
            const auto amount = static_cast<std::uint8_t>(
                std::lround(std::clamp(grid.water_at(column, row), 0.0F, 1.0F) * 15.0F));
            seen.push_back(static_cast<std::uint8_t>((static_cast<unsigned>(amount) << 1U) |
                                                     (grid.around(column, row) ? 1U : 0U)));
        }
    }
    return seen;
}

/// A cell of the ground as seen across grids side by side: the grid that stands for it (this
/// one, or the one beside past its columns) and the cell in it; null when none holds it.
std::pair<const Grid*, std::int64_t> seen_cell(const Cells& cells, const Grid& grid,
                                               std::int64_t column, std::int64_t row) {
    if (column >= 0 && column < grid.owned_columns()) {
        return {grid.inside(column, row) ? &grid : nullptr, column};
    }
    const float x = grid.x + (static_cast<float>(column) + 0.5F) * grid.cell;
    for (const auto& [link, other] : cells.grids) {
        if (&other == &grid || other.layer != grid.layer || other.cell != grid.cell) {
            continue;
        }
        const std::int64_t there = other.column_of(x);
        const std::int64_t other_row =
            other.row_of(grid.y + (static_cast<float>(row) + 0.5F) * grid.cell);
        if (there >= 0 && there < other.owned_columns() && other.inside(there, other_row)) {
            return {&other, there};
        }
    }
    return {nullptr, 0};
}

/// The liquid around a part as its drawing sees it (across the grids beside it): how much each
/// cell shows, the root of what it holds (a little liquid shows as a small round drop); a
/// solid cell beside or under liquid takes the most of its neighbours, so that the liquid meets
/// its banks with no gap (the ground is drawn over it there).
class LiquidView {
public:
    LiquidView(const Cells& cells, const Grid& grid, std::int64_t c0, std::int64_t r0,
               std::int64_t count)
        : first_column_(c0 - 3), first_row_(r0 - 3), side_(count + 6),
          amounts_(static_cast<std::size_t>(side_ * side_), 0.0F),
          solid_(static_cast<std::size_t>(side_ * side_), 1U) {
        for (std::int64_t r = 0; r < side_; r += 1) {
            for (std::int64_t c = 0; c < side_; c += 1) {
                const std::int64_t column = first_column_ + c;
                const std::int64_t row = first_row_ + r;
                const auto [owner, there] = seen_cell(cells, grid, column, row);
                if (owner == nullptr) {
                    continue;
                }
                const std::int64_t owner_row =
                    owner->row_of(grid.y + (static_cast<float>(row) + 0.5F) * grid.cell);
                const auto at = static_cast<std::size_t>(r * side_ + c);
                solid_[at] = owner->at(there, owner_row) ? 1U : 0U;
                amounts_[at] = std::sqrt(std::clamp(owner->water_at(there, owner_row), 0.0F, 1.0F));
            }
        }
    }

    [[nodiscard]] float shown(std::int64_t column, std::int64_t row) const {
        const std::int64_t c = column - first_column_;
        const std::int64_t r = row - first_row_;
        if (c < 1 || r < 1 || c >= side_ - 1 || r >= side_ - 1) {
            return 0.0F;
        }
        const auto at = static_cast<std::size_t>(r * side_ + c);
        if (solid_[at] == 0U) {
            return amounts_[at];
        }
        float most = 0.0F;
        for (const auto& [dc, dr] : {std::pair{0, -1}, std::pair{-1, 0}, std::pair{1, 0}}) {
            const auto near = static_cast<std::size_t>((r + dr) * side_ + c + dc);
            if (solid_[near] == 0U) {
                most = std::max(most, amounts_[near]);
            }
        }
        return most;
    }

private:
    std::int64_t first_column_;
    std::int64_t first_row_;
    std::int64_t side_;
    std::vector<float> amounts_;
    std::vector<std::uint8_t> solid_;
};

/// The liquid at (u, w), in cells: what the cells show, bilinearly between their middles.
float liquid_field(const LiquidView& view, float u, float w) {
    const float fu = u - 0.5F;
    const float fw = w - 0.5F;
    const auto c = static_cast<std::int64_t>(std::floor(fu));
    const auto r = static_cast<std::int64_t>(std::floor(fw));
    const float tu = fu - static_cast<float>(c);
    const float tw = fw - static_cast<float>(r);
    const float top = view.shown(c, r) + (view.shown(c + 1, r) - view.shown(c, r)) * tu;
    const float bottom =
        view.shown(c, r + 1) + (view.shown(c + 1, r + 1) - view.shown(c, r + 1)) * tu;
    return top + (bottom - top) * tw;
}

/// Where the liquid's edge is drawn (of liquid_field).
constexpr float liquid_edge = 0.3F;

std::uint32_t rgba(std::uint32_t red, std::uint32_t green, std::uint32_t blue, float alpha) {
    const auto a = static_cast<std::uint32_t>(std::lround(std::clamp(alpha, 0.0F, 255.0F)));
    return (channel(red) << 24U) | (channel(green) << 16U) | (channel(blue) << 8U) | a;
}

/// The picture of a liquid's part: its colour where it lies and the ground (as smoothed) is
/// not, its surface lit.
std::vector<std::uint32_t> paint_liquid(const Cells& cells, const Grid& grid, const Liquid& liquid,
                                        std::int64_t c0, std::int64_t r0, int side) {
    const LiquidView view(cells, grid, c0, r0, part_cells);
    const auto pixels = static_cast<float>(std::max(liquid.pixels, 1U));
    const auto smooth = static_cast<std::int64_t>(grid.blur);
    const Solid solid(grid, c0 - 1, r0 - 1, part_cells + 2, part_cells + 2, smooth);
    std::vector<std::uint32_t> out(static_cast<std::size_t>(side) * static_cast<std::size_t>(side),
                                   0U);
    const float surface = std::max(liquid.surface, 0.01F) / grid.cell;
    for (int py = 0; py < side; py += 1) {
        const float w = static_cast<float>(r0) + (static_cast<float>(py) - 0.5F) / pixels;
        for (int px = 0; px < side; px += 1) {
            const float u = static_cast<float>(c0) + (static_cast<float>(px) - 0.5F) / pixels;
            if (beyond(grid, u, w, pixels)) {
                continue;
            }
            const float here = liquid_field(view, u, w);
            if (here < liquid_edge || (smooth > 0 && field(solid, u, w) >= 0.5F)) {
                continue;
            }
            // Its surface: open air a little over it, lit; its edge soft.
            float lit = 0.0F;
            for (int quarter = 1; quarter <= 4; quarter += 1) {
                const float up = 0.25F * static_cast<float>(quarter);
                if (liquid_field(view, u, w - (surface * up)) < liquid_edge) {
                    lit = 1.0F - up + 0.25F;
                    break;
                }
            }
            const float soft = std::clamp((here - liquid_edge) * 10.0F, 0.0F, 1.0F);
            const auto mix = [lit](std::uint32_t body, std::uint32_t top) {
                return static_cast<std::uint32_t>(std::lround(
                    static_cast<float>(channel(body)) +
                    (static_cast<float>(channel(top)) - static_cast<float>(channel(body))) * lit));
            };
            out[static_cast<std::size_t>(py) * static_cast<std::size_t>(side) +
                static_cast<std::size_t>(px)] =
                rgba(mix(liquid.red, liquid.top_red), mix(liquid.green, liquid.top_green),
                     mix(liquid.blue, liquid.top_blue),
                     static_cast<float>(mix(liquid.alpha, liquid.top_alpha)) * soft);
        }
    }
    return out;
}

/// Makes again, within the window, the pictures of a liquid's parts whose cells changed.
void remake_liquid(app::Renderer& renderer, sprite2d::MadePictures& made, const Cells& cells,
                   const Grid& grid, const Liquid& liquid, Drawn& drawn, std::uint32_t revision,
                   Window& window) {
    const int side =
        static_cast<int>(part_cells) * static_cast<int>(std::max(liquid.pixels, 1U)) + 2;
    for (std::int64_t pr = window.first_row; pr <= window.last_row; pr += 1) {
        for (std::int64_t pc = window.first_column; pc <= window.last_column; pc += 1) {
            Part& part = drawn.parts[static_cast<std::size_t>(pr * drawn.columns + pc)];
            if (part.revision == revision || window.budget == 0) {
                continue;
            }
            const std::int64_t c0 = pc * part_cells;
            const std::int64_t r0 = pr * part_cells;
            std::vector<std::uint8_t> seen =
                wet_seen(grid, c0, r0, static_cast<std::int64_t>(grid.blur));
            part.revision = revision;
            if (part.image != 0 && seen == part.seen) {
                continue;
            }
            part.empty = std::ranges::none_of(seen, [](std::uint8_t cell) { return cell >= 4U; });
            part.seen = std::move(seen);
            if (part.empty) {
                continue;
            }
            window.budget -= window.budget > 0 ? 1 : 0;
            if (part.image == 0) {
                part.image = made.take();
            }
            renderer.set_image(part.image, side, side,
                               paint_liquid(cells, grid, liquid, c0, r0, side), true);
        }
    }
}

/// The parts of a drawn terrain (its ground or its liquid) as sprites, on layer.
void put_parts(sprite2d::LayeredDraws& draws, const Grid& grid, const Drawn& drawn, int layer,
               std::uint32_t pixels, bool unlit) {
    const float span = static_cast<float>(part_cells) * grid.cell;
    const float border = grid.cell / static_cast<float>(std::max(pixels, 1U));
    for (std::int64_t pr = 0; pr < drawn.rows; pr += 1) {
        for (std::int64_t pc = 0; pc < drawn.columns; pc += 1) {
            const Part& part = drawn.parts[static_cast<std::size_t>(pr * drawn.columns + pc)];
            if (part.empty || part.image == 0) {
                continue;
            }
            app::DrawCommand command;
            command.what = "sprite";
            command.atlas = part.image;
            command.x = grid.x + (static_cast<float>(pc) + 0.5F) * span;
            command.y = grid.y + (static_cast<float>(pr) + 0.5F) * span;
            command.width = span + 2.0F * border;
            command.height = span + 2.0F * border;
            command.lit = !unlit;
            draws.add(layer, command);
        }
    }
}

/// The parts of a grid, made ready to be drawn.
void size_parts(Drawn& drawn, const Grid& grid) {
    if (!drawn.parts.empty()) {
        return;
    }
    drawn.columns = (static_cast<std::int64_t>(grid.columns) + part_cells - 1) / part_cells;
    drawn.rows = (static_cast<std::int64_t>(grid.rows) + part_cells - 1) / part_cells;
    drawn.parts.resize(static_cast<std::size_t>(drawn.columns * drawn.rows));
}

/// A part to be painted again from nothing (it now shows other cells), its picture kept.
void reset(Part& part) {
    part.seen.clear();
    part.empty = true;
    part.revision = 0xFFFFFFFFU;
}

/// The parts of a sliding grid moved along with its cells: those that still show the same cells
/// keep their pictures; those that came in are painted again.
void follow_slide(Drawn& drawn, const Grid& grid) {
    const std::int64_t delta = grid.slid - drawn.slid;
    drawn.slid = grid.slid;
    if (delta == 0 || drawn.columns == 0) {
        return;
    }
    const std::int64_t by = delta / part_cells;
    if (delta % part_cells != 0 || std::abs(by) >= drawn.columns) {
        std::ranges::for_each(drawn.parts, reset);
        return;
    }
    for (std::int64_t row = 0; row < drawn.rows; row += 1) {
        const auto begin = drawn.parts.begin() + static_cast<std::ptrdiff_t>(row * drawn.columns);
        const auto end = begin + static_cast<std::ptrdiff_t>(drawn.columns);
        if (by > 0) {
            std::rotate(begin, begin + static_cast<std::ptrdiff_t>(by), end);
            std::for_each(end - static_cast<std::ptrdiff_t>(by), end, reset);
        } else {
            std::rotate(begin, end + static_cast<std::ptrdiff_t>(by), end);
            std::for_each(begin, begin - static_cast<std::ptrdiff_t>(by), reset);
        }
    }
}

} // namespace

/// The parts of a terrain that can be seen (with one part more all round, made before they come
/// into view), or all of them when the view is not known (no camera, a test).
Window window_of(const ecs::World& world, const Grid& grid, const Drawn& drawn) {
    Window window{0, drawn.columns - 1, 0, drawn.rows - 1, -1};
    const auto* view = world.resource<app::CameraView>();
    const auto* viewport = world.resource<app::Viewport>();
    if (view == nullptr || viewport == nullptr || view->zoom <= 0.0F) {
        return window;
    }
    const float span = static_cast<float>(part_cells) * grid.cell;
    const float screen_w = static_cast<float>(viewport->width) / (2.0F * view->zoom);
    const float screen_h = static_cast<float>(viewport->height) / (2.0F * view->zoom);
    // A turned view sees a turned rectangle: the box around it.
    const double radians = static_cast<double>(view->angle) * std::numbers::pi / 180.0;
    const auto c = static_cast<float>(std::abs(math::cos(radians)));
    const auto s = static_cast<float>(std::abs(math::sin(radians)));
    const float half_w = (c * screen_w) + (s * screen_h);
    const float half_h = (s * screen_w) + (c * screen_h);
    const auto part_at = [span](float at, float origin) {
        return static_cast<std::int64_t>(std::floor((at - origin) / span));
    };
    window.first_column = std::max<std::int64_t>(part_at(view->x - half_w, grid.x) - 1, 0);
    window.last_column =
        std::min<std::int64_t>(part_at(view->x + half_w, grid.x) + 1, drawn.columns - 1);
    window.first_row = std::max<std::int64_t>(part_at(view->y - half_h, grid.y) - 1, 0);
    window.last_row = std::min<std::int64_t>(part_at(view->y + half_h, grid.y) + 1, drawn.rows - 1);
    window.seen_first_column = part_at(view->x - half_w, grid.x);
    window.seen_last_column = part_at(view->x + half_w, grid.x);
    window.seen_first_row = part_at(view->y - half_h, grid.y);
    window.seen_last_row = part_at(view->y + half_h, grid.y);
    window.budget = paints_a_frame;
    return window;
}

void draw(ecs::World& world) {
    const auto* backend = world.resource<app::RenderBackend>();
    const auto* cells = world.resource<Cells>();
    if (backend == nullptr || cells == nullptr || !backend->renderer().makes_images()) {
        return;
    }
    app::Renderer& renderer = backend->renderer();
    Pictures& pictures = pictures_of(world);
    sprite2d::MadePictures& made = sprite2d::made_pictures(world);
    forget_gone(renderer, pictures.drawn, *cells);
    forget_gone(renderer, pictures.wet, *cells);
    auto& draws = sprite2d::layered_draws(world);
    world.each<const Terrain, const Look>(
        [&](ecs::Entity entity, const Terrain& terrain, const Look& look) {
            const auto grid = cells->grids.find(entity.to_link());
            if (grid == cells->grids.end()) {
                return;
            }
            Drawn& drawn = pictures.drawn[entity.to_link()];
            size_parts(drawn, grid->second);
            follow_slide(drawn, grid->second);
            Window window = window_of(world, grid->second, drawn);
            repaint_if_recoloured(drawn, look, window);
            remake(renderer, made, grid->second, look, drawn, terrain.revision, window);
            if (!world.has<transform2d::Hidden>(entity)) {
                put_parts(draws, grid->second, drawn, look.layer, look.pixels, look.unlit);
            }
        });
    // The liquids, by the grid they lie in (drawn as the first one in it is).
    for (const auto& [link, grid] : cells->grids) {
        const auto* liquid = grid.liquid == 0U || grid.water.empty()
                                 ? nullptr
                                 : world.get<Liquid>(ecs::Entity::from_link(grid.liquid));
        if (liquid == nullptr) {
            continue;
        }
        Drawn& drawn = pictures.wet[link];
        size_parts(drawn, grid);
        follow_slide(drawn, grid);
        Window window = window_of(world, grid, drawn);
        remake_liquid(renderer, made, *cells, grid, *liquid, drawn, grid.wet_revision, window);
        put_parts(draws, grid, drawn, liquid->layer, liquid->pixels, liquid->unlit);
    }
}

} // namespace ge::mod::terrain2d
