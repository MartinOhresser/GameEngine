"""A bag with slots: what is carried is seen, moved about, used and dropped. It counts nothing itself: each
thing is a reserve.Reserve of the game, the one its costs and building sites take from, and the slots only say
where it is put (inventory.Stock, docs/adr/0027). Keyboard, mouse and pad. See docs/HUD.md and games/kit_demo.

    bag = Bag(hud, {"wood": Thing("wood", "thing.wood", drop="drop_wood"),
                    "berry": Thing("berry", "thing.berry", stack=10, use=("bag.eat", "eats", 1), drop="drop_berry")})
    scene += bag.stocks() + bag.screen()
    prefabs = {**bag.prefabs(), "drop_wood": {...}, "drop_berry": {...}}
    kit.save_game(..., prefabs=prefabs, bindings={**Bag.BINDINGS, ...})
"""
from .hud import KEYS, NUMBER, PAD
from .menus import PAGE, active, shown


class Thing:
    """One kind of thing. picture: a name of the Hud's things; words: its name, a text of the game; stack: how
    many a slot holds; use: (words of what using it does, the action raised, how many that spends) or None;
    drop: the prefab it becomes in the world (with an inventory.Item), None for what cannot be left behind;
    categories: what a slot may ask for; start: how many there are at first."""

    def __init__(self, picture, words, stack=20, use=None, drop=None, categories=(), start=0):
        self.picture, self.words, self.stack, self.use = picture, words, stack, use
        self.drop, self.categories, self.start = drop, list(categories), start


class Bag:
    """The bag of one scene. things: {resource: Thing}; the entity that counts a resource answers to its name.
    tag is the name of the bag (its toggle, its container, its grid), so that a game may have several: a chest.
    limited: a full bag is a full reserve (its max), so what a rule adds to it is lost, as past any max: ask for the
    room first. Not limited, what finds no slot waits in the reserve, still counted, and takes the next empty one.
    paper: ink on a page, the sheet of the notebook of a Hud (Hud.sheet: call screen before its save_art), in place
    of light words on dark glass."""

    WORDS = {
        "fr": {"bag.title": "Sac", "bag.move": "Déplacer", "bag.put": "Poser", "bag.drop": "Jeter", "bag.key.use": "{key:bag_use}",
               "bag.key.drop": "{key:bag_drop}", "bag.key.move": "Clic", "bag.pad.use": "X", "bag.pad.drop": "LB", "bag.pad.move": "A"},
        "en": {"bag.title": "Bag", "bag.move": "Move", "bag.put": "Put down", "bag.drop": "Drop", "bag.key.use": "{key:bag_use}",
               "bag.key.drop": "{key:bag_drop}", "bag.key.move": "Click", "bag.pad.use": "X", "bag.pad.drop": "LB", "bag.pad.move": "A"},
    }
    BINDINGS = {
        "bag": {"key:i": 1, "key:tab": 1, "pad:north": 1},
        "bag_use": {"key:e": 1, "mouse:right": 1, "pad:west": 1},
        "bag_drop": {"key:g": 1, "pad:left_shoulder": 1},
        "bag_drop_all": {"key:x": 1, "pad:right_shoulder": 1},
    }

    def __init__(self, hud, things, columns=6, rows=4, cell=78, gap=8, tag="bag", limited=True, paper=False):
        self.hud, self.kit, self.things = hud, hud.kit, dict(things)
        self.columns, self.rows, self.cell, self.gap, self.tag = columns, rows, cell, gap, tag
        self.limited = limited
        look = hud.look
        self.paper, (self.slot, self.under_hand) = paper, ("cell", "cell_on") if paper else ("row", "row_on")
        self.head = {"colour": look.paper_ink, "shadow": 0} if paper else {"colour": look.gold}
        self.ink = {"colour": look.paper_ink, "shadow": 0} if paper else {"colour": look.ink}
        self.pale = {"colour": look.paper_pale, "shadow": 0} if paper else {"colour": look.pale}
        self.on_key = look.paper if paper else look.key_ink
        self.key = {"red": 104, "green": 78, "blue": 58} if paper else {}  # (dark caps on a pale page)

    # --- what it holds -------------------------------------------------------------------------------

    def stock(self, kind):
        """The components that make an entity of the game count a thing and lay it out in the bag."""
        thing = self.things[kind]
        return {"tag.Tag": {"tag": kind},
                "reserve.Reserve": {"kind": kind, "amount": thing.start, "max": 9999},
                "inventory.Stock": {"container": self.tag, "kind": kind, "categories": thing.categories,
                                    "max_stack": thing.stack, "prefab": f"{self.tag}_{kind}", "follow_room": self.limited}}

    def stocks(self):
        return [self.kit.thing(kind, self.stock(kind)) for kind in self.things]

    def prefabs(self):
        """What lies in the slots: one prefab for each thing."""
        made = {}
        for kind, thing in self.things.items():
            item = {"kind": kind, "categories": thing.categories, "max_stack": thing.stack, "name": thing.words}
            if thing.use:
                item.update(zip(("use_text", "use_action", "use_spends"), thing.use))
            if thing.drop:
                item["drop_prefab"] = thing.drop
            made[f"{self.tag}_{kind}"] = {
                "transform2d.Position": {}, "transform2d.Hidden": {},
                **self.hud.sprite(thing.picture, round(self.cell * 0.68), layer=14),
                # Along the bottom of the slot; what is always alone in its own has no number.
                **({} if thing.stack == 1 else self.hud.text(
                    "hud.number", self.hud.look.count, pivot=(0.5, 0.5 - self.cell * 0.34 / self.hud.look.count), **self.ink)),
                "inventory.Item": item}
        return made

    # --- the screen ----------------------------------------------------------------------------------

    def closed(self):
        """Components of what works only while the bag is closed: the legs, the hands, the eye."""
        return active(self.tag, True)

    def screen(self, at=(0.5, 0.5), dy=-10, off="back", extra=()):
        """The page: its slots, the thing under the hand and what can be done with it. It opens and closes with the
        action bag, and closes with off too. It is a page (menus.PAGE): opening another closes it, and Escape
        closes it without opening the pause. extra: more slots, [(column, row, components of the slot)] below the
        others (a chest beside a bag: another container)."""
        look, tag = self.hud.look, self.tag
        seen, works = shown(tag), active(tag)
        rows = max([self.rows, *[row + 1 for _, row, _ in extra]])
        wide = self.columns * self.cell + (self.columns - 1) * self.gap
        tall = rows * self.cell + (rows - 1) * self.gap
        head, foot = 58, 92  # the title; the name of the thing, then the keys
        middle = dy + (head - foot) / 2
        size, layer = (wide + 44, tall + head + foot), look.layer + 10
        page = (self.hud.sheet(f"{tag}_page", *size, layer=layer) if self.paper
                else self.hud.frame("panel", (0, 0), width=size[0], height=size[1], layer=layer))
        under = {"layer": look.layer + 11}
        made = [
            self.kit.thing(tag, {"tag.Tag": {"tag": tag}, "toggle.Toggle": {
                "action": tag, "off": off, "group": PAGE, "while_paused": True},  # (a book pauses: heard)
                **active("pause", True, "ended", True)}),
            self.kit._curtain(f"{tag}_shade", (6, 9, 14, 120), look.layer + 5 - self.kit.theme.layer, seen),
            self.kit.place(f"{tag}_page", at, 0, dy, {**page, **seen}),
            self.kit.place(f"{tag}_title", at, -wide / 2 + 2, dy - (tall + head + foot) / 2 + 32, {
                **self.hud.text("bag.title", 24, **self.head), **seen}),
            self.kit.place(f"{tag}_grid", at, 0, middle, {"grid2d.Grid": {
                "id": tag, "columns": self.columns, "rows": rows, "cell_width": self.cell, "cell_height": self.cell,
                "spacing_x": self.gap, "spacing_y": self.gap, "screen": True}})]
        slots = [(i % self.columns, i // self.columns, {"inventory.Slot": {"container": tag, "index": i}})
                 for i in range(self.columns * self.rows)] + list(extra)
        for column, row, slot in slots:
            made.append(self.kit.thing(f"{tag}_slot_{column}_{row}", {
                "transform2d.Position": {}, "grid2d.GridPos": {"grid": tag, "col": column, "row": row},
                **self.hud.frame(self.slot, (0, 0), width=self.cell, height=self.cell, **under), **slot, **seen}))
            self.kit.places[f"{tag}_{column}_{row}"] = (
                at[0] * self.kit.theme.screen[0] + (column - (self.columns - 1) / 2) * (self.cell + self.gap),
                at[1] * self.kit.theme.screen[1] + middle + (row - (rows - 1) / 2) * (self.cell + self.gap))
        hand = f"{tag}_hand"
        made.append(self.kit.thing(hand, {
            "tag.Tag": {"tag": hand}, "transform2d.Position": {},
            **self.hud.frame(self.under_hand, (0, 0), width=self.cell, height=self.cell, layer=look.layer + 12),
            "grid2d.GridCursor": {"grid": tag, "pointer_x": "pointer_x", "pointer_y": "pointer_y", "click": "menu_click",
                                  "left": "menu_left", "right": "menu_right", "up": "menu_up", "down": "menu_down"},
            "inventory.Hand": {"select": "accept", "use": f"{tag}_use", "drop": f"{tag}_drop", "drop_all": f"{tag}_drop_all",
                               "drop_from": f"{tag}_owner", "lift": round(self.cell * 0.12), "moved_action": f"{tag}_moved",
                               "used_action": f"{tag}_used", "dropped_action": f"{tag}_dropped",
                               "refused_action": f"{tag}_refused"}, **works, **seen}))
        made += self._foot(at, -wide / 2 + 2, wide / 2 - 2, dy + (tall + head + foot) / 2 - 28, hand)
        if self.kit.sounds:
            for sound, action in (("ui_move", "moved"), ("ui_accept", "used"), ("ui_back", "dropped"), ("ui_deny", "refused")):
                made.append(self.kit.thing(f"{tag}_sound_{action}", {
                    "sound.Sound": {"sound": sound, "action": f"{tag}_{action}"}}))
        return made

    def _foot(self, at, left, right, y, hand):
        """The name of the thing under the hand, and the keys for what can be done with it."""
        look, hud, tag = self.hud.look, self.hud, self.tag
        says = lambda field, value=1, also=None: hud.when(hand, f"inventory.Hand.{field}", value, value, also=also)
        made = [self.kit.place(f"{tag}_name", at, left, y - 36, {
            **hud.text("hud.none", look.goal, alpha=0, **self.ink), "inventory.Caption": {"what": 0},
            **hud.when(tag, "toggle.Toggle.on")})]
        row, entity = hud.stack(f"{tag}_keys", at, right, y, (1, 0.5), gap=9)
        made.append(entity)
        for order, (name, field) in enumerate((("move", "on_item"), ("use", "can_use"), ("drop", "can_drop"))):
            for device, cap in ((KEYS, f"bag.key.{name}"), (PAD, f"bag.pad.{name}")):
                made.append(hud.item(row, 4 * order, hud.text(cap, look.small - 1, self.on_key, (0.5, 0.5), shadow=0),
                                     hud.frame("key", (8, 3), width=28, layer=look.layer + 13, **self.key),
                                     says(field, also=("hud_device", NUMBER, device, device))))
            words = lambda string, *more: made.append(hud.item(row, 4 * order + 1, hud.text(string, look.small, **self.pale), *more))
            if name == "move":
                for string, holding in (("bag.move", 0), ("bag.put", 1)):
                    words(string, says(field, also=(hand, "inventory.Hand.holding", holding, holding)))
            elif name == "use":
                words("hud.none", {"inventory.Caption": {"what": 1}}, says(field))
            else:
                words("bag.drop", says(field))
            made.append(hud.item(row, 4 * order + 2, hud.text("hud.space", look.small), says(field), width=6))
        return made
