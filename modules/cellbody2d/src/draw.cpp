// The pictures of bodies made of cells, as their cells are now.

#include "ge/app/render.hpp"
#include "ge/core/math.hpp"
#include "ge/core/state.hpp"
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

/// The pictures shown, by the link of their body: its number, its size and the change it shows.
struct Shown {
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    struct Entry {
        int image = 0;
        int width = 0;
        int height = 0;
        std::uint32_t changed = 0;
        float x = 0.0F; ///< Where it was (buried in a ground: it shows what is out of it there).
        float y = 0.0F;
        /// Buried: by column of its picture, the row from which it is not drawn (its anchor's,
        /// or its ground's); empty when it is not buried.
        std::vector<int> hidden;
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

/// Pixels of a picture, width by height from (left, top) of it, without what is hidden (by
/// column of the picture, from which row).
void hide(std::vector<std::uint32_t>& pixels, int left, int top, int width, int height,
          const std::vector<int>& hidden) {
    if (hidden.empty()) {
        return;
    }
    for (int x = 0; x < width; x += 1) {
        for (int y = std::max(hidden[place(left + x, 0, 0)] - top, 0); y < height; y += 1) {
            pixels[place(x, y, width)] = 0U;
        }
    }
}

/// Buried: by column of its picture, the row from which it is not drawn. In the ground of
/// terrains (bury_in): what of it is in that ground; otherwise what is under its anchor. Empty
/// when it is not buried.
std::vector<int> hidden_of(const ecs::World& world, std::uint64_t link, const Grid& grid) {
    const ecs::Entity entity = ecs::Entity::from_link(link);
    const auto* body = world.get<Body>(entity);
    const int width = grid.columns * grid.detail;
    const int height = grid.rows * grid.detail;
    if (body == nullptr || !body->buried || !body->anchored || grid.rows <= 0) {
        return {};
    }
    const int under = std::clamp(
        static_cast<int>((grid.anchor - grid.top) / grid.cell * static_cast<float>(grid.detail)), 0,
        height);
    std::vector<int> hidden(static_cast<std::size_t>(width), under);
    const auto* at = world.get<transform2d::Position>(entity);
    const auto* cells = world.resource<terrain2d::Cells>();
    if (at == nullptr || cells == nullptr || body->bury_in == 0U) {
        return hidden;
    }
    const auto* turn = world.get<transform2d::Rotation>(entity);
    const float angle = turn == nullptr ? 0.0F : turn->angle * (std::numbers::pi_v<float> / 180.0F);
    const float c = math::cos(angle);
    const float s = math::sin(angle);
    const auto in_ground = [&](float lx, float ly) {
        const float x = at->x + (lx * c) - (ly * s);
        const float y = at->y + (lx * s) + (ly * c);
        return std::ranges::any_of(cells->grids, [&](const auto& entry) {
            const auto& ground = entry.second;
            return (ground.layer & body->bury_in) != 0U &&
                   ground.blocks(x - 0.25F, y - 0.25F, x + 0.25F, y + 0.25F);
        });
    };
    // (Along its columns, the line of the ground followed from one to the next, from its anchor:
    // up while in the ground, down while out of it, no higher than it is half wide over its
    // anchor (a steep slope). From the first cell in the ground, nothing is drawn.)
    const float from = grid.anchor - (static_cast<float>(grid.columns) * grid.cell * 0.5F);
    const int first = std::max(static_cast<int>((from - grid.top) / grid.cell), 0);
    const int anchor_row = std::clamp(static_cast<int>((grid.anchor - grid.top) / grid.cell),
                                      std::min(first, grid.rows - 1), grid.rows - 1);
    const auto ground_at = [&](float lx, int row) {
        return in_ground(lx, grid.top + ((static_cast<float>(row) + 0.5F) * grid.cell));
    };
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
        std::fill_n(hidden.begin() + static_cast<std::ptrdiff_t>(place(column * grid.detail, 0, 0)),
                    grid.detail, row * grid.detail);
        if (row >= grid.rows) {
            row = anchor_row; // (no ground under this one: the next is looked for from its anchor)
        }
    }
    return hidden;
}

/// Draws again only the box of its picture dug since it was drawn. False if it cannot.
bool show_dug(app::Renderer& renderer, const Shown::Entry& entry, const Grid& grid) {
    if (grid.dug_right < grid.dug_left) {
        return true; // (nothing of its picture changed)
    }
    const int width = grid.columns * grid.detail;
    const int left = grid.dug_left * grid.detail;
    const int top = grid.dug_top * grid.detail;
    const int wide = (grid.dug_right - grid.dug_left + 1) * grid.detail;
    const int high = (grid.dug_bottom - grid.dug_top + 1) * grid.detail;
    std::vector<std::uint32_t> part(static_cast<std::size_t>(wide) *
                                    static_cast<std::size_t>(high));
    for (int y = 0; y < high; y += 1) {
        std::copy_n(grid.pixels.begin() + static_cast<std::ptrdiff_t>(place(left, top + y, width)),
                    wide, part.begin() + static_cast<std::ptrdiff_t>(place(0, y, wide)));
    }
    hide(part, left, top, wide, high, entry.hidden);
    return renderer.update_image(entry.image, left, top, wide, high, part);
}

} // namespace

/// Shows the picture of a grid as its entity's picture: all of it, or only what was dug since.
void show(ecs::World& world, app::Renderer& renderer, Shown& shown, sprite2d::MadePictures& made,
          std::uint64_t link, Grid& grid) {
    const int width = grid.columns * grid.detail;
    const int height = grid.rows * grid.detail;
    if (grid.pixels.empty() ||
        grid.pixels.size() != static_cast<std::size_t>(width) * static_cast<std::size_t>(height)) {
        made.of_entity[link] = 0; // (hidden until it has a picture)
        return;
    }
    Shown::Entry& entry = shown.of[link];
    const auto* at = world.get<transform2d::Position>(ecs::Entity::from_link(link));
    const float x = at == nullptr ? 0.0F : at->x;
    const float y = at == nullptr ? 0.0F : at->y;
    // (Buried in a ground, it is shown again when it moves: it settles after its picture.)
    const auto* body = world.get<Body>(ecs::Entity::from_link(link));
    const bool in_ground = body != nullptr && body->buried && body->anchored && body->bury_in != 0U;
    const bool moved = in_ground && (std::abs(x - entry.x) > 0.5F || std::abs(y - entry.y) > 0.5F);
    const bool same = entry.image != 0 && entry.width == width && entry.height == height && !moved;
    // Only dug since it was drawn: only that box of it is drawn again (a big tree's picture
    // is millions of pixels).
    const bool done = same && !grid.picture_new && show_dug(renderer, entry, grid);
    if (!done) {
        if (entry.image == 0) {
            entry.image = made.take();
        }
        entry.hidden = hidden_of(world, link, grid);
        if (entry.hidden.empty()) {
            renderer.set_image(entry.image, width, height, grid.pixels, true); // (as it is)
        } else {
            std::vector<std::uint32_t> pixels = grid.pixels;
            hide(pixels, 0, 0, width, height, entry.hidden);
            renderer.set_image(entry.image, width, height, pixels, true);
        }
        entry.width = width;
        entry.height = height;
        entry.x = x;
        entry.y = y;
    }
    grid.picture_new = false;
    grid.dug_left = 0;
    grid.dug_top = 0;
    grid.dug_right = -1;
    grid.dug_bottom = -1;
    entry.changed = grid.changed;
    made.of_entity[link] = entry.image;
}

void draw(ecs::World& world) {
    const auto* backend = world.resource<app::RenderBackend>();
    if (backend == nullptr || !backend->renderer().makes_images()) {
        return;
    }
    app::Renderer& renderer = backend->renderer();
    Shown& shown = shown_of(world);
    sprite2d::MadePictures& made = sprite2d::made_pictures(world);
    Grids& all = grids(world);
    // Pieces spawned whose cells wait for the next tick: shown from them at once.
    std::map<std::uint64_t, Grid*> waiting;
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
    for (auto& [link, grid] : all.of) {
        show(world, renderer, shown, made, link, grid);
    }
    for (const auto& [link, grid] : waiting) {
        show(world, renderer, shown, made, link, *grid);
    }
}

} // namespace ge::mod::cellbody2d
