"""Tests of the Ilot models: up to date, within the contract, within their budgets.

    python3 -m unittest discover games/ilot/tools/models/tests
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import make_models  # noqa: E402,F401  (registers every age)
import make_portraits  # noqa: E402
from common import OUT, kit  # noqa: E402
from modelkit import Glb, gait  # noqa: E402

# Largest triangle count of the first level of detail, by tag (the first one of this table a model has).
BUDGETS = {"merveille": 45000, "poisson": 600, "monument": 28000, "outil": 3500, "plante": 2500, "pierre": 400, "meuble": 4000,
           "animal": 1000, "camp": 3500, "epave": 18000, "bateau": 13000, "vehicule": 13000, "batiment": 17000, "habitant": 6000,
           "ressource": 1500, "place": 5000, "decor": 2500}


# Hollows that are meant to be looked into, the only one-sided pieces that may face inwards: the basin of
# the spring and the notches cut in the palms.
HOLLOWS = {"source": ("gravier", "terre_mouillee", "pierre_sombre", "trou"), "palmier_entaille_a": ("bois_coupe",),
           "palmier_entaille_b": ("bois_coupe",), "jeune_cocotier_entaille_b": ("bois_coupe",)}


def volumes(positions: np.ndarray, indices: np.ndarray):
    """The signed volume of each connected piece of a mesh, seen from its own middle: below zero, its
    faces point inwards (a flat sheet has about none)."""
    _, welded = np.unique(np.round(positions, 4), axis=0, return_inverse=True)
    faces = welded.ravel()[indices]
    up = list(range(int(faces.max()) + 1))

    def root(a):
        while up[a] != a:
            up[a] = up[up[a]]
            a = up[a]
        return a

    for a, b, c in faces:
        up[root(a)] = root(b)
        up[root(b)] = root(c)
    pieces_of = {}
    for k, face in enumerate(faces):
        pieces_of.setdefault(root(face[0]), []).append(k)
    for ks in pieces_of.values():
        corners = positions[indices[ks]]
        corners = corners - corners.reshape(-1, 3).mean(axis=0)
        yield float(np.einsum("ij,ij->i", corners[:, 0], np.cross(corners[:, 1], corners[:, 2])).sum() / 6)


class ModelsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.problems = kit.build(check_only=True, log=lambda s: None)
        cls.manifest = json.loads((OUT / "models.json").read_text(encoding="utf-8"))

    def test_files_are_up_to_date_and_follow_the_contract(self):
        self.assertEqual(self.problems, [], "run games/ilot/tools/models/make_models.py")

    def test_budgets(self):
        for model in self.manifest["models"]:
            tag = next((t for t in BUDGETS if t in model["tags"]), None)
            self.assertIsNotNone(tag, f"{model['name']} has no tag with a budget")
            for variant in model["variants"]:
                tris = [f["triangles"] for f in variant["files"]]
                self.assertLessEqual(tris[0], BUDGETS[tag], variant["files"][0]["file"])
                self.assertEqual(tris, sorted(tris, reverse=True), f"{model['name']}: levels of detail grow")

    def test_tools_held_in_first_person_have_a_grip(self):
        held = [m for m in self.manifest["models"] if "vue_fps" in m["tags"]]
        self.assertGreaterEqual(len(held), 2)
        for model in held:
            for variant in model["variants"]:
                self.assertIn("grip", variant["sockets"], model["name"])

    def test_islanders_share_a_skeleton_and_its_animations(self):
        clips = ["appeler", "asseoir", "assis", "course", "cueillir", "embarquer", "epuise", "frapper", "marche", "pecher", "porter",
                 "redresser", "repos", "saluer"]
        for model in self.manifest["models"]:
            if "habitant" not in model["tags"]:
                continue
            for variant in model["variants"]:
                self.assertEqual(sorted(a["name"] for a in variant["animations"]), clips, model["name"])
                glb = Glb.load(OUT / variant["files"][0]["file"])
                self.assertEqual(len(glb.json["materials"]), 1, model["name"])
                for socket in ("main_droite", "main_gauche", "charge", "tete"):
                    self.assertIn(socket, variant["sockets"], model["name"])

    def test_planted_feet_do_not_slide(self):
        for model in self.manifest["models"]:
            if "habitant" not in model["tags"]:
                continue
            for variant in model["variants"]:
                glb = Glb.load(OUT / variant["files"][0]["file"])
                for clip in ("marche", "porter", "course"):
                    steps = gait.slide(glb, clip, ("pied_g", "pied_d"))
                    where = f"{variant['files'][0]['file']} {clip}: {[round(x * 100, 1) for x in steps]} cm"
                    self.assertEqual(len(steps), 2, where)
                    self.assertLess(max(steps), 0.03, where)

    def test_portraits_are_up_to_date(self):
        for mood in make_portraits.MOODS:
            written = np.asarray(Image.open(OUT / "portraits" / f"maelle_{mood}.png"), dtype=int)
            drawn = np.asarray(make_portraits.draw(*make_portraits.bust(mood)), dtype=int)
            self.assertLessEqual(int(np.abs(written - drawn).max()), 2, f"{mood}: run make_portraits.py")

    def test_no_one_sided_piece_is_seen_from_inside(self):
        wrong = []
        for model in self.manifest["models"]:
            for variant in model["variants"]:
                for file in variant["files"]:
                    glb = Glb.load(OUT / file["file"])
                    for _, _, primitive in glb.primitives():
                        material = glb.json["materials"][primitive["material"]]
                        if material.get("doubleSided") or material["name"] in HOLLOWS.get(model["name"], ()):
                            continue
                        positions = np.asarray(glb.accessor(primitive["attributes"]["POSITION"]), dtype=float)
                        indices = np.asarray(glb.accessor(primitive["indices"]), dtype=np.int64).reshape(-1, 3)
                        inward = sum(volume < -2e-4 for volume in volumes(positions, indices))
                        if inward:
                            wrong.append(f"{file['file']} {material['name']}: {inward} pieces")
        self.assertEqual(wrong, [], "inside out on a one-sided material")

    def test_every_model_is_described(self):
        for model in self.manifest["models"]:
            self.assertTrue(model["about"], model["name"])


if __name__ == "__main__":
    unittest.main()
