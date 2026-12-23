#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math3d.hpp"
#include "ge/core/noise.hpp"
#include "ge/ecs/entity.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/boat3d/boat3d.gen.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/collision3d/query.hpp"
#include "ge/mod/collision3d/touch.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/ground.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"
#include "ge/mod/water3d/surface.hpp"
#include "ge/mod/water3d/water3d.gen.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <numbers>
#include <optional>
#include <string_view>
#include <vector>

namespace ge::mod::boat3d {

namespace {

constexpr float pi = std::numbers::pi_v<float>;
/// A stick or a key held less than this asks for nothing.
constexpr float dead = 0.1F;

/// The actions of the game, and the length of a tick.
struct Input {
    app::Actions* actions = nullptr;
    const app::ActionNames* names = nullptr;
    float step = 0.0F;

    [[nodiscard]] bool known(std::uint32_t action) const {
        return actions != nullptr && names != nullptr && action < names->names.size();
    }

    [[nodiscard]] bool pressed(std::uint32_t action) const {
        return known(action) && actions->pressed(names->names[action]);
    }

    void raise(std::uint32_t action) const {
        if (known(action)) {
            actions->raise(names->names[action]);
        }
    }

    /// The value of an action between -1 and 1, of the one called `fallback` when it is none.
    [[nodiscard]] float value(std::uint32_t action, std::string_view fallback) const {
        if (actions == nullptr) {
            return 0.0F;
        }
        const float now =
            known(action) ? actions->value(names->names[action]) : actions->value(fallback);
        return std::abs(now) < dead ? 0.0F : std::clamp(now, -1.0F, 1.0F);
    }
};

Input input_of(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    return {world.resource<app::Actions>(), world.resource<app::ActionNames>(),
            time == nullptr ? 0.0F : time->fixed_delta};
}

/// `now` moved towards `to` by `most` at the most.
float nearer(float now, float to, float most) {
    return now + std::clamp(to - now, -most, most);
}

/// What is left of something that loses the share `loss` of itself every second, a tick later.
float kept(float loss, float step) {
    return std::exp(-std::max(loss, 0.0F) * step);
}

/// What `entity` belongs to; the null entity when nothing does.
ecs::Entity owner_of(const ecs::World& world, ecs::Entity entity) {
    const auto* owner = world.get<transform2d::Owner>(entity);
    return owner == nullptr ? ecs::Entity{} : ecs::Entity::from_link(owner->entity);
}

/// The Hull that `entity` pushes: its own, or that of its Owner.
Hull* hull_of(ecs::World& world, ecs::Entity entity) {
    if (auto* hull = world.get<Hull>(entity); hull != nullptr) {
        return hull;
    }
    const ecs::Entity owner = owner_of(world, entity);
    return world.is_alive(owner) ? world.get<Hull>(owner) : nullptr;
}

// ------------------------------------------------------------------------------------ the strokes

/// Listens for a press in rhythm around the start of a stroke, `cycle` seconds after the last one.
void listen(Oars& oars, const Input& input, float cycle) {
    if (oars.time >= oars.beat && oars.time - input.step < oars.beat) {
        // The moment is over: without a press in it, the count starts again.
        oars.combo = oars.timed ? oars.combo : 0;
        oars.timed = false;
        oars.spoiled = false;
    }
    if (!input.pressed(oars.action)) {
        return;
    }
    const bool early = oars.time >= cycle - oars.beat;
    const bool late = oars.time < oars.beat;
    // Out of rhythm: this one and the next start again from nothing.
    if ((!early && !late) || oars.time > cycle + oars.beat) {
        oars.combo = 0;
        oars.spoiled = oars.time < cycle;
        return;
    }
    if (oars.spoiled || oars.timed || oars.strokes == 0U) {
        return;
    }
    oars.timed = true;
    oars.combo = std::min(oars.combo + 1, std::max(oars.combo_max, 0));
    input.raise(oars.beat_action);
}

/// Starts a stroke if it is time and something asks for it.
void start(Oars& oars, const Input& input, float ahead, float aside, float cycle) {
    if (oars.time < cycle) {
        return;
    }
    const bool asked = ahead != 0.0F || aside != 0.0F;
    if (!asked && !oars.timed && !input.pressed(oars.action)) {
        return;
    }
    if (!oars.timed && oars.time > cycle + oars.beat) {
        oars.combo = 0;
    }
    oars.ahead = asked ? ahead : 1.0F;
    oars.aside = aside;
    // What is left of the last tick belongs to this stroke, so that the rhythm does not drift.
    oars.time = oars.time > cycle + input.step ? 0.0F : oars.time - cycle;
    oars.strokes += 1U;
    if (oars.paddle) {
        oars.side = aside == 0.0F ? -oars.side : std::copysign(1.0F, aside);
    }
    input.raise(oars.stroke_action);
}

/// How hard each oar pulls, from -1 (backing) to 1.
struct Efforts {
    float left = 0.0F;
    float right = 0.0F;
};

Efforts efforts_of(const Oars& oars) {
    Efforts pulls{std::clamp(oars.ahead + oars.aside, -1.0F, 1.0F),
                  std::clamp(oars.ahead - oars.aside, -1.0F, 1.0F)};
    if (oars.paddle) {
        const float pull = oars.ahead == 0.0F ? 1.0F : oars.ahead;
        pulls = {oars.side > 0.0F ? pull : 0.0F, oars.side > 0.0F ? 0.0F : pull};
    }
    return pulls;
}

/// Pushes the Hull by what the blades do this tick; each stroke gives its whole over its pull.
void pull(const Oars& oars, Efforts pulls, Hull& hull) {
    const float share = oars.time / std::max(oars.pull, 0.01F);
    if (share >= 1.0F) {
        return;
    }
    const float now = oars.power * 0.5F * pi * std::sin(pi * share) / std::max(oars.pull, 0.01F);
    const float both = (pulls.left + pulls.right) * (oars.paddle ? 1.0F : 0.5F);
    hull.push += oars.force * both * (both < 0.0F ? oars.reverse : 1.0F) * now;
    // A paddler widens a stroke on the outside of a turn, and straightens any other.
    constexpr float straightened = 0.1F;
    const float widened = oars.aside * oars.side > 0.0F ? 1.0F : straightened;
    hull.twist += oars.twist * (pulls.right - pulls.left) * (oars.paddle ? widened : 0.5F) * now;
}

/// Where a blade that pulls by `effort` is along its sweep, and how deep.
struct Blade {
    float sweep = 0.0F;
    float dip = 0.0F;
};

Blade blade_of(const Oars& oars, float effort) {
    if (effort == 0.0F || oars.time >= oars.pull + oars.recover) {
        return {};
    }
    const float way = effort > 0.0F ? 1.0F : -1.0F;
    if (oars.time < oars.pull) {
        const float share = oars.time / oars.pull;
        const float in = smooth_step(0.0F, 0.15F, share) * (1.0F - smooth_step(0.85F, 1.0F, share));
        return {way * -std::cos(pi * share), in};
    }
    const float share = (oars.time - oars.pull) / std::max(oars.recover, 0.01F);
    return {way * std::cos(pi * share), 0.0F};
}

/// Moves the oars to where the stroke has them, never faster than an arm.
void show(Oars& oars, Efforts pulls, float step) {
    const float arm = 8.0F * step;
    const Blade left = blade_of(oars, pulls.left);
    const Blade right = blade_of(oars, pulls.right);
    oars.left = nearer(oars.left, left.sweep, arm);
    oars.right = nearer(oars.right, right.sweep, arm);
    oars.left_dip = nearer(oars.left_dip, left.dip, arm);
    oars.right_dip = nearer(oars.right_dip, right.dip, arm);
}

} // namespace

void row(ecs::World& world) {
    const Input input = input_of(world);
    world.each<Oars>([&](ecs::Entity entity, Oars& oars) {
        Hull* hull = hull_of(world, entity);
        const bool rowing = oars.manned && !world.has<transform2d::Disabled>(entity);
        const float cycle = std::max(oars.pull + oars.recover, 0.05F);
        const float ahead = rowing ? -input.value(oars.move_y, "move_y") : 0.0F;
        const float aside = rowing ? input.value(oars.move_x, "move_x") : 0.0F;
        oars.time = std::min(oars.time + input.step, 1e6F);
        if (rowing) {
            listen(oars, input, cycle);
            start(oars, input, ahead, aside, cycle);
            if (oars.time < oars.pull && (ahead != 0.0F || aside != 0.0F)) {
                oars.ahead = ahead; // steered as it pulls; let go, it is finished as it began
                oars.aside = aside;
            }
        }
        oars.power = 1.0F + (oars.bonus * static_cast<float>(oars.combo));
        const Efforts pulls = efforts_of(oars);
        if (hull != nullptr && oars.strokes > 0U) {
            pull(oars, pulls, *hull);
        }
        show(oars, pulls, input.step);
    });
}

void drive(ecs::World& world) {
    const Input input = input_of(world);
    world.each<Motor>([&](ecs::Entity entity, Motor& motor) {
        const bool on = motor.manned && !world.has<transform2d::Disabled>(entity);
        const float asked = on ? -input.value(motor.move_y, "move_y") : 0.0F;
        const float helm = on ? input.value(motor.move_x, "move_x") : 0.0F;
        motor.throttle = nearer(motor.throttle, asked, std::max(motor.response, 0.0F) * input.step);
        Hull* hull = hull_of(world, entity);
        if (hull == nullptr) {
            return;
        }
        hull->push += motor.force * motor.throttle * (motor.throttle < 0.0F ? motor.reverse : 1.0F);
        // A rudder needs water to run along it, and turns the other way astern.
        const float way = std::clamp(hull->speed + motor.throttle, -1.0F, 1.0F);
        hull->twist -= motor.steer * helm * way;
    });
}

void stay(ecs::World& world) {
    const Input input = input_of(world);
    const tag::Tagged tagged = tag::tagged(world);
    world.each<Within, Hull, const transform3d::Position>(
        [&](ecs::Entity /*entity*/, Within& within, Hull& hull, const transform3d::Position& at) {
            const ecs::Entity source = tagged.find(within.source);
            const auto* middle =
                source.is_null() ? nullptr : world.get<transform3d::Position>(source);
            const float gap_x = (middle == nullptr ? within.x : middle->x) - at.x;
            const float gap_z = (middle == nullptr ? within.z : middle->z) - at.z;
            const float distance = std::hypot(gap_x, gap_z);
            const float before = within.outside;
            within.outside =
                std::clamp((distance - within.radius) / std::max(within.soft, 0.01F), 0.0F, 1.0F);
            if (within.outside <= 0.0F) {
                return;
            }
            hull.push_x += gap_x / distance * within.force * within.outside;
            hull.push_z += gap_z / distance * within.force * within.outside;
            if (before <= 0.0F) {
                input.raise(within.limit_action);
            }
        });
}

// --------------------------------------------------------------------------------------- the hull

namespace {

/// A Hull somewhere, turned some way, seen from above.
struct Lie {
    Vec3 at;
    float yaw = 0.0F;

    [[nodiscard]] Vec3 front() const {
        return {-std::sin(radians(yaw)), 0.0F, -std::cos(radians(yaw))};
    }
    [[nodiscard]] Vec3 right() const {
        return {std::cos(radians(yaw)), 0.0F, -std::sin(radians(yaw))};
    }
};

/// How a Hull moves: along the ground, and turning (degrees a second, to the left).
struct Motion {
    Vec3 flat;
    float turn = 0.0F;
};

Lie after(const Lie& lie, const Motion& motion, float step) {
    return {lie.at + (motion.flat * step), lie.yaw + (motion.turn * step)};
}

/// How deep the still water is under a Hull.
struct Soundings {
    float bow = 0.0F;
    float stern = 0.0F;
    float right = 0.0F;
    float left = 0.0F;

    [[nodiscard]] float least() const { return std::min({bow, stern, right, left}); }
};

/// The world as a Hull meets it.
class Waters {
public:
    explicit Waters(const ecs::World& world) : world_(&world), bodies_(water3d::bodies_of(world)) {}

    /// How deep the still water is under `point`; the more ground stands out of it, the less.
    [[nodiscard]] float deep(Vec3 point) const {
        if (const auto surface = water3d::surface_of(*world_, bodies_, point.x, point.z)) {
            return surface->deep;
        }
        constexpr float dry = -1000.0F;
        return dry - transform3d::ground_height(*world_, point.x, point.z).value_or(0.0F);
    }

    /// The bow, the stern and the two sides of `hull`.
    [[nodiscard]] Soundings soundings(const Hull& hull, const Lie& lie) const {
        const Vec3 along = lie.front() * (hull.length * 0.5F);
        const Vec3 across = lie.right() * (hull.width * 0.5F);
        return {deep(lie.at + along), deep(lie.at - along), deep(lie.at + across),
                deep(lie.at - across)};
    }

    /// Whether `hull`, moving so, would touch the bottom more than it does.
    [[nodiscard]] bool grounds(const Hull& hull, const Lie& lie, const Soundings& now,
                               const Motion& motion, float draft, float step) const {
        const Soundings then = soundings(hull, after(lie, motion, step));
        const auto touches = [draft](float deep, float was) {
            return deep < draft && deep < was - 1e-6F;
        };
        return touches(then.bow, now.bow) || touches(then.stern, now.stern) ||
               touches(then.right, now.right) || touches(then.left, now.left);
    }

    /// Calls `met(hit, from)` for what the hull goes into where it lies: rounds of its width along
    /// its keel, `from` being the middle of the round.
    template <typename Met>
    void meet(ecs::Entity entity, const Hull& hull, const Lie& lie, Met met) const {
        const float radius = std::max(hull.width * 0.5F, 0.05F);
        const float reach = std::max((hull.length * 0.5F) - radius, 0.0F);
        const int spans = static_cast<int>(std::ceil(reach * 2.0F / radius));
        for (int i = 0; i <= spans; i += 1) {
            const float share =
                spans == 0 ? 0.0F : static_cast<float>(i) / static_cast<float>(spans);
            const Vec3 middle = lie.at + (lie.front() * (reach * ((2.0F * share) - 1.0F)));
            const auto round = collision3d::Shape::sphere(middle, radius);
            for (const auto& overlap : collision3d::overlaps(*world_, round, entity)) {
                if (!is_bottom(overlap.solid) && !belongs(overlap.solid, entity)) {
                    met(overlap.hit, middle);
                }
            }
        }
    }

private:
    /// Whether it is a relief: the soundings see to it.
    [[nodiscard]] bool is_bottom(ecs::Entity solid) const {
        const auto* ground = world_->resource<transform3d::Ground>();
        return ground != nullptr && ground->of(solid) != nullptr;
    }

    [[nodiscard]] bool belongs(ecs::Entity part, ecs::Entity whole) const {
        constexpr int deepest = 16; // Owners that go round in circles
        for (int i = 0; i < deepest && world_->is_alive(part); i += 1) {
            if (part == whole) {
                return true;
            }
            part = owner_of(*world_, part);
        }
        return false;
    }

    const ecs::World* world_;
    std::vector<water3d::Body> bodies_;
};

/// The motion of a Hull from what pushes it, before anything stops it.
Motion pushed(const Hull& hull, const Lie& lie, Vec3 flat, float step) {
    flat += Vec3{hull.push_x, 0.0F, hull.push_z} * step;
    const float along = (dot(flat, lie.front()) + (hull.push * step)) * kept(hull.glide, step);
    const float across = dot(flat, lie.right()) * kept(hull.keel, step);
    return {(lie.front() * along) + (lie.right() * across),
            (hull.turn + (hull.twist * step)) * kept(hull.turn_drag, step)};
}

/// How deep the still water has to be for a Hull to float: its Position goes offset above the
/// surface, and rests draft above the ground.
float depth_needed(const ecs::World& world, ecs::Entity entity) {
    const auto* floats = world.get<water3d::Floats>(entity);
    return floats == nullptr ? 0.0F : std::max(floats->draft - floats->offset, 0.0F);
}

/// The most of `motion` that does not take the hull further onto the bottom.
Motion afloat(const Waters& waters, const Hull& hull, const Lie& lie, const Motion& motion,
              float draft, float step) {
    const Soundings now = waters.soundings(hull, lie);
    const std::array<Motion, 5> tries{
        motion, Motion{motion.flat, 0.0F}, Motion{{motion.flat.x, 0.0F, 0.0F}, 0.0F},
        Motion{{0.0F, 0.0F, motion.flat.z}, 0.0F}, Motion{{}, motion.turn}};
    for (const Motion& each : tries) {
        if (!waters.grounds(hull, lie, now, each, draft, step)) {
            return each;
        }
    }
    return {};
}

/// Takes from `motion` what goes into the Solids that `hull` meets, and turns it aside. How fast it
/// went into them; `out` is the way out of them.
float turn_aside(const Waters& waters, ecs::Entity entity, const Hull& hull, const Lie& lie,
                 Motion& motion, Vec3& out, float step) {
    float bump = 0.0F;
    const float inertia = std::max(hull.length * hull.length / 6.0F, 0.1F);
    waters.meet(entity, hull, after(lie, motion, step),
                [&](const collision3d::Hit& hit, Vec3 from) {
                    const Vec3 flat{hit.normal.x, 0.0F, hit.normal.z};
                    if (length(flat) < 0.2F) {
                        return; // over it or under it
                    }
                    const Vec3 away = normalize(flat);
                    const Vec3 arm = from - lie.at;
                    const Vec3 spun = cross(Vec3{0.0F, radians(motion.turn), 0.0F}, arm);
                    const float into = -dot(motion.flat + spun, away);
                    out += away * std::min(hit.depth, 0.05F);
                    if (into <= 0.0F) {
                        return;
                    }
                    const float lever = cross(arm, away).y;
                    const float given = into / (1.0F + (lever * lever / inertia));
                    motion.flat += away * given;
                    motion.turn += degrees(lever * given / inertia);
                    bump = std::max(bump, into);
                });
    return bump;
}

/// Leans the hull with its pushes and its turns, little by little.
void lean(const Hull& hull, transform3d::Rotation& rotation, float step) {
    const float rate = 1.0F - kept(5.0F, step);
    const float under_way = std::clamp(std::abs(hull.speed), 0.0F, 1.0F);
    rotation.pitch += ((hull.squat * hull.push) - rotation.pitch) * rate;
    rotation.roll += ((-hull.heel * under_way * hull.turn / 45.0F) - rotation.roll) * rate;
}

} // namespace

void sail(ecs::World& world) {
    const Input input = input_of(world);
    const Waters waters(world);
    std::vector<ecs::Entity> unready;
    world.each<Hull, transform3d::Position>([&](ecs::Entity entity, Hull& hull,
                                                transform3d::Position& position) {
        auto* velocity = world.get<transform3d::Velocity>(entity);
        auto* rotation = world.get<transform3d::Rotation>(entity);
        if (velocity == nullptr || rotation == nullptr) {
            unready.push_back(entity); // from the next tick on
            return;
        }
        const Lie lie{transform3d::vec(position), rotation->yaw};
        Motion motion;
        if (!world.has<transform2d::Disabled>(entity)) {
            motion = pushed(hull, lie, {velocity->x, 0.0F, velocity->z}, input.step);
            const float draft = depth_needed(world, entity);
            Vec3 out;
            const float bump = turn_aside(waters, entity, hull, lie, motion, out, input.step);
            constexpr float felt = 0.3F; // slower than this, it only leans on it
            if (bump > felt) {
                hull.bump = bump;
                input.raise(hull.bump_action);
            }
            const float asked = length(motion.flat);
            const Motion free = afloat(waters, hull, lie, motion, draft, input.step);
            const bool held = length(free.flat) < asked - 1e-4F;
            if (held && !hull.aground && asked > 0.1F) {
                input.raise(hull.aground_action);
            }
            constexpr float hair = 0.02F;
            hull.aground = held || (hull.aground &&
                                    waters.soundings(hull, after(lie, free, input.step)).least() <
                                        draft + hair);
            motion = free;
            position.x += out.x;
            position.z += out.z;
        }
        *velocity = {motion.flat.x, 0.0F, motion.flat.z};
        rotation->yaw = std::remainder(lie.yaw + (motion.turn * input.step), 360.0F);
        hull.speed = dot(motion.flat, lie.front());
        hull.drift = dot(motion.flat, lie.right());
        hull.turn = motion.turn;
        lean(hull, *rotation, input.step);
        hull.push = 0.0F;
        hull.twist = 0.0F;
        hull.push_x = 0.0F;
        hull.push_z = 0.0F;
    });
    for (const ecs::Entity entity : unready) {
        if (!world.has<transform3d::Velocity>(entity)) {
            static_cast<void>(world.insert(entity, transform3d::Velocity{}));
        }
        if (!world.has<transform3d::Rotation>(entity)) {
            static_cast<void>(world.insert(entity, transform3d::Rotation{}));
        }
    }
}

} // namespace ge::mod::boat3d
