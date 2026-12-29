#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/rules/rules.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/ui/ui.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <string>

namespace {

namespace rules = ge::mod::rules;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;
namespace ui = ge::mod::ui;

struct Scene {
    ge::app::App app;

    Scene() {
        transform2d::install(app);
        ge::mod::sprite2d::install(app);
        ge::mod::text2d::install(app);
        tag::install(app);
        ui::install(app);
        rules::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::ActionNames{{"reached", "set_x", "add_x", "other"}});
    }

    [[nodiscard]] std::uint32_t field(const std::string& name) const {
        const auto* table = app.world().resource<ge::app::FieldTable>();
        const auto found = std::find_if(table->entries.begin(), table->entries.end(),
                                        [&name](const auto& entry) { return entry.name == name; });
        CHECK(found != table->entries.end());
        return static_cast<std::uint32_t>(found - table->entries.begin());
    }

    [[nodiscard]] bool pressed(const char* action) const {
        return app.world().resource<ge::app::Actions>()->pressed(action);
    }

    [[nodiscard]] float x(ge::ecs::Entity entity) const {
        return app.world().get<transform2d::Position>(entity)->x;
    }
};

} // namespace

TEST_CASE("rules: a Press holds an action for a while, as a player would") {
    Scene scene;
    const auto entity = scene.app.world().spawn();
    rules::Press press;
    press.start = 0U;  // reached
    press.action = 3U; // other
    press.value = 0.5F;
    press.delay = 2U;
    press.ticks = 4U;
    CHECK(scene.app.world().insert(entity, press));
    auto* input = scene.app.world().resource<ge::app::ScriptedInput>();
    input->add(1, "reached", 1.0F);
    input->add(2, "reached", 0.0F);
    const auto held = [&scene] {
        return scene.app.world().resource<ge::app::Actions>()->value("other");
    };
    scene.app.run_frames(4); // ticks 0 to 3: pressed on tick 1, held from tick 4
    CHECK(held() == 0.0F);
    scene.app.run_frames(1);
    CHECK(held() == 0.5F);
    scene.app.run_frames(3);
    CHECK(held() == 0.5F);
    scene.app.run_frames(1);
    CHECK(held() == 0.0F);
    CHECK(scene.app.world().get<rules::Press>(entity)->times == 1U);
}

TEST_CASE("rules: a Watch raises its action when the number comes into its range") {
    Scene scene;
    const auto entity = scene.app.world().spawn();
    CHECK(scene.app.world().insert(entity, transform2d::Position{0.0F, 0.0F}));
    rules::Watch watch;
    watch.field = scene.field("transform2d.Position.x");
    watch.min = 10.0F;
    watch.action = 0;
    CHECK(scene.app.world().insert(entity, watch));
    scene.app.run_frames(2);
    CHECK(!scene.pressed("reached"));
    scene.app.world().get<transform2d::Position>(entity)->x = 12.0F;
    scene.app.run_frames(2);
    CHECK(scene.pressed("reached"));
}

namespace {

/// How many ticks raise the action while the number of the entity takes these values in turn.
int raised_while(Scene& scene, ge::ecs::Entity entity) {
    int raised = 0;
    for (const float value : {5.0F, 0.0F, 3.0F, -1.0F}) {
        scene.app.world().get<transform2d::Position>(entity)->x = value;
        for (int i = 0; i < 3; ++i) {
            scene.app.run_frames(1);
            raised += scene.pressed("reached") ? 1 : 0;
        }
    }
    return raised;
}

int raised_by_falling(bool once) {
    Scene scene;
    const auto entity = scene.app.world().spawn();
    CHECK(scene.app.world().insert(entity, transform2d::Position{0.0F, 0.0F}));
    rules::Watch watch;
    watch.field = scene.field("transform2d.Position.x");
    watch.max = 0.0F; // "falls to 0 or less"
    watch.once = once;
    CHECK(scene.app.world().insert(entity, watch));
    return raised_while(scene, entity);
}

} // namespace

TEST_CASE("rules: a Watch raises again after the number left the range, unless it is once") {
    CHECK(raised_by_falling(false) == 2);
    CHECK(raised_by_falling(true) == 1);
}

TEST_CASE("rules: a Watch can look at the entity that has a tag") {
    Scene scene;
    const auto base = scene.app.world().spawn();
    CHECK(scene.app.world().insert(base, transform2d::Position{50.0F, 0.0F}));
    CHECK(scene.app.world().insert(base, tag::Tag{1}));
    const auto rule = scene.app.world().spawn();
    rules::Watch watch;
    watch.own = false;
    watch.source = 1;
    watch.field = scene.field("transform2d.Position.x");
    watch.min = 100.0F;
    CHECK(scene.app.world().insert(rule, watch));
    scene.app.run_frames(2);
    CHECK(!scene.pressed("reached"));
    scene.app.world().get<transform2d::Position>(base)->x = 100.0F; // both ends are inside
    scene.app.run_frames(2);
    CHECK(scene.pressed("reached"));
}

TEST_CASE("rules: OnAction sets or adds to a number when its action is pressed") {
    Scene scene;
    const auto target = scene.app.world().spawn();
    CHECK(scene.app.world().insert(target, transform2d::Position{1.0F, 0.0F}));
    CHECK(scene.app.world().insert(target, tag::Tag{2}));
    const auto setter = scene.app.world().spawn();
    rules::OnAction set;
    set.action = 1;
    set.source = 2;
    set.field = scene.field("transform2d.Position.x");
    set.value = 40.0F;
    CHECK(scene.app.world().insert(setter, set));
    const auto adder = scene.app.world().spawn();
    rules::OnAction add = set;
    add.action = 2;
    add.add = true;
    add.value = 2.0F;
    CHECK(scene.app.world().insert(adder, add));

    scene.app.run_frames(3);
    CHECK(scene.x(target) == 1.0F); // nothing pressed, nothing changed
    scene.app.world().resource<ge::app::Actions>()->raise("set_x");
    scene.app.run_frames(2);
    CHECK(scene.x(target) == 40.0F);
    scene.app.world().resource<ge::app::Actions>()->raise("add_x");
    scene.app.run_frames(2);
    CHECK(scene.x(target) == 42.0F);
}

TEST_CASE("rules: OnAction on its own entity, a missing target and a switched off rule") {
    Scene scene;
    const auto entity = scene.app.world().spawn();
    CHECK(scene.app.world().insert(entity, transform2d::Position{0.0F, 0.0F}));
    rules::OnAction rule;
    rule.action = 3;
    rule.own = true;
    rule.field = scene.field("transform2d.Position.x");
    rule.value = 9.0F;
    CHECK(scene.app.world().insert(entity, rule));
    const auto nobody = scene.app.world().spawn(); // a tag nothing has
    rules::OnAction lost = rule;
    lost.own = false;
    lost.source = 7;
    CHECK(scene.app.world().insert(nobody, lost));
    CHECK(scene.app.world().insert(entity, transform2d::Disabled{}));
    scene.app.world().resource<ge::app::Actions>()->raise("other");
    scene.app.run_frames(2);
    CHECK(scene.x(entity) == 0.0F); // switched off
    CHECK(scene.app.world().remove<transform2d::Disabled>(entity));
    scene.app.world().resource<ge::app::Actions>()->raise("other");
    scene.app.run_frames(2);
    CHECK(scene.x(entity) == 9.0F);
}

TEST_CASE("rules: OnAction with a link changes the entity that the source points to") {
    Scene scene;
    const auto target = scene.app.world().spawn();
    CHECK(scene.app.world().insert(target, transform2d::Position{0.0F, 0.0F}));
    const auto bystander = scene.app.world().spawn();
    CHECK(scene.app.world().insert(bystander, transform2d::Position{0.0F, 0.0F}));
    const auto holder = scene.app.world().spawn();
    CHECK(scene.app.world().insert(holder, transform2d::Position{0.0F, 0.0F}));
    CHECK(scene.app.world().insert(holder, transform2d::Owner{target.to_link()}));
    rules::OnAction rule;
    rule.action = 1;
    rule.own = true;
    rule.link = scene.field("transform2d.Owner.entity");
    rule.field = scene.field("transform2d.Position.x");
    rule.value = 5.0F;
    CHECK(scene.app.world().insert(holder, rule));
    scene.app.world().resource<ge::app::Actions>()->raise("set_x");
    scene.app.run_frames(2);
    CHECK(scene.x(target) == 5.0F);
    CHECK(scene.x(holder) == 0.0F);
    CHECK(scene.x(bystander) == 0.0F);
}

TEST_CASE("rules: OnAction with a link to nobody, or to an entity that is gone, does nothing") {
    Scene scene;
    const auto target = scene.app.world().spawn();
    CHECK(scene.app.world().insert(target, transform2d::Position{0.0F, 0.0F}));
    const auto holder = scene.app.world().spawn();
    CHECK(scene.app.world().insert(holder, transform2d::Position{0.0F, 0.0F}));
    CHECK(scene.app.world().insert(holder, transform2d::Owner{0}));
    rules::OnAction rule;
    rule.action = 1;
    rule.own = true;
    rule.link = scene.field("transform2d.Owner.entity");
    rule.field = scene.field("transform2d.Position.x");
    rule.value = 5.0F;
    CHECK(scene.app.world().insert(holder, rule));
    scene.app.world().resource<ge::app::Actions>()->raise("set_x");
    scene.app.run_frames(2);
    CHECK(scene.x(holder) == 0.0F);
    scene.app.world().get<transform2d::Owner>(holder)->entity = target.to_link();
    CHECK(scene.app.world().despawn(target));
    scene.app.world().resource<ge::app::Actions>()->raise("set_x");
    scene.app.run_frames(2);
    CHECK(scene.x(holder) == 0.0F);
}

TEST_CASE("rules: OnAction with random draws a whole number between value and high") {
    Scene scene;
    const auto holder = scene.app.world().spawn();
    CHECK(scene.app.world().insert(holder, rules::Number{}));
    CHECK(scene.app.world().insert(holder, tag::Tag{2}));
    rules::OnAction draw;
    draw.action = 1; // set_x
    draw.source = 2;
    draw.field = scene.field("rules.Number.value");
    draw.value = 10.0F;
    draw.high = 20.0F;
    draw.random = true;
    CHECK(scene.app.world().insert(scene.app.world().spawn(), draw));
    for (int round = 0; round < 5; round += 1) {
        scene.app.world().resource<ge::app::Actions>()->raise("set_x");
        scene.app.run_frames(1);
        const double value = scene.app.world().get<rules::Number>(holder)->value;
        CHECK(value >= 10.0 && value <= 20.0);
        CHECK(value == static_cast<double>(static_cast<int>(value)));
    }
}

TEST_CASE("rules: a draw chooses one Chance of a start, by weight, never one of weight 0") {
    Scene scene;
    const auto make = [&](std::uint32_t action, float weight) {
        const auto entity = scene.app.world().spawn();
        rules::Chance chance;
        chance.start = 0U; // reached
        chance.action = action;
        chance.weight = weight;
        CHECK(scene.app.world().insert(entity, chance));
        return entity;
    };
    const auto often = make(1U, 3.0F);
    const auto rarely = make(2U, 1.0F);
    const auto never = make(3U, 0.0F);
    for (int round = 0; round < 200; round += 1) {
        scene.app.world().resource<ge::app::Actions>()->raise("reached");
        scene.app.run_frames(2); // pressed again only after a tick without it
    }
    const std::uint32_t a = scene.app.world().get<rules::Chance>(often)->times;
    const std::uint32_t b = scene.app.world().get<rules::Chance>(rarely)->times;
    CHECK(a + b == 200U); // one of them every time
    CHECK(a > 110U && b > 20U);
    CHECK(scene.app.world().get<rules::Chance>(never)->times == 0U);
}

TEST_CASE("rules: a Sequence is done by its Steps in order, and starts again on a wrong one") {
    Scene scene;
    auto& world = scene.app.world();
    const auto order = world.spawn();
    CHECK(world.insert(order, tag::Tag{5}));
    rules::Sequence sequence;
    sequence.wrong = 0U; // reached
    sequence.done = 9U;  // no action: counted by times
    CHECK(world.insert(order, sequence));
    for (std::uint32_t step = 0U; step < 3U; step += 1U) {
        const auto entity = world.spawn();
        CHECK(world.insert(entity, rules::Step{5U, step, step + 1U}));
    }
    // A wrong step adds 1 to the x of the counter.
    const auto counter = world.spawn();
    CHECK(world.insert(counter, transform2d::Position{0.0F, 0.0F}));
    rules::OnAction count;
    count.action = 0U;
    count.own = true;
    count.field = scene.field("transform2d.Position.x");
    count.value = 1.0F;
    count.add = true;
    CHECK(world.insert(counter, count));
    const auto press = [&](const char* action) {
        world.resource<ge::app::Actions>()->raise(action);
        scene.app.run_frames(2);
    };
    const auto state = [&] { return *world.get<rules::Sequence>(order); };
    press("set_x");
    press("add_x");
    CHECK(state().progress == 2U);
    press("other");
    CHECK(state().times == 1U);
    CHECK(state().progress == 0U);
    CHECK(scene.x(counter) == 0.0F);
    press("set_x");
    press("other"); // out of turn: back to the start
    CHECK(state().progress == 0U);
    CHECK(scene.x(counter) == 1.0F);
    press("set_x");
    press("set_x"); // out of turn, but the first step: it counts as the first
    CHECK(state().progress == 1U);
    CHECK(scene.x(counter) == 2.0F);
    press("add_x");
    press("other");
    CHECK(state().times == 2U);
    // With once, a sequence done no longer listens.
    world.get<rules::Sequence>(order)->once = true;
    press("set_x");
    CHECK(state().progress == 0U);
    CHECK(scene.x(counter) == 2.0F);
}

TEST_CASE("rules: a Change raises its action when the number jumps, not when it creeps") {
    Scene scene;
    const auto entity = scene.app.world().spawn();
    CHECK(scene.app.world().insert(entity, transform2d::Position{50.0F, 0.0F}));
    rules::Change change;
    change.field = scene.field("transform2d.Position.x");
    change.by = 5.0F;
    change.falls = true;
    change.action = 0U;
    CHECK(scene.app.world().insert(entity, change));
    scene.app.run_frames(1);
    CHECK(!scene.pressed("reached")); // seen for the first time
    scene.app.world().get<transform2d::Position>(entity)->x = 48.0F;
    scene.app.run_frames(2);
    CHECK(!scene.pressed("reached")); // it creeps
    scene.app.world().get<transform2d::Position>(entity)->x = 40.0F;
    scene.app.run_frames(2); // raised on a tick, pressed on the next
    CHECK(scene.pressed("reached"));
    scene.app.world().get<transform2d::Position>(entity)->x = 90.0F;
    scene.app.run_frames(1);
    CHECK(scene.app.world().get<rules::Change>(entity)->times == 1U); // the other way
    scene.app.world().get<rules::Change>(entity)->falls = false;
    scene.app.world().get<transform2d::Position>(entity)->x = 96.0F;
    scene.app.run_frames(1);
    CHECK(scene.app.world().get<rules::Change>(entity)->times == 2U);
    CHECK(scene.app.world().insert(entity, transform2d::Disabled{}));
    scene.app.world().get<transform2d::Position>(entity)->x = 200.0F;
    scene.app.run_frames(1);
    CHECK(scene.app.world().get<rules::Change>(entity)->times == 2U);
}

TEST_CASE("rules: OnAction with from_field copies the number another entity holds then") {
    Scene scene;
    const auto counter = scene.app.world().spawn();
    CHECK(scene.app.world().insert(counter, transform2d::Position{3.0F, 0.0F}));
    const auto kept = scene.app.world().spawn();
    CHECK(scene.app.world().insert(kept, transform2d::Position{1.0F, 0.0F}));
    rules::OnAction copy;
    copy.action = 1; // set_x
    copy.own = true;
    copy.field = scene.field("transform2d.Position.x");
    copy.from = 2U;
    copy.from_field = copy.field;
    CHECK(scene.app.world().insert(kept, copy));
    scene.app.world().resource<ge::app::Actions>()->raise("set_x");
    scene.app.run_frames(2);
    CHECK(scene.x(kept) == 1.0F); // nothing answers to the tag yet: nothing is done
    CHECK(scene.app.world().insert(counter, tag::Tag{2}));
    scene.app.world().resource<ge::app::Actions>()->raise("set_x");
    scene.app.run_frames(2);
    CHECK(scene.x(kept) == 3.0F);
    scene.app.world().get<transform2d::Position>(counter)->x = 8.0F;
    scene.app.run_frames(2);
    CHECK(scene.x(kept) == 3.0F); // a copy, not a link
}

TEST_CASE("rules: a Once gives its value a single time, to two numbers, whatever their size") {
    Scene scene;
    auto& world = scene.app.world();
    const auto score = world.spawn();
    CHECK(world.insert(score, tag::Tag{1U}));
    CHECK(world.insert(score, rules::Number{8.0e10}));
    const auto purse = world.spawn();
    CHECK(world.insert(purse, tag::Tag{2U}));
    CHECK(world.insert(purse, transform2d::Position{}));
    rules::Once gift;
    gift.source = 1U;
    gift.field = scene.field("rules.Number.value");
    gift.also = 2U;
    gift.also_field = scene.field("transform2d.Position.x");
    gift.value = 1.0;
    gift.add = true;
    for (int i = 0; i < 3; ++i) { // three in the same tick: each counts
        CHECK(world.insert(world.spawn(), gift));
    }
    const auto waiting = world.spawn();
    CHECK(world.insert(waiting, gift));
    CHECK(world.insert(waiting, transform2d::Disabled{}));
    scene.app.run_frames(1);
    CHECK(world.get<rules::Number>(score)->value == 8.0e10); // not yet
    scene.app.run_frames(5);
    CHECK(world.get<rules::Number>(score)->value == 80000000003.0);
    CHECK(scene.x(purse) == 3.0F);
}

TEST_CASE("rules: a Press waits out a pause, unless it was started as the pause began") {
    ge::app::App app;
    transform2d::install(app);
    ge::mod::tag::install(app);
    rules::install(app);
    app.world().insert_resource(ge::app::ActionNames{{"go", "done"}});
    rules::Press made;
    made.start = 0U;
    made.action = 1U;
    made.delay = 10U;
    made.ticks = 1U;
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, made));
    app.run_frames(2);
    auto* actions = app.world().resource<ge::app::Actions>();
    auto* time = app.world().resource<ge::app::Time>();
    const auto ticks_until_done = [&](int most) {
        for (int tick = 1; tick <= most; tick += 1) {
            app.run_frames(1);
            if (actions->pressed("done")) {
                return tick;
            }
        }
        return 0;
    };

    actions->raise("go");
    app.run_frames(4); // started while the game runs
    time->paused = true;
    CHECK(ticks_until_done(100) == 0); // nothing while it is paused
    time->paused = false;
    const int left = ticks_until_done(30);
    CHECK(left > 0);
    CHECK(left <= 11); // what was left of the delay

    actions->raise("go");
    app.run_frames(1); // started, and the game pauses on that very tick
    time->paused = true;
    CHECK(ticks_until_done(30) > 0);
}
