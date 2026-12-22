#include "ge/app/time.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/wind3d/breeze.hpp"
#include "ge/mod/wind3d/wind3d.gen.hpp"

namespace ge::mod::wind3d {

void blow(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    const float seconds = static_cast<float>(time->tick) * time->fixed_delta;
    const Breeze breeze = breeze_of(world);
    bool found = false;
    world.each<Wind>([&](ecs::Entity /*entity*/, Wind& wind) {
        // Only the oldest one blows.
        wind.now = found ? 0.0F : breeze.strength(Vec3{}, seconds);
        found = true;
    });
}

} // namespace ge::mod::wind3d
