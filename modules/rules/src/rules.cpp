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

constexpr std::uint32_t none = 4294967295U;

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
    world.each<Change>([&](ecs::Entity entity, Change& rule) {
        if (world.has<transform2d::Disabled>(entity)) {
            return;
        }
        const ecs::Entity watched = rule.own ? entity : tagged.find(rule.source);
        const float now = number(world, watched, field_of(table, rule.field));
        const float gone = rule.falls ? rule.last - now : now - rule.last;
        if (rule.seen && gone >= std::max(rule.by, 0.000001F)) {
            rule.times += 1U;
            raise(names, actions, rule.action);
        }
        rule.last = now;
        rule.seen = world.is_alive(watched);
    });
}

namespace {

/// The number a rule writes or adds: its own value, one drawn at random, or the one another
/// field holds now (none while that entity or field is missing).
std::optional<float> number_of(ecs::World& world, ecs::Entity entity, const OnAction& rule,
                               const app::FieldTable* table, const tag::Tagged& tagged) {
    if (const app::FieldEntry* source = field_of(table, rule.from_field)) {
        const ecs::Entity holder = rule.from == none ? entity : tagged.find(rule.from);
        if (source->component->read == nullptr || !world.is_alive(holder)) {
            return std::nullopt;
        }
        const auto held = source->component->read(world, holder, source->field);
        return held ? std::optional(app::scalar_as<float>(*held)) : std::nullopt;
    }
    auto* random = world.resource<Random>();
    if (!rule.random || random == nullptr) {
        return rule.value;
    }
    const float drawn = rule.value + (random->unit_float() * (rule.high - rule.value));
    const bool whole = std::floor(rule.value) == rule.value && std::floor(rule.high) == rule.high;
    return whole ? std::floor(drawn) : drawn;
}

} // namespace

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
        const std::optional<float> value = number_of(world, entity, rule, table, tagged);
        if (!value) {
            return;
        }
        const float next = rule.add ? number(world, target, field) + *value : *value;
        static_cast<void>(field->component->write(world, target, field->field,
                                                  app::Scalar{static_cast<double>(next)}));
    });
}

namespace {

/// Sets a number of an entity, or adds to it (in double: a small gain to a very big stock counts).
void change(ecs::World& world, ecs::Entity target, const app::FieldEntry* field, double value,
            bool add) {
    if (field == nullptr || field->component->write == nullptr || !world.is_alive(target)) {
        return;
    }
    if (add) {
        const auto held = field->component->read(world, target, field->field);
        value += held ? app::scalar_as<double>(*held) : 0.0;
    }
    static_cast<void>(field->component->write(world, target, field->field, app::Scalar{value}));
}

} // namespace

void once(ecs::World& world) {
    const auto* table = world.resource<app::FieldTable>();
    const tag::Tagged tagged = tag::tagged(world);
    world.each<Once>([&](ecs::Entity entity, Once& rule) {
        if (rule.done || world.has<transform2d::Disabled>(entity)) {
            return;
        }
        if (rule.after > 0U) {
            --rule.after;
            return;
        }
        rule.done = true;
        change(world, tagged.find(rule.source), field_of(table, rule.field), rule.value, rule.add);
        change(world, tagged.find(rule.also), field_of(table, rule.also_field), rule.value,
               rule.add);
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
        auto found =
            std::ranges::find(starts, chance.start, &std::pair<std::uint32_t, float>::first);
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
        script->add(from, action, press.value, true);
        script->add(from + std::max<std::uint32_t>(press.ticks, 1U), action, 0.0F, true);
        press.times += 1U;
    });
}

namespace {

/// A step pressed this tick: the sequence it belongs to and its place in it.
struct Taken {
    ecs::Entity sequence;
    std::uint32_t order = 0;
};

/// Moves `sequence` on with one step taken: in turn, or out of turn.
void take(Sequence& sequence, std::uint32_t order, std::uint32_t length,
          const app::ActionNames* names, app::Actions* actions) {
    if (order != sequence.progress) {
        sequence.progress = order == 0U ? 1U : 0U;
        raise(names, actions, sequence.wrong);
        if (sequence.progress < length) {
            return;
        }
    } else {
        sequence.progress += 1U;
    }
    if (sequence.progress >= length) {
        sequence.progress = 0U;
        sequence.times += 1U;
        raise(names, actions, sequence.done);
    }
}

} // namespace

void follow(ecs::World& world) {
    const auto* names = world.resource<app::ActionNames>();
    auto* actions = world.resource<app::Actions>();
    if (names == nullptr || actions == nullptr) {
        return;
    }
    const tag::Tagged tagged = tag::tagged(world);
    // Each sequence's length (its highest order plus one), and the steps pressed this tick.
    std::vector<std::pair<ecs::Entity, std::uint32_t>> lengths;
    std::vector<Taken> taken;
    world.each<const Step>([&](ecs::Entity entity, const Step& step) {
        if (world.has<transform2d::Disabled>(entity)) {
            return;
        }
        const ecs::Entity sequence = tagged.find(step.sequence);
        if (!world.is_alive(sequence)) {
            return;
        }
        auto found =
            std::ranges::find(lengths, sequence, &std::pair<ecs::Entity, std::uint32_t>::first);
        if (found == lengths.end()) {
            lengths.emplace_back(sequence, step.order + 1U);
        } else {
            found->second = std::max(found->second, step.order + 1U);
        }
        if (step.action < names->names.size() && actions->pressed(names->names[step.action])) {
            taken.push_back({sequence, step.order});
        }
    });
    for (const Taken& step : taken) {
        auto* sequence = world.get<Sequence>(step.sequence);
        if (sequence == nullptr || world.has<transform2d::Disabled>(step.sequence) ||
            (sequence->once && sequence->times > 0U)) {
            continue;
        }
        const auto length =
            std::ranges::find(lengths, step.sequence, &std::pair<ecs::Entity, std::uint32_t>::first)
                ->second;
        take(*sequence, step.order, length, names, actions);
    }
}

} // namespace ge::mod::rules
