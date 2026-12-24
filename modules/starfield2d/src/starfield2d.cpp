#include "ge/app/render.hpp"
#include "ge/app/time.hpp"
#include "ge/app/viewport.hpp"
#include "ge/core/math.hpp"
#include "ge/mod/sprite2d/layered.hpp"
#include "ge/mod/starfield2d/starfield2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <numbers>

namespace ge::mod::starfield2d {

namespace {

/// The most squares of one plane drawn in a frame (a view zoomed far out stays affordable).
constexpr std::int64_t most_cells = 1600;

/// A well mixed number from a few (splitmix64).
std::uint64_t mixed(std::uint64_t value) {
    value += 0x9E3779B97F4A7C15ULL;
    value = (value ^ (value >> 30U)) * 0xBF58476D1CE4E5B9ULL;
    value = (value ^ (value >> 27U)) * 0x94D049BB133111EBULL;
    return value ^ (value >> 31U);
}

/// The random numbers of one light: each draw gives the next one, from 0 to 1.
struct Dice {
    std::uint64_t state = 0;

    Dice(std::uint32_t seed, std::int64_t column, std::int64_t row, std::uint32_t index)
        : state(mixed(mixed(mixed(seed) ^ static_cast<std::uint64_t>(column)) ^
                      static_cast<std::uint64_t>(row)) ^
                index) {}

    float next() {
        state = mixed(state);
        return static_cast<float>(state >> 40U) / static_cast<float>(1ULL << 24U);
    }
};

/// What the view sees: the middle of the plane it looks at, and how far from it (a circle
/// around the screen, so that a turned view sees as much).
struct Sight {
    float x = 0.0F;
    float y = 0.0F;
    float reach = 0.0F;
};

Sight sight_of(const ecs::World& world, float parallax) {
    const auto* viewport = world.resource<app::Viewport>();
    const float width = viewport != nullptr ? static_cast<float>(viewport->width) : 800.0F;
    const float height = viewport != nullptr ? static_cast<float>(viewport->height) : 600.0F;
    const float half_diagonal = std::sqrt((width * width) + (height * height)) / 2.0F;
    const auto* view = world.resource<app::CameraView>();
    if (view == nullptr) {
        // No camera: one unit is one pixel, from the top left corner.
        return Sight{width / 2.0F, height / 2.0F, half_diagonal};
    }
    const float zoom = view->zoom > 0.0F ? view->zoom : 1.0F;
    return Sight{view->x * parallax, view->y * parallax, half_diagonal / zoom};
}

std::uint32_t channel(std::uint32_t value) {
    return std::min(value, 255U);
}

/// The light of one star of a square, as a drawing.
app::DrawCommand light(const Starfield& field, Dice& dice, std::int64_t column, std::int64_t row,
                       float seconds) {
    const float x = (static_cast<float>(column) + dice.next()) * field.cell;
    const float y = (static_cast<float>(row) + dice.next()) * field.cell;
    const float size = field.size * (1.0F + (field.size_spread * dice.next()));
    float bright = 1.0F - (std::clamp(field.dim, 0.0F, 1.0F) * dice.next());
    const float moment = dice.next();
    if (field.twinkle > 0.0F) {
        const float wave =
            math::sin(2.0F * std::numbers::pi_v<float> * ((seconds * field.twinkle) + moment));
        bright *= 0.75F + (0.25F * wave);
    }
    const float alpha = std::clamp(field.alpha * bright, 0.0F, 255.0F);
    const std::uint32_t color = (channel(field.red) << 24U) | (channel(field.green) << 16U) |
                                (channel(field.blue) << 8U) |
                                static_cast<std::uint32_t>(std::lround(alpha));
    app::DrawCommand command{"glow", x, y, size, color};
    command.parallax_x = field.parallax;
    command.parallax_y = field.parallax;
    command.blend = field.additive ? app::Blend::Add : app::Blend::Alpha;
    command.lit = field.lit;
    return command;
}

void draw_plane(const ecs::World& world, sprite2d::LayeredDraws& draws, const Starfield& field,
                float seconds) {
    if (field.cell <= 0.0F || field.count == 0U || field.alpha <= 0.0F) {
        return;
    }
    const Sight sight = sight_of(world, field.parallax);
    // A light may spill over the edge of its square by its own size.
    const float reach = sight.reach + (field.size * (1.0F + field.size_spread));
    const auto first_column = static_cast<std::int64_t>(std::floor((sight.x - reach) / field.cell));
    const auto last_column = static_cast<std::int64_t>(std::floor((sight.x + reach) / field.cell));
    const auto first_row = static_cast<std::int64_t>(std::floor((sight.y - reach) / field.cell));
    const auto last_row = static_cast<std::int64_t>(std::floor((sight.y + reach) / field.cell));
    if ((last_column - first_column + 1) * (last_row - first_row + 1) > most_cells) {
        return;
    }
    for (std::int64_t row = first_row; row <= last_row; row += 1) {
        for (std::int64_t column = first_column; column <= last_column; column += 1) {
            for (std::uint32_t index = 0; index < field.count; index += 1) {
                Dice dice(field.seed, column, row, index);
                draws.add(field.layer, light(field, dice, column, row, seconds));
            }
        }
    }
}

} // namespace

void draw(ecs::World& world) {
    if (world.resource<app::RenderBackend>() == nullptr) {
        return; // nothing draws them: sprite2d would never empty the list
    }
    const auto* time = world.resource<app::Time>();
    const float seconds =
        time != nullptr ? static_cast<float>(time->tick) * time->fixed_delta : 0.0F;
    sprite2d::LayeredDraws& draws = sprite2d::layered_draws(world);
    world.each<const Starfield>([&](ecs::Entity entity, const Starfield& field) {
        if (!world.has<transform2d::Hidden>(entity)) {
            draw_plane(world, draws, field, seconds);
        }
    });
}

} // namespace ge::mod::starfield2d
