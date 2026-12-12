#pragma once

#include "ge/ecs/world.hpp"

#include "ge/mod/plant2d/plant2d.gen.hpp"

#include <cstdint>
#include <utility>
#include <vector>

namespace ge::mod::plant2d {

/// What a piece of a plant is made of: wood (the stem, a limb, a root), a mass of foliage (or a
/// cap), a single leaf (or leaflet), a knot in the wood, something that glows (a fruit, a spot).
enum class Matter : std::uint8_t { wood = 0, foliage = 1, leaf = 2, knot = 3, glow = 4 };

/// A piece of a plant: a straight stroke from (x0, y0), w0 wide, to (x1, y1), w1 wide, its ends
/// round (a disc when both ends are one point). Units of the world, from the plant's foot (y grows
/// downwards: the plant is above 0).
struct Stroke {
    float x0 = 0.0F;
    float y0 = 0.0F;
    float w0 = 0.0F;
    float x1 = 0.0F;
    float y1 = 0.0F;
    float w1 = 0.0F;
    Matter matter = Matter::wood;
    std::uint16_t limb = 1; ///< The limb it belongs to (Shape::limbs; 1: the stem, its roots).
};

/// A limb of a plant (a branch, a twig, a frond): the one it grows out of (0: none, the stem), and
/// where it joins it, `width` units wide (from the plant's foot).
struct Limb {
    std::uint16_t parent = 0;
    float x = 0.0F;
    float y = 0.0F;
    float width = 0.0F;
};

/// The shape of a plant: its strokes, and the box around them (from its foot).
struct Shape {
    std::vector<Stroke> strokes;
    float left = 0.0F;
    float top = 0.0F;
    float right = 0.0F;
    float bottom = 0.0F;
    float height = 0.0F; ///< How tall it grew (over its foot), and how wide its stem is there.
    float girth = 0.0F;
    bool big = false;
    float depth = 0.0F; ///< How deep its roots go under its foot (it fades down to there).
    float sink = 0.0F;  ///< How deep its foot goes on under it, whole (it fades below that).
    std::vector<Limb> limbs{Limb{}, Limb{}}; ///< By number: 0 is none, 1 the stem.
    /// What ties its leaves to their limb where they do not touch it (a mass of foliage over the
    /// end of its limb, leaves around it): lines not drawn, that only hold its cells together.
    std::vector<Stroke> ties;
};

/// The shape `plant` grows into from `seed`: the same every time for the same numbers.
[[nodiscard]] Shape grow_shape(const Plant& plant, std::uint32_t seed);

/// The picture of a shape at `pixels` pixels a unit: columns by rows pixels (a pixel clear all
/// round), its top-left corner at (left, top) from the plant's foot, `unit` units a pixel.
struct Box {
    int columns = 1;
    int rows = 1;
    float left = 0.0F;
    float top = 0.0F;
    float unit = 1.0F;
};

[[nodiscard]] Box box_of(const Shape& shape, float pixels) noexcept;

/// How much of a point (x, y) from the plant's foot a stroke covers, `blur` units soft at its
/// edge: 1 inside, 0 away from it.
[[nodiscard]] float coverage(const Stroke& stroke, float x, float y, float blur) noexcept;

/// The stretch of the row at height y (from, to) that the stroke comes within reach of: the only
/// places where its coverage may not be 0 (from > to: none).
[[nodiscard]] std::pair<float, float> row_span(const Stroke& stroke, float y, float reach) noexcept;

/// Whether pictures of plants are still being painted away from the frame (they are shown in a
/// later frame once done).
[[nodiscard]] bool painting(ecs::World& world);

} // namespace ge::mod::plant2d
