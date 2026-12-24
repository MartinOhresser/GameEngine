#include "ge/app/time.hpp"
#include "ge/core/hash.hpp"
#include "ge/core/math.hpp"
#include "ge/core/state.hpp"
#include "ge/mod/grid2d/cells.hpp"
#include "ge/mod/grid2d/grid2d.gen.hpp"
#include "ge/mod/nav2d/nav2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <map>
#include <numbers>
#include <optional>
#include <queue>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::mod::nav2d {

namespace {

constexpr std::uint32_t at_rest = 0U;
constexpr std::uint32_t on_way = 1U;
constexpr std::uint32_t arrived = 2U;
constexpr std::uint32_t no_way = 3U;

/// What each cell of a board costs to cross, and what it was made from.
struct Map {
    grid2d::Layout layout;
    std::vector<float> cost;
    std::uint64_t signature = 0;
    std::uint64_t version = 0;
    std::uint64_t checked = 0; // the tick (plus one) it was last checked
    float cheapest = 1.0F;
};

/// The way a walker follows: cells from where it started to where it goes.
struct Route {
    std::vector<std::int32_t> cells;
    std::size_t next = 0;
    std::uint64_t version = 0;
    std::uint32_t grid = 0;
};

/// The maps and the ways found. They stay out of the fingerprint of the world, but a way being
/// followed is state (found again from the middle, it could be another one): it is saved, with
/// what each map was made from. The costs of the maps are not: they are laid again.
struct Ways {
    static constexpr std::string_view saved_as = "nav2d.Ways";
    void save(StateWriter& writer) const;
    void load(StateReader& reader);

    /// Where each walker driven by a Velocity last stood on a cell that can be crossed.
    std::map<std::uint64_t, transform2d::Position> stood;
    std::map<std::uint32_t, Map> maps;
    std::map<std::uint64_t, Route> routes;

    void hash(Hasher& /*hasher*/) const noexcept {}
};

void Ways::save(StateWriter& writer) const {
    writer.number(stood.size());
    for (const auto& [link, at] : stood) {
        writer.number(link);
        writer.real(at.x);
        writer.real(at.y);
    }
    writer.number(maps.size());
    for (const auto& [grid, map] : maps) {
        writer.number(grid);
        writer.number(map.signature);
        writer.number(map.version);
        writer.real(map.layout.center_x);
        writer.real(map.layout.center_y);
        writer.real(map.layout.cell_width);
        writer.real(map.layout.cell_height);
    }
    writer.number(routes.size());
    for (const auto& [link, route] : routes) {
        writer.number(link);
        writer.number(route.version);
        writer.number(route.grid);
        writer.number(route.next);
        writer.number(route.cells.size());
        for (const std::int32_t cell : route.cells) {
            writer.signed_number(cell);
        }
    }
}

void Ways::load(StateReader& reader) {
    *this = Ways{};
    const std::size_t standing = reader.count(9U);
    for (std::size_t i = 0; i < standing && reader.ok(); i += 1U) {
        auto& at = stood[reader.number()];
        at.x = reader.real();
        at.y = reader.real();
    }
    const std::size_t known = reader.count(19U);
    for (std::size_t i = 0; i < known && reader.ok(); i += 1U) {
        Map& map = maps[reader.number_as<std::uint32_t>()];
        map.signature = reader.number();
        map.version = reader.number();
        map.layout.center_x = reader.real();
        map.layout.center_y = reader.real();
        map.layout.cell_width = reader.real();
        map.layout.cell_height = reader.real();
    }
    const std::size_t followed = reader.count(5U);
    for (std::size_t i = 0; i < followed && reader.ok(); i += 1U) {
        Route& route = routes[reader.number()];
        route.version = reader.number();
        route.grid = reader.number_as<std::uint32_t>();
        const std::uint64_t next = reader.number();
        route.cells.resize(reader.count());
        for (std::int32_t& cell : route.cells) {
            cell = reader.whole();
        }
        if (next > route.cells.size()) {
            reader.fail();
        }
        route.next = static_cast<std::size_t>(next);
    }
}

Ways& ways_of(ecs::World& world) {
    if (auto* ways = world.resource<Ways>(); ways != nullptr) {
        return *ways;
    }
    return world.insert_resource(Ways{});
}

/// Everything a map of this board is made from, in one number.
std::uint64_t signature_of(ecs::World& world, const grid2d::Layout& layout) {
    Hasher hasher;
    hasher.add(layout.columns);
    hasher.add(layout.rows);
    world.each<const Ground>([&](ecs::Entity, const Ground& ground) {
        if (ground.grid == layout.id) {
            hasher.add(ground);
        }
    });
    world.each<const Region>([&](ecs::Entity, const Region& region) {
        if (region.grid == layout.id) {
            hasher.add(region);
        }
    });
    world.each<const grid2d::GridPos>([&](ecs::Entity entity, const grid2d::GridPos& at) {
        if (at.grid != layout.id) {
            return;
        }
        const auto* cost = world.get<Cost>(entity);
        const bool blocked = world.has<grid2d::Blocked>(entity);
        if (cost != nullptr || blocked) {
            hasher.add(at.col);
            hasher.add(at.row);
            hasher.add(blocked);
            hasher.add(cost != nullptr ? *cost : Cost{-1.0F, 0U, 0U});
        }
    });
    return hasher.value();
}

void paint(Map& map, std::int32_t col, std::int32_t row, std::uint32_t columns, std::uint32_t rows,
           float cost) {
    const grid2d::Layout& layout = map.layout;
    const std::int32_t right = std::min(col + static_cast<std::int32_t>(columns), layout.columns);
    const std::int32_t bottom = std::min(row + static_cast<std::int32_t>(rows), layout.rows);
    for (std::int32_t r = std::max(row, 0); r < bottom; r += 1) {
        for (std::int32_t c = std::max(col, 0); c < right; c += 1) {
            map.cost[layout.index(c, r)] = std::max(cost, 0.0F);
        }
    }
}

/// Lays the costs of a board again from its Ground, Regions, Costs and Blocked entities.
void rebuild(ecs::World& world, Map& map) {
    const grid2d::Layout& layout = map.layout;
    float ground_cost = 1.0F;
    bool grounded = false;
    world.each<const Ground>([&](ecs::Entity, const Ground& ground) {
        if (ground.grid == layout.id && !grounded) {
            ground_cost = std::max(ground.cost, 0.0F);
            grounded = true;
        }
    });
    map.cost.assign(static_cast<std::size_t>(layout.columns) *
                        static_cast<std::size_t>(layout.rows),
                    ground_cost);
    world.each<const Region>([&](ecs::Entity, const Region& region) {
        if (region.grid == layout.id) {
            paint(map, region.col, region.row, region.columns, region.rows, region.cost);
        }
    });
    world.each<const grid2d::GridPos, const Cost>(
        [&](ecs::Entity, const grid2d::GridPos& at, const Cost& cost) {
            if (at.grid == layout.id) {
                paint(map, at.col, at.row, cost.columns, cost.rows, cost.cost);
            }
        });
    world.each<const grid2d::GridPos, const grid2d::Blocked>(
        [&](ecs::Entity, const grid2d::GridPos& at, const grid2d::Blocked&) {
            if (at.grid == layout.id && layout.contains(at.col, at.row)) {
                map.cost[layout.index(at.col, at.row)] = 0.0F;
            }
        });
    map.cheapest = 0.0F;
    for (const float cost : map.cost) {
        if (cost > 0.0F && (map.cheapest == 0.0F || cost < map.cheapest)) {
            map.cheapest = cost;
        }
    }
}

/// The map of this board, laid again when what it is made from has changed.
Map* map_of(ecs::World& world, Ways& ways, std::uint32_t grid, std::uint64_t tick) {
    auto known = ways.maps.find(grid);
    if (known != ways.maps.end() && known->second.checked == tick + 1U) {
        return known->second.cost.empty() ? nullptr : &known->second;
    }
    const std::optional<grid2d::Layout> layout = grid2d::layout_of(world, grid);
    Map& map = ways.maps[grid];
    map.checked = tick + 1U;
    if (!layout) {
        map.cost.clear();
        return nullptr;
    }
    const std::uint64_t signature = signature_of(world, *layout);
    // A map read back from a copy of the world has no costs yet, but is the same map.
    const bool read_back = map.cost.empty() && map.version != 0U && signature == map.signature;
    const bool moved = map.layout.center_x != layout->center_x ||
                       map.layout.center_y != layout->center_y ||
                       map.layout.cell_width != layout->cell_width ||
                       map.layout.cell_height != layout->cell_height;
    if (map.cost.empty() || signature != map.signature || moved) {
        map.layout = *layout;
        map.signature = signature;
        rebuild(world, map);
        map.version += read_back && !moved ? 0U : 1U;
        // Ways that were read back go through this map: none may leave it.
        std::erase_if(ways.routes, [&map, grid](const auto& entry) {
            return entry.second.grid == grid &&
                   std::ranges::any_of(entry.second.cells, [&map](std::int32_t cell) {
                       return cell < 0 || static_cast<std::size_t>(cell) >= map.cost.size();
                   });
        });
    }
    return &map;
}

/// The cell that can be crossed nearest to (col, row), looking ring by ring, and of those as
/// near, the nearest to where one comes from; nothing when none can.
std::optional<std::int32_t> nearest_open(const Map& map, std::int32_t col, std::int32_t row,
                                         std::int32_t from_col, std::int32_t from_row) {
    const grid2d::Layout& layout = map.layout;
    const std::int32_t most = std::max(layout.columns, layout.rows);
    for (std::int32_t ring = 0; ring <= most; ring += 1) {
        std::optional<std::int32_t> best;
        std::int64_t best_distance = 0;
        for (std::int32_t r = row - ring; r <= row + ring; r += 1) {
            for (std::int32_t c = col - ring; c <= col + ring; c += 1) {
                const bool edge = std::abs(r - row) == ring || std::abs(c - col) == ring;
                if (!edge || !layout.contains(c, r) || map.cost[layout.index(c, r)] <= 0.0F) {
                    continue;
                }
                const std::int64_t dc = c - col;
                const std::int64_t dr = r - row;
                const std::int64_t fc = c - from_col;
                const std::int64_t fr = r - from_row;
                // Nearness to the goal first; the way from where one comes breaks a tie.
                const std::int64_t distance = ((dc * dc + dr * dr) << 32) + fc * fc + fr * fr;
                if (!best || distance < best_distance) {
                    best = static_cast<std::int32_t>(layout.index(c, r));
                    best_distance = distance;
                }
            }
        }
        if (best) {
            return best;
        }
    }
    return std::nullopt;
}

float octile(std::int32_t dc, std::int32_t dr) {
    const auto a = static_cast<float>(std::abs(dc));
    const auto b = static_cast<float>(std::abs(dr));
    return std::max(a, b) + (std::numbers::sqrt2_v<float> - 1.0F) * std::min(a, b);
}

struct Open {
    float estimate = 0.0F;
    std::int32_t cell = 0;
    [[nodiscard]] bool operator>(const Open& other) const {
        return estimate != other.estimate ? estimate > other.estimate : cell > other.cell;
    }
};

/// The cost of going one cell away in a direction, when one can: its cell and the length of
/// the step (a diagonal never cuts a corner that cannot be crossed).
struct Neighbour {
    std::int32_t cell = 0;
    float length = 1.0F;
};

std::optional<Neighbour> neighbour(const Map& map, std::int32_t cell, std::int32_t dc,
                                   std::int32_t dr) {
    const grid2d::Layout& layout = map.layout;
    const std::int32_t col = cell % layout.columns;
    const std::int32_t row = cell / layout.columns;
    if ((dc == 0 && dr == 0) || !layout.contains(col + dc, row + dr)) {
        return std::nullopt;
    }
    const auto open_at = [&map, &layout](std::int32_t c, std::int32_t r) {
        return map.cost[layout.index(c, r)] > 0.0F;
    };
    const bool diagonal = dc != 0 && dr != 0;
    if (!open_at(col + dc, row + dr) ||
        (diagonal && (!open_at(col + dc, row) || !open_at(col, row + dr)))) {
        return std::nullopt;
    }
    return Neighbour{static_cast<std::int32_t>(layout.index(col + dc, row + dr)),
                     diagonal ? std::numbers::sqrt2_v<float> : 1.0F};
}

/// The cells that lead to `goal`, following where each one was reached from.
std::vector<std::int32_t> back_from(const std::vector<std::int32_t>& from, std::int32_t goal) {
    std::vector<std::int32_t> way;
    for (std::int32_t cell = goal; cell != -1; cell = from[static_cast<std::size_t>(cell)]) {
        way.push_back(cell);
    }
    std::ranges::reverse(way);
    return way;
}

/// The cheapest way from one cell to another (both included), on eight directions, never
/// cutting a corner that cannot be crossed. The start may be a cell that cannot be crossed
/// (one leaves a building). Empty when there is none.
std::vector<std::int32_t> search(const Map& map, std::int32_t start, std::int32_t goal) {
    const std::int32_t columns = map.layout.columns;
    const std::size_t count = map.cost.size();
    std::vector<float> spent(count, -1.0F);
    std::vector<std::int32_t> from(count, -1);
    std::vector<bool> closed(count, false);
    std::priority_queue<Open, std::vector<Open>, std::greater<>> open;
    const auto cost_at = [&map](std::int32_t cell) {
        return map.cost[static_cast<std::size_t>(cell)];
    };
    const std::int32_t goal_col = goal % columns;
    const std::int32_t goal_row = goal / columns;
    spent[static_cast<std::size_t>(start)] = 0.0F;
    open.push({0.0F, start});
    while (!open.empty()) {
        const Open at = open.top();
        open.pop();
        if (at.cell == goal) {
            break;
        }
        if (closed[static_cast<std::size_t>(at.cell)]) {
            continue;
        }
        closed[static_cast<std::size_t>(at.cell)] = true;
        const float here = spent[static_cast<std::size_t>(at.cell)];
        const float own = at.cell == start ? map.cheapest : cost_at(at.cell);
        for (std::int32_t around = 0; around < 9; around += 1) {
            const std::optional<Neighbour> next =
                neighbour(map, at.cell, around % 3 - 1, around / 3 - 1);
            if (!next) {
                continue;
            }
            const float total = here + next->length * (own + cost_at(next->cell)) / 2.0F;
            float& best = spent[static_cast<std::size_t>(next->cell)];
            if (best >= 0.0F && best <= total) {
                continue;
            }
            best = total;
            from[static_cast<std::size_t>(next->cell)] = at.cell;
            const float left =
                octile(goal_col - next->cell % columns, goal_row - next->cell / columns);
            open.push({total + map.cheapest * left, next->cell});
        }
    }
    if (spent[static_cast<std::size_t>(goal)] < 0.0F) {
        return {};
    }
    return back_from(from, goal);
}

/// Finds the way of a walker from where it stands; false when there is none.
bool find_way(const Map& map, const Walker& walker, const transform2d::Position& position,
              Route& route) {
    const grid2d::Layout& layout = map.layout;
    const std::int32_t from_col = std::clamp(layout.col_at(position.x), 0, layout.columns - 1);
    const std::int32_t from_row = std::clamp(layout.row_at(position.y), 0, layout.rows - 1);
    const auto start = static_cast<std::int32_t>(layout.index(from_col, from_row));
    const std::int32_t goal_col = std::clamp(walker.goal_col, 0, layout.columns - 1);
    const std::int32_t goal_row = std::clamp(walker.goal_row, 0, layout.rows - 1);
    const std::optional<std::int32_t> goal =
        nearest_open(map, goal_col, goal_row, from_col, from_row);
    route = Route{};
    route.grid = walker.grid;
    route.version = map.version;
    if (!goal) {
        return false;
    }
    route.cells = search(map, start, *goal);
    route.next = route.cells.size() > 1 ? 1 : 0;
    return !route.cells.empty();
}

/// Moves a walker along its way by one tick; true once it is at the end.
bool step(const Map& map, Route& route, transform2d::Position& position, float speed,
          transform2d::Rotation* rotation) {
    const grid2d::Layout& layout = map.layout;
    float budget = speed;
    while (route.next < route.cells.size()) {
        const std::int32_t cell = route.cells[route.next];
        const float target_x = layout.x_of(cell % layout.columns);
        const float target_y = layout.y_of(cell / layout.columns);
        const float cost = std::max(map.cost[static_cast<std::size_t>(cell)], map.cheapest);
        const float dx = target_x - position.x;
        const float dy = target_y - position.y;
        const float distance = std::sqrt(dx * dx + dy * dy);
        const float reach = budget / std::max(cost, 0.01F);
        if (rotation != nullptr && distance > 0.0F) {
            rotation->angle = math::atan2(dy, dx) * 180.0F / std::numbers::pi_v<float>;
        }
        if (distance > reach) {
            position.x += dx / distance * reach;
            position.y += dy / distance * reach;
            return false;
        }
        position.x = target_x;
        position.y = target_y;
        budget -= distance * cost;
        route.next += 1;
    }
    return true;
}

/// Whether something else is moving the entity: a Velocity that is not zero.
bool driven(const ecs::World& world, ecs::Entity entity) {
    const auto* velocity = world.get<transform2d::Velocity>(entity);
    return velocity != nullptr && (velocity->x != 0.0F || velocity->y != 0.0F);
}

/// Whether the cell under a point of the plane can be crossed (nothing outside the board can).
bool can_stand(const Map& map, float x, float y) {
    const std::int32_t col = map.layout.col_at(x);
    const std::int32_t row = map.layout.row_at(y);
    return map.layout.contains(col, row) && map.cost[map.layout.index(col, row)] > 0.0F;
}

} // namespace

void keep_state(app::App& app) {
    app.keep_state<Ways>();
}

void walk(ecs::World& world) {
    Ways& ways = ways_of(world);
    const auto* time = world.resource<app::Time>();
    const float tick = time != nullptr ? time->fixed_delta : 1.0F / 60.0F;
    const std::uint64_t now = time != nullptr ? time->tick : 0U;
    std::map<std::uint64_t, Route> kept;
    world.each<Walker, transform2d::Position>(
        [&](ecs::Entity entity, Walker& walker, transform2d::Position& position) {
            const std::uint64_t link = entity.to_link();
            auto found = ways.routes.find(link);
            const bool has_route = found != ways.routes.end() && found->second.grid == walker.grid;
            if (!walker.go && walker.state != on_way) {
                return;
            }
            // Driven by hand (or pushed): the way is given up.
            if (!walker.go && driven(world, entity)) {
                walker.state = at_rest;
                walker.steps = 0U;
                return;
            }
            Map* map = map_of(world, ways, walker.grid, now);
            if (map == nullptr) {
                walker.state = no_way;
                walker.go = false;
                return;
            }
            Route route = has_route ? found->second : Route{};
            if (walker.go || !has_route || route.version != map->version) {
                walker.go = false;
                if (!find_way(*map, walker, position, route)) {
                    walker.state = no_way;
                    walker.steps = 0U;
                    return;
                }
                walker.state = on_way;
            }
            if (!world.has<transform2d::Disabled>(entity) &&
                step(*map, route, position, walker.speed * tick,
                     world.get<transform2d::Rotation>(entity))) {
                walker.state = arrived;
            }
            walker.steps = static_cast<std::uint32_t>(route.cells.size() - route.next);
            if (walker.state == on_way) {
                kept[link] = std::move(route);
            }
        });
    ways.routes = std::move(kept);
}

void fence(ecs::World& world) {
    Ways& ways = ways_of(world);
    const auto* time = world.resource<app::Time>();
    const std::uint64_t now = time != nullptr ? time->tick : 0U;
    world.each<const Walker, transform2d::Position>(
        [&](ecs::Entity entity, const Walker& walker, transform2d::Position& position) {
            if (!world.has<transform2d::Velocity>(entity) || walker.state == on_way) {
                return;
            }
            const Map* map = map_of(world, ways, walker.grid, now);
            if (map == nullptr) {
                return;
            }
            const std::uint64_t link = entity.to_link();
            if (can_stand(*map, position.x, position.y)) {
                ways.stood[link] = position;
                return;
            }
            const auto last = ways.stood.find(link);
            if (last == ways.stood.end()) {
                return; // it was never on a cell that can be crossed: it is left free
            }
            // Slide along the edge when one of the two directions stays open.
            if (can_stand(*map, position.x, last->second.y)) {
                position.y = last->second.y;
            } else if (can_stand(*map, last->second.x, position.y)) {
                position.x = last->second.x;
            } else {
                position = last->second;
            }
            last->second = position;
        });
}

} // namespace ge::mod::nav2d
