#include "ge/app/render.hpp"
#include "ge/app/spawn.hpp"
#include "ge/app/time.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/beam2d/beam2d.gen.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/sprite2d/layered.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/terrain2d/cells.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <numbers>
#include <vector>

namespace ge::mod::beam2d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;
constexpr float far = std::numeric_limits<float>::max();
/// How far past a surface a bounced ray starts again (so that it does not meet it at once).
constexpr float nudge = 0.05F;
constexpr float degrees = 180.0F / std::numbers::pi_v<float>;

struct Point {
    float x = 0.0F;
    float y = 0.0F;
};

/// What a stretch of ray meets first.
enum class Meets : std::uint8_t { Nothing, Mirror, Void, Thing, Ground };

struct Contact {
    float t = far;
    Meets what = Meets::Nothing;
    Point normal;
    ecs::Entity entity;
};

/// The whole path of a ray: its points (the first is where it leaves), and how it ends.
struct Path {
    std::vector<Point> points;
    float angle = 0.0F;
    float length = 0.0F;
    std::uint32_t bounced = 0U;
    Meets end = Meets::Nothing;
    ecs::Entity thing;
};

float dot(Point a, Point b) {
    return (a.x * b.x) + (a.y * b.y);
}

/// Where a ray from `from` along `way` (a length of 1) first enters the box, if it does (from
/// inside, nothing: the beam leaves what it starts in).
float box_hit(Point from, Point way, const transform2d::Position& at,
              const collision2d::Collider& box) {
    const float half_w = box.width * 0.5F;
    const float half_h = box.height * 0.5F;
    if (std::abs(from.x - at.x) <= half_w && std::abs(from.y - at.y) <= half_h) {
        return far;
    }
    float near_t = 0.0F;
    float far_t = far;
    const std::array<std::array<float, 4>, 2> axes{{{from.x, way.x, at.x - half_w, at.x + half_w},
                                                    {from.y, way.y, at.y - half_h, at.y + half_h}}};
    for (const auto& [start, step, low, high] : axes) {
        if (std::abs(step) < 1e-6F) {
            if (start < low || start > high) {
                return far;
            }
            continue;
        }
        const float a = (low - start) / step;
        const float b = (high - start) / step;
        near_t = std::max(near_t, std::min(a, b));
        far_t = std::min(far_t, std::max(a, b));
    }
    return near_t <= far_t ? near_t : far;
}

/// Where the ray meets a disc (from outside, its near side; from inside, its far side), with the
/// normal that sends it back.
Contact disc_hit(Point from, Point way, Point centre, float radius) {
    Contact contact;
    const Point off{from.x - centre.x, from.y - centre.y};
    const float b = dot(off, way);
    const float c = dot(off, off) - (radius * radius);
    const float discriminant = (b * b) - c;
    if (discriminant < 0.0F) {
        return contact;
    }
    const float root = std::sqrt(discriminant);
    const bool inside = c < 0.0F;
    const float t = inside ? -b + root : -b - root;
    if (t <= 0.0F) {
        return contact;
    }
    const Point at{from.x + (way.x * t), from.y + (way.y * t)};
    const float sign = inside ? -1.0F : 1.0F;
    contact.t = t;
    contact.what = Meets::Mirror;
    contact.normal = {sign * (at.x - centre.x) / radius, sign * (at.y - centre.y) / radius};
    return contact;
}

/// Where the ray crosses a segment, with the normal on the side it comes from.
Contact segment_hit(Point from, Point way, Point a, Point b) {
    Contact contact;
    const Point along{b.x - a.x, b.y - a.y};
    const float cross = (way.x * along.y) - (way.y * along.x);
    if (std::abs(cross) < 1e-6F) {
        return contact;
    }
    const Point to_a{a.x - from.x, a.y - from.y};
    const float t = ((to_a.x * along.y) - (to_a.y * along.x)) / cross;
    const float u = ((to_a.x * way.y) - (to_a.y * way.x)) / cross;
    if (t <= 0.0F || u < 0.0F || u > 1.0F) {
        return contact;
    }
    const float size = std::hypot(along.x, along.y);
    Point normal{-along.y / size, along.x / size};
    if (dot(normal, way) > 0.0F) {
        normal = {-normal.x, -normal.y};
    }
    contact.t = t;
    contact.what = Meets::Mirror;
    contact.normal = normal;
    return contact;
}

void keep_nearest(Contact& best, const Contact& found) {
    if (found.what != Meets::Nothing && found.t < best.t) {
        best = found;
    }
}

void meet_mirrors(ecs::World& world, const Beam& beam, Point from, Point way, Contact& best) {
    if (beam.mirrors == 0U) {
        return;
    }
    world.each<const collision2d::Shape, const transform2d::Position>(
        [&](ecs::Entity, const collision2d::Shape& shape, const transform2d::Position& at) {
            if (!shape.on || (shape.layer & beam.mirrors) == 0U) {
                return;
            }
            if (shape.round) {
                keep_nearest(best, disc_hit(from, way, Point{at.x, at.y}, shape.radius));
                return;
            }
            keep_nearest(best,
                         segment_hit(from, way, Point{at.x + shape.start_x, at.y + shape.start_y},
                                     Point{shape.end_x, shape.end_y}));
        });
}

void meet_things(ecs::World& world, ecs::Entity self, const Beam& beam, Point from, Point way,
                 Contact& best) {
    if ((beam.voids | beam.stops) == 0U) {
        return;
    }
    world.each<const collision2d::Collider, const transform2d::Position>(
        [&](ecs::Entity entity, const collision2d::Collider& box, const transform2d::Position& at) {
            const bool is_void = (box.layer & beam.voids) != 0U;
            if (entity == self || (!is_void && (box.layer & beam.stops) == 0U) ||
                world.has<transform2d::Disabled>(entity)) {
                return;
            }
            const float t = box_hit(from, way, at, box);
            if (t < best.t) {
                best.t = t;
                best.what = is_void ? Meets::Void : Meets::Thing;
                best.entity = entity;
            }
        });
}

/// The first solid cell of the ground along the ray, no further than `limit`.
void meet_ground(ecs::World& world, const Beam& beam, Point from, Point way, float limit,
                 Contact& best) {
    const auto* cells = world.resource<terrain2d::Cells>();
    if (beam.ground == 0U || cells == nullptr) {
        return;
    }
    for (const auto& [link, grid] : cells->grids) {
        if ((grid.layer & beam.ground) == 0U || grid.cell <= 0.0F) {
            continue;
        }
        const float step = grid.cell * 0.5F;
        const float until = std::min(limit, best.t);
        const auto steps = static_cast<std::int64_t>(std::ceil(until / step));
        for (std::int64_t index = 0; index < steps; index += 1) {
            const float t = static_cast<float>(index) * step;
            const float x = from.x + (way.x * t);
            const float y = from.y + (way.y * t);
            if (grid.at(grid.column_of(x), grid.row_of(y))) {
                best.t = t;
                best.what = Meets::Ground;
                break;
            }
        }
    }
}

Point way_of(ecs::World& world, const Beam& beam, const transform2d::Position& at) {
    if (beam.toward != none) {
        const ecs::Entity target = tag::find(world, beam.toward);
        const auto* there = target.is_null() ? nullptr : world.get<transform2d::Position>(target);
        if (there != nullptr) {
            const float dx = there->x - at.x;
            const float dy = there->y - at.y;
            const float size = std::hypot(dx, dy);
            if (size > 1e-3F) {
                return {dx / size, dy / size};
            }
        }
    }
    const float radians = beam.angle / degrees;
    return {std::cos(radians), std::sin(radians)};
}

/// Follows the ray from the entity's Position, stretch by stretch.
Path cast(ecs::World& world, ecs::Entity self, const Beam& beam, const transform2d::Position& at) {
    Path path;
    Point from{at.x, at.y};
    Point way = way_of(world, beam, at);
    path.angle = std::atan2(way.y, way.x) * degrees;
    path.points.push_back(from);
    float left = beam.range;
    while (left > 0.0F) {
        Contact best;
        meet_mirrors(world, beam, from, way, best);
        meet_things(world, self, beam, from, way, best);
        meet_ground(world, beam, from, way, left, best);
        const bool reached = best.what != Meets::Nothing && best.t <= left;
        const float t = reached ? best.t : left;
        const Point to{from.x + (way.x * t), from.y + (way.y * t)};
        path.points.push_back(to);
        path.length += t;
        left -= t;
        if (!reached) {
            path.end = Meets::Nothing;
            break;
        }
        if (best.what != Meets::Mirror || path.bounced >= beam.bounces) {
            path.end = best.what;
            path.thing = best.entity;
            break;
        }
        path.bounced += 1U;
        const float back = 2.0F * dot(way, best.normal);
        way = {way.x - (back * best.normal.x), way.y - (back * best.normal.y)};
        from = {to.x + (best.normal.x * nudge), to.y + (best.normal.y * nudge)};
    }
    return path;
}

float tick_of(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    const auto* params = world.resource<transform2d::Params>();
    return time == nullptr ? 0.0F
                           : time->fixed_delta * (params != nullptr ? params->speed_scale : 1.0F);
}

} // namespace

void shine(ecs::World& world) {
    const float tick = tick_of(world);
    struct Heating {
        ecs::Entity entity;
        float amount = 0.0F;
    };
    std::vector<Heating> heating;
    world.each<Beam, const transform2d::Position>(
        [&](ecs::Entity entity, Beam& beam, const transform2d::Position& at) {
            if (world.has<transform2d::Disabled>(entity)) {
                beam.length = 0.0F;
                beam.bounced = 0U;
                beam.hit = false;
                beam.vanished = false;
                beam.end_x = at.x;
                beam.end_y = at.y;
                return;
            }
            const Path path = cast(world, entity, beam, at);
            beam.angle = path.angle;
            beam.end_x = path.points.back().x;
            beam.end_y = path.points.back().y;
            beam.length = path.length;
            beam.bounced = path.bounced;
            beam.hit = path.end == Meets::Ground || path.end == Meets::Thing;
            beam.vanished = path.end == Meets::Void;
            if (path.end == Meets::Thing) {
                heating.push_back(Heating{path.thing, beam.heat * tick});
            }
        });
    for (const Heating& one : heating) {
        if (auto* heat = world.get<Heat>(one.entity); heat != nullptr) {
            heat->amount += one.amount;
        }
    }
}

void melt(ecs::World& world) {
    const float tick = tick_of(world);
    struct Burst {
        float x = 0.0F;
        float y = 0.0F;
        float radius = 0.0F;
        float heat = 0.0F;
    };
    std::vector<Burst> bursts;
    world.each<Blast, const transform2d::Position>(
        [&](ecs::Entity, Blast& blast, const transform2d::Position& at) {
            if (!blast.done) {
                blast.done = true;
                bursts.push_back(Burst{at.x, at.y, blast.radius, blast.heat});
            }
        });
    auto* commands = world.resource<ecs::Commands>();
    auto* requests = world.resource<app::SpawnRequests>();
    world.each<Heat, const transform2d::Position>(
        [&](ecs::Entity entity, Heat& heat, const transform2d::Position& at) {
            for (const Burst& burst : bursts) {
                const float apart = std::hypot(at.x - burst.x, at.y - burst.y);
                if (burst.radius > 0.0F && apart < burst.radius) {
                    heat.amount += burst.heat * (1.0F - (apart / burst.radius));
                }
            }
            heat.amount = std::max(heat.amount - (heat.cool * tick), 0.0F);
            if (heat.melts <= 0.0F || heat.amount < heat.melts || commands == nullptr) {
                return;
            }
            if (requests != nullptr && heat.prefab != none) {
                requests->spawn(heat.prefab, at.x, at.y);
            }
            heat.melts = 0.0F; // (once)
            commands->despawn(entity);
        });
}

void draw(ecs::World& world) {
    auto& draws = sprite2d::layered_draws(world);
    world.each<const Beam, const transform2d::Position>(
        [&](ecs::Entity entity, const Beam& beam, const transform2d::Position& at) {
            if (beam.atlas == none || world.has<transform2d::Disabled>(entity) ||
                world.has<transform2d::Hidden>(entity)) {
                return;
            }
            const Path path = cast(world, entity, beam, at);
            for (std::size_t i = 1; i < path.points.size(); i += 1) {
                const Point a = path.points[i - 1];
                const Point b = path.points[i];
                app::DrawCommand command;
                command.what = "sprite";
                command.atlas = static_cast<int>(beam.atlas);
                command.frame = beam.frame;
                command.x = (a.x + b.x) * 0.5F;
                command.y = (a.y + b.y) * 0.5F;
                command.width = std::hypot(b.x - a.x, b.y - a.y) + beam.thickness * 0.5F;
                command.height = beam.thickness;
                command.angle = std::atan2(b.y - a.y, b.x - a.x) * degrees;
                command.color = beam.color;
                command.lit = false;
                command.blend = beam.additive ? app::Blend::Add : app::Blend::Alpha;
                draws.add(beam.layer, command);
            }
            if (beam.flare > 0.0F && path.points.size() > 1U) {
                app::DrawCommand glow;
                glow.what = "glow";
                glow.x = path.points.back().x;
                glow.y = path.points.back().y;
                glow.size = beam.flare;
                glow.color = beam.color;
                glow.lit = false;
                glow.blend = app::Blend::Add;
                draws.add(beam.layer, glow);
            }
        });
}

} // namespace ge::mod::beam2d
