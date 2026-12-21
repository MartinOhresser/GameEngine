#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/spawn.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/waves/waves.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>
#include <memory>
#include <vector>

namespace {

namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;
namespace waves = ge::mod::waves;

using ge::ecs::Entity;

constexpr std::uint32_t middle_tag = 4U;

// A controller that creates on a ring around a tagged entity at (1000, 0), from the first ticks.
struct Arena {
    ge::app::App app;
    std::shared_ptr<std::vector<Entity>> made = std::make_shared<std::vector<Entity>>();
    Entity middle;
    Entity controller;

    explicit Arena(waves::WaveController setup = {}) {
        transform2d::install(app);
        tag::install(app);
        waves::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::ActionNames{{"go"}});
        app.set_prefab_spawner(
            [made = made](ge::app::App& game, const ge::app::SpawnRequest& request) {
                const Entity entity = game.world().spawn();
                CHECK(game.world().insert(entity, transform2d::Position{request.x, request.y}));
                CHECK(game.world().insert(entity, transform2d::Owner{request.owner}));
                made->push_back(entity);
            });
        middle = app.world().spawn();
        CHECK(app.world().insert(middle, transform2d::Position{1000.0F, 0.0F}));
        CHECK(app.world().insert(middle, tag::Tag{middle_tag}));
        controller = app.world().spawn();
        setup.start_action = 0;
        setup.around = middle_tag;
        setup.ring_min = 100.0F;
        setup.ring_max = 120.0F;
        CHECK(app.world().insert(controller, setup));
        app.world().resource<ge::app::Actions>()->raise("go");
    }

    waves::WaveGroup& group(std::uint32_t count, std::uint32_t batch) {
        const Entity entity = app.world().spawn();
        waves::WaveGroup setup;
        setup.count = count;
        setup.batch = batch;
        setup.interval_ticks = 10;
        CHECK(app.world().insert(entity, setup));
        return *app.world().get<waves::WaveGroup>(entity);
    }

    float away(Entity entity) {
        const auto* at = app.world().get<transform2d::Position>(entity);
        return std::hypot(at->x - 1000.0F, at->y);
    }
};

} // namespace

TEST_CASE("waves: around a tagged entity, things come from a ring") {
    Arena arena;
    arena.group(20, 1);
    arena.app.run_frames(300);
    REQUIRE(arena.made->size() == 20U);
    float left = 0.0F;
    float right = 0.0F;
    for (const Entity entity : *arena.made) {
        CHECK(arena.away(entity) > 99.9F);
        CHECK(arena.away(entity) < 120.1F);
        const float x = arena.app.world().get<transform2d::Position>(entity)->x - 1000.0F;
        left = std::min(left, x);
        right = std::max(right, x);
    }
    CHECK(left < -20.0F); // from every side
    CHECK(right > 20.0F);
}

TEST_CASE("waves: a batch comes at once, spread over its arc, the last one smaller") {
    Arena arena;
    waves::WaveGroup& group = arena.group(10, 4);
    group.arc = 360.0F;
    arena.app.run_frames(5);
    REQUIRE(arena.made->size() == 4U);
    // Over a whole turn, the four stand at right angles: their directions add up to nothing.
    float x = 0.0F;
    float y = 0.0F;
    for (const Entity entity : *arena.made) {
        const auto* at = arena.app.world().get<transform2d::Position>(entity);
        x += (at->x - 1000.0F) / arena.away(entity);
        y += at->y / arena.away(entity);
    }
    CHECK(std::hypot(x, y) < 0.01F);
    arena.app.run_frames(30);
    CHECK(arena.made->size() == 10U);
}

TEST_CASE("waves: a pack without an arc stays together, scattered a little") {
    Arena arena;
    waves::WaveGroup& group = arena.group(8, 8);
    group.scatter = 15.0F;
    arena.app.run_frames(5);
    REQUIRE(arena.made->size() == 8U);
    const auto* first = arena.app.world().get<transform2d::Position>(arena.made->front());
    for (const Entity entity : *arena.made) {
        const auto* at = arena.app.world().get<transform2d::Position>(entity);
        CHECK(std::hypot(at->x - first->x, at->y - first->y) < 51.0F); // 2 × 15, and the ring's 20
    }
}

TEST_CASE("waves: with most, what is due waits until there is room") {
    waves::WaveController setup;
    setup.most = 3;
    Arena arena(setup);
    arena.group(5, 2);
    arena.app.run_frames(100);
    CHECK(arena.made->size() == 3U);
    CHECK(arena.app.world().get<waves::WaveController>(arena.controller)->alive == 3U);
    CHECK(arena.app.world().despawn(arena.made->front()));
    arena.app.run_frames(5);
    CHECK(arena.made->size() == 4U);
}

TEST_CASE("waves: with recall, what is left behind comes back on the ring") {
    waves::WaveController setup;
    setup.recall = 200.0F;
    Arena arena(setup);
    arena.group(1, 1);
    arena.app.run_frames(5);
    REQUIRE(arena.made->size() == 1U);
    arena.app.world().get<transform2d::Position>(arena.middle)->x = 2000.0F;
    arena.app.run_frames(1);
    const auto* at = arena.app.world().get<transform2d::Position>(arena.made->front());
    CHECK(std::abs(std::hypot(at->x - 2000.0F, at->y) - 110.0F) < 10.1F);
}

TEST_CASE("waves: without its middle, the controller creates at its fixed point") {
    waves::WaveController setup;
    setup.spawn_x = 7.0F;
    Arena arena(setup);
    CHECK(arena.app.world().despawn(arena.middle));
    arena.group(1, 1);
    arena.app.run_frames(5);
    REQUIRE(arena.made->size() == 1U);
    CHECK(arena.app.world().get<transform2d::Position>(arena.made->front())->x == 7.0F);
}

TEST_CASE("waves: a group with from comes from the entity that answers to it") {
    constexpr std::uint32_t gate_tag = 5U;
    Arena arena;
    const Entity gate = arena.app.world().spawn();
    CHECK(arena.app.world().insert(gate, transform2d::Position{-300.0F, 50.0F}));
    CHECK(arena.app.world().insert(gate, tag::Tag{gate_tag}));
    arena.group(1, 1).from = gate_tag;
    arena.app.run_frames(5);
    REQUIRE(arena.made->size() == 1U);
    const auto* at = arena.app.world().get<transform2d::Position>(arena.made->front());
    CHECK(at->x == -300.0F); // at the gate, not on the controller's ring
    CHECK(at->y == 50.0F);
}

TEST_CASE("waves: the groups of one wave may come from different places") {
    constexpr std::uint32_t gate_tag = 5U;
    Arena arena;
    const Entity gate = arena.app.world().spawn();
    CHECK(arena.app.world().insert(gate, transform2d::Position{-300.0F, 50.0F}));
    CHECK(arena.app.world().insert(gate, tag::Tag{gate_tag}));
    arena.group(1, 1).from = gate_tag;
    arena.group(1, 1);
    arena.app.run_frames(5);
    REQUIRE(arena.made->size() == 2U);
    int at_gate = 0;
    int on_ring = 0;
    for (const Entity entity : *arena.made) {
        at_gate += arena.app.world().get<transform2d::Position>(entity)->x == -300.0F ? 1 : 0;
        on_ring += arena.away(entity) < 120.1F ? 1 : 0;
    }
    CHECK(at_gate == 1);
    CHECK(on_ring == 1);
}

TEST_CASE("waves: while nobody answers to from, the group comes from the controller") {
    Arena arena;
    arena.group(1, 1).from = 6U; // nobody has this tag
    arena.app.run_frames(5);
    REQUIRE(arena.made->size() == 1U);
    CHECK(arena.away(arena.made->front()) > 99.9F);
    CHECK(arena.away(arena.made->front()) < 120.1F);
}
