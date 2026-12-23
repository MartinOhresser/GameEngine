#include "ge/app/app.hpp"
#include "ge/app/time.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>

namespace {

namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    transform3d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    return app;
}

bool near(float a, float b) {
    return std::abs(a - b) < 1e-3F;
}

} // namespace

TEST_CASE("transform3d: an entity moves by its velocity in 3D") {
    ge::app::App app = game();
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{}));
    CHECK(app.world().insert(entity, transform3d::Velocity{6.0F, -3.0F, 1.5F}));
    app.run_frames(60);
    const auto& position = *app.world().get<transform3d::Position>(entity);
    CHECK(near(position.x, 6.0F));
    CHECK(near(position.y, -3.0F));
    CHECK(near(position.z, 1.5F));
}

TEST_CASE("transform3d: an Orientation wins over a Rotation, a Rotation is in degrees") {
    ge::app::App app = game();
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{}));
    CHECK(app.world().insert(entity, transform3d::Rotation{90.0F, 0.0F, 0.0F}));
    const ge::Vec3 turned =
        ge::rotate(transform3d::orientation_of(app.world(), entity), ge::Vec3{1.0F, 0.0F, 0.0F});
    CHECK(near(turned.z, -1.0F));
    CHECK(app.world().insert(entity, transform3d::Orientation{}));
    const ge::Vec3 straight =
        ge::rotate(transform3d::orientation_of(app.world(), entity), ge::Vec3{1.0F, 0.0F, 0.0F});
    CHECK(near(straight.x, 1.0F));
}

TEST_CASE("transform3d: an entity of the 2D plane stands on the 3D ground") {
    ge::app::App app = game();
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{100.0F, 40.0F}));
    CHECK(app.world().insert(entity, transform2d::Rotation{30.0F}));
    CHECK(app.world().insert(entity, transform3d::OnPlane{2.0F, 0.5F, 10.0F, true}));
    app.run_frames(1);
    const auto* position = app.world().get<transform3d::Position>(entity);
    REQUIRE(position != nullptr);
    CHECK(near(position->x, 50.0F));
    CHECK(near(position->y, 2.0F));
    CHECK(near(position->z, 20.0F));
    const auto* rotation = app.world().get<transform3d::Rotation>(entity);
    REQUIRE(rotation != nullptr);
    CHECK(near(rotation->yaw, -20.0F)); // clockwise on the 2D screen, plus the shape's own 10
    app.world().get<transform2d::Position>(entity)->x = 0.0F;
    app.run_frames(1);
    CHECK(near(app.world().get<transform3d::Position>(entity)->x, 0.0F));
}

TEST_CASE("transform3d: an entity that lives in 3D is seen on the 2D plane") {
    ge::app::App app = game();
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{2.0F, 7.0F, -3.0F}));
    CHECK(app.world().insert(entity, transform3d::Velocity{60.0F, 0.0F, 0.0F}));
    CHECK(app.world().insert(entity, transform3d::ToPlane{0.01F}));
    // An OnPlane on the same entity does not move it back.
    CHECK(app.world().insert(entity, transform3d::OnPlane{}));
    app.run_frames(1);
    const auto* flat = app.world().get<transform2d::Position>(entity);
    REQUIRE(flat != nullptr);
    CHECK(near(flat->x, 300.0F)); // moved by 1 unit in the tick, then 100 times bigger
    CHECK(near(flat->y, -300.0F));
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Position>(entity)->x, 400.0F));
    CHECK(near(app.world().get<transform3d::Position>(entity)->x, 4.0F));
    CHECK(near(app.world().get<transform3d::Position>(entity)->y, 7.0F));
    // A scale of 0 does nothing.
    app.world().get<transform3d::ToPlane>(entity)->scale = 0.0F;
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Position>(entity)->x, 400.0F));
}

TEST_CASE("transform3d: drawn between two ticks when drawn in real time") {
    ge::app::App app = game();
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{}));
    CHECK(app.world().insert(entity, transform3d::Velocity{60.0F, 0.0F, 0.0F}));
    app.world().resource<ge::app::Time>()->interpolate = true;
    app.run_frames(3);
    auto* time = app.world().resource<ge::app::Time>();
    time->alpha = 0.5F;
    const auto& position = *app.world().get<transform3d::Position>(entity);
    const transform3d::Pose pose = transform3d::drawn_pose(app.world(), entity, position);
    CHECK(near(pose.position.x, position.x - 0.5F)); // half a tick (1 unit a tick) behind
    time->interpolate = false;
    CHECK(near(transform3d::drawn_pose(app.world(), entity, position).position.x, position.x));
}

TEST_CASE("transform3d: a part follows its owner, turned and tipped with it") {
    ge::app::App app = game();
    const ge::ecs::Entity whole = app.world().spawn();
    CHECK(app.world().insert(whole, transform3d::Position{10.0F, 1.0F, 0.0F}));
    CHECK(app.world().insert(whole, transform3d::Rotation{90.0F, 0.0F, 0.0F}));
    const ge::ecs::Entity part = app.world().spawn();
    CHECK(app.world().insert(part, transform2d::Owner{whole.to_link()}));
    CHECK(app.world().insert(part, transform3d::Position{}));
    transform3d::Attach attached;
    attached.y = 2.0F;
    attached.z = -1.0F;
    CHECK(app.world().insert(part, attached));
    app.run_frames(2);
    // Turned by 90 degrees, the front (-Z) is towards -X.
    const auto& at = *app.world().get<transform3d::Position>(part);
    CHECK(near(at.x, 9.0F) && near(at.y, 3.0F) && near(at.z, 0.0F));
    const ge::Vec3 front =
        ge::rotate(transform3d::orientation_of(app.world(), part), ge::Vec3{0.0F, 0.0F, -1.0F});
    CHECK(near(front.x, -1.0F));

    // Tipped flat towards the owner's front, from its foot: the top is in front of it.
    auto& part_now = *app.world().get<transform3d::Attach>(part);
    part_now.z = 0.0F;
    part_now.lean = 90.0F;
    app.run_frames(1);
    CHECK(near(at.x, 8.0F) && near(at.y, 1.0F) && near(at.z, 0.0F));
    // To its left (a yaw of 90 more: towards +Z).
    app.world().get<transform3d::Attach>(part)->lean_yaw = 90.0F;
    app.run_frames(1);
    CHECK(near(at.x, 10.0F) && near(at.y, 1.0F) && near(at.z, 2.0F));
    // On itself, it stays where it is and only turns.
    app.world().get<transform3d::Attach>(part)->around = false;
    app.run_frames(1);
    CHECK(near(at.x, 10.0F) && near(at.y, 3.0F));

    CHECK(app.world().despawn(whole));
    app.run_frames(1);
    CHECK(!app.world().is_alive(part));
}

TEST_CASE("transform3d: a Flex draws its entity leaned and stretched, and leaves it in place") {
    ge::app::App app = game();
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{1.0F, 2.0F, 3.0F}));
    CHECK(app.world().insert(entity, transform3d::Scale{2.0F, 2.0F, 2.0F}));
    CHECK(app.world().insert(entity, transform3d::Flex{0.5F, 1.5F, 90.0F, 0.0F}));
    const transform3d::Position at = *app.world().get<transform3d::Position>(entity);
    const transform3d::Pose pose = transform3d::drawn_pose(app.world(), entity, at);
    CHECK((pose.position == ge::Vec3{1.0F, 2.0F, 3.0F}));
    // Its top is tipped towards +Z.
    const ge::Vec3 top = ge::rotate(pose.orientation, {0.0F, 1.0F, 0.0F});
    CHECK(ge::length(top - ge::Vec3{0.0F, 0.0F, 1.0F}) < 1e-4F);
    CHECK((transform3d::scale_of(app.world(), entity) == ge::Vec3{1.0F, 3.0F, 1.0F}));
    // What the simulation reads has not changed.
    CHECK(transform3d::orientation_of(app.world(), entity) == ge::Quat{});
}
