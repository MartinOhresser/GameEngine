#include "ge/app/saved_game.hpp"

#include "ge/app/host.hpp"
#include "ge/app/input.hpp"
#include "ge/app/runtime_lists.hpp"
#include "ge/app/save.hpp"
#include "ge/app/settings.hpp"
#include "ge/app/snapshot.hpp"
#include "ge/app/viewport.hpp"

#include <algorithm>
#include <array>
#include <iterator>
#include <span>

namespace ge::app {

namespace {

/// What comes before the copy of the world when the game gives its plays an edition: this mark,
/// then the number, the lowest byte first. A game that gives none keeps the copy alone, and a copy
/// alone is of edition zero.
constexpr std::array<char, 8> edition_mark{'G', 'E', 'P', 'L', 'A', 'Y', 'E', 'D'};
constexpr std::size_t edition_size = edition_mark.size() + sizeof(std::uint32_t);

std::vector<std::byte> with_edition(std::vector<std::byte> copy, std::uint32_t edition) {
    if (edition == 0U) {
        return copy;
    }
    std::vector<std::byte> bytes;
    bytes.reserve(edition_size + copy.size());
    std::ranges::copy(std::as_bytes(std::span(edition_mark)), std::back_inserter(bytes));
    for (std::uint32_t shift = 0U; shift < 32U; shift += 8U) {
        bytes.push_back(static_cast<std::byte>((edition >> shift) & 0xFFU));
    }
    bytes.insert(bytes.end(), copy.begin(), copy.end());
    return bytes;
}

/// Takes the edition off what is kept: the copy of the world is left.
std::uint32_t take_edition(std::vector<std::byte>& kept) {
    const std::span<const std::byte> bytes(kept);
    if (kept.size() < edition_size || !std::ranges::equal(bytes.first(edition_mark.size()),
                                                          std::as_bytes(std::span(edition_mark)))) {
        return 0U;
    }
    std::uint32_t edition = 0U;
    for (std::size_t i = 0U; i < sizeof(std::uint32_t); i += 1U) {
        edition |= std::to_integer<std::uint32_t>(bytes[edition_mark.size() + i]) << (8U * i);
    }
    kept.erase(kept.begin(), kept.begin() + static_cast<std::ptrdiff_t>(edition_size));
    return edition;
}

SavedGameAnswer answer_of(SnapshotRefusal refusal) {
    switch (refusal) {
    case SnapshotRefusal::None:
        return SavedGameAnswer::Found;
    case SnapshotRefusal::Newer:
        return SavedGameAnswer::Newer;
    case SnapshotRefusal::TooOld:
        return SavedGameAnswer::Older;
    case SnapshotRefusal::Damaged:
        break;
    }
    return SavedGameAnswer::Unreadable;
}

/// Whether one that is kept can be taken up by a game of this edition; leaves its copy alone.
SavedGameAnswer look_at(std::vector<std::byte>& kept, std::uint32_t edition) {
    const std::uint32_t written = take_edition(kept);
    const SavedGameAnswer copy = answer_of(check_snapshot(kept));
    if (edition == 0U || copy != SavedGameAnswer::Found || written == edition) {
        return copy;
    }
    return written < edition ? SavedGameAnswer::Older : SavedGameAnswer::Newer;
}

/// The latest copy that can be used, or what to say when there is none.
std::pair<std::optional<std::vector<std::byte>>, SavedGameAnswer> best_of(SavedGameStore& store,
                                                                          std::uint32_t edition) {
    std::vector<std::vector<std::byte>> kept = store.read();
    if (kept.empty()) {
        return {std::nullopt, SavedGameAnswer::Missing};
    }
    const SavedGameAnswer latest = look_at(kept.front(), edition);
    if (latest == SavedGameAnswer::Newer) {
        return {std::nullopt, latest}; // an older one would hide the play of the newer version
    }
    if (latest == SavedGameAnswer::Found) {
        return {std::move(kept.front()), latest};
    }
    for (std::vector<std::byte>& bytes : std::span(kept).subspan(1U)) {
        if (look_at(bytes, edition) == SavedGameAnswer::Found) {
            return {std::move(bytes), SavedGameAnswer::Found};
        }
    }
    return {std::nullopt, latest};
}

template <typename... Rs>
void hand_over(const App& from, App& to) {
    const auto one = [&to]<typename R>(const R* kept) {
        if (kept != nullptr) {
            to.world().insert_resource(R(*kept));
        }
    };
    (one(from.world().resource<Rs>()), ...);
}

/// What was held when the game was saved is let go on the next tick: whoever plays now holds
/// nothing yet.
void let_go(App& app) {
    const auto* actions = app.world().resource<Actions>();
    auto* live = app.world().resource<LiveInput>();
    if (actions == nullptr || live == nullptr) {
        return;
    }
    for (const auto& [action, value] : actions->values()) {
        if (value != 0.0F) {
            live->set(action, 0.0F);
        }
    }
}

} // namespace

std::optional<std::vector<std::byte>> serve_saved_game(App& app, SavedGameStore& store) {
    auto* asked = app.world().resource<SavedGame>();
    if (asked == nullptr) {
        return std::nullopt;
    }
    if (const std::optional<bool> kept = store.written(); kept.has_value()) {
        asked->answers.push_back(*kept ? SavedGameAnswer::Saved : SavedGameAnswer::Failed);
    }
    if (std::exchange(asked->save, false)) {
        Snapshot copy = take_snapshot(app);
        if (copy.ok()) {
            store.write(with_edition(std::move(copy.bytes), asked->edition));
        } else {
            asked->answers.push_back(SavedGameAnswer::Failed);
        }
    }
    if (std::exchange(asked->look, false)) {
        asked->answers.push_back(best_of(store, asked->edition).second);
    }
    if (std::exchange(asked->load, false)) {
        auto [bytes, answer] = best_of(store, asked->edition);
        if (bytes.has_value()) {
            return std::move(bytes);
        }
        asked->answers.push_back(answer);
    }
    return std::nullopt;
}

bool take_up(App& next, App& app, std::span<const std::byte> bytes) {
    if (!restore_snapshot(next, bytes).ok()) {
        if (auto* asked = app.world().resource<SavedGame>(); asked != nullptr) {
            asked->answers.push_back(SavedGameAnswer::Unreadable);
        }
        return false;
    }
    hand_over<SaveData, Settings, RuntimeLists, HostInfo, Viewport>(app, next);
    let_go(next);
    if (auto* asked = next.world().resource<SavedGame>(); asked != nullptr) {
        asked->answers.push_back(SavedGameAnswer::TakenUp);
    }
    return true;
}

} // namespace ge::app
