#pragma once

#include "ge/core/hash.hpp"
#include "ge/core/state.hpp"

#include <cstdint>
#include <vector>

namespace ge::app {

/// A game asks to stop (a Quit button, a menu entry): a system sets `requested`,
/// and whatever runs the game reads it after each frame. A player of the game
/// closes it; a launcher goes back to its list. The simulation does not stop by
/// itself, and the request is not part of the world's state.
struct QuitRequest {
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    bool requested = false;
};

/// A game asks for the pointer to be captured (a view turned by the mouse): while `wanted`, a
/// host with a mouse hides the pointer, keeps it in the window and reports only how it moves
/// ("mouse:dx", "mouse:dy"); it lets it go as soon as `wanted` is false again (a menu opens). A
/// system sets it every frame; hosts without a mouse ignore it. It is not part of the world's
/// state.
struct PointerCapture {
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    bool wanted = false;

    void hash(Hasher& /*hasher*/) const noexcept {}
};

/// One thing a game wants from its host, as a command and a number.
struct HostRequest {
    /// The command: its index in the game's `host_command` list.
    std::uint32_t command = 0;
    std::uint32_t argument = 0;
};

/// What the game asks of the program that runs it (play another game, export
/// one): the game only leaves requests, and the host reads and clears them
/// between frames. The game decides nothing about what a command does.
struct HostRequests {
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    std::vector<HostRequest> pending;
};

/// What the host tells the game about itself. A mobile host closes applications
/// by itself (a "Quit" button is useless there, and iOS forbids it).
struct HostInfo {
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    bool mobile = false;
};

} // namespace ge::app
