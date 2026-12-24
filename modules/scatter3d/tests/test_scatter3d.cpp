#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/grid.hpp"
#include "ge/app/lists.hpp"
#include "ge/app/render.hpp"
#include "ge/app/snapshot.hpp"
#include "ge/app/spawn.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/collision3d/query.hpp"
#include "ge/mod/model3d/model3d.gen.hpp"
#include "ge/mod/scatter3d/scatter3d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/terrain3d/terrain3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/ground.hpp"
#include "ge/mod/transform3d/obstacles.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iterator>
#include <memory>
#include <utility>
#include <vector>

namespace {

namespace collision3d = ge::mod::collision3d;
namespace model3d = ge::mod::model3d;
namespace scatter3d = ge::mod::scatter3d;
namespace terrain3d = ge::mod::terrain3d;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

constexpr std::uint32_t none = 4294967295U;

using Drawn = std::vector<ge::app::ModelCommand>;

/// Where a model is drawn.
ge::Vec3 place(const ge::app::ModelCommand& command) {
    return command.transform.point({});
}

struct Game {
    ge::app::App app;
    std::shared_ptr<ge::app::RecordingRenderer> recorder =
        std::make_shared<ge::app::RecordingRenderer>();
    ge::ecs::Entity ground;

    /// A flat ground of 100 by 100 units, with a hill 12 high in the middle when asked.
    explicit Game(bool hill = false) {
        transform2d::install(app);
        transform3d::install(app);
        ge::mod::tag::install(app);
        model3d::install(app);
        terrain3d::install(app);
        collision3d::install(app);
        scatter3d::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::RenderBackend{recorder});
        app.world().insert_resource(
            ge::app::ListNames{{{"model", {"oak", "oak.lod1", "oak.lod2", "stone"}}}});
        ground = app.world().spawn();
        terrain3d::Terrain terrain;
        terrain.width = 100.0F;
        terrain.depth = 100.0F;
        CHECK(app.world().insert(ground, transform3d::Position{}));
        CHECK(app.world().insert(ground, terrain));
        if (hill) {
            const ge::ecs::Entity mound = app.world().spawn();
            CHECK(app.world().insert(mound, transform3d::Position{}));
            CHECK(app.world().insert(mound,
                                     terrain3d::Shape{0U, 60.0F, 60.0F, 12.0F, 0.0F, false, 0}));
        }
    }

    ge::ecs::Entity sow(const scatter3d::Scatter& scatter, std::uint32_t model = 0U) {
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform3d::Position{}));
        CHECK(app.world().insert(entity, ge::mod::tag::Tag{0U}));
        CHECK(app.world().insert(entity, scatter));
        choice(model, none, 1.0F);
        return entity;
    }

    void choice(std::uint32_t model, std::uint32_t prefab, float weight) {
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, scatter3d::Choice{0U, model, prefab, weight}));
    }

    /// Sows a trunk every 4 units, exactly in the middle of its square: (2, 2), (6, 2)...
    ge::ecs::Entity sow_trunks(float radius, float height, bool solid) {
        scatter3d::Scatter scatter;
        scatter.width = 80.0F;
        scatter.depth = 80.0F;
        scatter.spacing = 4.0F;
        scatter.jitter = 0.0F;
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform3d::Position{}));
        CHECK(app.world().insert(entity, ge::mod::tag::Tag{0U}));
        CHECK(app.world().insert(entity, scatter));
        if (solid) {
            CHECK(app.world().insert(entity, collision3d::Solid{}));
        }
        const ge::ecs::Entity choice = app.world().spawn();
        CHECK(app.world().insert(choice, scatter3d::Choice{0U, 0U, none, 1.0F, radius, height}));
        return entity;
    }

    /// Where a walker ends that goes along +X from (0, z) at 4 units a second for 3 seconds.
    float walk_to(float z) {
        const ge::ecs::Entity walker = app.world().spawn();
        CHECK(app.world().insert(walker, transform3d::Position{0.0F, 1.0F, z}));
        CHECK(app.world().insert(walker, collision3d::Capsule{0.3F, 1.8F}));
        CHECK(app.world().insert(walker, transform3d::Velocity{}));
        for (int i = 0; i < 180; i += 1) {
            app.world().get<transform3d::Velocity>(walker)->x = 4.0F;
            app.run_frames(1);
            recorder->clear(); // or it keeps what every frame drew
        }
        return app.world().get<transform3d::Position>(walker)->x;
    }

    /// The game's own models drawn by one more frame: those terrain3d makes come after them.
    Drawn frame() {
        recorder->clear();
        app.run_frames(1);
        Drawn own;
        std::ranges::copy_if(recorder->model_draws(), std::back_inserter(own),
                             [](const auto& command) { return command.model < 4; });
        return own;
    }
};

scatter3d::Scatter trees() {
    scatter3d::Scatter scatter;
    scatter.width = 80.0F;
    scatter.depth = 80.0F;
    scatter.spacing = 4.0F;
    return scatter;
}

} // namespace

TEST_CASE("scatter3d: a game taken up again has its obstacles before its first tick runs") {
    Game whole;
    const ge::ecs::Entity trunks = whole.sow_trunks(1.0F, 4.0F, true);
    whole.app.run_frames(3);
    const ge::app::Snapshot copy = ge::app::take_snapshot(whole.app);
    CHECK(copy.ok());
    Game again;
    bool found = false;
    again.app.add_system(
        ge::app::Stage::FixedUpdate,
        [&found, trunks](ge::ecs::World& world) {
            const auto* obstacles = world.resource<transform3d::Obstacles>();
            found = obstacles != nullptr && obstacles->of(trunks) != nullptr;
        },
        "first_to_ask", ge::app::Order::before({"scatter3d.root", "terrain3d.raise_ground"}));
    CHECK(ge::app::restore_snapshot(again.app, copy.bytes).ok());
    again.app.run_frames(1);
    CHECK(found);
}

TEST_CASE("scatter3d: one thing in every square, on the ground, the same for the same seed") {
    Game game(true);
    game.sow(trees());
    const auto first = game.frame();
    CHECK(first.size() == 400U);
    for (const auto& command : first) {
        const ge::Vec3 at = place(command);
        const auto height = transform3d::ground_height(game.app.world(), at.x, at.z);
        CHECK(height.has_value());
        CHECK(std::abs(at.y - height.value_or(-100.0F)) < 1e-3F);
    }
    Game again(true);
    again.sow(trees());
    const auto second = again.frame();
    CHECK(second.size() == first.size());
    CHECK(place(second[57]).x == place(first[57]).x);
    Game other(true);
    scatter3d::Scatter scatter = trees();
    scatter.seed = 2U;
    other.sow(scatter);
    CHECK(place(other.frame()[57]).x != place(first[57]).x);
}

TEST_CASE("scatter3d: height, slope, density and a grid say where it grows") {
    Game high(true);
    scatter3d::Scatter scatter = trees();
    scatter.from = 6.0F;
    high.sow(scatter);
    const auto up = high.frame();
    CHECK(!up.empty());
    CHECK(std::ranges::all_of(up, [](const auto& c) { return place(c).y >= 6.0F; }));

    Game steep(true);
    scatter = trees();
    scatter.slope_from = 10.0F;
    steep.sow(scatter);
    const auto slopes = steep.frame();
    CHECK(!slopes.empty());
    CHECK(std::ranges::all_of(slopes, [](const auto& c) { return place(c).y > 0.0F; }));

    Game thin;
    scatter = trees();
    scatter.density = 0.25F;
    thin.sow(scatter);
    const std::size_t few = thin.frame().size();
    CHECK(few > 60U);
    CHECK(few < 140U);

    Game masked;
    ge::app::NumberGrids grids;
    grids.grids.push_back({"west", 2U, 1U, {1.0F, 0.0F}});
    masked.app.world().insert_resource(std::move(grids));
    scatter = trees();
    scatter.grid = 0U;
    masked.sow(scatter);
    const auto west = masked.frame();
    const auto left = std::ranges::count_if(west, [](const auto& c) { return place(c).x < 0.0F; });
    CHECK(left > 100);
    CHECK(static_cast<std::ptrdiff_t>(west.size()) - left < left / 2);
}

TEST_CASE("scatter3d: clumps leave bare ground between them") {
    Game game;
    scatter3d::Scatter scatter = trees();
    scatter.spacing = 1.0F;
    scatter.clump = 15.0F;
    scatter.clump_share = 0.4F;
    game.sow(scatter);
    const std::size_t count = game.frame().size();
    CHECK(count > 1000U);
    CHECK(count < 4500U);
}

TEST_CASE("scatter3d: a Clearing is bare as long as it is there") {
    Game game;
    game.sow(trees());
    const std::size_t all = game.frame().size();
    const ge::ecs::Entity path = game.app.world().spawn();
    CHECK(game.app.world().insert(path, transform3d::Position{}));
    CHECK(game.app.world().insert(path, transform3d::Rotation{90.0F, 0.0F, 0.0F}));
    CHECK(game.app.world().insert(path, scatter3d::Clearing{6.0F, 60.0F, 8.0F, none}));
    const auto left = game.frame();
    CHECK(left.size() < all);
    CHECK(std::ranges::none_of(left, [](const auto& c) {
        const ge::Vec3 at = place(c);
        return ge::length(at) < 6.0F || (std::abs(at.x) < 4.0F && std::abs(at.z) < 30.0F);
    }));
    CHECK(game.app.world().insert(path, transform2d::Disabled{}));
    CHECK(game.frame().size() == all);
}

TEST_CASE("scatter3d: lighter models far away, none beyond the reach") {
    Game game;
    ge::app::View3D view;
    view.eye = {-40.0F, 2.0F, 0.0F};
    game.app.world().insert_resource(view);
    scatter3d::Scatter scatter = trees();
    scatter.lod = 15.0F;
    scatter.reach = 60.0F;
    game.sow(scatter);
    const auto drawn = game.frame();
    CHECK(!drawn.empty());
    for (const auto& command : drawn) {
        const float distance = ge::length(place(command) - view.eye);
        CHECK(distance <= 60.0F);
        CHECK(command.model == (distance < 15.0F ? 0 : (distance < 37.5F ? 1 : 2)));
    }
}

TEST_CASE("scatter3d: a hidden Scatter draws nothing, weights share the things out") {
    Game game;
    const ge::ecs::Entity entity = game.sow(trees());
    game.choice(3U, none, 3.0F);
    const auto drawn = game.frame();
    const auto stones = std::ranges::count_if(drawn, [](const auto& c) { return c.model == 3; });
    CHECK(stones > 250);
    CHECK(stones < 350);
    CHECK(game.app.world().insert(entity, transform2d::Hidden{}));
    CHECK(game.frame().empty());
}

TEST_CASE("scatter3d: prefabs are asked for once, with their place, turn and size") {
    Game game;
    std::vector<ge::app::SpawnRequest> asked;
    game.app.set_prefab_spawner([&asked](ge::app::App&, const ge::app::SpawnRequest& request) {
        asked.push_back(request);
    });
    ge::app::FieldTable table;
    for (const char* name : {"model3d.Model.scale", "transform3d.Position.x",
                             "transform3d.Position.y", "transform3d.Position.z"}) {
        table.entries.push_back({name, nullptr, ""});
    }
    game.app.world().insert_resource(std::move(table));
    scatter3d::Scatter scatter = trees();
    scatter.scale_low = 2.0F;
    scatter.scale_high = 2.0F;
    game.sow(scatter, none);
    game.choice(none, 5U, 1.0F);
    CHECK(game.frame().empty());
    CHECK(asked.size() > 100U); // the other choice, without model nor prefab, grows nothing
    CHECK(asked.size() < 300U);
    CHECK(asked.front().prefab == 5U);
    CHECK(asked.front().fields.size() == 4U);
    const std::pair<std::uint32_t, double> size{0U, 2.0};
    CHECK(asked.front().fields.back() == size);
    const std::size_t once = asked.size();
    CHECK(game.frame().empty());
    CHECK(asked.size() == once);
}

TEST_CASE("scatter3d: a solid Scatter stops the bodies at its trunks, and lets them between") {
    Game game;
    game.sow_trunks(0.5F, 5.0F, true);
    game.app.run_frames(2);
    const float stopped = game.walk_to(2.0F);
    CHECK(stopped > 1.0F);
    CHECK(stopped < 1.3F); // the trunk is at 2, 0.5 wide, the walker 0.3
    CHECK(game.walk_to(4.0F) > 11.0F);
    Game open;
    open.sow_trunks(0.5F, 5.0F, false);
    open.app.run_frames(2);
    CHECK(open.walk_to(2.0F) > 11.0F);
}

TEST_CASE("scatter3d: rays meet the trunks, and a Clearing takes them away") {
    Game game;
    const ge::ecs::Entity forest = game.sow_trunks(0.5F, 3.0F, true);
    game.app.run_frames(2);
    const auto look = [&game](float y) {
        return collision3d::raycast(game.app.world(), {0.0F, y, 2.0F}, {1.0F, 0.0F, 0.0F}, 30.0F)
            .value_or(collision3d::RayHit{});
    };
    const auto seen = look(1.5F);
    CHECK(seen.entity == forest);
    CHECK(std::abs(seen.distance - 1.5F) < 0.01F);
    CHECK(look(3.2F).entity.is_null()); // over their tops
    const ge::ecs::Entity camp = game.app.world().spawn();
    CHECK(game.app.world().insert(camp, transform3d::Position{2.0F, 0.0F, 2.0F}));
    CHECK(game.app.world().insert(camp, scatter3d::Clearing{1.0F, 0.0F, 0.0F, none}));
    game.app.run_frames(2);
    CHECK(std::abs(look(1.5F).distance - 5.5F) < 0.01F); // the next one
    CHECK(game.app.world().despawn(forest));
    game.app.run_frames(2);
    CHECK(look(1.5F).entity.is_null());
}

TEST_CASE("scatter3d: a thing flatter than a ball is a sunk one") {
    Game game;
    const ge::ecs::Entity rocks = game.sow_trunks(1.0F, 0.6F, true);
    game.app.run_frames(2);
    const auto* group = game.app.world().resource<transform3d::Obstacles>()->of(rocks);
    CHECK(group != nullptr);
    CHECK(group->things().size() == 400U);
    CHECK(group->things().front().reach == 0.0F);
    const auto down =
        collision3d::raycast(game.app.world(), {2.0F, 5.0F, 2.0F}, {0.0F, -1.0F, 0.0F}, 10.0F);
    CHECK(std::abs(down.value_or(collision3d::RayHit{}).distance - 4.4F) < 0.01F);
}
