#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/strike3d/strike3d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <string_view>

namespace {

namespace collision3d = ge::mod::collision3d;
namespace strike3d = ge::mod::strike3d;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

constexpr std::uint32_t tool_tag = 0;
constexpr std::uint32_t purse_tag = 1;
constexpr std::uint32_t soft = 0;
constexpr std::uint32_t hard = 1;

/// Someone who strikes towards -Z, and something 2 in front of them.
struct Scene {
    ge::app::App app;
    ge::ecs::Entity arm;
    ge::ecs::Entity thing;
    std::map<std::string, int> heard;

    Scene() {
        tag::install(app);
        transform2d::install(app);
        transform3d::install(app);
        collision3d::install(app);
        strike3d::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::ActionNames{
            {"hit", "swung", "struck", "glanced", "missed", "worn", "falls", "down", "grown"}});
        arm = app.world().spawn();
        CHECK(app.world().insert(arm, transform3d::Position{0.0F, 1.0F, 0.0F}));
        strike3d::Swing swing;
        swing.action = 0;
        swing.delay = 0.1F;
        swing.rest = 0.3F;
        swing.beat = 0.05F;
        swing.swing_action = 1;
        swing.hit_action = 2;
        swing.glance_action = 3;
        swing.miss_action = 4;
        CHECK(app.world().insert(arm, swing));
        thing = app.world().spawn();
        CHECK(app.world().insert(thing, transform3d::Position{0.0F, 1.0F, -2.0F}));
        CHECK(app.world().insert(thing, collision3d::Box{1.0F, 1.0F, 1.0F}));
        CHECK(app.world().insert(thing, collision3d::Solid{}));
        strike3d::Sturdy sturdy;
        sturdy.material = soft;
        sturdy.strength = 3.0F;
        sturdy.hit_action = 5;
        sturdy.falling_action = 6;
        sturdy.broken_action = 7;
        sturdy.grown_action = 8;
        CHECK(app.world().insert(thing, sturdy));
    }

    [[nodiscard]] strike3d::Swing& swing() { return *app.world().get<strike3d::Swing>(arm); }
    [[nodiscard]] strike3d::Sturdy& sturdy() { return *app.world().get<strike3d::Sturdy>(thing); }

    void run(int ticks) {
        for (int i = 0; i < ticks; ++i) {
            app.run_frames(1);
            const auto* actions = app.world().resource<ge::app::Actions>();
            for (const char* name :
                 {"swung", "struck", "glanced", "missed", "worn", "falls", "down", "grown"}) {
                heard[name] += actions->pressed(name) ? 1 : 0;
            }
        }
    }

    /// Presses and lets go, then waits; `ticks` in all.
    void tap(int ticks) {
        app.world().resource<ge::app::Actions>()->raise("hit");
        run(ticks);
    }

    /// Something that belongs to `owner`.
    ge::ecs::Entity part(ge::ecs::Entity owner) {
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Owner{owner.to_link()}));
        return entity;
    }
};

std::uint32_t field_index(const ge::ecs::World& world, std::string_view name) {
    const auto& entries = world.resource<ge::app::FieldTable>()->entries;
    const auto found =
        std::ranges::find_if(entries, [name](const auto& entry) { return entry.name == name; });
    return static_cast<std::uint32_t>(found - entries.begin());
}

} // namespace

TEST_CASE("strike3d: a blow lands a moment after the press, on what is in front") {
    Scene scene;
    scene.tap(4);
    CHECK(scene.swing().busy);
    CHECK(scene.sturdy().taken == 0.0F);
    CHECK(scene.swing().swing < 0.0F);
    scene.run(6);
    CHECK(scene.sturdy().taken == 1.0F);
    CHECK(std::abs(scene.sturdy().share - (2.0F / 3.0F)) < 1e-4F);
    CHECK(std::abs(scene.swing().hit_z + 1.5F) < 1e-4F);
    CHECK(scene.swing().target == scene.thing.to_link());
    scene.run(30);
    CHECK(!scene.swing().busy);
    CHECK(scene.swing().swing == 0.0F);
    CHECK(scene.sturdy().taken == 1.0F);
    CHECK(scene.heard["swung"] == 1);
    CHECK(scene.heard["struck"] == 1);
    CHECK(scene.heard["worn"] == 1);
}

TEST_CASE("strike3d: nothing in reach is a miss, a wall in front a glance") {
    Scene scene;
    scene.app.world().get<transform3d::Position>(scene.thing)->z = -5.0F;
    scene.tap(30);
    CHECK(scene.heard["missed"] == 1);
    const ge::ecs::Entity wall = scene.app.world().spawn();
    CHECK(scene.app.world().insert(wall, transform3d::Position{0.0F, 1.0F, -1.0F}));
    CHECK(scene.app.world().insert(wall, collision3d::Box{2.0F, 2.0F, 0.2F}));
    scene.app.world().get<transform3d::Position>(scene.thing)->z = -2.0F;
    scene.tap(30);
    CHECK(scene.heard["glanced"] == 1);
    CHECK(scene.sturdy().taken == 0.0F);
}

TEST_CASE("strike3d: held, swings follow one another; in rhythm, they count for more") {
    Scene scene;
    scene.sturdy().strength = 100.0F;
    scene.app.world().resource<ge::app::LiveInput>()->set("hit", 1.0F);
    scene.run(58);
    scene.app.world().resource<ge::app::LiveInput>()->set("hit", 0.0F);
    scene.run(40);
    CHECK(scene.heard["swung"] == 4);
    CHECK(scene.sturdy().taken == 4.0F);
    CHECK(scene.swing().combo == 0U);

    // A press at the right moment (every 18 ticks, a little early or late).
    scene.sturdy().taken = 0.0F;
    scene.tap(17);
    CHECK(scene.swing().combo == 0U);
    scene.tap(19);
    CHECK(scene.swing().combo == 1U);
    scene.tap(18);
    CHECK(scene.swing().combo == 2U);
    // Late: the count starts again.
    scene.run(22);
    CHECK(scene.swing().combo == 0U);
    CHECK(std::abs(scene.sturdy().taken - 3.75F) < 1e-3F);
    // In the middle of a swing, a press does nothing.
    scene.tap(9);
    CHECK(scene.swing().combo == 0U);
    scene.tap(30);
    CHECK(scene.heard["swung"] == 8);
}

TEST_CASE("strike3d: the tool that suits counts, one that is put away does not") {
    Scene scene;
    scene.sturdy().tough = 1.0F;
    scene.sturdy().strength = 10.0F;
    scene.swing().tool = tool_tag;
    scene.tap(30);
    CHECK(scene.heard["glanced"] == 1);
    CHECK(scene.sturdy().taken == 0.0F);

    auto& world = scene.app.world();
    const ge::ecs::Entity axe = world.spawn();
    CHECK(world.insert(axe, tag::Tag{tool_tag}));
    CHECK(world.insert(axe, strike3d::Edge{0xFFFFFFFFU, 1.5F}));
    CHECK(world.insert(scene.part(axe), strike3d::Edge{soft, 4.0F}));
    CHECK(world.insert(scene.part(axe), strike3d::Edge{hard, 9.0F}));
    scene.tap(30);
    CHECK(scene.sturdy().taken == 4.0F);
    scene.sturdy().material = 2;
    scene.tap(30);
    CHECK(scene.sturdy().taken == 5.5F);
    CHECK(world.insert(axe, transform2d::Disabled{}));
    scene.tap(30);
    CHECK(scene.sturdy().taken == 5.5F);
    CHECK(scene.heard["glanced"] == 2);
}

TEST_CASE("strike3d: it comes down away from who struck, then grows back") {
    Scene scene;
    CHECK(scene.app.world().insert(scene.arm, transform3d::Rotation{90.0F, 0.0F, 0.0F}));
    *scene.app.world().get<transform3d::Position>(scene.thing) = {-2.0F, 1.0F, 0.0F};
    scene.sturdy().fall = 0.5F;
    scene.sturdy().regrow = 1.0F;
    scene.swing().power = 3.0F;
    scene.tap(20);
    CHECK(scene.sturdy().share == 0.0F);
    CHECK(!scene.sturdy().broken);
    CHECK(scene.sturdy().falling > 0.1F);
    CHECK(std::abs(scene.sturdy().away - 90.0F) < 1e-3F);
    CHECK(scene.heard["falls"] == 1);
    CHECK(scene.heard["down"] == 0);
    // What is falling takes no more blows, and is not too tough for them either.
    scene.tap(25);
    CHECK(scene.heard["glanced"] == 0);
    CHECK(scene.heard["missed"] == 1);
    CHECK(scene.heard["struck"] == 1);
    CHECK(scene.sturdy().broken);
    CHECK(scene.sturdy().falling == 1.0F);
    CHECK(scene.sturdy().breaks == 1U);
    scene.run(60);
    CHECK(scene.heard["down"] == 1);
    CHECK(scene.heard["grown"] == 1);
    CHECK(!scene.sturdy().broken);
    CHECK(scene.sturdy().share == 1.0F);
    CHECK(scene.sturdy().taken == 0.0F);
}

TEST_CASE("strike3d: it gives what it holds, by the blow and at the end") {
    Scene scene;
    auto& world = scene.app.world();
    const ge::ecs::Entity purse = world.spawn();
    CHECK(world.insert(purse, tag::Tag{purse_tag}));
    CHECK(world.insert(purse, transform3d::Position{}));
    strike3d::Yield chips;
    chips.source = purse_tag;
    chips.field = field_index(world, "transform3d.Position.x");
    chips.amount = 0.5F;
    chips.each_hit = true;
    CHECK(world.insert(scene.part(scene.thing), chips));
    strike3d::Yield logs = chips;
    logs.field = field_index(world, "transform3d.Position.y");
    logs.amount = 2.0F;
    logs.high = 4.0F;
    logs.each_hit = false;
    CHECK(world.insert(scene.thing, logs));
    scene.tap(30);
    scene.tap(30);
    CHECK(world.get<transform3d::Position>(purse)->x == 1.0F);
    CHECK(world.get<transform3d::Position>(purse)->y == 0.0F);
    scene.tap(30);
    const float given = world.get<transform3d::Position>(purse)->y;
    CHECK(world.get<transform3d::Position>(purse)->x == 1.5F);
    CHECK(given == 2.0F || given == 3.0F || given == 4.0F);
    CHECK(world.get<strike3d::Yield>(scene.thing)->given == given);
    // Broken, it gives nothing more.
    scene.tap(30);
    CHECK(world.get<transform3d::Position>(purse)->x == 1.5F);
    CHECK(world.get<transform3d::Position>(purse)->y == given);
}

TEST_CASE("strike3d: its parts are there as it wears, and struck for it") {
    Scene scene;
    auto& world = scene.app.world();
    CHECK(world.remove<collision3d::Box>(scene.thing));
    const auto add = [&](float over, float upto) {
        const ge::ecs::Entity entity = scene.part(scene.thing);
        CHECK(world.insert(entity, transform3d::Position{0.0F, 1.0F, -2.0F}));
        CHECK(world.insert(entity, collision3d::Box{1.0F, 1.0F, 1.0F}));
        CHECK(world.insert(entity, strike3d::Stage{over, upto}));
        return entity;
    };
    const ge::ecs::Entity whole = add(0.5F, 1.0F);
    const ge::ecs::Entity notched = add(0.0F, 0.5F);
    const ge::ecs::Entity stump = add(-1.0F, 0.0F);
    const auto there = [&](ge::ecs::Entity entity) {
        return !world.has<transform2d::Hidden>(entity) && !world.has<transform2d::Disabled>(entity);
    };
    scene.run(2);
    CHECK(there(whole) && !there(notched) && !there(stump));
    scene.tap(30);
    CHECK(there(whole) && !there(notched) && !there(stump));
    scene.tap(30);
    CHECK(!there(whole) && there(notched) && !there(stump));
    scene.sturdy().fall = 0.4F;
    scene.tap(20);
    CHECK(scene.sturdy().share == 0.0F);
    CHECK(there(notched) && !there(stump));
    scene.run(30);
    CHECK(!there(whole) && !there(notched) && there(stump));
}

TEST_CASE("strike3d: what is left of a thing that gave way is not too tough") {
    Scene scene;
    auto& world = scene.app.world();
    CHECK(world.insert(scene.thing, strike3d::Stage{0.0F, 1.0F}));
    const ge::ecs::Entity rest = scene.part(scene.thing);
    CHECK(world.insert(rest, transform3d::Position{0.0F, 1.0F, -2.0F}));
    CHECK(world.insert(rest, collision3d::Box{1.0F, 1.0F, 1.0F}));
    CHECK(world.insert(rest, strike3d::Stage{-1.0F, 0.0F}));
    for (int blow = 0; blow < 3; ++blow) {
        scene.tap(40);
    }
    scene.run(60);
    CHECK(scene.sturdy().broken);
    CHECK(world.has<transform2d::Disabled>(scene.thing));
    const auto glanced = scene.heard["glanced"];
    const auto missed = scene.heard["missed"];
    scene.tap(40);
    CHECK(scene.heard["glanced"] == glanced);
    CHECK(scene.heard["missed"] == missed + 1);
}

TEST_CASE("strike3d: what vanishes takes its parts with it") {
    Scene scene;
    auto& world = scene.app.world();
    const ge::ecs::Entity lid = scene.part(scene.thing);
    const ge::ecs::Entity hinge = scene.part(lid);
    scene.sturdy().vanish = true;
    scene.sturdy().strength = 1.0F;
    scene.tap(30);
    CHECK(!world.is_alive(scene.thing));
    CHECK(!world.is_alive(lid));
    CHECK(!world.is_alive(hinge));
    CHECK(world.is_alive(scene.arm));
}

TEST_CASE("strike3d: it can be asked for without a player, and a Disabled one stops") {
    Scene scene;
    scene.swing().action = 0xFFFFFFFFU;
    scene.swing().wanted = true;
    scene.run(30);
    CHECK(scene.sturdy().taken == 1.0F);
    CHECK(!scene.swing().wanted);
    scene.swing().wanted = true;
    scene.run(3);
    CHECK(scene.swing().busy);
    CHECK(scene.app.world().insert(scene.arm, transform2d::Disabled{}));
    scene.run(30);
    CHECK(!scene.swing().busy);
    CHECK(scene.sturdy().taken == 1.0F);
}

TEST_CASE("strike3d: a part trembles under a blow, then tips over away from it") {
    Scene scene;
    auto& world = scene.app.world();
    const ge::ecs::Entity top = scene.part(scene.thing);
    transform3d::Attach attached;
    attached.y = 2.0F;
    CHECK(world.insert(top, attached));
    CHECK(world.insert(top, transform3d::Position{}));
    CHECK(world.insert(top, strike3d::Topple{90.0F, 3.0F}));
    scene.sturdy().fall = 0.5F;
    scene.tap(10);
    CHECK(std::abs(world.get<transform3d::Attach>(top)->lean) > 0.1F);
    scene.run(20);
    CHECK(std::abs(world.get<transform3d::Attach>(top)->lean) < 1e-3F);
    scene.swing().power = 5.0F;
    scene.tap(60);
    CHECK(scene.sturdy().broken);
    CHECK(std::abs(world.get<transform3d::Attach>(top)->lean - 90.0F) < 1e-3F);
    const auto& at = *world.get<transform3d::Position>(top);
    CHECK(std::abs(at.z + 4.0F) < 1e-3F);
    CHECK(std::abs(at.y - 1.0F) < 1e-3F);
}

TEST_CASE("strike3d: a thing that is turned tips over away from the blow all the same") {
    // A quarter turn, any other, and one that lies on a slope.
    for (const auto& turned :
         {transform3d::Rotation{90.0F, 0.0F, 0.0F}, transform3d::Rotation{-140.0F, 0.0F, 0.0F},
          transform3d::Rotation{35.0F, 10.0F, 0.0F}}) {
        Scene scene;
        auto& world = scene.app.world();
        CHECK(world.insert(scene.thing, turned));
        // The top is held to the trunk, itself held to the thing: both fall the same way.
        const ge::ecs::Entity trunk = scene.part(scene.thing);
        const ge::ecs::Entity top = scene.part(trunk);
        for (const ge::ecs::Entity part : {trunk, top}) {
            transform3d::Attach attached;
            attached.y = 2.0F;
            CHECK(world.insert(part, attached));
            CHECK(world.insert(part, transform3d::Position{}));
        }
        CHECK(world.insert(trunk, strike3d::Topple{90.0F, 0.0F}));
        CHECK(world.insert(top, strike3d::Topple{10.0F, 0.0F}));
        scene.run(2);
        const transform3d::Position trunk_before = *world.get<transform3d::Position>(trunk);
        const transform3d::Position top_before = *world.get<transform3d::Position>(top);
        scene.swing().power = 5.0F;
        scene.sturdy().fall = 0.5F;
        scene.tap(60);
        CHECK(scene.sturdy().broken);
        // The blow goes towards -Z: both lie right along it from the foot, whichever side they
        // leant to on their slope.
        const auto& foot = *world.get<transform3d::Position>(scene.thing);
        const auto& trunk_at = *world.get<transform3d::Position>(trunk);
        const auto& top_at = *world.get<transform3d::Position>(top);
        CHECK(std::abs(trunk_at.x - foot.x) < 1e-3F);
        CHECK(trunk_at.z < trunk_before.z - 1.5F);
        CHECK(std::abs(top_at.x - foot.x) < 1e-3F);
        CHECK(top_at.z < top_before.z - 3.0F);
    }
}

TEST_CASE("strike3d: what never gives way takes work, as strong as the blow") {
    Scene scene;
    auto& world = scene.app.world();
    scene.sturdy().strength = 0.0F;
    CHECK(world.insert(scene.thing, collision3d::Sensor{}));
    strike3d::Yield work;
    work.field = field_index(world, "strike3d.Sturdy.since");
    work.each_hit = true;
    work.by_power = true;
    CHECK(world.insert(scene.part(scene.thing), work));
    scene.swing().power = 2.5F;
    scene.tap(30);
    scene.tap(30);
    CHECK(scene.sturdy().since == 5.0F);
    CHECK(scene.sturdy().share == 1.0F);
    CHECK(!scene.sturdy().broken);
}
