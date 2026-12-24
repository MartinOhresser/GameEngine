#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/spawn.hpp"
#include "ge/app/time.hpp"
#include "ge/core/random.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/renew/renew.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::mod::renew {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

/// What a Spot is at (its field state).
constexpr std::uint32_t not_begun = 0U;
constexpr std::uint32_t being_made = 1U;
constexpr std::uint32_t there = 2U;
constexpr std::uint32_t gone = 3U;

using Fields = std::vector<std::pair<std::uint32_t, double>>;

/// What the system works with.
struct Tools {
    app::Actions* actions = nullptr;
    const app::ActionNames* names = nullptr;
    const app::FieldTable* fields = nullptr;
    app::SpawnRequests* requests = nullptr;
    ecs::Commands* commands = nullptr;
    Random* random = nullptr;
    float step = 0.0F; ///< Seconds of a tick.

    [[nodiscard]] bool pressed(std::uint32_t action) const {
        return actions != nullptr && names != nullptr && action < names->names.size() &&
               actions->pressed(names->names[action]);
    }

    void raise(std::uint32_t action) const {
        if (actions != nullptr && names != nullptr && action < names->names.size()) {
            actions->raise(names->names[action]);
        }
    }
};

/// The place of a field in the table, by its name: how the 3D ones are reached by a module that a
/// 2D game uses too.
std::optional<std::uint32_t> index_of(const app::FieldTable& table, std::string_view name) {
    const auto found = std::ranges::lower_bound(table.entries, name, {}, &app::FieldEntry::name);
    if (found == table.entries.end() || found->name != name) {
        return std::nullopt;
    }
    return static_cast<std::uint32_t>(found - table.entries.begin());
}

/// Those of the three fields that `entity` has, with their values.
Fields fields_of(const ecs::World& world, const app::FieldTable* table, ecs::Entity entity,
                 const std::array<std::string_view, 3>& names) {
    Fields found;
    if (table == nullptr) {
        return found;
    }
    for (const std::string_view name : names) {
        const std::optional<std::uint32_t> field = index_of(*table, name);
        if (!field) {
            continue;
        }
        if (const auto value = app::number_in(world, table, entity, *field); value) {
            found.emplace_back(*field, *value);
        }
    }
    return found;
}

/// Where an entity is.
struct Place {
    double x = 0.0;
    double y = 0.0;
    double z = 0.0;
    Fields fields; ///< Its transform3d.Position, field by field; empty in 2D.
};

std::optional<Place> place_of(const ecs::World& world, const app::FieldTable* table,
                              ecs::Entity entity) {
    Fields fields =
        fields_of(world, table, entity,
                  {"transform3d.Position.x", "transform3d.Position.y", "transform3d.Position.z"});
    if (fields.size() == 3U) {
        return Place{fields[0].second, fields[1].second, fields[2].second, std::move(fields)};
    }
    if (const auto* flat = world.get<transform2d::Position>(entity); flat != nullptr) {
        return Place{static_cast<double>(flat->x), static_cast<double>(flat->y), 0.0, {}};
    }
    return std::nullopt;
}

/// Whether the one that must not see it come is too near.
bool watched(const ecs::World& world, const Tools& tools, const tag::Tagged& tagged,
             const Spot& spot, const Place& place) {
    if (spot.away <= 0.0F || spot.source == none) {
        return false;
    }
    const ecs::Entity source = tagged.find(spot.source);
    const auto from =
        source.is_null() ? std::optional<Place>() : place_of(world, tools.fields, source);
    if (!from) {
        return false;
    }
    const double x = from->x - place.x;
    const double y = from->y - place.y;
    const double z = from->z - place.z;
    const auto away = static_cast<double>(spot.away);
    return (x * x) + (y * y) + (z * z) < away * away;
}

/// The entity made for a Spot: the one that belongs to it.
ecs::Entity made_for(ecs::World& world, ecs::Entity spot) {
    ecs::Entity found;
    world.each<const transform2d::Owner>(
        [&found, link = spot.to_link()](ecs::Entity entity, const transform2d::Owner& owner) {
            if (found.is_null() && owner.entity == link) {
                found = entity;
            }
        });
    return found;
}

/// Removes an entity, what belongs to it, what belongs to that, and so on.
void remove_all(ecs::World& world, ecs::Commands& commands, ecs::Entity root) {
    std::vector<ecs::Entity> removed{root};
    for (std::size_t next = 0; next < removed.size(); next += 1U) {
        world.each<const transform2d::Owner>(
            [&removed, link = removed[next].to_link()](ecs::Entity entity,
                                                       const transform2d::Owner& owner) {
                if (owner.entity == link && std::ranges::find(removed, entity) == removed.end()) {
                    removed.push_back(entity);
                }
            });
    }
    for (const ecs::Entity entity : removed) {
        commands.despawn(entity);
    }
}

/// Whether the thing of a Spot is still there to be taken.
bool stands(const ecs::World& world, const Tools& tools, const Spot& spot) {
    const ecs::Entity thing = ecs::Entity::from_link(spot.thing);
    if (thing.is_null() || !world.is_alive(thing)) {
        return false;
    }
    const auto spent = app::number_in(world, tools.fields, thing, spot.spent);
    return !spent || *spent < static_cast<double>(spot.spent_at);
}

/// From now on the Spot waits for the next one.
void lose(Spot& spot, const Tools& tools) {
    spot.state = gone;
    spot.called = false;
    spot.wait = spot.after;
    if (spot.after_high > spot.after && tools.random != nullptr) {
        spot.wait += (spot.after_high - spot.after) * tools.random->unit_float();
    }
}

/// Asks for the thing of a Spot, in place of what is left of the one before.
void make(ecs::World& world, const Tools& tools, ecs::Entity entity, Spot& spot,
          const Place& place) {
    const ecs::Entity left = ecs::Entity::from_link(spot.thing);
    if (!left.is_null() && world.is_alive(left)) {
        remove_all(world, *tools.commands, left);
    }
    app::SpawnRequest request;
    request.prefab = spot.prefab;
    request.x = static_cast<float>(place.x);
    // A 3D world has its ground along x and z.
    request.y = static_cast<float>(place.fields.empty() ? place.y : place.z);
    request.owner = entity.to_link();
    request.fields = place.fields;
    const Fields turned = fields_of(
        world, tools.fields, entity,
        {"transform3d.Rotation.yaw", "transform3d.Rotation.pitch", "transform3d.Rotation.roll"});
    request.fields.insert(request.fields.end(), turned.begin(), turned.end());
    tools.requests->queue.push_back(std::move(request));
    spot.thing = 0U;
    spot.state = being_made;
}

/// Follows the thing of a Spot that has begun, up to the moment it is gone.
void follow(ecs::World& world, const Tools& tools, ecs::Entity entity, Spot& spot) {
    if (spot.state == being_made) {
        const ecs::Entity made = made_for(world, entity);
        spot.thing = made.to_link();
        spot.state = there;
    }
    if (spot.state == there && !stands(world, tools, spot)) {
        spot.taken += 1U;
        lose(spot, tools);
    }
}

/// Clears the place of a Spot while something else has it; whether it does.
bool cleared(ecs::World& world, const Tools& tools, ecs::Entity entity, Spot& spot) {
    if (app::number_in(world, tools.fields, entity, spot.barred).value_or(0.0) == 0.0) {
        return false;
    }
    const ecs::Entity thing = ecs::Entity::from_link(spot.thing);
    if (!thing.is_null() && world.is_alive(thing)) {
        remove_all(world, *tools.commands, thing);
    }
    spot.thing = 0U;
    if (spot.state != gone) {
        lose(spot, tools);
    }
    return true;
}

/// Counts the time of a Spot whose thing is gone; whether the next one may come.
bool due(Spot& spot, const Tools& tools) {
    if (spot.wait > 0.0F) {
        spot.wait = std::max(spot.wait - tools.step, 0.0F);
        return false;
    }
    spot.called = spot.called || tools.pressed(spot.on_action);
    return spot.called || spot.on_action == none;
}

} // namespace

void bring_back(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    const Tools tools{world.resource<app::Actions>(),
                      world.resource<app::ActionNames>(),
                      world.resource<app::FieldTable>(),
                      world.resource<app::SpawnRequests>(),
                      world.resource<ecs::Commands>(),
                      world.resource<Random>(),
                      time == nullptr ? 0.0F : time->fixed_delta};
    if (tools.requests == nullptr || tools.commands == nullptr) {
        return;
    }
    const tag::Tagged tagged = tag::tagged(world);
    world.each<Spot>([&](ecs::Entity entity, Spot& spot) {
        if (spot.prefab == none || world.has<transform2d::Disabled>(entity)) {
            return;
        }
        if (spot.state == being_made) {
            follow(world, tools, entity, spot);
        }
        if (cleared(world, tools, entity, spot)) {
            return;
        }
        const bool first = spot.state == not_begun && spot.at_start;
        if (spot.state == not_begun && !first) {
            lose(spot, tools);
        }
        follow(world, tools, entity, spot);
        if (!first && (spot.state != gone || !due(spot, tools))) {
            return;
        }
        const std::optional<Place> place = place_of(world, tools.fields, entity);
        if (!place || (!first && watched(world, tools, tagged, spot, *place))) {
            return;
        }
        make(world, tools, entity, spot, *place);
        if (!first) {
            tools.raise(spot.back_action);
        }
    });
}

} // namespace ge::mod::renew
