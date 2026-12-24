"""What the player does with their hands in games/ilot: walk, look, use what they look at, strike
with the hatchet, fish, choose where to build. Assembled from the engine's gestures (docs/GESTES.md);
two buttons do it all: E uses what is looked at, the left button works with what is held."""

import importlib.util
from pathlib import Path

from kit import bind, entity, goes, held, on, on_screen, rect, rgb, tag, text, toggle, while_on

GESTURES = Path(__file__).resolve().parent.parent.parent / "gestes3d"
_found = importlib.util.spec_from_file_location("gestures", GESTURES / "tools" / "make_assets.py")
gestures = importlib.util.module_from_spec(_found)
_found.loader.exec_module(gestures)

import sea  # noqa: E402 (it reads the gestures above)

FOV, HAND_FOV = 62, 50  # the camera's angle of view, and the one the hand is seen through
TOOLS = ["empty", "axe", "rod"]
# Held higher than in games/gestes3d, whose hand is cut by the bottom of the view.
gestures.ROD["y"] = -0.42
NOTEBOOK = {"x": -0.18, "y": -0.12, "z": -0.55, "yaw": 14, "pitch": 52, "fov": HAND_FOV}
# plan of story.py: what is drawn on the page of the notebook while it is the one chosen
DRAWN = {"shelter": "shelter", "cabin": "cabin", "cabin_two": "cabin", "beacon": "other", "rainwater": "other", "dryer": "other", "house": "cabin"}


def player(start, yaw):
    return [
        entity("walker", tag("walker"), {
            "transform3d.Position": {"x": round(start[0], 2), "y": 3, "z": start[1]},
            "transform3d.Velocity": {},
            "collision3d.Capsule": {"radius": 0.35, "height": 1.8},
            "collision3d.Contacts": {},
            "fps3d.Look": {"yaw": yaw},
            "fps3d.Walk": {"min_ground": -1.0, "speed": 4.2, "run_speed": 7},  # waist deep at most
        }, sea.rider(), while_on("held_still", inverse=True)),
        entity("camera", tag("eye"), {
            "transform3d.Position": {},
            "camera3d.Camera": {"fov": FOV, "near_clip": 0.05, "far_clip": 3000},
            "fps3d.Eye": {"body": "walker", "height": 0.8, "step_length": 2.1},
            "interact3d.Aim": {"use": "use", "range": 3.2, "assist": 7}}),
        # What holds the player still: a pause, or a moment the story tells.
        entity("held_still", tag("held_still"), toggle("hold_still", "let_go", on=True)),
        entity("hands", tag("hands"), {"phase.Phase": {}}),
    ]


# ------------------------------------------------------------------------------- the held things
def carried(name, x, y, z, **more):
    return entity(name, tag(name), {"transform3d.Position": {},
                                    "fps3d.Carried": {"eye": "eye", "x": x, "y": y, "z": z, **more}})


def hatchet():
    """The chop of games/ile3d: raised on the right, then down and across to the middle of the view, edge first."""
    arm = "strike3d.Swing.swing"  # -0.6 wound up, 1 struck, 0 at rest
    return [
        entity("arm", tag("arm"), held("axe"), {
            "transform3d.Position": {}, "fps3d.Carried": {"eye": "eye", "x": 0, "y": 0, "z": 0},
            "strike3d.Swing": {"action": "act", "tool": "edge", "range": 2.8, "swing_action": "swung", "delay": 0.28,
                               "rest": 0.65, "stop": 0.07, "windup": 0.6, "hit_action": "struck",
                               "glance_action": "glanced", "miss_action": "missed"}}),
        entity("axe", tag("axe"), held("axe"), {
            "model3d.Model": {"model": "hachette_pierre_vue", "scale": 0.67},
            "model3d.InView": {"x": 0.295, "y": -0.336, "z": -0.695, "yaw": 10, "pitch": -5, "roll": -1,
                               "fov": HAND_FOV},
            "tween2d.Settle": {"field": "model3d.InView.fov", "toward": HAND_FOV, "rate": 0.16}}),
        *[entity(f"axe_{field}", bind(arm, f"model3d.InView.{field}", "arm", "axe", low=-0.6, out_low=wound,
                                      out_high=struck))
          for field, wound, struck in (("x", 0.34, 0.22), ("y", -0.366, -0.286), ("yaw", 2, 24), ("pitch", 22, -50),
                                       ("roll", -12, 18))],
        entity("axe_dip", bind("fps3d.Eye.step_dip", "model3d.InView.z", "eye", "axe", out_low=-0.695,
                               out_high=-0.735)),
        # A blow that lands sends the hand back for an instant.
        entity("axe_kicks", on("struck", "axe", "model3d.InView.fov", HAND_FOV + 2)),
        # What it is good at. The big trunks and the wreck's timbers are not for it.
        *[entity(None, tag("edge"), {"strike3d.Edge": {"material": kind, "power": power}}, held("axe"))
          for kind, power in (("wood", 2), ("frame", 1), ("trunk", 0))],
    ]


def fishing():
    """The rod of games/gestes3d, a little kinder: what lives there comes sooner and gives more time."""
    made = [{"name": one["name"], "components": one["components"]} for one in gestures.named(gestures.fishing())]
    parts = {one["name"]: one["components"] for one in made}
    parts["caster"]["gesture.Charge"]["action"] = "act"
    parts["catcher"]["tug.Tug"]["pull"] = "act"
    parts["catcher"]["reaction.Cue"].update(press="act", wait_min=1.8, wait_max=5, window=0.9, feints=1)
    parts["size_pulls"]["bind.Bind"].update(out_low=0.8, out_high=1.2)
    drops = {"rate": 0, "gravity": 8, "end_size": 0.02, **rgb(0xDDF4F6, "end_")}
    parts["float"]["particles3d.Emitter"] = {
        "action": "splash", "burst": 26, "lifetime": 0.7, "speed": 2.4, "speed_spread": 1.2, "spread": 60, "size": 0.05,
        **rgb(0xDDF4F6), **drops}
    return made + [
        entity("bite_splash", tag("bite_splash"), {
            "transform3d.Position": {},
            "particles3d.Emitter": {"action": "bite", "burst": 18, "lifetime": 0.6, "speed": 1.8, "speed_spread": 0.8,
                                    "spread": 80, "size": 0.045, **rgb(0xFFFFFF), **drops}},
            bind("transform3d.Position.x", "transform3d.Position.x", "float", copy=True)),
        entity("bite_splash_z", bind("transform3d.Position.z", "transform3d.Position.z", "float", "bite_splash",
                                     copy=True)),
    ]


# grams from and to, how often, how it pulls; the first age has only what comes near the shore
SPECIES = [
    ("sardine", 10, 60, 180, 1.6, {"strength": 0.2, "yield": 0.7, "wander": 0.1, "stamina": 3}),
    ("dorade", 6, 300, 1800, 1.0, {"strength": 0.4, "yield": 0.4, "wander": 0.16, "stamina": 5}),
    ("rouget", 5, 150, 700, 1.2, {"strength": 0.32, "yield": 0.5, "wander": 0.2, "stamina": 4}),
    ("maquereau", 5, 200, 900, 1.1, {"strength": 0.36, "yield": 0.45, "calm_min": 0.6, "calm_max": 1.4, "stamina": 5}),
    ("bar", 2, 600, 4500, 0.8, {"strength": 0.5, "yield": 0.3, "wander": 0.2, "stamina": 7}),
]


def species():
    """A species is data: how often it comes, how big, how it pulls, and its model shown when caught."""
    made = []
    for name, weight, low, high, scale, rival in SPECIES:
        revealed = {"lottery.Reveal": {"draw": "catcher", "seconds": 2.6}}
        made.append({"schema_version": 1, "name": name, "components": {
            "lottery.Lot": {"set": "sea", "weight": weight, "low": low, "high": high, "skew": 1.8, "source": "fish",
                            "field": "reserve.Reserve.amount", "give": 1},
            "tug.Rival": rival,
        }, "parts": [
            entity("label", on_screen(0.5, 0.26), text(f"fish.{name}", 34, 0xFFF6DE), revealed,
                   bind("lottery.Draw.last_amount", "text2d.Text.value", "catcher", copy=True, step=1)),
            entity("body", {
                "transform3d.Position": {},
                "fps3d.Carried": {"eye": "eye", "x": 0, "y": -0.1, "z": 0.75, "yaw": 100},
                "model3d.Model": {"model": name, "scale": scale}}, revealed)]})
    return made


# -------------------------------------------------------------------------------------- building
def building():
    """The notebook shows the plan, the hatchet brings and builds."""
    at_the_eye = {"transform3d.Position": {}, "fps3d.Carried": {"eye": "eye", "x": 0, "y": 0, "z": 0}}
    return [
        entity("planner", tag("planner"), at_the_eye, {
            "build3d.Builder": {
                "open": True, "keep_open": True, "place": "act", "turn_left": "turn_plan", "turn_right": "turn_back",
                "next": "next_page", "previous": "last_page",
                "range": 9, "turn_speed": 100, "placed_action": "placed", "refused_action": "refused"},
            "phase.ActiveIn": {"phases": ["plan"]}}),
        entity("carrier", tag("carrier"), at_the_eye, {
            "build3d.Bringer": {"action": "act", "range": 3.4, "rest": 0.22, "brought_action": "brought",
                                "empty_action": "nothing_left"},
            "phase.ActiveIn": {"phases": ["axe"]}}),
        entity("notebook", held("plan"), {"model3d.Model": {"model": "notebook", "scale": 0.9}, "model3d.InView": dict(NOTEBOOK)}),
        *[entity(f"notebook_{name}", {
            "model3d.Model": {"model": f"notebook_{drawn}", "scale": 0.9}, "model3d.InView": dict(NOTEBOOK),
            "bind.ShownWhen": {"source": "build3d.Plan.shown", "from": f"plan_{name}", "min": 1, "max": 1}})
          for name, drawn in DRAWN.items()],
        entity("plan_opens", goes("plan", ["empty", "axe", "rod"], "plan"), while_on("may_plan")),
        *[entity(f"plan_ends_{action}", goes(action, ["plan"], "axe")) for action in ("placed", "home", "plan")],
    ]


def choosing():
    """One key for each tool, and one that goes from one to the next, among those already made."""
    takes = [
        entity("puts_all_down", goes("last_view", TOOLS, "empty")),
        # A talk is held with empty hands.
        entity("talk_puts_down", goes("talk", TOOLS, "empty")),
        entity("talk_takes_back", goes("talked", ["empty"], "axe"), while_on("has_axe")),
        entity("axe_made_taken", goes("axe_made", TOOLS, "axe")),
        entity("rod_made_taken", goes("rod_made", TOOLS, "rod")),
        entity("take_axe", goes("take_axe", TOOLS, "axe"), while_on("has_axe")),
        entity("take_rod", goes("take_rod", TOOLS, "rod"), while_on("has_rod")),
        entity("next_is_rod", goes("next_tool", ["axe"], "rod"), while_on("has_rod")),
        entity("next_is_axe", goes("next_tool", ["empty", "rod"], "axe"), while_on("has_axe")),
    ]
    return takes + [entity(name, tag(name), toggle(made)) for name, made in (("has_axe", "axe_made"),
                                                                            ("has_rod", "rod_made"))]


def feel():
    """What a blow, a find or a landing does to the view and to the ear."""
    chips = {"rate": 0, "lifetime": 0.8, "speed": 2.6, "speed_spread": 1.2, "spread": 110, "gravity": 9, "size": 0.035,
             "end_size": 0.025, "lands": False, "shape": 2, "spin": 500}
    hit = [entity(f"chips_{axis}", bind(f"strike3d.Swing.hit_{axis}", f"transform3d.Position.{axis}", "arm", "chips",
                                        copy=True)) for axis in "xyz"]
    return [
        *hit,
        entity("chips", tag("chips"), {"transform3d.Position": {}, "particles3d.Emitter": {
            "action": "struck", "burst": 14, **chips, **rgb(0xB07C46), **rgb(0x7E5630, "end_")}}),
        entity("blow_stops", {"transform2d.Hitstop": {"action": "struck", "ticks": 4}}),
        entity("blow_shakes", {"camera3d.Shake": {"action": "struck", "amount": 0.3}}),
        entity("fall_shakes", {"camera3d.Shake": {"action": "felled", "amount": 0.6}}),
        entity("built_shakes", {"camera3d.Shake": {"action": "stage_done", "amount": 0.35}}),
        entity("glance_shakes", {"camera3d.Shake": {"action": "glanced", "amount": 0.2}}),
    ]


def gauge():
    """The line's gauge: a band that moves, a needle, what is won and what wears."""
    wide, dy = 420.0, -118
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


def everything(start, yaw):
    return [*player(start, yaw), *hatchet(), *fishing(), *building(), *choosing(), *feel(), *gauge()]


