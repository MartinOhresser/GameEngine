"""Tests of modelkit: pieces are clean solids, files follow the contract, kits are reproducible.

    python3 -m unittest discover tools/modelkit/tests
"""

from __future__ import annotations

import math
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from modelkit import Glb, Kit, Material, Model, T, check, merge, noise, pieces, to_glb  # noqa: E402

WOOD = Material("bois", 0x8a6444)
GLOW = Material("flamme", 0x110800, emissive=0xFF9A30, emissive_strength=6.0)
LEAF = Material("feuille", 0x4F8A3A, double_sided=True, tint=True, through=0.4)


def solids():
    gen = noise.rng(7)
    return {
        "box": pieces.box(2, 1, 3),
        "bevel box": pieces.box(2, 1, 3, bevel=0.1),
        "plank": pieces.plank(2.0, 0.2, 0.03, gen, wobble=0.05),
        "beam": pieces.beam((0, 0, 0), (1, 2, 0.5), 0.2),
        "round beam": pieces.beam((0, 0, 0), (0, 0, 2), 0.2, sides=7),
        "cylinder": pieces.cylinder(0.5, 2, 9),
        "frustum": pieces.cylinder(0.5, 2, 6, top=0.2),
        "cone": pieces.cone(0.5, 1.5, 7),
        "lathe": pieces.lathe([(0.0, 0.0), (0.4, 0.1), (0.5, 0.8), (0.3, 1.2), (0.0, 1.3)], 10),
        "lathe open ends": pieces.lathe([(0.3, 0.0), (0.5, 0.8), (0.2, 1.2)], 8),
        "icosphere": pieces.icosphere(1.0, 2),
        "sweep": pieces.sweep(pieces.curve([(0, 0, 0), (0.5, 2, 0), (1.5, 3, 0.5)], 6), np.linspace(0.3, 0.1, 13), 7),
        "sweep tip": pieces.sweep([(0, 0, 0), (0, 1, 0), (0.3, 2, 0)], (0.2, 0.15, 0.0), 6),
        "torus": pieces.torus(1.0, 0.1, 16, 5),
        "bow": pieces.torus(1.0, 0.1, 8, 5, arc=math.pi),
        "extrude": pieces.extrude([(0, 0), (2, 0), (2, 1), (1, 0.4), (0, 1)], 0.5),
        "section": pieces.section([(-1, 0), (1, 0), (1, 1), (0, 1.6), (-1, 1)], 3.0),
        "gable roof": pieces.gable_roof(4, 3, 1.4, 0.3, 0.12),
        "hip roof": pieces.hip_roof(4, 3, 1.2),
        "pyramid roof": pieces.hip_roof(3, 3, 2.0),
        "shed roof": pieces.shed_roof(3, 2, 1.0, 1.6),
        "rock": pieces.rock((1.2, 0.6, 0.9), gen),
        "blob": pieces.blob(1.5, gen),
    }


class PiecesTest(unittest.TestCase):
    def test_solids_are_closed_and_point_outwards(self):
        for name, mesh in solids().items():
            with self.subTest(name):
                self.assertEqual(mesh.open_edges(), 0, "every edge is shared by two faces in opposite directions")
                self.assertGreater(mesh.volume(), 0, "faces point outwards")

    def test_open_tubes_face_outwards(self):
        for mesh in (pieces.cylinder(0.5, 2, 9, caps=False),
                     pieces.sweep([(0, 0, 0), (0, 1, 0), (0, 2, 0)], (0.3, 0.25, 0.2), 7, caps=False)):
            for face in mesh.faces:
                p = mesh.vertices[list(face)]
                normal, middle = np.cross(p[1] - p[0], p[2] - p[0]), p.mean(axis=0)
                self.assertGreater(float(normal[0] * middle[0] + normal[2] * middle[2]), 0.0)

    def test_flat_normals_point_away_from_a_convex_centre(self):
        for name in ("box", "bevel box", "cylinder", "cone", "icosphere", "hip roof", "rock"):
            mesh = solids()[name]
            centre = mesh.vertices.mean(axis=0)
            out = np.einsum("ij,ij->i", mesh.face_normals(), mesh.face_centres() - centre)
            self.assertTrue((out > 0).all(), name)

    def test_pieces_stand_on_the_ground_centred(self):
        for name in ("box", "bevel box", "cylinder", "cone", "lathe", "extrude", "rock"):
            lo, hi = solids()[name].bounds()
            self.assertAlmostEqual(lo[1], 0.0, places=6, msg=name)
        lo, hi = pieces.box(2, 1, 3).bounds()
        np.testing.assert_allclose(lo, (-1, 0, -1.5))
        np.testing.assert_allclose(hi, (1, 1, 1.5))

    def test_bevelled_box_has_chamfers(self):
        self.assertEqual(len(pieces.box(1, 1, 1).faces), 6)
        self.assertEqual(len(pieces.box(1, 1, 1, bevel=0.1).faces), 26)

    def test_beam_joins_its_ends(self):
        m = pieces.beam((1, 0, 0), (1, 3, 0), 0.2)
        lo, hi = m.bounds()
        np.testing.assert_allclose(lo, (0.9, 0, -0.1), atol=1e-9)
        np.testing.assert_allclose(hi, (1.1, 3, 0.1), atol=1e-9)

    def test_gable_roof_meets_the_walls(self):
        roof = pieces.gable_roof(4, 3, 1.5, overhang=0.0, thickness=0.1)
        lo, hi = roof.bounds()
        self.assertAlmostEqual(hi[1], 1.5)
        self.assertAlmostEqual(hi[2], 1.5)
        self.assertAlmostEqual(lo[1], -0.1)

    def test_planks_and_thatch_are_closed_solids(self):
        for s0, s1 in ((0.0, 0.25), (0.5, 0.75), (-1.0, -0.75)):
            plank = pieces.strake(4.0, 1.4, 0.6, s0, s1, lap=0.02, splinter=0.05)
            self.assertEqual(plank.open_edges(), 0)
            self.assertGreater(plank.volume(), 0.0)
        slope = pieces.thatch(2.0, 1.2, 0.8, rows=3, bundle=0.4)
        self.assertEqual(slope.open_edges(), 0)
        self.assertAlmostEqual(float(slope.bounds()[1][1]), 0.8, delta=0.15)
        self.assertFalse(pieces.thatch(2.0, 1.2, 0.8, rows=2, straws=5).closed)

    def test_a_rope_hangs_below_its_ends(self):
        line = pieces.rope((0.0, 1.0, 0.0), (2.0, 1.0, 0.0), 0.02, sag=0.3)
        self.assertAlmostEqual(float(line.bounds()[0][1]), 0.68, delta=0.02)

    def test_open_sheets(self):
        gen = noise.rng(3)
        for mesh in (pieces.sail(3, 4, 0.5, gen=gen), pieces.frond(3, 0.8, gen=gen), pieces.blade(1, 0.1)):
            self.assertFalse(mesh.closed)
            self.assertGreater(mesh.triangle_count(), 0)

    def test_frond_faces_up(self):
        m = pieces.frond(3.0, 0.8, gen=noise.rng(1), rachis=0)
        self.assertTrue((m.face_normals()[:, 1] >= 0).all())

    def test_branches_give_wood_and_tips(self):
        wood, tips = pieces.branches(noise.rng(4), levels=2, children=(2, 2))
        self.assertEqual(len(tips), 4)
        self.assertGreater(wood.triangle_count(), 50)

    def test_noise_is_reproducible(self):
        a = pieces.rock((1, 1, 1), noise.rng(11))
        b = pieces.rock((1, 1, 1), noise.rng(11))
        np.testing.assert_array_equal(a.vertices, b.vertices)
        v = noise.fbm3(np.array([[0.3, 0.2, 0.1], [5.5, 1.0, 2.0]]), seed=4)
        self.assertTrue(((v >= 0) & (v <= 1)).all())

    def test_transforms(self):
        m = T.compose(T.translate(1, 2, 3), T.rotate_y(0.7), T.scale(2))
        t, q, s = T.decompose(m)
        np.testing.assert_allclose(t, (1, 2, 3))
        np.testing.assert_allclose(s, (2, 2, 2))
        self.assertAlmostEqual(q[1], math.sin(0.35))
        np.testing.assert_allclose(T.apply(T.align((0, 1, 0), (1, 0, 0)), [[0, 1, 0]]), [[1, 0, 0]], atol=1e-12)
        np.testing.assert_allclose(T.apply(T.align((0, 1, 0), (0, -1, 0)), [[0, 1, 0]]), [[0, -1, 0]], atol=1e-12)


def sample_model() -> Model:
    gen = noise.rng(5)
    m = Model("essai")
    m.add(pieces.box(1, 1, 1, bevel=0.05).shaded(gen, 0.2), WOOD)
    m.add(pieces.cylinder(0.2, 1.5, 7).with_smooth(), WOOD, T.translate(0, 1, 0))
    m.add(pieces.cone(0.2, 0.5, 6), GLOW, T.translate(0, 2.5, 0))
    m.add(pieces.frond(1.0, 0.3, gen=gen), LEAF, T.translate(0, 2.5, 0))
    arm = m.child("bras", T.translate(0.5, 1.0, 0), T.rotate_z(0.3))
    arm.add(pieces.box(0.1, 0.8, 0.1), WOOD)
    arm.socket("main", T.translate(0, 0.8, 0))
    m.socket("dessus", T.translate(0, 3, 0))
    return m


class GltfTest(unittest.TestCase):
    def test_round_trip_follows_the_contract(self):
        model = sample_model()
        glb = Glb(to_glb(model))
        self.assertEqual(check(glb), [])
        self.assertEqual(glb.triangle_count(), model.triangle_count())
        lo, hi = glb.bounds()
        mlo, mhi = model.bounds()
        np.testing.assert_allclose(lo, mlo, atol=2e-4)
        np.testing.assert_allclose(hi, mhi, atol=2e-4)
        self.assertEqual(sorted(glb.nodes_named("socket_")), ["socket_dessus", "socket_main"])
        self.assertEqual(glb.json["extensionsUsed"],
                         ["KHR_materials_emissive_strength", "KHR_materials_diffuse_transmission"])
        mats = {m["name"]: m for m in glb.json["materials"]}
        self.assertTrue(mats["feuille"]["doubleSided"])
        self.assertEqual(mats["feuille"]["extensions"]["KHR_materials_diffuse_transmission"],
                         {"diffuseTransmissionFactor": 0.4})
        self.assertEqual(mats["feuille"]["extras"], {"tint": True})
        self.assertIn("emissiveFactor", mats["flamme"])
        # sRGB 0x8a6444 is stored linear.
        self.assertAlmostEqual(mats["bois"]["pbrMetallicRoughness"]["baseColorFactor"][0], 0.2542, places=3)

    def test_vertex_colours_only_when_asked(self):
        glb = Glb(to_glb(sample_model()))
        attrs = [set(p["attributes"]) for _, _, p in glb.primitives()]
        self.assertIn("COLOR_0", attrs[0])                 # the shaded box shares the wood primitive
        plain = Model("plain").add(pieces.box(1, 1, 1), WOOD)
        attrs = [set(p["attributes"]) for _, _, p in Glb(to_glb(plain)).primitives()]
        self.assertEqual(attrs, [{"POSITION", "NORMAL"}])

    def test_flat_faces_have_their_own_vertices(self):
        glb = Glb(to_glb(Model("cube").add(pieces.box(1, 1, 1), WOOD)))
        prim = next(p for _, _, p in glb.primitives())
        self.assertEqual(len(glb.accessor(prim["attributes"]["POSITION"])), 24)
        self.assertEqual(len(glb.accessor(prim["indices"])), 36)

    def test_uvs_are_projected(self):
        box = pieces.box(2, 1, 1)
        box.uv_scale = 0.5
        glb = Glb(to_glb(Model("uv").add(box, WOOD)))
        prim = next(p for _, _, p in glb.primitives())
        uv = glb.accessor(prim["attributes"]["TEXCOORD_0"])
        self.assertAlmostEqual(float(uv[:, 0].max() - uv[:, 0].min()), 1.0, places=4)

    def test_files_are_identical_each_time(self):
        self.assertEqual(to_glb(sample_model()), to_glb(sample_model()))

    def test_check_finds_a_model_below_its_origin(self):
        low = Model("bas").add(pieces.box(1, 1, 1), WOOD, T.translate(0, -0.5, 0))
        self.assertTrue(any("below" in e for e in check(Glb(to_glb(low)))))
        aside = Model("cote").add(pieces.box(1, 1, 1), WOOD, T.translate(3, 0, 0))
        self.assertTrue(any("footprint" in e for e in check(Glb(to_glb(aside)))))

    def test_check_finds_broken_files(self):
        data = bytearray(to_glb(sample_model()))
        data[0] = 0
        with self.assertRaises(ValueError):
            Glb(bytes(data))


class AnimationTest(unittest.TestCase):
    def build(self) -> Model:
        m = Model("bras")
        m.add(pieces.box(0.1, 0.4, 0.1), Material("peau", 0xCC9977))
        arm = m.child("avant_bras", T.translate(0, 0.4, 0))
        arm.add(pieces.box(0.08, 0.3, 0.08), Material("peau", 0xCC9977))
        clip = m.clip("plier", speed=1.5)
        clip.rotate("avant_bras", (0.0, 0.5, 1.0), (T.identity(), T.rotate_x(-1.5), T.identity()))
        clip.move("avant_bras", (0.0, 1.0), ((0, 0.4, 0), (0, 0.45, 0)))
        return m

    def test_nodes_are_animated_within_the_contract(self):
        glb = Glb(to_glb(self.build()))
        self.assertEqual(check(glb), [])
        self.assertEqual(glb.animations(), [{"name": "plier", "duration": 1.0, "loop": True, "speed": 1.5}])
        channel = glb.json["animations"][0]["channels"][0]
        self.assertEqual(glb.json["nodes"][channel["target"]["node"]]["name"], "avant_bras")

    def test_an_unknown_node_cannot_be_moved(self):
        m = self.build()
        m.clip("rien").rotate("jambe", (0.0, 1.0), (T.identity(), T.identity()))
        with self.assertRaises(ValueError):
            to_glb(m)


class KitTest(unittest.TestCase):
    def make_kit(self) -> Kit:
        kit = Kit("essai")

        @kit.model("caillou", variants=2, lods=2, tags=("decor",))
        def caillou(v):
            """A stone."""
            return Model("x").add(pieces.rock((1, 0.6, 0.8), v.gen, points=v.detail(20, 10)), WOOD)

        @kit.model("poteau")
        def poteau(v):
            m = Model("x").add(pieces.cylinder(0.1, 2, v.sides(8)), WOOD)
            m.socket("haut", T.translate(0, 2, 0))
            return m
        return kit

    def test_build_writes_files_and_a_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            kit = self.make_kit()
            self.assertEqual(kit.build(tmp, log=lambda s: None), [])
            names = sorted(p.name for p in Path(tmp).iterdir())
            self.assertEqual(names, ["caillou_a.glb", "caillou_a.lod1.glb", "caillou_b.glb", "caillou_b.lod1.glb",
                                     "models.json", "poteau.glb"])
            self.assertEqual(kit.build(tmp, check_only=True, log=lambda s: None), [])
            a = Glb.load(Path(tmp) / "caillou_a.glb")
            b = Glb.load(Path(tmp) / "caillou_b.glb")
            self.assertNotEqual(a.bin, b.bin, "variants differ")
            self.assertLess(Glb.load(Path(tmp) / "caillou_a.lod1.glb").triangle_count(), a.triangle_count())
            self.assertEqual(Glb.load(Path(tmp) / "poteau.glb").nodes_named("socket_"), ["socket_haut"])
            (Path(tmp) / "poteau.glb").write_bytes(b"old")
            (Path(tmp) / "vieux.glb").write_bytes(b"old")
            problems = kit.build(tmp, check_only=True, log=lambda s: None)
            self.assertEqual(len(problems), 2, problems)


if __name__ == "__main__":
    unittest.main()
