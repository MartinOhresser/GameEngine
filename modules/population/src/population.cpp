#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/spawn.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/clock/clock.gen.hpp"
#include "ge/mod/population/population.gen.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/reserve/stock.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <vector>

namespace ge::mod::population {

namespace {

constexpr std::uint32_t none = 4294967295U;

void press(ecs::World& world, std::uint32_t action) {
    auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    if (actions != nullptr && names != nullptr && action < names->names.size()) {
        actions->raise(names->names[action]);
    }
}

std::optional<float> number_of(const ecs::World& world, ecs::Entity entity, std::uint32_t field) {
    const auto* table = world.resource<app::FieldTable>();
    if (table == nullptr || field == none || field >= table->entries.size()) {
        return std::nullopt;
    }
    const app::FieldEntry& entry = table->entries[field];
    if (entry.component == nullptr || entry.component->read == nullptr) {
        return std::nullopt;
    }
    const auto value = entry.component->read(world, entity, entry.field);
    return value ? std::optional<float>(app::scalar_as<float>(*value)) : std::nullopt;
}

struct Wants {
    std::uint32_t tier = 1;
    std::uint32_t kind = 0;
    float per_day = 0.0F;
    bool roof = false;
};

/// The needs that count, and their tiers from the first up.
struct Pyramid {
    std::vector<Wants> needs;
    std::vector<std::uint32_t> tiers;
};

Pyramid pyramid_of(ecs::World& world) {
    Pyramid pyramid;
    world.each<const Need>([&](ecs::Entity entity, const Need& need) {
        if (world.has<transform2d::Disabled>(entity)) {
            return;
        }
        pyramid.needs.push_back({need.tier, need.kind, need.per_day, need.roof});
        if (std::ranges::find(pyramid.tiers, need.tier) == pyramid.tiers.end()) {
            pyramid.tiers.push_back(need.tier);
        }
    });
    std::ranges::sort(pyramid.tiers);
    return pyramid;
}

/// The settings of the oldest Census (its defaults without one).
Census settings_of(ecs::World& world) {
    std::optional<Census> found;
    world.each<const Census>([&](ecs::Entity, const Census& census) {
        if (!found) {
            found = census;
        }
    });
    return found.value_or(Census{});
}

/// How happy needs met make someone, and the highest tier at least half met.
struct Feeling {
    float target = 1.0F;
    std::uint32_t level = 0;
};

/// Takes what count people need for days from the stocks that serve entity; roof is how far
/// their roof is met (0 to 1).
Feeling feed(ecs::World& world, ecs::Entity entity, const Pyramid& pyramid, float days, float count,
             float roof) {
    Feeling feeling;
    if (pyramid.tiers.empty()) {
        return feeling;
    }
    float sum = 0.0F;
    bool gate = true;
    for (std::size_t index = 0; index < pyramid.tiers.size(); index += 1) {
        const std::uint32_t tier = pyramid.tiers[index];
        float met = 0.0F;
        float needs = 0.0F;
        for (const Wants& want : pyramid.needs) {
            if (want.tier != tier) {
                continue;
            }
            needs += 1.0F;
            if (want.roof) {
                met += roof;
                continue;
            }
            const float asked = want.per_day * days * count;
            const float got = reserve::drain(world, want.kind, asked, entity);
            met += asked > 0.0F ? got / asked : 1.0F;
        }
        const float share = needs > 0.0F ? met / needs : 1.0F;
        if (gate) {
            sum += share;
        }
        gate = gate && share >= 0.5F;
        if (gate) {
            feeling.level = static_cast<std::uint32_t>(index) + 1U;
        }
    }
    feeling.target = sum / static_cast<float>(pyramid.tiers.size());
    return feeling;
}

float moved(float happiness, float target, float mood, float days) {
    return happiness + (target - happiness) * std::clamp(mood * days, 0.0F, 1.0F);
}

struct Lodging {
    ecs::Entity entity;
    Home* home = nullptr;
    float x = 0.0F;
    float y = 0.0F;
};

std::vector<Lodging> homes_of(ecs::World& world) {
    std::vector<Lodging> homes;
    world.each<Home>([&](ecs::Entity entity, Home& home) {
        home.residents = 0U;
        const auto* at = world.get<transform2d::Position>(entity);
        homes.push_back(
            {entity, &home, at != nullptr ? at->x : 0.0F, at != nullptr ? at->y : 0.0F});
    });
    return homes;
}

Lodging* lodging_by_link(std::vector<Lodging>& homes, std::uint64_t link) {
    for (Lodging& lodging : homes) {
        if (lodging.entity.to_link() == link) {
            return &lodging;
        }
    }
    return nullptr;
}

/// Gives every person a home: keeps the one it has, else the nearest with room.
void house(ecs::World& world, std::vector<Lodging>& homes) {
    std::vector<ecs::Entity> homeless;
    world.each<Person>([&](ecs::Entity entity, Person& person) {
        Lodging* lodging = lodging_by_link(homes, person.home);
        if (lodging != nullptr) {
            lodging->home->residents += 1U;
        } else {
            person.home = 0U;
            homeless.push_back(entity);
        }
    });
    for (const ecs::Entity entity : homeless) {
        const auto* at = world.get<transform2d::Position>(entity);
        Lodging* best = nullptr;
        float best_distance = 0.0F;
        for (Lodging& lodging : homes) {
            if (lodging.home->residents >= lodging.home->capacity ||
                world.has<transform2d::Disabled>(lodging.entity)) {
                continue;
            }
            const float far =
                at != nullptr ? math::hypot(at->x - lodging.x, at->y - lodging.y) : 0.0F;
            if (best == nullptr || far < best_distance) {
                best = &lodging;
                best_distance = far;
            }
        }
        if (best != nullptr) {
            best->home->residents += 1U;
            world.get<Person>(entity)->home = best->entity.to_link();
        }
    }
}

/// What the census counts during one pass.
struct Tally {
    float people = 0.0F;
    float happy = 0.0F;
    std::uint32_t persons = 0;
    std::uint32_t homeless = 0;
    std::uint32_t left = 0;
};

void live_persons(ecs::World& world, const Pyramid& pyramid, const Census& census, float days,
                  Tally& tally) {
    std::vector<ecs::Entity> persons;
    world.each<Person>([&](ecs::Entity entity, Person&) { persons.push_back(entity); });
    for (const ecs::Entity entity : persons) {
        const bool roof = world.get<Person>(entity)->home != 0U;
        const Feeling feeling = feed(world, entity, pyramid, days, 1.0F, roof ? 1.0F : 0.0F);
        Person& person = *world.get<Person>(entity);
        person.happiness = moved(person.happiness, feeling.target, census.mood, days);
        person.level = feeling.level;
        person.sad_days = person.happiness < census.leave_below ? person.sad_days + days : 0.0F;
        if (person.sad_days >= census.patience) {
            world.resource<ecs::Commands>()->despawn(entity);
            tally.left += 1U;
            press(world, census.left_action);
            continue;
        }
        tally.people += 1.0F;
        tally.happy += person.happiness;
        tally.persons += 1U;
        tally.homeless += roof ? 0U : 1U;
    }
}

void live_blocks(ecs::World& world, const Pyramid& pyramid, const Census& census, float days,
                 Tally& tally) {
    std::vector<ecs::Entity> blocks;
    world.each<Block>([&](ecs::Entity entity, Block&) { blocks.push_back(entity); });
    for (const ecs::Entity entity : blocks) {
        const Block before = *world.get<Block>(entity);
        const float roof =
            before.count > 0.0F ? std::min(before.capacity / before.count, 1.0F) : 1.0F;
        const Feeling feeling = feed(world, entity, pyramid, days, before.count, roof);
        Block& block = *world.get<Block>(entity);
        block.happiness = moved(block.happiness, feeling.target, census.mood, days);
        block.level = feeling.level;
        if (block.happiness < census.leave_below) {
            block.count -= block.count * std::clamp(block.leave_per_day * days, 0.0F, 1.0F);
        }
        block.workforce = block.count * block.share;
        tally.people += block.count;
        tally.happy += block.happiness * block.count;
    }
}

/// One more person in the first Block with room; false when none has.
bool join_block(ecs::World& world) {
    Block* room = nullptr;
    world.each<Block>([&room](ecs::Entity, Block& block) {
        if (room == nullptr && block.count + 1.0F <= block.capacity) {
            room = &block;
        }
    });
    if (room == nullptr) {
        return false;
    }
    room->count += 1.0F;
    return true;
}

/// Lets the next one of a gate in, as a person of its own while it may be one; false when
/// there is room nowhere.
bool welcome(ecs::World& world, const Arrivals& gate, const transform2d::Position* at,
             std::uint32_t& free_homes, Tally& tally) {
    if (tally.persons >= gate.most_people || (gate.needs_room && free_homes == 0U)) {
        return join_block(world);
    }
    if (auto* spawns = world.resource<app::SpawnRequests>(); spawns != nullptr) {
        spawns->spawn(gate.prefab, at != nullptr ? at->x : 0.0F, at != nullptr ? at->y : 0.0F);
    }
    free_homes -= free_homes > 0U ? 1U : 0U;
    tally.persons += 1U;
    return true;
}

void arrive(ecs::World& world, const std::vector<Lodging>& homes, float days, Tally& tally) {
    std::uint32_t free_homes = 0;
    for (const Lodging& lodging : homes) {
        if (!world.has<transform2d::Disabled>(lodging.entity)) {
            free_homes +=
                lodging.home->capacity - std::min(lodging.home->residents, lodging.home->capacity);
        }
    }
    const float mean = tally.people > 0.0F ? tally.happy / tally.people : 0.0F;
    std::vector<ecs::Entity> gates;
    world.each<Arrivals>([&](ecs::Entity entity, Arrivals&) { gates.push_back(entity); });
    for (const ecs::Entity entity : gates) {
        const float extra =
            number_of(world, entity, world.get<Arrivals>(entity)->field).value_or(0.0F);
        Arrivals& gate = *world.get<Arrivals>(entity);
        const auto* at = world.get<transform2d::Position>(entity);
        const float per_day = gate.rate + gate.per_happiness * mean + gate.per_unit * extra;
        gate.progress += std::max(per_day, 0.0F) * days;
        while (gate.progress >= 1.0F && tally.people < static_cast<float>(gate.most)) {
            if (!welcome(world, gate, at, free_homes, tally)) {
                break;
            }
            gate.progress -= 1.0F;
            gate.arrived += 1U;
            tally.people += 1.0F;
            press(world, gate.action);
        }
        gate.progress = std::min(gate.progress, 1.0F);
    }
}

} // namespace

void live(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    const auto* params = world.resource<Params>();
    const std::uint32_t every = params != nullptr ? std::max(params->every, 1U) : 60U;
    const std::uint64_t tick = time != nullptr ? time->tick : 0U;
    if (tick % every != 0U) {
        return;
    }
    float day_seconds = 1200.0F;
    bool clocked = false;
    world.each<const clock::Clock>([&](ecs::Entity, const clock::Clock& clock) {
        if (!clocked) {
            clocked = true;
            day_seconds = std::max(clock.day_seconds, 0.001F);
        }
    });
    const float tick_seconds = time != nullptr ? time->fixed_delta : 1.0F / 60.0F;
    const float days = static_cast<float>(every) * tick_seconds / day_seconds;
    const Census census = settings_of(world);
    const Pyramid pyramid = pyramid_of(world);
    std::vector<Lodging> homes = homes_of(world);
    house(world, homes);
    Tally tally;
    live_persons(world, pyramid, census, days, tally);
    live_blocks(world, pyramid, census, days, tally);
    arrive(world, homes, days, tally);
    bool first = true;
    world.each<Census>([&](ecs::Entity, Census& counted) {
        if (!first) {
            return;
        }
        first = false;
        counted.people = tally.people;
        counted.persons = tally.persons;
        counted.homeless = tally.homeless;
        counted.happiness = tally.people > 0.0F ? tally.happy / tally.people : 0.0F;
        counted.left += tally.left;
    });
}

} // namespace ge::mod::population
