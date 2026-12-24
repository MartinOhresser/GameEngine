#include "ge/app/app.hpp"
#include "ge/app/grid.hpp"
#include "ge/app/lists.hpp"
#include "ge/app/render.hpp"
#include "ge/app/snapshot.hpp"
#include "ge/mod/collision3d/collision3d.gen.hpp"
#include "ge/mod/collision3d/query.hpp"
#include "ge/mod/rigid3d/rigid3d.gen.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/terrain3d/terrain3d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/transform3d/ground.hpp"
#include "ge/mod/transform3d/transform3d.gen.hpp"

#include "mini_test.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <memory>
#include <optional>
#include <utility>
#include <vector>

namespace {

namespace collision3d = ge::mod::collision3d;
namespace rigid3d = ge::mod::rigid3d;
namespace terrain3d = ge::mod::terrain3d;
namespace transform2d = ge::mod::transform2d;
namespace transform3d = ge::mod::transform3d;

ge::app::App game() {
    ge::app::App app;
    transform2d::install(app);
    transform3d::install(app);
    ge::mod::tag::install(app);
    terrain3d::install(app);
    collision3d::install(app);
    rigid3d::install(app);
    CHECK(app.module_problems().empty());
    CHECK(app.schedule().problems().empty());
    return app;
}

bool near(float a, float b, float within = 1e-3F) {
    return std::abs(a - b) < within;
}

terrain3d::Terrain flat(float size = 40.0F, float cell = 1.0F) {
    terrain3d::Terrain terrain;
    terrain.width = size;
    terrain.depth = size;
    terrain.cell = cell;
    return terrain;
}

ge::ecs::Entity add_terrain(ge::app::App& app, const terrain3d::Terrain& terrain,
                            transform3d::Position at = {}) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, at));
    CHECK(app.world().insert(entity, terrain));
    return entity;
}

ge::ecs::Entity add_shape(ge::app::App& app, const terrain3d::Shape& shape,
                          transform3d::Position at = {}) {
    const ge::ecs::Entity entity = app.world().spawn();
    CHECK(app.world().insert(entity, at));
    CHECK(app.world().insert(entity, shape));
    return entity;
}

float height(const ge::app::App& app, float x, float z) {
    return transform3d::ground_height(app.world(), x, z).value_or(-1000.0F);
}

} // namespace

TEST_CASE("terrain3d: a flat relief at the height of its entity, and none outside of it") {
    ge::app::App app = game();
    add_terrain(app, flat(), {10.0F, 2.0F, 0.0F});
    app.run_frames(1);
    CHECK(near(height(app, 10.0F, 0.0F), 2.0F));
    CHECK(near(height(app, 29.9F, 19.0F), 2.0F));
    CHECK(!transform3d::ground_height(app.world(), -11.0F, 0.0F).has_value());
    CHECK(near(transform3d::ground_normal(app.world(), 10.0F, 0.0F).y, 1.0F));
}

TEST_CASE("terrain3d: a game taken up again has its ground before its first tick runs") {
    ge::app::App whole = game();
    add_terrain(whole, flat());
    whole.run_frames(3);
    const ge::app::Snapshot copy = ge::app::take_snapshot(whole);
    CHECK(copy.ok());
    ge::app::App again = game();
    bool found = false;
    again.add_system(
        ge::app::Stage::FixedUpdate,
        [&found](ge::ecs::World& world) {
            found = transform3d::ground_height(world, 0.0F, 0.0F).has_value();
        },
        "first_to_ask", ge::app::Order::before({"terrain3d.raise_ground"}));
    CHECK(ge::app::restore_snapshot(again, copy.bytes).ok());
    again.run_frames(1);
    CHECK(found);
}

TEST_CASE("terrain3d: a ray meets the relief, and what stands on it before it") {
    ge::app::App app = game();
    const ge::ecs::Entity ground = add_terrain(app, flat(), {0.0F, 2.0F, 0.0F});
    app.run_frames(1);
    const ge::Vec3 eye{0.0F, 5.0F, 0.0F};
    const auto down = collision3d::raycast(app.world(), eye, {0.0F, -1.0F, 0.0F}, 10.0F)
                          .value_or(collision3d::RayHit{});
    CHECK(down.entity == ground);
    CHECK(near(down.distance, 3.0F));
    CHECK(near(down.normal.y, 1.0F));
    CHECK(!collision3d::raycast(app.world(), eye, {0.0F, -1.0F, 0.0F}, 2.0F).has_value());
    CHECK(!collision3d::raycast(app.world(), eye, {0.0F, 1.0F, 0.0F}, 10.0F).has_value());
    const ge::ecs::Entity ball = app.world().spawn();
    CHECK(app.world().insert(ball, transform3d::Position{0.0F, 3.0F, 0.0F}));
    collision3d::Sphere sphere;
    sphere.radius = 0.5F;
    CHECK(app.world().insert(ball, sphere));
    const auto first = collision3d::raycast(app.world(), eye, {0.0F, -1.0F, 0.0F}, 10.0F);
    CHECK(first.value_or(collision3d::RayHit{}).entity == ball);
}

TEST_CASE("terrain3d: the heights of a grid of the game, stretched over the relief") {
    ge::app::App app = game();
    ge::app::NumberGrids grids;
    // Rising to the right, and by its first row (the far side, -Z).
    grids.grids.push_back(
        {"island", 3U, 3U, {3.0F, 4.0F, 5.0F, 1.0F, 2.0F, 3.0F, 1.0F, 2.0F, 3.0F}});
    app.world().insert_resource(std::move(grids));
    terrain3d::Terrain terrain = flat();
    terrain.grid = 0U;
    terrain.height = 2.0F;
    add_terrain(app, terrain);
    app.run_frames(1);
    CHECK(near(height(app, 0.0F, 0.0F), 4.0F));
    CHECK(near(height(app, 20.0F, 0.0F), 6.0F));
    CHECK(near(height(app, 0.0F, -20.0F), 8.0F));
}

TEST_CASE("terrain3d: noise roughens the high ground and leaves the low one smooth") {
    ge::app::App app = game();
    terrain3d::Terrain terrain = flat();
    terrain.noise = 4.0F;
    terrain.noise_scale = 10.0F;
    terrain.detail = 0.5F;
    add_terrain(app, terrain);
    app.run_frames(1);
    const float rough = height(app, 3.0F, 7.0F);
    CHECK(std::abs(rough) > 0.01F);
    CHECK(std::abs(rough) < 4.5F);
    ge::app::App smooth = game();
    terrain.noise_from = 1.0F;
    terrain.noise_full = 5.0F;
    add_terrain(smooth, terrain);
    smooth.run_frames(1);
    CHECK(near(height(smooth, 3.0F, 7.0F), 0.0F));
}

TEST_CASE("terrain3d: Shapes add, raise, lower and level the ground, in their order") {
    ge::app::App app = game();
    add_terrain(app, flat());
    add_shape(app, {0U, 10.0F, 10.0F, 5.0F, 0.5F, false, 0}, {-10.0F, 0.0F, 0.0F});
    add_shape(app, {1U, 10.0F, 10.0F, -3.0F, 0.5F, false, 0}, {10.0F, 0.0F, 0.0F});
    add_shape(app, {2U, 10.0F, 10.0F, -3.0F, 0.5F, false, 0}, {10.0F, 0.0F, 10.0F});
    add_shape(app, {3U, 4.0F, 4.0F, 2.0F, 0.9F, true, 1}, {-10.0F, 0.0F, 0.0F});
    app.run_frames(1);
    CHECK(near(height(app, -10.0F, 0.0F), 2.0F)); // 5 high, then levelled to 2
    CHECK(near(height(app, 10.0F, 0.0F), 0.0F));  // already higher than -3
    CHECK(near(height(app, 10.0F, 10.0F), -3.0F));
    CHECK(near(height(app, 0.0F, -10.0F), 0.0F));
    const float edge = height(app, -13.0F, 0.0F);
    CHECK(edge > 0.5F);
    CHECK(edge < 5.0F);
}

TEST_CASE("terrain3d: a turned Shape turns with the yaw of its entity") {
    ge::app::App app = game();
    add_terrain(app, flat());
    const ge::ecs::Entity dike = add_shape(app, {1U, 20.0F, 4.0F, 3.0F, 0.9F, true, 0});
    app.run_frames(1);
    CHECK(near(height(app, 8.0F, 0.0F), 3.0F));
    CHECK(near(height(app, 0.0F, 8.0F), 0.0F));
    CHECK(app.world().insert(dike, transform3d::Rotation{90.0F, 0.0F, 0.0F}));
    app.run_frames(1);
    CHECK(near(height(app, 8.0F, 0.0F), 0.0F));
    CHECK(near(height(app, 0.0F, 8.0F), 3.0F));
}

TEST_CASE("terrain3d: a Shape may count its height from itself, and turns with what holds it") {
    ge::app::App app = game();
    add_terrain(app, flat(), {0.0F, 1.0F, 0.0F});
    terrain3d::Shape terrace;
    terrace.mode = 3U;
    terrace.length_x = 20.0F;
    terrace.length_z = 4.0F;
    terrace.height = -0.5F;
    terrace.flat = 0.9F;
    terrace.square = true;
    const ge::ecs::Entity placed = add_shape(app, terrace, {0.0F, 4.0F, 0.0F});
    app.run_frames(1);
    CHECK(near(height(app, 8.0F, 0.0F), 0.5F)); // from the Terrain, at 1
    app.world().get<terrain3d::Shape>(placed)->from_self = true;
    app.run_frames(1);
    CHECK(near(height(app, 8.0F, 0.0F), 3.5F));
    app.world().get<transform3d::Position>(placed)->y = 5.0F;
    app.run_frames(1);
    CHECK(near(height(app, 8.0F, 0.0F), 4.5F));

    // A part has no Rotation of its own: its Attach gives it an Orientation.
    const ge::ecs::Entity whole = app.world().spawn();
    CHECK(app.world().insert(whole, transform3d::Position{0.0F, 5.0F, 0.0F}));
    CHECK(app.world().insert(whole, transform3d::Rotation{90.0F, 0.0F, 0.0F}));
    CHECK(app.world().insert(placed, transform2d::Owner{whole.to_link()}));
    CHECK(app.world().insert(placed, transform3d::Attach{}));
    app.run_frames(2);
    CHECK(near(height(app, 8.0F, 0.0F), 1.0F));
    CHECK(near(height(app, 0.0F, 8.0F), 4.5F));
}

TEST_CASE("terrain3d: the ground changes when a Shape comes, sleeps or goes") {
    ge::app::App app = game();
    add_terrain(app, flat());
    app.run_frames(1);
    const std::uint64_t version = app.world().resource<transform3d::Ground>()->version;
    app.run_frames(3);
    CHECK(app.world().resource<transform3d::Ground>()->version == version);
    const ge::ecs::Entity mound = add_shape(app, {0U, 10.0F, 10.0F, 5.0F, 0.5F, false, 0});
    app.run_frames(1);
    CHECK(near(height(app, 0.0F, 0.0F), 5.0F));
    CHECK(app.world().insert(mound, transform2d::Disabled{}));
    app.run_frames(1);
    CHECK(near(height(app, 0.0F, 0.0F), 0.0F));
    CHECK(app.world().resource<transform3d::Ground>()->version > version);
}

TEST_CASE("terrain3d: OnGround keeps an entity on the ground and leans it with the slope") {
    ge::app::App app = game();
    add_terrain(app, flat());
    add_shape(app, {0U, 36.0F, 36.0F, 12.0F, 0.0F, false, 0});
    const ge::ecs::Entity straight = app.world().spawn();
    CHECK(app.world().insert(straight, transform3d::Position{8.0F, -5.0F, 0.0F}));
    CHECK(app.world().insert(straight, terrain3d::OnGround{-0.2F, 0.0F}));
    const ge::ecs::Entity leaning = app.world().spawn();
    CHECK(app.world().insert(leaning, transform3d::Position{8.0F, 0.0F, 0.0F}));
    CHECK(app.world().insert(leaning, transform3d::Rotation{40.0F, 0.0F, 0.0F}));
    CHECK(app.world().insert(leaning, terrain3d::OnGround{0.0F, 1.0F}));
    const ge::ecs::Entity outside = app.world().spawn();
    CHECK(app.world().insert(outside, transform3d::Position{80.0F, 3.0F, 0.0F}));
    CHECK(app.world().insert(outside, terrain3d::OnGround{0.0F, 0.0F}));
    app.run_frames(2);
    CHECK(
        near(app.world().get<transform3d::Position>(straight)->y, height(app, 8.0F, 0.0F) - 0.2F));
    CHECK(!app.world().has<transform3d::Orientation>(straight));
    CHECK(near(app.world().get<transform3d::Position>(outside)->y, 3.0F));
    const auto* turned = app.world().get<transform3d::Orientation>(leaning);
    CHECK(turned != nullptr);
    const ge::Vec3 up = ge::rotate(ge::Quat{turned->x, turned->y, turned->z, turned->w},
                                   ge::Vec3{0.0F, 1.0F, 0.0F});
    const ge::Vec3 normal = transform3d::ground_normal(app.world(), 8.0F, 0.0F);
    CHECK(near(up.x, normal.x));
    CHECK(near(up.y, normal.y));
}

TEST_CASE("terrain3d: a part goes where its owner takes it, and lies on the ground there") {
    ge::app::App app = game();
    add_terrain(app, flat());
    add_shape(app, {0U, 36.0F, 36.0F, 12.0F, 0.0F, false, 0});
    const ge::ecs::Entity trunk = app.world().spawn();
    CHECK(app.world().insert(trunk, transform3d::Position{12.0F, 0.0F, 0.0F}));
    const ge::ecs::Entity log = app.world().spawn();
    CHECK(app.world().insert(log, transform3d::Position{}));
    CHECK(app.world().insert(log, transform2d::Owner{trunk.to_link()}));
    transform3d::Attach held;
    held.x = -4.0F;
    CHECK(app.world().insert(log, held));
    CHECK(app.world().insert(log, terrain3d::OnGround{0.2F, 0.0F}));
    app.run_frames(2);
    const auto* at = app.world().get<transform3d::Position>(log);
    CHECK(near(at->x, 8.0F));
    CHECK(near(at->y, height(app, 8.0F, 0.0F) + 0.2F));
}

TEST_CASE("terrain3d: a body falls on a Solid relief, stands on it and slides down its slope") {
    ge::app::App app = game();
    const ge::ecs::Entity ground = add_terrain(app, flat());
    CHECK(app.world().insert(ground, collision3d::Solid{0.0F, 0.0F}));
    add_shape(app, {0U, 36.0F, 36.0F, 12.0F, 0.0F, false, 0});
    const ge::ecs::Entity body = app.world().spawn();
    CHECK(app.world().insert(body, transform3d::Position{5.0F, 15.0F, 0.0F}));
    CHECK(app.world().insert(body, transform3d::Velocity{}));
    CHECK(app.world().insert(body, collision3d::Capsule{0.4F, 1.8F}));
    CHECK(app.world().insert(body, collision3d::Contacts{}));
    CHECK(app.world().insert(body, rigid3d::Body{}));
    app.run_frames(90);
    const auto* position = app.world().get<transform3d::Position>(body);
    CHECK(app.world().get<collision3d::Contacts>(body)->grounded);
    CHECK(app.world().get<collision3d::Contacts>(body)->landed >= 1U);
    CHECK(position->x > 5.5F);
    const float feet = position->y - 0.9F;
    CHECK(feet > height(app, position->x, position->z) - 0.02F);
    CHECK(feet < height(app, position->x, position->z) + 0.3F);
}

TEST_CASE("terrain3d: OnPlane with ground stands on the relief") {
    ge::app::App app = game();
    add_terrain(app, flat());
    add_shape(app, {0U, 20.0F, 20.0F, 6.0F, 0.5F, false, 0});
    const ge::ecs::Entity piece = app.world().spawn();
    CHECK(app.world().insert(piece, transform2d::Position{100.0F, 0.0F}));
    transform3d::OnPlane plane;
    plane.scale = 0.01F;
    plane.height = 0.5F;
    plane.ground = true;
    CHECK(app.world().insert(piece, plane));
    app.run_frames(1);
    CHECK(near(app.world().get<transform3d::Position>(piece)->y, 6.5F));
    CHECK(app.world().insert(piece, transform2d::Position{9000.0F, 0.0F}));
    app.run_frames(1);
    CHECK(near(app.world().get<transform3d::Position>(piece)->y, 0.5F));
}

namespace {

/// What was drawn in the last frame.
struct Picture {
    std::shared_ptr<ge::app::RecordingRenderer> recorder =
        std::make_shared<ge::app::RecordingRenderer>();

    [[nodiscard]] ge::app::RecordingRenderer& renderer() const { return *recorder; }

    /// All the vertices of the piece numbered `index` of the drawing.
    [[nodiscard]] const ge::app::ModelData& piece(std::size_t index) const {
        return *renderer().models().at(renderer().model_draws().at(index).model);
    }
};

} // namespace

TEST_CASE("terrain3d: drawn in pieces after the game's own models, facets of one colour") {
    ge::app::App app = game();
    const Picture picture;
    app.world().insert_resource(ge::app::RenderBackend{picture.recorder});
    app.world().insert_resource(ge::app::ListNames{{{"model", {"tree", "house"}}}});
    terrain3d::Terrain terrain = flat();
    terrain.tile = 20U;
    add_terrain(app, terrain, {0.0F, 1.0F, 0.0F});
    app.run_frames(1);
    CHECK(picture.renderer().model_draws().size() == 4U);
    CHECK(picture.renderer().model_draws().front().model == 2);
    const ge::app::ModelData& piece = picture.piece(0U);
    CHECK(piece.vertices.size() == std::size_t{20} * 20U * 6U);
    CHECK(piece.parts.size() == 1U);
    CHECK(piece.vertices[0].color == piece.vertices[2].color);
    CHECK(near(piece.vertices[0].normal.y, 1.0F));
    const ge::Vec3 corner = picture.renderer().model_draws().front().transform.point({});
    CHECK(near(corner.x, -20.0F));
    CHECK(near(corner.y, 1.0F));
}

TEST_CASE("terrain3d: Layers colour the facets by height and slope, one material each") {
    ge::app::App app = game();
    const Picture picture;
    app.world().insert_resource(ge::app::RenderBackend{picture.recorder});
    terrain3d::Terrain terrain = flat();
    terrain.tile = 64U;
    add_terrain(app, terrain);
    add_shape(app, {1U, 20.0F, 20.0F, 10.0F, 0.6F, true, 0});
    const auto add_layer = [&app](const terrain3d::Layer& layer) {
        CHECK(app.world().insert(app.world().spawn(), layer));
    };
    terrain3d::Layer rock;
    rock.order = 5;
    rock.slope_from = 40.0F;
    rock.red = 128U;
    rock.roughness = 0.5F;
    add_layer(rock);
    terrain3d::Layer low;
    low.order = 1;
    low.to = 5.0F;
    low.ragged = 0.5F;
    low.share = 0.5F;
    low.red = 255U;
    low.red2 = 10U;
    add_layer(low);
    app.run_frames(1);
    const ge::app::ModelData& piece = picture.piece(0U);
    CHECK(piece.parts.size() == 3U); // the low one, the rock, and the top that no Layer takes
    CHECK(near(piece.materials[1].roughness, 0.5F));
    CHECK(near(piece.materials[1].metallic, 0.0F));
    // Both colours of the low one are there.
    const auto red = [&piece](std::size_t i) { return piece.vertices[i].color[0]; };
    std::uint8_t least = 255U;
    std::uint8_t most = 0U;
    for (std::size_t i = 0; i < piece.parts[0].count; i += 1U) {
        least = std::min(least, red(i));
        most = std::max(most, red(i));
    }
    CHECK(least < 20U);
    CHECK(most > 200U);
}

TEST_CASE("terrain3d: a smooth Layer has no edge between its facets") {
    ge::app::App app = game();
    const Picture picture;
    app.world().insert_resource(ge::app::RenderBackend{picture.recorder});
    terrain3d::Terrain terrain = flat();
    terrain.tile = 64U;
    terrain.noise = 2.0F;
    terrain.noise_scale = 8.0F;
    add_terrain(app, terrain);
    terrain3d::Layer sand;
    sand.vary = 0.4F;
    sand.smooth = 1.0F;
    CHECK(app.world().insert(app.world().spawn(), sand));
    app.run_frames(1);
    const ge::app::ModelData& piece = picture.piece(0U);
    // Two facets that share a corner have the same normal and the same colour there.
    const auto same_corner = [](const ge::app::ModelVertex& a, const ge::app::ModelVertex& b) {
        return !(a.position == b.position) ||
               (near(a.normal.x, b.normal.x) && near(a.normal.z, b.normal.z) && a.color == b.color);
    };
    CHECK(std::ranges::all_of(piece.vertices, [&](const ge::app::ModelVertex& vertex) {
        return same_corner(piece.vertices[200], vertex) &&
               same_corner(piece.vertices[3001], vertex);
    }));
    CHECK(!(piece.vertices[200].color == piece.vertices[3001].color));
    CHECK(piece.vertices[200].normal.y > 0.5F);
}

TEST_CASE("terrain3d: only the pieces that a change touches are made again") {
    ge::app::App app = game();
    const Picture picture;
    app.world().insert_resource(ge::app::RenderBackend{picture.recorder});
    terrain3d::Terrain terrain = flat();
    terrain.tile = 20U;
    const ge::ecs::Entity ground = add_terrain(app, terrain);
    app.run_frames(1);
    const auto before = picture.renderer().models();
    add_shape(app, {0U, 6.0F, 6.0F, 2.0F, 0.5F, false, 0}, {-10.0F, 0.0F, -10.0F});
    app.run_frames(1);
    const auto& after = picture.renderer().models();
    CHECK(after.at(0) != before.at(0));
    CHECK(after.at(1) == before.at(1));
    CHECK(after.at(3) == before.at(3));
    // Coarser, there is one piece; the others' numbers serve again.
    terrain.tile = 64U;
    CHECK(app.world().insert(ground, terrain));
    picture.renderer().clear();
    app.run_frames(1);
    CHECK(picture.renderer().model_draws().size() == 1U);
    CHECK(app.world().despawn(ground));
    picture.renderer().clear();
    app.run_frames(1);
    CHECK(picture.renderer().model_draws().empty());
    add_terrain(app, flat(20.0F));
    app.run_frames(1);
    CHECK(picture.renderer().model_draws().front().model < 4);
}

TEST_CASE("terrain3d: a Hidden relief is ground but is not drawn") {
    ge::app::App app = game();
    const Picture picture;
    app.world().insert_resource(ge::app::RenderBackend{picture.recorder});
    const ge::ecs::Entity ground = add_terrain(app, flat());
    CHECK(app.world().insert(ground, transform2d::Hidden{}));
    app.run_frames(1);
    CHECK(picture.renderer().model_draws().empty());
    CHECK(near(height(app, 0.0F, 0.0F), 0.0F));
}
