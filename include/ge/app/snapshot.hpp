#pragma once

#include "ge/app/app.hpp"

#include <cstddef>
#include <cstdint>
#include <span>
#include <string>
#include <vector>

namespace ge::app {

/// A copy of the world of a running game, as bytes: what a saved game, a player who joins or a
/// test that starts from the middle is made of (ADR 0026).
///
/// It holds the entities (their links stay right), the components of the installed modules, and
/// the resources that say they are saved (`SavedState`). Everything is written under its name:
/// a component or a field that was added since takes its default, one that is gone is left out, and
/// a field that named an item gone from its list names nothing.
struct Snapshot {
    std::vector<std::byte> bytes;
    /// What the copy could not hold: a component no module declares, a resource that cannot be
    /// written or that nothing would read back. Empty for a full copy.
    std::vector<std::string> problems;

    [[nodiscard]] bool ok() const noexcept { return problems.empty(); }
};

/// Copies the world of `app`. To be called between two frames.
[[nodiscard]] Snapshot take_snapshot(const App& app);

/// Why a copy cannot be used.
enum class SnapshotRefusal : std::uint8_t { None, Damaged, Newer, TooOld };

/// Whether the copy is whole and of a version this program reads. Cheap: nothing is made of it, so
/// `restore_snapshot` may still refuse it.
[[nodiscard]] SnapshotRefusal check_snapshot(std::span<const std::byte> bytes);

struct SnapshotRead {
    /// Why the copy cannot be used, for whoever plays; empty when it was put back.
    std::string error;
    /// What the copy has and this game no longer does, one line each.
    std::vector<std::string> notes;

    [[nodiscard]] bool ok() const noexcept { return error.empty(); }
};

/// Puts a copy back: the entities, the components and the saved resources of `app` are replaced.
/// The modules the game uses must be installed. The copy is read and checked whole first: when it
/// cannot be used (it is damaged, cut short, or of a version too old or too new), `app` is left
/// as it was. To be called between two frames.
[[nodiscard]] SnapshotRead restore_snapshot(App& app, std::span<const std::byte> bytes);

} // namespace ge::app
