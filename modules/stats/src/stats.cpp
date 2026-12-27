#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/core/math.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/reserve/stock.hpp"
#include "ge/mod/stats/stats.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace ge::mod::stats {

namespace {

/// How far up a line of owners a Level is looked for (a loop of owners stops there too).
constexpr int most_owners = 8;

ecs::Entity owner_of(const ecs::World& world, ecs::Entity entity) {
    const auto* owner = world.get<transform2d::Owner>(entity);
    const ecs::Entity found =
        owner == nullptr ? ecs::Entity{} : ecs::Entity::from_link(owner->entity);
    return !found.is_null() && world.is_alive(found) ? found : ecs::Entity{};
}

/// The last of the line of owners of the entity (itself when it has none).
ecs::Entity root_of(const ecs::World& world, ecs::Entity entity) {
    for (int i = 0; i < most_owners; ++i) {
        const ecs::Entity owner = owner_of(world, entity);
        if (owner.is_null()) {
            break;
        }
        entity = owner;
    }
    return entity;
}

/// The Level that rules an entity: its own, else the one of the nearest owner that has one.
const Level* level_of(const ecs::World& world, ecs::Entity entity) {
    for (int i = 0; i < most_owners && !entity.is_null(); ++i) {
        if (const auto* level = world.get<Level>(entity); level != nullptr) {
            return level;
        }
        entity = owner_of(world, entity);
    }
    return nullptr;
}

struct Output {
    app::Actions* actions = nullptr;
    const app::ActionNames* names = nullptr;

    [[nodiscard]] bool known(std::uint32_t action) const {
        return actions != nullptr && names != nullptr &&
               static_cast<std::size_t>(action) < names->names.size();
    }
    [[nodiscard]] bool pressed(std::uint32_t action) const {
        return known(action) && actions->pressed(names->names[action]);
    }
    void raise(std::uint32_t action) const {
        if (known(action)) {
            actions->raise(names->names[action]);
        }
    }
};

float price_of(const Level& level) {
    return level.cost + level.cost_add * static_cast<float>(level.level);
}

void rise(ecs::World& world, ecs::Entity entity, const Output& out) {
    Level& level = *world.get<Level>(entity);
    if (level.level < level.max && out.pressed(level.action)) {
        if (reserve::spend(world, level.kind, price_of(level), entity)) {
            ++level.level;
            out.raise(level.raised);
        } else {
            out.raise(level.refused);
        }
    }
    level.full = level.level >= level.max;
    level.price = level.full ? 0.0F : price_of(level);
    level.ready = !level.full && reserve::can_spend(world, level.kind, level.price, entity);
}

/// Switches off what belongs to a Level still at 0 (and has a gate), and on again after.
void gate(ecs::World& world) {
    auto& commands = *world.resource<ecs::Commands>();
    const auto set = [&](ecs::Entity entity, bool off) {
        if (off == world.has<transform2d::Disabled>(entity)) {
            return;
        }
        if (off) {
            commands.insert(entity, transform2d::Disabled{});
        } else {
            commands.remove<transform2d::Disabled>(entity);
        }
    };
    world.each<const Level>([&set](ecs::Entity entity, const Level& level) {
        if (level.gate) {
            set(entity, level.level == 0U);
        }
    });
    world.each<const transform2d::Owner>([&](ecs::Entity entity, const transform2d::Owner& owner) {
        const ecs::Entity holder = ecs::Entity::from_link(owner.entity);
        const auto* level = world.is_alive(holder) ? world.get<Level>(holder) : nullptr;
        if (level != nullptr && level->gate) {
            set(entity, level->level == 0U);
        }
    });
}

/// What one Modifier gives, with the count of its Level.
struct Gift {
    std::uint32_t stat = 0;
    float add = 0.0F;
    float share = 0.0F;
    float times = 1.0F;
    /// Whom it serves: the Values of this owner (none: all of them).
    ecs::Entity root;
};

std::vector<Gift> gifts_of(ecs::World& world) {
    std::vector<Gift> gifts;
    world.each<const Modifier>([&](ecs::Entity entity, const Modifier& modifier) {
        if (world.has<transform2d::Disabled>(entity)) {
            return;
        }
        const Level* level = level_of(world, entity);
        float count = level == nullptr ? 1.0F : static_cast<float>(level->level);
        if (modifier.flat) {
            count = std::min(count, 1.0F);
        }
        if (count > 0.0F) {
            gifts.push_back({modifier.stat, modifier.add * count, modifier.share * count,
                             modifier.times == 1.0F ? 1.0F : math::pow(modifier.times, count),
                             modifier.own ? root_of(world, entity) : ecs::Entity{}});
        }
    });
    return gifts;
}

float worked_out(const ecs::World& world, ecs::Entity entity, const Value& value,
                 const std::vector<Gift>& gifts) {
    float add = 0.0F;
    float share = 0.0F;
    float times = 1.0F;
    const ecs::Entity root = root_of(world, entity);
    for (const Gift& gift : gifts) {
        if (gift.stat == value.stat && (gift.root.is_null() || gift.root == root)) {
            add += gift.add;
            share += gift.share;
            times *= gift.times;
        }
    }
    float number = value.base + add;
    if (const Level* level = level_of(world, entity); level != nullptr && level->level > 1U) {
        number += value.per_level * static_cast<float>(level->level - 1U);
    }
    const float factor = std::max((1.0F + share) * times, 0.0F);
    if (value.inverse) {
        number = factor > 0.0F ? number / factor : value.high;
    } else {
        number *= factor;
    }
    if (value.whole) {
        // (A hair above, so that 3 steps of a third make one and not 0.99999.)
        number = std::floor(number + 1e-4F);
    }
    return std::clamp(number, std::min(value.low, value.high), value.high);
}

} // namespace

void climb(ecs::World& world) {
    const Output out{world.resource<app::Actions>(), world.resource<app::ActionNames>()};
    std::vector<ecs::Entity> levels;
    world.each<const Level>(
        [&levels](ecs::Entity entity, const Level&) { levels.push_back(entity); });
    for (const ecs::Entity entity : levels) {
        rise(world, entity, out);
    }
    gate(world);
}

void work_out(ecs::World& world) {
    const auto* table = world.resource<app::FieldTable>();
    const std::vector<Gift> gifts = gifts_of(world);
    world.each<Value>([&](ecs::Entity entity, Value& value) {
        value.result = worked_out(world, entity, value, gifts);
        const ecs::Entity target = value.on_owner ? owner_of(world, entity) : entity;
        if (target.is_null() || table == nullptr || value.field >= table->entries.size()) {
            return;
        }
        const app::FieldEntry& field = table->entries[value.field];
        if (field.component != nullptr && field.component->write != nullptr) {
            static_cast<void>(field.component->write(
                world, target, field.field, app::Scalar{static_cast<double>(value.result)}));
        }
    });
}

} // namespace ge::mod::stats
