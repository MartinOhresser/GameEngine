#include "ge/app/settings.hpp"

#include "ge/app/input.hpp"
#include "ge/app/lists.hpp"
#include "ge/app/runtime_lists.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/text.hpp"
#include "ge/mod/settings/settings.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/ui/ui.gen.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <map>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::mod::settings {

namespace {

constexpr std::uint32_t none = 4294967295U;

/// One choice of a setting that has Options.
struct Choice {
    std::uint32_t order = 0;
    std::int32_t value = 0;
    std::uint32_t string = 0;
};

/// The Options of every setting, by the tag of the setting, in the order of their numbers.
std::map<std::uint32_t, std::vector<Choice>> options_of(ecs::World& world) {
    std::map<std::uint32_t, std::vector<Choice>> options;
    world.each<const Option>([&options](ecs::Entity, const Option& option) {
        options[option.setting].push_back(Choice{option.order, option.value, option.string});
    });
    for (auto& [tag, choices] : options) {
        std::stable_sort(choices.begin(), choices.end(),
                         [](const Choice& a, const Choice& b) { return a.order < b.order; });
    }
    return options;
}

/// The choices of the setting of the entity, or none.
const std::vector<Choice>* choices_of(ecs::World& world, ecs::Entity entity,
                                      const std::map<std::uint32_t, std::vector<Choice>>& options) {
    const auto* tag = world.get<tag::Tag>(entity);
    if (tag == nullptr) {
        return nullptr;
    }
    const auto found = options.find(tag->tag);
    return found == options.end() || found->second.empty() ? nullptr : &found->second;
}

bool action_pressed(const app::Actions* actions, const app::ActionNames* names,
                    std::uint32_t action) {
    if (actions == nullptr || names == nullptr || action >= names->names.size()) {
        return false;
    }
    return actions->pressed(names->names[action]);
}

std::string_view action_name(const app::ActionNames* names, std::uint32_t action) {
    return names == nullptr || action >= names->names.size() ? std::string_view{}
                                                             : names->names[action];
}

/// The place `delta` away from `index` among `count`: around the ends with `wrap`, else kept
/// within them.
std::int64_t moved(std::int64_t index, std::int64_t delta, std::int64_t count, bool wrap) {
    if (count <= 0) {
        return 0;
    }
    const std::int64_t to = index + delta;
    if (wrap) {
        return ((to % count) + count) % count;
    }
    return std::clamp<std::int64_t>(to, 0, count - 1);
}

/// What the player did to one setting this tick.
struct Change {
    std::int64_t delta = 0;
    bool around = false; ///< The line was pressed: the Options and the items go round.
};

/// A setting whose choices are its Options: their value is kept.
std::int32_t edit_options(app::Settings& settings, std::string_view key,
                          const std::vector<Choice>& choices, const Change& change, bool wrap) {
    const std::int64_t kept = settings.get_int(key, choices.front().value);
    const auto found = std::find_if(choices.begin(), choices.end(),
                                    [kept](const Choice& c) { return c.value == kept; });
    const std::int64_t index = found == choices.end() ? 0 : found - choices.begin();
    const std::int64_t to = moved(index, change.delta, static_cast<std::int64_t>(choices.size()),
                                  wrap || change.around);
    const std::int32_t value = choices[static_cast<std::size_t>(to)].value;
    if (change.delta != 0 && to != index) {
        settings.set_int(key, value);
    }
    return value;
}

/// A setting whose choices are the items of a runtime list: the text of the item is kept.
std::int32_t edit_item(app::Settings& settings, std::string_view key,
                       const std::vector<std::string>* items, const Change& change, bool wrap) {
    if (items == nullptr || items->empty()) {
        return 0;
    }
    const std::string_view kept = settings.get(key);
    const auto found = std::find(items->begin(), items->end(), kept);
    const std::int64_t index = found == items->end() ? 0 : found - items->begin();
    const std::int64_t to =
        moved(index, change.delta, static_cast<std::int64_t>(items->size()), wrap || change.around);
    if (change.delta != 0 && to != index) {
        settings.set(key, (*items)[static_cast<std::size_t>(to)]);
    }
    return static_cast<std::int32_t>(to);
}

/// A setting whose choices are the numbers from min to max by step.
std::int32_t edit_number(app::Settings& settings, std::string_view key, const Setting& setting,
                         const Change& change) {
    const std::int64_t low = std::min(setting.min, setting.max);
    const std::int64_t high = std::max(setting.min, setting.max);
    const std::int64_t step = std::max<std::int64_t>(setting.step, 1);
    const std::int64_t value = std::clamp<std::int64_t>(settings.get_int(key, low), low, high);
    std::int64_t to = value + change.delta * step;
    if (setting.wrap && to > high) {
        to = low;
    } else if (setting.wrap && to < low) {
        to = high;
    }
    to = std::clamp(to, low, high);
    if (change.delta != 0 && to != value) {
        settings.set_int(key, to);
    }
    return static_cast<std::int32_t>(to);
}

/// How many choices the Steps that are pressed move each setting by, by the tag of the setting.
std::map<std::uint32_t, std::int64_t> steps_of(ecs::World& world) {
    std::map<std::uint32_t, std::int64_t> steps;
    world.each<const Step, const ui::Button>(
        [&steps](ecs::Entity, const Step& step, const ui::Button& button) {
            if (button.pressed) {
                steps[step.setting] += step.by;
            }
        });
    return steps;
}

/// What the player did this tick to the setting of the entity.
Change change_of(ecs::World& world, ecs::Entity entity, const Setting& setting,
                 const std::map<std::uint32_t, std::int64_t>& steps) {
    Change change;
    const auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    if (const auto* button = world.get<ui::Button>(entity); button != nullptr) {
        if (button->pressed) {
            change.delta += 1;
            change.around = true;
        }
        if (button->focused) {
            change.delta -= action_pressed(actions, names, setting.less) ? 1 : 0;
            change.delta += action_pressed(actions, names, setting.more) ? 1 : 0;
        }
    }
    if (const auto* tag = world.get<tag::Tag>(entity); tag != nullptr) {
        if (const auto found = steps.find(tag->tag); found != steps.end()) {
            change.delta += found->second;
        }
    }
    return change;
}

void edit_controls(ecs::World& world, app::Settings& settings) {
    const auto* names = world.resource<app::ActionNames>();
    world.each<Rebind>([&](ecs::Entity entity, Rebind& rebind) {
        const std::string_view action = action_name(names, rebind.action);
        if (action.empty()) {
            return;
        }
        const std::string control = app::control_name(action, rebind.negative);
        if (const auto* button = world.get<ui::Button>(entity);
            button != nullptr && button->pressed) {
            settings.request_capture(control);
        }
        rebind.waiting = settings.capture() == control;
    });
    const auto* actions = world.resource<app::Actions>();
    world.each<const Reset>([&](ecs::Entity, const Reset& reset) {
        if (action_pressed(actions, names, reset.action)) {
            settings.clear_capture();
            settings.forget_all(reset.keys ? "input." : "");
        }
    });
}

/// The game's text named `name`, or nothing when it has none (or it is empty).
std::string_view text_named(const app::ListNames& lists, const app::TextTable* table,
                            std::string_view name) {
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

/// How a source is shown: the game's text "input.<kind>.<name>", else its name in capitals.
std::string source_label(const app::ListNames& lists, const app::TextTable* table,
                         std::string_view source) {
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

/// What a Rebind shows: the keys of its control, or that the host waits for one.
std::string control_label(const app::ListNames& lists, const app::TextTable* table,
                          const app::Settings& settings, std::string_view control) {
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

void show_controls(ecs::World& world, const app::Settings& settings, const app::ListNames& lists) {
    auto* runtime = world.resource<app::RuntimeLists>();
    if (runtime == nullptr) {
        return;
    }
    const auto* names = world.resource<app::ActionNames>();
    const auto* table = world.resource<app::TextTable>();
    std::map<std::string, std::vector<std::string>, std::less<>> labels;
    world.each<const Rebind>([&](ecs::Entity, const Rebind& rebind) {
        const std::string_view list = lists.name("runtime_list", rebind.list);
        const std::string_view action = action_name(names, rebind.action);
        if (list.empty() || action.empty()) {
            return;
        }
        auto [entry, added] = labels.try_emplace(std::string(list));
        if (added) {
            if (const auto* items = runtime->find(list); items != nullptr) {
                entry->second = *items;
            }
        }
        if (entry->second.size() <= rebind.item) {
            entry->second.resize(static_cast<std::size_t>(rebind.item) + 1U);
        }
        entry->second[rebind.item] =
            control_label(lists, table, settings, app::control_name(action, rebind.negative));
    });
    for (auto& [list, items] : labels) {
        const auto* now = runtime->find(list);
        if (now == nullptr || *now != items) {
            runtime->set(list, std::move(items));
        }
    }
}

} // namespace

void edit(ecs::World& world) {
    auto* settings = world.resource<app::Settings>();
    const auto* lists = world.resource<app::ListNames>();
    if (settings == nullptr || lists == nullptr) {
        return;
    }
    const auto* runtime = world.resource<app::RuntimeLists>();
    const auto options = options_of(world);
    const auto steps = steps_of(world);
    world.each<Setting>([&](ecs::Entity entity, Setting& setting) {
        const std::string_view key = lists->name("setting", setting.key);
        if (key.empty()) {
            return;
        }
        const Change change = change_of(world, entity, setting, steps);
        if (const auto* choices = choices_of(world, entity, options); choices != nullptr) {
            setting.value = edit_options(*settings, key, *choices, change, setting.wrap);
        } else if (setting.list != none) {
            const std::string_view list = lists->name("runtime_list", setting.list);
            setting.value =
                edit_item(*settings, key, runtime == nullptr ? nullptr : runtime->find(list),
                          change, setting.wrap);
        } else {
            setting.value = edit_number(*settings, key, setting, change);
        }
    });
    edit_controls(world, *settings);
}

void show(ecs::World& world) {
    const auto* settings = world.resource<app::Settings>();
    const auto* lists = world.resource<app::ListNames>();
    if (settings == nullptr || lists == nullptr) {
        return;
    }
    const auto options = options_of(world);
    const tag::Tagged tagged = tag::tagged(world);
    world.each<const Show, text2d::Text>(
        [&](ecs::Entity entity, const Show& show, text2d::Text& text) {
            const ecs::Entity source = tagged.find(show.setting);
            const auto* setting = source.is_null() ? nullptr : world.get<Setting>(source);
            if (setting == nullptr) {
                return;
            }
            if (const auto* choices = choices_of(world, source, options); choices != nullptr) {
                const auto found =
                    std::find_if(choices->begin(), choices->end(), [setting](const Choice& choice) {
                        return choice.value == setting->value;
                    });
                text.string = found == choices->end() ? choices->front().string : found->string;
            } else if (auto* dynamic = world.get<text2d::Dynamic>(entity);
                       dynamic != nullptr && setting->list != none) {
                dynamic->list = setting->list;
                dynamic->index = static_cast<std::uint32_t>(std::max(setting->value, 0));
            } else {
                text.value = static_cast<double>(setting->value);
            }
        });
    show_controls(world, *settings, *lists);
}

void language(ecs::World& world) {
    const auto* settings = world.resource<app::Settings>();
    auto* table = world.resource<app::TextTable>();
    if (settings == nullptr || table == nullptr || !settings->has(app::setting::language)) {
        return;
    }
    const std::int64_t index = settings->get_int(app::setting::language, 0);
    if (index >= 0) {
        static_cast<void>(table->use_language(static_cast<std::size_t>(index)));
    }
}

} // namespace ge::mod::settings
