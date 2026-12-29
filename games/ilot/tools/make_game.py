#!/usr/bin/env python3
"""Writes games/ilot, the first age: its island, its scene, its prefabs, its texts, its input and its manifest.

    python3 games/ilot/tools/make_game.py             # needs numpy (WSL)
    python3 games/ilot/tools/make_game.py --sounds    # its sounds and its letters too

The island is in land.py: the bay of games/ile3d at the end of a much larger one (its make_island.py and ambiance.py are
read here, so what grows there grows here); what the hands do is in hands.py, the steps of the age in story.py, what the screen says in hud.py.
"""

import shutil
import sys
from pathlib import Path

GAME = Path(__file__).resolve().parent.parent
ISLAND = GAME.parent / "ile3d"
sys.path[:0] = [str(ISLAND / "tools"), str(GAME.parent.parent / "tools")]

import ambiance  # noqa: E402
import atmosphere  # noqa: E402
import days  # noqa: E402
import beginning  # noqa: E402
import book  # noqa: E402
import ending  # noqa: E402
import flush  # noqa: E402
import gestures  # noqa: E402
import hands  # noqa: E402
import hud  # noqa: E402
import land  # noqa: E402
import maelle  # noqa: E402
import make_island as isle  # noqa: E402
import needs as hunger  # noqa: E402
import story  # noqa: E402
import tasks  # noqa: E402
import water  # noqa: E402
from gamekit import fonts, sounds  # noqa: E402
from kit import bind, entity, laid_out, one_line_each, press, tag, there_while, while_on  # noqa: E402

HEADER = "// Written by tools/make_game.py: change it there.\n"
START_Z = 34.0
YAW = -9  # north, a little east, as the concept looks

MODULES = [
    "transform2d", "transform3d", "tag", "mesh3d", "camera3d", "light3d", "postfx", "collision3d", "rigid3d", "ride3d", "fps3d",
    "interact3d", "bind", "toggle", "terrain3d", "water3d", "boat3d", "model3d", "scatter3d", "wind3d", "particles3d", "flex3d", "blend",
    "tween2d", "sound", "sound3d", "cord3d", "gesture", "rules", "launch3d", "reaction", "lottery", "tug", "phase",
    "strike3d", "reserve", "build3d", "debug_draw", "sprite2d", "text2d", "ui", "dialogue",
    "animation3d", "saved_game", "renew", "production", "stats", "camera2d", "grid2d", "nav2d", "clock", "jobs", "checkpoint", "lifetime",
]

# Names that only a play begun before still uses: its rules are in its save. Emptied when save_edition is raised.
OLDER = {"action": ["fish_arrives", "fish_on_its_way", *(f"fish_dries_{i}" for i in (1, 2, 3))], "tag": ["fish_comes"]}
BINDINGS = {
    "move_x": {"key:d": 1, "key:a": -1, "key:q": -1, "pad:left_x": 1},
    "move_y": {"key:s": 1, "key:w": -1, "key:z": -1, "pad:left_y": 1},
    "look_x": {"mouse:dx": 1}, "look_y": {"mouse:dy": 1}, "turn_x": {"pad:right_x": 1}, "turn_y": {"pad:right_y": 1},
    "run": {"key:left_shift": 1, "pad:left_stick": 1}, "jump": {"key:space": 1, "pad:south": 1},
    "use": {"key:e": 1, "pad:west": 1}, "act": {"mouse:left": 1, "pad:right_trigger": 1},
    "cancel": {"mouse:right": 1, "key:f": 1, "pad:east": 1}, "drop_item": {"key:r": 1, "pad:dpad_down": 1},
    "take_axe": {"key:1": 1}, "take_pick": {"key:2": 1}, "take_mallet": {"key:3": 1}, "take_rod": {"key:4": 1},
    "take_saw": {"key:5": 1},
    "next_tool": {"key:tab": 1, "pad:north": 1, "mouse:wheel_down": 1}, "previous_tool": {"mouse:wheel_up": 1},
    "turn_plan": {"key:t": 1, "mouse:wheel": 6, "pad:left_shoulder": 1},
    "turn_back": {"mouse:wheel": -6, "pad:right_shoulder": 1},
    "pause": {"key:escape": 1, "pad:start": 1},
}

def written(path, data):
    full = GAME / path
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_text(HEADER + laid_out(data) + "\n", encoding="utf-8", newline="\n")


# ------------------------------------------------------------------------------------- the world
def sky():
    """The light of the island (ambiance.sky), as it is; the hours go by from the first one (days.hours)."""
    return atmosphere.keys_named(ambiance.sky(now=days.WAKES_AT, tween2d__Settle={
        "field": days.NOW, "toward": days.FAR, "rate": days.FIRST_DAY}))


def sea():
    """The swell comes in from the south, to the beach."""
    return [{"name": "sea", "components": {**tag("sea"), "transform3d.Position": {}, "water3d.Water": {
        "swell": 0.35, "length": 16, "yaw": 15, "clarity": 8, "foam": 0.45}}}]


def camp(start):
    """What is there and stays: the wreck, the shelter, the trees that frame the view, the boulders. What can be
    gathered is the story's."""
    taken = {"shelter", "fire", "log", "coconut", "coconut_far", "rope", "palm_near"}
    x, z = start
    trunk = {"collision3d.Capsule": {"radius": 0.3, "height": 7}, "collision3d.Solid": {}}
    # Nobody walked here before the player.
    made = [one for one in isle.camp(start) if one.get("name") not in taken and not one.get("name", "").startswith("step_")] + [
        isle.stand("palm_near", "palmier_a", (x - 8.6, z - 14), yaw=-75, scale=1.1, offset=-0.1, **trunk)]
    for one in made:
        if one.get("name") in ("palm_near", "palm_behind"):
            one["components"].update(answers("too_big"))
        elif one.get("name", "").startswith("boulder_"):
            one["components"].update(too_heavy())
    return made


def answers(action):
    """What the hatchet cannot do anything to, and that says so when it is struck."""
    return {"strike3d.Sturdy": {"material": "frame", "strength": 0, "hit_action": action}}


def too_heavy():
    """A rock that looks like the stones one picks up, and is not one: it says so to the hand and to the hatchet."""
    return {**answers("too_heavy"), "interact3d.Usable": {"prompt": "do.lift", "action": "too_heavy", "range": 2.6}}


def nature():
    """The island's nature, less the driftwood: here it is there to be gathered. Its rocks are too
    big for a hand, and its trees answer the hatchet."""
    made, skip = [], False
    for one in land.nature():
        if "name" in one:
            skip = one["name"] == "flotsam"
        parts = one["components"]
        if one.get("name") == "shore_rocks":
            parts["scatter3d.Scatter"].update(scale_low=0.85, scale_high=1.2)
            parts.update(too_heavy())
        elif one.get("name") == "hill_rocks":
            parts.update(too_heavy())
        elif one.get("name") in ("palms", "hill_palms", "forest", *land.THICKETS):
            parts.update(answers("too_big"))
        elif one.get("name") == "young_palms":
            parts.update(answers("too_thin"))
        # Those one sees are all to be taken: beginning.shore puts them.
        shell = parts.get("scatter3d.Choice", {}).get("model", "").startswith("coquillage")
        if not skip and not shell:
            made.append(one)
    return made


def heard(start, storms=False):
    """The sea, the leaves, the birds and the insects; the storm changes them (atmosphere.py)."""
    shore = (isle.coast(start[1] - 18), start[1] - 18)
    jungle = (start[0] - 60, start[1] - 18)
    follows, keys = ambiance.by_the_hour("birds", lambda night: {
        "sound__Loop": {"sound": "birds", "volume": 0.7 * (1 - night)}})
    around = [
        *ambiance.heard(isle.hearth(start), (shore[0] + 12, shore[1]), jungle),
        ambiance.spot("heard_birds", jungle, 0.5, sound__Loop={"sound": "birds", "volume": 0.7, "fade": 1.5},
                      sound3d__Source={"full": 2, "reach": 70, "falloff": 1, "half_x": 40, "half_y": 8, "half_z": 120, "width": 0.8},
                      **follows), *keys,
        entity("sea_far", {"sound.Loop": {"sound": "sea_far", "fade": 3}}),
    ]
    around = [one for one in around if one["name"] != "heard_fire"]     # that of the player is heard where they lay it (story.hearth)
    return atmosphere.weathered(around) if storms else around


def hands_heard():
    """What the hands do, and what comes of it: (action, sound, how many variants of it, how loud)."""
    heard_once = [
        *[(f"got_{kind}", f"take_{sound}_1", 3, 1) for kind, sound in (("wood", "wood"), ("stone", "stone"), ("big_stone", "stone"), ("rope", "leaf"))],
        ("got_coconut", "take_fruit_1", 3, 1),
        ("drinks", "drink_1", 2, 1), ("gourd_made", "knap_1", 2, 0.7), ("hung_one", "take_leaf_1", 3, 1), ("unhooks", "take_leaf_1", 3, 1),
        ("fire_sinks", "quench", 1, 0.5), ("fire_dies", "quench", 1, 1), ("board_off", "take_wood_1", 3, 1), ("planks_off", "take_wood_1", 3, 1),
        ("splits", "pickaxe_1", 4, 0.9), ("rock_split", "stone_breaks_1", 2, 1), ("house_built", "stone_stands", 1, 0.8),
        ("chop", "axe_1", 4, 1), ("knock", "hammer_1", 4, 1), ("knocks_stone", "put_stone_1", 3, 1), ("glanced", "knock_1", 2, 0.6), ("taps", "knock_1", 2, 0.6),
        ("mallet_in_hand", "take_wood_1", 3, 0.35), ("stored", "basket_1", 3, 0.8),
        ("axe_made", "knap_1", 2, 1), ("rod_made", "take_leaf_1", 3, 1), ("mallet_made", "hammer_1", 4, 0.8), ("got_book", "page_1", 3, 1), ("swung", "whoosh", 1, 0.3),
        ("cast", "cast_1", 3, 1), ("splash", "plop_1", 3, 1), ("bite", "bite_1", 3, 1), ("caught", "catch_1", 3, 1),
        ("snapped", "line_snap", 1, 1), ("rub", "grind_1", 3, 0.7),
        ("lights", "ignite", 1, 1), ("fire_laid", "put_wood_1", 3, 1), ("spit_built", "put_wood_1", 3, 1), ("fed", "put_wood_1", 3, 1), ("fire_saved", "ignite", 1, 0.8),
        ("grills", "sizzle", 1, 0.25), ("fish_ready", "sizzle", 1, 0.4), ("fish_ready", "step_done", 1, 0.25),
        ("too_big", "knock_1", 2, 1), ("too_heavy", "put_stone_1", 3, 0.7), ("too_thin", "take_leaf_1", 3, 1), ("eats", "eat_1", 3, 1), ("to_place", "page_1", 3, 1), ("lacking", "deny", 1, 0.6),
        ("refused", "deny", 1, 0.6), ("stage_done", "step_done", 1, 0.2), ("title_end", "success", 1, 0.3),
        *[(f"done_{name}", "step_done", 1, 0.25) for name in story.NAMES],
    ]
    made = [entity(None, {"sound.Sound": {
        "sound": sound, "action": action, "volume": volume, **({"variants": many} if many > 1 else {}),
        **({"pitch": 0.6} if action == "too_big" else {}), **({"pitch_spread": 0.05} if not sound.startswith(("step_done", "success", "deny")) else {})}})
        for action, sound, many, volume in heard_once]
    # The reel turns and the line complains, as the fish pulls.
    made += [entity(f"heard_{sound}", {"sound.Loop": {"sound": sound, "volume": 0, "fade": 0.1}},
                    bind(field, "sound.Loop.volume", "catcher", out_high=1), while_on("fight"))
             for sound, field in (("reel", "tug.Tug.tension"), ("strain", "tug.Tug.strain"))]
    return made


def world(start):
    """The island as it stands, whoever is on it: also behind the title."""
    return [
        *sky(),
        land.ground(),
        *isle.LAYERS, *nature(), *camp(start),
        entity("wind", tag("wind"), {"wind3d.Wind": {"yaw": 80, "speed": 0.6, "gust": 1.4, "gust_period": 8}}),
        entity("limit", {"particles3d.Budget": {"max": 2700}}), *sea(),
    ]


def beach():
    return isle.coast(START_Z, 13), START_Z


def written_scene(name, entities):
    text = f'{HEADER}{{\n  "schema_version": 1,\n  "name": "{name}",\n  "entities": [\n    {one_line_each(entities)}\n  ]\n}}\n'
    (GAME / "scenes").mkdir(exist_ok=True)
    (GAME / "scenes" / f"{name}.json").write_text(text, encoding="utf-8", newline="\n")
    return entities


# What lies there and takes its ground though nothing stops a body there: the hand cannot build over it. Width and depth.
TAKES_GROUND = {"crate_camp": (1.0, 1.0), "notebook_crate": (1.0, 1.0), "barrel": (0.9, 0.9), "planks": (2.3, 1.3)}


def taking_ground(entities):
    """The same entities, with the ground each of them takes."""
    missing = set(TAKES_GROUND) - {one.get("name") for one in entities}
    assert not missing, f"nothing named {sorted(missing)} is in the scene"
    for one in entities:
        if one.get("name") in TAKES_GROUND:
            width, depth = TAKES_GROUND[one["name"]]
            one.setdefault("components", {})["build3d.Footprint"] = {"width": width, "depth": depth}
    return entities


def title():
    """The bay early in the morning, before anyone wakes, seen by an eye that hardly moves."""
    x, z = beach()
    made = world((x, z))
    made[0]["components"]["blend.Blend"]["now"] = 7.6
    del made[0]["components"]["tween2d.Settle"]
    return written_scene("title", [*made, *heard((x, z)), entity("eye", {
        "transform3d.Position": {"x": x - 1, "y": 3.4, "z": z + 2}, "transform3d.Rotation": {"yaw": -2, "pitch": 7},
        "camera3d.Camera": {"fov": 58, "near_clip": 0.05, "far_clip": 3000},
        "tween2d.Track": {"field": "transform3d.Position.x", "keys": 3, "t0": 0, "v0": x - 1, "t1": 1500, "v1": x + 1.2,
                          "t2": 3000, "v2": x - 1, "loop": True}}), *hud.title("age_0")])


def scene():
    start = beach()
    island = [one for one in world(start) if one.get("name") != "wreck"]  # that of the story comes apart
    told, several = story.everything(start)
    made = taking_ground([
        *island, *ambiance.fireflies((start[0] - 16, start[1] - 18)), *heard(start, True), *hands_heard(),
        *atmosphere.everything(start, story.places(start)["wreck"], (water.SPRING, water.FALL), (start[0] - 60, start[1] - 18), days.NIGHT,
                               (isle.coast(start[1] - 32) + 62, start[1] - 32), book.PLANS),
        *hands.everything(start, YAW), *told,
        entity(None, {"tween2d.Track": {"onto": "hands", "field": "phase.Phase.current", "keys": 2, "t0": 0, "v0": 0,
                                        "t1": 150, "v1": 0, "let_go": True, "end_action": "wakes"}}),
        entity("gets_up", press("wakes", "let_go")),
        *[{"name": name, "prefab": name} for name, *_ in hands.SPECIES],
        *hud.everything(), *gestures.gestures(),
    ])
    # (what the hands do lowers the tool that is held: gestures.lowered)
    for one in made:
        if one.get("name") in {tool for tool, _ in gestures.TOOLS}:
            one["components"].update(tag(one["name"]))
    # What the rest of the game hears of what may stand several times (copies.py).
    rest = [one for one in story.prefabs() if not one["name"].startswith(tuple(f"{family.name}_" for family in several))]
    for one in several:
        made += one.relays([*made, *rest])
    return written_scene("age_0", [*made, *hud.one_at_a_time(made)])


# ---------------------------------------------------------------------------------- the manifest
def every(data, component, *fields):
    """Every value these fields have in the game, in the order they come."""
    found = []

    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key == component and isinstance(value, dict):
                    found.extend(value[field] for field in fields if isinstance(value.get(field), str))
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(data)
    return list(dict.fromkeys(found))


FIRES = ("feu_de_camp", "grand_feu")


def models(data):
    """The files of the models the game names, those of the island's nature copied next to its own (a game only
    reads its own folder)."""
    names = every(data, "model3d.Model", "model") + every(data, "scatter3d.Choice", "model") + every(
        data, "particles3d.Emitter", "model") + every(data, "animation3d.Clip", "hold") + every(data, "model3d.Held", "model")
    copies = GAME / "models" / "nature"
    shutil.rmtree(copies, ignore_errors=True)
    copies.mkdir()
    files = []
    for name in sorted(set(names)):
        if name in FIRES:  # their still flames would show through those that burn
            for path in sorted((GAME / "models").glob(f"{name}.glb")) + sorted((GAME / "models").glob(f"{name}.lod*.glb")):
                shutil.copyfile(path, copies / path.name)
                ambiance.burning(copies / path.name, ("flammes",))
                files.append(f"models/nature/{path.name}")
            continue
        mine = sorted((GAME / "models").glob(f"{name}.glb")) + sorted((GAME / "models").glob(f"{name}.lod*.glb"))
        for path in mine:
            files.append(f"models/{path.name}")
        if not mine:
            theirs = [path for game in (ISLAND, hands.GESTURES) for end in (".glb", ".lod*.glb")
                      for path in sorted((game / "models").glob(name + end))]
            if not theirs:
                sys.exit(f"no model {name}")
            for path in theirs:
                shutil.copyfile(path, copies / path.name)
                files.append(f"models/nature/{path.name}")
    return files


ACTION_FIELDS = {
    "rules.Press": ("start", "action"), "rules.OnAction": ("action",), "rules.Watch": ("action",),
    "toggle.Toggle": ("action", "turn_on", "off"), "interact3d.Usable": ("action", "refused_action"), "build3d.Salvage": ("action",),
    "reserve.Load": ("refused_action",), "reserve.Wear": ("action", "broken_action"),
    "reserve.Purchase": ("action", "done_action", "refused_action"), "tween2d.Track": ("start", "end_action"),
    "phase.Transition": ("action",), "particles3d.Emitter": ("action",), "sound.Sound": ("action",),
    "transform2d.Hitstop": ("action",), "camera3d.Shake": ("action",), "interact3d.Aim": ("use",),
    "strike3d.Swing": ("action", "swing_action", "hit_action", "glance_action", "miss_action"),
    "strike3d.Sturdy": ("hit_action", "falling_action", "broken_action"),
    "gesture.Charge": ("action", "released"), "lottery.Draw": ("start", "take", "drawn_action"),
    "launch3d.Thrown": ("action", "back", "surface_action", "landed_action", "held_action"),
    "reaction.Cue": ("start", "stop", "press", "cue_action", "feint_action", "hit_action", "early_action"),
    "tug.Tug": ("start", "stop", "pull", "won_action", "broken_action", "slipped_action", "surge_action"),
    "build3d.Builder": ("place", "turn_left", "turn_right", "next", "previous", "placed_action", "refused_action"),
    "build3d.Bringer": ("action", "brought_action", "empty_action"),
    "saved_game.Save": ("action", "saved", "failed", "taken_up"),
    "saved_game.Load": ("action", "found", "unreadable", "older", "newer"),
    "ride3d.Rider": ("board", "leave", "seated_action", "left_action", "refused_action"),
    "boat3d.Hull": ("aground_action", "bump_action"), "boat3d.Oars": ("action", "stroke_action", "beat_action"),
    "boat3d.Within": ("limit_action",), "fps3d.WalkTo": ("arrived_action",), "collision3d.Sensor": ("action",),
    "animation3d.Clip": ("action",), "build3d.Site": ("supplied_action", "lacking_action", "stage_action", "built_action"),
    "checkpoint.Return": ("action", "done_action"), "reserve.Stash": ("put", "take", "put_action", "take_action"),
}


def sounds_of(data):
    """The sounds the game names, each with its variants after it."""
    names = []

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get("sound"), str):
                stem, _, first = node["sound"].rpartition("_")
                many = node.get("variants", 1)
                names.extend([node["sound"]] if many == 1 else [f"{stem}_{int(first) + i}" for i in range(many)])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(data)
    return list(dict.fromkeys(names))


RECORDED = False


def stats(data):
    return list(dict.fromkeys(every(data, "stats.Modifier", "stat") + every(data, "stats.Value", "stat")))


def manifest(entities, prefabs):
    data = [entities, prefabs]
    actions = list(dict.fromkeys(a for component, fields in ACTION_FIELDS.items()
                                 for a in every(data, component, *fields)))
    # The plays recorded before the common stores and the sites are of another game: they are made again once Martin likes this one.
    scenarios = sorted(f"scenarios/{path.name}" for path in (GAME / "scenarios").glob("*.json")) if RECORDED else []
    resources = list(dict.fromkeys(every(data, "reserve.Reserve", "kind") + every(data, "build3d.Supply", "kind")))
    written("game.json", hud.finish({
        "schema_version": 1, "name": "ilot", "title": "Îlot",
        # To be raised when the story changes too much for a play already begun: it is then refused, and said.
        "save_edition": 14,
        "description": "The first age of an island: a castaway wakes up on a beach, finds a notebook of things to make, a hatchet first, lights a fire, "
                       "eats shellfish, finds a spring, fishes, sleeps under palm leaves, builds a cabin where they choose, keeps the fire through the night, mends the boat of "
                       "the wreck, rows to the raft of the first survivor and brings her home, takes the wreck apart to "
                       "build her a cabin, a rain collector and a drying rack, puts by a week of stores, lights a beacon that another raft answers, welcomes who was on it, and builds a house of stone. In first person, made of the "
                       "engine's gestures and of the island of ile3d.",
        "modules": MODULES,
        "simulation": {"tick_rate": 60, "seed": 7},
        "window": {"width": 1280, "height": 720, "adapt": True},
        "input": "input.json",
        "grids": [f"grids/{name}.json" for name in land.GRIDS],
        "models": models(data),
        "atlases": ["art/font.json"],
        "lists": {
            "action": [*[a for a in actions if a not in BINDINGS], *[a for a in OLDER["action"] if a not in actions]],
            "tag": [*every(data, "tag.Tag", "tag"), *OLDER["tag"]], "sound": sounds_of(data),
            "lottery": ["sea"], "phase": hands.PHASES,
            "material": ["wood", "frame", "trunk", "stone", "works", "built_wood", "built_stone", "sawn_log"], "stat": stats(data), "resource": resources,
            "animation_set": [*maelle.MOODS, *tasks.MOODS, *ending.MOODS, atmosphere.FLIGHT], "grid": [*land.GRIDS, tasks.BOARD], "trade": tasks.TRADES,
            "model_part": ["allume", "eteint", "rames_rangees", "eau", "poissons"],
            "recipe": ["drying", *(f"by_her_{trade}" for trade in tasks.WORK)]},
        "prefabs": [f"prefabs/{one['name']}.json" for one in prefabs],
        "scenes": ["scenes/title.json", "scenes/age_0.json"], "scenarios": scenarios, "start_scene": "title",
    }, [*entities, *[{"components": one["components"]} for one in prefabs]]))


def main():
    for folder in ("grids", "sounds", "art", "scenarios"):
        (GAME / folder).mkdir(exist_ok=True)
    isle.GAME = GAME
    land.make()
    if "--sounds" in sys.argv:  # those of the menus: make_sounds.py makes the island's
        sounds.Bank(str(GAME / "sounds"), seed=4, key="D", scale="major", timbre="soft").interface()
        fonts.save_font(str(GAME / "art"), "font", "Ubuntu[wdth,wght].ttf", 48)
    entities = [*title(), *scene()]
    flush.check(entities)
    prefabs = [*story.prefabs(), *hands.species(), *[one for one in hands.dropped() if one["name"] != "dropped_coconut"],
               *hunger.nut(), hunger.sack_prefab(), *book.prefabs(list(hud.STORES.values()))]
    for one in prefabs:
        written(f"prefabs/{one['name']}.json", one)
    manifest(entities, prefabs)
    written("input.json", {"schema_version": 1, "bindings": hud.bindings(BINDINGS)})
    for locale, entries in hud.texts().items():
        written(f"text/{locale}.json", {"schema_version": 1, "locale": locale, "entries": entries})
    print(f"{len(entities)} entities, {len(prefabs)} prefabs")


if __name__ == "__main__":
    main()
