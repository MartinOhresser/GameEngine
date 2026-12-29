#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/core/random.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/ecs/entity.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/collision3d/query.hpp"
#include "ge/mod/collision3d/touch.hpp"
#include "ge/mod/interact3d/interact3d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/ground.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <numbers>
#include <optional>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::mod::interact3d {

namespace {

/// What an Aim aims at this tick.
struct Sight {
    ecs::Entity eye;
    ecs::Entity target;
    bool pressed = false;
};

/// How far from the eye `usable` can be used: its own range within the Aim's.
float reach_of(const Usable& usable, const Aim& aim) {
    return usable.range > 0.0F ? std::min(usable.range, aim.range) : aim.range;
}

/// Whether `entity` stops the eye's ray: a Solid, or something usable.
bool stops_sight(const ecs::World& world, ecs::Entity entity) {
    return world.has<collision3d::Solid>(entity) || world.has<Usable>(entity);
}

/// The Usable that the ray from `origin` going `way` meets first, if it is near enough.
ecs::Entity straight_ahead(const ecs::World& world, Vec3 origin, Vec3 way, const Aim& aim) {
    const std::optional<collision3d::RayHit> hit =
        collision3d::raycast(world, origin, way, aim.range,
                             [&world](ecs::Entity entity) { return stops_sight(world, entity); });
    if (!hit.has_value()) {
        return {};
    }
    const auto* usable = world.get<Usable>(hit->entity);
    return usable != nullptr && hit->distance <= reach_of(*usable, aim) ? hit->entity
                                                                        : ecs::Entity{};
}

/// The Usable nearest to the middle of the view within the Aim's assist angle that nothing hides.
ecs::Entity assisted(ecs::World& world, Vec3 origin, Vec3 way, const Aim& aim) {
    ecs::Entity best;
    float best_angle = aim.assist;
    world.each<const Usable, const transform3d::Position>([&](ecs::Entity entity,
                                                              const Usable& usable,
                                                              const transform3d::Position& at) {
        if (!collision3d::takes_part(world, entity)) {
            return;
        }
        const Vec3 to = transform3d::vec(at) - origin;
        const float distance = length(to);
        if (distance <= 1e-4F || distance > reach_of(usable, aim) + 1.0F) {
            return;
        }
        const float cosine = std::clamp(dot(to / distance, way), -1.0F, 1.0F);
        const float angle = math::acos(cosine) * (180.0F / std::numbers::pi_v<float>);
        if (angle > best_angle) {
            return;
        }
        // Seen, and near enough where the ray meets it.
        const std::optional<collision3d::RayHit> hit =
            collision3d::raycast(world, origin, to, distance + 1.0F,
                                 [&world](ecs::Entity other) { return stops_sight(world, other); });
        if (hit.has_value() && hit->entity == entity && hit->distance <= reach_of(usable, aim)) {
            best = entity;
            best_angle = angle;
        }
    });
    return best;
}

/// The value of the action number `action` of the game's list, if it names one, else `fallback`.
std::string_view action_name(const app::ActionNames* names, std::uint32_t action,
                             std::string_view fallback) {
    if (names != nullptr && action < names->names.size()) {
        return names->names[action];
    }
    return fallback;
}

/// The field number `field` of the game's table, when `target` may have it.
const app::FieldEntry* entry_of(const ecs::World& world, ecs::Entity target, std::uint32_t field) {
    const auto* table = world.resource<app::FieldTable>();
    if (table == nullptr || field >= table->entries.size() || !world.is_alive(target)) {
        return nullptr;
    }
    const app::FieldEntry& entry = table->entries[field];
    return entry.component == nullptr || entry.component->read == nullptr ? nullptr : &entry;
}

constexpr double slack = 1e-4;

/// The number `usable` needs something of (a number that is missing counts as 0).
double number_needed(ecs::World& world, ecs::Entity target, const Usable& usable) {
    constexpr std::uint32_t none = 0xFFFFFFFFU;
    const ecs::Entity from =
        usable.needs_from == none ? target : tag::find(world, usable.needs_from);
    const app::FieldEntry* entry = entry_of(world, from, usable.needs_field);
    const auto now =
        entry == nullptr ? std::nullopt : entry->component->read(world, from, entry->field);
    return now.has_value() ? app::scalar_as<double>(*now) : 0.0;
}

/// How much of the value of `target` a use takes, nothing when it is refused: all of it when what
/// it needs is there; with needs_each, as many whole units as there is room for.
std::optional<float> taken_by_a_use(ecs::World& world, ecs::Entity target, const Usable& usable) {
    if (usable.needs_field == 0xFFFFFFFFU) {
        return usable.value;
    }
    const double room = number_needed(world, target, usable) + slack;
    const double each = static_cast<double>(usable.needs);
    if (!usable.needs_each) {
        return room >= each ? std::optional{usable.value} : std::nullopt;
    }
    if (room >= each * static_cast<double>(usable.value)) {
        return usable.value;
    }
    const double fit = each > 0.0 ? std::floor(room / each) : 0.0;
    return fit >= 1.0 ? std::optional{static_cast<float>(fit)} : std::nullopt;
}

/// Adds `value` to the field number `field` of `target`.
void add_to(ecs::World& world, ecs::Entity target, std::uint32_t field, float value) {
    const app::FieldEntry* found = entry_of(world, target, field);
    if (found == nullptr || found->component->write == nullptr) {
        return;
    }
    const app::FieldEntry& entry = *found;
    const auto now = entry.component->read(world, target, entry.field);
    if (!now.has_value()) {
        return;
    }
    const double next = app::scalar_as<double>(*now) + static_cast<double>(value);
    static_cast<void>(entry.component->write(world, target, entry.field, app::Scalar{next}));
}

void raise(ecs::World& world, std::uint32_t action) {
    const auto* names = world.resource<app::ActionNames>();
    auto* actions = world.resource<app::Actions>();
    if (actions != nullptr && names != nullptr && action < names->names.size()) {
        actions->raise(names->names[action]);
    }
}

/// Uses `target`: its action, its value, its count, and its vanishing; or refuses to.
void use(ecs::World& world, ecs::Entity target) {
    auto* usable = world.get<Usable>(target);
    if (usable == nullptr) {
        return;
    }
    const std::optional<float> taken = taken_by_a_use(world, target, *usable);
    if (!taken.has_value()) {
        raise(world, usable->refused_action);
        return;
    }
    usable->uses += 1U;
    const Usable copy = *usable; // the field may be its own: read before it changes
    const bool some_stays = copy.needs_each && copy.value - *taken > 1e-4F;
    if (copy.needs_each) {
        usable->value = some_stays ? copy.value - *taken : 0.0F;
    }
    raise(world, copy.action);
    const ecs::Entity source = tag::find(world, copy.source);
    add_to(world, source.is_null() ? target : source, copy.field, *taken);
    if (copy.vanish && !some_stays) {
        if (auto* commands = world.resource<ecs::Commands>(); commands != nullptr) {
            commands->despawn(target);
        }
    }
}

/// Finds what each Aim aims at.
std::vector<Sight> look_around(ecs::World& world) {
    const auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    std::vector<Sight> sights;
    world.each<Aim, const transform3d::Position>([&](ecs::Entity eye, Aim& aim,
                                                     const transform3d::Position& at) {
        aim.has_target = false;
        aim.distance = 0.0F;
        if (world.has<transform2d::Disabled>(eye)) {
            return;
        }
        const Vec3 origin = transform3d::vec(at);
        const Vec3 way = rotate(transform3d::orientation_of(world, eye), Vec3{0.0F, 0.0F, -1.0F});
        ecs::Entity target = straight_ahead(world, origin, way, aim);
        if (target.is_null() && aim.assist > 0.0F) {
            target = assisted(world, origin, way, aim);
        }
        if (target.is_null()) {
            aim.dwelt = false;
            return;
        }
        aim.has_target = true;
        aim.distance = length(transform3d::vec(*world.get<transform3d::Position>(target)) - origin);
        const bool pressed =
            actions != nullptr && actions->pressed(action_name(names, aim.use, "use"));
        sights.push_back(Sight{eye, target, pressed});
    });
    return sights;
}

/// Where a thing put down ends, in front of `start`: stopped by the first Solid, then down onto
/// the one under it.
Vec3 put_from(const ecs::World& world, Vec3 start, Vec3 way, const PutDown& put) {
    const auto solid = [&world](ecs::Entity entity) {
        return world.has<collision3d::Solid>(entity);
    };
    constexpr float margin = 0.3F; // it does not lie in the wall
    float far = std::max(put.distance, 0.0F);
    if (const auto wall = collision3d::raycast(world, start, way, far + margin, solid)) {
        far = std::clamp(wall->distance - margin, 0.0F, far);
    }
    Vec3 at = start + (way * far);
    // What it comes down onto: the first Solid under it, or the ground of the world over that.
    std::optional<float> under;
    if (const auto floor =
            collision3d::raycast(world, at, Vec3{0.0F, -1.0F, 0.0F}, put.fall, solid)) {
        under = at.y - floor->distance;
    }
    if (const auto ground = transform3d::ground_height(world, at.x, at.z)) {
        under = std::max(under.value_or(*ground), *ground);
    }
    if (under.has_value()) {
        at.y = *under + put.above;
    }
    return at;
}

/// Turned to `yaw`, and leaning with the ground at `at` by the share `lean` of its slope.
Quat lying(const ecs::World& world, Vec3 at, float yaw, float lean) {
    const Quat own = Quat::euler_degrees(yaw, 0.0F, 0.0F);
    if (lean <= 0.0F) {
        return own;
    }
    const Vec3 up = transform3d::ground_normal(world, at.x, at.z);
    const float slope = math::acos(std::clamp(up.y, -1.0F, 1.0F)) * std::min(lean, 1.0F);
    const Vec3 axis{up.z, 0.0F, -up.x};
    return length(axis) <= 1e-5F ? own : Quat::axis_angle(axis / length(axis), slope) * own;
}

/// Turns `entity`: its Orientation when it has one or must lean or turn over, else its Rotation.
void turn(ecs::World& world, ecs::Entity entity, Quat turned, float yaw, bool tilted) {
    if (auto* rotation = world.get<transform3d::Rotation>(entity); rotation != nullptr) {
        rotation->yaw = yaw;
        if (!tilted && !world.has<transform3d::Orientation>(entity)) {
            return;
        }
    } else if (!tilted) {
        return;
    }
    static_cast<void>(
        world.insert(entity, transform3d::Orientation{turned.x, turned.y, turned.z, turned.w}));
}

/// Chooses where `entity` will lie, and where it leaves from when it is to be seen going there.
/// False while nobody drops it.
bool choose_place(ecs::World& world, ecs::Entity entity, PutDown& put) {
    const ecs::Entity from = tag::find(world, put.from);
    const auto* start = from.is_null() ? nullptr : world.get<transform3d::Position>(from);
    if (start == nullptr) {
        return false;
    }
    const Vec3 front = rotate(transform3d::orientation_of(world, from), Vec3{0.0F, 0.0F, -1.0F});
    const float yaw = math::atan2(-front.x, -front.z) * (180.0F / std::numbers::pi_v<float>);
    auto* random = world.resource<Random>();
    const float aside = random == nullptr || put.spread <= 0.0F
                            ? 0.0F
                            : put.spread * ((random->unit_float() * 2.0F) - 1.0F);
    put.facing = yaw + aside;
    const Vec3 way = rotate(Quat::euler_degrees(put.facing, 0.0F, 0.0F), Vec3{0.0F, 0.0F, -1.0F});
    const Vec3 end = put_from(world, transform3d::vec(*start), way, put);
    put.end_x = end.x;
    put.end_y = end.y;
    put.end_z = end.z;
    const ecs::Entity leaves = tag::find(world, put.leaves);
    const auto* hand = leaves.is_null() ? nullptr : world.get<transform3d::Position>(leaves);
    put.flying = hand != nullptr && put.seconds > 0.0F;
    if (put.flying) {
        put.start_x = hand->x;
        put.start_y = hand->y;
        put.start_z = hand->z;
        static_cast<void>(world.insert(entity, transform2d::Disabled{}));
    }
    return true;
}

/// Puts `entity` where it is on its way (`share`: 0 as it leaves, 1 where it lies).
void go_to(ecs::World& world, ecs::Entity entity, const PutDown& put, float share) {
    const Vec3 start{put.start_x, put.start_y, put.start_z};
    const Vec3 end{put.end_x, put.end_y, put.end_z};
    Vec3 at = share >= 1.0F ? end : start + ((end - start) * share);
    at.y += 4.0F * put.arc * share * (1.0F - share);
    auto& position = *world.get<transform3d::Position>(entity);
    position.x = at.x;
    position.y = at.y;
    position.z = at.z;
    Quat turned = lying(world, end, put.facing, put.lean);
    if (share < 1.0F && put.turns != 0.0F) {
        // Head over heels, forwards, and flat again as it lands.
        const Vec3 across =
            rotate(Quat::euler_degrees(put.facing, 0.0F, 0.0F), Vec3{1.0F, 0.0F, 0.0F});
        turned = Quat::axis_angle(across,
                                  2.0F * std::numbers::pi_v<float> * put.turns * (1.0F - share)) *
                 turned;
    }
    turn(world, entity, turned, put.facing, put.lean > 0.0F || (put.flying && put.turns != 0.0F));
}

} // namespace

void put_down(ecs::World& world) {
    const float step = world.resource<app::Time>()->fixed_delta;
    std::vector<std::pair<ecs::Entity, PutDown>> waiting;
    world.each<const PutDown, const transform3d::Position>(
        [&waiting](ecs::Entity entity, const PutDown& put, const transform3d::Position& /*at*/) {
            waiting.emplace_back(entity, put);
        });
    for (auto& [entity, put] : waiting) {
        if (put.flying) {
            put.elapsed += step;
        } else if (!choose_place(world, entity, put)) {
            continue;
        }
        const float share = put.flying ? std::min(put.elapsed / put.seconds, 1.0F) : 1.0F;
        go_to(world, entity, put, share);
        if (share < 1.0F) {
            *world.get<PutDown>(entity) = put;
            continue;
        }
        if (put.flying) {
            static_cast<void>(world.remove<transform2d::Disabled>(entity));
        }
        raise(world, put.down_action);
        static_cast<void>(world.remove<PutDown>(entity));
    }
}

void aim(ecs::World& world) {
    const float step = world.resource<app::Time>()->fixed_delta;
    const std::vector<Sight> sights = look_around(world);
    world.each<Usable>([&](ecs::Entity entity, Usable& usable) {
        usable.aimed = std::ranges::any_of(
            sights, [entity](const Sight& sight) { return sight.target == entity; });
        usable.looked = usable.aimed ? usable.looked + step : 0.0F;
    });
    for (const Sight& sight : sights) {
        auto& eye = *world.get<Aim>(sight.eye);
        const auto* usable = world.get<Usable>(sight.target);
        bool dwelt = false;
        if (eye.dwell > 0.0F && usable != nullptr) {
            // Once a look: a new look starts when the eye comes back to it.
            if (usable->looked <= step) {
                eye.dwelt = false;
            }
            dwelt = !eye.dwelt && usable->looked >= eye.dwell;
            eye.dwelt = eye.dwelt || dwelt;
        }
        if (sight.pressed || dwelt) {
            use(world, sight.target);
        }
    }
}

void prompt(ecs::World& world) {
    const Usable* aimed = nullptr;
    world.each<const Usable>([&aimed](ecs::Entity /*entity*/, const Usable& usable) {
        if (aimed == nullptr && usable.aimed) {
            aimed = &usable;
        }
    });
    world.each<const Prompt, text2d::Text>(
        [aimed](ecs::Entity /*entity*/, const Prompt& prompt, text2d::Text& text) {
            if (aimed == nullptr) {
                text.alpha = 0U;
                return;
            }
            text.alpha = prompt.alpha;
            if (!prompt.own_text) {
                text.string = aimed->prompt;
            }
        });
}

} // namespace ge::mod::interact3d
