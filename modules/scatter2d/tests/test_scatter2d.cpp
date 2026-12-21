#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/spawn.hpp"
#include "ge/mod/scatter2d/scatter2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

namespace {

namespace scatter2d = ge::mod::scatter2d;
namespace transform2d = ge::mod::transform2d;
namespace tag = ge::mod::tag;
using ge::ecs::Entity;

constexpr std::uint32_t traveller_tag = 1U;
constexpr std::uint32_t sower_tag = 2U;

/// What a game's prefab with a Placed would make: a Position, a Placed, a Velocity, then the asked
/// fields.
void make_thing(ge::app::App& running, const ge::app::SpawnRequest& request) {
    auto& entities = running.world();
    const Entity made = entities.spawn();
    static_cast<void>(entities.insert(made, transform2d::Position{request.x, request.y}));
    static_cast<void>(entities.insert(made, scatter2d::Placed{}));
    static_cast<void>(entities.insert(made, transform2d::Velocity{}));
    const auto* table = entities.resource<ge::app::FieldTable>();
    for (const auto& [index, value] : request.fields) {
        const auto& field = table->entries[index];
        static_cast<void>(
            field.component->write(entities, made, field.field, ge::app::Scalar{value}));
    }
}

/// A world whose spawner makes, for any prefab, an entity with a Position and a Placed (as a
/// game's prefab with a Placed would be), then sets the asked fields.
struct World {
    ge::app::App app;
    Entity traveller;
    Entity sower;
    Entity choice;

    World() {
        transform2d::install(app);
        tag::install(app);
        scatter2d::install(app);
        CHECK(app.module_problems().empty());
        app.set_prefab_spawner(make_thing);
        auto& entities = app.world();
        traveller = entities.spawn();
        static_cast<void>(entities.insert(traveller, transform2d::Position{0.0F, 0.0F}));
        static_cast<void>(entities.insert(traveller, tag::Tag{traveller_tag}));
        sower = entities.spawn();
        static_cast<void>(entities.insert(sower, transform2d::Position{0.0F, 0.0F}));
        static_cast<void>(entities.insert(sower, tag::Tag{sower_tag}));
        scatter2d::Scatter scatter;
        scatter.target = traveller_tag;
        scatter.cell = 100.0F;
        scatter.reach = 300.0F;
        scatter.forget = 450.0F;
        scatter.chance = 1.0F;
        scatter.clear = 50.0F;
        scatter.seed = 7U;
        static_cast<void>(entities.insert(sower, scatter));
        choice = entities.spawn();
        scatter2d::Choice one;
        one.scatter = sower_tag;
        one.room = 20.0F;
        static_cast<void>(entities.insert(choice, one));
    }

    std::vector<transform2d::Position> things() {
        std::vector<transform2d::Position> found;
        app.world().each<const scatter2d::Placed, const transform2d::Position>(
            [&found](Entity, const scatter2d::Placed&, const transform2d::Position& at) {
                found.push_back(at);
            });
        return found;
    }
};

} // namespace

TEST_CASE("scatter2d: squares are laid around the traveller, apart, and clear of the start") {
    World world;
    world.app.run_frames(3);
    const auto things = world.things();
    CHECK(things.size() > 20U); // about the 28 squares within 300, all holding one
    for (std::size_t i = 0; i < things.size(); ++i) {
        CHECK(std::hypot(things[i].x, things[i].y) >= 70.0F); // clear (50) and its room (20)
        CHECK(std::hypot(things[i].x, things[i].y) <= 300.0F + 100.0F);
        for (std::size_t j = i + 1; j < things.size(); ++j) {
            CHECK(std::hypot(things[i].x - things[j].x, things[i].y - things[j].y) >= 40.0F);
        }
    }
}

TEST_CASE("scatter2d: far behind is forgotten, and laid again otherwise when come back") {
    World world;
    world.app.run_frames(3);
    const auto first = world.things();
    world.app.world().get<transform2d::Position>(world.traveller)->x = 5000.0F;
    world.app.run_frames(3);
    for (const auto& at : world.things()) {
        CHECK(at.x > 4000.0F); // what was near the start is gone
    }
    world.app.world().get<transform2d::Position>(world.traveller)->x = 0.0F;
    world.app.run_frames(3);
    const auto again = world.things();
    CHECK(!again.empty());
    bool same = again.size() == first.size();
    for (std::size_t i = 0; same && i < again.size(); ++i) {
        same = again[i].x == first[i].x && again[i].y == first[i].y;
    }
    CHECK(!same); // another world
}

TEST_CASE("scatter2d: a Choice can give each thing its own number, whole between low and high") {
    World world;
    const auto* table = world.app.world().resource<ge::app::FieldTable>();
    std::uint32_t speed = 0U;
    while (table->entries[speed].name != "transform2d.Velocity.x") {
        speed += 1U;
    }
    auto* choice = world.app.world().get<scatter2d::Choice>(world.choice);
    choice->field = speed;
    choice->low = 3.0;
    choice->high = 5.0;
    world.app.run_frames(3);
    bool varied = false;
    float first = -1.0F;
    world.app.world().each<const scatter2d::Placed, const transform2d::Velocity>(
        [&](Entity, const scatter2d::Placed&, const transform2d::Velocity& velocity) {
            CHECK(velocity.x >= 3.0F);
            CHECK(velocity.x <= 5.0F);
            CHECK(velocity.x == std::floor(velocity.x));
            varied = varied || (first >= 0.0F && velocity.x != first);
            first = velocity.x;
        });
    CHECK(varied);
}

TEST_CASE("scatter2d: with at_target the clear zone is where the traveller starts") {
    World world;
    world.app.world().get<transform2d::Position>(world.traveller)->x = 3000.0F;
    world.app.world().get<scatter2d::Scatter>(world.sower)->at_target = true;
    world.app.run_frames(3);
    CHECK(world.app.world().get<transform2d::Position>(world.sower)->x == 3000.0F);
    const auto things = world.things();
    CHECK(!things.empty());
    for (const auto& at : things) {
        CHECK(std::hypot(at.x - 3000.0F, at.y) >= 70.0F);
    }
}

TEST_CASE("scatter2d: a thing put by hand is kept apart, and forgotten once far") {
    World world;
    const Entity by_hand = world.app.world().spawn();
    CHECK(world.app.world().insert(by_hand, transform2d::Position{200.0F, 0.0F}));
    CHECK(world.app.world().insert(by_hand, scatter2d::Placed{sower_tag, 0, 0, 120.0F}));
    world.app.run_frames(3);
    for (const auto& at : world.things()) {
        const float apart = std::hypot(at.x - 200.0F, at.y);
        const bool kept_apart = apart == 0.0F || apart >= 140.0F; // itself, or apart from it
        CHECK(kept_apart);
    }
    CHECK(world.app.world().is_alive(by_hand));
    world.app.world().get<transform2d::Position>(world.traveller)->y = 600.0F;
    world.app.run_frames(2);
    CHECK(!world.app.world().is_alive(by_hand)); // 632 away, more than 450
}

TEST_CASE("scatter2d: with at_target, a Scatter left without squares starts again where he is") {
    World world;
    world.app.world().get<scatter2d::Scatter>(world.sower)->at_target = true;
    world.app.run_frames(2);
    // As a scene change does: its squares and things gone, the Scatter kept, he elsewhere.
    std::vector<Entity> gone;
    world.app.world().each<const scatter2d::Square>(
        [&gone](Entity entity, const scatter2d::Square&) { gone.push_back(entity); });
    world.app.world().each<const scatter2d::Placed>(
        [&gone](Entity entity, const scatter2d::Placed&) { gone.push_back(entity); });
    for (const Entity entity : gone) {
        CHECK(world.app.world().despawn(entity));
    }
    world.app.world().get<transform2d::Position>(world.traveller)->y = 8000.0F;
    world.app.run_frames(2);
    CHECK(world.app.world().get<transform2d::Position>(world.sower)->y == 8000.0F);
    for (const auto& at : world.things()) {
        CHECK(std::hypot(at.x, at.y - 8000.0F) >= 70.0F);
    }
}

TEST_CASE("scatter2d: a stable world is laid the same when come back") {
    World world;
    world.app.world().get<scatter2d::Scatter>(world.sower)->stable = true;
    world.app.run_frames(3);
    auto first = world.things();
    world.app.world().get<transform2d::Position>(world.traveller)->x = 5000.0F;
    world.app.run_frames(3);
    world.app.world().get<transform2d::Position>(world.traveller)->x = 0.0F;
    world.app.run_frames(3);
    auto again = world.things();
    const auto by_place = [](const transform2d::Position& a, const transform2d::Position& b) {
        return a.x < b.x || (a.x == b.x && a.y < b.y);
    };
    std::sort(first.begin(), first.end(), by_place);
    std::sort(again.begin(), again.end(), by_place);
    CHECK(again.size() == first.size());
    for (std::size_t i = 0; i < std::min(again.size(), first.size()); ++i) {
        CHECK(again[i].x == first[i].x && again[i].y == first[i].y);
    }
}

TEST_CASE("scatter2d: going away a little and back leaves no hole in an exact ground") {
    World world;
    auto* scatter = world.app.world().get<scatter2d::Scatter>(world.sower);
    scatter->exact = true;
    scatter->stable = true;
    scatter->clear = 0.0F;
    world.app.run_frames(3);
    const auto first = world.things();
    CHECK(!first.empty());
    // The corner of some squares gets further than forget (450) before their middle does.
    for (const float there : {150.0F, 200.0F, 250.0F, 300.0F, 0.0F, -220.0F, -270.0F, 0.0F}) {
        auto* at = world.app.world().get<transform2d::Position>(world.traveller);
        at->x = there;
        at->y = there / 2.0F;
        world.app.run_frames(3);
    }
    const auto again = world.things();
    for (const auto& before : first) {
        const auto same = std::count_if(again.begin(), again.end(), [&](const auto& now) {
            return now.x == before.x && now.y == before.y;
        });
        CHECK(same == 1);
    }
}

TEST_CASE("scatter2d: exact pieces on a strip of rows, sharing the seed") {
    World world;
    auto* scatter = world.app.world().get<scatter2d::Scatter>(world.sower);
    scatter->exact = true;
    scatter->rows = 1U;
    scatter->top = -250.0F; // the row of squares from y -300
    scatter->clear = 0.0F;
    const auto* table = world.app.world().resource<ge::app::FieldTable>();
    std::uint32_t seed_field = 0U;
    for (std::size_t i = 0; i < table->entries.size(); ++i) {
        if (table->entries[i].name == "scatter2d.Scatter.seed") {
            seed_field = static_cast<std::uint32_t>(i);
        }
    }
    world.app.world().get<scatter2d::Choice>(world.choice)->share = seed_field;
    world.app.run_frames(3);
    const auto things = world.things();
    CHECK(things.size() == 6U); // the columns within 300 across: -3 to 2
    for (const auto& at : things) {
        CHECK(at.y == -300.0F);
        CHECK(std::fmod(at.x, 100.0F) == 0.0F);
    }
}

TEST_CASE("scatter2d: on a far plane, things are laid around where that plane is seen") {
    World world;
    world.app.world().get<scatter2d::Scatter>(world.sower)->parallax = 0.5F;
    world.app.world().get<transform2d::Position>(world.traveller)->x = 2000.0F;
    world.app.run_frames(3);
    const auto things = world.things();
    CHECK(!things.empty());
    for (const auto& at : things) {
        CHECK(std::abs(at.x - 1000.0F) <= 400.0F);
    }
}

TEST_CASE("scatter2d: another seed lays another world in place of the first") {
    World world;
    world.app.run_frames(3);
    const auto first = world.things();
    world.app.world().get<scatter2d::Scatter>(world.sower)->seed = 8U;
    world.app.run_frames(4);
    const auto again = world.things();
    CHECK(!again.empty());
    bool same = again.size() == first.size();
    for (std::size_t i = 0; same && i < again.size(); ++i) {
        same = again[i].x == first[i].x && again[i].y == first[i].y;
    }
    CHECK(!same);
    CHECK(again.size() <= first.size() + 4U); // the first world is gone, not kept beside it
    CHECK(world.app.world().get<scatter2d::Scatter>(world.sower)->sown == 8U);
}

TEST_CASE("scatter2d: flat things stand on the line y = top, spread across") {
    World world;
    auto* scatter = world.app.world().get<scatter2d::Scatter>(world.sower);
    scatter->rows = 1U;
    scatter->top = 37.0F;
    scatter->flat = true;
    scatter->clear = 0.0F;
    world.app.run_frames(3);
    const auto things = world.things();
    CHECK(things.size() >= 4U);
    float lowest = things.empty() ? 0.0F : things.front().x;
    float highest = lowest;
    for (const auto& at : things) {
        CHECK(at.y == 37.0F);
        lowest = std::min(lowest, at.x);
        highest = std::max(highest, at.x);
    }
    CHECK(highest - lowest > 200.0F);
}

TEST_CASE("scatter2d: with again, what is taken grows back after a while") {
    World world;
    auto* scatter = world.app.world().get<scatter2d::Scatter>(world.sower);
    scatter->chance = 1.0F;
    world.app.run_frames(3);
    const std::size_t whole = world.things().size();
    const auto take = [&world] {
        std::vector<Entity> taken;
        world.app.world().each<const scatter2d::Placed>(
            [&taken](Entity entity, const scatter2d::Placed&) { taken.push_back(entity); });
        for (const Entity entity : taken) {
            CHECK(world.app.world().despawn(entity));
        }
    };
    take();
    world.app.run_frames(90);
    CHECK(world.things().empty()); // never, without again
    world.app.world().get<scatter2d::Scatter>(world.sower)->again = 0.5F;
    world.app.run_frames(20);
    CHECK(world.things().empty());
    world.app.run_frames(20);
    CHECK(world.things().size() > whole / 2U);
}
