#include "ge/app/app.hpp"
#include "ge/mod/follow2d/follow2d.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>

namespace {

namespace follow2d = ge::mod::follow2d;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;

using ge::ecs::Entity;

constexpr std::uint32_t prey_tag = 2U;

struct Scene {
    ge::app::App app;
    Entity prey;

    Scene() {
        transform2d::install(app);
        tag::install(app);
        ge::mod::sprite2d::install(app);
        follow2d::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        prey = app.world().spawn();
        CHECK(app.world().insert(prey, transform2d::Position{600.0F, 0.0F}));
        CHECK(app.world().insert(prey, tag::Tag{prey_tag}));
    }

    template <typename Component>
    Entity mover(Component component) {
        const Entity entity = app.world().spawn();
        component.target = prey_tag;
        CHECK(app.world().insert(entity, transform2d::Position{}));
        CHECK(app.world().insert(entity, transform2d::Velocity{}));
        CHECK(app.world().insert(entity, component));
        return entity;
    }

    const transform2d::Position& at(Entity entity) {
        return *app.world().get<transform2d::Position>(entity);
    }
    const transform2d::Velocity& speed(Entity entity) {
        return *app.world().get<transform2d::Velocity>(entity);
    }
};

follow2d::Chase chase_at(float speed) {
    follow2d::Chase chase;
    chase.speed = speed;
    return chase;
}

bool near(float a, float b, float within = 0.05F) {
    return std::abs(a - b) < within;
}

} // namespace

TEST_CASE("follow2d: a Chase goes at the same speed from far and from near") {
    Scene scene;
    const Entity hunter = scene.mover(chase_at(60.0F));
    scene.app.run_frames(60);
    CHECK(near(scene.at(hunter).x, 60.0F));
    scene.app.run_frames(480); // 9 seconds: 540 units in all
    CHECK(near(scene.at(hunter).x, 540.0F, 0.5F));
}

TEST_CASE("follow2d: a Chase stops near its target, and only goes within its reach") {
    Scene scene;
    follow2d::Chase archer = chase_at(120.0F);
    archer.stop = 100.0F;
    const Entity stopped = scene.mover(archer);
    follow2d::Chase blind = chase_at(120.0F);
    blind.reach = 300.0F;
    const Entity still = scene.mover(blind);
    scene.app.run_frames(600);
    CHECK(near(scene.at(stopped).x, 500.0F, 3.0F));
    CHECK(scene.speed(stopped).x == 0.0F);
    CHECK(scene.at(still).x == 0.0F);
}

TEST_CASE("follow2d: with accel, a blow wears off little by little") {
    Scene scene;
    follow2d::Chase chase = chase_at(60.0F);
    chase.accel = 600.0F; // 10 units a second each tick
    const Entity hunter = scene.mover(chase);
    scene.app.world().get<transform2d::Velocity>(hunter)->x = -100.0F;
    scene.app.run_frames(1);
    CHECK(near(scene.speed(hunter).x, -90.0F));
    scene.app.run_frames(20);
    CHECK(near(scene.speed(hunter).x, 60.0F));
}

TEST_CASE("follow2d: a Chase that sways still arrives, but not straight") {
    Scene scene;
    follow2d::Chase chase = chase_at(60.0F);
    chase.sway = 40.0F;
    const Entity hunter = scene.mover(chase);
    float strayed = 0.0F;
    for (int i = 0; i < 300; ++i) {
        scene.app.run_frames(1);
        strayed = std::max(strayed, std::abs(scene.at(hunter).y));
    }
    CHECK(strayed > 2.0F);
    CHECK(scene.at(hunter).x > 200.0F);
}

TEST_CASE("follow2d: a Chase that rushes waits, then charges straight ahead") {
    Scene scene;
    follow2d::Chase chase = chase_at(30.0F);
    chase.rush_every = 1.0F;
    chase.rush_pause = 0.5F;
    chase.rush_time = 0.5F;
    chase.rush_speed = 300.0F;
    const Entity bull = scene.mover(chase);
    scene.app.run_frames(75);
    CHECK(scene.speed(bull).x == 0.0F); // it stands before the charge
    scene.app.run_frames(20);
    CHECK(near(scene.speed(bull).x, 300.0F));
    CHECK(scene.app.world().get<follow2d::Chase>(bull)->rushing);
    // The target steps aside: the charge goes on the way it began.
    scene.app.world().get<transform2d::Position>(scene.prey)->y = 400.0F;
    scene.app.run_frames(3);
    CHECK(near(scene.speed(bull).y, 0.0F));
    scene.app.run_frames(40);
    CHECK(scene.speed(bull).y > 10.0F); // and the hunt starts again
}

TEST_CASE("follow2d: a Chase stands still without its target, and does nothing when Disabled") {
    Scene scene;
    const Entity hunter = scene.mover(chase_at(60.0F));
    const Entity frozen = scene.mover(chase_at(60.0F));
    CHECK(scene.app.world().insert(frozen, transform2d::Disabled{}));
    scene.app.run_frames(10);
    CHECK(scene.at(hunter).x > 5.0F);
    CHECK(scene.at(frozen).x == 0.0F);
    CHECK(scene.app.world().despawn(scene.prey));
    scene.app.run_frames(1);
    CHECK(scene.speed(hunter).x == 0.0F);
}

TEST_CASE("follow2d: the Orbits of a ring are spread evenly around their target") {
    Scene scene;
    follow2d::Orbit orbit;
    orbit.radius = 50.0F;
    orbit.speed = 90.0F;
    orbit.count = 2;
    const Entity first = scene.mover(orbit);
    orbit.rank = 1;
    const Entity second = scene.mover(orbit);
    scene.app.run_frames(60); // a quarter turn, clockwise: below the target
    CHECK(near(scene.at(first).x, 600.0F, 0.1F));
    CHECK(near(scene.at(first).y, 50.0F, 0.1F));
    CHECK(near(scene.at(second).y, -50.0F, 0.1F));
}

TEST_CASE("follow2d: an Orbit past the count of its ring is off until the ring grows") {
    Scene scene;
    follow2d::Orbit orbit;
    orbit.rank = 1;
    const Entity spare = scene.mover(orbit);
    scene.app.run_frames(2);
    CHECK(scene.app.world().has<transform2d::Disabled>(spare));
    CHECK(scene.app.world().has<transform2d::Hidden>(spare));
    scene.app.world().get<follow2d::Orbit>(spare)->count = 2;
    scene.app.run_frames(2);
    CHECK(!scene.app.world().has<transform2d::Disabled>(spare));
    CHECK(!scene.app.world().has<transform2d::Hidden>(spare));
}

TEST_CASE("follow2d: an Orbit can turn around its owner") {
    Scene scene;
    follow2d::Orbit orbit;
    orbit.owner = true;
    orbit.radius = 10.0F;
    orbit.speed = 0.0F;
    const Entity moon = scene.mover(orbit);
    scene.app.run_frames(1);
    CHECK(scene.at(moon).x == 0.0F); // no owner: it stays
    CHECK(scene.app.world().insert(moon, transform2d::Owner{scene.prey.to_link()}));
    scene.app.run_frames(1);
    CHECK(near(scene.at(moon).x, 610.0F));
}
