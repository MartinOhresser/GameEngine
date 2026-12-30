"""What a body needs: gauges that empty by themselves, what fills them, what comes when one is empty, and where one wakes up.

    NEEDS = Needs({"hunger": Gauge(1500, "hungry", "hungry_food", "has_food", "hunger_blurs"),
                   "thirst": Gauge(1080, "thirsty", "thirsty_water", "has_water", "thirst_blurs")}, start=30)
    scene = [*NEEDS.gauges({"hunger": ["bread"], "thirst": ["water"]}), *NEEDS.meals({"bread": ("ate_bread", {"hunger": 45})}),
             *NEEDS.blurs("hunger", "thirst"), *NEEDS.fainting(), wakes("wake_outside", (0, 0), 0)]

A gauge is a stock (reserve.Reserve) that answers to its name. At `spoken` it is thought of, with an action that is not the same
when one has something for it; at `blurred` the view starts to cloud; at nothing one faints, wakes at the best place that stands
(wakes, bed), half fed, and what was carried stays in a sack (sack). Gauges stop while a scene is told (spared).

It raises go_dark, go_light, hold_still, let_go, drop_things, woke; a game hears them as it likes (days.py raises the same ones).
Made of reserve, rules, toggle, stats, bind, checkpoint, postfx, interact3d."""

from collections import namedtuple

from .days import NOW, TOWARD
from .entities import AMOUNT, VALUE, add, bind, entity, flag, number, on, press, tag, there_while, watch, while_on, xyz

DRAIN = "reserve.Reserve.drain"
# lasts: seconds from full to nothing; low, eased: what is raised when it is low, without and with something for it; has: the flag of
# that; blurs: what is raised when the view starts to cloud.
Gauge = namedtuple("Gauge", "lasts low eased has blurs")


class Needs:
    """full: what a gauge holds; start: what is in it at first; spoken, blurred: when it is thought of, and when the view clouds."""

    def __init__(self, gauges, full=100, start=100, spoken=25, blurred=10):
        self.each, self.full, self.start, self.spoken, self.blurred = gauges, full, start, spoken, blurred
        self.drain = {need: round(full / its.lasts, 5) for need, its in gauges.items()}     # what goes each second

    def gauges(self, kinds):
        """What empties, and what is thought of it. kinds: {gauge: the kinds one may carry for it}."""
        made = []
        for need, its in self.each.items():
            has, carried = its.has, f"{need}_carried"
            made += [
                entity(need, tag(need), {"reserve.Reserve": {"kind": need, "amount": self.start, "max": self.full, "drain": self.drain[need]}}),
                entity(None, watch(need, AMOUNT, f"{need}_nears", -1, self.spoken, once=False)),
                entity(None, press(f"{need}_nears", its.low), while_on(has, True)), entity(None, press(f"{need}_nears", its.eased), while_on(has)),
                flag(has, f"{has}_now", f"{has}_no_more"), entity(None, watch(carried, VALUE, f"{has}_now", 0.5, once=False)),
                entity(None, watch(carried, VALUE, f"{has}_no_more", -1, 0.49, once=False)),
                entity(carried, tag(carried), {"rules.Number": {}, "stats.Value": {"field": VALUE, "stat": carried}}),
                entity(None, watch(need, AMOUNT, its.blurs, -1, self.blurred, once=False)),
            ]
        return made + [entity(None, {"stats.Modifier": {"stat": f"{need}_carried"}}, bind(AMOUNT, "stats.Modifier.add", kind, copy=True))
                       for need in self.each for kind in kinds.get(need, ())]

    def sets(self, action, value, needs=None):
        """These gauges (all of them) are at this value when the action comes."""
        return [entity(None, on(action, need, AMOUNT, value)) for need in needs or self.each]

    def gives(self, meals):
        """What each of these actions gives back: [(action, {gauge: how much})]."""
        return [entity(None, add(action, need, AMOUNT, value)) for action, gives in meals for need, value in gives.items()]

    def takes(self, action, prices):
        """What an action takes of each gauge, never the last of it: a night, a hard work."""
        return [entity(None, {"reserve.Purchase": {"action": action, "kind": need, "price": price}}) for need, price in prices.items()]

    # ------------------------------------------------------------------------------------ eaten and drunk
    def sated(self, need, enough, name="full_up"):
        """A flag that is on while this gauge is over enough: one is not hungry at all, and keeps what one holds."""
        return [flag(name, "eaten_enough", "could_eat"), entity(None, watch(need, AMOUNT, "eaten_enough", enough, once=False)),
                entity(None, watch(need, AMOUNT, "could_eat", -1, enough - 0.01, once=False))]

    def eaten(self, foods, need=None, sated="full_up", refused="not_hungry"):
        """What one holds is eaten, one at a time, on uses_<kind>. foods: {kind: (what it raises, {gauge: how much})}. What gives nothing
        but this need is refused while one is sated."""
        kept = [kind for kind, (_, gives) in foods.items() if set(gives) == {need}]
        return [
            *[entity(None, {"reserve.Purchase": {"action": f"uses_{kind}", "kind": kind, "price": 1, "done_action": done}}, *([while_on(sated, True)] if kind in kept else []))
              for kind, (done, _) in foods.items()],
            *[entity(None, press(f"uses_{kind}", refused), while_on(sated)) for kind in kept],
        ]

    def meals(self, foods, need=None, enough=95):
        """All of it at once: sated, eaten, and what it gives."""
        return [*(self.sated(need, enough) if need else []), *self.eaten(foods, need), *self.gives(foods.values())]

    def upsets(self, name, need, starts, begins, ends, seconds, times, *when):
        """An upset: from these actions on, for so many seconds, this gauge empties so many times faster. Started again, it lasts as
        long again. begins, ends: what the first one raises, and what the end does."""
        return [
            entity(name, tag(name), {"reserve.Reserve": {"kind": "heat", "amount": 0, "max": seconds, "drain": 1, "empty_action": ends}}),
            *[entity(None, on(start, name, AMOUNT, seconds)) for start in starts],
            entity(None, on(begins, need, DRAIN, round(times * self.drain[need], 5)), *when), entity(None, on(ends, need, DRAIN, self.drain[need]), *when),
        ]

    # ------------------------------------------------------------------------------------- when it runs out
    def blurs(self, first, then=None, flagged="parched", clears="thirst_clears", onto="day"):
        """The view clouds as the last of a gauge goes. The first one leads it; the other takes it over only once it is low."""
        lead = {"low": self.blurred, "high": 0, "out_low": 0, "out_high": 0.9}
        made = [entity(None, bind(AMOUNT, "postfx.Effects.blur", first, onto, **lead))]
        if then:
            made += [flag(flagged, self.each[then].blurs, clears), entity(None, watch(then, AMOUNT, clears, self.blurred + 0.5, self.full + 1, once=False)),
                     entity(None, bind(AMOUNT, "postfx.Effects.blur", then, onto, **lead, rests=True), while_on(flagged))]
        return made

    def fainting(self, free=None, who="walker", hours=0):
        """Out, the things left there (drop_things), carried to the best place that stands, awake. free: when one may faint, besides
        may_faint, which is off while one is held (a talk, a sleep). hours: those that went by meanwhile (days.py)."""
        return [
            flag("may_faint", "let_go", "hold_still", on=True) if free is None else flag("may_faint", "let_go", "hold_still"),
            *[entity(None, {"rules.Watch": {"source": need, "own": False, "field": AMOUNT, "min": -1, "max": 0, "action": "faint"}}, free or while_on("may_faint"))
              for need in self.each],
            entity(None, press("faint", "hold_still")), entity(None, press("faint", "go_dark", 60)),
            entity(None, press("faint", "drop_things", 130)), entity(None, press("faint", "wake_up", 160)),
            entity("carried_back", {"checkpoint.Return": {
                "action": "wake_up", "source": who, "x": "transform3d.Position.x", "y": "transform3d.Position.y", "z": "transform3d.Position.z", "done_action": "woke"}}),
            entity(None, on("woke", who, "transform3d.Velocity.y", 0)), entity(None, on("woke", who, "fps3d.Look.pitch", -6)),     # (looking around, not at the ground)
            *([entity(None, add("woke", "day", NOW, hours)), entity(None, add("woke", "day", TOWARD, hours)), entity(None, add("woke", "turn", VALUE, hours))] if hours else []),
            *self.sets("woke", self.full / 2),
            entity(None, press("woke", "go_light", 60)), entity(None, press("woke", "let_go", 130)),
        ]

    def spared(self, scenes, name="gauges_rest"):
        """While something is told, the gauges stop. scenes: from the first action of each pair to the second (none: for good). One that is
        nearly empty is brought back above the thought first, so that the view is clear."""
        made, low_at = [flag(name, "gauges_stop", "gauges_go")], self.spoken + 5
        for start, end in scenes:
            made += [entity(None, press(start, "gauges_stop"))] + ([entity(None, press(end, "gauges_go"))] if end else [])
        for need, rate in self.drain.items():
            low = f"{need}_low"
            made += [flag(low, low, f"{need}_fine"), entity(None, watch(need, AMOUNT, low, -1, low_at, once=False)),
                     entity(None, watch(need, AMOUNT, f"{need}_fine", low_at + 0.5, self.full + 1, once=False))]
            for start, end in scenes:
                made += [entity(None, on(start, need, AMOUNT, low_at), while_on(low)), entity(None, on(start, need, DRAIN, 0))]
                if end:
                    made.append(entity(None, on(end, need, DRAIN, rate)))
        return made

    def screen(self, hud, looks):
        """A small gauge for each in the bottom left corner of a hud.Hud, a picture before it, that beats when it is thought of. looks:
        {gauge: (picture, colour)}."""
        made = []
        for row, (need, (picture, colour)) in enumerate(looks.items()):
            made += hud.gauge(None, need, AMOUNT, high=self.full, at=(0, 1), dy=-29 - 42 * (len(looks) - 1 - row), length=126, colour=colour, dx=126, picture=picture,
                              beats=self.spoken, size=34, thick=8)
        return made


# ------------------------------------------------------------------------------------ where one wakes up
FEET = 0.95     # the middle of who walks, above the ground


def wakes(name, at, rank, *when, up=FEET):
    """A place to wake up at, on the ground: the one of the highest rank that is open."""
    return entity(name, {"transform3d.Position": xyz(at[0], 0, at[1]), "terrain3d.OnGround": {"offset": up}, "checkpoint.Spot": {"rank": rank}}, *when)


def wakes_in(name, at, rank, stage):
    """The same in something that is built, as a part of it, open once it stands (stage: its last one). at: (x, y, z) in it."""
    return entity(name, {"transform3d.Position": {}, "transform3d.Attach": xyz(*at), "checkpoint.Spot": {"rank": rank}, "build3d.InStage": {"first": stage},
                         "transform2d.Hidden": {}, "transform2d.Disabled": {}})


def looks_out(home, who="walker", planner="planner"):
    """Under a roof one wakes up looking out of it: the way it was placed is remembered (<home>_placed), and in_<home> says that one is in."""
    faces = f"{home}_faces"
    return [
        number(faces), entity(None, on(f"{home}_placed", faces, VALUE, 0, **{"from": planner, "from_field": "build3d.Builder.yaw"})),
        entity(None, press(f"{home}_placed", f"{home}_turns", 2)), entity(None, add(f"{home}_turns", faces, VALUE, 180)),
        entity(None, press("woke", f"face_{home}", 10), while_on(f"in_{home}")),
        entity(None, on(f"face_{home}", who, "fps3d.Look.yaw", 0, **{"from": faces, "from_field": VALUE})),
    ]


# ---------------------------------------------------------------------------------- what is left there
def sack(who="walker"):
    """The sack, where one last fell with something to leave (sack_waits). It is taken back, and never goes. It says sack_left a while
    after one woke up."""
    return [
        flag("sack_waits", "sack_dropped", "sack_taken"), {"name": "sack", "prefab": "sack"},
        *[entity(None, on("sack_dropped", "sack", f"transform3d.Position.{axis}", 0, from_field=f"transform3d.Position.{axis}", **{"from": who})) for axis in ("x", "z")],
        entity(None, press("sack_dropped", "sack_left", 420)),
    ]


def sack_prefab(kinds, model):
    """What it looks like, and the kinds that go in it: the rest stays on whoever fell."""
    return {"schema_version": 1, "name": "sack", "components": {
        "tag.Tag": {"tag": "sack"}, "transform3d.Position": {"x": 0, "y": -50, "z": 0}, "terrain3d.OnGround": {"offset": 0},
        "reserve.Stash": {"put": "drop_things", "take": "take_sack", "put_action": "sack_dropped", "take_action": "sack_taken"}},
        "parts": [{"components": {"reserve.Reserve": {"kind": kind, "amount": 0, "max": 9999}}} for kind in kinds] + [{"components": {
            "transform3d.Position": {}, "transform3d.Attach": {}, "model3d.Model": {"model": model}, "collision3d.Sphere": {"radius": 0.8},
            "build3d.Footprint": {"width": 0.9, "depth": 0.9}, "interact3d.Usable": {"prompt": "do.sack", "action": "take_sack"}, **there_while("sack_waits")}}]}
