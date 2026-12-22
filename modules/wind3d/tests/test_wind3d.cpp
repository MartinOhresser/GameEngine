#include "ge/app/app.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/wind3d/breeze.hpp"
#include "ge/mod/wind3d/wind3d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>

namespace {

namespace wind3d = ge::mod::wind3d;

ge::app::App game() {
    ge::app::App app;
    wind3d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    return app;
}

} // namespace

TEST_CASE("wind3d: no Wind is still air, a Wind blows the way it is turned") {
    ge::app::App app = game();
    CHECK(wind3d::breeze_of(app.world()).still());
    CHECK(wind3d::breeze_of(app.world()).at({1.0F, 2.0F, 3.0F}, 5.0F) == ge::Vec3{});
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, wind3d::Wind{-90.0F, 3.0F, 0.0F, 6.0F, 8.0F, 0.0F}));
    const ge::Vec3 blown = wind3d::breeze_of(app.world()).at({}, 1.0F);
    CHECK(std::abs(blown.x - 3.0F) < 1e-4F);
    CHECK(std::abs(blown.y) < 1e-4F);
    CHECK(std::abs(blown.z) < 1e-4F);
}

TEST_CASE("wind3d: gusts come and go, and reach what is downwind later") {
    ge::app::App app = game();
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, wind3d::Wind{-90.0F, 1.0F, 4.0F, 5.0F, 10.0F, 0.0F}));
    float low = 100.0F;
    float high = 0.0F;
    for (int i = 0; i < 600; i += 1) {
        app.run_frames(1);
        const float now = app.world().get<wind3d::Wind>(entity)->now;
        low = std::min(low, now);
        high = std::max(high, now);
    }
    CHECK(low >= 0.999F);
    CHECK(low < 1.1F);
    CHECK(high > 3.0F);
    CHECK(high <= 5.001F);
    const wind3d::Breeze breeze = wind3d::breeze_of(app.world());
    // 20 m downwind, a gust passes 2 s later.
    CHECK(std::abs(breeze.strength({20.0F, 0.0F, 0.0F}, 7.0F) - breeze.strength({}, 5.0F)) < 1e-3F);
}

TEST_CASE("wind3d: only the oldest Wind blows") {
    ge::app::App app = game();
    const ge::ecs::Entity first = app.world().spawn();
    CHECK(app.world().insert(first, wind3d::Wind{0.0F, 2.0F, 0.0F, 6.0F, 0.0F, 0.0F}));
    const ge::ecs::Entity second = app.world().spawn();
    CHECK(app.world().insert(second, wind3d::Wind{0.0F, 9.0F, 0.0F, 6.0F, 0.0F, 0.0F}));
    app.run_frames(1);
    CHECK(app.world().get<wind3d::Wind>(first)->now == 2.0F);
    CHECK(app.world().get<wind3d::Wind>(second)->now == 0.0F);
}
