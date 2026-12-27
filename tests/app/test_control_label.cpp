#include "ge/app/control_label.hpp"

#include "mini_test.hpp"

#include <string>

namespace {

ge::app::ListNames names() {
    return ge::app::ListNames{{{"string", {"input.key.space", "input.waiting"}}}};
}

ge::app::TextTable texts() {
    ge::app::TextTable table;
    table.texts = {"Space bar", "Press a key"};
    return table;
}

} // namespace

TEST_CASE("control label: the game's text for a key, else its name in capitals") {
    const ge::app::ListNames lists = names();
    const ge::app::TextTable table = texts();
    ge::app::Settings settings;
    settings.set_bound("jump", "key:space,key:left_shift");
    CHECK(ge::app::control_label(lists, &table, settings, "jump") == "Space bar / LEFT SHIFT");
    CHECK(ge::app::control_label(lists, nullptr, settings, "jump") == "SPACE / LEFT SHIFT");
    CHECK(ge::app::control_label(lists, &table, settings, "run").empty());
    settings.request_capture("jump");
    CHECK(ge::app::control_label(lists, &table, settings, "jump") == "Press a key");
    CHECK(ge::app::control_label(lists, nullptr, settings, "jump") == "...");
}

TEST_CASE("control label: {key:...} in a text becomes the keys of the control now") {
    const ge::app::ListNames lists = names();
    const ge::app::TextTable table = texts();
    ge::app::Settings settings;
    settings.set_bound("jump", "key:space");
    settings.set_bound("move_x-", "key:a");
    const auto shown = [&](const std::string& words) {
        return ge::app::with_keys(words, &lists, &table, &settings);
    };
    CHECK(shown("{key:move_x-}: left, {key:jump}: jump") == "A: left, Space bar: jump");
    CHECK(shown("{value} {key:none}.") == "{value} .");
    CHECK(shown("{key:jump") == "{key:jump");
    CHECK(shown("no key here") == "no key here");
    settings.set_bound("jump", "key:j");
    CHECK(shown("{key:jump}") == "J");
    CHECK(ge::app::with_keys("{key:jump}", nullptr, &table, &settings) == "{key:jump}");
    CHECK(ge::app::with_keys("{key:jump}", &lists, &table, nullptr) == "{key:jump}");
}
