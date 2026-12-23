#!/usr/bin/env python3
"""Writes the scenes of personnages3d: a square where people go about their day.

    python3 games/personnages3d/tools/make_scene.py           # the scenes and the models
    python3 games/personnages3d/tools/make_scene.py --check   # are they up to date?

The square has twenty inhabitants; crowd_100 and crowd_300 are the same place with more of them,
to measure what a crowd costs. Every inhabitant has a path of its own (path2d) from place to
place: each place says how long to stay, where to look and what is done there (its mark). The
models are those of games/ilot/models, copied here so that the game stands alone.
"""

import argparse
import heapq
import json
import math
import random
import shutil
import sys
from pathlib import Path

GAME = Path(__file__).resolve().parent.parent
ILOT = GAME.parent / "ilot" / "models"

ADULTS = ["habitant_a", "habitant_b", "habitant_c", "habitant_d", "habitant_e", "habitant_f",
          "maelle", "joss"]
CHILDREN = ["enfant_a", "enfant_b"]
PROPS = ["fontaine", "maison_2_a", "maison_2_b", "maison_2_c", "maison_3_a", "taverne",
         "etal_a", "etal_b", "etal_c", "feu_de_camp", "bois_flotte_a", "hachette_pierre",
         "canne_peche", "panier_a", "rue_pavee_a", "rue_pavee_b", "lampadaire", "barque",
         "palmier_a", "palmier_b", "buisson_a", "charrette_a", "table_a"]

# What is done at a place: the marks of the waypoints, read by the clips.
IDLE, SIT, CHOP, FISH = 0, 1, 2, 3

DAYS = 60                      # paths: beyond, people share them
HALF = 17.0                    # the people stay within this of the middle
FIRE = (9.5, 8.5)
POND = (-10.5, 9.0, 3.6)
LOGS = [(11.5, -8.5), (13.2, -5.5)]
STALLS = [("etal_a", -6.0, -9.5, 0), ("etal_b", -2.0, -9.5, 0), ("etal_c", 2.0, -9.5, 0)]
# (x, z, radius): where nobody walks.
OBSTACLES = [(0.0, 0.0, 2.8), (FIRE[0], FIRE[1], 1.2), (POND[0], POND[1], POND[2] + 0.35),
             (7.5, -1.5, 1.8), (-12.5, -1.0, 1.1)]
OBSTACLES += [(x, z, 0.75) for x, z in LOGS]
OBSTACLES += [(x + dx, z, 1.0) for _, x, z, _ in STALLS for dx in (-1.0, 0.0, 1.0)]


def entity(name, **components):
    return {"name": name, "components": {key.replace("__", "."): value
                                         for key, value in components.items()}}


def free(x, z, margin=0.35):
    return (abs(x) <= HALF and abs(z) <= HALF
            and all(math.hypot(x - ox, z - oz) > r + margin for ox, oz, r in OBSTACLES))


def clear(a, b):
    steps = max(int(math.dist(a, b) / 0.2), 1)
    return all(free(a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps, 0.25)
               for i in range(steps + 1))


def way(start, goal):
    """The corners of a short way from start to goal round the obstacles."""
    if clear(start, goal):
        return [goal]
    first = (round(start[0]), round(start[1]))
    last = (round(goal[0]), round(goal[1]))
    seen, heap = {first: None}, [(0.0, 0.0, first)]
    best = {first: 0.0}
    while heap:
        _, cost, cell = heapq.heappop(heap)
        if cell == last:
            break
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                near = (cell[0] + dx, cell[1] + dz)
                if near == cell or (near != last and not free(*near)):
                    continue
                more = cost + math.hypot(dx, dz)
                if more < best.get(near, 1e9):
                    best[near] = more
                    seen[near] = cell
                    heapq.heappush(heap, (more + math.dist(near, last), more, near))
    cells = []
    cell = last
    while cell is not None:
        cells.append(cell)
        cell = seen.get(cell)
    cells = [start] + [(float(x), float(z)) for x, z in reversed(cells[1:-1])] + [goal]
    corners, at = [], 0
    while at < len(cells) - 1:
        to = len(cells) - 1
        while to > at + 1 and not clear(cells[at], cells[to]):
            to -= 1
        corners.append(cells[to])
        at = to
    return corners


def facing(x, z, tx, tz):
    """The angle on the plane of someone at (x, z) who looks at (tx, tz)."""
    return round(math.degrees(math.atan2(tz - z, tx - x)), 1)


def places():
    """Where something is done: (x, z, angle, mark, seconds)."""
    out = []
    for i in range(6):
        turn = math.tau * i / 6 + 0.3
        x, z = FIRE[0] + 1.9 * math.cos(turn), FIRE[1] + 1.9 * math.sin(turn)
        out.append((x, z, facing(x, z, *FIRE), SIT, 14.0))
    for lx, lz in LOGS:
        for side in (-1, 1):
            x, z = lx + 0.35 * side, lz + 0.95 * side
            out.append((x, z, facing(x, z, lx + 0.35 * side, lz), CHOP, 12.0))
    for i in range(5):
        turn = -1.3 + 0.55 * i
        x = POND[0] + (POND[2] + 0.75) * math.cos(turn)
        z = POND[1] + (POND[2] + 0.75) * math.sin(turn)
        out.append((x, z, facing(x, z, POND[0], POND[1]), FISH, 16.0))
    for _, x, z, _ in STALLS:
        out.append((x - 0.6, z + 1.6, -90.0, IDLE, 5.0))
        out.append((x + 0.6, z + 1.8, -90.0, IDLE, 4.0))
    for i in range(6):
        turn = math.tau * i / 6 + 0.5
        x, z = 4.0 * math.cos(turn), 4.0 * math.sin(turn)
        out.append((x, z, facing(x, z, 0.0, 0.0), IDLE, 6.0))
    return out


def rounded(point):
    return (round(point[0], 2), round(point[1], 2))


def wander(rng):
    while True:
        x, z = rng.uniform(-HALF, HALF), rng.uniform(-HALF, HALF)
        if free(x, z, 0.6):
            return x, z


def day_of(rng, kind, spots):
    """The places someone goes to, over and over."""
    stops = []
    if kind == "child":
        for _ in range(5):
            x, z = wander(rng)
            stops.append((x, z, None, IDLE, rng.choice([0.0, 0.0, 2.0])))
        return stops
    if kind == "carrier":
        for _, x, z, _ in rng.sample(STALLS, 2):
            stops.append((x, z + 1.7, -90.0, IDLE, 2.0))
        stops.insert(1, (*wander(rng), None, IDLE, 2.0))
        return stops
    for spot in spots:
        stops.append(spot)
        stops.append((*wander(rng), None, IDLE, rng.choice([0.0, 3.0, 5.0])))
    return stops


def people(count, seed):
    rng = random.Random(seed)
    work = [spot for spot in places() if spot[3] != IDLE]
    rest = [spot for spot in places() if spot[3] == IDLE]
    rng.shuffle(work)
    rng.shuffle(rest)
    entities, days, villagers = [], [], 0
    for i in range(min(count, DAYS)):
        kind = "child" if i % 7 == 5 else "carrier" if i % 7 == 6 else "villager"
        spots = [work[villagers % len(work)], rest[villagers % len(rest)]]
        villagers += kind == "villager"
        if i % 3 == 1:
            spots.reverse()
        stops = day_of(rng, kind, spots)
        path = f"day_{i + 1}"
        points, at = [], stops[-1][:2]
        for x, z, angle, mark, wait in stops:
            for corner in way(at, (x, z))[:-1]:
                points.append((rounded(corner), None, IDLE, 0.0))
            points.append((rounded((x, z)), angle, mark, wait))
            if mark == SIT:  # up again before going on
                points.append((rounded((x, z)), angle, IDLE, 1.8))
            at = (x, z)
        for index, (point, angle, mark, wait) in enumerate(points):
            parts = {"path2d.Waypoint": {"path": path, "index": index},
                     "transform2d.Position": {"x": point[0], "y": point[1]}}
            if wait > 0.0:
                parts["path2d.Waypoint"].update({"wait": wait, "mark": mark})
            if angle is not None:
                parts["transform2d.Rotation"] = {"angle": angle}
            entities.append({"name": f"{path}_{index}", "components": parts})
        days.append((path, kind, points))
    for i in range(count):
        path, kind, points = days[i % DAYS]
        # They start where they do something, those of one path each at another of its places.
        starts = [n for n, point in enumerate(points) if point[3] > 0.0] or [0]
        first = starts[(i // DAYS) % len(starts)]
        start = points[first][0]
        model = (CHILDREN if kind == "child" else ADULTS)[
            (i // 7 if kind == "child" else i) % (len(CHILDREN) if kind == "child" else len(ADULTS))]
        speed = {"child": 2.1, "carrier": 1.0, "villager": 1.25}[kind] * rng.uniform(0.92, 1.1)
        entities.append({
            "name": f"someone_{i + 1}",
            "components": {
                "transform2d.Position": {"x": start[0], "y": start[1]},
                "transform2d.Rotation": {},
                "transform3d.OnPlane": {"height": 0.14, "turn": False},
                "path2d.PathFollower": {"path": path, "speed": round(speed, 2), "index": first,
                                        "loop": True, "turn": True},
                "model3d.Model": {"model": model, "lod": 22, "scale": round(rng.uniform(0.95, 1.05), 2)},
                "animation3d.Animator": {"set": kind},
                "animation3d.Heading": {"turn": 420, "toward": "player", "within": 3.2},
            },
        })
    return entities


def greeter():
    """Someone who stays on the way to the fountain, and waves whenever you come."""
    return entity("greeter",
                  transform3d__Position={"x": 0.6, "y": 0.14, "z": 8.0},
                  transform3d__Rotation={"yaw": 150},
                  model3d__Model={"model": "maelle"},
                  animation3d__Animator={"set": "villager"},
                  animation3d__Heading={"turn": 420, "toward": "player", "within": 3.2})


def clips():
    """What each kind of people plays, and when."""
    moving = "animation3d.Animator.moving"
    mark = "path2d.PathFollower.mark"
    axe = {"hold": "hachette_pierre", "socket": "main_droite", "grip": "grip"}
    rod = {"hold": "canne_peche", "socket": "main_droite", "grip": "grip"}
    table = [
        ("villager", "stand", {"animation": "repos", "scatter": True, "fade": 0.3}),
        ("villager", "walk", {"animation": "marche", "priority": 2, "field": moving, "min": 0.25}),
        ("villager", "greet", {"animation": "saluer", "priority": 3,
                               "field": "animation3d.Heading.near", "min": 1,
                               "and_field": moving, "and_max": 0.25, "fade": 0.25}),
        ("villager", "sit", {"animation": "asseoir", "priority": 4, "field": mark, "min": SIT,
                             "max": SIT, "undo": True, "fade": 0.25}),
        ("villager", "chop", {"animation": "frapper", "priority": 4, "field": mark, "min": CHOP,
                              "max": CHOP, "scatter": True, "fade": 0.25, **axe}),
        ("villager", "fish", {"animation": "pecher", "priority": 4, "field": mark, "min": FISH,
                              "max": FISH, "scatter": True, "fade": 0.3, **rod}),
        ("child", "stand", {"animation": "repos", "scatter": True, "fade": 0.2}),
        ("child", "walk", {"animation": "marche", "priority": 1, "field": moving, "min": 0.2}),
        ("child", "run", {"animation": "course", "priority": 2, "field": moving, "min": 1.4}),
        ("child", "greet", {"animation": "saluer", "priority": 3,
                            "field": "animation3d.Heading.near", "min": 1,
                            "and_field": moving, "and_max": 0.2, "fade": 0.2}),
        ("carrier", "carry", {"animation": "porter", "hold": "panier_a", "socket": "charge"}),
    ]
    return [{"name": f"{kind}_{name}", "components": {"animation3d.Clip": {"set": kind, **clip}}}
            for kind, name, clip in table]


def prop(name, model, x, z, yaw=0.0, y=0.0, **more):
    parts = {"transform3d.Position": {"x": x, "y": y, "z": z},
             "model3d.Model": {"model": model, **more}}
    if yaw:
        parts["transform3d.Rotation"] = {"yaw": yaw}
    return {"name": name, "components": parts}


def solid(name, x, z, width, depth, height=3.0):
    return entity(name, transform3d__Position={"x": x, "y": height / 2, "z": z},
                  collision3d__Box={"width": width, "height": height, "depth": depth},
                  collision3d__Solid={"friction": 0.0})


def place():
    """The square itself."""
    out = [
        entity("world",
               light3d__Sky={"top_red": 84, "top_green": 128, "top_blue": 190,
                             "horizon_red": 246, "horizon_green": 196, "horizon_blue": 168,
                             "below": True, "clouds": 0.45, "bottom_red": 120,
                             "bottom_green": 116, "bottom_blue": 110},
               light3d__Sun={"yaw": 235, "elevation": 24, "red": 255, "green": 206, "blue": 158,
                             "intensity": 1.7, "disc": 1, "ambient_red": 128,
                             "ambient_green": 132, "ambient_blue": 164, "ground_red": 104,
                             "ground_green": 88, "ground_blue": 76, "shadows": True, "shadow_distance": 70},
               light3d__Fog={"start": 40, "end": 160, "sky": True},
               postfx__Effects={"film": True, "bloom": 0.3, "vignette": 0.25, "grain": 0.02,
                                "saturation": 1.08, "contrast": 1.04, "exposure": 0.8}),
        entity("player",
               tag__Tag={"tag": "player"},
               transform3d__Position={"x": 0.0, "y": 1.05, "z": 15.0},
               transform3d__Velocity={},
               collision3d__Capsule={"radius": 0.35, "height": 1.8},
               collision3d__Contacts={}, fps3d__Look={}, fps3d__Walk={"speed": 2.6, "run_speed": 5},
               toggle__ActiveBy={"toggle": "paused", "inverse": True}),
        entity("eye",
               transform3d__Position={"x": 0.0, "y": 1.75, "z": 15.0},
               camera3d__Camera={"fov": 62, "near_clip": 0.05, "far_clip": 260},
               fps3d__Eye={"body": "player"},
               toggle__ActiveBy={"toggle": "paused", "inverse": True}),
        entity("pause", tag__Tag={"tag": "paused"}, toggle__Toggle={"action": "menu"}),
        entity("ground",
               transform3d__Position={"x": 0.0, "y": -0.36, "z": 0.0},
               collision3d__Box={"width": 120.0, "height": 1.0, "depth": 120.0},
               collision3d__Solid={"friction": 0.0}),
        entity("grass",
               transform3d__Position={"x": 0.0, "y": -0.5, "z": 0.0},
               mesh3d__Box={"width": 240.0, "height": 1.0, "depth": 240.0},
               mesh3d__Material={"red": 112, "green": 128, "blue": 74}),
        prop("fountain", "fontaine", 0.0, 0.0, y=0.1),
        solid("fountain_wall", 0.0, 0.0, 3.8, 3.8),
        prop("fire", "feu_de_camp", FIRE[0], FIRE[1], y=0.12),
        entity("fire_light",
               transform3d__Position={"x": FIRE[0], "y": 1.0, "z": FIRE[1]},
               light3d__PointLight={"radius": 7, "red": 255, "green": 150, "blue": 70,
                                    "intensity": 1.6, "flicker": 0.25}),
        entity("pond",
               transform3d__Position={"x": POND[0], "y": 0.1, "z": POND[1]},
               mesh3d__Cylinder={"radius": POND[2], "height": 0.2},
               mesh3d__Material={"red": 58, "green": 118, "blue": 132}),
        entity("pond_rim",
               transform3d__Position={"x": POND[0], "y": 0.09, "z": POND[1]},
               mesh3d__Cylinder={"radius": POND[2] + 0.3, "height": 0.2},
               mesh3d__Material={"red": 150, "green": 138, "blue": 118}),
        prop("boat", "barque", POND[0] - 0.8, POND[1] + 0.4, 40, y=0.05),
        prop("cart", "charrette_a", 7.5, -1.5, 70, y=0.14),
        prop("table", "table_a", -12.5, -1.0, 90, y=0.14),
    ]
    fire = next(item for item in out if item["name"] == "fire")
    fire["components"]["model3d.Switch"] = {"on": True, "part": "allume", "off": "eteint"}
    for i, (x, z) in enumerate(LOGS):
        out.append(prop(f"log_{i + 1}", "bois_flotte_a", x, z + 0.14, y=0.12, scale=1.25))
    for i, (model, x, z, yaw) in enumerate(STALLS):
        out.append(prop(f"stall_{i + 1}", model, x, z, yaw, y=0.14))
        out.append(solid(f"stall_wall_{i + 1}", x, z, 3.2, 1.0))
    houses = [("maison_3_a", -12, -21, 0), ("maison_2_a", -4.5, -21, 0), ("taverne", 4, -21, 0),
              ("maison_2_b", 12, -21, 0), ("maison_2_c", 21.5, -12, -90),
              ("maison_3_a", 21.5, -3, -90), ("maison_2_a", 21.5, 6, -90),
              ("maison_2_b", 21.5, 14, -90), ("maison_2_c", -21.5, -12, 90),
              ("maison_2_a", -21.5, -3, 90), ("maison_3_a", -21.5, 6, 90)]
    for i, (model, x, z, yaw) in enumerate(houses):
        house = prop(f"house_{i + 1}", model, x, z, yaw, vary=0.4)
        if i % 3:  # the evening comes: only some have lit their windows
            house["components"]["model3d.Switch"] = {"on": False, "part": "lumieres"}
        out.append(house)
        out.append(solid(f"house_wall_{i + 1}", x, z, 6.4, 6.4))
    for i, (x, z) in enumerate([(-7, -4), (7, -6), (-6, 5.5), (6, 4)]):
        out.append(prop(f"lamp_{i + 1}", "lampadaire", x, z, 30 * i, y=0.14))
    for i, (model, x, z) in enumerate([("palmier_a", -20, 16), ("palmier_b", 19, 21),
                                       ("palmier_a", 8, 23), ("palmier_b", -9, 22),
                                       ("palmier_a", -26, 26), ("palmier_b", 28, 28)]):
        out.append(prop(f"palm_{i + 1}", model, x, z, 70 * i, vary=0.5))
    rng = random.Random(4)
    for i in range(24):
        turn = math.tau * i / 24
        out.append(prop(f"bush_{i + 1}", "buisson_a", round(26 * math.cos(turn), 1),
                        round(26 * math.sin(turn), 1), rng.randrange(360), vary=0.8,
                        scale=round(rng.uniform(1.2, 2.4), 1)))
    for col in range(-4, 5):
        for row in range(-4, 5):
            out.append(prop(f"paving_{col + 5}_{row + 5}",
                            "rue_pavee_a" if (col + row) % 2 else "rue_pavee_b",
                            col * 4.0, row * 4.0, y=0.0, vary=0.25))
    return out


def chores():
    """A yard where work is handed to someone: E shows the nearest one, the logs or the water;
    she goes there round the wall, works, and brings what she got to its store, in her arms."""
    world = next(item for item in place() if item["name"] == "world")
    moving, state = "animation3d.Animator.moving", "jobs.Worker.state"
    trade = "jobs.Worker.trade"
    hand = {"socket": "main_droite", "grip": "grip"}
    clips_of = [
        ("stand", {"animation": "repos", "fade": 0.3}),
        ("walk", {"animation": "marche", "priority": 2, "field": moving, "min": 0.25}),
        ("chop", {"animation": "frapper", "priority": 3, "field": state, "min": 2, "max": 2,
                  "and_field": trade, "and_min": 0, "and_max": 0, "hold": "hachette_pierre",
                  **hand}),
        ("fish", {"animation": "pecher", "priority": 3, "field": state, "min": 2, "max": 2,
                  "and_field": trade, "and_min": 1, "and_max": 1, "hold": "canne_peche",
                  **hand}),
        ("carry", {"animation": "porter", "priority": 4, "field": "jobs.Worker.carry",
                   "min": 0.01, "hold": "panier_a", "socket": "charge"}),
    ]
    out = [
        world,
        entity("player",
               tag__Tag={"tag": "player"},
               transform3d__Position={"x": 7.0, "y": 1.05, "z": -2.0},
               transform3d__Velocity={},
               transform3d__ToPlane={},
               transform2d__Position={"x": 7.0, "y": -2.0},
               collision3d__Capsule={"radius": 0.35, "height": 1.8},
               collision3d__Contacts={}, fps3d__Look={"yaw": 90},
               fps3d__Walk={"speed": 2.6, "run_speed": 5},
               jobs__Teacher={"action": "show", "reach": 12, "reassigns": True}),
        entity("eye",
               transform3d__Position={"x": 7.0, "y": 1.75, "z": -2.0},
               camera3d__Camera={"fov": 62, "near_clip": 0.05, "far_clip": 200},
               fps3d__Eye={"body": "player"}),
        entity("ground",
               transform3d__Position={"x": 0.0, "y": -0.5, "z": 0.0},
               collision3d__Box={"width": 60.0, "height": 1.0, "depth": 60.0},
               collision3d__Solid={"friction": 0.0}),
        entity("grass",
               transform3d__Position={"x": 0.0, "y": -0.5, "z": 0.0},
               mesh3d__Box={"width": 60.0, "height": 1.0, "depth": 60.0},
               mesh3d__Material={"red": 112, "green": 128, "blue": 74}),
        # A board of 17 by 11 cells of one unit, centred: column x + 8, row y + 5.
        entity("yard",
               transform2d__Position={"x": 0.0, "y": 0.0},
               grid2d__Grid={"id": "yard", "columns": 17, "rows": 11,
                             "cell_width": 1, "cell_height": 1}),
        entity("wall",
               nav2d__Region={"grid": "yard", "col": 8, "row": 2, "columns": 1, "rows": 7,
                              "cost": 0},
               transform3d__Position={"x": 0.0, "y": 0.4, "z": 0.0},
               mesh3d__Box={"width": 0.8, "height": 0.8, "depth": 7.0},
               mesh3d__Material={"red": 150, "green": 138, "blue": 118}),
        entity("pond",
               transform3d__Position={"x": 6.6, "y": 0.0, "z": 3.0},
               mesh3d__Cylinder={"radius": 1.2, "height": 0.08},
               mesh3d__Material={"red": 58, "green": 118, "blue": 132}),
        prop("cart", "charrette_a", -6.8, 0.0, 90),
    ]
    # The props stand beside the places, where she does not: who is sent to a place stands on it.
    # The stores come before the places of work: the first stock of a kind is everyone's.
    for name, kind, x, z in (("wood_store", "wood", -3.0, -2.0), ("fish_store", "fish", -3.0, 2.0)):
        out.append(entity(name,
                          transform2d__Position={"x": x, "y": z},
                          reserve__Reserve={"kind": kind, "amount": 0, "max": 4},
                          jobs__Demand={}))
        out.append(prop(f"{kind}_basket", "panier_a", x - 0.65, z))
    logs = entity("wood_spot",
                  transform2d__Position={"x": 5.0, "y": -3.0},
                  reserve__Reserve={"kind": "wood", "amount": 0, "max": 2},
                  jobs__Workplace={"trade": "wood", "reach": 1, "bring": 2},
                  production__Producer={"recipe": "chop", "drive": "jobs.Workplace.effort"})
    # The driftwood lies across, in front of who chops; she turns to it when she stands there.
    wood = prop("driftwood", "bois_flotte_a", 5.85, -3.0, 90)
    wood["components"]["tag.Tag"] = {"tag": "logs"}
    out.append(wood)
    water = entity("fish_spot",
                   transform2d__Position={"x": 5.0, "y": 3.0},
                   reserve__Reserve={"kind": "fish", "amount": 0, "max": 2},
                   jobs__Workplace={"trade": "fish", "reach": 1, "bring": 2},
                   production__Producer={"recipe": "fish", "drive": "jobs.Workplace.effort"})
    out += [logs, water]
    for recipe, work in (("chop", 1.0), ("fish", 1.5)):
        kind = "wood" if recipe == "chop" else "fish"
        out.append(entity(f"{recipe}_recipe", production__Recipe={"recipe": recipe, "work": work}))
        out.append(entity(f"{recipe}_gives", production__Ingredient={
            "recipe": recipe, "kind": kind, "amount": 1, "makes": True}))
    out += [{"name": f"helper_{name}", "components": {"animation3d.Clip": {"set": "helper", **clip}}}
            for name, clip in clips_of]
    out.append(entity("helper",
                      transform2d__Position={"x": 3.0, "y": 0.0},
                      transform2d__Rotation={},
                      transform3d__OnPlane={"height": 0.0, "turn": False},
                      nav2d__Walker={"grid": "yard", "speed": 1.4},
                      jobs__Worker={"skill": 0.75, "capacity": 2},
                      model3d__Model={"model": "maelle"},
                      animation3d__Animator={"set": "helper"},
                      animation3d__Heading={"turn": 420, "toward": "logs", "within": 1.5}))
    return out


def faint():
    """Coming to elsewhere with one's things left behind: the hunger of a sleeper runs out, what they carried goes
    into a bag on the spot, and they wake at the best place open: the fire, or the hut once B has built it. R takes
    the bag back."""
    world = next(item for item in place() if item["name"] == "world")
    x, y, z, amount = ("transform3d.Position.x", "transform3d.Position.y", "transform3d.Position.z",
                       "reserve.Reserve.amount")

    def on(name, action, target, field, **value):
        return entity(name, rules__OnAction={"action": action, "source": target, "field": field, **value})

    def spot(name, at, rank, model, **more):
        return [entity(name, transform3d__Position={"x": at, "y": 0.0, "z": 0.0},
                       checkpoint__Spot={"rank": rank}, **more),
                entity(f"{name}_model", transform3d__Position={"x": at, "y": 0.0, "z": -1.2},
                       model3d__Model={"model": model}, **more)]

    built = {"toggle__ActiveBy": {"toggle": "built"}, "toggle__ShownBy": {"toggle": "built"}}
    return [
        world,
        entity("eye", transform3d__Position={"x": 0.0, "y": 5.5, "z": 9.0},
               transform3d__Rotation={"pitch": -30, "yaw": 0},
               camera3d__Camera={"fov": 55, "near_clip": 0.05, "far_clip": 200}),
        entity("grass", transform3d__Position={"x": 0.0, "y": -0.5, "z": 0.0},
               mesh3d__Box={"width": 40.0, "height": 1.0, "depth": 40.0},
               mesh3d__Material={"red": 112, "green": 128, "blue": 74}),
        entity("built", tag__Tag={"tag": "built"}, toggle__Toggle={"turn_on": "build"}),
        *spot("fire_place", -4.0, 0, "feu_de_camp"),
        *spot("hut_place", 4.0, 1, "etal_a", **built),
        entity("sleeper", tag__Tag={"tag": "sleeper"}, transform3d__Position={"x": 0.0, "y": 0.0, "z": 2.0},
               model3d__Model={"model": "maelle"}),
        # What is carried, and the hunger that empties in five seconds.
        entity("wood", reserve__Reserve={"kind": "wood", "amount": 3, "max": 99}),
        entity("fish", reserve__Reserve={"kind": "fish", "amount": 2, "max": 99}),
        entity("hunger", tag__Tag={"tag": "hunger"},
               reserve__Reserve={"kind": "hunger", "amount": 100, "max": 100, "drain": 20}),
        entity("starved", rules__Watch={"source": "hunger", "own": False, "field": amount, "min": -1, "max": 0,
                                        "action": "faint"}),
        {"name": "bag", "prefab": "bag"},
        entity("bag_seen", bind__ShownWhen={"source": "reserve.Stash.held", "from": "bag", "min": 0.5, "max": 1e9}),
        # The bag lies where the sleeper fell; then they are brought back, half fed.
        on("bag_x", "dropped", "bag", x, from_field=x, **{"from": "sleeper"}),
        on("bag_y", "dropped", "bag", y, value=0.0),
        on("bag_z", "dropped", "bag", z, from_field=z, **{"from": "sleeper"}),
        entity("later", rules__Press={"start": "faint", "action": "wake", "delay": 30}),
        entity("back", checkpoint__Return={"action": "wake", "source": "sleeper", "x": x, "z": z,
                                           "done_action": "woke"}),
        on("fed", "woke", "hunger", amount, value=50),
    ]


def bag():
    """What is left where one fell: a basket with a reserve of each thing it can hold."""
    return {"schema_version": 1, "name": "bag", "components": {
        "tag.Tag": {"tag": "bag"}, "transform3d.Position": {"x": 0.0, "y": -5.0, "z": 0.0},
        "reserve.Stash": {"put": "faint", "take": "take", "put_action": "dropped"},
        "model3d.Model": {"model": "panier_a", "scale": 1.6}},
        "parts": [{"components": {"reserve.Reserve": {"kind": kind, "amount": 0, "max": 9999}}}
                  for kind in ("wood", "fish")]}


def written(name, about, entities):
    lines = ",\n".join("    " + json.dumps(item, ensure_ascii=False) for item in entities)
    return ("// Generated by tools/make_scene.py: edit the script.\n"
            f"// {about}\n"
            f'{{\n  "schema_version": 1,\n  "name": "{name}",\n  "entities": [\n{lines}\n  ]\n}}\n')


SCENES = [("square", 20, "A square where twenty people walk, work, fish, sit and wave."),
          ("crowd_100", 100, "The same square with a hundred people, to measure."),
          ("crowd_300", 300, "The same square with three hundred people, to measure.")]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    check = parser.parse_args().check
    stale = []
    texts = [(name, written(name, about, [*place(), *clips(), greeter(), *people(count, 7)]))
             for name, count, about in SCENES]
    texts.append(("chores", written("chores", "A yard where work is handed to someone.", chores())))
    texts.append(("faint", written("faint", "One who faints comes to at the best place open; their things wait.",
                                   faint())))
    prefab = json.dumps(bag(), indent=2) + "\n"
    path = GAME / "prefabs" / "bag.json"
    if check and (not path.exists() or path.read_text(encoding="utf-8") != prefab):
        stale.append(str(path))
    elif not check:
        path.parent.mkdir(exist_ok=True)
        path.write_text(prefab, encoding="utf-8", newline="\n")
    for name, text in texts:
        path = GAME / "scenes" / f"{name}.json"
        if check and (not path.exists() or path.read_text(encoding="utf-8") != text):
            stale.append(str(path))
        elif not check:
            path.write_text(text, encoding="utf-8", newline="\n")
            print(f"wrote {path.relative_to(GAME.parent.parent)}")
    for model in ADULTS + CHILDREN + PROPS:
        source, copy = ILOT / f"{model}.glb", GAME / "models" / f"{model}.glb"
        same = copy.exists() and copy.read_bytes() == source.read_bytes()
        if check and not same:
            stale.append(str(copy))
        elif not same:
            shutil.copyfile(source, copy)
    if stale:
        sys.exit("not up to date, run make_scene.py: " + ", ".join(stale))


if __name__ == "__main__":
    main()
