#include "ge/app/render.hpp"
#include "ge/app/text.hpp"
#include "ge/app/time.hpp"
#include "ge/mod/text2d/measure.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/drawn.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <string>
#include <utility>
#include <vector>

namespace ge::mod::text2d {

namespace {

std::uint32_t channel(std::uint32_t value) {
    return std::min<std::uint32_t>(value, 255U);
}

/// 0xRRGGBBAA.
std::uint32_t pack(const Text& text) {
    return (channel(text.red) << 24U) | (channel(text.green) << 16U) | (channel(text.blue) << 8U) |
           channel(text.alpha);
}

/// The letters are drawn in one colour, `down` under their place (their shadow).
struct Pass {
    std::uint32_t colour = 0;
    float down = 0.0F;
};

void draw_text(app::Renderer& renderer, const app::TextTable& table, const Text& text,
               const std::string& words, const transform2d::Position& position, float grow,
               Pass pass) {
    if (text.font >= table.fonts.size()) {
        return;
    }
    const app::FontInfo& font = table.fonts[text.font];
    if (font.cell_height <= 0 || font.cell_width <= 0) {
        return;
    }
    const Block block = block_of(font, text, words, grow);
    const float glyph_width = static_cast<float>(font.cell_width) * block.scale;
    const float glyph_height = static_cast<float>(font.cell_height) * block.scale;
    const float spacing = text.spacing * grow;
    const float line_height = glyph_height + (text.line_spacing * grow);
    const std::vector<Line>& lines = block.lines;
    const float widest = block.width;
    const float height = block.height;
    const float left = position.x - text.pivot_x * widest;
    const float top = position.y - text.pivot_y * height;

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
            app::DrawCommand command{"sprite", x, y + pass.down, 0.0F, pass.colour};
            command.atlas = static_cast<int>(text.font);
            command.frame = static_cast<std::uint32_t>(glyph);
            command.width = glyph_width;
            command.height = glyph_height;
            command.screen = text.screen;
            renderer.draw(command);
        }
    }
}

/// How far down the shadow of a text falls: a share of the height of its letters.
float shadow_of(const app::TextTable& table, const Text& text) {
    constexpr float share = 0.07F;
    if (text.size > 0.0F || text.font >= table.fonts.size()) {
        return text.size * share;
    }
    return static_cast<float>(table.fonts[text.font].cell_height) * share;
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
            const float factor = grow == nullptr ? 1.0F : grow->factor;
            if (text.shadow > 0U && text.alpha > 0U) {
                const std::uint32_t dark = channel(text.shadow) * channel(text.alpha) / 255U;
                draw_text(renderer, *table, text, *words, position, factor,
                          Pass{dark, shadow_of(*table, text) * factor});
            }
            draw_text(renderer, *table, text, *words, position, factor, Pass{pack(text), 0.0F});
        }
    });
}

} // namespace ge::mod::text2d
