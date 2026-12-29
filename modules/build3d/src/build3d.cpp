#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/spawn.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/core/random.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/build3d/build3d.gen.hpp"
#include "ge/mod/collision3d/query.hpp"
#include "ge/mod/reserve/stock.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/ground.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <optional>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::mod::build3d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

/// Why a plan may not stand where it is (Builder.why).
constexpr std::uint32_t fine = 0;
constexpr std::uint32_t no_ground = 1;
constexpr std::uint32_t too_uneven = 2;
constexpr std::uint32_t no_room = 3;
constexpr std::uint32_t too_close = 4;
constexpr std::uint32_t too_far = 5;
constexpr std::uint32_t none_left = 6;
constexpr std::uint32_t no_mount = 7;
constexpr std::uint32_t mounted = 8;

/// The actions of the game and the length of a tick.
struct Tools {
    app::Actions* actions = nullptr;
    const app::ActionNames* names = nullptr;
    float step = 0.0F;

    [[nodiscard]] bool ready() const { return actions != nullptr && names != nullptr; }

    [[nodiscard]] bool pressed(std::uint32_t action) const {
        return action < names->names.size() && actions->pressed(names->names[action]);
    }

    [[nodiscard]] bool down(std::uint32_t action) const {
        return action < names->names.size() && actions->down(names->names[action]);
    }

    /// How far an action is held one way: a wheel that turns the other way counts for nothing.
    [[nodiscard]] float push(std::uint32_t action) const {
        return action < names->names.size() ? std::max(actions->value(names->names[action]), 0.0F)
                                            : 0.0F;
    }

    /// 1 on the tick an action is pushed that way, else 0.
    [[nodiscard]] float notch(std::uint32_t action) const {
        return pressed(action) && push(action) > 0.0F ? 1.0F : 0.0F;
    }

    void raise(std::uint32_t action) const {
        if (action < names->names.size()) {
            actions->raise(names->names[action]);
        }
    }
};

Tools tools_of(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    return {world.resource<app::Actions>(), world.resource<app::ActionNames>(),
            time == nullptr ? 0.0F : time->fixed_delta};
}

/// The nearest entity with a T: `entity` itself, or what it belongs to.
template <typename T>
ecs::Entity holder_of(const ecs::World& world, ecs::Entity entity) {
    // A chain of owners is short; a loop of them must not hang the game.
    for (int i = 0; i < 8 && !entity.is_null() && world.is_alive(entity); i += 1) {
        if (world.has<T>(entity)) {
            return entity;
        }
        const auto* owner = world.get<transform2d::Owner>(entity);
        entity = owner == nullptr ? ecs::Entity{} : ecs::Entity::from_link(owner->entity);
    }
    return {};
}

/// Where an entity is and which way it faces (its -Z); nothing without a Position.
struct Gaze {
    Vec3 from;
    Vec3 way;
};

std::optional<Gaze> gaze_of(const ecs::World& world, ecs::Entity entity) {
    const auto* at = world.get<transform3d::Position>(entity);
    if (at == nullptr) {
        return std::nullopt;
    }
    return Gaze{transform3d::vec(*at),
                rotate(transform3d::orientation_of(world, entity), {0.0F, 0.0F, -1.0F})};
}

// ---------------------------------------------------------------------- where a plan may stand

/// A rectangle of ground, turned.
struct Plot {
    Vec3 middle;
    float yaw = 0.0F;
    float width = 0.0F;
    float depth = 0.0F;

    [[nodiscard]] Vec3 right() const {
        return {math::cos(radians(yaw)), 0.0F, -math::sin(radians(yaw))};
    }

    [[nodiscard]] Vec3 back() const {
        return {math::sin(radians(yaw)), 0.0F, math::cos(radians(yaw))};
    }

    [[nodiscard]] std::array<Vec3, 4> corners() const {
        const Vec3 x = right() * (width * 0.5F);
        const Vec3 z = back() * (depth * 0.5F);
        return {middle + x + z, middle + x - z, middle - x - z, middle - x + z};
    }
};

/// How far a set of points goes along `axis`.
template <typename Points>
std::pair<float, float> extent(const Points& points, Vec3 axis) {
    float low = dot(points[0], axis);
    float high = low;
    for (const Vec3 point : points) {
        low = std::min(low, dot(point, axis));
        high = std::max(high, dot(point, axis));
    }
    return {low, high};
}

/// Whether the shadows of two sets of points on the axis are apart by more than `gap`.
template <typename A, typename B>
bool apart(const A& a, const B& b, Vec3 axis, float gap) {
    const auto [a_low, a_high] = extent(a, axis);
    const auto [b_low, b_high] = extent(b, axis);
    // As much as touching (a wall against a wall) is apart.
    return a_low >= b_high + gap - 1e-3F || b_low >= a_high + gap - 1e-3F;
}

/// The eight corners of a box.
std::array<Vec3, 8> corners_of(const collision3d::Shape& box) {
    std::array<Vec3, 8> corners{};
    for (std::size_t i = 0; i < corners.size(); i += 1) {
        const Vec3 local{(i & 1U) != 0U ? box.half.x : -box.half.x,
                         (i & 2U) != 0U ? box.half.y : -box.half.y,
                         (i & 4U) != 0U ? box.half.z : -box.half.z};
        corners.at(i) = box.center + rotate(box.orientation, local);
    }
    return corners;
}

/// Whether two plots of ground are closer than `gap`.
bool overlaps(const Plot& plot, const Plot& other, float gap) {
    const auto a = plot.corners();
    const auto b = other.corners();
    const std::array<Vec3, 4> axes = {plot.right(), plot.back(), other.right(), other.back()};
    return std::ranges::none_of(axes, [&](Vec3 axis) { return apart(a, b, axis, gap); });
}

/// Whether a shape goes over the plot between the heights `low` and `high`.
bool stands_on(const collision3d::Shape& shape, const Plot& plot, float low, float high) {
    const std::array<Vec3, 4> ground = plot.corners();
    if (!shape.box) {
        const float tall = shape.reach + shape.radius;
        if (shape.center.y + tall <= low || shape.center.y - tall >= high) {
            return false;
        }
        const Vec3 to = shape.center - plot.middle;
        const float x = std::max(std::abs(dot(to, plot.right())) - (plot.width * 0.5F), 0.0F);
        const float z = std::max(std::abs(dot(to, plot.back())) - (plot.depth * 0.5F), 0.0F);
        return math::hypot(x, z) < shape.radius;
    }
    const std::array<Vec3, 8> box = corners_of(shape);
    const auto [bottom, top] = extent(box, {0.0F, 1.0F, 0.0F});
    if (top <= low || bottom >= high || apart(ground, box, plot.right(), 0.0F) ||
        apart(ground, box, plot.back(), 0.0F)) {
        return false;
    }
    const std::array<Vec3, 3> edges = {rotate(shape.orientation, {1.0F, 0.0F, 0.0F}),
                                       rotate(shape.orientation, {0.0F, 1.0F, 0.0F}),
                                       rotate(shape.orientation, {0.0F, 0.0F, 1.0F})};
    return std::ranges::none_of(edges, [&](Vec3 edge) {
        const Vec3 axis{-edge.z, 0.0F, edge.x};
        return dot(axis, axis) > 1e-6F && apart(ground, box, normalize(axis), 0.0F);
    });
}

/// A body that moves by itself is not ground.
bool is_ground(const ecs::World& world, ecs::Entity entity) {
    return world.has<collision3d::Solid>(entity) && !world.has<transform3d::Velocity>(entity) &&
           holder_of<Site>(world, entity).is_null();
}

/// The ground under a point, no more than `drop` below it.
std::optional<collision3d::RayHit> ground_under(const ecs::World& world, Vec3 from, float drop) {
    return collision3d::raycast(world, from, {0.0F, -1.0F, 0.0F}, drop,
                                [&](ecs::Entity entity) { return is_ground(world, entity); });
}

/// The ground under a plot: how high it is, and what it is made of.
struct Footing {
    float low = std::numeric_limits<float>::max();
    float high = std::numeric_limits<float>::lowest();
    bool whole = true; ///< There is ground under every point looked at.
    std::vector<ecs::Entity> grounds;

    void add(float height) {
        low = std::min(low, height);
        high = std::max(high, height);
    }
};

/// How high the reliefs that are ground go at a point; nothing where there is none.
std::optional<float> relief_at(const ecs::World& world, Vec3 at) {
    const auto* ground = world.resource<transform3d::Ground>();
    std::optional<float> highest;
    if (ground == nullptr) {
        return highest;
    }
    for (const transform3d::Ground::Relief& relief : ground->reliefs) {
        const std::optional<float> height = relief.field->height(at.x, at.z);
        if (height && is_ground(world, relief.entity)) {
            highest = std::max(highest.value_or(*height), *height);
        }
    }
    return highest;
}

/// Looks at a relief all over the plot, about every half unit: between the corners there may be a
/// hump or a hollow, which boxes do not have.
void look_over_relief(const ecs::World& world, const Plot& plot, bool covered, Footing& footing) {
    const auto steps = [](float size) {
        constexpr float spacing = 0.5F;
        constexpr float most = 16.0F;
        return static_cast<int>(std::clamp(std::ceil(size / spacing), 1.0F, most));
    };
    const int across = steps(plot.width);
    const int along = steps(plot.depth);
    // From -0.5 to 0.5: a share of the plot, from its middle.
    const auto share = [](int step, int all) {
        return (static_cast<float>(step) / static_cast<float>(all)) - 0.5F;
    };
    for (int i = 0; i <= across; i += 1) {
        for (int j = 0; j <= along; j += 1) {
            const Vec3 at = plot.middle + (plot.right() * (plot.width * share(i, across))) +
                            (plot.back() * (plot.depth * share(j, along)));
            const std::optional<float> height = relief_at(world, at);
            // Under a floor that covers the plot, only what comes out of it counts.
            if (height && (!covered || *height > footing.high)) {
                footing.add(*height);
            }
        }
    }
}

Footing footing_of(const ecs::World& world, const Plot& plot, float uneven) {
    Footing footing;
    const float above = uneven + 0.5F;
    bool covered = false; // by something else than a relief
    const auto look = [&](Vec3 at) {
        const auto met = ground_under(world, at + Vec3{0.0F, above, 0.0F}, (2.0F * above) + 1.0F);
        // A relief is known even where it goes above the eye, or far below it.
        const std::optional<float> relief = relief_at(world, at);
        if (met) {
            footing.grounds.push_back(met->entity);
        }
        if (relief && (!met || *relief >= met->point.y - 1e-3F)) {
            footing.add(*relief);
        } else if (met) {
            covered = true;
            footing.add(met->point.y);
        } else {
            footing.whole = false;
        }
    };
    look(plot.middle);
    for (const Vec3 corner : plot.corners()) {
        look(corner);
    }
    if (footing.whole) {
        look_over_relief(world, plot, covered, footing);
    }
    return footing;
}

/// Whether something is in the way of a plan over the plot, from just above the ground up.
bool blocked(const ecs::World& world, const Plot& plot, const Plan& plan, const Footing& footing) {
    bool found = false;
    const float low = footing.high + 0.05F;
    const float high = std::max(plot.middle.y + plan.height, low + 0.05F);
    const std::array<Vec3, 4> corners = plot.corners();
    const auto [west, east] = extent(corners, {1.0F, 0.0F, 0.0F});
    const auto [north, south] = extent(corners, {0.0F, 0.0F, 1.0F});
    world.each<const transform3d::Position>(
        [&](ecs::Entity entity, const transform3d::Position& /*at*/) {
            const bool body =
                world.has<collision3d::Solid>(entity) || world.has<transform3d::Velocity>(entity);
            if (found || !body || !collision3d::takes_part(world, entity) ||
                std::ranges::find(footing.grounds, entity) != footing.grounds.end()) {
                return;
            }
            const auto shape = collision3d::shape_of(world, entity);
            found = shape.has_value() && stands_on(*shape, plot, low, high);
            // What a Scatter sowed there: its trees, its rocks.
            if (const auto* sown = collision3d::obstacles_of(world, entity); sown != nullptr) {
                sown->near(west, north, east, south,
                           [&](std::size_t /*index*/, const transform3d::Obstacle& thing) {
                               found = found ||
                                       stands_on(collision3d::shape_of(thing), plot, low, high);
                           });
            }
        });
    return found;
}

/// Whether ground a Footprint takes lies under the plot.
bool taken(ecs::World& world, const Plot& plot, const Plan& plan) {
    bool found = false;
    world.each<const Footprint, const transform3d::Position>(
        [&](ecs::Entity entity, const Footprint& print, const transform3d::Position& at) {
            const float above = at.y - plot.middle.y;
            if (found || above > plan.height || above < -(plan.uneven + 0.5F) ||
                world.has<transform2d::Hidden>(entity) ||
                world.has<transform2d::Disabled>(entity)) {
                return;
            }
            const auto* turned = world.get<transform3d::Rotation>(entity);
            found = overlaps(plot,
                             Plot{transform3d::vec(at), turned == nullptr ? 0.0F : turned->yaw,
                                  print.width, print.depth},
                             0.0F);
        });
    return found;
}

/// Whether another Site is closer than `gap`.
bool crowded(ecs::World& world, const Plot& plot, float gap) {
    bool found = false;
    world.each<const Site, const transform3d::Position>(
        [&](ecs::Entity entity, const Site& site, const transform3d::Position& at) {
            const auto* turned = world.get<transform3d::Rotation>(entity);
            const Plot other{transform3d::vec(at), turned == nullptr ? 0.0F : turned->yaw,
                             site.width, site.depth};
            found = found || overlaps(plot, other, gap);
        });
    return found;
}

/// Whether what the plan must be near is too far.
bool is_far(ecs::World& world, const Plot& plot, const Plan& plan) {
    if (plan.near == none) {
        return false;
    }
    bool close = false;
    world.each<const tag::Tag, const transform3d::Position>(
        [&](ecs::Entity /*entity*/, const tag::Tag& name, const transform3d::Position& at) {
            close = close ||
                    (name.tag == plan.near &&
                     math::hypot(at.x - plot.middle.x, at.z - plot.middle.z) <= plan.near_range);
        });
    return !close;
}

/// Why the plan may not stand on the plot; puts the plot at the height of its ground.
std::uint32_t judge(ecs::World& world, Plot& plot, const Plan& plan) {
    const Footing footing = footing_of(world, plot, plan.uneven);
    if (!footing.whole) {
        return no_ground;
    }
    plot.middle.y = math::lerp(footing.low, footing.high, std::clamp(plan.stand, 0.0F, 1.0F));
    if (footing.high - footing.low > plan.uneven) {
        return too_uneven;
    }
    if (crowded(world, plot, std::max(plan.gap, 0.0F))) {
        return too_close;
    }
    if (blocked(world, plot, plan, footing) || taken(world, plot, plan)) {
        return no_room;
    }
    if (is_far(world, plot, plan)) {
        return too_far;
    }
    return plan.left == 0U ? none_left : fine;
}

// ---------------------------------------------------------------------------------- additions

/// How far a line of additions is followed (a loop of owners stops there too).
constexpr int most_added = 8;

/// The Mount an addition is on; null for a Site that stands on its own.
ecs::Entity mount_under(const ecs::World& world, ecs::Entity site) {
    const auto* owner = world.get<transform2d::Owner>(site);
    const ecs::Entity found =
        owner == nullptr ? ecs::Entity{} : ecs::Entity::from_link(owner->entity);
    return world.is_alive(found) && world.has<Mount>(found) ? found : ecs::Entity{};
}

/// The Site a Site is added to; null when it stands on its own.
ecs::Entity host_of(const ecs::World& world, ecs::Entity site) {
    return holder_of<Site>(world, mount_under(world, site));
}

/// The Site that stands on the ground under a Site and its additions.
ecs::Entity root_of(const ecs::World& world, ecs::Entity site) {
    for (int i = 0; i < most_added && !host_of(world, site).is_null(); i += 1) {
        site = host_of(world, site);
    }
    return site;
}

/// What was added to a Site, and to its additions, built or not.
std::vector<ecs::Entity> additions_of(ecs::World& world, ecs::Entity site) {
    std::vector<ecs::Entity> all;
    world.each<const Site>([&](ecs::Entity entity, const Site& /*one*/) {
        if (entity != site && root_of(world, entity) == site) {
            all.push_back(entity);
        }
    });
    return all;
}

/// The addition on a Site still being built; null when there is none.
ecs::Entity unfinished_on(ecs::World& world, ecs::Entity site) {
    for (const ecs::Entity entity : additions_of(world, site)) {
        if (!world.get<Site>(entity)->built && !world.has<transform2d::Disabled>(entity)) {
            return entity;
        }
    }
    return {};
}

/// The addition owned by a Mount; null when it has none.
ecs::Entity on_mount(ecs::World& world, ecs::Entity mount) {
    ecs::Entity found;
    world.each<const Site>([&](ecs::Entity entity, const Site& /*one*/) {
        if (found.is_null() && mount_under(world, entity) == mount) {
            found = entity;
        }
    });
    return found;
}

/// The Site whose part the gaze meets within range, as it is (an addition or not); null when what
/// is in front is not one, or one that is Disabled.
ecs::Entity site_hit(const ecs::World& world, ecs::Entity self, float range) {
    const std::optional<Gaze> gaze = gaze_of(world, self);
    if (!gaze) {
        return {};
    }
    const auto site_of = [&world](ecs::Entity entity) {
        const ecs::Entity site = holder_of<Site>(world, entity);
        return world.has<transform2d::Disabled>(site) ? ecs::Entity{} : site;
    };
    const auto met =
        collision3d::raycast(world, gaze->from, gaze->way, range, [&](ecs::Entity entity) {
            return entity != self &&
                   (!world.has<collision3d::Sensor>(entity) || !site_of(entity).is_null());
        });
    return met ? site_of(met->entity) : ecs::Entity{};
}

Plot plot_of(const ecs::World& world, ecs::Entity entity, const Site& site,
             const transform3d::Position& at) {
    const auto* turned = world.get<transform3d::Rotation>(entity);
    return {transform3d::vec(at), turned == nullptr ? 0.0F : turned->yaw, site.width, site.depth};
}

/// The Site an addition would go on: the one looked at, else the one whose ground is pointed at.
ecs::Entity host_pointed(ecs::World& world, ecs::Entity self, float range, Vec3 pointed) {
    const ecs::Entity hit = site_hit(world, self, range);
    if (!hit.is_null()) {
        return root_of(world, hit);
    }
    ecs::Entity found;
    world.each<const Site, const transform3d::Position>(
        [&](ecs::Entity entity, const Site& site, const transform3d::Position& at) {
            const Plot plot = plot_of(world, entity, site, at);
            const Vec3 to = pointed - plot.middle;
            if (found.is_null() && !world.has<transform2d::Disabled>(entity) &&
                host_of(world, entity).is_null() &&
                std::abs(dot(to, plot.right())) <= plot.width * 0.5F &&
                std::abs(dot(to, plot.back())) <= plot.depth * 0.5F) {
                found = entity;
            }
        });
    return found;
}

/// Where a Plan with `on` goes: the free Mount of its kind, or why there is none.
struct Fit {
    ecs::Entity mount;
    std::uint32_t why = no_mount;
};

Fit fit_on(ecs::World& world, ecs::Entity host, std::uint32_t kind) {
    Fit fit;
    const auto* site = world.get<Site>(host);
    if (site == nullptr || !site->built) {
        return fit;
    }
    std::vector<ecs::Entity> mounts;
    world.each<const Mount>([&](ecs::Entity entity, const Mount& mount) {
        if (mount.kind == kind && !world.has<transform2d::Disabled>(entity) &&
            holder_of<Site>(world, entity) == host) {
            mounts.push_back(entity);
        }
    });
    for (const ecs::Entity entity : mounts) {
        fit.why = mounted;
        if (on_mount(world, entity).is_null()) {
            return {entity, fine};
        }
    }
    return fit;
}

/// Puts the Builder's ghost on the Mount looked at, and says whether it may go there; the Mount.
ecs::Entity aim_at_mount(ecs::World& world, ecs::Entity self, Builder& builder, const Plan& plan,
                         Vec3 pointed) {
    const ecs::Entity host = host_pointed(world, self, builder.range, pointed);
    const Fit fit = fit_on(world, host, plan.on);
    builder.why = fit.why == fine && plan.left == 0U ? none_left : fit.why;
    builder.valid = builder.why == fine;
    Vec3 at = pointed;
    const auto* stands = world.get<transform3d::Position>(host);
    if (const auto* mount = world.get<Mount>(fit.mount); mount != nullptr && stands != nullptr) {
        const auto* turned = world.get<transform3d::Rotation>(host);
        const float yaw = turned == nullptr ? 0.0F : turned->yaw;
        at = transform3d::vec(*stands) +
             rotate(Quat::euler_degrees(yaw, 0.0F, 0.0F), {mount->x, mount->y, mount->z});
        builder.yaw = yaw + mount->yaw;
    }
    builder.x = at.x;
    builder.y = at.y;
    builder.z = at.z;
    return fit.mount;
}

// ----------------------------------------------------------------------------------- choosing

/// The Plans on offer, in their order (the oldest first among equals).
std::vector<ecs::Entity> offered(ecs::World& world) {
    std::vector<std::pair<float, ecs::Entity>> plans;
    world.each<const Plan>([&](ecs::Entity entity, const Plan& plan) {
        if (!world.has<transform2d::Disabled>(entity)) {
            plans.emplace_back(plan.order, entity);
        }
    });
    std::ranges::stable_sort(plans, {}, &std::pair<float, ecs::Entity>::first);
    std::vector<ecs::Entity> list;
    list.reserve(plans.size());
    for (const auto& [order, entity] : plans) {
        list.push_back(entity);
    }
    return list;
}

float nearest(float value, float step) {
    return step > 0.0F ? std::round(value / step) * step : value;
}

/// Between -180 and 180: an angle that never grows without end.
float wrapped(float angle) {
    return angle - (360.0F * std::floor((angle + 180.0F) / 360.0F));
}

void turn(Builder& builder, const Tools& tools) {
    if (builder.on_grid) {
        const float steps = tools.notch(builder.turn_left) - tools.notch(builder.turn_right);
        builder.yaw = nearest(builder.yaw, builder.turn_step) + (steps * builder.turn_step);
    } else {
        const float push = tools.push(builder.turn_left) - tools.push(builder.turn_right);
        builder.yaw += push * builder.turn_speed * tools.step;
    }
    builder.yaw = wrapped(builder.yaw);
}

/// The ground the Builder points at: where it looks, or as far as it reaches.
Vec3 pointed_at(const ecs::World& world, const Builder& builder, const Gaze& gaze) {
    const auto met =
        collision3d::raycast(world, gaze.from, gaze.way, builder.range,
                             [&](ecs::Entity entity) { return is_ground(world, entity); });
    const float far = met ? met->distance : builder.range;
    const Vec3 at = gaze.from + (gaze.way * far);
    if (met && met->normal.y > 0.5F) {
        return at;
    }
    // A wall, or nothing: the ground under a point just before it.
    const Vec3 before = at - (gaze.way * 0.05F);
    const auto under = ground_under(world, before, builder.range + 4.0F);
    return under ? under->point : before;
}

/// The number of a field in the table of the game's fields.
std::optional<std::uint32_t> field_named(const app::FieldTable* table, std::string_view name) {
    if (table == nullptr) {
        return std::nullopt;
    }
    const auto found = std::ranges::find_if(
        table->entries, [name](const app::FieldEntry& entry) { return entry.name == name; });
    return found == table->entries.end()
               ? std::nullopt
               : std::optional(static_cast<std::uint32_t>(found - table->entries.begin()));
}

/// Asks for a prefab at a place of the 3D world, turned.
void spawn_at(ecs::World& world, std::uint32_t prefab, Vec3 at, float yaw,
              std::uint64_t owner = 0U) {
    auto* requests = world.resource<app::SpawnRequests>();
    const auto* table = world.resource<app::FieldTable>();
    if (requests == nullptr) {
        return;
    }
    std::vector<std::pair<std::uint32_t, double>> fields;
    const std::array<std::pair<std::string_view, float>, 4> pose = {
        std::pair{std::string_view("transform3d.Position.x"), at.x},
        std::pair{std::string_view("transform3d.Position.y"), at.y},
        std::pair{std::string_view("transform3d.Position.z"), at.z},
        std::pair{std::string_view("transform3d.Rotation.yaw"), yaw}};
    for (const auto& [name, value] : pose) {
        if (const auto field = field_named(table, name)) {
            fields.emplace_back(*field, static_cast<double>(value));
        }
    }
    requests->spawn_with(prefab, at.x, at.z, std::move(fields));
    requests->queue.back().owner = owner;
}

void close(Builder& builder) {
    builder.open = false;
    builder.valid = false;
    builder.plan = 0;
}

/// Opens, closes and goes from plan to plan; the plan being placed, if any.
ecs::Entity choose(ecs::World& world, Builder& builder, const Tools& tools) {
    if (tools.pressed(builder.close_action)) {
        close(builder);
    } else if (tools.pressed(builder.open_action)) {
        builder.open = !builder.open;
    }
    const std::vector<ecs::Entity> plans = offered(world);
    builder.plans = static_cast<std::uint32_t>(plans.size());
    if (!builder.open || plans.empty()) {
        close(builder);
        return {};
    }
    builder.choice = std::min(builder.choice, builder.plans - 1U);
    if (tools.pressed(builder.next)) {
        builder.choice = (builder.choice + 1U) % builder.plans;
    }
    if (tools.pressed(builder.previous)) {
        builder.choice = (builder.choice + builder.plans - 1U) % builder.plans;
    }
    if (tools.pressed(builder.grid_action)) {
        builder.on_grid = !builder.on_grid;
    }
    const ecs::Entity plan = plans[builder.choice];
    builder.plan = plan.to_link();
    return plan;
}

void place(ecs::World& world, Builder& builder, Plan& plan, const Tools& tools, ecs::Entity mount) {
    if (!builder.valid) {
        tools.raise(builder.refused_action);
        return;
    }
    spawn_at(world, plan.prefab, {builder.x, builder.y, builder.z}, builder.yaw,
             mount.is_null() ? 0U : mount.to_link());
    plan.count += 1U;
    plan.left -= plan.left == none || plan.left == 0U ? 0U : 1U;
    builder.placed += 1U;
    tools.raise(builder.placed_action);
    if (!builder.keep_open) {
        close(builder);
    }
}

/// Puts the Builder's ghost on the ground pointed at, and says whether it may stand there.
void stand_on_ground(ecs::World& world, Builder& builder, const Plan& plan, Vec3 pointed) {
    Plot plot{pointed, builder.yaw, plan.width, plan.depth};
    if (builder.on_grid) {
        plot.middle.x = nearest(plot.middle.x, builder.grid);
        plot.middle.z = nearest(plot.middle.z, builder.grid);
    }
    builder.why = judge(world, plot, plan);
    builder.valid = builder.why == fine;
    builder.x = plot.middle.x;
    builder.y = plot.middle.y;
    builder.z = plot.middle.z;
}

void plan_one(ecs::World& world, ecs::Entity self, Builder& builder, const Tools& tools) {
    // The press that opens it does not place too.
    const bool was_open = builder.open;
    const ecs::Entity entity = choose(world, builder, tools);
    const std::optional<Gaze> gaze = gaze_of(world, self);
    if (entity.is_null() || !gaze) {
        return;
    }
    Plan& plan = *world.get<Plan>(entity);
    turn(builder, tools);
    const Vec3 pointed = pointed_at(world, builder, *gaze);
    ecs::Entity mount;
    if (plan.on == none) {
        stand_on_ground(world, builder, plan, pointed);
    } else {
        mount = aim_at_mount(world, self, builder, plan, pointed);
    }
    if (was_open && tools.pressed(builder.place)) {
        place(world, builder, plan, tools, mount);
    }
}

} // namespace

void plan(ecs::World& world) {
    const Tools tools = tools_of(world);
    if (!tools.ready()) {
        return;
    }
    std::uint64_t shown = 0;
    world.each<Builder>([&](ecs::Entity entity, Builder& builder) {
        if (world.has<transform2d::Disabled>(entity)) {
            builder.plan = 0; // set aside, as open as it was
            builder.valid = false;
            return;
        }
        plan_one(world, entity, builder, tools);
        shown = builder.plan != 0U ? builder.plan : shown;
    });
    world.each<Plan>([shown](ecs::Entity entity, Plan& item) {
        item.shown = shown != 0U && entity.to_link() == shown;
    });
}

// ------------------------------------------------------------------------------------- ghosts

namespace {

/// The Builder that is placing the plan of a Ghost (any plan, for one that has none); null when
/// none is.
const Builder* placing(ecs::World& world, ecs::Entity plan) {
    const Builder* found = nullptr;
    world.each<const Builder>([&](ecs::Entity /*entity*/, const Builder& builder) {
        if (found == nullptr && builder.plan != 0U &&
            (plan.is_null() || builder.plan == plan.to_link())) {
            found = &builder;
        }
    });
    return found;
}

bool is_seen(const Ghost& ghost, const Builder& builder) {
    if (ghost.why != fine) {
        return builder.why == ghost.why;
    }
    return ghost.when == 0U || (ghost.when == 1U) == builder.valid;
}

/// Shows or hides an entity, for the systems that draw and, with `whole`, for all.
void set_there(ecs::World& world, ecs::Commands& commands, ecs::Entity entity, bool there,
               bool whole) {
    const bool away = world.has<transform2d::Hidden>(entity);
    if (there && away) {
        commands.remove<transform2d::Hidden>(entity);
        if (whole) {
            commands.remove<transform2d::Disabled>(entity);
        }
    } else if (!there && !away) {
        commands.insert(entity, transform2d::Hidden{});
        if (whole) {
            commands.insert(entity, transform2d::Disabled{});
        }
    }
}

} // namespace

void ghost(ecs::World& world) {
    auto* commands = world.resource<ecs::Commands>();
    if (commands == nullptr) {
        return;
    }
    world.each<const Ghost>([&](ecs::Entity entity, const Ghost& part) {
        const ecs::Entity plan = holder_of<Plan>(world, entity);
        const Builder* builder = placing(world, plan);
        const bool seen = builder != nullptr && is_seen(part, *builder);
        set_there(world, *commands, entity, seen, false);
        auto* position = world.get<transform3d::Position>(entity);
        if (!seen || position == nullptr) {
            return;
        }
        const Vec3 offset =
            rotate(Quat::euler_degrees(builder->yaw, 0.0F, 0.0F), {part.x, part.y, part.z});
        position->x = builder->x + offset.x;
        position->y = builder->y + offset.y;
        position->z = builder->z + offset.z;
        const float yaw = builder->yaw + part.yaw;
        if (auto* rotation = world.get<transform3d::Rotation>(entity); rotation != nullptr) {
            rotation->yaw = yaw;
        } else {
            commands->insert(entity, transform3d::Rotation{yaw, 0.0F, 0.0F});
        }
    });
}

// ----------------------------------------------------------------------------------- bringing

namespace {

/// Calls visit(entity, supply) on what `site` needs, at any stage.
template <typename Visit>
void each_supply(ecs::World& world, ecs::Entity site, Visit visit) {
    world.each<Supply>([&](ecs::Entity entity, Supply& supply) {
        if (holder_of<Site>(world, entity) == site) {
            visit(supply);
        }
    });
}

/// How much `site` still needs at this stage.
float missing_at(ecs::World& world, ecs::Entity entity, const Site& site) {
    float missing = 0.0F;
    if (!site.built) {
        each_supply(world, entity, [&](const Supply& supply) {
            if (supply.stage == site.stage) {
                missing += std::max(supply.amount - supply.brought, 0.0F);
            }
        });
    }
    return missing;
}

/// Removes a Site with everything that belongs to it.
void remove_parts(ecs::World& world, ecs::Commands& commands, ecs::Entity site) {
    world.each<const transform2d::Owner>(
        [&](ecs::Entity entity, const transform2d::Owner& /*owner*/) {
            if (entity != site && holder_of<Site>(world, entity) == site) {
                commands.despawn(entity);
            }
        });
    commands.despawn(site);
}

/// Removes a Site, what was added to it, and all their parts.
void take_down(ecs::World& world, ecs::Commands& commands, ecs::Entity site) {
    for (const ecs::Entity added : additions_of(world, site)) {
        remove_parts(world, commands, added);
    }
    remove_parts(world, commands, site);
}

/// The Site one works on in front, within range: what is being added to it first, and the Site
/// itself for an addition that is done. Null when what is in front is not one.
ecs::Entity site_in_front(ecs::World& world, ecs::Entity self, float range) {
    const ecs::Entity hit = site_hit(world, self, range);
    if (hit.is_null() || (!host_of(world, hit).is_null() && !world.get<Site>(hit)->built)) {
        return hit;
    }
    const ecs::Entity root = root_of(world, hit);
    const ecs::Entity added = unfinished_on(world, root);
    return added.is_null() ? root : added;
}

/// The last stage a Bringer brings for: this one, or with ahead the last of the Site.
std::uint32_t last_stage_of(const Site& site, const Bringer& bringer) {
    return bringer.ahead && site.stages > site.stage ? site.stages - 1U : site.stage;
}

/// What a Bringer may still bring to a Site.
float to_bring(ecs::World& world, ecs::Entity entity, const Site& site, const Bringer& bringer) {
    float lacking = 0.0F;
    const std::uint32_t last = last_stage_of(site, bringer);
    if (!site.built) {
        each_supply(world, entity, [&](const Supply& supply) {
            if (supply.stage >= site.stage && supply.stage <= last) {
                lacking += std::max(supply.amount - supply.brought, 0.0F);
            }
        });
    }
    return lacking;
}

/// Brings up to room units to what is missing at one stage; how much room is left.
float bring_stage(ecs::World& world, ecs::Entity self, ecs::Entity entity, std::uint32_t stage,
                  float room) {
    each_supply(world, entity, [&](Supply& supply) {
        if (supply.stage != stage || room <= 0.0F) {
            return;
        }
        const reserve::Reserve* stock = reserve::stock_of(world, supply.kind, self);
        const float lacks = std::min(room, supply.amount - supply.brought);
        // A game that does not count this kind lets it through.
        const float given =
            stock == nullptr ? lacks : reserve::drain(world, supply.kind, lacks, self);
        if (given > 0.0F) {
            supply.brought += given;
            room -= given;
        }
    });
    return room;
}

/// Brings one load to what is missing, this stage first; how much was brought.
float bring_load(ecs::World& world, ecs::Entity self, const Bringer& bringer, ecs::Entity entity,
                 const Site& site) {
    float room = std::max(bringer.load, 0.0F);
    const std::uint32_t last = last_stage_of(site, bringer);
    for (std::uint32_t stage = site.stage; stage <= last && room > 0.0F; stage += 1U) {
        room = bring_stage(world, self, entity, stage, room);
    }
    return std::max(bringer.load, 0.0F) - room;
}

/// What a Site is made of, of one resource.
struct MadeOf {
    std::uint32_t kind = none;
    float used = 0.0F; ///< all that the stages done asked for
    float laid = 0.0F; ///< brought to the others
};

std::vector<MadeOf> made_of(ecs::World& world, ecs::Entity entity, const Site& site) {
    std::vector<MadeOf> kinds;
    each_supply(world, entity, [&](const Supply& supply) {
        auto of_kind = std::ranges::find(kinds, supply.kind, &MadeOf::kind);
        if (of_kind == kinds.end()) {
            of_kind = kinds.insert(kinds.end(), {.kind = supply.kind});
        }
        if (supply.stage < site.stage) {
            of_kind->used += std::max(supply.amount, supply.brought);
        } else {
            of_kind->laid += supply.brought;
        }
    });
    return kinds;
}

/// Gives to first what it has room for and the rest to rest; with only one of them, all to it;
/// with neither, to the shared stocks.
void give_back(ecs::World& world, std::uint32_t kind, float amount, ecs::Entity first,
               ecs::Entity rest) {
    if (first.is_null() || rest.is_null()) {
        static_cast<void>(reserve::give(world, kind, amount, first.is_null() ? rest : first));
        return;
    }
    const float fits = std::min(amount, reserve::room_of(world, kind, first));
    static_cast<void>(reserve::give(world, kind, fits, first));
    static_cast<void>(reserve::give(world, kind, amount - fits, rest));
}

/// Gives back what a Salvage says of each resource a Site is made of; by: whoever takes it down.
void salvage(ecs::World& world, ecs::Entity entity, const Site& site, const Salvage& rule,
             ecs::Entity by) {
    const ecs::Entity first = rule.carrier == none ? by : tag::find(world, rule.carrier);
    const ecs::Entity rest = rule.to == none ? ecs::Entity{} : tag::find(world, rule.to);
    const float low = std::clamp(rule.low, 0.0F, 1.0F);
    const float high = std::clamp(rule.high, low, 1.0F);
    auto* random = world.resource<Random>();
    for (const MadeOf& made : made_of(world, entity, site)) {
        const float units = made.used + (rule.whole ? 0.0F : made.laid);
        const float draw = random == nullptr ? 0.0F : random->unit_float();
        float back = units * (low + ((high - low) * draw));
        if (rule.step > 0.0F) {
            back = std::floor((back / rule.step) + 0.5F) * rule.step;
        }
        back = std::min(back, units) + (rule.whole ? made.laid : 0.0F);
        give_back(world, made.kind, back, first, rest);
    }
}

/// The Salvage that says what a Site gives back: its own, else that of the Site it is added to.
const Salvage* rule_of(const ecs::World& world, ecs::Entity site) {
    const auto* rule = world.get<Salvage>(site);
    return rule != nullptr ? rule : world.get<Salvage>(root_of(world, site));
}

/// Gives back a share of what was added to a Site, addition by addition.
void salvage_additions(ecs::World& world, ecs::Entity site, ecs::Entity by) {
    for (const ecs::Entity added : additions_of(world, site)) {
        if (const Salvage* rule = rule_of(world, added); rule != nullptr) {
            salvage(world, added, *world.get<Site>(added), *rule, by);
        }
    }
}

/// Takes a Site down and gives back a share of what it is made of.
void demolish(ecs::World& world, ecs::Commands& commands, ecs::Entity self, const Bringer& bringer,
              ecs::Entity site, const Tools& tools) {
    if (const Salvage* rule = rule_of(world, site); rule != nullptr) {
        tools.raise(rule->action);
        salvage(world, site, *world.get<Site>(site), *rule, self);
        salvage_additions(world, site, self);
        take_down(world, commands, site);
        return;
    }
    salvage_additions(world, site, self);
    std::vector<std::pair<std::uint32_t, float>> back;
    each_supply(world, site, [&](const Supply& supply) {
        back.emplace_back(supply.kind, supply.brought * std::clamp(bringer.refund, 0.0F, 1.0F));
    });
    for (const auto& [kind, amount] : back) {
        if (amount > 0.0F) {
            static_cast<void>(reserve::give(world, kind, amount, self));
        }
    }
    take_down(world, commands, site);
}

void bring_one(ecs::World& world, ecs::Commands& commands, ecs::Entity self, Bringer& bringer,
               const Tools& tools) {
    bringer.time = std::min(bringer.time + tools.step, 1.0e6F);
    const ecs::Entity entity = site_in_front(world, self, bringer.range);
    bringer.site = entity.to_link();
    bringer.missing = 0.0F;
    bringer.share = 0.0F;
    if (entity.is_null()) {
        return;
    }
    Site& site = *world.get<Site>(entity);
    bringer.share = site.share;
    if (tools.pressed(bringer.demolish)) {
        demolish(world, commands, self, bringer, entity, tools);
        tools.raise(bringer.demolished_action);
        bringer.site = 0;
        return;
    }
    site.evolve = site.evolve || (site.built && tools.pressed(bringer.evolve));
    bringer.missing = missing_at(world, entity, site);
    const bool asked = bringer.wanted || tools.down(bringer.action);
    if (!asked || bringer.time < bringer.rest || to_bring(world, entity, site, bringer) <= 0.0F) {
        return;
    }
    const float given = bring_load(world, self, bringer, entity, site);
    bringer.time = 0.0F;
    bringer.missing = missing_at(world, entity, site);
    bringer.brought += given;
    tools.raise(given > 0.0F ? bringer.brought_action : bringer.empty_action);
}

} // namespace

void bring(ecs::World& world) {
    const Tools tools = tools_of(world);
    auto* commands = world.resource<ecs::Commands>();
    if (!tools.ready() || commands == nullptr) {
        return;
    }
    world.each<Bringer>([&](ecs::Entity entity, Bringer& bringer) {
        if (world.has<transform2d::Disabled>(entity)) {
            bringer.site = 0;
            bringer.missing = 0.0F;
            bringer.share = 0.0F;
            return;
        }
        bring_one(world, *commands, entity, bringer, tools);
    });
}

// ----------------------------------------------------------------------------------- building

namespace {

/// Ends the stage being built.
void finish_stage(Site& site, const Tools& tools) {
    site.stage += 1U;
    site.worked = 0.0F;
    tools.raise(site.stage_action);
    if (site.stage >= site.stages) {
        site.built = true;
        tools.raise(site.built_action);
    }
}

/// The share of this stage's resources that are there.
float supplied_share(ecs::World& world, ecs::Entity entity, const Site& site) {
    float asked = 0.0F;
    float there = 0.0F;
    each_supply(world, entity, [&](const Supply& supply) {
        if (supply.stage == site.stage) {
            asked += std::max(supply.amount, 0.0F);
            there += std::clamp(supply.brought, 0.0F, std::max(supply.amount, 0.0F));
        }
    });
    return asked > 0.0F ? there / asked : 1.0F;
}

/// Puts work into a stage that still lacks something: as far as what is there allows, if partial.
void work_on_what_is_there(ecs::World& world, ecs::Entity entity, Site& site, float effort,
                           const Tools& tools) {
    if (effort <= 0.0F) {
        return;
    }
    const float limit = site.partial ? site.work * supplied_share(world, entity, site) : 0.0F;
    if (site.worked < limit - 1e-4F) {
        site.worked = std::min(site.worked + effort, limit);
    } else {
        tools.raise(site.lacking_action);
    }
}

/// Takes the work of taking apart; whether the Site has been taken apart.
bool take_apart(ecs::World& world, ecs::Entity entity, const Site& site, const Tools& tools) {
    auto* rule = world.get<Salvage>(entity);
    if (rule == nullptr) {
        return false;
    }
    // An addition that is done comes down only with its Site: the work goes there.
    if (site.built && !host_of(world, entity).is_null()) {
        if (auto* below = world.get<Salvage>(root_of(world, entity)); below != nullptr) {
            below->effort += std::max(rule->effort, 0.0F);
        }
        rule->effort = 0.0F;
        return false;
    }
    rule->worked += std::max(rule->effort, 0.0F);
    rule->effort = 0.0F;
    if (rule->work <= 0.0F || rule->worked < rule->work - 1e-4F) {
        return false;
    }
    salvage(world, entity, site, *rule, {});
    salvage_additions(world, entity, {});
    tools.raise(rule->action);
    return true;
}

/// Moves a Site by a tick.
void build_one(ecs::World& world, ecs::Entity entity, Site& site, const Tools& tools) {
    const float effort = std::max(site.effort, 0.0F);
    site.effort = 0.0F;
    // A blow on what is built works on what is being added to it.
    if (site.built && effort > 0.0F) {
        const ecs::Entity added = unfinished_on(world, root_of(world, entity));
        if (!added.is_null() && added != entity) {
            world.get<Site>(added)->effort += effort;
        }
    }
    if (!site.built && site.stage >= site.stages) {
        site.built = true; // placed as already built
    }
    const float before = site.missing;
    site.missing = missing_at(world, entity, site);
    if (!site.built && site.missing <= 0.0F) {
        if (before > 0.0F) {
            tools.raise(site.supplied_action);
        }
        site.worked += effort;
        if (site.worked >= site.work - 1e-4F) {
            finish_stage(site, tools);
            site.missing = missing_at(world, entity, site);
        }
    } else if (!site.built) {
        work_on_what_is_there(world, entity, site, effort, tools);
    }
    site.stage_share = site.built ? 1.0F : 0.0F;
    if (!site.built && site.work > 0.0F) {
        site.stage_share = std::clamp(site.worked / site.work, 0.0F, 1.0F);
    }
    site.share = site.built ? 1.0F
                            : (static_cast<float>(site.stage) + site.stage_share) /
                                  static_cast<float>(std::max(site.stages, 1U));
}

} // namespace

void build(ecs::World& world) {
    const Tools tools = tools_of(world);
    auto* commands = world.resource<ecs::Commands>();
    if (!tools.ready() || commands == nullptr) {
        return;
    }
    std::vector<ecs::Entity> old;
    world.each<Site>([&](ecs::Entity entity, Site& site) {
        if (world.has<transform2d::Disabled>(entity)) {
            return;
        }
        if (take_apart(world, entity, site, tools)) {
            old.push_back(entity);
            return;
        }
        build_one(world, entity, site, tools);
        const auto* at = world.get<transform3d::Position>(entity);
        if (!site.built || !site.evolve || site.into == none || at == nullptr) {
            return;
        }
        site.evolve = false;
        const auto* turned = world.get<transform3d::Rotation>(entity);
        spawn_at(world, site.into, transform3d::vec(*at), turned == nullptr ? 0.0F : turned->yaw);
        salvage_additions(world, entity, {}); // what was added does not move to the next version
        old.push_back(entity);
    });
    for (const ecs::Entity entity : old) {
        take_down(world, *commands, entity);
    }
}

// ----------------------------------------------------------------------------------- counting

namespace {

/// What a Site asks for of one kind, at all the stages to come and at this one.
struct Asked {
    std::uint32_t kind = 0;
    float needed = 0.0F;
    float now = 0.0F;
};

std::vector<Asked> asked_by(ecs::World& world, ecs::Entity entity, const Site& site) {
    std::vector<Asked> kinds;
    each_supply(world, entity, [&](const Supply& supply) {
        const float lacks = supply.amount - supply.brought;
        if (supply.stage < site.stage || lacks <= 0.0F) {
            return;
        }
        auto of_kind = std::ranges::find(kinds, supply.kind, &Asked::kind);
        if (of_kind == kinds.end()) {
            of_kind = kinds.insert(kinds.end(), Asked{supply.kind});
        }
        of_kind->needed += lacks;
        of_kind->now += supply.stage == site.stage ? lacks : 0.0F;
    });
    return kinds;
}

/// Whose view a Shortage takes: the Bringer it looks through, or the Site it names; the null entity
/// when there is none.
ecs::Entity viewer_of(ecs::World& world, const Shortage& shortage) {
    if (shortage.from != none) {
        const ecs::Entity named = tag::find(world, shortage.from);
        return world.has<Bringer>(named) || world.has<Site>(named) ? named : ecs::Entity{};
    }
    ecs::Entity oldest;
    world.each<const Bringer>([&](ecs::Entity entity, const Bringer& /*bringer*/) {
        if (oldest.is_null()) {
            oldest = entity;
        }
    });
    return oldest;
}

} // namespace

void count(ecs::World& world) {
    world.each<Shortage>([&](ecs::Entity /*entity*/, Shortage& shortage) {
        shortage.needed = 0.0F;
        shortage.lacking = 0.0F;
        shortage.lacking_now = 0.0F;
        shortage.held = 0.0F;
        const ecs::Entity self = viewer_of(world, shortage);
        const auto* bringer = world.get<Bringer>(self);
        if (bringer != nullptr && world.has<transform2d::Disabled>(self)) {
            return; // it stands still: its site is that of another time
        }
        const ecs::Entity entity =
            bringer == nullptr ? self : ecs::Entity::from_link(bringer->site);
        const auto* site = world.get<Site>(entity);
        if (site == nullptr || site->built) {
            return;
        }
        for (const Asked& asked : asked_by(world, entity, *site)) {
            if (shortage.kind != none && shortage.kind != asked.kind) {
                continue;
            }
            const reserve::Reserve* stock = reserve::stock_of(world, asked.kind, self);
            const float held = stock == nullptr ? asked.needed : stock->amount;
            shortage.needed += asked.needed;
            shortage.lacking += std::max(asked.needed - held, 0.0F);
            shortage.lacking_now += std::max(asked.now - held, 0.0F);
            shortage.held += stock == nullptr ? 0.0F : std::min(asked.needed, held);
        }
    });
}

void cover(ecs::World& world) {
    std::vector<Plot> plots;
    world.each<const Site, const transform3d::Position>(
        [&](ecs::Entity entity, const Site& site, const transform3d::Position& at) {
            const auto* turned = world.get<transform3d::Rotation>(entity);
            plots.push_back(Plot{transform3d::vec(at), turned == nullptr ? 0.0F : turned->yaw,
                                 site.width, site.depth});
        });
    world.each<Covered, const transform3d::Position>(
        [&](ecs::Entity /*entity*/, Covered& covered, const transform3d::Position& at) {
            covered.over = std::ranges::any_of(plots, [&](const Plot& plot) {
                const Vec3 to = transform3d::vec(at) - plot.middle;
                return std::abs(dot(to, plot.right())) <= (plot.width * 0.5F) + covered.margin &&
                       std::abs(dot(to, plot.back())) <= (plot.depth * 0.5F) + covered.margin;
            });
        });
}

namespace {

/// What lies on a Site of one resource (none: all), brought and not yet built with.
float lying(ecs::World& world, ecs::Entity entity, const Site& site, std::uint32_t kind) {
    float units = 0.0F;
    if (site.built) {
        return units;
    }
    each_supply(world, entity, [&](const Supply& supply) {
        if (supply.stage < site.stage || (kind != none && supply.kind != kind)) {
            return;
        }
        const float used = supply.stage == site.stage ? supply.amount * site.stage_share : 0.0F;
        units += std::max(supply.brought - used, 0.0F);
    });
    return units;
}

} // namespace

void show(ecs::World& world) {
    auto* commands = world.resource<ecs::Commands>();
    if (commands == nullptr) {
        return;
    }
    world.each<const InStage>([&](ecs::Entity entity, const InStage& part) {
        const ecs::Entity holder = holder_of<Site>(world, entity);
        if (holder.is_null()) {
            return;
        }
        const Site& site = *world.get<Site>(holder);
        const bool there = site.stage >= part.first && site.stage <= part.last &&
                           (!part.lacking || site.missing > 0.0F);
        set_there(world, *commands, entity, there, true);
    });
    world.each<Heap>([&](ecs::Entity entity, Heap& heap) {
        const ecs::Entity holder = holder_of<Site>(world, entity);
        if (holder.is_null()) {
            return;
        }
        heap.amount = lying(world, holder, *world.get<Site>(holder), heap.kind);
        set_there(world, *commands, entity, heap.amount > heap.above, true);
    });
    std::vector<ecs::Entity> mounts;
    world.each<const Mount>(
        [&mounts](ecs::Entity entity, const Mount& /*mount*/) { mounts.push_back(entity); });
    for (const ecs::Entity entity : mounts) {
        const ecs::Entity added = on_mount(world, entity);
        Mount& mount = *world.get<Mount>(entity);
        mount.taken = !added.is_null();
        mount.built = mount.taken && world.get<Site>(added)->built;
    }
}

} // namespace ge::mod::build3d
