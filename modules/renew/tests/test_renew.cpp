#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/snapshot.hpp"
#include "ge/app/spawn.hpp"
#include "ge/mod/renew/renew.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <string_view>
#include <vector>

namespace {

namespace renew = ge::mod::renew;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

using ge::ecs::Entity;

constexpr std::uint32_t tide = 0U;
constexpr std::uint32_t back = 1U;
constexpr std::uint32_t player = 0U;
constexpr std::uint32_t kind = 4U; // the prefab
constexpr std::uint32_t gone = 3U;
constexpr std::uint32_t second = 60U;

/// A game whose prefabs are an entity with one part, that has the number that says it is spent.
struct Game {
    ge::app::App app;
    std::shared_ptr<std::vector<ge::app::SpawnRequest>> asked =
        std::make_shared<std::vector<ge::app::SpawnRequest>>();

    explicit Game(bool in_3d = false) {
        tag::install(app);
        transform2d::install(app);
        if (in_3d) {
            transform3d::install(app);
        }
        renew::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::ActionNames{{"tide", "back"}});
        app.set_prefab_spawner(
            [asked = asked](ge::app::App& game, const ge::app::SpawnRequest& request) {
                asked->push_back(request);
                auto& world = game.world();
                const Entity thing =
                    world.spawn_with(transform2d::Position{request.x, request.y},
                                     transform2d::Velocity{}, transform2d::Owner{request.owner});
                static_cast<void>(world.spawn_with(transform2d::Owner{thing.to_link()}));
            });
    }

    Entity spot(renew::Spot setup) {
        setup.prefab = kind;
        return app.world().spawn_with(transform2d::Position{30.0F, 40.0F}, setup);
    }

    renew::Spot& of(Entity entity) { return *app.world().get<renew::Spot>(entity); }

    Entity thing_of(Entity entity) { return Entity::from_link(of(entity).thing); }

    void take(Entity entity) { static_cast<void>(app.world().despawn(thing_of(entity))); }

    void raise(std::string_view action) { app.world().resource<ge::app::Actions>()->raise(action); }

    std::uint32_t field(std::string_view name) {
        const auto& entries = app.world().resource<ge::app::FieldTable>()->entries;
        const auto found = std::ranges::find(entries, name, &ge::app::FieldEntry::name);
        CHECK(found != entries.end());
        return static_cast<std::uint32_t>(found - entries.begin());
    }

    /// The things there are, whole or not.
    std::size_t things() { return app.world().count<transform2d::Velocity>(); }
};

renew::Spot after(float seconds) {
    renew::Spot setup;
    setup.after = seconds;
    return setup;
}

} // namespace

TEST_CASE("renew: the thing is there from the start, and comes back once taken") {
    Game game;
    renew::Spot setup = after(2.0F);
    setup.back_action = back;
    const Entity spot = game.spot(setup);
    game.app.run_frames(2);
    REQUIRE(game.asked->size() == 1U);
    CHECK(game.asked->front().prefab == kind);
    CHECK(game.asked->front().x == 30.0F);
    CHECK(game.asked->front().y == 40.0F);
    CHECK(game.app.world().is_alive(game.thing_of(spot)));
    game.app.run_frames(3U * second);
    CHECK(game.asked->size() == 1U); // as long as it is not taken

    game.take(spot);
    game.app.run_frames(second);
    CHECK(game.of(spot).state == gone);
    CHECK(game.of(spot).taken == 1U);
    CHECK(game.things() == 0U);
    game.app.run_frames(second + 4U);
    CHECK(game.asked->size() == 2U);
    CHECK(game.things() == 1U);
    CHECK(game.app.world().is_alive(game.thing_of(spot)));
}

TEST_CASE("renew: it says so when it comes back, not the first time") {
    Game game;
    renew::Spot setup = after(0.5F);
    setup.back_action = back;
    const Entity spot = game.spot(setup);
    std::uint32_t said = 0;
    const auto run = [&](std::uint32_t ticks) {
        for (std::uint32_t i = 0; i < ticks; i += 1U) {
            game.app.run_frames(1);
            said += game.app.world().resource<ge::app::Actions>()->pressed("back") ? 1U : 0U;
        }
    };
    run(second);
    CHECK(said == 0U);
    game.take(spot);
    run(second);
    CHECK(said == 1U);
}

TEST_CASE("renew: without at_start it comes a first time as it comes back") {
    Game game;
    renew::Spot setup = after(1.0F);
    setup.at_start = false;
    const Entity spot = game.spot(setup);
    game.app.run_frames(second / 2U);
    CHECK(game.asked->empty());
    game.app.run_frames(second);
    CHECK(game.asked->size() == 1U);
    CHECK(game.of(spot).taken == 0U);
}

TEST_CASE("renew: it does not appear under the eyes of the one it hides from") {
    Game game;
    renew::Spot setup = after(0.5F);
    setup.source = player;
    setup.away = 10.0F;
    const Entity walker =
        game.app.world().spawn_with(transform2d::Position{33.0F, 40.0F}, tag::Tag{player});
    const Entity spot = game.spot(setup);
    game.app.run_frames(2);
    CHECK(game.asked->size() == 1U); // the first one is there before anyone looks
    game.take(spot);
    game.app.run_frames(5U * second);
    CHECK(game.asked->size() == 1U);
    game.app.world().get<transform2d::Position>(walker)->x = 41.0F;
    game.app.run_frames(2);
    CHECK(game.asked->size() == 2U);

    // Once there is nobody left to hide from, it comes.
    game.app.world().get<transform2d::Position>(walker)->x = 30.0F;
    game.take(spot);
    CHECK(game.app.world().despawn(walker));
    game.app.run_frames(second);
    CHECK(game.asked->size() == 3U);
}

TEST_CASE("renew: with on_action it waits for it, once its time has passed") {
    Game game;
    renew::Spot setup = after(1.0F);
    setup.on_action = tide;
    const Entity spot = game.spot(setup);
    game.app.run_frames(2);
    game.take(spot);
    game.app.run_frames(second / 2U);
    game.raise("tide"); // too early
    game.app.run_frames(3U * second);
    CHECK(game.asked->size() == 1U);
    game.raise("tide");
    game.app.run_frames(2);
    CHECK(game.asked->size() == 2U);
}

TEST_CASE("renew: the action is remembered until nobody looks") {
    Game game;
    renew::Spot setup = after(0.0F);
    setup.on_action = tide;
    setup.source = player;
    setup.away = 10.0F;
    const Entity walker =
        game.app.world().spawn_with(transform2d::Position{30.0F, 40.0F}, tag::Tag{player});
    const Entity spot = game.spot(setup);
    game.app.run_frames(2);
    game.take(spot);
    game.app.run_frames(2);
    game.raise("tide");
    game.app.run_frames(second);
    CHECK(game.of(spot).called);
    CHECK(game.asked->size() == 1U);
    game.app.world().get<transform2d::Position>(walker)->x = 80.0F;
    game.app.run_frames(2);
    CHECK(game.asked->size() == 2U);
}

TEST_CASE("renew: what is spent stays until the next one takes its place") {
    Game game;
    renew::Spot setup = after(1.0F);
    setup.spent = game.field("transform2d.Velocity.x");
    setup.spent_at = 5.0F;
    const Entity spot = game.spot(setup);
    game.app.run_frames(2);
    const Entity first = game.thing_of(spot);
    auto* number = game.app.world().get<transform2d::Velocity>(first);
    REQUIRE(number != nullptr);
    number->x = 4.0F;
    game.app.run_frames(second);
    CHECK(game.of(spot).taken == 0U);
    game.app.world().get<transform2d::Velocity>(first)->x = 5.0F;
    game.app.run_frames(second / 2U);
    CHECK(game.of(spot).state == gone);
    CHECK(game.app.world().is_alive(first)); // the stump
    game.app.run_frames(second);
    CHECK(!game.app.world().is_alive(first));
    CHECK(game.things() == 1U);
    // The one that is there, and its part: those of the first went with it.
    CHECK(game.app.world().count<transform2d::Owner>() == 2U);
}

TEST_CASE("renew: nothing comes nor stays where something else has the place") {
    Game game;
    renew::Spot setup = after(1.0F);
    setup.barred = game.field("transform2d.Rotation.angle");
    const Entity spot = game.spot(setup);
    CHECK(game.app.world().insert(spot, transform2d::Rotation{}));
    game.app.run_frames(2);
    const Entity first = game.thing_of(spot);
    CHECK(game.app.world().is_alive(first));
    game.app.world().get<transform2d::Rotation>(spot)->angle = 1.0F;
    game.app.run_frames(2);
    CHECK(!game.app.world().is_alive(first));
    CHECK(game.app.world().count<transform2d::Owner>() == 0U); // its part went with it
    game.app.run_frames(3U * second);
    CHECK(game.things() == 0U);
    // Free again, it takes its time.
    game.app.world().get<transform2d::Rotation>(spot)->angle = 0.0F;
    game.app.run_frames(second / 2U);
    CHECK(game.things() == 0U);
    game.app.run_frames(second);
    CHECK(game.things() == 1U);
}

TEST_CASE("renew: the time is drawn between two bounds") {
    Game game;
    renew::Spot setup = after(10.0F);
    setup.after_high = 20.0F;
    const Entity one = game.spot(setup);
    const Entity other = game.spot(setup);
    game.app.run_frames(2);
    game.take(one);
    game.take(other);
    game.app.run_frames(1);
    for (const Entity spot : {one, other}) {
        CHECK((game.of(spot).wait > 9.9F && game.of(spot).wait <= 20.0F));
    }
    CHECK(game.of(one).wait != game.of(other).wait);
}

TEST_CASE("renew: a Disabled spot makes nothing and counts nothing") {
    Game game;
    const Entity spot = game.spot(after(0.5F));
    CHECK(game.app.world().insert(spot, transform2d::Disabled{}));
    game.app.run_frames(second);
    CHECK(game.asked->empty());
    CHECK(game.app.world().remove<transform2d::Disabled>(spot));
    game.app.run_frames(2);
    CHECK(game.asked->size() == 1U);
}

TEST_CASE("renew: a prefab that makes nothing is asked for again, not every tick") {
    Game game;
    game.app.set_prefab_spawner(
        [asked = game.asked](ge::app::App& /*game*/, const ge::app::SpawnRequest& request) {
            asked->push_back(request);
        });
    static_cast<void>(game.spot(after(1.0F)));
    game.app.run_frames(second);
    CHECK(game.asked->size() == 1U);
    game.app.run_frames(second);
    CHECK(game.asked->size() == 2U);
}

TEST_CASE("renew: in 3D the thing gets the place and the turn of its spot") {
    Game game(true);
    renew::Spot setup = after(0.5F);
    setup.prefab = kind;
    setup.source = player;
    setup.away = 10.0F;
    auto& world = game.app.world();
    const Entity spot = world.spawn_with(transform3d::Position{1.0F, 2.0F, 3.0F},
                                         transform3d::Rotation{90.0F, 0.0F, 0.0F}, setup);
    const Entity walker =
        world.spawn_with(transform3d::Position{1.0F, 11.0F, 3.0F}, tag::Tag{player});
    game.app.run_frames(2);
    REQUIRE(game.asked->size() == 1U);
    const ge::app::SpawnRequest& request = game.asked->front();
    CHECK(request.x == 1.0F);
    CHECK(request.y == 3.0F); // the ground of a 3D world
    REQUIRE(request.fields.size() == 6U);
    CHECK(request.fields[1].first == game.field("transform3d.Position.y"));
    CHECK(request.fields[1].second == 2.0);
    CHECK(request.fields[3].first == game.field("transform3d.Rotation.yaw"));
    CHECK(request.fields[3].second == 90.0);

    game.take(spot);
    game.app.run_frames(second);
    CHECK(game.asked->size() == 1U); // seen from above
    world.get<transform3d::Position>(walker)->y = 13.0F;
    game.app.run_frames(2);
    CHECK(game.asked->size() == 2U);
}

TEST_CASE("renew: a copy of the world brings back what the game does, when it does") {
    Game whole;
    const Entity spot = whole.spot(after(2.0F));
    whole.app.run_frames(2);
    whole.take(spot);
    whole.app.run_frames(second);
    Game again;
    const ge::app::Snapshot copy = ge::app::take_snapshot(whole.app);
    REQUIRE(ge::app::restore_snapshot(again.app, copy.bytes).ok());
    CHECK(again.of(spot).wait == whole.of(spot).wait);
    whole.app.run_frames(2U * second);
    again.app.run_frames(2U * second);
    CHECK(whole.asked->size() == 2U);
    CHECK(again.asked->size() == 1U);
    CHECK(again.of(spot).thing == whole.of(spot).thing);
    CHECK(again.app.world().fingerprint() == whole.app.world().fingerprint());
}
