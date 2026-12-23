#include "ge/app/app.hpp"
#include "ge/app/audio.hpp"
#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/lists.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/snapshot.hpp"
#include "ge/app/time.hpp"
#include "ge/mod/sound/sound.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace {

namespace sound = ge::mod::sound;
namespace tag = ge::mod::tag;
namespace transform2d = ge::mod::transform2d;

constexpr std::uint32_t beep = 0;
constexpr std::uint32_t step_1 = 1; // step_1, step_2, step_3
constexpr std::uint32_t music = 4;
constexpr std::uint32_t hum = 5;

struct Scene {
    ge::app::App app;
    std::shared_ptr<ge::app::RecordingAudio> audio = std::make_shared<ge::app::RecordingAudio>();
    std::uint32_t x_field = 0;
    std::uint32_t y_field = 0;

    Scene() {
        transform2d::install(app);
        tag::install(app);
        sound::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        app.world().insert_resource(ge::app::AudioBackend{audio});
        app.world().insert_resource(ge::app::ActionNames{{"click"}});
        ge::app::ListNames lists;
        lists.lists.emplace_back("sound", std::vector<std::string>{"beep", "step_1", "step_2",
                                                                   "step_3", "music", "hum"});
        app.world().insert_resource(std::move(lists));
        const auto* table = app.world().resource<ge::app::FieldTable>();
        REQUIRE(table != nullptr);
        for (std::uint32_t i = 0; i < static_cast<std::uint32_t>(table->entries.size()); ++i) {
            if (table->entries[i].name == "transform2d.Position.x") {
                x_field = i;
            } else if (table->entries[i].name == "transform2d.Position.y") {
                y_field = i;
            }
        }
    }

    template <typename... Components>
    ge::ecs::Entity spawn(Components... components) {
        const ge::ecs::Entity entity = app.world().spawn();
        const bool all_inserted = (app.world().insert(entity, components) && ...);
        CHECK(all_inserted);
        return entity;
    }

    void press(std::uint64_t tick) {
        auto* script = app.world().resource<ge::app::ScriptedInput>();
        script->add(tick, "click", 1.0F);
        script->add(tick + 1, "click", 0.0F);
    }

    transform2d::Position& position(ge::ecs::Entity entity) {
        return *app.world().get<transform2d::Position>(entity);
    }
};

namespace {

/// One of the variants of the step, at a pitch within its spread, not a loop.
void check_step(const ge::app::RecordingAudio::Started& started) {
    CHECK(started.sound.starts_with("step_"));
    CHECK(started.pitch >= 0.9F);
    CHECK(started.pitch <= 1.1F);
    CHECK(!started.loop);
}

/// A playing Loop follows its volume, and stops once its entity is Disabled.
void quieter_then_stopped(Scene& scene, ge::ecs::Entity entity) {
    scene.app.world().get<sound::Loop>(entity)->volume = 0.25F;
    scene.app.run_frames(60);
    CHECK(scene.audio->started()[0].volume == 0.25F);
    CHECK(scene.app.world().insert(entity, transform2d::Disabled{})); // no longer wanted
    scene.app.run_frames(60);
    CHECK(scene.audio->started()[0].stopped);
    CHECK(scene.audio->playing() == 0U);
}

} // namespace

TEST_CASE("sound: a Sound plays on its action, once a press, a variant each time") {
    Scene scene;
    sound::Sound click;
    click.sound = step_1;
    click.variants = 3;
    click.action = 0;
    click.pitch_spread = 0.1F;
    const auto entity = scene.spawn(click);
    scene.press(1);
    scene.press(4);
    scene.press(7);
    scene.app.run_frames(10);
    REQUIRE(scene.audio->started().size() == 3U);
    for (const auto& started : scene.audio->started()) {
        check_step(started);
    }
    CHECK(scene.app.world().get<sound::Sound>(entity)->plays == 3U);
}

TEST_CASE("sound: an OnChange plays when its number grows, or crosses a value") {
    Scene scene;
    sound::OnChange grows;
    grows.sound = beep;
    grows.field = scene.x_field;
    const auto counter = scene.spawn(transform2d::Position{0.0F, 0.0F}, grows);
    sound::OnChange appears;
    appears.sound = hum;
    appears.field = scene.y_field;
    appears.crosses = true;
    appears.at = 0.5F;
    const auto radius = scene.spawn(transform2d::Position{0.0F, 0.0F}, appears);
    scene.app.run_frames(2);
    CHECK(scene.audio->started().empty()); // nothing on the first tick
    scene.position(counter).x = 1.0F;
    scene.position(radius).y = 0.3F; // still under
    scene.app.run_frames(1);
    scene.position(radius).y = 5.0F;
    scene.app.run_frames(1);
    scene.position(radius).y = 9.0F; // already above: nothing more
    scene.app.run_frames(1);
    REQUIRE(scene.audio->played().size() == 2U);
    CHECK(scene.audio->played()[0] == "beep");
    CHECK(scene.audio->played()[1] == "hum");
}

TEST_CASE("sound: an OnChange with falls plays when its number goes down") {
    Scene scene;
    sound::OnChange falls;
    falls.sound = beep;
    falls.field = scene.x_field;
    falls.falls = true;
    const auto entity = scene.spawn(transform2d::Position{5.0F, 0.0F}, falls);
    scene.app.run_frames(1);
    scene.position(entity).x = 6.0F;
    scene.app.run_frames(1);
    CHECK(scene.audio->started().empty());
    scene.position(entity).x = 2.0F;
    scene.app.run_frames(1);
    CHECK(scene.audio->started().size() == 1U);
}

TEST_CASE("sound: an OnChange with every plays each time its number has gone that much further") {
    Scene scene;
    sound::OnChange paces;
    paces.sound = beep;
    paces.field = scene.x_field;
    paces.every = 2.0F;
    paces.at = 1.0F; // at 1, 3, 5...
    const auto walker = scene.spawn(transform2d::Position{0.0F, 0.0F}, paces);
    const auto heard_at = [&](float x) {
        scene.position(walker).x = x;
        scene.app.run_frames(1);
        return scene.audio->started().size();
    };
    CHECK(heard_at(0.0F) == 0U); // nothing on the first tick
    CHECK(heard_at(0.9F) == 0U);
    CHECK(heard_at(1.1F) == 1U);
    CHECK(heard_at(2.9F) == 1U); // however little it grows each tick, it adds up
    CHECK(heard_at(3.0F) == 2U);
    CHECK(heard_at(3.0F) == 2U); // it stands still
    CHECK(heard_at(9.5F) == 3U); // three at once: one sound
    CHECK(heard_at(0.0F) == 3U); // set back to its start
    CHECK(heard_at(1.5F) == 4U);
}

TEST_CASE("sound: an OnChange with every and falls plays on the way down, below 0 too") {
    Scene scene;
    sound::OnChange paces;
    paces.sound = beep;
    paces.field = scene.x_field;
    paces.every = 2.0F;
    paces.falls = true;
    paces.crosses = true; // of no effect with every
    const auto entity = scene.spawn(transform2d::Position{3.0F, 0.0F}, paces);
    const auto heard_at = [&](float x) {
        scene.position(entity).x = x;
        scene.app.run_frames(1);
        return scene.audio->started().size();
    };
    CHECK(heard_at(3.0F) == 0U);
    CHECK(heard_at(5.0F) == 0U); // up
    CHECK(heard_at(3.5F) == 1U);
    CHECK(heard_at(1.0F) == 2U);
    CHECK(heard_at(-1.0F) == 3U);
    CHECK(heard_at(-3.0F) == 4U);
}

TEST_CASE("sound: a Repeat plays at its pace while both numbers stay within bounds") {
    Scene scene;
    sound::Repeat steps;
    steps.sound = step_1;
    steps.field = scene.x_field;
    steps.low = 10.0F;
    steps.absolute = true;
    steps.also = scene.y_field;
    steps.also_low = 1.0F;
    steps.every = 0.25F; // 15 ticks
    const auto walker = scene.spawn(transform2d::Position{-20.0F, 1.0F}, steps);
    scene.app.run_frames(31); // ticks 0, 15 and 30
    CHECK(scene.audio->started().size() == 3U);
    scene.position(walker).y = 0.0F; // in the air
    scene.app.run_frames(30);
    CHECK(scene.audio->started().size() == 3U);
    CHECK(scene.app.world().get<sound::Repeat>(walker)->clock == 0.0F);
}

TEST_CASE("sound: nothing repeats nor changes while the game is paused, actions still sound") {
    Scene scene;
    sound::Repeat steps;
    steps.sound = step_1;
    steps.field = scene.x_field;
    scene.spawn(transform2d::Position{1.0F, 0.0F}, steps);
    sound::Sound click;
    click.action = 0;
    scene.spawn(click);
    scene.app.world().resource<ge::app::Time>()->paused = true;
    scene.press(1);
    scene.app.run_frames(10);
    REQUIRE(scene.audio->played().size() == 1U);
    CHECK(scene.audio->played()[0] == "beep");
}

TEST_CASE("sound: a Loop starts when wanted, fades, follows its volume, stops when not") {
    Scene scene;
    sound::Loop loop;
    loop.sound = music;
    loop.music = true;
    loop.fade = 0.5F; // 30 ticks from silent to full
    const auto entity = scene.spawn(loop);
    scene.app.run_frames(15);
    REQUIRE(scene.audio->started().size() == 1U);
    const auto& started = scene.audio->started()[0];
    CHECK(started.loop);
    CHECK(started.bus == ge::app::AudioBus::Music);
    CHECK(started.volume > 0.45F);
    CHECK(started.volume < 0.55F);
    scene.app.run_frames(30);
    CHECK(scene.app.world().get<sound::Loop>(entity)->audible == 1.0F);
    quieter_then_stopped(scene, entity);
}

TEST_CASE("sound: Loops of one sound make one, which goes on when one of them goes") {
    Scene scene;
    sound::Loop loop;
    loop.sound = hum;
    loop.fade = 0.0F;
    const auto first = scene.spawn(loop);
    loop.volume = 0.5F;
    scene.spawn(loop);
    scene.app.run_frames(3);
    REQUIRE(scene.audio->started().size() == 1U);
    CHECK(scene.audio->started()[0].volume == 1.0F); // the loudest
    CHECK(scene.app.world().despawn(first));         // a scene ends, the next one wants it too
    scene.app.run_frames(3);
    CHECK(scene.audio->started().size() == 1U);
    CHECK(scene.audio->started()[0].volume == 0.5F);
    CHECK(!scene.audio->started()[0].stopped);
}

TEST_CASE("sound: a Loop switched off, then on, starts from its beginning again") {
    Scene scene;
    sound::Loop loop;
    loop.sound = hum;
    loop.fade = 0.0F;
    const auto entity = scene.spawn(loop);
    scene.app.run_frames(2);
    scene.app.world().get<sound::Loop>(entity)->on = false;
    scene.app.run_frames(2);
    scene.app.world().get<sound::Loop>(entity)->on = true;
    scene.app.run_frames(2);
    REQUIRE(scene.audio->started().size() == 2U);
    CHECK(scene.audio->started()[0].stopped);
    CHECK(!scene.audio->started()[1].stopped);
}

} // namespace

TEST_CASE("sound: a Loop that comes to be heard from somewhere is started again, placed") {
    Scene scene;
    sound::Loop loop;
    loop.sound = hum;
    const ge::ecs::Entity entity = scene.spawn(loop);
    scene.app.run_frames(2);
    CHECK(scene.app.world().insert(entity, sound::Heard{1.0F, 0.5F}));
    scene.app.run_frames(2);
    REQUIRE(scene.audio->started().size() == 2);
    CHECK(scene.audio->started()[0].stopped);
    CHECK(!scene.audio->started()[1].stopped);
    CHECK(scene.audio->started()[1].placed);
}

TEST_CASE("sound: Loops of one sound heard from two places make one, from between them") {
    Scene scene;
    sound::Loop loop;
    loop.sound = hum;
    loop.fade = 0.0F;
    const ge::ecs::Entity left = scene.spawn(loop, sound::Heard{0.6F, -1.0F});
    scene.spawn(loop, sound::Heard{0.2F, 1.0F});
    scene.app.run_frames(2);
    REQUIRE(scene.audio->started().size() == 1);
    const ge::app::RecordingAudio::Started& heard = scene.audio->started()[0];
    CHECK(heard.placed);
    CHECK(std::fabs(heard.volume - 0.6F) < 1e-4F);
    CHECK(std::fabs(heard.pan + 0.5F) < 1e-4F);
    // It goes over to the other side without a jump.
    *scene.app.world().get<sound::Heard>(left) = sound::Heard{0.0F, 0.0F};
    scene.app.run_frames(1);
    CHECK(scene.audio->started()[0].pan < 0.0F);
    scene.app.run_frames(60);
    CHECK(std::fabs(scene.audio->started()[0].pan - 1.0F) < 1e-4F);
}

TEST_CASE("sound: a Loop goes on as loud when the game is taken up again") {
    Scene scene;
    sound::Loop loop;
    loop.sound = music;
    loop.music = true;
    loop.fade = 2.0F;
    static_cast<void>(scene.spawn(loop));
    scene.app.run_frames(30); // a quarter of the way
    Scene next;
    CHECK(ge::app::restore_snapshot(next.app, ge::app::take_snapshot(scene.app).bytes).ok());
    scene.app.run_frames(1);
    next.app.run_frames(1);
    CHECK(next.app.world().fingerprint() == scene.app.world().fingerprint());
    REQUIRE(next.audio->started().size() == 1U);
    CHECK(next.audio->started()[0].volume == scene.audio->started()[0].volume);
    CHECK(next.audio->started()[0].volume > 0.2F);
}
