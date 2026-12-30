"""Writes a small game that shows the models of Ilot in the engine (model3d, ADR 0017), to compare
them with the preview and to measure the drawing.

    python3 games/ilot/tools/models/make_showcase.py          # writes build/vitrine-ilot
    geplay build/vitrine-ilot/game.json --scenario rue
    geplay build/vitrine-ilot/game.json --scenario mille --stats --no-vsync

Scenes: 'rue', a street of age 3 at eye level in the evening, and 'place', the square at its end; 'ages', the buildings of every age
side by side; 'plage' and 'mains', age 0 and what is held in hand; 'navigateurs' and 'vapeur', ages 4 and 5 at eye level;
'oeuvres', the works that end them; 'village', 'chantiers', 'pierre_bois', 'fer' and 'forge' (also _a, _b, _c),
what age 1 builds; 'hameau', 'pres', 'epaves', 'hauteurs', 'reserves' and 'filet', age 1; 'lagon', 'lancer' and
'remonter', the cast net; 'maison', 'macons', 'demontage', 'marmites' and 'gourde', the end of
age 0; 'roc', the rock to break; 'broche', the spit and
its fish; 'jeunes', the palm that is felled; 'pierres', gravel, stone and rock; 'poignes', 'poigne_maillet' and 'poigne_canne', the hands on
their handles; 'en_main' (also _droite, _gauche), the hatchet where the game holds it;
'sac', the bag of what one carried, near and far; 'allures', the gaits
of the islanders; 'feuilles_soir' (both ways) and 'feuilles_midi', the light through the leaves; 'cent', 'mille' and 'mille_lod1', 120 or 960 buildings at once. Standard library only.
"""

from __future__ import annotations

import argparse
import math
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
MODELS = ROOT / "games/ilot/models"
PARTS = ["lumieres", "lumiere", "rames_rangees", "degats", "reparation", "eau", "bouillons", "porte"]

# The light of the concept images (the presets of the preview), in the engine's units: three.js
# divides a light by pi, the engine does not.
LIGHTS = {
    "soir": {"sky": ((96, 138, 190), (232, 186, 150)), "yaw": 320, "elevation": 14, "sun": (255, 184, 119),
             "intensity": 1.15, "ambient": (118, 136, 162), "ground": (104, 84, 60), "fog": (217, 180, 142),
             "exposure": 0.55, "earth": (143, 160, 80)},
    "jour": {"sky": ((110, 156, 212), (214, 212, 208)), "yaw": 320, "elevation": 32, "sun": (255, 222, 188),
             "intensity": 1.05, "ambient": (136, 154, 180), "ground": (116, 98, 72), "fog": (214, 208, 198),
             "exposure": 0.52, "earth": (184, 168, 124)},
}


# The same day with the sun behind whoever looks, to judge a shape.
LIGHTS["face"] = {**LIGHTS["jour"], "yaw": 140}


# the stone house of the village in its three tints: (model, variant)
HOUSES = (("maison_pierre", 3), ("maison_pierre_teinte", 0), ("maison_pierre_teinte", 1))

class Showcase:
    def __init__(self):
        manifest = json.loads((MODELS / "models.json").read_text(encoding="utf-8"))
        self.models = {m["name"]: m for m in manifest["models"]}
        self.files: set[str] = set()
        self.entities: list = []

    def variant(self, name: str, index: int = 0) -> dict:
        variants = self.models[name]["variants"]
        return variants[index % len(variants)]

    def size(self, name: str, index: int = 0):
        v = self.variant(name, index)
        return [v["max"][k] - v["min"][k] for k in range(3)]

    def add(self, components: dict, name: str | None = None) -> None:
        self.entities.append({"name": name, "components": components} if name else {"components": components})

    def place(self, name: str, x: float, z: float, yaw: float = 0.0, index: int = 0, y: float = 0.0,
              lit: bool = False, lod: int = 0, vary: float = 0.0, hide: str = "", held: str | tuple = "") -> None:
        files = self.variant(name, index)["files"]
        file = files[min(lod, len(files) - 1)]["file"]
        self.files.add(file)
        components = {"transform3d.Position": {"x": round(x, 2), "y": round(y, 2), "z": round(z, 2)},
                      "model3d.Model": {"model": file.removesuffix(".glb"), "vary": vary},
                      "model3d.Switch": {"on": lit, "part": PARTS[0], "part2": PARTS[1]}}
        if hide:
            components["model3d.Switch"] = {"on": True, "off": hide}
        if held:
            names = (held,) if isinstance(held, str) else held
            components["model3d.Switch"] = {"on": False, **dict(zip(("part", "part2"), names))}
        if yaw:
            components["transform3d.Rotation"] = {"yaw": yaw}
        self.add(components)

    def world(self, light: str, eye, target, fov: float = 60.0, far: float = 900.0) -> None:
        p = LIGHTS[light]
        rgb = lambda prefix, c: {f"{prefix}red": c[0], f"{prefix}green": c[1], f"{prefix}blue": c[2]}
        self.add({"light3d.Sky": {**rgb("top_", p["sky"][0]), **rgb("horizon_", p["sky"][1]), "clouds": 0.35},
                  "light3d.Sun": {"yaw": p["yaw"], "elevation": p["elevation"], **rgb("", p["sun"]),
                                  "intensity": p["intensity"], **rgb("ambient_", p["ambient"]),
                                  **rgb("ground_", p["ground"]), "disc": 1.0, "shadows": True},
                  "light3d.Fog": {**rgb("", p["fog"]), "start": 60, "end": 500, "sky": False}}, "sky")
        self.add({"transform3d.Position": {"x": eye[0], "y": eye[1], "z": eye[2]},
                  "camera3d.Camera": {"fov": fov, "near_clip": 0.1, "far_clip": far},
                  "camera3d.LookAt": {"x": target[0], "y": target[1], "z": target[2]},
                  "postfx.Effects": {"film": True, "exposure": p["exposure"] + 0.25, "bloom": 0.35, "bloom_threshold": 0.9,
                                     "lift_red": 5, "lift_green": 8, "lift_blue": 13, "gain_red": 1.04,
                                     "gain_blue": 0.95, "saturation": 1.08, "contrast": 1.05,
                                     "vignette": 0.18}}, "camera")
        self.add({"transform3d.Position": {"x": 0, "y": -0.52, "z": 0},
                  "mesh3d.Box": {"width": 900, "height": 1, "depth": 900},
                  "mesh3d.Material": dict(zip(("red", "green", "blue"), p["earth"]))})

    # ------------------------------------------------------------------ the scenes
    def street(self, eye=(0.9, 1.7, 3.0), target=(-0.3, 3.2, -18.0), fov: float = 68) -> None:
        """A street of age 3: houses on both sides, the fountain, the bank at its end."""
        self.world("soir", eye, target, fov=fov)
        for k in range(10):  # an 8 m street: a kerb on each outer side
            for x, yaw in ((-2.0, -90), (2.0, 90)):
                self.place("rue_pavee", x, 2.0 - 4.0 * k, yaw, index=2, y=-0.02)
        for row in range(5):  # the square around the fountain
            for column in range(6):
                x = -10.0 + 4.0 * column
                if abs(x) > 4.0 and row < 4:
                    self.place("rue_pavee", x, -30.0 - 4.0 * row, index=3, y=-0.02)
        left = [("maison_3", 0), ("taverne", 0), ("maison_3", 2), ("orfevre", 0), ("maison_3", 1)]
        right = [("maison_3", 1), ("maison_3", 2), ("frappe", 0), ("maison_3", 0), ("entrepot", 0)]
        for side, row, yaw in ((-1, left, 90), (1, right, -90)):
            z = 0.0
            for name, index in row:
                width, _, depth = self.size(name, index)
                z -= width / 2
                self.place(name, side * (4.4 + depth / 2), z, yaw, index, lit=True)
                if name != "maison_3":
                    self.add({"transform3d.Position": {"x": side * 3.7, "y": 2.4, "z": round(z, 2)},
                              "light3d.PointLight": {"radius": 6, "red": 255, "green": 168, "blue": 88,
                                                     "intensity": 0.9}})
                z -= width / 2 + 0.25
        self.place("fontaine", 0.0, -33.0, lit=True)
        self.place("banque", 0.0, -50.0, lit=True)
        self.place("mairie", -15.0, -41.0, 35, lit=True)
        self.place("halle", 15.0, -40.0, -35, lit=True)
        for k, (x, z, yaw) in enumerate(((-3.0, -28.5, 70), (3.1, -29.5, -70), (-3.6, -37.0, 110), (3.8, -36.0, -110))):
            self.place("etal", x, z, yaw, index=k)
        self.place("statue", -5.5, -35.0, 40, lit=True)
        self.place("charrette", 2.4, -9.0, 12, index=1)
        for k, (who, x, z, yaw) in enumerate((("habitant", -1.7, -6.5, 150), ("habitant", 0.4, -12.0, 0),
                                              ("enfant", 1.1, -11.6, -20), ("habitant", -2.6, -17.0, 90),
                                              ("habitant", 2.2, -30.5, -60), ("maelle", -0.9, -24.0, 20))):
            self.place(who, x, z, yaw, index=k, y=0.07)

    def navigators(self) -> None:
        """The square of age 4 before the palace, at eye level."""
        self.world("jour", (7.0, 1.7, 4.0), (-2.0, 5.0, -24.0), fov=66)
        for row in range(7):
            for column in range(6):
                self.place("rue_pavee", -10.0 + 4.0 * column, 2.0 - 4.0 * row, index=3, y=-0.02)
        self.place("palais", 0.0, -34.0)
        for k, (x, z) in enumerate(((-7.0, -9.0), (7.0, -12.0), (-7.0, -17.0), (7.0, -20.0))):
            self.place("jardin", x, z, index=k)
        self.place("theatre", -20.0, -16.0, 70)
        self.place("universite", 21.0, -18.0, -70)
        self.place("bibliotheque", -22.0, -34.0, 40)
        self.place("comptoir", 20.0, 0.0, -100)
        self.place("statue", 0.0, -16.0)
        self.place("ballon_captif", 17.0, -40.0)
        for k, (who, x, z, yaw) in enumerate((("habitant", -1.5, -7.0, 20), ("habitant", 2.0, -11.0, 190),
                                              ("enfant", 2.6, -11.3, 150), ("habitant", -4.0, -14.0, 100),
                                              ("joss", 4.5, -6.0, -40))):
            self.place(who, x, z, yaw, index=k, y=0.07)

    def steam(self) -> None:
        """The station of age 5 with its train, the workers' houses and the steelworks."""
        self.world("jour", (10.0, 2.2, 15.0), (-3.0, 3.0, 0.0), fov=66)
        track, rail_top = 4.9, 0.22
        for k in range(-7, 8):
            self.place("rail", 4.0 * k, track, 90)
        engine = 1.0
        self.place("locomotive", engine, track, 90, y=rail_top)
        for k, kind in enumerate((0, 1, 2)):
            self.place("wagon", engine - 5.2 - 4.0 * k, track, 90, index=kind, y=rail_top)
        self.place("gare", -2.0, 0.0, lit=False)
        self.place("cite_ouvriere", -20.0, 12.0, 100)
        self.place("cite_ouvriere", -24.0, -4.0, 80, index=1)
        self.place("acierie", 17.0, -10.0, -25)
        self.place("usine_textile", -12.0, -20.0)
        self.place("mine_charbon", 30.0, 2.0, -60)
        for x in (-12.0, -2.0, 8.0, 18.0):
            self.place("reverbere", x, track + 2.6)
        for x in (11.0, 21.0, 31.0):
            self.place("telegraphe", x, track - 2.0, 90)
        for k, (x, z, yaw) in enumerate(((-4.0, 2.4, 0), (-3.2, 2.7, -70), (3.0, 1.6, 30))):
            self.place("habitant", x, z, yaw, index=k + 2, y=0.42)

    def works(self) -> None:
        """The works that end ages 4 and 5, the bridges between two dykes, the trawler and the airship."""
        self.world("jour", (2.0, 5.0, 30.0), (-1.0, 6.0, 0.0), fov=68)
        self.place("arsenal", -20.0, -6.0, 25)
        self.place("exposition", 16.0, -18.0, -15)
        for k, x in enumerate((-12.0, -4.0, 4.0, 12.0)):
            self.place("pont", x, 13.0)
        self.place("pont", 20.0, 13.0, index=1)
        self.place("digue", -20.0, 13.55)
        self.place("chalutier", -2.0, 20.0, 80, y=-0.9)
        self.place("dirigeable", -4.0, -6.0, 70, y=13.0)
        for k, name in enumerate(("toile", "cordages", "livres", "tabac", "sucre", "porcelaine", "cartes", "credits")):
            self.place(name, -5.6 + 1.6 * k, 24.0)

    def beach(self) -> None:
        """Age 0 at eye level: the wreck, the camp, the hut being built, the three states of the rowboat."""
        self.world("jour", (0.0, 1.7, 9.0), (-0.5, 0.9, -3.0), fov=68)
        self.place("epave", -12.0, -16.0, 55)
        for k, x in enumerate((3.5, 9.0, 14.5)):
            self.place("cabane", x, -9.0 - 1.5 * k, -20, index=k)
        self.place("abri_palmes", -5.0, -6.0, 30)
        self.place("feu_de_camp", -0.9, 4.9, lit=False)
        self.place("sechoir_poisson", -5.5, -1.0, 70)
        for k, name in enumerate(("barque_a", "barque_b", "barque")):
            self.place(name, -3.2 + 2.4 * k, 2.2, 8)
        self.place("palmier", 7.5, -2.0, index=0)
        self.place("palmier_entaille_a", 5.4, 1.6)
        self.place("palmier_entaille_b", 6.8, 0.2)
        self.place("palmier_souche", 4.8, 3.6)
        self.place("palmier_tronc_couche", 3.0, -4.0, 15)
        self.place("buches", 3.4, 4.4, 20)
        self.place("buches", 4.6, 5.0, -50, index=1)
        self.place("barque_epave_planche", -3.6, 4.4, 30)
        self.place("debris", -5.0, 3.0, index=2)
        self.place("coffre", -3.4, -3.2, 40)
        self.place("panier", -2.6, -2.8, index=0)
        self.place("maelle", -0.8, 0.0, 160)
        self.place("joss", 1.6, -0.6, 200)
        self.place("matelot", 2.7, 0.3, 170)

    def home(self) -> None:
        """The end of age 0: the stone house among what the camp has built."""
        self.world("soir", (3.2, 1.75, 10.5), (-0.4, 1.3, 0.0), fov=62)
        self.place("maison_pierre", 0.0, 0.0, index=3, held="eau")
        self.place("cabane", -7.8, -1.5, 30, index=2)
        self.place("feu_de_camp", 3.9, 4.2, lit=True)
        self.place("marmite", 3.9, 4.2)
        self.place("sechoir_poisson", 6.0, -0.2, -55)
        self.place("recuperateur_pluie", -4.0, 1.6)
        self.place("tas_pierres", 4.6, -2.4, index=1)
        self.place("tas_planches", -2.6, 4.4, 25, index=2)
        self.place("gourde", 1.55, 2.4, y=0.455)
        self.place("maelle", -1.7, 3.0, 25)

    def masons(self) -> None:
        """The four stages of the stone house, and the reserves in their sizes."""
        self.world("jour", (0.0, 5.5, 15.5), (0.0, 0.6, 0.0), fov=64)
        for k in range(4):
            self.place("maison_pierre", -10.5 + 7.0 * k, -1.0, 12, index=k)
        for k in range(3):
            self.place("tas_pierres", -7.0 + 2.2 * k, 5.6, index=k)
            self.place("tas_planches", 2.0 + 2.6 * k, 5.6, 15, index=k)

    def dismantling(self) -> None:
        """The wreck as it is taken apart."""
        self.world("jour", (0.0, 19.0, 31.0), (0.0, 0.0, -1.0), fov=60)
        for name, x, z in (("epave", -11.5, -9.0), ("epave_sans_bordage", 11.5, -9.0),
                           ("epave_sans_pont", -11.5, 8.0), ("epave_quille", 11.5, 8.0)):
            self.place(name, x, z)

    def pots(self) -> None:
        """The pot empty, full and boiling."""
        self.world("jour", (0.0, 1.75, 3.6), (0.0, 0.55, 0.0), fov=60)
        for x, hidden in ((-1.9, ("eau", "bouillons")), (0.0, "bouillons"), (1.9, "")):
            self.place("feu_de_camp", x, 0.0, lit=x > -1.0)
            self.place("marmite", x, 0.0, held=hidden)
        self.place("gourde", 0.95, 0.9)

    def leaves(self, light: str, side: float) -> None:
        """Palms and trees from one side or the other, to judge the light through their leaves."""
        self.world(light, (0.0, 1.7, 13.0 * side), (0.0, 3.0, 0.0), fov=68)
        for k, x in enumerate((-7.5, -2.5, 3.0, 8.0)):
            self.place("palmier", x, -1.5 * (k % 2), index=k)
        self.place("arbre_plage", -5.0, 1.0)
        for k, (name, x) in enumerate((("buisson", -1.5), ("fougere", 1.0), ("palmier_jeune", 5.0))):
            self.place(name, x, 3.0 * side, index=k)

    def spit(self) -> None:
        """The spit over the fire, a raw and a golden fish on it; beside it, a burnt one and a golden one."""
        self.world("jour", (0.0, 1.55, 2.5), (0.0, 0.75, 0.0), fov=55)
        for x, fishes in ((-1.15, ("dorade_broche_crue", "dorade_broche_doree")),
                          (1.15, ("dorade_broche_brulee", "dorade_broche_doree"))):
            self.place("feu_de_camp", x, 0.0)
            self.place("broche", x, 0.0)
            for place, name in zip((-0.25, 0.25), fishes):
                self.place(name, x + place, 0.0, y=0.915)

    def young(self) -> None:
        """The great palms as the game scales them and the young one that is felled, with its states,
        its stump and its log; a person beside them."""
        self.world("jour", (0.0, 1.7, 9.5), (0.0, 3.0, 0.0), fov=62)
        self.place("palmier", -5.4, -1.0, index=0)
        for k, name in enumerate(("jeune_cocotier", "jeune_cocotier_entaille_a", "jeune_cocotier_entaille_b")):
            self.place(name, -1.6 + 1.9 * k, 0.0, -35)
        self.place("jeune_cocotier_souche", 4.4, 0.5)
        self.place("jeune_cocotier_rondin", 5.3, 0.8, y=0.55)
        self.place("palmier_jeune", 6.4, -1.5)
        self.place("maelle", -2.8, 1.0, 20)

    def bag(self) -> None:
        """The bag left where one fainted: close by, and ten and twenty metres away, some among bushes."""
        self.world("jour", (0.0, 1.7, 2.6), (0.0, 0.3, -2.0), fov=62)
        self.place("sac_affaires", -0.9, 0.2, 20)
        self.place("maelle", -2.0, -0.4, 20)
        self.place("sac_affaires", 2.0, -18.0, -30)
        self.place("sac_affaires", -3.5, -10.0, 60)
        for k, (x, z) in enumerate(((-4.4, -9.4), (-2.6, -10.8), (-4.0, -11.4), (-2.4, -9.0))):
            self.place(("buisson", "fougere")[k % 2], x, z, 70 * k)

    def pebbles(self) -> None:
        """The gravel of the scenery, the stone that is picked up, and a rock of the shore."""
        self.world("jour", (0.0, 1.6, -1.9), (0.0, 0.0, 0.0), fov=55)
        for k in range(3):
            self.place("galets", -1.1 + 0.55 * k, -0.2, index=k)
            self.place("caillou", 0.45 + 0.3 * k, 0.1 * (k % 2), 40 * k, index=k)
        self.place("rocher", 0.0, 1.6)

    def gaits(self) -> None:
        """The walk, the run and the carrying step, seen from the side at eight moments each."""
        self.world("jour", (0.0, 4.6, 9.4), (0.0, 0.4, -0.6), fov=50)
        for row, (clip, duration) in enumerate((("marche", 1.0), ("porter", 1.1), ("course", 0.64))):
            for k in range(8):
                x, z = -5.6 + 1.6 * k, 2.6 - 3.4 * row
                self.place("maelle", x, z, 90)
                self.entities[-1]["components"]["model3d.Pose"] = {"animation": clip, "time": round(duration * k / 8, 4)}

    def quarry(self) -> None:
        """The rock to break in its three states, a person and a shore rock beside it."""
        self.world("jour", (0.0, 1.7, 4.6), (0.0, 0.4, 0.0), fov=58)
        for k, name in enumerate(("roc", "roc_fendu", "roc_eclats")):
            self.place(name, -1.9 + 1.9 * k, 0.0, 10)
        self.place("rocher", 3.4, -1.8)
        self.place("maelle", -3.3, -0.4, 20)

    def seat(self, boat: str, z: float = -0.62, at=(0.0, 0.35, 1.6), fov: float = 75) -> None:
        """A rowboat seen by who sits in it, and Maelle's raft ahead."""
        self.world("jour", (0.0, 1.17, z), (at[0], at[1], z + at[2]), fov=fov)
        oars = boat == "barque"
        self.place(boat, 0.0, 0.0, 0, hide="rames_rangees" if oars else "")
        for name, x, turn in (("rame_vue_g", 0.738, -28), ("rame_vue_d", -0.738, 208)) if oars else ():
            self.place(name, x, -0.14, turn, y=0.696)
        self.place("radeau", 0.6, 5.2, 25)

    def raft(self) -> None:
        """Maelle's raft seen from the boat coming alongside."""
        self.world("jour", (0.0, 1.17, 3.3), (0.0, 0.4, 0.0), fov=65)
        self.place("radeau", 0.0, 0.0, 25)

    def hamlet(self) -> None:
        """Age 1: the hamlet around its fire, seen from a little above."""
        self.world("jour", (3.0, 4.2, 11.0), (-1.0, 0.8, -3.0), fov=68)
        for k, (x, z, yaw) in enumerate(((-7.5, -8.5, 25), (-2.0, -11.0, 0), (4.0, -10.5, -15))):
            name, index = HOUSES[k]
            self.place(name, x, z, yaw, index=index)
        self.place("fumoir", -5.0, -2.8, 25, lit=True)
        self.place("four_argile", 0.6, -4.5, -10, lit=True)
        self.place("potager", 5.2, -2.0, -12)
        self.place("potager_b", 9.0, -3.0, -12)
        self.place("potager_a", 8.2, -6.5, -12)
        self.place("enclos", -11.0, 0.5, 35)
        self.place("chevre", -11.5, 0.0, 70)
        self.place("chevre_broute", -10.0, 1.2, -40, index=1)
        self.place("chevre", -8.0, 3.6, 150, index=1)
        for k in range(5):
            self.place("chemin", 1.6 - 0.25 * k, 6.0 - 2.0 * k, 8, index=k)
        self.place("feu_de_camp", -1.6, 0.4, lit=True)
        self.place("filets_sechage", 5.6, 2.8, -35)

    def closer(self) -> None:
        """The smokehouse, the oven and the goats from a walker's eye."""
        self.world("jour", (0.0, 1.65, 4.6), (-0.3, 0.8, 0.0), fov=62)
        self.place("fumoir", -2.6, -0.6, 25, lit=True)
        self.place("four_argile", 1.5, -0.3, -20, lit=True)
        self.place("chevre", -0.5, 1.6, 55)
        self.place("chevre_broute", 0.6, 2.2, -65, index=1)

    def wrecks(self) -> None:
        """The three wrecks of the north coast, as found in front and repaired behind."""
        self.world("jour", (0.0, 7.0, 15.0), (0.0, 0.3, -3.0), fov=64)
        for k, x in enumerate((-8.5, 0.5, 8.5)):
            self.place(f"epave_nord_{k + 1}", x, 2.0, 62, held="reparation")
            self.place(f"epave_nord_{k + 1}", x, -8.5, 62, hide="degats")

    def heights(self) -> None:
        """The great tree, the stone circle and the ore vein."""
        self.world("jour", (1.0, 4.0, 17.0), (0.0, 3.6, -2.0), fov=70)
        self.place("grand_arbre", -6.5, -4.0, 20)
        self.place("cercle_pierres", 4.5, 0.5, 10)
        self.place("cercle_pierres_a", 12.0, -9.0, -20)
        self.place("filon", 8.5, 5.5, -30)
        self.place("chevre", 1.0, 6.5, 40)
        self.place("habitant", -4.4, 1.0, 20, index=1)

    def village(self) -> None:
        """The stone houses of families around the common store and its heaps."""
        self.world("soir", (1.5, 4.6, 13.5), (0.0, 0.9, -2.0), fov=62)
        for k, (x, z, yaw) in enumerate(((-9.0, -4.5, 30), (-3.4, -8.0, 8), (3.6, -8.4, -10), (9.4, -4.2, -35))):
            name, index = HOUSES[k % 3]
            self.place(name, x, z, yaw, index=index, lit=True)
        self.place("maison_pierre_teinte", -10.5, 3.0, 60, index=1, lit=True)
        self.place("reserve_commune", 1.0, -0.6, 0)
        for name, index, x in (("tas_bois", 2, -1.05), ("tas_vivres", 2, 1.0), ("tas_poisson", 2, 3.05)):
            self.place(name, x, -0.75, 90 if name == "tas_bois" else 0, index=index, y=0.28)
        self.place("tas_argile", 5.3, -0.4, 0, index=1)
        self.place("tas_pierres", 6.8, 1.6, 0, index=2)
        self.place("tas_planches", -4.2, 1.8, 70, index=1)
        for k in range(4):
            self.place("chemin", 1.0, 2.6 + 2.0 * k)
        self.place("chemin_croisee", 1.0, 10.6)
        self.place("chemin_coude", 3.0, 10.6, 180)
        for k, x in enumerate((-9.0, -6.0, 9.0, 12.0)):
            self.place("palissade", x, -13.0, 0, index=k)
        self.place("palissade_porte", -3.0, -13.0)
        for k, (x, z) in enumerate(((7.5, 4.5), (8.6, 5.6), (9.8, 4.4))):
            self.place("pousse", x, z, 0, index=k)
        self.place("habitant", 0.2, 3.0, 20, index=2)
        self.place("habitant", 2.6, 1.4, -40, index=4)

    def sites(self) -> None:
        """Every building site of age 1, a row each, from the stakes to the finished thing."""
        for k in range(4):
            self.place("maison_pierre", -13.5 + 8.6 * k, 8.0, 20, index=k)
        rows = (("fumoir", 2), ("four_argile", 2), ("reserve_commune", 2))
        for r, (name, stages) in enumerate(rows):
            z = -8.0 * r
            for k in range(stages):
                self.place(f"{name}_chantier", -13.5 + 8.6 * k, z, 20, index=k)
            self.place(name, -13.5 + 8.6 * stages, z, 20)
        self.world("face", (6.0, 17.0, 16.0), (-1.0, 0.0, -13.0), fov=58)

    def works_of_stone(self) -> None:
        """Quarry, sawing yard, fisher's shelter, pen and canoe."""
        self.world("face", (0.0, 4.2, 11.0), (0.0, 0.7, -1.0), fov=66)
        self.place("carriere", -7.5, -3.5, 25)
        self.place("poste_coupe", -0.8, -2.2, 0)
        self.place("abri_pecheur", 6.4, -2.6, -20)
        self.place("pirogue", 7.2, 2.6, 70)
        self.place("pirogue_chantier", -6.4, 2.8, -60, index=1)
        self.place("tas_pierres", -4.0, 0.2, 0, index=1)
        self.place("tas_bois", 2.0, 0.6, 40, index=1)
        self.place("habitant", -5.6, -0.6, 160, index=1)
        self.place("habitant", -0.6, -0.8, 190, index=3)

    def iron(self) -> None:
        """The seam in the cliff, the mine and the furnace."""
        self.world("face", (-1.0, 4.4, 15.5), (0.0, 1.6, -2.0), fov=66)
        self.place("falaise_filon", -10.0, -5.0, 22)
        self.place("mine_fer", 0.0, -4.0, 0, lit=True)
        self.place("fonderie", 9.0, -1.5, -22)
        self.place("tas_minerai", -2.6, 0.4, 0, index=2)
        self.place("tas_lingots", 6.2, 1.8, 30, index=2)
        self.place("habitant", 0.9, -1.4, 200, index=0)

    def smithy(self, stage: int = -1) -> None:
        """The forge close up, finished or going up."""
        self.world("soir" if stage < 0 else "face", (3.2, 2.7, 8.6), (-0.2, 1.7, 0.0), fov=62)
        if stage < 0:
            self.place("forge", 0.0, 0.0, 0, lit=True)
            self.add({"transform3d.Position": {"x": -1.6, "y": 1.6, "z": -1.0},
                      "light3d.PointLight": {"radius": 6, "red": 255, "green": 140, "blue": 60, "intensity": 1.4}})
            self.place("habitant", 1.1, 1.3, 215, index=2)
        else:
            self.place("forge_chantier", 0.0, 0.0, 0, index=stage)

    def stores(self) -> None:
        """The resources and pots of age 1, on the ground."""
        self.world("jour", (0.0, 1.9, 3.4), (0.0, 0.1, 0.0), fov=60)
        rows = (("fruits", "legumes", "herbes", "argile", "pierre_taillee"),
                ("poterie", "poterie", "poterie", "filet", "toile_voile"))
        for r, row in enumerate(rows):
            for k, name in enumerate(row):
                self.place(name, -1.9 + 0.95 * k, 0.55 - 1.2 * r, index=k if name == "poterie" else 0)

    def net(self) -> None:
        """The hand net held out in first person."""
        self.world("jour", (0.0, 1.6, 0.0), (0.0, 0.9, -2.0), fov=75)
        self.place("filet_vue", 0.28, -0.55, y=1.2)

    def lagoon(self) -> None:
        """The cast net in its states: in the air, on the water, hauled in full, laid by."""
        self.world("jour", (0.0, 3.2, 6.4), (0.0, 0.3, -0.6), fov=60)
        self.place("epervier_ouvert", -3.0, -1.6, y=1.4)
        self.place("epervier_pose", 1.4, -2.2)
        self.place("epervier_plein", 1.3, 2.0, -35)
        self.place("epervier", -1.4, 2.2)
        self.place("habitant", -3.4, 1.4, 160, index=2)

    def cast(self, name: str = "epervier_vue") -> None:
        """The cast net held in first person."""
        self.world("jour", (0.0, 1.6, 0.0), (0.0, 1.05, -1.2), fov=72)
        self.place(name, 0.0, -0.66, y=1.28)

    def felling(self) -> None:
        """The palm and its two notched states, the notch seen nearly in profile."""
        self.world("jour", (0.0, 1.5, 3.0), (0.0, 1.2, 0.0), fov=55)
        for k, name in enumerate(("palmier_a", "palmier_entaille_a", "palmier_entaille_b")):
            x = -1.3 + 1.3 * k
            turn = math.degrees(math.atan2(-x, 3.0)) - 70       # each one seen from the same side
            self.place("palmier" if k == 0 else name, x, 0.0, round(turn))

    def hands(self) -> None:
        """What is held in first person, side by side, close to the eye."""
        self.world("jour", (0.0, 1.6, 0.0), (0.0, 1.45, -1.0), fov=62)
        for k, name in enumerate(("canne_peche_vue", "hachette_pierre_vue", "maillet_vue", "poisson_vue")):
            self.place(name, -0.54 + 0.36 * k, -0.85, y=1.05 if k else 0.8)

    def held_as_in_game(self, name: str = "hachette_pierre_vue", side: float = 0.0) -> None:
        """A tool where the game puts it in view (its eye, its angle of view), over the sand. side turns
        the eye around the hand, to see the grip from its right or its left."""
        eye = (0.0, 1.6, 0.0)
        self.world("jour", eye, (0.0, 1.6, -1.0), fov=62)
        self.place(name, 0.0, 0.0)
        components = self.entities[-1]["components"]
        components["model3d.Model"]["scale"] = 0.67
        components["model3d.InView"] = {"x": 0.295 - side * 0.3, "y": -0.386, "z": -0.695, "yaw": 10 + side * 70,
                                        "pitch": -5, "roll": -1, "fov": 50}

    def grips(self, name: str = "hachette_pierre_vue", grip: float = 0.12) -> None:
        """A hand on its handle from close: as the player sees it, then from the left, from beyond and
        from the right. grip is how high the hand holds the tool."""
        self.world("jour", (0.0, 1.46, 0.62), (0.0, 1.29, 0.0), fov=38)
        for k in range(4):
            self.place(name, -0.3 + 0.2 * k, 0.0, 90 * k, y=1.3 - grip)

    def ages(self) -> None:
        """One row an age, the oldest in front."""
        rows = [["cabane", "abri_palmes", "sechoir_poisson", "grand_feu", "barque"],
                ["maison_pierre_teinte", "ponton", "ponton_bout", "feu_de_camp"],
                ["maison_2", "forge", "moulin", "phare", "caravelle"],
                ["maison_3", "orfevre", "taverne", "banque", "mairie", "halle"],
                ["comptoir", "theatre", "palais", "universite", "galion"],
                ["gare", "usine_textile", "acierie", "cite_ouvriere", "mine_charbon"]]
        z = 0.0
        for row in rows:
            names = [n for n in row if n in self.models]
            widths = [self.size(n)[0] for n in names]
            deep = max(min(self.size(n)[2], 16.0) for n in names)
            z -= deep / 2 + 3.0
            x = -(sum(widths) + 3.0 * (len(names) - 1)) / 2
            for name, width in zip(names, widths):
                self.place(name, x + width / 2, z, 20, lit=False)
                x += width + 3.0
            z -= deep / 2 + 3.0
        self.world("jour", (34.0, 46.0, 34.0), (0.0, 0.0, z * 0.45), fov=50)

    def town(self, count: int = 120, columns: int = 12, lod: int = 0) -> None:
        """count buildings of every age in rows, all in front of the camera."""
        kinds = [(m["name"], i) for m in self.models.values()
                 if {"batiment", "monument", "merveille"} & set(m["tags"]) and m["name"] not in ("quai", "digue")
                 for i in range(len(m["variants"]))]
        spacing, far = 17.0, columns / 12
        for k in range(count):
            name, index = kinds[(k * 7) % len(kinds)]
            row, column = divmod(k, columns)
            self.place(name, (column - (columns - 1) / 2) * spacing, -row * spacing, 15 * (k % 3 - 1), index,
                       lit=True, lod=lod, vary=0.3)
        self.world("soir", (0.0, 70.0 * far, 80.0 * far), (0.0, 0.0, -75.0 * far), fov=62, far=2000)


def write(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "scenes").mkdir(exist_ok=True)
    (out / "scenarios").mkdir(exist_ok=True)
    (out / "models").mkdir(exist_ok=True)
    scenes = {"rue": lambda s: s.street(), "place": lambda s: s.street((2.2, 1.7, -27.0), (-1.2, 2.8, -44.0), 66),
              "ages": lambda s: s.ages(), "village": lambda s: s.village(), "chantiers": lambda s: s.sites(),
              "pierre_bois": lambda s: s.works_of_stone(), "fer": lambda s: s.iron(), "forge": lambda s: s.smithy(),
              "forge_a": lambda s: s.smithy(0), "forge_b": lambda s: s.smithy(1), "forge_c": lambda s: s.smithy(2), "navigateurs": lambda s: s.navigators(), "vapeur": lambda s: s.steam(), "plage": lambda s: s.beach(), "mains": lambda s: s.hands(), "poignes": lambda s: s.grips(), "poigne_maillet": lambda s: s.grips("maillet_vue", 0.1),
          "poigne_canne": lambda s: s.grips("canne_peche_vue", 0.17), "en_main": lambda s: s.held_as_in_game(),
          "en_main_droite": lambda s: s.held_as_in_game(side=1.0), "en_main_gauche": lambda s: s.held_as_in_game(side=-1.0), "abattage": lambda s: s.felling(), "rameur": lambda s: s.seat("barque"), "rameur_bas": lambda s: s.seat("barque", at=(0.0, -0.6, 0.9)), "rameur_epave": lambda s: s.seat("barque_a", at=(0.0, -0.3, 1.1)), "rameur_neuve": lambda s: s.seat("barque_b", at=(0.0, -0.3, 1.1)), "radeau": lambda s: s.raft(), "oeuvres": lambda s: s.works(),
              "hameau": lambda s: s.hamlet(), "pres": lambda s: s.closer(), "epaves": lambda s: s.wrecks(), "hauteurs": lambda s: s.heights(), "reserves": lambda s: s.stores(), "filet": lambda s: s.net(), "lagon": lambda s: s.lagoon(), "lancer": lambda s: s.cast(), "remonter": lambda s: s.cast("epervier_plein_vue"),
              "maison": lambda s: s.home(), "macons": lambda s: s.masons(), "demontage": lambda s: s.dismantling(),
              "roc": lambda s: s.quarry(), "broche": lambda s: s.spit(), "jeunes": lambda s: s.young(), "pierres": lambda s: s.pebbles(), "sac": lambda s: s.bag(), "allures": lambda s: s.gaits(), "marmites": lambda s: s.pots(), "gourde": lambda s: s.cast("gourde_vue"),
              "feuilles_soir": lambda s: s.leaves("soir", 1.0), "feuilles_soir_2": lambda s: s.leaves("soir", -1.0),
              "feuilles_midi": lambda s: s.leaves("jour", 1.0),
              "cent": lambda s: s.town(),
              "mille": lambda s: s.town(960, 32), "mille_lod1": lambda s: s.town(960, 32, lod=1)}
    files: set[str] = set()
    for name, build in scenes.items():
        show = Showcase()
        build(show)
        files |= show.files
        (out / f"scenes/{name}.json").write_text(
            json.dumps({"schema_version": 1, "name": name, "entities": show.entities}, indent=1), encoding="utf-8")
        (out / f"scenarios/{name}.json").write_text(
            json.dumps({"schema_version": 1, "name": name, "scene": name, "ticks": 2,
                        "expect": ["camera.camera3d.Camera.near_clip < 1"]}), encoding="utf-8")
    for file in sorted(files):
        shutil.copyfile(MODELS / file, out / "models" / file)
    game = {"schema_version": 1, "name": "vitrine_ilot", "title": "Vitrine d'Îlot",
            "description": "The models of Ilot in the engine: a street, the ages side by side, a hundred buildings.",
            "window": {"width": 1280, "height": 720}, "simulation": {"tick_rate": 60, "seed": 1},
            "modules": ["transform2d", "transform3d", "mesh3d", "model3d", "camera3d", "light3d", "postfx"],
            "lists": {"model_part": PARTS}, "input": "input.json",
            "models": [f"models/{file}" for file in sorted(files)],
            "scenes": [f"scenes/{name}.json" for name in scenes],
            "scenarios": [f"scenarios/{name}.json" for name in scenes], "start_scene": "rue"}
    (out / "game.json").write_text(json.dumps(game, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "input.json").write_text(json.dumps({"schema_version": 1, "bindings": []}), encoding="utf-8")
    print(f"{out}: {len(files)} models, {len(scenes)} scenes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=ROOT / "build/vitrine-ilot")
    write(parser.parse_args().out)
