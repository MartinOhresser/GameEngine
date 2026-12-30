#pragma once

#include "ge/game/runtime.hpp"

#include <iosfwd>
#include <span>

namespace ge::runner {

/// `gerun GAME.json --play [--scene NAME]`: plays the game as another program tells it, one command
/// a line of `in`, one answer a command in `out` (flushed). That program looks, decides and goes
/// on, without starting the game again each time: a bot, a script that writes a scenario.
///
///   set ACTION VALUE   gives this value to the action, from the next tick on
///   run N [FIELD...]   runs N ticks; with fields (entity.module.Component.field), one line a tick:
///                      its number (the ticks played by then) and the value of each
///   see FIELD...       one such line, now
///
/// `run` without fields answers the number of ticks played. A field that is not there (its entity
/// is gone) is "none"; a line that is not understood is answered by "error" and why. Ends with
/// the input. A play that is saved is kept in memory, for this run only. The tick of a scenario's
/// input is the number of ticks played when it was `set`. Returns false, with the problems in
/// `err`, if the game cannot start.
bool play_commands(const game::Game& game, std::span<const game::ModuleEntry> modules,
                   std::istream& in, std::ostream& out, std::ostream& err);

} // namespace ge::runner
