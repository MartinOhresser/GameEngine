#include "ge/platform/saved_game_file.hpp"

#include "../support/mini_test.hpp"

#include <cstddef>
#include <filesystem>
#include <optional>
#include <system_error>
#include <vector>

namespace {

namespace fs = std::filesystem;
using ge::platform::SavedGameFile;

std::vector<std::byte> bytes_of(unsigned char value) {
    return std::vector<std::byte>(1000U, static_cast<std::byte>(value));
}

/// A folder of its own, removed when the test ends.
class Folder {
public:
    Folder() : path_(fs::temp_directory_path() / "ge_saved_game_file") { clear(); }
    Folder(const Folder&) = delete;
    Folder& operator=(const Folder&) = delete;
    Folder(Folder&&) = delete;
    Folder& operator=(Folder&&) = delete;
    ~Folder() { clear(); }
    [[nodiscard]] fs::path operator/(const char* name) const { return path_ / name; }

private:
    void clear() const {
        std::error_code error;
        fs::remove_all(path_, error);
    }
    fs::path path_;
};

} // namespace

TEST_CASE("saved game file: the latest first, then the one before") {
    const Folder folder;
    const fs::path file = folder / "deep/world.sav";
    SavedGameFile store(file.generic_string());
    CHECK(store.read().empty());
    CHECK(!store.written().has_value());
    for (const unsigned char value : {'a', 'b', 'c'}) {
        store.write(bytes_of(value));
    }
    REQUIRE(store.read().size() == 2U);
    CHECK(store.read()[0] == bytes_of('c'));
    CHECK(store.read()[1] == bytes_of('b'));
    CHECK(store.written() == std::optional<bool>(true));
    CHECK(!store.written().has_value()); // said once
    CHECK(!fs::exists(folder / "deep/world.sav.new"));

    // Stopped between the two renames: the one before is still there.
    fs::remove(file);
    REQUIRE(store.read().size() == 1U);
    CHECK(store.read()[0] == bytes_of('b'));
}

TEST_CASE("saved game file: a place where nothing can be written") {
    const Folder folder;
    fs::create_directories(folder / "world.sav.new"); // a folder has the name it needs
    SavedGameFile store((folder / "world.sav").generic_string());
    store.write(bytes_of('a'));
    store.finish();
    CHECK(store.written() == std::optional<bool>(false));
    CHECK(store.read().empty());
}
