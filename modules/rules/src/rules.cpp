#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/random.hpp"
#include "ge/mod/rules/rules.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <optional>
#include <string>
#include <utility>
#include <vector>

namespace ge::mod::rules {

namespace {

const app::FieldEntry* field_of(const app::FieldTable* table, std::uint32_t index) {
    if (table == nullptr || index >= table->entries.size()) {
        return nullptr;
    }
    const app::FieldEntry& entry = table->entries[index];
    return entry.component == nullptr ? nullptr : &entry;
}

float number(const ecs::World& world, ecs::Entity entity, const app::FieldEntry* field) {
    if (field == nullptr || field->component->read == nullptr || !world.is_alive(entity)) {
        return 0.0F;
    }
    const auto value = field->component->read(world, entity, field->field);
    return value ? app::scalar_as<float>(*value) : 0.0F;
}

/// The entity that `holder` points to with a field that holds an entity link (none if the
/// holder has no such field).
ecs::Entity linked(const ecs::World& world, ecs::Entity holder, const app::FieldEntry* link) {
    if (link->component->read == nullptr || !world.is_alive(holder)) {
        return ecs::Entity{};
    }
    const auto value = link->component->read(world, holder, link->field);
    return value ? ecs::Entity::from_link(app::scalar_as<std::uint64_t>(*value)) : ecs::Entity{};
}

void raise(const app::ActionNames* names, app::Actions* actions, std::uint32_t action) {
    if (names != nullptr && actions != nullptr && action < names->names.size()) {
        actions->raise(names->names[action]);
    }
}

} // namespace

void watch(ecs::World& world) {
    const auto* table = world.resource<app::FieldTable>();
    const auto* names = world.resource<app::ActionNames>();
    auto* actions = world.resource<app::Actions>();
    const tag::Tagged tagged = tag::tagged(world);
    world.each<Watch>([&](ecs::Entity entity, Watch& rule) {
        if (world.has<transform2d::Disabled>(entity) || (rule.once && rule.fired)) {
            return;
        }
        const ecs::Entity watched = rule.own ? entity : tagged.find(rule.source);
        const float now = number(world, watched, field_of(table, rule.field));
        const bool inside = now >= rule.min && now <= rule.max;
        if (inside && !rule.inside) {
            rule.fired = true;
            raise(names, actions, rule.action);
        }
        rule.inside = inside;
    });
}

void on_action(ecs::World& world) {
    const auto* table = world.resource<app::FieldTable>();
    const auto* names = world.resource<app::ActionNames>();
    const auto* actions = world.resource<app::Actions>();
    if (names == nullptr || actions == nullptr) {
        return;
    }
    const tag::Tagged tagged = tag::tagged(world);
    world.each<const OnAction>([&](ecs::Entity entity, const OnAction& rule) {
        if (rule.action >= names->names.size() || !actions->pressed(names->names[rule.action]) ||
            world.has<transform2d::Disabled>(entity)) {
            return;
        }
        const app::FieldEntry* field = field_of(table, rule.field);
        ecs::Entity target = rule.own ? entity : tagged.find(rule.source);
        if (const app::FieldEntry* link = field_of(table, rule.link)) {
            target = linked(world, target, link);
        }
        if (field == nullptr || field->component->write == nullptr || !world.is_alive(target)) {
            return;
        }
        float value = rule.value;
        if (auto* random = world.resource<Random>(); rule.random && random != nullptr) {
            value = rule.value + (random->unit_float() * (rule.high - rule.value));
            if (std::floor(rule.value) == rule.value && std::floor(rule.high) == rule.high) {
                value = std::floor(value);
            }
        }
        const float next = rule.add ? number(world, target, field) + value : value;
        static_cast<void>(field->component->write(world, target, field->field,
                                                  app::Scalar{static_cast<double>(next)}));
    });
}

void draw(ecs::World& world) {
    const auto* names = world.resource<app::ActionNames>();
    auto* actions = world.resource<app::Actions>();
    auto* random = world.resource<Random>();
    if (names == nullptr || actions == nullptr || random == nullptr) {
        return;
    }
    // The starts pressed this tick, each with the total weight of its Chances.
    std::vector<std::pair<std::uint32_t, float>> starts;
    world.each<const Chance>([&](ecs::Entity entity, const Chance& chance) {
        if (chance.start >= names->names.size() || chance.weight <= 0.0F ||
            !actions->pressed(names->names[chance.start]) ||
            world.has<transform2d::Disabled>(entity)) {
            return;
        }
        auto found = std::ranges::find(starts, chance.start,
                                       &std::pair<std::uint32_t, float>::first);
        if (found == starts.end()) {
            starts.emplace_back(chance.start, chance.weight);
        } else {
            found->second += chance.weight;
        }
    });
    for (const auto& [start, total] : starts) {
        float left = random->unit_float() * total;
        bool chosen = false;
        world.each<Chance>([&](ecs::Entity entity, Chance& chance) {
            if (chosen || chance.start != start || chance.weight <= 0.0F ||
                world.has<transform2d::Disabled>(entity)) {
                return;
            }
            left -= chance.weight;
            if (left < 0.0F) {
                chosen = true;
                chance.times += 1U;
                raise(names, actions, chance.action);
            }
        });
    }
}

void press(ecs::World& world) {
    const auto* names = world.resource<app::ActionNames>();
    const auto* actions = world.resource<app::Actions>();
    auto* script = world.resource<app::ScriptedInput>();
    const auto* time = world.resource<app::Time>();
    if (names == nullptr || actions == nullptr || script == nullptr || time == nullptr) {
        return;
    }
    world.each<Press>([&](ecs::Entity entity, Press& press) {
        if (press.start >= names->names.size() || press.action >= names->names.size() ||
            !actions->pressed(names->names[press.start]) ||
            world.has<transform2d::Disabled>(entity)) {
            return;
        }
        // The script of tick N is applied as tick N starts: the next tick is the first that can
        // still be held.
        const std::uint64_t from = time->tick + 1U + press.delay;
        const std::string& action = names->names[press.action];
        script->add(from, action, press.value);
        script->add(from + std::max<std::uint32_t>(press.ticks, 1U), action, 0.0F);
        press.times += 1U;
    });
}

} // namespace ge::mod::rules
