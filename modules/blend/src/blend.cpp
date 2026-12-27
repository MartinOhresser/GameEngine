// Blends: an entity between the states its Keys describe.

#include "ge/app/fields.hpp"
#include "ge/app/module.hpp"
#include "ge/mod/blend/blend.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/tag/tag.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iterator>
#include <optional>
#include <span>
#include <string>
#include <string_view>
#include <vector>

namespace ge::mod::blend {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

/// A Key, with the entity that holds its state.
struct Held {
    float at = 0.0F;
    ecs::Entity entity;
};

/// Between which two Keys a number is, and how far from the first (0) to the second (1).
struct Between {
    ecs::Entity from;
    ecs::Entity to;
    double share = 0.0;
};

float turned_into(float number, float length) {
    if (length <= 0.0F) {
        return number;
    }
    const float rest = std::fmod(number, length);
    return rest < 0.0F ? rest + length : rest;
}

/// The Keys of the entity named `name`, in the order of their values.
std::vector<Held> keys_of(ecs::World& world, std::uint32_t name, float length) {
    std::vector<Held> keys;
    world.each<const Key>([&](ecs::Entity entity, const Key& key) {
        if (key.of == name) {
            keys.push_back(Held{turned_into(key.at, length), entity});
        }
    });
    std::stable_sort(keys.begin(), keys.end(),
                     [](const Held& a, const Held& b) { return a.at < b.at; });
    return keys;
}

/// Where `now` is among `keys` (at least one).
Between between(const std::vector<Held>& keys, float now, const Blend& blend) {
    const auto after = std::upper_bound(
        keys.begin(), keys.end(), now, [](float value, const Held& key) { return value < key.at; });
    const bool round = blend.length > 0.0F;
    if (!round && (after == keys.begin() || after == keys.end())) {
        const ecs::Entity only = after == keys.begin() ? keys.front().entity : keys.back().entity;
        return Between{only, only, 0.0};
    }
    const Held& from = after == keys.begin() ? keys.back() : *(after - 1);
    const Held& to = after == keys.end() ? keys.front() : *after;
    const float gone = now - from.at + (now < from.at ? blend.length : 0.0F);
    const float whole = to.at - from.at + (to.at <= from.at && round ? blend.length : 0.0F);
    const float share = whole > 0.0F ? std::clamp(gone / whole, 0.0F, 1.0F) : 0.0F;
    const float eased = blend.smooth ? share * share * (3.0F - (2.0F * share)) : share;
    return Between{from.entity, to.entity, static_cast<double>(eased)};
}

/// How a field is declared, or null.
const app::FieldInfo* declared(const app::ComponentInfo& component, std::string_view field) {
    const auto found = std::find_if(component.fields.begin(), component.fields.end(),
                                    [field](const app::FieldInfo& f) { return f.name == field; });
    return found == component.fields.end() ? nullptr : &*found;
}

/// The value between two, as the type of the field allows.
app::Scalar mixed(const app::FieldInfo& field, const app::Scalar& from, const app::Scalar& to,
                  double share) {
    if (field.type == "bool" || !field.ref.empty()) {
        return share < 0.5 ? from : to;
    }
    const auto a = app::scalar_as<double>(from);
    const auto b = app::scalar_as<double>(to);
    const double value = a + ((b - a) * share);
    if (field.type.starts_with('f')) {
        return app::Scalar{value};
    }
    return app::Scalar{static_cast<std::int64_t>(std::llround(value))};
}

/// One component of the entity, with the Keys that have it too.
struct Shared {
    const app::ComponentInfo* component = nullptr;
    std::vector<Held> keys;
    Between place;
};

/// The Keys whose entity has the component `entry` is a field of.
std::vector<Held> having(const ecs::World& world, const std::vector<Held>& keys,
                         const app::FieldEntry& entry) {
    std::vector<Held> found;
    std::copy_if(keys.begin(), keys.end(), std::back_inserter(found), [&](const Held& key) {
        return entry.component->read(world, key.entity, entry.field).has_value();
    });
    return found;
}

bool all_alike(const ecs::World& world, const Shared& shared, const std::string& field) {
    const auto first = shared.component->read(world, shared.keys.front().entity, field);
    return std::all_of(shared.keys.begin(), shared.keys.end(), [&](const Held& key) {
        return shared.component->read(world, key.entity, field) == first;
    });
}

/// Whether a component is part of the state: neither what makes the blend nor a name.
bool blended(const app::FieldEntry& entry) {
    return entry.component != nullptr && entry.component->read != nullptr &&
           entry.component->write != nullptr && !entry.name.starts_with("blend.") &&
           !entry.name.starts_with("tag.");
}

/// The fields of one component that blends may write.
using Fields = std::span<const app::FieldEntry>;

/// The fields of the table, component by component, without those that are no part of a state or
/// whose component no entity has. (The table is sorted: the fields of a component follow each
/// other.)
std::vector<Fields> states(const ecs::World& world, const app::FieldTable& table) {
    std::vector<Fields> found;
    const Fields all{table.entries};
    std::size_t first = 0;
    for (std::size_t i = 1; i <= all.size(); i += 1) {
        if (i < all.size() && all[i].component == all[first].component) {
            continue;
        }
        const app::ComponentInfo* component = all[first].component;
        if (blended(all[first]) &&
            (component->entities == nullptr || !component->entities(world).empty())) {
            found.push_back(all.subspan(first, i - first));
        }
        first = i;
    }
    return found;
}

void mix_one(ecs::World& world, const std::vector<Fields>& components, ecs::Entity entity,
             const Blend& blend, const std::vector<Held>& keys) {
    for (const Fields fields : components) {
        const app::FieldEntry& head = fields.front();
        if (!head.component->read(world, entity, head.field).has_value()) {
            continue;
        }
        Shared shared{head.component, having(world, keys, head), {}};
        if (shared.keys.size() < 2) {
            continue;
        }
        shared.place = between(shared.keys, blend.now, blend);
        for (const app::FieldEntry& entry : fields) {
            const app::FieldInfo* field = declared(*shared.component, entry.field);
            if (field == nullptr || all_alike(world, shared, entry.field)) {
                continue;
            }
            const auto from = shared.component->read(world, shared.place.from, entry.field);
            const auto to = shared.component->read(world, shared.place.to, entry.field);
            if (from && to) {
                static_cast<void>(shared.component->write(
                    world, entity, entry.field, mixed(*field, *from, *to, shared.place.share)));
            }
        }
    }
}

/// The number the blend follows, when it names one that exists.
std::optional<float> followed(const ecs::World& world, const app::FieldTable& table,
                              const tag::Tagged& tags, ecs::Entity entity, const Blend& blend) {
    if (blend.field >= table.entries.size()) {
        return std::nullopt;
    }
    const app::FieldEntry& entry = table.entries[blend.field];
    const ecs::Entity source = blend.source == none ? entity : tags.find(blend.source);
    if (entry.component == nullptr || entry.component->read == nullptr || !world.is_alive(source)) {
        return std::nullopt;
    }
    const auto value = entry.component->read(world, source, entry.field);
    return value ? std::optional<float>(app::scalar_as<float>(*value)) : std::nullopt;
}

} // namespace

void mix(ecs::World& world) {
    const auto* table = world.resource<app::FieldTable>();
    if (table == nullptr) {
        return;
    }
    const tag::Tagged tags(world);
    struct Work {
        ecs::Entity entity;
        std::uint32_t name;
        Blend blend;
    };
    std::vector<Work> all; // written once the world is no longer being read
    world.each<Blend, const tag::Tag>([&](ecs::Entity entity, Blend& blend, const tag::Tag& tag) {
        if (const auto number = followed(world, *table, tags, entity, blend)) {
            blend.now = *number;
        }
        Work work{entity, tag.tag, blend};
        work.blend.now = turned_into(blend.now, blend.length);
        all.push_back(work);
    });
    // Once for all the blends: a blend writes fields, it gives no entity a component.
    const std::vector<Fields> components = states(world, *table);
    for (const Work& work : all) {
        const std::vector<Held> keys = keys_of(world, work.name, work.blend.length);
        if (keys.size() > 1) {
            mix_one(world, components, work.entity, work.blend, keys);
        }
    }
}

} // namespace ge::mod::blend
