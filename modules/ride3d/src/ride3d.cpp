#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/core/noise.hpp"
#include "ge/ecs/entity.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/collision3d/query.hpp"
#include "ge/mod/collision3d/touch.hpp"
#include "ge/mod/ride3d/ride3d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <optional>
#include <vector>

namespace ge::mod::ride3d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;

constexpr std::uint32_t afoot = 0;
constexpr std::uint32_t getting_on = 1;
constexpr std::uint32_t aboard = 2;
constexpr std::uint32_t getting_off = 3;

constexpr Vec3 up{0.0F, 1.0F, 0.0F};

/// The actions of the game.
struct Output {
    app::Actions* actions = nullptr;
    const app::ActionNames* names = nullptr;

    [[nodiscard]] bool pressed(std::uint32_t action) const {
        return actions != nullptr && names != nullptr && action < names->names.size() &&
               actions->pressed(names->names[action]);
    }

    void raise(std::uint32_t action) const {
        if (actions != nullptr && names != nullptr && action < names->names.size()) {
            actions->raise(names->names[action]);
        }
    }
};

/// An angle brought back between -180 and 180 degrees.
float wrapped(float angle) {
    return std::remainder(angle, 360.0F);
}

/// The flat direction that something turned by `yaw` degrees faces.
Vec3 front_of(float yaw) {
    return {-math::sin(radians(yaw)), 0.0F, -math::cos(radians(yaw))};
}

/// The three angles of a Rotation that turns as `turned` does.
transform3d::Rotation angles_of(Quat turned) {
    const Vec3 front = rotate(turned, {0.0F, 0.0F, -1.0F});
    const Vec3 right = rotate(turned, {1.0F, 0.0F, 0.0F});
    const float yaw = math::atan2(-front.x, -front.z);
    const float pitch = math::asin(std::clamp(front.y, -1.0F, 1.0F));
    const Quat level = Quat::euler_degrees(degrees(yaw), degrees(pitch), 0.0F);
    const float roll =
        math::atan2(dot(right, rotate(level, up)), dot(right, rotate(level, {1.0F, 0.0F, 0.0F})));
    return {degrees(yaw), degrees(pitch), degrees(roll)};
}

/// A Seat where it is now.
struct Place {
    ecs::Entity entity;
    Vec3 at; ///< The middle of its top.
    Quat turned;

    [[nodiscard]] Vec3 from_inside(Vec3 local) const { return at + rotate(turned, local); }
    [[nodiscard]] Vec3 to_inside(Vec3 point) const { return rotate(conjugate(turned), point - at); }
    [[nodiscard]] float yaw() const { return angles_of(turned).yaw; }
};

/// Where the Seat `entity` is; nothing when it is gone.
std::optional<Place> place_of(const ecs::World& world, ecs::Entity entity) {
    const auto* seat = world.is_alive(entity) ? world.get<Seat>(entity) : nullptr;
    const auto* position = seat == nullptr ? nullptr : world.get<transform3d::Position>(entity);
    if (position == nullptr) {
        return std::nullopt;
    }
    const Quat base = transform3d::orientation_of(world, entity);
    return Place{entity, transform3d::vec(*position) + rotate(base, {seat->x, seat->y, seat->z}),
                 normalize(base * Quat::euler_degrees(seat->yaw, 0.0F, 0.0F))};
}

/// The nearest free Seat that answers to `name` (any when none) within `range` of `from`.
std::optional<Place> free_seat(ecs::World& world, std::uint32_t name, Vec3 from, float range) {
    std::optional<Place> best;
    float nearest = range;
    world.each<const Seat>([&](ecs::Entity entity, const Seat& seat) {
        const auto* tag = world.get<tag::Tag>(entity);
        const bool called = name == none || (tag != nullptr && tag->tag == name);
        if (seat.taken || !called || world.has<transform2d::Disabled>(entity)) {
            return;
        }
        const std::optional<Place> place = place_of(world, entity);
        if (!place.has_value()) {
            return;
        }
        const float distance = length(place->at - from);
        if (distance <= nearest && (!best.has_value() || distance < nearest)) {
            best = place;
            nearest = distance;
        }
    });
    return best;
}

/// What `entity` is held to: the Seat it is on, or else its Owner.
ecs::Entity holder_of(const ecs::World& world, ecs::Entity entity) {
    if (const auto* rider = world.get<Rider>(entity); rider != nullptr && rider->on != 0U) {
        return ecs::Entity::from_link(rider->on);
    }
    const auto* owner = world.get<transform2d::Owner>(entity);
    return owner == nullptr ? ecs::Entity{} : ecs::Entity::from_link(owner->entity);
}

/// The whole that `entity` goes with: the vehicle, for its parts and for those who ride on it.
ecs::Entity whole_of(const ecs::World& world, ecs::Entity entity) {
    constexpr int deepest = 16; // Owners that go round in circles
    for (int i = 0; i < deepest; i += 1) {
        const ecs::Entity above = holder_of(world, entity);
        if (!world.is_alive(above)) {
            break;
        }
        entity = above;
    }
    return entity;
}

/// The field that holds the yaw of a rider, if it names one.
const app::FieldEntry* yaw_field(const ecs::World& world, const Rider& rider) {
    const auto* table = world.resource<app::FieldTable>();
    if (table == nullptr || rider.turned >= table->entries.size()) {
        return nullptr;
    }
    const app::FieldEntry& entry = table->entries[rider.turned];
    return entry.component->read == nullptr || entry.component->write == nullptr ? nullptr : &entry;
}

/// The yaw a rider faces.
float facing(const ecs::World& world, ecs::Entity entity, const Rider& rider) {
    if (const app::FieldEntry* field = yaw_field(world, rider); field != nullptr) {
        const auto value = field->component->read(world, entity, field->field);
        if (value.has_value()) {
            return static_cast<float>(app::scalar_as<double>(*value));
        }
    }
    return angles_of(transform3d::orientation_of(world, entity)).yaw;
}

/// Looks for ground to get off onto around a Seat.
class Landing {
public:
    Landing(const ecs::World& world, ecs::Entity rider, const Rider& settings, const Place& seat)
        : world_(&world), self_(rider), settings_(&settings), seat_(seat),
          vehicle_(whole_of(world, seat.entity)), body_(collision3d::body_of(world, rider)) {
        const auto* params = world.resource<collision3d::Params>();
        const float slope = params == nullptr ? 50.0F : params->ground_slope;
        level_ = math::cos(radians(std::clamp(slope, 0.0F, 90.0F)));
    }

    /// Where the rider would stand, the nearest to where it faces; nothing when there is nowhere.
    [[nodiscard]] std::optional<Vec3> find(float yaw) const {
        constexpr int sides = 6;
        constexpr int rings = 5;
        for (int turn = 0; turn <= sides; turn += 1) {
            for (const float side : {1.0F, -1.0F}) {
                const float angle = side * static_cast<float>(turn) * (180.0F / sides);
                for (int ring = 1; ring <= rings; ring += 1) {
                    const float far = settings_->step_out * static_cast<float>(ring) / rings;
                    if (const std::optional<Vec3> spot = at(front_of(yaw + angle) * far)) {
                        return spot;
                    }
                }
            }
        }
        return std::nullopt;
    }

private:
    /// What the rider can neither stand on nor go through is Solid, and no part of the vehicle.
    [[nodiscard]] std::optional<collision3d::RayHit> meet(Vec3 from, Vec3 way, float reach) const {
        return collision3d::raycast(*world_, from, way, reach, [this](ecs::Entity entity) {
            return entity != self_ && world_->has<collision3d::Solid>(entity) &&
                   whole_of(*world_, entity) != vehicle_;
        });
    }

    /// Where the rider would stand `aside` from the Seat, if it can.
    [[nodiscard]] std::optional<Vec3> at(Vec3 aside) const {
        const Vec3 top = seat_.at + (up * settings_->rise);
        const auto ground = meet(top + aside, up * -1.0F, settings_->rise + settings_->drop);
        if (!ground.has_value() || ground->normal.y < level_) {
            return std::nullopt;
        }
        constexpr float hair = 0.01F;
        Vec3 stand = ground->point;
        if (body_.has_value()) {
            collision3d::Shape body = *body_;
            stand.y += body.reach + (body.radius / ground->normal.y) + hair;
            body.center = stand;
            if (!collision3d::is_free(*world_, body, self_, hair)) {
                return std::nullopt;
            }
        }
        const Vec3 chest = ground->point + (up * std::max(stand.y - ground->point.y, 0.5F));
        const Vec3 way = chest - top;
        return meet(top, way, length(way)).has_value() ? std::nullopt : std::optional(stand);
    }

    const ecs::World* world_;
    ecs::Entity self_;
    const Rider* settings_;
    Place seat_;
    ecs::Entity vehicle_;
    std::optional<collision3d::Shape> body_;
    float level_ = 0.0F;
};

/// What the system keeps for one tick; the components given and taken wait for its end.
struct Tick {
    float step = 0.0F;
    std::uint64_t number = 0;
    Output out;
    std::vector<ecs::Entity> held;  ///< No longer move by themselves.
    std::vector<ecs::Entity> freed; ///< Move by themselves again.
    std::vector<ecs::Entity> unturned;
    std::vector<ecs::Entity> carried; ///< Now on something that takes them along.
    std::vector<ecs::Entity> landed;  ///< On their feet since the tick before.
};

void put(transform3d::Position& position, Vec3 at) {
    position = {at.x, at.y, at.z};
}

/// Leaves the Seat, if it is on one, free for others.
void rise_from(ecs::World& world, Rider& rider) {
    const ecs::Entity seat = ecs::Entity::from_link(rider.on);
    if (auto* left = world.is_alive(seat) ? world.get<Seat>(seat) : nullptr; left != nullptr) {
        left->taken = false;
        left->rider = 0;
    }
    rider.on = 0;
    rider.seated = false;
    rider.can_leave = false;
}

/// On its feet again: it moves by itself if it did before.
void let_go(ecs::Entity entity, Rider& rider, Tick& tick) {
    rider.stage = afoot;
    if (rider.moved) {
        rider.moved = false;
        tick.freed.push_back(entity);
    }
}

/// Takes the Seat `place`, from where it is.
void take(ecs::World& world, ecs::Entity entity, Rider& rider, const Place& place, Vec3 at,
          Tick& tick) {
    rise_from(world, rider);
    auto& seat = *world.get<Seat>(place.entity);
    seat.taken = true;
    seat.rider = entity.to_link();
    rider.on = place.entity.to_link();
    rider.stage = getting_on;
    rider.seated = true;
    rider.spent = 0.0F;
    rider.last_yaw = place.yaw();
    const Vec3 from = place.to_inside(at);
    rider.from_x = from.x;
    rider.from_y = from.y;
    rider.from_z = from.z;
    tick.carried.push_back(entity);
    if (world.has<transform3d::Velocity>(entity)) {
        rider.moved = true;
        tick.held.push_back(entity);
    }
}

/// Gets off onto `spot`, from where it is.
void step_off(ecs::World& world, Rider& rider, Vec3 at, Vec3 spot) {
    rise_from(world, rider);
    rider.stage = getting_off;
    rider.spent = 0.0F;
    rider.from_x = at.x;
    rider.from_y = at.y;
    rider.from_z = at.z;
    rider.to_x = spot.x;
    rider.to_y = spot.y;
    rider.to_z = spot.z;
}

/// Takes the nearest free Seat it can; whether there was one.
bool board(ecs::World& world, ecs::Entity entity, Rider& rider, Vec3 at, Tick& tick) {
    const std::optional<Place> seat = free_seat(world, rider.seat, at, rider.range);
    if (seat.has_value()) {
        take(world, entity, rider, *seat, at, tick);
        tick.out.raise(rider.seated_action);
    }
    return seat.has_value();
}

/// Gets off onto the ground if there is some; whether there was.
bool leave(ecs::World& world, ecs::Entity entity, Rider& rider, Vec3 at, Tick& tick) {
    const std::optional<Place> seat = place_of(world, ecs::Entity::from_link(rider.on));
    const std::optional<Vec3> spot =
        seat.has_value() ? Landing(world, entity, rider, *seat).find(facing(world, entity, rider))
                         : std::nullopt;
    if (spot.has_value()) {
        step_off(world, rider, at, *spot);
        tick.out.raise(rider.left_action);
    }
    return spot.has_value();
}

/// What the player asks of a rider: to get on, or off.
void obey(ecs::World& world, ecs::Entity entity, Rider& rider, Vec3 at, Tick& tick) {
    const bool riding = rider.stage == aboard;
    const bool on = (riding || rider.stage == afoot) && tick.out.pressed(rider.board);
    const bool off = riding && tick.out.pressed(rider.leave);
    if ((on && board(world, entity, rider, at, tick)) ||
        (off && leave(world, entity, rider, at, tick))) {
        return;
    }
    if (on || off) {
        tick.out.raise(rider.refused_action);
    }
}

/// How far a rider is on its way on or off, from 0 to 1, a tick later.
float advance(Rider& rider, float step) {
    rider.spent += step;
    // The float left by sixty steps of a sixtieth is not quite a second.
    const float share = rider.move_time <= 0.0F ? 1.0F : (rider.spent + 1e-4F) / rider.move_time;
    return std::min(share, 1.0F);
}

/// Turns a rider by its own number: as much as its Seat turned, and towards the Seat's front as it
/// gets on, by `share` of what is left.
void turn_by_field(ecs::World& world, ecs::Entity entity, const Rider& rider,
                   const app::FieldEntry& field, float seat_yaw, float share) {
    float yaw = facing(world, entity, rider) + wrapped(seat_yaw - rider.last_yaw);
    if (rider.stage == getting_on && rider.face) {
        yaw += wrapped(seat_yaw - yaw) * share;
    }
    static_cast<void>(field.component->write(world, entity, field.field,
                                             app::Scalar{static_cast<double>(wrapped(yaw))}));
}

/// Turns a rider as `turned`, or remembers to give it a Rotation to do so.
void turn(ecs::World& world, ecs::Entity entity, Quat turned, Tick& tick) {
    if (auto* orientation = world.get<transform3d::Orientation>(entity); orientation != nullptr) {
        *orientation = {turned.x, turned.y, turned.z, turned.w};
    } else if (auto* rotation = world.get<transform3d::Rotation>(entity); rotation != nullptr) {
        *rotation = angles_of(turned);
    } else {
        tick.unturned.push_back(entity);
    }
}

/// Carries a rider on its Seat; lets it go when there is none any more.
void carry(ecs::World& world, ecs::Entity entity, Rider& rider, transform3d::Position& position,
           Tick& tick) {
    const std::optional<Place> seat = place_of(world, ecs::Entity::from_link(rider.on));
    if (!seat.has_value()) {
        rise_from(world, rider);
        let_go(entity, rider, tick);
        return;
    }
    const float left = rider.move_time - rider.spent;
    const float share = rider.stage == aboard ? 1.0F : advance(rider, tick.step);
    const Vec3 sitting{0.0F, rider.sit, 0.0F};
    const Vec3 from{rider.from_x, rider.from_y, rider.from_z};
    put(position, seat->from_inside(lerp(from, sitting, smooth_step(0.0F, 1.0F, share))));
    if (const app::FieldEntry* field = yaw_field(world, rider); field != nullptr) {
        const float turning = left <= tick.step ? 1.0F : tick.step / left;
        turn_by_field(world, entity, rider, *field, seat->yaw(), share >= 1.0F ? 1.0F : turning);
    } else {
        turn(world, entity, seat->turned, tick);
    }
    rider.last_yaw = seat->yaw();
    if (share >= 1.0F) {
        rider.stage = aboard;
    }
    // Asked for now and then: it looks all around.
    constexpr std::uint64_t every = 10;
    if (rider.stage == aboard && (tick.number + entity.index()) % every == 0U) {
        rider.can_leave =
            Landing(world, entity, rider, *seat).find(facing(world, entity, rider)).has_value();
    }
}

/// Moves a rider from its Seat to the ground.
void set_down(ecs::World& world, ecs::Entity entity, Rider& rider, transform3d::Position& position,
              Tick& tick) {
    const float share = advance(rider, tick.step);
    put(position, lerp(Vec3{rider.from_x, rider.from_y, rider.from_z},
                       Vec3{rider.to_x, rider.to_y, rider.to_z}, smooth_step(0.0F, 1.0F, share)));
    if (yaw_field(world, rider) == nullptr) {
        // It leant with its Seat: it stands upright, facing the same way.
        const float yaw = angles_of(transform3d::orientation_of(world, entity)).yaw;
        turn(world, entity, Quat::euler_degrees(yaw, 0.0F, 0.0F), tick);
    }
    if (share >= 1.0F) {
        let_go(entity, rider, tick);
    }
}

/// Frees the Seats whose rider is gone.
void free_seats(ecs::World& world) {
    world.each<Seat>([&world](ecs::Entity entity, Seat& seat) {
        const ecs::Entity rider = ecs::Entity::from_link(seat.rider);
        const auto* on = world.is_alive(rider) ? world.get<Rider>(rider) : nullptr;
        if (on == nullptr || on->on != entity.to_link()) {
            seat.taken = false;
            seat.rider = 0;
        }
    });
}

} // namespace

void ride(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    Tick tick;
    tick.step = time == nullptr ? 0.0F : time->fixed_delta;
    tick.number = time == nullptr ? 0U : time->tick;
    tick.out = {world.resource<app::Actions>(), world.resource<app::ActionNames>()};
    free_seats(world);
    world.each<Rider, transform3d::Position>(
        [&](ecs::Entity entity, Rider& rider, transform3d::Position& position) {
            if (!rider.begun) {
                rider.begun = true;
                const Vec3 at = transform3d::vec(position);
                const std::optional<Place> seat = rider.starts_on == none
                                                      ? std::nullopt
                                                      : free_seat(world, rider.starts_on, at, 1e9F);
                if (seat.has_value()) {
                    take(world, entity, rider, *seat, at, tick);
                    rider.spent = rider.move_time;
                }
            }
            // One tick late, once the parts attached to it are off too.
            const bool landed = rider.stage == afoot && world.has<transform3d::Riding>(entity);
            if (!world.has<transform2d::Disabled>(entity)) {
                obey(world, entity, rider, transform3d::vec(position), tick);
            }
            if (rider.stage == getting_on || rider.stage == aboard) {
                carry(world, entity, rider, position, tick);
            } else if (rider.stage == getting_off) {
                set_down(world, entity, rider, position, tick);
            } else if (landed) {
                tick.landed.push_back(entity);
            }
        });
    for (const ecs::Entity entity : tick.held) {
        static_cast<void>(world.remove<transform3d::Velocity>(entity));
    }
    for (const ecs::Entity entity : tick.freed) {
        static_cast<void>(world.insert(entity, transform3d::Velocity{}));
    }
    for (const ecs::Entity entity : tick.carried) {
        static_cast<void>(world.insert(entity, transform3d::Riding{}));
    }
    for (const ecs::Entity entity : tick.landed) {
        static_cast<void>(world.remove<transform3d::Riding>(entity));
    }
    for (const ecs::Entity entity : tick.unturned) {
        static_cast<void>(world.insert(entity, transform3d::Rotation{}));
    }
}

} // namespace ge::mod::ride3d
