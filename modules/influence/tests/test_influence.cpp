#include "ge/app/app.hpp"
#include "ge/app/fields.hpp"
#include "ge/mod/camera2d/camera2d.gen.hpp"
#include "ge/mod/grid2d/grid2d.gen.hpp"
#include "ge/mod/influence/influence.gen.hpp"
#include "ge/mod/influence/map.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <optional>
#include <string>

namespace {

namespace camera2d = ge::mod::camera2d;
namespace grid2d = ge::mod::grid2d;
namespace influence = ge::mod::influence;
namespace transform2d = ge::mod::transform2d;

constexpr std::uint32_t beauty = 0U;
constexpr std::uint32_t noise = 1U;
constexpr std::uint32_t worth = 2U;

// A board of 10 by 1 cells of 1 unit whose first cell is centred on (0, 0).
struct Land {
    ge::app::App app;

    Land() {
        transform2d::install(app);
        camera2d::install(app);
        grid2d::install(app);
        influence::install(app);
        CHECK(app.module_problems().empty());
        CHECK(app.schedule().problems().empty());
        const auto board = app.world().spawn();
        CHECK(app.world().insert(board, transform2d::Position{4.5F, 0.0F}));
        grid2d::Grid grid;
        grid.columns = 10;
        grid.rows = 1;
        grid.cell_width = 1.0F;
        grid.cell_height = 1.0F;
        CHECK(app.world().insert(board, grid));
    }

    ge::ecs::Entity layer(std::uint32_t name, std::uint32_t every = 60U, float low = -1000.0F) {
        const auto entity = app.world().spawn();
        influence::Layer made;
        made.layer = name;
        made.every = every;
        made.low = low;
        CHECK(app.world().insert(entity, made));
        return entity;
    }

    ge::ecs::Entity source(std::uint32_t name, float x, float value, float radius,
                           float falloff = 1.0F) {
        const auto entity = app.world().spawn();
        CHECK(app.world().insert(entity, transform2d::Position{x, 0.0F}));
        CHECK(app.world().insert(entity, influence::Source{name, value, radius, falloff}));
        return entity;
    }

    [[nodiscard]] float at(std::uint32_t name, float x) const {
        return influence::value_at(app.world(), name, x, 0.0F).value_or(-99.0F);
    }
};

bool near(float a, float b) {
    return std::abs(a - b) < 0.001F;
}

std::uint32_t field_index(const ge::app::App& app, const std::string& name) {
    const auto* table = app.world().resource<ge::app::FieldTable>();
    const auto found = std::find_if(table->entries.begin(), table->entries.end(),
                                    [&name](const auto& entry) { return entry.name == name; });
    CHECK(found != table->entries.end());
    return static_cast<std::uint32_t>(found - table->entries.begin());
}

} // namespace

TEST_CASE("influence: a source gives less and less far from it, and a Sample reads it") {
    Land land;
    CHECK(!influence::value_at(land.app.world(), beauty, 0.0F, 0.0F).has_value());
    const auto map = land.layer(beauty);
    land.source(beauty, 0.0F, 10.0F, 4.0F);
    land.source(beauty, 9.0F, 3.0F, 1.0F, 0.0F); // flat: 3 at cells 8 and 9
    const auto reader = land.app.world().spawn();
    CHECK(land.app.world().insert(reader, transform2d::Position{2.2F, 0.0F}));
    CHECK(land.app.world().insert(reader, transform2d::Velocity{0.0F, 0.0F}));
    influence::Sample sample;
    sample.layer = beauty;
    sample.field = field_index(land.app, "transform2d.Velocity.y");
    sample.scale = 2.0F;
    sample.add = 1.0F;
    CHECK(land.app.world().insert(reader, sample));
    land.app.run_frames(1);
    CHECK(near(land.at(beauty, 0.0F), 10.0F));
    CHECK(near(land.at(beauty, 2.0F), 5.0F));
    CHECK(near(land.at(beauty, 4.0F), 0.0F));
    CHECK(near(land.at(beauty, 6.0F), 0.0F));
    CHECK(near(land.at(beauty, 8.0F), 3.0F));
    CHECK(near(land.at(beauty, 40.0F), 3.0F)); // off the board: the nearest cell
    CHECK(near(land.app.world().get<influence::Sample>(reader)->value, 5.0F));
    CHECK(near(land.app.world().get<transform2d::Velocity>(reader)->y, 11.0F));
    const auto& made = *land.app.world().get<influence::Layer>(map);
    CHECK(near(made.most, 10.0F));
    CHECK(near(made.least, 0.0F));
    CHECK(near(made.mean, (10.0F + 7.5F + 5.0F + 2.5F + 3.0F + 3.0F) / 10.0F));
}

TEST_CASE("influence: mixes add weighted maps, and the bounds hold") {
    Land land;
    land.layer(beauty);
    land.layer(noise);
    const auto value_map = land.layer(worth, 60U, 0.0F);
    land.source(beauty, 0.0F, 4.0F, 100.0F, 0.0F); // 4 everywhere
    land.source(noise, 9.0F, -10.0F, 2.0F);        // -10, -5 at cells 9, 8
    const auto mix_beauty = land.app.world().spawn();
    CHECK(land.app.world().insert(mix_beauty, influence::Mix{worth, beauty, 1.0F}));
    const auto mix_noise = land.app.world().spawn();
    CHECK(land.app.world().insert(mix_noise, influence::Mix{worth, noise, 0.5F}));
    land.app.run_frames(1);
    CHECK(near(land.at(worth, 0.0F), 4.0F));
    CHECK(near(land.at(worth, 8.0F), 1.5F));
    CHECK(near(land.at(worth, 9.0F), 0.0F)); // -1, kept at its low of 0
    CHECK(near(land.app.world().get<influence::Layer>(value_map)->least, 0.0F));
}

TEST_CASE("influence: a map is worked out again every so many ticks; Disabled gives nothing") {
    Land land;
    land.layer(beauty, 10U);
    const auto tree = land.source(beauty, 0.0F, 6.0F, 2.0F);
    land.app.run_frames(1);
    CHECK(near(land.at(beauty, 0.0F), 6.0F));
    land.app.world().get<transform2d::Position>(tree)->x = 5.0F;
    land.app.run_frames(5); // not yet
    CHECK(near(land.at(beauty, 0.0F), 6.0F));
    land.app.run_frames(5);
    CHECK(near(land.at(beauty, 0.0F), 0.0F));
    CHECK(near(land.at(beauty, 5.0F), 6.0F));
    CHECK(land.app.world().insert(tree, transform2d::Disabled{}));
    land.app.run_frames(10);
    CHECK(near(land.at(beauty, 5.0F), 0.0F));
}
