#include "ge/app/audio.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/lists.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/state.hpp"
#include "ge/mod/sound/sound.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <map>
#include <optional>
#include <string_view>
#include <vector>

namespace ge::mod::sound {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;
/// How fast a looping sound goes from one side to the other, in pans a second: no click when
/// the eye turns at once.
constexpr float side_speed = 8.0F;

/// A well-mixed number from three: which variant, how much higher or lower. Sound is
/// presentation: it does not draw from the game's Random, so the game plays the same with or
/// without it.
std::uint64_t mixed(std::uint64_t a, std::uint64_t b, std::uint64_t c) {
    std::uint64_t z = a * 0x9E3779B97F4A7C15ULL + b * 0xBF58476D1CE4E5B9ULL + c + 1U;
    z = (z ^ (z >> 30U)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27U)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31U);
}

/// How one sound is played: the fields that Sound, OnChange and Repeat share.
struct Voicing {
    std::uint32_t sound = 0;
    std::uint32_t variants = 1;
    float volume = 1.0F;
    float pitch = 1.0F;
    float pitch_spread = 0.0F;
};

/// What the systems of a tick need.
struct Context {
    ecs::World* world;
    app::AudioDevice* device;
    const app::ListNames* lists;
    const app::FieldTable* table;
    std::uint64_t tick;
};

void play(const Context& context, ecs::Entity entity, const Voicing& voicing,
          std::uint32_t& plays) {
    plays += 1U;
    if (context.device == nullptr || context.lists == nullptr) {
        return;
    }
    const std::uint64_t chance = mixed(context.tick, entity.index(), plays);
    const std::uint32_t variants = std::max<std::uint32_t>(voicing.variants, 1U);
    const auto pick = static_cast<std::uint32_t>(chance % variants);
    const std::string_view name = context.lists->name("sound", voicing.sound + pick);
    if (name.empty()) {
        return;
    }
    // From -1 to 1, from the high bits (the low ones chose the variant).
    const float spread =
        static_cast<float>(static_cast<double>(chance >> 40U) / static_cast<double>(1ULL << 24U)) *
            2.0F -
        1.0F;
    app::SoundStart start{name, voicing.volume};
    start.pitch = std::max(voicing.pitch + voicing.pitch_spread * spread, 0.05F);
    if (const auto* heard = context.world->get<Heard>(entity); heard != nullptr) {
        if (heard->volume <= 0.0F) {
            return; // too far to be heard
        }
        start.volume *= heard->volume;
        start.placed = true;
        start.pan = heard->pan;
    }
    static_cast<void>(context.device->start(start));
}

/// The number `field` of `entity`, if both exist.
std::optional<double> read(const Context& context, ecs::Entity entity, std::uint32_t field) {
    if (context.table == nullptr || field >= context.table->entries.size() ||
        !context.world->is_alive(entity)) {
        return std::nullopt;
    }
    const app::FieldEntry& entry = context.table->entries[field];
    if (entry.component == nullptr || entry.component->read == nullptr) {
        return std::nullopt;
    }
    const std::optional<app::Scalar> value =
        entry.component->read(*context.world, entity, entry.field);
    if (!value) {
        return std::nullopt;
    }
    return app::scalar_as<double>(*value);
}

/// This entity, or the one that answers to the tag.
ecs::Entity holder(const tag::Tagged& tags, ecs::Entity self, std::uint32_t name) {
    return name == none ? self : tags.find(name);
}

bool within(std::optional<double> value, float low, float high, bool absolute) {
    if (!value) {
        return false;
    }
    const double number = absolute ? std::fabs(*value) : *value;
    return number >= static_cast<double>(low) && number <= static_cast<double>(high);
}

bool changed_enough(const OnChange& change, double value) {
    const auto at = static_cast<double>(change.at);
    if (change.every > 0.0F) {
        const auto passed = [&](double number) {
            return std::floor((number - at) / static_cast<double>(change.every));
        };
        return change.falls ? passed(value) < passed(change.last)
                            : passed(value) > passed(change.last);
    }
    if (change.crosses) {
        return change.falls ? (change.last >= at && value < at) : (change.last <= at && value > at);
    }
    return change.falls ? (change.last - value > at) : (value - change.last > at);
}

void on_actions(const Context& context) {
    const auto* actions = context.world->resource<app::Actions>();
    const auto* names = context.world->resource<app::ActionNames>();
    if (actions == nullptr || names == nullptr) {
        return;
    }
    context.world->each<Sound>([&](ecs::Entity entity, Sound& sound) {
        if (sound.action < names->names.size() && actions->pressed(names->names[sound.action]) &&
            !context.world->has<transform2d::Disabled>(entity)) {
            play(
                context, entity,
                Voicing{sound.sound, sound.variants, sound.volume, sound.pitch, sound.pitch_spread},
                sound.plays);
        }
    });
}

void on_changes(const Context& context, const tag::Tagged& tags) {
    context.world->each<OnChange>([&](ecs::Entity entity, OnChange& change) {
        if (context.world->has<transform2d::Disabled>(entity)) {
            return;
        }
        const std::optional<double> value =
            read(context, holder(tags, entity, change.source), change.field);
        if (!value) {
            return;
        }
        const bool fire = change.seen && changed_enough(change, *value);
        change.last = *value;
        change.seen = true;
        if (fire) {
            play(context, entity,
                 Voicing{change.sound, change.variants, change.volume, change.pitch,
                         change.pitch_spread},
                 change.plays);
        }
    });
}

void repeats(const Context& context, const tag::Tagged& tags, float delta) {
    context.world->each<Repeat>([&](ecs::Entity entity, Repeat& repeat) {
        const ecs::Entity source = holder(tags, entity, repeat.source);
        const bool going =
            !context.world->has<transform2d::Disabled>(entity) &&
            within(read(context, source, repeat.field), repeat.low, repeat.high, repeat.absolute) &&
            (repeat.also == none ||
             within(read(context, source, repeat.also), repeat.also_low, repeat.also_high, false));
        if (!going) {
            repeat.clock = repeat.first;
            return;
        }
        repeat.clock -= delta;
        if (repeat.clock <= 0.0F) {
            play(context, entity,
                 Voicing{repeat.sound, repeat.variants, repeat.volume, repeat.pitch,
                         repeat.pitch_spread},
                 repeat.plays);
            repeat.clock = std::max(repeat.clock + repeat.every, 0.0F);
        }
    });
}

/// The looping sounds being heard, by sound: kept from one scene to the next. How loud each is
/// heard is part of the play; its voice is not: a game taken up again starts it anew, as loud.
struct Looping {
    static constexpr std::string_view saved_as = "sound.Looping";

    void save(StateWriter& writer) const {
        writer.number(entries.size());
        for (const Entry& entry : entries) {
            writer.ref("sound", entry.sound);
            writer.real(entry.level);
            writer.real(entry.fade);
            writer.boolean(entry.music);
            writer.boolean(entry.placed);
            writer.real(entry.pan);
        }
    }

    void load(StateReader& reader) {
        entries.clear();
        constexpr std::size_t least_bytes = 15U;
        const std::size_t count = reader.count(least_bytes);
        for (std::size_t i = 0; i < count && reader.ok(); i += 1U) {
            const std::optional<std::uint32_t> sound = reader.ref("sound");
            Entry entry;
            entry.level = reader.real();
            entry.fade = reader.real();
            entry.music = reader.boolean();
            entry.placed = reader.boolean();
            entry.pan = reader.real();
            if (sound.has_value()) {
                entry.sound = *sound;
                entries.push_back(entry);
            }
        }
    }

    struct Entry {
        std::uint32_t sound = 0;
        app::Voice voice = 0;
        bool tried = false; ///< asked once: a sound that cannot play is not asked every tick
        float level = 0.0F; ///< how loud it is heard right now
        float fade = 0.5F;
        bool music = false;
        bool placed = false;
        float pan = 0.0F;
    };
    std::vector<Entry> entries;
};

/// What the Loops of this tick want of one sound.
struct Wanted {
    float volume = 0.0F;
    float fade = 0.5F;
    bool music = false;
    bool placed = false; ///< one of them is Heard from somewhere
    float pan = 0.0F;    ///< the sum of their sides, each as loud as it is
    float loudness = 0.0F;
};

std::map<std::uint32_t, Wanted> wanted_loops(ecs::World& world) {
    std::map<std::uint32_t, Wanted> wanted;
    world.each<const Loop>([&](ecs::Entity entity, const Loop& loop) {
        const auto* heard = world.get<Heard>(entity);
        const float volume = loop.volume * (heard == nullptr ? 1.0F : heard->volume);
        if (!loop.on || volume <= 0.0F || world.has<transform2d::Disabled>(entity)) {
            return;
        }
        Wanted& all = wanted[loop.sound];
        if (volume > all.volume) {
            all.volume = volume;
            all.fade = loop.fade;
            all.music = loop.music;
        }
        all.placed = all.placed || heard != nullptr;
        all.pan += volume * (heard == nullptr ? 0.0F : heard->pan);
        all.loudness += volume;
    });
    return wanted;
}

/// Moves one looping sound a tick towards how loud it is wanted; false once it is silent and
/// no longer wanted (it was stopped).
bool fade_towards(Looping::Entry& entry, float target, float delta, const Context& context) {
    if (entry.fade <= 0.0F) {
        entry.level = target;
    } else {
        const float step = delta / entry.fade;
        entry.level = entry.level < target ? std::min(entry.level + step, target)
                                           : std::max(entry.level - step, target);
    }
    if (context.device == nullptr) {
        return target > 0.0F || entry.level > 0.0F;
    }
    if (target <= 0.0F && entry.level <= 0.0F) {
        if (entry.voice != 0) {
            context.device->stop(entry.voice);
        }
        return false;
    }
    if (!entry.tried) {
        entry.tried = true;
        const std::string_view name = context.lists == nullptr
                                          ? std::string_view{}
                                          : context.lists->name("sound", entry.sound);
        if (!name.empty()) {
            entry.voice = context.device->start(
                app::SoundStart{name, entry.level, 1.0F, true,
                                entry.music ? app::AudioBus::Music : app::AudioBus::Effects,
                                entry.placed, entry.pan});
        }
    } else if (entry.voice != 0) {
        context.device->set_volume(entry.voice, entry.level);
        if (entry.placed) {
            context.device->set_pan(entry.voice, entry.pan);
        }
    }
    return true;
}

Context context_of(ecs::World& world) {
    const auto* audio = world.resource<app::AudioBackend>();
    const auto* time = world.resource<app::Time>();
    return Context{&world, audio == nullptr ? nullptr : &audio->device(),
                   world.resource<app::ListNames>(), world.resource<app::FieldTable>(),
                   time == nullptr ? 0U : time->tick};
}

} // namespace

void keep_state(app::App& app) {
    app.keep_state<Looping>();
}

void trigger(ecs::World& world) {
    const Context context = context_of(world);
    on_actions(context);
    const auto* time = world.resource<app::Time>();
    if (time != nullptr && time->paused) {
        return; // the game stands still: so do its sounds
    }
    const tag::Tagged tags(world);
    on_changes(context, tags);
    repeats(context, tags, time == nullptr ? 1.0F / 60.0F : time->fixed_delta);
}

void loops(ecs::World& world) {
    const Context context = context_of(world);
    auto* looping = world.resource<Looping>();
    if (looping == nullptr) {
        looping = &world.insert_resource(Looping{});
    }
    const std::map<std::uint32_t, Wanted> wanted = wanted_loops(world);
    const auto* time = world.resource<app::Time>();
    const float delta = time == nullptr ? 1.0F / 60.0F : time->fixed_delta;
    for (const auto& [sound, want] : wanted) {
        const float side = want.pan / want.loudness;
        const auto known =
            std::find_if(looping->entries.begin(), looping->entries.end(),
                         [sound](const Looping::Entry& e) { return e.sound == sound; });
        if (known == looping->entries.end()) {
            looping->entries.push_back(
                Looping::Entry{sound, 0, false, 0.0F, want.fade, want.music, want.placed, side});
        } else {
            known->fade = want.fade;
            if (want.placed && !known->placed) {
                // It was heard all around, now from somewhere: started again to come from a side.
                known->placed = true;
                known->tried = false;
                known->pan = side;
                if (known->voice != 0 && context.device != nullptr) {
                    context.device->stop(known->voice);
                    known->voice = 0;
                }
            }
            known->pan += std::clamp(side - known->pan, -side_speed * delta, side_speed * delta);
        }
    }
    std::vector<Looping::Entry> kept;
    for (Looping::Entry& entry : looping->entries) {
        const auto found = wanted.find(entry.sound);
        const float target = found == wanted.end() ? 0.0F : found->second.volume;
        if (fade_towards(entry, target, delta, context)) {
            kept.push_back(entry);
        }
    }
    looping->entries = std::move(kept);
    world.each<Loop>([&](ecs::Entity, Loop& loop) {
        const auto found =
            std::find_if(looping->entries.begin(), looping->entries.end(),
                         [&loop](const Looping::Entry& e) { return e.sound == loop.sound; });
        loop.audible = found == looping->entries.end() ? 0.0F : found->level;
    });
}

} // namespace ge::mod::sound
