#include "ge/app/spawn.hpp"
#include "ge/core/math.hpp"
#include "ge/core/random.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/combat2d/combat2d.gen.hpp"
#include "ge/mod/health/damage.hpp"
#include "ge/mod/health/health.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <numbers>
#include <utility>
#include <vector>

namespace ge::mod::combat2d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

/// A collider as a box, with the entity it belongs to and its layer.
struct Box {
    ecs::Entity entity;
    float min_x = 0.0F;
    float max_x = 0.0F;
    float min_y = 0.0F;
    float max_y = 0.0F;
    std::uint32_t layer = 0;

    [[nodiscard]] float centre_x() const { return (min_x + max_x) / 2.0F; }
    [[nodiscard]] float centre_y() const { return (min_y + max_y) / 2.0F; }
};

bool overlap(const Box& a, const Box& b) {
    return a.min_x < b.max_x && b.min_x < a.max_x && a.min_y < b.max_y && b.min_y < a.max_y;
}

/// How much bigger than its Collider an entity is, when it asks to follow its Scale.
float scale_of(const ecs::World& world, ecs::Entity entity, bool scaled) {
    const auto* scale = scaled ? world.get<transform2d::Scale>(entity) : nullptr;
    return scale == nullptr ? 1.0F : std::max(scale->factor, 0.0F);
}

Box box_of(ecs::Entity entity, const collision2d::Collider& collider,
           const transform2d::Position& position, float scale = 1.0F) {
    const float half_width = collider.width * scale / 2.0F;
    const float half_height = collider.height * scale / 2.0F;
    return Box{entity,
               position.x - half_width,
               position.x + half_width,
               position.y - half_height,
               position.y + half_height,
               collider.layer};
}

/// Whether the disc as wide as `disc` meets the box.
bool in_disc(const Box& disc, const Box& box) {
    const float x = disc.centre_x();
    const float y = disc.centre_y();
    const float radius = (disc.max_x - disc.min_x) / 2.0F;
    const float dx = x - std::clamp(x, box.min_x, box.max_x);
    const float dy = y - std::clamp(y, box.min_y, box.max_y);
    return dx * dx + dy * dy < radius * radius;
}

/// What can be hurt: every entity with a Health, a Collider on one of `layers` and a Position
/// that is not dead.
std::vector<Box> hurtable(ecs::World& world, std::uint32_t layers) {
    std::vector<Box> boxes;
    world.each<const health::Health, const collision2d::Collider, const transform2d::Position>(
        [&](ecs::Entity entity, const health::Health&, const collision2d::Collider& collider,
            const transform2d::Position& position) {
            if ((collider.layer & layers) != 0U && !world.has<health::Dead>(entity) &&
                !world.has<transform2d::Disabled>(entity)) {
                boxes.push_back(box_of(entity, collider, position));
            }
        });
    return boxes;
}

/// Slows an entity to `factor` of its speed for `ticks` ticks: a stronger slow or a longer one
/// that is already there stays.
void slow(ecs::World& world, ecs::Entity entity, float factor, std::uint32_t ticks) {
    if (auto* now = world.get<transform2d::SpeedScale>(entity)) {
        now->factor = std::min(now->factor, factor);
        now->ticks = std::max(now->ticks, ticks);
    } else {
        world.resource<ecs::Commands>()->insert(entity, transform2d::SpeedScale{factor, ticks});
    }
}

/// The layers that something hurts: what is on none of them is not even looked at.
template <typename Source>
std::uint32_t hurt_layers(ecs::World& world) {
    std::uint32_t layers = 0;
    world.each<const Source>(
        [&layers](ecs::Entity, const Source& source) { layers |= source.layers; });
    return layers;
}

/// Throws an entity along (x, y), `speed` units a second.
void throw_it(ecs::World& world, ecs::Entity entity, float x, float y, float speed) {
    auto* velocity = world.get<transform2d::Velocity>(entity);
    const float length = math::hypot(x, y);
    if (velocity != nullptr && speed != 0.0F && length > 0.0F) {
        velocity->x += x / length * speed;
        velocity->y += y / length * speed;
    }
}

/// What a projectile hit, to be paid after the loop: damage per entity (added up), the slows and
/// the pushes.
struct Slow {
    ecs::Entity entity;
    float factor = 1.0F;
    std::uint32_t ticks = 0;
};

struct Push {
    ecs::Entity entity;
    float x = 0.0F;
    float y = 0.0F;
    float speed = 0.0F;
};

struct Hits {
    std::vector<std::pair<ecs::Entity, std::int32_t>> damage;
    std::vector<Slow> slows;
    std::vector<Push> pushes;

    void add(ecs::Entity entity, std::int32_t amount) {
        for (auto& item : damage) {
            if (item.first == entity) {
                item.second += amount;
                return;
            }
        }
        damage.emplace_back(entity, amount);
    }
};

/// What a hit at `shot` reaches: what it overlaps first, and with a splash what is within `splash`.
std::vector<const Box*> reached(const Box& shot, const Box& primary, const Projectile& projectile,
                                float splash, const std::vector<Box>& targets) {
    std::vector<const Box*> list{&primary};
    if (splash <= 0.0F) {
        return list;
    }
    for (const Box& other : targets) {
        const float dx = other.centre_x() - shot.centre_x();
        const float dy = other.centre_y() - shot.centre_y();
        if (other.entity != primary.entity && (other.layer & projectile.layers) != 0U &&
            std::sqrt(dx * dx + dy * dy) <= splash) {
            list.push_back(&other);
        }
    }
    return list;
}

/// The first target of the list that the projectile overlaps and may hit (not the one it has just
/// gone through).
const Box* first_hit(const Box& shot, const Projectile& projectile,
                     const std::vector<Box>& targets) {
    for (const Box& target : targets) {
        if ((target.layer & projectile.layers) != 0U &&
            target.entity.to_link() != projectile.last_hit && overlap(shot, target)) {
            return &target;
        }
    }
    return nullptr;
}

} // namespace

void steer(ecs::World& world) {
    bool homes = false;
    world.each<const Projectile>([&homes](ecs::Entity, const Projectile& projectile) {
        homes = homes || projectile.homing > 0.0F;
    });
    if (!homes) {
        return;
    }
    const std::vector<Box> targets = hurtable(world, hurt_layers<Projectile>(world));
    if (targets.empty()) {
        return;
    }
    world.each<const Projectile, transform2d::Velocity, const transform2d::Position>(
        [&](ecs::Entity, const Projectile& projectile, transform2d::Velocity& velocity,
            const transform2d::Position& position) {
            const float speed = std::sqrt(velocity.x * velocity.x + velocity.y * velocity.y);
            if (projectile.homing <= 0.0F || speed <= 0.0F) {
                return;
            }
            const Box* nearest = nullptr;
            float best = 0.0F;
            for (const Box& target : targets) {
                const float dx = target.centre_x() - position.x;
                const float dy = target.centre_y() - position.y;
                const float distance = dx * dx + dy * dy;
                if ((target.layer & projectile.layers) != 0U &&
                    (nearest == nullptr || distance < best)) {
                    nearest = &target;
                    best = distance;
                }
            }
            if (nearest == nullptr || best <= 0.0F) {
                return;
            }
            const float share = std::min(projectile.homing, 1.0F);
            const float length = std::sqrt(best);
            const float want_x = (nearest->centre_x() - position.x) / length;
            const float want_y = (nearest->centre_y() - position.y) / length;
            const float mix_x = velocity.x / speed * (1.0F - share) + want_x * share;
            const float mix_y = velocity.y / speed * (1.0F - share) + want_y * share;
            const float mix = std::sqrt(mix_x * mix_x + mix_y * mix_y);
            if (mix > 0.0F) {
                velocity.x = mix_x / mix * speed;
                velocity.y = mix_y / mix * speed;
            }
        });
}

namespace {

/// Pays what one hit does to everything it reaches.
void strike(ecs::World& world, const Box& shot, const Box& primary, const Projectile& projectile,
            float scale, const std::vector<Box>& targets, Hits& hits) {
    const auto* flight = world.get<transform2d::Velocity>(shot.entity);
    const bool flies = flight != nullptr && (flight->x != 0.0F || flight->y != 0.0F);
    for (const Box* victim :
         reached(shot, primary, projectile, projectile.splash_radius * scale, targets)) {
        hits.add(victim->entity, projectile.damage);
        if (projectile.on_hit_speed_factor < 1.0F) {
            hits.slows.push_back(
                {victim->entity, projectile.on_hit_speed_factor, projectile.on_hit_speed_ticks});
        }
        if (projectile.knock == 0.0F) {
            continue;
        }
        if (flies && victim == &primary) {
            hits.pushes.push_back({victim->entity, flight->x, flight->y, projectile.knock});
        } else {
            hits.pushes.push_back({victim->entity, victim->centre_x() - shot.centre_x(),
                                   victim->centre_y() - shot.centre_y(), projectile.knock});
        }
    }
}

} // namespace

void shots(ecs::World& world) {
    if (world.count<Projectile>() == 0U) {
        return;
    }
    const std::vector<Box> targets = hurtable(world, hurt_layers<Projectile>(world));
    if (targets.empty()) {
        return;
    }
    auto* requests = world.resource<app::SpawnRequests>();
    Hits hits;
    std::vector<ecs::Entity> spent;
    world.each<Projectile, const collision2d::Collider, const transform2d::Position>(
        [&](ecs::Entity entity, Projectile& projectile, const collision2d::Collider& collider,
            const transform2d::Position& position) {
            const float scale = scale_of(world, entity, projectile.scaled);
            const Box shot = box_of(entity, collider, position, scale);
            const Box* primary = first_hit(shot, projectile, targets);
            if (primary == nullptr) {
                return; // one hit per tick: the first target in entity order
            }
            strike(world, shot, *primary, projectile, scale, targets, hits);
            if (requests != nullptr && projectile.hit_prefab != none) {
                requests->spawn(projectile.hit_prefab, position.x, position.y);
            }
            projectile.last_hit = primary->entity.to_link();
            if (projectile.pierce > 0U) {
                --projectile.pierce;
            } else {
                spent.push_back(entity);
            }
        });
    for (const auto& [victim, amount] : hits.damage) {
        health::deal(world, victim, amount);
    }
    for (const Slow& item : hits.slows) {
        slow(world, item.entity, item.factor, item.ticks);
    }
    for (const Push& item : hits.pushes) {
        throw_it(world, item.entity, item.x, item.y, item.speed);
    }
    auto& commands = *world.resource<ecs::Commands>();
    for (const ecs::Entity entity : spent) {
        commands.despawn(entity);
    }
}

namespace {

/// What something that hurts by touching does to one thing it touches.
struct Touch {
    ecs::Entity entity;
    std::int32_t amount = 0;
    Push push;
    Slow slow;
};

} // namespace

void touch(ecs::World& world) {
    const std::vector<Box> targets = hurtable(world, hurt_layers<ContactDamage>(world));
    std::vector<Touch> dealt;
    world.each<ContactDamage, const collision2d::Collider, const transform2d::Position>(
        [&](ecs::Entity entity, ContactDamage& source, const collision2d::Collider& collider,
            const transform2d::Position& position) {
            if (world.has<transform2d::Disabled>(entity)) {
                return;
            }
            if (source.wait > 0U) {
                --source.wait;
                return;
            }
            const Box body =
                box_of(entity, collider, position, scale_of(world, entity, source.scaled));
            bool hurt_any = false;
            for (const Box& target : targets) {
                if (target.entity != entity && (target.layer & source.layers) != 0U &&
                    overlap(body, target) && (!source.round || in_disc(body, target))) {
                    dealt.push_back({target.entity,
                                     source.amount,
                                     {target.entity, target.centre_x() - position.x,
                                      target.centre_y() - position.y, source.knock},
                                     {target.entity, source.speed_factor, source.speed_ticks}});
                    ++source.hits;
                    hurt_any = true;
                }
            }
            if (hurt_any) {
                source.wait = source.cooldown;
            }
        });
    for (const Touch& item : dealt) {
        health::deal(world, item.entity, item.amount);
        throw_it(world, item.entity, item.push.x, item.push.y, item.push.speed);
        if (item.slow.factor < 1.0F) {
            slow(world, item.entity, item.slow.factor, item.slow.ticks);
        }
    }
}

void leave(ecs::World& world) {
    auto* requests = world.resource<app::SpawnRequests>();
    auto* random = world.resource<Random>();
    if (requests == nullptr || random == nullptr) {
        return;
    }
    struct Place {
        std::uint32_t table = 0;
        float x = 0.0F;
        float y = 0.0F;
    };
    std::vector<Place> places;
    world.each<Drop, const health::Dead, const transform2d::Position>(
        [&places](ecs::Entity, Drop& drop, const health::Dead&, const transform2d::Position& at) {
            if (!drop.done) {
                drop.done = true;
                places.push_back({drop.table, at.x, at.y});
            }
        });
    for (const Place& place : places) {
        world.each<DropItem>([&](ecs::Entity entity, DropItem& item) {
            if (item.table != place.table || world.has<transform2d::Disabled>(entity) ||
                !random->chance(item.chance)) {
                return;
            }
            ++item.times;
            for (std::uint32_t i = 0; item.prefab != none && i < item.count; ++i) {
                const float angle = random->unit_float() * 2.0F * std::numbers::pi_v<float>;
                const float away = random->unit_float() * item.scatter;
                requests->spawn(item.prefab, place.x + away * math::cos(angle),
                                place.y + away * math::sin(angle));
            }
        });
    }
}

} // namespace ge::mod::combat2d
