// Tracks: numbers played along keys, for cut scenes.

#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/tween2d/tween2d.gen.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <vector>

namespace ge::mod::tween2d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;
constexpr std::uint32_t most_keys = 6U;
/// How many Tracks a line of more may hold (a loop of them stops there too).
constexpr std::uint32_t most_tracks = 64U;

struct Key {
    std::uint32_t tick = 0;
    float value = 0.0F;
};

/// The keys a Track holds itself (keys of them, 1 to 6).
void add_keys(const Track& track, std::vector<Key>& keys) {
    const std::array<Key, most_keys> own{Key{track.t0, track.v0}, Key{track.t1, track.v1},
                                         Key{track.t2, track.v2}, Key{track.t3, track.v3},
                                         Key{track.t4, track.v4}, Key{track.t5, track.v5}};
    const std::uint32_t count = std::clamp(track.keys, 1U, most_keys);
    keys.insert(keys.end(), own.begin(), own.begin() + count);
}

/// Every key of a track: its own, then those of the Tracks its more names, one after the other.
std::vector<Key> keys_of(const ecs::World& world, const tag::Tagged& tags, const Track& track) {
    std::vector<Key> keys;
    const Track* at = &track;
    for (std::uint32_t count = 0; at != nullptr && count < most_tracks; count += 1) {
        add_keys(*at, keys);
        at = at->more == none ? nullptr : world.get<Track>(tags.find(at->more));
    }
    return keys;
}

/// How fast the curve goes through a key (Catmull-Rom): as from its key before to its key after;
/// still at the first and the last.
float slope_at(const std::vector<Key>& keys, std::uint32_t count, std::uint32_t index) {
    if (index == 0U || index + 1U >= count) {
        return 0.0F;
    }
    const Key& before = keys[index - 1U];
    const Key& after = keys[index + 1U];
    return (after.value - before.value) /
           static_cast<float>(std::max(after.tick - before.tick, 1U));
}

/// The number between two keys of a curve: a cubic through both, with the slopes of the keys.
float curved(const std::vector<Key>& keys, std::uint32_t count, std::uint32_t index, float t) {
    const Key& from = keys[index - 1U];
    const Key& to = keys[index];
    const auto span = static_cast<float>(std::max(to.tick - from.tick, 1U));
    const float t2 = t * t;
    const float t3 = t2 * t;
    return ((2.0F * t3) - (3.0F * t2) + 1.0F) * from.value +
           (t3 - (2.0F * t2) + t) * span * slope_at(keys, count, index - 1U) +
           ((-2.0F * t3) + (3.0F * t2)) * to.value +
           (t3 - t2) * span * slope_at(keys, count, index);
}

/// The number at a tick of the track (a whole tick, or any point between two with a clock);
/// false before its first key.
bool value_at(const Track& track, const std::vector<Key>& keys, double tick, float& value) {
    const auto count = static_cast<std::uint32_t>(keys.size());
    if (tick < static_cast<double>(keys[0].tick)) {
        return false;
    }
    for (std::uint32_t index = 1; index < count; index += 1) {
        const Key& from = keys[index - 1];
        const Key& to = keys[index];
        if (tick < static_cast<double>(to.tick)) {
            float t = static_cast<float>((tick - static_cast<double>(from.tick)) /
                                         static_cast<double>(std::max(to.tick - from.tick, 1U)));
            if (track.curve) {
                value = curved(keys, count, index, t);
                return true;
            }
            if (track.smooth) {
                t = t * t * (3.0F - 2.0F * t);
            }
            value = from.value + (to.value - from.value) * t;
            return true;
        }
    }
    value = keys[count - 1].value;
    return true;
}

bool pressed(const ecs::World& world, std::uint32_t action) {
    const auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    return actions != nullptr && names != nullptr && action < names->names.size() &&
           actions->pressed(names->names[action]);
}

void raise(ecs::World& world, std::uint32_t action) {
    auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    if (actions != nullptr && names != nullptr && action < names->names.size()) {
        actions->raise(names->names[action]);
    }
}

/// Where a track with a clock is: its number, taken round the keys with loop, or kept to them.
bool clock_tick(const ecs::World& world, const app::FieldTable& table, const Track& track,
                const std::vector<Key>& keys, ecs::Entity target, double& tick) {
    if (track.clock >= table.entries.size()) {
        return false;
    }
    const app::FieldEntry& entry = table.entries[track.clock];
    if (entry.component == nullptr || entry.component->read == nullptr) {
        return false;
    }
    const auto number = entry.component->read(world, target, entry.field);
    if (!number) {
        return false;
    }
    const auto first = static_cast<double>(keys.front().tick);
    const auto last = static_cast<double>(keys.back().tick);
    tick = app::scalar_as<double>(*number);
    if (track.loop && last > first) {
        tick =
            first + std::fmod(std::fmod(tick - first, last - first) + (last - first), last - first);
    } else {
        tick = std::clamp(tick, first, last);
    }
    return true;
}

/// Writes the number of a track at tick into its field.
void write_at(ecs::World& world, const app::FieldTable& table, const Track& track,
              const std::vector<Key>& keys, ecs::Entity target, double tick) {
    float value = 0.0F;
    if (track.field >= table.entries.size() || !value_at(track, keys, tick, value)) {
        return;
    }
    const app::FieldEntry& entry = table.entries[track.field];
    if (entry.component != nullptr && entry.component->write != nullptr) {
        static_cast<void>(entry.component->write(world, target, entry.field,
                                                 app::Scalar{static_cast<double>(value)}));
    }
}

/// A track with a clock: played at that number, not counted.
void play_at_clock(ecs::World& world, const app::FieldTable* table, const tag::Tagged& tags,
                   ecs::Entity entity, Track& track, const std::vector<Key>& keys) {
    const ecs::Entity target = track.onto == none ? entity : tags.find(track.onto);
    double tick = 0.0;
    if (table != nullptr && world.is_alive(target) &&
        clock_tick(world, *table, track, keys, target, tick)) {
        track.started = true;
        track.elapsed = static_cast<std::uint32_t>(tick);
        write_at(world, *table, track, keys, target, tick);
    }
}

/// Starts or counts a track one tick on; false when it has nothing to write this tick.
bool count_on(const ecs::World& world, Track& track) {
    const bool called = pressed(world, track.start);
    if (track.started && track.again && called) {
        track.elapsed = 0U;
        track.done = false;
        return true;
    }
    if (!track.started) {
        track.started = track.start == none || called;
        return track.started;
    }
    if (!track.done) {
        track.elapsed += 1U;
        return true;
    }
    return !track.let_go; // played and let go: the number is free again
}

} // namespace

void play(ecs::World& world) {
    const auto* table = world.resource<app::FieldTable>();
    const tag::Tagged tags(world);
    world.each<Track>([&](ecs::Entity entity, Track& track) {
        const std::vector<Key> keys = keys_of(world, tags, track);
        if (track.clock != none) {
            play_at_clock(world, table, tags, entity, track, keys);
            return;
        }
        if (!count_on(world, track)) {
            return;
        }
        const ecs::Entity target = track.onto == none ? entity : tags.find(track.onto);
        if (table != nullptr && world.is_alive(target)) {
            write_at(world, *table, track, keys, target, static_cast<double>(track.elapsed));
        }
        const std::uint32_t last = keys.back().tick;
        if (track.loop && track.elapsed >= last) {
            track.elapsed = keys.front().tick;
        } else if (!track.done && track.elapsed >= last) {
            track.done = true;
            raise(world, track.end_action);
        }
    });
}

} // namespace ge::mod::tween2d
