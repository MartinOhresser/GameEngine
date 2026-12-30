#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/checkpoint/checkpoint.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string>

namespace {

namespace checkpoint = ge::mod::checkpoint;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;

constexpr std::uint32_t save_action = 0U;
constexpr std::uint32_t load_action = 1U;
constexpr std::uint32_t level_tag = 2U;

struct Run {
    ge::app::App app;
    std::uint64_t tick = 0;

    Run() {
        transform2d::install(app);
        tag::install(app);
        checkpoint::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::ActionNames{{"save", "load"}});
    }
    void tap(const char* action) {
        auto* input = app.world().resource<ge::app::ScriptedInput>();
        input->add(tick, action, 1.0F);
        input->add(tick + 1, action, 0.0F);
        run(2);
    }
    void run(std::uint64_t ticks) {
        app.run_frames(static_cast<std::uint32_t>(ticks));
        tick += ticks;
    }
    std::uint32_t field(const std::string& name) {
        const auto* table = app.world().resource<ge::app::FieldTable>();
        const auto found = std::find_if(table->entries.begin(), table->entries.end(),
                                        [&name](const auto& entry) { return entry.name == name; });
        CHECK(found != table->entries.end());
        return static_cast<std::uint32_t>(found - table->entries.begin());
    }
};

/// Both entities moved, then a load: the Saved one is back where it was kept, not the other.
void move_then_load(Run& run, ge::ecs::Entity hero, ge::ecs::Entity other) {
    run.app.world().get<transform2d::Position>(hero)->x = 500.0F;
    run.app.world().get<transform2d::Velocity>(hero)->x = -8.0F;
    run.app.world().get<transform2d::Position>(other)->x = 77.0F;
    run.tap("load");
    // Back at 10, and its speed back too: it has moved on by a tick or two since.
    CHECK(std::abs(run.app.world().get<transform2d::Position>(hero)->x - 10.0F) < 0.2F);
    CHECK(run.app.world().get<transform2d::Velocity>(hero)->x == 3.0F);
    CHECK(run.app.world().get<transform2d::Position>(other)->x == 77.0F); // not Saved
}

/// A save by its action, a change, a load: the change is undone.
void save_and_load_again(Run& run, ge::ecs::Entity point, ge::ecs::Entity hero) {
    run.app.world().get<transform2d::Position>(hero)->y = 99.0F;
    run.tap("save");
    run.app.world().get<transform2d::Position>(hero)->y = 0.0F;
    run.tap("load");
    CHECK(run.app.world().get<transform2d::Position>(hero)->y == 99.0F);
    CHECK(run.app.world().get<checkpoint::Checkpoint>(point)->loads == 2U);
}

} // namespace

TEST_CASE("checkpoint: the numbers of the Saved entities are kept at the start and put back") {
    Run run;
    const ge::ecs::Entity point = run.app.world().spawn();
    CHECK(run.app.world().insert(point, checkpoint::Checkpoint{save_action, load_action}));
    const ge::ecs::Entity hero = run.app.world().spawn();
    CHECK(run.app.world().insert(hero, transform2d::Position{10.0F, 20.0F}));
    CHECK(run.app.world().insert(hero, transform2d::Velocity{3.0F, 0.0F}));
    CHECK(run.app.world().insert(hero, checkpoint::Saved{}));
    const ge::ecs::Entity other = run.app.world().spawn();
    CHECK(run.app.world().insert(other, transform2d::Position{5.0F, 5.0F}));
    run.run(1);
    CHECK(run.app.world().get<checkpoint::Checkpoint>(point)->saves == 1U);
    move_then_load(run, hero, other);
    save_and_load_again(run, point, hero);
}

TEST_CASE("checkpoint: a change of the watched number keeps the numbers again") {
    Run run;
    const ge::ecs::Entity level = run.app.world().spawn();
    CHECK(run.app.world().insert(level, transform2d::Position{1.0F, 0.0F}));
    CHECK(run.app.world().insert(level, tag::Tag{level_tag}));
    checkpoint::Checkpoint made;
    made.load = load_action;
    made.watch = run.field("transform2d.Position.x");
    made.source = level_tag;
    const ge::ecs::Entity point = run.app.world().spawn();
    CHECK(run.app.world().insert(point, made));
    const ge::ecs::Entity hero = run.app.world().spawn();
    CHECK(run.app.world().insert(hero, transform2d::Position{0.0F, 0.0F}));
    CHECK(run.app.world().insert(hero, checkpoint::Saved{}));
    run.run(1);
    run.app.world().get<transform2d::Position>(hero)->x = 40.0F;
    run.app.world().get<transform2d::Position>(level)->x = 2.0F; // the next step
    run.run(1);
    CHECK(run.app.world().get<checkpoint::Checkpoint>(point)->saves == 2U);
    run.app.world().get<transform2d::Position>(hero)->x = 90.0F;
    run.tap("load");
    CHECK(run.app.world().get<transform2d::Position>(hero)->x == 40.0F);
}

TEST_CASE("checkpoint: a Return brings the one it names to the open Spot of highest rank") {
    Run run;
    run.app.world().resource<ge::app::ActionNames>()->names = {"save", "load", "faint", "woke"};
    const auto spot = [&run](int rank, float x, float y) {
        const ge::ecs::Entity entity = run.app.world().spawn();
        CHECK(run.app.world().insert(entity, checkpoint::Spot{rank}));
        CHECK(run.app.world().insert(entity, transform2d::Position{x, y}));
        return entity;
    };
    spot(0, 1.0F, 2.0F);
    const ge::ecs::Entity hut = spot(1, 10.0F, 20.0F);
    spot(1, 30.0F, 40.0F); // as good, but made after
    const ge::ecs::Entity house = spot(2, 50.0F, 60.0F);
    CHECK(run.app.world().insert(house, transform2d::Disabled{})); // not built yet
    const ge::ecs::Entity hero = run.app.world().spawn();
    CHECK(run.app.world().insert(hero, transform2d::Position{0.0F, 0.0F}));
    CHECK(run.app.world().insert(hero, tag::Tag{level_tag}));
    checkpoint::Return made;
    made.action = 2U;
    made.source = level_tag;
    made.x = run.field("transform2d.Position.x");
    made.y = run.field("transform2d.Position.y");
    made.done_action = 3U;
    const ge::ecs::Entity back = run.app.world().spawn();
    CHECK(run.app.world().insert(back, made));

    run.tap("faint");
    CHECK(run.app.world().get<transform2d::Position>(hero)->x == 10.0F);
    CHECK(run.app.world().get<transform2d::Position>(hero)->y == 20.0F);
    CHECK(run.app.world().get<checkpoint::Return>(back)->rank == 1);

    CHECK(run.app.world().remove<transform2d::Disabled>(house));
    run.tap("faint");
    CHECK(run.app.world().get<transform2d::Position>(hero)->x == 50.0F);
    CHECK(run.app.world().get<checkpoint::Return>(back)->rank == 2);
    CHECK(run.app.world().get<transform2d::Position>(hut)->x == 10.0F); // the spots stay put
}

TEST_CASE("checkpoint: with no open Spot a Return brings nobody") {
    Run run;
    run.app.world().resource<ge::app::ActionNames>()->names = {"faint"};
    const ge::ecs::Entity hero = run.app.world().spawn();
    CHECK(run.app.world().insert(hero, transform2d::Position{7.0F, 8.0F}));
    checkpoint::Return made;
    made.action = 0U;
    made.x = run.field("transform2d.Position.x");
    CHECK(run.app.world().insert(hero, made)); // no source: itself
    run.tap("faint");
    CHECK(run.app.world().get<transform2d::Position>(hero)->x == 7.0F);
}

TEST_CASE("checkpoint: of the Spots of a group one is best: the highest, then the longest open") {
    Run run;
    const auto spot = [&run](int rank, std::uint32_t group, bool open) {
        const ge::ecs::Entity entity = run.app.world().spawn();
        checkpoint::Spot made{rank};
        made.group = group;
        CHECK(run.app.world().insert(entity, made));
        if (!open) {
            CHECK(run.app.world().insert(entity, transform2d::Disabled{}));
        }
        return entity;
    };
    const auto best = [&run](ge::ecs::Entity entity) {
        return run.app.world().get<checkpoint::Spot>(entity)->best;
    };
    const ge::ecs::Entity first = spot(1, level_tag, false); // made first, built last
    const ge::ecs::Entity second = spot(1, level_tag, true);
    const ge::ecs::Entity house = spot(2, level_tag, false);
    const ge::ecs::Entity alone = spot(0, 0xFFFFFFFFU, true); // another group
    run.run(3);
    CHECK(best(second));
    CHECK(best(alone));
    CHECK(!best(first));
    CHECK(run.app.world().get<checkpoint::Spot>(first)->since == 0U);

    CHECK(run.app.world().remove<transform2d::Disabled>(first));
    run.run(2);
    CHECK(best(second)); // open longer than the one made before it
    CHECK(!best(first));

    CHECK(run.app.world().remove<transform2d::Disabled>(house));
    run.run(2);
    CHECK(best(house)); // something better was built
    CHECK(!best(second));
    CHECK(best(alone));

    CHECK(run.app.world().insert(house, transform2d::Disabled{})); // and pulled down
    CHECK(run.app.world().insert(second, transform2d::Disabled{}));
    run.run(2);
    CHECK(best(first));
    CHECK(!best(house));
    CHECK(!best(second));
}

TEST_CASE("checkpoint: a Spot says when it becomes the best of its group, and when it stops") {
    Run run;
    run.app.world().resource<ge::app::ActionNames>()->names = {"moved"};
    const auto spot = [&run](int rank) {
        const ge::ecs::Entity entity = run.app.world().spawn();
        checkpoint::Spot made{rank};
        made.group = level_tag;
        made.action = 0U;
        CHECK(run.app.world().insert(entity, made));
        return entity;
    };
    const auto told = [&run] {
        bool said = false;
        for (int tick = 0; tick < 3; tick += 1) {
            run.run(1);
            said = said || run.app.world().resource<ge::app::Actions>()->pressed("moved");
        }
        return said;
    };
    const ge::ecs::Entity hut = spot(1);
    CHECK(told());
    CHECK(!told()); // nothing changed since
    const ge::ecs::Entity house = spot(2);
    CHECK(told());
    CHECK(run.app.world().insert(house, transform2d::Disabled{}));
    CHECK(told());
    CHECK(run.app.world().insert(hut, transform2d::Disabled{})); // none is left
    CHECK(told());
    CHECK(!told());
}
