// Things made of cells: dug where a terrain2d.Digger reaches, parts dug off what holds them coming
// away as pieces of their own.

#include "ge/app/fields.hpp"
#include "ge/app/spawn.hpp"
#include "ge/core/math.hpp"
#include "ge/mod/cellbody2d/cellbody2d.gen.hpp"
#include "ge/mod/cellbody2d/cells.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/collision2d/shields.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/terrain2d/terrain2d.gen.hpp"
#include "ge/mod/transform2d/drawn.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <map>
#include <numbers>
#include <queue>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::mod::cellbody2d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

/// The index of a field of the FieldTable by its name, or none.
std::uint32_t field_index(const ecs::World& world, std::string_view name) {
    const auto* table = world.resource<app::FieldTable>();
    if (table == nullptr) {
        return none;
    }
    for (std::size_t i = 0; i < table->entries.size(); i += 1U) {
        if (table->entries[i].name == name) {
            return static_cast<std::uint32_t>(i);
        }
    }
    return none;
}

/// Where a body is and how it is turned: from its frame to the world and back.
struct Frame {
    float x = 0.0F;
    float y = 0.0F;
    float cos = 1.0F;
    float sin = 0.0F;

    [[nodiscard]] std::pair<float, float> to_world(float lx, float ly) const {
        return {x + (lx * cos) - (ly * sin), y + (lx * sin) + (ly * cos)};
    }
    [[nodiscard]] std::pair<float, float> to_local(float wx, float wy) const {
        const float dx = wx - x;
        const float dy = wy - y;
        return {(dx * cos) + (dy * sin), (-dx * sin) + (dy * cos)};
    }
};

Frame frame_of(const ecs::World& world, ecs::Entity entity, const transform2d::Position& at) {
    const auto* turn = world.get<transform2d::Rotation>(entity);
    const float angle = turn == nullptr ? 0.0F : turn->angle * std::numbers::pi_v<float> / 180.0F;
    return {at.x, at.y, math::cos(angle), math::sin(angle)};
}

/// The nodes of a grid: each cell once for each group it belongs to (without groups, once, in
/// group 0, which holds to every other).
struct Nodes {
    std::vector<std::uint32_t> own_first; ///< (Without groups: made here.)
    std::vector<std::uint16_t> own_group;
    const std::vector<std::uint32_t>* first_of = nullptr; ///< By cell: its first node (one more
                                                          ///< than the cells).
    const std::vector<std::uint16_t>* group_of = nullptr; ///< By node.
    const std::vector<int>* cell = nullptr;               ///< By node.

    [[nodiscard]] const std::vector<std::uint32_t>& first() const { return *first_of; }
    [[nodiscard]] const std::vector<std::uint16_t>& group() const { return *group_of; }
};

/// The nodes of a grid (they read its groups: valid while it is not changed).
void nodes_of(Grid& grid, Nodes& nodes) {
    if (grid.grouped()) {
        nodes.first_of = &grid.first;
        nodes.group_of = &grid.members;
    } else {
        nodes.own_first.resize(grid.cells.size() + 1U);
        for (std::size_t i = 0; i < nodes.own_first.size(); i += 1U) {
            nodes.own_first[i] = static_cast<std::uint32_t>(i);
        }
        nodes.own_group.assign(grid.cells.size(), 0U);
        nodes.first_of = &nodes.own_first;
        nodes.group_of = &nodes.own_group;
    }
    // (The cell of each node: kept with the grid, which digging does not change.)
    if (grid.node_cell.size() != nodes.group().size()) {
        const auto& first = nodes.first();
        grid.node_cell.resize(nodes.group().size());
        for (std::size_t c = 0; c + 1U < first.size(); c += 1U) {
            for (std::uint32_t n = first[c]; n < first[c + 1U]; n += 1U) {
                grid.node_cell[n] = static_cast<int>(c);
            }
        }
    }
    nodes.cell = &grid.node_cell;
}

/// Its picture without the cell at `at` (dug).
void clear_picture(Grid& grid, int at) {
    const int width = grid.columns * grid.detail;
    if (grid.pixels.size() !=
        static_cast<std::size_t>(width) * static_cast<std::size_t>(grid.rows * grid.detail)) {
        return;
    }
    const int column = at % grid.columns;
    const int row = at / grid.columns;
    const bool fresh = grid.dug_right < grid.dug_left;
    grid.dug_left = fresh ? column : std::min(grid.dug_left, column);
    grid.dug_right = fresh ? column : std::max(grid.dug_right, column);
    grid.dug_top = fresh ? row : std::min(grid.dug_top, row);
    grid.dug_bottom = fresh ? row : std::max(grid.dug_bottom, row);
    for (int y = 0; y < grid.detail; y += 1) {
        const std::size_t first = place(column * grid.detail, (row * grid.detail) + y, width);
        std::fill_n(grid.pixels.begin() + static_cast<std::ptrdiff_t>(first), grid.detail, 0U);
    }
}

/// Its picture without its empty cells (what is painted over them is not part of it).
void clear_empty(Grid& grid) {
    for (std::size_t at = 0; at < grid.cells.size(); at += 1U) {
        if (grid.cells[at] == Cell::Empty) {
            clear_picture(grid, static_cast<int>(at));
        }
    }
}

/// Whether the cell at `at` is where group `child` joins its parent.
bool in_joint(const Grid& grid, std::uint16_t child, int at) {
    const Group& group = grid.groups[child];
    const int dc = (at % grid.columns) - group.column;
    const int dr = (at / grid.columns) - group.row;
    return (dc * dc) + (dr * dr) <= group.reach * group.reach;
}

/// Whether a node of group a in cell ca and one of group b in cell cb (the same cell or side by
/// side) hold each other.
bool hold(const Grid& grid, std::uint16_t a, int ca, std::uint16_t b, int cb) {
    if (a == b || a == 0U || b == 0U) {
        return true;
    }
    const auto count = grid.groups.size();
    return (a < count && grid.groups[a].parent == b && in_joint(grid, a, ca)) ||
           (b < count && grid.groups[b].parent == a && in_joint(grid, b, cb));
}

/// A part of a grid: its nodes, the box around their cells, whether it holds.
struct Part {
    std::vector<int> nodes;
    int first_column = 0;
    int last_column = 0;
    int first_row = 0;
    int last_row = 0;
    bool holds = false;
};

/// A box of cells of a grid, its edges included.
struct Window {
    int c0 = 0;
    int r0 = 0;
    int c1 = 0;
    int r1 = 0;
};

/// The whole grid as a window.
Window whole(const Grid& grid) {
    return Window{0, 0, grid.columns - 1, grid.rows - 1};
}

/// Calls `act` with each cell beside (column, row) that is in the window and not empty: right,
/// left, below and above, or below first with `down_first`.
template <typename Act>
void for_each_side(const Grid& grid, const Window& window, int column, int row, const Act& act,
                   bool down_first = false) {
    constexpr std::array<std::pair<int, int>, 4> sides{{{1, 0}, {-1, 0}, {0, 1}, {0, -1}}};
    constexpr std::array<std::pair<int, int>, 4> down{{{0, 1}, {1, 0}, {-1, 0}, {0, -1}}};
    for (const auto& [dc, dr] : down_first ? down : sides) {
        const int c = column + dc;
        const int r = row + dr;
        if (c < window.c0 || r < window.r0 || c > window.c1 || r > window.r1) {
            continue;
        }
        const int next = (r * grid.columns) + c;
        if (grid.cells[static_cast<std::size_t>(next)] != Cell::Empty) {
            act(next);
        }
    }
}

/// The parts of a grid whose nodes hold each other (anchored: those with a cell under its anchor
/// hold).
std::vector<Part> parts_of(const Grid& grid, const Nodes& nodes, bool anchored) {
    std::vector<Part> parts;
    std::vector<int> label(nodes.group().size(), -1);
    std::vector<int> stack;
    const int first_held =
        static_cast<int>(std::ceil(((grid.anchor - grid.top) / grid.cell) - 0.5F));
    const auto reach = [&](int from, int to_cell, int id) {
        for (std::uint32_t m = nodes.first()[static_cast<std::size_t>(to_cell)];
             m < nodes.first()[static_cast<std::size_t>(to_cell) + 1U]; m += 1U) {
            if (label[m] < 0 && static_cast<int>(m) != from &&
                hold(grid, nodes.group()[static_cast<std::size_t>(from)],
                     (*nodes.cell)[static_cast<std::size_t>(from)], nodes.group()[m], to_cell)) {
                label[m] = id;
                stack.push_back(static_cast<int>(m));
            }
        }
    };
    for (int start = 0; start < static_cast<int>(nodes.group().size()); start += 1) {
        if (grid.cells[static_cast<std::size_t>((*nodes.cell)[static_cast<std::size_t>(start)])] ==
                Cell::Empty ||
            label[static_cast<std::size_t>(start)] >= 0) {
            continue;
        }
        Part part;
        part.first_column = grid.columns;
        part.first_row = grid.rows;
        const int id = static_cast<int>(parts.size());
        label[static_cast<std::size_t>(start)] = id;
        stack.push_back(start);
        while (!stack.empty()) {
            const int at = stack.back();
            stack.pop_back();
            part.nodes.push_back(at);
            const int cell = (*nodes.cell)[static_cast<std::size_t>(at)];
            const int column = cell % grid.columns;
            const int row = cell / grid.columns;
            part.first_column = std::min(part.first_column, column);
            part.last_column = std::max(part.last_column, column);
            part.first_row = std::min(part.first_row, row);
            part.last_row = std::max(part.last_row, row);
            part.holds = part.holds || (anchored && row >= first_held);
            reach(at, cell, id); // (the other groups of its cell)
            for_each_side(grid, whole(grid), column, row, [&](int next) { reach(at, next, id); });
        }
        parts.push_back(std::move(part));
    }
    return parts;
}

/// The cells of a grid with only the nodes given, in a box of it: from (first_column, first_row),
/// columns by rows. Groups and picture go with them.
Grid keep(const Grid& from, const Nodes& nodes, const std::vector<int>& kept, int first_column,
          int first_row, int columns, int rows) {
    Grid grid;
    grid.columns = columns;
    grid.rows = rows;
    grid.cell = from.cell;
    grid.left = from.left + (static_cast<float>(first_column) * from.cell);
    grid.top = from.top + (static_cast<float>(first_row) * from.cell);
    grid.anchor = from.anchor - (static_cast<float>(first_row) * from.cell);
    grid.changed = from.changed;
    grid.kin = from.kin;
    const auto size = static_cast<std::size_t>(columns) * static_cast<std::size_t>(rows);
    grid.cells.assign(size, Cell::Empty);
    const bool grouped = from.grouped();
    std::vector<std::uint32_t> count(grouped ? size + 1U : 0U, 0U);
    const auto local = [&](int cell) {
        return (((cell / from.columns) - first_row) * columns) +
               ((cell % from.columns) - first_column);
    };
    for (const int n : kept) {
        const int cell = (*nodes.cell)[static_cast<std::size_t>(n)];
        const auto at = static_cast<std::size_t>(local(cell));
        grid.cells[at] = from.cells[static_cast<std::size_t>(cell)];
        if (grouped) {
            count[at + 1U] += 1U;
        }
    }
    if (grouped) {
        for (std::size_t i = 1; i < count.size(); i += 1U) {
            count[i] += count[i - 1U];
        }
        grid.first = count;
        grid.members.resize(count.back());
        for (const int n : kept) {
            const auto at =
                static_cast<std::size_t>(local((*nodes.cell)[static_cast<std::size_t>(n)]));
            grid.members[count[at]] = nodes.group()[static_cast<std::size_t>(n)];
            count[at] += 1U;
        }
        grid.groups = from.groups;
        for (Group& group : grid.groups) {
            group.column -= first_column;
            group.row -= first_row;
        }
    }
    if (!from.pixels.empty()) {
        grid.detail = from.detail;
        const int width = columns * grid.detail;
        const int height = rows * grid.detail;
        const int from_width = from.columns * from.detail;
        grid.pixels.resize(static_cast<std::size_t>(width) * static_cast<std::size_t>(height));
        for (int y = 0; y < height; y += 1) {
            const std::size_t source =
                place(first_column * from.detail, (first_row * from.detail) + y, from_width);
            std::copy_n(from.pixels.begin() + static_cast<std::ptrdiff_t>(source), width,
                        grid.pixels.begin() + static_cast<std::ptrdiff_t>(place(0, y, width)));
        }
        clear_empty(grid);
    }
    return grid;
}

/// A part cut out of its grid into one of its own, centred on its middle (its picture too).
Grid cut(const Grid& from, const Nodes& nodes, const Part& part) {
    Grid grid = keep(from, nodes, part.nodes, part.first_column, part.first_row,
                     part.last_column - part.first_column + 1, part.last_row - part.first_row + 1);
    grid.left = -static_cast<float>(grid.columns) * grid.cell * 0.5F;
    grid.top = -static_cast<float>(grid.rows) * grid.cell * 0.5F;
    grid.anchor = 1e30F;
    grid.changed = 1U;
    return grid;
}

/// Where the middle of a part is, in its grid's frame.
std::pair<float, float> middle_of(const Grid& grid, const Part& part) {
    return {grid.left +
                (static_cast<float>(part.first_column + part.last_column + 1) * 0.5F * grid.cell),
            grid.top + (static_cast<float>(part.first_row + part.last_row + 1) * 0.5F * grid.cell)};
}

/// Takes away the cells between the columns and rows given (and `reach` around them) that are left
/// mostly in the open: fewer than half of the cells within `reach` of them are not empty (what a
/// cut leaves hanging by a thread). The weight taken.
float crumble(Grid& grid, const Body& body, int first_column, int last_column, int first_row,
              int last_row, int reach) {
    // Counted on a table of sums, over the box and reach around it (outside the grid is empty).
    const int left = std::max(first_column - (2 * reach), 0);
    const int right = std::min(last_column + (2 * reach), grid.columns - 1);
    const int top = std::max(first_row - (2 * reach), 0);
    const int bottom = std::min(last_row + (2 * reach), grid.rows - 1);
    if (right < left || bottom < top) {
        return 0.0F;
    }
    const int width = right - left + 2;
    const int height = bottom - top + 2;
    std::vector<int> sums(static_cast<std::size_t>(width) * static_cast<std::size_t>(height), 0);
    const auto sum_at = [&sums, width](int column, int row) -> int& {
        return sums[place(column, row, width)];
    };
    for (int row = top; row <= bottom; row += 1) {
        for (int column = left; column <= right; column += 1) {
            const int c = column - left + 1;
            const int r = row - top + 1;
            sum_at(c, r) = (grid.at(column, row) == Cell::Empty ? 0 : 1) + sum_at(c - 1, r) +
                           sum_at(c, r - 1) - sum_at(c - 1, r - 1);
        }
    }
    const auto solid_around = [&](int column, int row) {
        const int c0 = std::max(column - reach, left) - left;
        const int c1 = std::min(column + reach, right) - left + 1;
        const int r0 = std::max(row - reach, top) - top;
        const int r1 = std::min(row + reach, bottom) - top + 1;
        return sum_at(c1, r1) - sum_at(c0, r1) - sum_at(c1, r0) + sum_at(c0, r0) - 1;
    };
    const int around = ((2 * reach) + 1) * ((2 * reach) + 1) - 1;
    std::vector<int> loose;
    for (int row = std::max(first_row - reach, 0); row <= std::min(last_row + reach, grid.rows - 1);
         row += 1) {
        for (int column = std::max(first_column - reach, 0);
             column <= std::min(last_column + reach, grid.columns - 1); column += 1) {
            if (grid.at(column, row) != Cell::Empty && solid_around(column, row) * 2 < around) {
                loose.push_back((row * grid.columns) + column);
            }
        }
    }
    const float area = grid.cell * grid.cell;
    float weight = 0.0F;
    for (const int at : loose) {
        Cell& cell = grid.cells[static_cast<std::size_t>(at)];
        weight += area * (cell == Cell::Dense ? body.weight : body.light_weight);
        cell = Cell::Empty;
        clear_picture(grid, at);
    }
    return weight;
}

/// Digs the cells of a grid within radius of (x, y) (its frame), and what it leaves hanging by a
/// thread (Body::crumble): the weight dug.
/// The box of cells a body was dug in this tick (and what it took around them).
struct DugBox {
    float carver_x = 0.0F; ///< (The x of the last carver that dug it.)
    int first_column = 1 << 30;
    int last_column = -1;
    int first_row = 1 << 30;
    int last_row = -1;
};

float dig(Grid& grid, const Body& body, float x, float y, float radius, DugBox& box) {
    const auto column_of = [&grid](float at) {
        return static_cast<int>(std::floor((at - grid.left) / grid.cell));
    };
    const auto row_of = [&grid](float at) {
        return static_cast<int>(std::floor((at - grid.top) / grid.cell));
    };
    const int first_column = std::max(column_of(x - radius), 0);
    const int last_column = std::min(column_of(x + radius), grid.columns - 1);
    const int first_row = std::max(row_of(y - radius), 0);
    const int last_row = std::min(row_of(y + radius), grid.rows - 1);
    const float area = grid.cell * grid.cell;
    float weight = 0.0F;
    for (int row = first_row; row <= last_row; row += 1) {
        const float dy = grid.top + ((static_cast<float>(row) + 0.5F) * grid.cell) - y;
        for (int column = first_column; column <= last_column; column += 1) {
            const float dx = grid.left + ((static_cast<float>(column) + 0.5F) * grid.cell) - x;
            Cell& cell = grid.cells[place(column, row, grid.columns)];
            if (cell == Cell::Empty || (dx * dx) + (dy * dy) > radius * radius) {
                continue;
            }
            weight += area * (cell == Cell::Dense ? body.weight : body.light_weight);
            cell = Cell::Empty;
            clear_picture(grid, (row * grid.columns) + column);
        }
    }
    if (weight > 0.0F && body.crumble > 0U) {
        weight += crumble(grid, body, first_column, last_column, first_row, last_row,
                          static_cast<int>(body.crumble));
    }
    if (weight > 0.0F) {
        const int around = static_cast<int>(body.crumble);
        box.first_column = std::min(box.first_column, first_column - around);
        box.last_column = std::max(box.last_column, last_column + around);
        box.first_row = std::min(box.first_row, first_row - around);
        box.last_row = std::max(box.last_row, last_row + around);
    }
    return weight;
}

/// How high the post of an anchored body stands over its anchor, `post` units wide around its
/// Position: up to the first row where less than half its width is left.
float stands(const Grid& grid, float post) {
    const int first_column =
        std::max(static_cast<int>(std::floor((-post * 0.5F - grid.left) / grid.cell)), 0);
    const int last_column = std::min(
        static_cast<int>(std::floor((post * 0.5F - grid.left) / grid.cell)), grid.columns - 1);
    const int width = last_column - first_column + 1;
    if (width <= 0) {
        return 0.0F;
    }
    const int foot =
        std::min(static_cast<int>(std::floor((grid.anchor - grid.top) / grid.cell)), grid.rows - 1);
    int row = foot;
    for (; row >= 0; row -= 1) {
        int solid = 0;
        for (int column = first_column; column <= last_column; column += 1) {
            solid += grid.at(column, row) == Cell::Empty ? 0 : 1;
        }
        if (solid * 2 < width) {
            break;
        }
    }
    return std::max(grid.anchor - (grid.top + (static_cast<float>(row + 1) * grid.cell)), 0.0F);
}

std::uint32_t count_of(const Grid& grid) {
    std::uint32_t count = 0;
    for (const Cell cell : grid.cells) {
        count += cell == Cell::Empty ? 0U : 1U;
    }
    return count;
}

/// Its collider follows its cells (a piece: the box around them; an anchored post: what stands),
/// `count` of them.
void fit(ecs::World& world, ecs::Entity entity, Body& body, const Grid& grid, std::uint32_t count) {
    body.cells = count;
    auto* collider = world.get<collision2d::Collider>(entity);
    if (body.anchored) {
        body.stands = body.post > 0.0F ? stands(grid, body.post) : 0.0F;
        if (collider != nullptr && body.post > 0.0F) {
            // (Its middle on the foot: what is under the foot is in the ground anyway.)
            collider->width = body.stands > 0.0F ? body.post : 0.0F;
            collider->height = body.stands * 2.0F;
        }
        return;
    }
    if (collider != nullptr) {
        collider->width = static_cast<float>(grid.columns) * grid.cell;
        collider->height = static_cast<float>(grid.rows) * grid.cell;
    }
}

/// The field indices a piece is spawned with.
struct PieceFields {
    std::uint32_t ticket = none;
    std::uint32_t vx = none;
    std::uint32_t vy = none;
    std::uint32_t angle = none;
    std::uint32_t width = none;
    std::uint32_t height = none;
    std::uint32_t pivot_x = none;
    std::uint32_t pivot_y = none;
};

/// Moved by (dx, dy) at once (kept in the middle of its cells): drawn so between two ticks too,
/// not slid there.
void moved(ecs::World& world, ecs::Entity entity, float dx, float dy) {
    auto* trail = world.resource<transform2d::Trail>();
    if (trail == nullptr) {
        return;
    }
    for (transform2d::PositionsAt* at : {&trail->latest, &trail->older}) {
        if (entity.index() < at->entries.size()) {
            auto& entry = at->entries[entity.index()];
            if (entry.present && entry.generation == entity.generation()) {
                entry.position.x += dx;
                entry.position.y += dy;
            }
        }
    }
}

/// What became of a bit of an anchored body: it holds to its foot, it came away, or it was not
/// looked through to the end.
enum class Bit : std::uint8_t { Holds, Away, Unknown };

/// What became of the bit of an anchored body that node `from` is in: looked for down first
/// (towards its foot), at most `budget` nodes in all. `mark` by node: 1 holds (found before), 2
/// looked at this time, 3 came away. Came away, its nodes are given in `bit`.
Bit reaches_foot(const Grid& grid, const Nodes& nodes, std::uint32_t from, int first_held,
                 std::vector<char>& mark, int& budget, std::vector<std::uint32_t>& bit) {
    const auto& first = nodes.first();
    const auto& group = nodes.group();
    std::vector<std::uint32_t> looked{from};
    std::priority_queue<std::pair<int, std::uint32_t>> next; // (row, node): the lowest first
    next.emplace((*nodes.cell)[from] / grid.columns, from);
    mark[from] = 2;
    bool found = false;
    while (!next.empty() && !found && budget > 0) {
        const std::uint32_t n = next.top().second;
        next.pop();
        budget -= 1;
        const int cell = (*nodes.cell)[n];
        const int column = cell % grid.columns;
        const int row = cell / grid.columns;
        if (row >= first_held) {
            found = true;
            break;
        }
        const auto visit = [&](int to) {
            for (std::uint32_t m = first[static_cast<std::size_t>(to)];
                 m < first[static_cast<std::size_t>(to) + 1U]; m += 1U) {
                if (m == n || mark[m] >= 2 || !hold(grid, group[n], cell, group[m], to)) {
                    continue;
                }
                found = found || mark[m] == 1;
                mark[m] = 2;
                looked.push_back(m);
                next.emplace(to / grid.columns, m);
            }
        };
        visit(cell);
        for_each_side(grid, whole(grid), column, row, visit, true);
    }
    // (Not found and nothing left to look at: it came away; the budget spent first: unknown.)
    Bit made = Bit::Unknown;
    char as = 0;
    if (found) {
        made = Bit::Holds;
        as = 1;
    } else if (next.empty()) {
        made = Bit::Away;
        as = 3;
    }
    for (const std::uint32_t n : looked) {
        mark[n] = as;
    }
    if (made == Bit::Away) {
        bit = std::move(looked);
    }
    return made;
}

/// What a dig left of a body: whole, whole but for bits that came away (known), or not known.
enum class Whole : std::uint8_t { Yes, ButOff, Unknown };

/// The nodes next to the cells a dig took (in `box`), within the window.
std::vector<std::uint32_t> edge_of(const Grid& grid, const Nodes& nodes, const DugBox& box,
                                   const Window& window) {
    const auto& first = nodes.first();
    std::vector<std::uint32_t> edge;
    for (int row = std::max(box.first_row - 1, window.r0);
         row <= std::min(box.last_row + 1, window.r1); row += 1) {
        for (int column = std::max(box.first_column - 1, window.c0);
             column <= std::min(box.last_column + 1, window.c1); column += 1) {
            const int at = (row * grid.columns) + column;
            if (grid.cells[static_cast<std::size_t>(at)] == Cell::Empty) {
                continue;
            }
            for (std::uint32_t n = first[static_cast<std::size_t>(at)];
                 n < first[static_cast<std::size_t>(at) + 1U]; n += 1U) {
                edge.push_back(n);
            }
        }
    }
    return edge;
}

/// The bits the edge of a dig makes, holding together within the window.
struct Bits {
    int count = 0;
    std::vector<std::uint32_t> loose; ///< a node of each bit that does not reach its foot here
};

/// What of the edge holds together within the window: one bit of it, or (anchored) bits that
/// each reach their foot (cells under its anchor hold) are whole.
Bits bits_of(const Grid& grid, const Nodes& nodes, const std::vector<std::uint32_t>& edge,
             const Window& window, int first_held) {
    const auto& first = nodes.first();
    const auto& group = nodes.group();
    std::vector<char> seen(group.size(), 0);
    std::vector<std::uint32_t> stack;
    Bits bits;
    for (const std::uint32_t from : edge) {
        if (seen[from] != 0) {
            continue;
        }
        bits.count += 1;
        bool held = false;
        seen[from] = 1;
        stack.push_back(from);
        while (!stack.empty()) {
            const std::uint32_t n = stack.back();
            stack.pop_back();
            const int cell = (*nodes.cell)[n];
            held = held || cell / grid.columns >= first_held;
            const auto visit = [&](int to) {
                for (std::uint32_t m = first[static_cast<std::size_t>(to)];
                     m < first[static_cast<std::size_t>(to) + 1U]; m += 1U) {
                    if (m != n && seen[m] == 0 && hold(grid, group[n], cell, group[m], to)) {
                        seen[m] = 1;
                        stack.push_back(m);
                    }
                }
            };
            visit(cell);
            for_each_side(grid, window, cell % grid.columns, cell / grid.columns, visit);
        }
        if (!held) {
            bits.loose.push_back(from);
        }
    }
    return bits;
}

/// Whether a dig left a body whole: what was around the cells it took (in `box`) still holds
/// together nearby, or (anchored) each bit of it holds to its foot. Then nothing came away, and
/// the whole body need not be looked through. Anchored, the bits that came away are found too
/// (`off`: leaves harvested off a big tree), as far as a little of the whole body.
Whole still_whole(const Grid& grid, const Nodes& nodes, const DugBox& box, bool anchored,
                  std::vector<std::vector<std::uint32_t>>& off) {
    constexpr int margin = 16; // cells: how far round the dig it may hold together
    const int first_held =
        anchored ? static_cast<int>(std::ceil(((grid.anchor - grid.top) / grid.cell) - 0.5F))
                 : grid.rows;
    const int c0 = std::max(box.first_column - margin, 0);
    const int c1 = std::min(box.last_column + margin, grid.columns - 1);
    const int r0 = std::max(box.first_row - margin, 0);
    const int r1 = std::min(box.last_row + margin, grid.rows - 1);
    if (c1 < c0 || r1 < r0) {
        return Whole::Yes;
    }
    const Window window{c0, r0, c1, r1};
    const std::vector<std::uint32_t> edge = edge_of(grid, nodes, box, window);
    if (edge.size() <= 1U) {
        return Whole::Yes;
    }
    const Bits found = bits_of(grid, nodes, edge, window, first_held);
    const auto& loose = found.loose;
    if (found.count == 1 || (anchored && loose.empty())) {
        return Whole::Yes;
    }
    if (!anchored) {
        return Whole::Unknown;
    }
    // Each bit that does not reach its foot nearby may further on, round the dig: looked for,
    // as far as a little of the whole body (past that, the whole body is looked through).
    std::vector<char> mark(nodes.group().size(), 0);
    int budget = std::max(static_cast<int>(nodes.group().size() / 8U), 4096);
    for (const std::uint32_t from : loose) {
        if (mark[from] == 3) {
            continue; // (in a bit already found come away)
        }
        std::vector<std::uint32_t> bit;
        const Bit made = reaches_foot(grid, nodes, from, first_held, mark, budget, bit);
        if (made == Bit::Unknown) {
            return Whole::Unknown;
        }
        if (made == Bit::Away) {
            off.push_back(std::move(bit));
        }
    }
    return off.empty() ? Whole::Yes : Whole::ButOff;
}

/// The parts of the bits that came away from an anchored body. A cell of one that is also a cell
/// of what holds (two groups overlapping there) stays with what holds: in `shared`, its node that
/// came away and the group of one that holds there.
std::vector<Part> parts_off(const Grid& grid, const Nodes& nodes,
                            const std::vector<std::vector<std::uint32_t>>& off,
                            std::vector<std::pair<int, std::uint16_t>>& shared) {
    std::vector<char> away(nodes.group().size(), 0);
    for (const auto& bit : off) {
        for (const std::uint32_t n : bit) {
            away[n] = 1;
        }
    }
    const auto& first = nodes.first();
    std::vector<Part> parts;
    for (const auto& bit : off) {
        Part part;
        part.first_column = grid.columns;
        part.first_row = grid.rows;
        for (const std::uint32_t n : bit) {
            const int cell = (*nodes.cell)[n];
            for (std::uint32_t m = first[static_cast<std::size_t>(cell)];
                 m < first[static_cast<std::size_t>(cell) + 1U]; m += 1U) {
                if (away[m] == 0) {
                    shared.emplace_back(static_cast<int>(n), nodes.group()[m]);
                    break;
                }
            }
            part.nodes.push_back(static_cast<int>(n));
            part.first_column = std::min(part.first_column, cell % grid.columns);
            part.last_column = std::max(part.last_column, cell % grid.columns);
            part.first_row = std::min(part.first_row, cell / grid.columns);
            part.last_row = std::max(part.last_row, cell / grid.columns);
        }
        parts.push_back(std::move(part));
    }
    return parts;
}

/// Splits a dug body: what still holds (or its biggest part) stays, the rest comes away.
/// Where a piece that comes away is pushed away from: what dug it off, or the one it falls away
/// from.
float pushed_from(ecs::World& world, const Body& body, float carver_x) {
    if (body.away_from == none) {
        return carver_x;
    }
    const ecs::Entity from = tag::find(world, body.away_from);
    const auto* there = from.is_null() ? nullptr : world.get<transform2d::Position>(from);
    return there != nullptr ? there->x : carver_x;
}

/// A part of a grid to cut out of it.
struct Cut {
    const Grid* grid = nullptr;
    const Nodes* nodes = nullptr;
    const Part* part = nullptr;
};

/// A piece of the body made of a part that came away: its cells wait for it, it is spawned.
void spawn_piece(ecs::World& world, ecs::Entity entity, const Body& body, const Cut& what,
                 const PieceFields& fields, const Frame& frame, float from_x) {
    const auto* velocity = world.get<transform2d::Velocity>(entity);
    const auto* turn = world.get<transform2d::Rotation>(entity);
    Grids& all = grids(world);
    const Grid& grid = *what.grid;
    const auto [x, y] = middle_of(grid, *what.part);
    const auto [wx, wy] = frame.to_world(x, y);
    const std::uint32_t ticket = all.next_ticket;
    all.next_ticket += 1U;
    Grid piece = cut(grid, *what.nodes, *what.part);
    piece.kin = grid.kin != 0U ? grid.kin : entity.to_link();
    const float width = static_cast<float>(piece.columns) * piece.cell;
    const float height = static_cast<float>(piece.rows) * piece.cell;
    all.waiting.emplace(ticket, std::move(piece));
    std::vector<std::pair<std::uint32_t, double>> set{{fields.ticket, ticket}};
    // (Pushed away from what dug it off: a felled tree falls away from the axe.)
    const float kick = wx >= from_x ? body.kick : -body.kick;
    set.emplace_back(fields.vx, (velocity != nullptr ? velocity->x : 0.0F) + kick);
    set.emplace_back(fields.vy, velocity != nullptr ? velocity->y : 0.0F);
    if (turn != nullptr) {
        set.emplace_back(fields.angle, turn->angle);
    }
    // (Its sprite the size of its cells at once: never drawn as its prefab's picture.)
    set.emplace_back(fields.width, width);
    set.emplace_back(fields.height, height);
    set.emplace_back(fields.pivot_x, 0.5);
    set.emplace_back(fields.pivot_y, 0.5);
    world.resource<app::SpawnRequests>()->spawn_with(body.piece, wx, wy, std::move(set));
}

/// Takes out of the grid, in place, the cells of the parts that came away, and says how many. In a
/// cell it shares with what holds, its node becomes one more of the group that holds there: the
/// cell stays, as one of what holds.
std::uint32_t take_in_place(Grid& grid, const Nodes& nodes, const std::vector<Part>& parts,
                            const std::vector<std::pair<int, std::uint16_t>>& shared) {
    std::vector<int> stays;
    for (const auto& [n, group] : shared) {
        grid.members[static_cast<std::size_t>(n)] = group;
        stays.push_back((*nodes.cell)[static_cast<std::size_t>(n)]);
    }
    std::ranges::sort(stays);
    std::uint32_t taken = 0;
    for (const Part& part : parts) {
        for (const int n : part.nodes) {
            const int at = (*nodes.cell)[static_cast<std::size_t>(n)];
            Cell& cell = grid.cells[static_cast<std::size_t>(at)];
            if (cell != Cell::Empty && !std::ranges::binary_search(stays, at)) {
                cell = Cell::Empty;
                clear_picture(grid, at);
                taken += 1U;
            }
        }
    }
    return taken;
}

void split(ecs::World& world, ecs::Entity entity, Body& body, Grid& grid, const PieceFields& fields,
           const DugBox& box, std::vector<ecs::Entity>& gone) {
    const float carver_x = box.carver_x;
    Nodes nodes;
    nodes_of(grid, nodes);
    // (Dug all away, or a piece left with only crumbs, it is gone: it is looked through.)
    const std::uint32_t left = count_of(grid);
    std::vector<std::vector<std::uint32_t>> off;
    const Whole whole = left > 0U && (body.anchored || left >= body.crumbs)
                            ? still_whole(grid, nodes, box, body.anchored, off)
                            : Whole::Unknown;
    if (whole == Whole::Yes) {
        grid.changed += 1U;
        fit(world, entity, body, grid, left);
        return;
    }
    // Only bits of it came away (leaves harvested off a big tree): they alone are taken out of it,
    // the rest of it (its picture too) as it was; otherwise it is looked through.
    std::vector<Part> parts;
    std::vector<std::pair<int, std::uint16_t>> shared;
    if (whole == Whole::ButOff) {
        parts = parts_off(grid, nodes, off, shared);
    }
    const bool in_place = !parts.empty();
    if (!in_place) {
        parts = parts_of(grid, nodes, body.anchored);
    }
    if (!body.anchored && !parts.empty()) {
        const auto biggest =
            std::max_element(parts.begin(), parts.end(), [](const Part& a, const Part& b) {
                return a.nodes.size() < b.nodes.size();
            });
        // (A piece left with only crumbs is gone.)
        biggest->holds = biggest->nodes.size() >= body.crumbs;
    }
    auto* position = world.get<transform2d::Position>(entity);
    const Frame frame = frame_of(world, entity, *position);
    const bool spawns = body.piece != none && world.resource<app::SpawnRequests>() != nullptr;
    const float from_x = pushed_from(world, body, carver_x);
    std::vector<int> kept;
    for (const Part& part : parts) {
        if (part.holds) {
            kept.insert(kept.end(), part.nodes.begin(), part.nodes.end());
        } else if (spawns && part.nodes.size() >= body.crumbs) {
            spawn_piece(world, entity, body, Cut{&grid, &nodes, &part}, fields, frame, from_x);
        }
    }
    if (in_place) {
        const std::uint32_t taken = take_in_place(grid, nodes, parts, shared);
        if (taken >= left) {
            gone.push_back(entity);
            return;
        }
        grid.changed += 1U;
        fit(world, entity, body, grid, left - taken);
        return;
    }
    const auto held =
        std::find_if(parts.begin(), parts.end(), [](const Part& p) { return p.holds; });
    if (held == parts.end()) {
        gone.push_back(entity);
        return;
    }
    const std::uint32_t changed = grid.changed + 1U;
    if (!body.anchored) {
        // A piece is kept in the middle of its cells.
        const auto [x, y] = middle_of(grid, *held);
        const auto [wx, wy] = frame.to_world(x, y);
        grid = cut(grid, nodes, *held);
        moved(world, entity, wx - position->x, wy - position->y);
        position->x = wx;
        position->y = wy;
        if (auto* sprite = world.get<sprite2d::Sprite>(entity); sprite != nullptr) {
            sprite->width = static_cast<float>(grid.columns) * grid.cell;
            sprite->height = static_cast<float>(grid.rows) * grid.cell;
            sprite->pivot_x = 0.5F;
            sprite->pivot_y = 0.5F;
        }
    } else if (std::ranges::any_of(parts, [](const Part& p) { return !p.holds; })) {
        grid = keep(grid, nodes, kept, 0, 0, grid.columns, grid.rows);
    }
    grid.changed = changed;
    fit(world, entity, body, grid, count_of(grid));
}

/// Pieces spawned since last tick take the cells waiting for them.
void adopt(ecs::World& world, Grids& all) {
    std::vector<std::pair<ecs::Entity, std::uint32_t>> fresh;
    world.each<Body>([&](ecs::Entity entity, Body& body) {
        if (body.ticket != 0U) {
            fresh.emplace_back(entity, body.ticket);
            body.ticket = 0U;
        }
    });
    for (const auto& [entity, ticket] : fresh) {
        const auto found = all.waiting.find(ticket);
        if (found != all.waiting.end()) {
            Grid grid = std::move(found->second);
            all.waiting.erase(found);
            give(world, entity, std::move(grid));
        }
    }
}

/// A body within reach of a carver.
struct Target {
    ecs::Entity entity;
    Frame frame;
    std::uint32_t layers = 0;
};

} // namespace

Grids& grids(ecs::World& world) {
    if (auto* all = world.resource<Grids>(); all != nullptr) {
        return *all;
    }
    return world.insert_resource(Grids{});
}

void give(ecs::World& world, ecs::Entity entity, Grid grid) {
    auto* body = world.get<Body>(entity);
    if (body == nullptr) {
        return;
    }
    if (auto* sprite = world.get<sprite2d::Sprite>(entity); sprite != nullptr) {
        sprite->width = static_cast<float>(grid.columns) * grid.cell;
        sprite->height = static_cast<float>(grid.rows) * grid.cell;
        sprite->pivot_x = -grid.left / std::max(sprite->width, 1e-3F);
        sprite->pivot_y = -grid.top / std::max(sprite->height, 1e-3F);
    }
    Grid& kept = grids(world).of[entity.to_link()];
    const std::uint32_t changed = kept.changed + 1U;
    kept = std::move(grid);
    kept.changed = changed;
    fit(world, entity, *body, kept, count_of(kept));
}

void show(ecs::World& world, ecs::Entity entity, int detail, std::vector<std::uint32_t> pixels) {
    auto& all = grids(world).of;
    const auto found = all.find(entity.to_link());
    if (found == all.end()) {
        return;
    }
    found->second.detail = std::max(detail, 1);
    found->second.pixels = std::move(pixels);
    clear_empty(found->second);
    found->second.picture_new = true;
    found->second.changed += 1U;
}

void show_again(ecs::World& world, ecs::Entity entity, int detail,
                const std::vector<std::uint32_t>& pixels, int width, float left, float top) {
    auto& all = grids(world).of;
    const auto found = all.find(entity.to_link());
    if (found == all.end() || width <= 0 || detail <= 0) {
        return;
    }
    const Grid& grid = found->second;
    const int height = static_cast<int>(pixels.size()) / width;
    const float unit = grid.cell / static_cast<float>(detail);
    const auto from_x = static_cast<int>(std::lround((grid.left - left) / unit));
    const auto from_y = static_cast<int>(std::lround((grid.top - top) / unit));
    const int columns = grid.columns * detail;
    const int rows = grid.rows * detail;
    std::vector<std::uint32_t> kept(
        static_cast<std::size_t>(columns) * static_cast<std::size_t>(rows), 0U);
    for (int y = 0; y < rows; y += 1) {
        const int source_y = y + from_y;
        if (source_y < 0 || source_y >= height) {
            continue;
        }
        for (int x = 0; x < columns; x += 1) {
            const int source_x = x + from_x;
            if (source_x >= 0 && source_x < width) {
                kept[place(x, y, columns)] = pixels[place(source_x, source_y, width)];
            }
        }
    }
    show(world, entity, detail, std::move(kept));
}

namespace {

/// Whether the middle of a body is inside one of the shields.
bool shielded(ecs::World& world, const std::vector<collision2d::Shield>& shields,
              ecs::Entity body) {
    const auto* middle = world.get<transform2d::Position>(body);
    return middle != nullptr && collision2d::shielded(shields, middle->x, middle->y);
}

/// Forgets the cells of what is gone.
void forget_gone(ecs::World& world, Grids& all) {
    for (auto entry = all.of.begin(); entry != all.of.end();) {
        const ecs::Entity entity = ecs::Entity::from_link(entry->first);
        entry = world.is_alive(entity) && world.has<Body>(entity) ? std::next(entry)
                                                                  : all.of.erase(entry);
    }
}

} // namespace

void carve(ecs::World& world) {
    Grids& all = grids(world);
    adopt(world, all);
    forget_gone(world, all);
    std::vector<Target> targets;
    world.each<const Body, const transform2d::Position>(
        [&](ecs::Entity entity, const Body& body, const transform2d::Position& at) {
            if (all.of.contains(entity.to_link())) {
                targets.push_back({entity, frame_of(world, entity, at), body.layers});
            }
        });
    std::map<std::uint64_t, DugBox> dug;
    world.each<terrain2d::Digger, const transform2d::Position>(
        [&](ecs::Entity entity, terrain2d::Digger& carver, const transform2d::Position& at) {
            carver.weight_last = 0.0F;
            if (carver.radius <= 0.0F || world.has<transform2d::Disabled>(entity)) {
                return;
            }
            const std::vector<collision2d::Shield> shields =
                collision2d::shields_of(world, carver.shields);
            for (const Target& target : targets) {
                if ((target.layers & carver.layers) == 0U || target.entity == entity ||
                    shielded(world, shields, target.entity)) {
                    continue;
                }
                Grid& grid = all.of[target.entity.to_link()];
                const auto [x, y] = target.frame.to_local(at.x, at.y);
                DugBox& box = dug[target.entity.to_link()];
                const float weight =
                    dig(grid, *world.get<Body>(target.entity), x, y, carver.radius, box);
                if (weight > 0.0F) {
                    carver.weight_last += weight;
                    box.carver_x = at.x;
                }
            }
            carver.weight_dug += carver.weight_last;
        });
    const PieceFields fields{field_index(world, "cellbody2d.Body.ticket"),
                             field_index(world, "transform2d.Velocity.x"),
                             field_index(world, "transform2d.Velocity.y"),
                             field_index(world, "transform2d.Rotation.angle"),
                             field_index(world, "sprite2d.Sprite.width"),
                             field_index(world, "sprite2d.Sprite.height"),
                             field_index(world, "sprite2d.Sprite.pivot_x"),
                             field_index(world, "sprite2d.Sprite.pivot_y")};
    std::vector<ecs::Entity> gone;
    for (const auto& [link, box] : dug) {
        if (box.last_column < 0) {
            continue; // (in reach, nothing dug)
        }
        const ecs::Entity entity = ecs::Entity::from_link(link);
        split(world, entity, *world.get<Body>(entity), all.of[link], fields, box, gone);
    }
    for (const ecs::Entity entity : gone) {
        all.of.erase(entity.to_link());
        static_cast<void>(world.despawn(entity));
    }
}

} // namespace ge::mod::cellbody2d
