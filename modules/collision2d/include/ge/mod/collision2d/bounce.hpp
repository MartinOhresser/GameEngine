#pragma once

#include <cmath>

namespace ge::mod::collision2d {

/// A bounce slower than this (units a second) stops the body: it comes to rest.
inline constexpr float bounce_rest = 40.0F;

/// The speed of a body after it hit something at `speed` (along the way it was stopped): thrown
/// back times `bounce` (Body.bounce), or 0 when that is too slow to bounce (or bounce is 0).
[[nodiscard]] inline float bounced(float speed, float bounce) {
    const float back = -speed * bounce;
    return std::abs(back) < bounce_rest ? 0.0F : back;
}

} // namespace ge::mod::collision2d
