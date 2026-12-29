"""What a game shows over its world while it is played: what is aimed at and what can be done with it, what
is carried, what was just gained, what there is to do, the time of day, a notebook, what people say. Discreet:
a thing is there only while it is of use, and as wide as its words, in every language. Made for a view in the
first person; most of it serves any game. See docs/HUD.md and games/ilot.

    hud = Hud(kit)
    scene += hud.device() + hud.aim() + hud.stores(STORES) + hud.gains(STORES) + hud.goals(GOALS)
    ...
    hud.save_art()          # its pictures, in the game's art/ folder
"""
import os

from . import icons, paper
from .icons import draw
from .menus import active
from .pictures import Picture, box, clamp, kept_atlas, mix, save_atlas

AMOUNT, NUMBER = "reserve.Reserve.amount", "rules.Number.value"
HEAVY = (255, 128, 104)         # near the most one can carry, and the last of a tool
KEYS, PAD, TOUCH = 0, 1, 2      # the number of the tag hud_device: what the player holds now
CELL = 48                       # points of a cell of the boxes


class Look:
    """Colours (red, green, blue, and how solid from 0 to 1) and sizes, in pixels of the window."""
    ink, pale, gold = (244, 239, 230), (214, 208, 196), (255, 226, 173)
    mark = (255, 207, 122)
    glass, edge = (12, 16, 22, 0.58), (255, 255, 255, 0.13)
    key, key_ink = (255, 236, 204, 0.96), (26, 20, 16)
    paper, paper_ink, paper_pale = (238, 224, 194), (62, 44, 30), (128, 102, 76)
    lacking = (178, 62, 40)
    shadow = 150
    prompt, thought, talk, goal, line, small, count = 21, 21, 24, 20, 18, 18, 20
    icon = 27
    edge_gap = 26               # from the edges of the window
    layer = 700


# The boxes, by their number in the atlas hud_box: name, corner (pixels), margin, radius.
BOXES = {"pill": (24, 1, 99), "panel": (18, 1, 12), "key": (10, 1, 6), "row": (13, 1, 9), "row_on": (13, 1, 9),
         "paper": (26, 9, 4), "bar": (6, 1, 99), "button": (24, 1, 99), "veil": (60, 0, 99), "talk": (18, 1, 12),
         "cell": (13, 1, 7), "cell_on": (13, 1, 7)}  # (on paper)
SIGNS = ["dot", "ring", "diamond", "todo", "done", "next", "before", "after", "sun", "moon", "touch", "use", "jump",
         "book", "pause", "run"]


class Hud:
    """The pieces of one scene. things are the pictures of what is carried (names of icons.ICONS); eye the tag
    of the entity that has the interact3d.Aim; keys the words of the key that uses what is aimed at, on a
    keyboard and on a pad."""

    def __init__(self, kit, things=(), look=None, eye="eye", keys=("hud.key.use", "hud.pad.use"), sketches=None,
                 faces=None):
        self.kit, self.look, self.eye, self.keys = kit, look or Look(), eye, keys
        self.things = list(things)
        self.faces = dict(faces or {})          # who speaks, {name: a PNG as wide as tall}; <speaker> is their usual face
        self.sketches = dict(sketches or {})    # the drawings of the notebook, {name: shapes of icons.py}
        self.sheets = {}                        # pages drawn to their size, {name: (width, height, open book)}
        self.listed = False                     # whether the drawings are also wanted small, for a list
        self.touched = []
        self.count = 0

    # The words it needs itself, to add to those of the game.
    WORDS = {
        "fr": {"hud.none": " ", "hud.space": " ", "hud.number": "{value}", "hud.time": "Jour {day} · {hour} h {minute}",
               "hud.key.use": "E", "hud.pad.use": "X", "hud.load": "{value} kg", "hud.load.limit": "/ {value} kg"},
        "en": {"hud.none": " ", "hud.space": " ", "hud.number": "{value}", "hud.time": "Day {day} · {hour}:{minute}",
               "hud.key.use": "E", "hud.pad.use": "X", "hud.load": "{value} kg", "hud.load.limit": "/ {value} kg"},
    }

    # --- small parts ---------------------------------------------------------------------------------

    def _name(self, what):
        self.count += 1
        return f"hud_{what}_{self.count}"

    def frame(self, kind, pad=(12, 8), **more):
        corner, margin, _ = BOXES[kind]
        return {"ui.Frame": {"atlas": "hud_box", "frame": list(BOXES).index(kind), "corner": corner, "margin": margin,
                             "pad_x": pad[0], "pad_y": pad[1], "layer": self.look.layer, **more}}

    def sheet(self, name, width, height, open_book=False, layer=None, shadow=True):
        """A page of paper drawn to its size (paper.py), with its grain and its worn edges, where the box "paper"
        would stretch them: an open notebook, its cover and its fold (open_book), or a loose page. A sprite to
        put at a Position; save_art draws it. shadow: under a loose page."""
        self.sheets[name] = (round(width), round(height), open_book, shadow)
        grow = 0 if open_book else 2 * paper.SHADOW
        return {"sprite2d.Sprite": {"atlas": f"hud_sheet_{name}", "width": width + grow, "height": height + grow,
                                    "screen": True, "unlit": True,
                                    "layer": self.look.layer if layer is None else layer}}

    def text(self, words, size, colour=None, pivot=(0, 0.5), **more):
        colour = colour or self.look.ink
        return {"text2d.Text": {"string": words, "font": self.kit.theme.font, "size": size, "screen": True,
                                "pivot_x": pivot[0], "pivot_y": pivot[1], "red": colour[0], "green": colour[1],
                                "blue": colour[2], "shadow": self.look.shadow, "in_pause": False, **more}}

    def sprite(self, picture, size, colour=(255, 255, 255), layer=2, **more):
        atlas = "hud_sign" if picture in SIGNS else "hud_thing"
        cells = SIGNS if picture in SIGNS else self.things
        return {"sprite2d.Sprite": {"atlas": atlas, "frame": cells.index(picture), "width": size, "height": size,
                                    "screen": True, "unlit": True, "layer": self.look.layer + layer, "red": colour[0],
                                    "green": colour[1], "blue": colour[2], **more}}

    def stack(self, what, at, dx, dy, pivot, extra=None, tag=None, **shape):
        """A row (or with vertical a column) at a point of the window; its things are made by item."""
        tag = tag or self._name(what)
        return tag, self.kit.place(tag, at, dx, dy, {
            "tag.Tag": {"tag": tag}, "ui.Stack": {"pivot_x": pivot[0], "pivot_y": pivot[1], **shape}, **(extra or {})})

    def item(self, stack, order, *parts, tag=None, **room):
        """A thing of a stack: its components, and its width and height when they are not its own."""
        made = {"transform2d.Position": {}, "ui.StackItem": {"stack": stack, "order": order, **room}}
        for part in parts:
            made.update(part)
        name = tag or self._name("item")
        if tag:
            made["tag.Tag"] = {"tag": tag}
        return self.kit.thing(name, made)

    def inner(self, stack, order, *parts, **shape):
        """A row inside a stack: its tag, and its entity."""
        tag = self._name("row")
        return tag, self.item(stack, order, {"ui.Stack": shape}, *parts, tag=tag)

    def follow(self, source, field, target, onto, **curve):
        """A bind.Bind of its own, for an entity that has one already."""
        return self.kit.thing(self._name("follows"), {"bind.Bind": {"source": field, "from": source, "target": target,
                                                                   "onto": onto, **curve}})

    @staticmethod
    def when(source, field=NUMBER, low=1, high=1e9, also=None, cycle=0):
        """Shown only while a number is between two others; also: a second one, (tag, field, low, high). cycle: the
        first goes round (24: the hour of any day)."""
        shown = {"source": field, "from": source, "min": low, "max": high, **({"cycle": cycle} if cycle else {})}
        if also:
            shown.update(zip(("also_from", "also", "also_min", "also_max"), also))
        return {"bind.ShownWhen": shown, "transform2d.Hidden": {}}

    def _device(self, *kinds):
        return self.when("hud_device", low=min(kinds), high=max(kinds))

    def away(self, ends=None, toggle="hud_away"):
        """What put_away follows: a toggle that is on during the pause of the kit, and from the action ends (the one
        given to Kit.chapter_end)."""
        return [self.kit.thing(toggle, {"tag.Tag": {"tag": toggle}, "toggle.Toggle": {
            "action": "pause", "off": "resume", "while_paused": True, **({"turn_on": ends} if ends else {})},
            **active("options", True, "ended", True)})]

    def put_away(self, entities, toggle="hud_away"):
        """The same entities, not seen while the toggle is on: a menu is not drawn over empty boxes. What has two
        reasons to be seen already (a page of the notebook) and what is said stay as they are."""
        off = (toggle, "toggle.Toggle.on", 0, 0)
        for one in entities:
            parts = one["components"]
            by_number, by_toggle = parts.get("bind.ShownWhen"), parts.get("toggle.ShownBy")
            if "also" in (by_number or by_toggle or {}):
                continue
            if by_number is not None:
                by_number.update(zip(("also_from", "also", "also_min", "also_max"), off))
            elif by_toggle is not None:
                by_toggle.update({"also": toggle, "also_inverse": True})
            elif "transform2d.Hidden" not in parts and {"text2d.Text", "sprite2d.Sprite", "ui.Frame"} & set(parts):
                parts.update(self.when(*off))
        return entities

    # --- what the player holds -------------------------------------------------------------------------

    BINDINGS = {
        "hud_by_keys": {f"key:{key}": 1 for key in (
            "w", "a", "s", "d", "z", "q", "e", "f", "b", "r", "space", "tab", "return", "escape", "left_shift", "up",
            "down", "left", "right", "1", "2", "3")},
        "hud_by_pad": {f"pad:{key}": 1 for key in (
            "south", "east", "west", "north", "start", "dpad_up", "dpad_down", "dpad_left", "dpad_right", "left_shoulder",
            "right_shoulder", "left_stick_up", "left_stick_down", "left_stick_left", "left_stick_right",
            "right_trigger", "left_trigger")},
        "touch_down": {"touch:down": 1},
    }

    def device(self):
        """Knows whether the player holds a keyboard, a pad or a touch screen: the last one used. The keys that
        are shown follow it. Its actions are in Hud.BINDINGS, for input.json."""
        made = [self.kit.thing("hud_device", {"tag.Tag": {"tag": "hud_device"}, "rules.Number": {}})]
        for number, action in enumerate(self.BINDINGS):
            made.append(self.kit.thing(f"hud_device_{number}", {"rules.OnAction": {
                "action": action, "source": "hud_device", "field": NUMBER, "value": number}}))
        return made

    def key(self, stack, order, words, pad=None, also=None):
        """The cap of a key: its letter on a keyboard, that of the button on a pad, nothing on a touch
        screen. also: what else must be true (Hud.when)."""
        held = lambda kind: self.when("hud_device", low=kind, high=kind, also=also)
        made = []
        cap = lambda string, *more: self.item(stack, order, self.text(
            string, self.look.prompt - 3, self.look.key_ink, (0.5, 0.5), shadow=0), self.frame("key", (9, 4), width=30,
                                                                                         layer=self.look.layer + 1), *more)
        made.append(cap(words, held(KEYS)))
        if pad:
            made.append(cap(pad, held(PAD)))
        return made

    # --- the point aimed at ------------------------------------------------------------------------------

    def aim(self, hidden=None, at=(0.5, 1), dy=-66):
        """A dot in the middle of the view, a ring around it once there is something to use, and what that does,
        with its key, in a pill. hidden: components of what hides the dot (a talk, a notebook)."""
        look = self.look
        seen = {"bind.Bind": {"source": "interact3d.Aim.has_target", "from": self.eye, "target": "sprite2d.Sprite.alpha",
                              "out_high": 220}}
        tag, pill = self.stack("prompt", at, 0, dy, (0.5, 0.5), {
            **self.frame("pill", (12, 8), height=46, alpha=0), "bind.Bind": {
                "source": "interact3d.Aim.has_target", "from": self.eye, "target": "ui.Frame.alpha", "out_high": 255}},
                               gap=12)
        cap = lambda words, device: self.item(tag, 0, self.text(
            words, look.prompt - 2, look.key_ink, (0.5, 0.5), shadow=0, alpha=0), self.frame(
                "key", (9, 3), width=30, layer=look.layer + 1), {"interact3d.Prompt": {"own_text": True}}, self._device(device))
        return [
            self.kit.place("hud_dot", (0.5, 0.5), 0, 0, {**self.sprite("dot", 26, alpha=215), **(hidden or {})}),
            self.kit.place("hud_ring", (0.5, 0.5), 0, 0, {**self.sprite("ring", 26, alpha=0), **seen}),
            pill, cap(self.keys[0], KEYS), cap(self.keys[1], PAD),
            self.item(tag, 0, self.sprite("touch", 30, alpha=0), seen, self._device(TOUCH)),
            self.item(tag, 1, self.text("hud.none", look.prompt, alpha=0), {"interact3d.Prompt": {}}),
            # The pill ends as far from the words as it begins from the key.
            self.item(tag, 2, self.text("hud.space", look.prompt, alpha=0, shadow=0), {"interact3d.Prompt": {
                "own_text": True}}, width=1)]

    def prompt(self, words, keys, source, field, at=(0.5, 1), dy=-66):
        """What a key does here and now, as aim says it of what is looked at, while a number is over 0 (from 1 up: at
        once): a site to bring things to, a shore to step on. keys: the words of its caps, on a keyboard and on a pad."""
        look = self.look
        shows = lambda target: {"bind.Bind": {"source": field, "from": source, "target": target, "out_high": 255}}
        tag, pill = self.stack("prompt", at, 0, dy, (0.5, 0.5), {
            **self.frame("pill", (12, 8), height=46, alpha=0), **shows("ui.Frame.alpha")}, gap=12)
        made = [pill, self.item(tag, 1, self.text(words, look.prompt, alpha=0), shows("text2d.Text.alpha")),
                self.item(tag, 0, self.sprite("touch", 30, alpha=0), shows("sprite2d.Sprite.alpha"), self._device(TOUCH))]
        for key, device in zip(keys, (KEYS, PAD)):
            cap = self._name("cap")
            made += [self.item(tag, 0, self.text(key, look.prompt - 2, look.key_ink, (0.5, 0.5), shadow=0, alpha=0), self.frame(
                "key", (9, 3), width=30, layer=look.layer + 1, alpha=0), shows("ui.Frame.alpha"), self._device(device), tag=cap),
                self.follow(source, field, "text2d.Text.alpha", cap, out_high=255)]
        return made

    # --- what is carried ----------------------------------------------------------------------------------

    def stores(self, kinds, field=AMOUNT, at=(0, 0), dy=None):
        """What there is, in pictures and numbers, and only what there is: {tag of the stock: picture}. In a corner
        (what is carried), or at the top, at=(0.5, 0): what a camp has put by."""
        look = self.look
        dx = look.edge_gap * (1 - 2 * at[0])
        tag, pill = self.stack("stores", at, dx, look.edge_gap * (1 - 2 * at[1]) if dy is None else dy, at, self.frame(
            "pill", (16, 8), height=44), gap=18)
        made = [pill]
        for order, (kind, picture) in enumerate(kinds.items()):
            row, entity = self.inner(tag, order, gap=5)
            count = f"hud_count_{kind}"
            made += [entity, self.item(row, 0, self.sprite(picture, look.icon), self.when(kind, field)),
                     self.item(row, 1, self.text("hud.number", look.count), self.when(kind, field), {"bind.Bind": {
                         "source": field, "from": kind, "target": "text2d.Text.value", "copy": True}}, tag=count)]
        return made

    def load(self, kinds, weight=None, limit=None, words="hud.load", field=AMOUNT, dy=None, size=22):
        """What one carries, small, in the bottom right corner, and only what there is: {tag of the stock: picture}. When
        it is heavy: weight is the (tag, field) of what it all weighs and limit the most one can carry (a number, or where it
        is read when it changes), said under it
        ("{value} kg", and words + ".limit": "/ {value} kg"), red near the limit."""
        look = self.look
        foot = -look.edge_gap if dy is None else dy
        tag, column = self.stack("load", (1, 1), -look.edge_gap, foot, (1, 1), self.frame("pill", (12, 7)),
                                 vertical=True, align=1, gap=6)
        row, entity = self.inner(tag, 0, gap=12)
        made = [column, entity]
        for order, (kind, picture) in enumerate(kinds.items()):
            inner, one = self.inner(row, order, gap=4)
            made += [one, self.item(inner, 0, self.sprite(picture, size), self.when(kind, field)),
                     self.item(inner, 1, self.text("hud.number", look.small), self.when(kind, field), {"bind.Bind": {
                         "source": field, "from": kind, "target": "text2d.Text.value", "copy": True, "step": 1}})]
        if weight:
            moves = isinstance(limit, tuple)
            some, count = lambda: self.when(*weight, 0.01), self._name("weight")
            line, entity = self.inner(tag, 1, gap=5)
            made += [entity, self.item(line, 0, self.text(words, look.small, look.pale), some(), {"bind.Bind": {
                "source": weight[1], "from": weight[0], "target": "text2d.Text.value", "copy": True, "step": 0.5}}, tag=count),
                self.item(line, 1, self.text(f"{words}.limit", look.small, look.pale, value=0 if moves else limit), some(), {"bind.Bind": {
                    "source": limit[1], "from": limit[0], "target": "text2d.Text.value", "copy": True}} if moves else {})]
            # Near the limit: a share of it, or the last kilos when it changes.
            source, near, over = ((limit[0], "reserve.Load.free"), 7.5, 2.5) if moves else (weight, 0.85 * limit, 0.95 * limit)
            for channel, low, high in zip(("red", "green", "blue"), look.pale, HEAVY):
                made.append(self.follow(*source, f"text2d.Text.{channel}", count, low=near, high=over,
                                        out_low=low, out_high=high))
        return made

    def tools(self, tools, hands, field="phase.Phase.current", dy=None, size=30, gap=6):
        """The tools one has, in a row over what is carried, from the right, each at its own place; the one in the hand is
        bright, the others faint: [(picture, (tag, field) of what is over 0 while one has it, the value of field on hands
        while it is held, worn)]. worn: the (tag, field) of what is left of it, from 0 to 1, a line under its picture that
        shortens and reddens; None for a tool that does not wear."""
        look, made = self.look, []
        dy = -look.edge_gap - 82 if dy is None else dy      # (clear of the two lines of what is carried)
        for order, (picture, has, held, worn) in enumerate(tools):
            if picture not in self.things:
                self.things.append(picture)
            dx = -look.edge_gap - 6 - size / 2 - order * (size + 12 + gap)
            seen = lambda: self.when(*has, 0.01)
            box = lambda kind, layer: self.frame(kind, (0, 0), width=size + 12, height=size + 12, layer=look.layer + layer)
            made += [self.kit.place(self._name("tool"), (1, 1), dx, dy, {
                **self.sprite(picture, size, alpha=150), **box("panel", 0), **seen()}),
                self.kit.place(self._name("tool_held"), (1, 1), dx, dy, {
                    **self.sprite(picture, size, layer=3), **box("row_on", 1), **self.when(hands, field, held, held)})]
            if worn:
                bar, wide = self._name("wear"), size - 4
                line = {"atlas": "kit_plain", "height": 4, "pivot_x": 0, "screen": True, "unlit": True}
                under = ((1, 1), dx - wide / 2, dy + size / 2 + 1)
                made += [self.kit.place(self._name("wears"), *under, {
                    "sprite2d.Sprite": {**line, "width": wide, "layer": look.layer + 1, **_rgb(look.glass), "alpha": 170}, **seen()}),
                    self.kit.place(bar, *under, {"tag.Tag": {"tag": bar}, "sprite2d.Sprite": {
                        **line, "width": wide, "layer": look.layer + 2, **_rgb(look.ink)}, **seen(), "bind.Bind": {
                            "source": worn[1], "from": worn[0], "target": "sprite2d.Sprite.width", "out_high": wide}})]
                for channel, low, high in zip(("red", "green", "blue"), HEAVY, look.ink):
                    made.append(self.follow(*worn, f"sprite2d.Sprite.{channel}", bar, low=0.1, high=0.35, out_low=low, out_high=high))
        return made

    def gains(self, kinds, field=AMOUNT, at=(0, 0), dx=None, dy=None):
        """What was just picked up, for a moment, under what is carried: {tag: (picture, words)}, words
        with a {value}."""
        look = self.look
        tag, column = self.stack("gains", at, look.edge_gap + 14 if dx is None else dx,
                                 look.edge_gap + 56 if dy is None else dy, (0, 0), vertical=True, align=0, gap=14)
        made = [column]
        for order, (kind, (picture, words)) in enumerate(kinds.items()):
            gain = {"ui.Gain": {"source": kind, "field": field}}
            row, entity = self.inner(tag, order, self.frame("pill", (14, 5), alpha=0), gain, gap=8)
            made += [entity, self.item(row, 0, self.sprite(picture, look.icon, alpha=0), gain),
                     self.item(row, 1, self.text(words, look.line, alpha=0), gain)]
        return made

    # --- what there is to do --------------------------------------------------------------------------------

    def goals(self, steps, top=None):
        """The step that is on, in the other corner: {tag of its toggle: (title, [line...])}. A line is its
        words, or (words, tag, field, how many): its {value} counts up to it, and its circle becomes a tick; both stay
        until the step is over, even if what was gathered is spent. A fifth thing, the picture of what is counted, comes
        before the words. A step is seen while the toggle.Toggle of its tag
        is on. The entity of the line "goal.fire.logs" is named hud_goal_fire_logs."""
        look = self.look
        made = []
        for step, (title, lines) in steps.items():
            on = self.when(step, "toggle.Toggle.on")
            tag, panel = self.stack("goals", (1, 0), -look.edge_gap, look.edge_gap + 56 if top is None else top, (1, 0),
                                    {**self.frame("panel", (18, 12)), **on}, vertical=True, align=0, gap=7)
            head, entity = self.inner(tag, 0, on, gap=9)
            made += [panel, entity, self.item(head, 0, self.sprite("diamond", 15, look.gold), on),
                     self.item(head, 1, self.text(title, look.goal, look.gold), on)]
            for order, line in enumerate(lines, 1):
                made += self._goal_line(tag, order, line, on, step)
        return made

    def _goal_line(self, tag, order, line, on, step):
        look = self.look
        row, entity = self.inner(tag, order, on, gap=9)
        words, source, field, most, *picture = (line, None, None, 0) if isinstance(line, str) else line
        name = f"hud_{words.replace('.', '_')}"
        made = [entity, self.item(row, 2, self.text(words, look.line), on, tag=name)]
        if picture:
            made.append(self.item(row, 1, self.sprite(picture[0], look.line + 5), on))
        if not source:
            return [*made, self.item(row, 0, self.sprite("todo", 16, look.pale), on)]
        # Reached is said until the end of the step: counted only while it is on, or what an earlier one gathered
        # would be reached already.
        made.append(self.item(row, 0, self.sprite("todo", 16, look.pale), on, tag=f"{name}_sign"))
        counts = {"from": source, "source": field, "holds": True, "rests": True}
        for part, onto, curve in (
                ("sign", f"{name}_sign", {"target": "sprite2d.Sprite.frame", "low": most - 0.02, "high": most - 0.01,
                                          "out_low": SIGNS.index("todo"), "out_high": SIGNS.index("done")}),
                ("count", name, {"target": "text2d.Text.value", "high": most, "out_high": most, "step": 1})):
            made.append(self.kit.thing(f"{name}_{part}s", {"bind.Bind": {**counts, "onto": onto, **curve},
                                                           **active(step)}))
        return made

    def time(self, source, field, words="hud.time", length=24, day=(6, 19)):
        """The day and the hour, over the goals: the number field, in hours since the first midnight. A sun from the
        first hour of day to the second, else a moon, day after day (length: the hours of one)."""
        look = self.look
        tag, row = self.stack("time", (1, 0), -look.edge_gap, look.edge_gap, (1, 0), self.frame(
            "pill", (16, 8), height=44), gap=8)
        return [row, self.item(tag, 0, self.sprite("sun", 22), self.when(source, field, *day, cycle=length)),
                self.item(tag, 0, self.sprite("moon", 20), self.when(
                    source, field, day[1] + 0.001, length + day[0] - 0.001, cycle=length)),
                self.item(tag, 1, self.text(words, look.small, look.ink), {"bind.Bind": {
                    "source": field, "from": source, "target": "text2d.Text.value", "copy": True}})]

    def gauge(self, words, source, field, high=1.0, low=0.0, when=None, at=(0.5, 1), dy=-178, length=220, colour=None,
              value=None, dx=0, picture=None, beats=None, size=24,
              thick=6):
        """A bar that fills under a few words: a fire that burns down, something being built. when: components of what
        shows it (Hud.when), so that it is there only while it is of use. value: (tag, field) of the {value} of
        the words, when they have one. dx: pixels aside of the point at. thick: how high the bar is. picture: a picture of icons.ICONS, size
        pixels wide, at the left of the bar, instead of the words (words: None); it beats slowly while the number is
        beats or under."""
        look = self.look
        when = when or {}
        says = {} if value is None else {"bind.Bind": {"source": value[1], "from": value[0],
                                                       "target": "text2d.Text.value", "copy": True, "step": 1}}
        trough = {**self.frame("bar", (0, 0), width=length + 6, height=2 * thick), **when}
        bar = [self.kit.place(self._name("gauge"), at, dx, dy, trough),
               self.kit.place(self._name("gauge_bar"), at, dx - length / 2, dy, {
                    "sprite2d.Sprite": {"atlas": "kit_plain", "width": 0, "height": thick, "pivot_x": 0, "screen": True,
                                        "unlit": True, "layer": look.layer + 1, **_rgb(colour or look.mark)},
                    "bind.Bind": {"source": field, "from": source, "target": "sprite2d.Sprite.width", "low": low,
                                  "high": high, "out_high": length}, **when})]
        if picture:
            return [*bar, self._beating(picture, size, at, dx - length / 2 - size / 2 - 9, dy, source, field, beats,
                                        when)]
        return [*bar, self.kit.place(self._name("gauge_words"), at, dx, dy - 30, {
            **self.text(words, look.small, pivot=(0.5, 0.5)), **self.frame("pill", (14, 5), layer=look.layer - 1),
            **says, **when})]

    def _beating(self, picture, size, at, dx, dy, source, field, beats, when):
        """The picture of a gauge: it swells and settles in a slow loop while the number is beats or under."""
        if picture not in self.things:
            self.things.append(picture)
        name = self._name("gauge_picture")
        parts = {**self.sprite(picture, size), **when}
        if beats is not None:
            parts.update({
                "tag.Tag": {"tag": name}, "transform2d.Scale": {"factor": 1},
                "tween2d.Track": {"field": "transform2d.Scale.factor", "keys": 3, "smooth": True, "loop": True,
                                  "t0": 0, "v0": 1, "t1": 28, "v1": 1, "t2": 72, "v2": 1},
                "bind.Bind": {"source": field, "from": source, "target": "tween2d.Track.v1", "onto": name,
                              "low": beats, "high": beats + 0.5, "out_low": 1.35, "out_high": 1}})
        return self.kit.place(name, at, dx, dy, parts)

    # --- what is said ----------------------------------------------------------------------------------------

    def news(self, words, action, colour=None, size=40, seconds=2.6, at=(0.5, 0.27)):
        """Something great, said large for a moment when an action comes: a first tool, a fire that takes."""
        name = self._name("news")
        last = int(seconds * 60)
        return [self.kit.place(name, at, 0, 0, {
            **self.text(words, size, colour or self.look.gold, (0.5, 0.5), alpha=0), "tag.Tag": {"tag": name}, **self.frame(
                "veil", (70, 34), layer=self.look.layer - 1), "tween2d.Track": {"field": "text2d.Text.alpha", "start": action, "again": True, "keys": 4, "smooth": True, "let_go": True,
                              "t0": 0, "v0": 0, "t1": 14, "v1": 255, "t2": last, "v2": 255, "t3": last + 40, "v3": 0}})]

    def leans_in(self, wide, close, opened, closed, eye="eye", ticks=40):
        """The view draws nearer to who speaks while a talk is held: from the angle wide of the camera (its fov) to
        close and back, on the actions opened and closed. Their face is then well over the box of the talk."""
        return [self.kit.thing(self._name("leans"), {"tween2d.Track": {
            "field": "camera3d.Camera.fov", "onto": eye, "start": action, "again": True, "keys": 2, "smooth": True, "let_go": True,
            "t0": 0, "v0": start, "t1": ticks, "v1": end}})
            for action, start, end in ((opened, wide, close), (closed, close, wide))]

    def thoughts(self, tag="thoughts", dy=-122, wrap=700, yields_to="talk", **conversation):
        """What is said while the game goes on, low in the view: what the player's own character thinks, and with a
        speaker what someone says at the oars, on a walk, over a radio, their name before it. A dialogue.Conversation
        whose lines go by themselves (give them a hold); a dialogue.Start with busy 1 waits for the one before.
        Nothing is said over the conversation yields_to (none: ""), the box of Hud.talk: it waits for its end."""
        there = {"dialogue.ShownWhile": {"on": tag}, "transform2d.Hidden": {}}
        row, pill = self.stack("thought", (0.5, 1), 0, dy, (0.5, 0.5), {
            **self.frame("pill", (22, 9), alpha=235), **there}, gap=12)
        words = lambda **more: self.text("hud.none", self.look.thought, **more)
        return [self.kit.thing(tag, {"tag.Tag": {"tag": tag}, "dialogue.Conversation": {
                    "speed": 38, **({"yields_to": yields_to} if yields_to else {}), **conversation}}), pill,
                self.item(row, 0, words(), {"dialogue.SpeakerName": {"on": tag}}, there),
                self.item(row, 1, words(wrap=wrap), {"dialogue.Said": {"on": tag}}, there)]

    def lines(self, talks, names=None, hold=2.6):
        """The lines and answers of talks, {name: ([(speaker or None for a thought, key of the words, *more)],
        [(key, talk the answer goes to, *more)])}; names: only these. more: {"line": {…}} and {"choice": {…}} are
        fields of dialogue.Line and dialogue.Choice, the rest components (dialogue.Condition, dialogue.Effect). A
        thought stays hold seconds once it is written."""
        made = []

        def add(kind, own, key, more):
            parts = {f"dialogue.{kind}": own}
            for one in more:
                own.update(one.get(kind.lower(), {}))
                if isinstance(own.get("face"), str):  # the name of a face
                    own["face"] = list(self.faces).index(own["face"])
                parts.update({name: values for name, values in one.items() if "." in name})
            made.append(self.kit.thing(key.replace(".", "_"), parts))
        for name in talks if names is None else names:
            said, answers = talks[name]
            for order, (speaker, key, *more) in enumerate(said):
                add("Line", {"talk": name, "order": order, "text": key,
                             **({"speaker": speaker} if speaker else {"hold": hold})}, key, more)
            for order, (key, to, *more) in enumerate(answers):
                add("Choice", {"talk": name, "order": order, "text": key, "to": to}, key, more)
        return made

    def speakers(self, colours):
        """Who speaks: {id: (red, green, blue) of the name}; their names are the words name.<id>, and their usual face
        the one of faces that has their id."""
        return [self.kit.thing(f"{who}_speaks", {"dialogue.Speaker": {
            "id": who, "name": f"name.{who}", "red": red, "green": green, "blue": blue,
            **({"face": list(self.faces).index(who)} if who in self.faces else {})}})
            for who, (red, green, blue) in colours.items()]

    def talk(self, tag="talk", advance="accept", accept="accept", rows=4, width=760, dy=-46, click="menu_click", face=140,
             **conversation):
        """The box of a talk: who speaks, what they say, and the answers, which are buttons (keys, pad, mouse,
        finger). opened and closed are the actions that hold the player still and let them go."""
        look = self.look
        menu = f"{tag}_answers"
        there = {"dialogue.ShownWhile": {"on": tag}, "transform2d.Hidden": {}}
        column, panel = self.stack("talk", (0.5, 1), 0, dy, (0.5, 1), {
            **self.frame("talk", (30, 18), width=width), **there}, vertical=True, align=0, gap=10)
        made = [
            self.kit.thing(tag, {"tag.Tag": {"tag": tag}, "dialogue.Conversation": {"advance": advance, **conversation}}),
            panel,
            # As wide as the box: the words begin at its left, however few they are.
            self.item(column, 99, there, width=width - 60, height=1),
            self.item(column, 0, self.text("hud.none", look.goal, look.gold), {"dialogue.SpeakerName": {"on": tag}}, there),
            self.item(column, 1, self.text("hud.none", look.talk, wrap=width - 60), {"dialogue.Said": {"on": tag}}, there),
            self.kit.thing(f"{menu}_menu", {"ui.Menu": {
                "group": menu, "up": "menu_up", "down": "menu_down", "accept": accept, "use_pointer": True,
                "pointer_x": "pointer_x", "pointer_y": "pointer_y", "click": click}}),
            # There is more: a small mark in the corner, that breathes.
            self.kit.place(f"hud_{tag}_more", (0.5, 1), width / 2 - 24, dy - 20, {
                **self.sprite("next", 16, look.gold), "transform2d.Hidden": {},
                "dialogue.ShownWhile": {"on": tag, "writing": False, "choosing": False},
                "tween2d.Track": {"field": "sprite2d.Sprite.alpha", "keys": 3, "t0": 0, "v0": 255, "t1": 40, "v1": 90,
                                  "t2": 80, "v2": 255, "loop": True}})]
        if self.faces:  # beside the box, on its line: the box grows with the answers, the face stays
            made.append(self.kit.place(f"hud_{tag}_face", (0.5, 1), -width / 2 - 10, dy + 18, {
                **self.frame("talk", (0, 0)),
                "sprite2d.Sprite": {"atlas": "hud_face", "width": face, "height": face, "pivot_x": 1, "pivot_y": 1,
                                    "screen": True, "unlit": True, "layer": look.layer + 1},
                "dialogue.SpeakerFace": {"on": tag}, "transform2d.Hidden": {}}))
        for row in range(rows):
            made.append(self.item(column, 2 + row, self.text("hud.none", look.goal), self.frame("row", (16, 8), width=width - 60), {
                "dialogue.ChoiceRow": {"on": tag, "row": row}, "transform2d.Hidden": {},
                "ui.Button": {"menu": menu, "order": row, "normal_frame": list(BOXES).index("row"),
                              "focus_frame": list(BOXES).index("row_on"), "disabled_frame": list(BOXES).index("row")}}))
        return made

    # --- the notebook --------------------------------------------------------------------------------------------

    def notebook(self, pages, toggle="notebook", page="notebook_page", field=NUMBER, keys=(), at=(0, 0.5), dx=34,
                 width=330, height=440, turns=None):
        """An open page at the side of the view, while the toggle is on: what can be built. pages: (name of its
        drawing, title, words or None, {picture: (tag of the stock, how many)}); with no words the drawing and the title are
        closer to the edge, for a page that is not high; the one shown is the number field of the
        entity tagged page (0: the first). keys: (words of the key, of the pad, what it does) under the page. turns: the actions that turn the pages, for a
        finger on its arrows."""
        look = self.look
        on, opened = self.when(toggle, "toggle.Toggle.on"), (toggle, "toggle.Toggle.on", 1, 1)
        left = dx + width / 2
        made = [self.kit.place("hud_page", at, left, 0, {**self.frame("paper", (0, 0), width=width, height=height), **on})]
        top, short = -height / 2, all(words is None for _, _, words, _ in pages)
        drawn, titled, foot = (22 + (width - 60) * 0.31, 46 + (width - 60) * 0.62, 38) if short else (118, 226, 66)
        ink = lambda words, size, colour=None, pivot=(0.5, 0.5), **more: self.text(
            words, size, colour or look.paper_ink, pivot, shadow=0, **more)
        for number, (sketch, title, words, needs) in enumerate(pages):
            this = self.when(page, field, number, number, also=opened)
            made += [
                self.kit.place(self._name("sketch"), at, left, top + drawn, {"sprite2d.Sprite": {
                    "atlas": "hud_sketch", "frame": list(self.sketches).index(sketch), "width": width - 60,
                    "height": (width - 60) * 0.62, "screen": True, "unlit": True, "layer": look.layer + 2}, **this}),
                self.kit.place(self._name("page"), at, left, top + titled, {**ink(title, 24), **this})]
            if words:
                made.append(self.kit.place(self._name("page"), at, left, top + 262, {
                    **ink(words, 17, look.paper_pale, (0.5, 0), wrap=width - 56), **this}))
            row, entity = self.stack("needs", at, left, height / 2 - foot, (0.5, 0.5), this, gap=20)
            made.append(entity)
            for order, (picture, (kind, many)) in enumerate(needs.items()):
                made += self._need(row, order, picture, kind, many, this)
        if len(pages) > 1:
            for sign, side in (("before", -1), ("after", 1)):
                place = (at, left + side * (width / 2 - 20), top + drawn)
                made.append(self.kit.place(f"hud_page_{sign}", *place, {**self.sprite(sign, 18, look.paper_pale), **on}))
                if turns:   # (apart: a button gives its picture the frame of a button)
                    made.append(self.kit.place(f"hud_turn_{sign}", *place, {"touch_controls.TouchButton": {
                        "action": turns[side > 0], "width": 80, "height": 160}, **on}))
        # (On a touch screen its keys are buttons: touch.)
        held = self.when("hud_device", low=KEYS, high=PAD, also=opened)
        row, entity = self.stack("page_keys", at, left, height / 2 + 36, (0.5, 0.5), {
            **held, **self.frame("pill", (14, 7))}, gap=10)
        made.append(entity)
        for order, (key, pad, words) in enumerate(keys):
            made += self.key(row, 2 * order, key, pad, also=opened)
            made.append(self.item(row, 2 * order + 1, self.text(words, look.small), held))
        return made

    def _need(self, row, order, picture, kind, many, this):
        """What a page asks for: how many, in red while there are fewer."""
        look = self.look
        name = self._name("need")
        inner, entity = self.inner(row, order, this, gap=5)
        made = [entity, self.item(inner, 0, self.sprite(picture, look.icon + 3), this),
                self.item(inner, 1, self.text("hud.number", look.count, look.paper_ink, shadow=0, value=many), this, tag=name)]
        for channel, low, high in zip(("red", "green", "blue"), look.lacking, look.paper_ink):
            made.append(self.follow(kind, AMOUNT, f"text2d.Text.{channel}", name, low=many - 1, high=many, out_low=low,
                                    out_high=high))
        return made

    # --- a touch screen --------------------------------------------------------------------------------------------

    FINGERS = {f"touch_{part}{n}": {f"touch:{part}{n}": 1} for n in ("", "2", "3") for part in ("down", "x", "y")}

    def touch(self, buttons, move=("move_x", "move_y"), turn=("look_x", "look_y"), tap=None, free=None):
        """The controls of a touch screen, seen only there: a stick that walks, the rest of the view that a finger
        drags to look around (a short touch does tap), and round buttons at the right: (sign, action, pixels from
        the right, from the bottom, size, components of what shows it). free: components of what hides
        the stick (a notebook, a talk). Its actions are in Hud.FINGERS."""
        layer = self.look.layer + 10
        round_one = lambda cell, size, down=2: {"sprite2d.Sprite": {
            "atlas": "hud_touch", "frame": cell, "width": size, "height": size, "screen": True, "unlit": True,
            "layer": layer + down, "alpha": 0}}
        self.touched = ["base", "knob", *[button[0] for button in buttons]]
        drag = {"action_x": turn[0], "action_y": turn[1], "scale": 0.8, "width": 4000, "height": 4000}
        if tap:
            drag["tap"] = tap
        made = [
            self.kit.place("hud_stick", (0, 1), 150, -150, {**round_one(0, 190, 0), "touch_controls.TouchStick": {
                "group": "hud_stick", "action_x": move[0], "action_y": move[1], "radius": 70, "zone": 150, "opacity": 150},
                **(free or {})}),
            self.kit.place("hud_knob", (0, 1), 150, -150, {**round_one(2, 84, 1), "touch_controls.TouchKnob": {
                "group": "hud_stick", "opacity": 200}, **(free or {})}),
            self.kit.place("hud_look", (0.5, 0.5), 0, 0, {"touch_controls.TouchDrag": drag})]
        for number, (sign, action, right, bottom, size, *more) in enumerate(buttons):
            extra = more[0] if more else {}
            made.append(self.kit.place(f"hud_touch_{sign}", (1, 1), -right, -bottom, {
                **round_one(4 + 2 * number, size), "touch_controls.TouchButton": {
                    "action": action, "width": size + 10, "height": size + 10, "normal_frame": 4 + 2 * number,
                    "pressed_frame": 5 + 2 * number, "opacity": 235}, **extra}))
        return made

    # --- the pictures ---------------------------------------------------------------------------------------------

    def save_art(self, directory=None):
        """hud_box, hud_sign, hud_thing, hud_sketch, hud_face and the sheets, in the game's art/ folder. Those that
        were painted before, the same, are taken from there (pictures.kept_atlas)."""
        look = {name: getattr(self.look, name) for name in sorted(dir(self.look)) if name[0] != "_"}
        shapes = lambda names: [(name, icons.ICONS[name]) for name in names]
        art = directory or os.path.join(self.kit.directory, "art")
        kept_atlas(art, "hud_box", (BOXES, look), lambda: [cell for name in BOXES for cell in self._box(name)], 3)
        kept_atlas(art, "hud_sign", shapes(SIGNS), lambda: [draw(name, 72) for name in SIGNS], 8)
        if self.touched:
            save_atlas(art, "hud_touch", [self._disc(name, on) for name in self.touched for on in (False, True)], 4)
        if self.things:
            kept_atlas(art, "hud_thing", shapes(self.things), lambda: [draw(name, 80) for name in self.things], 8)
        if self.faces:
            files = [open(path, "rb").read() for path in self.faces.values()]
            smaller = lambda one: one.smaller(max(1, one.width // 256))
            kept_atlas(art, "hud_face", files, lambda: [smaller(Picture.load(path)) for path in self.faces.values()], 4)
        if self.sketches:
            kept_atlas(art, "hud_sketch", self.sketches, lambda: [_sketch(one, self.look) for one in self.sketches.values()], 2)
        if self.sketches and self.listed:
            kept_atlas(art, "hud_sketch_list", self.sketches, lambda: [
                draw(one, onto=Picture(192, 120), across=120) for one in self.sketches.values()], 4)
        for name, (width, height, open_book, shadow) in self.sheets.items():
            kept_atlas(art, f"hud_sheet_{name}", (width, height, open_book, shadow, self.look.paper), lambda: (
                paper.book(width, height, self.look.paper) if open_book
                else paper.sheet(width, height, self.look.paper, shadow)))

    def _disc(self, name, pressed):
        """A round button of the touch screen, and its sign."""
        size, look = 160, self.look
        shape = lambda x, y: ((x - size / 2) ** 2 + (y - size / 2) ** 2) ** 0.5 - (size / 2 - 3)
        cell = Picture(size, size)
        solid = {"base": 0.22, "knob": 0.5}.get(name, 0.62 if pressed else 0.4)
        cell.fill(shape, look.mark if pressed or name == "knob" else look.glass, solid)
        cell.stroke(shape, (255, 255, 255), 3, 0.35)
        if name in ("base", "knob"):
            return cell
        return draw(name, onto=cell, at=(size * 0.24, size * 0.24), across=size * 0.52, tint=look.ink)

    def _box(self, name):
        """The nine cells of a box: its corners keep their shape, the rest is stretched."""
        look = self.look
        corner, margin, radius = BOXES[name]
        k = CELL / corner
        side = 3 * CELL
        whole = Picture(side, side)
        inside = side - 2 * margin * k
        shape = box(side / 2, side / 2, inside, inside, min(radius, corner - margin) * k)
        fill, edge, width = {
            "key": (look.key, (255, 255, 255, 0.5), 1.0), "row": ((255, 255, 255, 0.07), (255, 255, 255, 0.10), 1.0),
            "row_on": ((*look.mark, 0.26), (*look.mark, 0.95), 1.6), "bar": ((10, 14, 20, 0.6), look.edge, 1.0),
            "talk": ((*look.glass[:3], 0.68), look.edge, 1.0),
            "cell": ((*look.paper_ink, 0.08), (*look.paper_ink, 0.3), 1.0), "cell_on": ((236, 170, 72, 0.4), (178, 116, 44, 1.0), 2.0),
            "paper": ((*look.paper, 1.0), (122, 92, 62, 0.35), 1.2)}.get(name, (look.glass, look.edge, 1.0))
        half = width * k / 2

        def colour(x, y):
            d = shape(x, y)
            if name == "veil":                 # a soft dark, for words over a bright picture
                return (10, 12, 18, 0.5 * clamp(-d / (side / 2)) ** 0.8)
            if name == "paper" and d > 0:      # its shadow
                return (20, 12, 6, 0.42 * clamp(1 - d / (margin * k)) ** 2)
            covered = clamp(0.5 - d)
            on_edge = clamp(0.5 - (abs(d + half) - half)) * edge[3]
            body = fill[:3]
            if name == "key" and y > side - (margin + 2.4) * k:
                body = mix(body, (150, 112, 70), 0.55)   # the lip of the key
            return (*mix(body, edge[:3], on_edge), covered * max(fill[3], on_edge))
        whole.paint(colour)
        made = []
        for row in range(3):
            for column in range(3):
                cell = Picture(CELL, CELL)
                for y in range(CELL):
                    start = ((row * CELL + y) * side + column * CELL) * 4
                    cell.data[y * CELL * 4:(y + 1) * CELL * 4] = whole.data[start:start + CELL * 4]
                made.append(cell)
        return made


def _rgb(colour):
    return {"red": colour[0], "green": colour[1], "blue": colour[2]}


def _sketch(shapes, look):
    """A drawing of the notebook: shapes in a frame of 160 by 100, in ink on the page."""
    picture = Picture(480, 300)
    return draw(shapes, onto=picture, across=300)
