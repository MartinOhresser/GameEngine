#include "ge/app/app.hpp"
#include "ge/app/render.hpp"
#include "ge/mod/cellbody2d/cellbody2d.gen.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/plant2d/plant2d.gen.hpp"
#include "ge/mod/plant2d/shape.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/terrain2d/terrain2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <memory>
#include <thread>

namespace {

namespace plant2d = ge::mod::plant2d;
namespace sprite2d = ge::mod::sprite2d;
namespace transform2d = ge::mod::transform2d;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    sprite2d::install(app);
    ge::mod::collision2d::install(app);
    ge::mod::tag::install(app);
    ge::mod::terrain2d::install(app);
    ge::mod::cellbody2d::install(app);
    plant2d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    return app;
}

ge::ecs::Entity plant_at(ge::app::App& app, const plant2d::Plant& plant, float x, float y) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{x, y}));
    CHECK(app.world().insert(entity, sprite2d::Sprite{}));
    CHECK(app.world().insert(entity, plant));
    return entity;
}

/// How much wider its upper half is than its lower half (strokes of wood and leaf alike).
float top_over_bottom(const plant2d::Shape& shape) {
    float top = 0.0F;
    float bottom = 0.0F;
    for (const plant2d::Stroke& stroke : shape.strokes) {
        const float spread = std::abs(stroke.x1);
        if (stroke.y1 < -shape.height * 0.5F) {
            top = std::max(top, spread);
        } else if (stroke.y1 < 0.0F) {
            bottom = std::max(bottom, spread);
        }
    }
    return top / bottom;
}

} // namespace

TEST_CASE("plant2d: a plant grows from its seed, the same each time, another from another") {
    plant2d::Plant plant;
    plant.height = 300.0F;
    plant.girth = 20.0F;
    const plant2d::Shape one = plant2d::grow_shape(plant, 7U);
    const plant2d::Shape again = plant2d::grow_shape(plant, 7U);
    const plant2d::Shape other = plant2d::grow_shape(plant, 8U);
    CHECK(one.strokes.size() == again.strokes.size());
    CHECK(one.left == again.left);
    CHECK(one.top == again.top);
    CHECK(one.strokes.size() != other.strokes.size() || one.left != other.left);
    // About as tall as asked (its leaves go a little over), its roots under its foot.
    CHECK(one.height > 300.0F * 0.75F);
    CHECK(one.height < 300.0F * 1.4F);
    CHECK(one.bottom > 0.0F);
    CHECK(!one.big);
}

TEST_CASE("plant2d: now and then a big one, taller and much wider at the foot") {
    plant2d::Plant plant;
    plant.height = 200.0F;
    plant.girth = 10.0F;
    plant.spread = 0.0F;
    plant.big_chance = 1.0F;
    plant.big_size = 1.5F;
    plant.big_girth = 3.0F;
    const plant2d::Shape shape = plant2d::grow_shape(plant, 3U);
    CHECK(shape.big);
    CHECK(std::abs(shape.girth - 30.0F) < 0.01F);
    CHECK(shape.height > 200.0F * 1.5F * 0.75F);
}

TEST_CASE("plant2d: a few numbers give a cone (limbs shorter up the stem) or a crown on a stem") {
    plant2d::Plant fir;
    fir.stem = 1.0F;
    fir.crown = 0U;
    fir.limbs = 24U;
    fir.limb_from = 0.15F;
    fir.limb_length = 0.3F;
    fir.limb_shrink = 1.0F;
    fir.limb_angle = 95.0F;
    fir.forks = 0U;
    fir.leaves = 0U;
    fir.leaflets = 0.15F;
    CHECK(top_over_bottom(plant2d::grow_shape(fir, 11U)) < 0.7F);
    plant2d::Plant broad;
    broad.stem = 0.5F;
    broad.crown = 3U;
    broad.crown_spread = 50.0F;
    broad.crown_length = 0.35F;
    broad.twigs = 0U;
    CHECK(top_over_bottom(plant2d::grow_shape(broad, 11U)) > 1.5F);
}

TEST_CASE("plant2d: its sprite is sized to it, its foot on the Position; seed 0 draws one") {
    ge::app::App app = game();
    plant2d::Plant plant;
    plant.height = 120.0F;
    const ge::ecs::Entity entity = plant_at(app, plant, 50.0F, 80.0F);
    app.run_frames(1);
    const auto* grown = app.world().get<plant2d::Plant>(entity);
    CHECK(grown->seed != 0U);
    CHECK(grown->grown == grown->seed);
    CHECK(grown->tall > 80.0F);
    const auto* sprite = app.world().get<sprite2d::Sprite>(entity);
    CHECK(std::abs(sprite->width - grown->width) < 3.0F);
    CHECK(sprite->height > grown->tall);
    // The foot (the pivot) is inside its picture, near its bottom.
    CHECK(sprite->pivot_x > 0.0F);
    CHECK(sprite->pivot_x < 1.0F);
    CHECK(sprite->pivot_y > 0.6F);
    CHECK(sprite->pivot_y < 1.0F);
    // Another seed: grown again.
    app.world().get<plant2d::Plant>(entity)->seed = 99U;
    app.run_frames(1);
    CHECK(app.world().get<plant2d::Plant>(entity)->grown == 99U);
}

namespace {

/// Runs frames, then more until the pictures being painted away from the frame are shown.
void paint_frames(ge::app::App& app, std::uint32_t frames) {
    app.run_frames(frames);
    for (int wait = 0; wait < 5000 && plant2d::painting(app.world()); wait += 1) {
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
        app.run_frames(1);
    }
}

} // namespace

TEST_CASE("plant2d: its picture is painted while the game runs and shown by its sprite") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game();
    app.world().insert_resource(ge::app::RenderBackend{renderer});
    plant2d::Plant plant;
    plant.seed = 5U;
    plant.height = 100.0F;
    plant.girth = 12.0F;
    plant.pixels = 2.0F;
    plant.lean = 0.0F;
    const ge::ecs::Entity entity = plant_at(app, plant, 0.0F, 0.0F);
    paint_frames(app, 2);
    CHECK(renderer->images().size() == 1U);
    const auto& picture = renderer->images().begin()->second;
    const auto* sprite = app.world().get<sprite2d::Sprite>(entity);
    CHECK(std::abs((static_cast<float>(picture.width) / 2.0F) - sprite->width) < 0.01F);
    // Its stem, just over its foot, is solid; a corner of its picture is clear.
    const int foot_column =
        static_cast<int>(std::floor(sprite->pivot_x * static_cast<float>(picture.width)));
    const int foot_row =
        static_cast<int>(std::floor(sprite->pivot_y * static_cast<float>(picture.height)));
    const auto at = [&picture](int column, int row) {
        return picture
            .pixels[(static_cast<std::size_t>(row) * static_cast<std::size_t>(picture.width)) +
                    static_cast<std::size_t>(column)];
    };
    CHECK((at(foot_column, foot_row - 20) & 0xFFU) == 0xFFU);
    CHECK((at(0, 0) & 0xFFU) == 0U);
    // Drawn as its sprite, in place of its atlas.
    bool shown = false;
    for (const auto& command : renderer->commands()) {
        shown = shown || command.atlas >= ge::app::Renderer::first_made_image;
    }
    CHECK(shown);
    // Gone, its picture is forgotten.
    app.world().despawn(entity);
    paint_frames(app, 1);
    CHECK(renderer->images().empty());
}

TEST_CASE("plant2d: grey until its colours show, then painted again in them, step by step") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game();
    app.world().insert_resource(ge::app::RenderBackend{renderer});
    plant2d::Plant plant;
    plant.seed = 5U;
    plant.height = 100.0F;
    plant.girth = 12.0F;
    plant.pixels = 2.0F;
    plant.lean = 0.0F;
    plant.colour_steps = 2U;
    const ge::ecs::Entity entity = plant_at(app, plant, 0.0F, 0.0F);
    paint_frames(app, 2);
    // How far from grey its most coloured pixel is.
    const auto colour = [&renderer]() {
        int most = 0;
        for (const std::uint32_t pixel : renderer->images().begin()->second.pixels) {
            const auto r = static_cast<int>(pixel >> 24U);
            const auto g = static_cast<int>((pixel >> 16U) & 0xFFU);
            const auto b = static_cast<int>((pixel >> 8U) & 0xFFU);
            most = std::max({most, std::abs(r - g), std::abs(g - b), std::abs(r - b)});
        }
        return most;
    };
    CHECK(colour() == 0);
    // A little more colour, within a step: the same picture.
    app.world().get<plant2d::Plant>(entity)->wood_colour = 0.2F;
    paint_frames(app, 1);
    CHECK(colour() == 0);
    // Half of it: painted again, coloured; all of it: more so.
    app.world().get<plant2d::Plant>(entity)->wood_colour = 0.5F;
    paint_frames(app, 1);
    const int half = colour();
    CHECK(half > 0);
    app.world().get<plant2d::Plant>(entity)->wood_colour = 1.0F;
    paint_frames(app, 1);
    CHECK(colour() > half);
    CHECK(renderer->images().size() == 1U);
    // Grey again; a Palette gives every plant its colours.
    app.world().get<plant2d::Plant>(entity)->wood_colour = 0.0F;
    paint_frames(app, 1);
    CHECK(colour() == 0);
    const ge::ecs::Entity season = app.world().spawn();
    CHECK(app.world().insert(season, plant2d::Palette{1.0F, 1.0F, 1.0F}));
    paint_frames(app, 1);
    CHECK(colour() > half);
}

TEST_CASE("plant2d: masses of foliage at its limbs' ends, edged with leaves; knots on its stem") {
    plant2d::Plant plant;
    plant.height = 300.0F;
    plant.crown = 3U;
    plant.forks = 1U;
    plant.leaves = 0U;
    plant.masses = 1U;
    plant.lobes = 8U;
    plant.edge_leaves = 20U;
    plant.knots = 3U;
    const plant2d::Shape shape = plant2d::grow_shape(plant, 5U);
    int foliage = 0;
    int leaves = 0;
    int knots = 0;
    float lowest_foliage = -1e9F;
    for (const plant2d::Stroke& stroke : shape.strokes) {
        if (stroke.matter == plant2d::Matter::Foliage) {
            foliage += 1;
            CHECK(stroke.x0 == stroke.x1 && stroke.y0 == stroke.y1); // (a disc)
            lowest_foliage = std::max(lowest_foliage, stroke.y0);
        }
        leaves += stroke.matter == plant2d::Matter::Leaf ? 1 : 0;
        knots += stroke.matter == plant2d::Matter::Knot ? 1 : 0;
    }
    CHECK(foliage >= 3 * 6); // (at least one mass a limb end, and one where they fork)
    CHECK(leaves >= 3 * 15);
    CHECK(knots == 3);
    CHECK(lowest_foliage < -plant.height * 0.3F); // (up in its crown)

    plant.masses = 0U;
    for (const plant2d::Stroke& stroke : plant2d::grow_shape(plant, 5U).strokes) {
        CHECK(stroke.matter != plant2d::Matter::Foliage);
    }
}

TEST_CASE("plant2d: three sizes: now and then a small one, now and then a big one") {
    plant2d::Plant plant;
    plant.height = 300.0F;
    plant.spread = 0.0F;
    plant.big_chance = 0.3F;
    plant.big_size = 2.5F;
    plant.small_chance = 0.5F;
    plant.small_size = 0.5F;
    int small = 0;
    int big = 0;
    int middle = 0;
    for (std::uint32_t seed = 1U; seed <= 200U; seed += 1U) {
        const plant2d::Shape shape = plant2d::grow_shape(plant, seed);
        const float girth = shape.girth;
        CHECK(shape.big == (girth > plant.girth * 1.5F));
        small += girth < plant.girth * 0.8F ? 1 : 0;
        big += shape.big ? 1 : 0;
        middle += !shape.big && girth > plant.girth * 0.8F ? 1 : 0;
    }
    CHECK(big > 30 && big < 90);
    CHECK(small > 50 && small < 100); // (half of those not big)
    CHECK(middle > 50);
}

TEST_CASE("plant2d: a cap crowns its stem, spots glow on it; fruits hang under the limbs' ends") {
    plant2d::Plant plant;
    plant.height = 300.0F;
    plant.crown = 0U;
    plant.twigs = 0U;
    plant.cap = 0.6F;
    plant.spots = 6U;
    plant.glow = 200U;
    const plant2d::Shape capped = plant2d::grow_shape(plant, 9U);
    int glowing = 0;
    for (const plant2d::Stroke& stroke : capped.strokes) {
        glowing += stroke.matter == plant2d::Matter::Glow ? 1 : 0;
    }
    CHECK(glowing >= 4);
    CHECK(capped.right - capped.left > plant.height * 0.45F); // (as wide as its cap)
    plant.glow = 0U; // (not glowing: its spots are foliage, the shape the same)
    const plant2d::Shape plain = plant2d::grow_shape(plant, 9U);
    CHECK(plain.strokes.size() == capped.strokes.size());
    for (const plant2d::Stroke& stroke : plain.strokes) {
        CHECK(stroke.matter != plant2d::Matter::Glow);
    }

    plant2d::Plant lantern;
    lantern.height = 300.0F;
    lantern.crown = 3U;
    lantern.forks = 0U;
    lantern.leaves = 0U;
    lantern.fruits = 2U;
    lantern.fruit_hang = 0.1F;
    lantern.glow = 200U;
    const plant2d::Shape hung = plant2d::grow_shape(lantern, 3U);
    float lowest_limb_end = -1e9F;
    int fruits = 0;
    for (const plant2d::Stroke& stroke : hung.strokes) {
        if (stroke.matter == plant2d::Matter::Glow) {
            fruits += 1;
            lowest_limb_end = std::max(lowest_limb_end, stroke.y0);
        }
    }
    CHECK(fruits >= 3 * 1);
    CHECK(lowest_limb_end < 0.0F); // (above its foot, in its crown)

    // Nothing of this asked for: the same plant as ever, stroke for stroke.
    plant2d::Plant tree;
    tree.height = 300.0F;
    plant2d::Plant same = tree;
    same.fruit_size = 0.2F;
    same.cap_depth = 0.9F;
    same.waves = 4.0F;
    CHECK(plant2d::grow_shape(tree, 4U).strokes.size() ==
          plant2d::grow_shape(same, 4U).strokes.size());
    CHECK(plant2d::grow_shape(tree, 4U).right == plant2d::grow_shape(same, 4U).right);
}

TEST_CASE("plant2d: sunk, its foot goes on under its Position as wide, and fades only below") {
    plant2d::Plant plant;
    plant.height = 200.0F;
    plant.girth = 10.0F;
    plant.spread = 0.0F;
    const plant2d::Shape level = plant2d::grow_shape(plant, 5U);
    plant.sink = 2.0F;
    const plant2d::Shape sunk = plant2d::grow_shape(plant, 5U);
    CHECK(level.sink == 0.0F);
    CHECK(std::abs(sunk.sink - 20.0F) < 0.01F);
    CHECK(sunk.depth >= 30.0F);
    // Wood across its whole foot, down to that depth.
    bool deep_and_wide = false;
    for (const plant2d::Stroke& stroke : sunk.strokes) {
        deep_and_wide =
            deep_and_wide || (stroke.y0 > 12.0F && stroke.x0 < -12.0F && stroke.x1 > 12.0F);
    }
    CHECK(deep_and_wide);
}
