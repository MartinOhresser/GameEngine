#pragma once

#include "ge/app/input.hpp"
#include "ge/game/game.hpp"
#include "ge/game/runtime.hpp"

#include <cstdint>
#include <span>
#include <string>
#include <vector>

namespace ge::game {

/// Reads the text of a check ("hero.transform2d.Position.x > 100"). Returns an
/// error message, or an empty string when `out` was filled in. It only checks
/// the shape; what the names refer to is checked against the game.
[[nodiscard]] std::string parse_check(const std::string& text, Check& out);

/// A fingerprint as 16 lowercase hexadecimal digits, the form checks are written in.
[[nodiscard]] std::string format_fingerprint(std::uint64_t fingerprint);

struct ScenarioReport {
    std::string name;
    /// What went wrong, one line each; empty when the scenario passed.
    std::vector<std::string> failures;
    /// The world fingerprint after the last tick.
    std::uint64_t fingerprint = 0;

    [[nodiscard]] bool passed() const noexcept { return failures.empty(); }
};

/// What the scenario presses from its tick `done` on, for a game that is at its tick `now` then
/// (a saved game taken up in the middle is not at the tick of the scenario).
[[nodiscard]] app::ScriptedInput inputs_after(const ScenarioData& scenario, std::uint64_t done,
                                              std::uint64_t now);

/// Runs a scenario headless: starts the game, feeds the scripted inputs, runs
/// the ticks and evaluates the checks. The scenario then runs a second time,
/// stopped in the middle and taken up again by a new game from a copy of its world
/// (`app::take_snapshot`): it must end in the same state, which is how a loss of
/// determinism, or a state that a saved game would lose, shows up. The game that asks for it
/// (`app::SavedGame`) saves in memory and takes it up again: the ticks of the scenario go on.
[[nodiscard]] ScenarioReport run_scenario(const Game& game, const ScenarioData& scenario,
                                          std::span<const ModuleEntry> modules);

} // namespace ge::game
