// Things made of cells: dug where a Carver reaches, parts dug off what holds them coming away as
// pieces of their own.

#include "ge/app/fields.hpp"
#include "ge/app/spawn.hpp"
#include "ge/mod/cellbody2d/cellbody2d.gen.hpp"
#include "ge/mod/cellbody2d/cells.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <numbers>
#include <map>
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
    return {at.x, at.y, std::cos(angle), std::sin(angle)};
}

/// A part of a grid: its cells (indices), the box around them, whether it holds.
struct Part {
    std::vector<int> cells;
    int first_column = 0;
    int last_column = 0;
    int first_row = 0;
    int last_row = 0;
    bool holds = false;
};

/// The parts of a grid whose cells touch side by side (anchored: those with a cell under its
/// anchor hold).
std::vector<Part> parts_of(const Grid& grid, bool anchored) {
    std::vector<Part> parts;
    std::vector<int> label(grid.cells.size(), -1);
    std::vector<int> stack;
    const int first_held = static_cast<int>(std::ceil(((grid.anchor - grid.top) / grid.cell) - 0.5F));
    for (int start = 0; start < static_cast<int>(grid.cells.size()); start += 1) {
        if (grid.cells[static_cast<std::size_t>(start)] == Cell::empty ||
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
            part.cells.push_back(at);
            const int column = at % grid.columns;
            const int row = at / grid.columns;
            part.first_column = std::min(part.first_column, column);
            part.last_column = std::max(part.last_column, column);
            part.first_row = std::min(part.first_row, row);
            part.last_row = std::max(part.last_row, row);
            part.holds = part.holds || (anchored && row >= first_held);
            for (const auto& [dc, dr] : {std::pair{1, 0}, std::pair{-1, 0}, std::pair{0, 1},
                                         std::pair{0, -1}}) {
                const int c = column + dc;
                const int r = row + dr;
                if (c < 0 || r < 0 || c >= grid.columns || r >= grid.rows) {
                    continue;
                }
                const int next = (r * grid.columns) + c;
                if (grid.cells[static_cast<std::size_t>(next)] != Cell::empty &&
                    label[static_cast<std::size_t>(next)] < 0) {
                    label[static_cast<std::size_t>(next)] = id;
                    stack.push_back(next);
                }
            }
        }
        parts.push_back(std::move(part));
    }
    return parts;
}

/// A part cut out of its grid into one of its own, centred on its middle (its picture too).
Grid cut(const Grid& from, const Part& part) {
    Grid grid;
    grid.columns = part.last_column - part.first_column + 1;
    grid.rows = part.last_row - part.first_row + 1;
    grid.cell = from.cell;
    grid.left = -static_cast<float>(grid.columns) * grid.cell * 0.5F;
    grid.top = -static_cast<float>(grid.rows) * grid.cell * 0.5F;
    grid.anchor = 1e30F;
    grid.cells.assign(static_cast<std::size_t>(grid.columns) * static_cast<std::size_t>(grid.rows),
                      Cell::empty);
    for (const int at : part.cells) {
        const int column = (at % from.columns) - part.first_column;
        const int row = (at / from.columns) - part.first_row;
        grid.cells[static_cast<std::size_t>((row * grid.columns) + column)] =
            from.cells[static_cast<std::size_t>(at)];
    }
    if (!from.pixels.empty()) {
        grid.detail = from.detail;
        const int width = grid.columns * grid.detail;
        const int height = grid.rows * grid.detail;
        const int from_width = from.columns * from.detail;
        grid.pixels.resize(static_cast<std::size_t>(width) * static_cast<std::size_t>(height));
        for (int y = 0; y < height; y += 1) {
            const auto source = static_cast<std::size_t>(
                (((part.first_row * from.detail) + y) * from_width) + (part.first_column * from.detail));
            std::copy_n(from.pixels.begin() + static_cast<std::ptrdiff_t>(source), width,
                        grid.pixels.begin() + static_cast<std::ptrdiff_t>(y * width));
        }
    }
    return grid;
}

/// Where the middle of a part is, in its grid's frame.
std::pair<float, float> middle_of(const Grid& grid, const Part& part) {
    return {grid.left + (static_cast<float>(part.first_column + part.last_column + 1) * 0.5F * grid.cell),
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
        return sums[static_cast<std::size_t>((row * width) + column)];
    };
    for (int row = top; row <= bottom; row += 1) {
        for (int column = left; column <= right; column += 1) {
            const int c = column - left + 1;
            const int r = row - top + 1;
            sum_at(c, r) = (grid.at(column, row) == Cell::empty ? 0 : 1) + sum_at(c - 1, r) +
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
            if (grid.at(column, row) != Cell::empty && solid_around(column, row) * 2 < around) {
                loose.push_back((row * grid.columns) + column);
            }
        }
    }
    const float area = grid.cell * grid.cell;
    float weight = 0.0F;
    for (const int at : loose) {
        Cell& cell = grid.cells[static_cast<std::size_t>(at)];
        weight += area * (cell == Cell::dense ? body.weight : body.light_weight);
        cell = Cell::empty;
    }
    return weight;
}

/// Digs the cells of a grid within radius of (x, y) (its frame), and what it leaves hanging by a
/// thread (Body::crumble): the weight dug.
float dig(Grid& grid, const Body& body, float x, float y, float radius) {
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
            Cell& cell = grid.cells[static_cast<std::size_t>((row * grid.columns) + column)];
            if (cell == Cell::empty || (dx * dx) + (dy * dy) > radius * radius) {
                continue;
            }
            weight += area * (cell == Cell::dense ? body.weight : body.light_weight);
            cell = Cell::empty;
        }
    }
    if (weight > 0.0F && body.crumble > 0U) {
        weight += crumble(grid, body, first_column, last_column, first_row, last_row,
                          static_cast<int>(body.crumble));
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
    const int foot = std::min(static_cast<int>(std::floor((grid.anchor - grid.top) / grid.cell)),
                              grid.rows - 1);
    int row = foot;
    for (; row >= 0; row -= 1) {
        int solid = 0;
        for (int column = first_column; column <= last_column; column += 1) {
            solid += grid.at(column, row) == Cell::empty ? 0 : 1;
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
        count += cell == Cell::empty ? 0U : 1U;
    }
    return count;
}

/// Its collider follows its cells (a piece: the box around them; an anchored post: what stands).
void fit(ecs::World& world, ecs::Entity entity, Body& body, const Grid& grid) {
    body.cells = count_of(grid);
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
};

/// Splits a dug body: what still holds (or its biggest part) stays, the rest comes away.
void split(ecs::World& world, ecs::Entity entity, Body& body, Grid& grid, const PieceFields& fields,
           float carver_x, std::vector<ecs::Entity>& gone) {
    std::vector<Part> parts = parts_of(grid, body.anchored);
    if (!body.anchored && !parts.empty()) {
        const auto biggest = std::max_element(parts.begin(), parts.end(), [](const Part& a, const Part& b) {
            return a.cells.size() < b.cells.size();
        });
        // (A piece left with only crumbs is gone.)
        biggest->holds = biggest->cells.size() >= body.crumbs;
    }
    auto* position = world.get<transform2d::Position>(entity);
    const Frame frame = frame_of(world, entity, *position);
    const auto* velocity = world.get<transform2d::Velocity>(entity);
    const auto* turn = world.get<transform2d::Rotation>(entity);
    auto* requests = world.resource<app::SpawnRequests>();
    Grids& all = grids(world);
    // Pushed away from what dug it off, or from the one it falls away from.
    float from_x = carver_x;
    if (body.away_from != none) {
        const ecs::Entity from = tag::find(world, body.away_from);
        const auto* there = from.is_null() ? nullptr : world.get<transform2d::Position>(from);
        from_x = there != nullptr ? there->x : carver_x;
    }
    for (const Part& part : parts) {
        if (part.holds) {
            continue;
        }
        if (part.cells.size() >= body.crumbs && body.piece != none && requests != nullptr) {
            const auto [x, y] = middle_of(grid, part);
            const auto [wx, wy] = frame.to_world(x, y);
            const std::uint32_t ticket = all.next_ticket;
            all.next_ticket += 1U;
            all.waiting.emplace(ticket, cut(grid, part));
            std::vector<std::pair<std::uint32_t, double>> set{{fields.ticket, ticket}};
            // (Pushed away from what dug it off: a felled tree falls away from the axe.)
            const float kick = wx >= from_x ? body.kick : -body.kick;
            set.emplace_back(fields.vx, (velocity != nullptr ? velocity->x : 0.0F) + kick);
            set.emplace_back(fields.vy, velocity != nullptr ? velocity->y : 0.0F);
            if (turn != nullptr) {
                set.emplace_back(fields.angle, turn->angle);
            }
            requests->spawn_with(body.piece, wx, wy, std::move(set));
        }
        for (const int at : part.cells) {
            grid.cells[static_cast<std::size_t>(at)] = Cell::empty;
        }
    }
    grid.changed += 1U;
    const auto kept = std::find_if(parts.begin(), parts.end(), [](const Part& p) { return p.holds; });
    if (kept == parts.end()) {
        gone.push_back(entity);
        return;
    }
    if (!body.anchored) {
        // A piece is kept in the middle of its cells.
        const auto [x, y] = middle_of(grid, *kept);
        const auto [wx, wy] = frame.to_world(x, y);
        grid = cut(grid, *kept);
        position->x = wx;
        position->y = wy;
        if (auto* sprite = world.get<sprite2d::Sprite>(entity); sprite != nullptr) {
            sprite->width = static_cast<float>(grid.columns) * grid.cell;
            sprite->height = static_cast<float>(grid.rows) * grid.cell;
            sprite->pivot_x = 0.5F;
            sprite->pivot_y = 0.5F;
        }
    }
    fit(world, entity, body, grid);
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
    fit(world, entity, *body, kept);
}

void show(ecs::World& world, ecs::Entity entity, int detail, std::vector<std::uint32_t> pixels) {
    auto& all = grids(world).of;
    const auto found = all.find(entity.to_link());
    if (found == all.end()) {
        return;
    }
    found->second.detail = std::max(detail, 1);
    found->second.pixels = std::move(pixels);
    found->second.changed += 1U;
}

void carve(ecs::World& world) {
    Grids& all = grids(world);
    adopt(world, all);
    // Forget the cells of what is gone.
    for (auto entry = all.of.begin(); entry != all.of.end();) {
        const ecs::Entity entity = ecs::Entity::from_link(entry->first);
        entry = world.is_alive(entity) && world.has<Body>(entity) ? std::next(entry)
                                                                  : all.of.erase(entry);
    }
    std::vector<Target> targets;
    world.each<const Body, const transform2d::Position>(
        [&](ecs::Entity entity, const Body& body, const transform2d::Position& at) {
            if (all.of.contains(entity.to_link())) {
                targets.push_back({entity, frame_of(world, entity, at), body.layers});
            }
        });
    std::map<std::uint64_t, float> dug; // (and the x of the last carver that dug it)
    world.each<Carver, const transform2d::Position>(
        [&](ecs::Entity entity, Carver& carver, const transform2d::Position& at) {
            carver.last = 0.0F;
            if (carver.radius <= 0.0F || world.has<transform2d::Disabled>(entity)) {
                return;
            }
            for (const Target& target : targets) {
                if ((target.layers & carver.layers) == 0U || target.entity == entity) {
                    continue;
                }
                Grid& grid = all.of[target.entity.to_link()];
                const auto [x, y] = target.frame.to_local(at.x, at.y);
                const float weight =
                    dig(grid, *world.get<Body>(target.entity), x, y, carver.radius);
                if (weight > 0.0F) {
                    carver.last += weight;
                    dug[target.entity.to_link()] = at.x;
                }
            }
            carver.dug += carver.last;
        });
    const PieceFields fields{field_index(world, "cellbody2d.Body.ticket"),
                             field_index(world, "transform2d.Velocity.x"),
                             field_index(world, "transform2d.Velocity.y"),
                             field_index(world, "transform2d.Rotation.angle")};
    std::vector<ecs::Entity> gone;
    for (const auto& [link, carver_x] : dug) {
        const ecs::Entity entity = ecs::Entity::from_link(link);
        split(world, entity, *world.get<Body>(entity), all.of[link], fields, carver_x, gone);
    }
    for (const ecs::Entity entity : gone) {
        all.of.erase(entity.to_link());
        static_cast<void>(world.despawn(entity));
    }
}

} // namespace ge::mod::cellbody2d
