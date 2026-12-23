#pragma once

#include "ge/app/saved_game.hpp"

#include <atomic>
#include <cstddef>
#include <optional>
#include <string>
#include <thread>
#include <vector>

namespace ge::platform {

/// Keeps a saved game in a file, with the one before it beside (`<path>.previous`).
///
/// It is written under another name first (`<path>.new`), then takes the name of the old one: a
/// program stopped at any moment, or a disk that is full, leaves a whole saved game behind. The
/// writing happens beside the game, on a thread of its own where there are threads.
class SavedGameFile final : public app::SavedGameStore {
public:
    /// `path` is UTF-8; its folder is made when needed.
    explicit SavedGameFile(std::string path) : path_(std::move(path)) {}
    ~SavedGameFile() override { finish(); }
    SavedGameFile(const SavedGameFile&) = delete;
    SavedGameFile& operator=(const SavedGameFile&) = delete;
    SavedGameFile(SavedGameFile&&) = delete;
    SavedGameFile& operator=(SavedGameFile&&) = delete;

    [[nodiscard]] std::vector<std::vector<std::byte>> read() override;
    void write(std::vector<std::byte> bytes) override;
    [[nodiscard]] std::optional<bool> written() override;

    /// Waits until what is being written is.
    void finish();

private:
    std::string path_;
    std::thread writer_;
    std::atomic<bool> done_{false};
    bool good_ = false; ///< read once `done_` is true, or the thread was waited for
};

} // namespace ge::platform
