#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/mod/blend/blend.gen.hpp"
#include "ge/mod/light3d/light3d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"
#include "ge/mod/wind3d/wind3d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>

namespace {

namespace blend = ge::mod::blend;
namespace light3d = ge::mod::light3d;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;
namespace wind3d = ge::mod::wind3d;

constexpr std::uint32_t world_tag = 3;

struct Scene {
    ge::app::App app;
    ge::ecs::Entity painted;

    explicit Scene(float length, bool smooth = false) {
        transform2d::install(app);
        transform3d::install(app);
        tag::install(app);
        wind3d::install(app);
        light3d::install(app);
        blend::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        painted = app.world().spawn();
        blend::Blend made;
        made.length = length;
        made.smooth = smooth;
        add(painted, tag::Tag{world_tag});
        add(painted, made);
    }

    template <typename Component>
    void add(ge::ecs::Entity entity, const Component& component) {
        CHECK(app.world().insert(entity, component));
    }

    template <typename Component>
    ge::ecs::Entity key(float at, const Component& state) {
        const ge::ecs::Entity entity = app.world().spawn();
        add(entity, blend::Key{world_tag, at});
        add(entity, state);
        return entity;
    }

    /// The state of the painted entity when the number is `now`.
    template <typename Component>
    Component at(float now) {
        app.world().get<blend::Blend>(painted)->now = now;
        app.run_frames(1);
        const auto* found = app.world().get<Component>(painted);
        CHECK(found != nullptr);
        return found == nullptr ? Component{} : *found;
    }
};

light3d::Fog fog(std::uint32_t red, float end, bool sky) {
    light3d::Fog made;
    made.red = red;
    made.end = end;
    made.sky = sky;
    return made;
}

bool close_to(float a, float b) {
    return std::fabs(a - b) < 1e-3F;
}

} // namespace

TEST_CASE("blend: what two keys differ in slides from one to the other") {
    Scene scene(0.0F);
    light3d::Fog mine;
    mine.start = 7.0F; // the keys say nothing of it: both have the default
    scene.add(scene.painted, mine);
    scene.key(10.0F, fog(200, 100.0F, true)); // in any order
    scene.key(0.0F, fog(100, 50.0F, false));
    CHECK(scene.at<light3d::Fog>(5.0F).red == 150);
    CHECK(close_to(scene.at<light3d::Fog>(2.0F).end, 60.0F));
    CHECK(!scene.at<light3d::Fog>(4.0F).sky);
    CHECK(scene.at<light3d::Fog>(6.0F).sky);
    CHECK(close_to(scene.at<light3d::Fog>(6.0F).start, 7.0F));
    // Beyond the keys, it stays as the nearest one.
    CHECK(scene.at<light3d::Fog>(-3.0F).red == 100);
    CHECK(scene.at<light3d::Fog>(40.0F).red == 200);
}

TEST_CASE("blend: a number that comes round goes from the last key to the first") {
    Scene scene(24.0F, true);
    scene.add(scene.painted, light3d::Fog{});
    scene.key(22.0F, fog(0, 50.0F, false));
    scene.key(6.0F, fog(200, 50.0F, false));
    CHECK(scene.at<light3d::Fog>(2.0F).red == 100);
    CHECK(scene.at<light3d::Fog>(26.0F).red == 100);
    CHECK(scene.at<light3d::Fog>(-22.0F).red == 100);
    CHECK(scene.at<light3d::Fog>(14.0F).red == 100);
    // Smooth: slow near a key.
    CHECK(scene.at<light3d::Fog>(24.0F).red == 31);
}

TEST_CASE("blend: a component only some keys have goes between those") {
    Scene scene(0.0F);
    scene.add(scene.painted, light3d::Fog{});
    scene.add(scene.painted, wind3d::Wind{});
    wind3d::Wind calm;
    calm.speed = 0.0F;
    wind3d::Wind storm;
    storm.speed = 20.0F;
    scene.add(scene.key(0.0F, fog(0, 50.0F, false)), calm);
    scene.key(5.0F, fog(100, 50.0F, false));
    scene.add(scene.key(10.0F, fog(0, 50.0F, false)), storm);
    CHECK(scene.at<light3d::Fog>(5.0F).red == 100);
    CHECK(close_to(scene.at<wind3d::Wind>(5.0F).speed, 10.0F));
}

TEST_CASE("blend: two keys at one value make a jump, and the number may be another's") {
    Scene scene(0.0F);
    scene.add(scene.painted, light3d::Fog{});
    scene.key(0.0F, fog(0, 50.0F, false));
    scene.key(5.0F, fog(100, 50.0F, false));
    scene.key(5.0F, fog(200, 50.0F, false));
    scene.key(10.0F, fog(200, 60.0F, false));
    CHECK(scene.at<light3d::Fog>(4.999F).red == 100);
    CHECK(scene.at<light3d::Fog>(5.0F).red == 200);

    const ge::ecs::Entity gauge = scene.app.world().spawn();
    scene.add(gauge, tag::Tag{8});
    scene.add(gauge, transform2d::Position{2.5F, 0.0F});
    auto* made = scene.app.world().get<blend::Blend>(scene.painted);
    made->source = 8;
    const auto& entries = scene.app.world().resource<ge::app::FieldTable>()->entries;
    for (std::uint32_t i = 0; i < static_cast<std::uint32_t>(entries.size()); ++i) {
        if (entries[i].name == "transform2d.Position.x") {
            made->field = i;
        }
    }
    CHECK(scene.at<light3d::Fog>(9.0F).red == 50);
    CHECK(close_to(scene.app.world().get<blend::Blend>(scene.painted)->now, 2.5F));
}
