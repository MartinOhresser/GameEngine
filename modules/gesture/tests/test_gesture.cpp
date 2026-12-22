#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/gesture/gesture.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <string>

namespace {

namespace gesture = ge::mod::gesture;
namespace transform2d = ge::mod::transform2d;

struct Scene {
    ge::app::App app;
    ge::ecs::Entity watcher;

    Scene() {
        transform2d::install(app);
        gesture::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::ActionNames{
            {"pointer_x", "pointer_y", "press", "go_left", "go_right", "go_up", "go_down"}});
        watcher = app.world().spawn();
        gesture::Swipe swipe;
        swipe.pointer_x = 0;
        swipe.pointer_y = 1;
        swipe.press = 2;
        swipe.left = 3;
        swipe.right = 4;
        swipe.up = 5;
        swipe.down = 6;
        swipe.min_distance = 40.0F;
        swipe.max_ticks = 10;
        CHECK(app.world().insert(watcher, swipe));
    }

    /// A finger goes down at (x0, y0) on tick 1 and up at (x1, y1) `lasting` ticks later; the
    /// actions that were raised are collected until the game has run a few ticks more.
    std::string swipe(float x0, float y0, float x1, float y1, std::uint64_t lasting) {
        auto* input = app.world().resource<ge::app::ScriptedInput>();
        input->add(1, "pointer_x", x0);
        input->add(1, "pointer_y", y0);
        input->add(1, "press", 1.0F);
        input->add(1 + lasting, "pointer_x", x1);
        input->add(1 + lasting, "pointer_y", y1);
        input->add(1 + lasting, "press", 0.0F);
        std::string seen;
        for (std::uint64_t tick = 0; tick < lasting + 6; ++tick) {
            app.run_frames(1);
            for (const char* name : {"go_left", "go_right", "go_up", "go_down"}) {
                if (app.world().resource<ge::app::Actions>()->pressed(name)) {
                    seen += std::string(name) + " ";
                }
            }
        }
        return seen;
    }
};

} // namespace

TEST_CASE("gesture: a swipe raises the action of the direction it went in") {
    Scene right;
    CHECK(right.swipe(100.0F, 100.0F, 180.0F, 110.0F, 5) == "go_right ");
    Scene left;
    CHECK(left.swipe(200.0F, 100.0F, 120.0F, 90.0F, 5) == "go_left ");
    Scene up;
    CHECK(up.swipe(100.0F, 300.0F, 110.0F, 200.0F, 5) == "go_up "); // y grows downwards
    Scene down;
    CHECK(down.swipe(100.0F, 100.0F, 90.0F, 200.0F, 5) == "go_down ");
}

TEST_CASE("gesture: the axis with the bigger movement counts") {
    Scene scene;
    CHECK(scene.swipe(100.0F, 100.0F, 170.0F, 150.0F, 5) == "go_right ");
}

TEST_CASE("gesture: a movement that is too short or too slow is not a swipe") {
    Scene tap;
    CHECK(tap.swipe(100.0F, 100.0F, 110.0F, 105.0F, 3).empty());
    Scene slow;
    CHECK(slow.swipe(100.0F, 100.0F, 220.0F, 100.0F, 25).empty()); // max_ticks is 10
    Scene exact;
    CHECK(exact.swipe(100.0F, 100.0F, 140.0F, 100.0F, 10) == "go_right "); // 40 pixels, 10 ticks
}

TEST_CASE("gesture: a direction with no action raises nothing") {
    Scene scene;
    scene.app.world().get<gesture::Swipe>(scene.watcher)->right = 4294967295U;
    CHECK(scene.swipe(100.0F, 100.0F, 200.0F, 100.0F, 5).empty());
}

TEST_CASE("gesture: a Disabled Swipe does nothing, and forgets a swipe begun before") {
    Scene scene;
    CHECK(scene.app.world().insert(scene.watcher, transform2d::Disabled{}));
    CHECK(scene.swipe(100.0F, 100.0F, 200.0F, 100.0F, 5).empty());
}

TEST_CASE("gesture: a swipe after another one works too") {
    Scene scene;
    CHECK(scene.swipe(100.0F, 100.0F, 200.0F, 100.0F, 5) == "go_right ");
    auto* input = scene.app.world().resource<ge::app::ScriptedInput>();
    const std::uint64_t base = scene.app.tick_count();
    input->add(base + 1, "pointer_x", 200.0F);
    input->add(base + 1, "press", 1.0F);
    input->add(base + 4, "pointer_x", 100.0F);
    input->add(base + 4, "press", 0.0F);
    std::string seen;
    for (int i = 0; i < 8; ++i) {
        scene.app.run_frames(1);
        seen += scene.app.world().resource<ge::app::Actions>()->pressed("go_left") ? "L" : "";
    }
    CHECK(seen == "L");
}

namespace {

/// A Charge on the action "hold": released "go", tapped "tap", dropped by "drop".
struct Loading {
    ge::app::App app;
    ge::ecs::Entity entity;
    int went = 0;
    int tapped = 0;

    Loading() {
        transform2d::install(app);
        gesture::install(app);
        app.world().insert_resource(ge::app::ActionNames{{"hold", "go", "tap", "drop"}});
        entity = app.world().spawn();
        gesture::Charge charge;
        charge.action = 0;
        charge.full = 0.5F; // 30 ticks
        charge.released = 1;
        charge.short_action = 2;
        charge.cancel = 3;
        CHECK(app.world().insert(entity, charge));
    }

    [[nodiscard]] gesture::Charge& charge() { return *app.world().get<gesture::Charge>(entity); }

    void run(int ticks) {
        for (int i = 0; i < ticks; ++i) {
            app.run_frames(1);
            const auto* actions = app.world().resource<ge::app::Actions>();
            went += actions->pressed("go") ? 1 : 0;
            tapped += actions->pressed("tap") ? 1 : 0;
        }
    }

    void hold(const char* action, bool down, int ticks) {
        app.world().resource<ge::app::LiveInput>()->set(action, down ? 1.0F : 0.0F);
        run(ticks);
    }
};

} // namespace

TEST_CASE("gesture: a held press loads a power, given once when it is let go") {
    Loading scene;
    scene.hold("hold", true, 16); // pressed, then 15 ticks: half of it
    CHECK(scene.charge().charging);
    CHECK(std::abs(scene.charge().power - 0.5F) < 1e-3F);
    CHECK(scene.charge().load == scene.charge().power);
    CHECK(scene.went == 0);
    scene.hold("hold", false, 5);
    CHECK(scene.charge().load == 0.0F);
    CHECK(scene.went == 1);
    CHECK(!scene.charge().charging);
    CHECK(std::abs(scene.charge().power - 0.5F) < 1e-3F); // kept for whoever throws
    scene.hold("hold", true, 60);
    CHECK(scene.charge().power == 1.0F); // it stays full
    scene.hold("hold", false, 3);
    CHECK(scene.charge().times == 2U);
}

TEST_CASE("gesture: a Charge that swings comes back down, a tap is short, cancel drops it") {
    Loading scene;
    scene.charge().swing = true;
    scene.charge().min = 0.2F;
    scene.hold("hold", true, 46); // 45 ticks: up, and half of the way down
    CHECK(std::abs(scene.charge().power - 0.5F) < 1e-3F);
    scene.hold("drop", true, 1);
    CHECK(scene.charge().power == 0.0F);
    scene.hold("drop", false, 1);
    scene.hold("hold", false, 3);
    CHECK(scene.went == 0);
    scene.hold("hold", true, 3);
    scene.hold("hold", false, 3);
    CHECK(scene.went == 0);
    CHECK(scene.tapped == 1);
}

TEST_CASE("gesture: a Disabled Charge drops what it was loading") {
    Loading scene;
    scene.hold("hold", true, 10);
    CHECK(scene.app.world().insert(scene.entity, transform2d::Disabled{}));
    scene.run(2);
    CHECK(!scene.charge().charging);
    scene.hold("hold", false, 3);
    CHECK(scene.went == 0);
}
