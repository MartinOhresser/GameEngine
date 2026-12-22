#include "mini_test.hpp"

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace {

/// Tests that take longer than this say so: they are what makes a run slow.
constexpr double k_slow_seconds = 1.0;

struct Options {
    const char* filter = nullptr;
    const char* skip = nullptr;
    bool list_only = false;
    int shard = 0;
    int shards = 1;
};

bool parse(int argc, char** argv, Options& options) {
    for (int i = 1; i < argc; ++i) {
        const bool has_value = i + 1 < argc;
        if (std::strcmp(argv[i], "--list") == 0) {
            options.list_only = true;
        } else if (std::strcmp(argv[i], "--filter") == 0 && has_value) {
            i += 1;
            options.filter = argv[i];
        } else if (std::strcmp(argv[i], "--skip") == 0 && has_value) {
            i += 1;
            options.skip = argv[i];
        } else if (std::strcmp(argv[i], "--shard") == 0 && has_value) {
            i += 1;
            char* end = nullptr;
            options.shard = static_cast<int>(std::strtol(argv[i], &end, 10));
            options.shards = *end == '/' ? static_cast<int>(std::strtol(end + 1, nullptr, 10)) : 0;
        }
    }
    return options.shards > 0 && options.shard >= 0 && options.shard < options.shards;
}

bool selected(const mini_test::Case& test, const Options& options) {
    return (options.filter == nullptr || std::strstr(test.name, options.filter) != nullptr) &&
           (options.skip == nullptr || std::strstr(test.name, options.skip) == nullptr);
}

/// Runs one test, prints its result, and tells whether it passed.
bool run_test(const mini_test::Case& test) {
    const int before = mini_test::failure_count();
    const auto start = std::chrono::steady_clock::now();
    test.function();
    const std::chrono::duration<double> spent = std::chrono::steady_clock::now() - start;
    const bool ok = mini_test::failure_count() == before;
    std::printf("[%s] %s", ok ? " ok " : "FAIL", test.name);
    if (spent.count() >= k_slow_seconds) {
        std::printf(" (%.1f s)", spent.count());
    }
    std::printf("\n");
    return ok;
}

} // namespace

// Usage: ge_tests [--list] [--filter substring] [--skip substring] [--shard index/count]
// A shard runs one test in `count`, starting at `index` (from 0): CTest runs them side by side.
int main(int argc, char** argv) {
    Options options;
    if (!parse(argc, argv, options)) {
        std::fprintf(stderr, "--shard takes index/count, with index from 0 to count - 1\n");
        return 1;
    }

    int run = 0;
    int failed = 0;
    int index = 0;
    for (const auto& test : mini_test::registry()) {
        if (!selected(test, options)) {
            continue;
        }
        const bool mine = index % options.shards == options.shard;
        index += 1;
        if (!mine) {
            continue;
        }
        if (options.list_only) {
            std::printf("%s\n", test.name);
            continue;
        }
        run += 1;
        if (!run_test(test)) {
            failed += 1;
        }
    }

    if (options.list_only) {
        return 0;
    }
    std::printf("%d tests, %d failed\n", run, failed);
    // An empty selection is an error: it usually means a wrong filter.
    return (failed == 0 && run > 0) ? 0 : 1;
}
