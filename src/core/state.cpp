#include "ge/core/state.hpp"

#include <algorithm>
#include <bit>
#include <limits>
#include <utility>

namespace ge {

namespace {

constexpr std::uint64_t seven_bits = 0x7FU;
constexpr std::uint64_t more = 0x80U;
constexpr std::size_t set_size = 64U;

template <typename U>
void put_fixed(std::vector<std::byte>& bytes, U value) {
    for (std::size_t i = 0; i < sizeof(U); i += 1U) {
        bytes.push_back(static_cast<std::byte>((value >> (8U * i)) & 0xFFU));
    }
}

} // namespace

void StateWriter::number(std::uint64_t value) {
    while (value > seven_bits) {
        byte(static_cast<std::uint8_t>((value & seven_bits) | more));
        value >>= 7U;
    }
    byte(static_cast<std::uint8_t>(value));
}

void StateWriter::signed_number(std::int64_t value) {
    // 0, -1, 1, -2...: a small number is short whatever its sign.
    const auto bits = static_cast<std::uint64_t>(value);
    number(value < 0 ? ~(bits << 1U) : bits << 1U);
}

void StateWriter::real(float value) {
    put_fixed(bytes_, std::bit_cast<std::uint32_t>(value));
}

void StateWriter::real(double value) {
    put_fixed(bytes_, std::bit_cast<std::uint64_t>(value));
}

std::uint64_t StateWriter::place_of(std::string_view text) {
    const auto found = places_.find(text);
    if (found != places_.end()) {
        return found->second;
    }
    const std::uint64_t place = texts_.size();
    texts_.emplace_back(text);
    places_.emplace(std::string(text), place);
    return place;
}

void StateWriter::text(std::string_view value) {
    number(place_of(value));
}

void StateWriter::ref(std::string_view list, std::uint32_t index) {
    const std::string_view name = name_of_ ? name_of_(list, index) : std::string_view{};
    if (name.empty()) {
        number(0U);
        number(index);
    } else {
        number(place_of(name) + 1U);
    }
}

void StateWriter::ref_set(std::string_view list, std::uint64_t set) {
    std::vector<std::string_view> names;
    std::uint64_t others = 0U;
    for (std::size_t bit = 0; bit < set_size; bit += 1U) {
        const std::uint64_t mask = 1ULL << bit;
        if ((set & mask) == 0U) {
            continue;
        }
        const std::string_view name = name_of_ ? name_of_(list, bit) : std::string_view{};
        if (name.empty()) {
            others |= mask;
        } else {
            names.push_back(name);
        }
    }
    number(names.size());
    for (const std::string_view name : names) {
        text(name);
    }
    number(others);
}

void StateWriter::reals(std::span<const float> values) {
    const auto bits = [](float value) { return std::bit_cast<std::uint32_t>(value); };
    number(values.size());
    if (values.empty()) {
        return;
    }
    const bool same = std::ranges::all_of(
        values, [&](float value) { return bits(value) == bits(values.front()); });
    boolean(same);
    for (const float value : same ? values.first(1U) : values) {
        real(value);
    }
}

std::vector<std::byte> StateWriter::take() {
    return std::exchange(bytes_, {});
}

void StateWriter::append(std::span<const std::byte> bytes) {
    bytes_.insert(bytes_.end(), bytes.begin(), bytes.end());
}

std::uint8_t StateReader::byte() {
    return static_cast<std::uint8_t>(fixed(1U));
}

bool StateReader::boolean() {
    const std::uint8_t value = byte();
    if (value > 1U) {
        fail();
    }
    return ok() && value == 1U;
}

std::uint64_t StateReader::fixed(std::size_t size) {
    if (failed_ || bytes_.size() - at_ < size) {
        fail();
        return 0U;
    }
    std::uint64_t value = 0U;
    for (std::size_t i = 0; i < size; i += 1U) {
        value |= std::to_integer<std::uint64_t>(bytes_[at_ + i]) << (8U * i);
    }
    at_ += size;
    return value;
}

std::uint64_t StateReader::number() {
    std::uint64_t value = 0U;
    for (std::uint32_t shift = 0U; shift < 64U; shift += 7U) {
        const std::uint64_t part = fixed(1U);
        // The tenth byte only has room for the last bit.
        if (shift == 63U && part > 1U) {
            fail();
        }
        if (!ok()) {
            return 0U;
        }
        value |= (part & seven_bits) << shift;
        if ((part & more) == 0U) {
            return value;
        }
    }
    fail();
    return 0U;
}

std::int64_t StateReader::signed_number() {
    const std::uint64_t bits = number();
    return static_cast<std::int64_t>((bits & 1U) != 0U ? ~(bits >> 1U) : bits >> 1U);
}

int StateReader::whole() {
    const std::int64_t value = signed_number();
    if (value < std::numeric_limits<int>::min() || value > std::numeric_limits<int>::max()) {
        fail();
        return 0;
    }
    return static_cast<int>(value);
}

float StateReader::real() {
    return std::bit_cast<float>(static_cast<std::uint32_t>(fixed(sizeof(float))));
}

double StateReader::real_double() {
    return std::bit_cast<double>(fixed(sizeof(double)));
}

std::string_view StateReader::text() {
    const std::uint64_t place = number();
    if (!ok() || place >= texts_.size()) {
        fail();
        return {};
    }
    return texts_[static_cast<std::size_t>(place)];
}

std::optional<std::uint32_t> StateReader::ref(std::string_view list) {
    const std::uint64_t place = number();
    if (place == 0U) {
        const auto index = number_as<std::uint32_t>();
        return ok() ? std::optional<std::uint32_t>(index) : std::nullopt;
    }
    if (!ok() || place > texts_.size() || place_of_ == nullptr) {
        fail();
        return std::nullopt;
    }
    return (*place_of_)(list, texts_[static_cast<std::size_t>(place - 1U)]);
}

std::uint64_t StateReader::ref_set(std::string_view list) {
    std::uint64_t set = 0U;
    const std::size_t names = count();
    for (std::size_t i = 0; i < names && ok(); i += 1U) {
        const std::string_view name = text();
        const auto place = ok() && place_of_ != nullptr ? (*place_of_)(list, name) : std::nullopt;
        if (place.has_value() && *place < set_size) {
            set |= 1ULL << *place;
        }
    }
    return set | number();
}

std::size_t StateReader::count(std::size_t least_bytes) {
    const std::uint64_t value = number();
    if (value > (bytes_.size() - at_) / std::max<std::size_t>(least_bytes, 1U)) {
        fail();
        return 0U;
    }
    return static_cast<std::size_t>(value);
}

std::vector<float> StateReader::reals(std::uint64_t most) {
    const std::uint64_t size = number();
    if (size > most || size == 0U || !ok()) {
        if (size > most) {
            fail();
        }
        return {};
    }
    if (boolean()) {
        const float value = real();
        return ok() ? std::vector<float>(static_cast<std::size_t>(size), value)
                    : std::vector<float>{};
    }
    if (!ok() || size > (bytes_.size() - at_) / sizeof(float)) {
        fail();
        return {};
    }
    std::vector<float> values(static_cast<std::size_t>(size));
    std::ranges::generate(values, [this]() { return real(); });
    return values;
}

StateReader StateReader::block() {
    const std::size_t size = count();
    StateReader inner(bytes_.subspan(at_, size), texts_, place_of_);
    inner.failed_ = failed_;
    at_ += size;
    return inner;
}

} // namespace ge
