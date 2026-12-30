#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/mod/recipes/recipes.gen.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/ui/ui.gen.hpp"

#include "mini_test.hpp"

#include <cstdint>

namespace {

namespace recipes = ge::mod::recipes;
namespace reserve = ge::mod::reserve;
namespace sprite2d = ge::mod::sprite2d;
namespace tag = ge::mod::tag;
namespace text2d = ge::mod::text2d;
namespace transform2d = ge::mod::transform2d;
namespace ui = ge::mod::ui;

using ge::ecs::Entity;

// The actions of the scene, in the order of their names.
constexpr std::uint32_t open = 0;
constexpr std::uint32_t close = 1;
constexpr std::uint32_t craft = 2;
constexpr std::uint32_t follow = 3;
constexpr std::uint32_t unfollow = 4;
constexpr std::uint32_t next = 5;
constexpr std::uint32_t previous = 6;
constexpr std::uint32_t got = 7;     // what making the first thing does
constexpr std::uint32_t refused = 8; // what a refusal raises
constexpr std::uint32_t learnt = 9;
constexpr std::uint32_t ready = 10;
constexpr std::uint32_t unlock = 11;
constexpr std::uint32_t closed = 12;
constexpr std::uint32_t crafted = 13;
constexpr std::uint32_t built = 14; // the thing a recipe only started is there
constexpr std::uint32_t stop = 15;
constexpr std::uint32_t started = 16;
constexpr std::uint32_t stopped = 17;

constexpr std::uint32_t wood = 0;
constexpr std::uint32_t stone = 1;
constexpr std::uint32_t blade = 2; // a thing a recipe gives

constexpr std::uint32_t tools = 0;
constexpr std::uint32_t buildings = 1;

constexpr std::uint32_t axe_tag = 4;

/// A book on a character who has wood and stone, an axe (2 wood, 1 stone) that opens a mallet
/// (5 wood), and a hut (10 wood) among the buildings.
struct Scene {
    ge::app::App app;
    Entity maker;
    Entity axe;
    Entity mallet;
    Entity hut;
    Entity axe_wood;

    Scene() {
        transform2d::install(app);
        sprite2d::install(app);
        text2d::install(app);
        tag::install(app);
        ui::install(app);
        reserve::install(app);
        recipes::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(
            ge::app::ActionNames{{"open", "close", "craft", "follow", "unfollow", "next",
                                  "previous", "got", "refused", "learnt", "ready", "unlock",
                                  "closed", "crafted", "built", "stop", "started", "stopped"}});
        recipes::Book book;
        book.open_action = open;
        book.close_action = close;
        book.craft = craft;
        book.follow = follow;
        book.unfollow = unfollow;
        book.next = next;
        book.previous = previous;
        book.learnt_action = learnt;
        book.ready_action = ready;
        book.closed_action = closed;
        book.crafted_action = crafted;
        book.stop = stop;
        maker = spawn(book);
        stock(wood, 0.0F);
        stock(stone, 0.0F);
        recipes::Recipe first;
        first.state = 1;
        first.action = got;
        first.refused_action = refused;
        first.title = 7;
        first.picture = 3;
        axe = spawn(first, tag::Tag{axe_tag});
        axe_wood = ingredient(axe, wood, 2.0F, 0);
        ingredient(axe, stone, 1.0F, 1);
        recipes::Recipe second;
        second.order = 1;
        second.after = axe_tag;
        second.refused_action = refused;
        mallet = spawn(second);
        ingredient(mallet, wood, 5.0F, 0);
        recipes::Recipe building;
        building.category = buildings;
        building.unlock = unlock;
        building.closes = true;
        hut = spawn(building);
        ingredient(hut, wood, 10.0F, 0);
    }

    template <typename... Components>
    Entity spawn(Components... components) {
        const Entity entity = app.world().spawn();
        CHECK((app.world().insert(entity, components) && ...));
        return entity;
    }

    void stock(std::uint32_t kind, float amount, float max = 100.0F) {
        reserve::Reserve made;
        made.kind = kind;
        made.amount = amount;
        made.max = max;
        spawn(made, transform2d::Owner{maker.to_link()});
    }

    Entity ingredient(Entity recipe, std::uint32_t kind, float amount, std::uint32_t order,
                      bool keep = false) {
        recipes::Ingredient made;
        made.kind = kind;
        made.amount = amount;
        made.order = order;
        made.keep = keep;
        made.picture = kind + 10U;
        return spawn(made, transform2d::Owner{recipe.to_link()});
    }

    /// The axe asks for its things (the only ones of 2 or less) without taking them.
    void axe_keeps() {
        app.world().each<recipes::Ingredient>(
            [](Entity, recipes::Ingredient& held) { held.keep = held.amount <= 2.0F; });
    }

    void have(std::uint32_t kind, float amount) {
        app.world().each<reserve::Reserve>([&](Entity, reserve::Reserve& held) {
            if (held.kind == kind) {
                held.amount = amount;
            }
        });
    }
    float amount(std::uint32_t kind) {
        float found = 0.0F;
        app.world().each<reserve::Reserve>([&](Entity, reserve::Reserve& held) {
            if (held.kind == kind) {
                found = held.amount;
            }
        });
        return found;
    }

    recipes::Book& book() { return *app.world().get<recipes::Book>(maker); }
    recipes::Recipe& of(Entity entity) { return *app.world().get<recipes::Recipe>(entity); }

    bool hidden(Entity entity) { return app.world().has<transform2d::Hidden>(entity); }
    bool pressed(const char* action) {
        return app.world().resource<ge::app::Actions>()->pressed(action);
    }
    /// Presses an action for one tick, and says whether another one was raised on it.
    bool press(const char* action, const char* raised = nullptr) {
        app.world().resource<ge::app::Actions>()->raise(action);
        app.run_frames(1);
        bool seen = false;
        for (int i = 0; i < 3; ++i) {
            app.run_frames(1);
            seen = seen || (raised != nullptr && pressed(raised));
        }
        return seen;
    }
};

} // namespace

TEST_CASE("recipes: everything there, the thing is made and paid for") {
    Scene scene;
    scene.have(wood, 3.0F);
    scene.have(stone, 1.0F);
    scene.press("open");
    CHECK(scene.book().open);
    CHECK(scene.book().selected == scene.axe.to_link());
    CHECK(scene.of(scene.axe).craftable);
    CHECK(scene.press("craft", "got"));
    CHECK(scene.of(scene.axe).state == 2U);
    CHECK(scene.of(scene.axe).times == 1U);
    CHECK(scene.amount(wood) == 1.0F);
    CHECK(scene.amount(stone) == 0.0F);
}

TEST_CASE("recipes: something missing, it is refused and nothing is taken") {
    Scene scene;
    scene.have(wood, 3.0F);
    scene.press("open");
    CHECK(!scene.of(scene.axe).craftable);
    CHECK(scene.press("craft", "refused"));
    CHECK(scene.of(scene.axe).times == 0U);
    CHECK(scene.amount(wood) == 3.0F);
    const auto* line = scene.app.world().get<recipes::Ingredient>(scene.axe_wood);
    CHECK(line->have == 3.0F);
    CHECK(line->enough);
}

TEST_CASE("recipes: what is made opens the next, and an action opens another") {
    Scene scene;
    scene.have(wood, 9.0F);
    scene.have(stone, 9.0F);
    scene.press("open");
    CHECK(scene.of(scene.mallet).state == 0U);
    CHECK(scene.press("craft", "learnt"));
    CHECK(scene.of(scene.mallet).state == 1U);
    CHECK(scene.of(scene.hut).state == 0U);
    scene.press("unlock");
    CHECK(scene.of(scene.hut).state == 1U);
}

TEST_CASE("recipes: the followed recipe says when it can be made, and is dropped once made") {
    Scene scene;
    scene.press("open");
    scene.press("follow");
    CHECK(scene.book().followed == scene.axe.to_link());
    scene.press("close");
    CHECK(!scene.book().open);
    CHECK(!scene.book().ready);
    scene.have(wood, 2.0F);
    scene.app.world().resource<ge::app::Actions>()->raise("unlock");
    scene.have(stone, 1.0F);
    CHECK(scene.press("unlock", "ready") || scene.book().ready);
    scene.press("unfollow");
    CHECK(scene.book().followed == 0U);
    scene.press("open");
    scene.press("follow");
    CHECK(scene.book().followed == scene.axe.to_link());
    scene.press("craft");
    CHECK(scene.book().followed == 0U);
}

TEST_CASE("recipes: tabs, keys and places choose the category and the recipe") {
    Scene scene;
    recipes::Slot second;
    second.index = 1;
    const Entity place = scene.spawn(second, ui::Button{}, transform2d::Position{});
    recipes::Tab tab;
    tab.category = buildings;
    ui::Button order;
    order.order = 1;
    const Entity page = scene.spawn(tab, order, transform2d::Position{});
    ui::Menu keys;
    keys.accept = crafted; // (any action nothing else raises here)
    const Entity menu = scene.spawn(keys);
    scene.press("open"); // (the focus is on the second place)
    CHECK(!scene.app.world().has<transform2d::Hidden>(place));
    scene.app.run_frames(1);
    CHECK(scene.book().selected == scene.mallet.to_link());
    scene.press("next");
    CHECK(scene.book().category == buildings);
    CHECK(scene.book().selected == scene.hut.to_link());
    CHECK(scene.app.world().has<transform2d::Hidden>(place));
    scene.press("previous");
    CHECK(scene.book().category == tools);
    scene.app.world().get<ui::Menu>(menu)->focused = 1;
    scene.press("crafted"); // the tab is pressed
    CHECK(scene.book().category == buildings);
    scene.press("close");
    CHECK(scene.app.world().has<transform2d::Hidden>(page));
}

TEST_CASE("recipes: making what closes the book waits for the game, and only so often") {
    Scene scene;
    scene.have(wood, 30.0F);
    scene.of(scene.hut).state = 1;
    scene.of(scene.hut).left = 1;
    scene.of(scene.hut).action = got;
    scene.book().category = buildings;
    scene.press("open");
    scene.app.world().resource<ge::app::Time>()->paused = true;
    CHECK(!scene.press("craft", "got"));
    CHECK(!scene.book().open);
    CHECK(scene.of(scene.hut).pending == 1U);
    scene.app.world().resource<ge::app::Time>()->paused = false;
    scene.app.run_frames(2); // raised, then read
    CHECK(scene.pressed("got"));
    scene.press("open");
    CHECK(!scene.of(scene.hut).craftable);
    scene.press("craft");
    CHECK(scene.of(scene.hut).times == 1U);
    CHECK(scene.amount(wood) == 20.0F);
}

TEST_CASE("recipes: what is kept must be there and stays") {
    Scene scene;
    scene.ingredient(scene.axe, wood, 4.0F, 2, true);
    scene.have(wood, 5.0F);
    scene.have(stone, 1.0F);
    scene.press("open");
    CHECK(!scene.of(scene.axe).craftable); // 2 taken and 4 kept: 6 of wood
    scene.have(wood, 6.0F);
    scene.press("craft");
    CHECK(scene.of(scene.axe).times == 1U);
    CHECK(scene.amount(wood) == 4.0F);
}

TEST_CASE("recipes: the shows write the details and hide the rest") {
    Scene scene;
    const auto show = [&scene](std::uint32_t of, std::uint32_t what, std::uint32_t when,
                               std::uint32_t line = 0xFFFFFFFFU) {
        recipes::Show made;
        made.of = of;
        made.what = what;
        made.when = when;
        made.line = line;
        return scene.spawn(made, text2d::Text{}, sprite2d::Sprite{});
    };
    const Entity title = show(1, 1, 1);
    const Entity picture = show(1, 3, 0);
    const Entity need = show(1, 4, 0, 1);
    const Entity had = show(1, 5, 8, 0);
    const Entity make = show(1, 0, 4);
    const Entity keep_on = show(1, 0, 5);
    const Entity no_third = show(1, 4, 0, 2);
    const Entity box = show(2, 3, 0, 0);
    const auto hidden = [&scene](Entity entity) {
        return scene.app.world().has<transform2d::Hidden>(entity);
    };
    scene.app.run_frames(2);
    CHECK(hidden(title));
    scene.have(wood, 1.0F);
    scene.press("open");
    CHECK(scene.app.world().get<text2d::Text>(title)->string == 7U);
    CHECK(scene.app.world().get<sprite2d::Sprite>(picture)->frame == 3U);
    CHECK(scene.app.world().get<text2d::Text>(need)->value == 1.0);
    CHECK(scene.app.world().get<text2d::Text>(had)->value == 1.0);
    CHECK(hidden(make));
    CHECK(!hidden(keep_on));
    CHECK(hidden(no_third));
    CHECK(hidden(box));
    scene.press("follow");
    CHECK(hidden(keep_on));
    scene.press("close");
    CHECK(!hidden(box));
    CHECK(scene.app.world().get<sprite2d::Sprite>(box)->frame == 10U);
    CHECK(hidden(title));
}

TEST_CASE("recipes: what may not be made any more asks for nothing") {
    Scene scene;
    const auto line = [&scene](std::uint32_t what, std::uint32_t when) {
        recipes::Show made;
        made.of = 1;
        made.line = 0;
        made.what = what;
        made.when = when;
        return scene.spawn(made, text2d::Text{});
    };
    const Entity need = line(4, 0);
    const Entity lacking = line(5, 8);
    const auto hidden = [&scene](Entity entity) {
        return scene.app.world().has<transform2d::Hidden>(entity);
    };
    scene.press("open");
    CHECK(!hidden(need));
    CHECK(!hidden(lacking));
    scene.of(scene.axe).left = 0;
    scene.app.run_frames(2);
    CHECK(hidden(need));
    CHECK(hidden(lacking));
}

TEST_CASE("recipes: a show of a category follows the category shown") {
    Scene scene;
    recipes::Show heading;
    heading.of = 3;
    heading.category = buildings;
    const Entity name = scene.spawn(heading, text2d::Text{});
    heading.when = 9; // while it is the one shown
    const Entity mark = scene.spawn(heading, text2d::Text{});
    scene.press("open");
    CHECK(!scene.app.world().has<transform2d::Hidden>(name));
    CHECK(scene.app.world().has<transform2d::Hidden>(mark));
    scene.press("next");
    CHECK(!scene.app.world().has<transform2d::Hidden>(mark));
}

TEST_CASE("recipes: a category of many recipes is turned leaf by leaf") {
    Scene scene;
    recipes::Recipe third;
    third.order = 2;
    third.state = 1;
    const Entity rod = scene.spawn(third);
    scene.book().places = 2;
    const recipes::Slot first;
    const Entity place = scene.spawn(first);
    recipes::Slot second;
    second.index = 1;
    const Entity place_two = scene.spawn(second);
    recipes::Show number;
    number.of = 4;
    number.what = 7;
    number.when = 13;
    const Entity leaf = scene.spawn(number, text2d::Text{});
    recipes::Show before = number;
    before.when = 11;
    const Entity back = scene.spawn(before);
    recipes::Show after = number;
    after.when = 12;
    const Entity on = scene.spawn(after);
    scene.press("open");
    CHECK(scene.book().leaves == 2U);
    CHECK(scene.book().selected == scene.axe.to_link());
    CHECK(!scene.hidden(place_two));
    CHECK(scene.hidden(back));
    CHECK(!scene.hidden(on));
    scene.press("next");
    CHECK(scene.book().leaf == 1U);
    CHECK(scene.book().selected == rod.to_link());
    CHECK(!scene.hidden(place));
    CHECK(scene.hidden(place_two));
    CHECK(!scene.hidden(back));
    CHECK(scene.hidden(on));
    CHECK(scene.app.world().get<text2d::Text>(leaf)->value == 2.0);
    scene.press("next"); // the last leaf: the next category, at its first
    CHECK(scene.book().category == buildings);
    CHECK(scene.book().leaf == 0U);
    CHECK(scene.hidden(leaf));
    scene.press("previous"); // and back, to the last leaf of the one before
    CHECK(scene.book().category == tools);
    CHECK(scene.book().leaf == 1U);
}

TEST_CASE("recipes: a category may be laid out in its own way, and come once it is known") {
    Scene scene;
    recipes::Tab tab;
    tab.category = buildings;
    tab.known = true;
    const Entity mark = scene.spawn(tab);
    recipes::Slot slot;
    slot.except = buildings;
    const Entity place = scene.spawn(slot);
    recipes::Show own;
    own.of = 1;
    own.only = buildings;
    const Entity page = scene.spawn(own);
    recipes::Show others;
    others.of = 1;
    others.except = buildings;
    const Entity list = scene.spawn(others);
    recipes::Show words;
    words.of = 3;
    words.category = buildings;
    words.when = 1;
    const Entity label = scene.spawn(words);
    scene.press("open");
    CHECK(scene.hidden(mark));
    CHECK(scene.hidden(label));
    CHECK(!scene.hidden(place));
    CHECK(!scene.hidden(list));
    CHECK(scene.hidden(page));
    scene.press("next"); // nothing else to turn to yet
    CHECK(scene.book().category == tools);
    scene.press("unlock");
    CHECK(!scene.hidden(mark));
    CHECK(!scene.hidden(label));
    scene.press("next");
    CHECK(scene.book().category == buildings);
    CHECK(scene.hidden(place));
    CHECK(scene.hidden(list));
    CHECK(!scene.hidden(page));
}

TEST_CASE("recipes: a book that takes its time to open shows its page once open") {
    Scene scene;
    scene.book().opening = 0.2F; // 12 ticks
    recipes::Show of_book;
    of_book.of = 4;
    const Entity page = scene.spawn(of_book);
    recipes::Show unfolds;
    unfolds.of = 4;
    unfolds.what = 8;
    unfolds.index = 4;
    unfolds.when = 14;
    const Entity cover = scene.spawn(unfolds, sprite2d::Sprite{});
    const Entity place = scene.spawn(recipes::Slot{});
    const auto frame = [&] { return scene.app.world().get<sprite2d::Sprite>(cover)->frame; };
    scene.app.run_frames(2);
    CHECK(scene.hidden(cover));
    scene.app.world().resource<ge::app::Time>()->paused =
        true; // (what opens it may pause the game)
    scene.press("open");
    CHECK(scene.book().open);
    CHECK(scene.hidden(page));
    CHECK(scene.hidden(place));
    CHECK(!scene.hidden(cover));
    CHECK(frame() <= 1U);
    scene.app.run_frames(5);
    CHECK(frame() >= 2U);
    scene.app.run_frames(6);
    CHECK(!scene.hidden(page));
    CHECK(!scene.hidden(place));
    CHECK(scene.hidden(cover));
    scene.press("close");
    CHECK(scene.hidden(page));
    CHECK(!scene.hidden(cover));
    scene.app.run_frames(6);
    CHECK(scene.hidden(cover));
}

TEST_CASE("recipes: what it gives goes into its stock, while there is room") {
    Scene scene;
    scene.of(scene.axe).gives = blade;
    scene.have(wood, 8.0F);
    scene.have(stone, 3.0F);
    scene.press("open");
    scene.press("craft"); // nowhere to put it: no stock of that kind
    CHECK(scene.amount(wood) == 8.0F);
    scene.stock(blade, 0.0F, 1.0F);
    scene.press("craft");
    CHECK(scene.amount(blade) == 1.0F);
    CHECK(scene.amount(wood) == 6.0F);
    CHECK(!scene.of(scene.axe).craftable);
    CHECK(scene.press("craft", "refused")); // full
    CHECK(scene.amount(wood) == 6.0F);
}

TEST_CASE("recipes: what making only starts counts when its action comes") {
    Scene scene;
    scene.of(scene.axe).done_by = built;
    scene.of(scene.axe).left = 1;
    scene.axe_keeps();
    scene.have(wood, 2.0F);
    scene.have(stone, 1.0F);
    scene.press("open");
    CHECK(scene.press("craft", "got"));
    CHECK(scene.of(scene.axe).times == 0U);
    CHECK(scene.of(scene.axe).left == 1U);
    CHECK(scene.amount(wood) == 2.0F); // kept: brought to the site by the game
    CHECK(scene.of(scene.mallet).state == 0U);
    scene.press("built");
    CHECK(scene.of(scene.axe).times == 1U);
    CHECK(scene.of(scene.axe).left == 0U);
    CHECK(scene.of(scene.mallet).state == 1U);
}

TEST_CASE("recipes: what is asked for later is only told") {
    Scene scene;
    scene.app.world().each<recipes::Ingredient>(
        [](Entity, recipes::Ingredient& asked) { asked.later = asked.kind == wood; });
    scene.have(wood, 0.0F);
    scene.have(stone, 1.0F);
    scene.press("open");
    CHECK(scene.of(scene.axe).craftable); // its wood is for the site
    CHECK(scene.press("craft", "got"));
    CHECK(scene.amount(stone) == 0.0F); // the rest is still asked for now
    CHECK(!scene.of(scene.axe).craftable);
    scene.have(stone, 1.0F);
    scene.have(wood, 9.0F);
    scene.press("craft");
    CHECK(scene.amount(wood) == 9.0F);
}

TEST_CASE("recipes: what was started and given up stays known, to be made again") {
    Scene scene;
    scene.of(scene.axe).done_by = built;
    scene.of(scene.axe).left = 1;
    scene.axe_keeps();
    scene.have(wood, 2.0F);
    scene.have(stone, 1.0F);
    scene.press("open");
    CHECK(scene.press("craft", "got"));
    // Taken down or left there: nothing says it is built, so nothing has changed.
    CHECK(scene.of(scene.axe).known);
    CHECK(scene.of(scene.axe).craftable);
    CHECK(scene.of(scene.axe).left == 1U);
    CHECK(scene.press("craft", "got"));
}

TEST_CASE("recipes: what is only started stays followed until it is there") {
    Scene scene;
    scene.of(scene.axe).done_by = built;
    scene.axe_keeps();
    scene.have(wood, 2.0F);
    scene.have(stone, 1.0F);
    scene.press("open");
    scene.press("follow");
    scene.press("craft");
    CHECK(scene.book().followed == scene.axe.to_link());
    scene.press("built");
    CHECK(scene.book().followed == 0U);
    CHECK(!scene.of(scene.axe).followed);
}

TEST_CASE("recipes: a closed book counts only what is followed") {
    Scene scene;
    scene.press("open");
    scene.press("follow");
    scene.press("close");
    scene.of(scene.mallet).state = 1;
    scene.have(wood, 9.0F);
    scene.have(stone, 9.0F);
    scene.app.run_frames(1);
    CHECK(scene.of(scene.axe).craftable); // followed
    CHECK(!scene.of(scene.mallet).craftable);
    scene.press("open");
    CHECK(scene.of(scene.mallet).craftable);
}

TEST_CASE("recipes: whether a recipe is known or followed reads as a flag") {
    Scene scene;
    scene.press("open");
    CHECK(scene.of(scene.axe).known);
    CHECK(!scene.of(scene.mallet).known);
    CHECK(!scene.of(scene.axe).followed);
    scene.press("follow");
    CHECK(scene.of(scene.axe).followed);
    scene.press("unfollow");
    CHECK(!scene.of(scene.axe).followed);
}

TEST_CASE("recipes: a disabled book ignores its actions") {
    Scene scene;
    CHECK(scene.app.world().insert(scene.maker, transform2d::Disabled{}));
    scene.press("open");
    CHECK(!scene.book().open);
}

TEST_CASE("recipes: an ingredient may be counted and taken in a common store") {
    Scene scene;
    constexpr std::uint32_t store_tag = 5;
    const Entity store = scene.spawn(tag::Tag{store_tag});
    reserve::Reserve kept;
    kept.kind = wood;
    kept.amount = 6.0F;
    kept.max = 100.0F;
    const Entity kept_wood = scene.spawn(kept, transform2d::Owner{store.to_link()});
    scene.app.world().get<recipes::Ingredient>(scene.axe_wood)->from = store_tag;
    scene.have(stone, 1.0F);
    scene.press("open");
    CHECK(scene.app.world().get<recipes::Ingredient>(scene.axe_wood)->have == 6.0F);
    CHECK(scene.of(scene.axe).craftable);
    scene.press("craft");
    CHECK(scene.app.world().get<reserve::Reserve>(kept_wood)->amount == 4.0F);
}

TEST_CASE("recipes: a store without the kind has none, whatever the maker carries") {
    Scene scene;
    constexpr std::uint32_t store_tag = 5;
    scene.spawn(tag::Tag{store_tag});
    scene.app.world().get<recipes::Ingredient>(scene.axe_wood)->from = store_tag;
    scene.have(wood, 9.0F);
    scene.have(stone, 1.0F);
    scene.press("open");
    CHECK(scene.app.world().get<recipes::Ingredient>(scene.axe_wood)->have == 0.0F);
    CHECK(!scene.of(scene.axe).craftable);
}

TEST_CASE("recipes: an ingredient may ask for a weighted sum, which is not taken") {
    Scene scene;
    constexpr std::uint32_t meals = 7;
    // A stone counts for three meals, a piece of wood for one.
    scene.spawn(recipes::Counts{stone, meals, 3.0F});
    scene.spawn(recipes::Counts{wood, meals, 1.0F});
    const Entity line = scene.ingredient(scene.axe, meals, 8.0F, 2, true);
    scene.have(wood, 2.0F);
    scene.have(stone, 1.0F);
    scene.press("open");
    CHECK(scene.app.world().get<recipes::Ingredient>(line)->have == 5.0F);
    CHECK(!scene.of(scene.axe).craftable);
    scene.have(wood, 5.0F);
    scene.press("craft");
    CHECK(scene.of(scene.axe).times == 1U);
    CHECK(scene.amount(wood) == 3.0F); // the axe's own two, nothing for the sum
    CHECK(scene.amount(stone) == 0.0F);
}

namespace {

constexpr std::uint32_t long_time = 30;

/// The axe takes a while to make, and everything it takes is there.
void takes_time(Scene& scene) {
    recipes::Recipe& axe = scene.of(scene.axe);
    axe.ticks = long_time;
    axe.started_action = started;
    axe.stopped_action = stopped;
    axe.closes = true;
    scene.have(wood, 3.0F);
    scene.have(stone, 1.0F);
    scene.press("open");
}

} // namespace

TEST_CASE("recipes: what takes time is paid for and made at the end") {
    Scene scene;
    takes_time(scene);
    CHECK(scene.press("craft", "started"));
    CHECK(!scene.book().open);
    CHECK(scene.book().making == scene.axe.to_link());
    CHECK(scene.of(scene.axe).elapsed > 0U);
    CHECK(scene.amount(wood) == 3.0F);
    CHECK(scene.of(scene.axe).times == 0U);
    std::uint32_t before = scene.of(scene.axe).elapsed;
    bool there = false;
    for (std::uint32_t i = 0; i < long_time && !there; ++i) {
        scene.app.run_frames(1);
        const std::uint32_t now = scene.of(scene.axe).elapsed;
        CHECK((now == before + 1U || now == long_time));
        before = now;
        there = scene.book().making == 0U;
    }
    CHECK(there);
    CHECK(scene.of(scene.axe).times == 1U);
    CHECK(scene.of(scene.axe).elapsed == long_time); // still shown as its action is raised
    scene.app.run_frames(1);
    CHECK(scene.of(scene.axe).elapsed == 0U);
    CHECK(scene.of(scene.axe).times == 1U);
    CHECK(scene.amount(wood) == 1.0F);
    CHECK(scene.amount(stone) == 0.0F);
}

TEST_CASE("recipes: given up on the way, nothing is lost and it may be made again") {
    Scene scene;
    takes_time(scene);
    scene.press("craft");
    CHECK(scene.press("stop", "stopped"));
    CHECK(scene.book().making == 0U);
    CHECK(scene.of(scene.axe).elapsed == 0U);
    scene.app.run_frames(static_cast<int>(long_time) * 2);
    CHECK(scene.amount(wood) == 3.0F);
    CHECK(scene.amount(stone) == 1.0F);
    CHECK(scene.of(scene.axe).times == 0U);
    CHECK(!scene.press("stop", "stopped")); // nothing left to stop
    scene.press("open");
    CHECK(scene.press("craft", "started"));
    scene.app.run_frames(static_cast<int>(long_time) + 2);
    CHECK(scene.of(scene.axe).times == 1U);
}

TEST_CASE("recipes: one thing at a time, another is refused meanwhile") {
    Scene scene;
    takes_time(scene);
    scene.have(wood, 9.0F);
    scene.press("craft");
    scene.press("open");
    CHECK(scene.press("craft", "refused"));
    CHECK(scene.book().making == scene.axe.to_link());
    scene.app.run_frames(static_cast<int>(long_time));
    CHECK(scene.of(scene.axe).times == 1U);
    CHECK(scene.amount(wood) == 7.0F);
}

TEST_CASE("recipes: what it takes is gone before the end, it is refused and nothing is taken") {
    Scene scene;
    takes_time(scene);
    scene.press("craft");
    scene.have(stone, 0.0F);
    bool refusal = false;
    for (std::uint32_t i = 0; i < long_time + 2U; ++i) {
        scene.app.run_frames(1);
        refusal = refusal || scene.pressed("refused");
    }
    CHECK(refusal);
    CHECK(scene.book().making == 0U);
    CHECK(scene.of(scene.axe).times == 0U);
    CHECK(scene.amount(wood) == 3.0F);
}

TEST_CASE("recipes: it waits while the game is paused") {
    Scene scene;
    takes_time(scene);
    scene.press("craft");
    const std::uint32_t at = scene.of(scene.axe).elapsed;
    scene.app.world().resource<ge::app::Time>()->paused = true;
    scene.app.run_frames(static_cast<int>(long_time) * 2);
    CHECK(scene.of(scene.axe).elapsed == at);
    scene.app.world().resource<ge::app::Time>()->paused = false;
    scene.app.run_frames(static_cast<int>(long_time));
    CHECK(scene.of(scene.axe).times == 1U);
}

TEST_CASE("recipes: a book put away while it closes and something is made ends both") {
    Scene scene;
    scene.book().opening = 0.2F;
    takes_time(scene);
    scene.app.run_frames(20);
    scene.press("craft");
    CHECK(scene.app.world().insert(scene.maker, transform2d::Disabled{}));
    CHECK(scene.book().opened > 0.0F);
    scene.app.run_frames(20);
    CHECK(scene.book().opened == 0.0F);
    CHECK(scene.of(scene.axe).elapsed > 0U);
    CHECK(scene.press("stop", "stopped"));
    CHECK(scene.of(scene.axe).elapsed == 0U);
}
