#pragma once

#include "ge/core/hash.hpp"
#include "ge/core/state.hpp"
#include "ge/ecs/entity.hpp"

#include <cstddef>
#include <cstdint>
#include <vector>

namespace ge::ecs {

/// Hands out entity handles and recycles their slots with a new generation.
class EntityAllocator {
public:
    /// Returns a live entity, reusing a freed slot when one exists.
    [[nodiscard]] Entity allocate();

    /// Frees the entity's slot. Returns false if the handle was already stale.
    bool release(Entity entity);

    /// Whether the handle refers to a live entity.
    [[nodiscard]] bool contains(Entity entity) const noexcept;

    /// Number of live entities.
    [[nodiscard]] std::size_t size() const noexcept { return generations_.size() - free_.size(); }

    /// Snapshot of every live entity, ordered by slot index.
    [[nodiscard]] std::vector<Entity> alive() const;

    /// Hashes every slot's generation and liveness, and the free list in order
    /// (it decides which slot the next entity gets).
    void hash(Hasher& hasher) const;

    /// Writes every slot as it is: a handle, and a link kept in a component, stay right in the
    /// allocator read back, and the next entities get the same slots.
    void save(StateWriter& writer) const;

    /// Takes the slots `save` wrote; the reader fails when they do not hold together.
    void load(StateReader& reader);

    /// The live entity in slot `index`, or the null entity.
    [[nodiscard]] Entity at(std::uint32_t index) const noexcept {
        return index < alive_.size() && alive_[index] != 0 ? Entity{index, generations_[index]}
                                                           : Entity{};
    }

private:
    std::vector<std::uint32_t> generations_;
    std::vector<std::uint8_t> alive_;
    std::vector<std::uint32_t> free_;
};

} // namespace ge::ecs
