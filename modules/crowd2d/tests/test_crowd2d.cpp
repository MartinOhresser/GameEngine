#include "ge/app/app.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/crowd2d/crowd2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>
#include <vector>

namespace {

namespace collision2d = ge::mod::collision2d;
namespace crowd2d = ge::mod::crowd2d;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;

using ge::ecs::Entity;

constexpr std::uint32_t danger_layer = 2U;
constexpr std::uint32_t goal_tag = 1U;
constexpr std::uint32_t home_tag = 2U;

struct Scene {
    ge::app::App app;

    Scene() {
        transform2d::install(app);
        collision2d::install(app);
        tag::install(app);
        crowd2d::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
    }

    template <typename... Components>
    Entity spawn(float x, float y, Components... components) {
        const Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Position{x, y}));
        CHECK((app.world().insert(entity, components) && ...));
        return entity;
    }

    const transform2d::Position& at(Entity entity) {
        return *app.world().get<transform2d::Position>(entity);
    }
    const transform2d::Velocity& speed(Entity entity) {
        return *app.world().get<transform2d::Velocity>(entity);
    }

    float apart(Entity a, Entity b) { return std::hypot(at(a).x - at(b).x, at(a).y - at(b).y); }
};

crowd2d::Apart body(float radius, float weight = 1.0F) {
    crowd2d::Apart apart;
    apart.radius = radius;
    apart.weight = weight;
    return apart;
}

crowd2d::Weave runner() {
    crowd2d::Weave weave;
    weave.away = danger_layer;
    weave.turn = 1.0F;
    return weave;
}

collision2d::Collider threat() {
    return {10.0F, 10.0F, danger_layer, 0U, false};
}

} // namespace

TEST_CASE("crowd2d: two bodies that overlap end up side by side") {
    Scene scene;
    const Entity a = scene.spawn(0.0F, 0.0F, body(10.0F));
    const Entity b = scene.spawn(4.0F, 0.0F, body(10.0F));
    scene.app.run_frames(60);
    CHECK(scene.apart(a, b) > 19.5F);
    CHECK(std::abs(scene.at(a).x + scene.at(b).x - 4.0F) < 0.01F); // each made up half
}

TEST_CASE("crowd2d: a heap in a single point spreads out") {
    Scene scene;
    std::vector<Entity> heap;
    heap.reserve(12);
    for (int i = 0; i < 12; ++i) {
        heap.push_back(scene.spawn(100.0F, 100.0F, body(10.0F)));
    }
    scene.app.run_frames(240);
    for (std::size_t i = 0; i < heap.size(); ++i) {
        for (std::size_t j = i + 1; j < heap.size(); ++j) {
            CHECK(scene.apart(heap[i], heap[j]) > 15.0F);
        }
    }
}

TEST_CASE("crowd2d: the heavier body moves less") {
    Scene scene;
    const Entity heavy = scene.spawn(0.0F, 0.0F, body(10.0F, 9.0F));
    const Entity light = scene.spawn(10.0F, 0.0F, body(10.0F));
    scene.app.run_frames(60);
    CHECK(std::abs(scene.at(heavy).x) < 1.1F);
    CHECK(scene.at(light).x > 18.0F);
}

TEST_CASE("crowd2d: other groups, Disabled bodies and those without a radius are left alone") {
    Scene scene;
    crowd2d::Apart other = body(10.0F);
    other.group = 2U;
    crowd2d::Apart mine = body(10.0F);
    mine.group = 1U;
    const Entity a = scene.spawn(0.0F, 0.0F, mine);
    scene.spawn(1.0F, 0.0F, other);
    scene.spawn(1.0F, 0.0F, mine, transform2d::Disabled{});
    scene.spawn(1.0F, 0.0F, body(0.0F));
    scene.app.run_frames(10);
    CHECK(scene.at(a).x == 0.0F);
}

TEST_CASE("crowd2d: a Weave leaves what threatens it, and stops when nothing does") {
    Scene scene;
    const Entity self = scene.spawn(0.0F, 0.0F, transform2d::Velocity{}, runner());
    const Entity wolf = scene.spawn(50.0F, 0.0F, threat());
    scene.app.run_frames(1);
    CHECK(scene.speed(self).x < -99.0F);
    CHECK(scene.app.world().get<crowd2d::Weave>(self)->danger > 0.0F);
    CHECK(scene.app.world().despawn(wolf));
    scene.app.run_frames(2);
    CHECK(scene.speed(self).x == 0.0F);
}

TEST_CASE("crowd2d: a Weave goes to the nearest thing it wants, around what is in the way") {
    Scene scene;
    crowd2d::Weave weave = runner();
    weave.toward = goal_tag;
    weave.away_reach = 80.0F;
    const Entity self = scene.spawn(0.0F, 0.0F, transform2d::Velocity{}, weave, tag::Tag{home_tag});
    const Entity goal = scene.spawn(300.0F, 0.0F, tag::Tag{goal_tag});
    const Entity rock = scene.spawn(150.0F, 5.0F, threat());
    float closest = 1000.0F;
    float reached = 1000.0F;
    for (int i = 0; i < 400; ++i) {
        scene.app.run_frames(1);
        closest = std::min(closest, scene.apart(self, rock));
        reached = std::min(reached, scene.apart(self, goal));
    }
    CHECK(reached < 10.0F);
    CHECK(closest > 25.0F);
}

TEST_CASE("crowd2d: a Weave comes back when it is further than its leash") {
    Scene scene;
    crowd2d::Weave weave = runner();
    weave.home = home_tag;
    weave.leash = 100.0F;
    scene.spawn(0.0F, 0.0F, tag::Tag{home_tag});
    const Entity self = scene.spawn(300.0F, 0.0F, transform2d::Velocity{}, weave);
    const Entity frozen =
        scene.spawn(300.0F, 0.0F, transform2d::Velocity{}, weave, transform2d::Disabled{});
    scene.app.run_frames(150);
    CHECK(scene.at(self).x < 110.0F);
    CHECK(scene.at(frozen).x == 300.0F);
}
