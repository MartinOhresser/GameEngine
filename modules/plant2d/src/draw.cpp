// The pictures of the plants, painted from their shapes while the game runs (Renderer::set_image)
// and shown by their sprites (sprite2d's MadePictures). Presentation only: nothing here is part
// of the world's state.

#include "ge/app/render.hpp"
#include "ge/core/state.hpp"
#include "ge/mod/cellbody2d/cellbody2d.gen.hpp"
#include "ge/mod/cellbody2d/cells.hpp"
#include "ge/mod/plant2d/plant2d.gen.hpp"
#include "ge/mod/plant2d/shape.hpp"
#include "ge/mod/sprite2d/made.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "paint.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <map>
#include <memory>
#include <utility>
#include <vector>

// Pictures are painted away from the frame, on a thread of their own, where there are threads
// (not in a browser built without them): a big tree takes a few hundred milliseconds to paint.
#if !defined(__EMSCRIPTEN__) || defined(__EMSCRIPTEN_PTHREADS__)
#include <atomic>
#include <thread>
#define GE_PLANT2D_THREADS 1 // NOLINT(cppcoreguidelines-macro-usage): it says what to compile
#endif

namespace ge::mod::plant2d {

namespace {

/// The most plant pictures painted in one frame (each is long to make), and the time a frame may
/// spend on them (at least one is painted).
constexpr std::size_t paints_a_frame = 6;
constexpr auto paint_time = std::chrono::microseconds(4000);

/// The most pictures painted at once away from the frame.
constexpr std::size_t painting_at_once = 3;

/// A picture being painted away from the frame: what it is for, and, once done, its pixels.
struct Job {
    std::uint32_t grown = 0;
    std::uint32_t colours = 0;
    Box box;
    bool cells = false; ///< A plant made of cells: its picture goes to them.
    bool same = false;  ///< The same shape in new colours (over what is left of it).
    int detail = 1;
    std::vector<std::uint32_t> pixels;
#ifdef GE_PLANT2D_THREADS
    std::atomic<bool> done{false};
#else
    bool done = false;
#endif
};

/// The pictures painted, by the link of their plant: its number, and the seed it shows.
struct Painted {
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    struct Entry {
        int image = 0;
        std::uint32_t grown = 0;
        std::uint32_t colours = 0; ///< The colours it shows (colour_key).
    };
    std::map<std::uint64_t, Entry> of;
    std::map<std::uint64_t, std::shared_ptr<Job>> jobs; ///< Being painted, by plant.
    void hash(Hasher& /*hasher*/) const noexcept {}
};

/// Paints the job's picture: on a thread of its own where there are threads, else at once.
void start(const std::shared_ptr<Job>& job, const Plant& plant, Shape shape) {
#ifdef GE_PLANT2D_THREADS
    std::thread([job, plant, shape = std::move(shape)]() {
        job->pixels = paint(plant, shape, job->box);
        job->done.store(true, std::memory_order_release);
    }).detach();
#else
    job->pixels = paint(plant, shape, job->box);
    job->done = true;
#endif
}

bool finished(const Job& job) {
#ifdef GE_PLANT2D_THREADS
    return job.done.load(std::memory_order_acquire);
#else
    return job.done;
#endif
}

Painted& painted_of(ecs::World& world) {
    if (auto* painted = world.resource<Painted>(); painted != nullptr) {
        return *painted;
    }
    return world.insert_resource(Painted{});
}

/// Forgets the pictures of plants that are gone (or no longer plants).
void forget_gone(ecs::World& world, app::Renderer& renderer, Painted& painted,
                 sprite2d::MadePictures& made) {
    for (auto entry = painted.of.begin(); entry != painted.of.end();) {
        const ecs::Entity entity = ecs::Entity::from_link(entry->first);
        if (world.is_alive(entity) && world.has<Plant>(entity)) {
            ++entry;
            continue;
        }
        if (entry->second.image != 0) {
            renderer.drop_image(entry->second.image);
        }
        made.of_entity.erase(entry->first);
        entry = painted.of.erase(entry);
    }
}

/// Shows a picture painted for the plant (link), if it still is that plant with that shape.
void show_done(ecs::World& world, app::Renderer& renderer, Painted& painted,
               sprite2d::MadePictures& made, std::uint64_t link, Job& job) {
    const ecs::Entity entity = ecs::Entity::from_link(link);
    const auto* plant = world.is_alive(entity) ? world.get<Plant>(entity) : nullptr;
    if (plant == nullptr || plant->grown != job.grown) {
        return; // (gone, or grown again: painted again)
    }
    Painted::Entry& entry = painted.of[link];
    if (job.cells) {
        if (world.get<cellbody2d::Body>(entity) == nullptr) {
            return;
        }
        // (New colours on the same shape: over what is left of it, if it was cut.)
        if (job.same && entry.grown == job.grown) {
            cellbody2d::show_again(world, entity, job.detail, job.pixels, job.box.columns,
                                   job.box.left, job.box.top);
        } else {
            cellbody2d::show(world, entity, job.detail, std::move(job.pixels));
        }
    } else {
        if (entry.image == 0) {
            entry.image = made.take();
        }
        renderer.set_image(entry.image, job.box.columns, job.box.rows, job.pixels, true);
        made.of_entity[link] = entry.image;
    }
    entry.grown = job.grown;
    entry.colours = job.colours;
}

} // namespace

bool painting(ecs::World& world) {
    const auto* painted = world.resource<Painted>();
    return painted != nullptr && !painted->jobs.empty();
}

namespace {

/// The colours every plant shows at least (its Palettes).
Palette palette_of(ecs::World& world) {
    Palette palette;
    world.each<const Palette>([&palette](ecs::Entity /*entity*/, const Palette& one) {
        palette.wood_colour = std::max(palette.wood_colour, one.wood_colour);
        palette.leaf_colour = std::max(palette.leaf_colour, one.leaf_colour);
        palette.glow_colour = std::max(palette.glow_colour, one.glow_colour);
    });
    return palette;
}

/// The pictures done: shown, if their plant still wants them.
void show_finished(ecs::World& world, app::Renderer& renderer, Painted& painted,
                   sprite2d::MadePictures& made) {
    for (auto job = painted.jobs.begin(); job != painted.jobs.end();) {
        if (!finished(*job->second)) {
            job = std::next(job);
            continue;
        }
        show_done(world, renderer, painted, made, job->first, *job->second);
        job = painted.jobs.erase(job);
    }
}

} // namespace

void draw(ecs::World& world) {
    const auto* backend = world.resource<app::RenderBackend>();
    if (backend == nullptr || !backend->renderer().makes_images()) {
        return;
    }
    app::Renderer& renderer = backend->renderer();
    Painted& painted = painted_of(world);
    sprite2d::MadePictures& made = sprite2d::made_pictures(world);
    forget_gone(world, renderer, painted, made);
    const Palette palette = palette_of(world);
    const auto shown = [&palette](const Plant& plant) {
        Plant seen = plant;
        seen.wood_colour = std::max(seen.wood_colour, palette.wood_colour);
        seen.leaf_colour = std::max(seen.leaf_colour, palette.leaf_colour);
        seen.glow_colour = std::max(seen.glow_colour, palette.glow_colour);
        return seen;
    };
    // The plants whose picture is not (or no longer) the one they grew: hidden until painted,
    // the nearest to the view first.
    const auto* view = world.resource<app::CameraView>();
    std::vector<std::pair<float, ecs::Entity>> waiting;
    world.each<const Plant, const transform2d::Position>(
        [&](ecs::Entity entity, const Plant& plant, const transform2d::Position& position) {
            const Painted::Entry& entry = painted.of[entity.to_link()];
            const bool new_shape = entry.grown != plant.grown;
            if (plant.grown == 0U || (!new_shape && entry.colours == colour_key(shown(plant)))) {
                return;
            }
            // (A new shape hides the old picture; new colours only show over it when painted.)
            if (new_shape && !world.has<cellbody2d::Body>(entity)) {
                made.of_entity[entity.to_link()] = 0;
            }
            const float dx = view == nullptr ? 0.0F : position.x - view->x;
            const float dy = view == nullptr ? 0.0F : position.y - view->y;
            waiting.emplace_back((dx * dx) + (dy * dy), entity);
        });
    std::stable_sort(waiting.begin(), waiting.end(),
                     [](const auto& a, const auto& b) { return a.first < b.first; });
    show_finished(world, renderer, painted, made);
    const auto begin = std::chrono::steady_clock::now();
    std::size_t started = 0;
    for (const auto& [distance, entity] : waiting) {
        if (painted.jobs.size() >= painting_at_once || started >= paints_a_frame ||
            (started > 0U && std::chrono::steady_clock::now() - begin > paint_time)) {
            break;
        }
        const Plant plant = shown(*world.get<Plant>(entity));
        if (const auto busy = painted.jobs.find(entity.to_link()); busy != painted.jobs.end()) {
            continue; // (being painted: its new seed or colours are painted once it is done)
        }
        auto job = std::make_shared<Job>();
        Shape shape = grow_shape(plant, plant.grown);
        job->grown = plant.grown;
        job->colours = colour_key(plant);
        // Made of cells: its picture goes with them, as many pixels a cell side as they want.
        if (const auto* body = world.get<cellbody2d::Body>(entity); body != nullptr) {
            job->cells = true;
            job->detail = static_cast<int>(std::max(body->detail, 1U));
            Box box = box_of(shape, 1.0F / std::max(body->cell, 0.05F));
            box.unit /= static_cast<float>(job->detail);
            box.columns *= job->detail;
            box.rows *= job->detail;
            job->box = box;
            job->same = painted.of[entity.to_link()].grown == plant.grown;
        } else {
            job->box = box_of(shape, plant.pixels);
        }
        painted.jobs[entity.to_link()] = job;
        start(job, plant, std::move(shape));
        started += 1U;
        // (Painted at once, where there are no threads: shown now.)
        if (finished(*job)) {
            show_done(world, renderer, painted, made, entity.to_link(), *job);
            painted.jobs.erase(entity.to_link());
        }
    }
}

} // namespace ge::mod::plant2d
