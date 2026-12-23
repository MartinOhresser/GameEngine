#pragma once

#include <concepts>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <map>
#include <optional>
#include <span>
#include <string>
#include <string_view>
#include <type_traits>
#include <utility>
#include <vector>

namespace ge {

/// Writes state (a world, a resource) as bytes that `StateReader` reads back, the same on every
/// platform. Whole numbers take as few bytes as they need; real numbers keep their exact bits.
///
/// Texts are written once, in a table kept aside (`texts`): what follows only holds their number.
class StateWriter {
public:
    /// The name of the item `index` of a list of the game, or an empty text when it has none.
    using NameOf = std::function<std::string_view(std::string_view list, std::size_t index)>;

    StateWriter() = default;
    explicit StateWriter(NameOf name_of) : name_of_(std::move(name_of)) {}

    void boolean(bool value) { byte(value ? 1U : 0U); }
    void byte(std::uint8_t value) { bytes_.push_back(static_cast<std::byte>(value)); }
    void number(std::uint64_t value);
    void signed_number(std::int64_t value);
    void real(float value);
    void real(double value);
    void text(std::string_view value);

    /// A place in a list of the game (what a field with a `ref` holds), written as the name of
    /// its item: it is found again when the list has changed. A number the list does not have
    /// ("none", usually) is written as it is.
    void ref(std::string_view list, std::uint32_t index);

    /// The same for a set of items of a list (a bit each).
    void ref_set(std::string_view list, std::uint64_t set);

    /// A list of small values, most of them the same as the one before (cells): by runs.
    template <typename T>
        requires(std::is_unsigned_v<T> || std::is_enum_v<T>)
    void runs(std::span<const T> values) {
        number(values.size());
        for (std::size_t from = 0; from < values.size();) {
            std::size_t to = from + 1U;
            while (to < values.size() && values[to] == values[from]) {
                to += 1U;
            }
            number(to - from);
            number(static_cast<std::uint64_t>(values[from]));
            from = to;
        }
    }

    /// Real numbers, one after the other; one only when they are all the same.
    void reals(std::span<const float> values);

    /// Writes what `fill(StateWriter&)` writes with its size before it: a reader that does not
    /// know what it is goes past it.
    template <typename F>
    void block(const F& fill) {
        std::vector<std::byte> outer;
        outer.swap(bytes_);
        fill(*this);
        outer.swap(bytes_);
        number(outer.size());
        bytes_.insert(bytes_.end(), outer.begin(), outer.end());
    }

    /// Takes what was written since the start, or since the last `take`. The texts stay.
    [[nodiscard]] std::vector<std::byte> take();
    void append(std::span<const std::byte> bytes);

    [[nodiscard]] const std::vector<std::byte>& bytes() const noexcept { return bytes_; }
    [[nodiscard]] const std::vector<std::string>& texts() const noexcept { return texts_; }

private:
    [[nodiscard]] std::uint64_t place_of(std::string_view text);

    std::vector<std::byte> bytes_;
    std::vector<std::string> texts_;
    std::map<std::string, std::uint64_t, std::less<>> places_;
    NameOf name_of_;
};

/// Reads what `StateWriter` wrote. The bytes are not trusted: a read past the end, a number out
/// of its bounds or a list longer than what is left makes the reader fail. From then on it only
/// gives zeros and empty lists, so that a loader reads on without looking at each step, and
/// whoever called it looks at `ok` once, at the end.
class StateReader {
public:
    /// The place of a name in a list of the game, or nothing when the list does not have it.
    using PlaceOf =
        std::function<std::optional<std::uint32_t>(std::string_view list, std::string_view name)>;

    explicit StateReader(std::span<const std::byte> bytes) : bytes_(bytes) {}
    StateReader(std::span<const std::byte> bytes, std::span<const std::string> texts,
                const PlaceOf* place_of)
        : bytes_(bytes), texts_(texts), place_of_(place_of) {}

    [[nodiscard]] bool boolean();
    [[nodiscard]] std::uint8_t byte();
    [[nodiscard]] std::uint64_t number();
    /// A whole number that must hold in `T` (an unsigned type, or an enum, up to `most`).
    template <typename T>
        requires(std::is_unsigned_v<T> || std::is_enum_v<T>)
    [[nodiscard]] T number_as(std::uint64_t most = largest<T>()) {
        const std::uint64_t value = number();
        if (value > most || value > largest<T>()) {
            fail();
            return T{};
        }
        return static_cast<T>(value);
    }
    [[nodiscard]] std::int64_t signed_number();
    /// A signed number that must hold in an `int`.
    [[nodiscard]] int whole();
    [[nodiscard]] float real();
    [[nodiscard]] double real_double();
    [[nodiscard]] std::string_view text();

    /// Nothing when the list of the game no longer has the item.
    [[nodiscard]] std::optional<std::uint32_t> ref(std::string_view list);
    /// Without the items the list no longer has.
    [[nodiscard]] std::uint64_t ref_set(std::string_view list);

    /// How many items follow, each of at least `least_bytes` bytes (1 or more): a count that
    /// cannot hold in what is left is refused before anything is made for it.
    [[nodiscard]] std::size_t count(std::size_t least_bytes = 1U);

    /// What `StateWriter::runs` wrote: `most` items at most, each value `highest` at most.
    template <typename T>
        requires(std::is_unsigned_v<T> || std::is_enum_v<T>)
    [[nodiscard]] std::vector<T> runs(std::uint64_t most, std::uint64_t highest = largest<T>()) {
        std::vector<T> values;
        const std::uint64_t size = number();
        if (size > most) {
            fail();
        }
        while (ok() && values.size() < size) {
            const std::uint64_t length = number();
            const T value = number_as<T>(highest);
            if (length == 0U || length > size - values.size()) {
                fail();
                break;
            }
            values.insert(values.end(), static_cast<std::size_t>(length), value);
        }
        return ok() ? std::move(values) : std::vector<T>{};
    }

    /// What `StateWriter::reals` wrote, `most` numbers at most.
    [[nodiscard]] std::vector<float> reals(std::uint64_t most);

    /// A reader of the block that follows; this one goes past it.
    [[nodiscard]] StateReader block();

    void fail() noexcept { failed_ = true; }
    [[nodiscard]] bool ok() const noexcept { return !failed_; }
    /// True once everything was read.
    [[nodiscard]] bool done() const noexcept { return left() == 0U; }
    /// How many bytes are left.
    [[nodiscard]] std::size_t left() const noexcept { return bytes_.size() - at_; }

    /// The most items `runs` and `reals` may be asked for when nothing else bounds them: 64
    /// million, a square of 8192 cells a side.
    static constexpr std::uint64_t many = 1ULL << 26U;

private:
    template <typename T>
    [[nodiscard]] static constexpr std::uint64_t largest() noexcept {
        if constexpr (std::is_enum_v<T>) {
            return static_cast<std::uint64_t>(
                static_cast<std::make_unsigned_t<std::underlying_type_t<T>>>(-1));
        } else {
            return static_cast<std::uint64_t>(static_cast<T>(-1));
        }
    }

    [[nodiscard]] std::uint64_t fixed(std::size_t size);

    std::span<const std::byte> bytes_;
    std::span<const std::string> texts_;
    const PlaceOf* place_of_ = nullptr;
    std::size_t at_ = 0;
    bool failed_ = false;
};

/// What becomes of a resource when a copy of the world is put back, for one that is not written
/// in it. A type says it with a static member, `static constexpr AfterLoad after_load = ...`.
enum class AfterLoad : std::uint8_t {
    /// Forgotten: a system makes it again from the components (a cache, what is only drawn).
    Remade,
    /// Kept as it is: it belongs to the program that runs the game or to the game's files, not to
    /// the world's state (the window, the sound, the settings, the texts).
    Outside,
    /// It holds state and cannot be written: a world that has it cannot be copied to bytes.
    Unwritable,
};

/// A resource that is written in a copy of the world: it has a name of its own there
/// (`static constexpr std::string_view saved_as = "module.Name"`), and writes and reads itself.
template <typename R>
concept SavedState = std::is_default_constructible_v<R> &&
                     requires(const R& value, R& out, StateWriter& writer, StateReader& reader) {
                         { R::saved_as } -> std::convertible_to<std::string_view>;
                         value.save(writer);
                         out.load(reader);
                     };

/// A resource that says what becomes of it. Every resource must: one that keeps something and
/// does not say so would be lost when a game is taken up again, and only a player would see it.
template <typename R>
concept DeclaredState = SavedState<R> || requires {
    { R::after_load } -> std::convertible_to<AfterLoad>;
};

} // namespace ge
