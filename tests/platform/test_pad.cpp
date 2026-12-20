#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/settings.hpp"
#include "ge/platform/backend.hpp"
#include "ge/platform/input_map.hpp"
#include "ge/platform/pad.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <string>
#include <vector>

namespace {

using ge::platform::PadAxes;
using ge::platform::Pads;
using ge::platform::RawEvent;
using ge::platform::RawState;

/// Two pads (the machine calls them 10 and 20) and what the game would see of them.
struct Table {
    Pads pads;
    std::vector<RawEvent> events;
    RawState raw;

    Table() {
        CHECK(pads.plug(10));
        CHECK(pads.plug(20));
    }
    void button(std::uint32_t id, const char* name, bool down) {
        pads.button(id, name, down, events);
        take();
    }
    void axes(std::uint32_t id, const PadAxes& state) {
        pads.axes(id, state, events);
        take();
    }
    void left(std::uint32_t id, float x, float y) {
        PadAxes state;
        state.left_x = x;
        state.left_y = y;
        axes(id, state);
    }
    void unplug(std::uint32_t id) {
        pads.unplug(id, events);
        take();
    }
    /// How many events the last call made.
    std::size_t count = 0;

private:
    void take() {
        count = events.size();
        for (const RawEvent& event : events) {
            CHECK(ge::platform::is_valid_source(event.source));
            raw.set(event.source, event.value);
        }
        events.clear();
    }
};

bool near(float value, float expected) {
    return std::abs(value - expected) < 0.001F;
}

} // namespace

TEST_CASE("pad: a button drives the source of its pad and the one of any pad") {
    Table table;
    table.button(20, "south", true);
    CHECK(table.raw.value("pad2:south") == 1.0F);
    CHECK(table.raw.value("pad1:south") == 0.0F);
    CHECK(table.raw.value("pad:south") == 1.0F);
    table.button(10, "south", true);
    table.button(20, "south", false);
    CHECK(table.raw.value("pad:south") == 1.0F); // the first pad still holds it
    table.button(10, "south", false);
    CHECK(table.raw.value("pad:south") == 0.0F);
    table.button(99, "south", true); // a pad nobody plugged in
    CHECK(table.count == 0U);
}

TEST_CASE("pad: a stick at rest says nothing, pushed it grows from 0 to 1") {
    Table table;
    table.left(10, 0.1F, -0.1F);
    CHECK(table.count == 0U);
    table.left(10, 0.575F, 0.0F); // half way between the dead zone and the edge
    CHECK(near(table.raw.value("pad:left_x"), 0.5F));
    table.left(10, 0.575F, 0.0F);
    CHECK(table.count == 0U);   // nothing moved
    table.left(10, 1.0F, 1.0F); // a corner is no further than an edge
    CHECK(near(table.raw.value("pad:left_x"), std::sqrt(0.5F)));
    CHECK(near(table.raw.value("pad:left_y"), std::sqrt(0.5F)));
    table.left(10, 0.0F, 0.0F);
    CHECK(table.raw.value("pad:left_x") == 0.0F);
}

TEST_CASE("pad: of two sticks, the one pushed the furthest wins") {
    Table table;
    table.left(10, -0.5F, 0.0F);
    table.left(20, 1.0F, 0.0F);
    CHECK(table.raw.value("pad:left_x") == 1.0F);
    CHECK(table.raw.value("pad1:left_x") < 0.0F);
    table.left(20, 0.0F, 0.0F);
    CHECK(table.raw.value("pad:left_x") < 0.0F);
}

TEST_CASE("pad: a stick as a cross goes one way at a time, and does not tremble") {
    Table table;
    table.left(10, 0.9F, 0.2F);
    CHECK(table.raw.value("pad:left_stick_right") == 1.0F);
    CHECK(table.raw.value("pad:left_stick_down") == 0.0F);
    table.left(10, 0.6F, 0.1F); // a little back: still pushed
    CHECK(table.raw.value("pad:left_stick_right") == 1.0F);
    table.left(10, 0.3F, 0.0F);
    CHECK(table.raw.value("pad:left_stick_right") == 0.0F);
    table.left(10, 0.6F, 0.0F); // not enough to push again
    CHECK(table.raw.value("pad:left_stick_right") == 0.0F);
    table.left(10, 0.1F, -0.9F);
    CHECK(table.raw.value("pad:left_stick_up") == 1.0F);
    PadAxes other;
    other.right_x = -1.0F;
    table.axes(10, other); // the right stick has its own
    CHECK(table.raw.value("pad:left_stick_up") == 0.0F);
    CHECK(table.raw.value("pad:right_stick_left") == 1.0F);
}

TEST_CASE("pad: a trigger goes from 0 to 1, past a small rest") {
    Table table;
    PadAxes state;
    state.right_trigger = 0.1F;
    table.axes(10, state);
    CHECK(table.count == 0U);
    state.right_trigger = 1.0F;
    table.axes(10, state);
    CHECK(near(table.raw.value("pad:right_trigger"), 1.0F));
    CHECK(table.raw.value("pad:left_trigger") == 0.0F);
}

TEST_CASE("pad: an unplugged pad lets everything go, and its number is given again") {
    Table table;
    table.button(10, "south", true);
    table.left(10, 1.0F, 0.0F);
    table.unplug(10);
    CHECK(table.raw.value("pad:south") == 0.0F);
    CHECK(table.raw.value("pad1:left_x") == 0.0F);
    CHECK(table.raw.value("pad:left_stick_right") == 0.0F);
    CHECK(table.pads.plug(30));
    table.button(30, "east", true);
    CHECK(table.raw.value("pad1:east") == 1.0F); // the first free number
    CHECK(table.pads.plug(40));
    CHECK(table.pads.plug(50));
    CHECK(!table.pads.plug(60)); // four at most
    CHECK(table.pads.plug(20));  // already there
}

TEST_CASE("pad: the sources of a file are checked by name") {
    CHECK(ge::platform::is_valid_source("pad:left_x"));
    CHECK(ge::platform::is_valid_source("pad4:dpad_up"));
    CHECK(ge::platform::is_valid_source("pad:left_shoulder+pad:south"));
    CHECK(!ge::platform::is_valid_source("pad5:south"));
    CHECK(!ge::platform::is_valid_source("pad0:south"));
    CHECK(!ge::platform::is_valid_source("pad:a"));
    CHECK(!ge::platform::is_choosable_source("pad:south"));
    const auto result = ge::platform::parse_input_map(
        R"({"schema_version": 1, "bindings": [{"action": "jump", "sources": {"pad:a": 1}}]})",
        "i.json");
    REQUIRE(result.problems.size() == 1U);
    CHECK(result.problems[0].message.starts_with(
        "\"pad:a\" is not a control of a pad; expected south, east"));
}

TEST_CASE("pad: a button of a pad gives up waiting for a key") {
    ge::app::App app;
    app.world().resource<ge::app::Settings>()->request_capture("jump");
    ge::platform::ScriptedBackend backend(60, 4);
    backend.at(1, "pad:east", 1.0F);
    ge::platform::InputMap map;
    map.bind("jump", "key:space", 1.0F);
    ge::platform::run_loop(app, backend, map);
    const auto* settings = app.world().resource<ge::app::Settings>();
    CHECK(settings->capture().empty());
    CHECK(!settings->chosen("input.jump"));
}
