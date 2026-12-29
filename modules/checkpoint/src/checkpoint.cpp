#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/hash.hpp"
#include "ge/core/state.hpp"
#include "ge/mod/checkpoint/checkpoint.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <map>
#include <optional>
#include <string_view>
#include <tuple>
#include <utility>
#include <vector>

namespace ge::mod::checkpoint {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

/// What was kept: for each Saved entity, the number of each of its fields (by its index in the
/// field table).
struct Kept {
    static constexpr std::string_view saved_as = "checkpoint.Kept";

    void save(StateWriter& writer) const {
        writer.number(entities.size());
        for (const auto& [link, numbers] : entities) {
            writer.number(link);
            writer.number(numbers.size());
            for (const auto& [field, value] : numbers) {
                writer.ref("field", field);
                writer.real(value);
            }
        }
    }

    void load(StateReader& reader) {
        entities.clear();
        const std::size_t count = reader.count(2U);
        for (std::size_t i = 0; i < count && reader.ok(); i += 1U) {
            auto& numbers = entities[reader.number()];
            const std::size_t size = reader.count(9U);
            for (std::size_t n = 0; n < size && reader.ok(); n += 1U) {
                const std::optional<std::uint32_t> field = reader.ref("field");
                const double value = reader.real_double();
                if (field.has_value()) {
                    numbers.emplace_back(*field, value);
                }
            }
        }
    }

    std::map<std::uint64_t, std::vector<std::pair<std::uint32_t, double>>> entities;

    void hash(Hasher& hasher) const {
        for (const auto& [link, numbers] : entities) {
            hasher.add(link);
            for (const auto& [field, value] : numbers) {
                hasher.add(field);
                hasher.add(value);
            }
        }
    }
};

Kept& kept_of(ecs::World& world) {
    if (auto* kept = world.resource<Kept>(); kept != nullptr) {
        return *kept;
    }
    return world.emplace_resource<Kept>();
}

bool pressed(const ecs::World& world, std::uint32_t action) {
    const auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    return action != none && actions != nullptr && names != nullptr &&
           action < names->names.size() && actions->pressed(names->names[action]);
}

std::optional<double> number(const ecs::World& world, ecs::Entity entity,
                             const app::FieldEntry& entry) {
    if (entry.component == nullptr || entry.component->read == nullptr) {
        return std::nullopt;
    }
    const auto value = entry.component->read(world, entity, entry.field);
    return value ? std::optional<double>(app::scalar_as<double>(*value)) : std::nullopt;
}

void save(ecs::World& world, const app::FieldTable& table, Kept& kept) {
    kept.entities.clear();
    world.each<const Saved>([&](ecs::Entity entity, const Saved&) {
        auto& numbers = kept.entities[entity.to_link()];
        for (std::uint32_t index = 0; index < table.entries.size(); index += 1) {
            if (const auto value = number(world, entity, table.entries[index])) {
                numbers.emplace_back(index, *value);
            }
        }
    });
}

void load(ecs::World& world, const app::FieldTable& table, const Kept& kept) {
    for (const auto& [link, numbers] : kept.entities) {
        const ecs::Entity entity = ecs::Entity::from_link(link);
        if (!world.is_alive(entity)) {
            continue;
        }
        for (const auto& [index, value] : numbers) {
            if (index >= table.entries.size()) {
                continue;
            }
            const app::FieldEntry& entry = table.entries[index];
            if (entry.component != nullptr && entry.component->write != nullptr) {
                static_cast<void>(
                    entry.component->write(world, entity, entry.field, app::Scalar{value}));
            }
        }
    }
}

/// The watched number now, or nothing.
std::optional<double> watched(ecs::World& world, const Checkpoint& checkpoint,
                              const app::FieldTable& table) {
    if (checkpoint.watch >= table.entries.size()) {
        return std::nullopt;
    }
    const ecs::Entity source = tag::find(world, checkpoint.source);
    if (source.is_null()) {
        return std::nullopt;
    }
    return number(world, source, table.entries[checkpoint.watch]);
}

/// The best Spot of a group, as `choose` left it; null when none of the group is open.
ecs::Entity best_spot(ecs::World& world, std::uint32_t group) {
    ecs::Entity best;
    world.each<const Spot>([&](ecs::Entity entity, const Spot& spot) {
        if (spot.best && spot.group == group) {
            best = entity;
        }
    });
    return best;
}

/// An open Spot, with what ranks it.
struct Open {
    std::uint32_t group = 0;
    std::int32_t rank = 0;
    std::uint64_t since = 0;
    std::uint64_t link = 0;
    Spot* spot = nullptr;
    bool was = false; // the best on the last tick
};

/// By group, then the best of each first.
bool before(const Open& a, const Open& b) {
    return std::tie(a.group, b.rank, a.since, a.link) < std::tie(b.group, a.rank, b.since, b.link);
}

void raise(ecs::World& world, std::uint32_t action) {
    auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    if (actions != nullptr && names != nullptr && action < names->names.size()) {
        actions->raise(names->names[action]);
    }
}

/// Copies the numbers the Return names from the Spot to the one brought back.
void bring(ecs::World& world, const app::FieldTable& table, const Return& back, ecs::Entity from,
           ecs::Entity to) {
    for (const std::uint32_t field : std::array{back.x, back.y, back.z}) {
        if (field >= table.entries.size()) {
            continue;
        }
        const app::FieldEntry& entry = table.entries[field];
        const std::optional<double> value = number(world, from, entry);
        if (value && entry.component->write != nullptr) {
            static_cast<void>(entry.component->write(world, to, entry.field, app::Scalar{*value}));
        }
    }
}

} // namespace

void choose(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    const std::uint64_t now = (time == nullptr ? 0U : time->tick) + 1U; // 0 says closed
    std::vector<Open> open;
    std::vector<std::uint32_t> changed; // the actions of those that are the best no more, or now
    world.each<Spot>([&](ecs::Entity entity, Spot& spot) {
        const bool was = spot.best;
        spot.best = false;
        if (world.has<transform2d::Disabled>(entity)) {
            spot.since = 0U;
            if (was) {
                changed.push_back(spot.action);
            }
            return;
        }
        if (spot.since == 0U) {
            spot.since = now;
        }
        open.push_back({spot.group, spot.rank, spot.since, entity.to_link(), &spot, was});
    });
    std::ranges::sort(open, before);
    for (std::size_t i = 0; i < open.size(); i += 1U) {
        open[i].spot->best = i == 0U || open[i].group != open[i - 1U].group;
        if (open[i].spot->best != open[i].was) {
            changed.push_back(open[i].spot->action);
        }
    }
    for (const std::uint32_t action : changed) {
        raise(world, action);
    }
}

void send(ecs::World& world) {
    const auto* table = world.resource<app::FieldTable>();
    auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    if (table == nullptr || actions == nullptr || names == nullptr) {
        return;
    }
    // (Writing a field may move an entity to another archetype: the Returns are listed first.)
    std::vector<ecs::Entity> returns;
    world.each<const Return>([&](ecs::Entity entity, const Return& back) {
        if (pressed(world, back.action) && !world.has<transform2d::Disabled>(entity)) {
            returns.push_back(entity);
        }
    });
    for (const ecs::Entity entity : returns) {
        Return& back = *world.get<Return>(entity);
        const ecs::Entity spot = best_spot(world, back.group);
        const ecs::Entity who = back.source == none ? entity : tag::find(world, back.source);
        if (spot.is_null() || who.is_null()) {
            continue;
        }
        back.rank = world.get<Spot>(spot)->rank;
        const std::uint32_t done = back.done_action;
        bring(world, *table, back, spot, who);
        if (done < names->names.size()) {
            actions->raise(names->names[done]);
        }
    }
}

void keep_state(app::App& app) {
    app.keep_state<Kept>();
}

void keep(ecs::World& world) {
    const auto* table = world.resource<app::FieldTable>();
    if (table == nullptr) {
        return;
    }
    Checkpoint* checkpoint = nullptr;
    world.each<Checkpoint>([&checkpoint](ecs::Entity, Checkpoint& found) {
        if (checkpoint == nullptr) {
            checkpoint = &found;
        }
    });
    if (checkpoint == nullptr) {
        return;
    }
    Kept& kept = kept_of(world);
    const std::optional<double> now = watched(world, *checkpoint, *table);
    const bool first = checkpoint->at_start && checkpoint->saves == 0U;
    const bool moved = now.has_value() && *now != checkpoint->seen;
    if (first || moved || pressed(world, checkpoint->save)) {
        save(world, *table, kept);
        checkpoint->saves += 1U;
        checkpoint->seen = now.value_or(checkpoint->seen);
    }
    if (pressed(world, checkpoint->load)) {
        load(world, *table, kept);
        checkpoint->loads += 1U;
    }
}

} // namespace ge::mod::checkpoint
