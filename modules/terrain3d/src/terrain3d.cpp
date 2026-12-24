#include "ge/app/grid.hpp"
#include "ge/app/made_models.hpp"
#include "ge/app/render.hpp"
#include "ge/core/hash.hpp"
#include "ge/core/height_field.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/core/state.hpp"
#include "ge/ecs/entity.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/terrain3d/terrain3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/ground.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "relief.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <optional>
#include <string>
#include <utility>
#include <vector>

namespace ge::mod::terrain3d {

namespace {

/// What every relief was made from, as one number: the same, nothing to do. A resource.
struct Raised {
    static constexpr AfterLoad after_load = AfterLoad::Remade;

    std::uint64_t key = 0;
    bool done = false;

    void hash(Hasher& /*hasher*/) const noexcept {}
};

/// Which way an entity is turned around the vertical, in radians: by its Rotation, or else (a part
/// held to something turned) by its Orientation.
float yaw_of(const ecs::World& world, ecs::Entity entity) {
    if (const auto* rotation = world.get<transform3d::Rotation>(entity); rotation != nullptr) {
        return radians(rotation->yaw);
    }
    const Vec3 right = rotate(transform3d::orientation_of(world, entity), {1.0F, 0.0F, 0.0F});
    return math::atan2(-right.z, right.x);
}

/// The Shapes that have an effect, in the order they apply.
std::vector<PlacedShape> shapes_of(ecs::World& world) {
    std::vector<PlacedShape> shapes;
    world.each<const Shape, const transform3d::Position>(
        [&](ecs::Entity entity, const Shape& shape, const transform3d::Position& position) {
            if (world.has<transform2d::Disabled>(entity)) {
                return;
            }
            const float yaw = yaw_of(world, entity);
            // Its height counts only if it is asked for: what moves up and down for something
            // else does not make the ground again.
            const float y = shape.from_self ? position.y : 0.0F;
            shapes.push_back(
                PlacedShape{shape, position.x, y, position.z, math::cos(yaw), math::sin(yaw)});
        });
    std::ranges::stable_sort(shapes, [](const PlacedShape& a, const PlacedShape& b) {
        return a.shape.order < b.shape.order;
    });
    return shapes;
}

struct Wanted {
    ecs::Entity entity;
    Terrain terrain;
    Vec3 center;
};

std::vector<Wanted> terrains_of(ecs::World& world) {
    std::vector<Wanted> wanted;
    world.each<const Terrain, const transform3d::Position>(
        [&](ecs::Entity entity, const Terrain& terrain, const transform3d::Position& position) {
            wanted.push_back(Wanted{entity, terrain, transform3d::vec(position)});
        });
    return wanted;
}

std::uint64_t key_of(const std::vector<Wanted>& terrains, const std::vector<PlacedShape>& shapes) {
    Hasher hasher;
    for (const Wanted& wanted : terrains) {
        hasher.add(wanted.entity.index());
        hasher.add(wanted.entity.generation());
        hasher.add(wanted.terrain);
        hasher.add(wanted.center.x);
        hasher.add(wanted.center.y);
        hasher.add(wanted.center.z);
    }
    for (const PlacedShape& placed : shapes) {
        hasher.add(placed.shape);
        hasher.add(placed.x);
        hasher.add(placed.y);
        hasher.add(placed.z);
        hasher.add(placed.cos_yaw);
        hasher.add(placed.sin_yaw);
    }
    return hasher.value();
}

/// A relief as it was last drawn: its pieces, each a model of the renderer.
struct DrawnRelief {
    ecs::Entity entity;
    std::shared_ptr<const HeightField> field;
    std::uint64_t paint = 0; ///< What its colours were made from.
    float base = 0.0F;
    std::vector<Piece> pieces;
    std::vector<int> models; ///< One a piece.
};

struct DrawnReliefs {
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    std::vector<DrawnRelief> reliefs;

    void hash(Hasher& /*hasher*/) const noexcept {}
};

/// Whether a piece and what touches it (its soft corners lean with it) are the same in both fields.
bool same_piece(const HeightField& a, const HeightField& b, const Piece& piece) {
    if (a.columns() != b.columns() || a.rows() != b.rows() || a.cell() != b.cell()) {
        return false;
    }
    const std::size_t last_row = std::min(piece.row + piece.rows + 1U, a.rows() - 1U);
    const std::size_t last_column = std::min(piece.column + piece.columns + 1U, a.columns() - 1U);
    for (std::size_t row = piece.row == 0U ? 0U : piece.row - 1U; row <= last_row; row += 1U) {
        for (std::size_t column = piece.column == 0U ? 0U : piece.column - 1U;
             column <= last_column; column += 1U) {
            if (!(a.point(column, row) == b.point(column, row))) {
                return false;
            }
        }
    }
    return true;
}

std::vector<Layer> layers_of(ecs::World& world) {
    std::vector<Layer> layers;
    world.each<const Layer>(
        [&](ecs::Entity /*entity*/, const Layer& layer) { layers.push_back(layer); });
    std::ranges::stable_sort(layers,
                             [](const Layer& a, const Layer& b) { return a.order < b.order; });
    return layers;
}

/// Makes again the pieces of `drawn` that are not those of `field` any more.
void refresh(ecs::World& world, app::Renderer& renderer, DrawnRelief& drawn,
             std::shared_ptr<const HeightField> field, const Terrain& terrain, float base,
             const std::vector<Layer>& layers, std::uint64_t paint) {
    if (drawn.field == field && drawn.paint == paint) {
        return;
    }
    const std::vector<Piece> pieces = pieces_of(*field, terrain.tile);
    const bool repaint = drawn.field == nullptr || drawn.paint != paint || drawn.base != base ||
                         pieces.size() != drawn.pieces.size();
    while (drawn.models.size() > pieces.size()) {
        app::MadeModels::give_back(world, drawn.models.back());
        drawn.models.pop_back();
    }
    while (drawn.models.size() < pieces.size()) {
        drawn.models.push_back(app::MadeModels::take(world));
    }
    for (std::size_t i = 0; i < pieces.size(); i += 1U) {
        if (!repaint && same_piece(*drawn.field, *field, pieces[i])) {
            continue;
        }
        std::string error;
        static_cast<void>(renderer.load_model(drawn.models[i],
                                              std::make_shared<const app::ModelData>(make_piece(
                                                  *field, pieces[i], base, layers, terrain.seed)),
                                              error));
    }
    drawn.pieces = pieces;
    drawn.field = std::move(field);
    drawn.paint = paint;
    drawn.base = base;
}

} // namespace

void raise_ground(ecs::World& world) {
    auto* raised = world.resource<Raised>();
    if (raised == nullptr) {
        raised = &world.insert_resource(Raised{});
    }
    const std::vector<Wanted> terrains = terrains_of(world);
    const std::vector<PlacedShape> shapes = shapes_of(world);
    const std::uint64_t key = key_of(terrains, shapes);
    if (raised->done && raised->key == key) {
        return;
    }
    raised->done = true;
    raised->key = key;
    auto* ground = world.resource<transform3d::Ground>();
    if (ground == nullptr) {
        ground = &world.insert_resource(transform3d::Ground{});
    }
    const auto* grids = world.resource<app::NumberGrids>();
    ground->reliefs.clear();
    ground->version += 1U;
    for (const Wanted& wanted : terrains) {
        const app::NumberGrid* grid = grids == nullptr ? nullptr : grids->find(wanted.terrain.grid);
        ground->reliefs.push_back(
            {wanted.entity, std::make_shared<const HeightField>(
                                make_relief(wanted.terrain, wanted.center, grid, shapes))});
    }
}

void recall(ecs::World& world) {
    // (A new game raises its ground during its first tick. One taken up again stood on it already,
    // and a copy of the world does not hold it: whatever asks for it first must find it.)
    const auto* time = world.resource<app::Time>();
    if (time != nullptr && time->tick > 0 && world.resource<transform3d::Ground>() == nullptr) {
        raise_ground(world);
    }
}

void stand(ecs::World& world) {
    std::vector<std::pair<ecs::Entity, transform3d::Orientation>> unturned;
    world.each<const OnGround, transform3d::Position>([&](ecs::Entity entity, const OnGround& on,
                                                          transform3d::Position& position) {
        const std::optional<float> height =
            transform3d::ground_height(world, position.x, position.z);
        if (!height.has_value()) {
            return;
        }
        position.y = *height + on.offset;
        if (on.lean <= 0.0F) {
            return;
        }
        const auto* rotation = world.get<transform3d::Rotation>(entity);
        const Quat own = rotation == nullptr
                             ? Quat{}
                             : Quat::euler_degrees(rotation->yaw, rotation->pitch, rotation->roll);
        const Quat leaning = lean_towards(transform3d::ground_normal(world, position.x, position.z),
                                          std::min(on.lean, 1.0F)) *
                             own;
        const transform3d::Orientation turned{leaning.x, leaning.y, leaning.z, leaning.w};
        if (auto* now = world.get<transform3d::Orientation>(entity); now != nullptr) {
            *now = turned;
        } else {
            unturned.emplace_back(entity, turned);
        }
    });
    for (const auto& [entity, turned] : unturned) {
        static_cast<void>(world.insert(entity, turned));
    }
}

void draw(ecs::World& world) {
    auto* backend = world.resource<app::RenderBackend>();
    const auto* ground = world.resource<transform3d::Ground>();
    if (backend == nullptr || ground == nullptr) {
        return;
    }
    auto* memory = world.resource<DrawnReliefs>();
    if (memory == nullptr) {
        if (ground->reliefs.empty()) {
            return;
        }
        memory = &world.insert_resource(DrawnReliefs{});
    }
    app::Renderer& renderer = backend->renderer();
    // The reliefs that are gone give their models back.
    std::erase_if(memory->reliefs, [&](const DrawnRelief& drawn) {
        if (ground->of(drawn.entity) != nullptr) {
            return false;
        }
        for (const int model : drawn.models) {
            app::MadeModels::give_back(world, model);
        }
        return true;
    });
    const std::vector<Layer> layers = layers_of(world);
    Hasher layers_hash;
    for (const Layer& layer : layers) {
        layers_hash.add(layer);
    }
    for (const transform3d::Ground::Relief& relief : ground->reliefs) {
        const auto* terrain = world.get<Terrain>(relief.entity);
        const auto* position = world.get<transform3d::Position>(relief.entity);
        if (terrain == nullptr || position == nullptr ||
            world.has<transform2d::Hidden>(relief.entity)) {
            continue;
        }
        const auto same = [&relief](const DrawnRelief& drawn) {
            return drawn.entity == relief.entity;
        };
        auto drawn = std::ranges::find_if(memory->reliefs, same);
        if (drawn == memory->reliefs.end()) {
            memory->reliefs.push_back(DrawnRelief{relief.entity, nullptr, 0U, 0.0F, {}, {}});
            drawn = memory->reliefs.end() - 1;
        }
        Hasher paint = layers_hash;
        paint.add(terrain->seed);
        paint.add(terrain->tile);
        refresh(world, renderer, *drawn, relief.field, *terrain, position->y, layers,
                paint.value());
        for (std::size_t i = 0; i < drawn->pieces.size(); i += 1U) {
            app::ModelCommand command;
            command.model = drawn->models[i];
            command.transform =
                Mat4::compose(origin_of(*drawn->field, drawn->pieces[i], drawn->base), Quat{},
                              Vec3{1.0F, 1.0F, 1.0F});
            renderer.draw_model(command);
        }
    }
}

} // namespace ge::mod::terrain3d
