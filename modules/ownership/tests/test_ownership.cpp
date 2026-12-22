#include "ge/app/app.hpp"
#include "ge/mod/ownership/ownership.gen.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>

namespace {

namespace ownership = ge::mod::ownership;
namespace reserve = ge::mod::reserve;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;

constexpr std::uint32_t player = 0U;
constexpr std::uint32_t rival = 1U;
constexpr std::uint32_t gold = 0U;
constexpr std::uint32_t fish = 1U;
constexpr std::uint32_t produce = 0U;
constexpr std::uint32_t prestige = 1U;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    tag::install(app);
    reserve::install(app);
    ownership::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    return app;
}

ge::ecs::Entity stock(ge::app::App& app, std::uint32_t kind, float amount,
                      ge::ecs::Entity owner = ge::ecs::Entity{}) {
    const auto entity = app.world().spawn();
    reserve::Reserve made;
    made.kind = kind;
    made.amount = amount;
    made.max = 1000.0F;
    CHECK(app.world().insert(entity, made));
    if (!owner.is_null()) {
        CHECK(app.world().insert(entity, transform2d::Owner{owner.to_link()}));
    }
    return entity;
}

void asset(ge::app::App& app, std::uint32_t owner, std::uint32_t category, float base,
           float factor) {
    const auto entity = app.world().spawn();
    CHECK(app.world().insert(entity, ownership::Asset{owner, category, base, factor, 0.0F}));
}

ge::ecs::Entity estate(ge::app::App& app, std::uint32_t name, std::uint32_t cash_kind,
                       double extra) {
    const auto entity = app.world().spawn();
    CHECK(app.world().insert(entity, tag::Tag{name}));
    ownership::Estate made;
    made.cash_kind = cash_kind;
    made.extra = extra;
    CHECK(app.world().insert(entity, made));
    return entity;
}

bool near(double a, double b) {
    return std::abs(a - b) < 0.001;
}

} // namespace

TEST_CASE("ownership: an estate adds its cash, goods and stocks, and the tallies split them") {
    ge::app::App app = game();
    const auto me = estate(app, player, gold, 0.0);
    stock(app, gold, 100.0F, me);
    asset(app, player, produce, 50.0F, 2.0F);  // 100
    asset(app, player, prestige, 30.0F, 1.0F); // 30
    asset(app, rival, prestige, 999.0F, 1.0F); // not mine
    const auto fish_stock = stock(app, fish, 10.0F);
    CHECK(app.world().insert(fish_stock, ownership::Stockpile{player, produce, 0.0F}));
    const auto price = app.world().spawn();
    CHECK(app.world().insert(price, ownership::Price{fish, 3.0F}));
    const auto by_produce = app.world().spawn();
    CHECK(app.world().insert(by_produce, ownership::Tally{player, produce, 0.0, 0.0F}));
    const auto by_prestige = app.world().spawn();
    CHECK(app.world().insert(by_prestige, ownership::Tally{player, prestige, 0.0, 0.0F}));
    app.run_frames(1);
    const auto& mine = *app.world().get<ownership::Estate>(me);
    CHECK(near(mine.cash, 100.0));
    CHECK(near(mine.goods, 130.0));
    CHECK(near(mine.stocks, 30.0));
    CHECK(near(mine.total, 260.0));
    CHECK(
        near(static_cast<double>(app.world().get<ownership::Stockpile>(fish_stock)->value), 30.0));
    CHECK(near(app.world().get<ownership::Tally>(by_produce)->total, 130.0));
    CHECK(near(static_cast<double>(app.world().get<ownership::Tally>(by_produce)->share),
               130.0 / 160.0));
    CHECK(near(app.world().get<ownership::Tally>(by_prestige)->total, 30.0));
}

TEST_CASE("ownership: estates are ranked by total; one without cash kind or tag has none") {
    ge::app::App app = game();
    const auto me = estate(app, player, 4294967295U, 0.0);
    asset(app, player, produce, 10.0F, 1.0F);
    const auto them = estate(app, rival, 4294967295U, 500.0);
    const auto nobody = app.world().spawn();
    CHECK(app.world().insert(nobody, ownership::Estate{}));
    const auto loose = app.world().spawn(); // a stockpile of a kind without a price
    CHECK(app.world().insert(loose, reserve::Reserve{gold, 5.0F, 10.0F}));
    CHECK(app.world().insert(loose, ownership::Stockpile{player, produce, 0.0F}));
    app.run_frames(1);
    CHECK(app.world().get<ownership::Estate>(them)->place == 1U);
    CHECK(app.world().get<ownership::Estate>(me)->place == 2U);
    CHECK(near(app.world().get<ownership::Estate>(me)->total, 10.0));
    CHECK(near(app.world().get<ownership::Estate>(me)->cash, 0.0));
    CHECK(app.world().get<ownership::Estate>(nobody)->place == 3U);
    CHECK(near(app.world().get<ownership::Estate>(nobody)->total, 0.0));
}

TEST_CASE("ownership: a Disabled asset is worth nothing until it is enabled") {
    ge::app::App app = game();
    const auto me = estate(app, player, 4294967295U, 0.0);
    asset(app, player, produce, 10.0F, 1.0F);
    const auto site = app.world().spawn();
    CHECK(app.world().insert(site, ownership::Asset{player, prestige, 40.0F, 1.0F, 0.0F}));
    CHECK(app.world().insert(site, ge::mod::transform2d::Disabled{}));
    app.run_frames(1);
    CHECK(near(app.world().get<ownership::Estate>(me)->total, 10.0));
    CHECK(near(static_cast<double>(app.world().get<ownership::Asset>(site)->value), 0.0));
    CHECK(app.world().remove<ge::mod::transform2d::Disabled>(site));
    app.run_frames(1);
    CHECK(near(app.world().get<ownership::Estate>(me)->total, 50.0));
}
