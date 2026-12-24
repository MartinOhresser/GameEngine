// Solid things made of cells that fall as real ones do: sequential impulses at the cells of their
// edge against the ground, the other bodies and solid boxes.

#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/core/state.hpp"
#include "ge/mod/cellbody2d/cellbody2d.gen.hpp"
#include "ge/mod/cellbody2d/cells.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/rigid2d/rigid2d.gen.hpp"
#include "ge/mod/terrain2d/cells.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform2d/world_speed.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <map>
#include <numbers>
#include <tuple>
#include <utility>
#include <vector>

namespace ge::mod::rigid2d {

namespace {

constexpr float degrees = 180.0F / std::numbers::pi_v<float>;
constexpr int iterations = 10;
constexpr std::size_t most_points = 512;
constexpr int rim_block = 2;      ///< One point of its edge in each square this many cells a side.
constexpr float slop = 1.0F;      ///< Units of overlap let be (no jitter at rest).
constexpr float push_back = 0.3F; ///< Share of an overlap undone each tick (moved, not sped).
constexpr float bounce_from = 220.0F; ///< Slower hits than this do not bounce.
constexpr float rub = 3.0F;           ///< Share of its speed a second it loses where it lies.
constexpr float roll_rub = 4.0F;      ///< ... and of its spin (it does not roll on for ever).
constexpr std::uint32_t rest_after = 30U;
constexpr float still_speed = 30.0F;  ///< Units a second.
constexpr float still_spin = 0.3F;    ///< Radians a second.
constexpr float rock_stop = 0.35F;    ///< Turning back slower than this on the ground, it stops.
constexpr float wake_impulse = 40.0F; ///< Speed (units a second) a hit gives that wakes it.
constexpr float most_move = 4.0F;     ///< Units a point may go in one step (not through a limb).
constexpr int most_steps = 8;         ///< Steps a tick at most.

float cross(float ax, float ay, float bx, float by) {
    return (ax * by) - (ay * bx);
}

/// What a body's cells weigh and where: its mass, how hard it is to turn, the middle of its
/// weight (in its frame), the cells of its edge (in its frame), its dense cells' segment.
struct Mass {
    std::uint32_t changed = 0;
    float mass = 0.0F;
    float inertia = 0.0F;
    float cx = 0.0F;
    float cy = 0.0F;
    std::vector<std::pair<float, float>> rim;
    /// The edge of its light cells, when its rim is that of its wood: they touch the ground only.
    std::vector<std::pair<float, float>> soft;
    bool has_wood = false;
    float x0 = 0.0F; ///< Its dense cells as a segment, in its frame.
    float y0 = 0.0F;
    float x1 = 0.0F;
    float y1 = 0.0F;
    float thickness = 0.0F;
    float length = 0.0F;
};

/// The edge of the wood of a body that does not move (it holds), as its cells were.
struct Held {
    std::uint32_t changed = 0;
    std::vector<std::pair<float, float>> rim;
};

/// The masses of the rigid bodies, by the link of their entity, and the edges of the bodies that
/// hold. Derived from their cells.
struct Masses {
    static constexpr AfterLoad after_load = AfterLoad::Remade;

    std::map<std::uint64_t, Mass> of;
    std::map<std::uint64_t, Held> held;
    void hash(Hasher& /*hasher*/) const noexcept {}
};

/// A cell of its edge: one of its sides on nothing (or, with wood_only, on no dense cell).
bool edge_cell(const cellbody2d::Grid& grid, int column, int row, bool wood_only) {
    const auto empty = [&grid, wood_only](int c, int r) {
        if (c < 0 || r < 0 || c >= grid.columns || r >= grid.rows) {
            return true;
        }
        const cellbody2d::Cell cell = grid.at(c, r);
        return cell == cellbody2d::Cell::Empty || (wood_only && cell != cellbody2d::Cell::Dense);
    };
    return empty(column - 1, row) || empty(column + 1, row) || empty(column, row - 1) ||
           empty(column, row + 1);
}

/// Its dense cells as a segment along their longest way, as thick as they are across it.
void wood_of(Mass& mass, const std::vector<std::pair<float, float>>& wood) {
    mass.has_wood = wood.size() >= 2U;
    if (!mass.has_wood) {
        return;
    }
    float mx = 0.0F;
    float my = 0.0F;
    for (const auto& [x, y] : wood) {
        mx += x;
        my += y;
    }
    const auto count = static_cast<float>(wood.size());
    mx /= count;
    my /= count;
    float xx = 0.0F;
    float xy = 0.0F;
    float yy = 0.0F;
    for (const auto& [x, y] : wood) {
        xx += (x - mx) * (x - mx);
        xy += (x - mx) * (y - my);
        yy += (y - my) * (y - my);
    }
    const float angle = 0.5F * math::atan2(2.0F * xy, xx - yy);
    const float ux = math::cos(angle);
    const float uy = math::sin(angle);
    float low = 0.0F;
    float high = 0.0F;
    float across = 0.0F;
    for (const auto& [x, y] : wood) {
        const float along = ((x - mx) * ux) + ((y - my) * uy);
        low = std::min(low, along);
        high = std::max(high, along);
        const float side = (-(x - mx) * uy) + ((y - my) * ux);
        across += side * side;
    }
    mass.thickness = std::max(2.0F * std::sqrt(across / count) * 1.6F, 4.0F);
    const float end = mass.thickness * 0.5F;
    mass.x0 = mx + (ux * std::min(low + end, 0.0F));
    mass.y0 = my + (uy * std::min(low + end, 0.0F));
    mass.x1 = mx + (ux * std::max(high - end, 0.0F));
    mass.y1 = my + (uy * std::max(high - end, 0.0F));
    mass.length = high - low;
}

/// The points of a body's cells its collisions use: one point of its edge, and of its wood's, in
/// each block of cells (points close enough that a thin limb does not pass between them), and all
/// of its wood.
struct Points {
    explicit Points(const cellbody2d::Grid& grid)
        : blocks_across((grid.columns / rim_block) + 1),
          taken(static_cast<std::size_t>(blocks_across) *
                    static_cast<std::size_t>((grid.rows / rim_block) + 1) * 2U,
                0) {}

    /// Whether (column, row) is the first of its block for this kind of point (0 edge, 1 wood).
    bool first_in_block(int column, int row, std::size_t which) {
        const std::size_t block =
            (cellbody2d::place(column / rim_block, row / rim_block, blocks_across) * 2U) + which;
        const bool first = taken[block] == 0;
        taken[block] = 1;
        return first;
    }

    /// Notes the cell at (column, row), its middle at (x, y).
    void add(const cellbody2d::Grid& grid, int column, int row, float x, float y) {
        const bool dense = grid.at(column, row) == cellbody2d::Cell::Dense;
        if (edge_cell(grid, column, row, false) && first_in_block(column, row, 0U)) {
            edge.emplace_back(x, y);
            if (!dense) {
                light_edge.emplace_back(x, y);
            }
        }
        if (dense) {
            wood.emplace_back(x, y);
            if (edge_cell(grid, column, row, true) && first_in_block(column, row, 1U)) {
                wood_edge.emplace_back(x, y);
            }
        }
    }

    int blocks_across;
    std::vector<char> taken;
    std::vector<std::pair<float, float>> edge;
    std::vector<std::pair<float, float>> wood;
    std::vector<std::pair<float, float>> wood_edge;
    std::vector<std::pair<float, float>> light_edge;
};

Mass mass_of(const cellbody2d::Grid& grid, const cellbody2d::Body& body) {
    Mass mass;
    mass.changed = grid.changed;
    const float area = grid.cell * grid.cell;
    Points kept(grid);
    float second = 0.0F;
    for (int row = 0; row < grid.rows; row += 1) {
        const float y = grid.top + ((static_cast<float>(row) + 0.5F) * grid.cell);
        for (int column = 0; column < grid.columns; column += 1) {
            const cellbody2d::Cell cell = grid.at(column, row);
            if (cell == cellbody2d::Cell::Empty) {
                continue;
            }
            const float x = grid.left + ((static_cast<float>(column) + 0.5F) * grid.cell);
            const float m =
                area *
                std::max(cell == cellbody2d::Cell::Dense ? body.weight : body.light_weight, 1e-4F);
            mass.mass += m;
            mass.cx += m * x;
            mass.cy += m * y;
            second += m * ((x * x) + (y * y) + (area / 6.0F));
            kept.add(grid, column, row, x, y);
        }
    }
    if (mass.mass <= 0.0F) {
        return mass;
    }
    mass.cx /= mass.mass;
    mass.cy /= mass.mass;
    mass.inertia =
        std::max(second - (mass.mass * ((mass.cx * mass.cx) + (mass.cy * mass.cy))), mass.mass);
    // At most most_points of its edge, evenly: the edge of its wood when it has some (its leaves
    // give: they go into what they meet).
    const auto evenly = [](const std::vector<std::pair<float, float>>& points,
                           std::vector<std::pair<float, float>>& into) {
        const std::size_t stride =
            std::max<std::size_t>((points.size() + most_points - 1U) / most_points, 1U);
        for (std::size_t index = 0; index < points.size(); index += stride) {
            into.push_back(points[index]);
        }
    };
    if (kept.wood_edge.size() >= 2U) {
        evenly(kept.wood_edge, mass.rim);
        evenly(kept.light_edge, mass.soft);
    } else {
        evenly(kept.edge, mass.rim);
    }
    wood_of(mass, kept.wood);
    return mass;
}

/// The edge of a body's wood, a point in each block of cells (in its frame).
std::vector<std::pair<float, float>> wood_rim(const cellbody2d::Grid& grid) {
    std::vector<std::pair<float, float>> rim;
    const int blocks_across = (grid.columns / rim_block) + 1;
    std::vector<char> taken(static_cast<std::size_t>(blocks_across) *
                                static_cast<std::size_t>((grid.rows / rim_block) + 1),
                            0);
    for (int row = 0; row < grid.rows; row += 1) {
        for (int column = 0; column < grid.columns; column += 1) {
            if (grid.at(column, row) != cellbody2d::Cell::Dense ||
                !edge_cell(grid, column, row, true)) {
                continue;
            }
            const std::size_t block =
                cellbody2d::place(column / rim_block, row / rim_block, blocks_across);
            if (taken[block] != 0) {
                continue;
            }
            taken[block] = 1;
            rim.emplace_back(grid.left + ((static_cast<float>(column) + 0.5F) * grid.cell),
                             grid.top + ((static_cast<float>(row) + 0.5F) * grid.cell));
        }
    }
    return rim;
}

/// The edge of the wood of a body that holds, made again when its cells change.
const std::vector<std::pair<float, float>>& held_rim(Masses& masses, std::uint64_t link,
                                                     const cellbody2d::Grid& grid) {
    Held& held = masses.held[link];
    if (held.changed != grid.changed || held.rim.empty()) {
        held.rim = wood_rim(grid);
        held.changed = grid.changed;
    }
    return held.rim;
}

/// Where a body is: its Position, its turn, the middle of its weight in the world.
struct Pose {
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

/// A body this tick: its entity, its state and what it weighs.
struct Mover {
    ecs::Entity entity;
    Rigid* rigid = nullptr;
    transform2d::Position* position = nullptr;
    transform2d::Velocity* velocity = nullptr;
    transform2d::Rotation* rotation = nullptr;
    const Mass* mass = nullptr;
    const cellbody2d::Grid* grid = nullptr;
    Pose pose;
    float mx = 0.0F; ///< The middle of its weight, in the world.
    float my = 0.0F;
    float w = 0.0F;  ///< Its spin, radians a second.
    float w0 = 0.0F; ///< ... as this step began.
    float px = 0.0F; ///< How it is moved out of what it is in this tick (units a second).
    float py = 0.0F;
    float pw = 0.0F;
    bool hit = false;
    int ground_points = 0;
    float ux = 1.0F; ///< Its long way, in the world.
    float uy = 0.0F;
    float ground_low = 1e30F; ///< Where it touches the ground, across its long way.
    float ground_high = -1e30F;
    float hardest = 0.0F; ///< The fastest it went into the ground this tick.
    bool wake = false;    ///< Hit hard at rest: it wakes after this step (with its own contacts).
};

/// Something a body's cells may be in: another body's cells, or a box.
struct Solid {
    const cellbody2d::Grid* grid = nullptr;
    Pose pose;
    int mover = -1; ///< The body it is, if it moves (an index of the movers).
    float left = 0.0F;
    float top = 0.0F;
    float right = 0.0F;
    float bottom = 0.0F;
    bool box = false;
    std::uint32_t layers = 0xFFFFFFFFU;
    std::uint64_t link = 0; ///< Its entity's, for a body.
    std::uint64_t kin = 0;  ///< The body it was cut from (or its own), for a body.
};

/// A point of a body in something: where, which way is out, how deep.
struct Contact {
    int a = 0;
    int b = -1;
    float x = 0.0F;
    float y = 0.0F;
    float nx = 0.0F;
    float ny = -1.0F;
    float depth = 0.0F;
    float normal = 0.0F; ///< The impulses given so far, along and across it.
    float tangent = 0.0F;
    float out = 0.0F; ///< ... and to move it out.
    float bounce_to = 0.0F;
    bool ground = false;
};

/// Which way is out of a solid at a point, and how deep in it is (inside: solid(x, y)).
template <typename Inside>
bool way_out(const Inside& solid, float x, float y, float step, float& nx, float& ny,
             float& depth) {
    if (!solid(x, y)) {
        return false;
    }
    const float s = step * 2.0F;
    nx = (solid(x - s, y) ? 1.0F : 0.0F) - (solid(x + s, y) ? 1.0F : 0.0F);
    ny = (solid(x, y - s) ? 1.0F : 0.0F) - (solid(x, y + s) ? 1.0F : 0.0F);
    const float length = std::sqrt((nx * nx) + (ny * ny));
    if (length < 1e-4F) {
        nx = 0.0F;
        ny = -1.0F;
    } else {
        nx /= length;
        ny /= length;
    }
    // (Out along it by steps, then the last step halved a few times.)
    depth = 0.0F;
    for (int k = 1; k <= 24 && solid(x + (nx * depth), y + (ny * depth)); k += 1) {
        depth = static_cast<float>(k) * step;
    }
    float half = step * 0.5F;
    for (int k = 0; k < 4 && depth > 0.0F; k += 1) {
        depth += solid(x + (nx * (depth - half)), y + (ny * (depth - half))) ? 0.0F : -half;
        half *= 0.5F;
    }
    return true;
}

bool in_cells(const Solid& solid, float x, float y) {
    if (x < solid.left || x > solid.right || y < solid.top || y > solid.bottom) {
        return false;
    }
    if (solid.box) {
        return true;
    }
    const auto [lx, ly] = solid.pose.to_local(x, y);
    const cellbody2d::Grid& grid = *solid.grid;
    const auto column = static_cast<int>(std::floor((lx - grid.left) / grid.cell));
    const auto row = static_cast<int>(std::floor((ly - grid.top) / grid.cell));
    // (Only wood is hard: what falls goes through leaves.)
    return column >= 0 && row >= 0 && column < grid.columns && row < grid.rows &&
           grid.at(column, row) == cellbody2d::Cell::Dense;
}

/// Its box in the world.
void bound(Solid& solid) {
    const cellbody2d::Grid& grid = *solid.grid;
    solid.left = solid.right = solid.pose.x;
    solid.top = solid.bottom = solid.pose.y;
    for (const float lx : {grid.left, grid.left + (static_cast<float>(grid.columns) * grid.cell)}) {
        for (const float ly : {grid.top, grid.top + (static_cast<float>(grid.rows) * grid.cell)}) {
            const auto [x, y] = solid.pose.to_world(lx, ly);
            solid.left = std::min(solid.left, x);
            solid.right = std::max(solid.right, x);
            solid.top = std::min(solid.top, y);
            solid.bottom = std::max(solid.bottom, y);
        }
    }
}

Pose pose_of(const ecs::World& world, ecs::Entity entity, const transform2d::Position& at) {
    const auto* turn = world.get<transform2d::Rotation>(entity);
    const float angle = turn == nullptr ? 0.0F : turn->angle / degrees;
    return {at.x, at.y, math::cos(angle), math::sin(angle)};
}

/// The solids of the world (other than the ground): the cells of every body, solid boxes.
std::vector<Solid> solids_of(ecs::World& world, const std::vector<Mover>& movers) {
    std::vector<Solid> solids;
    std::map<std::uint64_t, int> moving;
    for (std::size_t index = 0; index < movers.size(); index += 1U) {
        moving[movers[index].entity.to_link()] = static_cast<int>(index);
    }
    for (const auto& [link, grid] : cellbody2d::grids(world).of) {
        const ecs::Entity entity = ecs::Entity::from_link(link);
        const auto* at = world.get<transform2d::Position>(entity);
        if (at == nullptr) {
            continue;
        }
        Solid solid;
        solid.grid = &grid;
        solid.link = link;
        solid.kin = grid.kin != 0U ? grid.kin : link;
        solid.pose = pose_of(world, entity, *at);
        const auto found = moving.find(link);
        solid.mover = found == moving.end() ? -1 : found->second;
        const auto* body = world.get<cellbody2d::Body>(entity);
        solid.layers = body == nullptr ? 0U : body->layers;
        bound(solid);
        solids.push_back(solid);
    }
    world.each<const collision2d::Collider, const transform2d::Position>(
        [&](ecs::Entity, const collision2d::Collider& collider, const transform2d::Position& at) {
            if (!collider.solid || collider.width <= 0.0F || collider.height <= 0.0F) {
                return;
            }
            Solid solid;
            solid.box = true;
            solid.layers = collider.layer;
            solid.left = at.x - (collider.width * 0.5F);
            solid.right = at.x + (collider.width * 0.5F);
            solid.top = at.y - (collider.height * 0.5F);
            solid.bottom = at.y + (collider.height * 0.5F);
            solid.grid = nullptr;
            solids.push_back(solid);
        });
    return solids;
}

/// A box in the world.
struct Box {
    float left = 1e30F;
    float top = 1e30F;
    float right = -1e30F;
    float bottom = -1e30F;
};

/// The contacts of the edge of what holds or rests (it looks for nothing itself) in a body that
/// moves into it: a thin limb a body's few edge points would pass either side of.
void touch_back(Masses& masses, const std::vector<Mover>& movers, int index, const Solid& self,
                const std::vector<const Solid*>& near, const Box& box,
                std::vector<Contact>& contacts) {
    const auto inside = [&self](float px, float py) { return in_cells(self, px, py); };
    for (const Solid* solid : near) {
        if (solid->box ||
            (solid->mover >= 0 && !movers[static_cast<std::size_t>(solid->mover)].rigid->asleep)) {
            continue;
        }
        const auto& rim = solid->mover >= 0
                              ? movers[static_cast<std::size_t>(solid->mover)].mass->rim
                              : held_rim(masses, solid->link, *solid->grid);
        for (const auto& [lx, ly] : rim) {
            const auto [x, y] = solid->pose.to_world(lx, ly);
            if (x < box.left || x > box.right || y < box.top || y > box.bottom) {
                continue;
            }
            Contact contact;
            contact.a = index;
            contact.b = solid->mover;
            contact.x = x;
            contact.y = y;
            if (!inside(x, y)) {
                continue;
            }
            // Out the way its edge faces there; as deep as the body reaches past the point, back.
            const auto theirs = [solid](float px, float py) { return in_cells(*solid, px, py); };
            float own_depth = 0.0F;
            if (!way_out(theirs, x, y, solid->grid->cell * 0.5F, contact.nx, contact.ny,
                         own_depth)) {
                continue;
            }
            const float step = self.grid->cell * 0.5F;
            for (int k = 1; k <= 24 && inside(x - (contact.nx * contact.depth),
                                              y - (contact.ny * contact.depth));
                 k += 1) {
                contact.depth = static_cast<float>(k) * step;
            }
            contacts.push_back(contact);
        }
    }
}

/// The contacts of a body's edge with the ground and the solids, and of theirs in it.
/// The box around a body's rim, in the world.
Box rim_box(const Mover& mover) {
    Box box;
    for (const auto& [lx, ly] : mover.mass->rim) {
        const auto [x, y] = mover.pose.to_world(lx, ly);
        box.left = std::min(box.left, x);
        box.right = std::max(box.right, x);
        box.top = std::min(box.top, y);
        box.bottom = std::max(box.bottom, y);
    }
    return box;
}

/// What a body goes through: what was cut from the same body as it, if it goes through its kin
/// (0: nothing).
std::uint64_t kin_of(const Mover& mover) {
    if (!mover.rigid->through_kin) {
        return 0U;
    }
    return mover.grid->kin != 0U ? mover.grid->kin : mover.entity.to_link();
}

/// Whether the contact's point is in a ground of the mask's layers: then its way out.
bool in_ground(const terrain2d::Cells* cells, std::uint32_t mask, Contact& contact) {
    if (cells == nullptr) {
        return false;
    }
    for (const auto& entry : cells->grids) {
        const terrain2d::Grid& grid = entry.second;
        if ((grid.layer & mask) == 0U) {
            continue;
        }
        const auto inside = [&grid](float px, float py) {
            return grid.blocks(px - 0.25F, py - 0.25F, px + 0.25F, py + 0.25F);
        };
        if (way_out(inside, contact.x, contact.y, std::max(grid.cell * 0.25F, 1.0F), contact.nx,
                    contact.ny, contact.depth)) {
            contact.ground = true;
            return true;
        }
    }
    return false;
}

/// Whether the contact's point is in one of the solids near: then its way out, and which.
bool in_solid(const std::vector<const Solid*>& near, Contact& contact) {
    for (const Solid* solid : near) {
        const auto inside = [solid](float px, float py) { return in_cells(*solid, px, py); };
        const float step = solid->box ? 1.0F : solid->grid->cell * 0.5F;
        if (way_out(inside, contact.x, contact.y, step, contact.nx, contact.ny, contact.depth)) {
            contact.b = solid->mover;
            return true;
        }
    }
    return false;
}

void touch(ecs::World& world, Masses& masses, std::vector<Mover>& movers, int index,
           const std::vector<Solid>& solids, std::vector<Contact>& contacts) {
    const Mover& mover = movers[static_cast<std::size_t>(index)];
    const auto* cells = world.resource<terrain2d::Cells>();
    const std::uint32_t mask = mover.rigid->mask;
    // Only the solids its box meets.
    const Box box = rim_box(mover);
    const std::uint64_t kin = kin_of(mover);
    std::vector<const Solid*> near;
    const Solid* self = nullptr;
    for (const Solid& solid : solids) {
        if (solid.mover == index) {
            self = &solid;
        } else if ((solid.layers & mask) != 0U && (kin == 0U || solid.kin != kin) &&
                   solid.left <= box.right && solid.right >= box.left && solid.top <= box.bottom &&
                   solid.bottom >= box.top) {
            near.push_back(&solid);
        }
    }
    for (const auto& [lx, ly] : mover.mass->rim) {
        const auto [x, y] = mover.pose.to_world(lx, ly);
        Contact contact;
        contact.a = index;
        contact.x = x;
        contact.y = y;
        if (in_ground(cells, mask, contact) || in_solid(near, contact)) {
            contacts.push_back(contact);
        }
    }
    // Its leaves and twigs give, but do not go into the ground (with light_ground).
    for (std::size_t k = 0;
         mover.rigid->light_ground && cells != nullptr && k < mover.mass->soft.size(); k += 1U) {
        const auto [x, y] =
            mover.pose.to_world(mover.mass->soft[k].first, mover.mass->soft[k].second);
        Contact contact;
        contact.a = index;
        contact.x = x;
        contact.y = y;
        if (in_ground(cells, mask, contact)) {
            contacts.push_back(contact);
        }
    }
    if (self != nullptr) {
        touch_back(masses, movers, index, *self, near, box, contacts);
    }
}

/// The speed of a body's point (x, y) in the world.
std::pair<float, float> speed_at(const Mover& mover, float x, float y) {
    return {mover.velocity->x - (mover.w * (y - mover.my)),
            mover.velocity->y + (mover.w * (x - mover.mx))};
}

void push(Mover& mover, float px, float py, float x, float y) {
    if (mover.rigid->asleep || mover.rigid->planted) {
        return;
    }
    mover.velocity->x += px / mover.mass->mass;
    mover.velocity->y += py / mover.mass->mass;
    mover.w += cross(x - mover.mx, y - mover.my, px, py) / mover.mass->inertia;
}

float give(const Mover& mover, float x, float y, float nx, float ny) {
    if (mover.rigid->asleep || mover.rigid->planted) {
        return 0.0F;
    }
    const float r = cross(x - mover.mx, y - mover.my, nx, ny);
    return (1.0F / mover.mass->mass) + ((r * r) / mover.mass->inertia);
}

/// One pass over a contact to move it out of what it is in: a speed of its own, that moves it this
/// tick and is then forgotten (it gives no bounce).
void pull_out(std::vector<Mover>& movers, Contact& contact, float bias_per_tick) {
    Mover& a = movers[static_cast<std::size_t>(contact.a)];
    Mover* b = contact.b >= 0 ? &movers[static_cast<std::size_t>(contact.b)] : nullptr;
    const auto pseudo_at = [](const Mover& m, float x, float y) {
        return std::pair<float, float>{m.px - (m.pw * (y - m.my)), m.py + (m.pw * (x - m.mx))};
    };
    auto [vx, vy] = pseudo_at(a, contact.x, contact.y);
    if (b != nullptr) {
        const auto [bx, by] = pseudo_at(*b, contact.x, contact.y);
        vx -= bx;
        vy -= by;
    }
    const float k = give(a, contact.x, contact.y, contact.nx, contact.ny) +
                    (b != nullptr ? give(*b, contact.x, contact.y, contact.nx, contact.ny) : 0.0F);
    if (k <= 0.0F) {
        return;
    }
    const float wanted = push_back * bias_per_tick * std::max(contact.depth - slop, 0.0F);
    const float into = (vx * contact.nx) + (vy * contact.ny);
    const float before = contact.out;
    contact.out = std::max(before + ((wanted - into) / k), 0.0F);
    const float j = contact.out - before;
    const auto shove = [&contact](Mover& m, float sign, float jj) {
        if (m.rigid->asleep || m.rigid->planted) {
            return;
        }
        m.px += sign * contact.nx * jj / m.mass->mass;
        m.py += sign * contact.ny * jj / m.mass->mass;
        m.pw += sign * cross(contact.x - m.mx, contact.y - m.my, contact.nx * jj, contact.ny * jj) /
                m.mass->inertia;
    };
    shove(a, 1.0F, j);
    if (b != nullptr) {
        shove(*b, -1.0F, j);
    }
}

/// One pass of impulses over a contact: it no longer goes in, and rubs.
void solve(std::vector<Mover>& movers, Contact& contact) {
    Mover& a = movers[static_cast<std::size_t>(contact.a)];
    Mover* b = contact.b >= 0 ? &movers[static_cast<std::size_t>(contact.b)] : nullptr;
    auto [vx, vy] = speed_at(a, contact.x, contact.y);
    if (b != nullptr) {
        const auto [bx, by] = speed_at(*b, contact.x, contact.y);
        vx -= bx;
        vy -= by;
    }
    const float k = give(a, contact.x, contact.y, contact.nx, contact.ny) +
                    (b != nullptr ? give(*b, contact.x, contact.y, contact.nx, contact.ny) : 0.0F);
    if (k <= 0.0F) {
        return;
    }
    const float into = (vx * contact.nx) + (vy * contact.ny);
    const float wanted = contact.bounce_to;
    const float before = contact.normal;
    contact.normal = std::max(before + ((wanted - into) / k), 0.0F);
    const float jn = contact.normal - before;
    // Rubbing, across the contact, up to friction times what holds it.
    const float tx = -contact.ny;
    const float ty = contact.nx;
    const float kt = give(a, contact.x, contact.y, tx, ty) +
                     (b != nullptr ? give(*b, contact.x, contact.y, tx, ty) : 0.0F);
    const float slide = (vx * tx) + (vy * ty);
    const float limit = a.rigid->friction * contact.normal;
    const float old = contact.tangent;
    contact.tangent = std::clamp(old - (slide / std::max(kt, 1e-9F)), -limit, limit);
    const float jt = contact.tangent - old;
    const float px = (contact.nx * jn) + (tx * jt);
    const float py = (contact.ny * jn) + (ty * jt);
    push(a, px, py, contact.x, contact.y);
    if (b != nullptr) {
        push(*b, -px, -py, contact.x, contact.y);
        // (At rest it holds like the ground until this step ends: woken now, it would be
        // pushed with nothing under it, its own contacts not looked for.)
        if (b->rigid->asleep && !b->rigid->planted &&
            std::abs(jn) / std::max(b->mass->mass, 1e-6F) > wake_impulse) {
            b->wake = true;
        }
    }
}

/// Hit hard enough, end first, it stays planted in the ground.
void plant(Mover& mover, float dt) {
    Rigid& rigid = *mover.rigid;
    // (A narrow end: where it touches is no wider than it is thick.)
    const float span = mover.ground_high - mover.ground_low;
    if (rigid.plant_speed <= 0.0F || rigid.planted || mover.ground_points == 0 ||
        span > std::max(mover.mass->thickness, 2.0F * mover.grid->cell) ||
        mover.hardest < rigid.plant_speed || mover.mass->length < 3.0F * mover.mass->thickness) {
        return;
    }
    const float speed = std::sqrt((mover.velocity->x * mover.velocity->x) +
                                  (mover.velocity->y * mover.velocity->y));
    if (speed > 0.0F) {
        mover.position->x += mover.velocity->x / speed * rigid.plant_depth;
        mover.position->y += mover.velocity->y / speed * rigid.plant_depth;
    }
    rigid.planted = true;
    rigid.asleep = true;
    mover.velocity->x = 0.0F;
    mover.velocity->y = 0.0F;
    mover.w = 0.0F;
    static_cast<void>(dt);
}

/// Still on something for a while, it rests.
void rest(Mover& mover) {
    Rigid& rigid = *mover.rigid;
    const float speed2 =
        (mover.velocity->x * mover.velocity->x) + (mover.velocity->y * mover.velocity->y);
    if (mover.hit && speed2 < still_speed * still_speed && std::abs(mover.w) < still_spin) {
        rigid.still += 1U;
    } else {
        rigid.still = 0U;
    }
    if (rigid.still >= rest_after) {
        rigid.asleep = true;
        mover.velocity->x = 0.0F;
        mover.velocity->y = 0.0F;
        mover.w = 0.0F;
    }
}

/// Moves it by its speed and spin about the middle of its weight (and out of what it is in); its
/// Position follows. Where it lies on the ground, it rubs: it slows, and stops rolling.
void move(Mover& mover, float dt) {
    if (mover.ground_points >= 2) {
        const float slow = std::max(1.0F - (rub * dt), 0.0F);
        mover.velocity->x *= slow;
        mover.velocity->y *= slow;
    }
    // (On one point too: a round thing does not rock on it like a pendulum, nor shiver.)
    if (mover.ground_points >= 1) {
        mover.w *= std::max(1.0F - (roll_rub * dt), 0.0F);
        if (mover.w * mover.w0 < 0.0F && std::abs(mover.w) < rock_stop) {
            mover.w = 0.0F;
        }
    }
    const float angle = math::atan2(mover.pose.sin, mover.pose.cos) + ((mover.w + mover.pw) * dt);
    mover.mx += (mover.velocity->x + mover.px) * dt;
    mover.my += (mover.velocity->y + mover.py) * dt;
    const float c = math::cos(angle);
    const float s = math::sin(angle);
    mover.position->x = mover.mx - ((mover.mass->cx * c) - (mover.mass->cy * s));
    mover.position->y = mover.my - ((mover.mass->cx * s) + (mover.mass->cy * c));
    mover.rotation->angle = angle * degrees;
    mover.pose = {mover.position->x, mover.position->y, c, s};
}

/// Its shape lies along its dense cells.
void lay_shape(ecs::World& world, const Mover& mover) {
    auto* shape = world.get<collision2d::Shape>(mover.entity);
    if (shape == nullptr) {
        return;
    }
    shape->on = mover.mass->has_wood;
    shape->round = false;
    shape->thickness = mover.rigid->thickest > 0.0F
                           ? std::min(mover.mass->thickness, mover.rigid->thickest)
                           : mover.mass->thickness;
    const auto [x0, y0] = mover.pose.to_world(mover.mass->x0, mover.mass->y0);
    const auto [x1, y1] = mover.pose.to_world(mover.mass->x1, mover.mass->y1);
    shape->start_x = x0 - mover.position->x;
    shape->start_y = y0 - mover.position->y;
    shape->end_x = x1;
    shape->end_y = y1;
}

Masses& masses_of(ecs::World& world) {
    if (auto* masses = world.resource<Masses>(); masses != nullptr) {
        return *masses;
    }
    return world.insert_resource(Masses{});
}

/// Coming with a sideways speed, it turns about its lowest point (a felled trunk tips over).
void tip(Mover& mover) {
    float low = mover.my;
    for (const auto& [lx, ly] : mover.mass->rim) {
        low = std::max(low, mover.pose.to_world(lx, ly).second);
    }
    // (Its foot held, its sideways speed turns about it as much as its weight lets it: much for a
    // tall thing, little for one lying.)
    const float height = low - mover.my;
    if (height > 1.0F) {
        const float gyration = mover.mass->inertia / mover.mass->mass;
        mover.w = mover.velocity->x * height / ((height * height) + gyration);
        mover.velocity->x = mover.w * height;
        mover.rigid->spin = mover.w * degrees;
    }
}

/// The rigid bodies this tick, their mass made again where their cells changed (and woken).
std::vector<Mover> movers_of(ecs::World& world, Masses& masses, bool first) {
    const auto& grids = cellbody2d::grids(world).of;
    std::vector<Mover> movers;
    world.each<Rigid, const cellbody2d::Body, transform2d::Position, transform2d::Velocity,
               transform2d::Rotation>([&](ecs::Entity entity, Rigid& rigid,
                                          const cellbody2d::Body& body, transform2d::Position& at,
                                          transform2d::Velocity& velocity,
                                          transform2d::Rotation& rotation) {
        const auto grid = grids.find(entity.to_link());
        if (grid == grids.end()) {
            return;
        }
        Mass& mass = masses.of[entity.to_link()];
        if (mass.changed != grid->second.changed || mass.mass <= 0.0F) {
            mass = mass_of(grid->second, body);
        }
        // (What it did with its cells is told by the Rigid: the masses are made again for a game
        // taken up where it was, which must not wake what rests nor tip it over once more.)
        const bool fresh = rigid.weighed == 0U;
        if (rigid.weighed != grid->second.changed) {
            rigid.weighed = grid->second.changed;
            rigid.asleep = false;
            rigid.planted = false;
            rigid.still = 0U;
        }
        if (mass.mass <= 0.0F) {
            return;
        }
        rigid.mass = mass.mass;
        Mover mover;
        mover.entity = entity;
        mover.rigid = &rigid;
        mover.position = &at;
        mover.velocity = &velocity;
        mover.rotation = &rotation;
        mover.mass = &mass;
        mover.grid = &grid->second;
        const float angle = rotation.angle / degrees;
        mover.pose = {at.x, at.y, math::cos(angle), math::sin(angle)};
        std::tie(mover.mx, mover.my) = mover.pose.to_world(mass.cx, mass.cy);
        mover.w = rigid.spin / degrees;
        mover.w0 = mover.w;
        if (first) {
            rigid.impact = 0.0F;
        }
        if (fresh && rigid.tip) {
            tip(mover);
        }
        const float lx = mass.x1 - mass.x0;
        const float ly = mass.y1 - mass.y0;
        const float length = std::sqrt((lx * lx) + (ly * ly));
        if (length > 0.0F) {
            mover.ux = ((lx * mover.pose.cos) - (ly * mover.pose.sin)) / length;
            mover.uy = ((lx * mover.pose.sin) + (ly * mover.pose.cos)) / length;
        }
        movers.push_back(mover);
    });
    for (auto entry = masses.of.begin(); entry != masses.of.end();) {
        const ecs::Entity entity = ecs::Entity::from_link(entry->first);
        entry = world.is_alive(entity) && world.has<Rigid>(entity) ? std::next(entry)
                                                                   : masses.of.erase(entry);
    }
    for (auto entry = masses.held.begin(); entry != masses.held.end();) {
        entry = grids.contains(entry->first) ? std::next(entry) : masses.held.erase(entry);
    }
    return movers;
}

/// One step of dt seconds (the first of its tick, the last).
/// Now and then a body at rest looks whether it still lies on something: if not, it wakes.
void look_under(ecs::World& world, Masses& masses, std::vector<Mover>& movers, int index,
                const std::vector<Solid>& solids) {
    std::vector<Contact> under;
    touch(world, masses, movers, index, solids, under);
    if (under.empty()) {
        const Mover& mover = movers[static_cast<std::size_t>(index)];
        mover.rigid->asleep = false;
        mover.rigid->still = 0U;
    }
}

/// How fast a contact goes in at first: that is what bounces back, and what plants.
void meet(std::vector<Mover>& movers, Contact& contact) {
    Mover& a = movers[static_cast<std::size_t>(contact.a)];
    auto [vx, vy] = speed_at(a, contact.x, contact.y);
    if (contact.b >= 0) {
        const auto [bx, by] =
            speed_at(movers[static_cast<std::size_t>(contact.b)], contact.x, contact.y);
        vx -= bx;
        vy -= by;
    }
    const float into = (vx * contact.nx) + (vy * contact.ny);
    contact.bounce_to = into < -bounce_from ? -into * a.rigid->bounce : 0.0F;
    a.hit = true;
    a.rigid->impact = std::max(a.rigid->impact, -into);
    if (contact.ground) {
        a.ground_points += 1;
        const float across = ((contact.x - a.mx) * -a.uy) + ((contact.y - a.my) * a.ux);
        a.ground_low = std::min(a.ground_low, across);
        a.ground_high = std::max(a.ground_high, across);
        a.hardest = std::max(a.hardest, -into);
    }
}

/// A body moves on by its speeds, rests if it lies still, wakes if something woke it, and its
/// shape is laid where it is now.
void settle(ecs::World& world, Mover& mover, float dt, bool last) {
    if (!mover.rigid->asleep && !mover.rigid->planted) {
        move(mover, dt);
        if (last) {
            rest(mover);
        }
    }
    if (mover.wake) {
        mover.rigid->asleep = false;
        mover.rigid->still = 0U;
    }
    mover.rigid->spin = mover.w * degrees;
    lay_shape(world, mover);
}

void advance(ecs::World& world, float dt, bool first, bool last) {
    Masses& masses = masses_of(world);
    std::vector<Mover> movers = movers_of(world, masses, first);
    if (movers.empty()) {
        return;
    }
    for (const Mover& mover : movers) {
        if (!mover.rigid->asleep && !mover.rigid->planted) {
            mover.velocity->y += mover.rigid->gravity * dt;
        }
    }
    const std::vector<Solid> solids = solids_of(world, movers);
    std::vector<Contact> contacts;
    const std::uint64_t tick = world.resource<app::Time>()->tick;
    for (std::size_t index = 0; index < movers.size(); index += 1U) {
        const Mover& mover = movers[index];
        if (!mover.rigid->asleep) {
            touch(world, masses, movers, static_cast<int>(index), solids, contacts);
        } else if (first && !mover.rigid->planted && (tick + mover.entity.to_link()) % 15U == 0U) {
            look_under(world, masses, movers, static_cast<int>(index), solids);
        }
    }
    for (Contact& contact : contacts) {
        meet(movers, contact);
    }
    for (Mover& mover : movers) {
        plant(mover, dt);
    }
    for (int pass = 0; pass < iterations; pass += 1) {
        for (Contact& contact : contacts) {
            solve(movers, contact);
        }
    }
    for (int pass = 0; pass < iterations; pass += 1) {
        for (Contact& contact : contacts) {
            pull_out(movers, contact, 1.0F / dt);
        }
    }
    for (Mover& mover : movers) {
        settle(world, mover, dt, last);
    }
}

} // namespace

void step(ecs::World& world) {
    const float dt = world.resource<app::Time>()->fixed_delta * transform2d::world_speed(world);
    if (dt <= 0.0F) {
        return;
    }
    // It moves itself, against what it meets: what integrate moved it by, blind, is undone.
    world.each<const Rigid, transform2d::Position, const transform2d::Velocity>(
        [&](ecs::Entity entity, const Rigid&, transform2d::Position& at,
            const transform2d::Velocity& velocity) {
            const auto* scale = world.get<transform2d::SpeedScale>(entity);
            const float own = scale == nullptr ? 1.0F : scale->factor;
            at.x -= velocity.x * dt * own;
            at.y -= velocity.y * dt * own;
        });
    // Fast, it goes in steps short enough that none of its points passes through a limb.
    const auto& grids = cellbody2d::grids(world).of;
    float fastest = 0.0F;
    world.each<const Rigid, const transform2d::Velocity>(
        [&](ecs::Entity entity, const Rigid& rigid, const transform2d::Velocity& velocity) {
            if (rigid.asleep || rigid.planted) {
                return;
            }
            float reach = 0.0F;
            if (const auto grid = grids.find(entity.to_link()); grid != grids.end()) {
                reach = 0.5F * grid->second.cell *
                        math::hypot(static_cast<float>(grid->second.columns),
                                    static_cast<float>(grid->second.rows));
            }
            fastest = std::max(fastest, math::hypot(velocity.x, velocity.y) +
                                            (std::abs(rigid.spin / degrees) * reach));
        });
    const int steps =
        std::clamp(static_cast<int>(std::ceil(fastest * dt / most_move)), 1, most_steps);
    for (int k = 0; k < steps; k += 1) {
        advance(world, dt / static_cast<float>(steps), k == 0, k == steps - 1);
    }
}

} // namespace ge::mod::rigid2d
