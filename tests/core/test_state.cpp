#include "ge/core/state.hpp"

#include "../support/mini_test.hpp"

#include <array>
#include <cstdint>
#include <limits>
#include <string>
#include <vector>

using ge::StateReader;
using ge::StateWriter;

namespace {

const std::array<std::int64_t, 7> signed_numbers = {0,
                                                    -1,
                                                    1,
                                                    63,
                                                    -65,
                                                    std::numeric_limits<std::int64_t>::min(),
                                                    std::numeric_limits<std::int64_t>::max()};
const std::array<std::uint64_t, 5> numbers = {0U, 127U, 128U, 1ULL << 40U,
                                              std::numeric_limits<std::uint64_t>::max()};

} // namespace

TEST_CASE("state: what is written is read back") {
    StateWriter writer;
    for (const std::uint64_t value : numbers) {
        writer.number(value);
    }
    for (const std::int64_t value : signed_numbers) {
        writer.signed_number(value);
    }
    writer.boolean(true);
    writer.real(-0.1F);
    writer.real(1.0e300);
    writer.text("salut");
    writer.text("");
    writer.text("salut");
    CHECK(writer.texts().size() == 2);

    StateReader reader(writer.bytes(), writer.texts(), nullptr);
    for (const std::uint64_t value : numbers) {
        CHECK(reader.number() == value);
    }
    for (const std::int64_t value : signed_numbers) {
        CHECK(reader.signed_number() == value);
    }
    CHECK(reader.boolean());
    CHECK(reader.real() == -0.1F);
    CHECK(reader.real_double() == 1.0e300);
    CHECK(reader.text() == "salut");
    CHECK(reader.text().empty());
    CHECK(reader.text() == "salut");
    CHECK(reader.ok());
    CHECK(reader.done());
    CHECK(reader.byte() == 0U); // past the end
    CHECK(!reader.ok());
}

TEST_CASE("state: runs and reals take little room and are bounded") {
    const std::vector<std::uint8_t> cells = {1, 1, 1, 1, 0, 0, 2};
    const std::vector<float> flat(1000, 0.5F);
    const std::vector<float> steep = {1.0F, 2.0F};
    StateWriter writer;
    writer.runs(std::span<const std::uint8_t>(cells));
    writer.reals(flat);
    writer.reals(steep);
    CHECK(writer.bytes().size() < 40U);

    StateReader reader(writer.bytes());
    CHECK(reader.runs<std::uint8_t>(StateReader::many) == cells);
    CHECK(reader.reals(1000U) == flat);
    CHECK(reader.reals(1000U) == steep);
    CHECK(reader.done());

    StateReader few(writer.bytes());
    CHECK(few.runs<std::uint8_t>(6U).empty()); // one too many
    CHECK(!few.ok());
    StateReader low(writer.bytes());
    CHECK(low.runs<std::uint8_t>(StateReader::many, 1U).empty()); // a value too high
    CHECK(!low.ok());
}

TEST_CASE("state: a count that cannot hold in what is left is refused") {
    StateWriter writer;
    writer.number(1ULL << 60U);
    writer.number(0U);
    StateReader reader(writer.bytes());
    CHECK(reader.count() == 0U);
    CHECK(!reader.ok());
    StateReader block(writer.bytes());
    CHECK(!block.block().ok());
    CHECK(!block.ok());
    StateReader narrow(writer.bytes());
    CHECK(narrow.number_as<std::uint32_t>() == 0U);
    CHECK(!narrow.ok());
}

TEST_CASE("state: the items of a list are found again by their name") {
    const std::vector<std::string> before = {"wood", "stone", "rope"};
    const std::vector<std::string> after = {"gold", "rope", "wood"};
    StateWriter writer([&before](std::string_view, std::size_t index) {
        return index < before.size() ? std::string_view(before[index]) : std::string_view{};
    });
    constexpr std::uint32_t none = 4294967295U;
    writer.ref("resource", 2U);
    writer.ref("resource", 1U);
    writer.ref("resource", none);
    writer.ref_set("resource", 0b111U | (1ULL << 40U));

    const StateReader::PlaceOf place_of =
        [&after](std::string_view, std::string_view name) -> std::optional<std::uint32_t> {
        for (std::uint32_t i = 0; i < after.size(); i += 1U) {
            if (after[i] == name) {
                return i;
            }
        }
        return std::nullopt;
    };
    StateReader reader(writer.bytes(), writer.texts(), &place_of);
    CHECK(reader.ref("resource") == 1U);
    CHECK(!reader.ref("resource").has_value()); // the stone is gone
    CHECK(reader.ok());
    CHECK(reader.ref("resource") == none);
    CHECK(reader.ref_set("resource") == (0b110U | (1ULL << 40U)));
    CHECK(reader.done());
}

TEST_CASE("state: a block is gone past whole, read or not") {
    StateWriter writer;
    writer.block([](StateWriter& out) {
        out.number(1U);
        out.number(2U);
    });
    writer.number(3U);
    StateReader reader(writer.bytes());
    StateReader inner = reader.block();
    CHECK(inner.number() == 1U);
    CHECK(!inner.done());
    CHECK(reader.number() == 3U);
    CHECK(reader.done());
    CHECK(inner.number() == 2U);
    CHECK(inner.number() == 0U);
    CHECK(!inner.ok()); // it does not read what comes after it
}
