#include "ge/app/saved_game.hpp"

#include "ge/app/host.hpp"
#include "ge/app/input.hpp"
#include "ge/app/runtime_lists.hpp"
#include "ge/app/save.hpp"
#include "ge/app/settings.hpp"
#include "ge/app/snapshot.hpp"
#include "ge/app/viewport.hpp"

namespace ge::app {

namespace {

SavedGameAnswer answer_of(SnapshotRefusal refusal) {
    switch (refusal) {
    case SnapshotRefusal::None:
        return SavedGameAnswer::Found;
    case SnapshotRefusal::Newer:
        return SavedGameAnswer::Newer;
    case SnapshotRefusal::Damaged:
    case SnapshotRefusal::TooOld:
        break;
    }
    return SavedGameAnswer::Unreadable;
}

/// The latest copy that can be used, or what to say when there is none.
std::pair<std::optional<std::vector<std::byte>>, SavedGameAnswer> best_of(SavedGameStore& store) {
    std::vector<std::vector<std::byte>> kept = store.read();
    if (kept.empty()) {
        return {std::nullopt, SavedGameAnswer::Missing};
    }
    const SavedGameAnswer latest = answer_of(check_snapshot(kept.front()));
    if (latest == SavedGameAnswer::Newer) {
        return {std::nullopt, latest}; // an older one would hide the play of the newer version
    }
    for (std::vector<std::byte>& bytes : kept) {
        if (check_snapshot(bytes) == SnapshotRefusal::None) {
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
            store.write(std::move(copy.bytes));
        } else {
            asked->answers.push_back(SavedGameAnswer::Failed);
        }
    }
    if (std::exchange(asked->look, false)) {
        asked->answers.push_back(best_of(store).second);
    }
    if (std::exchange(asked->load, false)) {
        auto [bytes, answer] = best_of(store);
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
