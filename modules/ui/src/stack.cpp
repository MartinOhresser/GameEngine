// Things laid out by their size (Stack), and the boxes drawn around them (Frame).

#include "ge/app/render.hpp"
#include "ge/app/time.hpp"
#include "ge/core/hash.hpp"
#include "ge/core/state.hpp"
#include "ge/mod/sprite2d/layered.hpp"
#include "ge/mod/sprite2d/sprite2d.gen.hpp"
#include "ge/mod/tag/find.hpp"
#include "ge/mod/text2d/measure.hpp"
#include "ge/mod/text2d/text2d.gen.hpp"
#include "ge/mod/transform2d/drawn.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"
#include "ge/mod/ui/ui.gen.hpp"

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>
#include <unordered_map>
#include <utility>
#include <vector>

namespace ge::mod::ui {

namespace {

struct Size {
    float width = 0.0F;
    float height = 0.0F;
};

/// Stacks inside stacks inside stacks: a tag that leads back to itself stops there.
constexpr int deepest = 8;

/// The point of its content that sits on the Position of an entity.
struct Pivot {
    float x = 0.5F;
    float y = 0.5F;
};

Pivot pivot_of(const ecs::World& world, ecs::Entity entity) {
    if (const auto* stack = world.get<Stack>(entity); stack != nullptr) {
        return {stack->pivot_x, stack->pivot_y};
    }
    if (const auto* text = world.get<text2d::Text>(entity); text != nullptr) {
        return {text->pivot_x, text->pivot_y};
    }
    if (const auto* sprite = world.get<sprite2d::Sprite>(entity); sprite != nullptr) {
        return {sprite->pivot_x, sprite->pivot_y};
    }
    return {};
}

/// What an entity shows without its Frame: nothing when it shows nothing now.
std::optional<Size> content_of(ecs::World& world, ecs::Entity entity) {
    if (const auto* stack = world.get<Stack>(entity); stack != nullptr) {
        return stack->width > 0.0F || stack->height > 0.0F
                   ? std::optional(Size{stack->width, stack->height})
                   : std::nullopt;
    }
    if (world.has<text2d::Text>(entity)) {
        const auto size = text2d::size_of(world, entity);
        return size ? std::optional(Size{size->first, size->second}) : std::nullopt;
    }
    if (const auto* sprite = world.get<sprite2d::Sprite>(entity); sprite != nullptr) {
        return sprite->alpha > 0U ? std::optional(Size{sprite->width, sprite->height})
                                  : std::nullopt;
    }
    return Size{};
}

/// The room inside a Frame: its content, or more when the box is wider than that.
Size inside(const Frame& frame, Size content) {
    return {std::max(content.width, frame.width - (2.0F * frame.pad_x)),
            std::max(content.height, frame.height - (2.0F * frame.pad_y))};
}

struct Item {
    ecs::Entity entity;
    std::uint32_t order = 0;
    Size box;           ///< All it takes.
    float pad_x = 0.0F; ///< From the edge of its box to its content.
    float pad_y = 0.0F;
};

/// The things of a Stack that follow each other in one line of it.
struct Line {
    std::size_t first = 0;
    std::size_t count = 0;
    float along = 0.0F;  ///< How long it is.
    float across = 0.0F; ///< As much as the thickest of its things.
};

/// The lines these things take, in their order: one, unless the Stack wraps.
std::vector<Line> lines_of(const Stack& stack, std::span<const Item> items) {
    std::vector<Line> lines;
    for (std::size_t i = 0; i < items.size(); ++i) {
        const Size box = items[i].box;
        const float along = stack.vertical ? box.height : box.width;
        const float across = stack.vertical ? box.width : box.height;
        const bool full = !lines.empty() && stack.wrap > 0.0F &&
                          lines.back().along + stack.gap + along > stack.wrap;
        if (lines.empty() || full) {
            lines.push_back({i, 1, along, across});
            continue;
        }
        Line& line = lines.back();
        line.count += 1U;
        line.along += stack.gap + along;
        line.across = std::max(line.across, across);
    }
    return lines;
}

/// One StackItem: the stack that holds it, and itself.
struct Held {
    ecs::Entity stack;
    ecs::Entity entity;
};

std::uint32_t stack_of(const Held& held) {
    return held.stack.index();
}

/// One pass over the stacks. Each thing is measured once in it, however often its size is asked:
/// measuring words is what costs.
class Layout {
public:
    explicit Layout(ecs::World& world) : world_(&world), tags_(world) {
        world.each<const StackItem>([this](ecs::Entity entity, const StackItem& item) {
            all_.push_back({tags_.find(item.stack), entity});
        });
        // Those of one stack side by side, in the order they were met.
        std::ranges::stable_sort(all_, {}, stack_of);
        items_.resize(all_.size());
    }

    void run() {
        std::vector<std::uint32_t> held;
        held.reserve(all_.size());
        for (const Held& thing : all_) {
            held.push_back(thing.entity.index());
        }
        std::ranges::sort(held);
        std::vector<ecs::Entity> roots;
        world_->each<const Stack>([&](ecs::Entity entity, const Stack&) {
            if (!std::ranges::binary_search(held, entity.index())) {
                roots.push_back(entity);
            }
        });
        for (const ecs::Entity root : roots) {
            measure(root, 0);
            place(root, 0);
        }
    }

    /// What an entity shows without its Frame. The words of a text are measured once.
    std::optional<Size> content(ecs::Entity entity) {
        if (!world_->has<text2d::Text>(entity) || world_->has<Stack>(entity)) {
            return content_of(*world_, entity);
        }
        const auto [known, fresh] = words_.try_emplace(entity.index());
        if (fresh) {
            known->second = content_of(*world_, entity);
        }
        return known->second;
    }

private:
    /// The things a stack holds, side by side in all_.
    [[nodiscard]] std::span<const Held> things_of(ecs::Entity stack) const {
        const auto found = std::ranges::equal_range(all_, stack.index(), {}, stack_of);
        return {found.begin(), found.end()};
    }

    /// Where the measured items of these things are kept.
    std::vector<Item>& items_of(std::span<const Held> things) {
        return items_[static_cast<std::size_t>(things.data() - all_.data())];
    }

    std::optional<Item> item_of(ecs::Entity entity) {
        const StackItem& asked = *world_->get<StackItem>(entity);
        const std::optional<Size> shown = content(entity);
        if (!shown) {
            return std::nullopt;
        }
        Item item{entity, asked.order, *shown};
        if (const auto* frame = world_->get<Frame>(entity); frame != nullptr) {
            const Size room = inside(*frame, *shown);
            item.pad_x = frame->pad_x;
            item.pad_y = frame->pad_y;
            item.box = {room.width + (2.0F * frame->pad_x), room.height + (2.0F * frame->pad_y)};
        }
        item.box.width = asked.width > 0.0F ? asked.width : item.box.width;
        item.box.height = asked.height > 0.0F ? asked.height : item.box.height;
        return item;
    }

    /// Works out the size of a stack, those inside it first, and keeps the things of it that take
    /// room, in their order, for place.
    void measure(ecs::Entity entity, int depth) {
        if (depth >= deepest) {
            return;
        }
        const std::span<const Held> things = things_of(entity);
        for (const Held& thing : things) {
            if (world_->has<Stack>(thing.entity)) {
                measure(thing.entity, depth + 1);
            }
        }
        std::vector<Item> items;
        items.reserve(things.size());
        for (const Held& thing : things) {
            if (world_->has<transform2d::Hidden>(thing.entity)) {
                continue;
            }
            if (std::optional<Item> item = item_of(thing.entity)) {
                items.push_back(*item);
            }
        }
        std::ranges::stable_sort(items, {}, &Item::order);
        auto& stack = *world_->get<Stack>(entity);
        float along = 0.0F;
        float across = 0.0F;
        for (const Line& line : lines_of(stack, items)) {
            along = std::max(along, line.along);
            across += line.across + (line.first > 0U ? stack.gap : 0.0F);
        }
        stack.width = stack.vertical ? across : along;
        stack.height = stack.vertical ? along : across;
        if (!things.empty()) {
            items_of(things) = std::move(items);
        }
    }

    /// Gives the things of a stack their places, from its own.
    void place(ecs::Entity entity, int depth) {
        const Stack stack = *world_->get<Stack>(entity);
        const auto* at = world_->get<transform2d::Position>(entity);
        const std::span<const Held> things = things_of(entity);
        if (depth >= deepest || at == nullptr || things.empty()) {
            return;
        }
        const std::span<const Item> items = items_of(things);
        const float left = at->x - (stack.pivot_x * stack.width);
        const float top = at->y - (stack.pivot_y * stack.height);
        float beside = stack.vertical ? left : top; // where the line is, across
        for (const Line& line : lines_of(stack, items)) {
            const float room = (stack.vertical ? stack.height : stack.width) - line.along;
            float next = stack.vertical ? top + (stack.pivot_y * room)
                                        : left + (stack.pivot_x * room); // where its next thing is
            for (const Item& item : items.subspan(line.first, line.count)) {
                const float thick = stack.vertical ? item.box.width : item.box.height;
                const float inset = beside + (stack.align * (line.across - thick));
                put(item, stack.vertical ? inset : next, stack.vertical ? next : inset);
                next += (stack.vertical ? item.box.height : item.box.width) + stack.gap;
                if (world_->has<Stack>(item.entity)) {
                    place(item.entity, depth + 1);
                }
            }
            beside += line.across + stack.gap;
        }
    }

    /// Puts a thing in its box: its pivot at the same point of the room inside the pads.
    void put(const Item& item, float left, float top) {
        const Pivot pivot = pivot_of(*world_, item.entity);
        if (auto* at = world_->get<transform2d::Position>(item.entity); at != nullptr) {
            at->x = left + item.pad_x + (pivot.x * (item.box.width - (2.0F * item.pad_x)));
            at->y = top + item.pad_y + (pivot.y * (item.box.height - (2.0F * item.pad_y)));
            if (auto* button = world_->get<Button>(item.entity); button != nullptr) {
                button->width = item.box.width;
                button->height = item.box.height;
                button->pivot_x = item.box.width > 0.0F ? (at->x - left) / item.box.width : 0.5F;
                button->pivot_y = item.box.height > 0.0F ? (at->y - top) / item.box.height : 0.5F;
            }
        }
    }

    ecs::World* world_;
    tag::Tagged tags_;
    std::vector<Held> all_;
    std::vector<std::vector<Item>> items_; ///< At the first thing of each stack.
    std::unordered_map<std::uint32_t, std::optional<Size>> words_; ///< The texts measured.
};

} // namespace

void stack(ecs::World& world) {
    Layout(world).run();
}

namespace {

/// What the layout of an image writes over: the state of the last tick, given back once the image
/// is drawn. Without it, what a machine simulates would depend on how often it draws.
struct LaidOver {
    static constexpr AfterLoad after_load = AfterLoad::Remade;

    std::vector<std::pair<ecs::Entity, transform2d::Position>> places;
    std::vector<std::pair<ecs::Entity, Button>> buttons;
    std::vector<std::pair<ecs::Entity, Stack>> stacks;

    void hash(Hasher& /*hasher*/) const noexcept {} // empty between two images
};

template <typename T>
void give_back(ecs::World& world, std::vector<std::pair<ecs::Entity, T>>& kept) {
    for (const auto& [entity, value] : kept) {
        if (auto* part = world.get<T>(entity); part != nullptr) {
            *part = value;
        }
    }
    kept.clear();
}

void keep(ecs::World& world) {
    if (world.resource<LaidOver>() == nullptr) {
        world.insert_resource(LaidOver{});
    }
    LaidOver& kept = *world.resource<LaidOver>();
    world.each<const Stack>([&kept](ecs::Entity entity, const Stack& stack) {
        kept.stacks.emplace_back(entity, stack);
    });
    world.each<const StackItem, const transform2d::Position>(
        [&](ecs::Entity entity, const StackItem& /*item*/, const transform2d::Position& at) {
            kept.places.emplace_back(entity, at);
            if (const auto* button = world.get<Button>(entity); button != nullptr) {
                kept.buttons.emplace_back(entity, *button);
            }
        });
}

std::uint32_t channel(std::uint32_t value) {
    return std::min<std::uint32_t>(value, 255U);
}

/// The three lengths a side of a box is cut in: a corner, what is between, a corner.
std::array<float, 3> cut(float length, float corner) {
    const float end = std::min(corner, length / 2.0F);
    return {end, length - (2.0F * end), end};
}

void add_box(sprite2d::LayeredDraws& draws, const Frame& frame, float left, float top, Size box,
             std::uint32_t alpha) {
    const std::array<float, 3> columns = cut(box.width, frame.corner);
    const std::array<float, 3> rows = cut(box.height, frame.corner);
    app::DrawCommand command{"sprite"};
    command.color = (channel(frame.red) << 24U) | (channel(frame.green) << 16U) |
                    (channel(frame.blue) << 8U) | alpha;
    command.atlas = static_cast<int>(std::min<std::uint32_t>(frame.atlas, 0x7FFFFFFFU));
    command.screen = frame.screen;
    command.lit = false;
    float y = top;
    for (std::size_t row = 0; row < rows.size(); ++row) {
        float x = left;
        for (std::size_t column = 0; column < columns.size(); ++column) {
            if (columns.at(column) > 0.0F && rows.at(row) > 0.0F) {
                command.width = columns.at(column);
                command.height = rows.at(row);
                command.x = x + (command.width / 2.0F);
                command.y = y + (command.height / 2.0F);
                command.frame =
                    (frame.frame * 9U) + static_cast<std::uint32_t>((row * 3U) + column);
                draws.add(frame.layer, command);
            }
            x += columns.at(column);
        }
        y += rows.at(row);
    }
}

} // namespace

void frame(ecs::World& world) {
    if (world.resource<app::RenderBackend>() == nullptr) {
        return;
    }
    const auto* time = world.resource<app::Time>();
    const bool paused = time != nullptr && time->paused;
    // What was written or shown since the last tick has its room, and its box, in this very image;
    // put_back gives the tick its own layout again.
    keep(world);
    Layout layout(world);
    layout.run();
    sprite2d::LayeredDraws& draws = sprite2d::layered_draws(world);
    world.each<const Frame, const transform2d::Position>(
        [&](ecs::Entity entity, const Frame& frame, const transform2d::Position& now) {
            const auto* text = world.get<text2d::Text>(entity);
            const std::optional<Size> content = layout.content(entity);
            if (world.has<transform2d::Hidden>(entity) || !content ||
                (paused && text != nullptr && !text->in_pause)) {
                return;
            }
            const std::uint32_t shown = text == nullptr ? 255U : channel(text->alpha);
            const Size room = inside(frame, *content);
            const Pivot pivot = pivot_of(world, entity);
            const transform2d::Position at = transform2d::drawn_position(world, entity, now);
            const float past_x = frame.pad_x + frame.margin;
            const float past_y = frame.pad_y + frame.margin;
            add_box(draws, frame, at.x - (pivot.x * room.width) - past_x,
                    at.y - (pivot.y * room.height) - past_y,
                    Size{room.width + (2.0F * past_x), room.height + (2.0F * past_y)},
                    channel(frame.alpha) * shown / 255U);
        });
}

void put_back(ecs::World& world) {
    if (auto* kept = world.resource<LaidOver>(); kept != nullptr) {
        give_back(world, kept->places);
        give_back(world, kept->buttons);
        give_back(world, kept->stacks);
    }
}

} // namespace ge::mod::ui
