#include "ge/app/saved_game.hpp"

#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/saved_game/saved_game.gen.hpp"

#include <cstdint>
#include <utility>
#include <vector>

namespace ge::mod::saved_game {

namespace {

using app::SavedGameAnswer;

constexpr std::uint32_t nothing = 0xFFFFFFFFU; ///< An action left out.

/// The actions of the game, by their place in its list; a place left at none names nothing.
struct Buttons {
    app::Actions* actions;
    const app::ActionNames* names;

    [[nodiscard]] bool pressed(std::uint32_t action) const {
        return action < names->names.size() && actions->pressed(names->names[action]);
    }
    void press(std::uint32_t action) const {
        if (action < names->names.size()) {
            actions->raise(names->names[action]);
        }
    }
};

void tell(ecs::World& world, const Buttons& buttons, SavedGameAnswer answer) {
    world.each<Save>([&buttons, answer](ecs::Entity, Save& save) {
        if (!save.asked) {
            return;
        }
        if (answer == SavedGameAnswer::Saved) {
            buttons.press(save.saved);
        } else if (answer == SavedGameAnswer::Failed) {
            buttons.press(save.failed);
        } else if (answer == SavedGameAnswer::TakenUp) {
            buttons.press(save.taken_up);
        } else {
            return;
        }
        save.asked = false;
    });
    world.each<const Load>([&buttons, answer](ecs::Entity, const Load& load) {
        if (answer == SavedGameAnswer::Found) {
            buttons.press(load.found);
        } else if (answer == SavedGameAnswer::Unreadable) {
            buttons.press(load.unreadable);
        } else if (answer == SavedGameAnswer::Older) {
            buttons.press(load.older == nothing ? load.unreadable : load.older);
        } else if (answer == SavedGameAnswer::Newer) {
            buttons.press(load.newer);
        }
    });
}

} // namespace

void ask(ecs::World& world) {
    auto* game = world.resource<app::SavedGame>();
    const Buttons buttons{world.resource<app::Actions>(), world.resource<app::ActionNames>()};
    if (game == nullptr || buttons.actions == nullptr || buttons.names == nullptr) {
        return;
    }
    for (const SavedGameAnswer answer : std::exchange(game->answers, {})) {
        tell(world, buttons, answer);
    }
    world.each<Save>([&buttons, game](ecs::Entity, Save& save) {
        if (buttons.pressed(save.action)) {
            save.asked = true;
            game->save = true;
        }
    });
    world.each<Load>([&buttons, game](ecs::Entity, Load& load) {
        game->look = game->look || !std::exchange(load.looked, true);
        game->load = game->load || buttons.pressed(load.action);
    });
}

} // namespace ge::mod::saved_game
