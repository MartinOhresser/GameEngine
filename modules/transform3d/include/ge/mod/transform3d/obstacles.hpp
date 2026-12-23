#pragma once

// Things that stand in the 3D world without being entities of their own (trees sown by thousands,
// rocks, posts): a module that places them publishes here how wide and how tall they are, under
// the entity they belong to, and those that stop bodies or look along lines ask what is near.
// Header only.

#include "ge/core/hash.hpp"
#include "ge/core/math3d.hpp"
#include "ge/core/state.hpp"
#include "ge/ecs/entity.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <utility>
#include <vector>

namespace ge::mod::transform3d {

/// An upright rounded thing: all that is within `radius` of a vertical segment, `reach` above and
/// below its centre (0: a ball).
struct Obstacle {
    Vec3 center;
    float radius = 0.0F;
    float reach = 0.0F;
};

/// The obstacles of the world. A resource made again from the components of its entities whenever
/// they change: it takes no part in the fingerprint.
struct Obstacles {
    static constexpr AfterLoad after_load = AfterLoad::Remade;

    /// Those of one entity, sorted by the square of the world they are in.
    class Group {
    public:
        Group() = default;
        Group(ecs::Entity owner, const std::vector<Obstacle>& things) : owner_(owner) {
            std::vector<std::pair<std::uint64_t, Obstacle>> placed;
            placed.reserve(things.size());
            for (const Obstacle& thing : things) {
                placed.emplace_back(square_of(row_of(thing.center.z), row_of(thing.center.x)),
                                    thing);
                widest_ = std::max(widest_, thing.radius);
            }
            std::ranges::stable_sort(placed, {}, [](const auto& entry) { return entry.first; });
            for (const auto& [square, thing] : placed) {
                squares_.push_back(square);
                things_.push_back(thing);
            }
        }

        [[nodiscard]] ecs::Entity owner() const noexcept { return owner_; }
        [[nodiscard]] const std::vector<Obstacle>& things() const noexcept { return things_; }

        /// Calls `visit(index, obstacle)` for every obstacle that may reach into the rectangle
        /// from (`low_x`, `low_z`) to (`high_x`, `high_z`), seen from above: a few more than those
        /// that do, always in the same order.
        template <typename Visit>
        void near(float low_x, float low_z, float high_x, float high_z, Visit visit) const {
            if (things_.empty()) {
                return;
            }
            const std::uint32_t first = row_of(low_x - widest_);
            const std::uint32_t last = row_of(high_x + widest_);
            // No further than the rows there are, however long the rectangle.
            const auto low_row = static_cast<std::uint32_t>(squares_.front() >> 32U);
            const auto high_row = static_cast<std::uint32_t>(squares_.back() >> 32U);
            const std::uint32_t end = std::min(row_of(high_z + widest_), high_row);
            for (std::uint32_t row = std::max(row_of(low_z - widest_), low_row); row <= end;
                 row += 1U) {
                const auto from = std::ranges::lower_bound(squares_, square_of(row, first));
                const auto to = std::ranges::upper_bound(squares_, square_of(row, last));
                for (auto at = from; at < to; at += 1) {
                    const auto index = static_cast<std::size_t>(at - squares_.begin());
                    visit(index, things_[index]);
                }
            }
        }

    private:
        /// The squares are this wide.
        static constexpr float side = 4.0F;

        /// The row (or the column) of a place, counted from far on the negative side.
        [[nodiscard]] static std::uint32_t row_of(float place) noexcept {
            constexpr float half = 1048576.0F;
            return static_cast<std::uint32_t>(
                std::clamp(std::floor(place / side) + half, 0.0F, 2.0F * half));
        }

        [[nodiscard]] static std::uint64_t square_of(std::uint32_t row,
                                                     std::uint32_t column) noexcept {
            return (static_cast<std::uint64_t>(row) << 32U) | column;
        }

        ecs::Entity owner_;
        float widest_ = 0.0F;
        std::vector<std::uint64_t> squares_; ///< Of each of `things_`.
        std::vector<Obstacle> things_;
    };

    std::vector<Group> groups;

    /// The obstacles of `owner`, or null.
    [[nodiscard]] const Group* of(ecs::Entity owner) const noexcept {
        const auto found = std::ranges::find_if(
            groups, [owner](const Group& group) { return group.owner() == owner; });
        return found == groups.end() ? nullptr : &*found;
    }

    /// Replaces the obstacles of `owner`; without any, it is forgotten.
    void set(ecs::Entity owner, const std::vector<Obstacle>& things) {
        std::erase_if(groups, [owner](const Group& group) { return group.owner() == owner; });
        if (!things.empty()) {
            groups.emplace_back(owner, things);
        }
    }

    void hash(Hasher& /*hasher*/) const noexcept {}
};

} // namespace ge::mod::transform3d
