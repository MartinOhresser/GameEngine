// The shape of a plant, grown from its seed: strokes for its stem, its limbs and their forks,
// its leaves and leaflets, its twigs and its roots.

#include "ge/mod/plant2d/shape.hpp"

#include "ge/core/math.hpp"
#include "ge/core/random.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <numbers>
#include <vector>

namespace ge::mod::plant2d {

namespace {

constexpr float pi = std::numbers::pi_v<float>;

float radians(float degrees) {
    return degrees * pi / 180.0F;
}

/// A limb to grow: where it starts, which way it goes (radians, y downwards), how long and wide.
struct Sprout {
    float x = 0.0F;
    float y = 0.0F;
    float angle = 0.0F;
    float length = 0.0F;
    float width = 0.0F;
};

/// A point of the stem: where, how wide, which way it goes there.
struct StemPoint {
    float x = 0.0F;
    float y = 0.0F;
    float width = 0.0F;
    float angle = 0.0F;
};

class Grower {
public:
    Grower(const Plant& plant, std::uint32_t seed, Shape& shape)
        : plant_(&plant), random_(seed, 0x706C616E74ULL), shape_(&shape) {}

    void grow() {
        size();
        stem();
        knots();
        roots();
        side_limbs();
        twigs();
        crown();
        cap();
        shape_->height = -shape_->top;
    }

private:
    float uniform(float low, float high) { return low + ((high - low) * random_.unit_float()); }

    /// About normally spread around 0, sigma wide (four draws added).
    float normal(float sigma) {
        float sum = 0.0F;
        for (int draw = 0; draw < 4; draw += 1) {
            sum += random_.unit_float();
        }
        return (sum - 2.0F) * std::numbers::sqrt3_v<float> * sigma;
    }

    float side() { return random_.below(2U) == 0U ? -1.0F : 1.0F; }

    /// Between most / 4 * 3 and most, at least one when most is not 0.
    std::uint32_t about(std::uint32_t most, float least) {
        if (most == 0U) {
            return 0U;
        }
        const auto low = std::max<std::uint32_t>(
            1U, static_cast<std::uint32_t>(std::lround(static_cast<float>(most) * least)));
        return low >= most ? most : low + random_.below(most - low + 1U);
    }

    void stroke(float x0, float y0, float w0, float x1, float y1, float w1, Matter matter) {
        shape_->strokes.push_back(Stroke{x0, y0, w0, x1, y1, w1, matter, limb_});
        const float r0 = w0 * 0.5F;
        const float r1 = w1 * 0.5F;
        shape_->left = std::min({shape_->left, x0 - r0, x1 - r1});
        shape_->right = std::max({shape_->right, x0 + r0, x1 + r1});
        shape_->top = std::min({shape_->top, y0 - r0, y1 - r1});
        shape_->bottom = std::max({shape_->bottom, y0 + r0, y1 + r1});
    }

    /// A tie from (x0, y0) to (x1, y1): not drawn, it holds leaves to their limb.
    void tie(float x0, float y0, float x1, float y1) {
        shape_->ties.push_back(Stroke{x0, y0, 0.0F, x1, y1, 0.0F, Matter::Leaf, limb_});
    }

    /// Its height and girth: about the plant's, now and then a big one.
    void size() {
        const float spread = std::clamp(plant_->spread, 0.0F, 0.9F);
        height_ = std::max(plant_->height, 1.0F) * (1.0F + uniform(-spread, spread));
        girth_ = std::max(plant_->girth, 0.1F) * (1.0F + uniform(-spread, spread));
        shape_->big = random_.chance(plant_->big_chance);
        if (shape_->big) {
            height_ *= std::max(plant_->big_size, 0.1F);
            girth_ *= std::max(plant_->big_girth, 0.1F);
        } else if (plant_->small_chance > 0.0F && random_.chance(plant_->small_chance)) {
            height_ *= std::max(plant_->small_size, 0.05F);
            girth_ *= std::max(plant_->small_girth, 0.05F);
        }
        shape_->girth = girth_;
    }

    /// The stem, from the foot up: leaning, turning back, narrowing.
    void stem() {
        constexpr int steps = 10;
        const float lean = radians(plant_->lean) * uniform(-1.0F, 1.0F);
        const float back = (lean >= 0.0F ? -1.0F : 1.0F) * radians(plant_->curve) / steps;
        const float length =
            height_ * std::clamp(plant_->stem * (1.0F + uniform(-0.12F, 0.12F)), 0.02F, 1.0F);
        const float top = girth_ * std::clamp(plant_->taper, 0.0F, 4.0F);
        // (Swaying from side to side: a wave on its way, from a phase of its own.)
        const float phase = plant_->wave != 0.0F ? uniform(0.0F, 2.0F * pi) : 0.0F;
        StemPoint at{0.0F, 0.0F, girth_, (-pi / 2.0F) + lean};
        stem_.push_back(at);
        for (int step = 0; step < steps; step += 1) {
            const float u = static_cast<float>(step + 1) / steps;
            at.angle += back + normal(radians(plant_->wiggle) * 0.15F);
            const float sway =
                radians(plant_->wave) * math::sin((2.0F * pi * plant_->waves * u) + phase);
            const StemPoint next{at.x + (math::cos(at.angle + sway) * length / steps),
                                 at.y + (math::sin(at.angle + sway) * length / steps),
                                 girth_ + ((top - girth_) * u), at.angle};
            stroke(at.x, at.y, at.width, next.x, next.y, next.width, Matter::Wood);
            at = next;
            stem_.push_back(at);
        }
    }

    /// The stem at share t of its length.
    [[nodiscard]] StemPoint stem_at(float t) const {
        const float place = std::clamp(t, 0.0F, 1.0F) * static_cast<float>(stem_.size() - 1U);
        const auto index = std::min(static_cast<std::size_t>(place), stem_.size() - 2U);
        const float u = place - static_cast<float>(index);
        const StemPoint& a = stem_[index];
        const StemPoint& b = stem_[index + 1U];
        return {a.x + ((b.x - a.x) * u), a.y + ((b.y - a.y) * u),
                a.width + ((b.width - a.width) * u), b.angle};
    }

    /// A limb: a few bent strokes (its leaflets hanging from them), then its forks or its leaves;
    /// a limb of its own, joined to the one it grows out of where it starts.
    void limb(const Sprout& start, std::uint32_t depth, bool leafy) {
        const std::uint16_t parent = limb_;
        if (shape_->limbs.size() < 0xFFFFU) {
            limb_ = static_cast<std::uint16_t>(shape_->limbs.size());
            shape_->limbs.push_back(Limb{parent, start.x, start.y, start.width});
        }
        grow_limb(start, depth, leafy);
        limb_ = parent;
    }

    void grow_limb(const Sprout& start, std::uint32_t depth, bool leafy) {
        const int steps = plant_->droop != 0.0F || plant_->leaflets > 0.0F ? 8 : 4;
        const float toward = math::cos(start.angle) >= 0.0F ? 1.0F : -1.0F;
        const float bend = toward * radians(plant_->droop) / static_cast<float>(steps);
        float x = start.x;
        float y = start.y;
        float width = start.width;
        float angle = start.angle;
        for (int step = 0; step < steps; step += 1) {
            angle += bend + normal(radians(plant_->wiggle));
            const float nx = x + (math::cos(angle) * start.length / static_cast<float>(steps));
            const float ny = y + (math::sin(angle) * start.length / static_cast<float>(steps));
            // (Sharp: down to a point at its tip.)
            const float next = plant_->sharp ? start.width * static_cast<float>(steps - step - 1) /
                                                   static_cast<float>(steps)
                                             : width * 0.88F;
            stroke(x, y, width, nx, ny, next, Matter::Wood);
            if (leafy && plant_->leaflets > 0.0F) {
                leaflets(x, y, nx, ny, width, angle,
                         start.length *
                             (0.2F + (0.8F * math::pow(1.0F - (static_cast<float>(step) /
                                                               static_cast<float>(steps)),
                                                       0.7F))));
            }
            x = nx;
            y = ny;
            width = next;
        }
        if (depth == 0U) {
            if (leafy) {
                for (std::uint32_t mass = 0; mass < plant_->masses; mass += 1U) {
                    mass_at(x, y, angle);
                }
                leaves_at(x, y, start.length * 0.45F);
                fruits_at(x, y, width);
            }
            return;
        }
        if (depth == 1U && leafy && plant_->masses > 0U) {
            mass_at(x, y, angle); // (where the last limbs fork: the crown is one whole)
        }
        const std::uint32_t children = 2U + random_.below(2U);
        for (std::uint32_t child = 0; child < children; child += 1U) {
            // One draw a line: the order of two in one expression is each compiler's own.
            const float open = uniform(0.6F, 1.4F);
            const float turn = radians(plant_->fork_angle) * open * side();
            limb({x, y, angle + turn, start.length * plant_->fork_length * uniform(0.85F, 1.15F),
                  start.width * 0.72F},
                 depth - 1U, leafy);
        }
    }

    /// The leaflets of a stretch of limb (from (x, y) to (nx, ny)): two a side, hanging, `reach`
    /// times plant.leaflets long.
    void leaflets(float x, float y, float nx, float ny, float width, float angle, float span) {
        const float toward = math::cos(angle) >= 0.0F ? 1.0F : -1.0F;
        const float reach = plant_->leaflets * span;
        for (const float sub : {0.0F, 0.5F}) {
            const float bx = x + ((nx - x) * sub);
            const float by = y + ((ny - y) * sub);
            for (const float hand : {-1.0F, 1.0F}) {
                const float leaf = angle + (hand * 1.0F) + (0.6F * toward);
                const float length = reach * uniform(0.8F, 1.1F);
                stroke(bx, by, std::min(width * 0.8F, length * 0.3F),
                       bx + (math::cos(leaf) * length), by + (std::abs(math::sin(leaf)) * length),
                       std::min(width * 0.1F, length * 0.05F), Matter::Leaf);
            }
        }
    }

    /// A mass of foliage at the end of a limb: lobes (discs) heaped together, wider than tall, a
    /// little above the end, leaves one by one all round its edge.
    void mass_at(float x, float y, float angle) {
        const float r = plant_->mass_size * height_ * uniform(0.7F, 1.3F);
        const float cx = x + (math::cos(angle) * r * 0.3F) + normal(r * 0.4F);
        const float cy = y + (math::sin(angle) * r * 0.3F) - (r * 0.25F) + normal(r * 0.3F);
        const std::uint32_t lobes = about(plant_->lobes, 0.7F);
        for (std::uint32_t lobe = 0; lobe < lobes; lobe += 1U) {
            const float a = uniform(0.0F, 2.0F * pi);
            const float d = r * 0.55F * std::sqrt(random_.unit_float());
            const float lx = cx + (math::cos(a) * d * 1.25F);
            const float ly = cy + (math::sin(a) * d * 0.8F);
            const float lr = r * uniform(0.28F, 0.5F);
            stroke(lx, ly, 2.0F * lr, lx, ly, 2.0F * lr, Matter::Foliage);
            tie(cx, cy, lx, ly);
        }
        tie(x, y, cx, cy);
        const std::uint32_t edge = about(plant_->edge_leaves, 0.7F);
        for (std::uint32_t leaf = 0; leaf < edge; leaf += 1U) {
            const float a = uniform(0.0F, 2.0F * pi);
            const float out = uniform(0.85F, 1.08F);
            const float ex = cx + (math::cos(a) * r * 1.2F * out);
            const float ey = cy + (math::sin(a) * r * 0.8F * out);
            const float length = plant_->leaf_size * height_ * uniform(0.7F, 1.3F);
            const float tilt = a + normal(0.5F);
            const float dx = math::cos(tilt) * length;
            const float dy = math::sin(tilt) * length;
            stroke(ex - (dx * 0.3F), ey - (dy * 0.3F), length * 0.55F, ex + dx, ey + dy,
                   length * 0.12F, Matter::Leaf);
            tie(cx, cy, ex, ey);
        }
    }

    /// What glows (fruits, spots): of its own matter when the plant glows, else foliage.
    [[nodiscard]] Matter fruit_matter() const {
        return plant_->glow > 0U ? Matter::Glow : Matter::Foliage;
    }

    /// The fruits at the end of a limb (`width` wide there): at its tip, or each hanging under it
    /// on a thread of its own.
    void fruits_at(float x, float y, float width) {
        const std::uint32_t count = about(plant_->fruits, 0.7F);
        for (std::uint32_t fruit = 0; fruit < count; fruit += 1U) {
            const float r = plant_->fruit_size * height_ * 0.5F * uniform(0.7F, 1.3F);
            float fx = x + (count > 1U ? normal(r * 1.2F) : 0.0F);
            float fy = y + (count > 1U ? normal(r * 0.6F) : 0.0F);
            if (plant_->fruit_hang > 0.0F) {
                const float hang = plant_->fruit_hang * height_ * uniform(0.6F, 1.3F);
                const float ex = fx + normal(hang * 0.08F);
                const float ey = fy + hang;
                stroke(fx, fy, std::max(width * 0.35F, r * 0.12F), ex, ey, r * 0.12F, Matter::Wood);
                fx = ex;
                fy = ey + (r * 0.8F);
            }
            stroke(fx, fy - (r * 0.15F), 2.0F * r, fx, fy + (r * 0.15F), 1.8F * r, fruit_matter());
            tie(x, y, fx, fy);
        }
    }

    /// A cap on its stem: a dome cap across (of the height), cap_depth of that high, its lip
    /// curling down; spots on it.
    void cap() {
        if (plant_->cap <= 0.0F) {
            return;
        }
        const StemPoint top = stem_.back();
        const float wide = plant_->cap * height_ * uniform(0.85F, 1.15F);
        const float deep = wide * std::max(plant_->cap_depth, 0.05F) * uniform(0.85F, 1.15F);
        const float tilt = math::cos(top.angle) * 0.5F; // (leaning with its stem)
        const float base = top.y + (deep * 0.15F);
        constexpr int layers = 16;
        const float thick = deep / static_cast<float>(layers) * 3.0F;
        for (int layer = 0; layer < layers; layer += 1) {
            const float u = static_cast<float>(layer) / static_cast<float>(layers);
            const float half = wide * 0.5F * std::sqrt(std::max(1.0F - (u * u), 0.0F));
            const float ly = base - (deep * u);
            const float lx = top.x + (tilt * deep * u);
            stroke(lx - half + (thick * 0.4F), ly, thick, lx + half - (thick * 0.4F), ly, thick,
                   Matter::Foliage);
        }
        for (const float hand : {-1.0F, 1.0F}) {
            const float edge = top.x + (hand * (wide * 0.5F - (thick * 0.4F)));
            stroke(edge, base, thick, edge + (hand * wide * 0.03F), base + (deep * 0.22F),
                   thick * 0.5F, Matter::Foliage);
        }
        const std::uint32_t spots = about(plant_->spots, 0.7F);
        for (std::uint32_t spot = 0; spot < spots; spot += 1U) {
            const float u = uniform(0.1F, 0.85F);
            const float half = wide * 0.45F * std::sqrt(std::max(1.0F - (u * u), 0.0F));
            const float sx = top.x + (tilt * deep * u) + uniform(-half, half);
            const float sy = base - (deep * u);
            const float r = wide * uniform(0.025F, 0.055F);
            stroke(sx, sy, 2.0F * r, sx, sy, 2.0F * r, fruit_matter());
        }
    }

    /// Knots on the stem: small dark eyes along it.
    void knots() {
        for (std::uint32_t knot = 0; knot < plant_->knots; knot += 1U) {
            const StemPoint at = stem_at(uniform(0.08F, 0.85F));
            const float across = at.width * uniform(-0.28F, 0.28F);
            const float x = at.x - (math::sin(at.angle) * across);
            const float y = at.y + (math::cos(at.angle) * across);
            const float length = at.width * uniform(0.05F, 0.1F);
            const float dx = math::cos(at.angle) * length;
            const float dy = math::sin(at.angle) * length;
            stroke(x - dx, y - dy, at.width * 0.2F, x + dx, y + dy, at.width * 0.14F, Matter::Knot);
        }
    }

    /// A loose spray of small leaves around the end of a limb (light gets through).
    void leaves_at(float x, float y, float spread) {
        const std::uint32_t count = about(plant_->leaves, 0.7F);
        for (std::uint32_t leaf = 0; leaf < count; leaf += 1U) {
            const float r = plant_->leaf_size * height_ * uniform(0.6F, 1.4F);
            const float cx = x + normal(spread * 0.6F);
            const float above = y + normal(spread * 0.35F);
            const float cy = above + std::abs(normal(spread * 0.25F));
            const float tilt = uniform(0.0F, pi);
            const float dx = math::cos(tilt) * r;
            const float dy = math::sin(tilt) * r;
            stroke(cx - dx, cy - dy, r * 1.2F, cx + dx, cy + dy, r * 0.5F, Matter::Leaf);
            tie(x, y, cx, cy);
        }
    }

    /// Limbs out of the stem's sides, left and right in turn, shorter higher up.
    void side_limbs() {
        const std::uint32_t count = plant_->limbs;
        const float from = std::clamp(plant_->limb_from, 0.0F, 1.0F);
        float hand = side();
        for (std::uint32_t index = 0; index < count; index += 1U) {
            const float u = (static_cast<float>(index) + 0.5F + uniform(-0.3F, 0.3F)) /
                            static_cast<float>(count);
            const StemPoint at = stem_at(from + ((1.0F - from) * u));
            const float length = plant_->limb_length * height_ *
                                 std::max(1.0F - (plant_->limb_shrink * u), 0.02F) *
                                 uniform(0.8F, 1.15F);
            limb({at.x, at.y,
                  at.angle + (hand * radians(plant_->limb_angle) * uniform(0.85F, 1.15F)), length,
                  at.width * plant_->limb_width},
                 plant_->forks, true);
            hand = -hand;
        }
    }

    /// A few bare twigs low on the stem.
    void twigs() {
        const std::uint32_t count = random_.below(plant_->twigs + 1U);
        for (std::uint32_t index = 0; index < count; index += 1U) {
            const StemPoint at = stem_at(uniform(0.25F, 0.9F));
            const float hand = side();
            limb({at.x, at.y, at.angle + (hand * pi / 2.0F * uniform(0.5F, 0.9F)),
                  height_ * 0.1F * uniform(0.7F, 1.3F), girth_ * 0.25F},
                 0U, false);
        }
    }

    /// The limbs out of the stem's top, spread evenly either side of it.
    void crown() {
        const std::uint32_t count =
            plant_->crown == 0U
                ? 0U
                : static_cast<std::uint32_t>(std::max<long>(
                      1L, std::lround(static_cast<float>(plant_->crown) * uniform(0.8F, 1.2F))));
        const StemPoint top = stem_.back();
        const float jitter = std::min(12.0F, plant_->crown_spread * 0.3F);
        for (std::uint32_t index = 0; index < count; index += 1U) {
            const float share =
                count > 1U
                    ? (static_cast<float>(index) / static_cast<float>(count - 1U) * 2.0F) - 1.0F
                    : 0.0F;
            const float angle =
                top.angle + radians((share * plant_->crown_spread) + normal(jitter));
            limb({top.x, top.y, angle, plant_->crown_length * height_ * uniform(0.8F, 1.2F),
                  top.width * plant_->limb_width},
                 plant_->forks, true);
        }
    }

    /// Its foot: its sides curve out down to the ground; roots crawl out along it and into it.
    void roots() {
        shape_->depth = std::max(plant_->root_length, 0.5F) * girth_;
        const float rise = girth_ * 1.5F;
        const float reach = girth_ * 1.1F;
        constexpr int steps = 4;
        // (Strokes that fan out from the stem down to the ground: its grain runs along them.)
        for (int step = 0; step <= steps; step += 1) {
            const float u = static_cast<float>(step) / steps;
            for (const float hand : {-1.0F, 1.0F}) {
                const float out = (girth_ * 0.5F) + (reach * math::pow(u, 1.6F));
                stroke(hand * girth_ * 0.15F, -rise * (1.3F - (0.6F * u)), girth_ * 0.7F,
                       hand * (out - (girth_ * 0.12F)), 0.0F, girth_ * 0.3F, Matter::Wood);
            }
        }
        const float wide = (girth_ * 0.5F) + reach;
        stroke(-wide * 0.8F, shape_->depth * 0.15F, shape_->depth * 0.3F, wide * 0.8F,
               shape_->depth * 0.15F, shape_->depth * 0.3F, Matter::Wood);
        // (Sunk: its foot goes on down, as wide, for the ground of a slope to hide.)
        shape_->sink = std::max(plant_->sink, 0.0F) * girth_;
        if (shape_->sink > 0.0F) {
            constexpr int layers = 4;
            const float thick = (shape_->sink / layers) * 1.6F;
            for (int layer = 0; layer < layers; layer += 1) {
                const float y = shape_->sink * (static_cast<float>(layer) + 0.5F) / layers;
                stroke(-wide, y, thick, wide, y, thick, Matter::Wood);
            }
        }
        const std::uint32_t count = about(plant_->roots, 0.7F);
        for (std::uint32_t index = 0; index < count; index += 1U) {
            root(index % 2U == 0U ? -1.0F : 1.0F);
        }
        // (Deeper only now: its roots, and all it grows after them, are those it had unsunk.)
        shape_->depth = std::max(shape_->depth, shape_->sink * 1.5F);
    }

    /// One root on a side: out along the ground, then down into it, thinner as it goes.
    void root(float hand) {
        float x = hand * girth_ * uniform(0.15F, 0.6F);
        float y = -girth_ * uniform(0.25F, 0.75F);
        const float slope = uniform(-0.05F, 0.2F);
        float angle = hand > 0.0F ? slope : pi - slope;
        const float length = girth_ * plant_->root_length * uniform(0.7F, 1.3F);
        float thick = girth_ * uniform(0.35F, 0.55F);
        constexpr int steps = 6;
        for (int step = 0; step < steps && y <= shape_->depth; step += 1) {
            angle += hand * std::abs(0.11F + normal(0.05F));
            const float nx = x + (math::cos(angle) * length / steps);
            const float ny = y + (math::sin(angle) * length / steps);
            stroke(x, y, thick, nx, ny, thick * 0.78F, Matter::Wood);
            x = nx;
            y = ny;
            thick *= 0.78F;
        }
    }

    const Plant* plant_;
    Random random_;
    Shape* shape_;
    float height_ = 0.0F;
    float girth_ = 0.0F;
    std::vector<StemPoint> stem_;
    std::uint16_t limb_ = 1; ///< The limb its strokes go to now.
};

} // namespace

Shape grow_shape(const Plant& plant, std::uint32_t seed) {
    Shape shape;
    Grower(plant, seed, shape).grow();
    return shape;
}

Box box_of(const Shape& shape, float pixels) noexcept {
    // (Never more than 4096 pixels either way: what a screen can take.)
    const float extent = std::max({shape.right - shape.left, shape.bottom - shape.top, 1.0F});
    const float per_unit = std::min(std::clamp(pixels, 0.05F, 16.0F), 4090.0F / extent);
    Box box;
    box.unit = 1.0F / per_unit;
    box.columns = static_cast<int>(std::ceil((shape.right - shape.left) * per_unit)) + 2;
    box.rows = static_cast<int>(std::ceil((shape.bottom - shape.top) * per_unit)) + 2;
    box.left = shape.left - box.unit;
    box.top = shape.top - box.unit;
    return box;
}

float coverage(const Stroke& stroke, float x, float y, float blur) noexcept {
    const float dx = stroke.x1 - stroke.x0;
    const float dy = stroke.y1 - stroke.y0;
    const float length2 = (dx * dx) + (dy * dy);
    const float t =
        length2 > 0.0F
            ? std::clamp((((x - stroke.x0) * dx) + ((y - stroke.y0) * dy)) / length2, 0.0F, 1.0F)
            : 0.0F;
    const float px = stroke.x0 + (dx * t) - x;
    const float py = stroke.y0 + (dy * t) - y;
    const float radius = (stroke.w0 + ((stroke.w1 - stroke.w0) * t)) * 0.5F;
    const float soft = std::max(blur, 1e-4F);
    const float far = radius + (soft * 0.5F);
    const float distance2 = (px * px) + (py * py);
    if (distance2 >= far * far) {
        return 0.0F;
    }
    return std::clamp(((radius - std::sqrt(distance2)) / soft) + 0.5F, 0.0F, 1.0F);
}

std::pair<float, float> row_span(const Stroke& stroke, float y, float reach) noexcept {
    // The points within reach of the segment: two discs at its ends and the band between them;
    // the row meets each in a stretch (a convex whole: the smallest and largest x of the three).
    float from = std::numeric_limits<float>::max();
    float to = std::numeric_limits<float>::lowest();
    const auto disc = [&](float cx, float cy) {
        const float dy = y - cy;
        if (std::abs(dy) <= reach) {
            const float half = std::sqrt((reach * reach) - (dy * dy));
            from = std::min(from, cx - half);
            to = std::max(to, cx + half);
        }
    };
    disc(stroke.x0, stroke.y0);
    disc(stroke.x1, stroke.y1);
    const float dx = stroke.x1 - stroke.x0;
    const float dy = stroke.y1 - stroke.y0;
    const float length = std::sqrt((dx * dx) + (dy * dy));
    if (length > 0.0F) {
        // The band's four corners, then where the row crosses its four sides.
        const float nx = -dy / length * reach;
        const float ny = dx / length * reach;
        const std::array<std::pair<float, float>, 4> corners{{{stroke.x0 + nx, stroke.y0 + ny},
                                                              {stroke.x1 + nx, stroke.y1 + ny},
                                                              {stroke.x1 - nx, stroke.y1 - ny},
                                                              {stroke.x0 - nx, stroke.y0 - ny}}};
        // (Each side from the corner before; the order does not change the span.)
        std::pair<float, float> before = corners.back();
        for (const auto& corner : corners) {
            const auto [ax, ay] = before;
            const auto [bx, by] = corner;
            before = corner;
            if ((y < std::min(ay, by)) || (y > std::max(ay, by))) {
                continue;
            }
            const float x = ay == by ? ax : ax + ((bx - ax) * (y - ay) / (by - ay));
            from = std::min({from, x, ay == by ? bx : x});
            to = std::max({to, x, ay == by ? bx : x});
        }
    }
    return {from, to};
}

} // namespace ge::mod::plant2d
