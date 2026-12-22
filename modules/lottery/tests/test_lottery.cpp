#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/lottery/lottery.gen.hpp"
#include "ge/mod/rules/rules.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <string>

namespace {

namespace lottery = ge::mod::lottery;
namespace rules = ge::mod::rules;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;

constexpr std::uint32_t clock_tag = 1;
constexpr std::uint32_t purse_tag = 2;

/// A Draw on "start", taken on "take", and two numbers of the game: a clock and a purse.
struct Scene {
    ge::app::App app;
    ge::ecs::Entity hand;
    ge::ecs::Entity clock;
    ge::ecs::Entity purse;

    Scene() {
        transform2d::install(app);
        tag::install(app);
        rules::install(app);
        lottery::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(
            ge::app::ActionNames{{"start", "take", "drawn", "nothing", "won"}});
        hand = app.world().spawn();
        lottery::Draw draw;
        draw.start = 0;
        draw.take = 1;
        draw.drawn_action = 2;
        draw.nothing_action = 3;
        CHECK(app.world().insert(hand, draw));
        clock = number(clock_tag);
        purse = number(purse_tag);
    }

    ge::ecs::Entity number(std::uint32_t name) {
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, tag::Tag{name}));
        CHECK(app.world().insert(entity, rules::Number{0.0}));
        return entity;
    }

    [[nodiscard]] double& value(ge::ecs::Entity entity) {
        return app.world().get<rules::Number>(entity)->value;
    }

    [[nodiscard]] std::uint32_t field(const std::string& name) const {
        const auto* table = app.world().resource<ge::app::FieldTable>();
        const auto found = std::ranges::find_if(
            table->entries, [&name](const auto& entry) { return entry.name == name; });
        CHECK(found != table->entries.end());
        return static_cast<std::uint32_t>(found - table->entries.begin());
    }

    ge::ecs::Entity lot(float weight, float low = 1.0F, float high = 1.0F) {
        const ge::ecs::Entity entity = app.world().spawn();
        lottery::Lot item;
        item.weight = weight;
        item.low = low;
        item.high = high;
        CHECK(app.world().insert(entity, item));
        return entity;
    }

    [[nodiscard]] lottery::Lot& of(ge::ecs::Entity lot) {
        return *app.world().get<lottery::Lot>(lot);
    }

    /// A condition on the clock.
    [[nodiscard]] lottery::Need at_hours(float min, float max) const {
        lottery::Need need;
        need.field = field("rules.Number.value");
        need.source = clock_tag;
        need.min = min;
        need.max = max;
        return need;
    }

    /// Puts a condition on an entity that belongs to `lot`.
    void also(ge::ecs::Entity lot, const lottery::Need& need) {
        const ge::ecs::Entity part = app.world().spawn();
        CHECK(app.world().insert(part, transform2d::Owner{lot.to_link()}));
        CHECK(app.world().insert(part, need));
    }

    [[nodiscard]] lottery::Draw& draw() { return *app.world().get<lottery::Draw>(hand); }

    /// Presses an action for one tick (after one without it: it has to go down again).
    void tap(const char* action) {
        app.run_frames(1);
        app.world().resource<ge::app::Actions>()->raise(action);
        app.run_frames(1);
    }

    [[nodiscard]] bool said(const char* action) {
        app.run_frames(1); // an action raised in a tick is pressed on the next
        return app.world().resource<ge::app::Actions>()->pressed(action);
    }

    ge::ecs::Entity drawn() {
        tap("start");
        return ge::ecs::Entity::from_link(draw().drawn);
    }

    /// How often `lot` comes out of `times` draws.
    int count(ge::ecs::Entity lot, int times) {
        int found = 0;
        for (int i = 0; i < times; ++i) {
            found += drawn() == lot ? 1 : 0;
        }
        return found;
    }

    /// The mean share of 400 draws, each checked against the bounds 2 and 10.
    float mean_share() {
        float sum = 0.0F;
        bool within = true;
        for (int i = 0; i < 400; ++i) {
            static_cast<void>(drawn());
            const lottery::Draw& now = draw();
            within = within && now.amount >= 2.0F && now.amount <= 10.0F &&
                     std::abs(now.amount - (2.0F + (8.0F * now.share))) < 1e-3F;
            sum += now.share;
        }
        CHECK(within);
        return sum / 400.0F;
    }
};

} // namespace

TEST_CASE("lottery: things come as often as their weight against the others and nothing") {
    Scene scene;
    const auto common = scene.lot(6.0F);
    const auto rare = scene.lot(2.0F);
    static_cast<void>(scene.lot(0.0F));
    scene.draw().nothing = 2.0F;
    int commons = 0;
    int rares = 0;
    int nothings = 0;
    for (int i = 0; i < 1000; ++i) {
        const auto entity = scene.drawn();
        commons += entity == common ? 1 : 0;
        rares += entity == rare ? 1 : 0;
        nothings += entity.is_null() ? 1 : 0;
    }
    CHECK(commons + rares + nothings == 1000);
    CHECK(std::abs(commons - 600) < 60);
    CHECK(std::abs(rares - 200) < 50);
    CHECK(std::abs(nothings - 200) < 50);
    CHECK(scene.draw().draws == 1000U);
}

TEST_CASE("lottery: with no Lot that can be drawn, nothing is, and it is said") {
    Scene scene;
    const auto only = scene.lot(1.0F);
    CHECK(scene.app.world().insert(only, transform2d::Disabled{}));
    CHECK(scene.drawn().is_null());
    CHECK(scene.said("nothing"));
    CHECK(scene.app.world().remove<transform2d::Disabled>(only));
    CHECK(scene.drawn() == only);
    CHECK(scene.said("drawn"));
}

TEST_CASE("lottery: a Need opens a Lot at its hours, also round midnight, or makes it rare") {
    Scene scene;
    const auto night = scene.lot(1.0F);
    CHECK(scene.app.world().insert(night, scene.at_hours(20.0F, 5.0F)));
    scene.value(scene.clock) = 12.0;
    CHECK(scene.count(night, 20) == 0);
    scene.value(scene.clock) = 23.0;
    CHECK(scene.count(night, 20) == 20);
    scene.value(scene.clock) = 3.0;
    CHECK(scene.count(night, 20) == 20);
    scene.value(scene.clock) = 12.0;
    scene.app.world().get<lottery::Need>(night)->outside = 0.25F;
    const auto other = scene.lot(1.0F);
    CHECK(std::abs(scene.count(other, 500) - 400) < 50);
}

TEST_CASE("lottery: every Need of a Lot counts, on it and on what it owns") {
    Scene scene;
    const auto lot = scene.lot(1.0F);
    CHECK(scene.app.world().insert(lot, scene.at_hours(6.0F, 12.0F)));
    lottery::Need rich = scene.at_hours(5.0F, 1000.0F);
    rich.source = purse_tag;
    scene.also(lot, rich);
    scene.value(scene.clock) = 8.0;
    CHECK(scene.drawn().is_null());
    scene.value(scene.purse) = 7.0;
    CHECK(scene.drawn() == lot);
}

TEST_CASE("lottery: alternatives, one is enough; a missing number does not hold") {
    Scene scene;
    const auto lot = scene.lot(1.0F);
    lottery::Need morning = scene.at_hours(6.0F, 9.0F);
    morning.either = true;
    lottery::Need evening = scene.at_hours(18.0F, 21.0F);
    evening.either = true;
    scene.also(lot, morning);
    scene.also(lot, evening);
    scene.value(scene.clock) = 7.0;
    CHECK(scene.drawn() == lot);
    scene.value(scene.clock) = 19.0;
    CHECK(scene.drawn() == lot);
    scene.value(scene.clock) = 12.0;
    CHECK(scene.drawn().is_null());
    scene.value(scene.clock) = 7.0;
    lottery::Need lost = scene.at_hours(0.0F, 24.0F);
    lost.source = 77;
    scene.also(lot, lost);
    CHECK(scene.drawn().is_null());
}

TEST_CASE("lottery: the number drawn is within bounds, skewed to the small, luck to the big") {
    Scene scene;
    const auto lot = scene.lot(1.0F, 2.0F, 10.0F);
    CHECK(std::abs(scene.mean_share() - 0.5F) < 0.06F);
    scene.of(lot).skew = 3.0F;
    CHECK(std::abs(scene.mean_share() - 0.25F) < 0.06F);
    scene.draw().luck = 3.0F; // the best of 4 tries, cubed: 4 / 7
    CHECK(std::abs(scene.mean_share() - 0.57F) < 0.06F);
}

TEST_CASE("lottery: a Lot taken is counted once, keeps its best, gives its number, runs out") {
    Scene scene;
    const auto lot = scene.lot(1.0F, 3.0F, 9.0F);
    scene.of(lot).left = 2;
    scene.of(lot).action = 4;
    scene.of(lot).field = scene.field("rules.Number.value");
    scene.of(lot).source = purse_tag;
    static_cast<void>(scene.drawn());
    const auto first = static_cast<double>(scene.draw().amount);
    scene.tap("take");
    CHECK(scene.said("won"));
    scene.tap("take"); // already taken
    CHECK(scene.of(lot).taken == 1U);
    CHECK(scene.of(lot).best == scene.draw().amount);
    CHECK(std::abs(scene.value(scene.purse) - first) < 1e-3);
    scene.of(lot).give = 100.0F;
    static_cast<void>(scene.drawn());
    scene.tap("take");
    CHECK(std::abs(scene.value(scene.purse) - first - 100.0) < 1e-3);
    CHECK(scene.draw().taken == 2U);
    CHECK(scene.drawn().is_null()); // none left
}

TEST_CASE("lottery: a Lot destroyed after it was drawn is not taken, a Disabled Draw rests") {
    Scene scene;
    const auto lot = scene.lot(1.0F);
    static_cast<void>(scene.drawn());
    CHECK(scene.app.world().despawn(lot));
    scene.tap("take");
    CHECK(scene.draw().taken == 0U);
    CHECK(scene.app.world().insert(scene.hand, transform2d::Disabled{}));
    static_cast<void>(scene.drawn());
    CHECK(scene.draw().draws == 1U);
}

TEST_CASE("lottery: what was taken is revealed for a while, what is only drawn if asked") {
    Scene scene;
    const auto lot = scene.lot(1.0F, 2.0F, 4.0F);
    CHECK(scene.app.world().insert(scene.hand, tag::Tag{9}));
    const auto name = scene.app.world().spawn();
    CHECK(scene.app.world().insert(name, transform2d::Owner{lot.to_link()}));
    CHECK(scene.app.world().insert(name, lottery::Reveal{9, 0.5F, false}));
    CHECK(scene.app.world().insert(lot, lottery::Reveal{9, 0.0F, true}));
    const auto lost = scene.app.world().spawn(); // it speaks of no Lot
    CHECK(scene.app.world().insert(lost, lottery::Reveal{9, 0.0F, false}));
    const auto shown = [&scene](ge::ecs::Entity entity) {
        return !scene.app.world().has<transform2d::Hidden>(entity);
    };
    scene.app.run_frames(1);
    CHECK(!shown(name));
    CHECK(!shown(lot));
    static_cast<void>(scene.drawn());
    CHECK(!shown(name));
    CHECK(shown(lot));
    scene.tap("take");
    CHECK(shown(name));
    CHECK(!shown(lot));
    CHECK(!shown(lost));
    CHECK(scene.draw().last == lot.to_link());
    CHECK(scene.draw().last_amount == scene.draw().amount);
    scene.app.run_frames(40);
    CHECK(!shown(name));
}
