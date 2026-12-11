// The pictures of bodies made of cells, as their cells are now.

#include "ge/app/render.hpp"
#include "ge/mod/cellbody2d/cellbody2d.gen.hpp"
#include "ge/mod/cellbody2d/cells.hpp"
#include "ge/mod/sprite2d/made.hpp"
#include "ge/mod/terrain2d/cells.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <map>
#include <numbers>
#include <vector>

namespace ge::mod::cellbody2d {

namespace {

/// The pictures shown, by the link of their body: its number, and the change it shows.
struct Shown {
    struct Entry {
        int image = 0;
        std::uint32_t changed = 0;
        float x = 0.0F; ///< Where it was (buried in a ground: it shows what is out of it there).
        float y = 0.0F;
    };
    std::map<std::uint64_t, Entry> of;
    void hash(Hasher& /*hasher*/) const noexcept {}
};

Shown& shown_of(ecs::World& world) {
    if (auto* shown = world.resource<Shown>(); shown != nullptr) {
        return *shown;
    }
    return world.insert_resource(Shown{});
}

/// Its picture without its dug cells (and, buried, without what is under its anchor; or in a
/// ground, hidden_in_ground).
std::vector<std::uint32_t> picture_of(const Grid& grid, bool buried, bool hidden_in_ground,
                                      std::vector<std::uint32_t> out) {
    const int width = grid.columns * grid.detail;
    if (buried && !hidden_in_ground &&
        grid.anchor < grid.top + (static_cast<float>(grid.rows) * grid.cell)) {
        const int first = std::max(
            static_cast<int>((grid.anchor - grid.top) / grid.cell * static_cast<float>(grid.detail)),
            0);
        std::fill(out.begin() + static_cast<std::ptrdiff_t>(first * width), out.end(), 0U);
    }
    for (int row = 0; row < grid.rows; row += 1) {
        for (int column = 0; column < grid.columns; column += 1) {
            if (grid.at(column, row) != Cell::empty) {
                continue;
            }
            for (int y = 0; y < grid.detail; y += 1) {
                const int first = (((row * grid.detail) + y) * width) + (column * grid.detail);
                for (int x = 0; x < grid.detail; x += 1) {
                    out[static_cast<std::size_t>(first + x)] = 0U;
                }
            }
        }
    }
    return out;
}

bool buried(const ecs::World& world, std::uint64_t link) {
    const auto* body = world.get<Body>(ecs::Entity::from_link(link));
    return body != nullptr && body->buried && body->anchored;
}

/// Buried in the ground of terrains (bury_in): what of it is in that ground is not drawn, from
/// the top of each column of its cells down. False when it is not.
bool hide_in_ground(const ecs::World& world, std::uint64_t link, const Grid& grid,
                    std::vector<std::uint32_t>& out) {
    const ecs::Entity entity = ecs::Entity::from_link(link);
    const auto* body = world.get<Body>(entity);
    const auto* at = world.get<transform2d::Position>(entity);
    const auto* cells = world.resource<terrain2d::Cells>();
    if (body == nullptr || at == nullptr || cells == nullptr || body->bury_in == 0U) {
        return false;
    }
    const auto* turn = world.get<transform2d::Rotation>(entity);
    const float angle = turn == nullptr ? 0.0F : turn->angle * (std::numbers::pi_v<float> / 180.0F);
    const float c = std::cos(angle);
    const float s = std::sin(angle);
    const auto in_ground = [&](float lx, float ly) {
        const float x = at->x + (lx * c) - (ly * s);
        const float y = at->y + (lx * s) + (ly * c);
        for (const auto& [ground_link, ground] : cells->grids) {
            if ((ground.layer & body->bury_in) != 0U && ground.blocks(x - 0.25F, y - 0.25F, x + 0.25F, y + 0.25F)) {
                return true;
            }
        }
        return false;
    };
    const int width = grid.columns * grid.detail;
    const int height = grid.rows * grid.detail;
    // (Along its columns, the line of the ground followed from one to the next, from its anchor:
    // up while in the ground, down while out of it, no higher than it is half wide over its
    // anchor (a steep slope). From the first cell in the ground, nothing is drawn.)
    const float from = grid.anchor - (static_cast<float>(grid.columns) * grid.cell * 0.5F);
    const int first = std::max(static_cast<int>((from - grid.top) / grid.cell), 0);
    const int anchor_row =
        std::clamp(static_cast<int>((grid.anchor - grid.top) / grid.cell),
                   std::min(first, grid.rows - 1), grid.rows - 1);
    const auto ground_at = [&](float lx, int row) {
        return in_ground(lx, grid.top + ((static_cast<float>(row) + 0.5F) * grid.cell));
    };
    if (grid.rows <= 0) {
        return true;
    }
    int row = anchor_row;
    for (int column = 0; column < grid.columns; column += 1) {
        const float lx = grid.left + ((static_cast<float>(column) + 0.5F) * grid.cell);
        if (ground_at(lx, row)) {
            while (row > first && ground_at(lx, row - 1)) {
                row -= 1;
            }
        } else {
            while (row < grid.rows && !ground_at(lx, row)) {
                row += 1;
            }
        }
        for (int y = row * grid.detail; y < height; y += 1) {
            for (int x = column * grid.detail; x < (column + 1) * grid.detail; x += 1) {
                out[static_cast<std::size_t>((y * width) + x)] = 0U;
            }
        }
        if (row >= grid.rows) {
            row = anchor_row; // (no ground under this one: the next is looked for from its anchor)
        }
    }
    return true;
}

} // namespace

void draw(ecs::World& world) {
    const auto* backend = world.resource<app::RenderBackend>();
    if (backend == nullptr || !backend->renderer().makes_images()) {
        return;
    }
    app::Renderer& renderer = backend->renderer();
    Shown& shown = shown_of(world);
    sprite2d::MadePictures& made = sprite2d::made_pictures(world);
    const Grids& all = grids(world);
    // Pieces spawned whose cells wait for the next tick: shown from them at once.
    std::map<std::uint64_t, const Grid*> waiting;
    world.each<const Body>([&](ecs::Entity entity, const Body& body) {
        if (body.ticket == 0U) {
            return;
        }
        if (const auto found = all.waiting.find(body.ticket); found != all.waiting.end()) {
            waiting.emplace(entity.to_link(), &found->second);
        }
    });
    for (auto entry = shown.of.begin(); entry != shown.of.end();) {
        if (all.of.contains(entry->first) || waiting.contains(entry->first)) {
            ++entry;
            continue;
        }
        renderer.drop_image(entry->second.image);
        made.of_entity.erase(entry->first);
        entry = shown.of.erase(entry);
    }
    const auto show = [&](std::uint64_t link, const Grid& grid) {
        const auto size = static_cast<std::size_t>(grid.columns * grid.detail) *
                          static_cast<std::size_t>(grid.rows * grid.detail);
        if (grid.pixels.empty() || grid.pixels.size() != size) {
            made.of_entity[link] = 0; // (hidden until it has a picture)
            return;
        }
        Shown::Entry& entry = shown.of[link];
        const auto* at = world.get<transform2d::Position>(ecs::Entity::from_link(link));
        const float x = at == nullptr ? 0.0F : at->x;
        const float y = at == nullptr ? 0.0F : at->y;
        // (Buried in a ground, it is shown again when it moves: it settles after its picture.)
        const bool in_ground = buried(world, link) && world.get<Body>(ecs::Entity::from_link(link))->bury_in != 0U;
        const bool moved = in_ground && (std::abs(x - entry.x) > 0.5F || std::abs(y - entry.y) > 0.5F);
        if (entry.image != 0 && entry.changed == grid.changed && !moved) {
            return;
        }
        if (entry.image == 0) {
            entry.image = made.take();
        }
        std::vector<std::uint32_t> pixels = grid.pixels;
        const bool hidden = in_ground && hide_in_ground(world, link, grid, pixels);
        renderer.set_image(entry.image, grid.columns * grid.detail, grid.rows * grid.detail,
                           picture_of(grid, buried(world, link), hidden, std::move(pixels)), true);
        entry.changed = grid.changed;
        entry.x = x;
        entry.y = y;
        made.of_entity[link] = entry.image;
    };
    for (const auto& [link, grid] : all.of) {
        show(link, grid);
    }
    for (const auto& [link, grid] : waiting) {
        show(link, *grid);
    }
}

} // namespace ge::mod::cellbody2d
