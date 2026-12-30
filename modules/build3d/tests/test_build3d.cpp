#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/spawn.hpp"
#include "ge/mod/build3d/build3d.gen.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/reserve/stock.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/terrain3d/terrain3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/ground.hpp"
#include "ge/mod/transform3d/obstacles.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>
#include <map>
#include <string>
#include <utility>
#include <vector>

namespace {

namespace build3d = ge::mod::build3d;
namespace collision3d = ge::mod::collision3d;
namespace reserve = ge::mod::reserve;
namespace tag = ge::mod::tag;
namespace terrain3d = ge::mod::terrain3d;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

constexpr std::uint32_t stone_tag = 91;
constexpr std::uint32_t water_tag = 0;
constexpr std::uint32_t wood = 0;
constexpr std::uint32_t stone = 1;

bool near(float a, float b) {
    return std::abs(a - b) < 1e-3F;
}

/// Flat ground at 0, and someone 2 above it who looks at it from there.
struct Scene {
    ge::app::App app;
    ge::ecs::Entity ground;
    ge::ecs::Entity eye;
    ge::ecs::Entity plan;
    std::vector<ge::app::SpawnRequest> asked;
    std::map<std::string, int> heard;

    Scene() {
        tag::install(app);
        transform2d::install(app);
        transform3d::install(app);
        terrain3d::install(app);
        reserve::install(app);
        collision3d::install(app);
        build3d::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.set_prefab_spawner([this](ge::app::App& /*app*/, const ge::app::SpawnRequest& request) {
            asked.push_back(request);
        });
        app.world().insert_resource(ge::app::ActionNames{
            {"open",  "close",      "next",     "previous", "place",  "left",     "right",
             "grid",  "placed",     "refused",  "bring",    "evolve", "demolish", "brought",
             "empty", "demolished", "supplied", "lacking",  "stage",  "built"}});
        ground = box({0.0F, -0.5F, 0.0F}, {100.0F, 1.0F, 100.0F});
        eye = app.world().spawn();
        CHECK(app.world().insert(eye, transform3d::Position{0.0F, 2.0F, 0.0F}));
        // Looking down at 4 in front.
        CHECK(app.world().insert(eye, transform3d::Rotation{0.0F, -26.565F, 0.0F}));
        build3d::Builder builder;
        builder.open_action = 0;
        builder.close_action = 1;
        builder.next = 2;
        builder.previous = 3;
        builder.place = 4;
        builder.turn_left = 5;
        builder.turn_right = 6;
        builder.grid_action = 7;
        builder.placed_action = 8;
        builder.refused_action = 9;
        CHECK(app.world().insert(eye, builder));
        plan = add_plan(0.0F, 7);
    }

    ge::ecs::Entity box(transform3d::Position at, collision3d::Box size) {
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, at));
        CHECK(app.world().insert(entity, size));
        CHECK(app.world().insert(entity, collision3d::Solid{}));
        return entity;
    }

    ge::ecs::Entity add_plan(float order, std::uint32_t prefab) {
        const ge::ecs::Entity entity = app.world().spawn();
        build3d::Plan item;
        item.order = order;
        item.prefab = prefab;
        item.width = 2.0F;
        item.depth = 2.0F;
        CHECK(app.world().insert(entity, item));
        return entity;
    }

    ge::ecs::Entity part(ge::ecs::Entity owner) {
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Owner{owner.to_link()}));
        return entity;
    }

    [[nodiscard]] build3d::Builder& builder() { return *app.world().get<build3d::Builder>(eye); }

    void run(int ticks) {
        for (int i = 0; i < ticks; ++i) {
            app.run_frames(1);
            const auto* actions = app.world().resource<ge::app::Actions>();
            for (const char* name : {"placed", "refused", "brought", "empty", "demolished",
                                     "supplied", "lacking", "stage", "built"}) {
                heard[name] += actions->pressed(name) ? 1 : 0;
            }
        }
    }

    void tap(const char* action) {
        run(1);
        app.world().resource<ge::app::Actions>()->raise(action);
        run(2);
    }

    [[nodiscard]] bool there(ge::ecs::Entity entity) {
        return !app.world().has<transform2d::Hidden>(entity);
    }
};

/// Someone with their hands in front of a site of two stages: 2 wood, then 1 stone; 3 of work.
struct Yard {
    Scene scene;
    ge::ecs::Entity site;
    ge::ecs::Entity stock;

    Yard() {
        auto& world = scene.app.world();
        site = world.spawn();
        CHECK(world.insert(site, transform3d::Position{0.0F, 0.0F, -3.0F}));
        CHECK(world.insert(site, collision3d::Box{2.0F, 2.0F, 2.0F}));
        CHECK(world.insert(site, collision3d::Solid{}));
        build3d::Site item;
        item.stages = 2;
        item.work = 3.0F;
        item.supplied_action = 16;
        item.lacking_action = 17;
        item.stage_action = 18;
        item.built_action = 19;
        CHECK(world.insert(site, item));
        CHECK(world.insert(scene.part(site), build3d::Supply{0, wood, 2.0F, 0.0F}));
        CHECK(world.insert(scene.part(site), build3d::Supply{1, stone, 1.0F, 0.0F}));
        build3d::Bringer hands;
        hands.action = 10;
        hands.evolve = 11;
        hands.demolish = 12;
        hands.rest = 0.1F;
        hands.range = 4.0F;
        hands.brought_action = 13;
        hands.empty_action = 14;
        hands.demolished_action = 15;
        CHECK(world.insert(scene.eye, hands));
        world.get<transform3d::Position>(scene.eye)->y = 0.5F;
        world.get<transform3d::Rotation>(scene.eye)->pitch = 0.0F;
        stock = add_stock(wood, 5.0F);
        static_cast<void>(add_stock(stone, 0.0F));
    }

    ge::ecs::Entity add_stock(std::uint32_t kind, float amount) {
        auto& world = scene.app.world();
        const ge::ecs::Entity entity = world.spawn();
        reserve::Reserve item;
        item.kind = kind;
        item.amount = amount;
        item.max = 10.0F;
        CHECK(world.insert(entity, item));
        return entity;
    }

    [[nodiscard]] build3d::Site& item() { return *scene.app.world().get<build3d::Site>(site); }

    void hold(const char* action, int ticks) {
        scene.app.world().resource<ge::app::LiveInput>()->set(action, 1.0F);
        scene.run(ticks);
        scene.app.world().resource<ge::app::LiveInput>()->set(action, 0.0F);
        scene.run(2);
    }
};

} // namespace

TEST_CASE("build3d: a plan stands where one looks, and is placed there") {
    Scene scene;
    scene.tap("open");
    CHECK(scene.builder().open);
    CHECK(scene.builder().plan == scene.plan.to_link());
    CHECK(scene.app.world().get<build3d::Plan>(scene.plan)->shown);
    CHECK(near(scene.builder().z, -4.0F));
    CHECK(near(scene.builder().y, 0.0F));
    CHECK(scene.builder().valid);
    scene.tap("place");
    CHECK(scene.heard["placed"] == 1);
    CHECK(!scene.builder().open);
    CHECK(scene.asked.size() == 1U);
    if (!scene.asked.empty()) {
        CHECK(scene.asked[0].prefab == 7U);
        CHECK(scene.asked[0].fields.size() == 4U);
        CHECK(std::abs(scene.asked[0].fields[2].second + 4.0) < 1e-3);
    }
    CHECK(scene.app.world().get<build3d::Plan>(scene.plan)->count == 1U);
    // Closed, place does nothing.
    scene.tap("place");
    CHECK(scene.asked.size() == 1U);
}

TEST_CASE("build3d: looking at the sky holds the plan at arm's length, on the ground") {
    Scene scene;
    scene.app.world().get<transform3d::Rotation>(scene.eye)->pitch = 0.0F;
    scene.tap("open");
    CHECK(scene.builder().valid);
    CHECK(near(scene.builder().y, 0.0F));
    CHECK(std::abs(scene.builder().z + 7.95F) < 1e-2F);
}

TEST_CASE("build3d: from plan to plan in their order, but those not learnt") {
    Scene scene;
    const ge::ecs::Entity last = scene.add_plan(2.0F, 8);
    const ge::ecs::Entity middle = scene.add_plan(1.0F, 9);
    const ge::ecs::Entity secret = scene.add_plan(3.0F, 10);
    CHECK(scene.app.world().insert(secret, transform2d::Disabled{}));
    scene.tap("open");
    CHECK(scene.builder().plans == 3U);
    scene.tap("next");
    CHECK(scene.builder().plan == middle.to_link());
    scene.tap("next");
    CHECK(scene.builder().plan == last.to_link());
    scene.tap("next");
    CHECK(scene.builder().plan == scene.plan.to_link());
    scene.tap("previous");
    CHECK(scene.builder().plan == last.to_link());
    scene.tap("close");
    CHECK(!scene.builder().open);
    CHECK(scene.builder().plan == 0U);
}

TEST_CASE("build3d: it turns freely, or by steps on the grid") {
    Scene scene;
    scene.app.world().get<transform3d::Position>(scene.eye)->x = 0.3F;
    scene.tap("open");
    scene.app.world().resource<ge::app::LiveInput>()->set("left", 1.0F);
    scene.run(30);
    scene.app.world().resource<ge::app::LiveInput>()->set("left", 0.0F);
    scene.run(1);
    CHECK(std::abs(scene.builder().yaw - 60.0F) < 3.0F);
    CHECK(near(scene.builder().x, 0.3F));
    scene.builder().grid = 2.0F;
    scene.tap("grid");
    CHECK(scene.builder().on_grid);
    CHECK(near(scene.builder().yaw, 45.0F));
    CHECK(near(scene.builder().x, 0.0F));
    CHECK(near(scene.builder().z, -4.0F));
    scene.tap("right");
    CHECK(near(scene.builder().yaw, 0.0F));
    scene.tap("right");
    CHECK(near(scene.builder().yaw, -45.0F));
}

TEST_CASE("build3d: it may not stand over a hole, on a steep place, in a wall or a body") {
    Scene scene;
    auto& world = scene.app.world();
    scene.tap("open");
    CHECK(scene.builder().why == 0U);

    // The edge of the ground.
    world.get<transform3d::Position>(scene.ground)->z = 45.5F;
    scene.run(1);
    CHECK(scene.builder().why == 1U);
    CHECK(!scene.builder().valid);
    scene.tap("place");
    CHECK(scene.heard["refused"] == 1);
    CHECK(scene.asked.empty());
    CHECK(scene.builder().open);
    world.get<transform3d::Position>(scene.ground)->z = 0.0F;

    // A step half a metre high under one side; the plan takes a small one.
    const ge::ecs::Entity step = scene.box({1.5F, 0.25F, -4.0F}, {2.0F, 0.5F, 4.0F});
    scene.run(1);
    CHECK(scene.builder().why == 2U);
    world.get<transform3d::Position>(step)->y = 0.0F;
    scene.run(1);
    CHECK(scene.builder().why == 0U);
    CHECK(near(scene.builder().y, 0.0F));
    CHECK(world.despawn(step));

    // A wall across it, turned; then beside it.
    const ge::ecs::Entity wall = scene.box({0.9F, 1.0F, -4.0F}, {0.2F, 2.0F, 3.0F});
    CHECK(world.insert(wall, transform3d::Rotation{20.0F, 0.0F, 0.0F}));
    scene.run(1);
    CHECK(scene.builder().why == 3U);
    world.get<transform3d::Position>(wall)->x = 1.75F;
    scene.run(1);
    CHECK(scene.builder().why == 0U);

    // Someone who stands there.
    const ge::ecs::Entity body = world.spawn();
    CHECK(world.insert(body, transform3d::Position{-1.1F, 0.9F, -4.0F}));
    CHECK(world.insert(body, transform3d::Velocity{}));
    CHECK(world.insert(body, collision3d::Capsule{0.3F, 1.8F}));
    scene.run(1);
    CHECK(scene.builder().why == 3U);
    world.get<transform3d::Position>(body)->x = -1.4F;
    scene.run(1);
    CHECK(scene.builder().why == 0U);
}

TEST_CASE("build3d: it may not stand on ground a Footprint takes, unless it is gone") {
    Scene scene;
    auto& world = scene.app.world();
    scene.tap("open");
    CHECK(scene.builder().why == 0U);
    // A fire beside the plot, not Solid: then on it.
    const ge::ecs::Entity fire = world.spawn();
    CHECK(world.insert(fire, transform3d::Position{2.0F, 0.0F, -4.0F}));
    CHECK(world.insert(fire, build3d::Footprint{1.0F, 1.0F}));
    scene.run(1);
    CHECK(scene.builder().why == 0U);
    world.get<transform3d::Position>(fire)->x = 1.4F;
    scene.run(1);
    CHECK(scene.builder().why == 3U);
    // A long thin thing, along the side of the plot: turned, it reaches into it.
    world.get<transform3d::Position>(fire)->x = 1.8F;
    CHECK(world.insert(fire, build3d::Footprint{0.4F, 2.4F}));
    scene.run(1);
    CHECK(scene.builder().why == 0U);
    CHECK(world.insert(fire, transform3d::Rotation{90.0F, 0.0F, 0.0F}));
    scene.run(1);
    CHECK(scene.builder().why == 3U);
    // Picked up (hidden), or far below, it takes nothing.
    CHECK(world.insert(fire, transform2d::Hidden{}));
    scene.run(1);
    CHECK(scene.builder().why == 0U);
    CHECK(world.remove<transform2d::Hidden>(fire));
    scene.run(1);
    CHECK(scene.builder().why == 3U);
    world.get<transform3d::Position>(fire)->y = -5.0F;
    scene.run(1);
    CHECK(scene.builder().why == 0U);
}

TEST_CASE("build3d: what a solid scatter sowed is in the way") {
    Scene scene;
    auto& world = scene.app.world();
    world.insert_resource(transform3d::Obstacles{});
    scene.tap("open");
    CHECK(scene.builder().why == 0U);
    const ge::ecs::Entity wood_of_trees = world.spawn();
    CHECK(world.insert(wood_of_trees, transform3d::Position{}));
    CHECK(world.insert(wood_of_trees, collision3d::Solid{}));
    world.resource<transform3d::Obstacles>()->set(
        wood_of_trees, {transform3d::Obstacle{{0.0F, 1.0F, -4.0F}, 0.3F, 0.7F}});
    scene.run(1);
    CHECK(scene.builder().why == 3U);
    world.resource<transform3d::Obstacles>()->set(
        wood_of_trees, {transform3d::Obstacle{{6.0F, 1.0F, -4.0F}, 0.3F, 0.7F}});
    scene.run(1);
    CHECK(scene.builder().why == 0U);
}

TEST_CASE("build3d: on a relief it looks at the ground all over, and stands where it is told") {
    Scene scene;
    auto& world = scene.app.world();
    // The flat ground is a relief now, with a hump that no corner of the plan is on.
    CHECK(world.despawn(scene.ground));
    const ge::ecs::Entity hills = world.spawn();
    terrain3d::Terrain terrain;
    terrain.width = 40.0F;
    terrain.depth = 40.0F;
    terrain.cell = 0.25F;
    CHECK(world.insert(hills, transform3d::Position{}));
    CHECK(world.insert(hills, terrain));
    CHECK(world.insert(hills, collision3d::Solid{}));
    const ge::ecs::Entity hump = world.spawn();
    terrain3d::Shape mound;
    mound.length_x = 1.0F;
    mound.length_z = 1.0F;
    mound.height = 0.6F;
    mound.flat = 0.6F;
    CHECK(world.insert(hump, transform3d::Position{0.5F, 0.0F, -3.5F}));
    CHECK(world.insert(hump, mound));
    // Pointed at a fixed place, whatever the ground does under the eye.
    scene.builder().on_grid = true;
    scene.builder().grid = 4.0F;
    scene.tap("open");
    CHECK(near(scene.builder().z, -4.0F));
    CHECK(scene.builder().why == 2U);

    auto& plan = *world.get<build3d::Plan>(scene.plan);
    plan.uneven = 0.7F;
    scene.run(1);
    CHECK(scene.builder().why == 0U);
    CHECK(near(scene.builder().y, 0.0F));
    plan.stand = 1.0F;
    scene.run(1);
    CHECK(near(scene.builder().y, 0.6F));
    plan.stand = 0.5F;
    scene.run(1);
    CHECK(near(scene.builder().y, 0.3F));

    // On a floor over the relief, only what comes out of it counts.
    const ge::ecs::Entity deck = scene.box({0.0F, 0.75F, -4.0F}, {6.0F, 0.1F, 4.0F});
    plan.uneven = 0.1F;
    scene.run(1);
    CHECK(scene.builder().why == 0U);
    CHECK(near(scene.builder().y, 0.8F));
    world.get<terrain3d::Shape>(hump)->height = 1.4F;
    scene.run(1);
    CHECK(scene.builder().why == 2U);
    CHECK(world.despawn(deck));

    // A cliff under a corner is uneven, not a hole.
    world.get<terrain3d::Shape>(hump)->height = 9.0F;
    world.get<transform3d::Position>(hump)->x = 1.0F;
    world.get<transform3d::Position>(hump)->z = -5.0F;
    scene.run(1);
    CHECK(scene.builder().why == 2U);
}

TEST_CASE("build3d: what is placed on a slope may level the ground at its own height") {
    Scene scene;
    auto& world = scene.app.world();
    CHECK(world.despawn(scene.ground));
    const ge::ecs::Entity hills = world.spawn();
    terrain3d::Terrain terrain;
    terrain.width = 40.0F;
    terrain.depth = 40.0F;
    terrain.cell = 0.5F;
    CHECK(world.insert(hills, transform3d::Position{}));
    CHECK(world.insert(hills, terrain));
    CHECK(world.insert(hills, collision3d::Solid{}));
    // A dune whose side goes up to the left.
    const ge::ecs::Entity dune = world.spawn();
    terrain3d::Shape side;
    side.length_x = 16.0F;
    side.length_z = 40.0F;
    side.height = 2.0F;
    side.flat = 0.0F;
    CHECK(world.insert(dune, transform3d::Position{-6.0F, 0.0F, -4.0F}));
    CHECK(world.insert(dune, side));
    auto& plan = *world.get<build3d::Plan>(scene.plan);
    plan.uneven = 1.0F;
    plan.stand = 0.5F;
    scene.tap("open");
    const build3d::Builder builder = scene.builder();
    CHECK(builder.why == 0U);
    const auto ground = [&](float dx) {
        return transform3d::ground_height(world, builder.x + dx, builder.z).value_or(-1.0F);
    };
    CHECK(ground(-1.0F) > builder.y + 0.1F);
    CHECK(ground(1.0F) < builder.y - 0.1F);

    const ge::ecs::Entity built = world.spawn();
    CHECK(world.insert(built, transform3d::Position{builder.x, builder.y, builder.z}));
    CHECK(world.insert(built, transform3d::Rotation{builder.yaw, 0.0F, 0.0F}));
    terrain3d::Shape level;
    level.mode = 3;
    level.length_x = 5.0F;
    level.length_z = 5.0F;
    level.height = 0.0F;
    level.flat = 0.7F;
    level.square = true;
    level.order = 1;
    level.from_self = true;
    CHECK(world.insert(built, level));
    scene.run(2);
    CHECK(near(ground(-1.0F), builder.y));
    CHECK(near(ground(1.0F), builder.y));
}

TEST_CASE("build3d: it keeps clear of the other sites, near what it needs, while some are left") {
    Scene scene;
    auto& world = scene.app.world();
    const ge::ecs::Entity other = world.spawn();
    CHECK(world.insert(other, transform3d::Position{3.2F, 0.0F, -4.0F}));
    build3d::Site site;
    site.width = 2.0F;
    site.depth = 4.0F;
    CHECK(world.insert(other, site));
    auto& plan = *world.get<build3d::Plan>(scene.plan);
    plan.gap = 1.0F;
    scene.tap("open");
    CHECK(scene.builder().why == 0U);
    // Turned a quarter, its long side comes too close.
    CHECK(world.insert(other, transform3d::Rotation{90.0F, 0.0F, 0.0F}));
    scene.run(1);
    CHECK(scene.builder().why == 4U);
    CHECK(world.despawn(other));

    world.get<build3d::Plan>(scene.plan)->near = water_tag;
    scene.run(1);
    CHECK(scene.builder().why == 5U);
    const ge::ecs::Entity water = world.spawn();
    CHECK(world.insert(water, tag::Tag{water_tag}));
    CHECK(world.insert(water, transform3d::Position{0.0F, 0.0F, -12.0F}));
    world.get<build3d::Plan>(scene.plan)->left = 1U;
    world.get<build3d::Builder>(scene.eye)->keep_open = true;
    scene.run(1);
    CHECK(scene.builder().why == 0U);
    scene.tap("place");
    CHECK(scene.builder().open);
    CHECK(scene.builder().why == 6U);
}

TEST_CASE("build3d: a ghost is green or red, and says why") {
    Scene scene;
    auto& world = scene.app.world();
    const auto add = [&](std::uint32_t when, std::uint32_t why) {
        const ge::ecs::Entity entity = scene.part(scene.plan);
        CHECK(world.insert(entity, transform3d::Position{}));
        build3d::Ghost ghost;
        ghost.when = when;
        ghost.why = why;
        ghost.y = 1.0F;
        ghost.z = 1.0F;
        CHECK(world.insert(entity, ghost));
        return entity;
    };
    const ge::ecs::Entity green = add(1, 0);
    const ge::ecs::Entity red = add(2, 0);
    const ge::ecs::Entity reason = add(0, 1);
    scene.run(2);
    CHECK(!scene.there(green) && !scene.there(red) && !scene.there(reason));
    scene.builder().yaw = 90.0F;
    scene.tap("open");
    CHECK(scene.there(green) && !scene.there(red) && !scene.there(reason));
    const auto& at = *world.get<transform3d::Position>(green);
    CHECK(near(at.x, 1.0F) && near(at.y, 1.0F) && near(at.z, -4.0F));
    CHECK(near(world.get<transform3d::Rotation>(green)->yaw, 90.0F));
    CHECK(world.despawn(scene.ground));
    scene.run(2);
    CHECK(!scene.there(green) && scene.there(red) && scene.there(reason));
    // One that belongs to no plan is there for them all; set aside, nothing is.
    const ge::ecs::Entity help = world.spawn();
    CHECK(world.insert(help, build3d::Ghost{}));
    CHECK(world.insert(scene.eye, transform2d::Disabled{}));
    scene.run(2);
    CHECK(!scene.there(red) && !scene.there(help));
    CHECK(world.remove<transform2d::Disabled>(scene.eye));
    scene.run(2);
    CHECK(scene.there(red) && scene.there(help));
    scene.tap("close");
    CHECK(!scene.there(red) && !scene.there(reason) && !scene.there(help));
}

TEST_CASE("build3d: a stage needs its supplies, then work") {
    Yard yard;
    auto& world = yard.scene.app.world();
    yard.scene.run(2);
    CHECK(world.get<build3d::Bringer>(yard.scene.eye)->site == yard.site.to_link());
    CHECK(yard.item().missing == 2.0F);
    // Work before the wood is there is lost.
    yard.item().effort = 2.0F;
    yard.scene.run(2);
    CHECK(yard.item().worked == 0.0F);
    CHECK(yard.scene.heard["lacking"] == 1);

    yard.hold("bring", 20);
    CHECK(yard.scene.heard["brought"] == 2);
    CHECK(yard.scene.heard["supplied"] == 1);
    CHECK(world.get<reserve::Reserve>(yard.stock)->amount == 3.0F);
    CHECK(yard.item().missing == 0.0F);
    yard.item().effort = 1.5F;
    yard.scene.run(2);
    CHECK(near(yard.item().stage_share, 0.5F));
    CHECK(near(yard.item().share, 0.25F));
    CHECK(yard.item().effort == 0.0F);
    yard.item().effort = 1.5F;
    yard.scene.run(2);
    CHECK(yard.item().stage == 1U);
    CHECK(yard.scene.heard["stage"] == 1);
    CHECK(yard.item().missing == 1.0F);

    // No stone yet.
    yard.hold("bring", 4);
    CHECK(yard.scene.heard["empty"] == 1);
    static_cast<void>(yard.add_stock(stone, 0.0F));
    world.each<reserve::Reserve>([](ge::ecs::Entity /*entity*/, reserve::Reserve& stock) {
        stock.amount = stock.kind == stone ? 4.0F : stock.amount;
    });
    yard.hold("bring", 10);
    yard.item().effort = 9.0F;
    yard.scene.run(2);
    CHECK(yard.item().built);
    CHECK(yard.item().share == 1.0F);
    CHECK(yard.scene.heard["built"] == 1);
    CHECK(yard.item().stage == 2U);
}

TEST_CASE("build3d: what a site lacks is told kind by kind, less what is carried") {
    Yard yard;
    auto& world = yard.scene.app.world();
    CHECK(world.insert(yard.scene.part(yard.site), build3d::Supply{1, wood, 6.0F, 0.0F}));
    const auto add = [&](std::uint32_t kind) {
        const ge::ecs::Entity entity = world.spawn();
        build3d::Shortage item;
        item.kind = kind;
        CHECK(world.insert(entity, item));
        return entity;
    };
    const ge::ecs::Entity of_wood = add(wood);
    const ge::ecs::Entity of_stone = add(stone);
    const ge::ecs::Entity of_all = add(0xFFFFFFFFU);
    const auto told = [&](ge::ecs::Entity entity, float needed, float lacking, float now) {
        const auto& item = *world.get<build3d::Shortage>(entity);
        return near(item.needed, needed) && near(item.lacking, lacking) &&
               near(item.lacking_now, now);
    };
    yard.scene.run(2);
    // 2 of wood then 6, with 5 carried; 1 stone at the second stage only.
    CHECK(told(of_wood, 8.0F, 3.0F, 0.0F));
    CHECK(told(of_stone, 1.0F, 1.0F, 0.0F));
    CHECK(told(of_all, 9.0F, 4.0F, 0.0F));
    CHECK(near(world.get<build3d::Shortage>(of_wood)->held, 5.0F));
    CHECK(near(world.get<build3d::Shortage>(of_stone)->held, 0.0F));
    CHECK(near(world.get<build3d::Shortage>(of_all)->held, 5.0F));
    CHECK(world.insert(yard.scene.eye, transform2d::Disabled{})); // who brings nothing now
    yard.scene.run(2);
    CHECK(told(of_all, 0.0F, 0.0F, 0.0F));
    CHECK(near(world.get<build3d::Shortage>(of_all)->held, 0.0F));
    CHECK(world.remove<transform2d::Disabled>(yard.scene.eye));
    yard.scene.run(2);
    yard.hold("bring", 20);
    CHECK(told(of_wood, 6.0F, 3.0F, 0.0F));
    yard.item().effort = 3.0F;
    yard.scene.run(2);
    CHECK(told(of_wood, 6.0F, 3.0F, 3.0F));
    CHECK(told(of_stone, 1.0F, 1.0F, 1.0F));

    // Seen through a Bringer by its tag, and through none but it.
    world.get<build3d::Shortage>(of_stone)->from = water_tag;
    yard.scene.run(2);
    CHECK(told(of_stone, 0.0F, 0.0F, 0.0F));
    CHECK(world.insert(yard.scene.eye, tag::Tag{water_tag}));
    yard.scene.run(2);
    CHECK(told(of_stone, 1.0F, 1.0F, 1.0F));
    // A kind the game does not count goes through; looking away, nothing is asked.
    world.each<reserve::Reserve>([](ge::ecs::Entity /*entity*/, reserve::Reserve& stock) {
        stock.kind = stock.kind == stone ? 7U : stock.kind;
    });
    yard.scene.run(2);
    CHECK(told(of_stone, 1.0F, 0.0F, 0.0F));
    world.get<transform3d::Rotation>(yard.scene.eye)->pitch = 80.0F;
    yard.scene.run(2);
    CHECK(told(of_all, 0.0F, 0.0F, 0.0F));
    // A Site named by its tag tells what it lacks wherever one looks.
    world.get<build3d::Shortage>(of_wood)->from = stone_tag;
    CHECK(world.insert(yard.site, tag::Tag{stone_tag}));
    yard.scene.run(2);
    CHECK(near(world.get<build3d::Shortage>(of_wood)->needed, 6.0F));
}

TEST_CASE("build3d: what a site stands over knows it, turned as the site is") {
    ge::app::App app;
    transform2d::install(app);
    transform3d::install(app);
    tag::install(app);
    reserve::install(app);
    ge::mod::collision3d::install(app);
    build3d::install(app);
    auto& world = app.world();
    const auto put = [&](float x, float z, float margin) {
        build3d::Covered setup;
        setup.margin = margin;
        return world.spawn_with(transform3d::Position{x, 7.0F, z}, setup);
    };
    const auto over = [&](ge::ecs::Entity entity) {
        return world.get<build3d::Covered>(entity)->over;
    };
    const ge::ecs::Entity along = put(12.5F, 20.0F, 0.0F);
    const ge::ecs::Entity across = put(10.0F, 22.5F, 0.0F);
    const ge::ecs::Entity beside = put(10.0F, 21.4F, 0.5F);
    app.run_frames(2);
    CHECK(!over(along));

    build3d::Site site;
    site.width = 6.0F;
    site.depth = 2.0F;
    const ge::ecs::Entity built =
        world.spawn_with(transform3d::Position{10.0F, 0.0F, 20.0F}, transform3d::Rotation{}, site);
    app.run_frames(2);
    CHECK(over(along));
    CHECK(!over(across));
    CHECK(over(beside));
    world.get<transform3d::Rotation>(built)->yaw = 90.0F;
    app.run_frames(2);
    CHECK(!over(along));
    CHECK(over(across));
    world.despawn(built);
    app.run_frames(2);
    CHECK(!over(across));
}

TEST_CASE("build3d: its parts are there from stage to stage") {
    Yard yard;
    auto& world = yard.scene.app.world();
    const auto add = [&](std::uint32_t first, std::uint32_t last, bool lacking) {
        const ge::ecs::Entity entity = yard.scene.part(yard.site);
        CHECK(world.insert(entity, build3d::InStage{first, last, lacking}));
        return entity;
    };
    const ge::ecs::Entity stakes = add(0, 0, false);
    const ge::ecs::Entity sign = add(0, 1, true);
    const ge::ecs::Entity frame = add(1, 0xFFFFFFFFU, false);
    yard.scene.run(3);
    CHECK(yard.scene.there(stakes) && yard.scene.there(sign) && !yard.scene.there(frame));
    CHECK(world.has<transform2d::Disabled>(frame));
    yard.hold("bring", 20);
    CHECK(!yard.scene.there(sign));
    yard.item().effort = 3.0F;
    yard.scene.run(3);
    CHECK(!yard.scene.there(stakes) && yard.scene.there(sign) && yard.scene.there(frame));
    CHECK(!world.has<transform2d::Disabled>(frame));
}

TEST_CASE("build3d: what is built makes way for its next version, turned the same") {
    Yard yard;
    auto& world = yard.scene.app.world();
    const ge::ecs::Entity roof = yard.scene.part(yard.site);
    CHECK(world.insert(yard.site, transform3d::Rotation{30.0F, 0.0F, 0.0F}));
    yard.item().into = 4;
    yard.scene.tap("evolve");
    CHECK(yard.scene.asked.empty());
    yard.item().stage = 2;
    yard.scene.run(2);
    CHECK(yard.item().built);
    yard.scene.tap("evolve");
    yard.scene.run(1);
    CHECK(!world.is_alive(yard.site));
    CHECK(!world.is_alive(roof));
    CHECK(yard.scene.asked.size() == 1U);
    if (!yard.scene.asked.empty()) {
        CHECK(yard.scene.asked[0].prefab == 4U);
        CHECK(std::abs(yard.scene.asked[0].fields[2].second + 3.0) < 1e-3);
        CHECK(std::abs(yard.scene.asked[0].fields[3].second - 30.0) < 1e-3);
    }
}

TEST_CASE("build3d: taken down, it gives a share back; a worker brings without a player") {
    Yard yard;
    auto& world = yard.scene.app.world();
    world.get<build3d::Bringer>(yard.scene.eye)->wanted = true;
    yard.scene.run(20);
    CHECK(world.get<reserve::Reserve>(yard.stock)->amount == 3.0F);
    CHECK(world.get<build3d::Bringer>(yard.scene.eye)->brought == 2.0F);
    yard.scene.tap("demolish");
    yard.scene.run(1);
    CHECK(!world.is_alive(yard.site));
    CHECK(world.get<reserve::Reserve>(yard.stock)->amount == 4.0F);
    CHECK(yard.scene.heard["demolished"] == 1);
    CHECK(world.get<build3d::Bringer>(yard.scene.eye)->site == 0U);
}

TEST_CASE("build3d: a site that does not work yet is not one for a Bringer") {
    Yard yard;
    auto& world = yard.scene.app.world();
    CHECK(world.insert(yard.site, transform2d::Disabled{}));
    world.get<build3d::Bringer>(yard.scene.eye)->wanted = true;
    yard.scene.run(20);
    CHECK(world.get<build3d::Bringer>(yard.scene.eye)->site == 0U);
    CHECK(world.get<build3d::Bringer>(yard.scene.eye)->brought == 0.0F);
    CHECK(world.remove<transform2d::Disabled>(yard.site));
    yard.scene.run(20);
    CHECK(world.get<build3d::Bringer>(yard.scene.eye)->site == yard.site.to_link());
    CHECK(world.get<build3d::Bringer>(yard.scene.eye)->brought == 2.0F);
}

TEST_CASE("build3d: a partial site is worked as far as what was brought allows") {
    Yard yard;
    yard.item().partial = true;
    yard.hold("bring", 1); // one wood of the two
    yard.item().effort = 10.0F;
    yard.scene.run(1);
    CHECK(near(yard.item().worked, 1.5F));
    CHECK(yard.scene.heard["lacking"] == 0);
    yard.item().effort = 1.0F;
    yard.scene.run(2);
    CHECK(near(yard.item().worked, 1.5F));
    CHECK(yard.scene.heard["lacking"] == 1);
    CHECK(yard.item().stage == 0U);
}

TEST_CASE("build3d: a Bringer with ahead brings for the stages to come, this one first") {
    Yard yard;
    auto& world = yard.scene.app.world();
    world.get<build3d::Bringer>(yard.scene.eye)->ahead = true;
    world.each<reserve::Reserve>([](ge::ecs::Entity /*entity*/, reserve::Reserve& stock) {
        if (stock.kind == stone) {
            stock.amount = 3.0F;
        }
    });
    yard.hold("bring", 60);
    CHECK(world.get<build3d::Bringer>(yard.scene.eye)->brought == 3.0F);
    CHECK(yard.item().missing == 0.0F);
    CHECK(yard.item().stage == 0U);
    CHECK(reserve::stock_of(world, wood)->amount == 3.0F);
    CHECK(reserve::stock_of(world, stone)->amount == 2.0F);
}

TEST_CASE("build3d: a Heap shows what lies on a site, and goes as it is used") {
    Yard yard;
    auto& world = yard.scene.app.world();
    const auto heap = [&](float above) {
        const ge::ecs::Entity entity = yard.scene.part(yard.site);
        build3d::Heap made;
        made.kind = wood;
        made.above = above;
        CHECK(world.insert(entity, made));
        return entity;
    };
    const ge::ecs::Entity first = heap(0.0F);
    const ge::ecs::Entity second = heap(1.0F);
    yard.scene.run(2);
    CHECK(!yard.scene.there(first));
    yard.hold("bring", 1);
    CHECK(yard.scene.there(first));
    CHECK(!yard.scene.there(second));
    yard.scene.run(10); // the hands rest between two loads
    yard.hold("bring", 1);
    CHECK(yard.scene.there(second));
    CHECK(world.get<build3d::Heap>(second)->amount == 2.0F);
    yard.item().effort = 1.5F; // half of the stage: half of the wood is in the walls
    yard.scene.run(2);
    CHECK(near(world.get<build3d::Heap>(first)->amount, 1.0F));
    CHECK(!yard.scene.there(second));
    yard.item().effort = 1.5F;
    yard.scene.run(2);
    CHECK(!yard.scene.there(first));
}

TEST_CASE("build3d: taken down, a Salvage gives back a share of all the stages done") {
    Yard yard;
    auto& world = yard.scene.app.world();
    build3d::Salvage rule;
    rule.low = 0.5F;
    rule.high = 0.5F;
    CHECK(world.insert(yard.site, rule));
    yard.item().stage = 2; // placed as built: it is made of all it asks for
    yard.scene.run(2);
    yard.scene.tap("demolish");
    CHECK(!world.is_alive(yard.site));
    CHECK(reserve::stock_of(world, wood)->amount == 6.0F);  // half of 2
    CHECK(reserve::stock_of(world, stone)->amount == 1.0F); // half of 1, rounded up
}

TEST_CASE("build3d: a whole Salvage gives back all that was not built with yet, and says so") {
    Yard yard;
    auto& world = yard.scene.app.world();
    build3d::Salvage rule;
    rule.low = 0.0F;
    rule.high = 0.0F;
    rule.whole = true;
    rule.action = 16;
    CHECK(world.insert(yard.site, rule));
    yard.item().stage = 1; // its first stage is done, of which nothing comes back
    CHECK(world.insert(yard.scene.part(yard.site), build3d::Supply{1, wood, 10.0F, 3.0F}));
    const float before = reserve::stock_of(world, wood)->amount;
    yard.scene.run(2);
    yard.scene.tap("demolish");
    CHECK(!world.is_alive(yard.site));
    CHECK(reserve::stock_of(world, wood)->amount == before + 3.0F);
    CHECK(yard.scene.heard["supplied"] == 1); // (the 16th: any action does)
}

TEST_CASE("build3d: a Salvage gives its carrier what it can bear, and the rest to the store") {
    Yard yard;
    auto& world = yard.scene.app.world();
    const auto made = [&world](auto... components) {
        const ge::ecs::Entity entity = world.spawn();
        CHECK((world.insert(entity, components) && ...));
        return entity;
    };
    constexpr std::uint32_t arms = 7;
    constexpr std::uint32_t pile = 8;
    const ge::ecs::Entity carried = made(tag::Tag{arms});
    CHECK(world.insert(carried, reserve::Load{3.0F}));
    reserve::Reserve held;
    held.kind = wood;
    held.amount = 0.0F;
    held.max = 100.0F;
    held.unit_weight = 1.0F;
    const ge::ecs::Entity in_arms = made(held, transform2d::Owner{carried.to_link()});
    const ge::ecs::Entity store = made(tag::Tag{pile});
    held.unit_weight = 0.0F;
    const ge::ecs::Entity in_store = made(held, transform2d::Owner{store.to_link()});
    build3d::Salvage rule;
    rule.low = 0.5F;
    rule.high = 0.5F;
    rule.work = 1.0F;
    rule.carrier = arms;
    rule.to = pile;
    CHECK(world.insert(yard.site, rule));
    // 10 more wood in its first stage: it is made of 12 wood and 1 stone.
    CHECK(world.insert(yard.scene.part(yard.site), build3d::Supply{0, wood, 10.0F, 0.0F}));
    yard.item().stage = 2;
    world.get<build3d::Salvage>(yard.site)->effort = 1.0F;
    yard.scene.run(2);
    CHECK(world.get<reserve::Reserve>(in_arms)->amount == 3.0F);  // all it may bear
    CHECK(world.get<reserve::Reserve>(in_store)->amount == 3.0F); // the rest of the 6
}

TEST_CASE("build3d: a Salvage is taken apart by work, and draws its share between its bounds") {
    Yard yard;
    auto& world = yard.scene.app.world();
    world.each<build3d::Supply>([](ge::ecs::Entity /*entity*/, build3d::Supply& supply) {
        if (supply.kind == wood) {
            supply.amount = 100.0F;
        }
    });
    world.each<reserve::Reserve>([](ge::ecs::Entity /*entity*/, reserve::Reserve& stock) {
        stock.amount = 0.0F;
        stock.max = 200.0F;
    });
    build3d::Salvage rule;
    rule.work = 2.0F;
    rule.action = 15;
    CHECK(world.insert(yard.site, rule));
    yard.item().stage = 2;
    world.get<build3d::Salvage>(yard.site)->effort = 1.0F;
    yard.scene.run(2);
    CHECK(world.is_alive(yard.site));
    world.get<build3d::Salvage>(yard.site)->effort = 1.0F;
    yard.scene.run(2);
    CHECK(!world.is_alive(yard.site));
    CHECK(yard.scene.heard["demolished"] == 1);
    const float back = reserve::stock_of(world, wood)->amount;
    CHECK(back >= 20.0F);
    CHECK(back <= 50.0F);
}

namespace {

constexpr std::uint32_t hearth = 3; // a kind of Mount

/// The yard's site, built, with a place to add something to it, and the plan that goes there.
struct Upgrade {
    Yard yard;
    ge::ecs::Entity mount;

    Upgrade() {
        auto& world = yard.scene.app.world();
        yard.item().stage = 2;
        mount = yard.scene.part(yard.site);
        build3d::Mount place;
        place.kind = hearth;
        place.y = 1.0F;
        place.yaw = 90.0F;
        CHECK(world.insert(mount, place));
        world.get<build3d::Plan>(yard.scene.plan)->on = hearth;
        build3d::Builder& builder = yard.scene.builder();
        builder.range = 4.0F;
        builder.keep_open = true;
        yard.scene.run(2);
    }
    build3d::Mount& place() { return *yard.scene.app.world().get<build3d::Mount>(mount); }
    /// What the spawner would make of a placing: a Site of one stage (4 wood) on the Mount.
    ge::ecs::Entity add(std::uint32_t stages_done) {
        auto& world = yard.scene.app.world();
        const ge::ecs::Entity added = world.spawn();
        build3d::Site item;
        item.stages = 1;
        item.work = 1.0F;
        item.stage = stages_done;
        CHECK(world.insert(added, item));
        CHECK(world.insert(added, transform3d::Position{0.0F, 1.0F, -3.0F}));
        CHECK(world.insert(added, transform2d::Owner{mount.to_link()}));
        CHECK(world.insert(yard.scene.part(added), build3d::Supply{0, wood, 4.0F, 0.0F}));
        yard.scene.run(2);
        return added;
    }
    build3d::Salvage& all_back() {
        build3d::Salvage rule;
        rule.low = 1.0F;
        rule.high = 1.0F;
        rule.work = 1.0F;
        rule.whole = true;
        auto& world = yard.scene.app.world();
        CHECK(world.insert(yard.site, rule));
        return *world.get<build3d::Salvage>(yard.site);
    }
};

} // namespace

TEST_CASE("build3d: a plan with on goes only on a built Site that has room for it") {
    Upgrade up;
    const build3d::Builder& builder = up.yard.scene.builder();
    up.yard.scene.tap("open");
    CHECK(builder.valid);
    CHECK(near(builder.z, -3.0F)); // on the site, not on the ground pointed at
    CHECK(near(builder.y, 1.0F));
    CHECK(near(builder.yaw, 90.0F));
    up.yard.scene.tap("place");
    CHECK(up.yard.scene.asked.size() == 1U);
    CHECK(up.yard.scene.asked[0].owner == up.mount.to_link());

    up.add(0);
    CHECK(up.place().taken);
    CHECK(!up.place().built);
    CHECK(!builder.valid);
    CHECK(builder.why == 8U); // it has one

    up.yard.item().stage = 0;
    up.yard.item().built = false;
    up.yard.scene.run(2);
    CHECK(builder.why == 7U); // nothing built here takes it
}

TEST_CASE("build3d: a plan with on finds nothing where no Mount of its kind is") {
    Upgrade up;
    const build3d::Builder& builder = up.yard.scene.builder();
    up.place().kind = hearth + 1U;
    up.yard.scene.tap("open");
    CHECK(builder.why == 7U);
    CHECK(!builder.valid);
    up.yard.scene.tap("place");
    CHECK(up.yard.scene.asked.empty());
}

TEST_CASE("build3d: an addition being built is what one brings to, and is given up alone") {
    Upgrade up;
    static_cast<void>(up.all_back());
    auto& world = up.yard.scene.app.world();
    const ge::ecs::Entity added = up.add(0);
    build3d::Bringer& hands = *world.get<build3d::Bringer>(up.yard.scene.eye);
    CHECK(hands.site == added.to_link());
    hands.wanted = true;
    up.yard.scene.run(20);
    CHECK(reserve::stock_of(world, wood)->amount == 1.0F); // 5, 4 of them laid on it
    world.get<build3d::Bringer>(up.yard.scene.eye)->wanted = false;
    up.yard.scene.tap("demolish");
    CHECK(!world.is_alive(added));
    CHECK(world.is_alive(up.yard.site));
    CHECK(reserve::stock_of(world, wood)->amount == 5.0F);
}

TEST_CASE("build3d: a blow on a built Site works on its addition, which comes down with it") {
    Upgrade up;
    static_cast<void>(up.all_back());
    auto& world = up.yard.scene.app.world();
    const ge::ecs::Entity added = up.add(0);
    world.each<build3d::Supply>([](ge::ecs::Entity /*entity*/, build3d::Supply& supply) {
        supply.brought = supply.amount;
    });
    up.yard.item().effort = 1.0F; // on the Site under it
    up.yard.scene.run(3);
    CHECK(world.get<build3d::Site>(added)->built);
    CHECK(up.place().built);

    reserve::stock_of(world, wood)->amount = 0.0F;
    reserve::stock_of(world, wood)->max = 100.0F;
    CHECK(world.insert(added, build3d::Salvage{}));
    world.get<build3d::Salvage>(added)->effort = 1.0F; // a blow on the addition
    up.yard.scene.run(3);
    CHECK(!world.is_alive(added));
    CHECK(!world.is_alive(up.yard.site));
    // The Site's 2 wood come back, and a share of the 4 of its addition (which has its own rule).
    const float back = reserve::stock_of(world, wood)->amount;
    CHECK(back >= 2.0F);
    CHECK(back <= 4.0F);
}
