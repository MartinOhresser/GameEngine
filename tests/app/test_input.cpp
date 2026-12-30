#include "ge/app/app.hpp"
#include "ge/app/input.hpp"

#include "../support/mini_test.hpp"

#include <chrono>
#include <vector>

using ge::app::Actions;
using ge::app::App;
using ge::app::ScriptedInput;
using ge::app::Stage;

TEST_CASE("actions: unset actions are zero, values are kept") {
    Actions actions;
    CHECK(actions.value("jump") == 0.0F);
    CHECK(!actions.down("jump"));
    actions.set("move_x", -0.5F);
    CHECK(actions.value("move_x") == -0.5F);
    CHECK(actions.down("move_x"));
    actions.set("move_x", 1.0F);
    CHECK(actions.value("move_x") == 1.0F);
    CHECK(actions.values().size() == 1U);
}

TEST_CASE("actions: pressed and released last one tick") {
    Actions actions;
    actions.begin_tick();
    actions.set("jump", 1.0F);
    CHECK(actions.pressed("jump"));
    CHECK(!actions.released("jump"));
    actions.begin_tick();
    CHECK(!actions.pressed("jump")); // still held, no longer new
    CHECK(actions.down("jump"));
    actions.begin_tick();
    actions.set("jump", 0.0F);
    CHECK(actions.released("jump"));
    CHECK(!actions.pressed("jump"));
    actions.begin_tick();
    CHECK(!actions.released("jump"));
}

TEST_CASE("actions: the hash depends on the values") {
    Actions a;
    const Actions b;
    ge::Hasher first;
    ge::Hasher second;
    a.hash(first);
    b.hash(second);
    CHECK(first.value() == second.value());
    a.set("jump", 1.0F);
    ge::Hasher third;
    a.hash(third);
    CHECK(third.value() != first.value());
}

TEST_CASE("scripted input: events apply at their tick, in order") {
    ScriptedInput script;
    script.add(5, "jump", 1.0F);
    script.add(2, "move_x", 1.0F);
    script.add(5, "jump", 0.0F); // same tick: the later one wins
    script.add(9, "move_x", 0.0F);
    CHECK(script.size() == 4U);
    Actions actions;
    script.apply(1, actions);
    CHECK(actions.values().empty());
    script.apply(2, actions);
    CHECK(actions.value("move_x") == 1.0F);
    script.apply(5, actions);
    CHECK(actions.value("jump") == 0.0F);
    script.apply(8, actions);
    CHECK(actions.value("move_x") == 1.0F);
    script.apply(9, actions);
    CHECK(actions.value("move_x") == 0.0F);
}

TEST_CASE("scripted input: letting go keeps what is held for a time, and what is to come") {
    ScriptedInput script;
    script.add(1, "save", 1.0F); // no event puts it back: a hand holds it
    script.add(1, "walk", 1.0F);
    script.add(6, "walk", 0.0F);
    script.add(4, "talk", 1.0F);
    script.add(5, "talk", 0.0F);
    Actions actions;
    script.apply(1, actions);
    script.let_go();
    Actions later;
    script.apply(2, later);
    CHECK(later.value("save") == 0.0F);
    CHECK(later.value("walk") == 1.0F);
    script.apply(4, later);
    CHECK(later.value("talk") == 1.0F);
    script.apply(6, later);
    CHECK(later.value("walk") == 0.0F);
    CHECK(later.value("talk") == 0.0F);
}

TEST_CASE("app: the script drives the actions tick by tick") {
    App app;
    app.world().resource<ScriptedInput>()->add(0, "move_x", 1.0F);
    app.world().resource<ScriptedInput>()->add(3, "move_x", 0.0F);
    int seen = 0;
    int pressed_ticks = 0;
    app.add_system(
        Stage::FixedUpdate,
        [&](ge::ecs::World& world) {
            const auto* actions = world.resource<Actions>();
            seen += actions->down("move_x") ? 1 : 0;
            pressed_ticks += actions->pressed("move_x") ? 1 : 0;
        },
        "test.read");
    app.run_frames(6);
    CHECK(seen == 3);          // ticks 0, 1 and 2
    CHECK(pressed_ticks == 1); // only tick 0
}

TEST_CASE("app: the same script gives the same world") {
    const auto run = [](float strength) {
        App app;
        app.world().resource<ScriptedInput>()->add(2, "move_x", strength);
        app.run_frames(5);
        return app.world().fingerprint();
    };
    CHECK(run(1.0F) == run(1.0F));
    CHECK(run(1.0F) != run(0.5F));
}

TEST_CASE("app: live input sets actions at the start of each tick, like a script") {
    App app;
    int pressed_ticks = 0;
    app.add_system(
        Stage::FixedUpdate,
        [&pressed_ticks](ge::ecs::World& world) {
            pressed_ticks += world.resource<Actions>()->pressed("jump") ? 1 : 0;
        },
        "test.read");
    auto* live = app.world().resource<ge::app::LiveInput>();
    REQUIRE(live != nullptr);
    CHECK(live->value("jump") == 0.0F);
    live->set("jump", 1.0F);
    live->set("jump", 1.0F); // setting again changes nothing
    CHECK(live->values().size() == 1U);
    app.run_frames(3);
    CHECK(pressed_ticks == 1); // seen on the first tick only
    CHECK(app.world().resource<Actions>()->down("jump"));
    live->set("jump", 0.0F);
    app.run_frames(1);
    CHECK(!app.world().resource<Actions>()->down("jump"));
}

TEST_CASE("app: what the script holds wins over the player until the script lets it go") {
    App app;
    auto* live = app.world().resource<ge::app::LiveInput>();
    REQUIRE(live != nullptr);
    live->set("move_x", 0.0F); // a window maps every key, held or not, every frame
    app.world().resource<ScriptedInput>()->add(1, "move_x", 1.0F); // a cutscene walks him
    app.world().resource<ScriptedInput>()->add(4, "move_x", 0.0F);
    std::vector<float> seen;
    app.add_system(
        Stage::FixedUpdate,
        [&seen](ge::ecs::World& world) {
            seen.push_back(world.resource<Actions>()->value("move_x"));
        },
        "test.read");
    app.run_frames(6);
    const std::vector<float> expected = {0.0F, 1.0F, 1.0F, 1.0F, 0.0F, 0.0F};
    CHECK(seen == expected);
    live->set("move_x", -1.0F); // let go: the player's own again
    app.run_frames(1);
    CHECK(seen.back() == -1.0F);
}

TEST_CASE("actions: a raised action is pressed for the whole next tick, whatever the order") {
    Actions actions;
    actions.begin_tick();
    actions.raise("start"); // during tick 0, by a system that ran late
    CHECK(!actions.pressed("start"));
    actions.apply_raised();
    CHECK(!actions.pressed("start")); // nothing for tick 0
    actions.begin_tick();             // tick 1
    actions.apply_raised();
    CHECK(actions.pressed("start")); // every system of tick 1 sees it
    CHECK(actions.down("start"));
    actions.begin_tick(); // tick 2: it lasted one tick
    actions.apply_raised();
    CHECK(!actions.down("start"));
    CHECK(actions.released("start"));
}

TEST_CASE("app: a motion reaches one tick only, on top of the held value, however many frames") {
    App app;
    std::vector<float> seen;
    app.add_system(
        Stage::FixedUpdate,
        [&seen](ge::ecs::World& world) {
            seen.push_back(world.resource<Actions>()->value("look_x"));
        },
        "test.read");
    auto* live = app.world().resource<ge::app::LiveInput>();
    REQUIRE(live != nullptr);
    live->add_motion("look_x", 3.0F);
    live->add_motion("look_x", 4.0F);         // two motions of one frame add up
    app.advance(std::chrono::nanoseconds(0)); // a frame without a tick keeps them
    live->add_motion("look_x", 1.0F);
    app.run_frames(3);
    live->set("look_x", 0.5F); // a held value as well
    live->add_motion("look_x", 2.0F);
    app.run_frames(2);
    const std::vector<float> expected = {8.0F, 0.0F, 0.0F, 2.5F, 0.5F};
    CHECK(seen == expected);
}

TEST_CASE("scripted input: what waits for the game is put off by every tick of a pause") {
    ge::app::ScriptedInput script;
    ge::app::Actions actions;
    script.add(2, "own", 1.0F, true);
    script.add(3, "other", 1.0F);
    const auto tick = [&](std::uint64_t at, bool paused) {
        actions.begin_tick();
        script.apply(at, actions, paused);
    };
    tick(0, false);
    tick(1, true);
    tick(2, true);
    tick(3, true);
    CHECK(actions.pressed("other")); // the script of a test keeps its ticks
    CHECK(!actions.down("own"));
    tick(4, false);
    CHECK(!actions.down("own"));
    tick(5, false);
    CHECK(actions.pressed("own")); // its tick, and three of pause
}
