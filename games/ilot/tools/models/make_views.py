"""Writes a small game that looks at the models of age 1 on the ground of Ilot itself: the island, its sea, its
vegetation and its light are those of the game's scene, taken as they are; only buildings, people and tools
are set down on them. For pictures, before any rule of the age is written.

    python3 games/ilot/tools/models/make_views.py                  # writes build/vues-ilot
    geplay build/vues-ilot/game.json --window 1600x900 --scene village --frames 400 --no-vsync --screenshot v.bmp

(--headless draws without the graphics card: no shadow, no glow. The smoke needs a few seconds of frames.)

The village stands in the north bay. Scenes: 'village' (golden hour, from the end of the jetty), 'village_haut' (from above),
'ateliers' (the workplaces and their people), 'maisons' (the small house and its building stages),
'fer' (mine, smelter and forge at dusk), 'main_*' (what is held, in first person). --before DIR adds the scenes
'avant_*' and 'apres_*', the models of DIR (an older games/ilot/models) against today's. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
GAME = ROOT / "games/ilot"
MODELS = GAME / "models"
PARTS_MORE = ["lumieres", "lumiere", "braises", "outil", "main"]


def load(path: Path):
    text = path.read_text(encoding="utf-8")
    return json.loads(text.split("\n", 1)[1] if text.startswith("//") else text)


ISLAND = load(GAME / "scenes/age_0.json")["entities"]
SETTINGS = load(GAME / "game.json")
HEIGHTS = load(GAME / "grids/heights.json")["rows"]


def ground(x: float, z: float) -> float:
    """The height of the island's ground (its grid, without the small relief drawn on top)."""
    c, r = (x + 510.0) / 3.0, (z + 468.0) / 3.0
    i, j = int(c), int(r)
    u, v = c - i, r - j
    rows = HEIGHTS
    return ((rows[j][i] * (1 - u) + rows[j][i + 1] * u) * (1 - v) + (rows[j + 1][i] * (1 - u) + rows[j + 1][i + 1] * u) * v)


def slope(x: float, z: float) -> tuple[float, float]:
    """How steep the ground is there, and the yaw that looks downhill."""
    gx, gz = (ground(x + 2, z) - ground(x - 2, z)) / 4, (ground(x, z + 2) - ground(x, z - 2)) / 4
    return math.hypot(gx, gz), math.degrees(math.atan2(-gx, -gz)) % 360


def components(entity: dict) -> dict:
    return entity.get("components") or {}


def the_ground() -> list:
    """The island as the game has it: terrain, sea, wind and what grows on it, without the rules."""
    keep = ("terrain3d.Terrain", "terrain3d.Layer", "terrain3d.Shape", "water3d.Water", "wind3d.Wind", "scatter3d.Scatter",
            "scatter3d.Choice", "scatter3d.Clearing")
    with_them = ("transform3d.Position", "transform3d.Rotation", "tag.Tag", "terrain3d.OnGround")
    out = []
    for entity in ISLAND:
        c = components(entity)
        if not any(k in c for k in keep):
            continue
        kept = {k: v for k, v in c.items() if k in keep or k in with_them}
        out.append({**({"name": entity["name"]} if "name" in entity else {}), "components": kept})
    return out


class View:
    def __init__(self, models: dict, light: str = "golden", sun_yaw: float | None = None):
        self.models = models
        self.files: set[str] = set()
        self.entities = the_ground()
        self.light(light, sun_yaw)

    # ------------------------------------------------------------------ sky and eye
    def light(self, preset: str, sun_yaw: float | None) -> None:
        day = next(components(e) for e in ISLAND if e.get("name") == f"day_{preset}")
        world = next(components(e) for e in ISLAND if e.get("name") == "world")
        sun = dict(day["light3d.Sun"])
        if sun_yaw is not None:
            sun["yaw"] = sun_yaw
        self.entities.append({"name": "sky", "components": {
            "light3d.Sky": day["light3d.Sky"], "light3d.Sun": sun, "light3d.Fog": day["light3d.Fog"],
            "postfx.Effects": world["postfx.Effects"]}})

    def camera(self, eye, target, fov: float = 60.0) -> None:
        self.entities.append({"name": "camera", "components": {
            "transform3d.Position": dict(zip("xyz", eye)), "camera3d.Camera": {"fov": fov, "near_clip": 0.05, "far_clip": 3000},
            "camera3d.LookAt": dict(zip("xyz", target))}})

    def clear(self, x: float, z: float, width: float, depth: float) -> None:
        self.entities.append({"components": {"transform3d.Position": {"x": x, "z": z},
                                             "scatter3d.Clearing": {"width": width, "depth": depth}}})

    # ------------------------------------------------------------------ things
    def files_of(self, name: str, index: int) -> str:
        if name not in self.models:                           # the plants of models/nature, one file each
            file = f"nature/{name}.glb" if (MODELS / "nature" / f"{name}.glb").exists() else f"{name}.glb"
            lod = file.removesuffix(".glb") + ".lod1.glb"
            self.files.update([file] + ([lod] if (MODELS / lod).exists() else []))
            return file.removesuffix(".glb").removeprefix("nature/")
        variants = self.models[name]["variants"]
        files = variants[index % len(variants)]["files"]
        self.files.update(f["file"] for f in files)
        return files[0]["file"].removesuffix(".glb")

    def put(self, name: str, x: float, z: float, yaw: float = 0.0, index: int = 0, y: float = 0.0, lit: str = "",
            parts: str = "", sunk: float = 0.04, level: float | None = None, scale: float = 1.0, lean: float = 0.0) -> dict:
        """One model on the ground (level: at that height instead). parts: the nodes shown, "a b"."""
        c = {"transform3d.Position": {"x": round(x, 2), "z": round(z, 2), **({"y": round(level, 2)} if level is not None else {})},
             "model3d.Model": {"model": self.files_of(name, index), "scale": scale}}
        if level is None:
            c["terrain3d.OnGround"] = {"offset": round(y - sunk, 3), "lean": lean}
        if yaw:
            c["transform3d.Rotation"] = {"yaw": yaw}
        shown = (parts or lit).split()
        if shown:
            c["model3d.Switch"] = {"on": True, **dict(zip(("part", "part2"), shown))}
        else:
            c["model3d.Switch"] = {"on": False, "part": "lumieres", "part2": "braises"}
        self.entities.append({"components": c})
        return c

    def person(self, x: float, z: float, yaw: float, clip: str, at: float = 0.35, index: int = 0, who: str = "habitant",
               y: float = 0.0, level: float | None = None, tool: str = "", socket: str = "main_droite") -> None:
        c = self.put(who, x, z, yaw, index, y=y, level=level, sunk=0.0)
        c["model3d.Pose"] = {"animation": clip, "time": at}
        if tool:
            c["model3d.Held"] = {"model": self.files_of(tool, 0), "socket": socket, "grip": "grip"}

    def sockets(self, name: str, index: int = 0) -> dict:
        """The sockets of a model: name -> (x, y, z, yaw in degrees), in its own frame."""
        data = (MODELS / f"{self.files_of(name, index)}.glb").read_bytes()
        gltf = json.loads(data[20:20 + struct.unpack("<I", data[12:16])[0]])
        out = {}
        for node in gltf["nodes"]:
            if node.get("name", "").startswith("socket_"):
                q = node.get("rotation", (0, 0, 0, 1))
                out[node["name"][7:]] = (*node.get("translation", (0, 0, 0)), math.degrees(2 * math.atan2(q[1], q[3])))
        return out

    def smoke(self, x: float, z: float, y: float) -> None:
        self.entities.append({"components": {
            "transform3d.Position": {"x": round(x, 2), "z": round(z, 2)}, "terrain3d.OnGround": {"offset": round(y, 2)},
            "particles3d.Emitter": {"rate": 5, "lifetime": 6, "lifetime_spread": 1, "speed": 0.8, "speed_spread": 0.15,
                                    "spread": 10, "wind": 0.12, "size": 0.3, "end_size": 1.5, "size_spread": 0.3,
                                    "appear": 0.1, "vanish": 0.6, "shape": 4, "opacity": 0.55, "opacity_end": 0.1,
                                    "red": 190, "green": 182, "blue": 172, "end_red": 215, "end_green": 205,
                                    "end_blue": 195, "max": 60}}})

    def fire(self, x: float, z: float, y: float, radius: float = 9.0, intensity: float = 2.2) -> None:
        self.entities.append({"components": {
            "transform3d.Position": {"x": x, "z": z}, "terrain3d.OnGround": {"offset": y},
            "light3d.PointLight": {"radius": radius, "red": 255, "green": 150, "blue": 70, "intensity": intensity}}})

    def view_model(self, name: str, at, turn=(0.0, 0.0, 0.0), scale: float = 1.0, index: int = 0, held: str = "",
                   held_scale: float = 1.0, held_index: int = 0) -> None:
        c = {"model3d.Model": {"model": self.files_of(name, index), "scale": scale},
             "model3d.InView": {"x": at[0], "y": at[1], "z": at[2], "yaw": turn[0], "pitch": turn[1], "roll": turn[2], "fov": 50},
             "model3d.Switch": {"on": True, "part": "outil", "part2": "main"}}
        if held:
            c["model3d.Held"] = {"model": self.files_of(held, held_index), "socket": "palm", "scale": held_scale}
        self.entities.append({"components": c})


# ====================================================================== the village of the north bay
# Three rows of houses step up the slope that looks at the sea and the west, a lane before each row and a path to
# each door; the work places lie on the flat below, each by what it uses: the fisher's at the water, the quarry
# against the western rise, the wood yard by the forest, the building yard by the house going up.
ROWS = (((-53.0, -150.0, 0), (-54.0, -141.5, 1), (-55.0, -133.0, 2), (-55.0, -124.5, 0), (-54.5, -116.0, 1)),
        ((-42.5, -146.0, 2), (-44.0, -137.5, 0), (-45.5, -129.0, 1), (-46.0, -120.0, 2)))
# the stone house of age 0 for all, in three tints: (model, variant)
HOUSES = (("maison_pierre", 3), ("maison_pierre_teinte", 0), ("maison_pierre_teinte", 1))

# name: (model of the pile, its size, what each place holds, what each does)
CREWS = {"poste_coupe": ("tas_rondins", 2, ("hachette_pierre", "scie"), ("frapper", "frapper")),
         "abri_pecheur": ("tas_poisson", 2, ("canne_peche", "", "canne_peche"), ("pecher", "cueillir", "pecher")),
         "reserve_commune": ("", 0, ("charge_planches", "", "charge_pierres", "charge_feuilles"), ("porter", "repos", "porter", "porter")),
         "poste_bati": ("tas_planches", 2, ("maillet", "maillet"), ("frapper", "frapper")),
         "carriere": ("tas_pierres", 2, ("pioche", "maillet", "pioche"), ("frapper", "frapper", "frapper")),
         "potager": ("tas_vivres", 2, ("beche", ""), ("cueillir", "cueillir")),
         "four_argile": ("tas_briques", 2, ("", "beche"), ("cueillir", "repos")),
         "enclos": ("tas_vivres", 0, ("",), ("cueillir",))}


def turned(x: float, z: float, yaw: float, dx: float, dz: float) -> tuple[float, float]:
    a = math.radians(yaw)
    return x + dx * math.cos(a) + dz * math.sin(a), z - dx * math.sin(a) + dz * math.cos(a)


def work(view: View, name: str, x: float, z: float, yaw: float, people: int = 9, who: int = 0) -> None:
    """A work place with its pile, and its people at their places, tool in hand."""
    pile, size, tools, clips = CREWS[name]
    view.put(name, x, z, yaw, lit="lumiere" if name == "four_argile" else "")
    spots = view.sockets(name)
    stock(view, name, x, z, yaw)
    if pile and "tas" in spots:
        view.put(pile, *turned(x, z, yaw, spots["tas"][0], spots["tas"][2]), yaw + 90, size)
    for k, (tool, clip) in enumerate(list(zip(tools, clips))[:people]):
        sx, sy, sz, face = spots[f"place_{k + 1}"]
        px, pz = turned(x, z, yaw, sx, sz)
        view.person(px, pz, yaw + face, clip, 0.3 + 0.13 * k, who + k, level=ground(x, z) + sy - 0.02 if sy > 0.1 else None,
                    tool=tool, socket="charge" if tool.startswith("charge_") else "main_droite")
    if name == "reserve_commune":
        for k, (what, spot) in enumerate(item for item in spots.items() if item[0].startswith("tas_")):
            sx, sy, sz, face = spot
            px, pz = turned(x, z, yaw, sx, sz)
            view.put(what, px, pz, yaw + face, (2, 2, 1, 2, 0, 1)[k % 6], level=ground(x, z) - 0.04 + sy if sy > 0.1 else None)
    if name == "enclos":
        for k in range(3):
            sx, _, sz, face = spots[f"chevre_{k + 1}"]
            view.put("chevre", *turned(x, z, yaw, sx, sz), yaw + face, k)
    if "fumee" in spots:
        sx, sy, sz, _ = spots["fumee"]
        view.smoke(*turned(x, z, yaw, sx, sz), sy)


SHELVES = {"poste_coupe": (("rondin", 0), ("planche", 0), ("feuilles", 0), ("planche", 0), ("corde", 0)),
           "abri_pecheur": (("poisson_seche", 0), ("poisson_seche", 0), ("corde", 0)),
           "poste_bati": (("etai", 0), ("etai", 0), ("rail_bois", 0), ("rail_bois", 0), ("corde", 0), ("corde", 0)),
           "fumoir": (("tas_poissons_seches", 2), ("viande", 1), ("tas_poissons_seches", 1), ("tas_poissons_seches", 2), ("corde", 0)),
           "four_argile": (("jarre", 0), ("jarre", 0), ("brique", 0), ("charbon", 0)),
           "carriere": (("grosse_pierre", 0), ("caillou", 1), ("grosse_pierre", 1), ("grosse_pierre", 0)),
           "potager": (("noix_de_coco", 0), ("jarre", 0), ("noix_de_coco", 1)),
           "enclos": (("lait", 0), ("lait", 0), ("viande", 0), ("viande", 0)),
           "mine_fer": (("tas_minerai", 0), ("etai", 0), ("rail_bois", 0), ("etai", 0)),
           "fonderie": (("tas_lingots", 0), ("tas_lingots", 0), ("tas_lingots", 0)),
           "forge": (("tas_lingots", 0), ("corde", 0))}


def stock(view: View, name: str, x: float, z: float, yaw: float) -> None:
    """Products on the shelves and pegs of a workplace's wall."""
    spots = view.sockets(name)
    for k, (what, index) in enumerate(SHELVES.get(name, ())):
        if f"range_{k + 1}" in spots:
            sx, sy, sz, face = spots[f"range_{k + 1}"]
            view.put(what, *turned(x, z, yaw, sx, sz), yaw + face, index, level=ground(x, z) - 0.04 + sy)


def path(view: View, points, start: int = 0) -> None:
    """Stepping stones along a line of points, lying on the slope."""
    k = start
    for (x0, z0), (x1, z1) in zip(points, points[1:]):
        long = math.hypot(x1 - x0, z1 - z0)
        yaw = math.degrees(math.atan2(x1 - x0, z1 - z0))
        count = max(1, round(long / 1.35))
        for i in range(count):
            t = (i + 0.5) / count
            view.put("chemin", x0 + (x1 - x0) * t, z0 + (z1 - z0) * t, yaw, k, sunk=0.0, scale=0.7, lean=1.0)
            k += 1


def house(view: View, x: float, z: float, yaw: float, tint: int, what: int) -> dict:
    """A stone house with its hearth alight behind the openings and something by its door; its sockets."""
    name, index = HOUSES[tint]
    view.put(name, x, z, yaw, index, sunk=-0.02)
    spots = view.sockets(name, index)
    view.fire(*turned(x, z, yaw, -1.3, 0.2), 0.9, 4.5, 2.2)
    view.put("devant_porte", *turned(x, z, yaw, -1.85, 2.42), yaw, what % 4)
    return spots


def village(view: View, people: bool = True) -> None:
    for x, z, w, d in ((-75, -143, 34, 44), (-62, -162, 30, 20), (-76, -120, 26, 18), (-86, -141, 10, 16)):
        view.clear(x, z, w, d)
    view.clear(-45.0, -133.0, 32.0, 48.0)
    view.clear(-58.0, -152.0, 14.0, 30.0)
    # the jetty, out into the bay, towards who comes by sea
    turn = 22.0
    way = (math.sin(math.radians(turn)), math.cos(math.radians(turn)))
    for k in range(3):
        view.put("ponton", -61.0 - way[0] * 4.0 * k, -171.0 - way[1] * 4.0 * k, turn, k, level=0.05)
    view.put("ponton_bout", -61.0 - way[0] * 12.0, -171.0 - way[1] * 12.0, turn + 180, level=0.05, parts="lumiere")
    view.fire(-61.0 - way[0] * 12.0 + 0.8, -171.0 - way[1] * 12.0, 2.9, 6.0, 1.2)
    view.put("pirogue", -56.0, -180.0, 40, level=-0.02)
    view.put("pirogue", -67.0, -170.0, -68, sunk=0.0)
    # the houses, each looking downhill, its path down to the lane of its row
    lanes = []
    for r, row in enumerate(ROWS):
        lane = []
        for k, (x, z, tint) in enumerate(row):
            yaw = min(232.0, max(196.0, slope(x, z)[1])) + ((k + r) % 3 - 1) * 8
            view.clear(x, z, 10.0, 10.0)
            spots = house(view, x, z, yaw, tint, k + 2 * r)
            door = turned(x, z, yaw, spots["porte"][0], 3.3)
            foot = turned(x, z, yaw, spots["porte"][0], 4.6)
            path(view, (door, foot), k)
            lane.append(foot)
            if (k + r) % 2 == 0:
                sx, sy, sz, _ = spots["fumee"]
                view.smoke(*turned(x, z, yaw, sx, sz), sy)
        path(view, lane, r)
        lanes.append(lane)
    # the street from the fire up through the lanes
    path(view, ((-57.0, -154.0), lanes[0][0], lanes[1][1]), 3)
    # trees left standing behind and between
    for k, (x, z, what, size) in enumerate((
            (-66, -133, "palmier_a", 0.9), (-33, -160, "palmier_c", 1.0), (-28, -156, "palmier_b", 0.8),
            (-60, -110, "arbre_plage_a", 1.7), (-28, -130, "jungle_c", 0.9), (-58, -102, "jungle_b", 0.9),
            (-46, -104, "palmier_b", 0.9), (-34, -108, "jungle_d", 0.9), (-28, -118, "palmier_d", 1.1),
            (-40, -100, "jungle_a", 1.0), (-28, -142, "jungle_b", 1.1), (-91, -112, "jungle_a", 1.0),
            (-90, -106, "jungle_c", 0.9), (-84, -104, "jungle_d", 1.0), (-94, -120, "jungle_b", 1.0))):
        view.put(what, x, z, 37 * k, k, scale=size, sunk=0.3)
    # the work places, each by what it uses
    crew = 9 if people else 0
    work(view, "reserve_commune", -66.0, -154.0, 188, crew, 0)
    work(view, "abri_pecheur", -73.0, -167.0, 168, crew, 1)
    view.put("sechoir_poisson", -68.0, -165.0, 200)
    view.put("filets_sechage", -79.0, -165.0, 165)
    work(view, "poste_coupe", -83.0, -117.0, 160, crew, 3)
    view.put("tas_rondins", -87.0, -119.0, 70, 2)
    work(view, "carriere", -86.0, -143.0, 96, crew, 5)
    work(view, "four_argile", -73.0, -140.0, 190, crew, 2)
    work(view, "potager", -68.0, -127.0, 184, crew, 4)
    work(view, "enclos", -79.0, -130.0, 170, crew, 1)
    work(view, "poste_bati", -63.0, -117.0, 170, crew, 6)
    view.put("maison_pierre", -45.0, -110.0, 205, 2)
    view.put("fumoir", -77.0, -153.0, 150, lit="lumiere")
    stock(view, "fumoir", -77.0, -153.0, 150)
    spots = view.sockets("fumoir")
    if "fumee" in spots:
        view.smoke(*turned(-77.0, -153.0, 150, spots["fumee"][0], spots["fumee"][2]), spots["fumee"][1])
    view.put("fontaine_filtrante", -61.0, -122.0, 215)
    view.put("grand_arbre", -64.0, -101.0, 195)
    view.put("pendu_conque", *turned(-64.0, -101.0, 195, -1.36, 2.66), 195, level=ground(-64.0, -101.0) - 0.04 + 7.56)
    # the fire of the village
    view.put("grand_feu", -58.0, -156.5, 0, parts="lumiere braises", sunk=0.0)
    view.fire(-58.0, -156.5, 1.4, 14.0, 1.8)
    view.smoke(-58.0, -156.5, 2.4)
    view.put("tas_jarres", -55.5, -157.5, 0, 1)
    if not people:
        return
    for k, (x, z, yaw, clip, at, load) in enumerate((
            (-55.6, -157.9, -100, "assis", 0.2, ""), (-60.6, -157.3, 100, "assis", 0.6, ""),
            (-58.3, -159.5, 0, "repos", 0.4, ""), (-60.5, -155.0, 210, "porter", 0.3, "charge_jarre"),
            (-70.0, -159.0, 20, "porter", 0.55, "charge_poissons"), (-58.5, -146.0, 25, "marche", 0.2, ""),
            (-49.5, -133.0, 200, "marche", 0.6, ""), (-48.5, -121.0, 40, "porter", 0.4, "charge_briques"))):
        view.person(x, z, yaw, clip, at, k, tool=load, socket="charge")
    view.person(-61.8, -172.5, 20, "marche", 0.2, 5, level=0.55)
    for k, (x, z, yaw, clip) in enumerate(((-55.8, -159.1, 30, "course"), (-57.0, -147.0, 210, "saluer"))):
        view.person(x, z, yaw, clip, 0.25, k, who="enfant")


def v_village(view: View) -> None:
    village(view)
    view.camera((-65.7, 4.5, -181.0), (-50.0, 3.6, -136.0), 50)


def v_above(view: View) -> None:
    """The same village from the height of the camera flight that opens the age."""
    village(view)
    view.camera((-80.0, 30.0, -200.0), (-58.0, 2.0, -137.0), 50)


def v_workplaces(view: View) -> None:
    """The workplaces side by side, each with its pile and its people."""
    view.clear(-72.0, -135.0, 46.0, 50.0)
    for name, x, z, yaw, who in (("poste_coupe", -64.5, -142.0, 192, 0), ("poste_bati", -71.0, -143.0, 180, 2),
                                 ("abri_pecheur", -77.5, -141.5, 168, 4), ("reserve_commune", -63.0, -134.0, 195, 1),
                                 ("four_argile", -69.5, -135.0, 183, 3), ("potager", -74.5, -134.5, 178, 5),
                                 ("enclos", -81.0, -134.0, 165, 2), ("carriere", -71.5, -126.0, 180, 0)):
        work(view, name, x, z, yaw, who=who)
    view.camera((-71.0, 8.6, -153.0), (-71.2, 2.0, -137.0), 56)


def v_houses(view: View) -> None:
    """The house for all in its three tints, and in front its three building stages."""
    view.clear(-70.0, -142.0, 40.0, 40.0)
    for k in range(3):
        house(view, -61.0 - 7.6 * k, -138.0, 180 - 9 * (k - 1), k, (1, 2, 3)[k])
        view.put("maison_pierre", -60.6 - 7.8 * k, -148.5, 188 - 8 * k, k, sunk=0.08)
    view.person(-64.3, -150.6, 30, "frapper", 0.4, 0, tool="maillet")
    view.person(-72.4, -150.4, -40, "porter", 0.3, 1)
    view.camera((-68.6, 7.6, -162.0), (-68.6, 1.2, -143.0), 56)


def v_iron(view: View) -> None:
    """The end of the age: the seam in the cliff, the mine, the smelter and the forge, their fires lit."""
    view.clear(-74.0, -130.0, 44.0, 36.0)
    view.put("falaise_filon", -86.0, -122.0, 162, sunk=0.4)
    view.put("falaise_filon", -77.0, -119.5, 188, sunk=0.6)
    view.put("mine_fer", -83.0, -127.0, 165, lit="lumiere", sunk=0.1)
    view.put("fonderie", -75.0, -130.5, 178, lit="braises")
    view.put("forge", -67.0, -131.0, 196, parts="braises lumiere")
    view.fire(-76.1, -131.6, 0.9, 9.0, 2.4)
    view.fire(-68.1, -131.4, 1.7, 9.0, 2.6)
    view.fire(-66.1, -134.3, 1.3, 7.0, 1.6)
    view.fire(-81.9, -128.9, 1.7, 7.0, 1.6)
    for what, x, z, index in (("tas_minerai", -81.0, -131.5, 2), ("tas_lingots", -71.0, -134.0, 2), ("tas_bois", -63.0, -136.0, 2),
                              ("tas_toiles_voile", -72.8, -134.8, 2)):
        view.put(what, x, z, 30, index)
    for k, (x, z, yaw, clip, at) in enumerate(((-68.3, -135.4, 20, "frapper", 0.45), (-73.4, -133.6, -60, "porter", 0.3),
                                               (-80.6, -130.2, -150, "porter", 0.7))):
        view.person(x, z, yaw, clip, at, k, tool={0: "maillet", 1: "charge_charbon", 2: "charge_pierres"}[k],
                    socket="main_droite" if k == 0 else "charge")
    view.camera((-74.0, 3.5, -142.5), (-74.6, 4.3, -129.0), 58)


def wall_view(view: View, name: str, at: tuple, far: float = 2.9, side: float = 0.6, clip: str = "repos",
              who: tuple = (1.6, 0.9, 200), fov: float = 52.0) -> None:
    """Before the wall of a workplace (at: its middle, in the model's frame), from the eyes of who walks in."""
    x, z, yaw = -64.0, -142.0, 188.0
    view.clear(x, z, 22.0, 22.0)
    view.put(name, x, z, yaw, lit="lumiere" if name in ("fumoir", "four_argile") else "")
    stock(view, name, x, z, yaw)
    ex, ez = turned(x, z, yaw, at[0] + side, at[1] + far)
    tx, tz = turned(x, z, yaw, at[0], at[1])
    h = ground(x, z)
    view.camera((ex, h + 1.65, ez), (tx, h + 1.12, tz), fov)
    view.person(*turned(x, z, yaw, at[0] + who[0], at[1] + who[1]), yaw + who[2], clip, 0.3, 2)


def v_wall_builder(view: View) -> None:
    wall_view(view, "poste_bati", (0.0, -0.93), 3.2, 0.4, who=(1.75, 0.8, 215))


def v_wall_smokehouse(view: View) -> None:
    wall_view(view, "fumoir", (-3.25, -0.5), 2.7, -0.4, who=(-1.55, 0.6, 130))


def v_wall_forge(view: View) -> None:
    wall_view(view, "forge", (1.55, -2.1), 3.3, -0.6, who=(-1.9, 1.9, 140), fov=56.0)


def v_store(view: View) -> None:
    """The common store, full, seen as one comes to it, and someone bringing planks."""
    x, z, yaw = -64.0, -142.0, 188.0
    view.clear(x, z, 30.0, 30.0)
    work(view, "reserve_commune", x, z, yaw, 0)
    h = ground(x, z)
    for k, (dx, dz, turn, what) in enumerate(((-1.7, 3.6, 180, "charge_planches"), (2.4, 4.6, 215, "charge_rondin"),
                                              (0.9, 3.1, 150, "charge_jarre"))):
        view.person(*turned(x, z, yaw, dx, dz), yaw + turn, "porter", 0.25 + 0.3 * k, k + 1, tool=what, socket="charge")
    view.camera((*turned_y(x, z, yaw, -3.4, 10.4, h + 3.0),), (*turned_y(x, z, yaw, 0.2, 0.0, h + 1.0),), 52)


def turned_y(x: float, z: float, yaw: float, dx: float, dz: float, y: float) -> tuple:
    px, pz = turned(x, z, yaw, dx, dz)
    return px, y, pz


def v_carry(view: View) -> None:
    """Every load, carried: a line of people on their way to the store."""
    view.clear(-64.0, -142.0, 24.0, 16.0)
    loads = ("charge_rondin", "charge_planches", "charge_pierres", "charge_poissons", "charge_jarre", "charge_briques",
             "charge_feuilles", "charge_etais", "charge_rails")
    for k, what in enumerate(loads):
        x, z = -59.6 - 1.15 * k, -142.0 + 0.5 * (k % 2)
        view.person(x, z, 205, "porter", 0.11 * k, k, tool=what, socket="charge")
    h = ground(-64.0, -142.0)
    view.camera((-64.2, h + 1.7, -149.6), (-64.2, h + 0.95, -141.8), 50)


def v_gallery(view: View) -> None:
    """Two lengths of gallery and the face, the wagon on its rails, from the mouth."""
    x, z = -64.0, -142.0
    view.clear(x, z, 16.0, 26.0)
    h = ground(x, z)
    level = h + 0.06
    for k in range(2):
        view.put("galerie", x, z - 3.0 * k, 0, 0, level=level, lit="lumiere")
    view.put("galerie", x, z - 6.0, 0, 1, level=level)
    view.put("wagonnet_bois", x, z - 2.5, 0, level=level + 0.12)
    view.put("tas_minerai", x, z - 2.5, 0, 0, level=level + 0.36)
    for k in range(2):
        view.entities.append({"components": {
            "transform3d.Position": {"x": x - 0.6, "y": level + 1.6, "z": z - 0.5 - 3.0 * k},
            "light3d.PointLight": {"radius": 5.0, "red": 255, "green": 160, "blue": 80, "intensity": 2.0}}})
    view.person(x + 0.35, z - 5.2, 185, "frapper", 0.4, 1, level=level, tool="pioche")
    view.person(x - 1.0, z + 0.5, 165, "porter", 0.3, 3, level=level, tool="charge_etais", socket="charge")
    view.camera((x + 0.25, level + 1.6, z + 2.6), (x - 0.1, level + 0.95, z - 4.0), 56)


# ---------------------------------------------------------------------- what is held, in first person
def on_the_beach(view: View) -> None:
    village(view, people=False)
    view.camera((-64.0, ground(-64.0, -163.0) + 1.65, -163.0), (-52.0, 3.2, -141.0), 62)


RIGHT, TURN = (0.295, -0.386, -0.695), (10.0, -5.0, -1.0)
LEFT_HAND = (-0.27, -0.27, -0.62)


def held_view(tool: str, load: str, load_scale: float, load_index: int = 0, right_load: str = "", right_scale: float = 1.0,
              turn: tuple = TURN, at: tuple = RIGHT):
    def build(view: View) -> None:
        on_the_beach(view)
        if tool:
            view.view_model(tool, at, turn, 0.67)
        else:
            view.view_model("main_porte", (-LEFT_HAND[0], LEFT_HAND[1], LEFT_HAND[2]), (14.0, 6.0, 0.0), 1.0, 0, right_load,
                            right_scale)
        if load:
            view.view_model("main_porte", LEFT_HAND, (-14.0, 6.0, 0.0), 1.0, 1, load, load_scale, load_index)

    return build


VIEWS = {
    "village": (v_village, "golden", -20.0),
    "village_haut": (v_above, "golden", -20.0),
    "ateliers": (v_workplaces, "golden", -28.0),
    "maisons": (v_houses, "golden", -30.0),
    "fer": (v_iron, "dusk", None),
    "mur_batisseur": (v_wall_builder, "golden", -20.0),
    "mur_fumoir": (v_wall_smokehouse, "golden", -20.0),
    "mur_forge": (v_wall_forge, "golden", -20.0),
    "reserve": (v_store, "golden", -20.0),
    "portage": (v_carry, "golden", -20.0),
    "galerie": (v_gallery, "golden", -20.0),
    "main_beche": (held_view("beche_vue", "brique", 0.55, turn=(52.0, -14.0, -4.0)), "golden", -20.0),
    "main_hache": (held_view("hache_fer_vue", "", 1.0, turn=(28.0, -8.0, -2.0)), "golden", -20.0),
    "main_jarre": (held_view("jarre_vue", "brique", 0.55, turn=(8.0, 4.0, 0.0), at=(0.25, -0.24, -0.72)), "golden", -20.0),
    "main_conque": (held_view("conque_vue", "", 1.0, at=(0.22, -0.19, -0.7)), "golden", -20.0),
}
# What was reworked, side by side in one picture and in the same places before and after:
# name: ([(model, variant, x from the middle)], camera height, camera distance)
GROUPS = {"tas": ((("tas_vivres", 2, -4.0), ("tas_poisson", 2, -2.0), ("tas_argile", 2, 0.0), ("tas_minerai", 2, 2.0),
                   ("fruits", 0, 3.6)), 2.8, 5.8, 0.5),
          "maison": ((("maison_pierre", 3, 0.0),), 2.4, 8.4, 1.5),
          "batiments": ((("reserve_commune", 0, -12.5), ("abri_pecheur", 0, -6.3), ("forge", 0, 0.0), ("fonderie", 0, 6.3),
                         ("mine_fer", 0, 12.5)), 8.6, 19.5, 1.4)}


def together(group: str, prefix: str):
    def build(view: View) -> None:
        things, height, far, aim = GROUPS[group]
        view.clear(-72.0, -142.0, 50.0, 40.0)
        for name, index, x in things:
            view.put(prefix + name, -72.0 + x, -142.0, 180, index, parts="braises lumiere" if name in ("forge", "mine_fer") else "")
        h = ground(-72.0, -142.0)
        view.camera((-72.0, h + height, -142.0 - far), (-72.0, h + aim, -142.0), 52)

    return build


def manifest(folder: Path, prefix: str = "") -> dict:
    models = json.loads((folder / "models.json").read_text(encoding="utf-8"))["models"]
    out = {}
    for model in models:
        if prefix:
            model = json.loads(json.dumps(model))
            for variant in model["variants"]:
                for f in variant["files"]:
                    f["file"] = prefix + f["file"]
        out[prefix + model["name"]] = model
    return out


def write(out: Path, before: Path | None) -> None:
    for folder in ("scenes", "models", "grids"):
        (out / folder).mkdir(parents=True, exist_ok=True)
    models = manifest(MODELS)
    scenes = {name: entry for name, entry in VIEWS.items()}
    if before:
        models.update(manifest(before, "avant_"))
        for group in GROUPS:
            for prefix, when in (("avant_", "avant"), ("", "apres")):
                scenes[f"{when}_{group}"] = (together(group, prefix), "golden", -24.0)
    files: set[str] = set()
    for name, (build, light, sun_yaw) in scenes.items():
        view = View(models, light, sun_yaw)
        build(view)
        files |= view.files
        (out / f"scenes/{name}.json").write_text(
            json.dumps({"schema_version": 1, "name": name, "entities": view.entities}), encoding="utf-8")
    # what grows on the island
    all_models = manifest(MODELS)
    for entity in ISLAND:
        choice = components(entity).get("scatter3d.Choice")
        if choice:
            for variant in all_models.get(choice["model"], {}).get("variants", []):
                files.update(f["file"] for f in variant["files"])
            if choice["model"] not in all_models:
                files.update(p.name for p in MODELS.glob(choice["model"] + "*.glb"))
                files.update(f"nature/{p.name}" for p in MODELS.glob("nature/" + choice["model"] + "*.glb"))
    for file in sorted(files):
        source = before / file.removeprefix("avant_") if file.startswith("avant_") else MODELS / file
        target = out / "models" / file
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    for grid in SETTINGS["grids"]:
        shutil.copyfile(GAME / grid, out / grid)
    lists = json.loads(json.dumps(SETTINGS["lists"]))
    lists["model_part"] = sorted(set(lists["model_part"]) | set(PARTS_MORE))
    game = {"schema_version": 1, "name": "vues_ilot", "title": "Vues d'Îlot",
            "description": "The models of age 1 on the island.", "window": {"width": 1600, "height": 900},
            "simulation": {"tick_rate": 60, "seed": 1},
            "modules": ["transform2d", "transform3d", "tag", "mesh3d", "model3d", "camera3d", "light3d", "terrain3d",
                        "water3d", "scatter3d", "wind3d", "postfx", "particles3d"],
            "lists": lists, "input": "input.json", "grids": SETTINGS["grids"],
            "models": [f"models/{file}" for file in sorted(files)],
            "scenes": [f"scenes/{name}.json" for name in scenes], "start_scene": "village"}
    (out / "game.json").write_text(json.dumps(game, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "input.json").write_text(json.dumps({"schema_version": 1, "bindings": []}), encoding="utf-8")
    print(f"{out}: {len(files)} models, {len(scenes)} scenes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=ROOT / "build/vues-ilot")
    parser.add_argument("--before", type=Path, help="an older models folder, for the before/after scenes")
    args = parser.parse_args()
    write(args.out, args.before)
