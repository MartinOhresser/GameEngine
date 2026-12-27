#include "ge/app/control_label.hpp"

#include <cstddef>

namespace ge::app {

namespace {

/// How a source is shown: the game's text "input.<kind>.<name>", else its name in capitals.
std::string source_label(const ListNames& lists, const TextTable* table, std::string_view source) {
    const std::size_t colon = source.find(':');
    const std::string_view kind = colon == std::string_view::npos ? "" : source.substr(0, colon);
    const std::string_view name =
        colon == std::string_view::npos ? source : source.substr(colon + 1);
    const std::string key = "input." + std::string(kind) + "." + std::string(name);
    if (const std::string_view text = text_named(lists, table, key); !text.empty()) {
        return std::string(text);
    }
    std::string label;
    for (const char c : name) {
        if (c == '_') {
            label += ' ';
        } else {
            label += c >= 'a' && c <= 'z' ? static_cast<char>(c - 'a' + 'A') : c;
        }
    }
    return label;
}

} // namespace

std::string_view text_named(const ListNames& lists, const TextTable* table, std::string_view name) {
    if (table == nullptr) {
        return {};
    }
    for (std::size_t i = 0; i < table->texts.size(); ++i) {
        if (lists.name("string", i) == name) {
            return table->texts[i];
        }
    }
    return {};
}

std::string control_label(const ListNames& lists, const TextTable* table, const Settings& settings,
                          std::string_view control) {
    if (settings.capture() == control) {
        const std::string_view waiting = text_named(lists, table, "input.waiting");
        return waiting.empty() ? std::string("...") : std::string(waiting);
    }
    constexpr std::size_t most = 3; // more would not fit on a line of a menu
    std::string label;
    std::string_view sources = settings.bound(control);
    for (std::size_t shown = 0; !sources.empty() && shown < most; ++shown) {
        const std::size_t comma = sources.find(',');
        if (!label.empty()) {
            label += " / ";
        }
        label += source_label(lists, table, sources.substr(0, comma));
        sources = comma == std::string_view::npos ? std::string_view() : sources.substr(comma + 1);
    }
    return label;
}

std::string with_keys(std::string words, const ListNames* lists, const TextTable* table,
                      const Settings* settings) {
    constexpr std::string_view marker = "{key:";
    if (lists == nullptr || settings == nullptr) {
        return words;
    }
    std::size_t at = words.find(marker);
    while (at != std::string::npos) {
        const std::size_t end = words.find('}', at);
        if (end == std::string::npos) {
            break;
        }
        const std::size_t from = at + marker.size();
        const std::string label = control_label(*lists, table, *settings,
                                                std::string_view(words).substr(from, end - from));
        words.replace(at, end + 1 - at, label);
        at = words.find(marker, at + label.size());
    }
    return words;
}

} // namespace ge::app
