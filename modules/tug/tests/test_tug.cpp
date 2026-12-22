#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/lottery/lottery.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/tug/tug.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace {

namespace lottery = ge::mod::lottery;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;
namespace tug = ge::mod::tug;

struct Scene {
    ge::app::App app;
    ge::ecs::Entity entity;
    int surges = 0;
    int won = 0;
    int broken = 0;
    int slipped = 0;

    Scene() {
        transform2d::install(app);
        tag::install(app);
        lottery::install(app);
        tug::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(
            ge::app::ActionNames{{"start", "stop", "pull", "surge", "won", "broken", "slipped"}});
        entity = app.world().spawn();
        tug::Tug side;
        side.start = 0;
        side.stop = 1;
        side.pull = 2;
        side.surge_action = 3;
        side.won_action = 4;
        side.broken_action = 5;
        side.slipped_action = 6;
        CHECK(app.world().insert(entity, side));
    }

    [[nodiscard]] tug::Tug& side() { return *app.world().get<tug::Tug>(entity); }

    void run(int ticks) {
        for (int i = 0; i < ticks; ++i) {
            app.run_frames(1);
            const auto* actions = app.world().resource<ge::app::Actions>();
            surges += actions->pressed("surge") ? 1 : 0;
            won += actions->pressed("won") ? 1 : 0;
            broken += actions->pressed("broken") ? 1 : 0;
            slipped += actions->pressed("slipped") ? 1 : 0;
        }
    }

    /// Presses an action for one tick (after one without it: it has to go down again).
    void tap(const char* action) {
        run(1);
        app.world().resource<ge::app::Actions>()->raise(action);
        run(1);
    }

    void pull(float value) { app.world().resource<ge::app::LiveInput>()->set("pull", value); }

    /// Plays as a careful player would, pulling below the middle of the band, until it ends;
    /// the ticks it took.
    int play() {
        tap("start");
        int ticks = 0;
        while (side().on && ticks < 6000) {
            pull(side().tension < side().center ? 1.0F : 0.0F);
            run(1);
            ticks += 1;
        }
        run(2);
        return ticks;
    }
};

} // namespace

TEST_CASE("tug: the tension kept in the band wins, and nothing moves before the start") {
    Scene scene;
    scene.pull(1.0F);
    scene.run(60);
    CHECK(scene.side().tension == 0.0F);
    const int ticks = scene.play();
    CHECK(scene.won == 1);
    CHECK(scene.side().wins == 1U);
    CHECK(scene.surges > 0);
    CHECK(ticks >= 300); // 0.2 a second: five seconds at the least
    CHECK(ticks < 1200); // and not much more, for the surges
    CHECK(scene.side().tired > 0.5F);
    CHECK(!scene.side().on);
}

TEST_CASE("tug: pulling without a pause breaks it") {
    Scene scene;
    scene.tap("start");
    scene.pull(1.0F);
    scene.run(300);
    CHECK(scene.broken == 1);
    CHECK(scene.side().breaks == 1U);
    CHECK(scene.side().strain == 1.0F);
}

TEST_CASE("tug: never pulling lets the rival slip away, unless it cannot") {
    Scene scene;
    scene.tap("start");
    scene.run(500);
    CHECK(scene.slipped == 1);
    CHECK(scene.side().slips == 1U);
    scene.side().slack_time = 0.0F;
    scene.tap("start");
    scene.run(1500);
    CHECK(scene.side().on);
    CHECK(scene.side().progress == 0.0F);
    scene.tap("stop");
    CHECK(!scene.side().on);
    CHECK(scene.slipped == 1);
}

TEST_CASE("tug: the strain eases off below the edge of the band") {
    Scene scene;
    scene.tap("start");
    scene.pull(1.0F);
    while (scene.side().on && scene.side().strain < 0.4F) {
        scene.run(1);
    }
    scene.pull(0.0F);
    scene.run(110);
    CHECK(scene.side().on);
    CHECK(scene.side().strain < 0.2F);
}

TEST_CASE("tug: a rival that yields nothing takes longer, and one that never tires is fresh") {
    Scene scene;
    const int light = scene.play();
    tug::Rival strong;
    strong.strength = 1.4F;
    strong.yield = 0.0F;
    strong.stamina = 0.0F;
    strong.calm_min = 1.0F;
    strong.calm_max = 1.0F;
    CHECK(scene.app.world().insert(scene.entity, strong));
    const int heavy = scene.play();
    CHECK(heavy > light);
    CHECK(scene.side().tired == 0.0F);
}

TEST_CASE("tug: a trigger half pressed is half a pull") {
    Scene scene;
    scene.tap("start");
    scene.pull(0.5F);
    const float before = scene.side().tension;
    scene.run(10);
    // (0.8 - 0.6) / 2 a second, for a sixth of a second.
    CHECK(std::abs(scene.side().tension - before - (0.1F / 6.0F)) < 1e-3F);
}

TEST_CASE("tug: the rival may be a tagged entity, or the one a link points to") {
    Scene scene;
    auto& world = scene.app.world();
    const auto other = world.spawn();
    tug::Rival quick;
    quick.calm_min = 0.1F;
    quick.calm_max = 0.1F;
    CHECK(world.insert(other, quick));
    CHECK(world.insert(other, tag::Tag{3}));
    scene.side().rival = 3;
    scene.tap("start");
    CHECK(scene.side().timer <= 0.1F);

    const auto* table = world.resource<ge::app::FieldTable>();
    const auto found = std::ranges::find_if(
        table->entries, [](const auto& entry) { return entry.name == "lottery.Draw.drawn"; });
    REQUIRE(found != table->entries.end());
    const auto holder = world.spawn();
    lottery::Draw draw;
    draw.drawn = other.to_link();
    CHECK(world.insert(holder, draw));
    CHECK(world.insert(holder, tag::Tag{4}));
    scene.side().rival = 4;
    scene.side().link = static_cast<std::uint32_t>(found - table->entries.begin());
    scene.tap("start");
    CHECK(scene.side().timer <= 0.1F);
    world.get<lottery::Draw>(holder)->drawn = 0U; // nothing drawn: a rival like any other
    scene.tap("start");
    CHECK(scene.side().timer >= 1.4F);
}

TEST_CASE("tug: a Disabled Tug stands still") {
    Scene scene;
    scene.tap("start");
    const float tension = scene.side().tension;
    CHECK(scene.app.world().insert(scene.entity, transform2d::Disabled{}));
    scene.run(60);
    CHECK(scene.side().tension == tension);
}
