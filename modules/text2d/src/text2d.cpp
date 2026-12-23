#include "ge/app/lists.hpp"
#include "ge/app/render.hpp"
#include "ge/app/runtime_lists.hpp"
#include "ge/app/text.hpp"
#include "ge/app/time.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/drawn.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <array>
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

namespace {

constexpr std::uint32_t none = 4294967295U;

std::uint32_t channel(std::uint32_t value) {
    return std::min<std::uint32_t>(value, 255U);
}

/// 0xRRGGBBAA.
std::uint32_t pack(const Text& text) {
    return (channel(text.red) << 24U) | (channel(text.green) << 16U) | (channel(text.blue) << 8U) |
           channel(text.alpha);
}

/// A number as it reads in a text: 12, not 12.000000; 2.5 with at most two decimals.
std::string format_number(double value) {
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

/// A whole number with its thousands set apart: 12 345 678.
std::string format_grouped(double value) {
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
std::string format_clock(double value) {
    constexpr double limit = 1.0e9;
    const auto seconds = static_cast<std::int64_t>(std::floor(std::clamp(value, 0.0, limit)));
    const std::int64_t rest = seconds % 60;
    std::string out = std::to_string(seconds / 60);
    out += rest < 10 ? ":0" : ":";
    out += std::to_string(rest);
    return out;
}

/// The text with each `marker` replaced by `words`.
std::string replaced(const std::string& source, std::string_view marker, const std::string& words) {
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

/// The text with its {value} and {grouped} replaced by the number, its {clock} by the time it
/// makes.
std::string with_value(const std::string& source, double value) {
    if (source.find('{') == std::string::npos) {
        return source;
    }
    const std::string plain = replaced(source, "{value}", format_number(value));
    const std::string grouped = replaced(plain, "{grouped}", format_grouped(value));
    return replaced(grouped, "{clock}", format_clock(value));
}

/// The lines of a text, split at newlines, as characters.
std::vector<std::u32string> lines_of(const std::u32string& characters) {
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
int glyph_index(const app::FontInfo& font, char32_t character) {
    const std::size_t at = font.glyphs.find(character);
    return at == std::u32string::npos ? -1 : static_cast<int>(at);
}

/// How far a character moves the pen: its own width in a font that gives them, else a cell.
float advance_of(const app::FontInfo& font, int glyph) {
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
void wrap_line(const Line& whole, const std::u32string& characters, float wrap, float spacing,
               std::vector<Line>& lines) {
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

std::vector<Line> layout(const app::FontInfo& font, const std::string& words, float scale,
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
/// of the game's strings.
std::optional<std::string> words_of(ecs::World& world, ecs::Entity entity,
                                    const app::TextTable& table, const Text& text) {
    const Dynamic* dynamic = world.get<Dynamic>(entity);
    if (dynamic == nullptr || dynamic->list == none) {
        return text.string < table.texts.size() ? std::optional(table.texts[text.string])
                                                : std::nullopt;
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

/// The dark box behind a text, `pad` wider than its letters on each side.
void draw_back(app::Renderer& renderer, const Text& text, const transform2d::Position& corner,
               float width, float height, float pad) {
    constexpr std::uint32_t dark = 0x101820U;
    app::DrawCommand command{"rect", corner.x + width / 2.0F, corner.y + height / 2.0F, 0.0F,
                             (dark << 8U) | channel(text.back)};
    command.width = width + 2.0F * pad;
    command.height = height + pad;
    command.screen = text.screen;
    renderer.draw(command);
}

void draw_text(app::Renderer& renderer, const app::TextTable& table, const Text& text,
               const std::string& words, const transform2d::Position& position, float grow) {
    if (text.font >= table.fonts.size()) {
        return;
    }
    const app::FontInfo& font = table.fonts[text.font];
    if (font.cell_height <= 0 || font.cell_width <= 0) {
        return;
    }
    const float scale =
        (text.size > 0.0F ? text.size / static_cast<float>(font.cell_height) : 1.0F) * grow;
    const float glyph_width = static_cast<float>(font.cell_width) * scale;
    const float glyph_height = static_cast<float>(font.cell_height) * scale;
    const float spacing = text.spacing * grow;
    const float line_spacing = text.line_spacing * grow;
    const float line_height = glyph_height + line_spacing;

    const std::vector<Line> lines =
        layout(font, with_value(words, text.value), scale, spacing, text.wrap * grow);
    float widest = 0.0F;
    for (const Line& line : lines) {
        widest = std::max(widest, line.width);
    }
    const float height = static_cast<float>(lines.size()) * line_height - line_spacing;
    const float left = position.x - text.pivot_x * widest;
    const float top = position.y - text.pivot_y * height;

    if (text.back > 0U) {
        draw_back(renderer, text, {left, top}, widest, height, glyph_height * 0.25F);
    }

    // With letters, only the first ones are drawn (written letter by letter), each in its place.
    const bool all = text.letters < 0.0F;
    auto left_to_draw = all ? std::size_t{0} : static_cast<std::size_t>(std::floor(text.letters));
    for (std::size_t row = 0; row < lines.size(); ++row) {
        // Each line is placed by the same pivot, so a centred text has centred lines.
        const Line& line = lines[row];
        float pen = left + text.pivot_x * (widest - line.width);
        const float y = top + static_cast<float>(row) * line_height + glyph_height / 2.0F;
        for (std::size_t column = 0; column < line.glyphs.size(); ++column) {
            if (!all) {
                if (left_to_draw == 0) {
                    return;
                }
                left_to_draw -= 1;
            }
            const int glyph = line.glyphs[column];
            const float from = pen;
            pen += line.advances[column];
            if (glyph < 0) {
                continue; // a letter the font lacks leaves a gap
            }
            // Its cell is drawn around the middle of the room the letter takes.
            const float x = from + (line.advances[column] - spacing) / 2.0F;
            app::DrawCommand command{"sprite", x, y, 0.0F, pack(text)};
            command.atlas = static_cast<int>(text.font);
            command.frame = static_cast<std::uint32_t>(glyph);
            command.width = glyph_width;
            command.height = glyph_height;
            command.screen = text.screen;
            renderer.draw(command);
        }
    }
}

} // namespace

void draw(ecs::World& world) {
    auto* backend = world.resource<app::RenderBackend>();
    const auto* table = world.resource<app::TextTable>();
    if (backend == nullptr || table == nullptr) {
        return;
    }
    app::Renderer& renderer = backend->renderer();
    const auto* time = world.resource<app::Time>();
    const bool paused = time != nullptr && time->paused;
    world.each<const Text, const transform2d::Position>([&](ecs::Entity entity, const Text& text,
                                                            const transform2d::Position& now) {
        if (world.has<transform2d::Hidden>(entity) || (paused && !text.in_pause)) {
            return;
        }
        const transform2d::Position position = transform2d::drawn_position(world, entity, now);
        if (const std::optional<std::string> words = words_of(world, entity, *table, text); words) {
            const auto* grow = world.get<transform2d::Scale>(entity);
            draw_text(renderer, *table, text, *words, position,
                      grow == nullptr ? 1.0F : grow->factor);
        }
    });
}

} // namespace ge::mod::text2d
