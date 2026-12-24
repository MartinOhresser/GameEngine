// Punches: numbers that jolt and come back.

#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/core/math.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/tween2d/tween2d.gen.hpp"

#include <cstdint>
#include <numbers>
#include <optional>

namespace ge::mod::tween2d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

/// What a punch adds, as a share of its amount, `t` of the way (0 to 1): a wave that dies out.
float swing(float t, float swings) {
    const float left = 1.0F - t;
    return math::sin(2.0F * std::numbers::pi_v<float> * swings * t) * left * left;
}

} // namespace

void punch(ecs::World& world) {
    const auto* table = world.resource<app::FieldTable>();
    const auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    if (table == nullptr || actions == nullptr || names == nullptr) {
        return;
    }
    const tag::Tagged tags(world);
    world.each<Punch>([&](ecs::Entity entity, Punch& punch) {
        if (punch.action < names->names.size() && actions->pressed(names->names[punch.action]) &&
            !world.has<transform2d::Disabled>(entity)) {
            punch.elapsed = 0U;
        }
        if (punch.elapsed == none || punch.field >= table->entries.size()) {
            return;
        }
        punch.elapsed += 1U;
        const bool over = punch.elapsed >= punch.ticks;
        const float t = static_cast<float>(punch.elapsed) / static_cast<float>(punch.ticks);
        const float adds = over ? 0.0F : punch.amount * swing(t, punch.swings);
        if (over) {
            punch.elapsed = none;
        }
        const ecs::Entity target = punch.onto == none ? entity : tags.find(punch.onto);
        const app::FieldEntry& field = table->entries[punch.field];
        if (field.component == nullptr || field.component->read == nullptr ||
            field.component->write == nullptr || !world.is_alive(target)) {
            punch.added = 0.0F;
            return;
        }
        const std::optional<app::Scalar> now = field.component->read(world, target, field.field);
        if (!now) {
            punch.added = 0.0F;
            return;
        }
        const double moved = app::scalar_as<double>(*now) + static_cast<double>(adds - punch.added);
        static_cast<void>(field.component->write(world, target, field.field, app::Scalar{moved}));
        punch.added = adds;
    });
}

} // namespace ge::mod::tween2d
