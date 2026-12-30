"""The end of the first age, in games/ilot: the great fire and the raft that answers it, Basile who lands and is
welcomed, the house of stone in four stages, and the age that changes.

Flags that the screen reads too: has_beacon, beacon_lit, basile_home, has_house.
Actions other files may listen to: raft_answers, basile_lands, house_placed, house_gathers (Maelle and Basile are wanted
before the house: whoever has something else to do lets it go) and time_flies (the days go by in the last scene)."""

import json
import math

import ambiance
import atmosphere
import hands
import maelle
import make_island as isle
import stores
import tasks
from kit import (add, bind, entity, goes, held, on, press, rgb, tag, there_while, toggle, track, watch, while_on, xyz)
from pieces import (AMOUNT, VALUE, burst, flag, in_stage, modelled, number, on_ground, piece, site, stakes,
                    taken, wall)

PYRE = (4.6, 4.6)               # metres the great fire takes
FIRE_STAGES = [{"stone": 30}, {"wood": 20, "rope": 5}, {"wood": 20, "rope": 5}]     # its ring, its foot, its top
BEACON = {"wood": 40, "stone": 30, "rope": 10}
# The house, stage by stage: its foundations, its walls, its frame, its roof.
STAGES = [{"stone": 20}, {"stone": 40}, {"plank": 20, "wood": 12}, {"leaf": 8}]
HOUSE = {kind: sum(stage.get(kind, 0) for stage in STAGES) for kind in ("stone", "plank", "wood", "leaf")}
GROUND = (6.2, 5.2)             # metres it takes
UNEVEN = 1.1                    # how far the ground may go up and down under it: it is levelled
A_ROCK, BLOWS = 4, 5            # stones in each half of a rock, and the blows that split it
SPLITS = 480                    # seconds before another one is there

X, Y, Z = (f"transform3d.Position.{axis}" for axis in "xyz")
YAW, RATE, SET = "fps3d.Look.yaw", "tween2d.Settle.rate", "animation3d.Animator.set"
MOODS = ["basile_waves", "basile_stands"]
FAR = 10000                     # hours: what days.py makes the sun go towards
EVENING = 17.4                  # the hour of the house: the sun is low
DAYLIGHT, HOURS = ambiance.indoors("house_light", 4.5)      # what comes in by the door of the house, and when
WORDS = {                       # said here until words_home.py says it
    "say.no_week": ("Pas encore. Il faut d'abord de quoi manger une semaine dans la réserve.", "Not yet. A week of food has to be in the stores first."),
}


def one(name, *when, **at):
    """A part of a prefab."""
    return entity(name, {"transform3d.Position": {}, "transform3d.Attach": {**xyz(at.get("x", 0), at.get("y", 0), at.get("z", 0))}}, *when)


def pace(action, hours, ticks, *when):
    """So many hours in so many ticks, for the sky and for the hour of the day (days.py)."""
    return [entity(None, on(action, who, RATE, hours / ticks / FAR), *when) for who in ("day", "turn")]


# --------------------------------------------------------------------------------- the great fire
def beacon():
    """A pile of wood taller than a man, seen from the open sea. In the morning it is a heap of embers."""
    burning = there_while("beacon_lit", False, "beacon_out", True)
    ring = [modelled(f"ring_{i + 1}", "tas_pierres_b", 1, None, (1.75 * math.sin(turn), 0, 1.75 * math.cos(turn)), {"yaw": 50 * i}, scale=0.55)
            for i, turn in enumerate(math.pi * k / 4 for k in range(8))]
    foot = [modelled(f"foot_{i + 1}", "buches_a", 2, 2, (0.55 * math.sin(turn), 0.25 * (i % 2), 0.55 * math.cos(turn)), {"yaw": 90 * i}, scale=1.6)
            for i, turn in enumerate(math.pi * k / 2 for k in range(4))]
    return site("beacon", PYRE, 3, 6, FIRE_STAGES, [
        *ring, *foot,
        *stakes(2.1, 2.1),
        one("pile", {"model3d.Model": {"model": "grand_feu"}, "model3d.Switch": {"part": "allume", "off": "eteint"}},
            there_while("has_beacon", False, "beacon_out", True), bind("toggle.Toggle.on", "model3d.Switch.on", "beacon_lit")),
        one("embers", {"model3d.Model": {"model": "feu_de_camp", "scale": 2.4}, "model3d.Switch": {"part": "allume", "off": "eteint"}},
            there_while("beacon_out")),
        one("embers_smoke", {"particles3d.Emitter": {
            "rate": 7, "lifetime": 5, "lifetime_spread": 1, "speed": 0.9, "spread": 12, "size": 0.3, "end_size": 1.3, "wind": 0.6,
            "area_x": 0.7, "area_z": 0.7, "shape": 4, "appear": 0.2, "vanish": 0.5, "opacity": 0.3, "opacity_end": 0.0,
            **rgb(0x8A8488), **rgb(0xB4AEB2, "end_")}}, there_while("beacon_out"), y=0.5),
        one("body", {"collision3d.Capsule": {"radius": 1.1, "height": 2.6}, "collision3d.Solid": {}},
            while_on("has_beacon", False, "beacon_out", True), y=1.2),
        piece("torch", 3, None, (0, 1.2, 0), **{
            "collision3d.Sphere": {"radius": 1.9},
            "interact3d.Usable": {"prompt": "do.light", "action": "lights_beacon", "range": 4.5, "needs": stores.WEEK, "needs_field": VALUE,
                                  "needs_from": "food_stored", "refused_action": "no_week"}} | while_on(
                "night_falls", False, "beacon_lit", True)),
        *[one(f"beacon_{name}", {"particles3d.Emitter": fields}, burning, y=height)
          for name, (height, fields) in ambiance.blaze(2.2, 4.6).items()],
        one("beacon_roars", {"sound.Loop": {"sound": "fire_big", "fade": 1.5}, "sound3d.Source": {"full": 3, "reach": 45}},
            burning, y=1.2),
        one("beacon_light", {"light3d.PointLight": {**rgb(0xFF8A3A), "radius": 34, "intensity": 2.4, "flicker": 0.2}},
            burning, y=3.2),
        *atmosphere.great_fire(),
    ], "beacon_built")


def told():
    """Whether there is enough of each thing it takes, put by or brought to its site already (beacon_has_<kind>), and of all
    of them (beacon_ready): Maelle says it (words_home.BEACON)."""
    made = []
    for kind, many in BEACON.items():
        name, lacks = f"beacon_{kind}", f"beacon_lacks_{kind}"
        made += [
            entity(name, tag(name), {"rules.Number": {}, "stats.Value": {"field": VALUE, "stat": name}}),
            entity(None, {"stats.Modifier": {"stat": name}}, bind(AMOUNT, "stats.Modifier.add", f"stores_{kind}", copy=True)),
            entity(lacks, tag(lacks), {"build3d.Shortage": {"from": "beacon", "kind": kind}}),
            entity(None, {"stats.Modifier": {"stat": name}, "transform2d.Disabled": {}}, while_on("beacon_sited"),
                   bind("build3d.Shortage.needed", "stats.Modifier.add", lacks, high=many, out_low=many, out_high=0)),
        ]
    for kind, number, many in (*((kind, f"beacon_{kind}", many) for kind, many in BEACON.items()), ("food", "food_stored", stores.WEEK)):
        has = f"beacon_has_{kind}"
        made += [flag(has, f"{has}_on", f"{has}_off"), entity(None, watch(number, VALUE, f"{has}_on", many, once=False)),
                 entity(None, watch(number, VALUE, f"{has}_off", -1, many - 0.01, once=False)),
                 entity(None, {"stats.Modifier": {"stat": "beacon_kinds", "add": 1}, "transform2d.Disabled": {}}, while_on(has))]
    return made + [
        entity("beacon_kinds", tag("beacon_kinds"), {"rules.Number": {}, "stats.Value": {"field": VALUE, "stat": "beacon_kinds"}}),
        entity("beacon_has_all", tag("beacon_ready"), toggle("beacon_all", "beacon_not_all")), entity(None, watch("beacon_kinds", VALUE, "beacon_all", len(BEACON) + 1, once=False)),
        entity(None, watch("beacon_kinds", VALUE, "beacon_not_all", -1, len(BEACON), once=False))]


def answer(start):
    """The fire burns: seen from where the player woke up, a light answers out there, the night goes by, and at dawn a
    raft is on the beach."""
    x, z = start
    raft_z = z - 32
    far, near = isle.coast(raft_z) + 62, isle.coast(raft_z) + 1.0
    seen = ((X, x + 1.5), (Z, z - 4), (YAW, -40), ("fps3d.Look.pitch", 2))
    comes = track(None, X, "last_view", [(0, far), (1200, near)], let_go=False, again=False)
    lands = {"tween2d.Track": {**comes["tween2d.Track"], "end_action": "raft_lands"}}
    there = there_while("raft_comes")
    return [
        flag("beacon_lit", "lights_beacon"), entity(None, on("lights_beacon", "beacon", "build3d.Salvage.work", 0)),      # (it is no longer to be taken apart)
         flag("beacon_out", "raft_lands"), flag("raft_comes", "last_view"),
        *[entity(None, press("lights_beacon", then, wait)) for then, wait in (
            ("hold_still", 300), ("go_dark", 300), ("last_view", 370), ("go_light", 390), ("raft_answers", 490),
            ("night_flies", 800))],
        *[entity(None, on("last_view", "walker", field, round(value, 2))) for field, value in seen],
        entity(None, press("last_view", "rain_stops")), 
        # The dark is complete when the light answers.
        entity(None, press("lights_beacon", "night_deepens", 310)), *pace("night_deepens", 1.8, 60),
        entity(None, press("night_deepens", "night_waits", 60)), *pace("night_waits", 0, 1),
        *pace("night_flies", 8.5, 640, while_on("is_night")),
        entity("basile_raft", {
            "transform3d.Position": xyz(far, 0, raft_z), "transform3d.Rotation": {"yaw": 90}, "water3d.Floats": {"offset": -0.12},
            "model3d.Model": {"model": "radeau"}, "collision3d.Box": {"width": 2.2, "height": 0.6, "depth": 2.6},
            "collision3d.Solid": {}}, {**maelle.raft_place(yaw=180), **tag("basile_place")}, lands, there),
        entity("raft_lamp", {
            "transform3d.Position": xyz(far, 2.6, raft_z), "mesh3d.Sphere": {"radius": 0.16},
            "mesh3d.Material": {**rgb(0xFFD890), "glow": 3},
            "light3d.PointLight": {**rgb(0xFFC070), "radius": 12, "intensity": 1.6}}, comes,
            there_while("raft_comes", False, "beacon_out", True)),
        entity(None, press("raft_lands", "let_go", 30)),
    ]


# ---------------------------------------------------------------------------------------- Basile
def him():
    """Basile: made as Maelle is (maelle.py), with his own face, his own raft and his own spot."""
    made = json.dumps(maelle.prefab(when=there_while("raft_comes")))
    made = json.loads(made.replace("maelle", "basile"))
    rider = made["components"]["ride3d.Rider"]
    del rider["starts_on"]          # (his raft is not there yet)
    rider["seat"] = "basile_place"
    for part in made["parts"]:
        part["components"]["model3d.Model"]["model"] = "basile"
        part["components"]["animation3d.Animator"]["set"] = MOODS[0]

    def ear(action, *when):
        return one(None, {"collision3d.Sphere": {"radius": 0.7}, "interact3d.Usable": {
            "prompt": "do.talk_basile", "action": action, "range": 4}}, while_on(*when), y=0.25)

    made["parts"] += [
        ear("talk_basile", "basile_waits", False, "held_still", True),
        ear("chats_with_basile", "basile_home", False, "held_still", True),
        atmosphere.steps_of("basile", 0.92)]
    return made


def welcome(start):
    """He steps down, walks up to the fire, and is talked to; then he is there for good."""
    z = start[1] - 21
    spot = isle.coast(z, 6.5), z

    def clip(mood, animation, **more):
        return entity(None, {"animation3d.Clip": {"set": mood, "animation": animation, **more}})

    return [
        {"name": "basile", "prefab": "basile", "components": {
            "transform3d.Position": xyz(isle.coast(start[1] - 32) + 62, 1, start[1] - 32)}},
        entity("basile_spot", tag("basile_spot"), {"transform3d.Position": xyz(spot[0], 0, spot[1])}),
        clip("basile_waves", "appeler"), clip("basile_stands", "repos", fade=0.5),
        clip("basile_stands", "marche", priority=1, field=maelle.MOVING, min=0.25),
        entity(None, on("basile_lands", "basile_model", SET, len(maelle.MOODS + tasks.MOODS) + 1)),
        entity(None, on("basile_lands", "basile", "fps3d.WalkTo.on", 1)),
        entity(None, press("last_view", "basile_comes", 5)),
        entity(None, press("raft_lands", "basile_leaves", 60)), entity(None, press("basile_stays", "basile_leaves", 60)),
        flag("basile_waits", "raft_lands", "welcomed"), flag("basile_home", "welcomed"), flag("with_basile", "talk_basile", "welcomed"),
        entity(None, press("talked", "welcomed"), while_on("with_basile")),
        entity(None, press("chats_with_basile", "talk_basile_house"), while_on("has_house_site")),
        entity(None, press("chats_with_basile", "talk_basile_waves"), while_on("has_house_site", True)),
    ]


# -------------------------------------------------------------------------------------- the rocks
def rock():
    """A rock with a crack in it: the pick splits it, in two heaps of stones to be taken."""
    def stage(over, upto):
        return {"strike3d.Stage": {"over": over, "upto": upto}} | (
            {} if upto == 1 else {"transform2d.Hidden": {}, "transform2d.Disabled": {}})

    return {"schema_version": 1, "name": "rock", "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {}, "terrain3d.OnGround": {"offset": -0.04},
        "strike3d.Sturdy": {"material": "stone", "strength": BLOWS, "hit_action": "splits", "broken_action": "rock_split"}}, "parts": [
        one("whole", {"model3d.Model": {"model": "roc", "scale": 1.1}}, stage(0.5, 1)),
        one("split", {"model3d.Model": {"model": "roc_fendu", "scale": 1.1}}, stage(0, 0.5)),
        *[one(f"rubble_{i + 1}", {
            "model3d.Model": {"model": "tas_pierres_a", "scale": 0.75}, "collision3d.Sphere": {"radius": 0.5}, "terrain3d.OnGround": {"offset": 0, "lean": 1},
            "interact3d.Usable": {"prompt": "do.stones", "action": "got_stone", "vanish": True, "range": 3, **taken("stone", A_ROCK)}}, stage(-1, 0), x=x, z=z)
          for i, (x, z) in enumerate(((-0.4, 0.1), (0.42, -0.15)))],
        one("mass", {"collision3d.Sphere": {"radius": 0.6}, "collision3d.Solid": {}}, {"strike3d.Stage": {"over": 0, "upto": 1}}, y=0.45),
        one("rock_dust", {"particles3d.Emitter": {
            "burst": 26, "rate": 0, "lifetime": 0.9, "speed": 1.8, "speed_spread": 1, "spread": 120, "gravity": 4, "size": 0.07,
            "end_size": 0.2, "size_spread": 0.6, "shape": 4, **rgb(0xB8AEA6), **rgb(0xD0C8C0, "end_")}}, stage(-1, 0), y=0.5),
    ]}


def rocks(start):
    """Along the beach, more of them to the south, where there is room for a house, and some behind the camp. There are enough stones without a
    second round, and another rock comes in time where one was split, once nobody is there to see it."""
    x, z = start
    spots = [(x + 5, z + 7), (x + 1.5, z + 13), (x + 7.5, z + 14), (x + 3, z + 22), (x + 10, z + 23), (x - 4.5, z + 26), (x + 6, z + 29),
             (x, z + 32), (x + 3, z + 3.5), (x + 4, z - 57), (x + 2, z - 64), (x + 4, z - 70),
             (x - 15, z - 24.5), (x - 13.5, z - 17), (x - 12, z - 37), (x - 9, z - 37.5), (x - 14, z - 41.5), (x - 11, z - 45)]     # (behind the camp; the way past the wreck is left clear)
    return [entity(f"rock_{i + 1}", on_ground(at), tag(f"rock_{i + 1}"), {
        "transform3d.Rotation": {"yaw": 70 * i % 360},
        "renew.Spot": {"prefab": "rock", "after": SPLITS, "source": "walker", "away": 25, "spent": "strike3d.Sturdy.broken",
                       "barred": "build3d.Covered.over"},
        "build3d.Covered": {"margin": 0.8}, "scatter3d.Clearing": {"radius": 2.2}}) for i, at in enumerate(spots)]


def by_the_rocks(start):
    """Where the big stones lie, that a pick is made of: beside the rocks nearest the camp, on both sides of it."""
    x, z = start
    return [(x + right, z + along) for right, along in (
        (4.5, 3.9), (1.7, 4.6), (6.6, 7.4), (3.0, 13.8), (6.0, 14.6), (-12.0, -17.6), (-13.4, -25.2), (4.4, 22.8), (4.4, 29.4), (5.4, -57.6))]


# ------------------------------------------------------------------------------ the house of stone
def house():
    """Its foundations, its walls, its frame, then its roof: the ground is levelled as the work begins."""
    thick, tall, side, front = 0.36, 2.42, 2.32, 1.82
    solid = [
        wall(2, (0, tall / 2, -front), (5, tall, thick)), wall(2, (-side, tall / 2, 0), (thick, tall, 4)),
        wall(2, (side, tall / 2, 0), (thick, tall, 4)), wall(2, (-1.83, tall / 2, front), (1.35, tall, thick)),
        wall(2, (1.18, tall / 2, front), (2.65, tall, thick)), wall(4, (-1.12, 1.05, 2.32), (0.1, 2.0, 0.94)),     # (the door, wide open)
        wall(1, (0, 0.0, 0), (5, 0.16, 4)),
        # The hearth, the bed and the table.
        wall(2, (-1.8, 0.55, 0), (0.7, 1.1, 1.4)), wall(4, (1.5, 0.3, -0.52), (1.1, 0.5, 2.1)),
        wall(4, (1.4, 0.45, 1.22), (1.4, 0.8, 0.7))]
    # A small fire in the hearth, in the evening.
    height, flames = ambiance.blaze(0.22, 0.45)["flames"]
    lit = there_while("evening", False, "has_house")
    made = site("house", GROUND, 3.2, 6, STAGES, [
        *stakes(GROUND[0] / 2 - 0.3, GROUND[1] / 2 - 0.3),
        piece("earthworks", 1, None, **{"terrain3d.Shape": {
            "mode": 3, "height": 0, "from_self": True, "square": True, "order": 10, "length_x": 9.6, "length_z": 9, "flat": 0.7}}),
        *[modelled(f"house_{letter}", f"maison_pierre_{letter}", stage, last, (0, 0.02, 0))
          for letter, stage, last in (("a", 1, 1), ("b", 2, 2), ("c", 3, 3), ("d", 4, None))],
        *solid,
        # Indoors: what is heard there is not the same (as in the cabin).
        one("house_air", tag("house_air"), {"collision3d.Box": {"width": 4.2, "height": 2.6, "depth": 3.2}, "collision3d.Sensor": {}},
            while_on("has_house"), y=1.4),
        *[modelled(f"house_{what}", model, 4, None, at, turned) for what, model, at, turned in (
            ("bed", "lit_palmes", (1.5, 0.08, -0.52), None), ("table", "table_a", (1.4, 0.08, 1.22), {"yaw": 180}), ("logs", "buches_b", (-1.8, 0.12, 0), None))],
        one("house_daylight", {"light3d.PointLight": {"radius": 4.5},
                               **{field.replace("__", "."): value for field, value in DAYLIGHT.items()}}, in_stage(4), y=1.7),
        one("house_flames", {"particles3d.Emitter": flames}, lit, x=-1.8, y=round(0.25 + height, 2)),
        # Nothing tall before its door.
        one(None, {"scatter3d.Clearing": {"radius": 4.5}}, z=5),
        one("house_lamp", {"light3d.PointLight": {**rgb(0xFFB060), "radius": 8, "intensity": 1.3, "flicker": 0.12}}, lit,
            x=0.18, y=1.9, z=2.5),
        one("house_hearth", {"light3d.PointLight": {**rgb(0xFF8A40), "radius": 5, "intensity": 1.2, "flicker": 0.3}}, lit,
            x=-1.4, y=0.8),
        atmosphere.house_hearth(),
        one("house_smoke", {"particles3d.Emitter": {
            "rate": 6, "lifetime": 5, "lifetime_spread": 1, "speed": 0.8, "spread": 10, "size": 0.2, "end_size": 1.0, "wind": 0.6,
            "shape": 4, "appear": 0.2, "vanish": 0.5, "opacity": 0.35, "opacity_end": 0.0,
            **rgb(0xC8C2C0), **rgb(0xE0DCDA, "end_")}}, there_while("has_house"), x=-2.21, y=4.6),
        # Where the last talk is seen from, a soft light on the faces: the house is turned as the player likes, and the
        # low sun may well be behind it.
        one("house_faces", {"light3d.PointLight": {**rgb(0xFFD2A6), "radius": 12, "intensity": 1.4}, "terrain3d.OnGround": {"offset": 2.1}},
            there_while("they_gather"), x=-0.2, z=6.6),
        # Where each one stands for that talk.
        *[one(name, tag(name), {"terrain3d.OnGround": {"offset": 0.92}}, x=x, z=z) for name, x, z in (
            ("house_me", -0.2, 7.4), ("house_maelle", -1.9, 3.8), ("house_basile", 1.3, 3.7))],
        *stores.depot("house"),
    ], "house_built", knock="knocks_house", of="stone")
    return made


def building():
    return [
        *HOURS, *stores.keeping("house", while_on("has_house")), flag("has_house_site", "house_placed", "house_down"),
        # Stone first, then wood.
        flag("in_stone", "house_placed", "house_half"), entity(None, press("knocks_house", "knocks_stone"), while_on("in_stone")),
        entity(None, press("knocks_house", "knock"), while_on("in_stone", True)), flag("has_house", "house_built"),
        entity(None, on("house_built", "house", "build3d.Salvage.work", 0)),
        entity(None, watch("house", "build3d.Site.stage", "first_wall", 1)),
        entity(None, watch("house", "build3d.Site.stage", "house_half", 2)),
        # Basile comes to see, on the side of the sea.
        *[entity(None, on("house_placed", "basile_spot", field, 0, **{"from": "planner", "from_field": f"build3d.Builder.{axis}"}))
          for axis, field in (("x", X), ("z", Z))],
        entity(None, press("house_placed", "he_comes_to_see", 1)), entity(None, add("he_comes_to_see", "basile_spot", X, 5.4)),
    ]


# ---------------------------------------------------------------------------------- the age changes
def gathering():
    """The house stands: in the evening all three are before its door."""
    made = [entity(None, press("house_built", then, wait)) for then, wait in (
        ("hold_still", 170), ("go_dark", 170), ("house_gathers", 235), ("go_light", 290), ("house_talks", 360))]
    for who, place in (("walker", "house_me"), ("maelle", "house_maelle"), ("basile", "house_basile")):
        made += [entity(None, on("house_gathers", who, field, 0, **{"from": place, "from_field": field})) for field in (X, Y, Z)]
    for who in ("maelle", "basile"):
        made += [entity(None, on("house_gathers", f"{who}_spot", field, 0, **{"from": f"house_{who}", "from_field": field}))
                 for field in (X, Z)]
    return made + [
        entity(None, on("house_gathers", "maelle_model", SET, maelle.MOODS.index("stands"))),
        entity(None, on("house_gathers", "walker", YAW, 0, **{"from": "house", "from_field": "transform3d.Rotation.yaw"})),
        entity(None, on("house_gathers", "walker", "fps3d.Look.pitch", 1)), entity(None, press("house_gathers", "rain_stops")),
        # What is in the hand is put away.
        *[entity(None, goes(action, [*hands.HOLDS, "line_out", "plan"], "empty")) for action in ("house_gathers", "days_fly")],
        flag("they_gather", "house_gathers", "whole_camp"),
        # That evening, or the next one when the day is further already.
        flag("late", "grows_late", "morning_comes"),
        entity(None, watch("turn", VALUE, "grows_late", EVENING, 1000, once=False)),
        *[made for name, hour, when in (("to_evening", EVENING, while_on("late", True)), ("to_next_evening", EVENING + 24, while_on("late")))
          for made in (
              entity(name, tag(name), {"rules.Number": {}}, bind(VALUE, VALUE, "turn", high=100, out_low=hour, out_high=hour - 100)),
              *[entity(None, on("house_gathers", who, field, 0, add=True, **{"from": name, "from_field": VALUE}), when)
                for who, field in (("day", "blend.Blend.now"), ("turn", VALUE))])],
        *pace("house_talks", 0, 1),
        entity(None, press("talked", "age_ends"), while_on("they_gather")),
    ]


def lapse(start):
    """The days go by before the house, then over the whole camp, seen from the beach; and the title that is given."""
    x, z = start
    view = ((X, isle.coast(z - 27) - 1), (Y, 3.0), (Z, z - 27), (YAW, 162), ("fps3d.Look.pitch", -14))
    return [
        *[entity(None, press("age_ends", then, wait)) for then, wait in (
            ("hold_still", 0), ("hold_still", 4), ("days_fly", 20), ("go_dark", 380), ("whole_camp", 445), ("go_light", 455),
            ("title_end", 900), ("days_slow", 1080))],
        flag("time_flies", "days_fly"), *pace("days_fly", 24, 420), *pace("days_slow", 24, 9000),
        *[entity(None, on("whole_camp", "walker", field, round(value, 2))) for field, value in view],
        entity(None, on("whole_camp", "eye", "fps3d.Eye.height", 9)),
    ]


def prefabs():
    return [beacon(), him(), rock(), house()]


def everything(start):
    return [*told(), *answer(start), *welcome(start), *rocks(start), *building(), *gathering(), *lapse(start)]
