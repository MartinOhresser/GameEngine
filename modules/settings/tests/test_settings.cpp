#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/lists.hpp"
#include "ge/app/runtime_lists.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/settings.hpp"
#include "ge/app/text.hpp"
#include "ge/mod/settings/settings.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/ui/ui.gen.hpp"

#include "mini_test.hpp"

#include <cstdint>
#include <string>
#include <utility>
#include <vector>

namespace {

namespace settings = ge::mod::settings;
namespace tag = ge::mod::tag;
namespace text2d = ge::mod::text2d;
namespace transform2d = ge::mod::transform2d;
namespace ui = ge::mod::ui;

// The game's lists, as a manifest would give them.
constexpr std::uint32_t accept = 0;
constexpr std::uint32_t left = 1;
constexpr std::uint32_t right = 2;
constexpr std::uint32_t jump = 3;
constexpr std::uint32_t move_x = 4;
constexpr std::uint32_t reset = 5;

constexpr std::uint32_t mode_key = 0;   // "display_mode"
constexpr std::uint32_t size_key = 1;   // "display_size"
constexpr std::uint32_t volume_key = 2; // "volume_music"

constexpr std::uint32_t mode_tag = 0;
constexpr std::uint32_t size_tag = 1;
constexpr std::uint32_t volume_tag = 2;

constexpr std::uint32_t sizes_list = 0; // "display_sizes"
constexpr std::uint32_t keys_list = 1;  // "keys"

struct Scene {
    ge::app::App app;

    Scene() {
        transform2d::install(app);
        ge::mod::sprite2d::install(app);
        text2d::install(app);
        tag::install(app);
        ui::install(app);
        settings::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(
            ge::app::ActionNames{{"accept", "left", "right", "jump", "move_x", "reset"}});
        ge::app::ListNames lists;
        lists.lists.emplace_back(
            "setting", std::vector<std::string>{"display_mode", "display_size", "volume_music"});
        lists.lists.emplace_back("runtime_list", std::vector<std::string>{"display_sizes", "keys"});
        lists.lists.emplace_back("string",
                                 std::vector<std::string>{"full", "window", "input.key.space",
                                                          "input.waiting", "hello"});
        app.world().insert_resource(std::move(lists));
        ge::app::TextTable table;
        table.languages = {
            {"Full screen", "Window", "Space", "Press a key", "Hello"},
            {"Plein écran", "Fenêtré", "Espace", "Appuie sur une touche", "Bonjour"}};
        table.locales = {"en", "fr"};
        table.texts = table.languages[0];
        app.world().insert_resource(std::move(table));
    }

    template <typename... Components>
    ge::ecs::Entity spawn(Components... components) {
        const ge::ecs::Entity entity = app.world().spawn();
        const bool all_inserted = (app.world().insert(entity, components) && ...);
        CHECK(all_inserted);
        return entity;
    }

    ge::app::Settings& chosen() { return *app.world().resource<ge::app::Settings>(); }

    /// Presses the action at `tick` and lets it go on the next.
    void press(std::uint64_t tick, const char* action) {
        auto* script = app.world().resource<ge::app::ScriptedInput>();
        script->add(tick, action, 1.0F);
        script->add(tick + 1, action, 0.0F);
    }

    /// A menu that the keys drive, with its first line focused.
    void menu() {
        ui::Menu controller;
        controller.accept = accept;
        spawn(controller);
    }

    /// A line of the menu.
    template <typename... Components>
    ge::ecs::Entity line(std::uint32_t order, float y, Components... components) {
        ui::Button button;
        button.order = order;
        button.action = 4294967295U;
        return spawn(button, transform2d::Position{0.0F, y}, components...);
    }
};

settings::Setting setting_of(std::uint32_t key) {
    settings::Setting setting;
    setting.key = key;
    setting.less = left;
    setting.more = right;
    return setting;
}

settings::Option option(std::uint32_t order, std::int32_t value, std::uint32_t string) {
    return settings::Option{mode_tag, order, value, string};
}

TEST_CASE("settings: pressing the line of an option goes to its next Option, round") {
    Scene scene;
    scene.chosen().set_default("display_mode", "2");
    scene.menu();
    scene.line(0, 0.0F, setting_of(mode_key), tag::Tag{mode_tag});
    scene.spawn(option(0, 0, 0));
    scene.spawn(option(1, 1, 1));
    scene.spawn(option(2, 2, 0));
    scene.app.run_frames(1);
    CHECK(scene.chosen().get_int("display_mode") == 2);
    scene.press(1, "accept");
    scene.app.run_frames(3);
    // From the last choice, pressing comes back to the first one.
    CHECK(scene.chosen().get_int("display_mode") == 0);
    CHECK(scene.chosen().chosen("display_mode"));
    CHECK(scene.chosen().dirty());
}

TEST_CASE("settings: less and more change the focused line only, within the numbers") {
    Scene scene;
    scene.chosen().set_default("volume_music", "90");
    scene.menu();
    settings::Setting volume = setting_of(volume_key);
    volume.step = 10;
    const ge::ecs::Entity line = scene.line(0, 0.0F, volume, tag::Tag{volume_tag});
    settings::Setting other = setting_of(mode_key);
    other.max = 5;
    scene.line(1, 100.0F, other);
    scene.press(1, "right");
    scene.press(3, "right"); // already at the most: stays
    scene.app.run_frames(6);
    CHECK(scene.chosen().get_int("volume_music") == 100);
    CHECK(scene.app.world().get<settings::Setting>(line)->value == 100);
    CHECK(!scene.chosen().chosen("display_mode"));
    scene.press(6, "left");
    scene.app.run_frames(3);
    CHECK(scene.chosen().get_int("volume_music") == 90);
}

TEST_CASE("settings: an option with wrap goes round its numbers") {
    Scene scene;
    scene.menu();
    settings::Setting volume = setting_of(volume_key);
    volume.min = 0;
    volume.max = 2;
    volume.wrap = true;
    scene.line(0, 0.0F, volume);
    scene.press(1, "left");
    scene.app.run_frames(3);
    CHECK(scene.chosen().get_int("volume_music") == 2);
}

TEST_CASE("settings: an option among the items of a list keeps the item's text") {
    Scene scene;
    scene.app.world().resource<ge::app::RuntimeLists>()->set("display_sizes",
                                                             {"1920 x 1080", "1280 x 720"});
    scene.menu();
    settings::Setting size = setting_of(size_key);
    size.list = sizes_list;
    const ge::ecs::Entity line = scene.line(0, 0.0F, size, tag::Tag{size_tag});
    const text2d::Dynamic dynamic;
    const ge::ecs::Entity label = scene.spawn(text2d::Text{}, dynamic, settings::Show{size_tag});
    scene.press(1, "accept");
    scene.app.run_frames(3);
    CHECK(scene.chosen().get("display_size") == "1280 x 720");
    CHECK(scene.app.world().get<settings::Setting>(line)->value == 1);
    CHECK(scene.app.world().get<text2d::Dynamic>(label)->list == sizes_list);
    CHECK(scene.app.world().get<text2d::Dynamic>(label)->index == 1);
}

TEST_CASE("settings: a Show writes the text of the Option in use, or the number") {
    Scene scene;
    scene.chosen().set_default("display_mode", "1");
    scene.chosen().set_default("volume_music", "70");
    scene.line(0, 0.0F, setting_of(mode_key), tag::Tag{mode_tag});
    scene.spawn(option(0, 0, 0));
    scene.spawn(option(1, 1, 1));
    scene.line(1, 100.0F, setting_of(volume_key), tag::Tag{volume_tag});
    const ge::ecs::Entity mode = scene.spawn(text2d::Text{}, settings::Show{mode_tag});
    const ge::ecs::Entity volume = scene.spawn(text2d::Text{}, settings::Show{volume_tag});
    scene.app.run_frames(1);
    CHECK(scene.app.world().get<text2d::Text>(mode)->string == 1);
    CHECK(scene.app.world().get<text2d::Text>(volume)->value == 70.0F);
}

TEST_CASE("settings: a Step pressed moves its option") {
    Scene scene;
    scene.chosen().set_default("volume_music", "50");
    scene.menu();
    scene.line(0, 0.0F, setting_of(volume_key), tag::Tag{volume_tag});
    scene.line(1, 100.0F, settings::Step{volume_tag, -1});
    // The focus on the Step (the second line), then press it.
    scene.app.world().each<ui::Menu>([](ge::ecs::Entity, ui::Menu& m) { m.focused = 1; });
    scene.press(1, "accept");
    scene.app.run_frames(3);
    CHECK(scene.chosen().get_int("volume_music") == 49);
}

TEST_CASE("settings: a Rebind asks for a key, then shows the keys of its control") {
    Scene scene;
    scene.chosen().set_bound("jump", "key:space,key:w");
    scene.chosen().set_bound("move_x-", "key:left");
    scene.menu();
    const settings::Rebind rebind{jump, false, keys_list, 0, false};
    const ge::ecs::Entity line = scene.line(0, 0.0F, rebind);
    scene.line(1, 100.0F, settings::Rebind{move_x, true, keys_list, 1, false});
    scene.app.run_frames(1);
    const auto* lists = scene.app.world().resource<ge::app::RuntimeLists>();
    CHECK(lists->item("keys", 0) == "Space / W");
    CHECK(lists->item("keys", 1) == "LEFT");
    scene.press(1, "accept");
    scene.app.run_frames(3);
    CHECK(scene.chosen().capture() == "jump");
    CHECK(scene.app.world().get<settings::Rebind>(line)->waiting);
    CHECK(lists->item("keys", 0) == "Press a key");
}

TEST_CASE("settings: a Reset forgets the keys, or every choice") {
    Scene scene;
    scene.chosen().set("input.jump", "key:j");
    scene.chosen().set("volume_music", "10");
    scene.spawn(settings::Reset{reset, true});
    scene.press(0, "reset");
    scene.app.run_frames(2);
    CHECK(!scene.chosen().chosen("input.jump"));
    CHECK(scene.chosen().chosen("volume_music"));
    scene.spawn(settings::Reset{reset, false});
    scene.press(2, "reset");
    scene.app.run_frames(2);
    CHECK(!scene.chosen().chosen("volume_music"));
}

TEST_CASE("settings: the language option changes the game's words") {
    Scene scene;
    scene.app.run_frames(1);
    CHECK(scene.app.world().resource<ge::app::TextTable>()->texts[4] == "Hello");
    scene.chosen().set_int("language", 1);
    scene.app.run_frames(1);
    CHECK(scene.app.world().resource<ge::app::TextTable>()->texts[4] == "Bonjour");
    scene.chosen().set_int("language", 7); // no such language: nothing changes
    scene.app.run_frames(1);
    CHECK(scene.app.world().resource<ge::app::TextTable>()->language == 1);
}

} // namespace
