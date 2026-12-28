"""Age 0: the workbench where logs are sawn into planks, and the stone pick.

Front of every model: +z. Tools held in first person are authored as the hatchet is (age0_camp.py)."""

from __future__ import annotations

import math

import numpy as np

from age0 import CUT_DARK, CUT_WOOD, put
from age0_camp import SILEX, STRIKE, lashing
from common import (CORDE, CUIR, ECORCE, PLANCHE, PLANCHE_CLAIRE, POTEAU, SABLE, TAU, M, Material, Mesh, Model, T,
                    hand, kit, merge, pieces)

TAGS = ("age0",)

SCIURE = M("sciure", 0xD9BC85, 1.0)
AUBIER = M("aubier", 0xCBA56E, 0.85)


# ---------------------------------------------------------------------- the workbench
def sawn_face(radius: float, sides: int) -> list:
    """The end of a log facing up at y = 0, drawn with few triangles (heaps hold many): pale wood, one
    ring, the heart."""
    angles = np.arange(sides) * TAU / sides
    ring = [(r * radius * math.cos(a), 0.0125, -r * radius * math.sin(a)) for r in (0.62, 0.52) for a in angles]
    faces = []
    for i in range(sides):
        j = (i + 1) % sides
        faces += [(i, j, sides + j), (i, sides + j, sides + i)]
    return [(pieces.cylinder(radius, 0.012, sides), CUT_WOOD), (Mesh(np.array(ring), faces, closed=False), CUT_DARK),
            (pieces.cylinder(radius * 0.11, 0.015, 5), CUT_DARK)]


def log_along_x(m: Model, g, at, length: float, radius: float, sides: int = 10) -> None:
    """A log lying along x, its middle at at: bark around, pale sawn faces."""
    x, y, z = at
    bark = pieces.cylinder(radius, length, sides, caps=False).shaded(g, 0.18)
    m.add(bark, ECORCE, T.compose(T.translate(x + length / 2, y, z), T.rotate_z(math.pi / 2)))
    for end, way in ((-length / 2, math.pi / 2), (length / 2, -math.pi / 2)):
        face = T.compose(T.translate(x + end, y, z), T.rotate_z(way))
        for mesh, material in sawn_face(radius * 0.97, sides):
            m.add(mesh, material, face)


@kit.model("etabli", lods=2, ground=0.04, tags=TAGS + ("camp", "meuble", "chantier"))
def etabli(v):
    """The workbench where logs are sawn into planks: two crossed trestles carrying a log, a frame saw
    standing in its cut, sawdust under it, the first boards leaning against it. 1.9 m long, the log's top
    at 0.86 m."""
    g = v.gen
    m = Model("etabli")
    R, top = 0.15, 0.86
    axis = top - R
    cross = axis - R * 1.3                                    # where the two legs of a trestle cross
    wood, ties = [], []
    for x in (-0.62, 0.62):
        for side in (-1, 1):
            foot = np.array((x + g.uniform(-0.02, 0.02) + side * 0.035, 0.0, side * 0.34))
            through = np.array((x + side * 0.035, cross, 0.0))
            end = foot + (through - foot) * 1.55
            wood.append(pieces.beam(foot, end, 0.085, sides=6))
        ties.append(lashing((x, cross, 0.0), 0.075, 3, 0.018, 0.011, tilt=math.pi / 2))
    wood.append(pieces.beam((-0.78, 0.2, -0.16), (0.78, 0.21, -0.16), 0.06, sides=5))
    m.add(merge(*wood).shaded(g, 0.15), POTEAU)
    m.add(merge(*ties).shaded(g, 0.15), CORDE)

    log_along_x(m, g, (-0.04, axis, 0.0), 1.84, R, v.sides(10))
    # the cut: a pale slot, and the frame saw standing in it, its blade across the log
    cut = 0.3
    m.add(pieces.box(0.022, 0.2, 0.25).moved(cut, top - 0.19, 0.0), AUBIER)
    saw = []
    for z in (-0.34, 0.34):
        saw.append(pieces.beam((cut, top - 0.13, z), (cut, top + 0.3, z * 1.06), 0.036, sides=6))
    saw.append(pieces.beam((cut, top + 0.1, -0.35), (cut, top + 0.1, 0.35), 0.026, sides=5))
    m.add(merge(*saw).shaded(g, 0.1), POTEAU)
    blade = [pieces.box(0.008, 0.038, 0.68).moved(cut, top - 0.105, 0.0)]
    for z in np.arange(-0.29, 0.3, 0.052 if v.lod == 0 else 0.11):   # its teeth
        blade.append(pieces.hull([(cut - 0.004, top - 0.105, z - 0.02), (cut - 0.004, top - 0.105, z + 0.02),
                                  (cut + 0.004, top - 0.105, z - 0.02), (cut + 0.004, top - 0.105, z + 0.02),
                                  (cut, top - 0.14, z)]))
    m.add(merge(*blade).shaded(g, 0.2), SILEX)
    cord = pieces.rope((cut, top + 0.29, -0.355), (cut, top + 0.29, 0.355), 0.009, segments=2, sides=4)
    m.add(merge(cord, lashing((cut, top + 0.29, 0.0), 0.014, 3, 0.012, 0.006, tilt=math.pi / 2)), CORDE)

    dust = [pieces.blob(1.0, g, subdivisions=1, lumpiness=0.25).at(T.translate(x, -0.012, z), T.scale(r, h, r))
            for x, z, r, h in ((cut, 0.06, 0.2, 0.06), (cut - 0.2, -0.08, 0.11, 0.035), (cut + 0.18, 0.2, 0.08, 0.03))]
    m.add(merge(*dust).shaded(g, 0.16), SCIURE)
    for k, (x, lean) in enumerate(((-0.42, 0.0), (-0.16, 0.05))):     # the boards already sawn
        board = pieces.box(0.22, 0.86, 0.042, bevel=0.01)
        m.add(board.shaded(g, 0.12), PLANCHE_CLAIRE if k else PLANCHE,
              T.compose(T.translate(x, 0.0, 0.5 + 0.02 * k), T.rotate_z(lean), T.rotate_x(-0.4)))
    m.socket("travail", T.translate(cut, top, 0.75), T.rotate_y(math.pi))
    return m.rest()


# ---------------------------------------------------------------------- the pick
def pick_parts(v) -> list:
    """The stone pick standing on y = 0: a straight stout haft, a long stone head pointed at both ends,
    lashed across it, a leather grip."""
    g = v.gen
    t = np.linspace(0, 1, 9)
    path = np.stack((0.012 * np.sin(t * math.pi) - 0.004 * t, 0.56 * t, np.zeros_like(t)), axis=1)
    radii = 0.0205 * np.array((1.35, 1.08, 1.0, 1.0, 0.98, 1.0, 1.08, 1.18, 1.0))
    haft = pieces.sweep(path, radii, sides=8)
    haft = haft.painted(lambda c, n: (1.45, 1.3, 1.1) if c[1] < 0.2 else (1.0, 1.0, 1.0))
    haft.colors = np.clip(haft.face_colors() * 0.72, 0, 1)
    y = 0.48
    # rings of the head from one point to the other: (x, its middle's drop, half height, half depth)
    pts = []
    for x, drop, high, deep in ((-0.215, -0.062, 0.004, 0.003), (-0.14, -0.024, 0.02, 0.016), (-0.06, 0.0, 0.032, 0.028),
                                (0.05, 0.0, 0.034, 0.03), (0.14, -0.022, 0.022, 0.018), (0.235, -0.07, 0.003, 0.003)):
        rings = []
        for k in range(6):
            a = k * TAU / 6 + 0.3
            rings.append((x + g.uniform(-0.006, 0.006), drop + high * math.sin(a) * g.uniform(0.85, 1.2),
                          deep * math.cos(a) * g.uniform(0.85, 1.2)))
        pts.append(rings)
    head = merge(*[pieces.hull(a + b) for a, b in zip(pts, pts[1:])])
    head = head.painted(lambda c, n: (1.5, 1.5, 1.55) if abs(c[0] - 0.01) > 0.17 else (1.0, 1.0, 1.0))
    head.colors = np.clip(head.face_colors() * g.uniform(0.45, 0.66, (len(head.faces), 1)), 0, 1)
    head = head.moved(0.0, y, 0)
    cord = []
    for lean in (0.85, -0.85):
        a = np.linspace(0, TAU, 13)[:-1]
        ring = np.stack((0.045 * np.cos(a), y + lean * 0.05 * np.cos(a), 0.04 * np.sin(a)), axis=1)
        cord.append(pieces.sweep(ring, 0.0072, sides=5, closed_path=True))
    cord.append(lashing((path[7][0], y + 0.052, 0), 0.026, 3, 0.012, 0.0065))
    cord.append(lashing((path[6][0], y - 0.062, 0), 0.026, 4, 0.012, 0.0065))
    wrap = [pieces.torus(0.0222, 0.006, 9, 4).at(T.translate(np.interp(yy, path[:, 1], path[:, 0]), yy, 0), T.rotate_z(0.18))
            for yy in np.arange(0.045, 0.2, 0.0125)]
    return [(haft.shaded(g, 0.08), ECORCE), (head, SILEX), (merge(*cord).shaded(g, 0.15), CORDE),
            (merge(*wrap).shaded(g, 0.2), CUIR)]


@kit.model("pioche", ground=0.03, seed=7201, tags=TAGS + ("outil",))
def pioche(v):
    """A stone pick, to break stone: a long head pointed at both ends. socket_grip is the hand."""
    m = Model("pioche")
    put(m.root, pick_parts(v))
    m.socket("grip", T.translate(0.008, 0.12, 0), T.rotate_y(math.pi / 2))
    return m


@kit.model("pioche_vue", ground=None, seed=7201, tags=TAGS + ("outil", "vue_fps"))
def pioche_vue(v):
    """The pick in the player's right hand, seen in first person: nodes 'outil' and 'main'. Placed and
    struck as hachette_pierre_vue."""
    m = Model("pioche_vue")
    put(m.child("outil"), pick_parts(v), STRIKE)
    put(m.child("main"), hand(v.gen, 0.0285, 0.12), T.translate(*T.apply(STRIKE, np.array(((0.009, 0.0, 0.0),)))[0]))
    m.socket("grip", T.translate(0.008, 0.12, 0), T.rotate_y(math.pi / 2))
    return m
