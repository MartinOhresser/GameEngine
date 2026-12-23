#pragma once

#include "ge/app/app.hpp"
#include "ge/core/hash.hpp"
#include "ge/core/state.hpp"

#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>
#include <utility>
#include <vector>

namespace ge::app {

/// What became of what a game asked about its saved game.
enum class SavedGameAnswer : std::uint8_t {
    Found,      ///< there is one, and it can be taken up
    Missing,    ///< there is none
    Unreadable, ///< there is one, but it is damaged
    Older,      ///< it was written by a version of the game too old to go on with
    Newer,      ///< it was written by a newer version of the game
    Saved,
    Failed,  ///< it could not be written
    TakenUp, ///< this play is the saved one, that goes on from here
};

/// The saved game: a whole play, kept from one run of the program to the next (`SaveData` keeps a
/// few numbers, whatever the play). A game only asks, by setting `look`, `save` or `load`; the
/// program that runs it does it between two frames and leaves `answers` (`serve_saved_game`).
/// Where it is kept belongs to that program. The module `saved_game` turns all this into actions.
struct SavedGame {
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    bool look = false; ///< asks whether there is one
    bool save = false; ///< asks for the play to be saved as it is
    bool load = false; ///< asks for the saved play to replace this one
    std::vector<SavedGameAnswer> answers;
    /// Which plays go on in this game (`save_edition` of its manifest): one saved with another
    /// number is refused, older or newer. Zero: every play that can be read.
    std::uint32_t edition = 0U;

    void hash(Hasher& /*hasher*/) const noexcept {}
};

/// Where the program that runs a game keeps its saved game.
class SavedGameStore {
public:
    SavedGameStore() = default;
    SavedGameStore(const SavedGameStore&) = delete;
    SavedGameStore& operator=(const SavedGameStore&) = delete;
    SavedGameStore(SavedGameStore&&) = delete;
    SavedGameStore& operator=(SavedGameStore&&) = delete;
    virtual ~SavedGameStore() = default;

    /// What is kept, the latest first, then the ones before it to fall back on.
    [[nodiscard]] virtual std::vector<std::vector<std::byte>> read() = 0;

    /// Starts to keep `bytes`; it may end later, so as not to hold a frame back.
    virtual void write(std::vector<std::byte> bytes) = 0;

    /// Whether what `write` started is kept, once it is known (then nothing again).
    [[nodiscard]] virtual std::optional<bool> written() = 0;
};

/// Keeps a saved game in memory: for a test, or a scenario.
class MemoryStore final : public SavedGameStore {
public:
    [[nodiscard]] std::vector<std::vector<std::byte>> read() override {
        return kept_.empty() ? std::vector<std::vector<std::byte>>{}
                             : std::vector<std::vector<std::byte>>{kept_};
    }
    void write(std::vector<std::byte> bytes) override {
        kept_ = std::move(bytes);
        written_ = true;
    }
    [[nodiscard]] std::optional<bool> written() override {
        return std::exchange(written_, std::nullopt);
    }

private:
    std::vector<std::byte> kept_;
    std::optional<bool> written_;
};

/// Does what the game asked about its saved game, and answers it. To be called between two frames.
/// Returns the copy of the world the game asked to take up, if there is a good one: the caller
/// starts the game again and gives it to `take_up`.
[[nodiscard]] std::optional<std::vector<std::byte>> serve_saved_game(App& app,
                                                                     SavedGameStore& store);

/// Puts the copy of a world in `next`, a game that was just set up and has not run yet, in place of
/// `app`, which it leaves as it is. `next` gets what belongs to the program (the save data, the
/// options, the size of the view), what was held when the game was saved is let go, and it is told
/// that it was taken up. False when the copy cannot be used: `app` is then told so, and goes on.
[[nodiscard]] bool take_up(App& next, App& app, std::span<const std::byte> bytes);

} // namespace ge::app
