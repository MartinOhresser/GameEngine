#include "ge/app/fields.hpp"
#include "ge/app/spawn.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/scatter2d/scatter2d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::mod::scatter2d {

namespace {

constexpr std::uint32_t none = 4294967295U;
/// The most squares a Scatter lays in a tick (a jump far away is laid over a few ticks).
constexpr int most_a_tick = 64;

std::uint64_t mixed(std::uint64_t value) {
    value += 0x9E3779B97F4A7C15ULL;
    value = (value ^ (value >> 30U)) * 0xBF58476D1CE4E5B9ULL;
    value = (value ^ (value >> 27U)) * 0x94D049BB133111EBULL;
    return value ^ (value >> 31U);
}

/// The numbers of one square, from 0 to 1, drawn one after the other.
struct Dice {
    std::uint64_t state = 0;

    float next() {
        state = mixed(state);
        return static_cast<float>(state >> 40U) / static_cast<float>(1ULL << 24U);
    }
};

/// A thing already there: where, and the room it keeps.
struct Taken {
    float x = 0.0F;
    float y = 0.0F;
    float room = 0.0F;
};

struct Option {
    const Choice* choice = nullptr;
};

/// The index of a field of the FieldTable by its name, or none.
std::uint32_t field_index(const ecs::World& world, std::string_view name) {
    const auto* table = world.resource<app::FieldTable>();
    if (table == nullptr) {
        return none;
    }
    for (std::size_t i = 0; i < table->entries.size(); ++i) {
        if (table->entries[i].name == name) {
            return static_cast<std::uint32_t>(i);
        }
    }
    return none;
}

/// What a Scatter needs to lay a square.
struct Sower {
    Scatter* scatter = nullptr;
    ecs::Entity entity;
    std::uint32_t tag = 0;
    float home_x = 0.0F;
    float home_y = 0.0F;
    std::vector<Option> options;
    float total = 0.0F;
};

/// How far a square's middle, or a thing, is from where the Scatter lays around: across only for
/// a strip of rows.
float apart(const Scatter& scatter, float dx, float dy) {
    return scatter.rows > 0U ? std::abs(dx) : math::hypot(dx, dy);
}

/// The first row of squares a Scatter with rows lays.
std::int64_t first_row_of(const Scatter& scatter) {
    return static_cast<std::int64_t>(std::floor(scatter.top / scatter.cell));
}

bool fits(const std::vector<Taken>& taken, const Sower& sower, float x, float y, float room) {
    if (math::hypot(x - sower.home_x, y - sower.home_y) < sower.scatter->clear + room) {
        return false;
    }
    return std::none_of(taken.begin(), taken.end(), [&](const Taken& other) {
        return math::hypot(x - other.x, y - other.y) < room + other.room;
    });
}

const Choice* pick(const Sower& sower, float roll) {
    float left = roll * sower.total;
    for (const Option& option : sower.options) {
        left -= std::max(option.choice->weight, 0.0F);
        if (left <= 0.0F) {
            return option.choice;
        }
    }
    return sower.options.empty() ? nullptr : sower.options.back().choice;
}

struct Fields {
    std::uint32_t scatter = none;
    std::uint32_t x = none;
    std::uint32_t y = none;
    std::uint32_t room = none;
};

/// Lays one square: maybe one thing in it (asked for), and the Square that says it is laid.
void lay_square(ecs::World& world, Sower& sower, std::int64_t column, std::int64_t row,
                std::vector<Taken>& taken, const Fields& fields) {
    Scatter& scatter = *sower.scatter;
    // A stable world draws a square's numbers from its place only: laid again, the same.
    const std::uint64_t round = scatter.stable ? 0U : mixed(scatter.laid);
    Dice dice{mixed(mixed(static_cast<std::uint64_t>(scatter.seed) ^ round) ^
                    mixed(static_cast<std::uint64_t>(column) * 0x100000001B3ULL ^
                          static_cast<std::uint64_t>(row)))};
    scatter.laid += 1U;
    const ecs::Entity square = world.spawn();
    static_cast<void>(world.insert(square, Square{sower.tag, column, row, 0.0F}));
    auto* requests = world.resource<app::SpawnRequests>();
    if (requests == nullptr || dice.next() >= scatter.chance) {
        return;
    }
    const Choice* choice = pick(sower, dice.next());
    if (choice == nullptr) {
        return;
    }
    float x = static_cast<float>(column) * scatter.cell;
    float y = static_cast<float>(row) * scatter.cell;
    if (!scatter.exact) {
        const float span = std::max(scatter.cell - (2.0F * choice->room), 0.0F);
        x += ((scatter.cell - span) / 2.0F) + (dice.next() * span);
        y += ((scatter.cell - span) / 2.0F) + (dice.next() * span);
        if (scatter.flat) {
            y = scatter.top;
        }
        if (!fits(taken, sower, x, y, choice->room)) {
            return;
        }
    }
    taken.push_back(Taken{x, y, choice->room});
    std::vector<std::pair<std::uint32_t, double>> set{
        {fields.scatter, static_cast<double>(sower.tag)},
        {fields.x, static_cast<double>(column)},
        {fields.y, static_cast<double>(row)},
        {fields.room, static_cast<double>(choice->room)}};
    if (choice->field != none) {
        double value =
            choice->low + (static_cast<double>(dice.next()) * (choice->high - choice->low));
        if (std::floor(choice->low) == choice->low && std::floor(choice->high) == choice->high) {
            value = std::floor(value);
        }
        set.emplace_back(choice->field, value);
    }
    if (choice->share != none) {
        set.emplace_back(choice->share, static_cast<double>(scatter.seed));
    }
    requests->spawn_with(choice->prefab, x, y, std::move(set));
}

/// Forgets the parts of the things forgotten (the entities they own), whether they follow them
/// or not (a part settled on the ground on its own).
void forget_parts(ecs::World& world, const std::vector<std::uint64_t>& gone) {
    if (gone.empty()) {
        return;
    }
    auto* commands = world.resource<ecs::Commands>();
    world.each<const transform2d::Owner>([&](ecs::Entity entity, const transform2d::Owner& owner) {
        if (std::find(gone.begin(), gone.end(), owner.entity) != gone.end()) {
            commands->despawn(entity);
        }
    });
}

/// Whether a thing is still in the square it was laid in (it did not wander off).
bool at_home(const Scatter& scatter, const Placed& placed, const transform2d::Position& at) {
    return std::floor(at.x / scatter.cell) == static_cast<float>(placed.x) &&
           (scatter.rows > 0U || std::floor(at.y / scatter.cell) == static_cast<float>(placed.y));
}

/// Forgets the squares of a Scatter far from its target, with the things in them.
void forget_far(ecs::World& world, const Sower& sower, float x, float y) {
    const Scatter& scatter = *sower.scatter;
    std::vector<std::pair<std::int64_t, std::int64_t>> gone;
    std::vector<std::pair<std::int64_t, std::int64_t>> kept;
    std::vector<std::uint64_t> things;
    auto* commands = world.resource<ecs::Commands>();
    world.each<const Square>([&](ecs::Entity entity, const Square& square) {
        const float middle_x = (static_cast<float>(square.x) + 0.5F) * scatter.cell;
        const float middle_y = (static_cast<float>(square.y) + 0.5F) * scatter.cell;
        if (square.scatter != sower.tag) {
            return;
        }
        if (apart(scatter, middle_x - x, middle_y - y) > scatter.forget) {
            gone.emplace_back(square.x, square.y);
            commands->despawn(entity);
        } else {
            kept.emplace_back(square.x, square.y);
        }
    });
    std::sort(gone.begin(), gone.end());
    std::sort(kept.begin(), kept.end());
    world.each<const Placed>([&](ecs::Entity entity, const Placed& placed) {
        if (placed.scatter != sower.tag) {
            return;
        }
        const auto* there = world.get<transform2d::Position>(entity);
        const auto square = std::make_pair(placed.x, placed.y);
        // A thing in its square lasts as long as the square does: gone before it, it would leave a
        // hole there until the square is forgotten too.
        const bool far = there != nullptr &&
                         apart(scatter, there->x - x, there->y - y) > scatter.forget &&
                         !(at_home(scatter, placed, *there) &&
                           std::binary_search(kept.begin(), kept.end(), square));
        if (far || std::binary_search(gone.begin(), gone.end(), square)) {
            commands->despawn(entity);
            things.push_back(entity.to_link());
        }
    });
    forget_parts(world, things);
}

/// Forgets the squares that have held nothing for `again` seconds: they are laid once more.
void clear_bare(ecs::World& world, const Sower& sower, float tick) {
    if (sower.scatter->again <= 0.0F) {
        return;
    }
    std::vector<std::pair<std::int64_t, std::int64_t>> held;
    world.each<const Placed>([&](ecs::Entity, const Placed& placed) {
        if (placed.scatter == sower.tag) {
            held.emplace_back(placed.x, placed.y);
        }
    });
    std::sort(held.begin(), held.end());
    auto* commands = world.resource<ecs::Commands>();
    world.each<Square>([&](ecs::Entity entity, Square& square) {
        if (square.scatter != sower.tag) {
            return;
        }
        const auto at = std::make_pair(square.x, square.y);
        square.bare = std::binary_search(held.begin(), held.end(), at) ? 0.0F : square.bare + tick;
        if (square.bare >= sower.scatter->again) {
            commands->despawn(entity);
        }
    });
}

/// Forgets everything a Scatter has laid (its seed changed), and what it asked for that is not
/// made yet.
void forget_all(ecs::World& world, std::uint32_t tag, std::uint32_t scatter_field) {
    if (auto* requests = world.resource<app::SpawnRequests>(); requests != nullptr) {
        std::erase_if(requests->queue, [&](const app::SpawnRequest& request) {
            return std::ranges::any_of(request.fields, [&](const auto& field) {
                return field.first == scatter_field && field.second == static_cast<double>(tag);
            });
        });
    }
    auto* commands = world.resource<ecs::Commands>();
    world.each<const Square>([&](ecs::Entity entity, const Square& square) {
        if (square.scatter == tag) {
            commands->despawn(entity);
        }
    });
    std::vector<std::uint64_t> things;
    world.each<const Placed>([&](ecs::Entity entity, const Placed& placed) {
        if (placed.scatter == tag) {
            commands->despawn(entity);
            things.push_back(entity.to_link());
        }
    });
    forget_parts(world, things);
}

/// Whether a Scatter has laid squares that are still there.
bool has_squares(ecs::World& world, std::uint32_t tag) {
    bool found = false;
    world.each<const Square>(
        [&](ecs::Entity, const Square& square) { found = found || square.scatter == tag; });
    return found;
}

/// When a Scatter with at_target has no square, it moves to its target: its clear zone is
/// where the traveller starts.
void start_at(ecs::World& world, Sower& sower, float x, float y) {
    sower.home_x = x;
    sower.home_y = y;
    if (auto* home = world.get<transform2d::Position>(sower.entity); home != nullptr) {
        home->x = x;
        home->y = y;
    }
}

/// Lays the squares around (x, y) that are not laid yet, nearest first, a few a tick.
void lay_near(ecs::World& world, Sower& sower, float x, float y, const Fields& fields) {
    const Scatter& scatter = *sower.scatter;
    const auto first_column =
        static_cast<std::int64_t>(std::floor((x - scatter.reach) / scatter.cell));
    const auto last_column =
        static_cast<std::int64_t>(std::floor((x + scatter.reach) / scatter.cell));
    auto first_row = static_cast<std::int64_t>(std::floor((y - scatter.reach) / scatter.cell));
    auto last_row = static_cast<std::int64_t>(std::floor((y + scatter.reach) / scatter.cell));
    if (scatter.rows > 0U) {
        first_row = first_row_of(scatter);
        last_row = first_row + static_cast<std::int64_t>(scatter.rows) - 1;
    }
    std::vector<std::pair<std::int64_t, std::int64_t>> laid;
    world.each<const Square>([&](ecs::Entity, const Square& square) {
        if (square.scatter == sower.tag) {
            laid.emplace_back(square.x, square.y);
        }
    });
    std::sort(laid.begin(), laid.end());
    std::vector<std::pair<float, std::pair<std::int64_t, std::int64_t>>> wanted;
    for (std::int64_t row = first_row; row <= last_row; row += 1) {
        for (std::int64_t column = first_column; column <= last_column; column += 1) {
            const float far =
                apart(scatter, ((static_cast<float>(column) + 0.5F) * scatter.cell) - x,
                      ((static_cast<float>(row) + 0.5F) * scatter.cell) - y);
            const auto at = std::make_pair(column, row);
            if (far <= scatter.reach && !std::binary_search(laid.begin(), laid.end(), at)) {
                wanted.emplace_back(far, at);
            }
        }
    }
    if (wanted.empty()) {
        return;
    }
    std::sort(wanted.begin(), wanted.end());
    std::vector<Taken> taken;
    world.each<const Placed, const transform2d::Position>(
        [&](ecs::Entity, const Placed& placed, const transform2d::Position& at) {
            taken.push_back(Taken{at.x, at.y, placed.room});
        });
    // Asked for but not made yet: what the requests of this tick will make.
    if (const auto* requests = world.resource<app::SpawnRequests>(); requests != nullptr) {
        for (const auto& request : requests->queue) {
            for (const auto& [field, value] : request.fields) {
                if (field == fields.room) {
                    taken.push_back(Taken{request.x, request.y, static_cast<float>(value)});
                }
            }
        }
    }
    const auto count = std::min(wanted.size(), static_cast<std::size_t>(most_a_tick));
    for (std::size_t i = 0; i < count; ++i) {
        lay_square(world, sower, wanted[i].second.first, wanted[i].second.second, taken, fields);
    }
}

} // namespace

void lay(ecs::World& world) {
    const Fields fields{
        field_index(world, "scatter2d.Placed.scatter"), field_index(world, "scatter2d.Placed.x"),
        field_index(world, "scatter2d.Placed.y"), field_index(world, "scatter2d.Placed.room")};
    const tag::Tagged tagged(world);
    std::vector<Sower> sowers;
    world.each<Scatter, const tag::Tag>(
        [&](ecs::Entity entity, Scatter& scatter, const tag::Tag& own) {
            if (scatter.cell <= 0.0F || world.has<transform2d::Disabled>(entity)) {
                return;
            }
            const auto* home = world.get<transform2d::Position>(entity);
            sowers.push_back(Sower{&scatter,
                                   entity,
                                   own.tag,
                                   home != nullptr ? home->x : 0.0F,
                                   home != nullptr ? home->y : 0.0F,
                                   {},
                                   0.0F});
        });
    world.each<const Choice>([&](ecs::Entity, const Choice& choice) {
        for (Sower& sower : sowers) {
            if (sower.tag == choice.scatter) {
                sower.options.push_back(Option{&choice});
                sower.total += std::max(choice.weight, 0.0F);
            }
        }
    });
    for (Sower& sower : sowers) {
        const ecs::Entity target = tagged.find(sower.scatter->target);
        const auto* at = target.is_null() ? nullptr : world.get<transform2d::Position>(target);
        if (at == nullptr || sower.total <= 0.0F) {
            continue;
        }
        // On a plane at a distance, around where that plane is seen.
        const float x = at->x * sower.scatter->parallax;
        const float y = at->y * sower.scatter->parallax;
        const bool laid = has_squares(world, sower.tag);
        if (laid && sower.scatter->sown != sower.scatter->seed) {
            // Another seed: another world, laid again from the next tick.
            forget_all(world, sower.tag, fields.scatter);
            sower.scatter->sown = sower.scatter->seed;
            continue;
        }
        sower.scatter->sown = sower.scatter->seed;
        if (sower.scatter->at_target && !laid) {
            start_at(world, sower, x, y);
        }
        forget_far(world, sower, x, y);
        clear_bare(world, sower, world.resource<app::Time>()->fixed_delta);
        lay_near(world, sower, x, y, fields);
    }
}

} // namespace ge::mod::scatter2d
