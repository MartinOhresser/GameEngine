#include "ge/app/fields.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/mod/grid2d/cells.hpp"
#include "ge/mod/influence/influence.gen.hpp"
#include "ge/mod/influence/map.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <utility>
#include <vector>

namespace ge::mod::influence {

namespace {

constexpr std::uint32_t none = 4294967295U;

Maps& maps_of(ecs::World& world) {
    if (auto* maps = world.resource<Maps>(); maps != nullptr) {
        return *maps;
    }
    return world.insert_resource(Maps{});
}

/// Adds what a source gives to the cells of a map within its radius.
void give(LayerMap& map, const Source& source, float x, float y) {
    const grid2d::Layout& layout = map.layout;
    const float radius = std::max(source.radius, 0.0F);
    const std::int32_t left = std::max(layout.col_at(x - radius) - 1, 0);
    const std::int32_t right = std::min(layout.col_at(x + radius) + 1, layout.columns - 1);
    const std::int32_t top = std::max(layout.row_at(y - radius) - 1, 0);
    const std::int32_t bottom = std::min(layout.row_at(y + radius) + 1, layout.rows - 1);
    for (std::int32_t row = top; row <= bottom; row += 1) {
        for (std::int32_t col = left; col <= right; col += 1) {
            const float far = math::hypot(layout.x_of(col) - x, layout.y_of(row) - y);
            if (far > radius) {
                continue;
            }
            const float share = radius > 0.0F ? 1.0F - source.falloff * far / radius : 1.0F;
            map.values[layout.index(col, row)] += source.value * share;
        }
    }
}

struct Due {
    std::uint32_t layer = 0;
    Layer* settings = nullptr;
};

/// The layers whose time has come, with fresh maps filled with their base.
std::vector<Due> due_layers(ecs::World& world, Maps& maps, std::uint64_t tick) {
    std::vector<Due> due;
    world.each<Layer>([&](ecs::Entity, Layer& layer) {
        const bool known = maps.layers.find(layer.layer) != maps.layers.end();
        const std::uint32_t every = std::max(layer.every, 1U);
        if ((known && tick % every != 0U) ||
            std::ranges::any_of(due, [&layer](const Due& d) { return d.layer == layer.layer; })) {
            return;
        }
        const std::optional<grid2d::Layout> layout = grid2d::layout_of(world, layer.grid);
        if (!layout) {
            return;
        }
        LayerMap& map = maps.layers[layer.layer];
        map.layout = *layout;
        map.values.assign(static_cast<std::size_t>(layout->columns) *
                              static_cast<std::size_t>(layout->rows),
                          layer.base);
        due.push_back({layer.layer, &layer});
    });
    std::ranges::sort(due, [](const Due& a, const Due& b) { return a.layer < b.layer; });
    return due;
}

void mix_into(ecs::World& world, Maps& maps, const Due& due) {
    LayerMap& map = maps.layers[due.layer];
    world.each<const Mix>([&](ecs::Entity, const Mix& mix) {
        const auto from = maps.layers.find(mix.from);
        if (mix.layer != due.layer || mix.from == due.layer || from == maps.layers.end() ||
            from->second.values.size() != map.values.size()) {
            return;
        }
        for (std::size_t i = 0; i < map.values.size(); i += 1) {
            map.values[i] += mix.weight * from->second.values[i];
        }
    });
}

void finish(LayerMap& map, Layer& layer) {
    float sum = 0.0F;
    layer.least = layer.high;
    layer.most = layer.low;
    for (float& value : map.values) {
        value = std::clamp(value, layer.low, layer.high);
        sum += value;
        layer.least = std::min(layer.least, value);
        layer.most = std::max(layer.most, value);
    }
    layer.mean = map.values.empty() ? 0.0F : sum / static_cast<float>(map.values.size());
}

void write_field(ecs::World& world, ecs::Entity entity, const app::FieldTable* table,
                 std::uint32_t field, float value) {
    if (table == nullptr || field == none || field >= table->entries.size()) {
        return;
    }
    const app::FieldEntry& entry = table->entries[field];
    if (entry.component != nullptr && entry.component->write != nullptr) {
        static_cast<void>(entry.component->write(world, entity, entry.field,
                                                 app::Scalar{static_cast<double>(value)}));
    }
}

} // namespace

void spread(ecs::World& world) {
    Maps& maps = maps_of(world);
    const auto* time = world.resource<app::Time>();
    const std::uint64_t tick = time != nullptr ? time->tick : 0U;
    const std::vector<Due> due = due_layers(world, maps, tick);
    if (!due.empty()) {
        world.each<const Source, const transform2d::Position>(
            [&](ecs::Entity entity, const Source& source, const transform2d::Position& at) {
                const bool fresh = std::ranges::any_of(
                    due, [&source](const Due& d) { return d.layer == source.layer; });
                if (fresh && !world.has<transform2d::Disabled>(entity)) {
                    give(maps.layers[source.layer], source, at.x, at.y);
                }
            });
        for (const Due& layer : due) {
            mix_into(world, maps, layer);
            finish(maps.layers[layer.layer], *layer.settings);
        }
    }
    const auto* table = world.resource<app::FieldTable>();
    std::vector<std::pair<ecs::Entity, float>> writes;
    world.each<Sample, const transform2d::Position>(
        [&](ecs::Entity entity, Sample& sample, const transform2d::Position& at) {
            const auto found = maps.layers.find(sample.layer);
            if (found == maps.layers.end()) {
                return;
            }
            sample.value = found->second.at(at.x, at.y);
            if (sample.field != none) {
                writes.emplace_back(entity, sample.value * sample.scale + sample.add);
            }
        });
    for (const auto& [entity, value] : writes) {
        write_field(world, entity, table, world.get<Sample>(entity)->field, value);
    }
}

} // namespace ge::mod::influence
