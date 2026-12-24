#include "ge/app/input.hpp"
#include "ge/app/made_models.hpp"
#include "ge/app/render.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/hash.hpp"
#include "ge/core/math.hpp"
#include "ge/core/math3d.hpp"
#include "ge/core/state.hpp"
#include "ge/mod/particles3d/particles3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform2d/world_speed.hpp"
#include "ge/mod/transform3d/drawn.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"
#include "ge/mod/wind3d/breeze.hpp"

#include "shapes.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <map>
#include <numbers>
#include <string>
#include <vector>

namespace ge::mod::particles3d {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;
constexpr float whole_turn = 2.0F * std::numbers::pi_v<float>;

struct Particle {
    Vec3 at;
    Vec3 before; ///< Where it was a tick ago, for smooth drawing.
    Vec3 speed;
    Vec3 axis{0.0F, 1.0F, 0.0F}; ///< What it spins around.
    float angle = 0.0F;          ///< How far it has turned, in radians.
    float before_angle = 0.0F;
    float spin = 0.0F; ///< Radians a second.
    float age = 0.0F;
    float life = 1.0F;
    float phase = 0.0F;    ///< Where its sway and its blinking start.
    float size = 1.0F;     ///< Times the emitter's.
    float shade = 1.0F;    ///< Times the emitter's colour.
    float floor = 0.0F;    ///< The height it lies down at.
    float middle_x = 0.0F; ///< Where the upright line it is drawn to stands.
    float middle_z = 0.0F;
    bool down = false; ///< It lies there.
};

/// A small generator of its own (splitmix64), so particles never touch the game's Random.
struct Chances {
    std::uint64_t state = 0;

    std::uint64_t next() {
        state += 0x9E3779B97F4A7C15ULL;
        std::uint64_t z = state;
        z = (z ^ (z >> 30U)) * 0xBF58476D1CE4E5B9ULL;
        z = (z ^ (z >> 27U)) * 0x94D049BB133111EBULL;
        return z ^ (z >> 31U);
    }

    /// A number in [0, 1).
    float unit() { return static_cast<float>(next() >> 40U) / 16777216.0F; }

    /// A number in [-1, 1).
    float signed_unit() { return (unit() * 2.0F) - 1.0F; }
};

/// The particles of one emitter, with what is needed to draw them once the emitter is gone.
struct Cloud {
    Emitter emitter;
    Chances chances;
    std::vector<Particle> particles;
    float owed = 0.0F; ///< Particles due but not let out yet (a fraction of one, usually).
    bool started = false;
    bool seen = false;    ///< Its emitter was found this tick.
    bool shown = true;    ///< Its emitter is not Hidden.
    bool working = false; ///< It may let particles out this tick.
    transform3d::Pose at; ///< Where its emitter is.
};

/// Every cloud, by emitter. Presentation only: left out of the world fingerprint.
struct Clouds {
    static constexpr AfterLoad after_load = AfterLoad::Remade;

    std::map<std::uint64_t, Cloud> clouds;
    /// The scene they were let out in: another scene starts without them.
    std::uint32_t scene = 0;
    bool scene_known = false;

    void hash(Hasher& /*hasher*/) const noexcept {}
};

/// The models of the shapes, once made; -1: the renderer has none.
struct Shapes {
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    std::array<int, shape_count> models{};
    bool made = false;

    void hash(Hasher& /*hasher*/) const noexcept {}
};

template <typename Resource>
Resource& kept(ecs::World& world) {
    if (auto* found = world.resource<Resource>(); found != nullptr) {
        return *found;
    }
    return world.insert_resource(Resource{});
}

/// Any direction, all as likely.
Vec3 any_way(Chances& chances) {
    const float y = chances.signed_unit();
    const float flat = std::sqrt(std::max(1.0F - (y * y), 0.0F));
    const float around = chances.unit() * whole_turn;
    return {math::cos(around) * flat, y, math::sin(around) * flat};
}

/// The way a particle leaves: the emitter's, give or take half its spread.
Vec3 way_out(const Emitter& e, const Quat& turned, Chances& chances) {
    const float half = radians(std::clamp(e.spread, 0.0F, 360.0F) / 2.0F);
    const float low = math::cos(half);
    const float along = low + ((1.0F - low) * chances.unit());
    const float flat = std::sqrt(std::max(1.0F - (along * along), 0.0F));
    const float around = chances.unit() * whole_turn;
    const Vec3 local{math::cos(around) * flat, math::sin(around) * flat, -along};
    return rotate(turned * Quat::euler_degrees(e.yaw, e.pitch, 0.0F), local);
}

void let_out(Cloud& cloud) {
    const Emitter& e = cloud.emitter;
    Chances& chances = cloud.chances;
    Particle p;
    const Vec3 inside{e.offset_x + (chances.signed_unit() * e.area_x / 2.0F),
                      e.offset_y + (chances.signed_unit() * e.area_y / 2.0F),
                      e.offset_z + (chances.signed_unit() * e.area_z / 2.0F)};
    p.at = cloud.at.position + rotate(cloud.at.orientation, inside);
    p.before = p.at;
    const float speed = std::max(e.speed + (chances.signed_unit() * e.speed_spread), 0.0F);
    p.speed = way_out(e, cloud.at.orientation, chances) * speed;
    p.life = std::max(e.lifetime + (chances.signed_unit() * e.lifetime_spread), 0.01F);
    p.phase = chances.unit() * whole_turn;
    p.size = std::max(1.0F + (chances.signed_unit() * e.size_spread), 0.0F);
    p.shade = std::max(1.0F + (chances.signed_unit() * e.vary), 0.0F);
    p.axis = any_way(chances);
    p.angle = chances.unit() * whole_turn;
    p.before_angle = p.angle;
    p.spin = radians(chances.signed_unit() * e.spin);
    p.floor = cloud.at.position.y + e.floor;
    p.middle_x = cloud.at.position.x;
    p.middle_z = cloud.at.position.z;
    cloud.particles.push_back(p);
}

/// The particles the emitter owes this tick: its burst (its action, or the first tick), its rate.
std::uint32_t owed_now(Cloud& cloud, bool pressed, float step) {
    const Emitter& e = cloud.emitter;
    std::uint32_t count = 0;
    if (e.action != none) {
        count = pressed ? e.burst : 0U;
    } else if (!cloud.started) {
        count = e.burst;
    }
    cloud.started = true;
    if (e.rate > 0.0F) {
        cloud.owed += e.rate * step;
        const auto whole = static_cast<std::uint32_t>(cloud.owed);
        cloud.owed -= static_cast<float>(whole);
        count += whole;
    }
    return count;
}

/// What the budgets leave of their pools: by pool (0: the whole), the particles that may still be
/// let out this tick.
class Room {
public:
    Room(ecs::World& world, const Clouds& all) {
        world.each<const Budget>([this](ecs::Entity /*entity*/, const Budget& budget) {
            const auto [found, made] = left_.try_emplace(budget.pool, budget.max);
            found->second = std::min<std::size_t>(found->second, budget.max);
        });
        for (const auto& [key, cloud] : all.clouds) {
            take(cloud.emitter.pool, cloud.particles.size());
        }
    }

    [[nodiscard]] std::size_t of(std::uint32_t pool) const {
        return std::min(left(0U), left(pool));
    }

    void take(std::uint32_t pool, std::size_t count) {
        take_one(0U, count);
        if (pool != 0U) {
            take_one(pool, count);
        }
    }

private:
    [[nodiscard]] std::size_t left(std::uint32_t pool) const {
        const auto found = left_.find(pool);
        return found == left_.end() ? std::numeric_limits<std::size_t>::max() : found->second;
    }
    void take_one(std::uint32_t pool, std::size_t count) {
        if (const auto found = left_.find(pool); found != left_.end()) {
            found->second -= std::min(found->second, count);
        }
    }

    std::map<std::uint32_t, std::size_t> left_;
};

/// What moves the particles of a tick.
struct Air {
    wind3d::Breeze breeze;
    float seconds = 0.0F;
    float step = 0.0F;
};

void move_one(const Emitter& e, Particle& p, const Air& air) {
    p.age += air.step;
    p.before = p.at;
    p.before_angle = p.angle;
    if (p.down) {
        return;
    }
    p.speed.y -= e.gravity * air.step;
    p.speed *= std::clamp(1.0F - (e.drag * air.step), 0.0F, 1.0F);
    if (e.wind > 0.0F) {
        const Vec3 wind = air.breeze.at(p.at, air.seconds);
        const float share = std::clamp(e.wind * air.step, 0.0F, 1.0F);
        // (The wind blows along the ground: it takes nothing from a rise or a fall.)
        p.speed.x += (wind.x - p.speed.x) * share;
        p.speed.z += (wind.z - p.speed.z) * share;
    }
    if (e.wander != 0.0F) {
        const float push = e.wander * air.step;
        p.speed +=
            Vec3{math::sin((p.age * 2.3F) + p.phase), math::sin((p.age * 1.1F) + (2.0F * p.phase)),
                 math::cos((p.age * 1.7F) + (1.3F * p.phase))} *
            push;
    }
    p.at += p.speed * air.step;
    if (e.gather != 0.0F) {
        const float share = std::min(e.gather * air.step, 1.0F);
        p.at.x += (p.middle_x - p.at.x) * share;
        p.at.z += (p.middle_z - p.at.z) * share;
    }
    p.angle += p.spin * air.step;
    if (e.lands && p.at.y <= p.floor && p.speed.y <= 0.0F) {
        p.at.y = p.floor;
        p.speed = {};
        p.down = true;
    }
}

/// One tick of every particle of a cloud; the dead are removed.
void move(Cloud& cloud, const Air& air) {
    for (Particle& p : cloud.particles) {
        move_one(cloud.emitter, p, air);
    }
    std::erase_if(cloud.particles, [](const Particle& p) { return p.age >= p.life; });
}

/// Whether the eye is near enough to see what this emitter lets out.
bool within_reach(const Emitter& e, Vec3 at, const app::View3D* view) {
    if (e.reach <= 0.0F || view == nullptr) {
        return true;
    }
    const Vec3 gap = at - view->eye;
    return dot(gap, gap) <= e.reach * e.reach;
}

/// Finds every emitter this tick: what it is, where it is, whether it works.
void read_emitters(ecs::World& world, Clouds& all) {
    for (auto& [key, cloud] : all.clouds) {
        cloud.seen = false;
    }
    world.each<const Emitter, const transform3d::Position>(
        [&](ecs::Entity entity, const Emitter& emitter, const transform3d::Position& position) {
            const std::uint64_t key = entity.to_bits();
            auto [found, created] = all.clouds.try_emplace(key);
            Cloud& cloud = found->second;
            if (created) {
                cloud.chances.state = key * 0xD1B54A32D192ED03ULL;
            }
            cloud.emitter = emitter;
            cloud.seen = true;
            cloud.shown = !world.has<transform2d::Hidden>(entity);
            cloud.working = emitter.active && !world.has<transform2d::Disabled>(entity);
            cloud.at = {transform3d::vec(position), transform3d::orientation_of(world, entity)};
        });
}

/// How big a particle is at `t` (0 at its birth, 1 at its end), as a share of its size: it grows
/// out of nothing and back into it.
float presence(const Emitter& e, float t) {
    const float in = e.appear > 0.0F ? t / e.appear : 1.0F;
    const float out = e.vanish > 0.0F ? (1.0F - t) / e.vanish : 1.0F;
    const float share = std::clamp(std::min(in, out), 0.0F, 1.0F);
    return share * (2.0F - share); // quick at first, then soft
}

float between(std::uint32_t from, std::uint32_t to, float t) {
    const auto a = static_cast<float>(std::min(from, 255U));
    const auto b = static_cast<float>(std::min(to, 255U));
    return a + ((b - a) * t);
}

/// A colour (0 to 255 a channel) times `factor`, as 0xRRGGBBAA.
std::uint32_t packed(Vec3 color, float factor, float opacity = 1.0F) {
    const auto channel = [factor](float value) {
        return static_cast<std::uint32_t>(std::lround(std::clamp(value * factor, 0.0F, 255.0F)));
    };
    return (channel(color.x) << 24U) | (channel(color.y) << 16U) | (channel(color.z) << 8U) |
           static_cast<std::uint32_t>(std::lround(opacity * 255.0F));
}

/// Turns what points up (+Y) towards `way`.
Quat upright_to(Vec3 way) {
    const Vec3 up{0.0F, 1.0F, 0.0F};
    const Vec3 to = normalize(way);
    const Vec3 axis = cross(up, to);
    if (length(axis) < 1e-5F) {
        return {};
    }
    return Quat::axis_angle(axis, math::acos(std::clamp(dot(up, to), -1.0F, 1.0F)));
}

/// How a frame draws: the renderer, the models of the shapes, where between two ticks it is.
struct Frame {
    app::Renderer* renderer = nullptr;
    const Shapes* shapes = nullptr;
    float alpha = 1.0F;
};

app::Shape3D basic(Shape shape) {
    return shape == Shape::Ball || shape == Shape::Puff ? app::Shape3D::Sphere : app::Shape3D::Box;
}

/// How long a basic shape is made, on each axis, to look like `shape`.
Vec3 like(Shape shape) {
    switch (shape) {
    case Shape::Splinter:
        return {0.25F, 0.9F, 0.2F};
    case Shape::Flake:
        return {1.0F, 0.08F, 0.7F};
    case Shape::Cube:
    case Shape::Ball:
    case Shape::Puff:
    case Shape::Flame:
        break;
    }
    return {1.0F, 1.0F, 1.0F};
}

void draw_one(const Frame& frame, const Emitter& e, const Particle& p) {
    const float t = std::clamp(p.age / p.life, 0.0F, 1.0F);
    float size = (e.size + ((e.end_size - e.size) * t)) * p.size * presence(e, t);
    float glow = e.glow + ((e.glow_end - e.glow) * t);
    if (e.blink > 0.0F) {
        const float lit = 0.5F + (0.5F * math::sin((p.age * e.blink * whole_turn) + p.phase));
        size *= lit;
        glow *= lit;
    }
    const float opacity = std::clamp(e.opacity + ((e.opacity_end - e.opacity) * t), 0.0F, 1.0F);
    if (size <= 1e-4F || opacity < 0.004F) {
        return;
    }
    const auto shape = static_cast<Shape>(std::min(e.shape, shape_count - 1U));
    Vec3 scale{size, size, size};
    Quat turned;
    const bool flame = shape == Shape::Flame && e.model == none;
    const float turn = p.before_angle + ((p.angle - p.before_angle) * frame.alpha);
    if (const float speed = length(p.speed); (flame || e.stretch > 0.0F) && speed > 1e-3F) {
        turned = upright_to(p.speed);
        scale.y += std::max(e.stretch, 0.0F) * speed;
        if (flame) { // (it turns about its own length)
            turned = turned * Quat::axis_angle({0.0F, 1.0F, 0.0F}, turn);
        }
    } else if (shape != Shape::Puff || e.model != none) { // (a puff keeps its light from above)
        turned = Quat::axis_angle(p.axis, turn);
    }
    const Vec3 at = lerp(p.before, p.at, frame.alpha);
    const Vec3 color{between(e.red, e.end_red, t), between(e.green, e.end_green, t),
                     between(e.blue, e.end_blue, t)};
    const int model = e.model != none ? static_cast<int>(e.model)
                                      : frame.shapes->models.at(static_cast<std::size_t>(shape));
    // What glows is a basic shape, whose own light can be all that is seen of it; past 1, a copy,
    // whose light goes beyond white and blooms.
    if (model < 0 || (glow > 0.0F && glow <= 1.0F && e.model == none && !flame)) {
        app::MeshCommand mesh;
        mesh.shape = basic(shape);
        mesh.model = Mat4::compose(at, turned, scaled(scale, like(shape)));
        // (At a glow of 1 its own light is all its colour: what lights it adds nothing.)
        mesh.color = packed(color, p.shade * std::clamp(1.0F - glow, 0.0F, 1.0F), opacity);
        mesh.shadow = e.shadow;
        mesh.glow = packed(color, p.shade * std::max(glow, 0.0F));
        frame.renderer->draw_mesh(mesh);
        return;
    }
    app::ModelCommand copy;
    copy.model = model;
    copy.transform = Mat4::compose(at, turned, scale);
    copy.tint = packed(color, p.shade);
    copy.opacity = opacity;
    copy.glow = std::max(glow, 0.0F);
    copy.shadow = e.shadow;
    frame.renderer->draw_model(copy);
}

} // namespace

void advance(ecs::World& world) {
    auto& all = kept<Clouds>(world);
    // The particles of a scene that was left go with it (they would float over the next one).
    const auto* current = world.resource<app::CurrentScene>();
    const std::uint32_t scene = current != nullptr ? current->index : 0U;
    if (all.scene_known && all.scene != scene) {
        all.clouds.clear();
    }
    all.scene = scene;
    all.scene_known = true;
    read_emitters(world, all);
    const auto& time = *world.resource<app::Time>();
    Air air;
    air.breeze = wind3d::breeze_of(world);
    air.seconds = static_cast<float>(time.tick) * time.fixed_delta;
    air.step = time.fixed_delta * transform2d::world_speed(world);
    for (auto& [key, cloud] : all.clouds) {
        move(cloud, air);
    }
    // Clouds whose emitter is gone live out their particles, then go.
    std::erase_if(all.clouds, [](const auto& entry) {
        return !entry.second.seen && entry.second.particles.empty();
    });
    // Then the emitters let out what they owe, within what their budgets leave.
    const auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    const auto* view = world.resource<app::View3D>();
    Room room(world, all);
    for (auto& [key, cloud] : all.clouds) {
        const Emitter& e = cloud.emitter;
        if (!cloud.seen || !cloud.working || !within_reach(e, cloud.at.position, view)) {
            continue;
        }
        const bool pressed = actions != nullptr && names != nullptr &&
                             e.action < names->names.size() &&
                             actions->pressed(names->names[e.action]);
        const std::size_t free = std::min<std::size_t>(
            room.of(e.pool), e.max - std::min<std::size_t>(e.max, cloud.particles.size()));
        const std::size_t count = std::min<std::size_t>(owed_now(cloud, pressed, air.step), free);
        for (std::size_t i = 0; i < count; i += 1U) {
            let_out(cloud);
        }
        room.take(e.pool, count);
    }
}

void draw(ecs::World& world) {
    const auto* all = world.resource<Clouds>();
    auto* backend = world.resource<app::RenderBackend>();
    if (all == nullptr || backend == nullptr) {
        return;
    }
    auto& shapes = kept<Shapes>(world);
    if (!shapes.made && !all->clouds.empty()) {
        shapes.made = true;
        for (std::uint32_t i = 0; i < shape_count; i += 1U) {
            const int number = app::MadeModels::take(world);
            std::string error;
            const bool made =
                backend->renderer().load_model(number, make_shape(static_cast<Shape>(i)), error);
            shapes.models.at(i) = made ? number : -1;
        }
    }
    const auto* time = world.resource<app::Time>();
    Frame frame;
    frame.renderer = &backend->renderer();
    frame.shapes = &shapes;
    frame.alpha = time != nullptr && time->interpolate ? time->alpha : 1.0F;
    const auto* view = world.resource<app::View3D>();
    for (const auto& [key, cloud] : all->clouds) {
        if (!cloud.shown || !within_reach(cloud.emitter, cloud.at.position, view)) {
            continue;
        }
        for (const Particle& particle : cloud.particles) {
            draw_one(frame, cloud.emitter, particle);
        }
    }
}

} // namespace ge::mod::particles3d
