// Copies of the worlds of real games, damaged on purpose: a reader of the modules' own resources
// (the cells of a terrain, of a body cut into pieces) must refuse them or live with them.
#include "ge/app/input.hpp"
#include "ge/app/snapshot.hpp"
#include "ge/core/hash.hpp"
#include "ge/core/random.hpp"
#include "ge/game/runtime.hpp"

#include "../support/mini_test.hpp"
#include "registry.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <fstream>
#include <memory>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

namespace {

constexpr std::size_t header_size = 28U;
constexpr std::size_t checksum_at = 20U;

std::optional<std::string> read_file(const std::string& path) {
    const std::ifstream file(path, std::ios::binary);
    if (!file) {
        return std::nullopt;
    }
    std::ostringstream text;
    text << file.rdbuf();
    return text.str();
}

void sign(std::vector<std::byte>& bytes) {
    ge::Hasher hasher;
    hasher.add_bytes(std::span<const std::byte>(bytes).subspan(header_size));
    const std::uint64_t sum = hasher.value();
    for (std::size_t i = 0; i < 8U; i += 1U) {
        bytes[checksum_at + i] = static_cast<std::byte>((sum >> (8U * i)) & 0xFFU);
    }
}

/// The game in the middle of one of its scenarios.
std::unique_ptr<ge::app::App> in_the_middle(const ge::game::Game& game,
                                            const ge::game::ScenarioData* scenario) {
    auto app = std::make_unique<ge::app::App>();
    ge::game::Game started = game;
    if (scenario != nullptr && !scenario->scene.empty()) {
        started.manifest.start_scene = scenario->scene;
    }
    CHECK(ge::game::setup_game(*app, started, ge::runner::linked_modules()).ok());
    if (scenario != nullptr) {
        for (const auto& input : scenario->inputs) {
            app->world().resource<ge::app::ScriptedInput>()->add(input.tick, input.action,
                                                                 input.value);
        }
        app->run_frames(
            static_cast<std::uint32_t>(std::min<std::uint64_t>(scenario->ticks / 2U, 600U)));
    }
    return app;
}

void damage(const std::string& name) {
    const std::string manifest = std::string(GE_SOURCE_DIR) + "/games/" + name + "/game.json";
    const ge::game::LoadedGame loaded = ge::game::load_game(
        manifest, read_file, ge::game::catalog_of(ge::runner::linked_modules()));
    REQUIRE(loaded.ok());
    REQUIRE(!loaded.game.scenarios.empty());
    const auto app = in_the_middle(loaded.game, &loaded.game.scenarios.front());
    const ge::app::Snapshot copy = ge::app::take_snapshot(*app);
    CHECK(copy.ok());

    ge::Random random{11};
    const auto next = in_the_middle(loaded.game, nullptr);
    const auto size = static_cast<std::uint32_t>(copy.bytes.size() - header_size);
    for (int time = 0; time < 200; time += 1) {
        std::vector<std::byte> bytes = copy.bytes;
        for (std::uint32_t n = 1U + random.below(3U); n > 0U; n -= 1U) {
            bytes[header_size + random.below(size)] = static_cast<std::byte>(random.below(256U));
        }
        sign(bytes);
        static_cast<void>(ge::app::restore_snapshot(*next, bytes));
    }
    CHECK(ge::app::restore_snapshot(*next, copy.bytes).ok());
    CHECK(ge::app::take_snapshot(*next).bytes == copy.bytes);
}

} // namespace

TEST_CASE("snapshot: the generated code of every module lets a copy find its components") {
    for (const ge::game::ModuleEntry& entry : ge::runner::linked_modules()) {
        const ge::app::ModuleInfo& module = entry.info();
        for (const ge::app::ComponentInfo& component : module.components) {
            const bool complete = component.entities != nullptr && component.insert != nullptr &&
                                  (component.fields.empty() || component.read != nullptr);
            // Code written by an older generator: run `gectl generate`.
            const std::string too_old =
                complete ? std::string{}
                         : std::string(module.name) + "." + std::string(component.name);
            CHECK(too_old.empty());
        }
    }
}

TEST_CASE("snapshot: damaged copies of real games are refused or read, never worse") {
    damage("prisme");      // the cells of a terrain
    damage("profondeurs"); // a terrain dug, wells
    damage("roulis");      // a checkpoint
}
