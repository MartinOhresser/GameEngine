// The picture of a plant, painted from its shape: a silhouette with volume. Its wood is lit on the
// side facing the light and streaked along each limb, with cracks and knots; its masses of foliage
// are rounded (lit on one side, darker in their depths) and leafy; its edges are lit against the
// light; under its foot it fades (its roots go into the ground).

#include "paint.hpp"

#include "ge/core/math.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <numbers>
#include <vector>

namespace ge::mod::plant2d {

namespace {

/// The place of (column, row) in an array laid out row by row, `width` to a row.
std::size_t place(int column, int row, int width) {
    return (static_cast<std::size_t>(row) * static_cast<std::size_t>(width)) +
           static_cast<std::size_t>(column);
}

/// A fixed number in [-1, 1] for a point of a lattice.
float speckle(std::int64_t x, std::int64_t y, std::uint32_t seed) {
    std::uint64_t value = (static_cast<std::uint64_t>(x) * 0x9E3779B97F4A7C15ULL) ^
                          (static_cast<std::uint64_t>(y) * 0xC2B2AE3D27D4EB4FULL) ^
                          (static_cast<std::uint64_t>(seed) * 0x165667B19E3779F9ULL);
    value ^= value >> 29U;
    value *= 0xBF58476D1CE4E5B9ULL;
    value ^= value >> 32U;
    return (static_cast<float>(value & 0xFFFFU) / 32767.5F) - 1.0F;
}

/// Smooth noise in [-1, 1]: one bump a unit either way.
float smooth_noise(float x, float y, std::uint32_t seed) {
    const float fx = std::floor(x);
    const float fy = std::floor(y);
    const auto ix = static_cast<std::int64_t>(fx);
    const auto iy = static_cast<std::int64_t>(fy);
    const float tx = x - fx;
    const float ty = y - fy;
    const float sx = tx * tx * (3.0F - (2.0F * tx));
    const float sy = ty * ty * (3.0F - (2.0F * ty));
    const float a = speckle(ix, iy, seed);
    const float b = speckle(ix + 1, iy, seed);
    const float c = speckle(ix, iy + 1, seed);
    const float d = speckle(ix + 1, iy + 1, seed);
    const float top = a + ((b - a) * sx);
    const float bottom = c + ((d - c) * sx);
    return top + ((bottom - top) * sy);
}

/// Each value the mean of those within radius of it along one axis (outside: 0).
void box_blur(std::vector<float>& values, int columns, int rows, int radius, bool across) {
    const int length = across ? columns : rows;
    const int lines = across ? rows : columns;
    std::vector<float> line(static_cast<std::size_t>(length));
    const auto count = static_cast<float>((2 * radius) + 1);
    for (int which = 0; which < lines; which += 1) {
        const auto at = [&](int k) -> float& {
            return values[static_cast<std::size_t>(across ? (which * columns) + k
                                                          : (k * columns) + which)];
        };
        float sum = 0.0F;
        for (int k = 0; k <= std::min(radius, length - 1); k += 1) {
            sum += at(k);
        }
        for (int k = 0; k < length; k += 1) {
            line[static_cast<std::size_t>(k)] = sum / count;
            if (k + radius + 1 < length) {
                sum += at(k + radius + 1);
            }
            if (k - radius >= 0) {
                sum -= at(k - radius);
            }
        }
        for (int k = 0; k < length; k += 1) {
            at(k) = line[static_cast<std::size_t>(k)];
        }
    }
}

/// About a gaussian blur of `radius` pixels (two box blurs each way).
std::vector<float> blurred(const std::vector<float>& values, int columns, int rows, int radius) {
    std::vector<float> out = values;
    for (int pass = 0; pass < 2; pass += 1) {
        box_blur(out, columns, rows, std::max(radius / 2, 1), true);
        box_blur(out, columns, rows, std::max(radius / 2, 1), false);
    }
    return out;
}

/// What a grey is multiplied by, channel by channel, to take a colour.
struct Tint {
    float red = 1.0F;
    float green = 1.0F;
    float blue = 1.0F;

    [[nodiscard]] Tint mixed(const Tint& other, float share) const {
        return {red + ((other.red - red) * share), green + ((other.green - green) * share),
                blue + ((other.blue - blue) * share)};
    }
};

/// The tint of a colour shown `amount` (0: grey, 1: the colour itself): the matter's own grey
/// (`base`) becomes the colour, lighter and darker greys as much lighter and darker. Darkened by
/// `ink`, as much less as the colour shows.
Tint tint_of(std::uint32_t red, std::uint32_t green, std::uint32_t blue, float amount,
             std::uint32_t base, float ink) {
    const auto r = static_cast<float>(std::min(red, 255U));
    const auto g = static_cast<float>(std::min(green, 255U));
    const auto b = static_cast<float>(std::min(blue, 255U));
    const auto bright = static_cast<float>(std::max(base, 1U));
    const Tint tint = Tint{}.mixed(Tint{r / bright, g / bright, b / bright}, amount);
    const float light = ink + ((1.0F - ink) * amount);
    return {tint.red * light, tint.green * light, tint.blue * light};
}

std::uint32_t coloured(float value, float alpha, const Tint& tint) {
    const auto channel = [value](float factor) {
        return static_cast<std::uint32_t>(std::lround(std::clamp(value * factor, 0.0F, 255.0F)));
    };
    const auto a = static_cast<std::uint32_t>(std::lround(std::clamp(alpha, 0.0F, 1.0F) * 255.0F));
    return (channel(tint.red) << 24U) | (channel(tint.green) << 16U) | (channel(tint.blue) << 8U) |
           a;
}

/// How much of a colour shows, in the plant's steps.
float stepped(float amount, std::uint32_t steps) {
    const float clamped = std::clamp(amount, 0.0F, 1.0F);
    if (steps == 0U) {
        return clamped;
    }
    const auto count = static_cast<float>(std::min(steps, 255U));
    return std::round(clamped * count) / count;
}

/// What the shape leaves on each pixel: how much it covers, of which matter; for wood, where on
/// its limb the pixel lies (along it, across it from -1 to 1) and which way is out from it there.
struct Canvas {
    int columns = 0;
    int rows = 0;
    std::vector<float> alpha;
    std::vector<float> wood;
    std::vector<float> leaf;
    std::vector<float> knot;
    std::vector<float> glow;
    std::vector<float> along;
    std::vector<float> across;
    std::vector<float> out_x;
    std::vector<float> out_y;
    std::vector<float> limb; ///< A number for the limb (its streaks differ from its neighbour's).

    Canvas(int c, int r)
        : columns(c), rows(r), alpha(size(), 0.0F), wood(size(), 0.0F), leaf(size(), 0.0F),
          knot(size(), 0.0F), glow(size(), 0.0F), along(size(), 0.0F), across(size(), 0.0F),
          out_x(size(), 0.0F), out_y(size(), 0.0F), limb(size(), 0.0F) {}

    [[nodiscard]] std::size_t size() const {
        return static_cast<std::size_t>(columns) * static_cast<std::size_t>(rows);
    }
};

/// The wood of a stroke at a pixel: where along it (units), across it (-1 to 1), and out from it.
struct OnWood {
    float along = 0.0F;
    float across = 0.0F;
    float out_x = 0.0F;
    float out_y = 0.0F;
};

OnWood on_wood(const Stroke& stroke, float x, float y) {
    const float dx = stroke.x1 - stroke.x0;
    const float dy = stroke.y1 - stroke.y0;
    const float length = std::sqrt((dx * dx) + (dy * dy));
    if (length <= 0.0F) {
        return {};
    }
    const float ux = dx / length;
    const float uy = dy / length;
    const float t = std::clamp(((x - stroke.x0) * ux) + ((y - stroke.y0) * uy), 0.0F, length);
    const float side = ((x - stroke.x0) * -uy) + ((y - stroke.y0) * ux);
    const float radius =
        std::max((stroke.w0 + ((stroke.w1 - stroke.w0) * t / length)) * 0.5F, 1e-3F);
    const float across = std::clamp(side / radius, -1.0F, 1.0F);
    return {t, across, -uy * across, ux * across};
}

void cover(const Shape& shape, const Box& box, Canvas& canvas) {
    float limb = 0.0F;
    for (const Stroke& stroke : shape.strokes) {
        limb += 1.0F;
        const float reach = (std::max(stroke.w0, stroke.w1) * 0.5F) + box.unit;
        const auto column_of = [&box](float x) {
            return static_cast<int>(std::floor((x - box.left) / box.unit));
        };
        const auto row_of = [&box](float y) {
            return static_cast<int>(std::floor((y - box.top) / box.unit));
        };
        const int first_column = std::max(column_of(std::min(stroke.x0, stroke.x1) - reach), 0);
        const int last_column =
            std::min(column_of(std::max(stroke.x0, stroke.x1) + reach), box.columns - 1);
        const int first_row = std::max(row_of(std::min(stroke.y0, stroke.y1) - reach), 0);
        const int last_row = std::min(row_of(std::max(stroke.y0, stroke.y1) + reach), box.rows - 1);
        for (int row = first_row; row <= last_row; row += 1) {
            const float y = box.top + ((static_cast<float>(row) + 0.5F) * box.unit);
            // (Only where it comes within reach on this row.)
            const auto [from, to] = row_span(stroke, y, reach);
            if (from > to) {
                continue;
            }
            const int row_first = std::max(first_column, column_of(from) - 1);
            const int row_last = std::min(last_column, column_of(to) + 1);
            for (int column = row_first; column <= row_last; column += 1) {
                const float x = box.left + ((static_cast<float>(column) + 0.5F) * box.unit);
                const float covered = coverage(stroke, x, y, box.unit);
                if (covered <= 0.0F) {
                    continue;
                }
                const auto index = place(column, row, box.columns);
                canvas.alpha[index] = std::max(canvas.alpha[index], covered);
                if (stroke.matter == Matter::Leaf) {
                    canvas.leaf[index] = std::max(canvas.leaf[index], covered);
                } else if (stroke.matter == Matter::Knot) {
                    canvas.knot[index] = std::max(canvas.knot[index], covered);
                } else if (stroke.matter == Matter::Glow) {
                    canvas.glow[index] = std::max(canvas.glow[index], covered);
                } else if (stroke.matter == Matter::Wood && covered >= canvas.wood[index]) {
                    canvas.wood[index] = covered;
                    const OnWood on = on_wood(stroke, x, y);
                    canvas.along[index] = on.along;
                    canvas.across[index] = on.across;
                    canvas.out_x[index] = on.out_x;
                    canvas.out_y[index] = on.out_y;
                    canvas.limb[index] = limb;
                }
            }
        }
    }
}

/// Under its foot it fades: its roots go into the ground.
void fade_under(const Shape& shape, const Box& box, Canvas& canvas) {
    const float depth = std::max(shape.depth - shape.sink, box.unit);
    for (int row = 0; row < box.rows; row += 1) {
        const float y = box.top + ((static_cast<float>(row) + 0.5F) * box.unit) - shape.sink;
        if (y <= 0.0F) {
            continue;
        }
        const float fade = math::pow(std::clamp(1.0F - (y / depth), 0.0F, 1.0F), 1.5F);
        for (int column = 0; column < box.columns; column += 1) {
            canvas.alpha[place(column, row, box.columns)] *= fade;
        }
    }
}

/// The light: the way to it (from the plant), from its angle (0: from above, negative: the left).
struct Light {
    float x = 0.0F;
    float y = -1.0F;
};

Light light_of(const Plant& plant) {
    const float radians = plant.light * std::numbers::pi_v<float> / 180.0F;
    return {math::sin(radians), -math::cos(radians)};
}

/// Dark bands winding round its wood (twist units apart; at height y, across it from -1 to 1).
float twisted(const Plant& plant, float y, float across) {
    if (plant.twist <= 0.0F) {
        return 0.0F;
    }
    const float turn =
        math::sin(2.0F * std::numbers::pi_v<float> * ((y / plant.twist) + (across * 0.35F)));
    return 24.0F * std::clamp((turn - 0.2F) / 0.6F, 0.0F, 1.0F);
}

/// The grey of the bark at a pixel: lit on the side facing the light (round), streaked along its
/// limb, cracked, darker in its knots.
float bark(const Plant& plant, const Canvas& canvas, std::size_t index, const Light& light) {
    const float facing = (canvas.out_x[index] * light.x) + (canvas.out_y[index] * light.y);
    const float round = facing * plant.volume * 0.8F;
    const auto seed = plant.grown + static_cast<std::uint32_t>(canvas.limb[index]) * 7U;
    const float streak =
        smooth_noise(canvas.across[index] * 3.5F, canvas.along[index] / 10.0F, seed);
    const float crack_line =
        std::abs(smooth_noise(canvas.across[index] * 5.0F, canvas.along[index] / 24.0F, seed + 1U));
    const float crack = std::clamp(1.0F - (crack_line * 9.0F), 0.0F, 1.0F);
    return static_cast<float>(plant.shade) + round + (plant.grain * streak) -
           (plant.grain * 1.6F * crack) - (22.0F * canvas.knot[index]);
}

} // namespace

std::uint32_t colour_key(const Plant& plant) {
    const auto step = [&plant](float amount) {
        return static_cast<std::uint32_t>(
            std::lround(stepped(amount, plant.colour_steps) * 255.0F));
    };
    return step(plant.wood_colour) | (step(plant.leaf_colour) << 8U) |
           (step(plant.glow_colour) << 16U);
}

std::vector<std::uint32_t> paint(const Plant& plant, const Shape& shape, const Box& box) {
    Canvas canvas(box.columns, box.rows);
    cover(shape, box, canvas);
    fade_under(shape, box, canvas);
    // Its edges (against the light), and the volume of its masses: how deep inside it a pixel is,
    // and which way is out (the slope of that depth).
    const int fine = std::max(1, static_cast<int>(std::lround(1.5F / box.unit)));
    const std::vector<float> near = blurred(canvas.alpha, box.columns, box.rows, fine);
    const float mass = std::max(plant.mass_size * std::max(shape.height, 1.0F) * 0.45F, 3.0F);
    const int coarse = std::max(2, static_cast<int>(std::lround(mass / box.unit)));
    const std::vector<float> deep = blurred(canvas.alpha, box.columns, box.rows, coarse);
    const Light light = light_of(plant);
    // What glows: brighter at its heart, a soft halo round it (beyond its edge).
    const float fruit = std::max(plant.fruit_size * std::max(shape.height, 1.0F) * 0.5F, 1.0F);
    const bool glows = plant.glow > 0U;
    const std::vector<float> heart =
        glows ? blurred(canvas.glow, box.columns, box.rows,
                        std::max(1, static_cast<int>(std::lround(fruit * 0.5F / box.unit))))
              : std::vector<float>{};
    const std::vector<float> halo =
        glows ? blurred(canvas.glow, box.columns, box.rows,
                        std::max(2, static_cast<int>(std::lround(fruit * 1.6F / box.unit))))
              : std::vector<float>{};
    const float leaf_scale = std::max(plant.leaf_size * std::max(shape.height, 1.0F), 1.5F);
    // Its colours, as much of each as shows.
    const Tint wood_tint =
        tint_of(plant.wood_red, plant.wood_green, plant.wood_blue,
                stepped(plant.wood_colour, plant.colour_steps), plant.shade, plant.ink);
    const Tint leaf_tint =
        tint_of(plant.leaf_red, plant.leaf_green, plant.leaf_blue,
                stepped(plant.leaf_colour, plant.colour_steps), plant.foliage, plant.ink);
    const Tint glow_tint =
        tint_of(plant.glow_red, plant.glow_green, plant.glow_blue,
                stepped(plant.glow_colour, plant.colour_steps), plant.glow, plant.ink);
    std::vector<std::uint32_t> out(canvas.size(), 0U);
    for (int row = 0; row < box.rows; row += 1) {
        for (int column = 0; column < box.columns; column += 1) {
            const auto index = place(column, row, box.columns);
            const float alpha = canvas.alpha[index];
            const float aura = glows ? std::clamp(halo[index] * 0.6F, 0.0F, 1.0F) : 0.0F;
            if (alpha <= 0.0F) {
                if (aura > 0.004F) {
                    out[index] = coloured(static_cast<float>(plant.glow), aura, glow_tint);
                }
                continue;
            }
            const auto at = [&](const std::vector<float>& values, int c, int r) {
                return values[place(std::clamp(c, 0, box.columns - 1),
                                    std::clamp(r, 0, box.rows - 1), box.columns)];
            };
            // Out of a mass: down its slope of depth.
            const float gx = at(deep, column - 1, row) - at(deep, column + 1, row);
            const float gy = at(deep, column, row - 1) - at(deep, column, row + 1);
            const float slope = std::sqrt((gx * gx) + (gy * gy));
            const float facing = slope > 1e-5F ? ((gx * light.x) + (gy * light.y)) / slope : 0.0F;
            const float steep = std::clamp(slope * static_cast<float>(coarse) * 1.5F, 0.0F, 1.0F);
            const float inside = std::clamp((deep[index] - 0.55F) / 0.45F, 0.0F, 1.0F);
            const float x = box.left + (static_cast<float>(column) * box.unit);
            const float y = box.top + (static_cast<float>(row) * box.unit);
            // Foliage: round, darker deep in, leafy (small lighter and darker leaves).
            const float leafy = smooth_noise(x / leaf_scale, y / leaf_scale, plant.grown + 3U) +
                                (0.5F * smooth_noise(x / (leaf_scale * 0.45F),
                                                     y / (leaf_scale * 0.45F), plant.grown + 4U));
            const float green = static_cast<float>(plant.foliage) +
                                (facing * steep * plant.volume) - (inside * plant.hollow) +
                                (leafy * 5.0F) + (canvas.leaf[index] * 4.0F);
            const float woody =
                std::clamp(canvas.wood[index] / std::max(alpha, 1e-3F), 0.0F, 1.0F) *
                (1.0F - canvas.leaf[index]);
            const float wood =
                bark(plant, canvas, index, light) - twisted(plant, y, canvas.across[index]);
            const float rim = std::clamp((alpha - near[index]) * 2.0F, 0.0F, 1.0F);
            float body =
                (woody * wood) + ((1.0F - woody) * green) + (static_cast<float>(plant.rim) * rim);
            const Tint matter = leaf_tint.mixed(wood_tint, woody);
            if (glows) {
                const float lit =
                    std::clamp(canvas.glow[index] / std::max(alpha, 1e-3F), 0.0F, 1.0F);
                body += lit * (static_cast<float>(plant.glow) + (30.0F * heart[index]) - body);
                // (Its halo over what is behind it, where it shows through.)
                const float over = aura * (1.0F - alpha);
                const float shown = alpha + over;
                const Tint tint =
                    matter.mixed(glow_tint, std::max(lit, over / std::max(shown, 1e-3F)));
                out[index] =
                    coloured(((body * alpha) + (static_cast<float>(plant.glow) * over)) / shown,
                             shown, tint);
                continue;
            }
            out[index] = coloured(body, alpha, matter);
        }
    }
    return out;
}

} // namespace ge::mod::plant2d
