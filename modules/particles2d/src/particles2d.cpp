#include "ge/app/render.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/core/hash.hpp"
#include "ge/core/math.hpp"
#include "ge/core/state.hpp"
#include "ge/mod/particles2d/particles2d.gen.hpp"
#include "ge/mod/sprite2d/layered.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform2d/world_speed.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <map>
#include <numbers>
#include <vector>

namespace ge::mod::particles2d {

namespace {

struct Particle {
    float x = 0.0F;
    float y = 0.0F;
    float before_x = 0.0F; ///< Where it was a tick ago, for smooth drawing.
    float before_y = 0.0F;
    float speed_x = 0.0F;
    float speed_y = 0.0F;
    float age = 0.0F;
    float life = 1.0F;
    float phase = 0.0F; ///< Where its sway starts.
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
    bool seen = false;        ///< Its emitter was found this tick.
    transform2d::Position at; ///< Where its emitter is this tick.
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

Clouds& clouds_of(ecs::World& world) {
    if (auto* clouds = world.resource<Clouds>(); clouds != nullptr) {
        return *clouds;
    }
    return world.insert_resource(Clouds{});
}

constexpr float degrees = std::numbers::pi_v<float> / 180.0F;

void let_out(Cloud& cloud, const transform2d::Position& at) {
    const Emitter& e = cloud.emitter;
    Chances& chances = cloud.chances;
    Particle particle;
    particle.x = at.x + e.offset_x + (chances.signed_unit() * e.area_width / 2.0F);
    particle.y = at.y + e.offset_y + (chances.signed_unit() * e.area_height / 2.0F);
    particle.before_x = particle.x;
    particle.before_y = particle.y;
    const float direction = (e.angle + (chances.signed_unit() * e.spread / 2.0F)) * degrees;
    const float speed = std::max(e.speed + (chances.signed_unit() * e.speed_spread), 0.0F);
    particle.speed_x = math::cos(direction) * speed;
    particle.speed_y = math::sin(direction) * speed;
    particle.life = std::max(e.lifetime + (chances.signed_unit() * e.lifetime_spread), 0.01F);
    particle.phase = chances.unit() * 2.0F * std::numbers::pi_v<float>;
    cloud.particles.push_back(particle);
}

/// Lets out what the emitter owes this tick: its burst the first tick it is active, then its rate;
/// at most `room` of them (what its budgets leave). The number let out.
std::uint32_t emit(Cloud& cloud, const transform2d::Position& at, float step, std::size_t room) {
    const Emitter& e = cloud.emitter;
    std::uint32_t count = 0;
    if (!cloud.started && e.active) {
        cloud.started = true;
        count = e.burst;
    }
    if (e.active && e.rate > 0.0F) {
        cloud.owed += e.rate * step;
        const auto whole = static_cast<std::uint32_t>(cloud.owed);
        cloud.owed -= static_cast<float>(whole);
        count += whole;
    }
    std::uint32_t made = 0;
    for (std::uint32_t i = 0; i < count && cloud.particles.size() < e.max && made < room; ++i) {
        let_out(cloud, at);
        made += 1U;
    }
    return made;
}

/// What the budgets leave of their pools: by pool (0: the whole), the particles that may still be
/// let out this tick.
struct Room {
    std::map<std::uint32_t, std::size_t> left;

    [[nodiscard]] std::size_t of(std::uint32_t pool) const {
        auto room = static_cast<std::size_t>(-1);
        for (const std::uint32_t key : {0U, pool}) {
            if (const auto found = left.find(key); found != left.end()) {
                room = std::min(room, found->second);
            }
            if (pool == 0U) {
                break;
            }
        }
        return room;
    }
    void take(std::uint32_t pool, std::size_t count) {
        for (const std::uint32_t key : {0U, pool}) {
            if (const auto found = left.find(key); found != left.end()) {
                found->second -= std::min(found->second, count);
            }
            if (pool == 0U) {
                break;
            }
        }
    }
};

Room room_of(ecs::World& world, const Clouds& all) {
    std::map<std::uint32_t, std::size_t> most;
    world.each<const Budget>([&most](ecs::Entity, const Budget& budget) {
        const auto [found, made] = most.try_emplace(budget.pool, budget.max);
        found->second = std::min<std::size_t>(found->second, budget.max);
    });
    std::map<std::uint32_t, std::size_t> alive;
    for (const auto& [key, cloud] : all.clouds) {
        alive[0U] += cloud.particles.size();
        if (cloud.emitter.pool != 0U) {
            alive[cloud.emitter.pool] += cloud.particles.size();
        }
    }
    Room room;
    for (const auto& [pool, max] : most) {
        room.left[pool] = max - std::min(max, alive[pool]);
    }
    return room;
}

/// Pulls a particle towards (x, y) and turns it around it; true once it has reached it.
bool drawn_in(const Emitter& e, Particle& p, float x, float y, float step) {
    const float dx = x - p.x;
    const float dy = y - p.y;
    const float distance = std::sqrt((dx * dx) + (dy * dy));
    // Close enough to reach it within this tick: it is there (a fast one would fly through).
    const float stride = std::sqrt((p.speed_x * p.speed_x) + (p.speed_y * p.speed_y)) * step;
    if (distance < std::max({e.size, 1.0F, stride})) {
        return e.pull > 0.0F;
    }
    const float ux = dx / distance;
    const float uy = dy / distance;
    p.speed_x += ((ux * e.pull) - (uy * e.swirl)) * step;
    p.speed_y += ((uy * e.pull) + (ux * e.swirl)) * step;
    return false;
}

/// One tick of every particle of a cloud, its emitter at `at` (none: it is gone); the dead are
/// removed.
void move(Cloud& cloud, const transform2d::Position* at, float step) {
    const Emitter& e = cloud.emitter;
    const float keep = std::clamp(1.0F - (e.drag * step), 0.0F, 1.0F);
    const bool drawn = at != nullptr && (e.pull != 0.0F || e.swirl != 0.0F);
    for (Particle& p : cloud.particles) {
        p.age += step;
        p.before_x = p.x;
        p.before_y = p.y;
        if (drawn && drawn_in(e, p, at->x, at->y, step)) {
            p.age = p.life;
        }
        p.speed_x = (p.speed_x + (e.gravity_x * step)) * keep;
        p.speed_y = (p.speed_y + (e.gravity_y * step)) * keep;
        if (e.wander != 0.0F) {
            p.speed_x += math::sin((p.age * 2.3F) + p.phase) * e.wander * step;
            p.speed_y += math::cos((p.age * 1.7F) + (p.phase * 1.3F)) * e.wander * step;
        }
        p.x += p.speed_x * step;
        p.y += p.speed_y * step;
    }
    std::erase_if(cloud.particles, [](const Particle& p) { return p.age >= p.life; });
}

/// How visible a particle is at `t` (0 at its birth, 1 at its end): it fades in over the first
/// tenth of its life and out over the last third.
float visibility(bool fade, float t) {
    if (!fade) {
        return 1.0F;
    }
    return std::clamp(std::min(t / 0.1F, (1.0F - t) / 0.35F), 0.0F, 1.0F);
}

std::uint32_t channel(std::uint32_t value) {
    return std::min(value, 255U);
}

app::DrawCommand command_for(const Emitter& e, const Particle& p, float alpha) {
    const float t = std::clamp(p.age / p.life, 0.0F, 1.0F);
    const float size = e.size + ((e.end_size - e.size) * t);
    const float opacity = static_cast<float>(channel(e.alpha)) * visibility(e.fade, t);
    const std::uint32_t color = (channel(e.red) << 24U) | (channel(e.green) << 16U) |
                                (channel(e.blue) << 8U) |
                                static_cast<std::uint32_t>(std::lround(opacity));
    const float x = p.before_x + ((p.x - p.before_x) * alpha);
    const float y = p.before_y + ((p.y - p.before_y) * alpha);
    app::DrawCommand command{"glow", x, y, size / 2.0F, color};
    if (e.atlas != 0xFFFFFFFFU) {
        command.what = "sprite";
        command.atlas = static_cast<int>(std::min<std::uint32_t>(e.atlas, 0x7FFFFFFFU));
        command.frame = e.frame;
        command.size = 0.0F;
        command.width = size;
        command.height = size;
    }
    if (e.additive) {
        command.blend = app::Blend::Add;
    }
    command.lit = !e.unlit;
    command.light = e.light;
    return command;
}

} // namespace

void advance(ecs::World& world) {
    Clouds& all = clouds_of(world);
    // The particles of a scene that was left go with it (they would float over the next one).
    const auto* current = world.resource<app::CurrentScene>();
    const std::uint32_t scene = current != nullptr ? current->index : 0U;
    if (all.scene_known && all.scene != scene) {
        all.clouds.clear();
    }
    all.scene = scene;
    all.scene_known = true;
    const float step = world.resource<app::Time>()->fixed_delta * transform2d::world_speed(world);
    for (auto& [key, cloud] : all.clouds) {
        cloud.seen = false;
    }
    world.each<const Emitter, const transform2d::Position>(
        [&](ecs::Entity entity, const Emitter& emitter, const transform2d::Position& position) {
            const std::uint64_t key = entity.to_bits();
            auto [found, created] = all.clouds.try_emplace(key);
            Cloud& cloud = found->second;
            if (created) {
                cloud.chances.state = key * 0xD1B54A32D192ED03ULL;
            }
            cloud.emitter = emitter;
            cloud.seen = true;
            cloud.at = position;
            move(cloud, &position, step);
        });
    // Clouds whose emitter is gone live out their particles, then go.
    for (auto& [key, cloud] : all.clouds) {
        if (!cloud.seen) {
            move(cloud, nullptr, step);
        }
    }
    std::erase_if(all.clouds, [](const auto& entry) {
        return !entry.second.seen && entry.second.particles.empty();
    });
    // Then the emitters let out what they owe, within what their budgets leave.
    Room room = room_of(world, all);
    for (auto& [key, cloud] : all.clouds) {
        if (cloud.seen) {
            const std::uint32_t pool = cloud.emitter.pool;
            room.take(pool, emit(cloud, cloud.at, step, room.of(pool)));
        }
    }
}

void draw(ecs::World& world) {
    const auto* all = world.resource<Clouds>();
    if (all == nullptr || world.resource<app::RenderBackend>() == nullptr) {
        return; // nothing draws them: sprite2d would never empty the list
    }
    const auto* time = world.resource<app::Time>();
    const float alpha = time != nullptr && time->interpolate ? time->alpha : 1.0F;
    sprite2d::LayeredDraws& draws = sprite2d::layered_draws(world);
    for (const auto& [key, cloud] : all->clouds) {
        for (const Particle& particle : cloud.particles) {
            draws.add(cloud.emitter.layer, command_for(cloud.emitter, particle, alpha));
        }
    }
}

} // namespace ge::mod::particles2d
