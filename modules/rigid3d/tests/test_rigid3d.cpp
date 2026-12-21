#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/rigid3d/rigid3d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>

namespace {

namespace collision3d = ge::mod::collision3d;
namespace rigid3d = ge::mod::rigid3d;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

ge::app::App game() {
    ge::app::App app;
    tag::install(app);
    transform2d::install(app);
    transform3d::install(app);
    collision3d::install(app);
    rigid3d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    return app;
}

ge::ecs::Entity marble(ge::app::App& app, ge::Vec3 at) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{at.x, at.y, at.z}));
    CHECK(app.world().insert(entity, transform3d::Velocity{}));
    CHECK(app.world().insert(entity, collision3d::Sphere{0.5F}));
    CHECK(app.world().insert(entity, collision3d::Contacts{}));
    CHECK(app.world().insert(entity, rigid3d::Body{}));
    CHECK(app.world().insert(entity, rigid3d::Roll{}));
    return entity;
}

void ground(ge::app::App& app, float pitch, float y = -0.5F) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{0.0F, y, 0.0F}));
    CHECK(app.world().insert(entity, transform3d::Rotation{0.0F, pitch, 0.0F}));
    CHECK(app.world().insert(entity, collision3d::Box{40.0F, 1.0F, 40.0F}));
    CHECK(app.world().insert(entity, collision3d::Solid{0.0F, 0.0F}));
}

} // namespace

TEST_CASE("rigid3d: a body falls, faster and faster") {
    ge::app::App app = game();
    const ge::ecs::Entity ball = marble(app, {0.0F, 10.0F, 0.0F});
    app.run_frames(60);
    const float y = app.world().get<transform3d::Position>(ball)->y;
    CHECK(y < 6.0F); // about half of g in a second
    CHECK(y > 5.0F);
}

TEST_CASE("rigid3d: a ball rests on flat ground and rolls down a slope") {
    ge::app::App flat = game();
    ground(flat, 0.0F);
    const ge::ecs::Entity still = marble(flat, {0.0F, 0.5F, 0.0F});
    flat.run_frames(120);
    const auto& rest = *flat.world().get<transform3d::Position>(still);
    CHECK(std::abs(rest.y - 0.5F) < 0.05F);
    CHECK(std::abs(rest.z) < 1e-3F);

    ge::app::App slope = game();
    ground(slope, 15.0F); // rises towards -Z: down is +Z
    const ge::ecs::Entity rolling = marble(slope, {0.0F, 0.6F, 0.0F});
    slope.run_frames(60);
    CHECK(slope.world().get<transform3d::Position>(rolling)->z > 0.5F);
    CHECK(slope.world().get<collision3d::Contacts>(rolling)->grounded);
    // It turns around X as it goes towards +Z: its top goes forward.
    const auto* turned = slope.world().get<transform3d::Orientation>(rolling);
    REQUIRE(turned != nullptr);
    CHECK(std::abs(turned->w) < 0.999F);
    CHECK(slope.world().get<rigid3d::Roll>(rolling)->spin_x > 0.0F);
}

TEST_CASE("rigid3d: the actions push along the frame's axes, never beyond max_speed") {
    ge::app::App app = game();
    ground(app, 0.0F);
    const ge::ecs::Entity ball = marble(app, {0.0F, 0.5F, 0.0F});
    rigid3d::Push push;
    push.force = 10.0F;
    push.max_speed = 3.0F;
    push.frame = 0U;
    CHECK(app.world().insert(ball, push));
    app.world().insert_resource(ge::app::ActionNames{{"move_x", "move_y"}});
    // The frame looks towards +X (a yaw of -90): forward is +X.
    const ge::ecs::Entity eye = app.world().spawn();
    CHECK(app.world().insert(eye, tag::Tag{0U}));
    CHECK(app.world().insert(eye, transform3d::Rotation{-90.0F, -30.0F, 0.0F}));
    app.world().resource<ge::app::Actions>()->set("move_y", -1.0F); // up: forward
    app.run_frames(120);
    const auto& velocity = *app.world().get<transform3d::Velocity>(ball);
    CHECK(velocity.x > 2.9F);
    CHECK(velocity.x < 3.01F);
    CHECK(std::abs(velocity.z) < 1e-3F);
}
