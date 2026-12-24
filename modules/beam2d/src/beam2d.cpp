#include "ge/app/render.hpp"
#include "ge/app/spawn.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/beam2d/beam2d.gen.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/collision2d/segment.hpp"
#include "ge/mod/sprite2d/layered.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/terrain2d/cells.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <iterator>
#include <limits>
#include <numbers>
#include <vector>

namespace ge::mod::beam2d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;
constexpr float far = std::numeric_limits<float>::max();
/// How far past a surface a bounced ray starts again (so that it does not meet it at once).
constexpr float nudge = 0.05F;
/// A ray that runs along a segment this close to its own direction (the sine of the angle
/// between them) goes past it: edge on, a surface has no side to send it back from.
constexpr float edge_on = 1e-3F;
constexpr std::uint32_t white = 0xFFFFFFFFU;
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

/// A stretch of a ray: where it goes to, and its colour on the way.
struct Stretch {
    Point to;
    std::uint32_t color = white;
    bool bounces = false;
};

/// The whole path of a ray: where it leaves, its stretches, and how it ends.
struct Path {
    Point start;
    std::vector<Stretch> stretches;
    std::uint32_t kinds = 0U;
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
    const float size = math::hypot(along.x, along.y);
    if (std::abs(cross) <= edge_on * size) {
        return contact;
    }
    const Point to_a{a.x - from.x, a.y - from.y};
    const float t = ((to_a.x * along.y) - (to_a.y * along.x)) / cross;
    const float u = ((to_a.x * way.y) - (to_a.y * way.x)) / cross;
    if (t <= 0.0F || u < 0.0F || u > 1.0F) {
        return contact;
    }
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
        [&](ecs::Entity entity, const collision2d::Shape& shape, const transform2d::Position& at) {
            if (!shape.on || (shape.layer & beam.mirrors) == 0U) {
                return;
            }
            if (shape.round) {
                keep_nearest(best, disc_hit(from, way, Point{at.x, at.y}, shape.radius));
                return;
            }
            const collision2d::Segment ends = collision2d::segment_of(world, entity, shape, at);
            keep_nearest(best, segment_hit(from, way, Point{ends.start_x, ends.start_y},
                                           Point{ends.end_x, ends.end_y}));
        });
}

/// `leaving`: what the ray comes out of (null once it has bounced: it may then come back to it).
void meet_things(ecs::World& world, ecs::Entity leaving, const Beam& beam, Point from, Point way,
                 Contact& best) {
    if ((beam.voids | beam.stops) == 0U) {
        return;
    }
    world.each<const collision2d::Collider, const transform2d::Position>(
        [&](ecs::Entity entity, const collision2d::Collider& box, const transform2d::Position& at) {
            const bool is_void = (box.layer & beam.voids) != 0U;
            if (entity == leaving || (!is_void && (box.layer & beam.stops) == 0U) ||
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
            const float size = math::hypot(dx, dy);
            if (size > 1e-3F) {
                return {dx / size, dy / size};
            }
        }
    }
    const float radians = beam.angle / degrees;
    return {math::cos(radians), math::sin(radians)};
}

/// A colour (0xRRGGBBAA) multiplied by another, channel by channel.
std::uint32_t tinted(std::uint32_t color, std::uint32_t tint) {
    std::uint32_t made = 0U;
    for (std::uint32_t shift = 0U; shift < 32U; shift += 8U) {
        const std::uint32_t a = (color >> shift) & 0xFFU;
        const std::uint32_t b = (tint >> shift) & 0xFFU;
        made |= ((a * b) / 0xFFU) << shift;
    }
    return made;
}

/// Whether the ray goes on through what it met: a Filter that keeps some of its kinds.
bool through(const ecs::World& world, const Contact& met, std::uint32_t& kinds,
             std::uint32_t& color) {
    const auto* glass = met.what == Meets::Thing ? world.get<Filter>(met.entity) : nullptr;
    if (glass == nullptr || (kinds & glass->lets) == 0U) {
        return false;
    }
    kinds &= glass->lets;
    color = tinted(color, glass->tint);
    return true;
}

/// Follows the ray from the entity's Position, stretch by stretch.
Path cast(ecs::World& world, ecs::Entity self, const Beam& beam, const transform2d::Position& at) {
    Path path;
    Point from{at.x, at.y};
    Point way = way_of(world, beam, at);
    path.angle = math::atan2(way.y, way.x) * degrees;
    path.start = from;
    path.kinds = beam.kinds;
    std::uint32_t color = beam.color;
    float left = beam.range;
    while (left > 0.0F) {
        Contact best;
        meet_mirrors(world, beam, from, way, best);
        meet_things(world, path.bounced == 0U ? self : ecs::Entity{}, beam, from, way, best);
        meet_ground(world, beam, from, way, left, best);
        const bool reached = best.what != Meets::Nothing && best.t <= left;
        const float t = reached ? best.t : left;
        const Point to{from.x + (way.x * t), from.y + (way.y * t)};
        path.stretches.push_back(Stretch{to, color, false});
        path.length += t;
        left -= t;
        if (!reached) {
            path.end = Meets::Nothing;
            break;
        }
        if (through(world, best, path.kinds, color)) {
            from = {to.x + (way.x * nudge), to.y + (way.y * nudge)};
            left -= nudge;
            continue;
        }
        if (best.what != Meets::Mirror || path.bounced >= beam.bounces) {
            path.end = best.what;
            path.thing = best.entity;
            break;
        }
        path.bounced += 1U;
        path.stretches.back().bounces = true;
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

/// The Beams that stopped on one thing this tick: the kinds they carry together, and the heat of
/// those it takes.
struct Heating {
    ecs::Entity entity;
    std::uint32_t kinds = 0U;
    float amount = 0.0F;
};

void heat_up(ecs::World& world, std::vector<Heating>& heating, ecs::Entity thing,
             std::uint32_t kinds, float amount) {
    const auto* heat = world.get<Heat>(thing);
    if (heat == nullptr) {
        return;
    }
    auto found =
        std::ranges::find_if(heating, [thing](const Heating& one) { return one.entity == thing; });
    if (found == heating.end()) {
        heating.push_back(Heating{thing, 0U, 0.0F});
        found = std::prev(heating.end());
    }
    found->kinds |= kinds;
    if ((kinds & heat->takes) != 0U) {
        found->amount += amount;
    }
}

/// The ray of a Beam that is off: nothing, where it would leave.
void put_out(Beam& beam, const transform2d::Position& at) {
    beam.length = 0.0F;
    beam.bounced = 0U;
    beam.hit = false;
    beam.vanished = false;
    beam.end_x = at.x;
    beam.end_y = at.y;
}

app::DrawCommand glow(Point at, float size, std::uint32_t color) {
    app::DrawCommand command;
    command.what = "glow";
    command.x = at.x;
    command.y = at.y;
    command.size = size;
    command.color = color;
    command.lit = false;
    command.blend = app::Blend::Add;
    return command;
}

app::DrawCommand stretch(const Beam& beam, Point a, Point b, float thickness, std::uint32_t color) {
    app::DrawCommand command;
    command.what = "sprite";
    command.atlas = static_cast<int>(beam.atlas);
    command.frame = beam.frame;
    command.x = (a.x + b.x) * 0.5F;
    command.y = (a.y + b.y) * 0.5F;
    command.width = math::hypot(b.x - a.x, b.y - a.y) + (thickness * 0.5F);
    command.height = thickness;
    command.angle = math::atan2(b.y - a.y, b.x - a.x) * degrees;
    command.color = color;
    command.lit = false;
    command.blend = beam.additive ? app::Blend::Add : app::Blend::Alpha;
    return command;
}

void draw_path(sprite2d::LayeredDraws& draws, const Beam& beam, const Path& path) {
    Point from = path.start;
    for (const Stretch& one : path.stretches) {
        draws.add(beam.layer, stretch(beam, from, one.to, beam.thickness, one.color));
        if (beam.white_core > 0.0F) {
            // (As see-through as the beam itself.)
            draws.add(beam.layer, stretch(beam, from, one.to, beam.thickness * beam.white_core,
                                          0xFFFFFF00U | (one.color & 0xFFU)));
        }
        if (beam.light > 0.0F) {
            app::DrawCommand lighting = stretch(beam, from, one.to, beam.light, one.color);
            lighting.light = true;
            draws.add(beam.layer, lighting);
        }
        if (beam.glint > 0.0F && one.bounces) {
            draws.add(beam.layer, glow(one.to, beam.glint, one.color));
        }
        from = one.to;
    }
    if (beam.flare > 0.0F && !path.stretches.empty()) {
        draws.add(beam.layer, glow(from, beam.flare, path.stretches.back().color));
    }
}

} // namespace

void shine(ecs::World& world) {
    const float tick = tick_of(world);
    std::vector<Heating> heating;
    world.each<Beam, const transform2d::Position>(
        [&](ecs::Entity entity, Beam& beam, const transform2d::Position& at) {
            if (!beam.on || world.has<transform2d::Disabled>(entity)) {
                put_out(beam, at);
                return;
            }
            const Path path = cast(world, entity, beam, at);
            beam.angle = path.angle;
            const Point end = path.stretches.empty() ? path.start : path.stretches.back().to;
            beam.end_x = end.x;
            beam.end_y = end.y;
            beam.length = path.length;
            beam.bounced = path.bounced;
            beam.hit = path.end == Meets::Ground || path.end == Meets::Thing;
            beam.vanished = path.end == Meets::Void;
            if (path.end == Meets::Thing && path.thing != entity) {
                heat_up(world, heating, path.thing, path.kinds, beam.heat * tick);
            }
        });
    world.each<Heat>([](ecs::Entity, Heat& heat) { heat.kinds = 0U; });
    for (const Heating& one : heating) {
        auto* heat = world.get<Heat>(one.entity);
        heat->kinds = one.kinds;
        const bool complete = !heat->all || (one.kinds & heat->takes) == heat->takes;
        const bool pure = !heat->only || (one.kinds & ~heat->takes) == 0U;
        if (complete && pure) {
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
                const float apart = math::hypot(at.x - burst.x, at.y - burst.y);
                if (burst.radius > 0.0F && apart < burst.radius) {
                    heat.amount += burst.heat * (1.0F - (apart / burst.radius));
                }
            }
            if (heat.max > 0.0F) {
                heat.amount = std::min(heat.amount, heat.max);
            }
            heat.hot = heat.hot_at > 0.0F && heat.amount >= heat.hot_at;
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
            if (!beam.on || beam.atlas == none || world.has<transform2d::Disabled>(entity) ||
                world.has<transform2d::Hidden>(entity)) {
                return;
            }
            draw_path(draws, beam, cast(world, entity, beam, at));
        });
}

} // namespace ge::mod::beam2d
