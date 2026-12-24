#include "ge/app/app.hpp"
#include "ge/app/audio.hpp"
#include "ge/app/input.hpp"
#include "ge/app/lists.hpp"
#include "ge/app/render.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/snapshot.hpp"
#include "ge/mod/camera3d/camera3d.gen.hpp"
#include "ge/mod/sound/sound.gen.hpp"
#include "ge/mod/sound3d/sound3d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace {

namespace sound = ge::mod::sound;
namespace sound3d = ge::mod::sound3d;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

/// A world seen from the origin towards -Z: +X is on the right.
struct Scene {
    ge::app::App app;
    std::shared_ptr<ge::app::RecordingAudio> audio = std::make_shared<ge::app::RecordingAudio>();

    Scene() {
        transform2d::install(app);
        transform3d::install(app);
        tag::install(app);
        sound::install(app);
        sound3d::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::AudioBackend{audio});
        app.world().insert_resource(ge::app::ActionNames{{"hit"}});
        ge::app::ListNames lists;
        lists.lists.emplace_back("sound", std::vector<std::string>{"knock", "waves"});
        app.world().insert_resource(std::move(lists));
        look({0.0F, 0.0F, 0.0F}, {0.0F, 0.0F, -1.0F});
    }

    void look(ge::Vec3 eye, ge::Vec3 target) {
        ge::app::View3D view;
        view.eye = eye;
        view.target = target;
        app.world().insert_resource(view);
    }

    ge::ecs::Entity spawn(transform3d::Position at, const sound3d::Source& source) {
        const ge::ecs::Entity entity = app.world().spawn();
        CHECK(app.world().insert(entity, at));
        CHECK(app.world().insert(entity, source));
        return entity;
    }

    sound::Heard heard(ge::ecs::Entity entity) {
        const auto* found = app.world().get<sound::Heard>(entity);
        CHECK(found != nullptr);
        return found == nullptr ? sound::Heard{} : *found;
    }
};

bool close_to(float a, float b) {
    return std::fabs(a - b) < 1e-3F;
}

} // namespace

TEST_CASE("sound3d: a game taken up again is heard from its camera at its first tick") {
    const auto play = []() {
        auto scene = std::make_unique<Scene>();
        ge::mod::camera3d::install(scene->app);
        return scene;
    };
    const auto whole = play();
    const ge::ecs::Entity camera = whole->app.world().spawn();
    CHECK(whole->app.world().insert(camera, transform3d::Position{0.0F, 0.0F, 30.0F}));
    CHECK(whole->app.world().insert(camera, ge::mod::camera3d::Camera{}));
    sound3d::Source source;
    source.full = 1.0F;
    source.reach = 100.0F;
    const ge::ecs::Entity far = whole->spawn(transform3d::Position{}, source);
    whole->app.run_frames(5);
    const ge::app::Snapshot copy = ge::app::take_snapshot(whole->app);
    CHECK(copy.ok());
    const auto again = play();
    CHECK(ge::app::restore_snapshot(again->app, copy.bytes).ok());
    whole->app.run_frames(1);
    again->app.run_frames(1);
    CHECK(again->heard(far).volume < 0.9F);
    CHECK(again->heard(far).volume == whole->heard(far).volume);
    CHECK(again->app.world().fingerprint() == whole->app.world().fingerprint());
}

TEST_CASE("sound3d: a sound is as loud as it is near, from the side it is on") {
    Scene scene;
    sound3d::Source source;
    source.full = 2.0F;
    source.reach = 12.0F;
    source.falloff = 1.0F;
    source.width = 0.5F;
    const ge::ecs::Entity right = scene.spawn({7.0F, 0.0F, 0.0F}, source);
    const ge::ecs::Entity ahead = scene.spawn({0.0F, 0.0F, -2.0F}, source);
    const ge::ecs::Entity gone = scene.spawn({-13.0F, 0.0F, 0.0F}, source);
    const ge::ecs::Entity feet = scene.spawn({-0.5F, 0.0F, 0.0F}, source);
    scene.app.run_frames(1);
    CHECK(close_to(scene.heard(right).volume, 0.5F));
    CHECK(close_to(scene.heard(right).pan, 0.5F));
    CHECK(close_to(scene.heard(ahead).volume, 1.0F));
    CHECK(close_to(scene.heard(ahead).pan, 0.0F));
    CHECK(close_to(scene.heard(gone).volume, 0.0F));
    // At arm's length on the left: a quarter of the side it would have further away.
    CHECK(close_to(scene.heard(feet).volume, 1.0F));
    CHECK(close_to(scene.heard(feet).pan, -0.125F));
    // The player turns around: what was on the right is on the left.
    scene.look({0.0F, 0.0F, 0.0F}, {0.0F, 0.0F, 1.0F});
    scene.app.run_frames(1);
    CHECK(close_to(scene.heard(right).pan, -0.5F));
}

TEST_CASE("sound3d: the ambience of a place is all around inside it, and turns with it") {
    Scene scene;
    sound3d::Source shore;
    shore.full = 1.0F;
    shore.reach = 11.0F;
    shore.falloff = 1.0F;
    shore.width = 1.0F;
    shore.half_x = 20.0F;
    shore.half_z = 3.0F;
    const ge::ecs::Entity place = scene.spawn({0.0F, 0.0F, 0.0F}, shore);
    scene.app.run_frames(1);
    CHECK(close_to(scene.heard(place).volume, 1.0F));
    CHECK(close_to(scene.heard(place).pan, 0.0F));
    // Six metres behind its edge: straight behind, whatever its length.
    scene.look({12.0F, 0.0F, -9.0F}, {12.0F, 0.0F, -10.0F});
    scene.app.run_frames(1);
    CHECK(close_to(scene.heard(place).volume, 0.5F));
    CHECK(close_to(scene.heard(place).pan, 0.0F));
    // Turned a quarter, it is long the other way: nine metres to the left.
    CHECK(scene.app.world().insert(place, transform3d::Rotation{90.0F, 0.0F, 0.0F}));
    scene.app.run_frames(1);
    CHECK(close_to(scene.heard(place).volume, 0.2F));
    CHECK(close_to(scene.heard(place).pan, -1.0F));
}

TEST_CASE("sound3d: a blow and an ambience are played from where they are") {
    Scene scene;
    sound3d::Source source;
    source.full = 1.0F;
    source.reach = 11.0F;
    source.falloff = 1.0F;
    const ge::ecs::Entity blow = scene.spawn({6.0F, 0.0F, 0.0F}, source);
    sound::Sound knock;
    knock.action = 0;
    knock.volume = 0.8F;
    CHECK(scene.app.world().insert(blow, knock));
    const ge::ecs::Entity sea = scene.spawn({-6.0F, 0.0F, 0.0F}, source);
    sound::Loop waves;
    waves.sound = 1;
    waves.fade = 0.0F;
    CHECK(scene.app.world().insert(sea, waves));
    scene.app.world().resource<ge::app::ScriptedInput>()->add(2, "hit", 1.0F);
    scene.app.run_frames(4);
    REQUIRE(scene.audio->started().size() == 2);
    const ge::app::RecordingAudio::Started& looped = scene.audio->started()[0];
    CHECK(looped.sound == "waves");
    CHECK(looped.placed);
    CHECK(close_to(looped.volume, 0.5F));
    CHECK(close_to(looped.pan, -0.7F));
    const ge::app::RecordingAudio::Started& struck = scene.audio->started()[1];
    CHECK(struck.sound == "knock");
    CHECK(close_to(struck.volume, 0.4F));
    CHECK(close_to(struck.pan, 0.7F));
    // Too far, the ambience stops, and nothing more is started.
    scene.look({500.0F, 0.0F, 0.0F}, {500.0F, 0.0F, -1.0F});
    scene.app.run_frames(3);
    CHECK(scene.audio->playing() == 1);
}

TEST_CASE("sound3d: without a 3D view, sounds are heard as they are") {
    ge::app::App app;
    transform2d::install(app);
    transform3d::install(app);
    tag::install(app);
    sound::install(app);
    sound3d::install(app);
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform3d::Position{}));
    CHECK(app.world().insert(entity, sound3d::Source{}));
    app.run_frames(1);
    const auto* heard = app.world().get<sound::Heard>(entity);
    REQUIRE(heard != nullptr);
    CHECK(*heard == sound::Heard{});
}
