// The pictures of bodies made of cells, as their cells are now.

#include "ge/app/render.hpp"
#include "ge/mod/cellbody2d/cellbody2d.gen.hpp"
#include "ge/mod/cellbody2d/cells.hpp"
#include "ge/mod/sprite2d/made.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <map>
#include <vector>

namespace ge::mod::cellbody2d {

namespace {

/// The pictures shown, by the link of their body: its number, and the change it shows.
struct Shown {
    struct Entry {
        int image = 0;
        std::uint32_t changed = 0;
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

/// Its picture without its dug cells (and, buried, without what is under its anchor).
std::vector<std::uint32_t> picture_of(const Grid& grid, bool buried) {
    std::vector<std::uint32_t> out = grid.pixels;
    const int width = grid.columns * grid.detail;
    if (buried && grid.anchor < grid.top + (static_cast<float>(grid.rows) * grid.cell)) {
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
        if (entry.image != 0 && entry.changed == grid.changed) {
            return;
        }
        if (entry.image == 0) {
            entry.image = made.take();
        }
        renderer.set_image(entry.image, grid.columns * grid.detail, grid.rows * grid.detail,
                           picture_of(grid, buried(world, link)), true);
        entry.changed = grid.changed;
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
