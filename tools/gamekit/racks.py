"""What is put somewhere, changes there in plain sight, and is taken back: bread in an oven, clay in a kiln, cloth on a line, ore in
a furnace. Two ways to go about it:

- Places: a few places of its own for each kind of thing, each with its own time, that only goes by while the heat is on. What is
  put down takes the first free one, turns from its raw look to its finished one, and is taken back one at a time.
- Rack: one machine that fills up with a single kind, turns it one after the other with no one there, and gives back all that
  is ready at once. Someone at a post (workers.py) may fill it as well.

    OVEN = Places(GOODS, runs="oven_lit", gone="oven_down", starts="bakes", kinds={
        "dough": Turned("bread", 20, ("dough", 1), ("bread", 1), (200, 140, 90), [(0, 0, 0.9, 0), (0.3, 90, 0.9, 0)], prompt="bake")})
    prefab["parts"] += OVEN.looks();  scene += OVEN.rules((4, 2))

    LINE = Rack("line", 6, "wet", "dry", takes="cloth", gives="clean_cloth", seconds=30)
    prefab["parts"] += LINE.shown("wet_cloth", "cloth", LINE.along(0.3, 1.6)) + LINE.parts((0, 1.1, 0), "hang", "take_down")
    scene += LINE.rules("line_built", "line_down") + LINE.recipe()

Both are written for one oven, one line: a copies.Family makes several. What lies there when it is taken apart (gone) is
given back as it is, raw or ready, to whoever carries (Rack.gives_back). Of the hands, they only read holds_<kind> (holding.py)."""

import math
from dataclasses import dataclass

from .entities import AMOUNT, VALUE, add, bind, both, entity, flag, number, on, press, rgb, spend, tag, there_while, usable, watch, while_on, xyz

PART = {"transform3d.Position": {}}
STEAM = {"rate": 7, "lifetime": 1.8, "speed": 0.6, "spread": 14, "size": 0.08, "end_size": 0.32, "size_spread": 0.35, "wind": 0.4, "wander": 0.2,
         "shape": 4, "appear": 0.2, "vanish": 0.2, "opacity": 0.2, "opacity_end": 0.0, **rgb(0xE8E2DA), **rgb(0xC8C4C2, "end_")}


@dataclass
class Turned:
    """A kind of thing that is put there. gives: what it becomes; seconds: how long it takes; raw, done: (model, scale) before
    and after; tint: the colour the raw one goes to on the way (red, green, blue); places: from the middle, (how far, the way
    there, how high, how it is turned), metres and degrees; prompt: do.<this>, to put one there; needs: the flag that lets one
    do so (None: that of the heat)."""
    gives: str
    seconds: float
    raw: tuple
    done: tuple
    tint: tuple
    places: list
    prompt: str
    needs: str | None = None


class Places:
    """goods: the stocks.Stocks of the game; kinds: {what is put there: Turned}; runs: the flag that is on while it is hot; gone:
    the action when it is taken apart; starts: the one raised as something is put there; take: do.<this>, to take back.

    The rest of the game hears <kind>_ready and got_<what it becomes>, and reads some_done (one at least is ready)."""

    def __init__(self, goods, kinds, runs, gone, starts, take="take_cooked", steam=STEAM):
        self.goods, self.kinds, self.runs, self.gone, self.starts, self.take, self.steam = goods, kinds, runs, gone, starts, take, steam

    def rules(self, at, radius=0.75, height=0.45):
        """What goes on there, without its looks. at: where it is, looked at as a whole."""
        runs, gone, reach = self.runs, self.gone, {"radius": radius, "height": height}
        made = [# What is done comes off before anything else is put there, wherever one looks at it.
                number("all_done"), flag("some_done", "some_is_done", "none_is_done"),
                entity(None, watch("all_done", VALUE, "some_is_done", 1, 99, once=False)), entity(None, watch("all_done", VALUE, "none_is_done", -1, 0, once=False)),
                entity(None, on(gone, "all_done", VALUE, 0))]
        for kind, its in self.kinds.items():
            many, room = len(its.places), f"{kind}_room"
            made += [
                number(f"{kind}_laid"), flag(room, f"{room}_opens", f"{room}_closes", on=True),
                entity(None, watch(f"{kind}_laid", VALUE, f"{room}_closes", many, once=False)), entity(None, watch(f"{kind}_laid", VALUE, f"{room}_opens", -1, many - 1, once=False)),
                *both(f"{kind}_wanted", its.needs or runs, room), entity(None, on(gone, f"{kind}_laid", VALUE, 0)),
                *both(f"{kind}_goes_on", f"{kind}_wanted", "some_done", True), flag(f"{kind}_done", f"{kind}_is_done", f"{kind}_is_taken"),
                number(f"{kind}_browned"), entity(None, on(gone, f"{kind}_browned", VALUE, 0)),
                entity(None, watch(f"{kind}_browned", VALUE, f"{kind}_is_done", 1, many, once=False)), entity(None, watch(f"{kind}_browned", VALUE, f"{kind}_is_taken", -1, 0, once=False)),
                usable(self.take, f"picks_up_{kind}", at, while_on(f"{kind}_done"), **reach, **self.goods.taken(its.gives)),
                entity(None, press(f"picks_up_{kind}", f"finds_{kind}_1")),
                usable(its.prompt, f"lays_{kind}", at, while_on(f"{kind}_goes_on", False, f"holds_{kind}"), **reach),
                entity(None, spend(f"lays_{kind}", kind, 1, f"tries_{kind}_1"))]
            for i in range(1, many + 1):
                made += self.place(kind, its, i, many)
        return made

    def place(self, kind, its, i, many):
        """One of its places: free, taken, then ready."""
        lies, is_done, left = f"lies_{kind}_{i}", f"done_{kind}_{i}", f"left_{kind}_{i}"
        puts, takes, turns = f"puts_{kind}_{i}", f"takes_{kind}_{i}", f"cooks_{kind}_{i}"
        return [
            # At the first free place; with none left it stays in the hand. (tries_, for the copies number lays_<kind>.)
            entity(None, press(f"tries_{kind}_{i}", puts), while_on(lies, True)),
            entity(None, press(f"tries_{kind}_{i}", f"tries_{kind}_{i + 1}") if i < many else add(f"tries_{kind}_{i}", kind, AMOUNT, 1), while_on(lies)),
            flag(lies, puts, takes), flag(is_done, turns, takes), entity(None, press(puts, self.starts)),
            entity(None, add(puts, f"{kind}_laid", VALUE, 1)), entity(None, add(takes, f"{kind}_laid", VALUE, -1)),
            *[entity(None, add(when, count, VALUE, by)) for when, by in ((turns, 1), (takes, -1)) for count in (f"{kind}_browned", "all_done")],
            entity(None, press(f"finds_{kind}_{i}", takes), while_on(is_done)),
            *([entity(None, press(f"finds_{kind}_{i}", f"finds_{kind}_{i + 1}"), while_on(is_done, True))] if i < many else []),
            # The seconds it still takes: they only go by while it is hot.
            entity(left, tag(left), {"reserve.Reserve": {"kind": "heat", "amount": 0, "fill": 0, "max": its.seconds, "drain": 1, "empty_action": turns}},
                   while_on(self.runs, False, lies)),
            entity(None, on(puts, left, AMOUNT, its.seconds)), entity(None, press(turns, f"{kind}_ready")), entity(None, press(takes, f"got_{its.gives}")),
            # Taken apart, it gives back what was on it.
            entity(None, add(self.gone, kind, AMOUNT, 1), while_on(lies, False, is_done, True)), entity(None, add(self.gone, its.gives, AMOUNT, 1), while_on(is_done)),
            *[entity(None, on(self.gone, one, "toggle.Toggle.on", 0)) for one in (lies, is_done)],
        ]

    def looks(self):
        """The parts that show it, and give it back: each kind at each place, raw, then done."""
        parts = []
        for kind, its in self.kinds.items():
            for i, (far, way, high, turned) in enumerate(its.places, 1):
                x, z = far * math.sin(math.radians(way)), far * math.cos(math.radians(way))
                lies, is_done, left = f"lies_{kind}_{i}", f"done_{kind}_{i}", f"left_{kind}_{i}"
                at = lambda up=0.0: {"transform3d.Attach": {**xyz(x, high + up, z), "yaw": turned}}
                seen = lambda model: {"model3d.Model": {"model": model[0], "scale": model[1]}}
                parts += [
                    entity(f"raw_{kind}_{i}", PART, at(), tag(f"raw_{kind}_{i}"), seen(its.raw), there_while(lies, False, is_done, True)),
                    entity(None, PART, at(), seen(its.done), there_while(is_done)),
                    entity(None, PART, at(0.1), {"particles3d.Emitter": {**self.steam}}, there_while(self.runs, False, lies)),
                    entity(None, PART, at(0.05), {"collision3d.Sphere": {"radius": 0.3}, "interact3d.Usable": {
                        "prompt": f"do.{self.take}", "action": f"takes_{kind}_{i}", **self.goods.taken(its.gives)}}, while_on(is_done)),
                    *[entity(None, bind(AMOUNT, f"model3d.Model.{channel}", left, f"raw_{kind}_{i}", low=0.85 * its.seconds, high=0, out_low=255, out_high=tint))
                      for channel, tint in zip(("red", "green", "blue"), its.tint)]]
        for one in parts:
            one["components"].update({"transform2d.Hidden": {}} if "toggle.ShownBy" in one["components"] else {})
        return parts


class Rack:
    """name: what it answers to (on_<name>, how many are there; <name>_free, <name>_full, <name>_ready); many: how many it holds;
    raw, done: the kinds of its own two stocks (resources that nothing else uses); takes, gives: what is put there and what is
    taken back, of what one carries; seconds: how long each one takes, one after the other.

    What it says and hears, each of which words may name otherwise: puts (asked by the player), put (it is there), brought (by
    someone at a post), dries (one is ready), takes (asked), taking (a flag, meanwhile), taken; refused (no place left)."""

    WORDS = ("puts", "put", "brought", "dries", "takes", "taking", "taken", "refused", "raw_here", "done_here", "ready")

    def __init__(self, name, many, raw, done, takes, gives, seconds, recipe=None, words=None):
        self.name, self.many, self.raw, self.done, self.takes, self.gives, self.seconds = name, many, raw, done, takes, gives, seconds
        self.recipe_name = recipe or f"{name}_turns"
        self.words = {word: f"{name}_{word}" for word in self.WORDS} | (words or {})

    def along(self, step, high, **turned):
        """The places in a row, across its middle: how each is attached."""
        return [{**xyz(step * (i - (self.many - 1) / 2), high, 0), "around": False, **turned} for i in range(self.many)]

    def shown(self, raw, done, places, scale=1.0):
        """One of them at each place, while the number of them reaches it: the model raw, then the model done."""
        done_here = self.words["done_here"]
        return [entity(f"{name}_{i + 1}", PART, {
            "transform3d.Attach": dict(places[i]), "model3d.Model": {"model": model, "scale": scale},
            "bind.ShownWhen": {**counted, "min": i + 1, **more(i)}, "transform2d.Hidden": {}})
            for name, model, counted, more in (
                (raw[0], raw[1], {"source": VALUE, "from": f"on_{self.name}"}, lambda i: {"also": AMOUNT, "also_from": done_here, "also_min": 0, "also_max": i}),
                (done[0], done[1], {"source": AMOUNT, "from": done_here}, lambda i: {}))
            for i in range(self.many)]

    def parts(self, at, put, take, radius=1.0, reach=4, brings=None, wears=(), stands=None):
        """What makes it work. at: what one looks at; put, take: the prompts, do.<...>; brings: before it, where someone at a post
        puts theirs (wears: what workers.wanted gives); stands: when it is one (sites.in_stage), always if nothing is said."""
        its, name = self.words, self.name

        def use(called, prompt, action, *when):
            return entity(called, PART, {
                "transform3d.Attach": xyz(*at), "collision3d.Sphere": {"radius": radius},
                "interact3d.Usable": {"prompt": f"do.{prompt}", "action": action, "range": reach}}, while_on(*when))

        there = {"transform3d.Attach": xyz(*brings), "transform3d.ToPlane": {}} if brings else {}
        return [
            # In a site that is not built yet, nothing can be put: the flags wait for it.
            use(put, put, its["puts"], f"{name}_free", False, its["ready"], True),
            use("full", put, its["refused"], f"{name}_full", False, its["ready"], True),
            use(take, take, its["takes"], its["ready"]),
            # Put there, then ready: stocks of this one alone, as is what turns one into the other.
            entity("done", tag(its["done_here"]), {"reserve.Reserve": {"kind": self.done, "amount": 0, "max": self.many, "fill": 0}}),
            entity("raw", *([PART] if brings else []), tag(its["raw_here"]), {
                "reserve.Reserve": {"kind": self.raw, "amount": 0, "max": 0, "fill": 0}, **({"jobs.Demand": {}} if brings else {}), **there}, *wears),
            entity("room", bind(AMOUNT, "reserve.Reserve.max", its["done_here"], its["raw_here"], high=self.many, out_low=self.many, out_high=0, rests=True), stands or {}),
            entity("turns", {"production.Producer": {"recipe": self.recipe_name, "base": 1}}),
            entity("takes_all", {"reserve.Transfer": {"from": self.done, "to": self.gives}}, while_on(its["taking"]), {"transform2d.Disabled": {}}),
        ]

    def rules(self, built, gone, brought=(), taken=()):
        """What goes with it. built, gone: the actions when it stands (None: from the start), and when it is taken apart; brought,
        taken: what else comes with one that someone brought, and with those that are taken."""
        its, name = self.words, self.name
        here, raw, done, opens, fills = f"on_{name}", its["raw_here"], its["done_here"], f"{name}_opens", f"{name}_fills"
        gained = "reserve.Reserve.gained"
        return [
            number(here), entity(None, spend(its["puts"], self.takes, 1, its["put"])), entity(None, add(its["put"], raw, AMOUNT, 1)),
            entity(None, add(its["put"], here, VALUE, 1)),
            # One that someone brought (gained: what is given, not what is put there by hand).
            entity(None, watch(raw, gained, its["brought"], 1, once=False)), entity(None, on(its["brought"], raw, gained, 0)),
            entity(None, add(its["brought"], here, VALUE, 1)), *brought,
            # Free until it is full; what is ready comes off first.
            flag(f"{name}_free", opens, fills, **({} if built else {"on": True})), flag(f"{name}_full", fills, opens),
            *([entity(None, press(built, opens, 30))] if built else []), entity(None, press(its["taken"], opens, 1)),
            entity(None, watch(here, VALUE, fills, self.many, once=False)),
            entity(its["ready"], tag(its["ready"]), {"toggle.Toggle": {}}, bind(AMOUNT, "toggle.Toggle.on", done)), entity(None, watch(done, AMOUNT, its["dries"], 1, once=False)),
            # Taken, all at once.
            flag(its["taking"], its["takes"], its["taken"]), entity(None, press(its["takes"], its["taken"], 3)),
            entity(None, on(its["taken"], here, VALUE, 0, **{"from": raw, "from_field": AMOUNT})),
            entity(None, press(its["taken"], f"{name}_counts", 1)),      # (what was too heavy to be taken stays)
            entity(None, {"rules.OnAction": {"action": f"{name}_counts", "source": here, "field": VALUE, "add": True, "from": done, "from_field": AMOUNT}}),
            *taken,
            # Taken apart itself, it has no place left, and nothing on it.
            entity(None, press(gone, fills)), entity(None, on(gone, here, VALUE, 0)),
            entity(None, on(gone, its["ready"], "toggle.Toggle.on", 0)),
        ]

    def gives_back(self, goods, gone, kept=None):
        """Taken apart, it gives back what is on it, as it is (stocks.Stocks.gives_back)."""
        return goods.gives_back(self.name, gone, {self.takes: self.words["raw_here"], self.gives: self.words["done_here"]}, kept=kept)

    def recipe(self):
        """How long it takes, the same for all its copies: once in the scene."""
        made = self.recipe_name
        return [entity(made, {"production.Recipe": {"recipe": made, "work": 2 * self.seconds}}),       # (a producer that nothing drives gives 1 + base)
                entity(None, {"production.Ingredient": {"recipe": made, "kind": self.raw, "amount": 1}}),
                entity(None, {"production.Ingredient": {"recipe": made, "kind": self.done, "amount": 1, "makes": True}})]
