"""Age 1, the tools at the workplaces. No rack and no board: what a place works with leans against one of its
posts, stands in the soil or stays stuck in its block, in a node 'outils' of the place itself ('put_down').
Also here: the digging spade, the one new tool of the age with the net, standing and in first person, and the
watchman's conch."""

from __future__ import annotations

import math

import numpy as np

from age0 import put
from age0_camp import lashing
from common import (CORDE, ECORCE, PLANCHE_SOMBRE, TAU, M, Model, T, hand, kit, merge, pieces)

TAGS = ("age1",)
CONQUE = M("conque", 0xE8D2B0, 0.45)
CONQUE_LEVRE = M("conque_levre", 0xE08C7A, 0.3)
PIERRE_OUTIL = M("pierre_outil", 0x8F8D86, 0.8)      # ground stone: grey, where the flint of age 0 is dark


def put_down(m: Model, parts: list, *at) -> None:
    """A tool set down at a workplace, in its node 'outils': the game may hide it while someone holds it."""
    node = next((c for c in m.root.children if c.name == "outils"), None) or m.child("outils")
    put(node, parts, T.compose(*at))


def rope_coil(g) -> list:
    """A coil of rope with a noose, hanging from its origin: what one brings a goat back with."""
    coil = []
    for k in range(6):
        r = 0.17 + g.uniform(-0.015, 0.015)
        coil.append(pieces.torus(r, 0.016, 20, 5).at(T.translate(g.uniform(-0.015, 0.015), -r - 0.005, -0.03 + 0.012 * k),
                                                     T.scale(0.82, 1.0, 1.0), T.rotate_x(math.pi / 2)))
    tail = pieces.sweep([(0.06, -0.02, 0.04), (0.15, -0.3, 0.05), (0.13, -0.56, 0.05)], 0.015, sides=5)
    noose = pieces.torus(0.065, 0.014, 14, 5).at(T.translate(0.13, -0.625, 0.05), T.rotate_x(math.pi / 2))
    tie = lashing((0.0, -0.03, 0.0), 0.035, 3, 0.016, 0.01)
    return [(merge(*coil, tail, noose, tie).shaded(g, 0.15), CORDE)]


# ------------------------------------------------------------------------------------------------------ the spade
def spade_parts(v) -> list:
    """The digging spade standing on the tip of its blade: a broad flat stone with a rounded edge, set in the
    split end of a stout stick and lashed, a short cross grip on top."""
    g = v.gen
    path = [(0.0, 0.2, 0.0), (0.004, 0.45, 0.0), (-0.003, 0.72, 0.0), (0.0, 0.94, 0.0)]
    haft = pieces.sweep(path, (0.023, 0.02, 0.019, 0.02), sides=v.sides(8)).shaded(g, 0.1)
    cross = pieces.beam((-0.075, 0.95, 0.0), (0.075, 0.95, 0.0), 0.034, sides=7).shaded(g, 0.1)
    outline = [(-0.062, 0.2), (-0.068, 0.11), (-0.052, 0.045), (-0.022, 0.008), (0.006, 0.0), (0.036, 0.016), (0.058, 0.055),
               (0.066, 0.12), (0.058, 0.2), (0.026, 0.245), (-0.028, 0.245)]
    pts = []
    for x, y in outline:
        x, y = x + g.uniform(-0.004, 0.004), y + g.uniform(-0.003, 0.003)
        rim = 0.003 if y < 0.1 else 0.011
        pts += [(x, y, rim), (x, y, -rim), (x * 0.66, y * 0.66 + 0.05, 0.022), (x * 0.66, y * 0.66 + 0.05, -0.022)]
    blade = pieces.hull(pts)
    centres = blade.face_centres()
    edge = np.hypot(centres[:, 0] / 0.066, (centres[:, 1] - 0.115) / 0.115) > 0.66
    tone = np.where((edge & (centres[:, 1] < 0.11))[:, None], 1.5, g.uniform(0.68, 0.95, (len(blade.faces), 1)))
    blade.colors = np.clip(blade.face_colors() * tone, 0, 1)
    cord = [lashing((0, 0.225, 0), 0.028, 4, 0.013, 0.0068)]
    for lean in (0.7, -0.7):
        a = np.linspace(0, TAU, 13)[:-1]
        ring = np.stack((0.04 * np.cos(a), 0.215 + lean * 0.038 * np.cos(a), 0.028 * np.sin(a)), axis=1)
        cord.append(pieces.sweep(ring, 0.0065, sides=5, closed_path=True))
    wrap = [pieces.torus(0.0215, 0.0058, 9, 4).at(T.translate(0, y, 0), T.rotate_z(0.18)) for y in np.arange(0.73, 0.9, 0.0125)]
    return [(merge(haft, cross), ECORCE), (blade, PIERRE_OUTIL), (merge(*cord).shaded(g, 0.15), CORDE),
            (merge(*wrap).shaded(g, 0.2), PLANCHE_SOMBRE)]


@kit.model("beche", ground=0.02, seed=7501, tags=TAGS + ("outil",))
def spade(v):
    """The digging spade standing on its blade. socket_grip is the hand."""
    m = Model("beche")
    put(m.root, spade_parts(v))
    m.socket("grip", T.translate(0.0, 0.8, 0), T.rotate_y(math.pi / 2))
    return m


def held_spade(v, name: str, bound: bool) -> Model:
    m = Model(name)
    # carried blade up, as the other tools are: the hand low on the haft
    turn = T.compose(T.translate(0.0, 0.74, 0.0), T.rotate_z(math.pi), T.rotate_y(math.radians(20)))
    parts = [(mesh, mat) for mesh, mat in spade_parts(v) if bound or mat.name != CORDE.name]
    put(m.child("outil"), parts, turn)
    put(m.child("main"), hand(v.gen, 0.0305, 0.12))
    m.socket("grip", T.translate(0.0, 0.12, 0), T.rotate_y(math.pi / 2))
    return m


@kit.model("beche_vue", ground=None, seed=7501, tags=TAGS + ("outil", "vue_fps"))
def spade_view(v):
    """The spade in the player's right hand, in first person: nodes 'outil' and 'main'. Placed as
    hachette_pierre_vue."""
    return held_spade(v, "beche_vue", True)


@kit.model("beche_vue_nue", ground=None, seed=7501, tags=TAGS + ("outil", "vue_fps"))
def spade_view_unbound(v):
    """The same before its cord is tied."""
    return held_spade(v, "beche_vue_nue", False)


# ---------------------------------------------------------------------------------------------------- the conch
def conch_parts(v) -> list:
    """A great sea shell to blow into, its spire at y = 0 and its mouth up: 0.3 m."""
    g = v.gen
    n = v.detail(56, 30)
    t = np.linspace(0.0, 1.0, n)
    angle = t * TAU * 3.6
    coil = 0.003 + 0.046 * t ** 1.4
    path = np.stack((coil * np.cos(angle), 0.235 * t ** 0.85, coil * np.sin(angle)), axis=1)
    radii = 0.006 + 0.056 * t ** 1.25
    way = path[-1] - path[-2]
    way = way / np.linalg.norm(way) * 0.55 + np.array((0.0, 0.83, 0.0))
    end = path[-1]
    path = np.concatenate((path, [end + way * 0.035, end + way * 0.068]))
    radii = np.concatenate((radii, [0.064, 0.082]))
    shell = pieces.sweep(path, radii, sides=v.sides(10))
    shell = shell.painted(lambda c, nn: (0.78, 0.6, 0.45) if math.sin(math.atan2(c[2], c[0]) * 3 + c[1] * 150) > 0.55
                          else (1.0, 1.0, 1.0)).shaded(g, 0.06)
    lip = pieces.icosphere(0.062, 1).at(T.translate(*(path[-1] + way * 0.004)), T.scale(1.0, 0.22, 1.0))
    knobs = []
    for k in range(n // 2, n, max(2, n // 14)):
        out = np.array((math.cos(angle[k]), 0.25, math.sin(angle[k])))
        knobs.append(pieces.icosphere(0.011, 0).moved(*(path[k] + out * radii[k] * 0.93)))
    return [(shell, CONQUE), (merge(*knobs).shaded(g, 0.08), CONQUE), (lip, CONQUE_LEVRE)]


@kit.model("conque", seed=7603, tags=TAGS + ("outil",))
def conch(v):
    """The watchman's conch, lying on its side. socket_grip is the hand."""
    m = Model("conque")
    put(m.root, conch_parts(v), T.rotate_z(math.radians(78)))
    m.rest(centre=True)
    m.socket("grip", T.translate(-0.06, 0.06, 0))
    return m


@kit.model("pendu_conque", ground=None, seed=7603, tags=TAGS + ("outil",))
def hung_conch(v):
    """The conch hung by a loop of cord at the lookout."""
    g = v.gen
    m = Model("pendu_conque")
    put(m.root, conch_parts(v), T.translate(0.02, -0.36, 0.06), T.rotate_z(math.radians(18)))
    cords = [pieces.sweep([(0.0, 0.0, 0.0), (x, -0.13, 0.07), (x * 0.6, -0.2, 0.11)], 0.007, sides=4) for x in (-0.07, 0.04)]
    m.add(merge(*cords).shaded(g, 0.1), CORDE)
    return m


@kit.model("conque_vue", ground=None, seed=7603, tags=TAGS + ("outil", "vue_fps"))
def conch_view(v):
    """The conch in the player's right hand, held by its middle, slanted so that the whole shell shows:
    nodes 'outil' and 'main'. Placed as hachette_pierre_vue."""
    m = Model("conque_vue")
    put(m.child("outil"), conch_parts(v), T.translate(0.0, 0.085, 0.0), T.rotate_z(math.radians(120)),
        T.rotate_y(math.radians(290)), T.translate(0.0, -0.14, 0.0))
    put(m.child("main"), hand(v.gen, 0.043, 0.09, thumb_to=100.0))
    m.socket("grip", T.translate(0.0, 0.09, 0), T.rotate_y(math.pi / 2))
    return m
