#include "ge/app/time.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/collision2d/segment.hpp"
#include "ge/mod/collision2d/sides.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <vector>

namespace ge::mod::collision2d {

namespace {

float length(float dx, float dy) {
    return std::sqrt(dx * dx + dy * dy);
}

/// The point of the segment (ax, ay)-(bx, by) closest to (px, py).
void closest_on_segment(float ax, float ay, float bx, float by, float px, float py, float& qx,
                        float& qy) {
    const float dx = bx - ax;
    const float dy = by - ay;
    const float squared = dx * dx + dy * dy;
    const float t =
        squared > 0.0F ? std::clamp(((px - ax) * dx + (py - ay) * dy) / squared, 0.0F, 1.0F) : 0.0F;
    qx = ax + dx * t;
    qy = ay + dy * t;
}

/// A Shape that is on, and where it is (its ends, for a segment).
struct Placed {
    float x = 0.0F;
    float y = 0.0F;
    const Shape* shape = nullptr;
    Segment ends{};
};

/// A box: its middle, where its middle was a tick ago, and its half sizes.
struct Box {
    float x = 0.0F;
    float y = 0.0F;
    float before_x = 0.0F;
    float before_y = 0.0F;
    float half_w = 0.0F;
    float half_h = 0.0F;
};

/// The way out of a disc for a box that went through its edge this tick, or false when it does
/// not touch it or was already inside (a disc keeps what it closed on).
bool out_of_disc(const Placed& at, const Box& box, float& push_x, float& push_y, bool& handled) {
    const Shape& shape = *at.shape;
    handled = true;
    if (length(box.before_x - at.x, box.before_y - at.y) < shape.radius) {
        return false; // inside: the disc keeps it, it does not push it out
    }
    if (length(box.x - at.x, box.y - at.y) < shape.radius) {
        // Went through the edge this tick: back out along the way it came in.
        const float dx = box.before_x - at.x;
        const float dy = box.before_y - at.y;
        const float from = length(dx, dy);
        const float out = shape.radius + box.half_h;
        push_x = at.x + dx / from * out - box.x;
        push_y = at.y + dy / from * out - box.y;
        return true;
    }
    handled = false; // outside, near its edge: as for a segment, from the nearest point
    return false;
}

/// The way out of a shape for a box: the push, or false when it does not touch it.
bool push_of(const Placed& at, const Box& box, float& push_x, float& push_y) {
    const Shape& shape = *at.shape;
    float qx = at.x; // the point of the shape nearest to the box
    float qy = at.y;
    float reach = shape.radius;
    if (shape.round) {
        bool handled = false;
        const bool pushed = out_of_disc(at, box, push_x, push_y, handled);
        if (handled) {
            return pushed;
        }
    } else {
        closest_on_segment(at.ends.start_x, at.ends.start_y, at.ends.end_x, at.ends.end_y, box.x,
                           box.y, qx, qy);
        reach = shape.thickness / 2.0F;
    }
    // The point of the box nearest to that point.
    const float px = std::clamp(qx, box.x - box.half_w, box.x + box.half_w);
    const float py = std::clamp(qy, box.y - box.half_h, box.y + box.half_h);
    const float dx = px - qx;
    const float dy = py - qy;
    const float distance = length(dx, dy);
    if (distance >= reach) {
        return false;
    }
    if (distance > 0.0F) {
        push_x = dx / distance * (reach - distance);
        push_y = dy / distance * (reach - distance);
        return true;
    }
    // The shape's point is inside the box: out by the shortest way, along y first.
    push_x = 0.0F;
    push_y = (box.y < qy ? -1.0F : 1.0F) * (box.half_h - std::abs(box.y - qy) + reach);
    return true;
}

void stop(transform2d::Velocity& velocity, float push_x, float push_y, Blocked* blocked,
          const transform2d::Frame& frame) {
    const float distance = length(push_x, push_y);
    const float nx = push_x / distance;
    const float ny = push_y / distance;
    const float into = velocity.x * nx + velocity.y * ny;
    if (into < 0.0F) {
        velocity.x -= into * nx;
        velocity.y -= into * ny;
    }
    if (blocked == nullptr) {
        return;
    }
    note_side(*blocked, frame, nx, ny);
}

/// Lifts a box that came against the side of a shape onto it when its top is no more than climb
/// above the box's feet (as little as it takes); false when it is higher.
bool step_up(const Placed& at, const Box& box, float climb, transform2d::Position& position) {
    if (climb <= 0.0F) {
        return false;
    }
    float push_x = 0.0F;
    float push_y = 0.0F;
    const int steps = static_cast<int>(std::floor(climb));
    for (int step = 1; step <= steps; step += 1) {
        const auto lift = static_cast<float>(step);
        Box raised = box;
        raised.y -= lift;
        raised.before_y -= lift;
        if (push_of(at, raised, push_x, push_y)) {
            continue;
        }
        float low = lift;
        float high = lift - 1.0F;
        for (int round = 0; round < 10; round += 1) {
            const float middle = (low + high) / 2.0F;
            raised.y = box.y - middle;
            raised.before_y = box.before_y - middle;
            (push_of(at, raised, push_x, push_y) ? high : low) = middle;
        }
        position.y -= low;
        return true;
    }
    return false;
}

std::vector<Placed> shapes_on(ecs::World& world) {
    std::vector<Placed> on;
    world.each<const Shape, const transform2d::Position>(
        [&](ecs::Entity entity, const Shape& shape, const transform2d::Position& at) {
            if (shape.on) {
                on.push_back(Placed{at.x, at.y, &shape, segment_of(world, entity, shape, at)});
            }
        });
    return on;
}

} // namespace

void shapes(ecs::World& world) {
    const std::vector<Placed> on = shapes_on(world);
    if (on.empty()) {
        return;
    }
    const float tick = world.resource<app::Time>()->fixed_delta *
                       world.resource<transform2d::Params>()->speed_scale;
    const float climb = world.resource<Params>()->climb;
    world.each<const Body, const Collider, transform2d::Position, transform2d::Velocity>(
        [&](ecs::Entity entity, const Body&, const Collider& collider,
            transform2d::Position& position, transform2d::Velocity& velocity) {
            const auto* own = world.get<transform2d::SpeedScale>(entity);
            const float step = tick * (own == nullptr ? 1.0F : own->factor);
            for (const Placed& at : on) {
                float push_x = 0.0F;
                float push_y = 0.0F;
                const Box box{position.x,
                              position.y,
                              position.x - velocity.x * step,
                              position.y - velocity.y * step,
                              collider.width / 2.0F,
                              collider.height / 2.0F};
                if ((collider.mask & at.shape->layer) == 0U || !push_of(at, box, push_x, push_y)) {
                    continue;
                }
                auto* blocked = world.get<Blocked>(entity);
                if (std::abs(push_x) > std::abs(push_y) && velocity.y >= 0.0F &&
                    step_up(at, box, climb, position)) {
                    // Up onto it, as onto a low step: it stands there.
                    velocity.y = 0.0F;
                    if (blocked != nullptr) {
                        blocked->below = true;
                    }
                    continue;
                }
                position.x += push_x;
                position.y += push_y;
                stop(velocity, push_x, push_y, blocked, sides_frame(world, entity));
            }
        });
}

} // namespace ge::mod::collision2d
