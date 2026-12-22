#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/mod/clock/clock.gen.hpp"

#include "mini_test.hpp"

#include <chrono>
#include <cmath>
#include <cstdint>

namespace {

namespace clock = ge::mod::clock;

constexpr std::uint32_t faster = 0U;
constexpr std::uint32_t slower = 1U;
constexpr std::uint32_t new_day = 2U;
constexpr std::uint32_t new_season = 3U;

ge::app::App game() {
    ge::app::App app;
    clock::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    app.world().insert_resource(ge::app::ActionNames{{"faster", "slower", "day", "season"}});
    return app;
}

clock::Clock& the_clock(ge::app::App& app, ge::ecs::Entity entity) {
    return *app.world().get<clock::Clock>(entity);
}

bool near(double a, double b) {
    return std::abs(a - b) < 0.01;
}

} // namespace

TEST_CASE("clock: the hour, the day, the season and the year follow the ticks") {
    ge::app::App app = game();
    const ge::ecs::Entity entity = app.world().spawn();
    clock::Clock made;
    made.day_seconds = 24.0F; // an hour a second
    made.start_hour = 6.0F;
    made.days_per_season = 2U;
    made.seasons = 2U;
    made.day_action = new_day;
    made.season_action = new_season;
    CHECK(app.world().insert(entity, made));
    app.run_frames(60); // one second: 7 o'clock
    CHECK(near(static_cast<double>(the_clock(app, entity).hour), 7.0));
    CHECK(the_clock(app, entity).day == 0U);
    bool day_turned = false;
    bool season_turned = false;
    for (int tick = 0; tick < 18 * 60; tick += 1) { // 18 hours on: 1 o'clock the next day
        app.run_frames(1);
        day_turned = day_turned || app.world().resource<ge::app::Actions>()->pressed("day");
        season_turned =
            season_turned || app.world().resource<ge::app::Actions>()->pressed("season");
    }
    CHECK(day_turned);
    CHECK(!season_turned);
    CHECK(the_clock(app, entity).day == 1U);
    CHECK(near(static_cast<double>(the_clock(app, entity).hour), 1.0));
    app.run_frames(24 * 60 * 3); // three days on: day 4, season 0 of year 1
    CHECK(the_clock(app, entity).day == 4U);
    CHECK(the_clock(app, entity).season == 0U);
    CHECK(the_clock(app, entity).year == 1U);
    CHECK(near(the_clock(app, entity).game_seconds, 91.0));
}

TEST_CASE("clock: the actions change the speed within 1 and most, and the engine runs it") {
    ge::app::App app = game();
    const ge::ecs::Entity entity = app.world().spawn();
    clock::Clock made;
    made.faster = faster;
    made.slower = slower;
    made.most = 4U;
    CHECK(app.world().insert(entity, made));
    for (int press = 0; press < 3; press += 1) {
        app.world().resource<ge::app::LiveInput>()->set("faster", 1.0F);
        app.run_frames(1);
        app.world().resource<ge::app::LiveInput>()->set("faster", 0.0F);
        app.run_frames(1);
    }
    CHECK(the_clock(app, entity).speed == 4U); // 2, 4, then held at most
    CHECK(app.world().resource<ge::app::Time>()->speed == 4U);
    const double lived = the_clock(app, entity).real_seconds;
    app.run_frames(60); // a simulated second lived as a quarter
    CHECK(near(the_clock(app, entity).real_seconds - lived, 0.25));
    app.advance(std::chrono::milliseconds(17)); // one frame of real time: four ticks
    CHECK(app.tick_count() == 6U + 60U + 4U);

    app.world().resource<ge::app::LiveInput>()->set("slower", 1.0F);
    app.run_frames(1);
    CHECK(the_clock(app, entity).speed == 2U);
    the_clock(app, entity).most = 1U; // the game takes the fast forward back
    app.run_frames(1);
    CHECK(the_clock(app, entity).speed == 1U);
}
