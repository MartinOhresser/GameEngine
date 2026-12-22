#include "ge/app/fields.hpp"
#include "ge/app/time.hpp"
#include "ge/mod/production/production.gen.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/reserve/stock.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cstdint>
#include <map>
#include <optional>
#include <vector>

namespace ge::mod::production {

namespace {

constexpr std::uint32_t none = 4294967295U;
constexpr std::uint32_t moving = 0U;
constexpr std::uint32_t no_effort = 1U;
constexpr std::uint32_t missing = 2U;
constexpr std::uint32_t full = 3U;
constexpr std::uint32_t unknown = 4U;

struct Part {
    std::uint32_t kind = 0;
    float amount = 0.0F;
};

struct Book {
    float work = 1.0F;
    std::vector<Part> inputs;
    std::vector<Part> outputs;
};

/// The recipes of the game, by name: their work and ingredients.
std::map<std::uint32_t, Book> recipes_of(ecs::World& world) {
    std::map<std::uint32_t, Book> books;
    world.each<const Recipe>([&](ecs::Entity, const Recipe& recipe) {
        if (books.find(recipe.recipe) == books.end()) {
            books[recipe.recipe].work = recipe.work;
        }
    });
    world.each<const Ingredient>([&](ecs::Entity, const Ingredient& part) {
        auto found = books.find(part.recipe);
        if (found == books.end()) {
            return;
        }
        (part.makes ? found->second.outputs : found->second.inputs)
            .push_back({part.kind, part.amount});
    });
    return books;
}

/// The number a field of the game names, on this entity; nothing when it has none.
std::optional<float> number_of(const ecs::World& world, ecs::Entity entity,
                               const app::FieldTable* table, std::uint32_t field) {
    if (table == nullptr || field >= table->entries.size()) {
        return std::nullopt;
    }
    const app::FieldEntry& entry = table->entries[field];
    if (entry.component == nullptr || entry.component->read == nullptr) {
        return std::nullopt;
    }
    const auto value = entry.component->read(world, entity, entry.field);
    return value ? std::optional<float>(app::scalar_as<float>(*value)) : std::nullopt;
}

float effort_of(const ecs::World& world, ecs::Entity entity, const app::FieldTable* table,
                const Producer& producer) {
    float drive = 1.0F;
    if (producer.drive != none) {
        drive = number_of(world, entity, table, producer.drive).value_or(0.0F);
    }
    return producer.per_unit * drive + producer.base;
}

/// Why a batch cannot go on now, or moving.
std::uint32_t hindrance(ecs::World& world, ecs::Entity entity, const Producer& producer,
                        const Book& book) {
    for (const Part& part : book.outputs) {
        const reserve::Reserve* stock = reserve::stock_of(world, part.kind, entity);
        if (stock == nullptr) {
            continue;
        }
        const bool at_limit = producer.limit > 0.0F && stock->amount >= producer.limit;
        if (at_limit || stock->amount + part.amount > stock->max) {
            return full;
        }
    }
    for (const Part& part : book.inputs) {
        if (!reserve::can_spend(world, part.kind, part.amount, entity)) {
            return missing;
        }
    }
    return moving;
}

void make_batch(ecs::World& world, ecs::Entity entity, const Book& book) {
    for (const Part& part : book.inputs) {
        static_cast<void>(reserve::spend(world, part.kind, part.amount, entity));
    }
    for (const Part& part : book.outputs) {
        static_cast<void>(reserve::give(world, part.kind, part.amount, entity));
    }
}

} // namespace

void produce(ecs::World& world) {
    const std::map<std::uint32_t, Book> books = recipes_of(world);
    const auto* time = world.resource<app::Time>();
    const float tick = time != nullptr ? time->fixed_delta : 1.0F / 60.0F;
    const auto* table = world.resource<app::FieldTable>();
    std::vector<ecs::Entity> producers;
    world.each<Producer>([&](ecs::Entity entity, Producer&) { producers.push_back(entity); });
    for (const ecs::Entity entity : producers) {
        Producer& producer = *world.get<Producer>(entity);
        producer.effort = effort_of(world, entity, table, producer);
        const auto book = books.find(producer.recipe);
        if (book == books.end()) {
            producer.blocked = unknown;
            continue;
        }
        if (world.has<transform2d::Disabled>(entity)) {
            producer.blocked = no_effort;
            continue;
        }
        // Missing inputs and full outputs are told even with nobody at work, so that workers
        // can go where there is something to do.
        producer.blocked = hindrance(world, entity, producer, book->second);
        if (producer.blocked == moving && producer.effort <= 0.0F) {
            producer.blocked = no_effort;
        }
        if (producer.blocked != moving) {
            continue;
        }
        producer.progress += producer.effort * tick / std::max(book->second.work, 0.0001F);
        if (producer.progress >= 1.0F) {
            make_batch(world, entity, book->second);
            producer.made += 1U;
            producer.progress = std::min(producer.progress - 1.0F, 0.999F);
        }
    }
}

} // namespace ge::mod::production
