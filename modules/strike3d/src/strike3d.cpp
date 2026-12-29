#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/core/random.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/collision3d/query.hpp"
#include "ge/mod/strike3d/strike3d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <numbers>
#include <optional>
#include <vector>

namespace ge::mod::strike3d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

/// What the systems work with.
struct Tools {
    app::Actions* actions = nullptr;
    const app::ActionNames* names = nullptr;
    const app::FieldTable* fields = nullptr;
    Random* random = nullptr;
    float step = 0.0F; ///< Seconds of a tick.

    [[nodiscard]] bool ready() const {
        return actions != nullptr && names != nullptr && random != nullptr;
    }

    [[nodiscard]] bool pressed(std::uint32_t action) const {
        return action < names->names.size() && actions->pressed(names->names[action]);
    }

    [[nodiscard]] bool down(std::uint32_t action) const {
        return action < names->names.size() && actions->down(names->names[action]);
    }

    void raise(std::uint32_t action) const {
        if (action < names->names.size()) {
            actions->raise(names->names[action]);
        }
    }
};

Tools tools_of(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    return {world.resource<app::Actions>(), world.resource<app::ActionNames>(),
            world.resource<app::FieldTable>(), world.resource<Random>(),
            time == nullptr ? 0.0F : time->fixed_delta};
}

/// What an entity belongs to; the null entity when nothing (still there) owns it.
ecs::Entity owner_of(const ecs::World& world, ecs::Entity entity) {
    const auto* owner = world.get<transform2d::Owner>(entity);
    const ecs::Entity found =
        owner == nullptr ? ecs::Entity{} : ecs::Entity::from_link(owner->entity);
    return !found.is_null() && world.is_alive(found) ? found : ecs::Entity{};
}

/// The entity with a Sturdy that `entity` is, or is a part of.
ecs::Entity sturdy_of(const ecs::World& world, ecs::Entity entity) {
    // A chain of owners is short; a loop of them must not hang the game.
    for (int i = 0; i < 8 && !entity.is_null(); i += 1) {
        if (world.has<Sturdy>(entity)) {
            return entity;
        }
        entity = owner_of(world, entity);
    }
    return {};
}

// ------------------------------------------------------------------------------- what is given

/// Adds `amount` to the number the Yield names; whether it could.
bool add(ecs::World& world, const Tools& tools, const Yield& yield, ecs::Entity sturdy,
         float amount) {
    if (tools.fields == nullptr || yield.field >= tools.fields->entries.size()) {
        return false;
    }
    const app::FieldEntry& entry = tools.fields->entries[yield.field];
    const ecs::Entity to = yield.source == none ? sturdy : tag::find(world, yield.source);
    if (to.is_null() || entry.component == nullptr || entry.component->read == nullptr ||
        entry.component->write == nullptr) {
        return false;
    }
    const auto now = entry.component->read(world, to, entry.field);
    if (!now) {
        return false;
    }
    const double sum = app::scalar_as<double>(*now) + static_cast<double>(amount);
    return entry.component->write(world, to, entry.field, app::Scalar{sum});
}

/// How much a Yield gives this time.
float drawn_amount(const Yield& yield, Random& random) {
    if (yield.high <= yield.amount) {
        return yield.amount;
    }
    const float room = yield.high - yield.amount;
    if (std::floor(yield.amount) == yield.amount && std::floor(yield.high) == yield.high) {
        return yield.amount + std::min(std::floor(random.unit_float() * (room + 1.0F)), room);
    }
    return yield.amount + (random.unit_float() * room);
}

/// Gives what `sturdy` holds: by the blow (of this power), or all at the end (0).
void give(ecs::World& world, const Tools& tools, ecs::Entity sturdy, float power) {
    const bool each_hit = power > 0.0F;
    world.each<Yield>([&](ecs::Entity entity, Yield& yield) {
        if (yield.each_hit != each_hit || sturdy_of(world, entity) != sturdy) {
            return;
        }
        const float amount =
            drawn_amount(yield, *tools.random) * (each_hit && yield.by_power ? power : 1.0F);
        if (add(world, tools, yield, sturdy, amount)) {
            yield.given += amount;
        }
    });
}

// ----------------------------------------------------------------------------------- the blows

/// The power of the tool against `material`: its best Edge, else the bare power.
float power_against(ecs::World& world, ecs::Entity self, const Swing& swing,
                    std::uint32_t material) {
    std::optional<float> best;
    const auto holds = [&](ecs::Entity entity) {
        if (swing.tool == none) {
            return entity == self;
        }
        const auto* name = world.get<tag::Tag>(entity);
        return name != nullptr && name->tag == swing.tool;
    };
    world.each<const Edge>([&](ecs::Entity entity, const Edge& edge) {
        const ecs::Entity owner = owner_of(world, entity);
        const bool on_owner = !owner.is_null() && holds(owner);
        const bool works = !world.has<transform2d::Disabled>(entity) &&
                           (!on_owner || !world.has<transform2d::Disabled>(owner));
        if (works && (on_owner || holds(entity)) &&
            (edge.material == none || edge.material == material)) {
            best = std::max(best.value_or(edge.power), edge.power);
        }
    });
    return best.value_or(swing.power);
}

/// What a blow does to what it meets; whether it counts.
bool wear_down(Sturdy& sturdy, float power, const Tools& tools, Vec3 way) {
    if (sturdy.broken || sturdy.falling > 0.0F || power <= sturdy.tough || power <= 0.0F) {
        return false;
    }
    sturdy.taken += power;
    sturdy.share = sturdy.strength > 0.0F
                       ? std::clamp(1.0F - (sturdy.taken / sturdy.strength), 0.0F, 1.0F)
                       : 1.0F;
    // Blows that are thirds and tenths may add up to just under the whole.
    sturdy.share = sturdy.share < 1e-4F ? 0.0F : sturdy.share;
    sturdy.shake = 1.0F;
    if (math::hypot(way.x, way.z) > 1e-4F) {
        sturdy.away = degrees(math::atan2(-way.x, -way.z));
    }
    tools.raise(sturdy.hit_action);
    if (sturdy.share <= 0.0F) {
        // Just above 0: it has started to come down, and takes no more blows.
        sturdy.falling = 1e-6F;
        sturdy.since = 0.0F;
        tools.raise(sturdy.falling_action);
    }
    return true;
}

/// The blow lands on the first thing in front.
void land(ecs::World& world, ecs::Entity self, Swing& swing, const Tools& tools) {
    swing.landed = true;
    swing.blows += 1U;
    swing.target = 0;
    const auto* at = world.get<transform3d::Position>(self);
    if (at == nullptr) {
        return;
    }
    const Vec3 way = rotate(transform3d::orientation_of(world, self), {0.0F, 0.0F, -1.0F});
    const auto met =
        collision3d::raycast(world, transform3d::vec(*at), way, swing.range, [&](ecs::Entity e) {
            return e != self &&
                   (!world.has<collision3d::Sensor>(e) || !sturdy_of(world, e).is_null());
        });
    if (!met) {
        tools.raise(swing.miss_action);
        return;
    }
    const ecs::Entity entity = sturdy_of(world, met->entity);
    swing.target = (entity.is_null() ? met->entity : entity).to_link();
    swing.hit_x = met->point.x;
    swing.hit_y = met->point.y;
    swing.hit_z = met->point.z;
    auto* sturdy = entity.is_null() ? nullptr : world.get<Sturdy>(entity);
    if (sturdy != nullptr && (sturdy->broken || sturdy->falling > 0.0F)) {
        // It has given way already, even if only what is left of it is there: nothing too tough
        // about it.
        tools.raise(swing.miss_action);
        return;
    }
    if (sturdy == nullptr || world.has<transform2d::Disabled>(entity)) {
        tools.raise(swing.glance_action);
        return;
    }
    const float extra = 1.0F + (swing.bonus * static_cast<float>(swing.combo));
    swing.last_power = power_against(world, self, swing, sturdy->material) * extra;
    if (!wear_down(*sturdy, swing.last_power, tools, way)) {
        tools.raise(swing.glance_action);
        return;
    }
    swing.hits += 1U;
    tools.raise(swing.hit_action);
    give(world, tools, entity, swing.last_power);
}

// ------------------------------------------------------------------------------------- the arm

/// Where the arm is `time` seconds into a swing.
float arm(const Swing& swing) {
    constexpr float half_turn = std::numbers::pi_v<float>;
    if (!swing.busy) {
        return 0.0F;
    }
    const float delay = std::max(swing.delay, 1e-4F);
    if (swing.time < delay) {
        // Back during the first half, then forward, faster and faster.
        const float t = swing.time / delay;
        if (t < 0.5F) {
            return -swing.windup * math::sin(t * half_turn);
        }
        const float u = (t - 0.5F) * 2.0F;
        return -swing.windup + ((1.0F + swing.windup) * u * u);
    }
    const float back = swing.time - delay - std::max(swing.stop, 0.0F);
    const float left = std::max(swing.rest - delay - std::max(swing.stop, 0.0F), 1e-4F);
    const float t = std::clamp(back / left, 0.0F, 1.0F);
    return 1.0F - (t * t * (3.0F - (2.0F * t)));
}

void start(Swing& swing, const Tools& tools, bool in_time) {
    swing.combo = in_time ? std::min(swing.combo + 1U, swing.combo_max) : 0U;
    swing.busy = true;
    swing.landed = false;
    swing.queued = false;
    swing.wanted = false;
    swing.time = 0.0F;
    tools.raise(swing.swing_action);
}

void rest(Swing& swing) {
    swing.busy = false;
    swing.landed = false;
    swing.queued = false;
    swing.swing = 0.0F;
}

/// Moves one swing by a tick.
void swing_one(ecs::World& world, ecs::Entity entity, Swing& swing, const Tools& tools) {
    // Never so old that the time stops adding up.
    swing.time = std::min(swing.time + tools.step, 1.0e6F);
    const bool pressed = tools.pressed(swing.action);
    const float early = swing.rest - std::max(swing.beat, 0.0F);
    if (swing.busy && pressed && swing.time >= early) {
        swing.queued = true;
    }
    if (swing.busy && !swing.landed && swing.time >= swing.delay) {
        land(world, entity, swing, tools);
    }
    if (swing.busy && swing.time >= swing.rest) {
        const bool queued = swing.queued;
        rest(swing);
        swing.queued = queued;
    }
    if (!swing.busy) {
        const bool in_time =
            swing.queued || (pressed && swing.time <= swing.rest + std::max(swing.beat, 0.0F));
        if (pressed || swing.queued || swing.wanted || (swing.hold && tools.down(swing.action))) {
            start(swing, tools, in_time);
        } else if (swing.time > swing.rest + std::max(swing.beat, 0.0F)) {
            swing.combo = 0U;
        }
    }
    swing.swing = arm(swing);
}

} // namespace

void swing(ecs::World& world) {
    const Tools tools = tools_of(world);
    if (!tools.ready()) {
        return;
    }
    world.each<Swing>([&](ecs::Entity entity, Swing& swing) {
        if (world.has<transform2d::Disabled>(entity)) {
            rest(swing);
            swing.wanted = false;
            swing.combo = 0;
            return;
        }
        swing_one(world, entity, swing, tools);
    });
}

// ------------------------------------------------------------------------------ what gives way

namespace {

/// It is down: gives what it holds; whether it is to vanish.
bool give_way(ecs::World& world, ecs::Entity entity, Sturdy& sturdy, const Tools& tools) {
    sturdy.falling = 1.0F;
    sturdy.broken = true;
    sturdy.breaks += 1U;
    sturdy.since = 0.0F;
    tools.raise(sturdy.broken_action);
    give(world, tools, entity, 0.0F);
    return sturdy.vanish;
}

void grow_back(Sturdy& sturdy, const Tools& tools) {
    sturdy.broken = false;
    sturdy.falling = 0.0F;
    sturdy.taken = 0.0F;
    sturdy.share = 1.0F;
    sturdy.since = 0.0F;
    tools.raise(sturdy.grown_action);
}

/// Moves one Sturdy by a tick; whether it is to vanish.
bool wear_one(ecs::World& world, ecs::Entity entity, Sturdy& sturdy, const Tools& tools) {
    sturdy.shake = sturdy.shake_time > 0.0F
                       ? std::max(sturdy.shake - (tools.step / sturdy.shake_time), 0.0F)
                       : 0.0F;
    if (sturdy.broken) {
        sturdy.since += tools.step;
        if (sturdy.regrow > 0.0F && sturdy.since >= sturdy.regrow) {
            grow_back(sturdy, tools);
        }
        return false;
    }
    if (sturdy.falling <= 0.0F) {
        return false;
    }
    sturdy.since += tools.step;
    if (sturdy.since < sturdy.fall) {
        sturdy.falling = sturdy.since / sturdy.fall;
        return false;
    }
    return give_way(world, entity, sturdy, tools);
}

} // namespace

void wear(ecs::World& world) {
    const Tools tools = tools_of(world);
    auto* commands = world.resource<ecs::Commands>();
    if (!tools.ready() || commands == nullptr) {
        return;
    }
    std::vector<ecs::Entity> gone;
    world.each<Sturdy>([&](ecs::Entity entity, Sturdy& sturdy) {
        if (wear_one(world, entity, sturdy, tools)) {
            gone.push_back(entity);
        }
    });
    if (gone.empty()) {
        return;
    }
    world.each<const transform2d::Owner>(
        [&](ecs::Entity entity, const transform2d::Owner& /*owner*/) {
            if (std::ranges::find(gone, sturdy_of(world, entity)) != gone.end() &&
                !world.has<Sturdy>(entity)) {
                commands->despawn(entity);
            }
        });
    for (const ecs::Entity entity : gone) {
        commands->despawn(entity);
    }
}

namespace {

/// `yaw`, a direction of the world, as an entity that leans in the frame of `base` has it. The axis
/// it tips around is what is carried over: it holds when `base` already leans that way itself.
float yaw_within(Quat base, float yaw) {
    const float angle = radians(yaw);
    const Vec3 right = rotate(conjugate(base), {math::cos(angle), 0.0F, -math::sin(angle)});
    return degrees(math::atan2(-right.z, right.x));
}

} // namespace

void topple(ecs::World& world) {
    world.each<const Topple, transform3d::Attach>([&](ecs::Entity entity, const Topple& part,
                                                      transform3d::Attach& attached) {
        const ecs::Entity holder = sturdy_of(world, entity);
        if (holder.is_null()) {
            return;
        }
        const Sturdy& sturdy = *world.get<Sturdy>(holder);
        // There and back twice while the blow is felt, less and less.
        constexpr float turns = 4.0F * std::numbers::pi_v<float>;
        const float tremble = sturdy.shake * math::sin((1.0F - sturdy.shake) * turns);
        attached.lean = (part.angle * sturdy.falling * sturdy.falling) + (part.give * tremble);
        // An Attach leans in the frame of what the part belongs to, which may be turned.
        attached.lean_yaw =
            yaw_within(transform3d::orientation_of(world, owner_of(world, entity)), sturdy.away);
    });
}

void stage(ecs::World& world) {
    auto* commands = world.resource<ecs::Commands>();
    if (commands == nullptr) {
        return;
    }
    world.each<const Stage>([&](ecs::Entity entity, const Stage& stage) {
        const ecs::Entity holder = sturdy_of(world, entity);
        if (holder.is_null()) {
            return;
        }
        const Sturdy& sturdy = *world.get<Sturdy>(holder);
        // What is coming down has nothing left, and is not down yet.
        const float left = sturdy.broken ? 0.0F : std::max(sturdy.share, 1e-5F);
        const bool there = left > stage.over && left <= stage.upto;
        const bool away = world.has<transform2d::Hidden>(entity);
        if (there && away) {
            commands->remove<transform2d::Hidden>(entity);
            commands->remove<transform2d::Disabled>(entity);
        } else if (!there && !away) {
            commands->insert(entity, transform2d::Hidden{});
            commands->insert(entity, transform2d::Disabled{});
        }
    });
}

} // namespace ge::mod::strike3d
