#include "ge/app/render.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/reserve/stock.hpp"
#include "ge/mod/sketch2d/sketch2d.gen.hpp"
#include "ge/mod/sprite2d/layered.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <numbers>

namespace ge::mod::sketch2d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

float length(float dx, float dy) {
    return std::sqrt(dx * dx + dy * dy);
}

/// Whether a working sketch would place a segment (else a disc).
bool is_segment(const Sketch& sketch, const transform2d::Position& at) {
    return length(sketch.end_x - at.x, sketch.end_y - at.y) > sketch.drag;
}

/// The entity of a pool to place a shape on next: one whose Shape is off, else the one placed
/// longest ago. Null when the pool has none.
ecs::Entity next_of(ecs::World& world, std::uint32_t pool) {
    ecs::Entity found;
    bool found_on = false;
    std::uint32_t found_order = 0U;
    world.each<const Placed, const collision2d::Shape>(
        [&](ecs::Entity candidate, const Placed& placed, const collision2d::Shape& shape) {
            if (placed.pool != pool) {
                return;
            }
            const bool better = found.is_null() || (found_on && !shape.on) ||
                                (found_on == shape.on && placed.order < found_order);
            if (better) {
                found = candidate;
                found_on = shape.on;
                found_order = placed.order;
            }
        });
    return found;
}

std::uint32_t last_order(ecs::World& world) {
    std::uint32_t last = 0U;
    world.each<const Placed>(
        [&last](ecs::Entity, const Placed& placed) { last = std::max(last, placed.order); });
    return last;
}

void place_shape(ecs::World& world, ecs::Entity self, Sketch& sketch,
                 const transform2d::Position& at) {
    const bool segment = is_segment(sketch, at);
    const float size = segment ? length(sketch.end_x - at.x, sketch.end_y - at.y) : sketch.radius;
    if (!reserve::spend(world, sketch.kind, size * sketch.per_unit, self)) {
        sketch.refused += 1U;
        return;
    }
    const std::uint32_t order = last_order(world) + 1U;
    const ecs::Entity entity = next_of(world, sketch.pool);
    if (entity.is_null()) {
        return;
    }
    auto* shape = world.get<collision2d::Shape>(entity);
    shape->on = true;
    shape->round = !segment;
    shape->radius = sketch.radius;
    shape->end_x = sketch.end_x;
    shape->end_y = sketch.end_y;
    shape->thickness = sketch.thickness;
    world.get<Placed>(entity)->order = order;
    if (auto* look = world.get<Look>(entity); look != nullptr) {
        look->age = 0.0F; // placed again: it springs up again
    }
    if (auto* place = world.get<transform2d::Position>(entity); place != nullptr) {
        *place = at;
    }
    sketch.placed += 1U;
}

app::DrawCommand sprite(std::uint32_t atlas, std::uint32_t frame, float x, float y) {
    app::DrawCommand command;
    command.what = "sprite";
    command.atlas = static_cast<int>(atlas);
    command.frame = frame;
    command.x = x;
    command.y = y;
    command.lit = false;
    return command;
}

app::DrawCommand disc_picture(std::uint32_t atlas, std::uint32_t frame, float x, float y,
                              float radius) {
    app::DrawCommand command = sprite(atlas, frame, x, y);
    command.width = radius * 2.0F;
    command.height = radius * 2.0F;
    return command;
}

app::DrawCommand segment_picture(std::uint32_t atlas, std::uint32_t frame, float x, float y,
                                 float end_x, float end_y, float thickness) {
    app::DrawCommand command = sprite(atlas, frame, (x + end_x) / 2.0F, (y + end_y) / 2.0F);
    command.width = length(end_x - x, end_y - y) + thickness;
    command.height = thickness;
    command.angle = math::atan2(end_y - y, end_x - x) * 180.0F / std::numbers::pi_v<float>;
    return command;
}

constexpr float turn = 2.0F * std::numbers::pi_v<float>;

/// How much of its size a shape placed `age` seconds ago is drawn at: from nothing to a little
/// past all of it, then all of it (it springs up), over `appear` seconds.
float springing(float age, float appear) {
    if (appear <= 0.0F || age >= appear) {
        return 1.0F;
    }
    constexpr float back = 1.70158F;
    const float u = (age / appear) - 1.0F;
    return std::max(1.0F + ((back + 1.0F) * u * u * u) + (back * u * u), 0.0F);
}

/// Its size breathing once up: a slow wave of the share wobble.
float breathing(float age, float wobble) {
    return 1.0F + (wobble * math::sin(age * turn * 0.45F)) +
           (wobble * 0.4F * math::sin((age * turn * 1.1F) + 1.3F));
}

/// A number in [0, 1) for a shape's spark: the same for the same raising and spark.
float chance(std::uint32_t order, std::uint32_t spark, std::uint32_t salt) {
    std::uint64_t value = (static_cast<std::uint64_t>(order) << 32U) ^
                          (static_cast<std::uint64_t>(spark) * 0x9E3779B97F4A7C15ULL) ^
                          (static_cast<std::uint64_t>(salt) * 0xC2B2AE3D27D4EB4FULL);
    value ^= value >> 30U;
    value *= 0xBF58476D1CE4E5B9ULL;
    value ^= value >> 27U;
    value *= 0x94D049BB133111EBULL;
    value ^= value >> 31U;
    return static_cast<float>(value >> 40U) / static_cast<float>(1U << 24U);
}

/// The glints a shape lets fly as it appears, `age` seconds after: from its edge (a disc) or
/// its length (a segment), outwards, slowing down, shrinking and fading.
void add_sparks(sprite2d::LayeredDraws& draws, const Look& look, const collision2d::Shape& shape,
                const transform2d::Position& at, float age, std::uint32_t seed) {
    if (look.sparks == 0U || look.spark_life <= 0.0F || age >= look.spark_life) {
        return;
    }
    const float left = 1.0F - (age / look.spark_life);
    for (std::uint32_t spark = 0; spark < look.sparks; spark += 1) {
        const float a = chance(seed, spark, 1U);
        const float speed = look.spark_speed * (0.5F + chance(seed, spark, 2U));
        const float gone = speed * age * (1.0F - (0.5F * age / look.spark_life));
        float x = 0.0F;
        float y = 0.0F;
        float out_x = 0.0F;
        float out_y = 0.0F;
        if (shape.round) {
            out_x = math::cos(a * turn);
            out_y = math::sin(a * turn);
            x = at.x + (out_x * shape.radius);
            y = at.y + (out_y * shape.radius);
        } else {
            const float dx = shape.end_x - at.x;
            const float dy = shape.end_y - at.y;
            const float long_way = std::max(length(dx, dy), 0.001F);
            const float side = chance(seed, spark, 3U) < 0.5F ? -1.0F : 1.0F;
            out_x = -dy / long_way * side;
            out_y = dx / long_way * side;
            x = at.x + (dx * a);
            y = at.y + (dy * a);
        }
        app::DrawCommand glint;
        glint.what = "glow";
        glint.x = x + (out_x * gone);
        glint.y = y + (out_y * gone);
        glint.size = look.spark_size * left * (0.6F + (0.8F * chance(seed, spark, 4U)));
        const auto alpha = static_cast<std::uint32_t>(
            std::lround(static_cast<float>(look.spark_color & 0xFFU) * left));
        glint.color = (look.spark_color & 0xFFFFFF00U) | std::min(alpha, 255U);
        glint.blend = app::Blend::Add;
        glint.lit = false;
        draws.add(look.layer, glint);
    }
}

/// The picture of a shape as it is drawn now, `age` seconds after it went on.
app::DrawCommand shape_picture(const Look& look, const collision2d::Shape& shape,
                               const transform2d::Position& at, float age) {
    const float grown = springing(age, look.appear);
    const float alive = breathing(age, look.wobble);
    if (shape.round) {
        return disc_picture(look.atlas, look.disc, at.x, at.y, shape.radius * grown * alive);
    }
    // A segment opens from its middle to its ends.
    const float mid_x = (at.x + shape.end_x) / 2.0F;
    const float mid_y = (at.y + shape.end_y) / 2.0F;
    const float half_x = (shape.end_x - at.x) / 2.0F * grown;
    const float half_y = (shape.end_y - at.y) / 2.0F * grown;
    return segment_picture(look.atlas, look.segment, mid_x - half_x, mid_y - half_y, mid_x + half_x,
                           mid_y + half_y, shape.thickness * grown * alive);
}

} // namespace

void place(ecs::World& world) {
    const float tick = world.resource<app::Time>()->fixed_delta *
                       world.resource<transform2d::Params>()->speed_scale;
    world.each<Sketch, const transform2d::Position>([&](ecs::Entity entity, Sketch& sketch,
                                                        const transform2d::Position& at) {
        const bool working = !world.has<transform2d::Disabled>(entity);
        if (working) {
            sketch.radius = sketch.working
                                ? std::min(sketch.radius + sketch.grow * tick, sketch.max_radius)
                                : sketch.start_radius;
            sketch.working = true;
            return;
        }
        if (sketch.working) {
            place_shape(world, entity, sketch, at);
        }
        sketch.working = false;
        sketch.radius = 0.0F;
    });
    world.each<Look, const collision2d::Shape>(
        [tick](ecs::Entity, Look& look, const collision2d::Shape& shape) {
            look.age = shape.on ? look.age + tick : 0.0F;
        });
}

void draw(ecs::World& world) {
    auto& draws = sprite2d::layered_draws(world);
    // Between two ticks on a screen faster than the game: the age of now, not of the last tick.
    const auto* time = world.resource<app::Time>();
    const float since_tick =
        time != nullptr && time->interpolate
            ? time->alpha * time->fixed_delta * world.resource<transform2d::Params>()->speed_scale
            : 0.0F;
    world.each<const Look, const collision2d::Shape, const transform2d::Position>(
        [&](ecs::Entity entity, const Look& look, const collision2d::Shape& shape,
            const transform2d::Position& at) {
            if (!shape.on || look.atlas == none || world.has<transform2d::Hidden>(entity)) {
                return;
            }
            const float age = look.age + since_tick;
            draws.add(look.layer, shape_picture(look, shape, at, age));
            const auto* placed = world.get<Placed>(entity);
            add_sparks(draws, look, shape, at, age, placed == nullptr ? 0U : placed->order);
        });
    world.each<const Sketch, const transform2d::Position>(
        [&](ecs::Entity, const Sketch& sketch, const transform2d::Position& at) {
            if (!sketch.working || sketch.atlas == none) {
                return;
            }
            draws.add(sketch.layer,
                      is_segment(sketch, at)
                          ? segment_picture(sketch.atlas, sketch.preview, at.x, at.y, sketch.end_x,
                                            sketch.end_y, sketch.thickness)
                          : disc_picture(sketch.atlas, sketch.preview, at.x, at.y, sketch.radius));
        });
}

} // namespace ge::mod::sketch2d
