"""Fishing at the line: a rod in hand that bends and whips, a throw as long as the button is held, a float on the water, a bite
to answer in time, and a line whose tension is held in its band until what bit is won, or breaks it.

    LINE = Fishing(size=0.8)
    everything = [*LINE.everything(), *gauge()]          # beside an eye tagged `eye`, and hands whose phases have HELD and OUT
    prefabs = [catch("trout", 10, 60, 180, PULL, ("basket", VALUE), [entity("body", ...)])]

What a game hears: cast, splash, nibble, bite, hooked, scared, surge, caught, snapped, escaped, home. The number that says how it
goes is tug.Tug of `catcher`; `fight` is on while something pulls. What lives in the water is drawn (module lottery): a prefab each.
The model of the handle is the game's: 0.615 high, the cane above it is a cord. See docs/GESTES.md."""

from .entities import bind, entity, goes, on_screen, rect, rgb, tag, text

HELD, OUT = "rod", "line_out"        # the phases of the hands: with the line out, no other tool can be taken
READY, LOADED, WAITING, RAISED, PULLED = -30, 34, -34, 2, -34  # the pitch of the rod, 0 when it stands up
THROW = 6  # the line leaves this many ticks after the button, as the rod comes forward
DROPS = {"rate": 0, "gravity": 8, "end_size": 0.02, **rgb(0xDDF4F6, "end_")}


def _then(start, action, delay=0):
    return {"rules.Press": {"start": start, "action": action, "ticks": 1, **({"delay": delay} if delay else {})}}


def _played(onto, field, start, keys):
    """A number played along (tick, value) keys each time an action comes."""
    out = {"onto": onto, "field": field, "start": start, "keys": len(keys), "smooth": True, "let_go": True}
    for i, (tick, value) in enumerate(keys):
        out[f"t{i}"], out[f"v{i}"] = tick, value
    return {"tween2d.Track": out}


def _carried(name, x, y, z, **more):
    return (name, {**tag(name), "transform3d.Position": {}, "fps3d.Carried": {"eye": "eye", "x": x, "y": y, "z": z}, **more})


def _follows(source, target, onto, **more):
    return bind(source, target, "rod_hand", onto, **more)


class Fishing:
    """at: where the hand holds the rod, from the eye (metres). button: throws, strikes and pulls. waits: seconds before a bite,
    from and to; window: seconds to answer it; feints: how many nibbles before, at most; effort: how much the smallest and the
    biggest pull. waters: the lottery drawn from. splashes: drops fly as the float lands and as it goes under."""

    def __init__(self, at=(0.27, -0.52, 0.6), size=0.72, handle="rod_handle", button="act", waters="sea", waits=(2.5, 7), window=0.8,
                 feints=2, effort=(0.85, 1.3), splashes=False):
        self.at, self.size, self.handle, self.button, self.waters = at, size, handle, button, waters
        self.waits, self.window, self.feints, self.effort, self.splashes = waits, window, feints, effort, splashes

    def everything(self):
        made = [entity(name, parts) for name, parts in self.rod() + self.line()]
        return made + (self.goes_under() if self.splashes else [])

    def rod(self):
        """A rod held in the right hand: its handle is a model, the cane above it a tapered cord that
        bends. One number moves it all, the pitch of the hand, which goes towards what each moment asks:
        back as a throw is loaded, whipped forward, a nod as something bites, up to strike, then down
        as the line pulls."""
        seen = {"phase.ShowIn": {"phases": [HELD, OUT]}}
        at, size = self.at, self.size
        aims = "tween2d.Settle.toward"
        out = [
            _carried("rod_hand", *at, **{
                "tween2d.Settle": {"field": "fps3d.Carried.pitch", "toward": READY, "rate": 0.28}}),
            ("rod_handle", dict(seen, **{
                "tag.Tag": {"tag": "rod_handle"}, "model3d.Model": {"model": self.handle, "scale": size},
                "model3d.InView": {"x": at[0], "y": at[1], "z": -at[2], "pitch": READY}})),
            ("rod_handle_tips", _follows("fps3d.Carried.pitch", "model3d.InView.pitch", "rod_handle",
                                         copy=True)),
            ("rod_handle_lifts", _follows("fps3d.Carried.y", "model3d.InView.y", "rod_handle", copy=True)),
            ("rod_hand_lifts", _follows("fps3d.Carried.pitch", "fps3d.Carried.y", "rod_hand", low=READY,
                                        high=LOADED, out_low=at[1], out_high=at[1] + 0.12)),
            ("rod", dict(seen, **{"cord3d.Cord": {
                "from": "rod_hand", "to": "rod_hand", "from_y": round(0.615 * size, 3),
                "to_y": round(2.3 * size, 3), "to_z": -0.1, "sag": -0.03, "parts": 12,
                "thickness": 0.0245, "end_thickness": 0.008, "red": 183, "green": 160, "blue": 106}, "tag.Tag": {"tag": "rod_cord"}})),
            ("line", dict(seen, **{"tag.Tag": {"tag": "line"}, "cord3d.Cord": {
                "from": "rod_hand", "from_y": round(2.3 * size, 3), "from_z": -0.1, "to": "float",
                "sag": 0.12, "floor": 0.01, "parts": 24, "thickness": 0.005, "end_thickness": 0.016,
                "lit": False, "red": 240, "green": 244, "blue": 240}})),
            # What hangs from the tip until it is thrown.
            _carried("rod_rest", at[0], 0.42, 1.45),
            ("hangs_y", _follows("fps3d.Carried.pitch", "fps3d.Carried.y", "rod_rest", low=READY,
                                 high=LOADED, out_low=0.42, out_high=0.62)),
            ("hangs_z", _follows("fps3d.Carried.pitch", "fps3d.Carried.z", "rod_rest", low=READY,
                                 high=LOADED, out_low=1.45, out_high=-0.1)),
            # What each moment asks of the hand.
            ("rod_loads", dict(bind("gesture.Charge.load", aims, "caster", "rod_hand", out_low=READY,
                                    out_high=LOADED, rests=True), **{"phase.ActiveIn": {"phases": [HELD]}})),
            ("rod_whips", _played("rod_hand", aims, "cast",
                                  [(0, -92), (THROW + 1, -78), (THROW + 9, -54), (THROW + 24, WAITING)])),
            ("rod_nods", _played("rod_hand", aims, "bite",
                                 [(0, WAITING), (3, -62), (10, -46), (16, -60), (34, WAITING)])),
            ("rod_twitches", _played("rod_hand", aims, "nibble",
                                     [(0, WAITING), (3, -42), (8, WAITING), (13, -40), (20, WAITING)])),
            ("rod_strikes", _played("rod_hand", aims, "hooked", [(0, 24), (9, 20), (18, RAISED)])),
            ("rod_fights", dict(bind("tug.Tug.tension", aims, "catcher", "rod_hand", out_low=RAISED,
                                     out_high=PULLED, rests=True), **{"toggle.ActiveBy": {"toggle": "fight"}})),
        ]
        # The cane bends: it lags behind the whip, nods with a bite, and arches under the line.
        for name, field, slack, pulled in (("arches", "sag", -0.03, -0.2), ("reaches", "to_z", -0.1, -0.72),
                                           ("lowers", "to_y", round(2.3 * size, 3), 1.32)):
            out.append(("rod_" + name, dict(
                bind("tug.Tug.tension", "cord3d.Cord." + field, "catcher", "rod_cord", out_low=slack,
                     out_high=pulled, power=0.8, rests=True), **{"toggle.ActiveBy": {"toggle": "fight"}})))
            out.append(("rod_straightens_" + field, {"rules.OnAction": {
                "action": "home", "source": "rod_cord", "field": "cord3d.Cord." + field,
                "value": slack}}))
        # (The line has the same keys: it leaves from the tip at every tick.)
        for name, onto, field in (("rod", "rod_cord", "to_z"), ("line", "line", "from_z")):
            out += [
                (name + "_lags", _played(onto, "cord3d.Cord." + field, "cast",
                                         [(0, 0.35), (4, 0.62), (THROW + 3, -0.55), (THROW + 9, 0.1),
                                          (THROW + 16, -0.1)])),
                (name + "_dips", _played(onto, "cord3d.Cord." + field, "bite",
                                         [(0, -0.1), (4, -0.5), (11, -0.25), (17, -0.45), (34, -0.1)])),
            ]
        # The line leaves from the tip, wherever it bends to.
        for axis in "yz":
            out.append(("line_leaves_" + axis, bind("cord3d.Cord.to_" + axis, "cord3d.Cord.from_" + axis,
                                                    "rod_cord", "line", copy=True)))
        return out

    def line(self):
        return [
            ("caster", dict({
                "tag.Tag": {"tag": "caster"},
                "gesture.Charge": {"action": self.button, "full": 1.1, "min": 0.08, "released": "cast"},
            }, **{"phase.ActiveIn": {"phases": [HELD]}})),
            ("line_goes_out", goes("cast", [HELD], OUT)),
            ("throws", _then("cast", "throw", THROW)),
            ("line_is_home", goes("line_home", [OUT], HELD)),
            ("float", {
                "tag.Tag": {"tag": "float"},
                "transform3d.Position": {}, "transform3d.Velocity": {},
                "collision3d.Sphere": {"radius": 0.07}, "collision3d.Contacts": {},
                "mesh3d.Sphere": {"radius": 0.17},
                "phase.ShowIn": {"phases": [HELD, OUT]},
                "mesh3d.Cylinder": {"radius": 0.03, "height": 0.85},
                "mesh3d.Material": {"red": 240, "green": 66, "blue": 44, "glow": 0.35},
                "launch3d.Thrown": {
                    "action": "throw", "from": "rod_rest", "aim": "eye", "lift": 18, "min_speed": 4,
                    "max_speed": 15, "surface": 0, "back": "home", "surface_action": "splash",
                    "landed_action": "dry", "held_action": "line_home"},
                **({"particles3d.Emitter": {"action": "splash", "burst": 26, "lifetime": 0.7, "speed": 2.4, "speed_spread": 1.2, "spread": 60,
                                            "size": 0.05, **rgb(0xDDF4F6), **DROPS}} if self.splashes else {}),
            }),
            # Small in the hand, it grows as it goes: far away on the water it must still be seen.
            ("float_size", bind("launch3d.Thrown.distance", "mesh3d.Sphere.radius", "float", "float",
                                low=2, high=9, out_low=0.045, out_high=0.17)),
            ("float_width", bind("launch3d.Thrown.distance", "mesh3d.Cylinder.radius", "float",
                                 "float", low=2, high=9, out_low=0.008, out_high=0.03)),
            ("float_height", bind("launch3d.Thrown.distance", "mesh3d.Cylinder.height", "float",
                                  "float", low=2, high=9, out_low=0.24, out_high=0.85)),
            ("throw_power", bind("gesture.Charge.power", "launch3d.Thrown.power", "caster", "float")),
            # What lives there is drawn as the float lands; then it makes up its mind.
            ("catcher", {
                "tag.Tag": {"tag": "catcher"},
                "lottery.Draw": {"set": self.waters, "start": "splash", "take": "caught",
                                 "drawn_action": "interest"},
                "reaction.Cue": {
                    "start": "interest", "stop": "home", "press": self.button, "wait_min": self.waits[0],
                    "wait_max": self.waits[1], "window": self.window, "feints": self.feints, "again": True, "cue_action": "bite",
                    "feint_action": "nibble", "hit_action": "hooked", "early_action": "scared"},
                "tug.Tug": {
                    "start": "hooked", "stop": "home", "pull": self.button, "rival": "catcher",
                    "link": "lottery.Draw.drawn", "won_action": "caught", "broken_action": "snapped",
                    "slipped_action": "escaped", "surge_action": "surge"},
            }),
            ("size_pulls", bind("lottery.Draw.share", "tug.Tug.effort", "catcher", "catcher",
                                out_low=self.effort[0], out_high=self.effort[1])),
            ("reeling", bind("tug.Tug.progress", "launch3d.Thrown.drawn", "catcher", "float",
                             out_high=0.9)),
            ("reel_from_far", {"rules.OnAction": {"action": "cast", "source": "catcher",
                                                  "field": "tug.Tug.progress", "value": 0}}),
            ("caught_home", _then("caught", "home")),
            ("snapped_home", _then("snapped", "home")),
            ("escaped_home", _then("escaped", "home")),
            ("dry_home", _then("dry", "home")),
            ("nibbles", _played("float", "launch3d.Thrown.dip", "nibble",
                                [(0, 0), (4, 0.07), (10, 0), (15, 0.05), (22, 0)])),
            ("dives", _played("float", "launch3d.Thrown.dip", "bite",
                              [(0, 0), (5, 0.32), (12, 0.2), (18, 0.34), (46, 0.3), (60, 0)])),
            ("splashes", _played("float", "launch3d.Thrown.dip", "splash",
                                 [(0, 0.18), (8, 0.02), (16, 0.08), (26, 0)])),
            ("fight", {"tag.Tag": {"tag": "fight"},
                       "toggle.Toggle": {"turn_on": "hooked", "off": "home"}}),
        ]

    def goes_under(self):
        """Drops where the float dives."""
        return [
            entity("bite_splash", tag("bite_splash"), {
                "transform3d.Position": {},
                "particles3d.Emitter": {"action": "bite", "burst": 18, "lifetime": 0.6, "speed": 1.8, "speed_spread": 0.8,
                                        "spread": 80, "size": 0.045, **rgb(0xFFFFFF), **DROPS}},
                bind("transform3d.Position.x", "transform3d.Position.x", "float", copy=True)),
            entity("bite_splash_z", bind("transform3d.Position.z", "transform3d.Position.z", "float", "bite_splash", copy=True)),
        ]


def catch(name, weight, low, high, rival, into, shown=(), needs=(), waters="sea", seconds=2.6, label=(0.26, 34, 0xFFF6DE)):
    """The prefab of something that bites. weight: how often it comes, against the others, where its needs allow it (lottery.Need);
    low and high: how much it weighs; rival: how it pulls (tug.Rival); into: (tag, field) of the number it adds one to. What was
    caught is shown for some seconds: its name with its weight (the text fish.<name>; label: height on the screen, size, colour), and
    shown, entities held before the eyes."""
    revealed = {"lottery.Reveal": {"draw": "catcher", "seconds": seconds}}
    return {"schema_version": 1, "name": name, "components": {
        "lottery.Lot": {"set": waters, "weight": weight, "low": low, "high": high, "skew": 1.8, "source": into[0], "field": into[1],
                        "give": 1},
        "tug.Rival": rival,
    }, "parts": [
        *[{"components": dict(one)} for one in needs],
        entity("label", on_screen(0.5, label[0]), text(f"fish.{name}", *label[1:]), revealed,
               bind("lottery.Draw.last_amount", "text2d.Text.value", "catcher", copy=True, step=1)),
        *[entity(one["name"], one["components"], revealed) for one in shown]]}


def gauge(dy=-118, wide=420.0):
    """The gauge of the line, from the bottom of the screen: a band that moves, a needle to keep in it, what is won and what wears.
    And, in the middle, how far the throw will go."""
    along = {"out_low": -wide / 2, "out_high": wide / 2}
    seen = {"toggle.ShownBy": {"toggle": "fight"}}
    low = lambda up=0: on_screen(0.5, 1, 0, dy - up)
    return [
        entity("gauge_back", low(), rect(wide + 12, 32, 0x10181E, 150), seen),
        entity("gauge_band", low(), rect(wide * 0.36, 22, 0x70CE8E, 220), seen,
               bind("tug.Tug.center", "transform2d.Anchor.offset_x", "catcher", **along)),
        entity("gauge_needle", low(), rect(6, 38, 0xFFFAEC), seen,
               bind("tug.Tug.tension", "transform2d.Anchor.offset_x", "catcher", **along)),
        entity("gauge_wear", low(), rect(wide + 20, 40, 0xEC4A36, 0, thickness=5), seen,
               bind("tug.Tug.strain", "debug_draw.Rect.alpha", "catcher", out_high=255)),
        entity("gauge_gain", low(32), rect(0, 7, 0xFFD678), seen,
               bind("tug.Tug.progress", "debug_draw.Rect.width", "catcher", out_high=wide)),
        entity("throw_gauge", on_screen(0.5, 0.5, 0, 46), rect(0, 6, 0xFFF6DE, 220),
               bind("gesture.Charge.load", "debug_draw.Rect.width", "caster", out_high=150)),
    ]
