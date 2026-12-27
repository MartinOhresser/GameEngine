#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/toggle/toggle.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cstdint>

namespace {

namespace tag = ge::mod::tag;
namespace toggle = ge::mod::toggle;
namespace transform2d = ge::mod::transform2d;

constexpr std::uint32_t map_tag = 4U;

struct Screen {
    ge::app::App app;
    std::uint64_t tick = 0;
    ge::ecs::Entity map;
    ge::ecs::Entity shown;
    ge::ecs::Entity hidden;

    explicit Screen(bool hold) {
        transform2d::install(app);
        tag::install(app);
        toggle::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::ActionNames{{"map"}});
        map = app.world().spawn();
        CHECK(app.world().insert(map, toggle::Toggle{0U, hold}));
        CHECK(app.world().insert(map, tag::Tag{map_tag}));
        shown = app.world().spawn();
        CHECK(app.world().insert(shown, toggle::ShownBy{map_tag}));
        hidden = app.world().spawn();
        CHECK(app.world().insert(hidden, toggle::ShownBy{map_tag, true}));
    }
    void press(std::uint64_t ticks) {
        auto* input = app.world().resource<ge::app::ScriptedInput>();
        input->add(tick, "map", 1.0F);
        input->add(tick + ticks, "map", 0.0F);
    }
    void run(std::uint64_t ticks) {
        app.run_frames(static_cast<std::uint32_t>(ticks));
        tick += ticks;
    }
    bool on() { return app.world().get<toggle::Toggle>(map)->on; }
    bool visible(ge::ecs::Entity entity) { return !app.world().has<transform2d::Hidden>(entity); }
};

} // namespace

TEST_CASE("toggle: a press switches it on, another off; what follows it shows and hides") {
    Screen screen(false);
    screen.run(1);
    CHECK(!screen.visible(screen.shown));
    CHECK(screen.visible(screen.hidden));
    screen.press(3);
    screen.run(5);
    CHECK(screen.on());
    CHECK(screen.visible(screen.shown));
    CHECK(!screen.visible(screen.hidden));
    screen.press(3);
    screen.run(5);
    CHECK(!screen.on());
    CHECK(!screen.visible(screen.shown));
    CHECK(screen.app.world().get<toggle::Toggle>(screen.map)->times == 1U);
}

TEST_CASE("toggle: with hold it is on only while the action is held") {
    Screen screen(true);
    screen.press(10);
    screen.run(5);
    CHECK(screen.on());
    screen.run(10);
    CHECK(!screen.on());
}

TEST_CASE("toggle: ActiveBy switches an entity off while its toggle is on") {
    Screen screen(false);
    const ge::ecs::Entity hero = screen.app.world().spawn();
    CHECK(screen.app.world().insert(hero, toggle::ActiveBy{map_tag, true}));
    screen.run(1);
    CHECK(!screen.app.world().has<transform2d::Disabled>(hero));
    screen.app.world().get<toggle::Toggle>(screen.map)->on = true; // set by a rule, say
    screen.run(1);
    CHECK(screen.app.world().has<transform2d::Disabled>(hero));
}

namespace {

/// Two ticks after resume is pressed: the game is no longer paused, and runs again.
void check_resumed(ge::app::App& app, ge::ecs::Entity pause, const int& simulated) {
    app.run_frames(2);
    CHECK(!app.world().resource<ge::app::Time>()->paused);
    CHECK(!app.world().get<toggle::Toggle>(pause)->on);
    app.run_frames(1);
    CHECK(simulated > 3);
}

/// The sub-page opens: the first page hides, and the menu, switched off, does not close.
void open_page_then_try_closing(ge::app::App& app, ge::ecs::Entity menu, ge::ecs::Entity first) {
    auto* input = app.world().resource<ge::app::ScriptedInput>();
    input->add(3, "page", 1.0F);
    input->add(4, "page", 0.0F);
    app.run_frames(3);
    CHECK(app.world().has<transform2d::Hidden>(first));
    input->add(6, "menu", 1.0F); // ignored: the menu is switched off
    input->add(7, "menu", 0.0F);
    app.run_frames(3);
    CHECK(app.world().get<toggle::Toggle>(menu)->on);
}

} // namespace

TEST_CASE("toggle: a Toggle that pauses stops the game; off resumes it; others wait") {
    ge::app::App app;
    transform2d::install(app);
    tag::install(app);
    toggle::install(app);
    app.world().insert_resource(ge::app::ActionNames{{"pause", "resume", "map"}});
    int simulated = 0;
    app.add_system(
        ge::app::Stage::FixedUpdate, [&simulated](ge::ecs::World&) { simulated += 1; },
        "simulation");
    const ge::ecs::Entity pause = app.world().spawn();
    toggle::Toggle pauses{0U};
    pauses.off = 1U;
    pauses.pauses = true;
    CHECK(app.world().insert(pause, pauses));
    const ge::ecs::Entity map = app.world().spawn();
    CHECK(app.world().insert(map, toggle::Toggle{2U}));
    auto* input = app.world().resource<ge::app::ScriptedInput>();
    input->add(2, "pause", 1.0F);
    input->add(3, "pause", 0.0F);
    input->add(5, "map", 1.0F); // while paused: the map does not open
    input->add(6, "map", 0.0F);
    input->add(8, "resume", 1.0F);
    input->add(9, "resume", 0.0F);
    app.run_frames(2);
    CHECK(simulated == 2);
    app.run_frames(1);
    CHECK(app.world().resource<ge::app::Time>()->paused);
    app.run_frames(5);
    CHECK(simulated == 3); // the tick of the press still ran, then it waited
    CHECK(!app.world().get<toggle::Toggle>(map)->on);
    check_resumed(app, pause, simulated);
}

TEST_CASE("toggle: with while_paused it hears what ends the pause") {
    ge::app::App app;
    transform2d::install(app);
    tag::install(app);
    toggle::install(app);
    app.world().insert_resource(ge::app::ActionNames{{"pause", "resume"}});
    toggle::Toggle pauses{0U};
    pauses.off = 1U;
    toggle::Toggle follows = pauses;
    pauses.pauses = true;
    follows.while_paused = true;
    CHECK(app.world().insert(app.world().spawn(), pauses));
    const ge::ecs::Entity away = app.world().spawn();
    CHECK(app.world().insert(away, follows));
    auto* input = app.world().resource<ge::app::ScriptedInput>();
    input->add(2, "pause", 1.0F);
    input->add(3, "pause", 0.0F);
    input->add(6, "resume", 1.0F);
    app.run_frames(4);
    CHECK(app.world().resource<ge::app::Time>()->paused);
    CHECK(app.world().get<toggle::Toggle>(away)->on);
    app.run_frames(4);
    CHECK(!app.world().resource<ge::app::Time>()->paused);
    CHECK(!app.world().get<toggle::Toggle>(away)->on);
}

TEST_CASE("toggle: with also, a second toggle must hold too; a Toggle switched off ignores keys") {
    ge::app::App app;
    transform2d::install(app);
    tag::install(app);
    toggle::install(app);
    app.world().insert_resource(ge::app::ActionNames{{"menu", "page"}});
    const auto menu = app.world().spawn();
    CHECK(app.world().insert(menu, toggle::Toggle{0U}));
    CHECK(app.world().insert(menu, tag::Tag{1U}));
    const auto page = app.world().spawn();
    CHECK(app.world().insert(page, toggle::Toggle{1U}));
    CHECK(app.world().insert(page, tag::Tag{2U}));
    // The first page of the menu: the menu open, its sub-page closed.
    const auto first = app.world().spawn();
    toggle::ShownBy shown{1U};
    shown.also = 2U;
    shown.also_inverse = true;
    CHECK(app.world().insert(first, shown));
    // The menu cannot be closed while the sub-page is open.
    const toggle::ActiveBy active{2U, true};
    CHECK(app.world().insert(menu, active));
    auto* input = app.world().resource<ge::app::ScriptedInput>();
    input->add(0, "menu", 1.0F);
    input->add(1, "menu", 0.0F);
    app.run_frames(3);
    CHECK(!app.world().has<transform2d::Hidden>(first));
    open_page_then_try_closing(app, menu, first);
}

TEST_CASE("toggle: turn_on only switches on, however often it is pressed") {
    ge::app::App app;
    transform2d::install(app);
    tag::install(app);
    toggle::install(app);
    app.world().insert_resource(ge::app::ActionNames{{"won", "close"}});
    const auto screen = app.world().spawn();
    toggle::Toggle won;
    won.turn_on = 0U;
    won.off = 1U;
    CHECK(app.world().insert(screen, won));
    auto* input = app.world().resource<ge::app::ScriptedInput>();
    for (const std::uint64_t tick : {1U, 3U}) {
        input->add(tick, "won", 1.0F);
        input->add(tick + 1U, "won", 0.0F);
    }
    input->add(6, "close", 1.0F);
    app.run_frames(5); // pressed twice
    CHECK(app.world().get<toggle::Toggle>(screen)->on);
    CHECK(app.world().get<toggle::Toggle>(screen)->times == 1U);
    app.run_frames(2);
    CHECK(!app.world().get<toggle::Toggle>(screen)->on);
}

TEST_CASE("toggle: with unless it does not listen while the other toggle is on") {
    ge::app::App app;
    transform2d::install(app);
    tag::install(app);
    toggle::install(app);
    app.world().insert_resource(ge::app::ActionNames{{"page", "escape"}});
    const auto page = app.world().spawn();
    toggle::Toggle opened{0U};
    opened.on = true;
    CHECK(app.world().insert(page, opened));
    CHECK(app.world().insert(page, tag::Tag{1U}));
    const auto pause = app.world().spawn();
    toggle::Toggle waits{1U};
    waits.unless = 1U;
    CHECK(app.world().insert(pause, waits));
    auto* input = app.world().resource<ge::app::ScriptedInput>();
    input->add(0, "escape", 1.0F);
    input->add(1, "escape", 0.0F);
    input->add(3, "page", 1.0F);
    input->add(4, "page", 0.0F);
    input->add(6, "escape", 1.0F);
    app.run_frames(3);
    CHECK(!app.world().get<toggle::Toggle>(pause)->on);
    app.run_frames(5); // the page is closed: the key is heard
    CHECK(app.world().get<toggle::Toggle>(pause)->on);
}
