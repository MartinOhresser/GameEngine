"""What the player does with their hands in games/ilot: walk, look, use what they look at, strike
with the hatchet, build with the mallet, fish, choose where to build. Assembled from the engine's gestures (docs/GESTES.md);
two buttons do it all: E uses what is looked at, the left button works with what is held."""

import importlib.util
from pathlib import Path

from kit import bind, entity, goes, held, on, on_screen, press, rect, rgb, tag, text, toggle, watch, while_on

GESTURES = Path(__file__).resolve().parent.parent.parent / "gestes3d"
_found = importlib.util.spec_from_file_location("gestures", GESTURES / "tools" / "make_assets.py")
gestures = importlib.util.module_from_spec(_found)
_found.loader.exec_module(gestures)

from copies import MANY  # noqa: E402
from pieces import bounds, drawn, taken  # noqa: E402
import sea  # noqa: E402 (it reads the gestures above)

FOV, HAND_FOV = 62, 50  # the camera's angle of view, and the one the hand is seen through
TOOLS = ["axe", "pick", "mallet", "rod", "saw"]  # keys 1 to 5
FOODS = ["coconut", "coconut_open", "fish", "cooked", "shell", "shell_cooked", "dried"]
MATERIALS = ["wood", "stick", "plank", "stone", "big_stone", "leaf", "rope"]
# All that may be in hand, in the order Tab and the wheel go through what one has; each is a phase of the hands, and
# others read holds_<name> (it is in hand) and uses_<name> (the left button, while it is).
HOLDS = [*TOOLS, "gourd", *FOODS, *MATERIALS]
HANDS = ["empty", *HOLDS]  # the phases from which something else may be taken
# (the first eight keep their numbers: the screen's helps count on them)
PHASES = ["empty", "axe", "rod", "line_out", "plan", "boat", "mallet", "pick", "saw", "gourd", *FOODS, *MATERIALS, "making"]
PHASE = 6  # the mallet in the list of phases (make_game.py)
AWAY = 30  # degrees: the narrow view a tool comes in from, out of the corner of the screen
WORDS = {   # said here until words_home.py says it
    "help.mallet": ("Clic gauche : frapper", "Left click: strike"),
    "hud.bring": ("{key:use}  Apporter", "{key:use}  Bring"),
    "say.nothing_left": ("Rien sur moi de ce qu'il faut ici", "I carry nothing of what this needs"),
    "help.pick": ("{key:act} : casser la pierre     {key:next_tool} : changer",
                  "{key:act}: break stone     {key:next_tool}: change"),
    "do.pick_up": ("Ramasser", "Pick up"),
}
# Held higher than in games/gestes3d, whose hand is cut by the bottom of the view.
gestures.ROD["y"] = -0.42
NOTEBOOK = {"x": -0.18, "y": -0.12, "z": -0.55, "yaw": 14, "pitch": 52, "fov": HAND_FOV}
# plan of book.py: what is drawn on the page of the notebook while one chooses its place
DRAWN = {"cabin": "cabin", "shelter": "shelter", "house": "cabin", "beacon": "other", "fire": "other", "rainwater": "other", "dryer": "other", "bench": "other", "spit": "other"}

# (copies.MANY says how many plans there are of each)
PAGES = {f"{name}{own}": drawn for name, drawn in DRAWN.items() for own in ([f"_{i + 1}" for i in range(MANY[name])] if name in MANY else [""])}


def player(start, yaw):
    return [
        entity("walker", tag("walker"), {
            "transform3d.Position": {"x": round(start[0], 2), "y": 3, "z": start[1]},
            "transform3d.Velocity": {},
            "collision3d.Capsule": {"radius": 0.35, "height": 1.8},
            "collision3d.Contacts": {},
            "fps3d.Look": {"yaw": yaw},
            "fps3d.Walk": {"min_ground": -1.0, "speed": 4.2, "run_speed": 7,
                          "sure_footed": True},  # waist deep at most; slopes as level ground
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


def swung(arm_name, name, phase, model, tool, hit, glance):
    """A tool swung from the right, the chop of games/ile3d: raised, then down and across to the middle of the view, edge
    first. The arm strikes, the model follows it; tool is the tag of what it is good at."""
    arm = "strike3d.Swing.swing"  # -0.6 wound up, 1 struck, 0 at rest
    return [
        entity(arm_name, tag(arm_name), held(phase), {
            "transform3d.Position": {}, "fps3d.Carried": {"eye": "eye", "x": 0, "y": 0, "z": 0},
            "strike3d.Swing": {"action": "act", "tool": tool, "range": 2.8, "swing_action": "swung", "delay": 0.28,
                               "rest": 0.65, "stop": 0.07, "windup": 0.6, "hit_action": hit,
                               "glance_action": glance, "miss_action": "missed"}}),
        entity(name, tag(name), held(phase), {
            "model3d.Model": {"model": model, "scale": 0.67},
            "model3d.InView": {"x": 0.295, "y": -0.336, "z": -0.695, "yaw": 10, "pitch": -5, "roll": -1,
                               "fov": HAND_FOV},
            "tween2d.Settle": {"field": "model3d.InView.fov", "toward": HAND_FOV, "rate": 0.16}}),
        *[entity(f"{name}_{field}", bind(arm, f"model3d.InView.{field}", arm_name, name, low=-0.6, out_low=wound,
                                         out_high=struck))
          for field, wound, struck in (("x", 0.34, 0.22), ("y", -0.366, -0.286), ("yaw", 2, 24), ("pitch", 22, -50),
                                       ("roll", -12, 18))],
        entity(f"{name}_dip", bind("fps3d.Eye.step_dip", "model3d.InView.z", "eye", name, out_low=-0.695,
                                   out_high=-0.735)),
        # A blow that lands sends the hand back for an instant.
        entity(f"{name}_kicks", on(hit, name, "model3d.InView.fov", HAND_FOV + 2)),
    ]


def edges(tool, phase, powers):
    """What a tool is good at: {material: power}, None for any material; 0 only glances off."""
    return [entity(None, tag(tool), {"strike3d.Edge": {**({"material": kind} if kind else {}), "power": power}}, held(phase))
            for kind, power in powers.items()]


def hatchet():
    """For wood. The big trunks, the wreck's timbers and stone are not for it."""
    return swung("arm", "axe", "axe", "hachette_pierre_vue", "edge", "struck", "axe_glances") + edges(
        "edge", "axe", {"wood": 2, "frame": 1, "built_wood": 1, "trunk": 0, "works": 0, "sawn_log": 0, "stone": 0, "built_stone": 0})


def pickaxe():
    """For stone, the island's and what is built of it, and nothing else."""
    return swung("pickaxe_arm", "pickaxe", "pick", "pioche_vue", "pickaxe_head", "chipped", "pick_glances") + edges(
        "pickaxe_head", "pick", {"stone": 1, "built_stone": 1, None: 0}) + [
        entity(None, press("pick_glances", "glanced"))]


USES = {"axe": 60, "pick": 45, "mallet": 90, "rod": 12, "saw": 60}     # what each does before it breaks
WEARS = {"axe": "struck", "pick": "chipped", "mallet": "hammered", "rod": "caught", "saw": "sawn"}


def wear():
    """Each tool wears as it is used, and breaks: one makes another, or takes a spare in the stores."""
    return [entity(f"wear_{tool}", tag(f"wear_{tool}"), {"phase.ActiveIn": {"phases": [tool, "line_out"] if tool == "rod" else [tool]}, "reserve.Wear": {
        "kind": tool, "action": action, "uses": USES[tool], "broken_action": "tool_broke"}}) for tool, action in WEARS.items()]


# What lies on the ground once thrown: (model, scale). A thing is one unit, and is taken up again like any other.
THROWN = {
    "wood": ("rondin", 1.0), "stick": ("baton", 1.0), "plank": ("planche", 1.3), "stone": ("caillou_a", 1.6), "big_stone": ("grosse_pierre_a", 1.0),
    "leaf": ("feuilles", 1.3), "rope": ("corde", 1.0), "coconut": ("noix_de_coco_a", 1.2), "coconut_open": ("coco_ouverte", 1.0),
    "fish": ("poisson_cru", 1.0), "cooked": ("poisson_grille", 1.0), "shell": ("coquillage_b", 1.0),
    "shell_cooked": ("coquillage_cuit", 1.0), "dried": ("poisson_seche", 1.0),
}
HEAPED = {   # what lies there when more than one is thrown at once; the others show one, which holds them all
    "wood": ("tas_rondins_a", 0.85), "stick": ("tas_batons_a", 0.7), "plank": ("tas_planches_a", 0.6), "stone": ("tas_pierres_a", 0.55), "big_stone": ("tas_grosses_pierres_a", 1.0),
    "leaf": ("tas_feuilles_a", 0.6), "coconut": ("tas_noix_a", 1.0), "dried": ("tas_poissons_seches_a", 1.0),
}
LONG = 0.45     # seconds R is held for all of it to go


SEEN = 0.7757   # tan(HAND_FOV / 2) / tan(FOV / 2): how much nearer a thing of the world looks as large as in the hand


def leaving(kind, heap=False):
    """Where in front of the eye what is thrown looks as it did in the hand, for it to leave from there: (x, y, z)."""
    from gestures import HELD, REST      # (at call time: it reads this file)

    size = lambda model, scale: max(high - low for low, high in zip(*bounds(model))) * scale
    larger = min(size(*(HEAPED if heap else THROWN)[kind]) / size(*HELD[kind]), 4)
    return tuple(round(larger * at, 3) for at in (REST["x"], REST["y"] + 0.02, -REST["z"] * SEEN))


def flies(name, kind, heap=False):
    """It leaves the hand, turns over once if it is small, and falls beyond where it looked to be."""
    away = max(1.4, leaving(kind, heap)[2] + 0.5)
    return {"interact3d.PutDown": {"from": "walker", "distance": round(away, 2), "spread": 16, "fall": 3, "above": 0.02, "lean": 1, "leaves": f"leaves_{name}",
                                   "seconds": 0.42, "arc": 0.16, "turns": 0 if heap or kind in ("wood", "plank", "leaf", "rope") else 1, "down_action": "dropped"}}


def dropped():
    """The prefabs of what is thrown: dropped_<kind>, and heap_<kind> for many at once. Each holds what was thrown; one
    takes of it what one can still carry."""
    def thing(name, kind, model, scale, radius):
        return {"schema_version": 1, "name": name, "components": {
            "transform3d.Position": {}, "transform3d.Rotation": {}, **flies(name, kind, name.startswith("heap_")),
            "model3d.Model": {"model": model, "scale": scale}, "collision3d.Sphere": {"radius": radius},
            "interact3d.Usable": {"prompt": "do.pick_up", "action": f"got_{kind}", "vanish": True, "needs_each": True,
                                  **taken(kind)}}, "parts": []}

    return [thing(f"dropped_{kind}", kind, *model, 0.45) for kind, model in THROWN.items()] + [
        thing(f"heap_{kind}", kind, *model, 0.55) for kind, model in HEAPED.items()]


def dropping():
    """drop_item, let go at once or after a while: drop_one or drop_all, of what is in hand. It leaves the right hand (throws:
    gestures.THROWS) and falls; what that hand holds next is only shown then. Nothing is thrown while one eats."""
    return [
        entity("thrower", {"gesture.Charge": {"action": "drop_item", "full": LONG, "min": 1, "short_action": "drop_one",
                                              "released": "drop_all"}}, while_on("right_feeds", True)),
        *[entity(f"leaves_{name}", tag(f"leaves_{name}"), {"transform3d.Position": {}, "fps3d.Carried": {"eye": "eye", **dict(zip("xyz", leaving(kind, heap)))}})
          for heap, kinds in ((False, THROWN), (True, HEAPED)) for kind in kinds for name in (f"{'heap' if heap else 'dropped'}_{kind}",)],
        *[entity(f"drops_{kind}", {"reserve.Drop": {
            "kind": kind, "action": "drop_one", "all_action": "drop_all", "prefab": f"dropped_{kind}", "carrier": "carried",
            "field": "interact3d.Usable.value", **({"pile": f"heap_{kind}"} if kind in HEAPED else {}),
            "done_action": "throws"}}, {"phase.ActiveIn": {"phases": [kind]}}) for kind in THROWN],
        entity(None, {"sound.Sound": {"sound": "knock_1", "action": "dropped", "variants": 2, "pitch_spread": 0.05}}),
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


def mallet():
    """What is built is built with it: a short blow, straight down, before the eyes."""
    arm = "strike3d.Swing.swing"
    return [
        entity("mallet_arm", tag("mallet_arm"), held("mallet"), {
            "transform3d.Position": {}, "fps3d.Carried": {"eye": "eye", "x": 0, "y": 0, "z": 0},
            "strike3d.Swing": {"action": "act", "tool": "mallet_head", "range": 2.8, "swing_action": "swung", "delay": 0.2,
                               "rest": 0.6, "stop": 0.06, "windup": 0.5, "hit_action": "hammered",
                               "glance_action": "taps", "miss_action": "missed"}}),
        entity("mallet", tag("mallet"), held("mallet"), {
            "model3d.Model": {"model": "maillet_vue", "scale": 0.67},
            "model3d.InView": {"x": 0.25, "y": -0.32, "z": -0.7, "yaw": 6, "pitch": 2, "roll": 0, "fov": HAND_FOV},
            "tween2d.Settle": {"field": "model3d.InView.fov", "toward": HAND_FOV, "rate": 0.16}}),
        *[entity(f"mallet_{field}", bind(arm, f"model3d.InView.{field}", "mallet_arm", "mallet", low=-0.5, out_low=wound,
                                         out_high=struck))
          for field, wound, struck in (("x", 0.25, 0.19), ("y", -0.26, -0.34), ("yaw", 6, 10), ("pitch", 26, -58), ("roll", -3, 3))],
        entity("mallet_dip", bind("fps3d.Eye.step_dip", "model3d.InView.z", "eye", "mallet", out_low=-0.7, out_high=-0.74)),
        entity("mallet_kicks", on("hammered", "mallet", "model3d.InView.fov", HAND_FOV + 2)),
        # It is worth nothing against anything else.
        entity(None, tag("mallet_head"), {"strike3d.Edge": {"material": "works", "power": 1}}, held("mallet")),
        entity(None, tag("mallet_head"), {"strike3d.Edge": {"power": 0}}, held("mallet")),
    ]


def changing():
    """The mallet, once there is one, takes the place of the hatchet before what is being built, which comes back a moment after one turns away.
    Whoever takes the hatchet there keeps it, until they come back or strike the site with it."""
    building = while_on("site_there", False, "site_done", True)
    at = lambda *phases: {"phase.ActiveIn": {"phases": list(phases)}}
    return [
        # It sees a little further than the hands reach.
        entity("scout", tag("scout"), {"transform3d.Position": {}, "fps3d.Carried": {"eye": "eye", "x": 0, "y": 0, "z": 0},
                                       "build3d.Bringer": {"range": 3.8}}, at(*HANDS)),
        *[entity(name, tag(name), {"toggle.Toggle": {}}, bind(f"build3d.Bringer.{field}", "toggle.Toggle.on", "scout", low=low))
          for name, field, low in (("site_there", "site", 0), ("site_done", "share", 0.9999), ("site_begun", "share", 1e-4))],
        entity(None, watch("scout", "build3d.Bringer.site", "sees_site", 1, 1e30, once=False)),
        entity(None, watch("scout", "build3d.Bringer.share", "sees_site", -1, 0.9999, once=False)),
        entity(None, watch("scout", "build3d.Bringer.site", "leaves_site", -1, 0.5, once=False)),
        entity(None, watch("scout", "build3d.Bringer.share", "leaves_site", 0.9999, 2, once=False)),
        entity(None, press("sees_site", "mallet_due", 6), while_on("has_mallet"), at("axe")), entity(None, press("leaves_site", "axe_due", 40)),
        entity("mallet_came", tag("mallet_came"), toggle("mallet_due", "tool_chosen")),
        entity("mallet_comes", goes("mallet_due", ["axe"], "mallet"), building),
        entity("axe_is_back", goes("axe_due", ["mallet"], "axe"), while_on("site_there", True, "mallet_came")),
        entity("axe_is_back_too", goes("axe_due", ["mallet"], "axe"), while_on("site_done", False, "mallet_came")),
        # With the rod, a material or nothing in hand it waits for a click: one may only be passing by, or fishing.
        entity(None, press("act", "wants_mallet"), building),
        entity("mallet_is_wanted", goes("wants_mallet", ["empty", "rod", *MATERIALS], "mallet"), while_on("held_still", True, "has_mallet")),
        entity(None, press("wants_mallet", "no_mallet"), while_on("has_mallet", True)),
        entity(None, on("wants_mallet", "mallet", "model3d.InView.fov", AWAY), at("empty", "rod", *MATERIALS)),
        entity(None, watch("hands", "phase.Phase.current", "mallet_in_hand", PHASE, PHASE, once=False)),
        # Each comes in from the corner of the view.
        entity(None, on("mallet_due", "mallet", "model3d.InView.fov", AWAY), at("axe")),
        entity(None, on("axe_due", "axe", "model3d.InView.fov", AWAY), at("mallet")),
        # The hatchet says what is not for it; on a site, it gives way to the mallet.
        entity(None, press("axe_glances", "glanced"), while_on("site_there", True)),
        entity(None, press("axe_glances", "wants_better"), building),
        entity(None, press("wants_better", "mallet_due"), while_on("has_mallet")),
        entity(None, press("wants_better", "no_mallet"), while_on("has_mallet", True)), entity(None, press("axe_glances", "taps"), while_on("site_done")),
    ]


# -------------------------------------------------------------------------------------- building
def building():
    """The notebook shows the plan, the mallet brings and builds."""
    at_the_eye = {"transform3d.Position": {}, "fps3d.Carried": {"eye": "eye", "x": 0, "y": 0, "z": 0}}
    return [
        entity("planner", tag("planner"), at_the_eye, {
            "build3d.Builder": {
                "open": True, "keep_open": True, "place": "act", "turn_left": "turn_plan", "turn_right": "turn_back",
                "range": 9, "turn_speed": 100, "placed_action": "placed", "refused_action": "refused"},
            "phase.ActiveIn": {"phases": ["plan"]}}),
        # What a site needs is brought with the hand, whatever it holds, as long as nothing else is looked at. What lies on the
        # ground of a site is not looked at while one has something for it: one puts that down first.
        entity("bearer", tag("bearer"), at_the_eye, {"build3d.Bringer": {"range": 3.4}}),
        # Before the first blow of the mallet, a site is given up as its plan is: all that lies there comes back.
        entity("undoes", tag("undoes"), at_the_eye, {"build3d.Bringer": {"range": 3.4, "demolish": "gives_up_site", "demolished_action": "site_undone"}},
               while_on("site_there", False, "site_begun", True)),
        entity(None, press("cancel", "gives_up_site"), {"phase.ActiveIn": {"phases": PHASES[:-1]}}),       # (it stops what is being made first)
        entity("bears", tag("bears"), {"build3d.Shortage": {"from": "bearer"}}),
        entity(None, bind("build3d.Shortage.held", "interact3d.Aim.range", "bears", "eye", low=0, high=0.5, out_low=3.2, out_high=0)),
        entity("aims", tag("aims"), {"toggle.Toggle": {}}, bind("interact3d.Aim.has_target", "toggle.Toggle.on", "eye", copy=True)),
        entity("carrier", tag("carrier"), at_the_eye, {
            "build3d.Bringer": {"action": "use", "range": 3.4, "rest": 0.22, "load": 2, "ahead": True, "brought_action": "site_fed",
                                "empty_action": "nothing_left"}}, while_on("aims", True, "held_still", True)),
        entity("notebook", held("plan"), {"model3d.Model": {"model": "notebook", "scale": 0.9}, "model3d.InView": dict(NOTEBOOK)}),
        *[entity(f"notebook_{name}", {
            "model3d.Model": {"model": f"notebook_{drawn}", "scale": 0.9}, "model3d.InView": dict(NOTEBOOK),
            "bind.ShownWhen": {"source": "build3d.Plan.shown", "from": f"plan_{name}", "min": 1, "max": 1}})
          for name, drawn in PAGES.items()],
        entity("plan_opens", goes("to_place", HANDS, "plan")),
        # Back to the hatchet, or to empty hands without one.
        *[entity(f"plan_ends_{action}", goes(action, ["plan"], "axe"), while_on("has_axe")) for action in ("plan_done", "cancel")],
        *[entity(None, {"phase.Transition": {**goes(action, ["plan"], "empty")["phase.Transition"], "order": 1}})
          for action in ("plan_done", "cancel")],
        entity(None, press("placed", "plan_done", 14)),       # (the click that places does not strike as well)
    ]


def choosing():
    """Tab and the wheel go through all that one has and nothing else; a key for each tool; the left button uses what is
    held. What is used up, or breaks, gives way to the next thing, or leaves the hands empty."""
    import stores  # (at call time: it reads this file's neighbours)

    has = {name: f"has_{name}" for name in (*TOOLS, "gourd")} | {kind: f"carries_{kind}" for kind in (*FOODS, *MATERIALS)}
    made = [entity("wheel", tag("wheel"), {"phase.Wheel": {"next": "next_tool", "previous": "previous_tool",
                                                           "from": ["empty"], "rest": "empty"}})]
    for order, name in enumerate(HOLDS):
        made += [
            entity(f"slot_{name}", tag(f"slot_{name}"), {"phase.Choice": {
                "phase": name, "order": order, **({"also": ["line_out"]} if name == "rod" else {})}}, while_on(has[name])),
            entity(f"holds_{name}", tag(f"holds_{name}"), {"toggle.Toggle": {}},
                   bind("phase.Choice.chosen", "toggle.Toggle.on", f"slot_{name}", copy=True)),
            entity(None, press("uses", f"uses_{name}"), {"phase.ActiveIn": {"phases": [name]}}),
        ]
    # How many of each is carried: none or some. (stores.kept says it for the tools.)
    for kind in (*FOODS, *MATERIALS):
        made += [entity(f"carries_{kind}", tag(f"carries_{kind}"), toggle(f"carries_{kind}_on", f"carries_{kind}_off")),
                 entity(None, watch(kind, "reserve.Reserve.amount", f"carries_{kind}_on", 0.5, once=False)),
                 entity(None, watch(kind, "reserve.Reserve.amount", f"carries_{kind}_off", -1, 0.49, once=False))]
    for tool in TOOLS:
        if tool not in stores.TOOLS:
            made.append(entity(f"has_{tool}", tag(f"has_{tool}"), toggle(f"{tool}_held", f"{tool}_gone")))
    return made + [
        # (not before what was thrown has left the hand, and the next thing is seen in it)
        entity(None, press("act", "uses"), while_on("hand_throws_on", True)),
        entity("puts_all_down", goes("last_view", HANDS, "empty")),
        # A talk is held with empty hands.
        entity("talk_puts_down", goes("talk", HANDS, "empty")),
        entity("talk_takes_back", goes("talked", ["empty"], "axe"), while_on("has_axe")),
        *[entity(f"{tool}_made_taken", goes(f"{tool}_made", [*HANDS, "making"], tool)) for tool in TOOLS],
        # The mallet just made is seen for a moment: from then on it comes when it is needed.
        entity(None, press("mallet_made", "mallet_due")), entity(None, press("mallet_made", "axe_due", 150)),
        *[entity(f"take_{tool}", goes(f"take_{tool}", HANDS, tool), while_on(f"has_{tool}")) for tool in TOOLS],
        *[entity(None, press(chosen, "tool_chosen"))
          for chosen in ("next_tool", "previous_tool", *(f"take_{tool}" for tool in TOOLS))],
        entity("line_breaks_too", goes("rod_gone", ["line_out"], "empty")),
        entity(None, press("rope_made", "braids")),     # (stores.kept says which one has)
        # What is taken off a fire, or an opened nut picked up, comes into the hand when it holds nothing: else it keeps what it has.
        *[entity(f"got_{kind}_taken", goes(f"got_{kind}", ["empty"], kind)) for kind in ("cooked", "shell_cooked", "coconut_open")],
    ]


def crafting():
    """While a tool is being made before one's eyes (crafts.py), both hands are taken: nothing is struck, changed, thrown, picked up nor
    brought. One may walk. F stops it, and so does all that holds the player still: a talk, a faint, a night; nothing is lost."""
    import crafts

    making = {"phase.ActiveIn": {"phases": ["making"]}}
    hands_off = lambda target, onto, value: entity(None, bind("phase.Phase.current", target, "hands", onto, out_low=value, out_high=value, rests=True), making)
    return [
        *crafts.everything(),
        *[entity(f"{tool}_is_begun", goes(made.started, [*HANDS, "plan"], "making")) for tool, made in crafts.MADE.items()],
        *[entity(None, press(start, crafts.STOPS), making) for start in ("cancel", "hold_still", "talk")],
        # Back to the hatchet, or to empty hands without one, or before someone who speaks.
        *[entity(None, {"phase.Transition": {**goes(crafts.STOPPED, ["making"], to)["phase.Transition"], "order": order}}, *when) for order, (to, *when) in enumerate((
            ("empty", while_on("held_still")), ("axe", while_on("has_axe")), ("empty",)))],
        # (written after what the rest says of them)
        hands_off("interact3d.Aim.range", "eye", 0), hands_off("toggle.Toggle.on", "aims", 1),
    ]


def feel():
    """What a blow, a find or a landing does to the view and to the ear."""
    look = {"rate": 0, "lifetime": 0.8, "speed": 2.6, "speed_spread": 1.2, "spread": 110, "gravity": 9, "size": 0.035,
             "end_size": 0.025, "lands": False, "shape": 2, "spin": 500}
    wood, stone = (0xB07C46, 0x7E5630), (0xC9C4BA, 0x7D786F)  # what flies, from new to spent
    blows = [one for arm, name, action, many, stops, shakes, flies in (
        ("arm", "chips", "struck", 14, 4, 0.3, wood), ("mallet_arm", "splinters", "hammered", 8, 3, 0.2, wood),
        ("pickaxe_arm", "shards", "chipped", 14, 4, 0.3, stone)) for one in (
            *[entity(f"{name}_{axis}", bind(f"strike3d.Swing.hit_{axis}", f"transform3d.Position.{axis}", arm, name, copy=True))
              for axis in "xyz"],
            entity(name, tag(name), {"transform3d.Position": {}, "particles3d.Emitter": {
                "action": action, "burst": many, **look, **rgb(flies[0]), **rgb(flies[1], "end_")}}),
            entity(f"{name}_stop", {"transform2d.Hitstop": {"action": action, "ticks": stops}}),
            entity(f"{name}_shake", {"camera3d.Shake": {"action": action, "amount": shakes}}))]
    return [
        *blows,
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
    return [*player(start, yaw), *hatchet(), *pickaxe(), *wear(), *mallet(), *dropping(), *changing(), *fishing(), *building(), *choosing(), *crafting(), *feel(), *gauge()]


