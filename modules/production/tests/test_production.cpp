#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/mod/production/production.gen.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string>

namespace {

namespace production = ge::mod::production;
namespace reserve = ge::mod::reserve;
namespace transform2d = ge::mod::transform2d;

constexpr std::uint32_t ore = 0U;
constexpr std::uint32_t coal = 1U;
constexpr std::uint32_t iron = 2U;
constexpr std::uint32_t smelt = 0U;
constexpr std::uint32_t catch_recipe = 1U;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    ge::mod::tag::install(app);
    reserve::install(app);
    production::install(app);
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

/// A stock of kind owned by owner (none: the game's).
ge::ecs::Entity stock(ge::app::App& app, std::uint32_t kind, float amount, float max,
                      ge::ecs::Entity owner = ge::ecs::Entity{}) {
    const auto entity = app.world().spawn();
    reserve::Reserve made;
    made.kind = kind;
    made.amount = amount;
    made.max = max;
    CHECK(app.world().insert(entity, made));
    if (!owner.is_null()) {
        CHECK(app.world().insert(entity, transform2d::Owner{owner.to_link()}));
    }
    return entity;
}

void recipe(ge::app::App& app, std::uint32_t name, float work) {
    const auto entity = app.world().spawn();
    CHECK(app.world().insert(entity, production::Recipe{name, work}));
}

void ingredient(ge::app::App& app, std::uint32_t name, std::uint32_t kind, float amount,
                bool makes) {
    const auto entity = app.world().spawn();
    CHECK(app.world().insert(entity, production::Ingredient{name, kind, amount, makes}));
}

/// Two ore and one coal make one iron, for 2 units of work.
void smelting(ge::app::App& app) {
    recipe(app, smelt, 2.0F);
    ingredient(app, smelt, ore, 2.0F, false);
    ingredient(app, smelt, coal, 1.0F, false);
    ingredient(app, smelt, iron, 1.0F, true);
}

float amount(ge::app::App& app, ge::ecs::Entity entity) {
    return app.world().get<reserve::Reserve>(entity)->amount;
}

const production::Producer& producer_of(ge::app::App& app, ge::ecs::Entity entity) {
    return *app.world().get<production::Producer>(entity);
}

} // namespace

TEST_CASE("production: a producer makes batches at its effort, from its own stocks") {
    ge::app::App app = game();
    smelting(app);
    const auto furnace = app.world().spawn();
    production::Producer made;
    made.recipe = smelt;
    made.per_unit = 2.0F; // no drive: an effort of 2, a batch a second
    CHECK(app.world().insert(furnace, made));
    const auto ores = stock(app, ore, 5.0F, 100.0F, furnace);
    const auto coals = stock(app, coal, 5.0F, 100.0F, furnace);
    const auto irons = stock(app, iron, 0.0F, 100.0F, furnace);
    const auto elsewhere = stock(app, iron, 0.0F, 100.0F); // the game's: not this furnace's
    app.run_frames(50);
    CHECK(producer_of(app, furnace).made == 0U);
    app.run_frames(20);
    CHECK(producer_of(app, furnace).made == 1U);
    CHECK(amount(app, ores) == 3.0F);
    CHECK(amount(app, coals) == 4.0F);
    CHECK(amount(app, irons) == 1.0F);
    CHECK(amount(app, elsewhere) == 0.0F);
    app.run_frames(240); // one more batch, then the ore runs short
    CHECK(producer_of(app, furnace).made == 2U);
    CHECK(amount(app, ores) == 1.0F);
    CHECK(amount(app, coals) == 3.0F);
    CHECK(producer_of(app, furnace).blocked == 2U);
}

TEST_CASE("production: the effort comes from a field; none or a Disabled producer stops it") {
    ge::app::App app = game();
    recipe(app, catch_recipe, 1.0F);
    ingredient(app, catch_recipe, iron, 1.0F, true); // a harvest: no input
    const auto hut = app.world().spawn();
    production::Producer made;
    made.recipe = catch_recipe;
    made.drive = field_index(app, "transform2d.Velocity.x");
    CHECK(app.world().insert(hut, made));
    CHECK(app.world().insert(hut, transform2d::Velocity{0.0F, 0.0F}));
    const auto catches = stock(app, iron, 0.0F, 100.0F, hut);
    app.run_frames(10);
    CHECK(producer_of(app, hut).blocked == 1U);
    app.world().get<transform2d::Velocity>(hut)->x = 3.0F; // three at work: a batch in 20 ticks
    app.run_frames(70);
    CHECK(std::abs(producer_of(app, hut).effort - 3.0F) < 0.001F);
    CHECK(amount(app, catches) == 3.0F);
    CHECK(app.world().insert(hut, transform2d::Disabled{}));
    app.run_frames(60);
    CHECK(amount(app, catches) == 3.0F);
    CHECK(producer_of(app, hut).blocked == 1U);
}

TEST_CASE("production: a full output or a quota stops it; an unknown recipe says so") {
    ge::app::App app = game();
    recipe(app, catch_recipe, 1.0F);
    ingredient(app, catch_recipe, iron, 2.0F, true);
    const auto hut = app.world().spawn();
    production::Producer made;
    made.recipe = catch_recipe;
    made.per_unit = 60.0F; // a batch a tick
    made.limit = 4.0F;
    CHECK(app.world().insert(hut, made));
    const auto catches = stock(app, iron, 0.0F, 5.0F, hut);
    app.run_frames(10);
    CHECK(amount(app, catches) == 4.0F); // held at the quota
    CHECK(producer_of(app, hut).blocked == 3U);
    app.world().get<production::Producer>(hut)->limit = 0.0F;
    app.run_frames(10);
    CHECK(amount(app, catches) == 4.0F); // 2 more would not fit in 5
    CHECK(producer_of(app, hut).blocked == 3U);

    const auto lost = app.world().spawn();
    production::Producer nowhere;
    nowhere.recipe = 9U;
    CHECK(app.world().insert(lost, nowhere));
    app.run_frames(1);
    CHECK(producer_of(app, lost).blocked == 4U);
}
