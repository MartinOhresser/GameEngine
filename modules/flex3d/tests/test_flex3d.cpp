#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/flex3d/flex3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"
#include "ge/mod/wind3d/wind3d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>

namespace {

namespace flex3d = ge::mod::flex3d;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;
namespace wind3d = ge::mod::wind3d;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    transform3d::install(app);
    wind3d::install(app);
    flex3d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    app.world().insert_resource(ge::app::ActionNames{{"use"}});
    return app;
}

template <typename Component>
ge::ecs::Entity spawn(ge::app::App& app, const Component& component, float x = 0.0F) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{x, 0.0F, 0.0F}));
    CHECK(app.world().insert(entity, component));
    return entity;
}

transform3d::Flex flex_of(ge::app::App& app, ge::ecs::Entity entity) {
    const auto* flex = app.world().get<transform3d::Flex>(entity);
    CHECK(flex != nullptr);
    return flex != nullptr ? *flex : transform3d::Flex{};
}

} // namespace

TEST_CASE("flex3d: what sways leans the way the wind blows, each in its own time") {
    ge::app::App app = game();
    const ge::ecs::Entity still = spawn(app, flex3d::Sway{});
    app.run_frames(1);
    CHECK(flex_of(app, still) == transform3d::Flex{});
    // A wind towards +X, 4 m/s: 2 degrees each, give or take the flutter.
    const ge::ecs::Entity wind = app.world().spawn();
    CHECK(app.world().insert(wind, wind3d::Wind{-90.0F, 4.0F, 0.0F, 6.0F, 0.0F, 0.0F}));
    const ge::ecs::Entity plant = spawn(app, flex3d::Sway{2.0F, 25.0F, 0.5F, 1.0F});
    const ge::ecs::Entity other = spawn(app, flex3d::Sway{2.0F, 25.0F, 0.5F, 1.0F}, 2.0F);
    float low = 0.0F;
    float high = -90.0F;
    bool apart = false;
    for (int i = 0; i < 120; i += 1) {
        app.run_frames(1);
        const float lean = flex_of(app, plant).lean_z; // its top goes towards +X
        low = std::min(low, lean);
        high = std::max(high, lean);
        apart = apart || std::abs(lean - flex_of(app, other).lean_z) > 0.5F;
    }
    CHECK(low < -9.0F);
    CHECK(low >= -10.1F);
    CHECK(high > -7.0F);
    CHECK(high <= -5.9F);
    CHECK(apart);
    // However strong the wind, no more than most.
    app.world().get<wind3d::Wind>(wind)->speed = 100.0F;
    app.run_frames(1);
    CHECK(std::abs(flex_of(app, plant).lean_z + 25.0F) < 1e-3F);
}

TEST_CASE("flex3d: a Pop bounces on its action and comes back to its shape") {
    ge::app::App app = game();
    flex3d::Pop pop;
    pop.action = 0U;
    pop.tall = 0.5F;
    pop.wide = -0.2F;
    pop.lean = 10.0F;
    pop.ticks = 40U;
    pop.swings = 1.0F;
    const ge::ecs::Entity chest = spawn(app, pop);
    app.world().resource<ge::app::ScriptedInput>()->add(2, "use", 1.0F);
    app.run_frames(2);
    CHECK(flex_of(app, chest) == transform3d::Flex{});
    app.run_frames(9); // near the top of its first swing
    const transform3d::Flex up = flex_of(app, chest);
    CHECK(up.tall > 1.2F);
    CHECK(up.wide < 0.95F);
    CHECK(up.lean_x < -3.0F); // towards -Z
    app.run_frames(20);
    CHECK(flex_of(app, chest).tall < 1.0F);
    app.run_frames(20);
    CHECK(flex_of(app, chest) == transform3d::Flex{});
}

TEST_CASE("flex3d: a Pop starts by its go, over a sway, and not while disabled") {
    ge::app::App app = game();
    flex3d::Pop pop;
    pop.go = true;
    const ge::ecs::Entity plant = spawn(app, pop);
    CHECK(app.world().insert(plant, flex3d::Sway{}));
    const ge::ecs::Entity off = spawn(app, pop);
    CHECK(app.world().insert(off, transform2d::Disabled{}));
    app.run_frames(5);
    CHECK(flex_of(app, plant).tall > 1.05F);
    CHECK(!app.world().get<flex3d::Pop>(plant)->go);
    CHECK(flex_of(app, off).tall == 1.0F);
}
