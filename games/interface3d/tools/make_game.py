#!/usr/bin/env python3
"""Writes games/interface3d: a morning and a night on a beach, to look at everything tools/gamekit/hud.py shows
over a view in the first person, on a bright picture and on a dark one, on a computer and on a phone.

    python3 games/interface3d/tools/make_game.py         # the font needs Ubuntu's (WSL); --no-font keeps the old one

The words are in words.py, what the player does and what comes of it here. World units are metres, x to the east
(the sea), z to the south."""

import json
import math
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.join(HERE, "..")
sys.path[:0] = [os.path.join(GAME, "..", "..", "tools"), HERE]

from gamekit import Kit, Play, Theme, active, fonts, icons, shown, sounds  # noqa: E402
from gamekit.hud import AMOUNT, NUMBER, Hud  # noqa: E402

import words  # noqa: E402

FONT = "/usr/share/fonts/truetype/ubuntu/Ubuntu[wdth,wght].ttf"
SIZE, STEP = 192.0, 3.0
START = (-9.0, 12.0)
PORTRAITS = os.path.join(GAME, "..", "ilot", "models", "portraits")
FACES = {name: os.path.join(PORTRAITS, f"maelle_{face}.png") for name, face in (
    ("maelle", "neutre"), ("glad", "contente"), ("worried", "inquiete"))}
THINGS = {"wood": "wood", "stone": "stone", "coconut": "coconut"}

kit = Kit(GAME, Theme(
    font="font", text=(244, 239, 230), title_colour=(255, 236, 205), accent=(255, 207, 122), style="mark", align="left",
    title_size=84, heading_size=58, text_size=30, title_spacing=6, title_at=(0.189, 0.27), menu_at=(0.2, 0.62),
    button=(320, 52), button_gap=8, shade=(10, 14, 22, 150), panel=(24, 32, 42, 190), panel_edge=(255, 255, 255, 40),
    fade=30, fade_colour=(6, 9, 14)), options=(
        "display_mode", "display_size", "vsync", "interface_size", "mouse_speed", "volume_master", "volume_music",
        "volume_effects", "language"))


# --------------------------------------------------------------------------------------- the beach
def coast(z):
    """The x of the water's edge."""
    return 5 * math.sin(z / 23) + 2.2 * math.sin(z / 9 + 1) - 1


def height(x, z):
    """A long beach, then a slope that climbs to the forest."""
    inland = coast(z) - x
    if inland < 0:
        return max(0.11 * inland, -9.0)
    dune = 0.35 * math.sin(x / 5 + z / 11) + 0.3 * math.sin(z / 6.5)
    hill = max(inland - 24, 0) * 0.62
    return 0.085 * inland + min(inland / 14, 1) * dune + min(hill, 26 + 5 * math.sin(z / 17))


def grid():
    n = int(SIZE / STEP) + 1
    rows = [[round(height(i * STEP - SIZE / 2, j * STEP - SIZE / 2), 2) for i in range(n)] for j in range(n)]
    lines = ",\n".join("    " + json.dumps(row) for row in rows)
    os.makedirs(os.path.join(GAME, "grids"), exist_ok=True)
    with open(os.path.join(GAME, "grids", "heights.json"), "w", encoding="utf-8", newline="\n") as out:
        out.write(f'{{\n  "schema_version": 1,\n  "name": "heights",\n  "rows": [\n{lines}\n  ]\n}}\n')


def rgb(colour, prefix="", after=""):
    return {f"{prefix}red{after}": colour >> 16, f"{prefix}green{after}": colour >> 8 & 255,
            f"{prefix}blue{after}": colour & 255}


def layer(order, one, two, **more):
    return kit.thing(f"layer_{order}", {"terrain3d.Layer": {
        "order": order, **rgb(one), **rgb(two, after="2"), "share": 0.4, "patch": 9, "vary": 0.03, **more}})


SKIES = {
    # Before anyone wakes: the sun comes out of the sea.
    "title": ({"light3d.Sky": {**rgb(0x3E6AA8, "top_"), **rgb(0xFFC58A, "horizon_"), "below": True,
                               **rgb(0x6E86A0, "bottom_")},
               "light3d.Sun": {"yaw": 118, "elevation": 17, **rgb(0xFFC88E), "intensity": 1.45,
                               **rgb(0xA0949E, "ambient_"), **rgb(0x8A6E58, "ground_")},
               "light3d.Fog": {**rgb(0xF2C49C), "start": 45, "end": 330, "sky": True}}, 0x3C8E9E),
    # A clear morning, the hard one for pale words.
    "beach": ({"light3d.Sky": {**rgb(0x4E90D8, "top_"), **rgb(0xDDEBF2, "horizon_"), "below": True,
                               **rgb(0x7FA8C4, "bottom_")},
               "light3d.Sun": {"yaw": 118, "elevation": 42, **rgb(0xFFF2DC), "intensity": 1.15,
                               **rgb(0x9AA6BE, "ambient_"), **rgb(0x8C8068, "ground_")},
               "light3d.Fog": {**rgb(0xDCE8EE), "start": 60, "end": 420, "sky": True}}, 0x3FA3AE),
    "night": ({"light3d.Sky": {**rgb(0x0A1230, "top_"), **rgb(0x26365C, "horizon_"), "below": True,
                               **rgb(0x141E38, "bottom_")},
               "light3d.Sun": {"yaw": 140, "elevation": 48, **rgb(0x8FA8E0), "intensity": 0.34,
                               **rgb(0x2A3658, "ambient_"), **rgb(0x1C2030, "ground_")},
               "light3d.Fog": {**rgb(0x1E2C4E), "start": 40, "end": 320, "sky": True}}, 0x16304A),
}


def stand(name, model, x, z, yaw=0.0, scale=1.0, offset=0.0, lean=0.0, **more):
    return kit.thing(name, {
        "transform3d.Position": {"x": round(x, 2), "z": round(z, 2)}, "transform3d.Rotation": {"yaw": yaw},
        "terrain3d.OnGround": {"offset": offset, "lean": lean}, "model3d.Model": {"model": model, "scale": scale},
        **more})


def sow(tag, choices, **fields):
    made = [kit.thing(tag, {"transform3d.Position": {}, "tag.Tag": {"tag": tag}, "scatter3d.Scatter": {
        "width": SIZE, "depth": SIZE, "jitter": 1, "vary": 0.5, **fields}})]
    return made + [kit.thing(f"{tag}_{model}", {"scatter3d.Choice": {"scatter": tag, "model": model, "weight": weight}})
                   for model, weight in choices.items()]


def clearing(name, x, z, radius, **more):
    return kit.thing(f"clear_{name}", {"transform3d.Position": {"x": x, "z": z},
                                       "scatter3d.Clearing": {"radius": radius, **more}})


def beach(which):
    sky, sea = SKIES[which]
    x, z = START
    return [
        kit.thing("world", dict(sky)),
        kit.thing("island", {"transform3d.Position": {}, "terrain3d.Terrain": {
            "width": SIZE, "depth": SIZE, "cell": 2.0, "grid": "heights", "detail": 0.14, "detail_scale": 5,
            "noise_from": 1.4, "noise_full": 5}, "collision3d.Solid": {"friction": 6}}),
        layer(0, 0xD9C79C, 0xC4B184),
        layer(1, 0x8E7B5C, 0x89775A, **{"from": -0.4}, to=0.15, ragged=0.07, roughness=0.35),
        layer(2, 0xE2CFA6, 0xDCC79C, **{"from": 0.15}, ragged=0.09, vary=0.015),
        layer(3, 0xB9B56E, 0xA3AB62, **{"from": 2.2}, ragged=0.5),
        layer(4, 0x5C8A3E, 0x4C7C38, **{"from": 3.2}, ragged=0.8),
        kit.thing("sea", {"transform3d.Position": {"y": -0.5},
                          "mesh3d.Box": {"width": 3000, "height": 1, "depth": 3000},
                          "mesh3d.Material": rgb(sea)}),
        *sow("forest", {"jungle_a": 3, "jungle_b": 2}, **{"from": 5}, spacing=4.2, scale_low=0.8, scale_high=1.7,
             offset=0.3, seed=3),
        *sow("palms", {"palmier_a": 1, "palmier_b": 1}, **{"from": 1.7}, to=7, spacing=6.5, density=0.6,
             scale_low=0.75, scale_high=1.2, offset=-0.15, yaw=-80, turn=150, seed=5),
        *sow("ferns", {"fougere_a": 1, "undergrowth_a": 2}, **{"from": 2.4}, to=12, spacing=1.8, scale_low=1.0,
             scale_high=2.4, lean=0.5, seed=7, reach=90),
        *sow("grass", {"herbe_dune_a": 1}, **{"from": 1.5}, to=3, spacing=1.2, density=0.6, scale_low=0.8,
             scale_high=1.5, seed=8, reach=60),
        *sow("rocks", {"rocher_a": 3, "rocher_grand_a": 0.3}, **{"from": -0.9}, to=0.1, spacing=3.4, density=0.45,
             scale_low=0.5, scale_high=1.1, offset=-0.1, red=130, green=118, blue=120, lean=0.8, seed=9),
        *sow("shells", {"coquillage_a": 1, "galets_b": 2}, **{"from": 0.1}, to=1.8, spacing=2.4, density=0.6,
             scale_low=0.9, scale_high=1.6, lean=1, seed=10, reach=40),
        clearing("camp", x - 2, z - 11, 7), clearing("view", x, z - 20, 0, width=15, depth=46, scatter="palms"),
        clearing("start", x, z, 3),
        stand("wreck", "epave", coast(z - 44) - 3, z - 44, yaw=30, offset=-0.2),
        stand("shelter", "abri_palmes", x - 6.5, z - 13, yaw=70, scale=1.25,
              **({} if which == "night" else shown("has_shelter"))),
    ][:-1 if which == "title" else None]


# -------------------------------------------------------------------------------------- the player
def walker():
    """The body, its eye, and what holds them still: a talk."""
    x, z = START
    still = active("held", True)
    return [
        kit.thing("walker", {
            "tag.Tag": {"tag": "walker"}, "transform3d.Position": {"x": x, "y": round(height(x, z) + 0.95, 2), "z": z},
            "transform3d.Velocity": {}, "collision3d.Capsule": {"radius": 0.35, "height": 1.8},
            "collision3d.Contacts": {},
            "fps3d.Look": {"yaw": 0, "pitch": -4, "look_x": "look_x", "look_y": "look_y", "turn_x": "turn_x",
                           "turn_y": "turn_y"},
            "fps3d.Walk": {"move_x": "move_x", "move_y": "move_y", "run": "run", "jump": "jump"}, **still}),
        kit.thing("eye", {
            "tag.Tag": {"tag": "eye"}, "transform3d.Position": {"x": x, "y": round(height(x, z) + 1.6, 2), "z": z},
            "camera3d.Camera": {"fov": 66, "near_clip": 0.05, "far_clip": 900}, "fps3d.Eye": {"body": "walker"},
            "interact3d.Aim": {"range": 3.2, "use": "use", "assist": 6}, **still}),
        flag("held", "talk_opens", "talk_closes"), press("chapter_shown", "talk_opens"),
    ]


def flag(name, begins=None, ends=None, **more):
    """A toggle that an action turns on, and another off."""
    switch = {**({"turn_on": begins} if begins else {}), **({"off": ends} if ends else {}), **more}
    return kit.thing(name, {"tag.Tag": {"tag": name}, "toggle.Toggle": switch})


def rule(name, component, values, *extra):
    parts = {component: values}
    for one in extra:
        parts.update(one)
    return kit.thing(name, parts)


def press(start, action, delay=0):
    return rule(f"{start}_then_{action}", "rules.Press", {"start": start, "action": action, "delay": delay, "ticks": 1})


def reaches(name, source, field, least, action, *when):
    return rule(name, "rules.Watch", {"source": source, "own": False, "field": field, "min": least, "action": action,
                                      "once": True}, *when)


def found(name, model, kind, x, z, **more):
    """Something to pick up."""
    return stand(name, model, x, z, **more, **{
        "collision3d.Sphere": {"radius": 0.7}, "interact3d.Usable": {
            "prompt": f"do.{kind}", "action": f"got_{kind}", "vanish": True, "source": kind, "field": AMOUNT}})


def usable(name, prompt, action, x, z, *when, radius=0.9, up=0.5, **fields):
    made = {"transform3d.Position": {"x": round(x, 2), "z": round(z, 2)}, "terrain3d.OnGround": {"offset": up},
            "collision3d.Sphere": {"radius": radius},
            "interact3d.Usable": {"prompt": prompt, "action": action, **fields}}
    for one in when:
        made.update(one)
    return kit.thing(name, made)


def stock(kind, amount=0):
    return kit.thing(kind, {"tag.Tag": {"tag": kind}, "reserve.Reserve": {"kind": kind, "amount": amount, "max": 99}})


def number(name, value=0):
    return kit.thing(name, {"tag.Tag": {"tag": name}, "rules.Number": {"value": value}})


def runs(name, start, end, ticks, **more):
    """A number that goes from one value to another by itself."""
    return kit.thing(name, {"tag.Tag": {"tag": name}, "rules.Number": {"value": start}, "tween2d.Track": {
        "field": NUMBER, "smooth": False, "keys": 2, "t0": 0, "v0": start, "t1": ticks, "v1": end, **more}})


def clock(hour):
    """The hour: a day lasts half an hour."""
    return runs("clock", hour, hour + 24, 108000)


def firelight(x, z, *when):
    parts = {"transform3d.Position": {"x": x, "z": z}, "terrain3d.OnGround": {"offset": 1.0}, "light3d.PointLight": {
        "radius": 13, "red": 255, "green": 138, "blue": 58, "intensity": 2.3, "flicker": 0.25}}
    for one in when:
        parts.update(one)
    return kit.thing("fire_light", parts)


# ------------------------------------------------------------------------------------ what happens
def feeding(target, field, by):
    """A log for the fire."""
    return [rule("pays_log", "reserve.Purchase", {"action": "feed", "kind": "wood", "price": 1, "done_action": "fed"}),
            rule("adds_log", "rules.OnAction", {"action": "fed", "source": target, "field": field, "value": by,
                                                "add": True})]


def morning():
    """Wood and stones to pick up, a fire to light, a shelter from the notebook, and someone to talk to."""
    x, z = START
    fire = (x - 2.6, z - 10.5)
    wood = [(0.9, -4.0), (3.4, -7.0), (-1.6, -6.4), (1.6, -11.5), (4.2, -13.5), (-0.4, -15.0), (2.6, -17.0),
            (5.5, -4.5), (4.8, -20.0), (0.4, -21.5)]
    stones = [(2.2, -4.6), (-2.6, -4.2), (3.6, -10.0), (0.6, -17.5)]
    there = {**shown("has_shelter"), **active("has_shelter")}
    burns = {"model3d.Switch": {"part": "allume", "off": "eteint"}, "bind.Bind": {
        "source": "toggle.Toggle.on", "from": "fire_lit", "target": "model3d.Switch.on"}}
    return [
        *[stock(kind) for kind in THINGS], clock(9.67),
        *[found(f"driftwood_{i + 1}", f"bois_flotte_{'ab'[i % 2]}", "wood", x + dx, z + dz, scale=1.1, yaw=47 * i, lean=1)
          for i, (dx, dz) in enumerate(wood)],
        *[found(f"stones_{i + 1}", "galets_a", "stone", x + dx, z + dz, scale=1.6, yaw=80 * i, lean=1)
          for i, (dx, dz) in enumerate(stones)],
        found("nut", "noix_de_coco_a", "coconut", x - 0.8, z - 8.4, scale=1.3),
        # The steps, one after the other.
        flag("step_wake", None, "done_wake", on=True), flag("step_fire", "done_wake", "lights"),
        flag("step_shelter", "lights", "builds"), flag("step_talk", "builds", "talk_closes"),
        flag("step_night", "talk_closes"), flag("has_wood", "enough_wood"),
        reaches("counts_wood", "wood", AMOUNT, 3, "enough_wood"),
        reaches("counts_stone", "stone", AMOUNT, 2, "done_wake", active("has_wood")),
        # The fire: two logs.
        number("logs"), stand("fire", "feu_de_camp", *fire, lean=1, **burns),
        firelight(*fire, shown("fire_lit")), flag("fire_lit", "lights"),
        usable("feeds", "do.feed", "feed", *fire, active("step_fire")), *feeding("logs", NUMBER, 1),
        reaches("two_logs", "logs", NUMBER, 2, "lights"),
        # The notebook, and what is built from it.
        *notebook(), flag("has_shelter", "builds"),
        rule("builds", "reserve.Purchase", {"action": "build", "kind": "wood", "price": 4, "done_action": "builds"},
             active("notebook", also="has_shelter", also_inverse=True)),
        press("builds", "book"),
        # Someone comes.
        stand("maelle", "maelle", x + 3.4, z - 12.5, yaw=200, **{
            "collision3d.Capsule": {"radius": 0.35, "height": 1.7}}, **there),
        usable("speaks", "do.talk", "meets", x + 3.4, z - 12.5, there, up=1.1, range=4.5), number("trust"),
        rule("gives", "reserve.Purchase", {"action": "gives_coconut", "kind": "coconut", "price": 1}),
        usable("sleeps", "do.sleep", "sleep", x - 6.0, z - 12.4, active("step_night"), up=1.0, radius=1.4, range=5),
        rule("to_the_night", "scene_switch.GoToScene", {"scene": "night", "use_action": True, "action": "sleep"}),
    ]


def notebook():
    return [flag("notebook", action="book"), number("notebook_page"),
            *[rule(action, "rules.OnAction", {"action": action, "source": "notebook_page", "field": NUMBER,
                                              "value": value}, active("notebook"))
              for action, value in (("page_before", 0), ("page_after", 1))]]


def night():
    """The fire that burns down, to be fed."""
    x, z = START
    fire = (x - 2.6, z - 10.5)
    return [
        stock("wood", 5), stock("stone", 2), stock("coconut", 1), clock(21.7),
        stand("fire", "feu_de_camp", *fire, lean=1, **{"model3d.Switch": {"part": "allume", "off": "eteint",
                                                                         "on": True}}),
        firelight(*fire),
        kit.thing("flames", {"tag.Tag": {"tag": "flames"}, "reserve.Reserve": {
            "kind": "heat", "amount": 55, "max": 100, "drain": 1.2}}),
        usable("feeds", "do.feed", "feed", *fire), *feeding("flames", AMOUNT, 20),
        flag("step_hold", on=True), *notebook(),
        stand("maelle", "maelle", x - 0.2, z - 11.8, yaw=215, **{"collision3d.Capsule": {"radius": 0.35, "height": 1.7}}),
        usable("speaks", "do.talk_maelle", "meets", x - 0.2, z - 11.8, up=1.1, range=4), number("trust", 1),
    ]


# ------------------------------------------------------------------------------------- what is said
def starts(all_of_them):
    """(action, talk, where, more): what makes a talk begin."""
    return [kit.thing(f"starts_{talk}", {"dialogue.Start": {
        "action": action, "talk": talk, "on": on, **({"busy": 2} if on == "thoughts" else {}), **more}})
        for action, talk, on, more in all_of_them]


# ---------------------------------------------------------------------------------------- the menus
def title():
    """The beach before anyone wakes, seen by an eye that hardly moves."""
    x, z = START
    y = height(x, z) + 1.5
    return [*beach("title"), kit.thing("eye", {
        "transform3d.Position": {"x": x, "y": round(y, 2), "z": z}, "transform3d.Rotation": {"yaw": 6, "pitch": 1},
        "camera3d.Camera": {"fov": 58, "near_clip": 0.05, "far_clip": 900}, "tween2d.Track": {
            "field": "transform3d.Position.x", "keys": 3, "t0": 0, "v0": x, "t1": 1500, "v1": x + 2.2, "t2": 3000,
            "v2": x, "loop": True}}), *kit.title("dawn", name="game.name", saved=True)]


def survived():
    """The night is over when the fire burns high: what was done, and the way out."""
    return [reaches("holds_out", "flames", AMOUNT, 90, "survives"),
            *kit.chapter_end("survives", "end.title", "end.words", tallies=[
                ("end.wood", "wood", AMOUNT), ("end.trust", "trust", NUMBER)])]


# --------------------------------------------------------------------------------- over the picture
def pen(*lines, width=2.2, colour=0x4A3524):
    return [(shape, colour) for points in lines for shape in icons.stroke(points, width)]


SKETCHES = {   # in a frame of 160 by 100
    "shelter": [([(34, 74), (92, 20), (128, 26), (74, 84)], 0xA9B37A), ([(34, 74), (92, 20), (98, 21), (42, 76)], 0x8C9A5E)]
    + pen([(34, 74), (92, 20), (128, 26), (74, 84), (34, 74)], [(92, 20), (92, 72)], [(128, 26), (128, 80)],
          [(88, 18), (132, 25)], [(20, 86), (146, 90)], [(48, 70), (100, 24)], [(60, 74), (110, 26)], [(68, 78), (120, 28)])
    + pen([(16, 60), (24, 86)], [(24, 86), (30, 64)], [(138, 72), (142, 88)], width=1.5),
    "beacon": [([(80, 6), (96, 34), (90, 52), (70, 52), (62, 34)], 0xE79A4C),
               ([(80, 24), (88, 40), (82, 52), (74, 50)], 0xF6D27A)]
    + pen([(50, 88), (78, 40)], [(110, 88), (82, 40)], [(66, 90), (84, 42)], [(94, 90), (76, 42)], [(80, 90), (80, 40)],
          [(56, 78), (104, 78)], [(62, 66), (98, 66)], [(24, 92), (138, 91)], width=3)
    + pen([(80, 6), (96, 34), (90, 50)], [(80, 6), (62, 34), (70, 50)], width=1.6),
}


def screen(which):
    hud = Hud(kit, THINGS.values(), sketches=SKETCHES, faces=FACES)
    goals = {f"step_{name}": (f"goal.{name}", lines) for name, lines in words.STEPS[which].items()}
    aims = hud.when("eye", "interact3d.Aim.has_target")
    made = [
        *hud.device(), *hud.away("survives" if which == "night" else None), *hud.aim(shown("held", True)), *hud.stores(THINGS),
        *hud.gains({kind: (picture, f"gain.{kind}") for kind, picture in THINGS.items()}),
        *hud.time("clock", NUMBER), *hud.goals(goals), *hud.thoughts(),
        *hud.talk(advance="talk_on", opened="talk_opens", closed="talk_closes"),
        *hud.leans_in(66, 46, "talk_opens", "talk_closes"),
        *hud.notebook([("shelter", "plan.shelter", "plan.shelter.words", {"wood": ("wood", 4)}),
                       ("beacon", "plan.beacon", "plan.beacon.words", {"wood": ("wood", 8), "stone": ("stone", 4)})],
                      keys=[("key.build", "pad.build", "book.build"), ("key.book", "pad.book", "book.close")],
                      turns=("page_before", "page_after")),
        *hud.touch([("jump", "jump", 90, 90, 96), ("use", "use", 200, 130, 120, aims), ("book", "book", 90, 210, 80),
                    ("pause", "pause", 262, 682, 56),
                    ("done", "build", 200, 240, 96, hud.when("notebook", "toggle.Toggle.on"))],
                   tap="use", free=shown("held", True, also="notebook", also_inverse=True)),
    ]
    if which == "beach":
        made += [*hud.news("news.fire", "lights"), *hud.news("news.shelter", "builds")]
    else:
        made += hud.gauge("gauge.fire", "flames", AMOUNT, 100, when=hud.when("flames", AMOUNT, 0, 60))
    return hud, hud.put_away(made)


# ------------------------------------------------------------------------------------------ files
MODELS = ["palmier_a", "palmier_b", "fougere_a", "herbe_dune_a", "rocher_a", "rocher_grand_a", "bois_flotte_a",
          "bois_flotte_b", "galets_a", "galets_b", "coquillage_a", "noix_de_coco_a", "feu_de_camp", "abri_palmes", "maelle"]
KEYS = {
    "move_x": {"key:d": 1, "key:a": -1, "key:q": -1, "pad:left_x": 1},
    "move_y": {"key:s": 1, "key:w": -1, "key:z": -1, "pad:left_y": 1},
    "look_x": {"mouse:dx": 1}, "look_y": {"mouse:dy": 1}, "turn_x": {"pad:right_x": 1}, "turn_y": {"pad:right_y": 1},
    "run": {"key:left_shift": 1, "pad:left_stick": 1}, "jump": {"key:space": 1, "pad:south": 1},
    "use": {"key:e": 1, "pad:west": 1},
    "talk_on": {"key:e": 1, "key:space": 1, "key:return": 1, "mouse:left": 1, "pad:south": 1, "pad:west": 1},
    "book": {"key:b": 1, "pad:dpad_up": 1}, "build": {"mouse:left": 1, "pad:right_trigger": 1},
    "page_before": {"key:left": 1, "pad:dpad_left": 1},
    "page_after": {"key:right": 1, "pad:dpad_right": 1},
}


def models():
    """The models it shows, copied from those of Ilot and of ile3d: a game only reads its own folder."""
    into = os.path.join(GAME, "models")
    shutil.rmtree(into, ignore_errors=True)
    os.makedirs(into)
    copies = {name: f"ilot/models/{name}" for name in MODELS} | {
        "epave": "ilot/models/epave.lod1", **{name: f"ile3d/models/{name}.lod1" for name in
                                              ("jungle_a", "jungle_b", "undergrowth_a")}}
    for name, source in copies.items():
        shutil.copyfile(os.path.join(GAME, "..", f"{source}.glb"), os.path.join(into, f"{name}.glb"))
    return [f"models/{name}.glb" for name in sorted(copies)]


class Route(Play):
    """A scenario walked by someone who knows the beach: it turns to a place, walks up to it and uses it."""
    x, z, yaw, pitch, now = *START, 0.0, -4.0, 5

    def look(self, x, z, up=0.1):
        """Turns to a point over the ground (0.12 degree a unit of the mouse, as fps3d.Look has it)."""
        far = math.hypot(x - self.x, z - self.z)
        yaw = math.degrees(math.atan2(self.x - x, self.z - z))
        pitch = math.degrees(math.atan2(height(x, z) + up - height(self.x, self.z) - 1.65, far))
        turn = (yaw - self.yaw + 180) % 360 - 180
        for i in range(12):     # not at once: this is also what the captures show
            self.set("look_x", self.now + i, round(-turn / 0.12 / 12, 3))
            self.set("look_y", self.now + i, round((self.pitch - pitch) / 0.12 / 12, 3))
        self.set("look_x", self.now + 12, 0).set("look_y", self.now + 12, 0)
        self.yaw, self.pitch, self.now = yaw, pitch, self.now + 14
        return self

    def go(self, x, z, near=1.5, up=0.1):
        """Walks towards a place, at 4 metres a second, and stops near it."""
        self.look(x, z, up)
        far = math.hypot(x - self.x, z - self.z)
        ticks = round(max(far - near, 0) / 4 * 60)
        if ticks > 0:
            self.hold("move_y", self.now, self.now + ticks + 2, -1)   # (2: to get up to speed)
            share = ticks / 60 * 4 / far
            self.x, self.z = self.x + (x - self.x) * share, self.z + (z - self.z) * share
            self.now += ticks + 8
        return self.look(x, z, up)

    def tap(self, action, wait=12):
        self.press(action, self.now)
        self.now += wait
        return self

    def then(self, check):
        return self.expect(check, self.now)

    def wait(self, ticks):
        self.now += ticks
        return self


def morning_played(name, comment, **more):
    """The whole morning, from the first piece of wood to the night."""
    x, z = START
    fire = (x - 2.6, z - 10.5)
    play = Route(name, "beach", comment, **more)
    for i, (dx, dz) in enumerate(((0.9, -4.0), (3.4, -7.0), (-1.6, -6.4))):
        play.go(x + dx, z + dz).tap("use").then(f"wood.reserve.Reserve.amount == {i + 1}")
    play.go(x - 0.8, z - 8.4).tap("use").then("coconut.reserve.Reserve.amount == 1")
    for i, (dx, dz) in enumerate(((2.2, -4.6), (3.6, -10.0))):
        play.go(x + dx, z + dz).tap("use").then(f"stone.reserve.Reserve.amount == {i + 1}")
    play.then("step_fire.toggle.Toggle.on == true").go(*fire, 2.0, 0.5).tap("use", 30).tap("use", 30)
    play.then("fire_lit.toggle.Toggle.on == true").then("step_shelter.toggle.Toggle.on == true").wait(60)
    for i, (dx, dz) in enumerate(((1.6, -11.5), (4.2, -13.5), (2.6, -17.0), (-0.4, -15.0))):
        play.go(x + dx, z + dz).tap("use").then(f"wood.reserve.Reserve.amount == {i + 2}")
    play.then("wood.reserve.Reserve.amount == 5").tap("book", 60).tap("page_after", 40).tap("page_before", 40)
    play.tap("build", 30)
    play.then("has_shelter.toggle.Toggle.on == true").then("notebook.toggle.Toggle.on == false").wait(60)
    play.go(x + 3.4, z - 12.5, 2.2, 1.3).tap("use", 90).then("talk.dialogue.Conversation.open == true")
    play.then("held.toggle.Toggle.on == true")
    return play.tap("talk_on", 60).tap("talk_on", 60).tap("talk_on", 80).then("talk.dialogue.Conversation.choices == 4")


def plays():
    talk = morning_played("a_morning", "Wood, stones and a coconut are gathered, the fire is fed twice, the shelter drawn "
                          "in the notebook; the stranger offers four answers, one of them for the coconut.")
    talk.tap("menu_down").tap("menu_down").tap("accept", 40).then("coconut.reserve.Reserve.amount == 0")
    talk.then("trust.rules.Number.value == 2").wait(60).tap("talk_on", 60).tap("talk_on", 60).tap("talk_on", 10)
    talk.then("held.toggle.Toggle.on == false").then("step_night.toggle.Toggle.on == true")
    night = Route("the_fire_is_fed", "night", "The fire burns low: a bar says so; a log, and it is quiet again.")
    night.wait(200).then("flames.reserve.Reserve.amount < 55").go(START[0] - 2.6, START[1] - 10.5, 2.0, 0.5)
    night.tap("use", 30).then("wood.reserve.Reserve.amount == 4").then("flames.reserve.Reserve.amount > 60")
    begins = Play("a_new_game", "title", "The title, its options and back, then the first morning, by way of its name.")
    begins.press("menu_down", 60).press("accept", 80).expect("options.toggle.Toggle.on == true", 100)
    begins.press("back", 140).expect("options.toggle.Toggle.on == false", 160).press("menu_up", 170)
    begins.press("accept", 190).expect("scene is dawn", 230).expect("scene is beach", 460).lasts(480)
    # Nothing keeps this bench: the scenarios say what would (docs/GAMEKIT.md).
    kept = Play("a_kept_game", "title", "A game was kept: Continue comes first; it cannot be read after all, and says so.")
    kept.expect("has_save.toggle.Toggle.on == false", 5).press("save_found", 10)
    kept.expect("title_continue_game.ui.Button.focused == true", 40).press("accept", 50)
    kept.expect("title_curtain.sprite2d.Sprite.alpha >= 250", 80).press("save_unreadable", 90)
    kept.expect("title_curtain.sprite2d.Sprite.alpha == 0", 130).expect("has_save.toggle.Toggle.on == false", 130)
    kept.expect("save_unreadable.toggle.Toggle.on == true", 130)
    kept.expect("title_ask_new_game.ui.Button.focused == true", 130).press("accept", 200)
    kept.expect("confirm.toggle.Toggle.on == true", 210).expect("scene is title", 280).press("accept", 290)
    kept.expect("confirm.toggle.Toggle.on == false", 300).press("accept", 310).press("menu_down", 330)
    kept.press("accept", 350).expect("scene is dawn", 390).lasts(400)
    signs = Play("it_is_saved", "beach", "Two quiet words when the game is saved, a longer line when it could not be.")
    signs.press("game_saved", 60).expect("saved_sign.text2d.Text.alpha >= 200", 120)
    signs.expect("saved_sign.text2d.Text.alpha == 0", 240).press("save_failed", 260)
    signs.expect("save_failed_sign.text2d.Text.alpha == 255", 500).lasts(520)
    paused = Play("a_pause", "beach", "Escape stops everything, hour included; Resume goes on.")
    paused.press("pause", 60).expect("pause.toggle.Toggle.on == true", 70)
    paused.expect("hud_away.toggle.Toggle.on == true", 70).expect("hud_away.toggle.Toggle.on == false", 160)
    paused.press("accept", 150).expect("pause.toggle.Toggle.on == false", 160)
    # The mouse a step faster, from the options of the pause.
    paused.expect("walker.fps3d.Look.sensitivity <= 0.121", 170).press("pause", 180).press("menu_down", 195)
    paused.press("accept", 210)
    for row in range(4):
        paused.press("menu_down", 225 + 15 * row)
    paused.press("menu_right", 290).press("back", 305).press("menu_up", 320).press("accept", 335)
    paused.expect("walker.fps3d.Look.sensitivity >= 0.143", 350).lasts(360)
    held = Route("the_night_is_over", "night", "Two logs and the fire burns high: the night is over, and so is the game.")
    held.wait(20).go(START[0] - 2.6, START[1] - 10.5, 2.0, 0.5).tap("use", 30).tap("use", 30).tap("use", 60)
    held.then("hud_away.toggle.Toggle.on == true").then("ended.toggle.Toggle.on == true").then("held.toggle.Toggle.on == true").wait(240)
    held.tap("accept", 90).then("scene is title")
    return [begins, kept, signs, talk, paused, night, held, on_a_phone()]


def on_a_phone():
    """Fingers, in the pixels of a view 1600 wide."""
    play = Play("on_a_phone", "beach", "On a phone the letters of the keys leave the prompt, and a stick and buttons come: one "
                "finger looks down and walks, a button picks up, another opens the notebook.",
                screen={"width": 2400, "height": 1080})

    def finger(at, way, steps=1):
        play.set("touch_x", at, way[0][0]).set("touch_y", at, way[0][1]).set("touch_down", at)
        for i in range(1, steps + 1):
            for axis, a, b in zip("xy", way[0], way[-1]):
                play.set(f"touch_{axis}", at + 2 * i, round(a + (b - a) * i / steps, 1))
        return at + 2 * steps
    end = finger(70, [(800, 120), (932, 560)], 20)
    play.set("touch_down", end + 4, 0)
    finger(130, [(150, 570), (150, 480)], 2)
    play.set("touch_down", 172, 0).expect("hud_device.rules.Number.value == 2", 180)
    finger(200, [(1400, 590)])
    play.set("touch_down", 206, 0).expect("wood.reserve.Reserve.amount == 1", 215)
    finger(300, [(1510, 510)])
    play.set("touch_down", 306, 0).expect("notebook.toggle.Toggle.on == true", 320)
    # (The stick is gone while the notebook is open: a finger where it was only looks around.)
    finger(330, [(150, 570), (150, 480)], 2)
    play.expect("hud_stick.touch_controls.TouchStick.finger == 0", 350).set("touch_down", 372, 0)
    finger(390, [(344, 258)])      # the arrow at the right of the page
    return play.set("touch_down", 396, 0).expect("notebook_page.rules.Number.value == 1", 405).lasts(420)


SPOKEN = {"beach": ["wakes", "first_wood", "warm", "first_nut", "meeting", "who", "others", "leaves", "again"],
          "night": ["dark", "by_the_fire", "others", "leaves", "hungry"]}
BEGINS = {
    "beach": [("wakes", "wakes", "thoughts", {"once": True}), ("got_wood", "first_wood", "thoughts", {"once": True}),
              ("got_coconut", "first_nut", "thoughts", {"once": True}), ("lights", "warm", "thoughts", {"once": True}),
              ("meets", "meeting", "talk", {"once": True, "priority": 1}), ("meets", "again", "talk", {})],
    "night": [("wakes", "dark", "thoughts", {"once": True}), ("meets", "by_the_fire", "talk", {}),
              ("feed", "hungry", "thoughts", {"once": True, "busy": 1})],
}


def main():
    grid()
    if "--no-font" not in sys.argv:
        fonts.save_font(os.path.join(GAME, "art"), "font", FONT, 48, bold=0.022)
    bank = sounds.Bank(os.path.join(GAME, "sounds"), seed=4, key="D", scale="major", timbre="soft")
    bank.interface()
    scenes, hud = {"title": title(), "dawn": kit.interlude("dawn.title", "dawn.words", "beach")}, None
    for which, happens in (("beach", morning), ("night", night)):
        hud, over = screen(which)
        scenes[which] = [*beach(which), *walker(), *happens(), runs("wakes", 0, 1, 60, end_action="wakes"),
                         *hud.speakers({"maelle": (255, 207, 154), "me": (191, 224, 234)}),
                         *hud.lines(words.TALKS, SPOKEN[which]), *starts(BEGINS[which]), *over, *kit.pause(touch=False), *kit.save_sign(),
                         kit.drives("mouse_speed", "walker", "fps3d.Look.sensitivity", 0.12),
                         *(survived() if which == "night" else [])]
    hud.save_art()
    kit.save_game({
        "schema_version": 1, "name": "interface3d", "title": "Interface 3D",
        "description": "A test bench, not a story (the game is games/ilot): a morning and a night on a beach in the first person, to look at an interface that stays out "
                       "of the way: what is aimed at, what is carried and just gained, what there is to do, the hour, "
                       "a notebook of things to build, thoughts, and talks with answers. The reference of "
                       "tools/gamekit/hud.py, of dialogue and of ui.Stack.",
        "window": {"width": 1280, "height": 720, "adapt": True}, "simulation": {"tick_rate": 60, "seed": 2},
        "modules": ["transform2d", "transform3d", "tag", "sprite2d", "text2d", "mesh3d", "camera3d", "light3d",
                    "collision2d", "collision3d", "rigid3d", "terrain3d", "model3d", "scatter3d", "fps3d", "interact3d", "toggle",
                    "reserve", "rules", "tween2d", "bind", "ui", "dialogue", "scene_switch", "touch_controls"],
        "models": models(), "grids": ["grids/heights.json"],
    }, scenes, {name: {**Hud.WORDS[name], **own} for name, own in words.WORDS.items()}, bindings={**KEYS, **Hud.BINDINGS, **Hud.FINGERS}, scenarios=plays())


if __name__ == "__main__":
    main()
