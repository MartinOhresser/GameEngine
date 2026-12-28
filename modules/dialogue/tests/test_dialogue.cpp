#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/text.hpp"
#include "ge/app/time.hpp"
#include "ge/mod/dialogue/dialogue.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/ui/ui.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <string>

namespace {

namespace dialogue = ge::mod::dialogue;
namespace sprite2d = ge::mod::sprite2d;
namespace tag = ge::mod::tag;
namespace text2d = ge::mod::text2d;
namespace transform2d = ge::mod::transform2d;
namespace ui = ge::mod::ui;

constexpr std::uint32_t none = 4294967295U;

// The lists of a game, as a manifest would give them.
constexpr std::uint32_t speak = 0;
constexpr std::uint32_t advance = 1;
constexpr std::uint32_t skip = 2;
constexpr std::uint32_t opened = 3;
constexpr std::uint32_t closed = 4;
constexpr std::uint32_t signal = 5;
constexpr std::uint32_t murmur = 6;
constexpr std::uint32_t accept = 7;
constexpr std::uint32_t down = 8;
constexpr std::uint32_t second_key = 9;
constexpr std::uint32_t call = 10;

constexpr std::uint32_t greeting = 0; // talks
constexpr std::uint32_t secret = 1;
constexpr std::uint32_t weather = 2;

constexpr std::uint32_t hello = 0; // texts
constexpr std::uint32_t how = 1;
constexpr std::uint32_t fine = 2;
constexpr std::uint32_t bye = 3;
constexpr std::uint32_t ann = 4;
constexpr std::uint32_t pause = 5;

struct Scene {
    ge::app::App app;
    std::uint64_t tick = 0;
    ge::ecs::Entity talk;

    explicit Scene(float speed = 0.0F) {
        transform2d::install(app);
        sprite2d::install(app);
        text2d::install(app);
        tag::install(app);
        ui::install(app);
        dialogue::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(
            ge::app::ActionNames{{"speak", "advance", "skip", "opened", "closed", "signal",
                                  "murmur", "accept", "down", "second_key", "call"}});
        ge::app::TextTable texts;
        texts.texts = {"Hello!", "How are you?", "Fine.", "Bye", "Ann", "Ah. So, yes"};
        app.world().insert_resource(texts);
        talk = app.world().spawn();
        dialogue::Conversation conversation;
        conversation.advance = advance;
        conversation.skip = skip;
        conversation.opened = opened;
        conversation.closed = closed;
        conversation.speed = speed;
        CHECK(app.world().insert(talk, conversation));
    }

    template <typename... Parts>
    ge::ecs::Entity put(const Parts&... parts) {
        const ge::ecs::Entity entity = app.world().spawn();
        (static_cast<void>(app.world().insert(entity, parts)), ...);
        return entity;
    }

    ge::ecs::Entity line(std::uint32_t of, std::uint32_t order, std::uint32_t text) {
        dialogue::Line made;
        made.talk = of;
        made.order = order;
        made.text = text;
        return put(made);
    }

    ge::ecs::Entity choice(std::uint32_t of, std::uint32_t order, std::uint32_t text,
                           std::uint32_t to = none) {
        dialogue::Choice made;
        made.talk = of;
        made.order = order;
        made.text = text;
        made.to = to;
        return put(made);
    }

    ge::ecs::Entity start(std::uint32_t with, std::uint32_t action = speak) {
        dialogue::Start made;
        made.action = action;
        made.talk = with;
        return put(made);
    }

    template <typename T>
    T& get(ge::ecs::Entity entity) {
        return *app.world().get<T>(entity);
    }

    dialogue::Conversation& state() { return get<dialogue::Conversation>(talk); }

    /// The text of the line said now (none: nothing).
    std::uint32_t said() {
        const auto* line =
            app.world().get<dialogue::Line>(ge::ecs::Entity::from_link(state().line));
        return line == nullptr ? none : line->text;
    }

    [[nodiscard]] std::uint32_t field(const std::string& name) {
        const auto& entries = app.world().resource<ge::app::FieldTable>()->entries;
        const auto found = std::ranges::find_if(
            entries, [&name](const auto& entry) { return entry.name == name; });
        return static_cast<std::uint32_t>(found - entries.begin());
    }

    void run(std::uint32_t ticks) {
        app.run_frames(ticks);
        tick += ticks;
    }

    /// Presses an action for a tick, then lets what it starts settle.
    void press(const std::string& action, std::uint32_t then = 3) {
        auto* input = app.world().resource<ge::app::ScriptedInput>();
        input->add(tick, action, 1.0F);
        input->add(tick + 1U, action, 0.0F);
        run(1U + then);
    }
};

} // namespace

TEST_CASE("dialogue: a Start opens a talk, advance goes from line to line, then it closes") {
    Scene scene;
    scene.line(greeting, 1, how);
    scene.line(greeting, 0, hello);
    scene.start(greeting);
    scene.run(2);
    CHECK(!scene.state().open);
    scene.press("speak");
    CHECK(scene.state().open);
    CHECK(scene.said() == hello); // by order, not by age
    CHECK(scene.state().state == 2U);
    scene.press("advance");
    CHECK(scene.said() == how);
    scene.press("advance");
    CHECK(!scene.state().open);
    CHECK(scene.state().times == 1U);
}

TEST_CASE("dialogue: a line is written letter by letter, advance writes the rest") {
    Scene scene(30.0F); // half a letter a tick
    scene.line(greeting, 0, how);
    scene.start(greeting);
    const auto words = scene.put(dialogue::Said{}, text2d::Text{});
    scene.press("speak", 6);
    CHECK(scene.state().state == 1U);
    CHECK(scene.state().letters == 3.0F);
    CHECK(scene.get<text2d::Text>(words).string == how);
    CHECK(scene.get<text2d::Text>(words).letters == 3.0F);
    scene.press("advance", 0);
    CHECK(scene.state().state == 2U);
    CHECK(scene.get<text2d::Text>(words).letters == -1.0F);
    CHECK(scene.state().open);
}

TEST_CASE("dialogue: the voice rests after a sentence, half as long after a comma") {
    Scene scene(60.0F); // a letter a tick
    scene.state().breath = 0.2F;
    scene.line(greeting, 0, pause); // "Ah. So, yes"
    scene.start(greeting);
    scene.press("speak", 10); // opened, three letters, then the rest
    CHECK(scene.state().letters == 3.0F);
    scene.run(10); // " So,"
    CHECK(scene.state().letters == 7.0F);
    scene.run(12); // the rest of a comma, " yes"
    CHECK(scene.state().state == 2U);
}

TEST_CASE("dialogue: a line with hold goes on by itself") {
    Scene scene;
    const auto first = scene.line(greeting, 0, hello);
    scene.get<dialogue::Line>(first).hold = 0.5F;
    scene.line(greeting, 1, bye);
    scene.start(greeting);
    scene.press("speak", 20);
    CHECK(scene.said() == hello);
    scene.run(20);
    CHECK(scene.said() == bye);
    CHECK(scene.state().waited > 0.0F);
}

TEST_CASE("dialogue: opened and closed are raised") {
    Scene scene;
    scene.line(greeting, 0, hello);
    scene.start(greeting);
    const auto last = scene.start(weather, closed);
    const auto first = scene.start(secret, opened);
    scene.get<dialogue::Start>(first).busy = 2U;   // it cuts in as soon as the first talk opens
    scene.get<dialogue::Start>(first).once = true; // and not into the talks opened after it
    scene.line(secret, 0, how);
    scene.line(weather, 0, fine);
    scene.press("speak");
    CHECK(scene.said() == how);
    scene.press("advance");
    CHECK(scene.get<dialogue::Start>(last).times == 1U);
    CHECK(scene.said() == fine);
}

TEST_CASE("dialogue: choices are offered after the last line and lead to other talks") {
    Scene scene;
    scene.line(greeting, 0, how);
    scene.choice(greeting, 1, bye);
    const auto to_secret = scene.choice(greeting, 0, fine, secret);
    scene.get<dialogue::Choice>(to_secret).action = signal;
    scene.line(secret, 0, hello);
    scene.start(greeting);
    scene.put(dialogue::ChoiceRow{none, 0U, signal}, text2d::Text{});
    const auto second = scene.put(dialogue::ChoiceRow{none, 1U, second_key}, text2d::Text{});
    scene.press("speak");
    CHECK(scene.state().state == 3U);
    CHECK(scene.state().choices == 2U);
    CHECK(scene.get<text2d::Text>(second).string == bye);
    scene.press("advance"); // not an answer
    CHECK(scene.state().state == 3U);
    scene.press("signal");
    CHECK(scene.said() == hello);
    CHECK(scene.get<dialogue::Choice>(to_secret).times == 1U);
    scene.press("advance");
    scene.press("speak");
    scene.press("second_key");
    CHECK(!scene.state().open); // a choice that leads nowhere ends the talk
}

TEST_CASE("dialogue: a menu of buttons chooses, its focus on the first answer each time") {
    Scene scene;
    scene.line(greeting, 0, how);
    const auto first = scene.choice(greeting, 0, fine, greeting);
    const auto second = scene.choice(greeting, 1, bye);
    scene.start(greeting);
    ui::Menu menu;
    menu.accept = accept;
    menu.down = down;
    const auto controller = scene.put(menu);
    for (std::uint32_t row = 0; row < 3U; ++row) {
        ui::Button button;
        button.order = row + 5U;
        scene.put(dialogue::ChoiceRow{none, row}, button,
                  transform2d::Position{0.0F, 40.0F * static_cast<float>(row)});
    }
    scene.press("speak");
    scene.press("down");
    CHECK(scene.get<ui::Menu>(controller).focused == 6U);
    scene.press("accept");
    CHECK(scene.get<dialogue::Choice>(second).times == 1U);
    CHECK(!scene.state().open);
    scene.press("speak");
    CHECK(scene.get<ui::Menu>(controller).focused == 5U);
    scene.press("accept");
    CHECK(scene.get<dialogue::Choice>(first).times == 1U);
    CHECK(scene.state().open);
}

TEST_CASE("dialogue: only as many rows are shown as there are answers") {
    Scene scene;
    scene.line(greeting, 0, how);
    scene.choice(greeting, 0, fine);
    scene.start(greeting);
    const ui::Button button;
    const auto shown = scene.put(dialogue::ChoiceRow{none, 0U}, button);
    const auto hidden = scene.put(dialogue::ChoiceRow{none, 1U}, button);
    scene.run(1);
    CHECK(scene.app.world().has<transform2d::Hidden>(shown));
    scene.press("speak");
    CHECK(!scene.app.world().has<transform2d::Hidden>(shown));
    CHECK(scene.get<ui::Button>(shown).enabled);
    CHECK(scene.app.world().has<transform2d::Hidden>(hidden));
    CHECK(!scene.get<ui::Button>(hidden).enabled);
}

TEST_CASE("dialogue: a Condition passes a line over, an Effect changes a number") {
    Scene scene;
    const auto purse = scene.put(tag::Tag{7U}, transform2d::Position{0.0F, 0.0F});
    const std::uint32_t coins = scene.field("transform2d.Position.x");
    const auto poor = scene.line(greeting, 0, hello);
    static_cast<void>(scene.app.world().insert(poor, dialogue::Condition{7U, coins, 0.0F, 0.0F}));
    static_cast<void>(scene.app.world().insert(poor, dialogue::Effect{7U, coins, 5.0F, true}));
    const auto rich = scene.line(greeting, 1, fine);
    static_cast<void>(scene.app.world().insert(rich, dialogue::Condition{7U, coins, 6.0F, 9.0F}));
    static_cast<void>(scene.app.world().insert(rich, dialogue::Effect{7U, coins, 2.0F, false}));
    scene.line(greeting, 2, bye);
    scene.start(greeting);
    scene.press("speak");
    CHECK(scene.said() == hello);
    CHECK(scene.get<transform2d::Position>(purse).x == 5.0F);
    scene.press("advance"); // 5 is not enough for the second line
    CHECK(scene.said() == bye);
    scene.press("advance");
    scene.get<transform2d::Position>(purse).x = 6.0F;
    scene.press("speak");
    CHECK(scene.said() == fine);
    CHECK(scene.get<transform2d::Position>(purse).x == 2.0F);
}

TEST_CASE("dialogue: a condition whose entity is missing counts 0, one without a field holds") {
    Scene scene;
    const std::uint32_t coins = scene.field("transform2d.Position.x");
    const auto missing = scene.line(greeting, 0, hello);
    static_cast<void>(scene.app.world().insert(missing, dialogue::Condition{7U, coins}));
    static_cast<void>(scene.app.world().insert(missing, dialogue::Effect{7U, coins}));
    const auto open = scene.line(greeting, 1, fine);
    static_cast<void>(scene.app.world().insert(open, dialogue::Condition{}));
    static_cast<void>(scene.app.world().insert(open, dialogue::Effect{7U, coins}));
    scene.start(greeting);
    scene.press("speak");
    CHECK(scene.said() == fine);
}

TEST_CASE("dialogue: the Start of highest priority that holds is taken, once if it says so") {
    Scene scene;
    scene.line(greeting, 0, hello);
    scene.line(secret, 0, fine);
    scene.line(weather, 0, bye);
    scene.start(greeting);
    const auto first = scene.start(secret);
    scene.get<dialogue::Start>(first).priority = 1;
    scene.get<dialogue::Start>(first).once = true;
    const auto off = scene.start(weather);
    scene.get<dialogue::Start>(off).priority = 9;
    static_cast<void>(scene.app.world().insert(off, transform2d::Disabled{}));
    scene.press("speak");
    CHECK(scene.said() == fine);
    scene.press("advance");
    scene.press("speak");
    CHECK(scene.said() == hello);
}

TEST_CASE("dialogue: busy: a call is left aside, waits its turn or cuts in") {
    Scene scene;
    scene.line(greeting, 0, hello);
    scene.line(secret, 0, fine);
    scene.start(greeting);
    const auto other = scene.start(secret, call);
    scene.press("speak");
    scene.press("call");
    CHECK(scene.said() == hello);
    CHECK(!scene.get<dialogue::Start>(other).waiting);
    scene.get<dialogue::Start>(other).busy = 1U;
    scene.press("call");
    CHECK(scene.said() == hello);
    CHECK(scene.get<dialogue::Start>(other).waiting);
    scene.press("advance");
    CHECK(scene.said() == fine);
    scene.press("advance");
    scene.get<dialogue::Start>(other).busy = 2U;
    scene.press("speak");
    scene.press("call");
    CHECK(scene.said() == fine);
}

TEST_CASE("dialogue: a conversation leaves the floor to another, then says what had to wait") {
    Scene scene;
    dialogue::Conversation mind;
    mind.speed = 0.0F;
    mind.yields_to = 7U;
    const auto thoughts = scene.put(mind, tag::Tag{9U});
    CHECK(scene.app.world().insert(scene.talk, tag::Tag{7U}));
    scene.line(greeting, 0, hello);
    scene.line(secret, 0, fine);
    scene.start(greeting);
    const auto thought = scene.start(secret, call);
    scene.get<dialogue::Start>(thought).on = 9U;
    scene.get<dialogue::Start>(thought).busy = 2U;
    const auto open = [&] { return scene.get<dialogue::Conversation>(thoughts).open; };
    scene.press("call");
    CHECK(open());
    scene.press("speak"); // someone speaks: the thought is cut short
    CHECK(scene.state().open);
    CHECK(!open());
    scene.press("call"); // it waits, though it would cut in on its own conversation
    CHECK(!open());
    CHECK(scene.get<dialogue::Start>(thought).waiting);
    scene.press("advance"); // the talk is over
    CHECK(!scene.state().open);
    scene.run(3);
    CHECK(open());
    CHECK(!scene.get<dialogue::Start>(thought).waiting);
}

TEST_CASE("dialogue: a line without a text only sorts out where to go") {
    Scene scene;
    const auto fork = scene.line(greeting, 0, none);
    scene.get<dialogue::Line>(fork).to = secret;
    scene.line(greeting, 1, hello);
    scene.line(secret, 0, fine);
    scene.start(greeting);
    scene.press("speak");
    CHECK(scene.said() == fine);
    CHECK(scene.state().talk == secret);
    scene.press("advance");
    static_cast<void>(scene.app.world().insert(fork, transform2d::Disabled{}));
    scene.press("speak");
    CHECK(scene.said() == hello);
}

TEST_CASE("dialogue: talks that lead to each other without a word end") {
    Scene scene;
    scene.get<dialogue::Line>(scene.line(greeting, 0, none)).to = secret;
    scene.get<dialogue::Line>(scene.line(secret, 0, none)).to = greeting;
    scene.start(greeting);
    scene.press("speak");
    CHECK(!scene.state().open);
}

TEST_CASE("dialogue: skip goes to the choices, making the effects on the way, or to the end") {
    Scene scene(10.0F);
    const auto purse = scene.put(tag::Tag{7U}, transform2d::Position{0.0F, 0.0F});
    const std::uint32_t coins = scene.field("transform2d.Position.x");
    scene.line(greeting, 0, hello);
    const auto gift = scene.line(greeting, 1, fine);
    static_cast<void>(scene.app.world().insert(gift, dialogue::Effect{7U, coins, 3.0F, true}));
    const auto answer = scene.choice(greeting, 0, bye);
    scene.start(greeting);
    scene.press("speak");
    scene.press("skip");
    CHECK(scene.state().state == 3U);
    CHECK(scene.get<transform2d::Position>(purse).x == 3.0F);
    scene.press("skip"); // an answer cannot be skipped
    CHECK(scene.state().state == 3U);
    static_cast<void>(scene.app.world().insert(answer, transform2d::Disabled{}));
    scene.state().state = 2U;
    scene.press("skip");
    CHECK(!scene.state().open);
}

TEST_CASE("dialogue: the name, the colour and the face are those of who speaks") {
    Scene scene;
    dialogue::Speaker who;
    who.id = 3U;
    who.name = ann;
    who.red = 200U;
    who.face = 4U;
    scene.put(who);
    const auto first = scene.line(greeting, 0, hello);
    scene.get<dialogue::Line>(first).speaker = 3U;
    const auto second = scene.line(greeting, 1, fine);
    scene.get<dialogue::Line>(second).speaker = 3U;
    scene.get<dialogue::Line>(second).face = 6U;
    scene.line(greeting, 2, bye);
    scene.start(greeting);
    const auto name = scene.put(dialogue::SpeakerName{}, text2d::Text{});
    const auto face = scene.put(dialogue::SpeakerFace{}, sprite2d::Sprite{});
    scene.press("speak");
    CHECK(scene.get<text2d::Text>(name).string == ann);
    CHECK(scene.get<text2d::Text>(name).red == 200U);
    CHECK(scene.get<sprite2d::Sprite>(face).frame == 4U);
    scene.press("advance");
    CHECK(scene.get<sprite2d::Sprite>(face).frame == 6U);
    scene.press("advance"); // nobody says the last one
    CHECK(scene.get<text2d::Text>(name).string == none);
    CHECK(scene.app.world().has<transform2d::Hidden>(face));
}

TEST_CASE("dialogue: who has no picture shows none") {
    Scene scene;
    dialogue::Speaker who;
    who.id = 3U;
    scene.put(who);
    const auto first = scene.line(greeting, 0, hello);
    scene.get<dialogue::Line>(first).speaker = 3U;
    scene.start(greeting);
    const auto face = scene.put(dialogue::SpeakerFace{}, sprite2d::Sprite{});
    scene.press("speak");
    CHECK(scene.app.world().has<transform2d::Hidden>(face));
}

TEST_CASE("dialogue: the voice of who speaks is heard every few letters") {
    Scene scene(60.0F);
    dialogue::Speaker who;
    who.id = 3U;
    who.voice = murmur;
    who.every = 3U;
    scene.put(who);
    scene.get<dialogue::Line>(scene.line(greeting, 0, how)).speaker = 3U; // ten letters
    // Heard: counted by a talk of another conversation that each one opens.
    dialogue::Start heard;
    heard.action = murmur;
    heard.talk = weather;
    heard.on = 8U;
    const auto count = scene.put(heard);
    scene.put(tag::Tag{8U}, dialogue::Conversation{});
    scene.start(greeting);
    scene.press("speak", 20);
    CHECK(scene.get<dialogue::Start>(count).times == 4U);
}

TEST_CASE("dialogue: what shows only in some states of the talk is hidden in the others") {
    Scene scene(10.0F);
    scene.line(greeting, 0, hello);
    scene.start(greeting);
    const auto box = scene.put(dialogue::ShownWhile{});
    const auto more = scene.put(dialogue::ShownWhile{none, false, true, false});
    const auto& world = scene.app.world();
    scene.run(1);
    CHECK(world.has<transform2d::Hidden>(box));
    scene.press("speak");
    CHECK(!world.has<transform2d::Hidden>(box));
    CHECK(world.has<transform2d::Hidden>(more));
    scene.press("advance");
    CHECK(!world.has<transform2d::Hidden>(more));
}

TEST_CASE("dialogue: a talk stands still in a pause, unless it is held in one") {
    Scene scene;
    scene.line(greeting, 0, hello);
    scene.start(greeting);
    scene.app.world().resource<ge::app::Time>()->paused = true;
    scene.press("speak");
    CHECK(!scene.state().open);
    scene.state().in_pause = true;
    scene.press("speak");
    CHECK(scene.state().open);
}

TEST_CASE("dialogue: a Disabled conversation stands still, a line that is gone ends the talk") {
    Scene scene;
    const auto only = scene.line(greeting, 0, hello);
    scene.start(greeting);
    static_cast<void>(scene.app.world().insert(scene.talk, transform2d::Disabled{}));
    scene.press("speak");
    CHECK(!scene.state().open);
    static_cast<void>(scene.app.world().remove<transform2d::Disabled>(scene.talk));
    scene.press("speak");
    CHECK(scene.state().open);
    scene.app.world().despawn(only);
    scene.run(2);
    CHECK(!scene.state().open);
}
