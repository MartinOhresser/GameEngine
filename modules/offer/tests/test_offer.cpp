#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/mod/offer/offer.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/ui/ui.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cstdint>
#include <set>
#include <string>
#include <vector>

namespace {

namespace offer = ge::mod::offer;
namespace sprite2d = ge::mod::sprite2d;
namespace tag = ge::mod::tag;
namespace text2d = ge::mod::text2d;
namespace transform2d = ge::mod::transform2d;
namespace ui = ge::mod::ui;

using ge::ecs::Entity;

constexpr std::uint32_t start = 0;
constexpr std::uint32_t opened = 1;
constexpr std::uint32_t empty = 2;
constexpr std::uint32_t picked = 3;
constexpr std::uint32_t skip = 4;
constexpr std::uint32_t reroll = 5;
constexpr std::uint32_t take = 6;
constexpr std::uint32_t prize = 7;

struct Scene {
    ge::app::App app;
    Entity table;
    std::vector<Entity> slots;

    explicit Scene(std::uint32_t count = 3) {
        transform2d::install(app);
        sprite2d::install(app);
        text2d::install(app);
        tag::install(app);
        ui::install(app);
        offer::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::ActionNames{
            {"start", "opened", "empty", "picked", "skip", "reroll", "take", "prize"}});
        offer::Offer setup;
        setup.count = count;
        setup.start = start;
        setup.opened = opened;
        setup.empty = empty;
        setup.picked = picked;
        setup.skip = skip;
        setup.reroll = reroll;
        table = spawn(setup);
        for (std::uint32_t i = 0; i < count; ++i) {
            offer::Slot slot;
            slot.index = i;
            slot.action = i == 0U ? take : 0xFFFFFFFFU;
            slots.push_back(spawn(slot, ui::Button{}));
        }
    }

    template <typename... Components>
    Entity spawn(Components... components) {
        const Entity entity = app.world().spawn();
        CHECK((app.world().insert(entity, components) && ...));
        return entity;
    }

    Entity item(float weight = 1.0F) {
        offer::Item made;
        made.weight = weight;
        made.action = prize;
        return spawn(made);
    }

    offer::Offer& state() { return *app.world().get<offer::Offer>(table); }
    offer::Item& of(Entity entity) { return *app.world().get<offer::Item>(entity); }
    std::uint64_t in(std::size_t slot) {
        return app.world().get<offer::Slot>(slots.at(slot))->item;
    }

    void press(const char* action) {
        app.world().resource<ge::app::Actions>()->raise(action);
        app.run_frames(2);
    }
    bool pressed(const char* action) {
        return app.world().resource<ge::app::Actions>()->pressed(action);
    }
};

} // namespace

TEST_CASE("offer: an offer draws different items, and the others stay out") {
    Scene scene;
    for (int i = 0; i < 5; ++i) {
        scene.item();
    }
    scene.press("start");
    CHECK(scene.state().open);
    CHECK(scene.state().shown == 3U);
    const std::set<std::uint64_t> drawn{scene.in(0), scene.in(1), scene.in(2)};
    CHECK(drawn.size() == 3U);
    CHECK(!drawn.contains(0U));
    CHECK(scene.pressed("opened"));
}

TEST_CASE("offer: the item taken raises its action, and the offer closes") {
    Scene scene;
    const Entity only = scene.item();
    scene.of(only).left = 1U;
    scene.press("start");
    CHECK(scene.state().shown == 1U);
    CHECK(scene.in(1) == 0U);
    CHECK(!scene.app.world().get<ui::Button>(scene.slots[1])->enabled);
    scene.press("take");
    CHECK(!scene.state().open);
    CHECK(scene.of(only).times == 1U);
    CHECK(scene.of(only).left == 0U);
    CHECK(scene.pressed("picked"));
    CHECK(scene.pressed("prize"));
    scene.press("start"); // nothing left to offer
    CHECK(!scene.state().open);
    CHECK(scene.pressed("empty"));
}

TEST_CASE("offer: a button takes the item of its slot") {
    Scene scene;
    scene.item();
    scene.item();
    scene.press("start");
    const std::uint64_t second = scene.in(1);
    ui::Menu menu;
    menu.accept = take;
    scene.app.world().get<offer::Slot>(scene.slots[0])->action = 0xFFFFFFFFU;
    scene.app.world().get<ui::Button>(scene.slots[1])->order = 1;
    menu.focused = 1;
    scene.spawn(menu);
    for (const Entity slot : scene.slots) {
        CHECK(scene.app.world().insert(slot, transform2d::Position{}));
    }
    scene.press("take");
    CHECK(scene.of(Entity::from_link(second)).times == 1U);
}

TEST_CASE("offer: while the game is paused, the action waits for it to go on") {
    Scene scene;
    scene.item();
    scene.app.world().resource<ge::app::Time>()->paused = true;
    scene.press("start");
    scene.press("take");
    CHECK(!scene.state().open);
    scene.app.run_frames(5);
    CHECK(scene.state().pending != 0U);
    CHECK(!scene.pressed("prize"));
    scene.app.world().resource<ge::app::Time>()->paused = false;
    scene.app.run_frames(2);
    CHECK(scene.pressed("prize"));
    CHECK(scene.state().pending == 0U);
}

TEST_CASE("offer: skip takes nothing; reroll draws again, so many times") {
    Scene scene(1);
    for (int i = 0; i < 30; ++i) {
        scene.item();
    }
    scene.state().rerolls = 1;
    scene.press("start");
    const std::uint64_t first = scene.in(0);
    scene.press("reroll");
    const std::uint64_t again = scene.in(0);
    CHECK(again != first); // one chance in thirty, and the same on every run
    scene.press("reroll");
    CHECK(scene.in(0) == again);
    scene.press("skip");
    CHECK(!scene.state().open);
    CHECK(scene.state().taken == 0U);
}

TEST_CASE("offer: only the items whose conditions hold are offered") {
    Scene scene(3);
    const auto& entries = scene.app.world().resource<ge::app::FieldTable>()->entries;
    const auto found = std::find_if(entries.begin(), entries.end(), [](const auto& entry) {
        return entry.name == "transform2d.Scale.factor";
    });
    const auto factor = static_cast<std::uint32_t>(found - entries.begin());
    scene.spawn(tag::Tag{3U}, transform2d::Scale{2.0F});
    const Entity open_to_all = scene.item();
    scene.of(open_to_all).field = factor;
    scene.of(open_to_all).source = 3U;
    scene.of(open_to_all).min = 2.0F;
    const Entity too_low = scene.item();
    scene.of(too_low) = scene.of(open_to_all);
    scene.of(too_low).min = 3.0F;
    const Entity second_fails = scene.item();
    scene.of(second_fails).and_field = factor;
    scene.of(second_fails).and_source = 3U;
    scene.of(second_fails).and_max = 1.0F;
    const Entity no_source = scene.item();
    scene.of(no_source).field = factor;
    scene.of(no_source).source = 9U;
    CHECK(scene.app.world().insert(scene.item(), transform2d::Disabled{}));
    scene.item(0.0F);
    scene.press("start");
    CHECK(scene.state().shown == 1U);
    CHECK(scene.in(0) == open_to_all.to_link());
}

TEST_CASE("offer: heavier items come more often") {
    Scene scene(1);
    const Entity heavy = scene.item(9.0F);
    const Entity light = scene.item(1.0F);
    for (int i = 0; i < 100; ++i) {
        scene.press("start");
        scene.press("take");
    }
    CHECK(scene.of(heavy).times + scene.of(light).times == 100U);
    CHECK(scene.of(heavy).times > 75U);
    CHECK(scene.of(light).times > 1U);
}

TEST_CASE("offer: Shows write the item of their place, and hide while it is empty") {
    Scene scene;
    const Entity item = scene.item();
    scene.of(item).title = 4U;
    scene.of(item).text = 5U;
    scene.of(item).frame = 6U;
    scene.of(item).value = 7.0F;
    const Entity title = scene.spawn(text2d::Text{}, offer::Show{0U, 0U, 0U});
    const Entity text = scene.spawn(text2d::Text{}, offer::Show{0U, 0U, 1U});
    const Entity picture = scene.spawn(sprite2d::Sprite{}, offer::Show{0U, 0U, 2U});
    const Entity value = scene.spawn(text2d::Text{}, offer::Show{0U, 0U, 3U});
    const Entity other = scene.spawn(sprite2d::Sprite{}, offer::Show{0U, 1U, 4U});
    scene.app.run_frames(1);
    CHECK(scene.app.world().has<transform2d::Hidden>(title));
    scene.press("start");
    CHECK(!scene.app.world().has<transform2d::Hidden>(title));
    CHECK(scene.app.world().has<transform2d::Hidden>(other));
    CHECK(scene.app.world().get<text2d::Text>(title)->string == 4U);
    CHECK(scene.app.world().get<text2d::Text>(text)->string == 5U);
    CHECK(scene.app.world().get<sprite2d::Sprite>(picture)->frame == 6U);
    CHECK(scene.app.world().get<text2d::Text>(value)->value == 7.0F);
}
