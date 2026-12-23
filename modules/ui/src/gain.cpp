// What a number just gained, shown for a moment (Gain).

#include "ge/app/fields.hpp"
#include "ge/app/time.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/ui/ui.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <optional>

namespace ge::mod::ui {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

/// The number a Gain watches; nothing while it is missing.
std::optional<double> number_of(ecs::World& world, const app::FieldTable& table,
                                const tag::Tagged& tags, ecs::Entity self, const Gain& gain) {
    const ecs::Entity from = gain.source == none ? self : tags.find(gain.source);
    if (gain.field >= table.entries.size() || !world.is_alive(from)) {
        return std::nullopt;
    }
    const app::FieldEntry& entry = table.entries[gain.field];
    if (entry.component == nullptr || entry.component->read == nullptr) {
        return std::nullopt;
    }
    const auto value = entry.component->read(world, from, entry.field);
    return value ? std::optional(app::scalar_as<double>(*value)) : std::nullopt;
}

/// Takes in what the number is now.
void watch(Gain& gain, double now) {
    const double change = gain.seen ? now - gain.last : 0.0;
    gain.seen = true;
    gain.last = now;
    if (change > 0.0 || (change < 0.0 && gain.losses)) {
        gain.amount = gain.clock > 0.0F ? gain.amount + change : change;
        gain.clock = gain.hold + gain.fade;
    }
}

/// How well it is seen, 0 to 255.
std::uint32_t alpha_of(const Gain& gain) {
    if (gain.clock <= 0.0F || gain.amount == 0.0) {
        return 0U;
    }
    const float share = gain.fade > 0.0F ? std::min(gain.clock / gain.fade, 1.0F) : 1.0F;
    return static_cast<std::uint32_t>(
        std::lround(share * static_cast<float>(std::min<std::uint32_t>(gain.alpha, 255U))));
}

} // namespace

void gain(ecs::World& world) {
    const auto* table = world.resource<app::FieldTable>();
    const auto* time = world.resource<app::Time>();
    if (table == nullptr || time == nullptr) {
        return;
    }
    const tag::Tagged tags(world);
    world.each<Gain>([&](ecs::Entity entity, Gain& gain) {
        gain.clock = std::max(gain.clock - time->fixed_delta, 0.0F);
        if (const std::optional<double> now = number_of(world, *table, tags, entity, gain); now) {
            watch(gain, *now);
        }
        const std::uint32_t alpha = alpha_of(gain);
        // (A Frame is as clear as the text it is around.)
        auto* frame = world.get<Frame>(entity);
        if (auto* text = world.get<text2d::Text>(entity); text != nullptr) {
            text->alpha = alpha;
            text->value = gain.amount;
        } else if (frame != nullptr) {
            frame->alpha = alpha;
        }
        if (auto* sprite = world.get<sprite2d::Sprite>(entity); sprite != nullptr) {
            sprite->alpha = alpha;
        }
    });
}

} // namespace ge::mod::ui
