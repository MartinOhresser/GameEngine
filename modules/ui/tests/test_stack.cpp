#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/render.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/text.hpp"
#include "ge/app/time.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/ui/ui.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cstdint>
#include <iterator>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace {

namespace sprite2d = ge::mod::sprite2d;
namespace tag = ge::mod::tag;
namespace text2d = ge::mod::text2d;
namespace transform2d = ge::mod::transform2d;
namespace ui = ge::mod::ui;

constexpr std::uint32_t row = 1U; // tags
constexpr std::uint32_t list = 2U;

/// Texts of a font of 10 by 10: 0 is "aaaa" (40 wide), 1 is "a", 2 is empty.
struct Scene {
    std::shared_ptr<ge::app::RecordingRenderer> renderer =
        std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app;

    explicit Scene(bool drawn = true) {
        transform2d::install(app);
        sprite2d::install(app);
        text2d::install(app);
        tag::install(app);
        ui::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        if (drawn) {
            app.world().insert_resource(ge::app::RenderBackend{renderer});
        }
        ge::app::TextTable texts;
        texts.texts = {"aaaa", "a", ""};
        texts.fonts.push_back(ge::app::FontInfo{U"a", 10, 10, {}});
        app.world().insert_resource(texts);
    }

    template <typename... Parts>
    ge::ecs::Entity put(const Parts&... parts) {
        const ge::ecs::Entity entity = app.world().spawn();
        (static_cast<void>(app.world().insert(entity, parts)), ...);
        return entity;
    }

    ge::ecs::Entity word(std::uint32_t string, std::uint32_t stack, std::uint32_t order) {
        text2d::Text text;
        text.string = string;
        return put(text, transform2d::Position{}, ui::StackItem{stack, order});
    }

    ge::ecs::Entity stack(std::uint32_t name, bool vertical = false) {
        ui::Stack made;
        made.vertical = vertical;
        made.gap = 5.0F;
        return put(made, tag::Tag{name}, transform2d::Position{100.0F, 50.0F});
    }

    template <typename T>
    T& get(ge::ecs::Entity entity) {
        return *app.world().get<T>(entity);
    }

    float x(ge::ecs::Entity entity) { return get<transform2d::Position>(entity).x; }
    float y(ge::ecs::Entity entity) { return get<transform2d::Position>(entity).y; }

    /// The cells drawn from an atlas, by the boxes.
    [[nodiscard]] std::vector<ge::app::DrawCommand> cells(int atlas) const {
        std::vector<ge::app::DrawCommand> found;
        std::ranges::copy_if(renderer->commands(), std::back_inserter(found),
                             [atlas](const auto& command) { return command.atlas == atlas; });
        return found;
    }
};

ui::Frame box() {
    ui::Frame frame;
    frame.atlas = 7U;
    frame.corner = 4.0F;
    frame.pad_x = 6.0F;
    frame.pad_y = 3.0F;
    return frame;
}

} // namespace

TEST_CASE("ui: a Stack puts its things side by side, in order, around its Position") {
    Scene scene;
    const auto whole = scene.stack(row);
    const auto second = scene.word(1, row, 2);
    const auto first = scene.word(0, row, 1);
    scene.app.run_frames(1);
    CHECK(scene.get<ui::Stack>(whole).width == 55.0F); // 40 + 5 + 10
    CHECK(scene.get<ui::Stack>(whole).height == 10.0F);
    CHECK(scene.x(first) == 72.5F);
    CHECK(scene.x(second) == 117.5F);
    CHECK(scene.y(first) == 45.0F); // texts are held by their top left corner
}

TEST_CASE("ui: what shows nothing takes no room in a Stack") {
    Scene scene;
    const auto whole = scene.stack(row);
    scene.word(1, row, 0);
    scene.word(2, row, 1); // no words
    const auto clear = scene.word(0, row, 2);
    scene.get<text2d::Text>(clear).alpha = 0U;
    const auto hidden = scene.word(0, row, 3);
    static_cast<void>(scene.app.world().insert(hidden, transform2d::Hidden{}));
    scene.app.run_frames(1);
    CHECK(scene.get<ui::Stack>(whole).width == 10.0F);
}

TEST_CASE("ui: a vertical Stack aligns its things, a thing can say its own size") {
    Scene scene;
    const auto whole = scene.stack(row, true);
    scene.get<ui::Stack>(whole).align = 1.0F;
    scene.get<ui::Stack>(whole).pivot_x = 1.0F;
    scene.get<ui::Stack>(whole).pivot_y = 0.0F;
    const auto wide = scene.word(0, row, 0);
    const auto gap = scene.put(transform2d::Position{}, ui::StackItem{row, 1U, 0.0F, 20.0F});
    const auto thin = scene.word(1, row, 2);
    scene.app.run_frames(1);
    CHECK(scene.x(wide) == 60.0F); // the right edges on the Position
    CHECK(scene.x(thin) == 90.0F);
    CHECK(scene.y(wide) == 50.0F);
    CHECK(scene.y(gap) == 75.0F);
    CHECK(scene.y(thin) == 90.0F);
}

TEST_CASE("ui: a Stack in a Stack is as big as what it holds, its Frame with it") {
    Scene scene;
    const auto outer = scene.stack(row, true);
    const auto inner = scene.stack(list);
    static_cast<void>(scene.app.world().insert(inner, ui::StackItem{row, 1U}));
    static_cast<void>(scene.app.world().insert(inner, box()));
    scene.word(1, row, 0);
    const auto deep = scene.word(0, list, 0);
    scene.app.run_frames(1);
    CHECK(scene.get<ui::Stack>(outer).width == 52.0F);  // 40 and its pads
    CHECK(scene.get<ui::Stack>(outer).height == 31.0F); // 10 + 5 + 16
    CHECK(scene.x(deep) == 80.0F);
    CHECK(scene.y(deep) == 52.5F); // 34.5 + 10 + 5 + 3
}

TEST_CASE("ui: a Stack that would hold itself stops there") {
    Scene scene;
    const auto whole = scene.stack(row);
    static_cast<void>(scene.app.world().insert(whole, ui::StackItem{row, 0U}));
    const auto other = scene.stack(list);
    static_cast<void>(scene.app.world().insert(other, ui::StackItem{list, 0U}));
    scene.word(1, list, 1);
    scene.app.run_frames(2);
    CHECK(scene.x(whole) == 100.0F);
}

TEST_CASE("ui: a Frame draws nine cells around a text, its corners kept") {
    Scene scene;
    text2d::Text text;
    text.pivot_x = 0.5F;
    text.pivot_y = 0.5F;
    text.alpha = 128U;
    ui::Frame frame = box();
    frame.frame = 1U;
    frame.margin = 2.0F;
    scene.put(text, transform2d::Position{100.0F, 50.0F}, frame);
    scene.app.run_frames(1);
    const auto cells = scene.cells(7);
    REQUIRE(cells.size() == 9U);
    CHECK(cells[0].frame == 9U);
    CHECK(cells[8].frame == 17U);
    CHECK(cells[0].width == 4.0F);
    CHECK(cells[0].x == 74.0F);     // 100 - 20 - 6 - 2, and half a corner
    CHECK(cells[4].width == 48.0F); // 40 + 12 + 4, less two corners
    CHECK(cells[4].x == 100.0F);
    CHECK((cells[4].color & 0xFFU) == 128U);
    CHECK(cells[4].screen);
}

TEST_CASE("ui: words written after the last tick have their box in the same image") {
    Scene scene;
    const auto whole = scene.stack(row);
    static_cast<void>(scene.app.world().insert(whole, box()));
    const auto word = scene.word(2U, row, 0U); // no words yet: no box
    scene.app.add_system(ge::app::Stage::Update, [word](ge::ecs::World& world) {
        world.get<text2d::Text>(word)->string = 0U;
    });
    scene.app.run_frames(1);
    const auto cells = scene.cells(7);
    REQUIRE(cells.size() >= 3U);
    CHECK(cells[0].width + cells[1].width + cells[2].width == 52.0F); // 40, and 6 on each side
    // Once drawn, the state is that of the tick, which knew no words yet.
    CHECK(scene.get<ui::Stack>(whole).width == 0.0F);
}

TEST_CASE("ui: what is simulated is the same whether it is drawn or not") {
    const auto state_after = [](bool drawn) {
        Scene scene(drawn);
        const auto whole = scene.stack(row);
        static_cast<void>(scene.app.world().insert(whole, box()));
        const auto word = scene.word(2U, row, 0U);
        // Hidden and shown by the ticks, after the stacks are laid out.
        scene.app.add_system(
            ge::app::Stage::FixedUpdate,
            [word, tick = 0](ge::ecs::World& world) mutable {
                world.get<text2d::Text>(word)->string = tick % 3 == 0 ? 0U : 1U;
                tick += 1;
                if (tick % 2 == 0) {
                    static_cast<void>(world.insert(word, transform2d::Hidden{}));
                } else {
                    static_cast<void>(world.remove<transform2d::Hidden>(word));
                }
            },
            "words");
        scene.app.run_frames(7);
        return std::pair{scene.x(word), scene.get<ui::Stack>(whole).width};
    };
    CHECK(state_after(true) == state_after(false));
}

TEST_CASE("ui: a Frame has its least size, and is not drawn around nothing") {
    Scene scene;
    ui::Frame frame = box();
    frame.width = 30.0F;
    frame.height = 8.0F; // the corners meet: nothing between them
    scene.put(transform2d::Position{0.0F, 0.0F}, frame);
    scene.app.run_frames(1);
    auto cells = scene.cells(7);
    REQUIRE(cells.size() == 6U);
    CHECK(cells[1].width == 22.0F);

    text2d::Text text;
    text.string = 2U; // no words
    const auto empty = scene.put(text, transform2d::Position{}, frame);
    const auto stack = scene.stack(row);
    static_cast<void>(scene.app.world().insert(stack, frame));
    scene.renderer->clear();
    scene.app.run_frames(1);
    CHECK(scene.cells(7).size() == 6U);
    scene.get<text2d::Text>(empty).string = 1U;
    scene.get<text2d::Text>(empty).in_pause = false;
    scene.app.world().resource<ge::app::Time>()->paused = true;
    scene.renderer->clear();
    scene.app.run_frames(1);
    CHECK(scene.cells(7).size() == 6U);
}

TEST_CASE("ui: a button of a Stack is as big as its box, and shows its focus there") {
    Scene scene;
    scene.app.world().insert_resource(ge::app::ActionNames{{"x", "y", "click", "go"}});
    ui::Menu menu;
    menu.use_pointer = true;
    menu.pointer_x = 0U;
    menu.pointer_y = 1U;
    menu.click = 2U;
    scene.put(menu);
    scene.stack(row, true);
    ui::Button button;
    button.focus_frame = 1U;
    button.action = 3U;
    const auto first = scene.word(1, row, 0);
    static_cast<void>(scene.app.world().insert(first, button));
    static_cast<void>(scene.app.world().insert(first, box()));
    const auto second = scene.word(0, row, 1);
    button.order = 1U;
    static_cast<void>(scene.app.world().insert(second, button));
    ui::Frame wide = box();
    wide.width = 80.0F;
    static_cast<void>(scene.app.world().insert(second, wide));
    scene.app.run_frames(1);
    CHECK(scene.get<ui::Button>(second).width == 80.0F);
    CHECK(scene.get<ui::Button>(second).height == 16.0F);
    CHECK(scene.get<ui::Frame>(first).frame == 1U);
    auto* input = scene.app.world().resource<ge::app::ScriptedInput>();
    input->add(1, "x", 135.0F); // the far right of the second one
    input->add(1, "y", 60.0F);
    scene.app.run_frames(2);
    CHECK(scene.get<ui::Button>(second).focused);
    CHECK(scene.get<ui::Frame>(second).frame == 1U);
    CHECK(scene.get<ui::Frame>(first).frame == 0U);
}

TEST_CASE("ui: a Gain shows for a moment how much a number grew, and takes room only then") {
    Scene scene;
    const auto* table = scene.app.world().resource<ge::app::FieldTable>();
    const auto found =
        std::ranges::find(table->entries, std::string{"ui.Bar.value"}, &ge::app::FieldEntry::name);
    CHECK(found != table->entries.end());
    ui::Bar stock;
    stock.value = 4.0F;
    const auto wood = scene.put(stock, tag::Tag{7U});
    const auto rows = scene.stack(list, true);
    const auto gained = scene.word(1U, list, 0U);
    ui::Gain gain;
    gain.source = 7U;
    gain.field = static_cast<std::uint32_t>(found - table->entries.begin());
    gain.hold = 0.5F;
    gain.fade = 0.25F;
    CHECK(scene.app.world().insert(gained, gain));
    scene.app.run_frames(2);
    CHECK(scene.get<text2d::Text>(gained).alpha == 0U); // what there was is not a gain
    CHECK(scene.get<ui::Stack>(rows).height == 0.0F);

    scene.get<ui::Bar>(wood).value = 6.0F;
    scene.app.run_frames(1);
    scene.get<ui::Bar>(wood).value = 7.0F;
    scene.app.run_frames(2);
    CHECK(scene.get<text2d::Text>(gained).alpha == 255U);
    CHECK(scene.get<text2d::Text>(gained).value == 3.0); // they add up
    CHECK(scene.get<ui::Stack>(rows).height == 10.0F);

    scene.get<ui::Bar>(wood).value = 1.0F; // a loss says nothing
    scene.app.run_frames(36);
    CHECK(scene.get<text2d::Text>(gained).alpha < 255U);
    scene.app.run_frames(12);
    CHECK(scene.get<text2d::Text>(gained).alpha == 0U);
    CHECK(scene.get<ui::Stack>(rows).height == 0.0F);
}

TEST_CASE("ui: a picture that is quite clear takes no room in a Stack") {
    Scene scene;
    const auto line = scene.stack(row);
    sprite2d::Sprite sprite;
    sprite.width = 20.0F;
    sprite.height = 20.0F;
    const auto picture = scene.put(sprite, transform2d::Position{}, ui::StackItem{row, 0U});
    scene.app.run_frames(1);
    CHECK(scene.get<ui::Stack>(line).width == 20.0F);
    scene.get<sprite2d::Sprite>(picture).alpha = 0U;
    scene.app.run_frames(1);
    CHECK(scene.get<ui::Stack>(line).width == 0.0F);
}

TEST_CASE("ui: a Stack that wraps goes on in another line, as far along as its pivot says") {
    Scene scene;
    const auto whole = scene.stack(row);
    auto& made = scene.get<ui::Stack>(whole);
    made.wrap = 45.0F;
    made.pivot_x = 1.0F;
    made.pivot_y = 1.0F;
    const auto first = scene.word(0, row, 0);
    const auto second = scene.word(1, row, 1);
    scene.app.run_frames(1);
    CHECK(scene.get<ui::Stack>(whole).width == 40.0F); // the longest line
    CHECK(scene.get<ui::Stack>(whole).height == 25.0F);
    CHECK(scene.x(first) == 60.0F);
    CHECK(scene.y(first) == 25.0F);
    CHECK(scene.x(second) == 90.0F);
    CHECK(scene.y(second) == 40.0F);
}

TEST_CASE("ui: a vertical Stack that wraps makes columns, and a thing too tall has its own") {
    Scene scene;
    const auto whole = scene.stack(row, true);
    scene.get<ui::Stack>(whole).wrap = 26.0F;
    const auto first = scene.word(0, row, 0);
    const auto second = scene.word(1, row, 1);
    const auto third = scene.word(1, row, 2);
    scene.app.run_frames(1);
    CHECK(scene.get<ui::Stack>(whole).width == 55.0F);
    CHECK(scene.get<ui::Stack>(whole).height == 25.0F);
    CHECK(scene.x(first) == 72.5F);
    CHECK(scene.y(second) == 52.5F);
    CHECK(scene.x(third) == 117.5F);
    CHECK(scene.y(third) == 45.0F);
    scene.get<ui::Stack>(whole).wrap = 5.0F;
    scene.app.run_frames(1);
    CHECK(scene.get<ui::Stack>(whole).width == 70.0F);
    CHECK(scene.get<ui::Stack>(whole).height == 10.0F);
}
