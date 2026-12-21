#include "ge/app/app.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/spawn.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/waves/waves.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <vector>

namespace {

namespace transform2d = ge::mod::transform2d;
namespace waves = ge::mod::waves;

constexpr std::uint32_t life = 7U; // any field: the spawner only notes what it is asked

/// One thing every 100 ticks; the spawner keeps the factors asked for each of them.
struct Siege {
    ge::app::App app;
    std::shared_ptr<std::vector<ge::app::SpawnRequest>> asked =
        std::make_shared<std::vector<ge::app::SpawnRequest>>();

    Siege() {
        transform2d::install(app);
        ge::mod::tag::install(app);
        waves::install(app);
        app.world().insert_resource(ge::app::ActionNames{{"go"}});
        app.set_prefab_spawner(
            [asked = asked](ge::app::App&, const ge::app::SpawnRequest& request) {
                asked->push_back(request);
            });
        waves::WaveController controller;
        controller.start_action = 0U;
        controller.auto_next = true;
        controller.rest_ticks = 1U;
        CHECK(app.world().insert(app.world().spawn(), controller));
        app.world().resource<ge::app::Actions>()->raise("go");
    }

    void group(std::uint32_t wave, std::uint32_t count) {
        waves::WaveGroup setup;
        setup.wave = wave;
        setup.count = count;
        setup.interval_ticks = 100U;
        CHECK(app.world().insert(app.world().spawn(), setup));
    }

    void grow(waves::Growth growth) {
        growth.field = life;
        growth.every_ticks = 100U;
        CHECK(app.world().insert(app.world().spawn(), growth));
    }

    /// What the life of the thing number i was multiplied by, all its Growths together.
    [[nodiscard]] double factor(std::size_t i) const {
        double all = 1.0;
        for (const auto& [field, factor] : asked->at(i).factors) {
            CHECK(field == life);
            all *= factor;
        }
        return all;
    }
};

bool near(double a, double b) {
    return std::abs(a - b) < 0.02;
}

} // namespace

TEST_CASE("waves: without a Growth, things are what their prefab says") {
    Siege siege;
    siege.group(1U, 2U);
    siege.app.run_frames(150);
    REQUIRE(siege.asked->size() == 2U);
    CHECK(siege.asked->back().factors.empty());
}

TEST_CASE("waves: a Growth makes each thing stronger than the ones before, evenly or compound") {
    Siege even;
    even.group(1U, 4U);
    even.grow({.share = 0.5F});
    even.app.run_frames(320);
    REQUIRE(even.asked->size() == 4U);
    CHECK(near(even.factor(0), 1.0));
    CHECK(near(even.factor(3), 2.5));

    Siege compound;
    compound.group(1U, 4U);
    compound.grow({.share = 0.5F, .compound = true});
    compound.app.run_frames(320);
    REQUIRE(compound.asked->size() == 4U);
    CHECK(near(compound.factor(3), 3.375));
}

TEST_CASE("waves: a second Growth adds to the first from its hour on, and most stops one") {
    Siege siege;
    siege.group(1U, 5U);
    siege.grow({.share = 1.0F, .most = 3.0F});
    siege.grow({.share = 1.0F, .from_ticks = 200U});
    siege.app.run_frames(420);
    REQUIRE(siege.asked->size() == 5U);
    CHECK(near(siege.factor(2), 3.0));
    CHECK(near(siege.factor(4), 9.0)); // 3 at most, times 1 + 2
}

TEST_CASE("waves: a Growth by wave counts the waves, and one of a wave serves it alone") {
    Siege siege;
    siege.group(1U, 1U);
    siege.group(2U, 1U);
    siege.group(3U, 1U);
    siege.grow({.share = 0.5F, .by_wave = true});
    siege.grow({.share = 1.0F, .by_wave = true, .wave = 2U});
    siege.app.run_frames(60);
    REQUIRE(siege.asked->size() == 3U);
    CHECK(near(siege.factor(0), 1.0));
    CHECK(near(siege.factor(1), 3.0)); // 1.5 × 2
    CHECK(near(siege.factor(2), 2.0));
}
