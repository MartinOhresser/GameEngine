#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/collision3d/query.hpp"
#include "ge/mod/collision3d/touch.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <optional>

namespace {

namespace collision3d = ge::mod::collision3d;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

ge::app::App game() {
    ge::app::App app;
    tag::install(app);
    transform2d::install(app);
    transform3d::install(app);
    collision3d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    return app;
}

bool near(float a, float b, float tolerance = 1e-3F) {
    return std::abs(a - b) < tolerance;
}

ge::ecs::Entity floor_box(ge::app::App& app, float pitch, collision3d::Solid solid = {}) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{0.0F, -0.5F, 0.0F}));
    CHECK(app.world().insert(entity, transform3d::Rotation{0.0F, pitch, 0.0F}));
    CHECK(app.world().insert(entity, collision3d::Box{20.0F, 1.0F, 20.0F}));
    CHECK(app.world().insert(entity, solid));
    return entity;
}

ge::ecs::Entity ball(ge::app::App& app, ge::Vec3 at, ge::Vec3 velocity) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{at.x, at.y, at.z}));
    CHECK(app.world().insert(entity, transform3d::Velocity{velocity.x, velocity.y, velocity.z}));
    CHECK(app.world().insert(entity, collision3d::Sphere{0.5F}));
    CHECK(app.world().insert(entity, collision3d::Contacts{}));
    return entity;
}

ge::ecs::Entity capsule(ge::app::App& app, ge::Vec3 at, ge::Vec3 velocity) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{at.x, at.y, at.z}));
    CHECK(app.world().insert(entity, transform3d::Velocity{velocity.x, velocity.y, velocity.z}));
    CHECK(app.world().insert(entity, collision3d::Capsule{0.4F, 1.8F})); // core from -0.5 to 0.5
    CHECK(app.world().insert(entity, collision3d::Contacts{}));
    return entity;
}

} // namespace

TEST_CASE("collision3d: a ball touches a box at its nearest point, and is pushed out") {
    collision3d::Shape box;
    box.box = true;
    box.half = {1.0F, 1.0F, 1.0F};
    const auto above =
        collision3d::touch(box, collision3d::Shape::sphere({0.0F, 1.4F, 0.0F}, 0.5F));
    REQUIRE(above.has_value());
    const collision3d::Hit up = above.value_or(collision3d::Hit{});
    CHECK(near(up.normal.y, 1.0F));
    CHECK(near(up.depth, 0.1F));
    CHECK(!collision3d::touch(box, collision3d::Shape::sphere({0.0F, 1.6F, 0.0F}, 0.5F)));
    // A turned box: its corner.
    box.orientation = ge::Quat::euler_degrees(45.0F, 0.0F, 0.0F);
    CHECK(
        collision3d::touch(box, collision3d::Shape::sphere({1.6F, 0.0F, 0.0F}, 0.5F)).has_value());
    // A centre inside comes out by the nearest face.
    const auto inside =
        collision3d::touch(box, collision3d::Shape::sphere({0.0F, 0.9F, 0.0F}, 0.5F));
    REQUIRE(inside.has_value());
    const collision3d::Hit out = inside.value_or(collision3d::Hit{});
    CHECK(near(out.normal.y, 1.0F));
    CHECK(near(out.depth, 0.6F));
}

TEST_CASE("collision3d: a falling ball stops on the floor and stands on ground") {
    ge::app::App app = game();
    floor_box(app, 0.0F);
    const ge::ecs::Entity marble = ball(app, {0.0F, 0.45F, 0.0F}, {0.0F, -3.0F, 0.0F});
    app.run_frames(1);
    const auto& position = *app.world().get<transform3d::Position>(marble);
    CHECK(near(position.y, 0.5F));
    CHECK(near(app.world().get<transform3d::Velocity>(marble)->y, 0.0F));
    const auto& contacts = *app.world().get<collision3d::Contacts>(marble);
    CHECK(contacts.grounded);
    CHECK(contacts.touching == 1U);
    CHECK(contacts.landed == 1U);
    CHECK(near(contacts.impact, 3.0F));
}

TEST_CASE("collision3d: a bouncy solid sends the ball back up, friction slows it") {
    ge::app::App app = game();
    floor_box(app, 0.0F, collision3d::Solid{0.5F, 6.0F});
    const ge::ecs::Entity marble = ball(app, {0.0F, 0.45F, 0.0F}, {6.0F, -4.0F, 0.0F});
    app.run_frames(1);
    const auto& velocity = *app.world().get<transform3d::Velocity>(marble);
    CHECK(near(velocity.y, 2.0F));
    CHECK(near(velocity.x, 6.0F * (1.0F - 0.1F)));
}

TEST_CASE("collision3d: a tilted box is a slope, too steep is a wall") {
    ge::app::App app = game();
    floor_box(app, 20.0F); // rises towards -Z
    const ge::ecs::Entity marble = ball(app, {0.0F, 0.4F, 0.0F}, {});
    app.run_frames(1);
    const auto& contacts = *app.world().get<collision3d::Contacts>(marble);
    CHECK(contacts.grounded);
    CHECK(contacts.ground_z > 0.3F); // it faces down the slope, towards +Z
    ge::app::App steep = game();
    floor_box(steep, 70.0F);
    const ge::ecs::Entity other = ball(steep, {0.0F, 0.0F, 0.6F}, {});
    steep.run_frames(1);
    CHECK(steep.world().get<collision3d::Contacts>(other)->touching == 1U);
    CHECK(!steep.world().get<collision3d::Contacts>(other)->grounded);
}

TEST_CASE("collision3d: a sensor counts who comes in, adds to a field, raises and vanishes") {
    ge::app::App app = game();
    app.world().insert_resource(ge::app::ActionNames{{"got"}});
    const ge::ecs::Entity marble = ball(app, {0.0F, 0.0F, 0.0F}, {6.0F, 0.0F, 0.0F});
    const ge::ecs::Entity shard = app.world().spawn();
    CHECK(app.world().insert(shard, transform3d::Position{1.0F, 0.0F, 0.0F}));
    CHECK(app.world().insert(shard, collision3d::Sphere{0.3F}));
    collision3d::Sensor sensor;
    sensor.action = 0U;
    sensor.vanish = true;
    sensor.value = 1.0F;
    CHECK(app.world().insert(shard, sensor));
    // Not inside yet: the ball moves 0.1 a tick, touches at 1 - 0.8.
    app.run_frames(1);
    CHECK(app.world().is_alive(shard));
    app.run_frames(2);
    CHECK(!app.world().is_alive(shard));
    CHECK(app.world().is_alive(marble));
}

TEST_CASE("collision3d: rounded shapes touch along their upright cores") {
    const auto standing = collision3d::Shape::capsule({0.0F, 0.0F, 0.0F}, 0.4F, 1.8F);
    // A sphere beside the capsule's middle, then above its head.
    const auto side =
        collision3d::touch(standing, collision3d::Shape::sphere({0.7F, 0.3F, 0.0F}, 0.4F));
    REQUIRE(side.has_value());
    const collision3d::Hit aside = side.value_or(collision3d::Hit{});
    CHECK(near(aside.normal.x, 1.0F));
    CHECK(near(aside.depth, 0.1F));
    const auto top =
        collision3d::touch(standing, collision3d::Shape::sphere({0.0F, 1.2F, 0.0F}, 0.4F));
    REQUIRE(top.has_value());
    CHECK(near(top.value_or(collision3d::Hit{}).normal.y, 1.0F));
    CHECK(!collision3d::touch(standing, collision3d::Shape::sphere({0.0F, 1.4F, 0.0F}, 0.4F)));
    // Two capsules side by side, one higher: they meet where their heights overlap.
    const auto pair =
        collision3d::touch(standing, collision3d::Shape::capsule({0.6F, 0.8F, 0.0F}, 0.4F, 1.8F));
    REQUIRE(pair.has_value());
    CHECK(near(pair.value_or(collision3d::Hit{}).normal.x, 1.0F));
    // Too short for a core: a sphere.
    CHECK(collision3d::Shape::capsule({}, 0.5F, 0.6F).reach == 0.0F);
}

TEST_CASE("collision3d: a falling capsule stands on the floor on its rounded foot") {
    ge::app::App app = game();
    floor_box(app, 0.0F);
    const ge::ecs::Entity walker = capsule(app, {0.0F, 0.85F, 0.0F}, {0.0F, -3.0F, 0.0F});
    app.run_frames(1);
    CHECK(near(app.world().get<transform3d::Position>(walker)->y, 0.9F));
    CHECK(near(app.world().get<transform3d::Velocity>(walker)->y, 0.0F));
    const auto& contacts = *app.world().get<collision3d::Contacts>(walker);
    CHECK(contacts.grounded);
    CHECK(contacts.touching == 1U);
    CHECK(contacts.landed == 1U);
}

TEST_CASE("collision3d: a capsule stands on a slope, and a wall stops it") {
    ge::app::App app = game();
    floor_box(app, 20.0F); // rises towards -Z
    const ge::ecs::Entity walker = capsule(app, {0.0F, 0.85F, 0.0F}, {});
    app.run_frames(1);
    const auto& contacts = *app.world().get<collision3d::Contacts>(walker);
    CHECK(contacts.grounded);
    CHECK(contacts.ground_z > 0.3F);
    CHECK(contacts.ground_y > 0.9F);
    // A tall wall whose face is at x = 1.5; the capsule runs into it at 3 a second.
    ge::app::App walled = game();
    const ge::ecs::Entity wall = walled.world().spawn();
    CHECK(walled.world().insert(wall, transform3d::Position{2.0F, 0.0F, 0.0F}));
    CHECK(walled.world().insert(wall, collision3d::Box{1.0F, 4.0F, 4.0F}));
    CHECK(walled.world().insert(wall, collision3d::Solid{}));
    const ge::ecs::Entity runner = capsule(walled, {1.2F, 0.0F, 0.0F}, {3.0F, 0.0F, 0.0F});
    walled.run_frames(1);
    CHECK(near(walled.world().get<transform3d::Position>(runner)->x, 1.1F));
    CHECK(near(walled.world().get<transform3d::Velocity>(runner)->x, 0.0F));
    const auto& against = *walled.world().get<collision3d::Contacts>(runner);
    CHECK(against.touching == 1U);
    CHECK(!against.grounded);
}

TEST_CASE("collision3d: a sensor notices a capsule by its whole height") {
    ge::app::App app = game();
    app.world().insert_resource(ge::app::ActionNames{{"reached"}});
    const ge::ecs::Entity walker = capsule(app, {0.0F, 0.0F, 0.0F}, {6.0F, 0.0F, 0.0F});
    // A small zone at head height: a sphere as wide would pass under it.
    const ge::ecs::Entity zone = app.world().spawn();
    CHECK(app.world().insert(zone, transform3d::Position{1.5F, 0.8F, 0.0F}));
    CHECK(app.world().insert(zone, collision3d::Box{0.2F, 0.2F, 0.2F}));
    collision3d::Sensor sensor;
    sensor.action = 0U;
    CHECK(app.world().insert(zone, sensor));
    app.run_frames(10); // x = 1.0: not yet
    CHECK(app.world().get<collision3d::Sensor>(zone)->entered == 0U);
    app.run_frames(1); // x = 1.1
    CHECK(app.world().get<collision3d::Sensor>(zone)->entered == 1U);
    CHECK(app.world().get<collision3d::Sensor>(zone)->inside == 1U);
    CHECK(app.world().is_alive(walker));
}

namespace {

ge::ecs::Entity shaped(ge::app::App& app, ge::Vec3 at) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{at.x, at.y, at.z}));
    return entity;
}

} // namespace

namespace {

/// The hit a ray found, or an empty one (no entity) when it found nothing.
collision3d::RayHit seen(const std::optional<collision3d::RayHit>& hit) {
    return hit.value_or(collision3d::RayHit{});
}

} // namespace

TEST_CASE("collision3d: a ray meets the nearest box, sphere or capsule, and its surface") {
    ge::app::App app = game();
    const ge::ecs::Entity wall = shaped(app, {0.0F, 1.0F, -5.0F});
    CHECK(app.world().insert(wall, collision3d::Box{4.0F, 2.0F, 1.0F}));
    const ge::ecs::Entity orb = shaped(app, {0.0F, 1.0F, -3.0F});
    CHECK(app.world().insert(orb, collision3d::Sphere{0.5F}));
    const ge::ecs::Entity post = shaped(app, {2.0F, 0.9F, 0.0F});
    CHECK(app.world().insert(post, collision3d::Capsule{0.4F, 1.8F}));
    const ge::Vec3 eye{0.0F, 1.0F, 0.0F};

    // Straight ahead (-Z): the ball first, then, without it, the wall.
    auto hit = collision3d::raycast(app.world(), eye, {0.0F, 0.0F, -1.0F}, 10.0F);
    REQUIRE(hit.has_value());
    CHECK(seen(hit).entity == orb);
    CHECK(near(seen(hit).distance, 2.5F));
    CHECK(near(seen(hit).normal.z, 1.0F));
    hit = collision3d::raycast(app.world(), eye, {0.0F, 0.0F, -1.0F}, 10.0F,
                               [orb](ge::ecs::Entity entity) { return entity != orb; });
    REQUIRE(hit.has_value());
    CHECK(seen(hit).entity == wall);
    CHECK(near(seen(hit).distance, 4.5F));
    CHECK(near(seen(hit).point.z, -4.5F));
    // Too short a reach meets nothing.
    CHECK(!collision3d::raycast(app.world(), eye, {0.0F, 0.0F, -1.0F}, 2.0F).has_value());
    // To the right (+X): the side of the capsule; from high above: its top.
    hit = collision3d::raycast(app.world(), eye, {1.0F, 0.0F, 0.0F}, 10.0F);
    REQUIRE(hit.has_value());
    CHECK(seen(hit).entity == post);
    CHECK(near(seen(hit).distance, 1.6F));
    CHECK(near(seen(hit).normal.x, -1.0F));
    hit = collision3d::raycast(app.world(), {2.0F, 5.0F, 0.0F}, {0.0F, -2.0F, 0.0F}, 10.0F);
    REQUIRE(hit.has_value());
    CHECK(near(seen(hit).distance, 3.2F));
    CHECK(near(seen(hit).normal.y, 1.0F));
    // A ray from inside a shape does not see it: the eye of a body inside its own capsule.
    hit = collision3d::raycast(app.world(), {2.0F, 1.5F, 0.0F}, {-1.0F, 0.0F, -1.5F}, 10.0F);
    CHECK(!hit.has_value() || hit->entity != post);
    // A hidden shape is not seen.
    CHECK(app.world().insert(orb, transform2d::Hidden{}));
    hit = collision3d::raycast(app.world(), eye, {0.0F, 0.0F, -1.0F}, 10.0F);
    REQUIRE(hit.has_value());
    CHECK(seen(hit).entity == wall);
}

TEST_CASE("collision3d: a ray meets a turned box on its slanted face") {
    ge::app::App app = game();
    const ge::ecs::Entity ramp = floor_box(app, 30.0F);
    // Straight down onto the slope at the origin: its face looks up and towards +Z.
    const auto hit =
        collision3d::raycast(app.world(), {0.0F, 5.0F, 0.0F}, {0.0F, -1.0F, 0.0F}, 10.0F);
    REQUIRE(hit.has_value());
    CHECK(seen(hit).entity == ramp);
    CHECK(near(seen(hit).normal.y, std::cos(ge::radians(30.0F))));
    CHECK(near(seen(hit).normal.z, std::sin(ge::radians(30.0F))));
}

TEST_CASE("collision3d: what a shape placed somewhere would go into") {
    ge::app::App app = game();
    const ge::ecs::Entity ground = floor_box(app, 0.0F);
    const ge::ecs::Entity body = shaped(app, {0.0F, 0.85F, 0.0F});
    CHECK(app.world().insert(body, collision3d::Capsule{0.4F, 1.8F}));
    const auto found_shape = collision3d::body_of(app.world(), body);
    REQUIRE(found_shape.has_value());
    const collision3d::Shape shape = found_shape.value_or(collision3d::Shape{});
    const auto found = collision3d::overlaps(app.world(), shape, body);
    REQUIRE(found.size() == 1U);
    CHECK(found[0].solid == ground);
    CHECK(near(found[0].hit.depth, 0.05F));
    CHECK(!collision3d::is_free(app.world(), shape, body));
    CHECK(collision3d::is_free(app.world(), shape, body, 0.06F));
}
