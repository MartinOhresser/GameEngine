#include "ge/platform/saved_game_file.hpp"

#include "ge/core/path.hpp"

#include <filesystem>
#include <fstream>
#include <ios>
#include <span>
#include <system_error>
#include <utility>

namespace ge::platform {

namespace {

namespace fs = std::filesystem;

/// More than any game keeps: a file that is not one is not read into memory.
constexpr std::uintmax_t largest_file = 1ULL << 30U;

std::optional<std::vector<std::byte>> read_file(const std::string& path) {
    const fs::path file = core::path_from_utf8(path);
    std::error_code error;
    const std::uintmax_t size = fs::file_size(file, error);
    if (error || size > largest_file) {
        return std::nullopt;
    }
    std::vector<char> text(static_cast<std::size_t>(size));
    std::ifstream stream(file, std::ios::binary);
    stream.read(text.data(), static_cast<std::streamsize>(text.size()));
    if (!stream) {
        return std::nullopt;
    }
    const auto bytes = std::as_bytes(std::span<const char>(text));
    return std::vector<std::byte>(bytes.begin(), bytes.end());
}

bool write_file(const std::string& path, const std::vector<std::byte>& bytes) {
    const fs::path file = core::path_from_utf8(path);
    const fs::path fresh = core::path_from_utf8(path + ".new");
    const fs::path previous = core::path_from_utf8(path + ".previous");
    std::error_code error;
    if (file.has_parent_path()) {
        fs::create_directories(file.parent_path(), error);
    }
    {
        std::ofstream stream(fresh, std::ios::binary | std::ios::trunc);
        std::vector<char> text(bytes.size());
        for (std::size_t i = 0; i < bytes.size(); i += 1U) {
            text[i] = static_cast<char>(bytes[i]);
        }
        stream.write(text.data(), static_cast<std::streamsize>(text.size()));
        stream.flush();
        if (!stream) {
            stream.close();
            fs::remove(fresh, error);
            return false;
        }
    }
    if (fs::exists(file, error)) {
        fs::rename(file, previous, error);
        if (error) {
            return false;
        }
    }
    fs::rename(fresh, file, error);
    return !error;
}

} // namespace

std::vector<std::vector<std::byte>> SavedGameFile::read() {
    finish();
    std::vector<std::vector<std::byte>> kept;
    for (const std::string& path : {path_, path_ + ".previous"}) {
        if (std::optional<std::vector<std::byte>> bytes = read_file(path); bytes.has_value()) {
            kept.push_back(std::move(*bytes));
        }
    }
    return kept;
}

void SavedGameFile::write(std::vector<std::byte> bytes) {
    finish();
    done_ = false;
    auto work = [this, kept = std::move(bytes)]() {
        good_ = write_file(path_, kept);
        done_ = true;
    };
#ifdef __EMSCRIPTEN__
    work();
#else
    writer_ = std::thread(std::move(work));
#endif
}

std::optional<bool> SavedGameFile::written() {
    if (!done_.exchange(false)) {
        return std::nullopt;
    }
    finish();
    return good_;
}

void SavedGameFile::finish() {
    if (writer_.joinable()) {
        writer_.join();
    }
}

} // namespace ge::platform
