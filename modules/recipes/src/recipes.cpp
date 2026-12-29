#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/ecs/commands.hpp"
#include "ge/mod/recipes/recipes.gen.hpp"
#include "ge/mod/reserve/stock.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/ui/ui.gen.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace ge::mod::recipes {

namespace {

constexpr std::uint32_t none = 0xFFFFFFFFU;
constexpr std::uint32_t endless = 0xFFFFFFFFU;

// The states of a Recipe.
constexpr std::uint32_t unknown = 0;
constexpr std::uint32_t known = 1;
constexpr std::uint32_t made = 2;

// What a Show is of.
constexpr std::uint32_t of_slot = 0;
constexpr std::uint32_t of_selected = 1;
constexpr std::uint32_t of_followed = 2;
constexpr std::uint32_t of_category = 3;

// What it shows (0, nothing but itself, writes nothing).
constexpr std::uint32_t shows_title = 1;
constexpr std::uint32_t shows_text = 2;
constexpr std::uint32_t shows_picture = 3;
constexpr std::uint32_t shows_need = 4;
constexpr std::uint32_t shows_have = 5;
constexpr std::uint32_t shows_times = 6;
constexpr std::uint32_t shows_leaf = 7;
constexpr std::uint32_t shows_opening = 8;

// When it shows it.
constexpr std::uint32_t when_known = 1;
constexpr std::uint32_t when_unknown = 2;
constexpr std::uint32_t when_made = 3;
constexpr std::uint32_t when_craftable = 4;
constexpr std::uint32_t when_followable = 5;
constexpr std::uint32_t when_followed = 6;
constexpr std::uint32_t when_enough = 7;
constexpr std::uint32_t when_lacking = 8;
constexpr std::uint32_t when_selected = 9;
constexpr std::uint32_t when_spent = 10;
constexpr std::uint32_t when_leaf_before = 11;
constexpr std::uint32_t when_leaf_after = 12;
constexpr std::uint32_t when_leaves = 13;
constexpr std::uint32_t when_opening = 14;

/// What a float sum of amounts may be short by.
constexpr float slack = 0.001F;

struct Output {
    app::Actions* actions = nullptr;
    const app::ActionNames* names = nullptr;

    [[nodiscard]] bool knows(std::uint32_t action) const {
        return actions != nullptr && names != nullptr &&
               static_cast<std::size_t>(action) < names->names.size();
    }
    [[nodiscard]] bool pressed(std::uint32_t action) const {
        return knows(action) && actions->pressed(names->names[action]);
    }
    [[nodiscard]] bool down(std::uint32_t action) const {
        return knows(action) && actions->down(names->names[action]);
    }
    void raise(std::uint32_t action) const {
        if (knows(action)) {
            actions->raise(names->names[action]);
        }
    }
};

Output output_of(ecs::World& world) {
    return {world.resource<app::Actions>(), world.resource<app::ActionNames>()};
}

struct Line {
    ecs::Entity entity;
    std::uint32_t order = 0;
};

/// The Ingredients of a Recipe (those on it and on what belongs to it), in their order.
std::vector<ecs::Entity> ingredients_of(ecs::World& world, ecs::Entity recipe) {
    std::vector<Line> lines;
    world.each<const Ingredient>([&](ecs::Entity entity, const Ingredient& ingredient) {
        const auto* owner = world.get<transform2d::Owner>(entity);
        const bool its = entity == recipe || (!world.has<Recipe>(entity) && owner != nullptr &&
                                              owner->entity == recipe.to_link());
        if (its) {
            lines.push_back({entity, ingredient.order});
        }
    });
    std::ranges::stable_sort(lines, {}, &Line::order);
    std::vector<ecs::Entity> found;
    found.reserve(lines.size());
    for (const Line& line : lines) {
        found.push_back(line.entity);
    }
    return found;
}

/// Where an Ingredient is counted: the stocks that serve the maker, or (with from) those of one
/// entity and no other.
struct Where {
    ecs::Entity by;
    bool only = false;
};

Where where_of(ecs::World& world, const Ingredient& ingredient, ecs::Entity maker) {
    return ingredient.from == none ? Where{maker, false}
                                   : Where{tag::find(world, ingredient.from), true};
}

/// The Reserve of a kind there; null when there is none.
reserve::Reserve* stock_at(ecs::World& world, std::uint32_t kind, Where where) {
    if (where.only && where.by.is_null()) {
        return nullptr;
    }
    const reserve::detail::Found found = reserve::detail::find_stock(world, kind, where.by);
    const bool its = !where.only || (found.stock != nullptr &&
                                     (found.entity == where.by ||
                                      reserve::detail::owner_of(world, found.entity) == where.by));
    return its ? found.stock : nullptr;
}

/// What there is of a kind there: what is above the floor of its Reserve.
float above_floor(ecs::World& world, std::uint32_t kind, Where where) {
    const reserve::Reserve* stock = stock_at(world, kind, where);
    return stock == nullptr ? 0.0F : std::max(stock->amount - stock->floor, 0.0F);
}

/// What an Ingredient has: its kind, and all that Counts as it.
float had(ecs::World& world, const Ingredient& ingredient, ecs::Entity maker) {
    const Where where = where_of(world, ingredient, maker);
    float sum = above_floor(world, ingredient.kind, where);
    std::vector<Counts> counted; // (listed first: a Reserve is looked for through the world)
    world.each<const Counts>([&](ecs::Entity, const Counts& counts) {
        if (counts.as == ingredient.kind && counts.kind != ingredient.kind) {
            counted.push_back(counts);
        }
    });
    for (const Counts& counts : counted) {
        sum += counts.worth * above_floor(world, counts.kind, where);
    }
    return sum;
}

/// Whether everything the lines ask for now is there (two lines of a kind, counted at the same
/// place, add up).
bool all_there(ecs::World& world, const std::vector<ecs::Entity>& lines, ecs::Entity maker) {
    return std::ranges::all_of(lines, [&](ecs::Entity line) {
        const Ingredient& asked = *world.get<Ingredient>(line);
        if (asked.later) {
            return true;
        }
        float need = 0.0F;
        for (const ecs::Entity other : lines) {
            const Ingredient& ingredient = *world.get<Ingredient>(other);
            need += ingredient.kind == asked.kind && ingredient.from == asked.from && !ingredient.later
                        ? ingredient.amount
                        : 0.0F;
        }
        return had(world, asked, maker) + slack >= need;
    });
}

/// Whether what making it gives has somewhere to go.
bool room_for(ecs::World& world, const Recipe& recipe, ecs::Entity maker) {
    if (recipe.gives == none) {
        return true;
    }
    // Up to the stock's max, and to what a Load still lets in.
    return reserve::stock_of(world, recipe.gives, maker) != nullptr &&
           reserve::room_of(world, recipe.gives, maker) + slack >= recipe.gives_amount;
}

bool can_make(ecs::World& world, const Recipe& recipe, const std::vector<ecs::Entity>& lines,
              ecs::Entity maker) {
    return recipe.state != unknown && recipe.left != 0U && room_for(world, recipe, maker) &&
           all_there(world, lines, maker);
}

/// The thing is there: it counts as made.
void finish(Recipe& recipe) {
    recipe.state = made;
    recipe.times += 1U;
    recipe.left -= recipe.left == endless ? 0U : 1U;
}

struct Entry {
    ecs::Entity entity;
    std::uint32_t order = 0;
};

/// The recipes of a category of a book, in their order.
std::vector<ecs::Entity> in_category(ecs::World& world, std::uint32_t book,
                                     std::uint32_t category) {
    std::vector<Entry> entries;
    world.each<const Recipe>([&](ecs::Entity entity, const Recipe& recipe) {
        if (recipe.book == book && recipe.category == category) {
            entries.push_back({entity, recipe.order});
        }
    });
    std::ranges::stable_sort(entries, {}, &Entry::order);
    std::vector<ecs::Entity> found;
    found.reserve(entries.size());
    for (const Entry& entry : entries) {
        found.push_back(entry.entity);
    }
    return found;
}

/// The categories of a book that have a recipe, from the first to the last.
std::vector<std::uint32_t> categories_of(ecs::World& world, std::uint32_t book) {
    std::vector<std::uint32_t> found;
    world.each<const Recipe>([&](ecs::Entity, const Recipe& recipe) {
        if (recipe.book == book) {
            found.push_back(recipe.category);
        }
    });
    std::ranges::sort(found);
    const auto [first, last] = std::ranges::unique(found);
    found.erase(first, last);
    return found;
}

/// Whether a category has a recipe that is known.
bool knows_some(ecs::World& world, std::uint32_t book, std::uint32_t category) {
    bool some = false;
    world.each<const Recipe>([&](ecs::Entity, const Recipe& recipe) {
        some =
            some || (recipe.book == book && recipe.category == category && recipe.state != unknown);
    });
    return some;
}

/// The categories one can turn to: those with a recipe, less those whose Tab waits for one to be
/// known.
std::vector<std::uint32_t> open_categories(ecs::World& world, std::uint32_t book) {
    std::vector<std::uint32_t> found = categories_of(world, book);
    world.each<const Tab>([&](ecs::Entity, const Tab& tab) {
        if (tab.book == book && tab.known && !knows_some(world, book, tab.category)) {
            std::erase(found, tab.category);
        }
    });
    return found;
}

/// How many leaves the recipes of a category take.
std::uint32_t leaves_of(const Book& book, std::size_t recipes) {
    const auto many = static_cast<std::uint32_t>(recipes);
    return book.places == 0U ? 1U : std::max((many + book.places - 1U) / book.places, 1U);
}

/// The recipes on the leaf shown (all of the category without places).
std::vector<ecs::Entity> on_leaf(ecs::World& world, const Book& book) {
    std::vector<ecs::Entity> all = in_category(world, book.book, book.category);
    if (book.places == 0U) {
        return all;
    }
    const std::size_t first =
        std::min(static_cast<std::size_t>(book.leaf) * book.places, all.size());
    const std::size_t last = std::min(first + book.places, all.size());
    return {all.begin() + static_cast<std::ptrdiff_t>(first),
            all.begin() + static_cast<std::ptrdiff_t>(last)};
}

/// The Recipe a link names, when it is alive.
ecs::Entity recipe_at(const ecs::World& world, std::uint64_t link) {
    const ecs::Entity entity = ecs::Entity::from_link(link);
    return link != 0U && world.is_alive(entity) && world.has<Recipe>(entity) ? entity
                                                                             : ecs::Entity{};
}

/// The Books there are: of each book, the oldest one.
std::vector<ecs::Entity> books(ecs::World& world) {
    std::vector<ecs::Entity> found;
    std::vector<std::uint32_t> seen;
    world.each<const Book>([&](ecs::Entity entity, const Book& book) {
        if (std::ranges::find(seen, book.book) == seen.end()) {
            seen.push_back(book.book);
            found.push_back(entity);
        }
    });
    return found;
}

void open_or_close(Book& book, const Output& out) {
    const bool toggled = out.pressed(book.open_action);
    if (!book.open && toggled) {
        book.open = true;
        out.raise(book.opened_action);
    } else if (book.open && (toggled || out.pressed(book.close_action))) {
        book.open = false;
        out.raise(book.closed_action);
    }
}

/// Carries on the opening or the closing of a book, by one tick.
void unfold(const ecs::World& world, Book& book) {
    const auto* time = world.resource<app::Time>();
    const float whole = book.open ? book.opening : book.opening * 0.5F;
    if (time == nullptr || whole <= 0.0F) {
        book.opened = book.open ? 1.0F : 0.0F;
        return;
    }
    const float part = time->fixed_delta / whole;
    book.opened = std::clamp(book.opened + (book.open ? part : -part), 0.0F, 1.0F);
}

/// Where a book is asked to open: a category, and which of its leaves.
struct Place {
    std::uint32_t category = 0;
    std::uint32_t leaf = 0;
};

/// The place asked for by a Tab or by next and previous; the one shown when none is.
Place asked_place(ecs::World& world, const Book& book, const Output& out) {
    std::uint32_t category = book.category;
    world.each<const Tab>([&](ecs::Entity entity, const Tab& tab) {
        const auto* button = world.get<ui::Button>(entity);
        if (tab.book == book.book &&
            ((button != nullptr && button->pressed) || out.pressed(tab.action))) {
            category = tab.category;
        }
    });
    const int step = (out.pressed(book.next) ? 1 : 0) - (out.pressed(book.previous) ? 1 : 0);
    const std::vector<std::uint32_t> all = open_categories(world, book.book);
    const std::uint32_t leaves =
        leaves_of(book, in_category(world, book.book, book.category).size());
    std::uint32_t leaf = category == book.category ? std::min(book.leaf, leaves - 1U) : 0U;
    const bool turns = step > 0 ? leaf + 1U < leaves : leaf > 0U;
    if (step != 0 && category == book.category && turns) {
        leaf = step > 0 ? leaf + 1U : leaf - 1U;
    } else if (step != 0 && !all.empty()) {
        const auto at = std::ranges::find(all, category);
        const std::size_t index = at == all.end() ? 0U : static_cast<std::size_t>(at - all.begin());
        const std::size_t count = all.size();
        category =
            all[(index + count + static_cast<std::size_t>(step + static_cast<int>(count))) % count];
        // Back from the first leaf of one, to the last of the one before.
        leaf = step > 0 ? 0U : leaves_of(book, in_category(world, book.book, category).size()) - 1U;
    }
    return {category, leaf};
}

/// Selects what a Slot asks for; else keeps a recipe of the category selected.
void select(ecs::World& world, Book& book, const Output& out) {
    const std::vector<ecs::Entity> shown = on_leaf(world, book);
    world.each<const Slot>([&](ecs::Entity entity, const Slot& slot) {
        if (slot.except == book.category) {
            return;
        }
        const auto* button = world.get<ui::Button>(entity);
        const bool asked =
            (button != nullptr && (button->pressed || (slot.on_focus && button->focused))) ||
            out.pressed(slot.action);
        if (slot.book == book.book && slot.index < shown.size() && asked) {
            book.selected = shown[slot.index].to_link();
        }
    });
    const ecs::Entity selected = recipe_at(world, book.selected);
    if (std::ranges::find(shown, selected) == shown.end()) {
        book.selected = shown.empty() ? 0U : shown.front().to_link();
    }
}

void unfollow(Book& book) {
    book.followed = 0U;
    book.ready = false;
}

/// Takes what the recipe asks for and makes it, or starts it (done_by).
void pay(ecs::World& world, ecs::Entity maker, Book& book, ecs::Entity entity,
         const std::vector<ecs::Entity>& lines, const Output& out) {
    Recipe& recipe = *world.get<Recipe>(entity);
    for (const ecs::Entity line : lines) {
        const Ingredient& ingredient = *world.get<Ingredient>(line);
        reserve::Reserve* stock =
            stock_at(world, ingredient.kind, where_of(world, ingredient, maker));
        if (!ingredient.keep && !ingredient.later && stock != nullptr) {
            stock->amount -= std::clamp(stock->amount - stock->floor, 0.0F, ingredient.amount);
        }
    }
    if (recipe.gives != none) {
        reserve::give(world, recipe.gives, recipe.gives_amount, maker);
    }
    if (recipe.done_by == none) {
        finish(recipe);
    }
    recipe.pending += 1U;
    out.raise(book.crafted_action);
    if (recipe.done_by == none && book.followed == entity.to_link()) {
        unfollow(book);
    }
}

/// Makes the recipe, or begins it when it takes time.
void make(ecs::World& world, ecs::Entity maker, Book& book, ecs::Entity entity, const Output& out) {
    Recipe& recipe = *world.get<Recipe>(entity);
    const std::vector<ecs::Entity> lines = ingredients_of(world, entity);
    if (!recipe_at(world, book.making).is_null() || !can_make(world, recipe, lines, maker)) {
        out.raise(recipe.refused_action);
        return;
    }
    if (recipe.ticks > 0U) {
        book.making = entity.to_link();
        recipe.elapsed = 0U;
    } else {
        pay(world, maker, book, entity, lines, out);
    }
    if (recipe.closes && book.open) {
        book.open = false;
        out.raise(book.closed_action);
    }
}

/// Gives up what is being made: nothing was taken yet.
void give_up(ecs::World& world, Book& book, const Output& out) {
    const ecs::Entity entity = recipe_at(world, book.making);
    book.making = 0U;
    if (entity.is_null()) {
        return;
    }
    Recipe& recipe = *world.get<Recipe>(entity);
    if (recipe.elapsed > 0U) { // (what has not begun yet has nothing to stop)
        out.raise(recipe.stopped_action);
    }
    recipe.elapsed = 0U;
}

/// One tick more of what is being made.
void work_on(ecs::World& world, ecs::Entity maker, Book& book, const Output& out) {
    const ecs::Entity entity = recipe_at(world, book.making);
    if (entity.is_null()) {
        book.making = 0U;
        return;
    }
    Recipe& recipe = *world.get<Recipe>(entity);
    if (recipe.elapsed == 0U) {
        out.raise(recipe.started_action);
    }
    recipe.elapsed += 1U;
    if (recipe.elapsed <= recipe.ticks) {
        return;
    }
    const std::vector<ecs::Entity> lines = ingredients_of(world, entity);
    if (can_make(world, recipe, lines, maker)) {
        book.making = 0U;
        recipe.elapsed = recipe.ticks; // (until its action is heard: put_down)
        pay(world, maker, book, entity, lines, out);
    } else {
        give_up(world, book, out);
        out.raise(recipe.refused_action);
    }
}

void step(ecs::World& world, ecs::Entity maker, Book& book, const Output& out) {
    if (out.pressed(book.unfollow)) {
        unfollow(book);
    }
    const bool was_open = book.open;
    open_or_close(book, out);
    if (!book.open) {
        return;
    }
    const Place place = asked_place(world, book, out);
    if (place.category != book.category || place.leaf != book.leaf) {
        book.category = place.category;
        book.leaf = place.leaf;
        book.selected = 0U;
    }
    book.leaves = leaves_of(book, in_category(world, book.book, book.category).size());
    select(world, book, out);
    const ecs::Entity selected = recipe_at(world, book.selected);
    if (!was_open || selected.is_null()) {
        return;
    }
    if (out.pressed(book.craft)) {
        make(world, maker, book, selected, out);
    } else if (out.pressed(book.follow)) {
        const Recipe& recipe = *world.get<Recipe>(selected);
        if (recipe.state != unknown && recipe.left != 0U) {
            book.followed = selected.to_link();
            book.ready = false;
        }
    }
}

/// Whether the recipe a chain waits for has been made.
bool made_one(const ecs::World& world, const tag::Tagged& tagged, std::uint32_t after) {
    if (after == none) {
        return false;
    }
    const ecs::Entity before = tagged.find(after);
    const Recipe* recipe = before.is_null() ? nullptr : world.get<Recipe>(before);
    return recipe != nullptr && recipe->times > 0U;
}

/// What the screen needs to know of a Book, once everything has moved.
struct Page {
    std::uint32_t book = 0;
    ecs::Entity maker;
    bool open = false;   // all the way
    bool closed = false; // or on its way
    float opened = 0.0F;
    std::uint32_t category = 0;
    ecs::Entity selected;
    ecs::Entity followed;
    std::vector<ecs::Entity> shown;
    std::vector<std::uint32_t> categories;
    std::uint32_t leaf = 0;
    std::uint32_t leaves = 1;
};

std::vector<Page> pages_of(ecs::World& world) {
    std::vector<Page> pages;
    for (const ecs::Entity maker : books(world)) {
        const Book& book = *world.get<Book>(maker);
        pages.push_back({book.book, maker, book.open && book.opened >= 1.0F, !book.open,
                         book.opened, book.category, recipe_at(world, book.selected),
                         recipe_at(world, book.followed), on_leaf(world, book),
                         categories_of(world, book.book), book.leaf, book.leaves});
    }
    return pages;
}

/// The recipe a Show is of (the null entity when there is none, or it is not of a recipe).
ecs::Entity target_of(const Page& page, const Show& show) {
    if (show.of == of_slot) {
        return show.index < page.shown.size() ? page.shown[show.index] : ecs::Entity{};
    }
    if (show.of == of_selected) {
        return page.selected;
    }
    return show.of == of_followed ? page.followed : ecs::Entity{};
}

bool recipe_passes(const Page& page, ecs::Entity entity, const Recipe& recipe, std::uint32_t when) {
    const bool open_to_make = recipe.state != unknown && recipe.left != 0U;
    switch (when) {
    case when_known:
        return recipe.state != unknown;
    case when_unknown:
        return recipe.state == unknown;
    case when_made:
        return recipe.state == made;
    case when_craftable:
        return recipe.craftable;
    case when_followable:
        return open_to_make && !recipe.craftable && entity != page.followed;
    case when_followed:
        return entity == page.followed;
    case when_selected:
        return entity == page.selected;
    case when_spent:
        return recipe.state != unknown && recipe.left == 0U;
    default:
        return true;
    }
}

bool passes(ecs::World& world, const Page& page, const Show& show, ecs::Entity target,
            const Ingredient* line) {
    const Recipe& recipe = *world.get<Recipe>(target);
    if (show.when == when_enough || show.when == when_lacking) {
        if (recipe.state == unknown) {
            return false; // what an unknown recipe asks for is not told
        }
        const bool enough = line != nullptr
                                ? line->enough
                                : all_there(world, ingredients_of(world, target), page.maker);
        return enough == (show.when == when_enough);
    }
    return recipe_passes(page, target, recipe, show.when);
}

void write_text(ecs::World& world, ecs::Entity entity, const Show& show, const Recipe& recipe,
                const Ingredient* line) {
    auto* text = world.get<text2d::Text>(entity);
    if (text == nullptr) {
        return;
    }
    if (show.what == shows_title) {
        text->string = recipe.title;
    } else if (show.what == shows_text) {
        text->string = recipe.text;
    } else if (show.what == shows_times) {
        text->value = static_cast<double>(recipe.times);
    } else if (line != nullptr && show.what == shows_need) {
        text->value = static_cast<double>(line->amount);
    } else if (line != nullptr && show.what == shows_have) {
        text->value = static_cast<double>(line->have);
    }
}

/// Whether the leaves of the category shown are as a Show of the book wants them.
bool leaves_pass(const Page& page, std::uint32_t when) {
    switch (when) {
    case when_leaf_before:
        return page.leaf > 0U;
    case when_leaf_after:
        return page.leaf + 1U < page.leaves;
    case when_leaves:
        return page.leaves > 1U;
    default:
        return true;
    }
}

/// A Show of the book itself, or of one of its categories.
bool apply_to_book(ecs::World& world, ecs::Entity entity, const Show& show, const Page& page) {
    if (show.of == of_category) {
        const bool there =
            std::ranges::find(page.categories, show.category) != page.categories.end();
        return there && (show.when != when_selected || page.category == show.category) &&
               (show.when != when_known || knows_some(world, show.book, show.category));
    }
    if (auto* sprite = world.get<sprite2d::Sprite>(entity);
        sprite != nullptr && show.what == shows_opening && show.index > 0U) {
        const auto pictures = static_cast<float>(show.index);
        sprite->frame =
            std::min(static_cast<std::uint32_t>(page.opened * pictures), show.index - 1U);
    }
    if (auto* text = world.get<text2d::Text>(entity); text != nullptr && show.what == shows_leaf) {
        text->value = static_cast<double>(page.leaf) + 1.0;
    }
    return leaves_pass(page, show.when);
}

/// Whether the book is open, closed or on its way, as a Show needs it.
bool is_its_time(const Page& page, const Show& show) {
    if (show.of == of_followed) {
        return page.closed;
    }
    return show.when == when_opening ? !page.open && page.opened > 0.0F : page.open;
}

/// Whether a Show has something to show, and writes it.
bool apply(ecs::World& world, ecs::Entity entity, const Show& show,
           const std::vector<Page>& pages) {
    const auto page = std::ranges::find(pages, show.book, &Page::book);
    if (page == pages.end() || !is_its_time(*page, show)) {
        return false;
    }
    if (show.except == page->category || (show.only != none && show.only != page->category)) {
        return false; // laid out for another category
    }
    if (show.of >= of_category) {
        return apply_to_book(world, entity, show, *page);
    }
    const ecs::Entity target = target_of(*page, show);
    if (target.is_null()) {
        return false;
    }
    const Ingredient* line = nullptr;
    if (show.line != none) {
        if (world.get<Recipe>(target)->left == 0U) {
            return false; // it will not be made again: it asks for nothing any more
        }
        const std::vector<ecs::Entity> lines = ingredients_of(world, target);
        if (show.line >= lines.size()) {
            return false;
        }
        line = world.get<Ingredient>(lines[show.line]);
    }
    if (!passes(world, *page, show, target, line)) {
        return false;
    }
    const Recipe& recipe = *world.get<Recipe>(target);
    if (show.what == shows_picture) {
        if (auto* sprite = world.get<sprite2d::Sprite>(entity); sprite != nullptr) {
            sprite->frame = line != nullptr ? line->picture : recipe.picture;
        }
    } else {
        write_text(world, entity, show, recipe, line);
    }
    return true;
}

void hide_unless(ecs::World& world, ecs::Commands& commands, ecs::Entity entity, bool seen) {
    const bool hidden = world.has<transform2d::Hidden>(entity);
    if (seen && hidden) {
        commands.remove<transform2d::Hidden>(entity);
    } else if (!seen && !hidden) {
        commands.insert(entity, transform2d::Hidden{});
    }
}

/// Counts what there is of each ingredient of a recipe, and says whether it can be made.
void count_one(ecs::World& world, ecs::Entity entity, ecs::Entity maker) {
    const std::vector<ecs::Entity> lines = ingredients_of(world, entity);
    for (const ecs::Entity line : lines) {
        Ingredient& ingredient = *world.get<Ingredient>(line);
        ingredient.have = had(world, ingredient, maker);
        ingredient.enough = ingredient.have + slack >= ingredient.amount;
    }
    Recipe& recipe = *world.get<Recipe>(entity);
    recipe.craftable = can_make(world, recipe, lines, maker);
}

/// Says what is known and followed, and counts: every recipe of an open book, only the followed
/// one of a closed book (nothing else of it is on the screen, and counting costs every tick).
void count(ecs::World& world) {
    for (const ecs::Entity maker : books(world)) {
        const Book& book = *world.get<Book>(maker);
        std::vector<ecs::Entity> counted;
        world.each<Recipe>([&](ecs::Entity entity, Recipe& recipe) {
            if (recipe.book != book.book) {
                return;
            }
            recipe.known = recipe.state != unknown;
            recipe.followed = book.followed == entity.to_link();
            if (book.open || recipe.followed) {
                counted.push_back(entity);
            }
        });
        for (const ecs::Entity entity : counted) {
            count_one(world, entity, maker);
        }
    }
}

/// Says when the followed recipe can be made.
void watch(ecs::World& world, const Output& out) {
    for (const ecs::Entity maker : books(world)) {
        Book& book = *world.get<Book>(maker);
        const ecs::Entity followed = recipe_at(world, book.followed);
        const bool ready = !followed.is_null() && world.get<Recipe>(followed)->craftable;
        if (ready && !book.ready) {
            out.raise(book.ready_action);
        }
        book.ready = ready;
    }
}

} // namespace

void choose(ecs::World& world) {
    const Output out = output_of(world);
    for (const ecs::Entity maker : books(world)) {
        Book& book = *world.get<Book>(maker);
        if (out.pressed(book.stop)) {
            give_up(world, book, out);
        }
        if (!world.has<transform2d::Disabled>(maker)) {
            step(world, maker, book, out);
        }
        unfold(world, book); // (put away while it was closing, it goes on)
    }
}

void learn(ecs::World& world) {
    const Output out = output_of(world);
    const tag::Tagged tagged = tag::tagged(world);
    std::vector<std::uint32_t> learnt;
    // What making only started is there: it is no longer followed.
    world.each<Recipe>([&](ecs::Entity entity, Recipe& recipe) {
        if (recipe.state == unknown || recipe.left == 0U || !out.pressed(recipe.done_by)) {
            return;
        }
        finish(recipe);
        for (const ecs::Entity maker : books(world)) {
            Book& book = *world.get<Book>(maker);
            if (book.followed == entity.to_link()) {
                unfollow(book);
            }
        }
    });
    world.each<Recipe>([&](ecs::Entity, Recipe& recipe) {
        if (recipe.state == unknown &&
            (out.pressed(recipe.unlock) || made_one(world, tagged, recipe.after))) {
            recipe.state = known;
            learnt.push_back(recipe.book);
        }
    });
    for (const ecs::Entity maker : books(world)) {
        const Book& book = *world.get<Book>(maker);
        if (std::ranges::find(learnt, book.book) != learnt.end()) {
            out.raise(book.learnt_action);
        }
    }
}

void show(ecs::World& world) {
    count(world);
    watch(world, output_of(world));
    const std::vector<Page> pages = pages_of(world);
    auto& commands = *world.resource<ecs::Commands>();
    world.each<const Show>([&](ecs::Entity entity, const Show& shown) {
        hide_unless(world, commands, entity, apply(world, entity, shown, pages));
    });
    world.each<const Slot>([&](ecs::Entity entity, const Slot& slot) {
        const auto page = std::ranges::find(pages, slot.book, &Page::book);
        hide_unless(world, commands, entity,
                    page != pages.end() && page->open && slot.index < page->shown.size() &&
                        slot.except != page->category);
    });
    world.each<const Tab>([&](ecs::Entity entity, const Tab& tab) {
        const auto page = std::ranges::find(pages, tab.book, &Page::book);
        hide_unless(world, commands, entity,
                    page != pages.end() && page->open &&
                        std::ranges::find(page->categories, tab.category) !=
                            page->categories.end() &&
                        (!tab.known || knows_some(world, tab.book, tab.category)));
    });
}

/// What was made on the tick before is not being made any more.
void put_down(ecs::World& world) {
    world.each<Recipe>([&](ecs::Entity entity, Recipe& recipe) {
        if (recipe.elapsed == 0U) {
            return;
        }
        bool made_now = false;
        for (const ecs::Entity maker : books(world)) {
            made_now = made_now || world.get<Book>(maker)->making == entity.to_link();
        }
        if (!made_now) {
            recipe.elapsed = 0U;
        }
    });
}

void carry_on(ecs::World& world) {
    const Output out = output_of(world);
    put_down(world);
    for (const ecs::Entity maker : books(world)) {
        work_on(world, maker, *world.get<Book>(maker), out);
    }
}

void deliver(ecs::World& world) {
    // (Not run while the game is paused: what is made in a paused book happens once it is over.)
    const Output out = output_of(world);
    world.each<Recipe>([&](ecs::Entity, Recipe& recipe) {
        // One raise at a time: an action still down would not be pressed again.
        if (recipe.pending > 0U && !out.down(recipe.action)) {
            out.raise(recipe.action);
            recipe.pending -= 1U;
        }
    });
}

} // namespace ge::mod::recipes
