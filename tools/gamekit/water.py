"""Water to drink: a flask that one fills and drinks from, and a basin that catches the rain.

    FLASK, BASIN = Flask("gourd", 3), Basin("rainwater", "barrel", 7, FLASK, damp=2)
    scene += [*FLASK.rules(made="gourd_made"), *FLASK.spring((3, 0, 1), (2, 0.3, 2), "drinks_spring"), *BASIN.rules()];  roof["parts"] += [*BASIN.drinks((0, 0.9, 0)), *BASIN.stock()]

What it holds is a stock, <flask>_water. Raw water (a spring, a river: fills_<flask>_raw) and clean water (fills_clean) do not mix: what
is raw is thrown away for what is clean. A drink of it is raw_drunk while <flask>_raw is on; what that does is for needs.py (upsets).
In the hand (holds_<flask>) the flask is dipped in the water one looks at; anywhere else, or full, one drinks there: dips_raw and
dips_clean say which. Made of reserve, rules, toggle, interact3d."""

from .entities import AMOUNT, add, both, entity, flag, on, press, spend, tag, watch, while_on, xyz


class Flask:
    """holds: how many sips. mixes: raw water that is still in it becomes clean, and costs nothing, when clean water is asked for."""

    def __init__(self, name, holds, mixes=False):
        self.name, self.holds, self.mixes, self.water = name, holds, mixes, f"{name}_water"

    def rules(self, made, raw=()):
        """made: the action that gives it; raw: the actions of a drink of raw water taken on the spot."""
        name, fills = self.name, f"fills_{self.name}_raw"
        # (a flag turned off by an action is off before what the action does: it is told a tick later that what was raw is gone)
        rinsed = "fills_clean" if self.mixes else f"{name}_rinsed"
        return [
            flag(f"has_{name}", made), entity(self.water, tag(self.water), {"reserve.Reserve": {"kind": self.water, "amount": 0, "max": self.holds}}),
            *[entity(None, press(start, f"{name}_takes", 2)) for start in (made, "drank_water")],
            # There is room in it, for raw water; and something to make of it, for clean water.
            flag(f"{name}_room", f"{name}_takes", f"{name}_filled"), flag(f"{name}_wants", f"{name}_to_clean", "fills_clean"), flag(f"{name}_raw", fills, rinsed),
            *[entity(None, press(start, f"{name}_to_clean", 2)) for start in (f"{name}_takes", fills)],
            *[entity(None, press(start, f"{name}_filled")) for start in (fills, "fills_clean")],
            *both("dips_raw", f"holds_{name}", f"{name}_room"), *both("dips_clean", f"holds_{name}", f"{name}_wants"),
            entity(None, on(fills, self.water, AMOUNT, self.holds)), entity(None, on("fills_clean", self.water, AMOUNT, 0), while_on(f"{name}_raw")),
            entity(None, press("drank_water", "raw_drunk"), while_on(f"{name}_raw")), *[entity(None, press(start, "raw_drunk")) for start in raw],
            *([] if self.mixes else [entity(None, press("fills_clean", rinsed))]),
        ]

    def spring(self, at, size, drinks, reach=4):
        """Raw water to look at, a box of it: one fills the flask there, or drinks on the spot (drinks: what that raises)."""
        return [entity(None, {"transform3d.Position": xyz(*at), "collision3d.Box": dict(zip(("width", "height", "depth"), size)),
                              "interact3d.Usable": {"prompt": f"do.{prompt}", "action": action, "range": reach}}, while_on("dips_raw", inverse))
                for prompt, action, inverse in ((self.name, f"fills_{self.name}_raw", False), ("drink", drinks, True))]

    def drunk(self, done="drank_water"):
        """A sip of it, on uses_<flask>."""
        return entity(None, {"reserve.Purchase": {
            "action": f"uses_{self.name}", "kind": self.water, "price": 1, "done_action": done, "refused_action": f"{self.name}_empty"}})


class Basin:
    """What catches the rain once it is built (<name>_built, <name>_down). basin: what it is called when it holds water (<basin>_full);
    damp: what a night leaves in it without rain."""

    def __init__(self, name, basin, holds, flask, damp=0):
        self.name, self.basin, self.holds, self.flask, self.damp, self.water = name, basin, holds, flask, damp, f"{basin}_water"

    def drinks(self, at, radius=0.9, reach=4):
        """Where one drinks at it (drinks), or fills the flask one holds: parts of what is built."""
        return [entity(None, {"transform3d.Position": {}}, {
            "transform3d.Attach": xyz(*at), "collision3d.Sphere": {"radius": radius},
            "interact3d.Usable": {"prompt": f"do.{prompt}", "action": action, "range": reach}}, while_on(f"{self.basin}_full", False, "dips_clean", inverse))
            for prompt, action, inverse in ((self.flask.name, f"fills_from_{self.basin}", False), ("drink", f"sips_{self.basin}", True))]

    def stock(self):
        """What it holds, and what goes from it to who drinks and to the flask: parts of what is built."""
        return [
            entity(self.water, tag(self.water), {"reserve.Reserve": {"kind": self.water, "amount": 0, "max": self.holds}}),
            entity(None, spend(f"sips_{self.basin}", self.water, 1, "drinks")),
            entity(None, {"reserve.Transfer": {"from": self.water, "to": self.flask.water}}, while_on(f"{self.basin}_pours")),
        ]

    def rules(self, up=False):
        """Whether it stands, and whether there is water in it; <basin>_fills is a rain, morning_comes the damp of a night (days.py). up:
        it stands from the start."""
        name, basin = self.name, self.basin
        stands = while_on(f"{name}_up")
        return [
            flag(f"{name}_up", f"{name}_built", f"{name}_down", **({"on": True} if up else {})), flag(f"{basin}_full", f"{basin}_holds", f"{basin}_dry"),
            entity(None, watch(self.water, AMOUNT, f"{basin}_holds", 1, once=False)), entity(None, watch(self.water, AMOUNT, f"{basin}_dry", 0, 0, once=False)),
            entity(None, add(f"{basin}_fills", self.water, AMOUNT, self.holds), stands),
            *([entity(None, add("morning_comes", self.water, AMOUNT, self.damp), stands)] if self.damp else []),
            entity(None, press(f"{name}_down", f"{basin}_dry")),
            # What the flask holds of it, tipped in for as long as it takes.
            entity(None, press(f"fills_from_{basin}", "fills_clean")), flag(f"{basin}_pours", f"{basin}_tips", f"{basin}_rights"),
            entity(None, press(f"fills_from_{basin}", f"{basin}_tips", 2)), entity(None, press(f"{basin}_tips", f"{basin}_rights", 3)),
        ]
