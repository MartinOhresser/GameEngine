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
from . import icons as drawings
from . import paper as pencil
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
# The open book, on paper: as wide as a 4/3 window, and with its bookmarks as high as the largest size of the
# interface leaves (600). Its parts are placed from its centre, DROP under the centre of the window.
SPREAD, DROP = (960, 536), 20
ROW, MARK, CROSS = (420, 50), (132, 48), (40, 40)    # a recipe of the list, a bookmark, what closes
ON_PAGE, QUIET = (224, 44), (190, 32)                # make or follow, and under it stop following
LACKING = (236, 112, 92)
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
    is needed and kept, or "later" in its place for what is only told (a site asks for it). words and line are its name and what is said of it; state 1: known from the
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
            ingredient["later" if kept[0] == "later" else "keep"] = True
        parts.append({"name": f"needs_{order_of}", "components": {"recipes.Ingredient": ingredient}})
    return {"components": {"tag.Tag": {"tag": name}, "recipes.Recipe": made}, "parts": parts}


class _Screen:
    def __init__(self, kit, book, atlas, things, paper=None, sketches=None, ticks=True):
        self.ticks = ticks
        self.kit, self.book, self.atlas, self.things = kit, book, atlas, things
        self.paper, self.sketches = paper, sketches
        self.theme = kit.theme
        look = paper.look if paper else None
        self.ink = look.paper_ink if look else self.theme.text
        self.accent = pencil.OCHRE if look else self.theme.accent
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

    def button(self, name, order, action, size, atlas, at, dx, dy, parts, cells=None, layer=20, menu=None):
        theme = self.theme
        self.kit.places[name] = (at[0] * theme.screen[0] + dx, at[1] * theme.screen[1] + dy)
        press = {"menu": menu or self.menu, "order": order, "width": size[0], "height": size[1],
                 "normal_frame": 0, "focus_frame": 1, "disabled_frame": 2}
        if action:
            press["action"] = action
        if cells:          # (drawn for this screen; else the game's kit has them: Theme.cells)
            self.kit._drawn[atlas] = cells
        self.picture(name, atlas, at, dx, dy, (size[0] + 28, size[1] + 28), layer,
                     {"ui.Button": press, **parts})

    def back(self, name, at, dx, dy, size, layer, show):
        """What a page or a box is written on: the panel of the theme, or a loose page of paper."""
        if self.paper:
            sheet = self.paper.sheet(name, size[0], size[1], layer=self.theme.layer + layer)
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

    # --- the open book, on paper ------------------------------------------------------------

    def spread(self, title, categories, places, lines):
        """Two pages: the recipes of the category at the left, one a line; the one chosen at the right; the
        categories on bookmarks. A click, Enter or south chooses (not the pointer passing by: it would choose
        another one on its way to Make)."""
        theme, middle, look, ink = self.theme, (0.5, 0.5), self.paper.look, self.ink
        width, height = SPREAD
        left, right = -width / 4 + 4, width / 4 - 4
        at = lambda y: DROP + y                      # from the centre of the book to that of the window
        book = self.show(BOOK)
        faint = {**self.shadowed, "alpha": 66}
        self.made.append(self.kit._curtain(f"{self.menu}_shade", theme.shade, 0, book))
        # The bookmarks, under the pages (made first: their order in the game's list is the order of the tabs).
        cells = pencil.bookmarks(*MARK, look.paper, ink)
        self.kit._drawn["paper_mark_open"] = cells[3:]
        top = at(-height / 2 - 9)
        for i, (category, words) in enumerate(categories):
            dx = left - 148 + i * (MARK[0] + 12)
            tab = {"recipes.Tab": {"book": self.book, "category": category}}
            self.button(f"{self.menu}_tab_{category}", TABS + i, None, MARK, "paper_mark", middle, dx, top,
                        tab, cells[:3], 2)
            self.picture(f"{self.menu}_tab_{category}_mark", "paper_mark_open", middle, dx, top,
                         (MARK[0] + 28, MARK[1] + 28), 3, self.show(CATEGORY, when=CHOSEN, category=category))
            self.label(f"{self.menu}_tab_{category}_label", words, middle, dx, top - 6, 21,
                       self.show(CATEGORY, category=category))
        sheet = self.paper.sheet(f"{self.menu}_panel", width, height, True, theme.layer + 5)
        self.made.append(self.kit.place(f"{self.menu}_panel", middle, 0, DROP, {**sheet, **book}))
        self.label(f"{self.menu}_title", title, middle, left, at(-226), 36, book,
                   font=theme.title_font or theme.font)
        # The list: each drawing small, in the same pencil as the large one.
        small, size = self.atlas, (46, 46)
        if self.sketches:
            self.paper.listed = True
            small, size = f"{self.sketches}_list", (88, 55)
        rows = pencil.ruled(*ROW, ink)
        self.kit._drawn["paper_wash"] = [pencil.wash(*ROW)]
        self.kit._drawn["paper_tick"] = [pencil.tick(30, pencil.OCHRE)]
        for i in range(places):
            y = at(-162 + i * 60)
            slot = {"recipes.Slot": {"book": self.book, "index": i, "on_focus": False}}
            self.button(f"{self.menu}_place_{i}", PLACES + i, None, ROW, "paper_row", middle, left, y, slot, rows)
            self.picture(f"{self.menu}_place_{i}_mark", "paper_wash", middle, left, y, ROW, 22,
                         self.show(SLOT, 0, CHOSEN, i))
            for sign, when, tint in (("picture", KNOWN, {}), ("shadow", UNKNOWN, faint)):
                self.picture(f"{self.menu}_place_{i}_{sign}", small, middle, left - 152, y, size, 25,
                             self.show(SLOT, PICTURE, when, i), **tint)
            self.label(f"{self.menu}_place_{i}_name", title, middle, left - 92, y, 24,
                       self.show(SLOT, TITLE, KNOWN, i), (0, 0.5))
            self.label(f"{self.menu}_place_{i}_unnamed", "kit.question", middle, left - 92, y, 32,
                       self.show(SLOT, 0, UNKNOWN, i), (0, 0.5))
            if self.ticks:
                self.picture(f"{self.menu}_place_{i}_done", "paper_tick", middle, left + 178, y, (30, 30), 30,
                             self.show(SLOT, 0, MADE, i))
        # The one chosen: its drawing large, its name, what is said of it, what it asks for.
        drawing, size = self.sketches or self.atlas, (220, 138) if self.sketches else (112, 112)
        for sign, when, tint in (("sketch", KNOWN, {}), ("outline", UNKNOWN, faint)):
            self.picture(f"{self.menu}_{sign}", drawing, middle, right, at(-160), size, 25,
                         self.show(SELECTED, PICTURE, when), **tint)
        self.label(f"{self.menu}_name", title, middle, right, at(-66), 34, self.show(SELECTED, TITLE, KNOWN))
        self.label(f"{self.menu}_unnamed", "kit.question", middle, right, at(-66), 48,
                   self.show(SELECTED, when=UNKNOWN))
        self.label(f"{self.menu}_line", title, middle, right, at(-44), 20, self.show(SELECTED, TEXT, KNOWN),
                   (0.5, 0), wrap=width / 2 - 60)
        first, step = (26, 38) if lines <= 3 else (16, 93 // (lines - 1))
        for i in range(lines):
            y = at(first + i * step)
            self.picture(f"{self.menu}_need_{i}_picture", self.things, middle, right - 52, y, (30, 30), 25,
                         self.show(SELECTED, PICTURE, KNOWN, line=i))
            for name, when, colour in (("have", ENOUGH, None), ("short", SHORT, self.lacking)):
                self.label(f"{self.menu}_need_{i}_{name}", "kit.amount", middle, right + 18, y, 25,
                           self.show(SELECTED, HAVE, when, line=i), (1, 0.5), colour)
            self.label(f"{self.menu}_need_{i}_of", "kit.need", middle, right + 26, y, 25,
                       self.show(SELECTED, NEED, KNOWN, line=i), (0, 0.5))
        self.label(f"{self.menu}_all", "kit.ready", middle, right, at(147), 22,
                   self.show(SELECTED, when=CRAFTABLE), colour=self.accent)
        self.label(f"{self.menu}_spent", "kit.made", middle, right, at(147), 22, self.show(SELECTED, when=SPENT))
        # What can be done, centred under it all. (Make and Follow never show together. Stop following may
        # show with Make: it is a quieter line under them.)
        cells, quiet = pencil.pencil_box(*ON_PAGE, ink), pencil.ruled(*QUIET, ink)
        for name, order, words, action, when, shape, y, size, colour in (
                ("make", MAKE, "kit.make", "book_craft", CRAFTABLE, ("paper_button", ON_PAGE, cells), 186, 23, None),
                ("follow", KEEP, "kit.follow", "book_follow", FOLLOWABLE, ("paper_button", ON_PAGE, cells), 186, 23, None),
                ("unfollow", KEEP, "kit.unfollow", "book_unfollow", TRACKED, ("paper_link", QUIET, quiet), 224, 19,
                 look.paper_pale)):
            atlas, box, drawn = shape
            self.button(f"{self.menu}_{name}", order, action, box, atlas, middle, right, at(y),
                        self.show(SELECTED, when=when), drawn)
            self.label(f"{self.menu}_{name}_label", words, middle, right, at(y), size,
                       self.show(SELECTED, when=when), colour=colour)
        # The cross is for a pointer or a finger: the keys and the pad have Escape.
        cross = f"{self.menu}_cross"
        self.made.append(self.kit._pointer_menu(cross))
        self.button(f"{self.menu}_close", CLOSE, "book_close", CROSS, "paper_cross", middle, width / 2 - 40,
                    at(-226), book, pencil.cross(CROSS[0], ink), menu=cross)

    def box(self, lines):
        """The followed recipe, at the top right, seen while the book is closed."""
        corner = (1, 0)
        width, height = 260, 92 + 40 * lines
        left, top = -width - 16, 76
        if not self.paper:
            self.back(f"{self.menu}_followed", corner, left + width / 2, top + height / 2, (width, height), -40,
                      self.show(FOLLOWED))
        # On paper, as high as what the recipe asks for: a page for each count of lines, all from the same top,
        # each shown if there is such a line, so that the longest of them covers the others.
        for n in range(1, lines + 1) if self.paper else ():
            name, tall = f"{self.menu}_followed" + (f"_{n}" if n > 1 else ""), 92 + 40 * n
            sheet = self.paper.sheet(name, width, tall, layer=self.theme.layer - 44 + n, shadow=False)
            show = self.show(FOLLOWED, line=n - 1) if n > 1 else self.show(FOLLOWED)
            self.made.append(self.kit.place(name, corner, left + width / 2, top + tall / 2, {**sheet, **show}))
        drawing, size = self.atlas, (48, 48)
        if self.paper and self.sketches:
            drawing, size = f"{self.sketches}_list", (64, 40)
        self.picture(f"{self.menu}_followed_picture", drawing, corner, left + 38, top + 34, size, -35,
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
        badge = ("paper_tick", {}) if self.paper else ("kit_badge", {"frame": 1})
        self.picture(f"{self.menu}_followed_ready", badge[0], corner, left + width - 24, top + 20, (34, 34),
                     -30, self.show(FOLLOWED, when=CRAFTABLE), **badge[1])


def screen(kit, categories, book="book", places=5, lines=3, atlas="things", things=None, title="kit.book",
           blocked=("pause", "ended"), corner=True, found=None, paper=None, sketches=None, ticks=True):
    """The entities of the book: its rules, its page, the box of the followed recipe and a button in the
    corner. categories is (name, words) in the order of the tabs; places how many recipes a category
    shows at most, lines how many things one asks for at most; atlas holds the pictures of the recipes,
    things those of what they ask for (none: atlas). blocked names up to two toggles under which it does
    not open; found, a toggle that must be on for there to be a book at all (then only the first of blocked
    counts). paper is a hud.Hud: the book is an open notebook, two pages of its paper (spread; its save_art
    draws them), at most six recipes and four things each; sketches an atlas of drawings, its frames numbered
    as the recipes' pictures (a Hud's own: "hud_sketch", drawn small for the list too), in place of the
    pictures of atlas. ticks: what was made is marked in the list (False: a book of things made again and again)."""
    made = _Screen(kit, book, atlas, things or atlas, paper, sketches, ticks)
    theme = kit.theme
    style = theme.style if theme.style not in ("line", "mark") else "round"
    if not paper:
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
    (made.spread if paper else made.page)(title, categories, places, lines)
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
