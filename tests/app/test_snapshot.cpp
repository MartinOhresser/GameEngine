// A copy of the world as bytes: taken in one game, put back in another.
#include "ge/app/lists.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/snapshot.hpp"
#include "ge/core/hash.hpp"
#include "ge/core/random.hpp"
#include "ge/core/state.hpp"
#include "ge/mod/lifetime/lifetime.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "../support/mini_test.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>

using ge::app::App;
using ge::app::restore_snapshot;
using ge::app::Snapshot;
using ge::app::SnapshotRead;
using ge::app::take_snapshot;
using ge::ecs::Entity;

namespace {

namespace lifetime = ge::mod::lifetime;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;

constexpr std::size_t header_size = 28U;

std::unique_ptr<App> make_app(std::vector<std::string> tags, bool with_lifetime = true) {
    auto app = std::make_unique<App>();
    transform2d::install(*app);
    tag::install(*app);
    if (with_lifetime) {
        lifetime::install(*app);
    }
    app->world().insert_resource(ge::app::ListNames{{{"tag", std::move(tags)}}});
    return app;
}

/// A world with holes in its slots, links between entities, and an order of its own.
std::unique_ptr<App> lived_in() {
    auto app = make_app({"hero", "wolf", "tree"});
    auto& world = app->world();
    std::vector<Entity> made;
    for (int i = 0; i < 12; i += 1) {
        const auto at = static_cast<float>(i);
        made.push_back(world.spawn_with(transform2d::Position{at, -at}));
    }
    for (const std::size_t gone : {3U, 7U, 1U}) {
        world.despawn(made[gone]);
    }
    const Entity again = world.spawn_with(transform2d::Position{0.1F, 0.2F}, tag::Tag{1U});
    CHECK(world.insert(made[2], transform2d::Owner{again.to_link()}));
    CHECK(world.insert(made[0], tag::Tag{2U}));
    CHECK(world.insert(made[4], transform2d::Velocity{1.5F, 0.0F}));
    CHECK(world.insert(made[5], lifetime::Lifetime{}));
    world.resource<ge::app::EntityNames>()->set("wolf", again);
    static_cast<void>(world.resource<ge::Random>()->next_u32());
    app->run_frames(5);
    return app;
}

std::vector<Entity> order_of(App& app) {
    std::vector<Entity> order;
    app.world().each<const transform2d::Position>(
        [&order](Entity entity, const transform2d::Position&) { order.push_back(entity); });
    return order;
}

/// Writes the checksum again: what is damaged goes past it.
void sign(std::vector<std::byte>& bytes) {
    ge::Hasher hasher;
    hasher.add_bytes(std::span<const std::byte>(bytes).subspan(header_size));
    const std::uint64_t sum = hasher.value();
    for (std::size_t i = 0; i < 8U; i += 1U) {
        bytes[20U + i] = static_cast<std::byte>((sum >> (8U * i)) & 0xFFU);
    }
}

struct Forgotten {
    static constexpr std::string_view saved_as = "test.Forgotten";
    static void save(ge::StateWriter& /*writer*/) {}
    static void load(ge::StateReader& /*reader*/) {}
};

struct Undeclared {};

} // namespace

TEST_CASE("snapshot: a new game goes on as the one that was copied") {
    const auto app = lived_in();
    const Snapshot copy = take_snapshot(*app);
    CHECK(copy.ok());

    const auto next = make_app({"hero", "wolf", "tree"});
    const SnapshotRead read = restore_snapshot(*next, copy.bytes);
    CHECK(read.ok());
    CHECK(read.notes.empty());
    CHECK(next->world().fingerprint() == app->world().fingerprint());
    CHECK(order_of(*next) == order_of(*app));

    // The link still leads to the same entity, and the next ones get the same slots.
    const Entity wolf = next->world().resource<ge::app::EntityNames>()->find("wolf");
    CHECK(next->world().is_alive(wolf));
    CHECK(next->world().count<transform2d::Owner>() == 1U);
    next->world().each<const transform2d::Owner>([&](Entity, const transform2d::Owner& owner) {
        CHECK(Entity::from_link(owner.entity) == wolf);
    });
    CHECK(next->world().spawn() == app->world().spawn());

    app->run_frames(20);
    next->run_frames(20);
    CHECK(next->world().fingerprint() == app->world().fingerprint());
    CHECK(take_snapshot(*next).bytes == take_snapshot(*app).bytes);
}

TEST_CASE("snapshot: it replaces what a running game had") {
    const auto app = lived_in();
    const Snapshot copy = take_snapshot(*app);
    const std::uint64_t then = app->world().fingerprint();
    app->run_frames(30);
    static_cast<void>(app->world().spawn_with(transform2d::Position{}));
    app->world().resource<ge::app::Time>()->interpolate = true;
    CHECK(restore_snapshot(*app, copy.bytes).ok());
    CHECK(app->world().fingerprint() == then);
    CHECK(app->world().resource<ge::app::Time>()->interpolate); // the window's, not the game's
}

TEST_CASE("snapshot: a game that changed since still takes it up") {
    const auto app = lived_in();
    const Snapshot copy = take_snapshot(*app);
    // The list was put in another order, without the wolf, and a module is gone.
    const auto next = make_app({"boat", "tree", "hero"}, false);
    const SnapshotRead read = restore_snapshot(*next, copy.bytes);
    CHECK(read.ok());
    CHECK(read.notes.size() == 2U);
    CHECK(next->world().entity_count() == app->world().entity_count());
    std::vector<std::uint32_t> tags;
    next->world().each<const tag::Tag>(
        [&tags](Entity, const tag::Tag& name) { tags.push_back(name.tag); });
    CHECK(tags.size() == 2U);
    CHECK(std::ranges::find(tags, 1U) != tags.end());          // the tree, where it is now
    CHECK(std::ranges::find(tags, 4294967295U) != tags.end()); // the wolf: nothing
}

TEST_CASE("snapshot: bytes cut short or damaged are refused, and nothing changes") {
    const auto app = lived_in();
    const Snapshot copy = take_snapshot(*app);
    const auto next = lived_in();
    const std::uint64_t before = next->world().fingerprint();
    for (std::size_t size = 0; size < copy.bytes.size(); size += 1U) {
        CHECK(!restore_snapshot(*next, std::span(copy.bytes).first(size)).ok());
    }
    for (std::size_t at = 0; at < copy.bytes.size(); at += 1U) {
        std::vector<std::byte> bytes = copy.bytes;
        bytes[at] ^= std::byte{0x41};
        CHECK(!restore_snapshot(*next, bytes).ok());
    }
    CHECK(next->world().fingerprint() == before);
}

TEST_CASE("snapshot: damage that keeps the checksum right never crashes") {
    const auto app = lived_in();
    const Snapshot copy = take_snapshot(*app);
    std::size_t refused = 0U;
    for (std::size_t at = header_size; at < copy.bytes.size(); at += 1U) {
        for (const std::uint32_t flip : {0x01U, 0x80U, 0xFFU}) {
            std::vector<std::byte> bytes = copy.bytes;
            bytes[at] ^= static_cast<std::byte>(flip);
            sign(bytes);
            const auto next = make_app({"hero", "wolf", "tree"});
            if (restore_snapshot(*next, bytes).ok()) {
                next->run_frames(2);
            } else {
                refused += 1U;
                CHECK(next->world().entity_count() == 0U);
            }
        }
    }
    CHECK(refused > 0U);
}

TEST_CASE("snapshot: another version says so") {
    const auto app = lived_in();
    std::vector<std::byte> bytes = take_snapshot(*app).bytes;
    bytes[8] = std::byte{99};
    CHECK(restore_snapshot(*app, bytes).error.find("newer") != std::string::npos);
    bytes[8] = std::byte{0};
    CHECK(restore_snapshot(*app, bytes).error.find("too old") != std::string::npos);
}

TEST_CASE("snapshot: what a copy cannot hold is said") {
    const auto app = lived_in();
    static_cast<void>(app->world().spawn_with(Undeclared{}));
    app->world().insert_resource(Forgotten{});
    app->add_event<int>();
    const Snapshot copy = take_snapshot(*app);
    CHECK(copy.problems.size() == 3U);
    app->keep_state<Forgotten>();
    CHECK(take_snapshot(*app).problems.size() == 2U);
}
