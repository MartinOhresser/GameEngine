#include "ge/app/spawn.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/collision2d/bounce.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/collision2d/shields.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/terrain2d/cells.hpp"
#include "ge/mod/terrain2d/terrain2d.gen.hpp"
#include "ge/mod/transform2d/frame.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <iterator>
#include <map>
#include <numbers>
#include <numeric>
#include <vector>

namespace ge::mod::terrain2d {

namespace {

Cells& cells_of(ecs::World& world) {
    if (auto* cells = world.resource<Cells>(); cells != nullptr) {
        return *cells;
    }
    return world.emplace_resource<Cells>();
}

/// A number in [-1, 1] for a whole coordinate and a seed: the same pair always gives the same.
float lattice(std::uint32_t seed, std::int64_t at) {
    std::uint64_t value = (static_cast<std::uint64_t>(seed) << 32U) ^
                          static_cast<std::uint64_t>(at) * 0x9E3779B97F4A7C15ULL;
    value ^= value >> 30U;
    value *= 0xBF58476D1CE4E5B9ULL;
    value ^= value >> 27U;
    value *= 0x94D049BB133111EBULL;
    value ^= value >> 31U;
    return static_cast<float>(value >> 40U) / static_cast<float>(1U << 23U) - 1.0F;
}

/// Smooth noise along a line, in [-1, 1]; with period more than 0 it repeats every period.
float noise(std::uint32_t seed, float at, std::int64_t period) {
    const float base = std::floor(at);
    const float t = at - base;
    auto first = static_cast<std::int64_t>(base);
    std::int64_t second = first + 1;
    if (period > 0) {
        first = ((first % period) + period) % period;
        second = ((second % period) + period) % period;
    }
    const float smooth = t * t * (3.0F - 2.0F * t);
    return lattice(seed, first) + (lattice(seed, second) - lattice(seed, first)) * smooth;
}

/// Two layers of noise: broad hills with smaller bumps on them.
float hills(std::uint32_t seed, float at, std::int64_t period) {
    return 0.7F * noise(seed, at, period) +
           0.3F * noise(seed + 1U, at * 2.0F + 17.0F, period > 0 ? period * 2 : 0);
}

/// A number in [-1, 1] for a whole point of a plane and a seed.
float lattice2(std::uint32_t seed, std::int64_t x, std::int64_t y) {
    // (Unsigned, so that it wraps around instead of overflowing; the same numbers as before.)
    return lattice(seed,
                   static_cast<std::int64_t>(static_cast<std::uint64_t>(x) * 0x632BE59BD9B4E019ULL +
                                             static_cast<std::uint64_t>(y)));
}

/// Smooth noise over a plane, in [-1, 1].
float noise2(std::uint32_t seed, float x, float y) {
    const float bx = std::floor(x);
    const float by = std::floor(y);
    const auto ix = static_cast<std::int64_t>(bx);
    const auto iy = static_cast<std::int64_t>(by);
    const float tx = (x - bx) * (x - bx) * (3.0F - 2.0F * (x - bx));
    const float ty = (y - by) * (y - by) * (3.0F - 2.0F * (y - by));
    const float top =
        lattice2(seed, ix, iy) + (lattice2(seed, ix + 1, iy) - lattice2(seed, ix, iy)) * tx;
    const float bottom = lattice2(seed, ix, iy + 1) +
                         (lattice2(seed, ix + 1, iy + 1) - lattice2(seed, ix, iy + 1)) * tx;
    return top + (bottom - top) * ty;
}

/// Three layers of plane noise, in about [-1, 1]: shapes with rougher edges.
float rough2(std::uint32_t seed, float x, float y) {
    return (0.6F * noise2(seed, x, y)) + (0.28F * noise2(seed + 1U, x * 2.1F + 5.3F, y * 2.1F)) +
           (0.12F * noise2(seed + 2U, x * 4.3F, y * 4.3F + 11.0F));
}

/// Where a grid's cells are in the cells of the noise: the world's (world) or its own.
struct Origin {
    std::int64_t column = 0;
    std::int64_t row = 0;
};

Origin origin_of(const Terrain& terrain, const Grid& grid) {
    if (!terrain.world) {
        return {};
    }
    return {static_cast<std::int64_t>(std::lround(grid.x / grid.cell)),
            static_cast<std::int64_t>(std::lround(grid.y / grid.cell))};
}

/// The top of the ground at a column of the noise, in rows of the noise.
float surface_of(const Terrain& terrain, std::int64_t column) {
    const auto at = static_cast<float>(column);
    float top = terrain.surface +
                terrain.amplitude * hills(terrain.seed, at / std::max(terrain.wavelength, 1.0F), 0);
    if (terrain.relief != 0.0F) {
        top += terrain.relief *
               hills(terrain.seed + 7U, at / std::max(terrain.relief_wavelength, 1.0F), 0);
    }
    return top;
}

/// Whether a cell of the noise, depth rows under the surface, is hollow (a cave, a gallery).
bool hollow(const Terrain& terrain, std::int64_t column, std::int64_t row, float depth) {
    if (depth < terrain.cave_depth) {
        return false;
    }
    const auto x = static_cast<float>(column);
    const auto y = static_cast<float>(row);
    if (terrain.caves > 0.0F) {
        const float size = std::max(terrain.cave_size, 1.0F);
        const float value = rough2(terrain.seed + 101U, x / size, y / size);
        if (value > 0.75F - (1.5F * terrain.caves)) {
            return true;
        }
    }
    if (terrain.tunnels > 0.0F) {
        const float size = std::max(terrain.tunnel_size, 1.0F);
        // Stretched across: galleries that run more than they climb.
        const float value = noise2(terrain.seed + 211U, x / size, y / (size * 0.4F));
        if (std::abs(value) < terrain.tunnels * 0.12F) {
            return true;
        }
    }
    return false;
}

/// Makes the columns first to last (both included) of a flat ground from its noise.
void generate_columns(const Terrain& terrain, Grid& grid, std::int64_t first, std::int64_t last) {
    const Origin origin = origin_of(terrain, grid);
    const bool hollows = terrain.caves > 0.0F || terrain.tunnels > 0.0F;
    for (std::int64_t column = first; column <= last; column += 1) {
        const std::int64_t at = origin.column + column;
        const float top = surface_of(terrain, at) - static_cast<float>(origin.row);
        for (std::uint32_t row = 0; row < grid.rows; row += 1) {
            const float depth = static_cast<float>(row) + 0.5F - top;
            const bool solid =
                depth >= 0.0F && !(hollows && hollow(terrain, at, origin.row + row, depth));
            grid.solid[grid.index(column, row)] = solid ? 1U : 0U;
        }
    }
}

void generate_flat(const Terrain& terrain, Grid& grid) {
    generate_columns(terrain, grid, 0, static_cast<std::int64_t>(grid.columns) - 1);
}

/// The last hard_rows rows of the columns first to last: solid, never dug.
void harden_columns(const Terrain& terrain, Grid& grid, std::int64_t first, std::int64_t last) {
    const std::uint32_t rows = std::min(terrain.hard_rows, grid.rows);
    for (std::uint32_t row = grid.rows - rows; row < grid.rows; row += 1) {
        for (std::int64_t column = first; column <= last; column += 1) {
            grid.solid[grid.index(column, row)] = hard_cell;
        }
    }
}

void harden_bottom(const Terrain& terrain, Grid& grid) {
    harden_columns(terrain, grid, 0, static_cast<std::int64_t>(grid.columns) - 1);
}

void generate_round(const Terrain& terrain, Grid& grid) {
    const float cx = static_cast<float>(grid.columns) / 2.0F;
    const float cy = static_cast<float>(grid.rows) / 2.0F;
    const float radius = std::min(cx, cy) - terrain.surface;
    const float around = 2.0F * std::numbers::pi_v<float> * std::max(radius, 1.0F);
    const auto period = std::max<std::int64_t>(
        static_cast<std::int64_t>(around / std::max(terrain.wavelength, 1.0F)), 3);
    for (std::uint32_t row = 0; row < grid.rows; row += 1) {
        for (std::uint32_t column = 0; column < grid.columns; column += 1) {
            const float dx = static_cast<float>(column) + 0.5F - cx;
            const float dy = static_cast<float>(row) + 0.5F - cy;
            const float turn = (math::atan2(dy, dx) / (2.0F * std::numbers::pi_v<float>)+0.5F);
            const float edge =
                radius +
                terrain.amplitude * hills(terrain.seed, turn * static_cast<float>(period), period);
            if (dx * dx + dy * dy <= edge * edge) {
                grid.solid[grid.index(column, row)] = 1U;
            }
        }
    }
}

std::uint32_t count_solid(const Grid& grid) {
    return static_cast<std::uint32_t>(std::ranges::count(grid.solid, std::uint8_t{1}));
}

/// Half the width and half the height of the box that holds a Shape.
std::pair<float, float> half_sizes(const Shape& shape) {
    if (shape.radius > 0.0F) {
        return {shape.radius, shape.radius};
    }
    // Its widest row (a slope leans its sides out downwards, or upwards when negative).
    const float half_h = shape.height / 2.0F;
    return {std::max(0.0F, (shape.width / 2.0F) + (std::abs(shape.slope) * half_h)), half_h};
}

/// Applies a Shape to the grid, within the columns from to to (all of them by default).
void apply_shape(const Shape& shape, const transform2d::Position& at, Grid& grid,
                 std::int64_t from = 0, std::int64_t to = -1) {
    const bool disc = shape.radius > 0.0F;
    const float lean = disc ? 0.0F : shape.slope;
    const auto [half_w, half_h] = half_sizes(shape);
    const std::int64_t last = to < 0 ? static_cast<std::int64_t>(grid.columns) - 1 : to;
    const std::int64_t first_column =
        std::max<std::int64_t>(grid.column_of(at.x - half_w), std::max<std::int64_t>(from, 0));
    const std::int64_t last_column = std::min<std::int64_t>(
        grid.column_of(at.x + half_w),
        std::min<std::int64_t>(last, static_cast<std::int64_t>(grid.columns) - 1));
    const std::int64_t first_row = std::max<std::int64_t>(grid.row_of(at.y - half_h), 0);
    const std::int64_t last_row = std::min<std::int64_t>(grid.row_of(at.y + half_h),
                                                         static_cast<std::int64_t>(grid.rows) - 1);
    for (std::int64_t row = first_row; row <= last_row; row += 1) {
        for (std::int64_t column = first_column; column <= last_column; column += 1) {
            const float mx = grid.x + (static_cast<float>(column) + 0.5F) * grid.cell - at.x;
            const float my = grid.y + (static_cast<float>(row) + 0.5F) * grid.cell - at.y;
            const bool in =
                disc ? mx * mx + my * my <= shape.radius * shape.radius
                     : std::abs(mx) <= (shape.width / 2.0F) + (lean * my) && std::abs(my) <= half_h;
            if (in) {
                std::uint8_t cell = 0U;
                if (shape.fill) {
                    cell = shape.hard ? hard_cell : 1U;
                }
                grid.solid[grid.index(column, row)] = cell;
            }
        }
    }
}

/// Whether a point of the world is in a solid cell of one of the grids; covered tells whether
/// any of them holds that point's column at all.
bool solid_at(const std::vector<const Grid*>& grids, float x, float y, bool& covered) {
    covered = false;
    for (const Grid* grid : grids) {
        const std::int64_t column = grid->column_of(x);
        if (column < 0 || column >= static_cast<std::int64_t>(grid->columns)) {
            continue;
        }
        covered = true;
        if (grid->at(column, grid->row_of(y))) {
            return true;
        }
    }
    return false;
}

/// The top of the ground in the column of (x, y) within reach of y (up out of it, or down onto
/// it), or false when there is none.
bool ground_top(const std::vector<const Grid*>& grids, float x, float y, float reach, float& top) {
    bool covered = false;
    // Above or below every grid that holds its column: looked for from the top of the highest.
    bool within = false;
    float highest = 0.0F;
    for (const Grid* grid : grids) {
        const std::int64_t column = grid->column_of(x);
        if (column < 0 || column >= static_cast<std::int64_t>(grid->columns)) {
            continue;
        }
        highest = covered ? std::min(highest, grid->y) : grid->y;
        covered = true;
        const std::int64_t row = grid->row_of(y);
        within = within || (row >= 0 && row < static_cast<std::int64_t>(grid->rows));
    }
    if (!covered) {
        return false;
    }
    if (!within) {
        y = highest;
    }
    const bool inside = solid_at(grids, x, y, covered);
    const float step = grids.front()->cell;
    float moved = 0.0F;
    while (moved <= reach) {
        const float at = inside ? y - moved : y + moved;
        const bool solid = solid_at(grids, x, at, covered);
        if (inside != solid) {
            // The first open cell above, or the first solid one below: its edge is the top.
            const Grid* grid = grids.front();
            const float edge = grid->y + (static_cast<float>(grid->row_of(at)) * grid->cell);
            top = inside ? edge + grid->cell : edge;
            return true;
        }
        moved += step;
    }
    return false;
}

/// The terrains a body collides with: those whose layer its mask includes.
std::vector<const Grid*> grids_for(const Cells& cells, std::uint32_t mask) {
    std::vector<const Grid*> found;
    for (const auto& [link, grid] : cells.grids) {
        if ((grid.layer & mask) != 0U) {
            found.push_back(&grid);
        }
    }
    return found;
}

/// In the open (a cave): onto the nearest solid cell within reach cells, turned so that its
/// foot is on it (floor, wall or ceiling). Returns false when there is none that near.
bool cling_to(ecs::World& world, ecs::Entity entity, const std::vector<const Grid*>& grids,
              transform2d::Position& at) {
    float best = 1e9F;
    float bx = 0.0F;
    float by = 0.0F;
    for (const Grid* grid : grids) {
        const std::int64_t c0 = grid->column_of(at.x);
        const std::int64_t r0 = grid->row_of(at.y);
        for (std::int64_t dr = -12; dr <= 12; dr += 1) {
            for (std::int64_t dc = -12; dc <= 12; dc += 1) {
                if (!grid->at(c0 + dc, r0 + dr)) {
                    continue;
                }
                const float cx = grid->x + (static_cast<float>(c0 + dc) + 0.5F) * grid->cell;
                const float cy = grid->y + (static_cast<float>(r0 + dr) + 0.5F) * grid->cell;
                const float far = math::hypot(cx - at.x, cy - at.y);
                if (far < best) {
                    best = far;
                    bx = cx;
                    by = cy;
                }
            }
        }
    }
    if (best > 1e8F || best <= 0.0F) {
        return false;
    }
    const float dx = (bx - at.x) / best;
    const float dy = (by - at.y) / best;
    const float half = grids.front()->cell * 0.5F;
    at.x = bx - dx * half;
    at.y = by - dy * half;
    if (auto* rotation = world.get<transform2d::Rotation>(entity); rotation != nullptr) {
        rotation->angle = math::atan2(-dx, dy) * 180.0F / std::numbers::pi_v<float>;
    }
    return true;
}

/// One Settle: watched (keep), settled, buried (embed) or clinging (cling).
void settle_one(ecs::World& world, ecs::Entity entity, const Cells& cells, Settle& settle,
                transform2d::Position& at, float tick) {
    const std::vector<const Grid*> grids = grids_for(cells, settle.layers);
    if (grids.empty()) {
        return;
    }
    bool covered = false;
    if (settle.settled && settle.keep) {
        const float top = at.y - settle.offset_y;
        if (!solid_at(grids, at.x, top + (grids.front()->cell * 0.5F), covered) && covered) {
            settle.settled = false; // its ground is gone: down to the next
        }
    }
    if (settle.settled) {
        return;
    }
    float top = 0.0F;
    // Looked for from where its top would be: the parts of one thing settle on the same ground.
    if (!ground_top(grids, at.x, at.y - settle.offset_y, settle.reach, top)) {
        return;
    }
    const float there = top + settle.offset_y;
    if (settle.landed && settle.fall > 0.0F && there > at.y + settle.fall * tick) {
        at.y += settle.fall * tick; // falling to its new ground
        return;
    }
    at.y = there;
    settle.settled = true;
    settle.landed = true;
    const float step = grids.front()->cell;
    if (settle.cling && !solid_at(grids, at.x, at.y, covered) &&
        cling_to(world, entity, grids, at)) {
        return;
    }
    // Buried in a cave: further down, into the rock.
    float down = 0.0F;
    while (settle.embed && down < settle.reach) {
        if (solid_at(grids, at.x, at.y, covered) || !covered) {
            break;
        }
        at.y += step;
        down += step;
    }
    if (settle.embed && solid_at(grids, at.x, at.y, covered)) {
        at.y += step;
    }
}

/// A body's box during the solving: its middle and half sizes.
struct Box {
    float x = 0.0F;
    float y = 0.0F;
    float half_w = 0.0F;
    float half_h = 0.0F;
};

bool free_at(const std::vector<const Grid*>& grids, const Box& box, float x, float y) {
    return std::ranges::none_of(grids, [&](const Grid* grid) {
        return grid->blocks(x - box.half_w, y - box.half_h, x + box.half_w, y + box.half_h);
    });
}

/// The grids a body could touch this tick: the box it is in and where it goes, with room around
/// for the ways it may be moved out of the ground. All of them when none is near.
std::vector<const Grid*> grids_near(const std::vector<const Grid*>& grids, const Box& box, float dx,
                                    float dy) {
    constexpr float room = 400.0F;
    std::vector<const Grid*> near;
    std::ranges::copy_if(grids, std::back_inserter(near), [&](const Grid* grid) {
        const float right = grid->x + (static_cast<float>(grid->columns) * grid->cell);
        const float bottom = grid->y + (static_cast<float>(grid->rows) * grid->cell);
        const float reach_x = box.half_w + std::abs(dx) + room;
        const float reach_y = box.half_h + std::abs(dy) + room;
        return box.x + reach_x >= grid->x && box.x - reach_x <= right &&
               box.y + reach_y >= grid->y && box.y - reach_y <= bottom;
    });
    return near.empty() ? grids : near;
}

/// The smallest cell side of the grids: the steps of the solving are half of it.
float finest(const std::vector<const Grid*>& grids) {
    float side = grids.front()->cell;
    for (const Grid* grid : grids) {
        side = std::min(side, grid->cell);
    }
    return side;
}

/// What stopped a body during one tick.
struct Stops {
    bool below = false;
    bool above = false;
    bool left = false;
    bool right = false;
};

/// Lifts the box onto the ground at next when it is no more than climb higher (as little as it
/// takes: a slope of smoothed ground is climbed evenly); false when it is higher.
bool climb_to(const std::vector<const Grid*>& grids, Box& box, float next, float climb) {
    const int steps = static_cast<int>(std::floor(climb));
    for (int step = 1; step <= steps; step += 1) {
        const auto lift = static_cast<float>(step);
        if (free_at(grids, box, next, box.y - lift)) {
            float low = lift;
            float high = lift - 1.0F;
            for (int round = 0; round < 10; round += 1) {
                const float middle = (low + high) / 2.0F;
                (free_at(grids, box, next, box.y - middle) ? low : high) = middle;
            }
            box.x = next;
            box.y -= low;
            return true;
        }
    }
    return false;
}

/// Moves the box along x by dx in small steps; low steps of ground are climbed while it stands.
void move_x(const std::vector<const Grid*>& grids, Box& box, float dx, float climb, Stops& stops) {
    const float side = finest(grids);
    const auto steps = static_cast<int>(std::ceil(std::abs(dx) / (side * 0.5F)));
    for (int step = 0; step < steps; step += 1) {
        const float next = box.x + dx / static_cast<float>(steps);
        if (free_at(grids, box, next, box.y)) {
            box.x = next;
            continue;
        }
        const bool standing = !free_at(grids, box, box.x, box.y + 1.0F);
        if (!standing || !climb_to(grids, box, next, climb)) {
            // Comes up against the wall, as close as a hundredth of a cell.
            float low = box.x;
            float high = next;
            for (int round = 0; round < 12; round += 1) {
                const float middle = (low + high) / 2.0F;
                (free_at(grids, box, middle, box.y) ? low : high) = middle;
            }
            box.x = low;
            (dx > 0.0F ? stops.right : stops.left) = true;
            return;
        }
    }
}

void move_y(const std::vector<const Grid*>& grids, Box& box, float dy, Stops& stops) {
    const float side = finest(grids);
    const auto steps = static_cast<int>(std::ceil(std::abs(dy) / (side * 0.5F)));
    for (int step = 0; step < steps; step += 1) {
        const float next = box.y + dy / static_cast<float>(steps);
        if (free_at(grids, box, box.x, next)) {
            box.y = next;
            continue;
        }
        float low = box.y;
        float high = next;
        for (int round = 0; round < 12; round += 1) {
            const float middle = (low + high) / 2.0F;
            (free_at(grids, box, box.x, middle) ? low : high) = middle;
        }
        box.y = low;
        (dy > 0.0F ? stops.below : stops.above) = true;
        return;
    }
}

/// Puts a box that walked off a low step (down a slope, down a stair) back on the ground under it,
/// if that ground is no more than climb below; false when it is further (the body falls).
bool step_down(const std::vector<const Grid*>& grids, Box& box, float climb) {
    const int steps = static_cast<int>(std::floor(climb + 1.0F));
    for (int step = 1; step <= steps; step += 1) {
        const auto drop = static_cast<float>(step);
        if (free_at(grids, box, box.x, box.y + drop)) {
            continue;
        }
        float low = box.y + drop - 1.0F;
        float high = box.y + drop;
        for (int round = 0; round < 12; round += 1) {
            const float middle = (low + high) / 2.0F;
            (free_at(grids, box, box.x, middle) ? low : high) = middle;
        }
        box.y = low;
        return true;
    }
    return false;
}

/// Lifts a box that is inside the ground up to the first free place, a cell at a time.
/// Which grid stands for each column where grids of a ground that goes on overlap: the one laid
/// further right, from where it starts.
void share_columns(Cells& cells) {
    for (auto& [link, grid] : cells.grids) {
        grid.owned = -1;
        if (!grid.edges_continue) {
            continue;
        }
        for (const auto& [other_link, other] : cells.grids) {
            if (other_link == link || !other.edges_continue || other.layer != grid.layer ||
                other.x <= grid.x || other.cell != grid.cell ||
                other.x >= grid.x + static_cast<float>(grid.columns) * grid.cell ||
                other.y + static_cast<float>(other.rows) * other.cell <= grid.y ||
                other.y >= grid.y + static_cast<float>(grid.rows) * grid.cell) {
                continue;
            }
            const auto from =
                static_cast<std::int64_t>(std::lround((other.x - grid.x) / grid.cell));
            grid.owned = grid.owned < 0 ? from : std::min(grid.owned, from);
        }
    }
}

/// Out of the ground by the shortest way, when there is one near (pushed into a wall by
/// something else, a barrier, a slope): up first, then to the sides, then down. Returns
/// whether it went up (out onto the ground).
bool step_out(const std::vector<const Grid*>& grids, Box& box) {
    const float side = finest(grids);
    for (int step = 1; step <= 6; step += 1) {
        const float far = side * static_cast<float>(step);
        for (const auto& [dx, dy] :
             {std::pair{0.0F, -1.0F}, std::pair{-1.0F, 0.0F}, std::pair{1.0F, 0.0F},
              std::pair{-0.7F, -0.7F}, std::pair{0.7F, -0.7F}, std::pair{0.0F, 1.0F}}) {
            if (!free_at(grids, box, box.x + dx * far, box.y + dy * far)) {
                continue;
            }
            // As close to where it was as it can be.
            float low = far;
            float high = far - side;
            for (int round = 0; round < 12; round += 1) {
                const float middle = (low + high) / 2.0F;
                (free_at(grids, box, box.x + dx * middle, box.y + dy * middle) ? low : high) =
                    middle;
            }
            box.x += dx * low;
            box.y += dy * low;
            return dy < 0.0F;
        }
    }
    return false;
}

bool lift_out(const std::vector<const Grid*>& grids, Box& box) {
    if (free_at(grids, box, box.x, box.y)) {
        return false;
    }
    // Just inside: out by the shortest way (never through the ground above it).
    const bool moved_up = step_out(grids, box);
    if (free_at(grids, box, box.x, box.y)) {
        return moved_up;
    }
    const float side = finest(grids);
    for (int step = 1; step < 4096; step += 1) {
        const float y = box.y - side * static_cast<float>(step);
        if (free_at(grids, box, box.x, y)) {
            // Settles on the ground it came out of rather than a cell above it.
            float low = y;
            float high = y + side;
            for (int round = 0; round < 12; round += 1) {
                const float middle = (low + high) / 2.0F;
                (free_at(grids, box, box.x, middle) ? low : high) = middle;
            }
            box.y = low;
            return true;
        }
    }
    return false;
}

/// The solving of a body that is local (collision2d.Body.local): the same as for an upright one,
/// along its own right and its own down instead of the world's x and y, so that it climbs low
/// steps, sticks to the ground and comes out of it toward its own up, on a round world.
struct Along {
    const std::vector<const Grid*>* grids = nullptr;
    transform2d::Frame frame;

    [[nodiscard]] bool free(const Box& box, float right, float down) const {
        const transform2d::Velocity at = frame.to_world(right, down);
        return free_at(*grids, box, box.x + at.x, box.y + at.y);
    }
    void shift(Box& box, float right, float down) const {
        const transform2d::Velocity at = frame.to_world(right, down);
        box.x += at.x;
        box.y += at.y;
    }

    /// Up onto the ground ahead (right more along its right) when it is no more than climb
    /// higher; false when it is higher.
    bool climb_to(Box& box, float right, float climb) const {
        const int steps = static_cast<int>(std::floor(climb));
        for (int step = 1; step <= steps; step += 1) {
            const auto lift = static_cast<float>(step);
            if (!free(box, right, -lift)) {
                continue;
            }
            float low = lift;
            float high = lift - 1.0F;
            for (int round = 0; round < 10; round += 1) {
                const float middle = (low + high) / 2.0F;
                (free(box, right, -middle) ? low : high) = middle;
            }
            shift(box, right, -low);
            return true;
        }
        return false;
    }

    /// Moves the box by distance along its right (sideways) or its down, in small steps; true when
    /// something stopped it (then it is as close as a hundredth of a cell).
    bool move(Box& box, float distance, bool sideways, float climb) const {
        const float side = finest(*grids);
        const auto steps = static_cast<int>(std::ceil(std::abs(distance) / (side * 0.5F)));
        const float each = steps == 0 ? 0.0F : distance / static_cast<float>(steps);
        for (int step = 0; step < steps; step += 1) {
            const float right = sideways ? each : 0.0F;
            const float down = sideways ? 0.0F : each;
            if (free(box, right, down)) {
                shift(box, right, down);
                continue;
            }
            if (sideways && climb > 0.0F && climb_to(box, right, climb)) {
                continue;
            }
            float low = 0.0F;
            float high = 1.0F;
            for (int round = 0; round < 12; round += 1) {
                const float middle = (low + high) / 2.0F;
                (free(box, right * middle, down * middle) ? low : high) = middle;
            }
            shift(box, right * low, down * low);
            return true;
        }
        return false;
    }

    /// Back on the ground under it, no more than climb below; false when it is further.
    bool step_down(Box& box, float climb) const {
        const int steps = static_cast<int>(std::floor(climb + 1.0F));
        for (int step = 1; step <= steps; step += 1) {
            const auto drop = static_cast<float>(step);
            if (free(box, 0.0F, drop)) {
                continue;
            }
            float low = drop - 1.0F;
            float high = drop;
            for (int round = 0; round < 12; round += 1) {
                const float middle = (low + high) / 2.0F;
                (free(box, 0.0F, middle) ? low : high) = middle;
            }
            shift(box, 0.0F, low);
            return true;
        }
        return false;
    }

    /// Out of the ground toward its up, to the first free place.
    bool lift_out(Box& box) const {
        if (free(box, 0.0F, 0.0F)) {
            return false;
        }
        const float side = finest(*grids);
        for (int step = 1; step < 4096; step += 1) {
            const float up = side * static_cast<float>(step);
            if (free(box, 0.0F, -up)) {
                float low = up;
                float high = up - side;
                for (int round = 0; round < 12; round += 1) {
                    const float middle = (low + high) / 2.0F;
                    (free(box, 0.0F, -middle) ? low : high) = middle;
                }
                shift(box, 0.0F, -low);
                return true;
            }
        }
        return false;
    }
};

/// What the tick of a local body does: its box moved, what stopped it, its speed (all in its own
/// frame), the speed of what stopped it taken away.
void solve_local(const Along& along, Box& box, transform2d::Velocity& own, float step, float climb,
                 bool stick, Stops& stops) {
    const float right = own.x * step;
    const float down = own.y * step;
    stops.below = along.lift_out(box);
    const bool standing = !along.free(box, 0.0F, 1.0F);
    if (along.move(box, right, true, standing ? climb : 0.0F)) {
        (right > 0.0F ? stops.right : stops.left) = true;
    }
    if (along.move(box, down, false, 0.0F)) {
        (down > 0.0F ? stops.below : stops.above) = true;
    }
    if (stick && standing && !stops.below && own.y >= 0.0F && right != 0.0F) {
        stops.below = along.step_down(box, climb);
    }
    if ((stops.below && own.y > 0.0F) || (stops.above && own.y < 0.0F)) {
        own.y = 0.0F;
    }
    if ((stops.left && own.x < 0.0F) || (stops.right && own.x > 0.0F)) {
        own.x = 0.0F;
    }
}

void note(collision2d::Blocked* blocked, const Stops& stops) {
    if (blocked == nullptr) {
        return;
    }
    blocked->below = blocked->below || stops.below;
    blocked->above = blocked->above || stops.above;
    blocked->left = blocked->left || stops.left;
    blocked->right = blocked->right || stops.right;
}

} // namespace

namespace {

/// A sliding ground that has moved this tick, and the columns that came in.
struct Slid {
    std::uint64_t link = 0U;
    std::int64_t first = 0;
    std::int64_t last = -1;
    bool remade = false; ///< All of it made again (another seed).
};

/// Moves a sliding grid along so that its target is within slide columns of its middle;
/// returns the columns that came in (none when it did not move).
Slid slide_one(const Terrain& terrain, Grid& grid, float target_x) {
    const auto width = static_cast<std::int64_t>(grid.columns);
    if (grid.seed != terrain.seed) {
        // Another seed: another world, all of it made again.
        grid.seed = terrain.seed;
        std::ranges::fill(grid.water, 0.0F);
        generate_columns(terrain, grid, 0, width - 1);
        harden_columns(terrain, grid, 0, width - 1);
        return {0U, 0, width - 1, true};
    }
    const auto step =
        std::clamp<std::int64_t>(terrain.slide, 1, std::max<std::int64_t>(width / 2, 1));
    const std::int64_t off = grid.column_of(target_x) - (width / 2);
    if (std::abs(off) <= step) {
        return {};
    }
    // Whole steps, so that its pictures move by whole parts.
    const std::int64_t delta = (off / step) * step;
    const auto [first, last] = grid.move_along(delta);
    generate_columns(terrain, grid, first, last);
    harden_columns(terrain, grid, first, last);
    return {0U, first, last};
}

/// The lasting Shapes over the columns that came in, made again there. On a ground made again
/// (another seed), what had settled on it settles again on the new one (it had settled on the
/// ground made before: under it now, or in the air), and its Shape is made again once it has.
void reshape(ecs::World& world, Grid& grid, const Slid& slid) {
    world.each<Shape, const transform2d::Position>(
        [&](ecs::Entity entity, Shape& shape, const transform2d::Position& at) {
            if (!shape.lasting || !shape.applied || (grid.layer & shape.layers) == 0U) {
                return;
            }
            if (slid.remade && world.has<Settle>(entity)) {
                shape.applied = false;
                return;
            }
            apply_shape(shape, at, grid, slid.first, slid.last);
        });
    if (!slid.remade) {
        return;
    }
    const float left = grid.x;
    const float right = grid.x + static_cast<float>(grid.columns) * grid.cell;
    world.each<Settle, const transform2d::Position>(
        [&](ecs::Entity, Settle& settle, const transform2d::Position& at) {
            if ((settle.layers & grid.layer) != 0U && at.x >= left && at.x < right) {
                settle.settled = false;
                settle.landed = false; // put there at once, not fallen to
            }
        });
}

/// The Liquids whose place came in: poured again (their liquid had gone with their columns).
void pour_again(ecs::World& world, Cells& cells, const Grid& grid, const Slid& slid) {
    for (auto& [link, pool] : cells.pools) {
        if (pool.grid != slid.link) {
            continue;
        }
        const auto* at = world.get<transform2d::Position>(ecs::Entity::from_link(link));
        const std::int64_t column = at != nullptr ? grid.column_of(at->x) : -1;
        if (column >= slid.first && column <= slid.last) {
            pool.grid = 0U;
        }
    }
}

} // namespace

void slide(ecs::World& world) {
    Cells& cells = cells_of(world);
    std::vector<Slid> moved;
    world.each<Terrain, transform2d::Position>(
        [&](ecs::Entity entity, Terrain& terrain, transform2d::Position& at) {
            const auto found = cells.grids.find(entity.to_link());
            if (terrain.slide == 0U || !terrain.generated || found == cells.grids.end()) {
                return;
            }
            const auto* target = world.get<transform2d::Position>(tag::find(world, terrain.follow));
            if (target == nullptr) {
                return;
            }
            Slid slid = slide_one(terrain, found->second, target->x);
            if (slid.last < slid.first) {
                return;
            }
            slid.link = entity.to_link();
            at.x = found->second.x;
            terrain.slid = found->second.slid;
            terrain.revision += 1U;
            moved.push_back(slid);
        });
    for (const Slid& slid : moved) {
        Grid& grid = cells.grids[slid.link];
        reshape(world, grid, slid);
        pour_again(world, cells, grid, slid);
        grid.refresh(slid.first - 1, 0, slid.last + 1, static_cast<std::int64_t>(grid.rows) - 1);
        grid.still = false;
        grid.quiet = 0U;
        grid.wet_revision += 1U;
    }
}

namespace {

/// The cells of a terrain, made from its settings where it stands.
Grid generated(const Terrain& terrain, const transform2d::Position& at) {
    Grid grid;
    grid.columns = terrain.columns;
    grid.rows = terrain.rows;
    grid.cell = std::max(terrain.cell, 0.01F);
    grid.x = at.x;
    grid.y = at.y;
    grid.layer = terrain.layer;
    grid.blur = terrain.smooth;
    grid.edges_continue = terrain.world;
    grid.rows_continue = terrain.stacked;
    grid.seed = terrain.seed;
    grid.solid.assign(static_cast<std::size_t>(grid.columns) * grid.rows, 0U);
    if (terrain.filled) {
        std::ranges::fill(grid.solid, std::uint8_t{1});
    } else if (terrain.round) {
        generate_round(terrain, grid);
    } else {
        generate_flat(terrain, grid);
    }
    if (terrain.hard) {
        std::ranges::replace(grid.solid, std::uint8_t{1}, sealed_cell);
    }
    harden_bottom(terrain, grid);
    return grid;
}

/// Shapes not applied yet, or lasting ones on terrains built this tick, carve or fill the grids
/// of their layers; the smoothing of what they change is redone (all of it for `built`, later).
void apply_shapes(ecs::World& world, Cells& cells, const std::vector<std::uint64_t>& built) {
    world.each<Shape, const transform2d::Position>([&](ecs::Entity entity, Shape& shape,
                                                       const transform2d::Position& at) {
        if (const auto* settle = world.get<Settle>(entity); settle != nullptr && !settle->settled) {
            return;
        }
        if (shape.applied && !shape.lasting) {
            return;
        }
        for (auto& [link, grid] : cells.grids) {
            const bool made = std::ranges::find(built, link) != built.end();
            const auto [half_w, half_h] = half_sizes(shape);
            const std::int64_t c0 = grid.column_of(at.x - half_w);
            const std::int64_t c1 = grid.column_of(at.x + half_w);
            const std::int64_t r0 = grid.row_of(at.y - half_h);
            const std::int64_t r1 = grid.row_of(at.y + half_h);
            const bool apart = c1 < 0 || r1 < 0 || c0 >= static_cast<std::int64_t>(grid.columns) ||
                               r0 >= static_cast<std::int64_t>(grid.rows);
            if ((shape.applied && !made) || (grid.layer & shape.layers) == 0U || apart) {
                continue;
            }
            apply_shape(shape, at, grid);
            if (!made) {
                grid.refresh(c0, r0, c1, r1);
            }
            if (auto* terrain = world.get<Terrain>(ecs::Entity::from_link(link));
                terrain != nullptr) {
                terrain->revision += 1U;
            }
        }
        shape.applied = true;
    });
}

} // namespace

void build(ecs::World& world) {
    Cells& cells = cells_of(world);
    std::vector<std::uint64_t> alive;
    std::vector<std::uint64_t> touched; // built this tick: their smoothing is made
    world.each<Terrain, const transform2d::Position>(
        [&](ecs::Entity entity, Terrain& terrain, const transform2d::Position& at) {
            const std::uint64_t link = entity.to_link();
            alive.push_back(link);
            if (const auto found = cells.grids.find(link);
                terrain.generated && found != cells.grids.end()) {
                // Moved: its cells go with it; its layer may change (a ground becomes a ghost).
                found->second.x = at.x;
                found->second.y = at.y;
                found->second.layer = terrain.layer;
                return;
            }
            cells.grids[link] = generated(terrain, at);
            touched.push_back(link);
            terrain.generated = true;
            terrain.revision += 1U;
        });
    std::erase_if(cells.grids, [&alive](const auto& entry) {
        return std::ranges::find(alive, entry.first) == alive.end();
    });
    share_columns(cells);

    apply_shapes(world, cells, touched);
    for (const std::uint64_t link : touched) {
        if (const auto found = cells.grids.find(link); found != cells.grids.end()) {
            found->second.refresh_all();
        }
    }
    const float tick = world.resource<app::Time>()->fixed_delta;
    world.each<Settle, transform2d::Position>(
        [&](ecs::Entity entity, Settle& settle, transform2d::Position& at) {
            settle_one(world, entity, cells, settle, at, tick);
        });

    world.each<Terrain>([&](ecs::Entity entity, Terrain& terrain) {
        // (Only when the ground changed: a Digger keeps the count itself.)
        if (const auto found = cells.grids.find(entity.to_link());
            found != cells.grids.end() && found->second.counted != terrain.revision) {
            terrain.solid_cells = count_solid(found->second);
            found->second.counted = terrain.revision;
        }
    });
}

namespace {

/// What a Digger with a rate has to spend this tick, and whether it left a cell not through.
struct Wear {
    float budget = 0.0F;
    bool more = false;
};

/// One Digger in one grid, this tick: what it carves at once, or wears away when it has a rate;
/// returns how many cells went, crumbs included.
std::uint32_t dig_grid(Grid& grid, const Terrain* terrain, const Digger& digger,
                       const transform2d::Position& at, Wear& wear) {
    const float toughness = terrain != nullptr ? std::max(terrain->toughness, 0.001F) : 1.0F;
    std::uint32_t carved =
        digger.rate > 0.0F ? grid.wear(at.x, at.y, digger.radius, toughness, wear.budget, wear.more)
                           : grid.carve(at.x, at.y, digger.radius);
    if (carved > 0U && terrain != nullptr) {
        carved += grid.crumble(at.x, at.y, digger.radius, terrain->crumble);
    }
    return carved;
}

/// The ground was dug: its cells are counted already, and its liquid, if it lies far from there,
/// need not move again.
void note_dug(Grid& grid, const Digger& digger, const transform2d::Position& at,
              std::uint32_t revision) {
    if (grid.counted == revision) {
        grid.counted = revision + 1U;
    }
    if (grid.flowed == revision && !grid.water.empty() &&
        !grid.wet_near(at.x, at.y, digger.radius)) {
        grid.flowed = revision + 1U;
    }
}

} // namespace

void dig(ecs::World& world) {
    Cells& cells = cells_of(world);
    const float tick = world.resource<app::Time>()->fixed_delta *
                       world.resource<transform2d::Params>()->speed_scale;
    world.each<Digger, const transform2d::Position>(
        [&](ecs::Entity entity, Digger& digger, const transform2d::Position& at) {
            digger.last = 0U;
            digger.effort = 0.0F;
            if (digger.radius <= 0.0F || world.has<transform2d::Disabled>(entity)) {
                digger.worn = 0.0F;
                return;
            }
            Wear wear{digger.worn + (digger.rate * tick), false};
            const std::vector<collision2d::Shield> shields =
                collision2d::shields_of(world, digger.shields);
            for (auto& [link, grid] : cells.grids) {
                if ((grid.layer & digger.layers) == 0U) {
                    continue;
                }
                // What a shield covers is held hard while the digger carves around it.
                for (const collision2d::Shield& shield : shields) {
                    grid.shelter(shield.x, shield.y, shield.radius, true);
                }
                auto* terrain = world.get<Terrain>(ecs::Entity::from_link(link));
                const std::uint32_t carved = dig_grid(grid, terrain, digger, at, wear);
                for (const collision2d::Shield& shield : shields) {
                    grid.shelter(shield.x, shield.y, shield.radius, false);
                }
                if (carved == 0U) {
                    continue;
                }
                digger.last += carved;
                digger.effort +=
                    static_cast<float>(carved) * (terrain != nullptr ? terrain->toughness : 1.0F);
                if (terrain != nullptr) {
                    terrain->solid_cells -= std::min(terrain->solid_cells, carved);
                    note_dug(grid, digger, at, terrain->revision);
                    terrain->revision += 1U;
                }
            }
            digger.worn = wear.more ? wear.budget : 0.0F;
            digger.removed += digger.last;
        });
}

namespace {

/// What the ground is at a point: nothing (no terrain of these layers holds it), open, or rock
/// that can be dug, or hard.
enum class Around : std::uint8_t { Nowhere, Open, Rock, Hard };

Around around_point(const Cells& cells, std::uint32_t layers, const transform2d::Position& at) {
    Around found = Around::Nowhere;
    for (const auto& [link, grid] : cells.grids) {
        const std::int64_t column = grid.column_of(at.x);
        const std::int64_t row = grid.row_of(at.y);
        if ((grid.layer & layers) == 0U || !grid.inside(column, row)) {
            continue;
        }
        const std::uint8_t value = grid.solid[grid.index(column, row)];
        if (value != 0U) {
            return value == 1U ? Around::Rock : Around::Hard;
        }
        found = Around::Open;
    }
    return found;
}

} // namespace

void embed(ecs::World& world) {
    const Cells& cells = cells_of(world);
    if (cells.grids.empty()) {
        return;
    }
    auto* commands = world.resource<ecs::Commands>();
    auto* requests = world.resource<app::SpawnRequests>();
    world.each<Embedded, const transform2d::Position>(
        [&](ecs::Entity entity, Embedded& embedded, const transform2d::Position& at) {
            const Around around = around_point(cells, embedded.layers, at);
            const bool open = around == Around::Open || around == Around::Nowhere;
            if (!embedded.checked) {
                embedded.checked = true;
                embedded.open = open;
                if ((embedded.needs == 1U && around != Around::Rock) ||
                    (embedded.needs == 2U && around != Around::Open)) {
                    commands->despawn(entity);
                    return;
                }
            }
            const bool just_opened = open && !embedded.open;
            embedded.open = open;
            if (just_opened && embedded.opened != 4294967295U && requests != nullptr) {
                requests->spawn(embedded.opened, at.x, at.y);
                commands->despawn(entity);
            }
        });
}

namespace {

/// Liquid in cells that have become solid goes up to the open cell over them (or is lost).
void displace(Grid& grid) {
    for (std::int64_t row = 0; row < static_cast<std::int64_t>(grid.rows); row += 1) {
        if (!grid.wet_row(row)) {
            continue;
        }
        for (std::int64_t column = 0; column < static_cast<std::int64_t>(grid.columns);
             column += 1) {
            float& here = grid.water[grid.index(column, row)];
            if (here <= 0.0F || !grid.at(column, row)) {
                continue;
            }
            for (std::int64_t up = row - 1; up >= 0; up -= 1) {
                if (!grid.at(column, up)) {
                    grid.water[grid.index(column, up)] += here;
                    break;
                }
            }
            here = 0.0F;
        }
    }
}

/// One tick of a terrain's liquid: from the bottom up, each cell's liquid falls into the cell
/// under it (up to flow), and what lies on something evens out with its sides (spread of the
/// difference). Returns how much moved.
/// The grid that stands for the cell at world (x, y) among those of the same layer, and the cell
/// in it; null when no grid holds it.
std::pair<Grid*, std::size_t> standing_for(Cells& cells, const Grid& near, float x, float y) {
    for (auto& [link, grid] : cells.grids) {
        if (grid.layer != near.layer || grid.cell != near.cell) {
            continue;
        }
        const std::int64_t column = grid.column_of(x);
        const std::int64_t row = grid.row_of(y);
        if (column >= 0 && column < grid.owned_columns() && grid.inside(column, row)) {
            return {&grid, grid.index(column, row)};
        }
    }
    return {nullptr, 0U};
}

/// Liquid in the columns a grid does not stand for goes to the grid that does (it lies there).
void hand_over(Cells& cells, Grid& grid) {
    for (std::int64_t column = grid.owned_columns();
         column < static_cast<std::int64_t>(grid.columns); column += 1) {
        for (std::int64_t row = 0; row < static_cast<std::int64_t>(grid.rows); row += 1) {
            float& here = grid.water[grid.index(column, row)];
            if (here <= 0.0F) {
                continue;
            }
            const auto [other, cell] =
                standing_for(cells, grid, grid.x + (static_cast<float>(column) + 0.5F) * grid.cell,
                             grid.y + (static_cast<float>(row) + 0.5F) * grid.cell);
            if (other != nullptr && other != &grid) {
                if (other->water.empty()) {
                    other->water.assign(other->solid.size(), 0.0F);
                    other->liquid = grid.liquid;
                }
                other->water[cell] = std::min(other->water[cell] + here, 1.0F);
                other->still = false;
                other->quiet = 0U;
            }
            here = 0.0F;
        }
    }
}

/// What a pass of flowing works with.
struct Flow {
    Cells* cells = nullptr;
    Grid* grid = nullptr;
    std::vector<float>* next = nullptr; ///< the water of the grid after this pass
    float flow = 0.0F;
    float spread = 0.0F;
    std::int64_t columns = 0;
};

/// Water of cell `here` spreads to the cell beside it (`side`, on `row`), in its grid or, past its
/// edge, in the grid that stands for it (a wall where there is none). Returns how much.
float spread_to(Flow& f, std::size_t here, std::int64_t side, std::int64_t row, float& left_over) {
    Grid& grid = *f.grid;
    std::vector<float>& next = *f.next;
    if (side >= 0 && side < f.columns) {
        if (grid.at(side, row)) {
            return 0.0F;
        }
        const std::size_t there = grid.index(side, row);
        const float even = std::min({(left_over - grid.water[there]) * f.spread * 0.5F,
                                     left_over * 0.5F, 1.0F - next[there]});
        if (even <= 0.001F) {
            return 0.0F;
        }
        next[here] -= even;
        next[there] += even;
        left_over -= even;
        return even;
    }
    const auto [other, cell] =
        standing_for(*f.cells, grid, grid.x + (static_cast<float>(side) + 0.5F) * grid.cell,
                     grid.y + (static_cast<float>(row) + 0.5F) * grid.cell);
    if (other == nullptr || other == &grid || other->solid[cell] != 0U) {
        return 0.0F;
    }
    if (other->water.empty()) {
        other->water.assign(other->solid.size(), 0.0F);
        other->liquid = grid.liquid;
    }
    const float even = std::min({(left_over - other->water[cell]) * f.spread * 0.5F,
                                 left_over * 0.5F, 1.0F - other->water[cell]});
    if (even <= 0.001F) {
        return 0.0F;
    }
    next[here] -= even;
    other->water[cell] += even;
    other->still = false;
    other->quiet = 0U;
    left_over -= even;
    return even;
}

/// Liquid at the bottom of a grid stacked on another runs on into the open cell under it (gone,
/// when that ground holds another liquid). Returns how much went.
float run_under(Flow& f, std::int64_t column, std::int64_t row, float& left_over) {
    Grid& grid = *f.grid;
    const auto [other, cell] =
        standing_for(*f.cells, grid, grid.x + (static_cast<float>(column) + 0.5F) * grid.cell,
                     grid.y + (static_cast<float>(row) + 1.5F) * grid.cell);
    if (other == nullptr || other == &grid || other->solid[cell] != 0U) {
        return 0.0F;
    }
    if (other->water.empty() && grid.liquid != 0U) {
        other->water.assign(other->solid.size(), 0.0F);
        other->liquid = grid.liquid;
    }
    float fall = std::min(left_over, f.flow);
    if (other->liquid == grid.liquid) {
        fall = std::min(fall, std::max(1.0F - other->water[cell], 0.0F));
        other->water[cell] += fall;
        other->still = false;
        other->quiet = 0U;
    }
    (*f.next)[grid.index(column, row)] -= fall;
    left_over -= fall;
    return fall;
}

/// The water of one cell falls into the open cell under it, then, lying on something, spreads to
/// the cells beside. Returns how much moved.
float flow_cell(Flow& f, std::int64_t column, std::int64_t row) {
    Grid& grid = *f.grid;
    std::vector<float>& next = *f.next;
    const std::size_t here = grid.index(column, row);
    float left_over = grid.water[here];
    if (left_over <= 0.0F) {
        return 0.0F;
    }
    float moved = 0.0F;
    const bool open_below = grid.inside(column, row + 1) && !grid.at(column, row + 1);
    if (open_below) {
        const std::size_t below = grid.index(column, row + 1);
        const float fall = std::min({left_over, f.flow, std::max(1.0F - next[below], 0.0F)});
        next[here] -= fall;
        next[below] += fall;
        left_over -= fall;
        moved += fall;
    } else if (grid.rows_continue && row + 1 == static_cast<std::int64_t>(grid.rows)) {
        moved += run_under(f, column, row, left_over);
    }
    const bool lies = !open_below || grid.water[grid.index(column, row + 1)] >= 0.95F;
    if (!lies || !grid.inside(0, row)) {
        return moved;
    }
    for (const std::int64_t side : {column - 1, column + 1}) {
        if (left_over > 0.0F) {
            moved += spread_to(f, here, side, row, left_over);
        }
    }
    return moved;
}

float flow_once(Cells& cells, Grid& grid, float flow, float spread) {
    std::vector<float> next = grid.water;
    Flow f{&cells, &grid, &next, flow, spread, grid.owned_columns()};
    float moved = 0.0F;
    for (std::int64_t row = static_cast<std::int64_t>(grid.rows) - 1; row >= 0; row -= 1) {
        if (!grid.wet_row(row)) {
            continue;
        }
        for (std::int64_t column = 0; column < f.columns; column += 1) {
            moved += flow_cell(f, column, row);
        }
    }
    for (float& cell : next) {
        cell = cell < 0.002F ? 0.0F : cell;
    }
    grid.water = std::move(next);
    return moved;
}

/// Whether the entity's Settle and Shape (when it has them) are done.
bool ready(const ecs::World& world, ecs::Entity entity) {
    const auto* settle = world.get<Settle>(entity);
    const auto* shape = world.get<Shape>(entity);
    return (settle == nullptr || settle->settled) && (shape == nullptr || shape->applied);
}

} // namespace

namespace {

/// New liquids (or their terrain laid again): poured in.
void pour_new(ecs::World& world, Cells& cells) {
    world.each<const Liquid, const transform2d::Position>(
        [&](ecs::Entity entity, const Liquid& liquid, const transform2d::Position& at) {
            const std::uint64_t link = entity.to_link();
            Pool& pool = cells.pools[link];
            if ((pool.grid != 0U && cells.grids.contains(pool.grid)) || !ready(world, entity)) {
                return;
            }
            for (auto& [grid_link, grid] : cells.grids) {
                const std::int64_t column = grid.column_of(at.x);
                const std::int64_t row = grid.row_of(at.y);
                if ((grid.layer & liquid.ground) == 0U || !grid.inside(column, row) ||
                    column >= grid.owned_columns()) {
                    continue;
                }
                if (grid.water.empty()) {
                    grid.water.assign(grid.solid.size(), 0.0F);
                }
                for (const std::size_t cell : grid.pour(column, row, liquid.volume)) {
                    grid.water[cell] = 1.0F;
                }
                grid.liquid = grid.liquid == 0U ? link : grid.liquid;
                grid.still = false;
                grid.quiet = 0U;
                grid.wet_revision += 1U;
                pool.grid = grid_link;
                return;
            }
        });
}

/// The liquid that gives a terrain's water its look: its first one, or, that one gone, another
/// poured into it.
const Liquid* liquid_of(ecs::World& world, const Cells& cells, std::uint64_t grid_link,
                        Grid& grid) {
    const Liquid* liquid = world.get<Liquid>(ecs::Entity::from_link(grid.liquid));
    if (liquid != nullptr) {
        return liquid;
    }
    grid.liquid = 0U;
    for (const auto& [link, pool] : cells.pools) {
        if (pool.grid == grid_link) {
            grid.liquid = link;
            return world.get<Liquid>(ecs::Entity::from_link(link));
        }
    }
    return nullptr;
}

/// Every terrain's liquid moves on its own.
void move_liquids(ecs::World& world, Cells& cells) {
    for (auto& [grid_link, grid] : cells.grids) {
        if (grid.water.empty()) {
            continue;
        }
        const Liquid* liquid = liquid_of(world, cells, grid_link, grid);
        const auto* terrain = world.get<Terrain>(ecs::Entity::from_link(grid_link));
        const std::uint32_t revision = terrain != nullptr ? terrain->revision : 0U;
        if (grid.flowed != revision) {
            grid.flowed = revision;
            displace(grid);
            grid.still = false;
            grid.quiet = 0U;
        }
        if (grid.still || liquid == nullptr) {
            continue;
        }
        hand_over(cells, grid);
        const float moved = flow_once(cells, grid, liquid->flow, liquid->spread);
        grid.wet_revision += 1U;
        grid.quiet = moved < 0.02F ? grid.quiet + 1U : 0U;
        grid.still = grid.quiet > 30U;
    }
}

/// How many cells of liquid each Liquid makes.
void count_liquids(ecs::World& world, Cells& cells) {
    std::map<std::uint64_t, std::uint32_t> counts; // each terrain once, however many its liquids
    world.each<Liquid>([&](ecs::Entity entity, Liquid& liquid) {
        const auto pool = cells.pools.find(entity.to_link());
        const auto grid =
            pool == cells.pools.end() ? cells.grids.end() : cells.grids.find(pool->second.grid);
        if (grid != cells.grids.end() && (!grid->second.still || liquid.cells == 0U)) {
            const auto [count, fresh] = counts.try_emplace(grid->first, 0U);
            if (fresh) {
                count->second = static_cast<std::uint32_t>(std::lround(
                    std::accumulate(grid->second.water.begin(), grid->second.water.end(), 0.0F)));
            }
            liquid.cells = count->second;
        }
    });
}

} // namespace

void flood(ecs::World& world) {
    Cells& cells = cells_of(world);
    pour_new(world, cells);
    std::erase_if(cells.pools, [&](const auto& entry) {
        return !world.is_alive(ecs::Entity::from_link(entry.first));
    });
    move_liquids(world, cells);
    count_liquids(world, cells);
}

void clear(ecs::World& world) {
    const Cells& cells = cells_of(world);
    world.each<Clearance, const transform2d::Position>([&](ecs::Entity, Clearance& clearance,
                                                           const transform2d::Position& at) {
        float nearest = clearance.reach;
        for (const auto& [link, grid] : cells.grids) {
            if ((grid.layer & clearance.layers) == 0U) {
                continue;
            }
            const std::int64_t c0 = std::max<std::int64_t>(grid.column_of(at.x - nearest), 0);
            const std::int64_t c1 = std::min<std::int64_t>(
                grid.column_of(at.x + nearest), static_cast<std::int64_t>(grid.columns) - 1);
            const std::int64_t r0 = std::max<std::int64_t>(grid.row_of(at.y - nearest), 0);
            const std::int64_t r1 = std::min<std::int64_t>(
                grid.row_of(at.y + nearest), static_cast<std::int64_t>(grid.rows) - 1);
            // Every other cell: the ground is never thinner than two cells where it matters.
            for (std::int64_t row = r0; row <= r1; row += 2) {
                for (std::int64_t column = c0; column <= c1; column += 2) {
                    if (!grid.at(column, row)) {
                        continue;
                    }
                    const float dx =
                        grid.x + (static_cast<float>(column) + 0.5F) * grid.cell - at.x;
                    const float dy = grid.y + (static_cast<float>(row) + 0.5F) * grid.cell - at.y;
                    nearest = std::min(nearest, std::sqrt(dx * dx + dy * dy));
                }
            }
        }
        clearance.distance = nearest;
    });
}

void soak(ecs::World& world) {
    const Cells& cells = cells_of(world);
    const float tick = world.resource<app::Time>()->fixed_delta *
                       world.resource<transform2d::Params>()->speed_scale;
    // The liquids and their grids.
    std::vector<std::pair<const Liquid*, const Grid*>> pools;
    for (const auto& [link, grid] : cells.grids) {
        if (grid.liquid == 0U || grid.water.empty()) {
            continue;
        }
        if (const auto* liquid = world.get<Liquid>(ecs::Entity::from_link(grid.liquid));
            liquid != nullptr) {
            pools.emplace_back(liquid, &grid);
        }
    }
    world.each<const collision2d::Body, const collision2d::Collider, const transform2d::Position,
               transform2d::Velocity>(
        [&](ecs::Entity entity, const collision2d::Body&, const collision2d::Collider& collider,
            const transform2d::Position& at, transform2d::Velocity& velocity) {
            const Liquid* in = nullptr;
            float depth = 0.0F;
            for (const auto& [liquid, grid] : pools) {
                const std::int64_t column = grid->column_of(at.x);
                std::int64_t row = grid->row_of(at.y);
                if ((liquid->layers & collider.layer) == 0U || !grid->wet_at(column, row)) {
                    continue;
                }
                in = liquid;
                // How deep: from its middle up to the liquid's surface.
                const float inside = at.y - (grid->y + static_cast<float>(row) * grid->cell);
                while (grid->wet_at(column, row - 1)) {
                    row -= 1;
                }
                depth = at.y - (grid->y + static_cast<float>(row) * grid->cell);
                depth = std::max(depth, inside);
                break;
            }
            auto* immersed = world.get<Immersed>(entity);
            if (immersed != nullptr) {
                immersed->inside = in != nullptr;
                immersed->depth = depth;
                immersed->harm = in != nullptr ? in->harm : 0.0F;
            }
            if (in == nullptr) {
                return;
            }
            const float kept = std::max(1.0F - (in->drag * tick), 0.0F);
            velocity.x *= kept;
            velocity.y = (velocity.y * kept) - (in->lift * tick);
        });
}

namespace {

/// How high the terrains of the mask's layers let a body climb, and whether they keep it stuck
/// to their slopes.
std::pair<float, bool> climbing(ecs::World& world, std::uint32_t mask) {
    float climb = 0.0F;
    bool stick = false;
    world.each<const Terrain>([&](ecs::Entity, const Terrain& terrain) {
        if ((terrain.layer & mask) != 0U) {
            climb = std::max(climb, terrain.climb);
            stick = stick || terrain.stick;
        }
    });
    return {climb, stick};
}

/// A body pushed into the ground (a barrier on a steep slope) gets out by the shortest way near,
/// else back where it last was free, never up through the ground.
void get_out(const Cells& cells, const std::vector<const Grid*>& grids, ecs::Entity entity,
             Box& box, Stops& stops) {
    Box out = box;
    const bool up = step_out(grids, out);
    const auto last = cells.free_at.find(entity.to_link());
    if (free_at(grids, out, out.x, out.y)) {
        stops.below = up;
        box = out;
    } else if (last != cells.free_at.end() &&
               math::hypot(last->second.first - box.x, last->second.second - box.y) < 400.0F &&
               free_at(grids, box, last->second.first, last->second.second)) {
        box.x = last->second.first;
        box.y = last->second.second;
    } else {
        stops.below = lift_out(grids, box);
    }
}

/// A body stopped by the ground bounces off it, as much as its bounce says.
void bounce_off(const Stops& stops, transform2d::Velocity& velocity, float bounce) {
    if ((stops.below && velocity.y > 0.0F) || (stops.above && velocity.y < 0.0F)) {
        velocity.y = collision2d::bounced(velocity.y, bounce);
    }
    if ((stops.left && velocity.x < 0.0F) || (stops.right && velocity.x > 0.0F)) {
        velocity.x = collision2d::bounced(velocity.x, bounce);
    }
}

/// The layer of every grid as its Terrain has it now: a ground whose layer changed this tick,
/// after it was built (a ground that becomes a ghost of another world), stops what its new
/// layer stops at once, as the bodies whose masks changed with it see it.
void take_layers(ecs::World& world, Cells& cells) {
    world.each<const Terrain>([&](ecs::Entity entity, const Terrain& terrain) {
        if (const auto found = cells.grids.find(entity.to_link()); found != cells.grids.end()) {
            found->second.layer = terrain.layer;
        }
    });
}

} // namespace

void collide(ecs::World& world) {
    Cells& cells = cells_of(world);
    take_layers(world, cells);
    std::map<std::uint64_t, std::pair<float, float>> remembered;
    if (cells.grids.empty()) {
        return;
    }
    const float tick = world.resource<app::Time>()->fixed_delta *
                       world.resource<transform2d::Params>()->speed_scale;
    world.each<const collision2d::Body, const collision2d::Collider, transform2d::Position,
               transform2d::Velocity>([&](ecs::Entity entity, const collision2d::Body& body,
                                          const collision2d::Collider& collider,
                                          transform2d::Position& position,
                                          transform2d::Velocity& velocity) {
        const std::vector<const Grid*> all = grids_for(cells, collider.mask);
        if (all.empty()) {
            return;
        }
        const auto [climb, stick] = climbing(world, collider.mask);
        const float scale = world.has<transform2d::SpeedScale>(entity)
                                ? world.get<transform2d::SpeedScale>(entity)->factor
                                : 1.0F;
        const float dx = velocity.x * tick * scale;
        const float dy = velocity.y * tick * scale;
        Box box{position.x - dx, position.y - dy, collider.width / 2.0F, collider.height / 2.0F};
        const std::vector<const Grid*> grids = grids_near(all, box, dx, dy);
        Stops stops;
        if (body.local) {
            const Along along{&grids, transform2d::Frame::of(world, entity)};
            transform2d::Velocity own = along.frame.to_local(velocity.x, velocity.y);
            solve_local(along, box, own, tick * scale, climb, stick, stops);
            velocity = along.frame.to_world(own.x, own.y);
            position.x = box.x;
            position.y = box.y;
            note(world.get<collision2d::Blocked>(entity), stops);
            return;
        }
        if (!free_at(grids, box, box.x, box.y)) {
            get_out(cells, grids, entity, box, stops);
        }
        const bool standing = !free_at(grids, box, box.x, box.y + 1.0F);
        move_x(grids, box, dx, climb, stops);
        move_y(grids, box, dy, stops);
        if (stick && standing && !stops.below && velocity.y >= 0.0F && dx != 0.0F) {
            stops.below = step_down(grids, box, climb);
        }
        bounce_off(stops, velocity, body.bounce);
        position.x = box.x;
        position.y = box.y;
        if (free_at(grids, box, box.x, box.y)) {
            remembered[entity.to_link()] = {box.x, box.y};
        }
        note(world.get<collision2d::Blocked>(entity), stops);
    });
    cells_of(world).free_at = std::move(remembered);
}

} // namespace ge::mod::terrain2d
