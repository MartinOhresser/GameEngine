#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/save.hpp"
#include "ge/app/saved_game.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/saved_game/saved_game.gen.hpp"

#include "mini_test.hpp"

#include <cstddef>
#include <cstdint>
#include <memory>
#include <optional>
#include <string>
#include <utility>
#include <vector>

namespace {

namespace saved_game = ge::mod::saved_game;
using ge::app::App;

// The actions of the tests, in the order of their names.
constexpr std::uint32_t save_now = 0;
constexpr std::uint32_t load_now = 1;
constexpr std::uint32_t saved = 2;
constexpr std::uint32_t failed = 3;
constexpr std::uint32_t save_found = 4;
constexpr std::uint32_t unreadable = 5;
constexpr std::uint32_t newer = 6;
constexpr std::uint32_t walk = 7;
constexpr std::uint32_t back = 8;
constexpr std::uint32_t older = 9;

std::unique_ptr<App> make_app() {
    auto app = std::make_unique<App>();
    saved_game::install(*app);
    CHECK(app->module_problems().empty());
    app->world().insert_resource(
        ge::app::ActionNames{{"save_now", "load_now", "saved", "failed", "save_found", "unreadable",
                              "newer", "walk", "back", "older"}});
    return app;
}

/// The title of a game: it looks for the saved game.
std::unique_ptr<App> at_the_title() {
    auto app = make_app();
    static_cast<void>(app->world().spawn_with(
        saved_game::Load{load_now, save_found, unreadable, newer, older, false}));
    return app;
}

/// Runs a tick, and what the program around the game does after it. Returns the copy to take up.
std::optional<std::vector<std::byte>> tick(App& app, ge::app::SavedGameStore& store) {
    app.run_frames(1);
    return ge::app::serve_saved_game(app, store);
}

bool pressed(const App& app, const std::string& action) {
    return app.world().resource<ge::app::Actions>()->pressed(action);
}

void press(App& app, const std::string& action) {
    app.world().resource<ge::app::Actions>()->raise(action);
}

/// A store that can keep nothing (a disk that is full), or that holds what it is given.
class Stubborn final : public ge::app::SavedGameStore {
public:
    std::vector<std::vector<std::byte>> kept;

    [[nodiscard]] std::vector<std::vector<std::byte>> read() override { return kept; }
    void write(std::vector<std::byte> /*bytes*/) override { asked_ = true; }
    [[nodiscard]] std::optional<bool> written() override {
        return std::exchange(asked_, false) ? std::optional<bool>(false) : std::nullopt;
    }

private:
    bool asked_ = false;
};

/// Saves a play of `ticks` ticks in the store; the entity that saves is its only one.
void play_and_save(App& app, ge::app::SavedGameStore& store, std::uint32_t ticks) {
    static_cast<void>(app.world().spawn_with(saved_game::Save{save_now, saved, failed, back}));
    app.run_frames(ticks);
    press(app, "save_now");
    CHECK(!tick(app, store).has_value());
}

} // namespace

TEST_CASE("saved_game: a play is saved, found at the title and taken up") {
    ge::app::MemoryStore store;
    const auto played = make_app();
    played->world().resource<ge::app::LiveInput>()->set("walk", 1.0F);
    play_and_save(*played, store, 30);
    const std::uint64_t then = played->tick_count();
    CHECK(!tick(*played, store).has_value()); // it is kept
    CHECK(!tick(*played, store).has_value()); // the module is told so, and raises the action
    played->run_frames(1);
    CHECK(pressed(*played, "saved"));

    const auto title = at_the_title();
    title->world().resource<ge::app::SaveData>()->set("best", 7);
    CHECK(!tick(*title, store).has_value());
    CHECK(!tick(*title, store).has_value());
    title->run_frames(1);
    CHECK(pressed(*title, "save_found"));
    press(*title, "load_now");
    const auto copy = tick(*title, store);
    const auto next = at_the_title();
    REQUIRE((copy.has_value() && ge::app::take_up(*next, *title, *copy)));
    CHECK(next->tick_count() == then);
    CHECK(next->world().count<saved_game::Load>() == 0U);
    CHECK(next->world().count<saved_game::Save>() == 1U);
    CHECK(next->world().resource<ge::app::SaveData>()->get("best") == 7); // not of the play
    // The key held when it was saved is not held by who plays now.
    next->run_frames(1);
    CHECK(next->world().resource<ge::app::Actions>()->released("walk"));
    next->run_frames(1);
    CHECK(pressed(*next, "back"));
}

TEST_CASE("saved_game: without a saved game nothing is said") {
    ge::app::MemoryStore store;
    const auto title = at_the_title();
    for (int i = 0; i < 4; i += 1) {
        CHECK(!tick(*title, store).has_value());
        CHECK(!pressed(*title, "save_found"));
        CHECK(!pressed(*title, "unreadable"));
    }
    press(*title, "load_now");
    CHECK(!tick(*title, store).has_value());
}

TEST_CASE("saved_game: only the one that asked is told") {
    ge::app::MemoryStore store;
    const auto played = make_app();
    // One saves at a step, the other to leave.
    static_cast<void>(played->world().spawn_with(saved_game::Save{walk, newer, failed, newer}));
    play_and_save(*played, store, 3);
    const auto next = make_app();
    REQUIRE(ge::app::take_up(*next, *played, store.read().front()));
    for (int i = 0; i < 4; i += 1) {
        for (App* app : {played.get(), next.get()}) {
            CHECK(!tick(*app, store).has_value());
            CHECK(!pressed(*app, "newer"));
        }
    }
    next->run_frames(1);
    press(*next, "walk");
    bool told = false;
    for (int i = 0; i < 4; i += 1) {
        CHECK(!tick(*next, store).has_value());
        told = told || pressed(*next, "newer");
        CHECK(!pressed(*next, "saved"));
    }
    CHECK(told);
}

TEST_CASE("saved_game: what cannot be kept is said") {
    Stubborn store;
    const auto played = make_app();
    play_and_save(*played, store, 3);
    CHECK(!tick(*played, store).has_value());
    played->run_frames(2);
    CHECK(pressed(*played, "failed"));
}

TEST_CASE("saved_game: a damaged one, a newer one, and the one before to fall back on") {
    ge::app::MemoryStore memory;
    const auto played = make_app();
    play_and_save(*played, memory, 3);
    const std::vector<std::byte> good = memory.read().front();
    std::vector<std::byte> damaged = good;
    damaged.resize(good.size() / 2U);
    std::vector<std::byte> from_later = good;
    from_later[8] = std::byte{200};

    const auto said = [](Stubborn& store, const std::string& action) {
        const auto title = at_the_title();
        static_cast<void>(tick(*title, store));
        title->run_frames(2);
        return pressed(*title, action);
    };
    Stubborn store;
    store.kept = {damaged};
    CHECK(said(store, "unreadable"));
    store.kept = {damaged, good};
    CHECK(said(store, "save_found"));
    store.kept = {from_later, good};
    CHECK(said(store, "newer"));
}

TEST_CASE("saved_game: a play of another edition of the game is refused, and said") {
    const auto keep = [](std::uint32_t edition) {
        ge::app::MemoryStore memory;
        const auto played = make_app();
        played->world().resource<ge::app::SavedGame>()->edition = edition;
        play_and_save(*played, memory, 3);
        return memory.read().front();
    };
    const auto says = [](std::vector<std::vector<std::byte>> kept, std::uint32_t edition,
                         const std::string& action, bool has_words = true) {
        Stubborn store;
        store.kept = std::move(kept);
        const auto title = at_the_title();
        title->world().resource<ge::app::SavedGame>()->edition = edition;
        if (!has_words) {
            title->world().each<saved_game::Load>(
                [](ge::ecs::Entity, saved_game::Load& load) { load.older = 0xFFFFFFFFU; });
        }
        static_cast<void>(tick(*title, store));
        title->run_frames(2);
        const bool said = pressed(*title, action);
        press(*title, "load_now");
        return said && tick(*title, store).has_value() == (action == "save_found");
    };
    CHECK(says({keep(2U)}, 2U, "save_found"));
    CHECK(says({keep(0U)}, 2U, "older"));
    CHECK(says({keep(1U)}, 2U, "older"));
    CHECK(says({keep(1U)}, 2U, "unreadable", false)); // the game has no word for it
    CHECK(says({keep(3U), keep(2U)}, 2U, "newer"));
    CHECK(says({keep(1U), keep(2U)}, 2U, "save_found"));
    CHECK(says({keep(3U)}, 0U, "save_found")); // this game takes them all
    std::vector<std::byte> damaged = keep(2U);
    damaged.resize(damaged.size() / 2U);
    CHECK(says({damaged}, 2U, "unreadable"));
    // What is taken up is the copy alone, that a play can go on from.
    ge::app::MemoryStore memory;
    memory.write(keep(2U));
    const auto title = at_the_title();
    title->world().resource<ge::app::SavedGame>()->edition = 2U;
    press(*title, "load_now");
    const auto copy = tick(*title, memory);
    const auto next = make_app();
    REQUIRE((copy.has_value() && ge::app::take_up(*next, *title, *copy)));
    CHECK(next->world().count<saved_game::Save>() == 1U);
}

TEST_CASE("saved_game: a copy that cannot be taken up leaves the play as it is") {
    const auto title = at_the_title();
    const auto next = at_the_title();
    const std::vector<std::byte> nothing(40U);
    CHECK(!ge::app::take_up(*next, *title, nothing));
    title->run_frames(2);
    CHECK(pressed(*title, "unreadable"));
}
