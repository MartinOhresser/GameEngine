#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/core/random.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/offer/offer.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/ui/ui.gen.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace ge::mod::offer {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

// What a Show shows (4, the panel behind, writes nothing).
constexpr std::uint32_t shows_title = 0;
constexpr std::uint32_t shows_text = 1;
constexpr std::uint32_t shows_picture = 2;
constexpr std::uint32_t shows_value = 3;

struct Output {
    app::Actions* actions = nullptr;
    const app::ActionNames* names = nullptr;

    [[nodiscard]] bool known(std::uint32_t action) const {
        return actions != nullptr && names != nullptr &&
               static_cast<std::size_t>(action) < names->names.size();
    }
    [[nodiscard]] bool pressed(std::uint32_t action) const {
        return known(action) && actions->pressed(names->names[action]);
    }
    void raise(std::uint32_t action) const {
        if (known(action)) {
            actions->raise(names->names[action]);
        }
    }
};

Output output_of(ecs::World& world) {
    return {world.resource<app::Actions>(), world.resource<app::ActionNames>()};
}

/// Whether a number of the game is within bounds (always, when no field is named).
bool holds(const ecs::World& world, const tag::Tagged& tagged, ecs::Entity self,
           std::uint32_t field, std::uint32_t source, float low, float high) {
    if (field == none) {
        return true;
    }
    const auto* table = world.resource<app::FieldTable>();
    const ecs::Entity from = source == none ? self : tagged.find(source);
    if (table == nullptr || field >= table->entries.size() || from.is_null()) {
        return false;
    }
    const app::FieldEntry& entry = table->entries[field];
    if (entry.component == nullptr || entry.component->read == nullptr) {
        return false;
    }
    const auto value = entry.component->read(world, from, entry.field);
    const double number = value ? app::scalar_as<double>(*value) : 0.0;
    return value.has_value() && number >= static_cast<double>(low) &&
           number <= static_cast<double>(high);
}

struct Candidate {
    ecs::Entity entity;
    float weight = 0.0F;
};

std::vector<Candidate> candidates(ecs::World& world, std::uint32_t set) {
    const tag::Tagged tagged = tag::tagged(world);
    std::vector<Candidate> list;
    world.each<const Item>([&](ecs::Entity entity, const Item& item) {
        if (item.set == set && item.left > 0U && item.weight > 0.0F &&
            !world.has<transform2d::Disabled>(entity) &&
            holds(world, tagged, entity, item.field, item.source, item.min, item.max) &&
            holds(world, tagged, entity, item.and_field, item.and_source, item.and_min,
                  item.and_max)) {
            list.push_back({entity, item.weight});
        }
    });
    return list;
}

/// Takes one of the list out of it, as often as its weight against the others.
ecs::Entity pull(std::vector<Candidate>& list, Random& random) {
    float total = 0.0F;
    for (const Candidate& item : list) {
        total += item.weight;
    }
    float at = random.unit_float() * total;
    std::size_t chosen = 0;
    while (chosen + 1U < list.size() && at >= list[chosen].weight) {
        at -= list[chosen].weight;
        ++chosen;
    }
    const ecs::Entity entity = list[chosen].entity;
    list.erase(list.begin() + static_cast<std::ptrdiff_t>(chosen));
    return entity;
}

/// Gives the places of the set the Items drawn (none to the places past them).
void lay_out(ecs::World& world, std::uint32_t set, const std::vector<ecs::Entity>& drawn) {
    world.each<Slot>([&](ecs::Entity, Slot& slot) {
        if (slot.set == set) {
            slot.item = slot.index < drawn.size() ? drawn[slot.index].to_link() : 0U;
        }
    });
}

void open(ecs::World& world, Offer& offer, const Output& out) {
    auto* random = world.resource<Random>();
    std::vector<Candidate> list = candidates(world, offer.set);
    std::vector<ecs::Entity> drawn;
    while (random != nullptr && !list.empty() && drawn.size() < offer.count) {
        drawn.push_back(pull(list, *random));
    }
    lay_out(world, offer.set, drawn);
    offer.shown = static_cast<std::uint32_t>(drawn.size());
    offer.open = !drawn.empty();
    out.raise(offer.open ? offer.opened : offer.empty);
}

/// The Item a Slot of the set was asked for this tick: the null entity when none was.
ecs::Entity asked(ecs::World& world, std::uint32_t set, const Output& out) {
    ecs::Entity item;
    world.each<const Slot>([&](ecs::Entity entity, const Slot& slot) {
        const auto* button = world.get<ui::Button>(entity);
        const bool pressed = (button != nullptr && button->pressed) || out.pressed(slot.action);
        if (slot.set == set && slot.item != 0U && pressed && item.is_null()) {
            item = ecs::Entity::from_link(slot.item);
        }
    });
    return world.is_alive(item) && world.has<Item>(item) ? item : ecs::Entity{};
}

void close(ecs::World& world, Offer& offer, const Output& out) {
    offer.open = false;
    offer.shown = 0;
    lay_out(world, offer.set, {});
    out.raise(offer.picked);
}

void step(ecs::World& world, Offer& offer, const Output& out) {
    if (!offer.open) {
        if (out.pressed(offer.start)) {
            open(world, offer, out);
        }
        return;
    }
    if (const ecs::Entity chosen = asked(world, offer.set, out); !chosen.is_null()) {
        Item& item = *world.get<Item>(chosen);
        item.left -= item.left == none ? 0U : 1U;
        ++item.times;
        ++offer.taken;
        offer.pending = chosen.to_link();
        close(world, offer, out);
    } else if (out.pressed(offer.skip)) {
        close(world, offer, out);
    } else if (out.pressed(offer.reroll) && offer.rerolls > 0U) {
        --offer.rerolls;
        open(world, offer, out);
    }
}

const Item* item_of(const ecs::World& world, std::uint64_t link) {
    const ecs::Entity entity = ecs::Entity::from_link(link);
    return link != 0U && world.is_alive(entity) ? world.get<Item>(entity) : nullptr;
}

/// Writes what a Show shows of its Item.
void write(ecs::World& world, ecs::Entity entity, const Show& show, const Item& item) {
    auto* text = world.get<text2d::Text>(entity);
    auto* sprite = world.get<sprite2d::Sprite>(entity);
    if (show.what == shows_title && text != nullptr) {
        text->string = item.title;
    } else if (show.what == shows_text && text != nullptr) {
        text->string = item.text;
    } else if (show.what == shows_value && text != nullptr) {
        text->value = static_cast<double>(item.value);
    } else if (show.what == shows_picture && sprite != nullptr) {
        sprite->frame = item.frame;
    }
}

struct Place {
    std::uint32_t set = 0;
    std::uint32_t index = 0;
    std::uint64_t item = 0;
};

} // namespace

void draw(ecs::World& world) {
    const Output out = output_of(world);
    std::vector<ecs::Entity> offers;
    world.each<const Offer>(
        [&offers](ecs::Entity entity, const Offer&) { offers.push_back(entity); });
    for (const ecs::Entity entity : offers) {
        step(world, *world.get<Offer>(entity), out);
    }
}

void show(ecs::World& world) {
    std::vector<Place> places;
    world.each<const Slot>([&](ecs::Entity entity, const Slot& slot) {
        places.push_back({slot.set, slot.index, slot.item});
        if (auto* button = world.get<ui::Button>(entity); button != nullptr) {
            button->enabled = slot.item != 0U;
        }
    });
    auto& commands = *world.resource<ecs::Commands>();
    world.each<const Show>([&](ecs::Entity entity, const Show& show) {
        const auto place = std::ranges::find_if(places, [&show](const Place& item) {
            return item.set == show.set && item.index == show.index;
        });
        const Item* item = place == places.end() ? nullptr : item_of(world, place->item);
        const bool hidden = world.has<transform2d::Hidden>(entity);
        if (item == nullptr) {
            if (!hidden) {
                commands.insert(entity, transform2d::Hidden{});
            }
            return;
        }
        write(world, entity, show, *item);
        if (hidden) {
            commands.remove<transform2d::Hidden>(entity);
        }
    });
}

void deliver(ecs::World& world) {
    // (Not run while the game is paused: that is what makes it wait.)
    const Output out = output_of(world);
    world.each<Offer>([&](ecs::Entity, Offer& offer) {
        if (const Item* item = item_of(world, offer.pending); item != nullptr) {
            out.raise(item->action);
        }
        offer.pending = 0U;
    });
}

} // namespace ge::mod::offer
