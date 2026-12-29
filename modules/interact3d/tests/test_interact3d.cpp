#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/core/height_field.hpp"
#include "ge/core/math3d.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/interact3d/interact3d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/ground.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace {

namespace collision3d = ge::mod::collision3d;
namespace interact3d = ge::mod::interact3d;
namespace tag = ge::mod::tag;
namespace text2d = ge::mod::text2d;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

using ge::ecs::Entity;

// The game's actions: use is 0, opened 1.
constexpr std::uint32_t opened = 1;

struct Scene {
    ge::app::App app;
    Entity eye;

    Scene() {
        tag::install(app);
        transform2d::install(app);
        transform3d::install(app);
        collision3d::install(app);
        text2d::install(app);
        interact3d::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::ActionNames{{"use", "opened"}});
        // An eye at head height at the origin, looking towards -Z.
        eye = app.world().spawn();
        CHECK(app.world().insert(eye, transform3d::Position{0.0F, 1.6F, 0.0F}));
        CHECK(app.world().insert(eye, transform3d::Rotation{}));
        CHECK(app.world().insert(eye, interact3d::Aim{}));
    }

    /// A usable box at `z` straight ahead.
    Entity usable(float z, interact3d::Usable what = {}) {
        const Entity made = app.world().spawn();
        CHECK(app.world().insert(made, transform3d::Position{0.0F, 1.6F, z}));
        CHECK(app.world().insert(made, collision3d::Box{0.5F, 0.5F, 0.5F}));
        CHECK(app.world().insert(made, what));
        return made;
    }

    void press_use() { app.world().resource<ge::app::Actions>()->raise("use"); }

    [[nodiscard]] std::uint32_t field(const std::string& name) {
        const auto* table = app.world().resource<ge::app::FieldTable>();
        for (std::size_t i = 0; i < table->entries.size(); ++i) {
            if (table->entries[i].name == name) {
                return static_cast<std::uint32_t>(i);
            }
        }
        CHECK(false);
        return 0;
    }
};

} // namespace

TEST_CASE("interact3d: what the eye looks at within reach is aimed at, and used") {
    Scene scene;
    interact3d::Usable door;
    door.action = opened;
    const Entity target = scene.usable(-2.0F, door);
    int raised = 0;
    scene.app.add_system(
        ge::app::Stage::FixedUpdate,
        [&raised](ge::ecs::World& world) {
            raised += world.resource<ge::app::Actions>()->pressed("opened") ? 1 : 0;
        },
        "test.read");
    scene.app.run_frames(1);
    const auto& aim = *scene.app.world().get<interact3d::Aim>(scene.eye);
    CHECK(aim.has_target);
    CHECK(scene.app.world().get<interact3d::Usable>(target)->aimed);
    scene.press_use();
    scene.app.run_frames(3);
    CHECK(scene.app.world().get<interact3d::Usable>(target)->uses == 1U);
    CHECK(raised == 1);
    // Turned away, nothing is aimed at.
    scene.app.world().get<transform3d::Rotation>(scene.eye)->yaw = 90.0F;
    scene.app.run_frames(1);
    CHECK(!aim.has_target);
    CHECK(!scene.app.world().get<interact3d::Usable>(target)->aimed);
}

TEST_CASE("interact3d: too far, behind a wall, or hidden, it is not aimed at") {
    Scene scene;
    const Entity far = scene.usable(-4.0F); // beyond the reach of 2.5
    scene.app.run_frames(1);
    CHECK(!scene.app.world().get<interact3d::Usable>(far)->aimed);
    // Its own range is shorter than the Aim's.
    interact3d::Usable short_reach;
    short_reach.range = 1.0F;
    const Entity near = scene.usable(-2.0F, short_reach);
    scene.app.run_frames(1);
    CHECK(!scene.app.world().get<interact3d::Usable>(near)->aimed);
    scene.app.world().get<interact3d::Usable>(near)->range = 0.0F;
    scene.app.run_frames(1);
    CHECK(scene.app.world().get<interact3d::Usable>(near)->aimed);
    // A solid wall in between hides it.
    const Entity wall = scene.app.world().spawn();
    CHECK(scene.app.world().insert(wall, transform3d::Position{0.0F, 1.6F, -1.0F}));
    CHECK(scene.app.world().insert(wall, collision3d::Box{3.0F, 3.0F, 0.1F}));
    CHECK(scene.app.world().insert(wall, collision3d::Solid{}));
    scene.app.run_frames(1);
    CHECK(!scene.app.world().get<interact3d::Usable>(near)->aimed);
    // An open door (a hidden wall) does not.
    CHECK(scene.app.world().insert(wall, transform2d::Hidden{}));
    scene.app.run_frames(1);
    CHECK(scene.app.world().get<interact3d::Usable>(near)->aimed);
    CHECK(scene.app.world().insert(near, transform2d::Disabled{}));
    scene.app.run_frames(1);
    CHECK(!scene.app.world().get<interact3d::Aim>(scene.eye)->has_target);
}

TEST_CASE("interact3d: a use adds to a field, of a tagged entity or its own, and can vanish") {
    Scene scene;
    const Entity bag = scene.app.world().spawn();
    CHECK(scene.app.world().insert(bag, tag::Tag{0U}));
    CHECK(scene.app.world().insert(bag, transform3d::Scale{0.0F, 0.0F, 0.0F}));
    interact3d::Usable stone;
    stone.field = scene.field("transform3d.Scale.x");
    stone.value = 2.0F;
    stone.source = 0U;
    stone.vanish = true;
    const Entity picked = scene.usable(-2.0F, stone);
    scene.app.run_frames(1);
    scene.press_use();
    scene.app.run_frames(2);
    CHECK(!scene.app.world().is_alive(picked));
    CHECK(scene.app.world().get<transform3d::Scale>(bag)->x == 2.0F);
}

TEST_CASE("interact3d: what needs a number is refused under it") {
    Scene scene;
    scene.app.world().insert_resource(ge::app::ActionNames{{"use", "opened", "refused"}});
    const Entity bag = scene.app.world().spawn();
    CHECK(scene.app.world().insert(bag, tag::Tag{7}));
    CHECK(scene.app.world().insert(bag, transform3d::Position{5.0F, 0.0F, 0.0F}));
    interact3d::Usable thing;
    thing.action = opened;
    thing.vanish = true;
    thing.source = 7;
    thing.field = scene.field("transform3d.Position.y");
    thing.needs = 8.0F;
    thing.needs_from = 7;
    thing.needs_field = scene.field("transform3d.Position.x");
    thing.refused_action = 2;
    const Entity target = scene.usable(-2.0F, thing);
    int raised = 0;
    int refused = 0;
    scene.app.add_system(
        ge::app::Stage::FixedUpdate,
        [&](ge::ecs::World& world) {
            raised += world.resource<ge::app::Actions>()->pressed("opened") ? 1 : 0;
            refused += world.resource<ge::app::Actions>()->pressed("refused") ? 1 : 0;
        },
        "test.read");
    scene.app.run_frames(1);
    scene.press_use();
    scene.app.run_frames(2);
    CHECK(scene.app.world().is_alive(target));
    CHECK(scene.app.world().get<transform3d::Position>(bag)->y == 0.0F);
    CHECK(raised == 0);
    CHECK(refused == 1);
    scene.app.world().get<transform3d::Position>(bag)->x = 8.0F;
    scene.press_use();
    scene.app.run_frames(2);
    CHECK(!scene.app.world().is_alive(target));
    CHECK(scene.app.world().get<transform3d::Position>(bag)->y == 1.0F);
    CHECK(raised == 1);
    CHECK(refused == 1);
}

TEST_CASE("interact3d: of a heap one takes what there is room for, and the rest stays") {
    Scene scene;
    scene.app.world().insert_resource(ge::app::ActionNames{{"use", "opened", "refused"}});
    const Entity bag = scene.app.world().spawn();
    CHECK(scene.app.world().insert(bag, tag::Tag{7}));
    CHECK(scene.app.world().insert(bag, transform3d::Position{2.5F, 0.0F, 0.0F}));
    interact3d::Usable heap;
    heap.vanish = true;
    heap.source = 7;
    heap.field = scene.field("transform3d.Position.y");
    heap.value = 10.0F;
    heap.needs = 0.5F; // each one
    heap.needs_each = true;
    heap.needs_from = 7;
    heap.needs_field = scene.field("transform3d.Position.x"); // the room that is left
    const Entity target = scene.usable(-2.0F, heap);
    scene.app.run_frames(1);
    scene.press_use();
    scene.app.run_frames(2);
    CHECK(scene.app.world().is_alive(target)); // room for five of them
    CHECK(scene.app.world().get<interact3d::Usable>(target)->value == 5.0F);
    CHECK(scene.app.world().get<transform3d::Position>(bag)->y == 5.0F);
    scene.app.world().get<transform3d::Position>(bag)->x = 0.25F; // not even one
    scene.press_use();
    scene.app.run_frames(2);
    CHECK(scene.app.world().get<interact3d::Usable>(target)->value == 5.0F);
    CHECK(scene.app.world().get<transform3d::Position>(bag)->y == 5.0F);
    scene.app.world().get<transform3d::Position>(bag)->x = 2.5F;
    scene.press_use();
    scene.app.run_frames(2);
    CHECK(!scene.app.world().is_alive(target));
    CHECK(scene.app.world().get<transform3d::Position>(bag)->y == 10.0F);
}

TEST_CASE("interact3d: assist aims near the middle, dwell uses by looking") {
    Scene scene;
    // Off to the side by about 11 degrees.
    const Entity side = scene.app.world().spawn();
    CHECK(scene.app.world().insert(side, transform3d::Position{0.4F, 1.6F, -2.0F}));
    CHECK(scene.app.world().insert(side, collision3d::Sphere{0.1F}));
    CHECK(scene.app.world().insert(side, interact3d::Usable{}));
    scene.app.run_frames(1);
    CHECK(!scene.app.world().get<interact3d::Usable>(side)->aimed);
    auto& aim = *scene.app.world().get<interact3d::Aim>(scene.eye);
    aim.assist = 15.0F;
    aim.dwell = 0.5F;
    scene.app.run_frames(1);
    CHECK(scene.app.world().get<interact3d::Usable>(side)->aimed);
    scene.app.run_frames(60); // a second of looking: used once
    CHECK(scene.app.world().get<interact3d::Usable>(side)->uses == 1U);
    // Looking away and back uses it again.
    scene.app.world().get<transform3d::Rotation>(scene.eye)->yaw = 90.0F;
    scene.app.run_frames(2);
    scene.app.world().get<transform3d::Rotation>(scene.eye)->yaw = 0.0F;
    scene.app.run_frames(40);
    CHECK(scene.app.world().get<interact3d::Usable>(side)->uses == 2U);
}

TEST_CASE("interact3d: the prompt shows what is aimed at, and hides otherwise") {
    Scene scene;
    interact3d::Usable door;
    door.prompt = 3U;
    const Entity target = scene.usable(-2.0F, door);
    const Entity words = scene.app.world().spawn();
    CHECK(scene.app.world().insert(words, text2d::Text{}));
    CHECK(scene.app.world().insert(words, interact3d::Prompt{}));
    const Entity key = scene.app.world().spawn();
    text2d::Text label;
    label.string = 7U;
    CHECK(scene.app.world().insert(key, label));
    CHECK(scene.app.world().insert(key, interact3d::Prompt{true, 200U}));
    scene.app.run_frames(1);
    CHECK(scene.app.world().get<text2d::Text>(words)->string == 3U);
    CHECK(scene.app.world().get<text2d::Text>(words)->alpha == 255U);
    CHECK(scene.app.world().get<text2d::Text>(key)->string == 7U);
    CHECK(scene.app.world().get<text2d::Text>(key)->alpha == 200U);
    CHECK(scene.app.world().insert(target, transform2d::Hidden{}));
    scene.app.run_frames(1);
    CHECK(scene.app.world().get<text2d::Text>(words)->alpha == 0U);
    CHECK(scene.app.world().get<text2d::Text>(key)->alpha == 0U);
}

TEST_CASE("interact3d: what is put down lies in front of whoever drops it, on what is there") {
    Scene scene;
    CHECK(scene.app.world().insert(scene.eye, tag::Tag{0U}));
    auto& turned = *scene.app.world().get<transform3d::Rotation>(scene.eye);
    turned.yaw = 90.0F;    // towards -X,
    turned.pitch = -60.0F; // looking down: only the way along the ground counts
    const auto put = [&scene](const interact3d::PutDown& how) {
        const Entity thing = scene.app.world().spawn();
        CHECK(scene.app.world().insert(thing, transform3d::Position{}));
        CHECK(scene.app.world().insert(thing, transform3d::Rotation{}));
        CHECK(scene.app.world().insert(thing, how));
        scene.app.run_frames(1);
        CHECK(!scene.app.world().has<interact3d::PutDown>(thing));
        return *scene.app.world().get<transform3d::Position>(thing);
    };
    const auto near = [](float a, float b) { return std::abs(a - b) < 0.01F; };
    interact3d::PutDown how;
    how.from = 0U;
    how.distance = 1.5F;
    auto at = put(how); // nothing under it: at the height of the eye
    CHECK(near(at.x, -1.5F));
    CHECK(near(at.y, 1.6F));
    CHECK(near(at.z, 0.0F));
    const auto solid = [&scene](transform3d::Position where, collision3d::Box box) {
        const Entity entity = scene.app.world().spawn();
        CHECK(scene.app.world().insert(entity, where));
        CHECK(scene.app.world().insert(entity, box));
        CHECK(scene.app.world().insert(entity, collision3d::Solid{}));
    };
    solid({-1.5F, -0.5F, 0.0F}, {4.0F, 1.0F, 4.0F}); // a floor whose top is at 0
    how.above = 0.1F;
    at = put(how);
    CHECK(near(at.y, 0.1F));
    solid({-1.5F, 1.5F, 0.0F}, {1.0F, 3.0F, 4.0F}); // a wall a metre ahead
    at = put(how);
    CHECK(near(at.x, -0.7F));
}

TEST_CASE("interact3d: what is put down waits for whoever drops it") {
    Scene scene;
    const Entity thing = scene.app.world().spawn();
    CHECK(scene.app.world().insert(thing, transform3d::Position{5.0F, 0.0F, 0.0F}));
    interact3d::PutDown how;
    how.from = 1U;
    CHECK(scene.app.world().insert(thing, how));
    scene.app.run_frames(2);
    CHECK(scene.app.world().has<interact3d::PutDown>(thing));
    CHECK(scene.app.world().get<transform3d::Position>(thing)->x == 5.0F);
}

TEST_CASE("interact3d: what leaves a hand is seen going to its place, and used only there") {
    Scene scene;
    auto& world = scene.app.world();
    CHECK(world.insert(scene.eye, tag::Tag{0U}));
    const Entity hand = world.spawn();
    CHECK(world.insert(hand, tag::Tag{1U}));
    CHECK(world.insert(hand, transform3d::Position{0.3F, 1.4F, -0.5F}));
    const Entity floor = world.spawn();
    CHECK(world.insert(floor, transform3d::Position{0.0F, -0.5F, 0.0F}));
    CHECK(world.insert(floor, collision3d::Box{8.0F, 1.0F, 8.0F}));
    CHECK(world.insert(floor, collision3d::Solid{}));
    const Entity thing = world.spawn();
    CHECK(world.insert(thing, transform3d::Position{}));
    CHECK(world.insert(thing, transform3d::Rotation{}));
    interact3d::PutDown how;
    how.from = 0U;
    how.leaves = 1U;
    how.distance = 1.5F;
    how.seconds = 0.5F;
    how.arc = 0.5F;
    how.turns = 1.0F;
    how.down_action = opened;
    CHECK(world.insert(thing, how));
    const auto near = [](float a, float b) { return std::abs(a - b) < 0.02F; };
    const auto at = [&world, thing] { return *world.get<transform3d::Position>(thing); };
    scene.app.run_frames(1);
    CHECK(near(at().x, 0.3F));
    CHECK(near(at().y, 1.4F));
    CHECK(near(at().z, -0.5F));
    CHECK(world.has<transform2d::Disabled>(thing));
    world.get<transform3d::Position>(hand)->x = 5.0F; // it left already
    scene.app.run_frames(15);                         // halfway
    CHECK(near(at().x, 0.15F));
    CHECK(near(at().y, 1.2F));
    CHECK(near(at().z, -1.0F));
    CHECK(near(std::abs(world.get<transform3d::Orientation>(thing)->x), 1.0F)); // upside down
    scene.app.run_frames(16);
    CHECK(near(at().x, 0.0F));
    CHECK(near(at().y, 0.0F));
    CHECK(near(at().z, -1.5F));
    CHECK(near(std::abs(world.get<transform3d::Orientation>(thing)->w), 1.0F));
    CHECK(!world.has<transform2d::Disabled>(thing));
    CHECK(!world.has<interact3d::PutDown>(thing));
}

TEST_CASE("interact3d: what is put down lies on the ground of the world, and leans with it") {
    Scene scene;
    auto& world = scene.app.world();
    CHECK(world.insert(scene.eye, tag::Tag{0U}));
    // A slope that goes up by one for two, away from the eye.
    transform3d::Ground ground;
    ground.reliefs.push_back({scene.eye, std::make_shared<const ge::HeightField>(
                                             -10.0F, -10.0F, 20.0F, 2U, 2U,
                                             std::vector<float>{5.0F, 5.0F, -5.0F, -5.0F})});
    world.insert_resource(std::move(ground));
    const Entity thing = world.spawn();
    CHECK(world.insert(thing, transform3d::Position{}));
    CHECK(world.insert(thing, transform3d::Rotation{}));
    interact3d::PutDown how;
    how.from = 0U;
    how.distance = 1.5F;
    how.above = 0.1F;
    how.lean = 1.0F;
    CHECK(world.insert(thing, how));
    scene.app.run_frames(1);
    CHECK(std::abs(world.get<transform3d::Position>(thing)->y - 0.85F) < 0.01F);
    const auto& turned = *world.get<transform3d::Orientation>(thing);
    const ge::Vec3 up =
        ge::rotate(ge::Quat{turned.x, turned.y, turned.z, turned.w}, {0.0F, 1.0F, 0.0F});
    CHECK(std::abs(up.y - 0.894F) < 0.01F);
    CHECK(std::abs(up.z - 0.447F) < 0.01F);
}
