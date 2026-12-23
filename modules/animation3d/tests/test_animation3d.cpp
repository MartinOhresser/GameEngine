#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/model_library.hpp"
#include "ge/app/scene.hpp"
#include "ge/game/gltf.hpp"
#include "ge/mod/animation3d/animation3d.gen.hpp"
#include "ge/mod/model3d/model3d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "glb_maker.hpp"
#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <memory>
#include <string>

namespace {

namespace animation3d = ge::mod::animation3d;
namespace model3d = ge::mod::model3d;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;
using ge::ecs::Entity;

constexpr std::uint32_t none = 0xFFFFFFFFU;
// The animations of the test model, in the game's list.
constexpr std::uint32_t swing = 0U;
constexpr std::uint32_t walk = 1U;
constexpr std::uint32_t sprint = 2U;

bool near(float a, float b, float by = 1e-3F) {
    return std::abs(a - b) < by;
}

/// A world with the animated model of the tests as its model 0. Actions: 0 "blow".
struct Scene {
    ge::app::App app;
    std::uint32_t moving = none; ///< The field "animation3d.Animator.moving".

    Scene() {
        transform2d::install(app);
        transform3d::install(app);
        tag::install(app);
        model3d::install(app);
        animation3d::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::ActionNames{{"blow"}});
        std::string error;
        auto model = std::make_shared<ge::app::ModelData>(
            ge::game::read_glb(ge::test::animated_glb(), error).value_or(ge::app::ModelData{}));
        CHECK(error.empty());
        app.world().insert_resource(
            ge::app::ModelLibrary({model}, {"swing", "walk", "run"}, {"hand"}));
        const auto* table = app.world().resource<ge::app::FieldTable>();
        REQUIRE(table != nullptr);
        const auto found = std::ranges::find_if(table->entries, [](const auto& entry) {
            return entry.name == "animation3d.Animator.moving";
        });
        REQUIRE(found != table->entries.end());
        moving = static_cast<std::uint32_t>(found - table->entries.begin());
    }

    /// A clip of the set 0 that always holds.
    static animation3d::Clip plain(std::uint32_t animation) {
        animation3d::Clip clip;
        clip.animation = animation;
        clip.fade = 0.0F;
        return clip;
    }

    /// The same when the entity goes at `from` units a second or more.
    [[nodiscard]] animation3d::Clip from_speed(std::uint32_t animation, float from,
                                               std::int32_t priority) const {
        animation3d::Clip clip = plain(animation);
        clip.field = moving;
        clip.min = from;
        clip.priority = priority;
        return clip;
    }

    void add(const animation3d::Clip& clip) {
        CHECK(app.world().insert(app.world().spawn(), clip));
    }

    Entity actor(float speed = 0.0F) {
        const Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform3d::Position{}));
        CHECK(app.world().insert(entity, transform3d::Velocity{speed, 0.0F, 0.0F}));
        CHECK(app.world().insert(entity, model3d::Model{}));
        CHECK(app.world().insert(entity, animation3d::Animator{}));
        return entity;
    }

    void tick(std::uint32_t count) { app.run_frames(count); }

    model3d::Pose pose(Entity entity) {
        const auto* found = app.world().get<model3d::Pose>(entity);
        CHECK(found != nullptr);
        return found == nullptr ? model3d::Pose{} : *found;
    }
};

} // namespace

TEST_CASE("animation3d: an animation that loops goes round, one that does not stays at its end") {
    Scene scene;
    animation3d::Clip clip = Scene::plain(walk);
    clip.stride = -1.0F; // at its own pace, not the ground's
    scene.add(clip);
    const Entity entity = scene.actor();
    scene.tick(90);
    CHECK(scene.pose(entity).animation == walk);
    CHECK(near(scene.pose(entity).time, 0.5F));
    CHECK(near(scene.pose(entity).step, 1.0F / 60.0F));

    Scene once;
    once.add(Scene::plain(swing));
    const Entity other = once.actor();
    once.tick(90);
    CHECK(near(once.pose(other).time, 1.0F));
    CHECK(near(once.pose(other).step, 0.0F));
}

TEST_CASE("animation3d: an entity that goes walks at the pace of the ground, whatever its speed") {
    Scene scene;
    scene.add(Scene::plain(swing));
    scene.add(scene.from_speed(walk, 0.1F, 1));
    const Entity entity = scene.actor(1.0F); // the file walks at 2 units a second
    scene.tick(60);
    CHECK(near(scene.app.world().get<animation3d::Animator>(entity)->moving, 1.0F, 0.01F));
    const float before = scene.pose(entity).time;
    scene.tick(30);
    CHECK(scene.pose(entity).animation == walk);
    CHECK(near(scene.pose(entity).time - before, 0.25F));
    // Twice as big, its steps are twice as long.
    CHECK(scene.app.world().insert(entity, transform3d::Scale{2.0F, 2.0F, 2.0F}));
    const float big = scene.pose(entity).time;
    scene.tick(30);
    CHECK(near(scene.pose(entity).time - big, 0.125F));
    scene.app.world().get<transform3d::Velocity>(entity)->x = 0.0F;
    scene.tick(60);
    CHECK(scene.pose(entity).animation == swing);
}

TEST_CASE("animation3d: from a walk to a run the feet keep their step, in a fade") {
    Scene scene;
    scene.add(scene.from_speed(walk, 0.1F, 1));
    animation3d::Clip fast = scene.from_speed(sprint, 4.0F, 2);
    fast.fade = 0.5F;
    scene.add(fast);
    const Entity entity = scene.actor(2.0F);
    scene.tick(42);
    const float share = scene.pose(entity).time; // of a walk of one second
    CHECK(scene.pose(entity).animation == walk);
    scene.app.world().get<transform3d::Velocity>(entity)->x = 6.0F;
    int waited = 0;
    while (scene.pose(entity).animation == walk && waited < 30) {
        scene.tick(1);
        waited += 1;
    }
    const model3d::Pose changed = scene.pose(entity);
    CHECK(changed.animation == sprint);
    CHECK(changed.before == walk);
    CHECK(changed.share > 0.0F);
    CHECK(changed.share < 0.1F);
    // The run lasts half as long: it is at the same share of its step.
    CHECK(near(changed.time / 0.5F, changed.before_time, 0.12F));
    CHECK(share > 0.0F);
    scene.tick(40);
    CHECK(near(scene.pose(entity).share, 1.0F));
    CHECK(scene.pose(entity).before == none);
}

TEST_CASE("animation3d: what is undone goes back to its start before the next clip") {
    Scene scene;
    animation3d::Clip sit = Scene::plain(swing);
    sit.undo = true;
    sit.priority = 1;
    sit.field = scene.moving;
    sit.max = 0.05F;
    scene.add(sit);
    animation3d::Clip go = Scene::plain(walk);
    go.stride = -1.0F;
    scene.add(go);
    const Entity entity = scene.actor();
    scene.tick(30);
    CHECK(near(scene.pose(entity).time, 0.5F));
    scene.app.world().get<transform3d::Velocity>(entity)->x = 1.0F;
    scene.tick(10);
    CHECK(scene.app.world().get<animation3d::Animator>(entity)->undoing);
    CHECK(scene.pose(entity).animation == swing);
    CHECK(scene.pose(entity).time < 0.5F);
    scene.tick(40);
    CHECK(scene.pose(entity).animation == walk);
    CHECK(!scene.app.world().get<animation3d::Animator>(entity)->undoing);
}

TEST_CASE("animation3d: one animation played both ways goes on from where it is") {
    Scene scene;
    scene.add(scene.from_speed(swing, 0.5F, 1)); // opens while something passes
    animation3d::Clip close = Scene::plain(swing);
    close.speed = -1.0F;
    scene.add(close);
    const Entity door = scene.actor();
    scene.tick(10);
    CHECK(near(scene.pose(door).time, 0.0F)); // closed from the start
    scene.app.world().get<transform3d::Velocity>(door)->x = 1.0F;
    scene.tick(40);
    const float open = scene.pose(door).time;
    CHECK(open > 0.4F);
    scene.app.world().get<transform3d::Velocity>(door)->x = 0.0F;
    scene.tick(20);
    CHECK(scene.pose(door).time > 0.0F);
    CHECK(scene.pose(door).time < open);
}

TEST_CASE("animation3d: a clip raises its action at the blow of the file, each time round") {
    Scene scene;
    animation3d::Clip blow = Scene::plain(swing);
    blow.action = 0U;
    scene.add(blow);
    const Entity entity = scene.actor();
    scene.tick(29);
    CHECK(!scene.app.world().get<animation3d::Animator>(entity)->acted);
    int acted = 0;
    for (int i = 0; i < 60; i += 1) {
        scene.tick(1);
        acted += scene.app.world().get<animation3d::Animator>(entity)->acted ? 1 : 0;
    }
    CHECK(acted == 1);

    Scene round;
    animation3d::Clip step = Scene::plain(walk);
    step.stride = -1.0F;
    step.action_at = 0.25F;
    round.add(step);
    const Entity walker = round.actor();
    int steps = 0;
    for (int i = 0; i < 180; i += 1) {
        round.tick(1);
        steps += round.app.world().get<animation3d::Animator>(walker)->acted ? 1 : 0;
    }
    CHECK(steps == 3);
}

TEST_CASE("animation3d: a clip puts its tool in the hand, the other clips take it away") {
    Scene scene;
    animation3d::Clip work = Scene::plain(swing);
    work.hold = 0U;
    work.socket = 0U;
    scene.add(work);
    scene.add(scene.from_speed(walk, 0.1F, 1));
    const Entity entity = scene.actor();
    scene.tick(2);
    const auto* held = scene.app.world().get<model3d::Held>(entity);
    REQUIRE(held != nullptr);
    CHECK(held->shown);
    CHECK(held->socket == 0U);
    scene.app.world().get<transform3d::Velocity>(entity)->x = 1.0F;
    scene.tick(30);
    CHECK(!scene.app.world().get<model3d::Held>(entity)->shown);
}

TEST_CASE("animation3d: a crowd is scattered, a Disabled one stays on its moment") {
    Scene scene;
    animation3d::Clip idle = Scene::plain(walk);
    idle.stride = -1.0F;
    idle.scatter = true;
    scene.add(idle);
    const Entity a = scene.actor();
    const Entity b = scene.actor();
    scene.tick(5);
    CHECK(!near(scene.pose(a).time, scene.pose(b).time));
    CHECK(scene.app.world().insert(a, transform2d::Disabled{}));
    const float stopped = scene.pose(a).time;
    scene.tick(5);
    CHECK(scene.pose(a).time == stopped);
    CHECK(scene.pose(a).step == 0.0F);
}

TEST_CASE("animation3d: a Heading looks where it goes, by its turn, and keeps looking there") {
    Scene scene;
    const Entity entity = scene.actor(1.0F); // along +X: a quarter turn from +Z
    animation3d::Heading heading;
    heading.turn = 90.0F;
    CHECK(scene.app.world().insert(entity, heading));
    scene.tick(31);
    const float half = scene.app.world().get<transform3d::Rotation>(entity)->yaw;
    CHECK(half > 40.0F);
    CHECK(half < 50.0F);
    scene.tick(40);
    CHECK(near(scene.app.world().get<transform3d::Rotation>(entity)->yaw, 90.0F));
    scene.app.world().get<transform3d::Velocity>(entity)->x = 0.0F;
    scene.tick(10);
    CHECK(near(scene.app.world().get<transform3d::Rotation>(entity)->yaw, 90.0F));
}

TEST_CASE("animation3d: one that is carried neither walks nor turns to where it goes") {
    Scene scene;
    scene.add(Scene::plain(swing));
    scene.add(scene.from_speed(walk, 0.1F, 1));
    auto& world = scene.app.world();
    const Entity body = scene.actor(2.0F);
    CHECK(world.insert(body, animation3d::Heading{}));
    CHECK(world.insert(body, transform3d::Rotation{30.0F}));
    CHECK(world.insert(body, transform3d::Riding{}));
    const Entity part = scene.actor();
    CHECK(world.insert(part, transform3d::Attach{}));
    CHECK(world.insert(part, transform2d::Owner{body.to_link()}));
    const auto moving = [&](Entity entity) {
        return world.get<animation3d::Animator>(entity)->moving;
    };
    scene.tick(60);
    CHECK(world.get<transform3d::Position>(part)->x > 1.5F);
    CHECK(moving(body) == 0.0F && moving(part) == 0.0F);
    CHECK(scene.pose(body).animation == swing && scene.pose(part).animation == swing);
    CHECK(near(world.get<transform3d::Rotation>(body)->yaw, 30.0F));
    // Put down further on, it did not walk there; then it goes by itself.
    world.get<transform3d::Position>(body)->x += 5.0F;
    world.get<transform3d::Velocity>(body)->x = 0.0F;
    CHECK(world.remove<transform3d::Riding>(body));
    scene.tick(1);
    CHECK(moving(body) == 0.0F);
    world.get<transform3d::Velocity>(body)->x = 2.0F;
    scene.tick(60);
    CHECK(moving(body) > 1.5F && moving(part) > 1.5F);
    CHECK(near(world.get<transform3d::Rotation>(body)->yaw, 90.0F));
}

TEST_CASE("animation3d: one that stands turns to who comes near, one of the plane where it says") {
    Scene scene;
    const Entity visitor = scene.app.world().spawn();
    CHECK(scene.app.world().insert(visitor, transform3d::Position{0.0F, 0.0F, -2.0F}));
    CHECK(scene.app.world().insert(visitor, tag::Tag{4U}));
    const Entity host = scene.actor();
    animation3d::Heading heading;
    heading.toward = 4U;
    CHECK(scene.app.world().insert(host, heading));
    scene.tick(60);
    CHECK(scene.app.world().get<animation3d::Heading>(host)->near);
    CHECK(near(std::abs(scene.app.world().get<transform3d::Rotation>(host)->yaw), 180.0F));
    scene.app.world().get<transform3d::Position>(visitor)->z = -9.0F;
    scene.tick(1);
    CHECK(!scene.app.world().get<animation3d::Heading>(host)->near);

    const Entity flat = scene.app.world().spawn();
    transform3d::OnPlane plane;
    plane.turn = false;
    CHECK(scene.app.world().insert(flat, plane));
    CHECK(scene.app.world().insert(flat, transform2d::Position{}));
    CHECK(scene.app.world().insert(flat, transform2d::Rotation{90.0F})); // down the plane: +Z
    CHECK(scene.app.world().insert(flat, animation3d::Heading{}));
    scene.tick(1);
    CHECK(near(scene.app.world().get<transform3d::Rotation>(flat)->yaw, 0.0F));
}

TEST_CASE("animation3d: two runs give the same world") {
    const auto play = [] {
        Scene scene;
        animation3d::Clip idle = Scene::plain(swing);
        idle.fade = 0.2F;
        scene.add(idle);
        animation3d::Clip go = scene.from_speed(walk, 0.1F, 1);
        go.fade = 0.2F;
        scene.add(go);
        for (int i = 0; i < 10; i += 1) {
            CHECK(scene.app.world().insert(scene.actor(static_cast<float>(i) * 0.3F),
                                           animation3d::Heading{}));
        }
        scene.tick(100);
        return scene.app.world().fingerprint();
    };
    CHECK(play() == play());
}
