#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/reaction/reaction.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <map>
#include <string>

namespace {

namespace reaction = ge::mod::reaction;
namespace transform2d = ge::mod::transform2d;

/// A Cue whose actions are all heard, and counted.
struct Scene {
    ge::app::App app;
    ge::ecs::Entity entity;
    std::map<std::string, int> heard;

    Scene() {
        transform2d::install(app);
        reaction::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::ActionNames{
            {"start", "stop", "press", "cue", "feint", "hit", "early", "late"}});
        entity = app.world().spawn();
        reaction::Cue cue;
        cue.start = 0;
        cue.stop = 1;
        cue.press = 2;
        cue.cue_action = 3;
        cue.feint_action = 4;
        cue.hit_action = 5;
        cue.early_action = 6;
        cue.late_action = 7;
        cue.wait_min = 1.0F;
        cue.wait_max = 2.0F;
        cue.window = 0.5F; // 30 ticks
        CHECK(app.world().insert(entity, cue));
    }

    [[nodiscard]] reaction::Cue& cue() { return *app.world().get<reaction::Cue>(entity); }

    void run(int ticks) {
        for (int i = 0; i < ticks; ++i) {
            app.run_frames(1);
            const auto* actions = app.world().resource<ge::app::Actions>();
            for (const char* name : {"cue", "feint", "hit", "early", "late"}) {
                heard[name] += actions->pressed(name) ? 1 : 0;
            }
        }
    }

    /// Presses an action for the next tick, and runs it.
    void tap(const char* action) {
        app.world().resource<ge::app::Actions>()->raise(action);
        run(1);
    }

    /// Runs until the cue is open; how many ticks it took.
    int wait_for_cue() {
        int ticks = 0;
        while (cue().state != 2U && ticks < 1000) {
            run(1);
            ticks += 1;
        }
        return ticks;
    }
};

} // namespace

TEST_CASE("reaction: the cue comes within its bounds, and a press in time is a hit") {
    Scene scene;
    scene.run(200);
    CHECK(scene.heard["cue"] == 0); // nothing before the start
    scene.tap("start");
    const int ticks = scene.wait_for_cue();
    CHECK(ticks >= 59);
    CHECK(ticks <= 121);
    scene.run(5);
    CHECK(scene.heard["cue"] == 1);
    scene.tap("press");
    scene.run(1);
    CHECK(scene.heard["hit"] == 1);
    CHECK(scene.cue().hits == 1U);
    CHECK(scene.cue().state == 0U);
    CHECK(scene.cue().sharp > 0.7F);
    CHECK(scene.cue().sharp < 0.9F);
}

TEST_CASE("reaction: a cue left alone is a miss, and waits again when asked to") {
    Scene scene;
    scene.tap("start");
    static_cast<void>(scene.wait_for_cue());
    scene.run(32);
    CHECK(scene.heard["late"] == 1);
    CHECK(scene.cue().state == 0U);
    scene.cue().again = true;
    scene.tap("start");
    static_cast<void>(scene.wait_for_cue());
    scene.run(32);
    CHECK(scene.heard["late"] == 2);
    CHECK(scene.cue().state == 1U);
    CHECK(scene.cue().misses == 2U);
}

TEST_CASE("reaction: a press too soon starts the wait again, or ends it") {
    Scene scene;
    scene.tap("start");
    scene.run(40);
    scene.tap("press");
    scene.run(1);
    CHECK(scene.heard["early"] == 1);
    CHECK(scene.cue().state == 1U);
    CHECK(scene.cue().left > 0.9F); // drawn anew
    scene.cue().early_ends = true;
    scene.tap("press");
    CHECK(scene.cue().state == 0U);
    CHECK(scene.cue().early == 2U);
}

TEST_CASE("reaction: false cues come before the real one, never more than asked") {
    Scene scene;
    scene.cue().feints = 3;
    int most = 0;
    for (int i = 0; i < 20; ++i) {
        const int before = scene.heard["feint"];
        scene.tap("start");
        static_cast<void>(scene.wait_for_cue());
        most = std::max(most, scene.heard["feint"] - before);
        scene.tap("press");
    }
    CHECK(most >= 2);
    CHECK(most <= 3);
    CHECK(scene.cue().hits == 20U);
}

TEST_CASE("reaction: the pace shortens the wait or holds it, stop ends it, Disabled freezes it") {
    Scene scene;
    scene.cue().pace = 0.0F;
    scene.tap("start");
    scene.run(300);
    CHECK(scene.cue().state == 1U);
    scene.cue().pace = 4.0F;
    CHECK(scene.wait_for_cue() <= 31);
    scene.tap("stop");
    CHECK(scene.cue().state == 0U);
    scene.tap("start");
    const float left = scene.cue().left;
    CHECK(scene.app.world().insert(scene.entity, transform2d::Disabled{}));
    scene.run(200);
    CHECK(scene.cue().left == left);
    CHECK(scene.heard["late"] == 0);
}
