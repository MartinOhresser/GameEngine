#include "sowing.hpp"

#include "ge/core/height_field.hpp"
#include "ge/core/math.hpp"
#include "ge/core/noise.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <optional>

namespace ge::mod::scatter3d {

namespace {

/// The most squares a side of a Scatter may have.
constexpr float most_squares = 4096.0F;

std::uint64_t mixed(std::uint64_t value) {
    value += 0x9E3779B97F4A7C15ULL;
    value = (value ^ (value >> 30U)) * 0xBF58476D1CE4E5B9ULL;
    value = (value ^ (value >> 27U)) * 0x94D049BB133111EBULL;
    return value ^ (value >> 31U);
}

/// The numbers of one square, from 0 to 1, drawn one after the other: they depend on the seed
/// and on its place only, so that a change elsewhere never moves what grows here.
struct Dice {
    std::uint64_t state = 0;

    float next() {
        state = mixed(state);
        return static_cast<float>(state >> 40U) / 16777216.0F;
    }

    /// From -1 to 1.
    float around() { return (2.0F * next()) - 1.0F; }
};

bool bare(const std::vector<PlacedClearing>& clearings, float x, float z) {
    return std::ranges::any_of(clearings, [x, z](const PlacedClearing& placed) {
        const float dx = x - placed.x;
        const float dz = z - placed.z;
        if ((dx * dx) + (dz * dz) < placed.clearing.radius * placed.clearing.radius) {
            return true;
        }
        const float across = std::abs((dx * placed.cos_yaw) - (dz * placed.sin_yaw));
        const float along = std::abs((dx * placed.sin_yaw) + (dz * placed.cos_yaw));
        return across < placed.clearing.width * 0.5F && along < placed.clearing.depth * 0.5F;
    });
}

/// The share of the chances a thing has at (x, z), `u` and `v` its place on the area.
float chance_at(const Scatter& scatter, const app::NumberGrid* grid, float x, float z, float u,
                float v) {
    float chance = std::clamp(scatter.density, 0.0F, 1.0F);
    if (grid != nullptr) {
        chance *= std::clamp(grid->at(u, v), 0.0F, 1.0F);
    }
    if (scatter.clump > 0.0F) {
        // Stretched, as the noise stays near its middle: a share is about that share.
        const float patch =
            0.5F +
            (((2.0F * fractal_noise(x / scatter.clump, z / scatter.clump, scatter.seed + 97U, 3U)) -
              1.0F) *
             0.9F);
        const float share = std::clamp(scatter.clump_share, 0.0F, 1.0F);
        chance *= 1.0F - smooth_step(share - 0.06F, share + 0.06F, patch);
    }
    return chance;
}

std::uint32_t pick(const std::vector<Choice>& choices, float roll) {
    float total = 0.0F;
    for (const Choice& choice : choices) {
        total += std::max(choice.weight, 0.0F);
    }
    float left = roll * total;
    for (std::size_t i = 0; i < choices.size(); i += 1U) {
        left -= std::max(choices[i].weight, 0.0F);
        if (left < 0.0F) {
            return static_cast<std::uint32_t>(i);
        }
    }
    return static_cast<std::uint32_t>(choices.size() - 1U);
}

} // namespace

std::vector<Sown> sow_things(const Sower& sower, const transform3d::Ground& ground,
                             const app::NumberGrid* grid) {
    std::vector<Sown> things;
    const Scatter& scatter = sower.scatter;
    if (sower.choices.empty() || scatter.width <= 0.0F || scatter.depth <= 0.0F) {
        return things;
    }
    const float spacing = std::max(
        {scatter.spacing, 0.05F, scatter.width / most_squares, scatter.depth / most_squares});
    const auto columns = static_cast<std::uint32_t>(std::ceil(scatter.width / spacing));
    const auto rows = static_cast<std::uint32_t>(std::ceil(scatter.depth / spacing));
    const float left = sower.center.x - (scatter.width * 0.5F);
    const float top = sower.center.z - (scatter.depth * 0.5F);
    const float jitter = std::clamp(scatter.jitter, 0.0F, 1.0F) * 0.5F;
    for (std::uint32_t row = 0; row < rows; row += 1U) {
        for (std::uint32_t column = 0; column < columns; column += 1U) {
            Dice dice{mixed((static_cast<std::uint64_t>(row) << 32U) | column) ^
                      mixed(scatter.seed)};
            Sown thing;
            const float x =
                left + ((static_cast<float>(column) + 0.5F + (jitter * dice.around())) * spacing);
            const float z =
                top + ((static_cast<float>(row) + 0.5F + (jitter * dice.around())) * spacing);
            const float roll = dice.next();
            const float chance = chance_at(scatter, grid, x, z, (x - left) / scatter.width,
                                           (z - top) / scatter.depth);
            if (roll >= chance) {
                continue;
            }
            const HeightField* field = ground.at(x, z);
            const std::optional<float> height =
                field == nullptr ? std::nullopt : field->height(x, z);
            if (!height.has_value() || *height < scatter.from || *height > scatter.to ||
                bare(sower.clearings, x, z)) {
                continue;
            }
            thing.up = field->normal(x, z);
            const float slope = degrees(math::acos(std::clamp(thing.up.y, 0.0F, 1.0F)));
            if (slope < scatter.slope_from || slope > scatter.slope_to) {
                continue;
            }
            thing.position = {x, *height + scatter.offset, z};
            thing.choice = pick(sower.choices, dice.next());
            thing.yaw = scatter.yaw + (scatter.turn * 0.5F * dice.around());
            thing.scale = math::lerp(scatter.scale_low, scatter.scale_high, dice.next());
            thing.light = dice.around();
            thing.warm = dice.around();
            thing.keep = dice.next();
            things.push_back(thing);
        }
    }
    return things;
}

} // namespace ge::mod::scatter3d
