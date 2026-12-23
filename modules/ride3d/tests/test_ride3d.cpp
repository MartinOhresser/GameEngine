#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/fps3d/fps3d.gen.hpp"
#include "ge/mod/ride3d/ride3d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <map>
#include <string>

namespace {

namespace collision3d = ge::mod::collision3d;
namespace fps3d = ge::mod::fps3d;
namespace ride3d = ge::mod::ride3d;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

constexpr std::uint32_t seat_tag = 0;
constexpr std::uint32_t bench_tag = 1;
constexpr float near_enough = 1e-3F;

bool near(float a, float b, float gap = near_enough) {
    return std::abs(a - b) < gap;
}

/// A platform 2 by 4 whose seat is 1 above the ground, and someone 1.8 tall beside it. The ground
/// is a floor at 0 to the right of x = -50.
struct Scene {
    ge::app::App app;
    ge::ecs::Entity floor;
    ge::ecs::Entity cart;
    ge::ecs::Entity body;
    std::map<std::string, int> heard;

    Scene() {
        tag::install(app);
        transform2d::install(app);
        transform3d::install(app);
        collision3d::install(app);
        ride3d::install(app);
        fps3d::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(
            ge::app::ActionNames{{"board", "leave", "sat", "left", "refused", "call"}});
        floor = solid({0.0F, -0.5F, 0.0F}, {100.0F, 1.0F, 100.0F});
        cart = solid({0.0F, 0.4F, 0.0F}, {2.0F, 0.4F, 4.0F});
        CHECK(app.world().insert(cart, transform3d::Velocity{}));
        CHECK(app.world().insert(cart, transform3d::Rotation{}));
        CHECK(app.world().insert(cart, tag::Tag{seat_tag}));
        ride3d::Seat seat;
        seat.y = 0.6F;
        CHECK(app.world().insert(cart, seat));
        body = person({2.0F, 0.9F, 0.0F});
    }

    ge::ecs::Entity solid(transform3d::Position at, collision3d::Box box) {
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, at));
        CHECK(app.world().insert(entity, box));
        CHECK(app.world().insert(entity, collision3d::Solid{}));
        return entity;
    }

    ge::ecs::Entity person(transform3d::Position at) {
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, at));
        CHECK(app.world().insert(entity, transform3d::Rotation{}));
        CHECK(app.world().insert(entity, transform3d::Velocity{}));
        CHECK(app.world().insert(entity, collision3d::Capsule{0.35F, 1.8F}));
        CHECK(app.world().insert(entity, collision3d::Contacts{}));
        ride3d::Rider rider;
        rider.board = 0;
        rider.leave = 1;
        rider.seat = seat_tag;
        rider.sit = 0.5F;
        rider.seated_action = 2;
        rider.left_action = 3;
        rider.refused_action = 4;
        CHECK(app.world().insert(entity, rider));
        return entity;
    }

    template <typename C>
    [[nodiscard]] C& of(ge::ecs::Entity entity) {
        return *app.world().get<C>(entity);
    }
    [[nodiscard]] ride3d::Rider& rider() { return of<ride3d::Rider>(body); }
    [[nodiscard]] transform3d::Position& at() { return of<transform3d::Position>(body); }

    void run(int ticks) {
        for (int i = 0; i < ticks; ++i) {
            app.run_frames(1);
            const auto* actions = app.world().resource<ge::app::Actions>();
            for (const char* name : {"sat", "left", "refused"}) {
                heard[name] += actions->pressed(name) ? 1 : 0;
            }
        }
    }

    /// Presses the action, and listens to what comes of it: raised on that tick, heard on the next.
    void tap(const char* action) {
        app.world().resource<ge::app::Actions>()->raise(action);
        run(2);
    }

    /// Makes the body turn its Look, as a player's does.
    fps3d::Look& give_look() {
        const auto* table = app.world().resource<ge::app::FieldTable>();
        const auto yaw = std::ranges::find(table->entries, std::string("fps3d.Look.yaw"),
                                           &ge::app::FieldEntry::name);
        CHECK(yaw != table->entries.end());
        rider().turned = static_cast<std::uint32_t>(yaw - table->entries.begin());
        CHECK(app.world().insert(body, fps3d::Look{}));
        return of<fps3d::Look>(body);
    }
};

} // namespace

TEST_CASE("ride3d: a rider takes a seat, goes where it goes, and gets off beside it") {
    Scene scene;
    scene.tap("board");
    CHECK(scene.heard["sat"] == 1);
    CHECK(scene.rider().seated && scene.rider().stage == 2U);
    CHECK(scene.of<ride3d::Seat>(scene.cart).taken);
    CHECK(near(scene.at().x, 0.0F) && near(scene.at().y, 1.5F) && near(scene.at().z, 0.0F));
    CHECK(!scene.app.world().has<transform3d::Velocity>(scene.body));
    scene.of<transform3d::Velocity>(scene.cart) = {0.0F, 0.0F, -3.0F};
    scene.run(60);
    CHECK(near(scene.at().z, scene.of<transform3d::Position>(scene.cart).z));
    CHECK(near(scene.at().z, -3.0F, 0.1F));
    CHECK(near(scene.at().y, 1.5F));
    scene.of<transform3d::Velocity>(scene.cart) = {};
    scene.run(10);
    CHECK(scene.rider().can_leave);
    scene.tap("leave");
    CHECK(scene.heard["left"] == 1);
    CHECK(!scene.rider().seated && scene.rider().stage == 0U && !scene.rider().can_leave);
    CHECK(!scene.of<ride3d::Seat>(scene.cart).taken);
    CHECK(scene.app.world().has<transform3d::Velocity>(scene.body));
    // On the floor, out of the platform, which it does not stand on.
    CHECK(near(scene.at().y, 0.9F, 0.02F));
    CHECK(std::abs(scene.at().x) > 1.34F);
    CHECK(std::hypot(scene.at().x, scene.at().z - scene.of<transform3d::Position>(scene.cart).z) <
          2.01F);
    CHECK(scene.heard["refused"] == 0);
}

TEST_CASE("ride3d: a rider is Riding from its seat to its feet, and a tick more") {
    Scene scene;
    const auto carried = [&] { return scene.app.world().has<transform3d::Riding>(scene.body); };
    scene.rider().move_time = 0.2F;
    scene.run(1);
    CHECK(!carried());
    scene.tap("board");
    CHECK(scene.rider().stage == 1U && carried());
    scene.run(30);
    CHECK(scene.rider().stage == 2U && carried());
    scene.tap("leave");
    CHECK(scene.rider().stage == 3U && carried());
    int late = 0;
    for (int i = 0; i < 60 && carried(); ++i) {
        late += scene.rider().stage == 0U ? 1 : 0;
        scene.run(1);
    }
    CHECK(scene.rider().stage == 0U && !carried());
    CHECK(late == 1);
}

TEST_CASE("ride3d: a rider whose seat goes is no longer Riding") {
    Scene scene;
    scene.tap("board");
    CHECK(scene.app.world().has<transform3d::Riding>(scene.body));
    CHECK(scene.app.world().despawn(scene.cart));
    scene.run(3);
    CHECK(scene.rider().stage == 0U);
    CHECK(!scene.app.world().has<transform3d::Riding>(scene.body));
}

TEST_CASE("ride3d: a seat too far, taken or Disabled is refused") {
    Scene scene;
    scene.at().x = 10.0F;
    scene.tap("board");
    CHECK(scene.heard["refused"] == 1 && !scene.rider().seated);
    scene.at().x = 2.0F;
    CHECK(scene.app.world().insert(scene.cart, transform2d::Disabled{}));
    scene.tap("board");
    CHECK(scene.heard["refused"] == 2 && !scene.rider().seated);
    CHECK(scene.app.world().remove<transform2d::Disabled>(scene.cart));
    const ge::ecs::Entity other = scene.person({-2.0F, 0.9F, 0.0F});
    scene.tap("board"); // both ask: the oldest has it
    CHECK(scene.heard["refused"] == 3);
    CHECK(scene.rider().seated);
    CHECK(!scene.of<ride3d::Rider>(other).seated);
    CHECK(scene.app.world().despawn(scene.body));
    scene.run(1);
    CHECK(!scene.of<ride3d::Seat>(scene.cart).taken);
}

TEST_CASE("ride3d: with nowhere safe to stand, the rider stays") {
    Scene scene;
    scene.tap("board");
    // Too low: a bottom under deep water, the foot of a cliff.
    scene.of<transform3d::Position>(scene.floor).y = -2.0F;
    scene.run(20);
    CHECK(!scene.rider().can_leave);
    scene.tap("leave");
    CHECK(scene.rider().seated && scene.heard["refused"] == 1 && scene.heard["left"] == 0);
    // As low as it goes down.
    scene.of<transform3d::Position>(scene.floor).y = -0.6F;
    scene.run(20);
    CHECK(scene.rider().can_leave);
    // Too steep.
    scene.of<transform3d::Position>(scene.floor).y = -0.5F;
    CHECK(scene.app.world().insert(scene.floor, transform3d::Rotation{0.0F, 0.0F, 60.0F}));
    scene.run(20);
    CHECK(!scene.rider().can_leave);
}

TEST_CASE("ride3d: it gets off where it looks, else by its side, never through a wall") {
    Scene scene;
    fps3d::Look& look = scene.give_look();
    scene.tap("board");
    look.yaw = 90.0F; // towards -X
    scene.tap("leave");
    CHECK(scene.at().x < -1.3F && near(scene.at().z, 0.0F));
    scene.run(2);
    scene.tap("board");
    CHECK(scene.rider().seated);
    // A wall along that side: there is floor behind it, but no way there.
    static_cast<void>(scene.solid({-1.2F, 1.0F, 0.0F}, {0.1F, 3.0F, 20.0F}));
    look.yaw = 90.0F;
    scene.tap("leave");
    CHECK(!scene.rider().seated);
    CHECK(scene.at().x > 0.0F);
}

TEST_CASE("ride3d: a view turns with the seat, and is free on it") {
    Scene scene;
    fps3d::Look& look = scene.give_look();
    look.yaw = 40.0F;
    scene.of<transform3d::Rotation>(scene.cart).yaw = -170.0F;
    scene.tap("board");
    CHECK(near(look.yaw, -170.0F));
    look.yaw = -150.0F; // the player turns a little
    scene.of<transform3d::Rotation>(scene.cart).yaw = 170.0F;
    scene.run(1);
    CHECK(near(look.yaw, -170.0F));
    // It stays upright whatever its seat leans.
    scene.of<transform3d::Rotation>(scene.cart).roll = 20.0F;
    scene.run(2);
    CHECK(near(scene.of<transform3d::Rotation>(scene.body).roll, 0.0F));
    CHECK(near(look.yaw, -170.0F, 0.01F));
}

TEST_CASE("ride3d: a passenger leans with its seat, and stands upright once off") {
    Scene scene;
    scene.of<transform3d::Rotation>(scene.cart) = {30.0F, 10.0F, 20.0F};
    scene.of<ride3d::Seat>(scene.cart).yaw = 180.0F;
    scene.tap("board");
    const auto& turned = scene.of<transform3d::Rotation>(scene.body);
    CHECK(near(turned.yaw, -150.0F, 0.01F));
    CHECK(near(turned.pitch, -10.0F, 0.01F));
    CHECK(near(turned.roll, -20.0F, 0.01F));
    scene.of<transform3d::Rotation>(scene.cart) = {30.0F, 0.0F, 0.0F};
    scene.tap("leave");
    CHECK(near(turned.yaw, -150.0F, 0.01F));
    CHECK(near(turned.pitch, 0.0F, 0.01F) && near(turned.roll, 0.0F, 0.01F));
}

TEST_CASE("ride3d: getting on and off takes its time, on a seat that moves") {
    Scene scene;
    fps3d::Look& look = scene.give_look();
    look.yaw = -90.0F;
    scene.rider().move_time = 0.5F;
    scene.of<transform3d::Velocity>(scene.cart) = {0.0F, 0.0F, -1.0F};
    scene.tap("board");
    CHECK(scene.rider().stage == 1U && scene.rider().seated && scene.heard["sat"] == 1);
    CHECK(scene.at().x > 1.9F);
    scene.run(13);
    CHECK(scene.at().x > 0.8F && scene.at().x < 1.2F);
    CHECK(look.yaw > -60.0F && look.yaw < -30.0F);
    scene.run(15);
    CHECK(scene.rider().stage == 2U);
    CHECK(near(scene.at().x, 0.0F) && near(look.yaw, 0.0F, 0.01F));
    CHECK(near(scene.at().z, scene.of<transform3d::Position>(scene.cart).z));
    look.yaw = 90.0F;
    scene.tap("leave");
    CHECK(scene.rider().stage == 3U && !scene.app.world().has<transform3d::Velocity>(scene.body));
    CHECK(!scene.of<ride3d::Seat>(scene.cart).taken);
    scene.run(30);
    CHECK(scene.rider().stage == 0U && scene.app.world().has<transform3d::Velocity>(scene.body));
    CHECK(scene.at().x < -1.3F && near(scene.at().y, 0.9F, 0.02F));
}

TEST_CASE("ride3d: seated, a walker does not walk, fall or jump, but still sees") {
    Scene scene;
    CHECK(scene.app.world().insert(scene.body, fps3d::Walk{}));
    const fps3d::Look& look = scene.give_look();
    const ge::ecs::Entity eye = scene.app.world().spawn();
    CHECK(scene.app.world().insert(eye, transform3d::Position{}));
    CHECK(scene.app.world().insert(eye, fps3d::Eye{}));
    scene.run(5);
    scene.tap("board");
    auto& actions = *scene.app.world().resource<ge::app::Actions>();
    for (int i = 0; i < 30; ++i) {
        actions.set("move_y", -1.0F);
        actions.raise("jump");
        actions.set("turn_x", 1.0F);
        scene.run(1);
    }
    CHECK(near(scene.at().x, 0.0F) && near(scene.at().y, 1.5F) && near(scene.at().z, 0.0F));
    CHECK(look.yaw < -10.0F);
    // The eye is where the body is on the same tick, on a seat that moves.
    scene.of<transform3d::Velocity>(scene.cart) = {0.0F, 0.0F, -6.0F};
    scene.run(20);
    CHECK(near(scene.of<transform3d::Position>(eye).z, scene.at().z));
    CHECK(near(scene.at().z, scene.of<transform3d::Position>(scene.cart).z));
    scene.of<transform3d::Velocity>(scene.cart) = {};
    actions.set("move_y", 0.0F);
    actions.set("turn_x", 0.0F);
    scene.tap("leave");
    scene.run(5);
    actions.set("move_y", -1.0F);
    const transform3d::Position before = scene.at();
    scene.run(30);
    CHECK(std::hypot(scene.at().x - before.x, scene.at().z - before.z) > 0.5F);
}

TEST_CASE("ride3d: a passenger that starts on one seat is taken onto another, with its driver") {
    Scene scene;
    auto& world = scene.app.world();
    // A bench is a part of the platform, and a raft has a seat of its own.
    const ge::ecs::Entity bench = world.spawn();
    CHECK(world.insert(bench, transform2d::Owner{scene.cart.to_link()}));
    CHECK(world.insert(bench, transform3d::Position{}));
    transform3d::Attach held;
    held.y = 0.2F;
    held.z = 1.5F;
    CHECK(world.insert(bench, held));
    CHECK(world.insert(bench, tag::Tag{bench_tag}));
    CHECK(world.insert(bench, ride3d::Seat{}));
    const ge::ecs::Entity raft = world.spawn();
    CHECK(world.insert(raft, transform3d::Position{3.0F, 0.0F, 1.5F}));
    CHECK(world.insert(raft, tag::Tag{2}));
    CHECK(world.insert(raft, ride3d::Seat{}));
    const ge::ecs::Entity guest = world.spawn();
    CHECK(world.insert(guest, transform3d::Position{}));
    ride3d::Rider rider;
    rider.starts_on = 2;
    rider.seat = bench_tag;
    rider.board = 5;
    rider.leave = 5; // one action for both: another seat first, then the ground
    rider.sit = -0.36F;
    rider.range = 5.0F;
    CHECK(world.insert(guest, rider));
    scene.run(2);
    const auto& where = scene.of<transform3d::Position>(guest);
    CHECK(near(where.x, 3.0F) && near(where.y, 0.14F) && near(where.z, 1.5F));
    CHECK(scene.of<ride3d::Seat>(raft).taken);
    scene.tap("board");
    CHECK(scene.rider().seated && scene.of<ride3d::Seat>(raft).taken);
    scene.tap("call");
    CHECK(!scene.of<ride3d::Seat>(raft).taken && scene.of<ride3d::Seat>(bench).taken);
    CHECK(near(where.x, 0.0F) && near(where.y, 0.74F) && near(where.z, 1.5F));
    scene.of<transform3d::Rotation>(scene.cart).yaw = 90.0F;
    scene.run(2);
    CHECK(near(where.x, 1.5F) && near(where.z, 0.0F));
    scene.tap("call");
    CHECK(!scene.of<ride3d::Rider>(guest).seated && scene.rider().seated);
    CHECK(near(where.y, 0.0F));
}

TEST_CASE("ride3d: a rider whose seat goes is let go where it is") {
    Scene scene;
    scene.tap("board");
    CHECK(scene.app.world().despawn(scene.cart));
    scene.run(1);
    CHECK(!scene.rider().seated && scene.rider().stage == 0U);
    CHECK(near(scene.at().y, 1.5F, 0.05F));
    CHECK(scene.app.world().has<transform3d::Velocity>(scene.body));
}

TEST_CASE("ride3d: a Disabled rider is carried, and does not get off") {
    Scene scene;
    scene.tap("board");
    CHECK(scene.app.world().insert(scene.body, transform2d::Disabled{}));
    scene.of<transform3d::Velocity>(scene.cart) = {1.0F, 0.0F, 0.0F};
    scene.tap("leave");
    scene.run(28);
    CHECK(scene.rider().seated);
    CHECK(near(scene.at().x, 0.5F, 0.02F));
}
