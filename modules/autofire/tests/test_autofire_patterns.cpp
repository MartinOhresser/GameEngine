#include "ge/app/app.hpp"
#include "ge/app/spawn.hpp"
#include "ge/mod/autofire/autofire.gen.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/health/health.gen.hpp"
#include "ge/mod/path2d/path2d.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/ui/ui.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>
#include <memory>
#include <set>
#include <vector>

namespace {

namespace autofire = ge::mod::autofire;
namespace collision2d = ge::mod::collision2d;
namespace health = ge::mod::health;
namespace transform2d = ge::mod::transform2d;

using ge::app::SpawnRequest;
using ge::ecs::Entity;

// A shooter at (0, 0) whose shots are recorded.
struct Range {
    ge::app::App app;
    std::shared_ptr<std::vector<SpawnRequest>> shots =
        std::make_shared<std::vector<SpawnRequest>>();
    Entity gun;

    explicit Range(const autofire::AutoFire& setup) {
        transform2d::install(app);
        collision2d::install(app);
        ge::mod::sprite2d::install(app);
        ge::mod::text2d::install(app);
        ge::mod::tag::install(app);
        ge::mod::ui::install(app);
        health::install(app);
        ge::mod::path2d::install(app);
        autofire::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.set_prefab_spawner([shots = shots](ge::app::App&, const SpawnRequest& request) {
            shots->push_back(request);
        });
        gun = app.world().spawn();
        CHECK(app.world().insert(gun, transform2d::Position{}));
        CHECK(app.world().insert(gun, setup));
    }

    void enemy(float x, float y) {
        const Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Position{x, y}));
        CHECK(app.world().insert(entity, collision2d::Collider{10.0F, 10.0F, 2U, 0U, false}));
        CHECK(app.world().insert(entity, health::Health{}));
    }

    /// The way of a shot, in whole degrees.
    [[nodiscard]] int way(std::size_t index) const {
        const SpawnRequest& shot = shots->at(index);
        return static_cast<int>(std::lround(std::atan2(shot.vy, shot.vx) * 57.29578F));
    }
};

autofire::AutoFire gun_with(std::uint32_t aim) {
    autofire::AutoFire gun;
    gun.range = 0.0F;
    gun.cooldown = 9;
    gun.aim = aim;
    gun.projectile_speed = 100.0F;
    return gun;
}

} // namespace

TEST_CASE("autofire: count and spread fan a shot around its aim") {
    autofire::AutoFire gun = gun_with(0);
    gun.range = 100.0F;
    gun.count = 3;
    gun.spread = 20.0F;
    Range range(gun);
    range.enemy(0.0F, 50.0F);
    range.app.run_frames(1);
    REQUIRE(range.shots->size() == 3U);
    CHECK(range.way(0) == 70);
    CHECK(range.way(1) == 90);
    CHECK(range.way(2) == 110);
}

TEST_CASE("autofire: without a range nor a target, it fires the way the entity goes") {
    Range range(gun_with(1));
    CHECK(range.app.world().insert(range.gun, transform2d::Velocity{0.0F, -60.0F}));
    range.app.run_frames(1);
    REQUIRE(range.shots->size() == 1U);
    CHECK(range.way(0) == -90);
    range.app.world().get<transform2d::Velocity>(range.gun)->y = 0.0F;
    range.app.run_frames(10);
    REQUIRE(range.shots->size() == 2U);
    CHECK(range.way(1) == -90); // it stands still: the last way
}

TEST_CASE("autofire: a turning aim goes round, a random one goes anywhere") {
    autofire::AutoFire lighthouse = gun_with(3);
    lighthouse.turn = 30.0F;
    Range turning(lighthouse);
    turning.app.run_frames(21);
    REQUIRE(turning.shots->size() == 3U);
    CHECK(turning.way(0) == 30);
    CHECK(turning.way(2) == 90);

    Range anywhere(gun_with(2));
    anywhere.app.run_frames(200);
    std::set<int> ways;
    for (std::size_t i = 0; i < anywhere.shots->size(); ++i) {
        ways.insert(anywhere.way(i));
    }
    CHECK(ways.size() > 15U);
}

TEST_CASE("autofire: the shots of a burst follow each other before the cooldown") {
    autofire::AutoFire gun = gun_with(3);
    gun.burst = 3;
    gun.burst_ticks = 1;
    gun.cooldown = 50;
    Range range(gun);
    range.app.run_frames(10);
    CHECK(range.shots->size() == 3U);
    CHECK(range.app.world().get<autofire::AutoFire>(range.gun)->shots == 3U);
    range.app.run_frames(46);
    CHECK(range.shots->size() == 4U);
}

TEST_CASE("autofire: place creates on different targets, at random among them") {
    autofire::AutoFire gun = gun_with(0);
    gun.range = 200.0F;
    gun.place = true;
    gun.count = 3;
    gun.targeting = 5;
    Range range(gun);
    range.app.run_frames(1);
    CHECK(range.shots->empty()); // no one to strike
    range.enemy(50.0F, 0.0F);
    range.enemy(0.0F, 70.0F);
    range.enemy(900.0F, 0.0F);
    range.app.run_frames(1);
    REQUIRE(range.shots->size() == 2U); // only two within range
    CHECK(range.shots->at(0).x + range.shots->at(1).x == 50.0F);
    CHECK(range.shots->at(0).y + range.shots->at(1).y == 70.0F);
}

TEST_CASE("autofire: Gives set numbers of what their shooter makes, and owned links it") {
    autofire::AutoFire gun = gun_with(3);
    gun.owned = true;
    Range range(gun);
    CHECK(range.app.world().insert(range.gun, autofire::Give{7U, 2.5F}));
    const Entity part = range.app.world().spawn();
    CHECK(range.app.world().insert(part, autofire::Give{9U, 4.0F}));
    CHECK(range.app.world().insert(part, transform2d::Owner{range.gun.to_link()}));
    const Entity stranger = range.app.world().spawn();
    CHECK(range.app.world().insert(stranger, autofire::Give{11U, 1.0F}));
    range.app.run_frames(1);
    REQUIRE(range.shots->size() == 1U);
    const SpawnRequest& shot = range.shots->front();
    CHECK(shot.owner == range.gun.to_link());
    REQUIRE(shot.fields.size() == 2U);
    CHECK(shot.fields[0].first == 7U);
    CHECK(shot.fields[0].second == 2.5);
    CHECK(shot.fields[1].first == 9U);
}
