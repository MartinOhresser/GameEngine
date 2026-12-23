#pragma once

// Where the nodes of a model are at a moment of one of its animations (ADR 0023). Pure functions
// of the model and of the moment: whoever draws the model asks for its pose, nothing is kept.

#include "ge/app/model.hpp"
#include "ge/core/math3d.hpp"

#include <vector>

namespace ge::app {

/// A moment of an animation of a model.
struct AnimationMoment {
    int animation = -1; ///< Its index in the model's animations; -1: as the file places the nodes.
    float time = 0.0F;  ///< Seconds from its start.
};

/// `time` brought into the animation: again from its start when it loops, else held at its ends.
[[nodiscard]] float moment_in(const ModelAnimation& animation, float time) noexcept;

/// Adds to `out` what moves each node of `model` from where the file puts it to where it is at
/// this moment, `share` (0 to 1) of the way from `before` to `now`: one matrix a node, in the
/// model's space. A vertex of a node, or a socket, goes through the matrix of its node.
void add_pose(const ModelData& model, const AnimationMoment& before, const AnimationMoment& now,
              float share, std::vector<Mat4>& out);

} // namespace ge::app
