#include "ge/app/pose.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <vector>

namespace ge::app {

namespace {

/// Where a node is in its parent, and whether an animation says so.
struct Local {
    Vec3 translation;
    Quat rotation;
    Vec3 scale;
    bool moved = false;
};

Vec3 vec(const std::array<float, 4>& v) noexcept {
    return {v[0], v[1], v[2]};
}

/// The straight way from `a` to `b` on the shortest side, made unit again: at the small steps
/// between two moments it cannot be told from slerp, and costs far less.
Quat between(Quat a, Quat b, float t) noexcept {
    const float side = (a.x * b.x) + (a.y * b.y) + (a.z * b.z) + (a.w * b.w) < 0.0F ? -t : t;
    const float rest = 1.0F - t;
    return normalize(Quat{(a.x * rest) + (b.x * side), (a.y * rest) + (b.y * side),
                          (a.z * rest) + (b.z * side), (a.w * rest) + (b.w * side)});
}

void apply(const ModelTrack& track, float time, Local& local) {
    const auto after = std::ranges::upper_bound(track.times, time);
    const auto next = static_cast<std::size_t>(after - track.times.begin());
    const std::size_t last = track.times.size() - 1U;
    const std::size_t from = next == 0U ? 0U : next - 1U;
    const std::size_t to = std::min(next, last);
    float t = 0.0F;
    if (to > from && !track.steps) {
        t = (time - track.times[from]) / (track.times[to] - track.times[from]);
    }
    const std::array<float, 4>& a = track.values[from];
    const std::array<float, 4>& b = track.values[to];
    switch (track.moves) {
    case ModelTrack::Moves::Translation:
        local.translation = lerp(vec(a), vec(b), t);
        break;
    case ModelTrack::Moves::Rotation:
        local.rotation = between(Quat{a[0], a[1], a[2], a[3]}, Quat{b[0], b[1], b[2], b[3]}, t);
        break;
    case ModelTrack::Moves::Scale:
        local.scale = lerp(vec(a), vec(b), t);
        break;
    }
    local.moved = true;
}

/// The nodes in their parents at a moment.
void sample(const ModelData& model, const AnimationMoment& moment, std::vector<Local>& out) {
    out.clear();
    for (const ModelNode& node : model.nodes) {
        const std::array<float, 4>& r = node.rotation;
        out.push_back({node.translation, Quat{r[0], r[1], r[2], r[3]}, node.scale, false});
    }
    if (moment.animation < 0 ||
        static_cast<std::size_t>(moment.animation) >= model.animations.size()) {
        return;
    }
    const ModelAnimation& animation = model.animations[static_cast<std::size_t>(moment.animation)];
    const float time = moment_in(animation, moment.time);
    for (const ModelTrack& track : animation.tracks) {
        if (track.node < out.size() && !track.times.empty()) {
            apply(track, time, out[track.node]);
        }
    }
}

} // namespace

float moment_in(const ModelAnimation& animation, float time) noexcept {
    if (animation.duration <= 0.0F) {
        return 0.0F;
    }
    if (!animation.loops) {
        return std::clamp(time, 0.0F, animation.duration);
    }
    const float turned = std::fmod(time, animation.duration);
    return turned < 0.0F ? turned + animation.duration : turned;
}

void add_pose(const ModelData& model, const AnimationMoment& before, const AnimationMoment& now,
              float share, std::vector<Mat4>& out) {
    std::vector<Local> locals;
    std::vector<Local> others;
    sample(model, now, locals);
    if (share < 1.0F) {
        sample(model, before, others);
        for (std::size_t i = 0; i < locals.size(); i += 1U) {
            if (!locals[i].moved && !others[i].moved) {
                continue;
            }
            locals[i] = {lerp(others[i].translation, locals[i].translation, share),
                         between(others[i].rotation, locals[i].rotation, share),
                         lerp(others[i].scale, locals[i].scale, share), true};
        }
    }
    // First where each node is in the model (a parent always comes before its children), then
    // what brings it there from where the file put it.
    const std::size_t first = out.size();
    out.resize(first + model.nodes.size());
    for (std::size_t i = 0; i < model.nodes.size(); i += 1U) {
        const ModelNode& node = model.nodes[i];
        const Local& local = locals[i];
        const Mat4 in_parent = local.moved
                                   ? Mat4::compose(local.translation, local.rotation, local.scale)
                                   : node.local;
        out[first + i] = node.parent < 0
                             ? in_parent
                             : out[first + static_cast<std::size_t>(node.parent)] * in_parent;
    }
    for (std::size_t i = 0; i < model.nodes.size(); i += 1U) {
        out[first + i] = out[first + i] * model.nodes[i].from_model;
    }
}

} // namespace ge::app
