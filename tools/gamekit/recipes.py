"""A book of things to make (module recipes), as a page over the game: categories, the recipes of the one
shown (a silhouette for what is not known yet), what the chosen one asks for, and Make, Follow, Stop
following. A followed recipe stays in a box at the top right, with what there is of each thing.

    prefabs["axe"] = recipes.recipe("axe", "tools", needs=[("wood", 2, 0)], words="make.axe",
                                    line="make.axe.line", state=1)
    made += [{"name": "axe", "prefab": "axe"}]
    made += recipes.screen(kit, categories=[("tools", "book.tools")], atlas="things")
    made += kit.pause()                        # (Escape closes the book, it does not pause)

Keys: B or the pad's north button opens it (and the button in the corner), Escape or east closes it; the
arrows or a stick choose, Enter or south presses; Page Up/Down or the shoulders change the category.
"""
from dataclasses import replace

from . import icons as drawings
from .menus import BINDINGS as MENU, PAGE, active, shown

BINDINGS = {
    "open_book": {"key:b": 1, "pad:back": 1},
    "book_next": {"key:pagedown": 1, "pad:right_shoulder": 1},
    "book_previous": {"key:pageup": 1, "pad:left_shoulder": 1},
}

PLACE = (96, 96)       # a recipe
TAB = (210, 46)        # a category
BUTTON = (224, 52)     # make, follow, close
# Order of the buttons. When the one that has the focus goes away (Make once made, Follow once followed),
# ui.Menu falls back on the first by order: another action of the same recipe, never another recipe.
MAKE, KEEP, CLOSE, PLACES, TABS = 1, 2, 3, 10, 100
PANEL = (920, 580)     # fits at the largest size of the interface (720 / 1.2)
LACKING = (236, 112, 92)
# On paper, what the light and the dark of the theme become (the ink and the paper are hud.Look's, as the
# bag's): the accent, and the cells under a button, at rest, chosen and switched off.
OCHRE = (178, 116, 44)
PICKED = (236, 170, 72, 102)
SKETCH = (240, 150)    # the big drawing of the recipe chosen, as wide as 160 is to 100

# What a recipes.Show is of, what it writes, and when.
SLOT, SELECTED, FOLLOWED, CATEGORY, BOOK = 0, 1, 2, 3, 4
TITLE, TEXT, PICTURE, NEED, HAVE = 1, 2, 3, 4, 5
KNOWN, UNKNOWN, MADE, CRAFTABLE, FOLLOWABLE, TRACKED, ENOUGH, SHORT, CHOSEN, SPENT = range(1, 11)


def recipe(name, category, needs=(), words=None, line=None, picture=0, order=0, book="book", state=0,
           after=None, unlock=None, action=None, left=None, closes=False, refused="book_refused",
           gives=None, amount=None, done_by=None):
    """The prefab of one recipe: itself (it answers to its name, for the ones it opens) and a part for
    each thing it asks for, as (resource, amount, picture) or (resource, amount, picture, True) for what
    is needed and kept. words and line are its name and what is said of it; state 1: known from the
    start; after names the recipe that opens it; action is what making it does; gives is the resource it
    puts in stock (amount of it, 1; refused while there is no room); done_by, the action that says a thing
    only started by making it (a building) is there."""
    made = {"book": book, "category": category, "order": order, "picture": picture,
            "refused_action": refused}
    for key, value in (("title", words), ("text", line), ("state", state or None), ("after", after),
                       ("unlock", unlock), ("action", action), ("left", left), ("closes", closes or None),
                       ("gives", gives), ("gives_amount", amount), ("done_by", done_by)):
        if value is not None:
            made[key] = value
    parts = []
    for order_of, (kind, amount, icon, *kept) in enumerate(needs):
        ingredient = {"kind": kind, "amount": amount, "order": order_of, "picture": icon}
        if kept and kept[0]:
            ingredient["keep"] = True
        parts.append({"name": f"needs_{order_of}", "components": {"recipes.Ingredient": ingredient}})
    return {"components": {"tag.Tag": {"tag": name}, "recipes.Recipe": made}, "parts": parts}


class _Screen:
    def __init__(self, kit, book, atlas, things, paper=None, sketches=None):
        self.kit, self.book, self.atlas, self.things = kit, book, atlas, things
        self.paper, self.sketches = paper, sketches
        self.theme = kit.theme
        look = paper.look if paper else None
        self.ink = look.paper_ink if look else self.theme.text
        self.accent = OCHRE if look else self.theme.accent
        self.lacking = look.lacking if look else LACKING
        self.shadowed = {"red": look.paper_ink[0], "green": look.paper_ink[1], "blue": look.paper_ink[2],
                         "alpha": 80} if look else {"red": 0, "green": 0, "blue": 0, "alpha": 170}
        self.menu = f"{book}_book"
        self.made = []

    def show(self, of, what=0, when=0, index=0, line=None, category=None):
        made = {"book": self.book, "of": of, "index": index, "what": what, "when": when}
        if line is not None:
            made["line"] = line
        if category is not None:
            made["category"] = category
        return {"recipes.Show": made}

    def picture(self, name, atlas, at, dx, dy, size, layer, parts, **sprite):
        self.made.append(self.kit.picture(name, atlas, at, dx, dy, size[0], size[1], layer, parts, **sprite))

    def label(self, name, words, at, dx, dy, size, parts, pivot=(0.5, 0.5), colour=None, **text):
        if self.paper:
            colour = colour or self.ink
            text.setdefault("shadow", 0)
        self.made.append(self.kit.label(name, words, at, dx, dy, size, pivot, colour, parts,
                                        in_pause=True, **text))

    def button(self, name, order, action, size, atlas, at, dx, dy, parts):
        theme = self.theme
        self.kit.places[name] = (at[0] * theme.screen[0] + dx, at[1] * theme.screen[1] + dy)
        press = {"menu": self.menu, "order": order, "width": size[0], "height": size[1],
                 "normal_frame": 0, "focus_frame": 1, "disabled_frame": 2}
        if action:
            press["action"] = action
        if self.paper:     # (cells in ink and ochre, drawn once for each size)
            look = self.paper.look
            cells = replace(self.theme, fill=(*look.paper_ink, 20), edge=(*look.paper_ink, 80), edge_width=1.5,
                            focus_fill=PICKED, focus_edge=(*OCHRE, 255), glow=0)
            atlas = f"paper_{atlas}"
            self.kit._drawn[atlas] = cells.cells("round", *size)
        self.picture(name, atlas, at, dx, dy, (size[0] + 28, size[1] + 28), 20,
                     {"ui.Button": press, **parts})

    def back(self, name, at, dx, dy, size, layer, show):
        """What a page or a box is written on: the panel of the theme, or a sheet of paper."""
        if self.paper:
            sheet = self.paper.frame("paper", (0, 0), width=size[0], height=size[1], layer=self.theme.layer + layer)
            self.made.append(self.kit.place(name, at, dx, dy, {**sheet, **show}))
        else:
            self.kit._panels[f"kit_panel_{name}"] = size
            self.picture(name, f"kit_panel_{name}", at, dx, dy, (size[0] + 28, size[1] + 28), layer, show)

    def mark(self, name, at, dx, dy, width, parts):
        accent = self.accent
        self.picture(name, "kit_plain", at, dx, dy, (width, 4), 25, parts,
                     red=accent[0], green=accent[1], blue=accent[2])

    # --- the page --------------------------------------------------------------------------

    def page(self, title, categories, places, lines):
        theme, middle = self.theme, (0.5, 0.5)
        width, height = PANEL
        self.made.append(self.kit._curtain(f"{self.menu}_shade", theme.shade, 0, self.show(BOOK)))
        self.back(f"{self.menu}_panel", middle, 0, 0, PANEL, 5, self.show(BOOK))
        self.label(f"{self.menu}_title", title, middle, 0, -height / 2 + 38, 40, self.show(BOOK),
                   colour=self.ink if self.paper else theme.title_colour or theme.text,
                   font=theme.title_font or theme.font)
        # The categories (made first: their order in the game's list is the order of the tabs).
        step = TAB[0] + 16
        for i, (category, words) in enumerate(categories):
            dx = (i - (len(categories) - 1) / 2) * step
            tab = {"recipes.Tab": {"book": self.book, "category": category}}
            self.button(f"{self.menu}_tab_{category}", TABS + i, None, TAB, "kit_tab", middle, dx, -204, tab)
            self.label(f"{self.menu}_tab_{category}_label", words, middle, dx, -204, 24,
                       self.show(CATEGORY, category=category))
            self.mark(f"{self.menu}_tab_{category}_mark", middle, dx, -175, TAB[0] - 60,
                      self.show(CATEGORY, when=CHOSEN, category=category))
        # The recipes of the one shown.
        step = PLACE[0] + 20
        for i in range(places):
            dx = (i - (places - 1) / 2) * step
            self.button(f"{self.menu}_place_{i}", PLACES + i, None, PLACE, "kit_slot", middle, dx, -112,
                        {"recipes.Slot": {"book": self.book, "index": i}})
            self.picture(f"{self.menu}_place_{i}_picture", self.atlas, middle, dx, -112, (68, 68), 25,
                         self.show(SLOT, PICTURE, KNOWN, i))
            self.picture(f"{self.menu}_place_{i}_shadow", self.atlas, middle, dx, -112, (68, 68), 25,
                         self.show(SLOT, PICTURE, UNKNOWN, i), **self.shadowed)
            self.picture(f"{self.menu}_place_{i}_done", "kit_badge", middle, dx + 36, -148, (30, 30), 30,
                         self.show(SLOT, 0, MADE, i), frame=1)
            self.mark(f"{self.menu}_place_{i}_mark", middle, dx, -54, PLACE[0] - 36,
                      self.show(SLOT, 0, CHOSEN, i))
        # The one chosen.
        self.label(f"{self.menu}_name", title, middle, 0, -22, 34, self.show(SELECTED, TITLE, KNOWN))
        self.label(f"{self.menu}_unnamed", "kit.unknown", middle, 0, -22, 34,
                   self.show(SELECTED, when=UNKNOWN))
        self.label(f"{self.menu}_line", title, middle, 0, 14, 22, self.show(SELECTED, TEXT, KNOWN),
                   wrap=width - 120)
        # With drawings, the recipe chosen is shown large at the left, and what it asks for moves right.
        right = 0
        if self.sketches:
            right = 90
            for sign, when, tint in (("sketch", KNOWN, {}), ("outline", UNKNOWN, self.shadowed)):
                self.picture(f"{self.menu}_{sign}", self.sketches, middle, -220, 118, SKETCH, 25,
                             self.show(SELECTED, PICTURE, when), **tint)
        # (Up to three lines of what it asks for stand apart; four and more close up.)
        first, step, icon = (60, 40, 36) if lines <= 3 else (52, 108 // (lines - 1), 32)
        for i in range(lines):
            dy = first + i * step
            self.picture(f"{self.menu}_need_{i}_picture", self.things, middle, right - 52, dy, (icon, icon), 25,
                         self.show(SELECTED, PICTURE, KNOWN, line=i))
            for name, when, colour in (("have", ENOUGH, None), ("short", SHORT, LACKING)):
                self.label(f"{self.menu}_need_{i}_{name}", "kit.amount", middle, right + 18, dy, 26,
                           self.show(SELECTED, HAVE, when, line=i), (1, 0.5), colour and self.lacking)
            self.label(f"{self.menu}_need_{i}_of", "kit.need", middle, right + 26, dy, 26,
                       self.show(SELECTED, NEED, KNOWN, line=i), (0, 0.5))
        self.label(f"{self.menu}_all", "kit.ready", middle, right, 198, 22,
                   self.show(SELECTED, when=CRAFTABLE), colour=self.accent)
        self.label(f"{self.menu}_spent", "kit.made", middle, right, 198, 22, self.show(SELECTED, when=SPENT))
        # What can be done. (Make and Follow never show together; Follow and Stop share a place.)
        for name, order, words, action, when, dx in (
                ("make", MAKE, "kit.make", "book_craft", CRAFTABLE, -250),
                ("follow", KEEP, "kit.follow", "book_follow", FOLLOWABLE, 0),
                ("unfollow", KEEP, "kit.unfollow", "book_unfollow", TRACKED, 0)):
            self.button(f"{self.menu}_{name}", order, action, BUTTON, "kit_small", middle, dx, 250,
                        self.show(SELECTED, when=when))
            self.label(f"{self.menu}_{name}_label", words, middle, dx, 250, 24,
                       self.show(SELECTED, when=when))
        self.button(f"{self.menu}_close", CLOSE, "book_close", BUTTON, "kit_small", middle, 250, 250, self.show(BOOK))
        self.label(f"{self.menu}_close_label", "kit.close", middle, 250, 250, 24, self.show(BOOK))

    def box(self, lines):
        """The followed recipe, at the top right, seen while the book is closed."""
        corner = (1, 0)
        width, height = 260, 92 + 40 * lines
        left, top = -width - 16, 76
        self.back(f"{self.menu}_followed", corner, left + width / 2, top + height / 2, (width, height), -40,
                  self.show(FOLLOWED))
        self.picture(f"{self.menu}_followed_picture", self.atlas, corner, left + 36, top + 34, (48, 48), -35,
                     self.show(FOLLOWED, PICTURE))
        self.label(f"{self.menu}_followed_name", "kit.book", corner, left + 70, top + 34, 24,
                   self.show(FOLLOWED, TITLE), (0, 0.5))
        for i in range(lines):
            y = top + 84 + i * 40
            self.picture(f"{self.menu}_followed_{i}_picture", self.things, corner, left + 40, y, (34, 34), -35,
                         self.show(FOLLOWED, PICTURE, line=i))
            for name, when, colour in (("have", ENOUGH, None), ("short", SHORT, LACKING)):
                self.label(f"{self.menu}_followed_{i}_{name}", "kit.amount", corner, left + 116, y, 24,
                           self.show(FOLLOWED, HAVE, when, line=i), (1, 0.5), colour and self.lacking)
            self.label(f"{self.menu}_followed_{i}_of", "kit.need", corner, left + 124, y, 24,
                       self.show(FOLLOWED, NEED, line=i), (0, 0.5))
        self.picture(f"{self.menu}_followed_ready", "kit_badge", corner, left + width - 24, top + 20, (34, 34),
                     -30, self.show(FOLLOWED, when=CRAFTABLE), frame=1)


def screen(kit, categories, book="book", places=5, lines=3, atlas="things", things=None, title="kit.book",
           blocked=("pause", "ended"), corner=True, found=None, paper=None, sketches=None):
    """The entities of the book: its rules, its page, the box of the followed recipe and a button in the
    corner. categories is (name, words) in the order of the tabs; places how many recipes a category
    shows at most, lines how many things one asks for at most; atlas holds the pictures of the recipes,
    things those of what they ask for (none: atlas). blocked names up to two toggles under which it does
    not open; found, a toggle that must be on for there to be a book at all (then only the first of blocked
    counts). paper is a hud.Hud: the book is ink on its paper, as its notebook and a paper bag (its save_art
    makes the boxes); sketches an atlas of large drawings, its frames numbered as the recipes' pictures
    (a Hud's own: "hud_sketch"), and the recipe chosen is shown large."""
    made = _Screen(kit, book, atlas, things or atlas, paper, sketches)
    theme = kit.theme
    style = theme.style if theme.style not in ("line", "mark") else "round"
    for name, size in (("kit_slot", PLACE), ("kit_tab", TAB), ("kit_small", BUTTON)):
        kit._cells[name] = (style, *size)
    kit._drawn["kit_book"] = [drawings.draw("book", 64, tint=theme.text),
                              drawings.draw("book", 64, tint=theme.accent)]
    # (book_close: what closes a menu closes the book, and so does the page that replaces it.)
    kit._bindings.update({**BINDINGS, "book_close": dict(MENU["back"])})
    closed, hidden = {}, shown(made.menu, True)
    if found:
        first = blocked[0] if blocked else None
        closed = active(found, False, first, True)
        hidden = shown(found, False, made.menu, True)
    elif blocked:
        first, *second = blocked
        closed = active(first, True, second[0] if second else None, True)
        hidden = shown(made.menu, True, first, True)
    made.page(title, categories, places, lines)
    made.box(lines)
    kit.places[f"{made.menu}_corner"] = (theme.screen[0] - 98, 38)
    made.made += [
        kit._controller(made.menu, PLACES),
        kit.thing(f"{made.menu}_rules", {"recipes.Book": {
            "book": book, "category": categories[0][0], "open_action": "open_book", "close_action": "book_close",
            "craft": "book_craft", "follow": "book_follow", "unfollow": "book_unfollow",
            "next": "book_next", "previous": "book_previous", "closed_action": "book_closed",
            "crafted_action": "book_crafted", "learnt_action": "book_learnt",
            "ready_action": "book_ready"}, **closed}),
        # (The game stops while it is open. Another page replaces it: its rules are told to close.)
        kit.thing(made.menu, {"tag.Tag": {"tag": made.menu}, "toggle.Toggle": {
            "action": "open_book", "off": "book_closed", "pauses": True, "group": PAGE,
            "replaced_action": "book_close"}, **closed})]
    if corner:
        made.made += [kit._pointer_menu(f"{made.menu}_corner"),
                      kit.picture(f"{made.menu}_corner", "kit_book", (1, 0), -98, 38, 48, 48, -10, {
                          "ui.Button": {"menu": f"{made.menu}_corner", "action": "open_book", "width": 56,
                                        "height": 64, "focus_frame": 1},
                          **hidden})]
    if kit.sounds:
        made.made += [kit.thing(f"{made.menu}_sound_{action}", {
            "sound.Sound": {"sound": sound, "action": action}}) for sound, action in (
                ("ui_accept", "open_book"), ("ui_accept", "book_crafted"), ("ui_back", "book_refused"),
                ("ui_move", "book_follow"), ("success", "book_ready"))]
    return made.made
