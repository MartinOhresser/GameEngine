#pragma once

// Finding entities by the name they answer to (a Tag). Header only, so that a module that depends
// on tag uses it without a call into another module.

#include "ge/ecs/entity.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/tag/tag.gen.hpp"

#include <algorithm>
#include <cstdint>
#include <utility>
#include <vector>

namespace ge::mod::tag {

/// The entity that answers to a tag: the oldest one when several share it, the null entity when
/// none does. For one look-up; Tagged is faster for many.
[[nodiscard]] inline ecs::Entity find(ecs::World& world, std::uint32_t name) {
    ecs::Entity found;
    world.each<const Tag>([&found, name](ecs::Entity entity, const Tag& item) {
        if (found.is_null() && item.tag == name) {
            found = entity;
        }
    });
    return found;
}

/// Every tag in use and the entity that answers to it, read once for many look-ups in a tick.
/// Sorted by tag: a game has hundreds of them and many systems read them every tick.
class Tagged {
public:
    explicit Tagged(ecs::World& world) {
        world.each<const Tag>([this](ecs::Entity entity, const Tag& item) {
            entries_.emplace_back(item.tag, entity);
        });
        // Those of one tag stay in the order they were met: the first of them answers to it.
        std::ranges::stable_sort(entries_, {}, &Entry::first);
        const auto repeated = std::ranges::unique(entries_, {}, &Entry::first);
        entries_.erase(repeated.begin(), repeated.end());
    }

    /// The entity that answers to this tag (the oldest), or the null entity.
    [[nodiscard]] ecs::Entity find(std::uint32_t name) const {
        const auto entry = std::ranges::lower_bound(entries_, name, {}, &Entry::first);
        return entry == entries_.end() || entry->first != name ? ecs::Entity{} : entry->second;
    }

private:
    using Entry = std::pair<std::uint32_t, ecs::Entity>;
    std::vector<Entry> entries_;
};

/// Every tag in use and the entity that answers to it.
[[nodiscard]] inline Tagged tagged(ecs::World& world) {
    return Tagged(world);
}

} // namespace ge::mod::tag
