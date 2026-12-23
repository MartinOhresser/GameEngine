#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/model_library.hpp"
#include "ge/app/pose.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/mod/animation3d/animation3d.gen.hpp"
#include "ge/mod/model3d/model3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform2d/world_speed.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "place.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <utility>
#include <vector>

namespace ge::mod::animation3d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;
/// How quickly `Animator.moving` follows the speed of the entity, in seconds.
constexpr float settling = 0.08F;
/// A clip that follows the ground plays at most this many times its pace: further in one tick is
/// a jump (a respawn, a teleport), not steps.
constexpr float quickest = 4.0F;

/// What the systems read of the world for a tick.
struct Stage {
    const ecs::World* world = nullptr;
    const app::ModelLibrary* library = nullptr;
    const app::FieldTable* fields = nullptr;
    std::vector<Clip> clips;
    float delta = 0.0F; ///< Seconds the world moves by this tick.
};

/// One entity being animated.
struct Actor {
    ecs::Entity entity;
    std::uint32_t model = 0;
    float size = 1.0F;     ///< How much bigger than its file it is drawn.
    float distance = 0.0F; ///< Along the ground, this tick.
};

const app::ModelAnimation* animation_of(const Stage& stage, const Actor& actor,
                                        std::uint32_t name) {
    return stage.library == nullptr ? nullptr : stage.library->find(actor.model, name);
}

bool within(const Stage& stage, ecs::Entity entity, std::uint32_t field, float min, float max,
            bool absolute) {
    if (field == none) {
        return true;
    }
    const std::optional<double> number = app::number_in(*stage.world, stage.fields, entity, field);
    if (!number) {
        return false;
    }
    const double value = absolute ? std::abs(*number) : *number;
    return value >= static_cast<double>(min) && value <= static_cast<double>(max);
}

/// The clip of `set` the entity's state asks for, by its place among the clips; none if none.
std::uint32_t chosen(const Stage& stage, const Actor& actor, std::uint32_t set) {
    std::uint32_t best = none;
    for (std::size_t i = 0; i < stage.clips.size(); i += 1U) {
        const Clip& clip = stage.clips[i];
        if (clip.set == set && (best == none || clip.priority > stage.clips[best].priority) &&
            animation_of(stage, actor, clip.animation) != nullptr &&
            within(stage, actor.entity, clip.field, clip.min, clip.max, clip.absolute) &&
            within(stage, actor.entity, clip.and_field, clip.and_min, clip.and_max, false)) {
            best = static_cast<std::uint32_t>(i);
        }
    }
    return best;
}

/// How many units a second a clip walks at its own pace; 0 when it does not follow the ground.
float stride_of(const Clip& clip, const app::ModelAnimation& animation, const Actor& actor) {
    const float own = clip.stride > 0.0F ? clip.stride : animation.speed;
    return clip.stride < 0.0F ? 0.0F : own * actor.size;
}

/// A share of 1 that depends on the entity only.
float share_of(ecs::Entity entity) {
    const std::uint32_t mixed = (entity.index() + 1U) * 0x9E3779B1U;
    return static_cast<float>(mixed >> 16U) / 65536.0F;
}

bool goes_on(const Clip& clip, const app::ModelAnimation& animation) {
    return animation.loops && !clip.once;
}

/// Where the last moment of an animation is: just before its end when the file says it loops,
/// where the end is the start again.
float last_moment(const app::ModelAnimation& animation) {
    return animation.loops ? animation.duration * 0.9999F : animation.duration;
}

/// Passes the pose to the clip `next`.
void start(const Stage& stage, const Actor& actor, Animator& animator, model3d::Pose& pose,
           std::uint32_t next) {
    const Clip& clip = stage.clips[next];
    const app::ModelAnimation& animation = *animation_of(stage, actor, clip.animation);
    const bool first = animator.clip == none;
    const app::ModelAnimation* playing = animation_of(stage, actor, pose.animation);
    const bool followed = !first && playing != nullptr && playing->duration > 0.0F &&
                          stride_of(stage.clips[animator.clip], *playing, actor) > 0.0F;
    animator.clip = next;
    if (playing == &animation && !first) {
        return; // another way of playing the same animation goes on from where it is
    }
    float time = clip.speed < 0.0F && !first ? last_moment(animation) : 0.0F;
    if (followed && stride_of(clip, animation, actor) > 0.0F) {
        time = pose.time / playing->duration * animation.duration; // the feet keep their step
    } else if (clip.scatter) {
        time = share_of(actor.entity) * animation.duration;
    }
    if (first || clip.fade <= 0.0F) {
        pose.before = none;
        pose.share = 1.0F;
    } else {
        // Leaving a clip that was itself only half there: what weighed most is what is left.
        if (pose.share >= 0.5F) {
            pose.before = pose.animation;
            pose.before_time = pose.time;
            pose.before_step = pose.step;
        }
        pose.share = 0.0F;
    }
    pose.animation = clip.animation;
    pose.time = time;
}

/// Raises the clip's action when the tick from `from` to `to` passes its moment.
bool acts(const Clip& clip, const app::ModelAnimation& animation, float from, float to) {
    float at = clip.action_at >= 0.0F ? clip.action_at : animation.hit;
    at = at >= 0.0F ? std::min(at, last_moment(animation)) : last_moment(animation);
    if (from == to) {
        return false;
    }
    if (from < to) {
        return from < at && at <= to;
    }
    // Forwards past the end and again from the start; a clip played backwards does nothing.
    return clip.speed > 0.0F && goes_on(clip, animation) && (at > from || at <= to);
}

/// Plays the clip by one tick.
void advance(const Stage& stage, const Actor& actor, Animator& animator, model3d::Pose& pose) {
    const Clip& clip = stage.clips[animator.clip];
    const app::ModelAnimation* animation = animation_of(stage, actor, clip.animation);
    animator.acted = false;
    if (animation == nullptr || pose.animation != clip.animation) {
        return;
    }
    const float stride = stride_of(clip, *animation, actor);
    float step = stage.delta * clip.speed * animator.speed;
    if (animator.undoing) {
        step = -std::abs(step);
    } else if (stride > 0.0F) {
        step = std::min(actor.distance / stride, stage.delta * quickest);
    }
    const float from = pose.time;
    if (goes_on(clip, *animation) && !animator.undoing) {
        pose.time = app::moment_in(*animation, from + step);
        pose.step = step;
    } else {
        pose.time = std::clamp(from + step, 0.0F, last_moment(*animation));
        pose.step = pose.time - from;
    }
    animator.acted = !animator.undoing && acts(clip, *animation, from, pose.time);
    if (pose.share >= 1.0F) {
        pose.before = none;
        pose.before_time = pose.before_step = pose.share_step = 0.0F;
        return;
    }
    pose.before_time += pose.before_step;
    const float share =
        clip.fade <= 0.0F ? 1.0F : std::min(pose.share + (stage.delta / clip.fade), 1.0F);
    pose.share_step = share - pose.share;
    pose.share = share;
}

/// Gives the entity the clip its state asks for, once the one it plays lets it go.
void follow(const Stage& stage, const Actor& actor, Animator& animator, model3d::Pose& pose) {
    const std::uint32_t wanted = chosen(stage, actor, animator.set);
    if (animator.clip >= stage.clips.size()) {
        animator.clip = none; // the clips are not those of before (another scene)
        animator.undoing = false;
    }
    if (wanted == none) {
        return;
    }
    if (wanted == animator.clip) {
        animator.undoing = false;
        return;
    }
    if (animator.clip != none && stage.clips[animator.clip].undo && pose.time > 0.0F &&
        pose.animation == stage.clips[animator.clip].animation) {
        animator.undoing = true;
        return;
    }
    animator.undoing = false;
    start(stage, actor, animator, pose, wanted);
}

/// What the clip played puts in the entity's hand; nothing when its set never does.
std::optional<model3d::Held> held_by(const Stage& stage, const Animator& animator) {
    if (std::ranges::none_of(stage.clips, [&animator](const Clip& clip) {
            return clip.set == animator.set && clip.hold != none;
        })) {
        return std::nullopt;
    }
    model3d::Held held;
    held.shown = false;
    if (animator.clip < stage.clips.size() && stage.clips[animator.clip].hold != none) {
        const Clip& clip = stage.clips[animator.clip];
        held = {clip.hold, clip.socket, clip.grip, 1.0F, true};
    }
    return held;
}

/// Measures how far the entity went along the ground, and how fast it goes.
void measure(const Stage& stage, Animator& animator, Actor& actor) {
    const std::optional<Place> place = place_of(*stage.world, actor.entity);
    if (!place) {
        return;
    }
    const bool riding = is_riding(*stage.world, actor.entity);
    if (animator.known && !riding) {
        const float dx = place->x - animator.last_x;
        const float dz = place->z - animator.last_z;
        actor.distance = std::sqrt((dx * dx) + (dz * dz));
    }
    animator.last_x = place->x;
    animator.last_z = place->z;
    // Where it is put down is not a step either.
    animator.known = !riding;
    if (stage.delta > 0.0F) {
        const float speed = actor.distance / stage.delta;
        animator.moving += (speed - animator.moving) * std::min(stage.delta / settling, 1.0F);
        if (speed <= 0.0F && animator.moving < 1e-3F) {
            animator.moving = 0.0F; // at rest, not an ever smaller number
        }
    }
}

/// A switched off entity keeps its pose as it is.
void freeze(Animator& animator, model3d::Pose* pose) {
    animator.acted = false;
    if (pose != nullptr) {
        pose->step = pose->before_step = pose->share_step = 0.0F;
    }
}

using Holding = std::vector<std::pair<ecs::Entity, model3d::Held>>;

/// Puts what the clip holds in the entity's hand; `later` when it has never held anything.
void hold(ecs::World& world, ecs::Entity entity, const std::optional<model3d::Held>& held,
          Holding& later) {
    if (!held) {
        return;
    }
    if (auto* in_hand = world.get<model3d::Held>(entity); in_hand != nullptr) {
        *in_hand = *held;
    } else if (held->shown) {
        later.emplace_back(entity, *held);
    }
}

void raise(ecs::World& world, std::uint32_t action) {
    auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    if (actions != nullptr && names != nullptr && action < names->names.size()) {
        actions->raise(names->names[action]);
    }
}

} // namespace

void animate(ecs::World& world) {
    Stage stage;
    stage.world = &world;
    stage.library = world.resource<app::ModelLibrary>();
    stage.fields = world.resource<app::FieldTable>();
    stage.delta =
        world.resource<app::Time>()->fixed_delta * std::max(transform2d::world_speed(world), 0.0F);
    world.each<const Clip>(
        [&stage](ecs::Entity, const Clip& clip) { stage.clips.push_back(clip); });
    std::vector<std::pair<ecs::Entity, model3d::Pose>> posed;
    Holding holding;
    std::vector<std::uint32_t> raised;
    world.each<Animator, const model3d::Model>([&](ecs::Entity entity, Animator& animator,
                                                   const model3d::Model& model) {
        auto* own = world.get<model3d::Pose>(entity);
        if (world.has<transform2d::Disabled>(entity)) {
            freeze(animator, own);
            return;
        }
        const auto* scale = world.get<transform3d::Scale>(entity);
        Actor actor{entity, model.model, model.scale * (scale == nullptr ? 1.0F : scale->y), 0.0F};
        measure(stage, animator, actor);
        model3d::Pose pose = own == nullptr ? model3d::Pose{} : *own;
        follow(stage, actor, animator, pose);
        if (animator.clip == none) {
            return;
        }
        advance(stage, actor, animator, pose);
        if (animator.acted && stage.clips[animator.clip].action != none) {
            raised.push_back(stage.clips[animator.clip].action);
        }
        if (own != nullptr) {
            *own = pose;
        } else {
            posed.emplace_back(entity, pose);
        }
        hold(world, entity, held_by(stage, animator), holding);
    });
    for (const std::uint32_t action : raised) {
        raise(world, action);
    }
    for (const auto& [entity, pose] : posed) {
        static_cast<void>(world.insert(entity, pose));
    }
    for (const auto& [entity, held] : holding) {
        static_cast<void>(world.insert(entity, held));
    }
}

} // namespace ge::mod::animation3d
