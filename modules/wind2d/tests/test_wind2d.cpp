#include "ge/app/app.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/wind2d/wind2d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>

namespace {

namespace sprite2d = ge::mod::sprite2d;
namespace transform2d = ge::mod::transform2d;
namespace wind2d = ge::mod::wind2d;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    sprite2d::install(app);
    wind2d::install(app);
    CHECK(app.module_problems().empty());
    return app;
}

/// Something 40 wide and 100 high standing at (x, 200), its Position at its foot.
ge::ecs::Entity plant(ge::app::App& app, float x, wind2d::Sway sway = {}) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{x, 200.0F}));
    sprite2d::Sprite sprite;
    sprite.width = 40.0F;
    sprite.height = 100.0F;
    sprite.pivot_y = 1.0F;
    CHECK(app.world().insert(entity, sprite));
    CHECK(app.world().insert(entity, sway));
    return entity;
}

void blowing(ge::app::App& app, float strength, float gust) {
    wind2d::Wind wind;
    wind.strength = strength;
    wind.gust = gust;
    CHECK(app.world().insert(app.world().spawn(), wind));
}

wind2d::Sway still() {
    wind2d::Sway sway;
    sway.flutter = 0.0F;
    return sway;
}

} // namespace

TEST_CASE("wind2d: with no wind and no flutter, it stands straight") {
    auto app = game();
    const auto thing = plant(app, 100.0F, still());
    app.run_frames(60);
    CHECK(app.world().get<sprite2d::Sprite>(thing)->bend == 0.0F);
}

TEST_CASE("wind2d: a steady wind bends its top reach units its way, in time") {
    auto app = game();
    blowing(app, -1.0F, 0.0F);
    const auto thing = plant(app, 100.0F, still());
    app.run_frames(2);
    const float early = app.world().get<sprite2d::Sprite>(thing)->bend;
    app.run_frames(300);
    const float late = app.world().get<sprite2d::Sprite>(thing)->bend;
    CHECK(early < 0.0F && early > -10.0F);
    CHECK(std::abs(late - -20.0F) < 0.5F);
    CHECK(app.world().get<wind2d::Sway>(thing)->bend == late);
}

TEST_CASE("wind2d: gusts make it stronger, never weaker, and come and go") {
    auto app = game();
    blowing(app, 0.2F, 0.5F);
    float low = 10.0F;
    float high = -10.0F;
    for (int t = 0; t < 900; t += 1) {
        app.run_frames(1);
        app.world().each<const wind2d::Wind>([&](ge::ecs::Entity, const wind2d::Wind& wind) {
            low = std::min(low, wind.now);
            high = std::max(high, wind.now);
        });
    }
    CHECK(low >= 0.2F - 0.001F);
    CHECK(low < 0.21F);
    CHECK(high > 0.45F);
    CHECK(high <= 0.7F + 0.001F);
}

TEST_CASE("wind2d: it flutters, each thing in its own time") {
    auto app = game();
    const auto one = plant(app, 100.0F);
    const auto two = plant(app, 260.0F);
    float most = 0.0F;
    float apart = 0.0F;
    for (int t = 0; t < 240; t += 1) {
        app.run_frames(1);
        const float a = app.world().get<sprite2d::Sprite>(one)->bend;
        const float b = app.world().get<sprite2d::Sprite>(two)->bend;
        most = std::max(most, std::abs(a));
        apart = std::max(apart, std::abs(a - b));
    }
    CHECK(most > 0.3F);
    CHECK(most < 4.0F);
    CHECK(apart > 0.1F);
}

TEST_CASE("wind2d: a Parter going through it pushes its top away, the nearer the more") {
    auto app = game();
    wind2d::Sway sway = still();
    sway.part = 30.0F;
    const auto thing = plant(app, 100.0F, sway);
    const ge::ecs::Entity body = app.world().spawn();
    CHECK(app.world().insert(body, transform2d::Position{90.0F, 180.0F}));
    CHECK(app.world().insert(body, wind2d::Parter{}));
    app.run_frames(240);
    const float near = app.world().get<sprite2d::Sprite>(thing)->bend;
    CHECK(near > 10.0F);
    app.world().get<transform2d::Position>(body)->x = 120.0F; // now on its right, farther
    app.run_frames(240);
    const float other = app.world().get<sprite2d::Sprite>(thing)->bend;
    CHECK(other < 0.0F && -other < near);
    app.world().get<transform2d::Position>(body)->x = 400.0F; // out of it
    app.run_frames(240);
    CHECK(std::abs(app.world().get<sprite2d::Sprite>(thing)->bend) < 0.5F);
}
