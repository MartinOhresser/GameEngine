#pragma once

// 3D maths for the engine: vectors, rotations (unit quaternions) and 4 x 4 matrices.
//
// Conventions (ADR 0016): a right-handed frame with Y up; angles in the components are degrees,
// here radians unless a name says otherwise; matrices are column-major (column after column, the
// layout every GPU API reads) and act on column vectors (p' = M p); projections map depth to 0..1,
// as Direct3D 12, Vulkan and Metal do under SDL GPU.

#include "ge/core/math.hpp"

#include <array>
#include <cmath>
#include <cstddef>
#include <numbers>

namespace ge {

namespace detail {

// a / b. Every division by a computed value goes through here: once it has folded a caller's
// constants, MSVC's optimiser may see a division by zero on a path that the caller's own check
// has removed, and warn (C4723, a known false positive). The warning is off here only.
#ifdef _MSC_VER
#pragma warning(push)
#pragma warning(disable : 4723)
#endif
[[nodiscard]] constexpr float divide(float a, float b) noexcept {
    return a / b;
}
#ifdef _MSC_VER
#pragma warning(pop)
#endif

} // namespace detail

struct Vec3 {
    float x = 0.0F;
    float y = 0.0F;
    float z = 0.0F;

    friend constexpr Vec3 operator+(Vec3 a, Vec3 b) noexcept {
        return {a.x + b.x, a.y + b.y, a.z + b.z};
    }
    friend constexpr Vec3 operator-(Vec3 a, Vec3 b) noexcept {
        return {a.x - b.x, a.y - b.y, a.z - b.z};
    }
    friend constexpr Vec3 operator-(Vec3 a) noexcept { return {-a.x, -a.y, -a.z}; }
    friend constexpr Vec3 operator*(Vec3 a, float s) noexcept {
        return {a.x * s, a.y * s, a.z * s};
    }
    friend constexpr Vec3 operator*(float s, Vec3 a) noexcept { return a * s; }
    friend constexpr Vec3 operator/(Vec3 a, float s) noexcept {
        return {detail::divide(a.x, s), detail::divide(a.y, s), detail::divide(a.z, s)};
    }
    constexpr Vec3& operator+=(Vec3 b) noexcept {
        x += b.x;
        y += b.y;
        z += b.z;
        return *this;
    }
    constexpr Vec3& operator-=(Vec3 b) noexcept {
        x -= b.x;
        y -= b.y;
        z -= b.z;
        return *this;
    }
    constexpr Vec3& operator*=(float s) noexcept {
        x *= s;
        y *= s;
        z *= s;
        return *this;
    }
    friend constexpr bool operator==(Vec3, Vec3) = default;
};

[[nodiscard]] constexpr float dot(Vec3 a, Vec3 b) noexcept {
    return (a.x * b.x) + (a.y * b.y) + (a.z * b.z);
}

[[nodiscard]] constexpr Vec3 cross(Vec3 a, Vec3 b) noexcept {
    return {(a.y * b.z) - (a.z * b.y), (a.z * b.x) - (a.x * b.z), (a.x * b.y) - (a.y * b.x)};
}

/// Each component multiplied by the same one of the other.
[[nodiscard]] constexpr Vec3 scaled(Vec3 a, Vec3 b) noexcept {
    return {a.x * b.x, a.y * b.y, a.z * b.z};
}

[[nodiscard]] inline float length(Vec3 a) noexcept {
    return std::sqrt(dot(a, a));
}

/// `a` made one long; the zero vector stays zero.
[[nodiscard]] inline Vec3 normalize(Vec3 a) noexcept {
    const float size = length(a);
    return size > 0.0F ? a / size : Vec3{};
}

[[nodiscard]] constexpr Vec3 lerp(Vec3 a, Vec3 b, float t) noexcept {
    return a + ((b - a) * t);
}

[[nodiscard]] constexpr float radians(float degrees) noexcept {
    return degrees * (std::numbers::pi_v<float> / 180.0F);
}

[[nodiscard]] constexpr float degrees(float radians) noexcept {
    return radians * (180.0F / std::numbers::pi_v<float>);
}

/// A rotation, as a unit quaternion (x, y, z the axis times sin(angle / 2), w its cos).
struct Quat {
    float x = 0.0F;
    float y = 0.0F;
    float z = 0.0F;
    float w = 1.0F;

    /// The rotation of `angle` radians around `axis` (any length but zero), counter-clockwise
    /// when the axis points at the viewer.
    [[nodiscard]] static Quat axis_angle(Vec3 axis, float angle) noexcept {
        const Vec3 unit = normalize(axis);
        const float half = angle * 0.5F;
        const float s = math::sin(half);
        return {unit.x * s, unit.y * s, unit.z * s, math::cos(half)};
    }

    /// Roll around Z, then pitch around X, then yaw around Y, all in degrees: the angles of a
    /// `transform3d.Rotation`. A yaw of 90 turns +X towards -Z (counter-clockwise seen from above).
    [[nodiscard]] static Quat euler_degrees(float yaw, float pitch, float roll) noexcept;

    /// `a * b` turns by `b` first, then by `a`, as matrices do.
    friend constexpr Quat operator*(Quat a, Quat b) noexcept {
        return {(a.w * b.x) + (a.x * b.w) + (a.y * b.z) - (a.z * b.y),
                (a.w * b.y) - (a.x * b.z) + (a.y * b.w) + (a.z * b.x),
                (a.w * b.z) + (a.x * b.y) - (a.y * b.x) + (a.z * b.w),
                (a.w * b.w) - (a.x * b.x) - (a.y * b.y) - (a.z * b.z)};
    }
    friend constexpr bool operator==(Quat, Quat) = default;
};

inline Quat Quat::euler_degrees(float yaw, float pitch, float roll) noexcept {
    return axis_angle({0.0F, 1.0F, 0.0F}, radians(yaw)) *
           axis_angle({1.0F, 0.0F, 0.0F}, radians(pitch)) *
           axis_angle({0.0F, 0.0F, 1.0F}, radians(roll));
}

[[nodiscard]] inline Quat normalize(Quat q) noexcept {
    const float size = std::sqrt((q.x * q.x) + (q.y * q.y) + (q.z * q.z) + (q.w * q.w));
    if (size <= 0.0F) {
        return {};
    }
    return {detail::divide(q.x, size), detail::divide(q.y, size), detail::divide(q.z, size),
            detail::divide(q.w, size)};
}

/// The opposite rotation (of a unit quaternion).
[[nodiscard]] constexpr Quat conjugate(Quat q) noexcept {
    return {-q.x, -q.y, -q.z, q.w};
}

/// `v` turned by `q`.
[[nodiscard]] constexpr Vec3 rotate(Quat q, Vec3 v) noexcept {
    const Vec3 axis{q.x, q.y, q.z};
    const Vec3 t = cross(axis, v) * 2.0F;
    return v + (t * q.w) + cross(axis, t);
}

/// `q` after turning for `seconds` at `angular` (radians a second around each axis, in the
/// world's frame), made unit again: how a spinning body's orientation moves in one tick.
[[nodiscard]] inline Quat integrate(Quat q, Vec3 angular, float seconds) noexcept {
    const float speed = length(angular);
    if (speed <= 0.0F || seconds == 0.0F) {
        return q;
    }
    return normalize(Quat::axis_angle(angular, speed * seconds) * q);
}

/// What turns straight up (Y) into `share` (0 to 1) of the way to `up` (of length 1), without
/// spinning around it: a thing leaning with the slope it stands on.
[[nodiscard]] inline Quat lean_towards(Vec3 up, float share) noexcept {
    const Vec3 axis = cross(Vec3{0.0F, 1.0F, 0.0F}, up);
    const float sine = length(axis);
    if (sine < 1e-6F) {
        return {};
    }
    return Quat::axis_angle(axis, math::atan2(sine, up.y) * share);
}

/// The rotation part of the way from `a` to `b` (0 gives a, 1 gives b), along the shortest arc.
[[nodiscard]] inline Quat slerp(Quat a, Quat b, float t) noexcept {
    float cosine = (a.x * b.x) + (a.y * b.y) + (a.z * b.z) + (a.w * b.w);
    if (cosine < 0.0F) {
        b = {-b.x, -b.y, -b.z, -b.w};
        cosine = -cosine;
    }
    float wa = 1.0F - t;
    float wb = t;
    if (cosine < 0.9995F) {
        const float angle = math::acos(cosine);
        const float s = math::sin(angle);
        wa = detail::divide(math::sin((1.0F - t) * angle), s);
        wb = detail::divide(math::sin(t * angle), s);
    }
    return normalize(Quat{(a.x * wa) + (b.x * wb), (a.y * wa) + (b.y * wb), (a.z * wa) + (b.z * wb),
                          (a.w * wa) + (b.w * wb)});
}

/// A 4 x 4 matrix, column-major: `m[column * 4 + row]`.
struct Mat4 {
    std::array<float, 16> m{1.0F, 0.0F, 0.0F, 0.0F, 0.0F, 1.0F, 0.0F, 0.0F,
                            0.0F, 0.0F, 1.0F, 0.0F, 0.0F, 0.0F, 0.0F, 1.0F};

    // NOLINTBEGIN(cppcoreguidelines-pro-bounds-constant-array-index): row and column
    // are below 4 by contract, as the index of any array.
    [[nodiscard]] constexpr float at(std::size_t row, std::size_t column) const noexcept {
        return m[(column * 4U) + row];
    }
    constexpr float& at(std::size_t row, std::size_t column) noexcept {
        return m[(column * 4U) + row];
    }
    // NOLINTEND(cppcoreguidelines-pro-bounds-constant-array-index)

    [[nodiscard]] static constexpr Mat4 identity() noexcept { return {}; }

    [[nodiscard]] static constexpr Mat4 translation(Vec3 t) noexcept {
        Mat4 r;
        r.at(0, 3) = t.x;
        r.at(1, 3) = t.y;
        r.at(2, 3) = t.z;
        return r;
    }

    [[nodiscard]] static constexpr Mat4 scaling(Vec3 s) noexcept {
        Mat4 r;
        r.at(0, 0) = s.x;
        r.at(1, 1) = s.y;
        r.at(2, 2) = s.z;
        return r;
    }

    [[nodiscard]] static constexpr Mat4 rotation(Quat q) noexcept {
        const float xx = q.x * q.x;
        const float yy = q.y * q.y;
        const float zz = q.z * q.z;
        const float xy = q.x * q.y;
        const float xz = q.x * q.z;
        const float yz = q.y * q.z;
        const float wx = q.w * q.x;
        const float wy = q.w * q.y;
        const float wz = q.w * q.z;
        Mat4 r;
        r.at(0, 0) = 1.0F - (2.0F * (yy + zz));
        r.at(0, 1) = 2.0F * (xy - wz);
        r.at(0, 2) = 2.0F * (xz + wy);
        r.at(1, 0) = 2.0F * (xy + wz);
        r.at(1, 1) = 1.0F - (2.0F * (xx + zz));
        r.at(1, 2) = 2.0F * (yz - wx);
        r.at(2, 0) = 2.0F * (xz - wy);
        r.at(2, 1) = 2.0F * (yz + wx);
        r.at(2, 2) = 1.0F - (2.0F * (xx + yy));
        return r;
    }

    /// Scaled by `s`, then turned by `q`, then moved to `t`: where a shape of the given size,
    /// orientation and place is in the world.
    [[nodiscard]] static constexpr Mat4 compose(Vec3 t, Quat q, Vec3 s) noexcept {
        Mat4 r = rotation(q);
        for (std::size_t row = 0; row < 3U; row += 1U) {
            r.at(row, 0) *= s.x;
            r.at(row, 1) *= s.y;
            r.at(row, 2) *= s.z;
        }
        r.at(0, 3) = t.x;
        r.at(1, 3) = t.y;
        r.at(2, 3) = t.z;
        return r;
    }

    /// The view of an eye at `eye` looking at `target`, `up` pointing up on the screen: the
    /// world as the eye sees it, looking down its -Z.
    [[nodiscard]] static Mat4 look_at(Vec3 eye, Vec3 target, Vec3 up) noexcept {
        const Vec3 forward = normalize(target - eye);
        Vec3 side = cross(forward, up);
        if (dot(side, side) <= 1e-12F) {
            side = cross(forward, std::abs(forward.y) < 0.99F ? Vec3{0.0F, 1.0F, 0.0F}
                                                              : Vec3{0.0F, 0.0F, -1.0F});
        }
        side = normalize(side);
        const Vec3 upward = cross(side, forward);
        Mat4 r;
        r.at(0, 0) = side.x;
        r.at(0, 1) = side.y;
        r.at(0, 2) = side.z;
        r.at(1, 0) = upward.x;
        r.at(1, 1) = upward.y;
        r.at(1, 2) = upward.z;
        r.at(2, 0) = -forward.x;
        r.at(2, 1) = -forward.y;
        r.at(2, 2) = -forward.z;
        r.at(0, 3) = -dot(side, eye);
        r.at(1, 3) = -dot(upward, eye);
        r.at(2, 3) = dot(forward, eye);
        return r;
    }

    /// A perspective of `fov_y` radians from top to bottom, for a screen `aspect` (width /
    /// height) wide; depth from 0 at `z_near` to 1 at `z_far`.
    [[nodiscard]] static Mat4 perspective(float fov_y, float aspect, float z_near,
                                          float z_far) noexcept {
        const float f = detail::divide(1.0F, math::tan(fov_y * 0.5F));
        Mat4 r;
        r.at(0, 0) = detail::divide(f, aspect);
        r.at(1, 1) = f;
        r.at(2, 2) = detail::divide(z_far, z_near - z_far);
        r.at(2, 3) = detail::divide(z_near * z_far, z_near - z_far);
        r.at(3, 2) = -1.0F;
        r.at(3, 3) = 0.0F;
        return r;
    }

    /// A view without perspective, `height` world units from top to bottom; depth as above.
    [[nodiscard]] static constexpr Mat4 orthographic(float height, float aspect, float z_near,
                                                     float z_far) noexcept {
        Mat4 r;
        r.at(0, 0) = detail::divide(2.0F, height * aspect);
        r.at(1, 1) = detail::divide(2.0F, height);
        r.at(2, 2) = detail::divide(1.0F, z_near - z_far);
        r.at(2, 3) = detail::divide(z_near, z_near - z_far);
        return r;
    }

    friend constexpr Mat4 operator*(const Mat4& a, const Mat4& b) noexcept {
        Mat4 r;
        for (std::size_t column = 0; column < 4U; column += 1U) {
            for (std::size_t row = 0; row < 4U; row += 1U) {
                float sum = 0.0F;
                for (std::size_t k = 0; k < 4U; k += 1U) {
                    sum += a.at(row, k) * b.at(k, column);
                }
                r.at(row, column) = sum;
            }
        }
        return r;
    }

    /// The point `p` moved by this matrix (its fourth coordinate taken as 1, not divided).
    [[nodiscard]] constexpr Vec3 point(Vec3 p) const noexcept {
        return {(at(0, 0) * p.x) + (at(0, 1) * p.y) + (at(0, 2) * p.z) + at(0, 3),
                (at(1, 0) * p.x) + (at(1, 1) * p.y) + (at(1, 2) * p.z) + at(1, 3),
                (at(2, 0) * p.x) + (at(2, 1) * p.y) + (at(2, 2) * p.z) + at(2, 3)};
    }

    /// The direction `d` turned and scaled by this matrix (not moved).
    [[nodiscard]] constexpr Vec3 direction(Vec3 d) const noexcept {
        return {(at(0, 0) * d.x) + (at(0, 1) * d.y) + (at(0, 2) * d.z),
                (at(1, 0) * d.x) + (at(1, 1) * d.y) + (at(1, 2) * d.z),
                (at(2, 0) * d.x) + (at(2, 1) * d.y) + (at(2, 2) * d.z)};
    }

    /// The four coordinates of `p` (with w = 1) through this matrix: clip space for a projection.
    [[nodiscard]] constexpr std::array<float, 4> clip(Vec3 p) const noexcept {
        std::array<float, 4> r{};
        for (std::size_t row = 0; row < 4U; row += 1U) {
            // NOLINTNEXTLINE(cppcoreguidelines-pro-bounds-constant-array-index): row is below 4.
            r[row] = (at(row, 0) * p.x) + (at(row, 1) * p.y) + (at(row, 2) * p.z) + at(row, 3);
        }
        return r;
    }

    friend constexpr bool operator==(const Mat4&, const Mat4&) = default;
};

[[nodiscard]] constexpr Mat4 transpose(const Mat4& a) noexcept {
    Mat4 r;
    for (std::size_t row = 0; row < 4U; row += 1U) {
        for (std::size_t column = 0; column < 4U; column += 1U) {
            // NOLINTNEXTLINE(readability-suspicious-call-argument): the swap is the point.
            r.at(row, column) = a.at(column, row);
        }
    }
    return r;
}

/// The inverse of the upper 3 x 3 part of `a`, transposed, in a 4 x 4 matrix: what turns the
/// normals of a shape that `a` placed (it stays right with a scale that differs by axis). The
/// identity when that part cannot be inverted.
[[nodiscard]] inline Mat4 normal_matrix(const Mat4& a) noexcept {
    const float a00 = a.at(0, 0);
    const float a01 = a.at(0, 1);
    const float a02 = a.at(0, 2);
    const float a10 = a.at(1, 0);
    const float a11 = a.at(1, 1);
    const float a12 = a.at(1, 2);
    const float a20 = a.at(2, 0);
    const float a21 = a.at(2, 1);
    const float a22 = a.at(2, 2);
    const float c00 = (a11 * a22) - (a12 * a21);
    const float c01 = (a12 * a20) - (a10 * a22);
    const float c02 = (a10 * a21) - (a11 * a20);
    const float det = (a00 * c00) + (a01 * c01) + (a02 * c02);
    if (std::abs(det) <= 1e-20F) {
        return {};
    }
    const float inv = detail::divide(1.0F, det);
    // The cofactor matrix divided by the determinant is the inverse transposed.
    Mat4 r;
    r.at(0, 0) = c00 * inv;
    r.at(0, 1) = c01 * inv;
    r.at(0, 2) = c02 * inv;
    r.at(1, 0) = ((a02 * a21) - (a01 * a22)) * inv;
    r.at(1, 1) = ((a00 * a22) - (a02 * a20)) * inv;
    r.at(1, 2) = ((a01 * a20) - (a00 * a21)) * inv;
    r.at(2, 0) = ((a01 * a12) - (a02 * a11)) * inv;
    r.at(2, 1) = ((a02 * a10) - (a00 * a12)) * inv;
    r.at(2, 2) = ((a00 * a11) - (a01 * a10)) * inv;
    return r;
}

/// The inverse of `a`: what undoes it (a projection undone gives back points of the world). The
/// identity when it cannot be inverted.
[[nodiscard]] inline Mat4 inverse(const Mat4& a) noexcept {
    const std::array<float, 16>& m = a.m;
    std::array<float, 16> inv{};
    inv[0] = m[5] * m[10] * m[15] - m[5] * m[11] * m[14] - m[9] * m[6] * m[15] +
             m[9] * m[7] * m[14] + m[13] * m[6] * m[11] - m[13] * m[7] * m[10];
    inv[4] = -m[4] * m[10] * m[15] + m[4] * m[11] * m[14] + m[8] * m[6] * m[15] -
             m[8] * m[7] * m[14] - m[12] * m[6] * m[11] + m[12] * m[7] * m[10];
    inv[8] = m[4] * m[9] * m[15] - m[4] * m[11] * m[13] - m[8] * m[5] * m[15] +
             m[8] * m[7] * m[13] + m[12] * m[5] * m[11] - m[12] * m[7] * m[9];
    inv[12] = -m[4] * m[9] * m[14] + m[4] * m[10] * m[13] + m[8] * m[5] * m[14] -
              m[8] * m[6] * m[13] - m[12] * m[5] * m[10] + m[12] * m[6] * m[9];
    inv[1] = -m[1] * m[10] * m[15] + m[1] * m[11] * m[14] + m[9] * m[2] * m[15] -
             m[9] * m[3] * m[14] - m[13] * m[2] * m[11] + m[13] * m[3] * m[10];
    inv[5] = m[0] * m[10] * m[15] - m[0] * m[11] * m[14] - m[8] * m[2] * m[15] +
             m[8] * m[3] * m[14] + m[12] * m[2] * m[11] - m[12] * m[3] * m[10];
    inv[9] = -m[0] * m[9] * m[15] + m[0] * m[11] * m[13] + m[8] * m[1] * m[15] -
             m[8] * m[3] * m[13] - m[12] * m[1] * m[11] + m[12] * m[3] * m[9];
    inv[13] = m[0] * m[9] * m[14] - m[0] * m[10] * m[13] - m[8] * m[1] * m[14] +
              m[8] * m[2] * m[13] + m[12] * m[1] * m[10] - m[12] * m[2] * m[9];
    inv[2] = m[1] * m[6] * m[15] - m[1] * m[7] * m[14] - m[5] * m[2] * m[15] + m[5] * m[3] * m[14] +
             m[13] * m[2] * m[7] - m[13] * m[3] * m[6];
    inv[6] = -m[0] * m[6] * m[15] + m[0] * m[7] * m[14] + m[4] * m[2] * m[15] -
             m[4] * m[3] * m[14] - m[12] * m[2] * m[7] + m[12] * m[3] * m[6];
    inv[10] = m[0] * m[5] * m[15] - m[0] * m[7] * m[13] - m[4] * m[1] * m[15] +
              m[4] * m[3] * m[13] + m[12] * m[1] * m[7] - m[12] * m[3] * m[5];
    inv[14] = -m[0] * m[5] * m[14] + m[0] * m[6] * m[13] + m[4] * m[1] * m[14] -
              m[4] * m[2] * m[13] - m[12] * m[1] * m[6] + m[12] * m[2] * m[5];
    inv[3] = -m[1] * m[6] * m[11] + m[1] * m[7] * m[10] + m[5] * m[2] * m[11] -
             m[5] * m[3] * m[10] - m[9] * m[2] * m[7] + m[9] * m[3] * m[6];
    inv[7] = m[0] * m[6] * m[11] - m[0] * m[7] * m[10] - m[4] * m[2] * m[11] + m[4] * m[3] * m[10] +
             m[8] * m[2] * m[7] - m[8] * m[3] * m[6];
    inv[11] = -m[0] * m[5] * m[11] + m[0] * m[7] * m[9] + m[4] * m[1] * m[11] - m[4] * m[3] * m[9] -
              m[8] * m[1] * m[7] + m[8] * m[3] * m[5];
    inv[15] = m[0] * m[5] * m[10] - m[0] * m[6] * m[9] - m[4] * m[1] * m[10] + m[4] * m[2] * m[9] +
              m[8] * m[1] * m[6] - m[8] * m[2] * m[5];
    const float det = m[0] * inv[0] + m[1] * inv[4] + m[2] * inv[8] + m[3] * inv[12];
    if (std::abs(det) <= 1e-30F) {
        return {};
    }
    Mat4 r;
    for (std::size_t i = 0; i < 16U; i += 1U) {
        // NOLINTNEXTLINE(cppcoreguidelines-pro-bounds-constant-array-index): i is below 16.
        r.m[i] = detail::divide(inv[i], det);
    }
    return r;
}

} // namespace ge
