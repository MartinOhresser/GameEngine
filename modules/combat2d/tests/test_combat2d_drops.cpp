#include "ge/app/app.hpp"
#include "ge/app/spawn.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/combat2d/combat2d.gen.hpp"
#include "ge/mod/health/health.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>
#include <memory>
#include <vector>

namespace {

namespace collision2d = ge::mod::collision2d;
namespace combat2d = ge::mod::combat2d;
namespace health = ge::mod::health;
namespace transform2d = ge::mod::transform2d;

using ge::app::SpawnRequest;
using ge::ecs::Entity;

constexpr std::uint32_t monsters = 2U;

struct Arena {
    ge::app::App app;
    std::shared_ptr<std::vector<SpawnRequest>> made = std::make_shared<std::vector<SpawnRequest>>();

    Arena() {
        transform2d::install(app);
        collision2d::install(app);
        health::install(app);
        combat2d::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.set_prefab_spawner([made = made](ge::app::App&, const SpawnRequest& request) {
            made->push_back(request);
        });
    }

    Entity thing(float x, float y, std::uint32_t layer, float size = 10.0F) {
        const Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Position{x, y}));
        CHECK(app.world().insert(entity, transform2d::Velocity{}));
        CHECK(app.world().insert(entity, collision2d::Collider{size, size, layer, 0U, false}));
        return entity;
    }

    Entity monster(float x, float y, std::int32_t life = 100) {
        const Entity entity = thing(x, y, monsters);
        health::Health health;
        health.amount = life;
        health.max = life;
        CHECK(app.world().insert(entity, health));
        return entity;
    }

    std::int32_t life(Entity entity) { return app.world().get<health::Health>(entity)->amount; }
    const transform2d::Velocity& speed(Entity entity) {
        return *app.world().get<transform2d::Velocity>(entity);
    }
};

combat2d::DropItem leaves(std::uint32_t table, std::uint32_t prefab) {
    combat2d::DropItem item;
    item.table = table;
    item.prefab = prefab;
    return item;
}

} // namespace

TEST_CASE("combat2d: a round ContactDamage hurts in its disc, not in the corners of its box") {
    Arena arena;
    const Entity aura = arena.thing(0.0F, 0.0F, 1U, 100.0F);
    combat2d::ContactDamage source;
    source.round = true;
    source.cooldown = 100;
    CHECK(arena.app.world().insert(aura, source));
    const Entity side = arena.monster(48.0F, 0.0F);
    const Entity corner = arena.monster(45.0F, 45.0F);
    arena.app.run_frames(3);
    CHECK(arena.life(side) == 99);
    CHECK(arena.life(corner) == 100);
    CHECK(arena.app.world().get<combat2d::ContactDamage>(aura)->hits == 1U);
}

TEST_CASE("combat2d: scaled things reach as far as they are drawn big") {
    Arena arena;
    const Entity aura = arena.thing(0.0F, 0.0F, 1U, 20.0F);
    combat2d::ContactDamage source;
    source.scaled = true;
    CHECK(arena.app.world().insert(aura, source));
    const Entity far = arena.monster(40.0F, 0.0F);
    arena.app.run_frames(3);
    CHECK(arena.life(far) == 100);
    CHECK(arena.app.world().insert(aura, transform2d::Scale{4.0F}));
    arena.app.run_frames(1);
    CHECK(arena.life(far) < 100);
}

TEST_CASE("combat2d: a touch can throw and slow what it hurts") {
    Arena arena;
    const Entity wall = arena.thing(0.0F, 0.0F, 1U, 60.0F);
    combat2d::ContactDamage source;
    source.knock = 90.0F;
    source.speed_factor = 0.5F;
    source.speed_ticks = 30;
    source.cooldown = 100;
    CHECK(arena.app.world().insert(wall, source));
    const Entity monster = arena.monster(20.0F, 0.0F);
    arena.app.run_frames(1);
    CHECK(std::abs(arena.speed(monster).x - 90.0F) < 0.01F);
    REQUIRE(arena.app.world().get<transform2d::SpeedScale>(monster) != nullptr);
    CHECK(arena.app.world().get<transform2d::SpeedScale>(monster)->factor == 0.5F);
}

TEST_CASE("combat2d: a shot pushes what it hits along its flight, and leaves something there") {
    Arena arena;
    const Entity shot = arena.thing(0.0F, 0.0F, 4U);
    arena.app.world().get<transform2d::Velocity>(shot)->x = 60.0F;
    combat2d::Projectile bullet;
    bullet.knock = 50.0F;
    bullet.hit_prefab = 6U;
    CHECK(arena.app.world().insert(shot, bullet));
    const Entity monster = arena.monster(4.0F, 3.0F);
    arena.app.run_frames(1);
    CHECK(std::abs(arena.speed(monster).x - 50.0F) < 0.01F);
    CHECK(arena.speed(monster).y == 0.0F);
    REQUIRE(arena.made->size() == 1U);
    CHECK(arena.made->front().prefab == 6U);
    CHECK(arena.made->front().x == 1.0F);
}

TEST_CASE("combat2d: a blast throws away from its middle, as far as its scale says") {
    Arena arena;
    const Entity bomb = arena.thing(0.0F, 0.0F, 4U);
    combat2d::Projectile blast;
    blast.splash_radius = 20.0F;
    blast.scaled = true;
    blast.knock = 50.0F;
    CHECK(arena.app.world().insert(bomb, blast));
    CHECK(arena.app.world().insert(bomb, transform2d::Scale{2.0F}));
    arena.monster(1.0F, 0.0F);
    const Entity near = arena.monster(0.0F, 35.0F);
    const Entity far = arena.monster(0.0F, 45.0F);
    arena.app.run_frames(1);
    CHECK(arena.life(near) == 99);
    CHECK(arena.speed(near).y > 49.0F);
    CHECK(arena.life(far) == 100);
}

TEST_CASE("combat2d: what dies leaves the items of its table, once") {
    Arena arena;
    const Entity counter = arena.app.world().spawn();
    CHECK(arena.app.world().insert(counter, leaves(1U, 0xFFFFFFFFU)));
    combat2d::DropItem coins = leaves(1U, 8U);
    coins.count = 3;
    coins.scatter = 10.0F;
    CHECK(arena.app.world().insert(arena.app.world().spawn(), coins));
    CHECK(arena.app.world().insert(arena.app.world().spawn(), leaves(2U, 9U)));
    const Entity off = arena.app.world().spawn();
    CHECK(arena.app.world().insert(off, leaves(1U, 10U)));
    CHECK(arena.app.world().insert(off, transform2d::Disabled{}));
    const Entity monster = arena.monster(100.0F, 0.0F, 1);
    arena.app.world().get<health::Health>(monster)->despawn_on_zero = false;
    CHECK(arena.app.world().insert(monster, combat2d::Drop{1U, false}));
    arena.app.run_frames(2);
    CHECK(arena.made->empty());
    CHECK(arena.app.world().insert(monster, health::Damage{5}));
    arena.app.run_frames(5);
    REQUIRE(arena.made->size() == 3U);
    for (const SpawnRequest& coin : *arena.made) {
        CHECK(coin.prefab == 8U);
        CHECK(std::hypot(coin.x - 100.0F, coin.y) <= 10.01F);
    }
    CHECK(arena.app.world().get<combat2d::DropItem>(counter)->times == 1U);
}

TEST_CASE("combat2d: a rare item is left as often as its chance says") {
    Arena arena;
    combat2d::DropItem rare = leaves(0U, 8U);
    rare.chance = 0.25F;
    CHECK(arena.app.world().insert(arena.app.world().spawn(), rare));
    for (int i = 0; i < 400; ++i) {
        const Entity monster = arena.monster(0.0F, 0.0F, 1);
        CHECK(arena.app.world().insert(monster, combat2d::Drop{}));
        CHECK(arena.app.world().insert(monster, health::Damage{1}));
    }
    arena.app.run_frames(2);
    CHECK(arena.made->size() > 60U);
    CHECK(arena.made->size() < 140U);
}
