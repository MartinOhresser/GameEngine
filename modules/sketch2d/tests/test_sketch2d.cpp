#include "ge/app/app.hpp"
#include "ge/app/render.hpp"
#include "ge/mod/collision2d/collision2d.gen.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/sketch2d/sketch2d.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include "mini_test.hpp"

#include <cmath>
#include <cstdint>
#include <memory>
#include <vector>

namespace {

namespace collision2d = ge::mod::collision2d;
namespace reserve = ge::mod::reserve;
namespace sketch2d = ge::mod::sketch2d;
namespace sprite2d = ge::mod::sprite2d;
namespace transform2d = ge::mod::transform2d;

constexpr std::uint32_t carbon = 0U;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    collision2d::install(app);
    ge::mod::tag::install(app);
    reserve::install(app);
    sprite2d::install(app);
    sketch2d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    return app;
}

/// A sketch at (x, y), not working yet, and a pool of three shapes.
ge::ecs::Entity sketch(ge::app::App& app, float x, float y, float per_unit = 0.0F) {
    sketch2d::Sketch made;
    made.start_radius = 20.0F;
    made.grow = 60.0F;
    made.max_radius = 50.0F;
    made.kind = carbon;
    made.per_unit = per_unit;
    made.end_x = x;
    made.end_y = y;
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, transform2d::Position{x, y}));
    CHECK(app.world().insert(entity, made));
    CHECK(app.world().insert(entity, transform2d::Disabled{}));
    for (int index = 0; index < 3; index += 1) {
        const ge::ecs::Entity shape = app.world().spawn();
        CHECK(app.world().insert(shape, transform2d::Position{}));
        CHECK(app.world().insert(shape, collision2d::Shape{}));
        CHECK(app.world().insert(shape, sketch2d::Placed{}));
    }
    return entity;
}

/// Holds the sketch for `ticks` ticks, then lets it go.
void hold(ge::app::App& app, ge::ecs::Entity entity, std::uint32_t ticks) {
    CHECK(app.world().remove<transform2d::Disabled>(entity));
    app.run_frames(ticks);
    CHECK(app.world().insert(entity, transform2d::Disabled{}));
    app.run_frames(1);
}

struct On {
    const collision2d::Shape* shape;
    const sketch2d::Placed* placed;
};

std::vector<On> placed(ge::app::App& app) {
    std::vector<On> on;
    app.world().each<const collision2d::Shape, const sketch2d::Placed>(
        [&on](ge::ecs::Entity, const collision2d::Shape& shape, const sketch2d::Placed& place) {
            if (shape.on) {
                on.push_back(On{&shape, &place});
            }
        });
    return on;
}

/// A second disc costs the 50 left; a third is refused.
void pay_then_refuse(ge::app::App& app, ge::ecs::Entity hand) {
    hold(app, hand, 31); // 50 more: the 50 left pay for it
    hold(app, hand, 1);  // 20 more: refused
    CHECK(placed(app).size() == 2U);
    CHECK(app.world().get<sketch2d::Sketch>(hand)->refused == 1U);
    CHECK(app.world().get<sketch2d::Sketch>(hand)->placed == 2U);
}

/// Runs ticks frames; the width of the sprite the last one draws, and how many glints.
float drawn_width(ge::app::App& app, ge::app::RecordingRenderer& renderer, std::uint32_t ticks,
                  std::size_t& glints) {
    app.run_frames(ticks - 1U);
    renderer.clear(); // what the last frame draws
    app.run_frames(1U);
    float width = 0.0F;
    glints = 0U;
    for (const ge::app::DrawCommand& command : renderer.commands()) {
        if (command.what == "sprite") {
            width = command.width;
        } else if (command.what == "glow") {
            glints += 1U;
        }
    }
    return width;
}

/// The Look of a disc of radius 40: not drawn while off, small with its glints once on, its own
/// size a second later.
void spring_up(ge::app::App& app, ge::app::RecordingRenderer& renderer, ge::ecs::Entity bubble) {
    std::size_t glints = 0U;
    CHECK(drawn_width(app, renderer, 2U, glints) == 0.0F); // off: not drawn
    app.world().get<collision2d::Shape>(bubble)->on = true;
    const float first = drawn_width(app, renderer, 2U, glints);
    CHECK(first < 40.0F); // small at first
    CHECK(glints == 6U);
    // A second after: about its size, no glints left.
    const float later = drawn_width(app, renderer, 60U, glints);
    CHECK(glints == 0U);
    CHECK(std::abs(later - 80.0F) < 80.0F * 0.08F);
    CHECK(app.world().get<sketch2d::Look>(bubble)->age > 0.9F);
}

} // namespace

TEST_CASE("sketch2d: a disc grows while the sketch works and is placed when it stops, paid") {
    ge::app::App app = game();
    const ge::ecs::Entity stock = app.world().spawn();
    CHECK(app.world().insert(stock, reserve::Reserve{carbon, 100.0F, 100.0F}));
    const ge::ecs::Entity hand = sketch(app, 0.0F, 0.0F, 1.0F);
    hold(app, hand, 31); // from 20, a unit a tick for 30 ticks
    REQUIRE(placed(app).size() == 1U);
    CHECK(std::abs(placed(app)[0].shape->radius - 50.0F) < 0.01F);
    CHECK(placed(app)[0].shape->round);
    CHECK(std::abs(app.world().get<reserve::Reserve>(stock)->amount - 50.0F) < 0.05F);
    CHECK(app.world().get<sketch2d::Sketch>(hand)->radius == 0.0F);
    pay_then_refuse(app, hand);
}

TEST_CASE("sketch2d: a fourth shape takes the place of the first; a drag places a segment") {
    ge::app::App app = game();
    const ge::ecs::Entity hand = sketch(app, 0.0F, 0.0F);
    hold(app, hand, 1);
    hold(app, hand, 1);
    hold(app, hand, 1);
    CHECK(placed(app).size() == 3U);
    app.world().get<sketch2d::Sketch>(hand)->end_x = 100.0F; // dragged 100 units away
    hold(app, hand, 1);
    CHECK(placed(app).size() == 3U);
    std::uint32_t segments = 0U;
    std::uint32_t lowest = 1000U;
    for (const On& on : placed(app)) {
        segments += on.shape->round ? 0U : 1U;
        lowest = std::min(lowest, on.placed->order);
    }
    CHECK(segments == 1U);
    CHECK(lowest == 2U); // the first one (order 1) gave way
}

TEST_CASE("sketch2d: a Look springs up when its shape goes on, lets glints fly, then breathes") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game();
    app.world().insert_resource(ge::app::RenderBackend{renderer});
    const ge::ecs::Entity bubble = app.world().spawn();
    CHECK(app.world().insert(bubble, transform2d::Position{100.0F, 100.0F}));
    collision2d::Shape shape;
    shape.radius = 40.0F;
    CHECK(app.world().insert(bubble, shape));
    sketch2d::Look look;
    look.atlas = 0U;
    look.appear = 0.5F;
    look.wobble = 0.05F;
    look.sparks = 6U;
    CHECK(app.world().insert(bubble, look));
    spring_up(app, *renderer, bubble);
}

TEST_CASE("sketch2d: what a working sketch would place is shown, a disc or a segment") {
    auto renderer = std::make_shared<ge::app::RecordingRenderer>();
    ge::app::App app = game();
    app.world().insert_resource(ge::app::RenderBackend{renderer});
    const ge::ecs::Entity hand = sketch(app, 0.0F, 0.0F);
    app.world().get<sketch2d::Sketch>(hand)->atlas = 0U;
    CHECK(app.world().remove<transform2d::Disabled>(hand));
    app.run_frames(2);
    CHECK(renderer->commands().back().width ==
          app.world().get<sketch2d::Sketch>(hand)->radius * 2.0F);
    app.world().get<sketch2d::Sketch>(hand)->end_x = 100.0F;
    renderer->clear();
    app.run_frames(1);
    CHECK(renderer->commands().back().width > 100.0F); // the segment and its thickness
}
