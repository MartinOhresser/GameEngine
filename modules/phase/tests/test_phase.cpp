#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/lists.hpp"
#include "ge/app/save.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/phase/phase.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cstdint>
#include <string>
#include <utility>
#include <vector>

namespace {

namespace phase = ge::mod::phase;
namespace transform2d = ge::mod::transform2d;

constexpr std::uint32_t play = 0;
constexpr std::uint32_t won = 1;
constexpr std::uint32_t paused = 2;

struct Scene {
    ge::app::App app;
    ge::ecs::Entity holder;

    Scene() {
        transform2d::install(app);
        phase::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::ActionNames{{"win", "pause", "resume", "restart"}});
        holder = app.world().spawn();
        CHECK(app.world().insert(holder, phase::Phase{play}));
    }

    [[nodiscard]] std::uint32_t current() const {
        return app.world().get<phase::Phase>(holder)->current;
    }

    ge::ecs::Entity with_transition(std::uint32_t action, std::uint32_t from, bool any,
                                    std::uint32_t to) {
        const auto entity = app.world().spawn();
        CHECK(app.world().insert(entity, phase::Transition{action, from, any, to}));
        return entity;
    }

    void press(const char* action) {
        app.world().resource<ge::app::Actions>()->raise(action);
        app.run_frames(3);
    }
};

} // namespace

TEST_CASE("phase: an action moves the game to another phase") {
    Scene scene;
    scene.with_transition(0, 0, true, won);
    CHECK(scene.current() == play);
    scene.app.run_frames(3);
    CHECK(scene.current() == play);
    scene.press("win");
    CHECK(scene.current() == won);
}

TEST_CASE("phase: a transition only applies from the phases it lists") {
    Scene scene;
    scene.with_transition(2, 1U << paused, false, play); // resume: only out of a pause
    scene.press("resume");
    CHECK(scene.current() == play); // not paused: nothing happens
    scene.with_transition(1, 1U << play, false, paused);
    scene.press("pause");
    CHECK(scene.current() == paused);
    scene.press("resume");
    CHECK(scene.current() == play);
}

TEST_CASE("phase: of several ways open to one action, the lowest order is taken") {
    Scene scene;
    // Written in any order: what counts is their order field, among those that are not switched off.
    CHECK(scene.app.world().insert(scene.app.world().spawn(), phase::Transition{0, 0, true, paused, 3}));
    const auto first = scene.app.world().spawn();
    CHECK(scene.app.world().insert(first, phase::Transition{0, 0, true, won, 1}));
    scene.press("win");
    CHECK(scene.current() == won);

    CHECK(scene.app.world().insert(first, transform2d::Disabled{}));
    scene.press("win");
    CHECK(scene.current() == paused);
}

TEST_CASE("phase: an entity shown in some phases is hidden in the others") {
    Scene scene;
    scene.with_transition(0, 0, true, won);
    scene.with_transition(3, 0, true, play);
    const auto banner = scene.app.world().spawn();
    CHECK(scene.app.world().insert(banner, phase::ShowIn{1U << won}));
    const auto board = scene.app.world().spawn();
    CHECK(scene.app.world().insert(board, phase::ShowIn{(1U << play) | (1U << won)}));
    scene.app.run_frames(2);
    CHECK(scene.app.world().has<transform2d::Hidden>(banner));
    CHECK(!scene.app.world().has<transform2d::Hidden>(board));
    scene.press("win");
    CHECK(!scene.app.world().has<transform2d::Hidden>(banner));
    CHECK(!scene.app.world().has<transform2d::Hidden>(board));
    scene.press("restart");
    CHECK(scene.app.world().has<transform2d::Hidden>(banner));
}

TEST_CASE("phase: a transition that is switched off does nothing") {
    Scene scene;
    const auto locked = scene.with_transition(0, 0, true, won);
    CHECK(scene.app.world().insert(locked, transform2d::Disabled{}));
    scene.press("win");
    CHECK(scene.current() == play);
    CHECK(scene.app.world().remove<transform2d::Disabled>(locked));
    scene.press("win");
    CHECK(scene.current() == won);
}

TEST_CASE("phase: an entity active in some phases is switched off in the others") {
    Scene scene;
    scene.with_transition(0, 0, true, won);
    const auto board = scene.app.world().spawn();
    CHECK(scene.app.world().insert(board, phase::ActiveIn{1U << play}));
    scene.app.run_frames(2);
    CHECK(!scene.app.world().has<transform2d::Disabled>(board));
    scene.press("win");
    CHECK(scene.app.world().has<transform2d::Disabled>(board));
    CHECK(!scene.app.world().has<transform2d::Hidden>(board)); // still shown
}

TEST_CASE("phase: a game with no Phase entity leaves everything alone") {
    ge::app::App app;
    transform2d::install(app);
    phase::install(app);
    app.world().insert_resource(ge::app::ActionNames{{"go"}});
    const auto entity = app.world().spawn();
    CHECK(app.world().insert(entity, phase::ShowIn{1U}));
    app.run_frames(3);
    CHECK(!app.world().has<transform2d::Hidden>(entity));
}

namespace {

/// A game of three steps in a row, kept under the record "progress".
struct Story : Scene {
    Story() {
        ge::app::ListNames lists;
        lists.lists.emplace_back("record", std::vector<std::string>{"progress"});
        app.world().insert_resource(std::move(lists));
        // play -(win)-> won -(pause)-> paused
        with_transition(0, 1U << play, false, won);
        with_transition(1, 1U << won, false, paused);
    }

    ge::ecs::Entity keeper(bool resume, std::uint32_t forget = 4294967295U) {
        const auto entity = app.world().spawn();
        phase::Keep keep;
        keep.resume = resume;
        keep.forget = forget;
        CHECK(app.world().insert(entity, keep));
        return entity;
    }

    ge::app::SaveData& save() { return *app.world().resource<ge::app::SaveData>(); }
};

} // namespace

TEST_CASE("phase: a Keep saves the phase reached each time it changes") {
    Story story;
    const auto keeper = story.keeper(false);
    story.app.run_frames(1);
    CHECK(story.save().get("progress", -1) == play);
    CHECK(story.app.world().get<phase::Keep>(keeper)->saved);
    story.press("win");
    CHECK(story.save().get("progress", -1) == won);
}

TEST_CASE("phase: a Keep that resumes goes the player's way to the saved phase") {
    Story story;
    int wins = 0;
    story.app.add_system(ge::app::Stage::FixedUpdate, [&wins](ge::ecs::World& world) {
        wins += world.resource<ge::app::Actions>()->pressed("win") ? 1 : 0;
    });
    story.save().set("progress", paused);
    const auto keeper = story.keeper(true);
    story.app.run_frames(10);
    CHECK(story.current() == paused);
    CHECK(wins == 1); // what answers to the way's actions saw them
    CHECK(story.app.world().get<phase::Keep>(keeper)->resumed);
    CHECK(story.app.world().get<phase::Keep>(keeper)->steps == 2U);
    CHECK(story.save().get("progress", -1) == paused);
}

TEST_CASE("phase: a Keep that resumes with nothing saved, or no way there, stops") {
    Story story;
    const auto fresh = story.keeper(true);
    story.app.run_frames(2);
    CHECK(story.app.world().get<phase::Keep>(fresh)->resumed);
    CHECK(story.current() == play);
    Story lost;
    lost.save().set("progress", 9); // no such phase: the way ends
    const auto keeper = lost.keeper(true);
    lost.app.run_frames(10);
    CHECK(lost.app.world().get<phase::Keep>(keeper)->resumed);
    CHECK(lost.current() == paused);
}

TEST_CASE("phase: a Keep's forget action forgets what was saved, even without a phase") {
    Story story;
    story.save().set("progress", won);
    // A title screen: no Phase there.
    CHECK(story.app.world().despawn(story.holder));
    const auto keeper = story.keeper(false, 3);
    story.app.run_frames(1);
    CHECK(story.app.world().get<phase::Keep>(keeper)->saved);
    CHECK(story.app.world().get<phase::Keep>(keeper)->stored == static_cast<std::uint32_t>(won));
    story.press("restart");
    CHECK(!story.save().has("progress"));
    CHECK(!story.app.world().get<phase::Keep>(keeper)->saved);
    CHECK(story.app.world().get<phase::Keep>(keeper)->stored == 0U);
}

TEST_CASE("phase: a Keep's skip action goes the way to skip_to, forward only") {
    Story story;
    story.app.world().insert_resource(
        ge::app::ActionNames{{"win", "pause", "resume", "restart", "skip"}});
    int wins = 0;
    story.app.add_system(ge::app::Stage::FixedUpdate, [&wins](ge::ecs::World& world) {
        wins += world.resource<ge::app::Actions>()->pressed("win") ? 1 : 0;
    });
    const auto keeper = story.keeper(false);
    story.app.world().get<phase::Keep>(keeper)->skip = 4U;
    story.app.world().get<phase::Keep>(keeper)->skip_to = paused;
    story.app.run_frames(2);
    story.press("skip");
    story.app.run_frames(5);
    CHECK(story.current() == paused);
    CHECK(wins == 1); // what answers to the way's actions saw them
    CHECK(!story.app.world().get<phase::Keep>(keeper)->skipping);
    CHECK(story.save().get("progress", -1) == paused);
    story.app.world().get<phase::Keep>(keeper)->skip_to = play; // behind: nothing to skip
    story.press("skip");
    story.app.run_frames(5);
    CHECK(story.current() == paused);
    CHECK(wins == 1);
}
