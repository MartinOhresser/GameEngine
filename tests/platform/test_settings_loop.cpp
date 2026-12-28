#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/runtime_lists.hpp"
#include "ge/app/settings.hpp"
#include "ge/app/viewport.hpp"
#include "ge/platform/backend.hpp"
#include "ge/platform/input_map.hpp"

#include "mini_test.hpp"

#include <chrono>
#include <string>
#include <utility>
#include <vector>

using ge::platform::DisplayMode;
using ge::platform::InputMap;
using ge::platform::ScriptedBackend;

namespace {

InputMap controls() {
    InputMap map;
    map.bind("move_x", "key:right", 1.0F);
    map.bind("move_x", "key:d", 1.0F);
    map.bind("move_x", "key:left", -1.0F);
    map.bind("move_x", "pad:left_x", 1.0F);
    map.bind("jump", "key:space", 1.0F);
    map.bind("pointer_x", "mouse:x", 1.0F);
    return map;
}

std::vector<std::string> sources_of(const InputMap& map, const std::string& action) {
    std::vector<std::string> sources;
    for (const auto& binding : map.bindings()) {
        if (binding.action == action) {
            sources.push_back(binding.source);
        }
    }
    return sources;
}

} // namespace

TEST_CASE("settings: values are the player's choice, else the default; only choices are saved") {
    ge::app::Settings settings;
    settings.set_default("volume_music", "80");
    CHECK(settings.get_int("volume_music") == 80);
    CHECK(settings.has("volume_music"));
    CHECK(!settings.chosen("volume_music"));
    CHECK(!settings.dirty());
    const auto before = settings.revision();
    settings.set_int("volume_music", 30);
    CHECK(settings.get_int("volume_music") == 30);
    CHECK(settings.dirty());
    CHECK(settings.revision() > before);
    settings.set("input.jump", "key:j");
    CHECK(settings.to_text() == "input.jump key:j\nvolume_music 30\n");
    const auto same = settings.revision();
    settings.set_int("volume_music", 30); // no change
    CHECK(settings.revision() == same);
    CHECK(settings.get_int("missing", 7) == 7);
    CHECK(settings.get_int("input.jump", 7) == 7); // not a number
    settings.forget("volume_music");
    CHECK(settings.get_int("volume_music") == 80);
}

TEST_CASE("settings: the text of the choices is read back, odd lines skipped") {
    ge::app::Settings settings;
    settings.set_default("vsync", "1");
    settings.from_text("display_size 1280 x 720\r\nbroken\n vsync 0\nvsync 0\n");
    CHECK(settings.get("display_size") == "1280 x 720");
    CHECK(settings.get_int("vsync") == 0);
    CHECK(!settings.dirty());
    settings.forget_all();
    CHECK(settings.get_int("vsync") == 1);
    CHECK(ge::app::control_key(ge::app::control_name("move_x", true)) == "input.move_x-");
}

TEST_CASE("input map: the player's keys replace the keys of their control only") {
    ge::app::Settings settings;
    settings.set("input.move_x-", "key:q,mouse:left,touch:down,bad");
    settings.set("input.jump", "key:j");
    const InputMap map = ge::platform::rebound(controls(), settings);
    CHECK((sources_of(map, "move_x") ==
           std::vector<std::string>{"key:right", "key:d", "pad:left_x", "key:q", "mouse:left"}));
    CHECK((sources_of(map, "jump") == std::vector<std::string>{"key:j"}));
    CHECK((sources_of(map, "pointer_x") == std::vector<std::string>{"mouse:x"}));
    ge::platform::publish_controls(map, settings);
    CHECK(settings.bound("move_x") == "key:right,key:d");
    CHECK(settings.bound("move_x-") == "key:q,mouse:left");
    CHECK(settings.bound("pointer_x").empty());
    CHECK(ge::platform::is_choosable_source("key:a"));
    CHECK(!ge::platform::is_choosable_source("mouse:y"));
}

TEST_CASE("input map: the wheel is told with the keys of its control, and stays when they change") {
    InputMap base;
    base.bind("next", "key:tab", 1.0F);
    base.bind("next", "pad:north", 1.0F);
    base.bind("next", "mouse:wheel_down", 1.0F);
    base.bind("turn", "mouse:dx", 1.0F);
    ge::app::Settings settings;
    ge::platform::publish_controls(base, settings);
    CHECK(settings.bound("next") == "key:tab,mouse:wheel_down");
    CHECK(settings.bound("turn").empty());
    settings.set("input.next", "key:n");
    ge::platform::publish_controls(ge::platform::rebound(base, settings), settings);
    CHECK(settings.bound("next") == "mouse:wheel_down,key:n");
}

TEST_CASE("backend: sizes are written and read as \"1920 x 1080\"") {
    CHECK(ge::platform::size_label(1920, 1080) == "1920 x 1080");
    CHECK((ge::platform::parse_size_label("1280 x 720") == std::pair<int, int>{1280, 720}));
    CHECK((ge::platform::parse_size_label("1280x720") == std::pair<int, int>{0, 0}));
    CHECK((ge::platform::parse_size_label("a x 2") == std::pair<int, int>{0, 0}));
    ge::app::Settings settings;
    CHECK(ge::platform::display_settings_of(settings).mode == DisplayMode::Windowed);
    settings.set_int("display_mode", 0);
    settings.set("display_size", "1280 x 720");
    settings.set_int("vsync", 0);
    const auto display = ge::platform::display_settings_of(settings);
    CHECK(display.mode == DisplayMode::Fullscreen);
    CHECK(display.width == 1280);
    CHECK(!display.vsync);
    settings.set_int("display_mode", 2);
    CHECK(ge::platform::display_settings_of(settings).mode == DisplayMode::Borderless);
}

TEST_CASE("backend: the loop shows the game as the options say, again when they change") {
    ge::app::App app;
    app.world().resource<ge::app::Settings>()->set_default("display_mode", "2");
    int tick = 0;
    app.add_system(ge::app::Stage::FixedUpdate, [&tick](ge::ecs::World& world) {
        if (++tick == 3) {
            world.resource<ge::app::Settings>()->set_int("display_mode", 1);
            world.resource<ge::app::Settings>()->set_int("volume_music", 4); // not the screen
        }
    });
    ScriptedBackend backend(60, 6);
    backend.set_display_sizes({{1920, 1080}, {1280, 720}});
    ge::platform::run_loop(app, backend, InputMap{});
    CHECK(backend.displays() == 2);
    CHECK(backend.display().mode == DisplayMode::Windowed);
    const auto* lists = app.world().resource<ge::app::RuntimeLists>();
    CHECK(lists->item("display_sizes", 1) == "1280 x 720");
}

TEST_CASE("backend: a larger interface is a smaller drawing area, when it follows the screen") {
    const auto width_with = [](int size, bool adapt) {
        ge::app::App app;
        app.world().insert_resource(ge::app::Viewport{1280, 720});
        app.world().resource<ge::app::Settings>()->set_int("interface_size", size);
        ScriptedBackend backend(60, 3);
        backend.resize(1280, 720);
        backend.set_screen(1920, 1080);
        if (adapt) {
            backend.adapt_view(1.3F, 2.4F);
        }
        ge::platform::run_loop(app, backend, InputMap{});
        return app.world().resource<ge::app::Viewport>()->width;
    };
    CHECK(width_with(100, true) == 1280U);
    CHECK(width_with(125, true) == 1024U);
    CHECK(width_with(80, true) == 1600U);
    CHECK(width_with(900, true) == 640U); // twice at most
    CHECK(width_with(125, false) == 1280U);
}

TEST_CASE("backend: without display options, or with a fixed window, the screen is left alone") {
    ge::app::App app;
    ScriptedBackend backend(60, 3);
    ge::platform::run_loop(app, backend, InputMap{});
    CHECK(backend.displays() == 0);
    ge::app::App fixed;
    fixed.world().resource<ge::app::Settings>()->set_default("display_mode", "0");
    ScriptedBackend other(60, 3);
    ge::platform::LoopOptions options;
    options.apply_display = false;
    ge::platform::run_loop(fixed, other, InputMap{}, options);
    CHECK(other.displays() == 0);
}

TEST_CASE("backend: a frame rate option makes the loop wait between frames") {
    ge::app::App app;
    app.world().resource<ge::app::Settings>()->set_default("frame_rate", "30");
    ScriptedBackend backend(60, 4);
    ge::platform::run_loop(app, backend, InputMap{});
    // The scripted clock moves a sixtieth of a second a frame: each frame waits for the rest.
    CHECK(backend.waited() > std::chrono::milliseconds(40));
    ge::app::App free;
    ScriptedBackend fast(60, 4);
    ge::platform::run_loop(free, fast, InputMap{});
    CHECK(fast.waited().count() == 0);
}

TEST_CASE("backend: a key asked for is taken from the next press, which the game never sees") {
    ge::app::App app;
    int jumps = 0;
    app.add_system(ge::app::Stage::FixedUpdate, [&jumps](ge::ecs::World& world) {
        jumps += world.resource<ge::app::Actions>()->pressed("jump") ? 1 : 0;
    });
    app.world().resource<ge::app::Settings>()->request_capture("jump");
    ScriptedBackend backend(60, 8);
    backend.at(1, "mouse:x", 10.0F); // not a key: ignored
    backend.at(2, "key:j", 1.0F);    // taken
    backend.at(3, "key:j", 0.0F);
    backend.at(5, "key:j", 1.0F); // now the jump
    ge::platform::run_loop(app, backend, controls());
    const auto* settings = app.world().resource<ge::app::Settings>();
    CHECK(settings->get("input.jump") == "key:j");
    CHECK(settings->capture().empty());
    CHECK(settings->bound("jump") == "key:j");
    CHECK(jumps == 1);
}

TEST_CASE("backend: Escape gives up waiting for a key") {
    ge::app::App app;
    app.world().resource<ge::app::Settings>()->request_capture("jump");
    ScriptedBackend backend(60, 4);
    backend.at(1, "key:escape", 1.0F);
    ge::platform::LoopOptions options;
    options.back_sources = {"key:escape"};
    const auto result = ge::platform::run_loop(app, backend, controls(), options);
    CHECK(!result.back_requested);
    const auto* settings = app.world().resource<ge::app::Settings>();
    CHECK(settings->capture().empty());
    CHECK(!settings->chosen("input.jump"));
}

TEST_CASE("backend: the volumes of the options go to the sound device") {
    ge::app::App app;
    auto* settings = app.world().resource<ge::app::Settings>();
    settings->set_default("volume_music", "80");
    settings->set_int("volume_effects", 30);
    settings->set_int("volume_master", 150); // kept within 0 to 100
    ScriptedBackend backend(60, 2);
    ge::platform::run_loop(app, backend, InputMap{});
    REQUIRE(backend.heard().mix().size() == 3U);
    CHECK(backend.heard().mix()[0] == 1.0F);
    CHECK(backend.heard().mix()[1] == 0.8F);
    CHECK(backend.heard().mix()[2] == 0.3F);
}
