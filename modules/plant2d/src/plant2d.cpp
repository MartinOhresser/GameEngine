#include "ge/core/random.hpp"
#include "ge/mod/plant2d/plant2d.gen.hpp"
#include "ge/mod/plant2d/shape.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"

#include <algorithm>
#include <cstdint>

namespace ge::mod::plant2d {

void grow(ecs::World& world) {
    world.each<Plant>([&world](ecs::Entity entity, Plant& plant) {
        if (plant.seed == 0U) {
            auto* random = world.resource<Random>();
            plant.seed = random != nullptr ? std::max(random->next_u32(), 1U) : 1U;
        }
        if (plant.grown == plant.seed) {
            return;
        }
        const Shape shape = grow_shape(plant, plant.seed);
        plant.grown = plant.seed;
        plant.width = shape.right - shape.left;
        plant.tall = shape.height;
        plant.big = shape.big;
        // Its sprite shows its picture: as big as it, its foot on the Position.
        if (auto* sprite = world.get<sprite2d::Sprite>(entity); sprite != nullptr) {
            const Box box = box_of(shape, plant.pixels);
            sprite->width = static_cast<float>(box.columns) * box.unit;
            sprite->height = static_cast<float>(box.rows) * box.unit;
            sprite->pivot_x = -box.left / sprite->width;
            sprite->pivot_y = -box.top / sprite->height;
        }
    });
}

} // namespace ge::mod::plant2d
