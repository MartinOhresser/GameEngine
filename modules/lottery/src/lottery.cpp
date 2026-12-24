#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/core/random.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/lottery/lottery.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <utility>
#include <vector>

namespace ge::mod::lottery {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

const app::FieldEntry* field_of(const app::FieldTable* table, std::uint32_t index) {
    if (table == nullptr || index >= table->entries.size()) {
        return nullptr;
    }
    const app::FieldEntry& entry = table->entries[index];
    return entry.component == nullptr ? nullptr : &entry;
}

std::optional<float> number(const ecs::World& world, ecs::Entity entity,
                            const app::FieldEntry* field) {
    if (field == nullptr || field->component->read == nullptr || !world.is_alive(entity)) {
        return std::nullopt;
    }
    const auto value = field->component->read(world, entity, field->field);
    return value ? std::optional(app::scalar_as<float>(*value)) : std::nullopt;
}

/// Adds `amount` to a number of `entity`, if it has it.
void add(ecs::World& world, ecs::Entity entity, const app::FieldEntry* field, float amount) {
    const std::optional<float> now = number(world, entity, field);
    if (now && field->component->write != nullptr) {
        const double sum = static_cast<double>(*now) + static_cast<double>(amount);
        static_cast<void>(field->component->write(world, entity, field->field, app::Scalar{sum}));
    }
}

/// Whether `value` is between the bounds of the Need, which go round when min is above max.
bool within(const Need& need, float value) {
    return need.min <= need.max ? value >= need.min && value <= need.max
                                : value >= need.min || value <= need.max;
}

/// The conditions of one Lot, as they stand.
struct Judged {
    ecs::Entity lot;
    float factor = 1.0F; ///< All the Needs that must hold, multiplied.
    bool choice = false; ///< It has alternatives...
    float either = 0.0F; ///< ...and this is the best of them.
};

Judged& judged(std::vector<Judged>& list, ecs::Entity lot) {
    const auto found = std::ranges::find_if(list, [lot](const Judged& j) { return j.lot == lot; });
    return found != list.end() ? *found : list.emplace_back(Judged{lot});
}

/// The Lot an entity speaks of: its own, or the one of what it belongs to.
ecs::Entity lot_of(const ecs::World& world, ecs::Entity entity) {
    if (world.has<Lot>(entity)) {
        return entity;
    }
    const auto* owner = world.get<transform2d::Owner>(entity);
    const ecs::Entity lot =
        owner == nullptr ? ecs::Entity{} : ecs::Entity::from_link(owner->entity);
    return !lot.is_null() && world.is_alive(lot) ? lot : ecs::Entity{};
}

/// How every Need of the game weighs on its Lot now.
std::vector<Judged> judge(ecs::World& world) {
    const auto* table = world.resource<app::FieldTable>();
    const tag::Tagged tagged = tag::tagged(world);
    std::vector<Judged> list;
    world.each<const Need>([&](ecs::Entity entity, const Need& need) {
        const ecs::Entity lot = lot_of(world, entity);
        if (lot.is_null()) {
            return;
        }
        const ecs::Entity from = need.source == none ? lot : tagged.find(need.source);
        const std::optional<float> value = number(world, from, field_of(table, need.field));
        const float weight = value && within(need, *value) ? 1.0F : std::max(need.outside, 0.0F);
        Judged& now = judged(list, lot);
        if (need.either) {
            now.choice = true;
            now.either = std::max(now.either, weight);
        } else {
            now.factor *= weight;
        }
    });
    return list;
}

struct Candidate {
    ecs::Entity lot;
    float weight = 0.0F;
};

/// The Lots of `set` that may be drawn now, oldest first.
std::vector<Candidate> candidates(ecs::World& world, std::uint32_t set) {
    std::vector<Judged> needs = judge(world);
    std::vector<Candidate> list;
    world.each<const Lot>([&](ecs::Entity entity, const Lot& lot) {
        if (lot.set != set || lot.left == 0U || world.has<transform2d::Disabled>(entity)) {
            return;
        }
        const Judged& need = judged(needs, entity);
        const float weight = lot.weight * need.factor * (need.choice ? need.either : 1.0F);
        if (weight > 0.0F) {
            list.push_back({entity, weight});
        }
    });
    return list;
}

/// One of the list, as often as its weight against the others and `nothing`; the null entity
/// for nothing.
ecs::Entity pick(const std::vector<Candidate>& list, float nothing, Random& random) {
    float total = std::max(nothing, 0.0F);
    for (const Candidate& item : list) {
        total += item.weight;
    }
    float at = random.unit_float() * total;
    for (const Candidate& item : list) {
        if (at < item.weight) {
            return item.lot;
        }
        at -= item.weight;
    }
    // Past the last by a rounding, or nothing's own share.
    return nothing > 0.0F || list.empty() ? ecs::Entity{} : list.back().lot;
}

/// The actions of the game.
struct Output {
    app::Actions* actions = nullptr;
    const app::ActionNames* names = nullptr;

    [[nodiscard]] bool pressed(std::uint32_t action) const {
        return action < names->names.size() && actions->pressed(names->names[action]);
    }

    void raise(std::uint32_t action) const {
        if (action < names->names.size()) {
            actions->raise(names->names[action]);
        }
    }
};

/// Counts the Lot that was drawn as taken, and gives what it gives.
void take(ecs::World& world, Draw& ticket, const Output& out) {
    const ecs::Entity entity = ecs::Entity::from_link(ticket.drawn);
    auto* lot = world.is_alive(entity) ? world.get<Lot>(entity) : nullptr;
    ticket.held = false;
    if (lot == nullptr) {
        return;
    }
    ticket.taken += 1U;
    ticket.last = ticket.drawn;
    ticket.last_amount = ticket.amount;
    ticket.since = 0.0F;
    lot->taken += 1U;
    lot->left -= lot->left == none || lot->left == 0U ? 0U : 1U;
    lot->best = std::max(lot->best, ticket.amount);
    out.raise(lot->action);
    const auto* table = world.resource<app::FieldTable>();
    if (const app::FieldEntry* field = field_of(table, lot->field)) {
        add(world, tag::find(world, lot->source), field,
            lot->give != 0.0F ? lot->give : ticket.amount);
    }
}

/// How far between its bounds the number of a Lot is drawn: the best of 1 + luck tries.
float draw_share(const Lot& lot, float luck, Random& random) {
    const auto more = static_cast<std::uint32_t>(std::clamp(luck, 0.0F, 100.0F));
    float best = random.unit_float();
    for (std::uint32_t i = 0; i < more; i += 1U) {
        best = std::max(best, random.unit_float());
    }
    return math::pow(best, std::max(lot.skew, 0.01F));
}

void draw_one(ecs::World& world, Draw& ticket, const Output& out, Random& random) {
    const ecs::Entity entity = pick(candidates(world, ticket.set), ticket.nothing, random);
    ticket.draws += 1U;
    ticket.drawn = entity.to_link();
    ticket.held = !entity.is_null();
    ticket.amount = 0.0F;
    ticket.share = 0.0F;
    if (entity.is_null()) {
        out.raise(ticket.nothing_action);
        return;
    }
    const Lot& lot = *world.get<Lot>(entity);
    ticket.share = draw_share(lot, ticket.luck, random);
    ticket.amount = lot.low + ((lot.high - lot.low) * ticket.share);
    out.raise(ticket.drawn_action);
}

} // namespace

void draw(ecs::World& world) {
    const Output out{world.resource<app::Actions>(), world.resource<app::ActionNames>()};
    auto* random = world.resource<Random>();
    const auto* time = world.resource<app::Time>();
    const float step = time == nullptr ? 0.0F : time->fixed_delta;
    if (out.actions == nullptr || out.names == nullptr || random == nullptr) {
        return;
    }
    world.each<Draw>([&](ecs::Entity entity, Draw& ticket) {
        if (world.has<transform2d::Disabled>(entity)) {
            return;
        }
        ticket.since += step;
        if (ticket.held && out.pressed(ticket.take)) {
            take(world, ticket, out);
        }
        if (out.pressed(ticket.start)) {
            draw_one(world, ticket, out, *random);
        }
    });
}

namespace {

/// Whether what a Reveal shows is to be seen now.
bool revealed(const ecs::World& world, ecs::Entity entity, const Reveal& reveal,
              const tag::Tagged& tagged) {
    const ecs::Entity holder = tagged.find(reveal.draw);
    const auto* ticket = holder.is_null() ? nullptr : world.get<Draw>(holder);
    const ecs::Entity lot = lot_of(world, entity);
    if (ticket == nullptr || lot.is_null()) {
        return false;
    }
    if (reveal.drawn) {
        return ticket->held && ticket->drawn == lot.to_link();
    }
    return ticket->last == lot.to_link() &&
           (reveal.seconds <= 0.0F || ticket->since < reveal.seconds);
}

} // namespace

void reveal(ecs::World& world) {
    auto* commands = world.resource<ecs::Commands>();
    if (commands == nullptr) {
        return;
    }
    const tag::Tagged tagged = tag::tagged(world);
    world.each<const Reveal>([&](ecs::Entity entity, const Reveal& rule) {
        const bool shown = revealed(world, entity, rule, tagged);
        const bool hidden = world.has<transform2d::Hidden>(entity);
        if (shown && hidden) {
            commands->remove<transform2d::Hidden>(entity);
        } else if (!shown && !hidden) {
            commands->insert(entity, transform2d::Hidden{});
        }
    });
}

} // namespace ge::mod::lottery
