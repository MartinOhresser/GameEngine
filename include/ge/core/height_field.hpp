#pragma once

// A ground as a grid of heights (a hill, a dune, a sea floor): flat triangles, two a cell. Whoever
// draws it, walks on it or stands things on it asks here, so that all of them see the very same
// triangles. Pure geometry, in world units with Y up; no holes and no overhangs.

#include "ge/core/math3d.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <optional>
#include <vector>

namespace ge {

class HeightField {
public:
    /// The three corners of a triangle, counter-clockwise seen from above.
    using Triangle = std::array<Vec3, 3>;

    /// Where something meets the ground: the direction the ground faces there, and how far
    /// (a depth to push it out, or a distance along a ray).
    struct Meeting {
        Vec3 normal;
        float distance = 0.0F;
    };

    HeightField() = default;

    /// `heights` row after row (`columns` a row): the first at (x, z), the next ones `cell`
    /// further along +X, the next rows `cell` further along +Z. At least 2 by 2.
    HeightField(float x, float z, float cell, std::size_t columns, std::size_t rows,
                std::vector<float> heights)
        : x_(x), z_(z), cell_(cell), columns_(columns), rows_(rows), heights_(std::move(heights)) {
        if (cell_ <= 0.0F || columns_ < 2U || rows_ < 2U || heights_.size() < columns_ * rows_) {
            columns_ = 0U;
            rows_ = 0U;
            return;
        }
        const auto [low, high] = std::ranges::minmax(heights_);
        low_ = low;
        high_ = high;
    }

    [[nodiscard]] bool empty() const noexcept { return columns_ == 0U; }
    [[nodiscard]] std::size_t columns() const noexcept { return columns_; }
    [[nodiscard]] std::size_t rows() const noexcept { return rows_; }
    [[nodiscard]] float cell() const noexcept { return cell_; }
    [[nodiscard]] float low() const noexcept { return low_; }
    [[nodiscard]] float high() const noexcept { return high_; }
    [[nodiscard]] const std::vector<float>& heights() const noexcept { return heights_; }

    /// The corner of the grid at `column`, `row`.
    [[nodiscard]] Vec3 point(std::size_t column, std::size_t row) const noexcept {
        return {x_ + (static_cast<float>(column) * cell_), heights_[(row * columns_) + column],
                z_ + (static_cast<float>(row) * cell_)};
    }

    /// The two triangles of the cell whose first corner is `column`, `row`. The cut goes along
    /// the diagonal that climbs the least (a crest and a valley stay sharp).
    [[nodiscard]] std::array<Triangle, 2> cell_at(std::size_t column,
                                                  std::size_t row) const noexcept {
        const Vec3 a = point(column, row);
        const Vec3 b = point(column + 1U, row);
        const Vec3 c = point(column, row + 1U);
        const Vec3 d = point(column + 1U, row + 1U);
        const float down = std::abs(a.y - d.y);
        const float up = std::abs(b.y - c.y);
        const bool falling = down < up || (down == up && (column + row) % 2U == 0U);
        if (falling) {
            return {{{a, c, d}, {a, d, b}}};
        }
        return {{{a, c, b}, {b, c, d}}};
    }

    /// The triangle above or under (x, z), or nothing outside of the grid.
    [[nodiscard]] std::optional<Triangle> triangle_at(float x, float z) const noexcept {
        if (empty()) {
            return std::nullopt;
        }
        const float across = (x - x_) / cell_;
        const float down = (z - z_) / cell_;
        // Asked this way round, a place that is not a number is outside too.
        const bool within = across >= 0.0F && down >= 0.0F &&
                            across <= static_cast<float>(columns_ - 1U) &&
                            down <= static_cast<float>(rows_ - 1U);
        if (!within) {
            return std::nullopt;
        }
        const std::size_t column = std::min(static_cast<std::size_t>(across), columns_ - 2U);
        const std::size_t row = std::min(static_cast<std::size_t>(down), rows_ - 2U);
        const std::array<Triangle, 2> both = cell_at(column, row);
        return inside(both[0], x, z) ? both[0] : both[1];
    }

    /// How high the ground is at (x, z), or nothing outside of the grid.
    [[nodiscard]] std::optional<float> height(float x, float z) const noexcept {
        const std::optional<Triangle> under = triangle_at(x, z);
        if (!under.has_value()) {
            return std::nullopt;
        }
        return height_on(*under, x, z);
    }

    /// The direction the ground faces at (x, z): straight up outside of the grid.
    [[nodiscard]] Vec3 normal(float x, float z) const noexcept {
        const std::optional<Triangle> under = triangle_at(x, z);
        return under.has_value() ? normal_of(*under) : Vec3{0.0F, 1.0F, 0.0F};
    }

    /// How a ball goes into the ground: the way out and how far. A ball whose centre is under the
    /// ground comes out by the triangle over it.
    [[nodiscard]] std::optional<Meeting> touch(Vec3 center, float radius) const noexcept {
        if (empty() || center.y - radius >= high_) {
            return std::nullopt;
        }
        if (const std::optional<Triangle> under = triangle_at(center.x, center.z);
            under.has_value()) {
            const Vec3 normal = normal_of(*under);
            const float over = (center.y - height_on(*under, center.x, center.z)) * normal.y;
            if (over <= 0.0F) {
                return Meeting{normal, radius - over};
            }
        }
        const std::optional<Range> columns =
            cells_across(center.x - radius, center.x + radius, x_, columns_);
        const std::optional<Range> rows =
            cells_across(center.z - radius, center.z + radius, z_, rows_);
        if (!columns.has_value() || !rows.has_value()) {
            return std::nullopt;
        }
        float nearest = radius * radius;
        std::optional<Vec3> way;
        for (std::size_t row = rows->first; row <= rows->last; row += 1U) {
            for (std::size_t column = columns->first; column <= columns->last; column += 1U) {
                for (const Triangle& triangle : cell_at(column, row)) {
                    const Vec3 gap = center - nearest_on(triangle, center);
                    const float squared = dot(gap, gap);
                    if (squared < nearest) {
                        nearest = squared;
                        way = gap;
                    }
                }
            }
        }
        if (!way.has_value()) {
            return std::nullopt;
        }
        const float distance = std::sqrt(nearest);
        if (distance <= 1e-6F) {
            return Meeting{normal(center.x, center.z), radius};
        }
        return Meeting{*way / distance, radius - distance};
    }

    /// Where the ray from `origin` going `way` (of length 1) comes down onto the ground within
    /// `reach`: how far along it, and the direction the ground faces there. From under the
    /// ground, it sees nothing.
    [[nodiscard]] std::optional<Meeting> ray(Vec3 origin, Vec3 way, float reach) const noexcept {
        if (empty()) {
            return std::nullopt;
        }
        // The part of the ray over the grid and between its lowest and highest points.
        float from = 0.0F;
        float to = reach;
        const float wide = static_cast<float>(columns_ - 1U) * cell_;
        const float deep = static_cast<float>(rows_ - 1U) * cell_;
        if (!clip(origin.x, way.x, x_, x_ + wide, from, to) ||
            !clip(origin.z, way.z, z_, z_ + deep, from, to) ||
            !clip(origin.y, way.y, low_ - cell_, high_ + cell_, from, to)) {
            return std::nullopt;
        }
        // From one cell to the next, in the order the ray crosses them.
        const Vec3 start = origin + (way * from);
        auto column = static_cast<std::ptrdiff_t>(
            std::clamp((start.x - x_) / cell_, 0.0F, static_cast<float>(columns_ - 2U)));
        auto row = static_cast<std::ptrdiff_t>(
            std::clamp((start.z - z_) / cell_, 0.0F, static_cast<float>(rows_ - 2U)));
        const std::ptrdiff_t step_column = way.x < 0.0F ? -1 : 1;
        const std::ptrdiff_t step_row = way.z < 0.0F ? -1 : 1;
        const auto last_column = static_cast<std::ptrdiff_t>(columns_ - 2U);
        const auto last_row = static_cast<std::ptrdiff_t>(rows_ - 2U);
        while (column >= 0 && row >= 0 && column <= last_column && row <= last_row) {
            const std::optional<Meeting> met =
                ray_in_cell(static_cast<std::size_t>(column), static_cast<std::size_t>(row), origin,
                            way, reach);
            if (met.has_value()) {
                return met;
            }
            const float next_x = border(column, step_column, x_, origin.x, way.x);
            const float next_z = border(row, step_row, z_, origin.z, way.z);
            if (std::min(next_x, next_z) > to) {
                return std::nullopt;
            }
            if (next_x <= next_z) {
                column += step_column;
            } else {
                row += step_row;
            }
        }
        return std::nullopt;
    }

    [[nodiscard]] static Vec3 normal_of(const Triangle& triangle) noexcept {
        return normalize(cross(triangle[1] - triangle[0], triangle[2] - triangle[0]));
    }

    friend bool operator==(const HeightField&, const HeightField&) = default;

private:
    struct Range {
        std::size_t first = 0;
        std::size_t last = 0;
    };

    /// Whether (x, z) is in the triangle seen from above.
    [[nodiscard]] static bool inside(const Triangle& t, float x, float z) noexcept {
        const auto side = [x, z](Vec3 from, Vec3 to) {
            return ((to.z - from.z) * (x - from.x)) - ((to.x - from.x) * (z - from.z));
        };
        return side(t[0], t[1]) >= 0.0F && side(t[1], t[2]) >= 0.0F && side(t[2], t[0]) >= 0.0F;
    }

    [[nodiscard]] static float height_on(const Triangle& t, float x, float z) noexcept {
        const Vec3 n = cross(t[1] - t[0], t[2] - t[0]);
        return t[0].y - (((x - t[0].x) * n.x) + ((z - t[0].z) * n.z)) / n.y;
    }

    /// The point of the triangle nearest to `p` (Ericson, Real-Time Collision Detection, 5.1.5).
    [[nodiscard]] static Vec3 nearest_on(const Triangle& t, Vec3 p) noexcept {
        const Vec3 ab = t[1] - t[0];
        const Vec3 ac = t[2] - t[0];
        const Vec3 ap = p - t[0];
        const float d1 = dot(ab, ap);
        const float d2 = dot(ac, ap);
        if (d1 <= 0.0F && d2 <= 0.0F) {
            return t[0];
        }
        const Vec3 bp = p - t[1];
        const float d3 = dot(ab, bp);
        const float d4 = dot(ac, bp);
        if (d3 >= 0.0F && d4 <= d3) {
            return t[1];
        }
        const float vc = (d1 * d4) - (d3 * d2);
        if (vc <= 0.0F && d1 >= 0.0F && d3 <= 0.0F) {
            return t[0] + (ab * (d1 / (d1 - d3)));
        }
        const Vec3 cp = p - t[2];
        const float d5 = dot(ab, cp);
        const float d6 = dot(ac, cp);
        if (d6 >= 0.0F && d5 <= d6) {
            return t[2];
        }
        const float vb = (d5 * d2) - (d1 * d6);
        if (vb <= 0.0F && d2 >= 0.0F && d6 <= 0.0F) {
            return t[0] + (ac * (d2 / (d2 - d6)));
        }
        const float va = (d3 * d6) - (d5 * d4);
        if (va <= 0.0F && d4 - d3 >= 0.0F && d5 - d6 >= 0.0F) {
            return t[1] + ((t[2] - t[1]) * ((d4 - d3) / ((d4 - d3) + (d5 - d6))));
        }
        const float all = va + vb + vc;
        return t[0] + (ab * (vb / all)) + (ac * (vc / all));
    }

    /// The cells from `low` to `high` along an axis of `points` points from `origin`.
    [[nodiscard]] std::optional<Range> cells_across(float low, float high, float origin,
                                                    std::size_t points) const noexcept {
        const float first = (low - origin) / cell_;
        const float last = (high - origin) / cell_;
        const auto cells = static_cast<float>(points - 1U);
        const bool any = last >= 0.0F && first <= cells;
        if (!any) {
            return std::nullopt;
        }
        return Range{static_cast<std::size_t>(std::clamp(first, 0.0F, cells - 1.0F)),
                     static_cast<std::size_t>(std::clamp(last, 0.0F, cells - 1.0F))};
    }

    /// Keeps of [from, to] the part of a ray between `low` and `high` along an axis.
    [[nodiscard]] static bool clip(float start, float way, float low, float high, float& from,
                                   float& to) noexcept {
        if (std::abs(way) < 1e-9F) {
            return start >= low && start <= high;
        }
        const float a = (low - start) / way;
        const float b = (high - start) / way;
        from = std::max(from, std::min(a, b));
        to = std::min(to, std::max(a, b));
        return from <= to;
    }

    /// How far along the ray the cell `index` ends along an axis.
    [[nodiscard]] float border(std::ptrdiff_t index, std::ptrdiff_t step, float origin, float start,
                               float way) const noexcept {
        if (std::abs(way) < 1e-9F) {
            return 1e30F;
        }
        const auto edge = static_cast<float>(step > 0 ? index + 1 : index);
        return (origin + (edge * cell_) - start) / way;
    }

    [[nodiscard]] std::optional<Meeting> ray_in_cell(std::size_t column, std::size_t row,
                                                     Vec3 origin, Vec3 way,
                                                     float reach) const noexcept {
        std::optional<Meeting> best;
        for (const Triangle& triangle : cell_at(column, row)) {
            const Vec3 normal = normal_of(triangle);
            const float facing = dot(normal, way);
            if (facing >= -1e-6F) {
                continue; // along it, or from under it
            }
            const float distance = dot(normal, triangle[0] - origin) / facing;
            if (distance < 0.0F || distance > reach ||
                (best.has_value() && best->distance <= distance)) {
                continue;
            }
            const Vec3 at = origin + (way * distance);
            if (inside(triangle, at.x, at.z) || near_edge(triangle, at)) {
                best = Meeting{normal, distance};
            }
        }
        return best;
    }

    /// Whether `at`, on the plane of the triangle, is a hair from it: a ray never slips between
    /// two triangles.
    [[nodiscard]] bool near_edge(const Triangle& triangle, Vec3 at) const noexcept {
        const Vec3 gap = at - nearest_on(triangle, at);
        return dot(gap, gap) < cell_ * cell_ * 1e-8F;
    }

    float x_ = 0.0F;
    float z_ = 0.0F;
    float cell_ = 1.0F;
    std::size_t columns_ = 0;
    std::size_t rows_ = 0;
    float low_ = 0.0F;
    float high_ = 0.0F;
    std::vector<float> heights_;
};

} // namespace ge
