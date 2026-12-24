#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/tween2d/tween2d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <string>
#include <vector>

namespace {

namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;
namespace tween2d = ge::mod::tween2d;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    tag::install(app);
    tween2d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    app.world().insert_resource(ge::app::ActionNames{{"finished"}});
    return app;
}

std::uint32_t field_index(const ge::app::App& app, const std::string& name) {
    const auto* table = app.world().resource<ge::app::FieldTable>();
    const auto found = std::find_if(table->entries.begin(), table->entries.end(),
                                    [&name](const auto& entry) { return entry.name == name; });
    CHECK(found != table->entries.end());
    return static_cast<std::uint32_t>(found - table->entries.begin());
}

float x_of(ge::app::App& app, ge::ecs::Entity entity) {
    return app.world().get<transform2d::Position>(entity)->x;
}

tween2d::Tween slide(ge::app::App& app, float from, float to, std::uint32_t ticks) {
    tween2d::Tween tween;
    tween.field = field_index(app, "transform2d.Position.x");
    tween.from = from;
    tween.to = to;
    tween.ticks = ticks;
    return tween;
}

} // namespace

TEST_CASE("tween2d: a number goes from one value to another in the given ticks") {
    ge::app::App app = game();
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(entity, slide(app, 10.0F, 20.0F, 10)));
    app.run_frames(5);
    CHECK(x_of(app, entity) == 15.0F);
    app.run_frames(5);
    CHECK(x_of(app, entity) == 20.0F);
    app.run_frames(5);
    CHECK(x_of(app, entity) == 20.0F); // it ended; nothing moves it any more
    CHECK(app.world().is_alive(entity));
    CHECK(!app.world().has<tween2d::Tween>(entity)); // the Tween is removed, the entity stays
}

TEST_CASE("tween2d: a delay waits, and from_current starts from where the number is") {
    ge::app::App app = game();
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{100.0F, 0.0F}));
    tween2d::Tween tween = slide(app, 0.0F, 200.0F, 4);
    tween.delay = 3;
    tween.from_current = true;
    CHECK(app.world().insert(entity, tween));
    app.run_frames(3);
    CHECK(x_of(app, entity) == 100.0F); // still waiting
    app.run_frames(2);
    CHECK(x_of(app, entity) == 150.0F); // two of four ticks, from 100 to 200
    app.run_frames(2);
    CHECK(x_of(app, entity) == 200.0F);
}

TEST_CASE("tween2d: every curve starts and ends on the same values") {
    for (std::uint32_t easing = 0; easing <= 4; ++easing) {
        ge::app::App app = game();
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Position{0.0F, 0.0F}));
        tween2d::Tween tween = slide(app, 0.0F, 100.0F, 20);
        tween.easing = easing;
        CHECK(app.world().insert(entity, tween));
        app.run_frames(1);
        CHECK(x_of(app, entity) < 30.0F);
        app.run_frames(19);
        CHECK(x_of(app, entity) == 100.0F);
    }
}

namespace {

/// Where a number going from 0 to 100 in 10 ticks is after 5 ticks, with this curve.
float halfway_with(std::uint32_t easing) {
    ge::app::App app = game();
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{0.0F, 0.0F}));
    tween2d::Tween tween = slide(app, 0.0F, 100.0F, 10);
    tween.easing = easing;
    CHECK(app.world().insert(entity, tween));
    app.run_frames(5);
    return x_of(app, entity);
}

} // namespace

TEST_CASE("tween2d: the curves differ: a slow start lags a linear one, a slow end leads it") {
    CHECK(halfway_with(1) < halfway_with(0));
    CHECK(halfway_with(2) > halfway_with(0));
}

TEST_CASE("tween2d: the overshooting curve goes past the goal before settling on it") {
    ge::app::App app = game();
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{0.0F, 0.0F}));
    tween2d::Tween tween = slide(app, 0.0F, 100.0F, 20);
    tween.easing = 4;
    CHECK(app.world().insert(entity, tween));
    float highest = 0.0F;
    for (int i = 0; i < 20; ++i) {
        app.run_frames(1);
        highest = std::max(highest, x_of(app, entity));
    }
    CHECK(highest > 100.0F);
    CHECK(x_of(app, entity) == 100.0F);
}

TEST_CASE("tween2d: a finished tween raises its action and can destroy its entity") {
    ge::app::App app = game();
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{}));
    tween2d::Tween tween = slide(app, 0.0F, 1.0F, 3);
    tween.use_action = true;
    tween.despawn_when_done = true;
    CHECK(app.world().insert(entity, tween));
    app.run_frames(3);
    CHECK(!app.world().is_alive(entity));
    app.run_frames(1);
    CHECK(app.world().resource<ge::app::Actions>()->pressed("finished"));
}

TEST_CASE("tween2d: a tween entity can move the number of its owner") {
    ge::app::App app = game();
    const ge::ecs::Entity owner = app.world().spawn();
    CHECK(app.world().insert(owner, transform2d::Position{0.0F, 0.0F}));
    const ge::ecs::Entity effect = app.world().spawn();
    CHECK(app.world().insert(effect, transform2d::Owner{owner.to_link()}));
    tween2d::Tween tween = slide(app, 0.0F, 8.0F, 4);
    tween.on_owner = true;
    tween.despawn_when_done = true;
    CHECK(app.world().insert(effect, tween));
    app.run_frames(4);
    CHECK(x_of(app, owner) == 8.0F);
    app.run_frames(1);
    CHECK(!app.world().is_alive(effect));
    CHECK(app.world().is_alive(owner));
}

TEST_CASE("tween2d: a tween with no target, or on a dead owner, still ends") {
    ge::app::App app = game();
    const ge::ecs::Entity effect = app.world().spawn();
    tween2d::Tween tween = slide(app, 0.0F, 8.0F, 2);
    tween.on_owner = true;
    tween.despawn_when_done = true;
    CHECK(app.world().insert(effect, tween));
    app.run_frames(3);
    CHECK(!app.world().is_alive(effect));
}

TEST_CASE("tween2d: Settle eases a number towards its goal and then lands on it") {
    ge::app::App app = game();
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{0.0F, 0.0F}));
    tween2d::Settle settle;
    settle.field = field_index(app, "transform2d.Position.x");
    settle.toward = 100.0F;
    settle.rate = 0.5F;
    CHECK(app.world().insert(entity, settle));
    app.run_frames(1);
    CHECK(x_of(app, entity) == 50.0F);
    app.run_frames(1);
    CHECK(x_of(app, entity) == 75.0F);
    app.run_frames(30);
    CHECK(x_of(app, entity) == 100.0F);
    app.world().get<tween2d::Settle>(entity)->toward = 0.0F; // the goal can change
    app.run_frames(40);
    CHECK(x_of(app, entity) == 0.0F);
}

TEST_CASE("tween2d: the Scale of an entity can be animated, which is how a pop is made") {
    ge::app::App app = game();
    const ge::ecs::Entity tile = app.world().spawn();
    CHECK(app.world().insert(tile, transform2d::Scale{1.25F}));
    tween2d::Settle settle;
    settle.field = field_index(app, "transform2d.Scale.factor");
    settle.toward = 1.0F;
    settle.rate = 0.5F;
    CHECK(app.world().insert(tile, settle));
    app.run_frames(1);
    CHECK(app.world().get<transform2d::Scale>(tile)->factor == 1.125F);
    app.run_frames(20);
    CHECK(app.world().get<transform2d::Scale>(tile)->factor == 1.0F);
}

namespace {

/// The track of keys 0 at 10, 100 at 20 and 50 at 40, from 5 ticks in: through its keys, then it
/// stays.
void play_three_keys(ge::app::App& app, ge::ecs::Entity camera, ge::ecs::Entity player) {
    app.run_frames(10); // 15 ticks in: half way from 0 to 100
    CHECK(std::abs(x_of(app, camera) - 50.0F) < 0.01F);
    app.run_frames(15); // 30 ticks in: half way from 100 to 50
    CHECK(std::abs(x_of(app, camera) - 75.0F) < 0.01F);
    app.run_frames(30);
    CHECK(x_of(app, camera) == 50.0F);
    CHECK(app.world().get<tween2d::Track>(player)->done);
}

} // namespace

TEST_CASE("tween2d: a Track plays a number along its keys, from an action, then stays") {
    ge::app::App app = game();
    const ge::ecs::Entity camera = app.world().spawn();
    CHECK(app.world().insert(camera, transform2d::Position{5.0F, 0.0F}));
    CHECK(app.world().insert(camera, tag::Tag{7U}));
    tween2d::Track track;
    track.field = field_index(app, "transform2d.Position.x");
    track.onto = 7U;
    track.start = 0U; // "finished", the only action of these tests
    track.smooth = false;
    track.keys = 3U;
    track.t0 = 10U;
    track.v0 = 0.0F;
    track.t1 = 20U;
    track.v1 = 100.0F;
    track.t2 = 40U;
    track.v2 = 50.0F;
    const ge::ecs::Entity player = app.world().spawn();
    CHECK(app.world().insert(player, track));
    app.run_frames(5);
    CHECK(x_of(app, camera) == 5.0F); // not started
    app.world().resource<ge::app::ScriptedInput>()->add(5U, "finished", 1.0F);
    app.world().resource<ge::app::ScriptedInput>()->add(6U, "finished", 0.0F);
    app.run_frames(6); // started on tick 5: 5 ticks in, before its first key
    CHECK(x_of(app, camera) == 5.0F);
    play_three_keys(app, camera, player);
}

TEST_CASE("tween2d: a Track with replay plays again each time its action comes, else once") {
    ge::app::App app = game();
    tween2d::Track track;
    track.field = field_index(app, "transform2d.Position.x");
    track.start = 0U; // "finished", the only action of these tests
    track.smooth = false;
    track.let_go = true;
    track.keys = 2U;
    track.t0 = 0U;
    track.v0 = 0.0F;
    track.t1 = 10U;
    track.v1 = 100.0F;
    const ge::ecs::Entity once = app.world().spawn();
    CHECK(app.world().insert(once, transform2d::Position{}));
    CHECK(app.world().insert(once, track));
    track.replay = true;
    const ge::ecs::Entity each_time = app.world().spawn();
    CHECK(app.world().insert(each_time, transform2d::Position{}));
    CHECK(app.world().insert(each_time, track));
    auto* input = app.world().resource<ge::app::ScriptedInput>();
    input->add(1U, "finished", 1.0F);
    input->add(2U, "finished", 0.0F);
    input->add(30U, "finished", 1.0F); // once both are done
    input->add(31U, "finished", 0.0F);
    input->add(35U, "finished", 1.0F); // while the one with replay still plays
    input->add(36U, "finished", 0.0F);
    app.run_frames(20);
    CHECK(x_of(app, once) == 100.0F);
    CHECK(x_of(app, each_time) == 100.0F);
    app.run_frames(14); // 34 ticks run: the press of tick 30 is 3 ticks behind
    CHECK(x_of(app, once) == 100.0F);
    CHECK(x_of(app, each_time) < 50.0F);
    app.run_frames(2); // pressed anew on tick 35: from the first key again
    CHECK(x_of(app, each_time) == 0.0F);
    app.run_frames(20);
    CHECK(x_of(app, each_time) == 100.0F);
    CHECK(app.world().get<tween2d::Track>(each_time)->done);
}

TEST_CASE("tween2d: a Track that lets go writes nothing once played: the number is free") {
    ge::app::App app = game();
    tween2d::Track track;
    track.field = field_index(app, "transform2d.Position.x");
    track.smooth = false;
    track.let_go = true;
    track.keys = 2U;
    track.t0 = 0U;
    track.v0 = 30.0F;
    track.t1 = 1U;
    track.v1 = 30.0F;
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{}));
    CHECK(app.world().insert(entity, track));
    app.run_frames(3);
    CHECK(x_of(app, entity) == 30.0F); // set as it starts
    app.world().get<transform2d::Position>(entity)->x = 70.0F;
    app.run_frames(3);
    CHECK(x_of(app, entity) == 70.0F); // and left alone (without let_go, it stays at 30)
}

TEST_CASE("tween2d: a looping Track starts again from its first key, for ever") {
    ge::app::App app = game();
    tween2d::Track track;
    track.field = field_index(app, "transform2d.Position.x");
    track.smooth = false;
    track.loop = true;
    track.keys = 2U;
    track.t0 = 0U;
    track.v0 = 0.0F;
    track.t1 = 10U;
    track.v1 = 100.0F;
    const ge::ecs::Entity spinner = app.world().spawn();
    CHECK(app.world().insert(spinner, transform2d::Position{}));
    CHECK(app.world().insert(spinner, track));
    app.run_frames(6); // 5 ticks in
    CHECK(std::abs(x_of(app, spinner) - 50.0F) < 0.01F);
    app.run_frames(10); // round again: 5 ticks into the second turn
    CHECK(std::abs(x_of(app, spinner) - 50.0F) < 0.01F);
    app.run_frames(100);
    CHECK(!app.world().get<tween2d::Track>(spinner)->done);
}

TEST_CASE("tween2d: a curved Track goes through its keys without slowing down at them") {
    ge::app::App app = game();
    const ge::ecs::Entity thing = app.world().spawn();
    CHECK(app.world().insert(thing, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(thing, tag::Tag{7U}));
    tween2d::Track track;
    track.field = field_index(app, "transform2d.Position.x");
    track.onto = 7U;
    track.curve = true;
    track.keys = 3U;
    track.t0 = 0U;
    track.v0 = 0.0F;
    track.t1 = 10U;
    track.v1 = 100.0F;
    track.t2 = 20U;
    track.v2 = 200.0F;
    CHECK(app.world().insert(app.world().spawn(), track));
    std::vector<float> xs;
    for (int tick = 0; tick <= 20; ++tick) {
        app.run_frames(1);
        xs.push_back(x_of(app, thing));
    }
    CHECK(std::abs(xs[5] - 37.5F) < 0.01F);                       // starting slowly
    CHECK(std::abs(xs[10] - 100.0F) < 0.01F);                     // through the key...
    CHECK(std::abs((xs[11] - xs[10]) - (xs[10] - xs[9])) < 0.5F); // ... at full speed
    CHECK(std::abs(xs[15] - 162.5F) < 0.01F);
    CHECK(std::abs(xs[20] - 200.0F) < 0.01F); // and stopping on the last
}

TEST_CASE("tween2d: a Track with a clock plays at a number: stopped, sped or turned back with it") {
    ge::app::App app = game();
    tween2d::Track track;
    track.field = field_index(app, "transform2d.Position.x");
    track.clock = field_index(app, "transform2d.Position.y");
    track.smooth = false;
    track.loop = true;
    track.keys = 3U;
    track.t0 = 0U;
    track.v0 = 0.0F;
    track.t1 = 10U;
    track.v1 = 100.0F;
    track.t2 = 20U;
    track.v2 = 0.0F;
    const ge::ecs::Entity swing = app.world().spawn();
    CHECK(app.world().insert(swing, transform2d::Position{0.0F, 5.0F}));
    CHECK(app.world().insert(swing, track));
    app.run_frames(10); // the number stands still: so does the track
    CHECK(std::abs(x_of(app, swing) - 50.0F) < 0.01F);
    app.world().get<transform2d::Position>(swing)->y = 7.5F; // between two ticks
    app.run_frames(1);
    CHECK(std::abs(x_of(app, swing) - 75.0F) < 0.01F);
    app.world().get<transform2d::Position>(swing)->y = 45.0F; // round twice: 5 into the third
    app.run_frames(1);
    CHECK(std::abs(x_of(app, swing) - 50.0F) < 0.01F);
    app.world().get<transform2d::Position>(swing)->y = -5.0F; // back before its start: looped
    app.run_frames(1);
    CHECK(std::abs(x_of(app, swing) - 50.0F) < 0.01F);
    app.world().get<transform2d::Position>(swing)->y = 12.0F;
    app.run_frames(1);
    CHECK(std::abs(x_of(app, swing) - 80.0F) < 0.01F);
}

TEST_CASE("tween2d: a Track goes on with the keys of the Track its more names, as many as needed") {
    ge::app::App app = game();
    const ge::ecs::Entity thing = app.world().spawn();
    CHECK(app.world().insert(thing, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(thing, tag::Tag{7U}));
    // Nine keys, 10 ticks apart, x going up by 10 each: six here, three in the next Track.
    tween2d::Track first;
    first.field = field_index(app, "transform2d.Position.x");
    first.onto = 7U;
    first.smooth = false;
    first.keys = 6U;
    first.t1 = 10U;
    first.v1 = 10.0F;
    first.t2 = 20U;
    first.v2 = 20.0F;
    first.t3 = 30U;
    first.v3 = 30.0F;
    first.t4 = 40U;
    first.v4 = 40.0F;
    first.t5 = 50U;
    first.v5 = 50.0F;
    first.more = 8U;
    tween2d::Track rest; // only its keys are read
    rest.keys = 3U;
    rest.t0 = 60U;
    rest.v0 = 60.0F;
    rest.t1 = 70U;
    rest.v1 = 70.0F;
    rest.t2 = 80U;
    rest.v2 = 80.0F;
    const ge::ecs::Entity player = app.world().spawn();
    CHECK(app.world().insert(player, first));
    const ge::ecs::Entity after = app.world().spawn();
    CHECK(app.world().insert(after, rest));
    CHECK(app.world().insert(after, tag::Tag{8U}));
    app.run_frames(56);
    CHECK(std::abs(x_of(app, thing) - 55.0F) < 0.01F); // between the sixth key and the seventh
    app.run_frames(20);
    CHECK(std::abs(x_of(app, thing) - 75.0F) < 0.01F);
    CHECK(!app.world().get<tween2d::Track>(player)->done);
    app.run_frames(10);
    CHECK(std::abs(x_of(app, thing) - 80.0F) < 0.01F);
    CHECK(app.world().get<tween2d::Track>(player)->done);
}

TEST_CASE("tween2d: a Punch jolts a number on its action, and gives it back as it was") {
    ge::app::App app = game();
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{10.0F, 0.0F}));
    CHECK(app.world().insert(entity, transform2d::Velocity{6.0F, 0.0F})); // 0.1 a tick
    tween2d::Punch punch;
    punch.action = 0U;
    punch.field = field_index(app, "transform2d.Position.x");
    punch.amount = 8.0F;
    punch.ticks = 20U;
    punch.swings = 0.5F;
    CHECK(app.world().insert(entity, punch));
    app.world().resource<ge::app::ScriptedInput>()->add(2, "finished", 1.0F);
    app.run_frames(2);
    CHECK(std::abs(x_of(app, entity) - 10.2F) < 1e-3F);
    app.run_frames(6);
    CHECK(x_of(app, entity) > 13.0F);
    app.run_frames(22);
    CHECK(std::abs(x_of(app, entity) - 13.0F) < 1e-2F); // where its speed alone took it
    CHECK(app.world().get<tween2d::Punch>(entity)->added == 0.0F);
}

TEST_CASE("tween2d: a Punch finds its entity by its tag, and does nothing without it") {
    ge::app::App app = game();
    const ge::ecs::Entity named = app.world().spawn();
    CHECK(app.world().insert(named, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(named, tag::Tag{4U}));
    tween2d::Punch punch;
    punch.action = 0U;
    punch.onto = 4U;
    punch.field = field_index(app, "transform2d.Position.x");
    punch.elapsed = 0U; // under way
    CHECK(app.world().insert(app.world().spawn(), punch));
    punch.onto = 9U;
    const ge::ecs::Entity lost = app.world().spawn();
    CHECK(app.world().insert(lost, punch));
    app.run_frames(3);
    CHECK(x_of(app, named) > 0.1F);
    CHECK(app.world().get<tween2d::Punch>(lost)->added == 0.0F);
}
