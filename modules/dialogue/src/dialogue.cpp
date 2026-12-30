#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/text.hpp"
#include "ge/app/time.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/dialogue/dialogue.gen.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/ui/ui.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iterator>
#include <optional>
#include <string>
#include <vector>

namespace ge::mod::dialogue {

namespace {

constexpr std::uint32_t none = 4294967295U;
constexpr std::uint32_t closed_state = 0U;
constexpr std::uint32_t writing = 1U;
constexpr std::uint32_t waiting = 2U;
constexpr std::uint32_t choosing = 3U;

constexpr std::uint32_t busy_ignores = 0U;
constexpr std::uint32_t busy_cuts_in = 2U;

/// How many lines a Conversation may pass over in a tick: talks that lead to each other without
/// ever saying anything end there instead of going round for ever.
constexpr int most_steps = 256;

const app::FieldEntry* field_of(const app::FieldTable* table, std::uint32_t index) {
    if (table == nullptr || index >= table->entries.size()) {
        return nullptr;
    }
    const app::FieldEntry& entry = table->entries[index];
    return entry.component == nullptr ? nullptr : &entry;
}

double number(const ecs::World& world, ecs::Entity entity, const app::FieldEntry& field) {
    if (field.component->read == nullptr || !world.is_alive(entity)) {
        return 0.0;
    }
    const auto value = field.component->read(world, entity, field.field);
    return value ? app::scalar_as<double>(*value) : 0.0;
}

/// What the systems of a tick look things up in.
struct Desk {
    ecs::World* world;
    tag::Tagged tags;
    const app::FieldTable* fields;
    const app::ActionNames* names;
    app::Actions* actions;
    const app::TextTable* texts;
    ecs::Entity oldest; ///< The Conversation of those that name none.

    explicit Desk(ecs::World& where)
        : world(&where), tags(where), fields(where.resource<app::FieldTable>()),
          names(where.resource<app::ActionNames>()), actions(where.resource<app::Actions>()),
          texts(where.resource<app::TextTable>()) {
        world->each<const Conversation>([this](ecs::Entity entity, const Conversation&) {
            if (oldest.is_null()) {
                oldest = entity;
            }
        });
    }

    /// The entity of the Conversation a component names.
    [[nodiscard]] ecs::Entity conversation(std::uint32_t on) const {
        return on == none ? oldest : tags.find(on);
    }

    [[nodiscard]] bool pressed(std::uint32_t action) const {
        return names != nullptr && actions != nullptr && action < names->names.size() &&
               actions->pressed(names->names[action]);
    }

    void raise(std::uint32_t action) const {
        if (names != nullptr && actions != nullptr && action < names->names.size()) {
            actions->raise(names->names[action]);
        }
    }

    [[nodiscard]] bool works(ecs::Entity entity) const {
        return !world->has<transform2d::Disabled>(entity);
    }

    /// Whether the Condition of an entity holds; one without a Condition always does.
    [[nodiscard]] bool holds(ecs::Entity entity) const {
        const auto* condition = world->get<Condition>(entity);
        const app::FieldEntry* field =
            condition == nullptr ? nullptr : field_of(fields, condition->field);
        if (field == nullptr) {
            return true;
        }
        const ecs::Entity source =
            condition->source == none ? entity : tags.find(condition->source);
        const double value = number(*world, source, *field);
        return value >= static_cast<double>(condition->min) &&
               value <= static_cast<double>(condition->max);
    }

    /// Makes the Effect of an entity, when it has one.
    void make_effect(ecs::Entity entity) const {
        const auto* found = world->get<Effect>(entity);
        if (found == nullptr) {
            return;
        }
        const Effect effect = *found; // the number may be one of its own
        const app::FieldEntry* field = field_of(fields, effect.field);
        const ecs::Entity target = effect.source == none ? entity : tags.find(effect.source);
        if (field == nullptr || field->component->write == nullptr || !world->is_alive(target)) {
            return;
        }
        const auto by = static_cast<double>(effect.value);
        const double next = effect.add ? number(*world, target, *field) + by : by;
        static_cast<void>(field->component->write(*world, target, field->field, app::Scalar{next}));
    }

    /// The letters of a text, as a text2d.Text counts them: without the ends of lines.
    [[nodiscard]] std::u32string letters(std::uint32_t text) const {
        if (texts == nullptr || text >= texts->texts.size()) {
            return {};
        }
        std::u32string found = app::decode_utf8(texts->texts[text]);
        std::erase(found, U'\n');
        return found;
    }
};

/// Whether a Line or a Choice counts now.
template <typename Kind>
bool counts(const Desk& desk, ecs::Entity entity) {
    const Kind& item = *desk.world->get<Kind>(entity);
    return !(item.once && item.times > 0U) && desk.works(entity) && desk.holds(entity);
}

/// The Lines or the Choices of a talk in their order (the oldest first of the same number).
template <typename Kind>
std::vector<ecs::Entity> of_talk(const Desk& desk, std::uint32_t talk) {
    std::vector<ecs::Entity> found;
    desk.world->each<const Kind>([&found, talk](ecs::Entity entity, const Kind& item) {
        if (item.talk == talk) {
            found.push_back(entity);
        }
    });
    std::ranges::stable_sort(found, [&desk](ecs::Entity a, ecs::Entity b) {
        return desk.world->get<Kind>(a)->order < desk.world->get<Kind>(b)->order;
    });
    return found;
}

/// The answers that can be chosen now.
std::vector<ecs::Entity> offered(const Desk& desk, std::uint32_t talk) {
    std::vector<ecs::Entity> found = of_talk<Choice>(desk, talk);
    std::erase_if(found, [&desk](ecs::Entity entity) { return !counts<Choice>(desk, entity); });
    return found;
}

/// The line of a talk that comes after `after` (null: the first), or the null entity.
ecs::Entity next_line(const Desk& desk, std::uint32_t talk, ecs::Entity after) {
    const std::vector<ecs::Entity> lines = of_talk<Line>(desk, talk);
    auto at = std::ranges::find(lines, after);
    at = at == lines.end() ? lines.begin() : std::next(at);
    const auto found = std::find_if(
        at, lines.end(), [&desk](ecs::Entity entity) { return counts<Line>(desk, entity); });
    return found == lines.end() ? ecs::Entity{} : *found;
}

void close(const Desk& desk, Conversation& talk) {
    talk.open = false;
    talk.state = closed_state;
    talk.talk = none;
    talk.speaker = none;
    talk.line = 0U;
    talk.letters = 0.0F;
    talk.rest = 0.0F;
    talk.waited = 0.0F;
    talk.choices = 0U;
    desk.raise(talk.closed);
}

/// Says a line: counts it, raises its action and makes its effect.
void say(const Desk& desk, ecs::Entity entity) {
    auto* line = desk.world->get<Line>(entity);
    line->times += 1U;
    const std::uint32_t action = line->action;
    desk.make_effect(entity);
    desk.raise(action);
}

void begin(const Desk& desk, Conversation& talk, ecs::Entity entity) {
    const Line& line = *desk.world->get<Line>(entity);
    talk.line = entity.to_link();
    talk.talk = line.talk;
    talk.speaker = line.speaker;
    talk.state = writing;
    talk.letters = 0.0F;
    talk.rest = 0.0F;
    talk.waited = 0.0F;
    talk.choices = 0U;
}

/// Offers the answers of the talk, the focus of their menu on the first of them.
bool offer(const Desk& desk, Conversation& talk, ecs::Entity conversation) {
    const std::vector<ecs::Entity> choices = offered(desk, talk.talk);
    if (choices.empty()) {
        return false;
    }
    talk.state = choosing;
    talk.choices = static_cast<std::uint32_t>(choices.size());
    desk.world->each<const ChoiceRow, const ui::Button>(
        [&](ecs::Entity, const ChoiceRow& row, const ui::Button& button) {
            if (row.row != 0U || desk.conversation(row.on) != conversation) {
                return;
            }
            desk.world->each<ui::Menu>([&button](ecs::Entity, ui::Menu& menu) {
                if (menu.group == button.menu) {
                    menu.focused = button.order;
                }
            });
        });
    return true;
}

/// Goes on from the line said: to the next one that is shown (saying those without a text on
/// the way), to the answers, or to the end. With `skipping`, the lines shown are passed too.
void go_on(const Desk& desk, Conversation& talk, ecs::Entity conversation, ecs::Entity from,
           std::uint32_t to, bool skipping) {
    talk.talk = to == none ? talk.talk : to;
    ecs::Entity at = to == none ? from : ecs::Entity{};
    for (int step = 0; step < most_steps; ++step) {
        const ecs::Entity next = next_line(desk, talk.talk, at);
        if (next.is_null()) {
            if (!offer(desk, talk, conversation)) {
                close(desk, talk);
            }
            return;
        }
        const Line line = *desk.world->get<Line>(next);
        say(desk, next);
        if (line.text != none) {
            begin(desk, talk, next);
            if (!skipping) {
                return;
            }
        }
        at = next;
        if (line.to != none) {
            talk.talk = line.to;
            at = ecs::Entity{};
        }
    }
    close(desk, talk);
}

void open(const Desk& desk, Conversation& talk, ecs::Entity conversation, std::uint32_t with) {
    const bool was_open = talk.open;
    talk.open = true;
    talk.times += 1U;
    talk.talk = with;
    talk.line = 0U;
    talk.speaker = none;
    if (!was_open) {
        desk.raise(talk.opened);
    }
    go_on(desk, talk, conversation, ecs::Entity{}, with, false);
}

/// How long the voice rests after a letter, as a share of the breath: at the end of a sentence
/// and, for half as long, at a comma.
float rest_after(const std::u32string& words, std::size_t at) {
    const bool ends = at + 1U >= words.size() || words[at + 1U] == U' ';
    if (!ends || at + 1U >= words.size()) {
        return 0.0F;
    }
    switch (words[at]) {
    case U'.':
    case U'!':
    case U'?':
    case U'\u2026':
        return 1.0F;
    case U',':
    case U';':
    case U':':
        return 0.5F;
    default:
        return 0.0F;
    }
}

const Speaker* speaker_of(const Desk& desk, std::uint32_t id) {
    const Speaker* found = nullptr;
    if (id != none) {
        desk.world->each<const Speaker>([&found, id](ecs::Entity, const Speaker& speaker) {
            if (found == nullptr && speaker.id == id) {
                found = &speaker;
            }
        });
    }
    return found;
}

/// Lets the voice of who speaks be heard when, among the first `now` letters, one more group of
/// `every` was finished since there were `before`.
void murmur(const Desk& desk, std::uint32_t speaker, const std::u32string& words,
            std::size_t before, std::size_t now) {
    const Speaker* who = speaker_of(desk, speaker);
    if (who == nullptr || who->voice == none) {
        return;
    }
    const auto spoken = [&words](std::size_t count) {
        return std::count_if(words.begin(), words.begin() + static_cast<std::ptrdiff_t>(count),
                             [](char32_t letter) { return letter != U' '; });
    };
    const auto every = static_cast<std::ptrdiff_t>(std::max<std::uint32_t>(who->every, 1U));
    // The first letter is heard, then one in every.
    if ((spoken(now) + every - 1) / every > (spoken(before) + every - 1) / every) {
        desk.raise(who->voice);
    }
}

/// Writes a little more of the line; true once it is all there.
bool write(const Desk& desk, Conversation& talk, float seconds) {
    const auto* line = desk.world->get<Line>(ecs::Entity::from_link(talk.line));
    const std::u32string words = line == nullptr ? std::u32string{} : desk.letters(line->text);
    if (talk.speed <= 0.0F) {
        talk.letters = static_cast<float>(words.size());
        return true;
    }
    if (talk.rest > 0.0F) {
        talk.rest -= seconds;
        return false;
    }
    const auto before = static_cast<std::size_t>(std::max(talk.letters, 0.0F));
    talk.letters += talk.speed * seconds;
    const std::size_t now =
        std::min(static_cast<std::size_t>(std::max(talk.letters, 0.0F)), words.size());
    for (std::size_t at = before; at < now; ++at) {
        if (const float rest = rest_after(words, at) * talk.breath; rest > 0.0F) {
            talk.rest = rest;
            talk.letters = static_cast<float>(at + 1U);
            murmur(desk, talk.speaker, words, before, at + 1U);
            return false;
        }
    }
    murmur(desk, talk.speaker, words, std::min(before, words.size()), now);
    if (now < words.size()) {
        return false;
    }
    talk.letters = static_cast<float>(words.size());
    return true;
}

/// The answer taken this tick, or the null entity.
ecs::Entity taken(const Desk& desk, const Conversation& talk, ecs::Entity conversation) {
    std::optional<std::uint32_t> row;
    desk.world->each<const ChoiceRow>([&](ecs::Entity entity, const ChoiceRow& item) {
        const auto* button = desk.world->get<ui::Button>(entity);
        if (!row && desk.conversation(item.on) == conversation &&
            (desk.pressed(item.action) || (button != nullptr && button->pressed))) {
            row = item.row;
        }
    });
    if (!row) {
        return ecs::Entity{};
    }
    const std::vector<ecs::Entity> choices = offered(desk, talk.talk);
    return *row < choices.size() ? choices[*row] : ecs::Entity{};
}

void take(const Desk& desk, Conversation& talk, ecs::Entity conversation, ecs::Entity answer) {
    auto* choice = desk.world->get<Choice>(answer);
    choice->times += 1U;
    const Choice copy = *choice;
    desk.make_effect(answer);
    desk.raise(copy.action);
    if (copy.to == none) {
        close(desk, talk);
    } else {
        go_on(desk, talk, conversation, ecs::Entity{}, copy.to, false);
    }
}

/// The line is written: on to the answers as soon as there is nothing more to say, else on to
/// the next line when it is asked for or has been held long enough.
void wait(const Desk& desk, Conversation& talk, ecs::Entity conversation, float seconds) {
    const ecs::Entity said = ecs::Entity::from_link(talk.line);
    const auto* line = desk.world->get<Line>(said);
    talk.waited += seconds;
    if (line == nullptr) { // the line is gone, its scene with it
        close(desk, talk);
        return;
    }
    const std::uint32_t to = line->to;
    if (to == none && next_line(desk, talk.talk, said).is_null() &&
        offer(desk, talk, conversation)) {
        return;
    }
    const bool held = line->hold > 0.0F && talk.waited >= line->hold;
    if (held || desk.pressed(talk.advance)) {
        go_on(desk, talk, conversation, said, to, false);
    }
}

void run(const Desk& desk, Conversation& talk, ecs::Entity conversation, float seconds) {
    if (talk.state != choosing && desk.pressed(talk.skip)) {
        const ecs::Entity said = ecs::Entity::from_link(talk.line);
        const auto* line = desk.world->get<Line>(said);
        go_on(desk, talk, conversation, said, line == nullptr ? none : line->to, true);
        return;
    }
    switch (talk.state) {
    case writing:
        if (desk.pressed(talk.advance)) {
            const auto* line = desk.world->get<Line>(ecs::Entity::from_link(talk.line));
            talk.letters =
                line == nullptr ? 0.0F : static_cast<float>(desk.letters(line->text).size());
            talk.state = waiting;
        } else if (write(desk, talk, seconds)) {
            talk.state = waiting;
        }
        return;
    case waiting:
        wait(desk, talk, conversation, seconds);
        return;
    case choosing:
        if (const ecs::Entity answer = taken(desk, talk, conversation); !answer.is_null()) {
            take(desk, talk, conversation, answer);
        }
        return;
    default:
        return;
    }
}

/// The Start to take now for a Conversation: of those called (by their action, or waiting for
/// their turn), the first by priority whose Condition holds. A Conversation that `was_open` as
/// the tick began takes only what cuts in: what waits opens a tick after it closed, so that
/// whoever follows opened and closed sees them one after the other.
ecs::Entity called(const Desk& desk, ecs::Entity conversation, bool was_open, bool is_open) {
    ecs::Entity best;
    desk.world->each<Start>([&](ecs::Entity entity, Start& start) {
        const bool now = desk.pressed(start.action);
        const bool wanted = now || start.waiting;
        if (!wanted || desk.conversation(start.on) != conversation || !desk.works(entity) ||
            (start.once && start.times > 0U) || !desk.holds(entity)) {
            return;
        }
        const bool cuts_in = now && start.busy == busy_cuts_in;
        if (was_open && (!is_open || !cuts_in)) {
            start.waiting = start.waiting || start.busy != busy_ignores;
            return;
        }
        if (best.is_null() || start.priority > desk.world->get<Start>(best)->priority) {
            best = entity;
        }
    });
    return best;
}

/// Whether the Conversation a talk leaves the floor to is open.
bool yields(const Desk& desk, const Conversation& talk) {
    const auto* other = talk.yields_to == none
                            ? nullptr
                            : desk.world->get<Conversation>(desk.tags.find(talk.yields_to));
    return other != nullptr && other != &talk && other->open;
}

} // namespace

void step(ecs::World& world) {
    const auto* time = world.resource<app::Time>();
    const Desk desk(world);
    world.each<Conversation>([&](ecs::Entity entity, Conversation& talk) {
        if (!desk.works(entity) || (time->paused && !talk.in_pause)) {
            return;
        }
        const bool silent = yields(desk, talk);
        const bool was_open = talk.open || silent;
        if (silent && talk.open) {
            close(desk, talk);
        } else if (!silent && talk.open) {
            run(desk, talk, entity, time->fixed_delta);
        }
        const ecs::Entity start = called(desk, entity, was_open, talk.open);
        if (!start.is_null()) {
            auto& chosen = *world.get<Start>(start);
            chosen.waiting = false;
            chosen.times += 1U;
            open(desk, talk, entity, chosen.talk);
        }
    });
}

namespace {

/// Shows or hides an entity.
void show_entity(ecs::World& world, ecs::Entity entity, bool shown) {
    auto* commands = world.resource<ecs::Commands>();
    const bool hidden = world.has<transform2d::Hidden>(entity);
    if (shown && hidden) {
        commands->remove<transform2d::Hidden>(entity);
    } else if (!shown && !hidden) {
        commands->insert(entity, transform2d::Hidden{});
    }
}

/// The Conversation an entity shows.
const Conversation* shown_by(const Desk& desk, std::uint32_t on) {
    const ecs::Entity entity = desk.conversation(on);
    return entity.is_null() ? nullptr : desk.world->get<Conversation>(entity);
}

void show_line(const Desk& desk) {
    desk.world->each<const Said, text2d::Text>(
        [&](ecs::Entity, const Said& said, text2d::Text& text) {
            const Conversation* talk = shown_by(desk, said.on);
            const auto* line = talk == nullptr || !talk->open
                                   ? nullptr
                                   : desk.world->get<Line>(ecs::Entity::from_link(talk->line));
            text.string = line == nullptr ? none : line->text;
            text.letters = talk != nullptr && talk->state == writing ? talk->letters : -1.0F;
        });
}

void show_speaker(const Desk& desk) {
    desk.world->each<const SpeakerName, text2d::Text>(
        [&](ecs::Entity, const SpeakerName& name, text2d::Text& text) {
            const Conversation* talk = shown_by(desk, name.on);
            const Speaker* who = talk == nullptr ? nullptr : speaker_of(desk, talk->speaker);
            text.string = who == nullptr ? none : who->name;
            if (who != nullptr) {
                text.red = who->red;
                text.green = who->green;
                text.blue = who->blue;
            }
        });
    desk.world->each<const SpeakerFace>([&](ecs::Entity entity, const SpeakerFace& face) {
        const Conversation* talk = shown_by(desk, face.on);
        const Speaker* who = talk == nullptr ? nullptr : speaker_of(desk, talk->speaker);
        std::uint32_t cell = none;
        if (who != nullptr) {
            const auto* line = desk.world->get<Line>(ecs::Entity::from_link(talk->line));
            cell = line == nullptr || line->face == none ? who->face : line->face;
        }
        show_entity(*desk.world, entity, cell != none);
        auto* sprite = desk.world->get<sprite2d::Sprite>(entity);
        if (cell != none && sprite != nullptr) {
            sprite->frame = cell;
        }
    });
}

void show_choices(const Desk& desk) {
    desk.world->each<const ChoiceRow>([&](ecs::Entity entity, const ChoiceRow& row) {
        const Conversation* talk = shown_by(desk, row.on);
        const std::vector<ecs::Entity> choices = talk != nullptr && talk->state == choosing
                                                     ? offered(desk, talk->talk)
                                                     : std::vector<ecs::Entity>{};
        const bool there = row.row < choices.size();
        show_entity(*desk.world, entity, there);
        if (auto* button = desk.world->get<ui::Button>(entity); button != nullptr) {
            button->enabled = there;
        }
        if (auto* text = desk.world->get<text2d::Text>(entity); text != nullptr) {
            text->string = there ? desk.world->get<Choice>(choices[row.row])->text : none;
        }
    });
}

} // namespace

void show(ecs::World& world) {
    const Desk desk(world);
    show_line(desk);
    show_speaker(desk);
    show_choices(desk);
    world.each<const ShownWhile>([&](ecs::Entity entity, const ShownWhile& shown) {
        const Conversation* talk = shown_by(desk, shown.on);
        const std::uint32_t state = talk == nullptr ? closed_state : talk->state;
        show_entity(world, entity,
                    (state == writing && shown.writing) || (state == waiting && shown.waiting) ||
                        (state == choosing && shown.choosing));
    });
}

} // namespace ge::mod::dialogue
