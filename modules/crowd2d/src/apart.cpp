#include "ge/core/math.hpp"
#include "ge/mod/crowd2d/crowd2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace ge::mod::crowd2d {

namespace {

/// A body of the crowd, where it was when the tick began, and where the others push it.
struct Member {
    ecs::Entity entity;
    float x = 0.0F;
    float y = 0.0F;
    float radius = 0.0F;
    float push = 0.0F;
    float weight = 1.0F;
    std::uint32_t group = 0;
    float move_x = 0.0F;
    float move_y = 0.0F;

    [[nodiscard]] float left() const { return x - radius; }
};

std::vector<Member> members_of(ecs::World& world) {
    std::vector<Member> members;
    members.reserve(world.count<Apart>());
    world.each<const Apart, const transform2d::Position>(
        [&](ecs::Entity entity, const Apart& apart, const transform2d::Position& position) {
            if (apart.radius > 0.0F && !world.has<transform2d::Disabled>(entity)) {
                members.push_back({entity, position.x, position.y, apart.radius,
                                   std::clamp(apart.push, 0.0F, 1.0F),
                                   std::max(apart.weight, 1e-3F), apart.group, 0.0F, 0.0F});
            }
        });
    // From left to right (ties: oldest place first), so that only near bodies are compared.
    std::ranges::sort(members, [](const Member& a, const Member& b) {
        return a.left() != b.left() ? a.left() < b.left() : a.entity.index() < b.entity.index();
    });
    return members;
}

/// Adds to both bodies the share of their overlap that each makes up.
void part(Member& a, Member& b) {
    float dx = b.x - a.x;
    float dy = b.y - a.y;
    const float reach = a.radius + b.radius;
    const float squared = dx * dx + dy * dy;
    if (squared >= reach * reach) {
        return;
    }
    float distance = std::sqrt(squared);
    if (distance < 1e-3F) {
        // In the same place: any direction will do, as long as it is the same on every run.
        const auto turn = static_cast<float>(a.entity.index() % 16U) * 0.39269908F;
        dx = math::cos(turn);
        dy = math::sin(turn);
        distance = 1.0F;
    }
    const float overlap = (reach - std::sqrt(squared)) / distance;
    const float share_a = b.weight / (a.weight + b.weight);
    a.move_x -= dx * overlap * share_a * a.push;
    a.move_y -= dy * overlap * share_a * a.push;
    b.move_x += dx * overlap * (1.0F - share_a) * b.push;
    b.move_y += dy * overlap * (1.0F - share_a) * b.push;
}

} // namespace

void keep_apart(ecs::World& world) {
    std::vector<Member> members = members_of(world);
    for (std::size_t i = 0; i < members.size(); ++i) {
        Member& a = members[i];
        const float right = a.x + a.radius;
        for (std::size_t j = i + 1; j < members.size() && members[j].left() < right; ++j) {
            if ((a.group & members[j].group) != 0U) {
                part(a, members[j]);
            }
        }
    }
    for (const Member& member : members) {
        const float length = math::hypot(member.move_x, member.move_y);
        if (length <= 0.0F) {
            continue;
        }
        // Never more than its own size in a tick: a body in the middle of a heap is not thrown out.
        const float kept = std::min(1.0F, member.radius / length);
        auto* position = world.get<transform2d::Position>(member.entity);
        position->x += member.move_x * kept;
        position->y += member.move_y * kept;
    }
}

} // namespace ge::mod::crowd2d
