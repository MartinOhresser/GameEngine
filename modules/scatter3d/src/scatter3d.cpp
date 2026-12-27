#include "ge/app/fields.hpp"
#include "ge/app/grid.hpp"
#include "ge/app/render.hpp"
#include "ge/app/spawn.hpp"
#include "ge/core/hash.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/core/state.hpp"
#include "ge/ecs/entity.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/model3d/lod.hpp"
#include "ge/mod/scatter3d/scatter3d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/ground.hpp"
#include "ge/mod/transform3d/obstacles.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "sowing.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::mod::scatter3d {

namespace {

constexpr std::uint32_t none = 4294967295U;

/// A model sown, ready to be drawn.
struct Copy {
    Mat4 transform;
    Vec3 position;
    std::uint32_t model = 0;
    std::uint32_t tint = 0;
    float keep = 0.0F;
};

/// The models of a Scatter as they were last sown.
struct Grown {
    ecs::Entity entity;
    std::uint64_t key = 0;
    std::vector<Copy> copies;
};

/// What is drawn: made from the components and the ground, not part of the fingerprint.
struct AllGrown {
    static constexpr AfterLoad after_load = AfterLoad::Remade;

    std::vector<Grown> scatters;

    void hash(Hasher& /*hasher*/) const noexcept {}
};

/// What the obstacles of each Scatter were last made from; not part of the fingerprint.
struct Rooted {
    static constexpr AfterLoad after_load = AfterLoad::Remade;

    std::vector<std::pair<ecs::Entity, std::uint64_t>> keys;

    void hash(Hasher& /*hasher*/) const noexcept {}
};

std::vector<Choice> choices_of(const ecs::World& world, ecs::Entity entity) {
    std::vector<Choice> choices;
    const auto* name = world.get<tag::Tag>(entity);
    if (name == nullptr) {
        return choices;
    }
    world.each<const Choice>([&](ecs::Entity /*entity*/, const Choice& choice) {
        if (choice.scatter == name->tag && choice.weight > 0.0F) {
            choices.push_back(choice);
        }
    });
    return choices;
}

std::vector<PlacedClearing> clearings_of(const ecs::World& world, ecs::Entity entity) {
    std::vector<PlacedClearing> clearings;
    const auto* name = world.get<tag::Tag>(entity);
    world.each<const Clearing, const transform3d::Position>(
        [&](ecs::Entity cleared, const Clearing& clearing, const transform3d::Position& position) {
            if (world.has<transform2d::Disabled>(cleared) ||
                (clearing.scatter != none && (name == nullptr || clearing.scatter != name->tag))) {
                return;
            }
            const auto* rotation = world.get<transform3d::Rotation>(cleared);
            const float yaw = rotation == nullptr ? 0.0F : radians(rotation->yaw);
            clearings.push_back(
                PlacedClearing{clearing, position.x, position.z, math::cos(yaw), math::sin(yaw)});
        });
    return clearings;
}

Sower sower_of(const ecs::World& world, ecs::Entity entity, const Scatter& scatter,
               const transform3d::Position& position) {
    return Sower{scatter, transform3d::vec(position), choices_of(world, entity),
                 clearings_of(world, entity)};
}

const app::NumberGrid* grid_of(const ecs::World& world, const Scatter& scatter) {
    const auto* grids = world.resource<app::NumberGrids>();
    return grids == nullptr ? nullptr : grids->find(scatter.grid);
}

/// What the things of a sower depend on, as one number.
std::uint64_t key_of(const Sower& sower, std::uint64_t ground) {
    Hasher hasher;
    Scatter scatter = sower.scatter;
    scatter.sown = false;
    hasher.add(ground);
    hasher.add(scatter);
    hasher.add(sower.center.x);
    hasher.add(sower.center.z);
    for (const Choice& choice : sower.choices) {
        hasher.add(choice);
    }
    for (const PlacedClearing& placed : sower.clearings) {
        hasher.add(placed.clearing);
        hasher.add(placed.x);
        hasher.add(placed.z);
        hasher.add(placed.cos_yaw);
        hasher.add(placed.sin_yaw);
    }
    return hasher.value();
}

/// A colour channel from 0 to 255, times `factor`, at `shift` of 0xRRGGBBAA.
std::uint32_t channel(std::uint32_t value, float factor, unsigned shift) {
    const float scaled = static_cast<float>(std::min(value, 255U)) * factor;
    return static_cast<std::uint32_t>(std::lround(std::clamp(scaled, 0.0F, 255.0F))) << shift;
}

std::uint32_t tint_of(const Scatter& scatter, const Sown& thing) {
    const float vary = std::clamp(scatter.vary, 0.0F, 1.0F);
    // Darker rather than lighter: a tint only takes light away from a white one.
    const float light = 1.0F - (vary * 0.25F * (1.0F + thing.light));
    const float warm = vary * 0.12F * thing.warm;
    return channel(scatter.red, light * (1.0F + warm), 24U) | channel(scatter.green, light, 16U) |
           channel(scatter.blue, light * (1.0F - warm), 8U) | 0xFFU;
}

std::vector<Copy> copies_of(const Sower& sower, const std::vector<Sown>& things) {
    std::vector<Copy> copies;
    const float lean = std::clamp(sower.scatter.lean, 0.0F, 1.0F);
    for (const Sown& thing : things) {
        const std::uint32_t model = sower.choices[thing.choice].model;
        if (model == none) {
            continue; // a prefab, an entity of its own
        }
        const Quat turn = lean_towards(thing.up, lean) * Quat::euler_degrees(thing.yaw, 0.0F, 0.0F);
        copies.push_back(
            Copy{Mat4::compose(thing.position, turn, Vec3{thing.scale, thing.scale, thing.scale}),
                 thing.position, model, tint_of(sower.scatter, thing), thing.keep});
    }
    return copies;
}

/// The things of a sower that stand in the way.
std::vector<transform3d::Obstacle> obstacles_of(const Sower& sower,
                                                const std::vector<Sown>& things) {
    std::vector<transform3d::Obstacle> obstacles;
    for (const Sown& thing : things) {
        const Choice& choice = sower.choices[thing.choice];
        if (choice.model == none || choice.radius <= 0.0F || choice.height <= 0.0F) {
            continue;
        }
        const float radius = choice.radius * thing.scale;
        // The highest point of its core, and the lowest: sunk when it is flatter than a ball.
        const float high = (choice.height * thing.scale) - radius;
        const float low = std::min(radius, high);
        const Vec3 center = thing.position + Vec3{0.0F, (high + low) * 0.5F, 0.0F};
        obstacles.push_back(transform3d::Obstacle{center, radius, (high - low) * 0.5F});
    }
    return obstacles;
}

std::optional<std::uint32_t> field_index(const app::FieldTable& table, std::string_view name) {
    const auto found = std::ranges::find_if(
        table.entries, [name](const auto& entry) { return entry.name == name; });
    if (found == table.entries.end()) {
        return std::nullopt;
    }
    return static_cast<std::uint32_t>(found - table.entries.begin());
}

/// Asks for the prefabs among `things`.
void ask_for(ecs::World& world, const Sower& sower, const std::vector<Sown>& things) {
    auto* requests = world.resource<app::SpawnRequests>();
    const auto* table = world.resource<app::FieldTable>();
    if (requests == nullptr || table == nullptr) {
        return;
    }
    const std::array<std::optional<std::uint32_t>, 5> fields{
        field_index(*table, "transform3d.Position.x"),
        field_index(*table, "transform3d.Position.y"),
        field_index(*table, "transform3d.Position.z"),
        field_index(*table, "transform3d.Rotation.yaw"),
        field_index(*table, "model3d.Model.scale")};
    for (const Sown& thing : things) {
        const std::uint32_t prefab = sower.choices[thing.choice].prefab;
        if (sower.choices[thing.choice].model != none || prefab == none) {
            continue;
        }
        const std::array<float, 5> values{thing.position.x, thing.position.y, thing.position.z,
                                          thing.yaw, thing.scale};
        std::vector<std::pair<std::uint32_t, double>> set;
        for (std::size_t i = 0; i < fields.size(); i += 1U) {
            // NOLINTBEGIN(cppcoreguidelines-pro-bounds-constant-array-index): i is below 5.
            const std::optional<std::uint32_t> field = fields[i];
            if (field.has_value()) {
                set.emplace_back(*field, static_cast<double>(values[i]));
            }
            // NOLINTEND(cppcoreguidelines-pro-bounds-constant-array-index)
        }
        requests->spawn_with(prefab, thing.position.x, thing.position.z, std::move(set));
    }
}

/// Draws the copies that are near enough, each in the version for its distance.
void draw_copies(app::Renderer& renderer, const model3d::ModelLevels& levels,
                 const Scatter& scatter, const std::vector<Copy>& copies, Vec3 eye) {
    for (const Copy& copy : copies) {
        const float distance = length(copy.position - eye);
        if (scatter.reach > 0.0F && distance > scatter.reach * (0.8F + (0.2F * copy.keep))) {
            continue;
        }
        app::ModelCommand command;
        command.model = static_cast<int>(levels.at(copy.model, distance, scatter.lod));
        command.transform = copy.transform;
        command.tint = copy.tint;
        renderer.draw_model(command);
    }
}

} // namespace

void sow(ecs::World& world) {
    const auto* ground = world.resource<transform3d::Ground>();
    if (ground == nullptr || ground->reliefs.empty()) {
        return;
    }
    world.each<Scatter, const transform3d::Position>(
        [&](ecs::Entity entity, Scatter& scatter, const transform3d::Position& position) {
            if (scatter.sown) {
                return;
            }
            scatter.sown = true;
            const Sower sower = sower_of(world, entity, scatter, position);
            const bool any = std::ranges::any_of(sower.choices, [](const Choice& choice) {
                return choice.model == none && choice.prefab != none;
            });
            if (any) {
                ask_for(world, sower, sow_things(sower, *ground, grid_of(world, scatter)));
            }
        });
}

void root(ecs::World& world) {
    const auto* ground = world.resource<transform3d::Ground>();
    if (ground == nullptr) {
        return;
    }
    auto* rooted = world.resource<Rooted>();
    if (rooted == nullptr) {
        rooted = &world.insert_resource(Rooted{});
    }
    if (world.resource<transform3d::Obstacles>() == nullptr) {
        world.insert_resource(transform3d::Obstacles{});
    }
    rooted = world.resource<Rooted>();
    auto& obstacles = *world.resource<transform3d::Obstacles>();
    std::vector<std::pair<ecs::Entity, std::uint64_t>> keys;
    world.each<const Scatter, const transform3d::Position>(
        [&](ecs::Entity entity, const Scatter& scatter, const transform3d::Position& position) {
            const Sower sower = sower_of(world, entity, scatter, position);
            const bool any = std::ranges::any_of(
                sower.choices, [](const Choice& choice) { return choice.radius > 0.0F; });
            if (!any) {
                return;
            }
            const std::pair<ecs::Entity, std::uint64_t> key{entity, key_of(sower, ground->version)};
            keys.push_back(key);
            if (std::ranges::find(rooted->keys, key) == rooted->keys.end()) {
                obstacles.set(entity, obstacles_of(sower, sow_things(sower, *ground,
                                                                     grid_of(world, scatter))));
            }
        });
    for (const auto& [entity, key] : rooted->keys) {
        const bool kept = std::ranges::any_of(
            keys, [entity](const auto& known) { return known.first == entity; });
        if (!kept) {
            obstacles.set(entity, {});
        }
    }
    rooted->keys = std::move(keys);
}

void recall(ecs::World& world) {
    // (As the ground they stand on: not in a copy of the world, and met from the first tick on by
    // what walks into them before `root` has run.)
    const auto* time = world.resource<app::Time>();
    if (time != nullptr && time->tick > 0 && world.resource<transform3d::Obstacles>() == nullptr) {
        root(world);
    }
}

void draw(ecs::World& world) {
    auto* backend = world.resource<app::RenderBackend>();
    const auto* ground = world.resource<transform3d::Ground>();
    if (backend == nullptr || ground == nullptr) {
        return;
    }
    auto* all = world.resource<AllGrown>();
    if (all == nullptr) {
        all = &world.insert_resource(AllGrown{});
    }
    const model3d::ModelLevels& levels = model3d::ModelLevels::of(world);
    const auto* view = world.resource<app::View3D>();
    const Vec3 eye = view == nullptr ? Vec3{} : view->eye;
    std::erase_if(all->scatters, [&world](const Grown& grown) {
        return !world.is_alive(grown.entity) || !world.has<Scatter>(grown.entity);
    });
    world.each<const Scatter, const transform3d::Position>(
        [&](ecs::Entity entity, const Scatter& scatter, const transform3d::Position& position) {
            if (world.has<transform2d::Hidden>(entity)) {
                return;
            }
            const Sower sower = sower_of(world, entity, scatter, position);
            const std::uint64_t key = key_of(sower, ground->version);
            auto grown = std::ranges::find_if(
                all->scatters, [entity](const Grown& known) { return known.entity == entity; });
            if (grown == all->scatters.end()) {
                all->scatters.push_back(Grown{entity, 0U, {}});
                grown = all->scatters.end() - 1;
            }
            if (grown->key != key) {
                grown->key = key;
                grown->copies =
                    copies_of(sower, sow_things(sower, *ground, grid_of(world, scatter)));
            }
            draw_copies(backend->renderer(), levels, scatter, grown->copies, eye);
        });
}

} // namespace ge::mod::scatter3d
