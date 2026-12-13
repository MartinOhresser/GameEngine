#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/render.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/follow2d/follow2d.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <numbers>

namespace {

namespace follow2d = ge::mod::follow2d;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;

constexpr std::uint32_t leader_tag = 3U;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    tag::install(app);
    ge::mod::sprite2d::install(app);
    follow2d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    return app;
}

ge::ecs::Entity leader(ge::app::App& app, float x, float y, float speed_x) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{x, y}));
    CHECK(app.world().insert(entity, transform2d::Velocity{speed_x, 0.0F}));
    CHECK(app.world().insert(entity, tag::Tag{leader_tag}));
    return entity;
}

ge::ecs::Entity follower(ge::app::App& app, const follow2d::Follow& follow) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{}));
    CHECK(app.world().insert(entity, follow));
    return entity;
}

const transform2d::Position& at(ge::app::App& app, ge::ecs::Entity entity) {
    return *app.world().get<transform2d::Position>(entity);
}

} // namespace

TEST_CASE("follow2d: ahead puts the follower along the way its target goes, in any direction") {
    ge::app::App app = game();
    const ge::ecs::Entity lead = leader(app, 100.0F, 100.0F, 30.0F);
    app.world().get<transform2d::Velocity>(lead)->y = -40.0F; // up and right: a length of 50
    follow2d::Follow follow;
    follow.target = leader_tag;
    follow.ahead = 50.0F;
    follow.stiffness = 1.0F;
    const ge::ecs::Entity entity = follower(app, follow);
    app.run_frames(1);
    const transform2d::Position& lead_at = at(app, lead);
    CHECK(std::abs(at(app, entity).x - (lead_at.x + 30.0F)) < 0.01F);
    CHECK(std::abs(at(app, entity).y - (lead_at.y - 40.0F)) < 0.01F);
    CHECK(std::abs(app.world().get<follow2d::Follow>(entity)->speed - 50.0F) < 0.01F);
    // Stopped, it keeps the way it last went.
    *app.world().get<transform2d::Velocity>(lead) = transform2d::Velocity{0.0F, 0.0F};
    app.run_frames(1);
    CHECK(std::abs(at(app, entity).x - (at(app, lead).x + 30.0F)) < 0.01F);
    CHECK(app.world().get<follow2d::Follow>(entity)->speed == 0.0F);
}

TEST_CASE("follow2d: a follower glides to the place near its target, a share at a time") {
    ge::app::App app = game();
    leader(app, 100.0F, 50.0F, 0.0F);
    follow2d::Follow follow;
    follow.target = leader_tag;
    follow.offset_x = -20.0F;
    follow.offset_y = -10.0F;
    follow.stiffness = 0.5F;
    const ge::ecs::Entity entity = follower(app, follow);
    app.run_frames(1);
    CHECK(at(app, entity).x == 40.0F);
    CHECK(at(app, entity).y == 20.0F);
    app.run_frames(40);
    CHECK(std::abs(at(app, entity).x - 80.0F) < 0.01F);
    CHECK(std::abs(at(app, entity).y - 40.0F) < 0.01F);
}

TEST_CASE("follow2d: turn keeps the offset on the same side of where the target goes") {
    ge::app::App app = game();
    const ge::ecs::Entity target = leader(app, 0.0F, 0.0F, -60.0F);
    follow2d::Follow follow;
    follow.target = leader_tag;
    follow.offset_x = -30.0F;
    follow.stiffness = 1.0F;
    follow.turn = true;
    const ge::ecs::Entity entity = follower(app, follow);
    app.run_frames(1);
    // Going left: the follower is on its right.
    CHECK(at(app, entity).x == at(app, target).x + 30.0F);
    app.world().get<transform2d::Velocity>(target)->x = 0.0F;
    app.run_frames(1);
    CHECK(at(app, entity).x == at(app, target).x + 30.0F); // standing still keeps the side
    app.world().get<transform2d::Velocity>(target)->x = 60.0F;
    app.run_frames(1);
    CHECK(at(app, entity).x == at(app, target).x - 30.0F);
    CHECK(app.world().get<follow2d::Follow>(entity)->side == 1);
}

TEST_CASE("follow2d: the wave floats the follower around its place, and comes back") {
    ge::app::App app = game();
    leader(app, 0.0F, 0.0F, 0.0F);
    follow2d::Follow follow;
    follow.target = leader_tag;
    follow.stiffness = 1.0F;
    follow.wave_x = 10.0F;
    follow.wave_y = 4.0F;
    follow.wave_period = 1.0F;
    const ge::ecs::Entity entity = follower(app, follow);
    app.run_frames(15); // a quarter of a second at 60 ticks a second: the x wave at its top
    CHECK(std::abs(at(app, entity).x - 10.0F) < 0.01F);
    CHECK(std::abs(at(app, entity).y) < 0.01F);
    app.run_frames(45);
    CHECK(std::abs(at(app, entity).x) < 0.01F);
    CHECK(std::abs(at(app, entity).y) < 0.01F);
}

TEST_CASE("follow2d: the owner can be the target, and a missing target leaves it alone") {
    ge::app::App app = game();
    const ge::ecs::Entity owner = leader(app, 70.0F, 0.0F, 0.0F);
    follow2d::Follow follow;
    follow.owner = true;
    follow.stiffness = 1.0F;
    const ge::ecs::Entity pet = follower(app, follow);
    CHECK(app.world().insert(pet, transform2d::Owner{owner.to_link()}));
    follow.owner = false;
    follow.target = leader_tag + 1U;
    const ge::ecs::Entity lost = follower(app, follow);
    app.run_frames(1);
    CHECK(at(app, pet).x == 70.0F);
    CHECK(at(app, lost).x == 0.0F);
    static_cast<void>(app.world().despawn(owner));
    app.run_frames(1);
    CHECK(at(app, pet).x == 70.0F);
}

TEST_CASE("follow2d: way_x and way_y point the way, and way_turn turns it round slowly") {
    ge::app::App app = game();
    app.world().insert_resource(ge::app::ActionNames{{"aim_x", "aim_y"}});
    const ge::ecs::Entity lead = leader(app, 100.0F, 100.0F, 0.0F);
    follow2d::Follow follow;
    follow.target = leader_tag;
    follow.ahead = 10.0F;
    follow.stiffness = 1.0F;
    follow.way_x = 0U;
    follow.way_y = 1U;
    const ge::ecs::Entity entity = follower(app, follow);
    auto* actions = app.world().resource<ge::app::Actions>();
    actions->set("aim_y", -1.0F); // up
    app.run_frames(1);
    CHECK(std::abs(at(app, entity).x - at(app, lead).x) < 0.01F);
    CHECK(std::abs(at(app, entity).y - (at(app, lead).y - 10.0F)) < 0.01F);
    // To the right, turning at most 90 degrees a second: a tick (1/60 s) turns it by 1.5.
    app.world().get<follow2d::Follow>(entity)->way_turn = 90.0F;
    actions->set("aim_x", 1.0F);
    actions->set("aim_y", 0.0F);
    app.run_frames(1);
    const float turned = 1.5F * std::numbers::pi_v<float> / 180.0F;
    CHECK(std::abs(at(app, entity).x - (at(app, lead).x + 10.0F * std::sin(turned))) < 0.01F);
    // Let go, it keeps its way.
    actions->set("aim_x", 0.0F);
    app.run_frames(1);
    CHECK(std::abs(at(app, entity).x - (at(app, lead).x + 10.0F * std::sin(turned))) < 0.01F);
}

namespace {

bool near(float a, float b) {
    return std::abs(a - b) < 0.01F;
}

/// A leader showing cell 1 of atlas 0, 80 units wide for 40 pixels (2 units a pixel), whose
/// point 0 is (10, -5) pixels from the middle of cell 1.
ge::ecs::Entity pictured(ge::app::App& app) {
    ge::app::AtlasPoints points;
    points.atlases.push_back({40, 40, {{{0.0F, 0.0F}, {10.0F, -5.0F}}}});
    app.world().insert_resource(std::move(points));
    const ge::ecs::Entity entity = leader(app, 100.0F, 100.0F, 0.0F);
    ge::mod::sprite2d::Sprite sprite;
    sprite.frame = 1U;
    sprite.width = 80.0F;
    sprite.height = 80.0F;
    CHECK(app.world().insert(entity, sprite));
    return entity;
}

} // namespace

TEST_CASE("follow2d: with point, the follower sits on that point of the target's picture") {
    ge::app::App app = game();
    const ge::ecs::Entity target = pictured(app);
    follow2d::Follow follow;
    follow.target = leader_tag;
    follow.point = 0U;
    follow.stiffness = 1.0F;
    follow.offset_x = 500.0F; // not used while the picture has the point
    const ge::ecs::Entity hand = follower(app, follow);
    app.run_frames(1);
    CHECK(near(at(app, hand).x, 120.0F));
    CHECK(near(at(app, hand).y, 90.0F));
    // Flipped, the point is mirrored; turned a quarter, it turns with the picture.
    app.world().get<ge::mod::sprite2d::Sprite>(target)->flip_x = true;
    CHECK(app.world().insert(target, transform2d::Rotation{90.0F}));
    app.run_frames(1);
    CHECK(near(at(app, hand).x, 110.0F)); // (-20, -10) turned a quarter: (10, -20)
    CHECK(near(at(app, hand).y, 80.0F));
    // A cell without the point: the offset.
    app.world().get<ge::mod::sprite2d::Sprite>(target)->frame = 5U;
    app.run_frames(1);
    CHECK(near(at(app, hand).x, 600.0F));
}

TEST_CASE("follow2d: with turned, the offset turns with the target") {
    ge::app::App app = game();
    const ge::ecs::Entity target = leader(app, 0.0F, 0.0F, 0.0F);
    CHECK(app.world().insert(target, transform2d::Rotation{90.0F}));
    follow2d::Follow follow;
    follow.target = leader_tag;
    follow.offset_x = 10.0F;
    follow.stiffness = 1.0F;
    follow.turned = true;
    const ge::ecs::Entity side = follower(app, follow);
    app.run_frames(1);
    CHECK(near(at(app, side).x, 0.0F));
    CHECK(near(at(app, side).y, 10.0F)); // its right points down the screen
}

TEST_CASE("follow2d: with toward, ahead points to another entity, wherever the target goes") {
    ge::app::App app = game();
    static_cast<void>(leader(app, 0.0F, 0.0F, 50.0F)); // going right
    const ge::ecs::Entity far = app.world().spawn();
    CHECK(app.world().insert(far, transform2d::Position{0.0F, -1000.0F}));
    CHECK(app.world().insert(far, tag::Tag{9U}));
    follow2d::Follow follow;
    follow.target = leader_tag;
    follow.toward = 9U;
    follow.ahead = 20.0F;
    follow.stiffness = 1.0F;
    const ge::ecs::Entity guide = follower(app, follow);
    app.run_frames(1);
    const transform2d::Position& leader_at = at(app, guide);
    CHECK(std::abs(leader_at.y - -20.0F) < 0.5F); // up, toward it, not along the way it goes
}

TEST_CASE("follow2d: with nearest, toward is the nearest of its tag; angle and distance follow") {
    ge::app::App app = game();
    static_cast<void>(leader(app, 0.0F, 0.0F, 0.0F));
    const ge::ecs::Entity older = app.world().spawn(); // the oldest, but far away
    CHECK(app.world().insert(older, transform2d::Position{0.0F, -1000.0F}));
    CHECK(app.world().insert(older, tag::Tag{9U}));
    const ge::ecs::Entity close = app.world().spawn();
    CHECK(app.world().insert(close, transform2d::Position{300.0F, 0.0F}));
    CHECK(app.world().insert(close, tag::Tag{9U}));
    follow2d::Follow follow;
    follow.target = leader_tag;
    follow.toward = 9U;
    follow.nearest = true;
    follow.ahead = 20.0F;
    follow.stiffness = 1.0F;
    const ge::ecs::Entity guide = follower(app, follow);
    app.run_frames(1);
    CHECK(std::abs(at(app, guide).x - 20.0F) < 0.5F); // right, toward the near one
    const auto* kept = app.world().get<follow2d::Follow>(guide);
    REQUIRE(kept != nullptr);
    CHECK(std::abs(kept->angle) < 0.5F);
    CHECK(std::abs(kept->distance - 300.0F) < 0.5F);
    static_cast<void>(app.world().despawn(close)); // the far one is left: up
    app.run_frames(1);
    kept = app.world().get<follow2d::Follow>(guide);
    REQUIRE(kept != nullptr);
    CHECK(std::abs(kept->angle - -90.0F) < 0.5F);
    CHECK(std::abs(kept->distance - 1000.0F) < 0.5F);
    static_cast<void>(app.world().despawn(older)); // none left: no distance, the way kept
    app.run_frames(1);
    kept = app.world().get<follow2d::Follow>(guide);
    REQUIRE(kept != nullptr);
    CHECK(kept->distance < 0.0F);
}

TEST_CASE("follow2d: with away, it keeps clear of the nearest of a tag, and comes back after") {
    ge::app::App app = game();
    static_cast<void>(leader(app, 0.0F, 0.0F, 0.0F));
    const ge::ecs::Entity threat = app.world().spawn();
    CHECK(app.world().insert(threat, transform2d::Position{-1000.0F, 0.0F}));
    CHECK(app.world().insert(threat, tag::Tag{9U}));
    follow2d::Follow follow;
    follow.target = leader_tag;
    follow.away = 9U;
    follow.away_reach = 200.0F;
    follow.stiffness = 1.0F;
    const ge::ecs::Entity shy = follower(app, follow);
    app.run_frames(1);
    CHECK(std::abs(at(app, shy).x) < 0.5F);                     // far off: at its place
    app.world().get<transform2d::Position>(threat)->x = -50.0F; // near, on its left
    app.run_frames(1);
    CHECK(std::abs(at(app, shy).x - 150.0F) < 0.5F); // at the edge of its reach, on the right
    app.world().get<transform2d::Position>(threat)->x = -1000.0F;
    app.run_frames(1);
    CHECK(std::abs(at(app, shy).x) < 0.5F); // gone: back at its place
}

TEST_CASE("follow2d: with away_level, it keeps clear sideways only, at its own height") {
    ge::app::App app = game();
    static_cast<void>(leader(app, 0.0F, 0.0F, 0.0F));
    const ge::ecs::Entity threat = app.world().spawn();
    CHECK(app.world().insert(threat, transform2d::Position{-30.0F, -120.0F}));
    CHECK(app.world().insert(threat, tag::Tag{9U}));
    follow2d::Follow follow;
    follow.target = leader_tag;
    follow.away = 9U;
    follow.away_reach = 200.0F;
    follow.away_level = true;
    follow.stiffness = 1.0F;
    const ge::ecs::Entity shy = follower(app, follow);
    app.run_frames(1);
    // 120 above it: 160 to its side (200 away), its height kept.
    CHECK(std::abs(at(app, shy).x - 130.0F) < 0.5F);
    CHECK(std::abs(at(app, shy).y) < 0.5F);
}
