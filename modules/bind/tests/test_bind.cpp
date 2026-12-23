#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/mod/bind/bind.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string>

namespace {

namespace bind = ge::mod::bind;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    tag::install(app);
    bind::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    return app;
}

std::uint32_t field_index(const ge::app::App& app, const std::string& name) {
    const auto* table = app.world().resource<ge::app::FieldTable>();
    const auto found = std::find_if(table->entries.begin(), table->entries.end(),
                                    [&name](const auto& entry) { return entry.name == name; });
    CHECK(found != table->entries.end());
    return static_cast<std::uint32_t>(found - table->entries.begin());
}

bool near(float a, float b) {
    return std::abs(a - b) < 0.01F;
}

} // namespace

TEST_CASE("bind: a number of one entity follows a number of another, through a curve") {
    ge::app::App app = game();
    const ge::ecs::Entity source = app.world().spawn();
    CHECK(app.world().insert(source, transform2d::Position{25.0F, 0.0F}));
    CHECK(app.world().insert(source, tag::Tag{1U}));
    const ge::ecs::Entity target = app.world().spawn();
    CHECK(app.world().insert(target, transform2d::Position{}));
    CHECK(app.world().insert(target, tag::Tag{2U}));
    // x 100 gives 0, x 0 gives 1, squared: the target's y grows late, from 10 to 30.
    const ge::ecs::Entity link = app.world().spawn();
    CHECK(app.world().insert(link, bind::Bind{field_index(app, "transform2d.Position.x"), 1U,
                                              field_index(app, "transform2d.Position.y"), 2U,
                                              100.0F, 0.0F, 10.0F, 30.0F, 2.0F}));
    app.run_frames(1);
    // 25 is three quarters of the way from 100 to 0: 0.75 squared is 0.5625, 10 + 20 × 0.5625.
    CHECK(near(app.world().get<transform2d::Position>(target)->y, 21.25F));
    app.world().get<transform2d::Position>(source)->x = 500.0F;
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Position>(target)->y, 10.0F));
}

TEST_CASE("bind: without tags it works on its own entity; a missing one writes nothing") {
    ge::app::App app = game();
    const ge::ecs::Entity self = app.world().spawn();
    CHECK(app.world().insert(self, transform2d::Position{0.5F, 7.0F}));
    bind::Bind same;
    same.source = field_index(app, "transform2d.Position.x");
    same.target = field_index(app, "transform2d.Velocity.x");
    same.out_high = 100.0F;
    CHECK(app.world().insert(self, same));
    app.run_frames(1);
    CHECK(!app.world().has<transform2d::Velocity>(self)); // no Velocity: nothing to write
    CHECK(app.world().insert(self, transform2d::Velocity{}));
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Velocity>(self)->x, 50.0F));
    bind::Bind lost = same;
    lost.from = 9U; // nobody answers to it
    CHECK(app.world().insert(self, lost));
    app.world().get<transform2d::Velocity>(self)->x = 3.0F;
    app.run_frames(1);
    CHECK(app.world().get<transform2d::Velocity>(self)->x == 3.0F);
}

TEST_CASE("bind: from_owner and onto_owner reach the entity it belongs to") {
    ge::app::App app = game();
    const ge::ecs::Entity owner = app.world().spawn();
    CHECK(app.world().insert(owner, transform2d::Position{0.25F, 0.0F}));
    CHECK(app.world().insert(owner, transform2d::Velocity{}));
    const ge::ecs::Entity part = app.world().spawn();
    CHECK(app.world().insert(part, transform2d::Position{}));
    CHECK(app.world().insert(part, transform2d::Owner{owner.to_link()}));
    bind::Bind shown;
    shown.source = field_index(app, "transform2d.Position.x");
    shown.target = field_index(app, "transform2d.Position.y");
    shown.out_high = 100.0F;
    shown.from_owner = true;
    CHECK(app.world().insert(part, shown));
    bind::Bind back; // the part's x written into its owner's speed
    back.source = field_index(app, "transform2d.Position.y");
    back.target = field_index(app, "transform2d.Velocity.x");
    back.high = 100.0F;
    back.out_high = 2.0F;
    back.onto_owner = true;
    const ge::ecs::Entity other = app.world().spawn();
    CHECK(app.world().insert(other, transform2d::Position{0.0F, 50.0F}));
    CHECK(app.world().insert(other, transform2d::Owner{owner.to_link()}));
    CHECK(app.world().insert(other, back));
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Position>(part)->y, 25.0F));
    CHECK(near(app.world().get<transform2d::Velocity>(owner)->x, 1.0F));
    app.world().despawn(owner); // gone: nothing written
    app.world().get<transform2d::Position>(part)->y = 3.0F;
    app.run_frames(1);
    CHECK(app.world().get<transform2d::Position>(part)->y == 3.0F);
}

TEST_CASE("bind: with absolute the source counts without its sign") {
    ge::app::App app = game();
    const ge::ecs::Entity walker = app.world().spawn();
    CHECK(app.world().insert(walker, transform2d::Position{-50.0F, 0.0F}));
    bind::Bind link{field_index(app, "transform2d.Position.x"),
                    0xFFFFFFFFU,
                    field_index(app, "transform2d.Position.y"),
                    0xFFFFFFFFU,
                    0.0F,
                    100.0F,
                    0.0F,
                    10.0F,
                    1.0F};
    link.absolute = true;
    CHECK(app.world().insert(walker, link));
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Position>(walker)->y, 5.0F));
}

TEST_CASE("bind: with copy, the number is written as it is, on any field") {
    ge::app::App app;
    transform2d::install(app);
    tag::install(app);
    bind::install(app);
    const auto source = app.world().spawn();
    CHECK(app.world().insert(source, transform2d::Position{123456.0F, -7.0F}));
    CHECK(app.world().insert(source, tag::Tag{1U}));
    bind::Bind copy;
    copy.source = field_index(app, "transform2d.Position.x");
    copy.from = 1U;
    copy.target = field_index(app, "transform2d.Position.y");
    copy.copy = true;
    const auto shown = app.world().spawn();
    CHECK(app.world().insert(shown, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(shown, copy));
    bind::Bind own; // the entity's own number, without its sign
    own.source = field_index(app, "transform2d.Position.y");
    own.target = field_index(app, "transform2d.Position.x");
    own.copy = true;
    own.absolute = true;
    CHECK(app.world().insert(source, own));
    app.run_frames(1);
    CHECK(app.world().get<transform2d::Position>(shown)->y == 123456.0F);
    CHECK(app.world().get<transform2d::Position>(source)->x == 7.0F);
}

TEST_CASE("bind: with a mask, the source counts as 1 when it has one of its bits") {
    ge::app::App app = game();
    const ge::ecs::Entity self = app.world().spawn();
    CHECK(app.world().insert(self, transform2d::Position{3.0F, 0.0F})); // bits 1 and 2
    CHECK(app.world().insert(self, transform2d::Velocity{}));
    bind::Bind flag;
    flag.source = field_index(app, "transform2d.Position.x");
    flag.target = field_index(app, "transform2d.Velocity.x");
    flag.out_high = 100.0F;
    flag.mask = 4U;
    CHECK(app.world().insert(self, flag));
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Velocity>(self)->x, 0.0F));
    app.world().get<transform2d::Position>(self)->x = 7.0F; // bit 4 too
    app.run_frames(1);
    CHECK(near(app.world().get<transform2d::Velocity>(self)->x, 100.0F));
}

TEST_CASE("bind: with a step, what is written is a whole number of steps") {
    ge::app::App app = game();
    const ge::ecs::Entity self = app.world().spawn();
    CHECK(app.world().insert(self, transform2d::Position{12.4F, 0.0F}));
    CHECK(app.world().insert(self, transform2d::Velocity{}));
    bind::Bind shown;
    shown.source = field_index(app, "transform2d.Position.x");
    shown.target = field_index(app, "transform2d.Velocity.x");
    shown.copy = true;
    shown.step = 1.0F;
    CHECK(app.world().insert(self, shown));
    bind::Bind scaled = shown;
    scaled.target = field_index(app, "transform2d.Velocity.y");
    scaled.copy = false;
    scaled.high = 100.0F;
    scaled.out_high = 1000.0F; // 124
    scaled.step = 50.0F;
    const ge::ecs::Entity other = app.world().spawn();
    CHECK(app.world().insert(other, transform2d::Position{12.4F, 0.0F}));
    CHECK(app.world().insert(other, transform2d::Velocity{}));
    CHECK(app.world().insert(other, scaled));
    app.run_frames(1);
    CHECK(app.world().get<transform2d::Velocity>(self)->x == 12.0F);
    CHECK(app.world().get<transform2d::Velocity>(other)->y == 100.0F);
}

TEST_CASE("bind: an entity is shown only while a number is between two others") {
    ge::app::App app = game();
    const ge::ecs::Entity stock = app.world().spawn();
    CHECK(app.world().insert(stock, transform2d::Position{0.0F, 0.0F}));
    CHECK(app.world().insert(stock, tag::Tag{1U}));
    const ge::ecs::Entity page = app.world().spawn();
    CHECK(app.world().insert(
        page, bind::ShownWhen{field_index(app, "transform2d.Position.x"), 1U, 2.0F, 3.0F}));
    const ge::ecs::Entity lost = app.world().spawn();
    CHECK(app.world().insert(lost, bind::ShownWhen{}));
    const auto shown = [&](float number) {
        app.world().get<transform2d::Position>(stock)->x = number;
        app.run_frames(1);
        return !app.world().has<transform2d::Hidden>(page);
    };
    CHECK(!shown(1.0F));
    CHECK(shown(2.0F));
    CHECK(shown(3.0F));
    CHECK(!shown(4.0F));
    CHECK(app.world().has<transform2d::Hidden>(lost)); // a number that is missing is 0
    auto* both = app.world().get<bind::ShownWhen>(page);
    both->also = field_index(app, "transform2d.Position.y");
    both->also_from = 1U;
    CHECK(!shown(2.0F));
    app.world().get<transform2d::Position>(stock)->y = 1.0F;
    CHECK(shown(2.0F));
    CHECK(!shown(4.0F));
}

TEST_CASE("bind: with a cycle, what is shown by night is shown every night") {
    ge::app::App app = game();
    const ge::ecs::Entity moon = app.world().spawn();
    CHECK(app.world().insert(moon, transform2d::Position{}));
    bind::ShownWhen night{field_index(app, "transform2d.Position.x")};
    night.min = 19.0F;
    night.max = 30.0F;
    night.cycle = 24.0F;
    CHECK(app.world().insert(moon, night));
    const auto shown = [&](float hour) {
        app.world().get<transform2d::Position>(moon)->x = hour;
        app.run_frames(1);
        return !app.world().has<transform2d::Hidden>(moon);
    };
    for (const float day : {0.0F, 24.0F, 240.0F}) {
        CHECK(shown(day + 2.0F));
        CHECK(!shown(day + 12.0F));
        CHECK(shown(day + 22.0F));
    }
}

TEST_CASE("bind: one that rests writes nothing while its entity is Disabled") {
    ge::app::App app = game();
    const ge::ecs::Entity self = app.world().spawn();
    CHECK(app.world().insert(self, transform2d::Position{5.0F, 0.0F}));
    CHECK(app.world().insert(self, transform2d::Velocity{}));
    CHECK(app.world().insert(self, transform2d::Disabled{}));
    bind::Bind led;
    led.source = field_index(app, "transform2d.Position.x");
    led.target = field_index(app, "transform2d.Velocity.x");
    led.copy = true;
    led.rests = true;
    CHECK(app.world().insert(self, led));
    app.run_frames(1);
    CHECK(app.world().get<transform2d::Velocity>(self)->x == 0.0F);
    app.world().get<bind::Bind>(self)->rests = false; // by default, it works all the same
    app.run_frames(1);
    CHECK(app.world().get<transform2d::Velocity>(self)->x == 5.0F);
}

TEST_CASE("bind: a target that holds stays at its end once it came there") {
    ge::app::App app = game();
    const ge::ecs::Entity self = app.world().spawn();
    CHECK(app.world().insert(self, transform2d::Position{1.0F, 0.0F}));
    bind::Bind count;
    count.source = field_index(app, "transform2d.Position.x");
    count.target = field_index(app, "transform2d.Position.y");
    count.high = 3.0F;
    count.out_high = 3.0F;
    count.step = 1.0F;
    count.holds = true;
    CHECK(app.world().insert(self, count));
    const auto shows = [&app, self](float source, float target) {
        app.world().get<transform2d::Position>(self)->x = source;
        app.run_frames(1);
        return near(app.world().get<transform2d::Position>(self)->y, target);
    };
    CHECK(shows(2.0F, 2.0F));
    CHECK(shows(1.0F, 1.0F)); // not there yet: it follows both ways
    CHECK(shows(5.0F, 3.0F));
    CHECK(shows(0.0F, 3.0F)); // it was reached
    app.world().get<transform2d::Position>(self)->y = 0.0F;
    CHECK(shows(1.0F, 1.0F));
}
