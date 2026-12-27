#pragma once

// How the key of a control reads to the player, for a menu of controls and for any text that names
// a key: the player may have changed it.

#include "ge/app/lists.hpp"
#include "ge/app/settings.hpp"
#include "ge/app/text.hpp"

#include <string>
#include <string_view>

namespace ge::app {

/// The game's text named `name`, in the language in use; nothing when it has none (or it is empty).
[[nodiscard]] std::string_view text_named(const ListNames& lists, const TextTable* table,
                                          std::string_view name);

/// What drives the control `control` (see `control_name`), as a player reads it: each of its keys
/// and buttons as the game's text "input.<kind>.<name>" ("input.key.space": "Space"), else its
/// name in capitals, separated by " / ", three at most. While the host waits for its new key, the
/// game's text "input.waiting" (else "..."). Empty for a control the host does not know.
[[nodiscard]] std::string control_label(const ListNames& lists, const TextTable* table,
                                        const Settings& settings, std::string_view control);

/// `words` with each {key:<control>} replaced by `control_label`: "{key:jump}", and "{key:move_x-}"
/// for the negative side of an axis. Unchanged without the names of the lists or the settings.
[[nodiscard]] std::string with_keys(std::string words, const ListNames* lists,
                                    const TextTable* table, const Settings* settings);

} // namespace ge::app
