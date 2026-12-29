"""Age 0: what is seen while a tool is knapped before one's eyes (docs/ilot/AGE0_RESSOURCES.md): the
big stone, the head of each tool at its stages, and the small stone that strikes and breaks.

A finished head is cut out of the very parts of the tool it goes on, with that tool's seed, so it has its
shape and its colours. All of them are at the size they have on the tool (held at 0.67, as the tool is)
and lie flat: their outline is seen from above."""

from __future__ import annotations

import math

import numpy as np

from age0 import CAILLOU
from age0_camp import SILEX, hatchet_parts
from age0_tools import SILEX_SCIE, SILEX_VIF, pick_parts, saw_parts
from common import M, TAU, Material, Mesh, Model, T, hand, kit, merge, pieces

TAGS = ("age0",)
KNAPPED = TAGS + ("ressource",)

GALET_DUR = M("galet_dur", 0x8C8579, 0.8)
CASSURE = M("cassure", 0xD8D2C4, 0.7)


def seed_of(name: str) -> int:
    """The seed a model has from its name, when none is given."""
    return sum((i + 1) * ord(c) for i, c in enumerate(name))


HATCHET_SEED = seed_of("hachette_pierre_vue")   # the head seen in the hand
PICK_SEED, SAW_SEED = 7201, 7401
ALONG_X = T.rotate_x(-math.pi / 2)              # lays flat what stood in the plane of x and y


def laid(name: str, parts: list, *turn) -> Model:
    """A model of the parts, laid flat, centred on its base; socket_grip is at its middle."""
    m = Model(name)
    for mesh, material in parts:
        m.add(mesh, material, *turn)
    m.rest(centre=True)
    lo, hi = m.bounds()
    m.socket("grip", T.translate(0, float((lo[1] + hi[1]) / 2), 0))
    return m


def dark(of: Mesh, g, scarred) -> Mesh:
    """of, pale as the outside of a stone, but where scarred(centre) says flint was laid bare."""
    flint = np.array(SILEX.base()[:3]) / np.array(CAILLOU.base()[:3])

    def paint(c, n):
        return tuple(flint * g.uniform(0.5, 0.75)) if scarred(c) else (1.0, 1.0, 1.0)

    mesh = of.painted(paint)
    mesh.colors = np.clip(mesh.face_colors() * g.uniform(0.88, 1.0, (len(mesh.faces), 1)), 0, 1)
    return mesh


# ---------------------------------------------------------------------- the big stone
def boulder(g, half=(0.19, 0.12, 0.14)) -> Mesh:
    """A stone that takes both hands to lift, on y = 0."""
    size = [2 * h * g.uniform(0.94, 1.06) for h in half]
    return pieces.rock(size, g, points=20, flat=0.28).at(T.rotate_y(g.uniform(-0.3, 0.3))).shaded(g, 0.13)


@kit.model("grosse_pierre", variants=2, ground=0.02, tags=TAGS + ("pierre", "ressource"))
def grosse_pierre(v):
    """A big pale stone, 0.38 m long: picked up by hand near the rocks, the head of a pick, or the blade of a saw, is in it.
    Held at 0.67."""
    m = Model("grosse_pierre")
    m.add(boulder(v.gen), CAILLOU)
    m.rest(centre=True)
    m.socket("grip", T.translate(0, float(m.bounds()[1][1]) / 2, 0))
    return m


@kit.model("tas_grosses_pierres", variants=3, ground=0.05, tags=KNAPPED)
def tas_grosses_pierres(v):
    """Big stones put by, in three sizes: a (2), b (4), c (7)."""
    g = v.gen
    m = Model("tas_grosses_pierres")
    spots = [(-0.18, 0.0, 0.02), (0.2, 0.0, -0.03), (0.02, 0.0, 0.29), (0.01, 0.0, -0.3),
             (0.0, 0.17, 0.0), (-0.34, 0.0, -0.24), (0.04, 0.16, 0.25)][:(2, 4, 7)[v.index]]
    stones = [boulder(g, (0.17, 0.11, 0.13)).at(T.translate(x, y, z), T.rotate_y(g.uniform(0, TAU))) for x, y, z in spots]
    m.add(merge(*stones), CAILLOU)
    return m.rest()


# ---------------------------------------------------------------------- the head of the hatchet
def hatchet_head(v) -> Mesh:
    """The head of the hatchet as it is on the tool, its middle at the origin."""
    head = hatchet_parts(v)[1][0]
    lo, hi = head.vertices.min(axis=0), head.vertices.max(axis=0)
    return head.moved(*(-(lo + hi) / 2))


def rough_head(v, done: float) -> Mesh:
    """The same head on its way: done 0 the stone as found, 1 finished."""
    points = hatchet_head(v).vertices
    radii = np.array((0.115, 0.092, 0.052))
    away = points / radii
    away /= np.maximum(np.linalg.norm(away, axis=1, keepdims=True), 1e-6)
    stone = away * radii * v.gen.uniform(0.86, 1.1, (len(points), 1))
    return pieces.hull(stone + (points - stone) * done)


@kit.model("tete_hachette_ebauche", ground=0.01, seed=HATCHET_SEED, tags=KNAPPED)
def tete_hachette_ebauche(v):
    """The stone of the hatchet at its first strokes: still round, flint bare at the edge to be."""
    mesh = rough_head(v, 0.25)
    return laid("tete_hachette_ebauche", [(dark(mesh, v.gen, lambda c: c[0] > 0.055), CAILLOU)], ALONG_X)


@kit.model("tete_hachette_a_moitie", ground=0.01, seed=HATCHET_SEED, tags=KNAPPED)
def tete_hachette_a_moitie(v):
    """The head of the hatchet half knapped: its shape shows, flint bare over the front."""
    mesh = rough_head(v, 0.65)
    return laid("tete_hachette_a_moitie", [(dark(mesh, v.gen, lambda c: c[0] > -0.02), CAILLOU)], ALONG_X)


@kit.model("tete_hachette", ground=0.01, seed=HATCHET_SEED, tags=KNAPPED)
def tete_hachette(v):
    """The finished head of the hatchet: the one the tool in hand has."""
    return laid("tete_hachette", [(hatchet_head(v), SILEX)], ALONG_X)


# ---------------------------------------------------------------------- the head of the pick
def pick_head(v) -> Mesh:
    """The head of the pick as it is on the tool, its middle at the origin."""
    head = pick_parts(v)[1][0]
    lo, hi = head.vertices.min(axis=0), head.vertices.max(axis=0)
    return head.moved(*(-(lo + hi) / 2))


def rough_pick(v, done: float) -> Mesh:
    """The same head on its way out of the big stone: done 0 the stone as found, 1 finished."""
    g = v.gen
    rings = []
    for x, drop, high, deep, bulk in ((-0.215, -0.062, 0.004, 0.003, 0.42), (-0.14, -0.024, 0.02, 0.016, 0.85),
                                      (-0.06, 0.0, 0.032, 0.028, 1.0), (0.05, 0.0, 0.034, 0.03, 1.0),
                                      (0.14, -0.022, 0.022, 0.018, 0.86), (0.235, -0.07, 0.003, 0.003, 0.4)):
        ring = []
        for k in range(6):
            a = k * TAU / 6 + 0.3
            r = g.uniform(0.86, 1.14)
            raw = np.array((x * 0.8, 0.095 * bulk * r * math.sin(a), 0.09 * bulk * r * math.cos(a)))
            made = np.array((x, drop + high * math.sin(a), deep * math.cos(a)))
            ring.append(raw + (made - raw) * done)
        rings.append(ring)
    mesh = merge(*[pieces.hull(a + b) for a, b in zip(rings, rings[1:])])
    lo, hi = mesh.vertices.min(axis=0), mesh.vertices.max(axis=0)
    return mesh.moved(*(-(lo + hi) / 2))


@kit.model("tete_pioche_ebauche", ground=0.01, seed=PICK_SEED, tags=KNAPPED)
def tete_pioche_ebauche(v):
    """The big stone at the first strokes of a pick head: longer than thick, flint bare at both ends."""
    mesh = rough_pick(v, 0.25)
    return laid("tete_pioche_ebauche", [(dark(mesh, v.gen, lambda c: abs(c[0]) > 0.1), CAILLOU)], ALONG_X)


@kit.model("tete_pioche_a_moitie", ground=0.01, seed=PICK_SEED, tags=KNAPPED)
def tete_pioche_a_moitie(v):
    """The head of the pick half knapped, the first small stone broken on it."""
    mesh = rough_pick(v, 0.62)
    return laid("tete_pioche_a_moitie", [(dark(mesh, v.gen, lambda c: abs(c[0]) > 0.02), CAILLOU)], ALONG_X)


@kit.model("tete_pioche", ground=0.01, seed=PICK_SEED, tags=KNAPPED)
def tete_pioche(v):
    """The finished head of the pick: the one the tool in hand has."""
    return laid("tete_pioche", [(pick_head(v), SILEX)], ALONG_X)


# ---------------------------------------------------------------------- the blade of the saw
def blade(v) -> list:
    """The blade and the teeth of the saw as they are on the tool."""
    parts = saw_parts(v)
    return [parts[2], parts[3]]


def slab(g, length: float, half_high: float, half_thick: float, ragged: float) -> Mesh:
    """A long rough flake along x, from 0 to length."""
    edges = np.linspace(0, length, 8)
    ends = np.clip(np.sin((edges / length) * math.pi) * 1.6, 0.35, 1.0)
    rings = [[(x + g.uniform(-0.008, 0.008), 0.045 + math.sin(a) * half_high * e * g.uniform(1 - ragged, 1 + ragged),
               math.cos(a) * half_thick * e * g.uniform(1 - ragged, 1 + ragged)) for a in np.arange(6) * TAU / 6]
             for x, e in zip(edges, ends)]
    return merge(*[pieces.hull(a + b) for a, b in zip(rings, rings[1:])])


@kit.model("lame_scie_ebauche", ground=0.01, seed=SAW_SEED, tags=KNAPPED)
def lame_scie_ebauche(v):
    """The big stone at the first strokes of the saw blade: longer than high, still thick, no teeth."""
    mesh = slab(v.gen, 0.4, 0.085, 0.062, 0.2)
    return laid("lame_scie_ebauche", [(dark(mesh, v.gen, lambda c: c[0] > 0.27), CAILLOU)], ALONG_X)


@kit.model("lame_scie_a_moitie", ground=0.01, seed=SAW_SEED, tags=KNAPPED)
def lame_scie_a_moitie(v):
    """The blade half knapped: thin, and toothed over half of its length."""
    g = v.gen
    mesh = dark(slab(g, 0.52, 0.036, 0.017, 0.14), g, lambda c: c[0] > 0.12 or c[1] < 0.035)
    teeth = []
    step = 0.48 / 13
    for k in range(7):
        x = 0.25 + step * k
        teeth.append(pieces.hull([(x, 0.02, -0.005), (x, 0.02, 0.005), (x + step, 0.02, -0.005), (x + step, 0.02, 0.005),
                                  (x + step * 0.7, -0.004, 0.0)]))
    return laid("lame_scie_a_moitie", [(mesh, CAILLOU), (merge(*teeth).shaded(g, 0.12), SILEX_VIF)], ALONG_X)


@kit.model("lame_scie", ground=0.01, seed=SAW_SEED, tags=KNAPPED)
def lame_scie(v):
    """The finished blade of the saw: the one the tool in hand has."""
    parts = blade(v)
    assert [material for _, material in parts] == [SILEX_SCIE, SILEX_VIF]
    return laid("lame_scie", parts, ALONG_X)


# ---------------------------------------------------------------------- the small stone that strikes
STRIKER = (0.03, 0.074, 0.03)      # half sizes: thin enough to be closed upon, long enough to stick out


def striker(g) -> Mesh:
    """The hammer stone standing along y, its middle at the origin."""
    points = pieces.icosphere(1.0, 1).vertices
    return pieces.hull(points * np.array(STRIKER) * g.uniform(0.9, 1.0, (len(points), 1))).shaded(g, 0.16)


def halves(g, apart: bool = True) -> list:
    """The two halves of the hammer stone after it has broken, pale where it split: [upper, lower]. apart: just come
    off one another; else each where it was in the whole stone."""
    whole = pieces.icosphere(1.0, 1).vertices * np.array(STRIKER)
    whole = whole * g.uniform(0.9, 1.0, (len(whole), 1))
    out = []
    for side, turn in ((1.0, 0.32), (-1.0, -0.2)):
        cut = [(x, g.uniform(-0.008, 0.008), z) for x, z in ((0.03, 0.0), (0.015, 0.026), (-0.015, 0.026), (-0.03, 0.0),
                                                               (-0.015, -0.026), (0.015, -0.026))]
        piece = pieces.hull([p for p in whole if p[1] * side > 0.006] + cut)
        outside = tuple(np.array(GALET_DUR.base()[:3]) / np.array(CASSURE.base()[:3]))   # drawn in CASSURE
        piece = piece.painted(lambda c, n, side=side, outside=outside: (1.0, 1.0, 1.0) if n[1] * side < -0.6
                              else outside)
        piece.colors = np.clip(piece.face_colors() * g.uniform(0.9, 1.0, (len(piece.faces), 1)), 0, 1)
        out.append(piece.at(T.translate(0.008 * side, 0.017 * side, 0), T.rotate_z(turn)) if apart else piece)
    return out


@kit.model("percuteur", ground=0.01, seed=7501, tags=KNAPPED)
def percuteur(v):
    """The small hard stone that knaps the other, 0.15 m long, lying down."""
    return laid("percuteur", [(striker(v.gen), GALET_DUR)], T.rotate_z(math.pi / 2))


@kit.model("percuteur_casse", ground=0.01, seed=7501, tags=KNAPPED)
def percuteur_casse(v):
    """The same stone broken in two."""
    upper_half, lower_half = halves(v.gen)
    m = Model("percuteur_casse")
    # one half turned over, the other still upright: both show where they split
    m.add(upper_half.at(T.translate(0.055, 0, 0.012), T.rotate_z(2.6)), CASSURE)
    m.add(lower_half.at(T.translate(-0.055, 0, -0.01), T.rotate_z(-0.5), T.rotate_y(0.5)), CASSURE)
    m.rest(centre=True)
    m.socket("grip", T.translate(0, 0.03, 0))
    return m


FIST = 0.12


def fist(v, name: str, stones: list, material: Material) -> Model:
    """A right hand closed on stones: nodes 'outil' and 'main', gripped at the height of the hatchet's haft, so that
    it is placed in the view with the same numbers."""
    m = Model(name)
    for mesh in stones:
        m.child("outil").add(mesh.moved(0, FIST, 0), material)
    for mesh, skin in hand(v.gen, STRIKER[0] + 0.003, FIST, thumb_to=100):
        m.child("main").add(mesh, skin)
    m.socket("grip", T.translate(0, FIST, 0))
    return m


@kit.model("percuteur_vue", ground=None, seed=7501, tags=TAGS + ("outil", "vue_fps"))
def percuteur_vue(v):
    """The hammer stone in the player's closed right hand: its ends stick out above and below the fist."""
    return fist(v, "percuteur_vue", [striker(v.gen)], GALET_DUR)


@kit.model("percuteur_casse_vue", ground=None, seed=7501, tags=TAGS + ("outil", "vue_fps"))
def percuteur_casse_vue(v):
    """The same hand just after the stone broke: its two halves coming apart."""
    upper_half, lower_half = halves(v.gen, apart=False)     # the lower one has not moved in the fist
    return fist(v, "percuteur_casse_vue", [upper_half.at(T.translate(-0.055, 0.1, -0.035)), lower_half], CASSURE)
