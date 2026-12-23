#pragma once

#include "ge/core/state.hpp"

#include <cstddef>
#include <string>
#include <string_view>
#include <vector>

namespace ge::app {

/// A bitmap font: an atlas whose cells are letters. `glyphs` lists, in cell
/// order, the characters the cells show (UTF-8; cell n shows the nth character).
struct FontInfo {
    std::u32string glyphs;
    int cell_width = 0;
    int cell_height = 0;
    /// How far each letter moves the pen, in pixels of the cells, in cell order: letters of their
    /// own widths, each drawn in the middle of its cell. Empty: every letter is a cell wide.
    std::vector<float> advances;
};

/// What a game shows as words, as a resource of the world: the texts of the
/// language in use (index n is item n of the game's `string` list) and the
/// fonts (index n is atlas n). The game runtime fills it; text modules read it.
struct TextTable {
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    std::vector<std::string> texts;
    std::vector<FontInfo> fonts;
    /// Every language of the game, in the manifest's order of its strings files: the texts of
    /// each (same order as `texts`) and its name ("fr"). `language` is the one `texts` holds.
    std::vector<std::vector<std::string>> languages;
    std::vector<std::string> locales;
    std::size_t language = 0;

    /// Shows the words of language number `index` from now on; false (nothing changes) when the
    /// game has no such language.
    bool use_language(std::size_t index) {
        if (index >= languages.size()) {
            return false;
        }
        if (index != language) {
            texts = languages[index];
            language = index;
        }
        return true;
    }
};

/// The characters of a UTF-8 text; an invalid byte becomes U+FFFD.
[[nodiscard]] std::u32string decode_utf8(std::string_view text);

} // namespace ge::app
