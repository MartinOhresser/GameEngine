#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/stats/stats.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string>

namespace {

namespace reserve = ge::mod::reserve;
namespace stats = ge::mod::stats;
namespace transform2d = ge::mod::transform2d;

using ge::ecs::Entity;

constexpr std::uint32_t up = 0;
constexpr std::uint32_t raised = 1;
constexpr std::uint32_t refused = 2;

constexpr std::uint32_t power = 0;
constexpr std::uint32_t haste = 1;

struct Scene {
    ge::app::App app;

    Scene() {
        transform2d::install(app);
        ge::mod::tag::install(app);
        reserve::install(app);
        stats::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::ActionNames{{"up", "raised", "refused"}});
    }

    template <typename... Components>
    Entity spawn(Components... components) {
        const Entity entity = app.world().spawn();
        CHECK((app.world().insert(entity, components) && ...));
        return entity;
    }

    /// Presses "up" for one tick, and lets the tick after it run.
    void press() {
        app.world().resource<ge::app::Actions>()->raise("up");
        app.run_frames(2);
    }

    [[nodiscard]] bool pressed(const char* action) const {
        return app.world().resource<ge::app::Actions>()->pressed(action);
    }

    std::uint32_t field(const std::string& name) {
        const auto& entries = app.world().resource<ge::app::FieldTable>()->entries;
        const auto found = std::find_if(entries.begin(), entries.end(),
                                        [&name](const auto& entry) { return entry.name == name; });
        CHECK(found != entries.end());
        return static_cast<std::uint32_t>(found - entries.begin());
    }

    float result(Entity entity) { return app.world().get<stats::Value>(entity)->result; }
};

stats::Level level_to(std::uint32_t max, std::uint32_t level = 0) {
    stats::Level made;
    made.max = max;
    made.level = level;
    made.action = up;
    made.raised = raised;
    made.refused = refused;
    return made;
}

stats::Modifier gives(std::uint32_t stat, float add, float share) {
    stats::Modifier made;
    made.stat = stat;
    made.add = add;
    made.share = share;
    return made;
}

stats::Value value_of(float base, std::uint32_t stat) {
    stats::Value made;
    made.base = base;
    made.stat = stat;
    return made;
}

bool near(float a, float b) {
    return std::abs(a - b) < 0.001F;
}

} // namespace

TEST_CASE("stats: a Level goes up on its action, up to its max") {
    Scene scene;
    const Entity sword = scene.spawn(level_to(2));
    scene.press();
    CHECK(scene.app.world().get<stats::Level>(sword)->level == 1U);
    CHECK(scene.pressed("raised"));
    scene.press();
    scene.press();
    CHECK(scene.app.world().get<stats::Level>(sword)->level == 2U);
    CHECK(scene.app.world().get<stats::Level>(sword)->full);
    CHECK(!scene.app.world().get<stats::Level>(sword)->ready);
}

TEST_CASE("stats: a Level with a cost is paid, dearer each time, or refused") {
    Scene scene;
    const Entity purse = scene.spawn(reserve::Reserve{0U, 25.0F, 1000.0F});
    stats::Level paid = level_to(5);
    paid.cost = 10.0F;
    paid.cost_add = 10.0F;
    const Entity skill = scene.spawn(paid);
    const auto& level = *scene.app.world().get<stats::Level>(skill);
    scene.press();
    CHECK(level.level == 1U);
    CHECK(near(scene.app.world().get<reserve::Reserve>(purse)->amount, 15.0F));
    CHECK(near(level.price, 20.0F));
    CHECK(!level.ready);
    scene.press();
    CHECK(level.level == 1U);
    CHECK(scene.pressed("refused"));
}

TEST_CASE("stats: with a gate, what belongs to a Level is off until it is above 0") {
    Scene scene;
    stats::Level gated = level_to(1);
    gated.gate = true;
    const Entity gun = scene.spawn(gated);
    const Entity part = scene.spawn(transform2d::Owner{gun.to_link()});
    scene.app.run_frames(1);
    CHECK(scene.app.world().has<transform2d::Disabled>(gun));
    CHECK(scene.app.world().has<transform2d::Disabled>(part));
    scene.press();
    CHECK(!scene.app.world().has<transform2d::Disabled>(gun));
    CHECK(!scene.app.world().has<transform2d::Disabled>(part));
}

TEST_CASE("stats: the shares of a characteristic add up, after what is added") {
    Scene scene;
    scene.spawn(gives(power, 2.0F, 0.5F));
    scene.spawn(gives(power, 0.0F, 0.25F));
    scene.spawn(gives(haste, 100.0F, 0.0F));
    scene.spawn(gives(power, 50.0F, 0.0F), transform2d::Disabled{});
    const Entity damage = scene.spawn(value_of(6.0F, power));
    scene.app.run_frames(1);
    CHECK(near(scene.result(damage), 14.0F)); // (6 + 2) × 1.75
}

TEST_CASE("stats: a Modifier counts as many times as its Level, or once with flat") {
    Scene scene;
    scene.spawn(gives(power, 1.0F, 0.0F), level_to(5, 3));
    scene.spawn(gives(power, 10.0F, 0.0F), level_to(5, 0));
    stats::Modifier flat = gives(power, 100.0F, 0.0F);
    flat.flat = true;
    const Entity skill = scene.spawn(level_to(5, 4));
    scene.spawn(flat, transform2d::Owner{skill.to_link()});
    const Entity damage = scene.spawn(value_of(0.0F, power));
    scene.app.run_frames(1);
    CHECK(near(scene.result(damage), 103.0F));
}

TEST_CASE("stats: a Value grows with its Level, is written, rounded and kept within bounds") {
    Scene scene;
    const Entity gun = scene.spawn(level_to(9, 4), transform2d::Scale{});
    stats::Value size = value_of(1.0F, 0xFFFFFFFFU);
    size.per_level = 0.5F;
    size.whole = true;
    size.on_owner = true;
    size.field = scene.field("transform2d.Scale.factor");
    const Entity part = scene.spawn(size, transform2d::Owner{gun.to_link()});
    scene.app.run_frames(1);
    CHECK(near(scene.result(part), 2.0F)); // 1 + 3 halves, rounded down
    CHECK(near(scene.app.world().get<transform2d::Scale>(gun)->factor, 2.0F));
    scene.app.world().get<stats::Value>(part)->high = 1.5F;
    scene.app.run_frames(1);
    CHECK(near(scene.app.world().get<transform2d::Scale>(gun)->factor, 1.5F));
}

TEST_CASE("stats: an inverse Value is divided: a delay that haste shortens") {
    Scene scene;
    scene.spawn(gives(haste, 0.0F, 1.0F));
    stats::Value delay = value_of(60.0F, haste);
    delay.inverse = true;
    const Entity wait = scene.spawn(delay);
    scene.app.run_frames(1);
    CHECK(near(scene.result(wait), 30.0F));
    scene.spawn(gives(haste, 0.0F, -5.0F)); // no haste left at all
    scene.app.world().get<stats::Value>(wait)->high = 99.0F;
    scene.app.run_frames(1);
    CHECK(near(scene.result(wait), 99.0F));
}

TEST_CASE("stats: an own Modifier serves the Values of its owner only") {
    Scene scene;
    const Entity first = scene.spawn(transform2d::Position{});
    const Entity second = scene.spawn(transform2d::Position{});
    stats::Modifier ring = gives(power, 5.0F, 0.0F);
    ring.own = true;
    scene.spawn(ring, transform2d::Owner{first.to_link()});
    const Entity mine = scene.spawn(value_of(1.0F, power), transform2d::Owner{first.to_link()});
    const Entity theirs = scene.spawn(value_of(1.0F, power), transform2d::Owner{second.to_link()});
    scene.app.run_frames(1);
    CHECK(near(scene.result(mine), 6.0F));
    CHECK(near(scene.result(theirs), 1.0F));
}

TEST_CASE("stats: times multiplies the whole, once more for each level") {
    Scene scene;
    const Entity skill = scene.spawn(level_to(9, 3));
    stats::Modifier tripled = gives(power, 0.0F, 1.0F);
    tripled.times = 3.0F;
    scene.spawn(tripled, transform2d::Owner{skill.to_link()});
    const Entity worth = scene.spawn(value_of(2.0F, power));
    scene.app.run_frames(1);
    CHECK(near(scene.result(worth), 216.0F)); // 2 x (1 + 3) x 27
}
