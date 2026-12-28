#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/pickup/pickup.gen.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>

namespace {

using ge::ecs::Entity;
namespace pickup = ge::mod::pickup;
namespace reserve = ge::mod::reserve;
namespace transform2d = ge::mod::transform2d;

/// A stock of a kind, as large as needed: the score of these tests.
Entity spawn_stock(ge::app::App& app, std::uint32_t kind) {
    const Entity entity = app.world().spawn();
    reserve::Reserve stock;
    stock.kind = kind;
    stock.amount = 0.0F;
    stock.max = 1000.0F;
    CHECK(app.world().insert(entity, stock));
    return entity;
}

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    ge::mod::tag::install(app);
    reserve::install(app);
    pickup::install(app);
    CHECK(app.module_problems().empty());
    static_cast<void>(spawn_stock(app, 0));
    return app;
}

Entity spawn_collector(ge::app::App& app, float x, float y, float radius) {
    const Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{x, y}));
    CHECK(app.world().insert(entity, pickup::Collector{radius, 0U}));
    return entity;
}

Entity spawn_pickup(ge::app::App& app, float x, float y, int value, std::uint32_t kind = 0) {
    const Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{x, y}));
    CHECK(app.world().insert(entity, pickup::Pickup{kind, static_cast<float>(value), 8.0F, 0.0F}));
    return entity;
}

/// What the Reserve of a kind holds.
int stock(ge::app::App& app, std::uint32_t kind = 0) {
    int found = -1;
    app.world().each<const reserve::Reserve>([&found, kind](Entity, const reserve::Reserve& held) {
        if (found < 0 && held.kind == kind) {
            found = static_cast<int>(held.amount);
        }
    });
    return found;
}

unsigned count(const ge::app::App& app, Entity collector) {
    return app.world().get<pickup::Collector>(collector)->count;
}

} // namespace

TEST_CASE("pickup: touching a pickup takes its value and removes it") {
    auto app = game();
    const Entity ship = spawn_collector(app, 100.0F, 100.0F, 16.0F);
    const Entity coin = spawn_pickup(app, 110.0F, 100.0F, 5);
    app.run_frames(1);
    CHECK(stock(app) == 5);
    CHECK(count(app, ship) == 1U);
    CHECK(!app.world().is_alive(coin));
    app.run_frames(5);
    CHECK(stock(app) == 5); // a pickup is only taken once
    CHECK(count(app, ship) == 1U);
}

TEST_CASE("pickup: the reach is the sum of both radii, edges included") {
    auto app = game();
    const Entity ship = spawn_collector(app, 0.0F, 0.0F, 16.0F);
    const Entity just_in = spawn_pickup(app, 24.0F, 0.0F, 1);  // 16 + 8
    const Entity just_out = spawn_pickup(app, 0.0F, 24.5F, 1); // a little too far
    app.run_frames(1);
    CHECK(stock(app) == 1);
    CHECK(count(app, ship) == 1U);
    CHECK(!app.world().is_alive(just_in));
    CHECK(app.world().is_alive(just_out));
}

TEST_CASE("pickup: a pickup touched by two collectors goes to the first one only") {
    auto app = game();
    const Entity first = spawn_collector(app, 0.0F, 0.0F, 16.0F);
    const Entity second = spawn_collector(app, 1.0F, 0.0F, 16.0F);
    static_cast<void>(spawn_pickup(app, 5.0F, 0.0F, 3));
    app.run_frames(1);
    CHECK(stock(app) == 3);
    CHECK(count(app, first) == 1U);
    CHECK(count(app, second) == 0U);
}

TEST_CASE("pickup: several pickups in one tick add up, and entities without Position are ignored") {
    auto app = game();
    const Entity ship = spawn_collector(app, 0.0F, 0.0F, 16.0F);
    static_cast<void>(spawn_pickup(app, 5.0F, 0.0F, 2));
    static_cast<void>(spawn_pickup(app, -5.0F, 0.0F, 4));
    const Entity lost = app.world().spawn(); // a Pickup nobody can place
    CHECK(app.world().insert(lost, pickup::Pickup{0, 100.0F, 8.0F}));
    app.run_frames(1);
    CHECK(stock(app) == 6);
    CHECK(count(app, ship) == 2U);
    CHECK(app.world().is_alive(lost));
}

TEST_CASE("pickup: a moving collector picks up what it reaches, after it moved") {
    auto app = game();
    const Entity ship = spawn_collector(app, 0.0F, 0.0F, 4.0F);
    CHECK(app.world().insert(ship, transform2d::Velocity{60.0F, 0.0F})); // 1 unit per tick
    static_cast<void>(spawn_pickup(app, 20.0F, 0.0F, 7));
    app.run_frames(7); // x = 7, reach 12: the coin at 20 is just out
    CHECK(stock(app) == 0);
    app.run_frames(1); // x = 8, reach 12: the coin at 20 is touched
    CHECK(stock(app) == 7);
    CHECK(count(app, ship) == 1U);
}

TEST_CASE("pickup: nothing to collect, nothing happens") {
    auto app = game();
    const Entity ship = spawn_collector(app, 0.0F, 0.0F, 16.0F);
    app.run_frames(3);
    CHECK(stock(app) == 0);
    CHECK(count(app, ship) == 0U);
}

TEST_CASE("pickup: the value goes to the Reserve of the pickup's kind") {
    auto app = game();
    static_cast<void>(spawn_stock(app, 1));
    static_cast<void>(spawn_collector(app, 0.0F, 0.0F, 16.0F));
    static_cast<void>(spawn_pickup(app, 5.0F, 0.0F, 2, 0));
    static_cast<void>(spawn_pickup(app, -5.0F, 0.0F, 9, 1));
    app.run_frames(1);
    CHECK(stock(app, 0) == 2);
    CHECK(stock(app, 1) == 9);
}

TEST_CASE("pickup: without a Reserve of its kind, a pickup only disappears") {
    auto app = game();
    const Entity ship = spawn_collector(app, 0.0F, 0.0F, 16.0F);
    const Entity coin = spawn_pickup(app, 5.0F, 0.0F, 4, 3); // the game keeps no kind 3
    app.run_frames(1);
    CHECK(!app.world().is_alive(coin));
    CHECK(count(app, ship) == 1U);
    CHECK(stock(app) == 0);
}

TEST_CASE("pickup: one with a rate is taken little by little while touched, then goes") {
    auto app = game();
    const Entity ship = spawn_collector(app, 0.0F, 0.0F, 16.0F);
    const Entity cloud = spawn_pickup(app, 5.0F, 0.0F, 6);
    app.world().get<pickup::Pickup>(cloud)->rate = 6.0F; // a second to take it all
    app.run_frames(30);
    const float left = app.world().get<pickup::Pickup>(cloud)->value;
    CHECK(std::abs(left - 3.0F) < 0.01F); // half of it in half a second
    CHECK(count(app, ship) == 0U);
    app.world().get<transform2d::Position>(ship)->x = 500.0F; // away: nothing more is taken
    app.run_frames(30);
    CHECK(app.world().get<pickup::Pickup>(cloud)->value == left);
    app.world().get<transform2d::Position>(ship)->x = 0.0F;
    app.run_frames(31);
    CHECK(stock(app) == 6);
    CHECK(count(app, ship) == 1U);
    CHECK(!app.world().is_alive(cloud));
}

TEST_CASE("pickup: a Collector with a pull draws what comes near until it has it") {
    ge::app::App app = game();
    const Entity hero = spawn_collector(app, 0.0F, 0.0F, 10.0F);
    app.world().get<pickup::Collector>(hero)->pull_radius = 100.0F;
    app.world().get<pickup::Collector>(hero)->pull_speed = 300.0F; // 5 units a tick
    const Entity caught = spawn_pickup(app, 90.0F, 0.0F, 3);
    const Entity far = spawn_pickup(app, 150.0F, 0.0F, 3);
    app.run_frames(2);
    CHECK(std::abs(app.world().get<transform2d::Position>(caught)->x - 80.0F) < 0.01F);
    app.world().get<transform2d::Position>(hero)->x = -200.0F; // too far, but it is caught
    app.run_frames(60);
    CHECK(!app.world().is_alive(caught));
    CHECK(stock(app) == 3);
    CHECK(app.world().get<transform2d::Position>(far)->x == 150.0F);
}

TEST_CASE("pickup: pull_all draws everything there is, once") {
    ge::app::App app = game();
    const Entity hero = spawn_collector(app, 0.0F, 0.0F, 10.0F);
    app.world().get<pickup::Collector>(hero)->pull_all = true;
    const Entity far = spawn_pickup(app, 0.0F, 900.0F, 1);
    app.run_frames(2);
    CHECK(app.world().get<transform2d::Position>(far)->y < 900.0F);
    CHECK(!app.world().get<pickup::Collector>(hero)->pull_all);
    const Entity later = spawn_pickup(app, 0.0F, 900.0F, 1);
    app.run_frames(5);
    CHECK(app.world().get<transform2d::Position>(later)->y == 900.0F);
}

TEST_CASE("pickup: a taken Pickup raises its action") {
    ge::app::App app = game();
    app.world().insert_resource(ge::app::ActionNames{{"healed"}});
    static_cast<void>(spawn_collector(app, 0.0F, 0.0F, 10.0F));
    const Entity remedy = spawn_pickup(app, 5.0F, 0.0F, 0);
    app.world().get<pickup::Pickup>(remedy)->action = 0;
    app.run_frames(2);
    CHECK(app.world().resource<ge::app::Actions>()->pressed("healed"));
}

TEST_CASE("pickup: one that needs room stays while its reserve is too full, and gives its Yield") {
    ge::app::App app = game();
    const Entity hold = spawn_stock(app, 1);
    app.world().get<reserve::Reserve>(hold)->max = 5.0F;
    app.world().get<reserve::Reserve>(hold)->amount = 3.0F;
    const Entity collector = spawn_collector(app, 0.0F, 0.0F, 10.0F);
    const Entity ore = spawn_pickup(app, 5.0F, 0.0F, 3, 1);
    app.world().get<pickup::Pickup>(ore)->needs_room = true;
    CHECK(app.world().insert(ore, reserve::Yield{0U, 40.0F}));
    app.run_frames(2);
    CHECK(app.world().is_alive(ore));
    CHECK(app.world().get<pickup::Pickup>(ore)->refused);
    CHECK(stock(app, 1) == 3);
    CHECK(stock(app) == 0);
    app.world().get<reserve::Reserve>(hold)->amount = 2.0F;
    app.run_frames(1);
    CHECK(!app.world().is_alive(ore));
    CHECK(stock(app, 1) == 5);
    CHECK(stock(app) == 40);
    CHECK(count(app, collector) == 1U);
}
