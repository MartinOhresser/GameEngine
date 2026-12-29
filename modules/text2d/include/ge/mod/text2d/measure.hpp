#pragma once

// The letters of a text laid out on their lines, and how much room they take: to draw a Text, and
// for the modules that put something around it or beside it. Header only.

#include "ge/app/control_label.hpp"
#include "ge/app/lists.hpp"
#include "ge/app/runtime_lists.hpp"
#include "ge/app/text.hpp"
#include "ge/ecs/world.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <type_traits>
#include <utility>
#include <vector>

namespace ge::mod::text2d {

/// A number as it reads in a text: 12, not 12.000000; 2.5 with at most two decimals.
inline std::string format_number(double value) {
    // Whole numbers are written without decimals, the others with two. Done by
    // hand (not std::to_chars) because that is missing on the oldest iOS targets.
    constexpr double limit = 1.0e15;
    const double clamped = std::clamp(value, -limit, limit);
    const bool whole = clamped == std::floor(clamped);
    const auto hundredths = static_cast<std::int64_t>(std::llround(std::fabs(clamped) * 100.0));
    std::string out = clamped < 0.0 && hundredths != 0 ? "-" : "";
    out += std::to_string(hundredths / 100);
    if (!whole) {
        const std::int64_t decimals = hundredths % 100;
        out += '.';
        out += static_cast<char>('0' + decimals / 10);
        out += static_cast<char>('0' + decimals % 10);
    }
    return out;
}

/// A number with one decimal at most, after `mark`: 3.5, 12; rounded, half away from zero.
inline std::string format_tenths(double value, char mark) {
    constexpr double limit = 1.0e15;
    const double clamped = std::clamp(value, -limit, limit);
    const auto tenths = static_cast<std::int64_t>(std::llround(std::fabs(clamped) * 10.0));
    std::string out = clamped < 0.0 && tenths != 0 ? "-" : "";
    out += std::to_string(tenths / 10);
    if (tenths % 10 != 0) {
        out += mark;
        out += static_cast<char>('0' + (tenths % 10));
    }
    return out;
}

/// A whole number with its thousands set apart: 12 345 678.
inline std::string format_grouped(double value) {
    constexpr double limit = 1.0e18;
    const auto whole = static_cast<std::int64_t>(std::round(std::clamp(value, -limit, limit)));
    const std::string digits = std::to_string(whole < 0 ? -whole : whole);
    std::string out = whole < 0 ? "-" : "";
    for (std::size_t i = 0; i < digits.size(); ++i) {
        if (i > 0 && (digits.size() - i) % 3 == 0) {
            out += ' ';
        }
        out += digits[i];
    }
    return out;
}

/// A time in seconds as minutes and seconds: 95 is 1:35.
inline std::string format_clock(double value) {
    constexpr double limit = 1.0e9;
    const auto seconds = static_cast<std::int64_t>(std::floor(std::clamp(value, 0.0, limit)));
    const std::int64_t rest = seconds % 60;
    std::string out = std::to_string(seconds / 60);
    out += rest < 10 ? ":0" : ":";
    out += std::to_string(rest);
    return out;
}

/// The text with each `marker` replaced by `words`.
inline std::string replaced(const std::string& source, std::string_view marker,
                            const std::string& words) {
    std::string out;
    std::size_t from = 0;
    while (true) {
        const std::size_t at = source.find(marker, from);
        if (at == std::string::npos) {
            out += source.substr(from);
            return out;
        }
        out.append(source, from, at - from);
        out += words;
        from = at + marker.size();
    }
}

/// The text with its {day}, {hour} and {minute} replaced by those of a number of hours counted from
/// the first midnight: 30.5 is day 2, hour 6, minute 30.
inline std::string with_date(const std::string& source, double hours) {
    constexpr double limit = 1.0e9;
    // (A little more, so that 6 h 10 kept as a float is not 6 h 09.)
    const auto minutes =
        static_cast<std::int64_t>(std::floor((std::clamp(hours, 0.0, limit) * 60.0) + 0.01));
    const std::int64_t minute = minutes % 60;
    const std::string day = replaced(source, "{day}", std::to_string((minutes / 1440) + 1));
    const std::string hour = replaced(day, "{hour}", std::to_string((minutes / 60) % 24));
    return replaced(hour, "{minute}", (minute < 10 ? "0" : "") + std::to_string(minute));
}

/// The text with its {value}, {tenths}, {tenths,} and {grouped} replaced by the number, its {clock}
/// by the time it makes, its {day}, {hour} and {minute} by those it makes.
inline std::string with_value(const std::string& source, double value) {
    if (source.find('{') == std::string::npos) {
        return source;
    }
    const std::string plain = replaced(source, "{value}", format_number(value));
    const std::string point = replaced(plain, "{tenths}", format_tenths(value, '.'));
    const std::string comma = replaced(point, "{tenths,}", format_tenths(value, ','));
    const std::string grouped = replaced(comma, "{grouped}", format_grouped(value));
    return with_date(replaced(grouped, "{clock}", format_clock(value)), value);
}

/// The lines of a text, split at newlines, as characters.
inline std::vector<std::u32string> lines_of(const std::u32string& characters) {
    std::vector<std::u32string> lines(1);
    for (const char32_t character : characters) {
        if (character == U'\n') {
            lines.emplace_back();
        } else {
            lines.back().push_back(character);
        }
    }
    return lines;
}

/// The cell of a character in the font, or -1 when the font has no such letter.
inline int glyph_index(const app::FontInfo& font, char32_t character) {
    const std::size_t at = font.glyphs.find(character);
    return at == std::u32string::npos ? -1 : static_cast<int>(at);
}

/// How far a character moves the pen: its own width in a font that gives them, else a cell.
inline float advance_of(const app::FontInfo& font, int glyph) {
    const auto at = static_cast<std::size_t>(glyph);
    return glyph >= 0 && at < font.advances.size() ? font.advances[at]
                                                   : static_cast<float>(font.cell_width);
}

/// The letters of a text laid out on their lines: the cell of each (-1: the font lacks it) and
/// how far it moves the pen, and the width of each line.
struct Line {
    std::vector<int> glyphs;
    std::vector<float> advances;
    float width = 0.0F;
};

/// Cuts a line into lines no wider than `wrap`, between two words (a word wider than that keeps
/// its own line). The space it is cut at stays at the end of its line, without counting in its
/// width: every letter is still there, for a text written letter by letter.
inline void wrap_line(const Line& whole, const std::u32string& characters, float wrap,
                      float spacing, std::vector<Line>& lines) {
    std::size_t from = 0;
    while (true) {
        float width = -spacing;
        float cut_width = 0.0F;
        std::size_t cut = characters.size();
        bool too_wide = false;
        for (std::size_t at = from; at < characters.size() && !too_wide; ++at) {
            if (characters[at] == U' ' && at > from) {
                cut = at;
                cut_width = width;
            }
            width += whole.advances[at];
            too_wide = width > wrap && characters[at] != U' ' && cut != characters.size();
        }
        const std::size_t end = too_wide ? cut + 1U : characters.size();
        const auto part = [from, end](const auto& all) {
            return std::remove_cvref_t<decltype(all)>(
                all.begin() + static_cast<std::ptrdiff_t>(from),
                all.begin() + static_cast<std::ptrdiff_t>(end));
        };
        lines.push_back(
            Line{part(whole.glyphs), part(whole.advances), too_wide ? cut_width : width});
        if (!too_wide) {
            return;
        }
        from = end;
    }
}

inline std::vector<Line> layout(const app::FontInfo& font, const std::string& words, float scale,
                                float spacing, float wrap) {
    std::vector<Line> lines;
    for (const std::u32string& characters : lines_of(app::decode_utf8(words))) {
        Line line;
        line.width = -spacing;
        for (const char32_t character : characters) {
            const int glyph = glyph_index(font, character);
            const float advance = (advance_of(font, glyph) * scale) + spacing;
            line.glyphs.push_back(glyph);
            line.advances.push_back(advance);
            line.width += advance;
        }
        if (wrap > 0.0F && line.width > wrap) {
            wrap_line(line, characters, wrap, spacing, lines);
        } else {
            lines.push_back(std::move(line));
        }
    }
    return lines;
}

/// The words to write: an item of a list filled at run time when the entity has a
/// `Dynamic` that names one (nothing when the item does not exist), else the text
/// of the game's strings, its {key:...} replaced by the player's keys.
inline std::optional<std::string> words_of(ecs::World& world, ecs::Entity entity,
                                           const app::TextTable& table, const Text& text) {
    const Dynamic* dynamic = world.get<Dynamic>(entity);
    if (dynamic == nullptr || dynamic->list == 4294967295U) {
        if (text.string >= table.texts.size()) {
            return std::nullopt;
        }
        return app::with_keys(table.texts[text.string], world.resource<app::ListNames>(), &table,
                              world.resource<app::Settings>());
    }
    const auto* names = world.resource<app::ListNames>();
    const auto* lists = world.resource<app::RuntimeLists>();
    if (names == nullptr || lists == nullptr) {
        return std::nullopt;
    }
    const std::string_view list = names->name("runtime_list", dynamic->list);
    const std::vector<std::string>* items = list.empty() ? nullptr : lists->find(list);
    if (items == nullptr || dynamic->index >= items->size()) {
        return std::nullopt;
    }
    return (*items)[dynamic->index];
}

/// A text ready to draw: its lines, the scale of its letters, and the room it takes.
struct Block {
    std::vector<Line> lines;
    float scale = 1.0F;
    float width = 0.0F;
    float height = 0.0F;
};

/// Lays out the words of a Text drawn `grow` times bigger (its transform2d.Scale).
inline Block block_of(const app::FontInfo& font, const Text& text, const std::string& words,
                      float grow) {
    Block block;
    block.scale =
        (text.size > 0.0F ? text.size / static_cast<float>(font.cell_height) : 1.0F) * grow;
    block.lines = layout(font, with_value(words, text.value), block.scale, text.spacing * grow,
                         text.wrap * grow);
    for (const Line& line : block.lines) {
        block.width = std::max(block.width, line.width);
    }
    const float line_spacing = text.line_spacing * grow;
    const float line_height = (static_cast<float>(font.cell_height) * block.scale) + line_spacing;
    block.height = (static_cast<float>(block.lines.size()) * line_height) - line_spacing;
    return block;
}

/// The width and the height the Text of an entity takes now; nothing for a text that shows
/// nothing (no words, quite clear).
inline std::optional<std::pair<float, float>> size_of(ecs::World& world, ecs::Entity entity) {
    const auto* table = world.resource<app::TextTable>();
    const Text* text = world.get<Text>(entity);
    if (table == nullptr || text == nullptr || text->alpha == 0U ||
        text->font >= table->fonts.size()) {
        return std::nullopt;
    }
    const app::FontInfo& font = table->fonts[text->font];
    const std::optional<std::string> words = words_of(world, entity, *table, *text);
    if (font.cell_height <= 0 || !words || words->empty()) {
        return std::nullopt;
    }
    const auto* grow = world.get<transform2d::Scale>(entity);
    const Block block = block_of(font, *text, *words, grow == nullptr ? 1.0F : grow->factor);
    return std::pair{block.width, block.height};
}

} // namespace ge::mod::text2d
