#include "ge/core/math3d.hpp"

#include "../support/mini_test.hpp"

#include <cmath>
#include <numbers>

using ge::Mat4;
using ge::Quat;
using ge::Vec3;

namespace {

bool near(float a, float b, float tolerance = 1e-4F) {
    return std::abs(a - b) <= tolerance;
}

bool near(Vec3 a, Vec3 b, float tolerance = 1e-4F) {
    return near(a.x, b.x, tolerance) && near(a.y, b.y, tolerance) && near(a.z, b.z, tolerance);
}

constexpr float pi = std::numbers::pi_v<float>;

} // namespace

TEST_CASE("math3d: vectors add, scale, dot and cross") {
    const Vec3 a{1.0F, 2.0F, 3.0F};
    const Vec3 b{4.0F, -5.0F, 6.0F};
    CHECK((a + b) == (Vec3{5.0F, -3.0F, 9.0F}));
    CHECK((a - b) == (Vec3{-3.0F, 7.0F, -3.0F}));
    CHECK((a * 2.0F) == (Vec3{2.0F, 4.0F, 6.0F}));
    CHECK(ge::dot(a, b) == 12.0F);
    CHECK(ge::cross(Vec3{1.0F, 0.0F, 0.0F}, Vec3{0.0F, 1.0F, 0.0F}) == (Vec3{0.0F, 0.0F, 1.0F}));
    CHECK(near(ge::length(Vec3{3.0F, 4.0F, 0.0F}), 5.0F));
    CHECK(near(ge::normalize(Vec3{0.0F, 0.0F, -7.0F}), Vec3{0.0F, 0.0F, -1.0F}));
    CHECK(ge::normalize(Vec3{}) == Vec3{});
}

TEST_CASE("math3d: a yaw of 90 degrees turns +X towards -Z") {
    const Quat yaw = Quat::euler_degrees(90.0F, 0.0F, 0.0F);
    CHECK(near(ge::rotate(yaw, Vec3{1.0F, 0.0F, 0.0F}), Vec3{0.0F, 0.0F, -1.0F}));
    // A pitch of 90 turns -Z (forward) up towards +Y.
    const Quat pitch = Quat::euler_degrees(0.0F, 90.0F, 0.0F);
    CHECK(near(ge::rotate(pitch, Vec3{0.0F, 0.0F, -1.0F}), Vec3{0.0F, 1.0F, 0.0F}));
    // Roll first, then pitch, then yaw.
    const Quat all = Quat::euler_degrees(90.0F, 90.0F, 0.0F);
    CHECK(near(ge::rotate(all, Vec3{0.0F, 0.0F, -1.0F}), Vec3{0.0F, 1.0F, 0.0F}));
    CHECK(near(ge::rotate(all, Vec3{0.0F, 1.0F, 0.0F}), Vec3{1.0F, 0.0F, 0.0F}));
}

TEST_CASE("math3d: quaternions compose like the rotations they are") {
    const Quat a = Quat::axis_angle({0.0F, 1.0F, 0.0F}, pi / 2.0F);
    const Quat b = Quat::axis_angle({1.0F, 0.0F, 0.0F}, pi / 2.0F);
    const Vec3 v{0.0F, 0.0F, 1.0F};
    CHECK(near(ge::rotate(a * b, v), ge::rotate(a, ge::rotate(b, v))));
    CHECK(near(ge::rotate(ge::conjugate(a), ge::rotate(a, v)), v));
    // The matrix of a rotation turns points the same way.
    CHECK(near(Mat4::rotation(a * b).point(v), ge::rotate(a * b, v)));
}

TEST_CASE("math3d: integrating a spin turns by speed times time") {
    Quat q;
    // Half a turn a second around Y, for one second in 60 steps.
    for (int step = 0; step < 60; step += 1) {
        q = ge::integrate(q, Vec3{0.0F, pi, 0.0F}, 1.0F / 60.0F);
    }
    CHECK(near(ge::rotate(q, Vec3{1.0F, 0.0F, 0.0F}), Vec3{-1.0F, 0.0F, 0.0F}, 1e-3F));
    CHECK(ge::integrate(q, Vec3{}, 1.0F) == q);
}

TEST_CASE("math3d: slerp goes from one rotation to the other") {
    const Quat a;
    const Quat b = Quat::axis_angle({0.0F, 1.0F, 0.0F}, pi / 2.0F);
    const Quat half = ge::slerp(a, b, 0.5F);
    CHECK(near(ge::rotate(half, Vec3{1.0F, 0.0F, 0.0F}),
               Vec3{std::cos(pi / 4.0F), 0.0F, -std::sin(pi / 4.0F)}));
    CHECK(near(ge::rotate(ge::slerp(a, b, 1.0F), Vec3{1.0F, 0.0F, 0.0F}), Vec3{0.0F, 0.0F, -1.0F}));
}

TEST_CASE("math3d: compose scales, turns, then moves") {
    const Mat4 m = Mat4::compose({10.0F, 0.0F, 0.0F}, Quat::euler_degrees(90.0F, 0.0F, 0.0F),
                                 {2.0F, 1.0F, 1.0F});
    CHECK(near(m.point(Vec3{1.0F, 0.0F, 0.0F}), Vec3{10.0F, 0.0F, -2.0F}));
    CHECK(near(m.direction(Vec3{1.0F, 0.0F, 0.0F}), Vec3{0.0F, 0.0F, -2.0F}));
    const Mat4 same = Mat4::translation({10.0F, 0.0F, 0.0F}) *
                      Mat4::rotation(Quat::euler_degrees(90.0F, 0.0F, 0.0F)) *
                      Mat4::scaling({2.0F, 1.0F, 1.0F});
    CHECK(near(same.point(Vec3{1.0F, 2.0F, 3.0F}), m.point(Vec3{1.0F, 2.0F, 3.0F})));
    CHECK(near(ge::transpose(ge::transpose(m)).point(Vec3{1.0F, 2.0F, 3.0F}),
               m.point(Vec3{1.0F, 2.0F, 3.0F})));
}

TEST_CASE("math3d: the normal matrix keeps normals at right angles") {
    // A box stretched along X: its slanted face's normal must lean towards Y, not X.
    const Mat4 m = Mat4::scaling({4.0F, 1.0F, 1.0F});
    const Vec3 normal = ge::normalize(ge::normal_matrix(m).direction(Vec3{1.0F, 1.0F, 0.0F}));
    const Vec3 along_face = m.direction(Vec3{1.0F, -1.0F, 0.0F}); // a direction on that face
    CHECK(near(ge::dot(normal, along_face), 0.0F));
    CHECK(ge::normal_matrix(Mat4::scaling({0.0F, 1.0F, 1.0F})) == Mat4::identity());
}

TEST_CASE("math3d: look_at puts the target in front, down -Z") {
    const Mat4 view = Mat4::look_at({0.0F, 0.0F, 10.0F}, {0.0F, 0.0F, 0.0F}, {0.0F, 1.0F, 0.0F});
    CHECK(near(view.point(Vec3{0.0F, 0.0F, 0.0F}), Vec3{0.0F, 0.0F, -10.0F}));
    CHECK(near(view.point(Vec3{1.0F, 2.0F, 10.0F}), Vec3{1.0F, 2.0F, 0.0F}));
    // Looking straight down still gives a view (no up vector along the line of sight).
    const Mat4 down = Mat4::look_at({0.0F, 10.0F, 0.0F}, {0.0F, 0.0F, 0.0F}, {0.0F, 1.0F, 0.0F});
    CHECK(near(down.point(Vec3{0.0F, 0.0F, 0.0F}), Vec3{0.0F, 0.0F, -10.0F}));
}

TEST_CASE("math3d: projections map near to depth 0 and far to depth 1") {
    const Mat4 p = Mat4::perspective(pi / 2.0F, 2.0F, 1.0F, 100.0F);
    const auto at_near = p.clip(Vec3{0.0F, 0.0F, -1.0F});
    const auto at_far = p.clip(Vec3{0.0F, 0.0F, -100.0F});
    CHECK(near(at_near[2] / at_near[3], 0.0F));
    CHECK(near(at_far[2] / at_far[3], 1.0F));
    // 90 degrees of field: a point at 45 degrees up is at the top edge.
    const auto top = p.clip(Vec3{0.0F, 5.0F, -5.0F});
    CHECK(near(top[1] / top[3], 1.0F));
    const auto side = p.clip(Vec3{10.0F, 0.0F, -5.0F});
    CHECK(near(side[0] / side[3], 1.0F));

    const Mat4 o = Mat4::orthographic(10.0F, 1.0F, 1.0F, 11.0F);
    const auto corner = o.clip(Vec3{5.0F, 5.0F, -11.0F});
    CHECK(near(corner[0], 1.0F));
    CHECK(near(corner[1], 1.0F));
    CHECK(near(corner[2], 1.0F));
    CHECK(near(o.clip(Vec3{0.0F, 0.0F, -1.0F})[2], 0.0F));
}

TEST_CASE("math3d: the inverse undoes a matrix") {
    const Mat4 m = Mat4::perspective(1.0F, 1.5F, 0.5F, 50.0F) *
                   Mat4::look_at({3.0F, 4.0F, 5.0F}, {0.0F, 1.0F, 0.0F}, {0.0F, 1.0F, 0.0F});
    const Mat4 back = ge::inverse(m) * m;
    for (std::size_t row = 0; row < 4U; row += 1U) {
        for (std::size_t column = 0; column < 4U; column += 1U) {
            CHECK(near(back.at(row, column), row == column ? 1.0F : 0.0F));
        }
    }
    CHECK(ge::inverse(Mat4::scaling({0.0F, 1.0F, 1.0F})) == Mat4::identity());
}
