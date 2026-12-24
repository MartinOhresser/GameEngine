#include "ge/app/fields.hpp"
#include "ge/core/math.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/bind/bind.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <optional>

namespace ge::mod::bind {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

const app::FieldEntry* field_of(const app::FieldTable* table, std::uint32_t index) {
    if (table == nullptr || index >= table->entries.size()) {
        return nullptr;
    }
    const app::FieldEntry& entry = table->entries[index];
    return entry.component == nullptr ? nullptr : &entry;
}

/// This entity, the one that answers to the tag, or (owner) the one it belongs to.
ecs::Entity holder(const ecs::World& world, const tag::Tagged& tags, ecs::Entity self,
                   std::uint32_t name, bool owner) {
    if (owner) {
        const auto* owned = world.get<transform2d::Owner>(self);
        return owned == nullptr ? ecs::Entity{} : ecs::Entity::from_link(owned->entity);
    }
    return name == none ? self : tags.find(name);
}

/// The share from 0 to 1 that value is of the way from low to high, raised to power.
float share(const Bind& bind, float value) {
    const float span = bind.high - bind.low;
    float t = value >= bind.high ? 1.0F : 0.0F; // no span: a step at high
    if (span != 0.0F) {
        t = std::clamp((value - bind.low) / span, 0.0F, 1.0F);
    }
    return bind.power == 1.0F ? t : math::pow(t, std::max(bind.power, 0.0F));
}

} // namespace

namespace {

/// The number in whole steps, when the Bind has one.
double rounded(const Bind& bind, double value) {
    const auto step = static_cast<double>(bind.step);
    return step > 0.0 ? std::round(value / step) * step : value;
}

/// Whether the target of a Bind that holds has come to its end.
bool held(const Bind& bind, const app::FieldEntry& target, const ecs::World& world,
          ecs::Entity onto) {
    if (!bind.holds || target.component->read == nullptr) {
        return false;
    }
    const auto now = target.component->read(world, onto, target.field);
    const double end = rounded(bind, static_cast<double>(bind.out_high));
    return now && app::scalar_as<double>(*now) == end;
}

bool between(double number, float min, float max) {
    return number >= static_cast<double>(min) && number <= static_cast<double>(max);
}

/// The number of a ShownWhen with a cycle, turn after turn brought back to the one that starts at
/// its min.
double turned(double number, const ShownWhen& shown) {
    if (shown.cycle <= 0.0F) {
        return number;
    }
    const auto min = static_cast<double>(shown.min);
    const auto cycle = static_cast<double>(shown.cycle);
    return number - (std::floor((number - min) / cycle) * cycle);
}

} // namespace

void follow(ecs::World& world) {
    const auto* table = world.resource<app::FieldTable>();
    const tag::Tagged tags(world);
    world.each<const Bind>([&](ecs::Entity entity, const Bind& bind) {
        if (bind.rests && world.has<transform2d::Disabled>(entity)) {
            return;
        }
        const app::FieldEntry* source = field_of(table, bind.source);
        const app::FieldEntry* target = field_of(table, bind.target);
        const ecs::Entity from = holder(world, tags, entity, bind.from, bind.from_owner);
        const ecs::Entity onto = holder(world, tags, entity, bind.onto, bind.onto_owner);
        if (source == nullptr || target == nullptr || source->component->read == nullptr ||
            target->component->write == nullptr || !world.is_alive(from) || !world.is_alive(onto)) {
            return;
        }
        const auto value = source->component->read(world, from, source->field);
        if (!value) {
            return;
        }
        // (With a mask: whether the number, as a set of bits, has one of them.)
        auto number = app::scalar_as<double>(*value);
        if (bind.mask != 0U) {
            const auto bits = static_cast<std::uint64_t>(std::max(number, 0.0));
            number = (bits & bind.mask) != 0U ? 1.0 : 0.0;
        }
        if (bind.copy) {
            const double as_is = rounded(bind, bind.absolute ? std::abs(number) : number);
            static_cast<void>(
                target->component->write(world, onto, target->field, app::Scalar{as_is}));
            return;
        }
        if (held(bind, *target, world, onto)) {
            return;
        }
        const auto raw = static_cast<float>(number);
        const float t = share(bind, bind.absolute ? std::abs(raw) : raw);
        const float out = bind.out_low + (bind.out_high - bind.out_low) * t;
        static_cast<void>(target->component->write(
            world, onto, target->field, app::Scalar{rounded(bind, static_cast<double>(out))}));
    });
}

void show(ecs::World& world) {
    auto* commands = world.resource<ecs::Commands>();
    const auto* table = world.resource<app::FieldTable>();
    if (commands == nullptr) {
        return;
    }
    const tag::Tagged tags(world);
    // A number of the entity that answers to from; 0 when there is none.
    const auto number_of = [&](ecs::Entity entity, std::uint32_t field, std::uint32_t from) {
        const app::FieldEntry* source = field_of(table, field);
        const ecs::Entity holding = holder(world, tags, entity, from, false);
        if (source == nullptr || source->component->read == nullptr || !world.is_alive(holding)) {
            return 0.0;
        }
        const auto value = source->component->read(world, holding, source->field);
        return value ? app::scalar_as<double>(*value) : 0.0;
    };
    world.each<const ShownWhen>([&](ecs::Entity entity, const ShownWhen& shown) {
        const double number = number_of(entity, shown.source, shown.from);
        const bool seen =
            between(turned(number, shown), shown.min, shown.max) &&
            (shown.also == none || between(number_of(entity, shown.also, shown.also_from),
                                           shown.also_min, shown.also_max));
        const bool hidden = world.has<transform2d::Hidden>(entity);
        if (seen && hidden) {
            commands->remove<transform2d::Hidden>(entity);
        } else if (!seen && !hidden) {
            commands->insert(entity, transform2d::Hidden{});
        }
    });
}

} // namespace ge::mod::bind
