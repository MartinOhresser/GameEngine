#include "ge/app/time.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <cmath>
#include <cstdint>
#include <vector>

namespace ge::mod::collision2d {

namespace {

/// How far from the top its feet may be and still rest on it.
constexpr float touching = 1.5F;

/// A Carries that has moved: where its top was, and how far it went.
struct Moved {
    ecs::Entity entity;
    float left = 0.0F; ///< Its edges and its top, the tick before.
    float right = 0.0F;
    float top = 0.0F;
    float dx = 0.0F;
    float dy = 0.0F;
    std::uint32_t layer = 0;
};

/// The carriers that moved since the last tick; each remembers where it is now.
std::vector<Moved> moved_since(ecs::World& world) {
    std::vector<Moved> moved;
    world.each<Carries, const Collider, const transform2d::Position>(
        [&moved](ecs::Entity entity, Carries& carries, const Collider& collider,
                 const transform2d::Position& at) {
            const float dx = at.x - carries.last_x;
            const float dy = at.y - carries.last_y;
            const bool went = carries.known && collider.solid && (dx != 0.0F || dy != 0.0F) &&
                              std::abs(dx) <= carries.most && std::abs(dy) <= carries.most;
            if (went) {
                moved.push_back(Moved{entity, carries.last_x - collider.width / 2.0F,
                                      carries.last_x + collider.width / 2.0F,
                                      carries.last_y - collider.height / 2.0F, dx, dy,
                                      collider.layer});
            }
            carries.last_x = at.x;
            carries.last_y = at.y;
            carries.known = true;
        });
    return moved;
}

} // namespace

void carry(ecs::World& world) {
    const std::vector<Moved> moved = moved_since(world);
    if (moved.empty()) {
        return;
    }
    const auto* time = world.resource<app::Time>();
    const float tick = time == nullptr ? 0.0F : time->fixed_delta;
    world.each<const Body, const Collider, transform2d::Position>(
        [&](ecs::Entity entity, const Body&, const Collider& collider,
            transform2d::Position& position) {
            const auto* velocity = world.get<transform2d::Velocity>(entity);
            // How far it fell this tick: gravity pulls it a little into what it stands on.
            const float fell = velocity != nullptr ? velocity->y * tick : 0.0F;
            if (fell < 0.0F) {
                return; // it is leaving: a jump
            }
            const float feet = position.y + collider.height / 2.0F;
            for (const Moved& under : moved) {
                const bool on = under.entity != entity && (collider.mask & under.layer) != 0U &&
                                position.x + collider.width / 2.0F > under.left &&
                                position.x - collider.width / 2.0F < under.right &&
                                feet >= under.top - touching && feet <= under.top + fell + touching;
                if (on) {
                    position.x += under.dx;
                    position.y += under.dy;
                    return; // one carrier at a time, the oldest
                }
            }
        });
}

} // namespace ge::mod::collision2d
