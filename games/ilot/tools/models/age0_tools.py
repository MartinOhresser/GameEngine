"""Age 0: the workbench where logs are sawn into planks, and the stone pick.

Front of every model: +z. Tools held in first person are authored as the hatchet is (age0_camp.py)."""

from __future__ import annotations

import math

import numpy as np

from age0 import CUT_DARK, CUT_WOOD, ECORCE_CLAIRE, put
from age0_camp import BOIS_DUR, SILEX, STRIKE, lashing
from common import (CORDE, CUIR, ECORCE, PLANCHE, PLANCHE_CLAIRE, POTEAU, SABLE, TAU, M, Material, Mesh, Model, T,
                    hand, kit, merge, noise, pieces)

TAGS = ("age0",)

SCIURE = M("sciure", 0xD9BC85, 1.0)
AUBIER = M("aubier", 0xCBA56E, 0.85)
SILEX_SCIE = M("silex_scie", 0x8E9296, 0.6)
SILEX_VIF = M("silex_vif", 0xC4C6C2, 0.5)
# so that the bare bench and its log are drawn as the bench at work is
ETABLI_SEED = sum((i + 1) * ord(c) for i, c in enumerate("etabli"))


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


LOG_LENGTH, LOG_RADIUS = 0.68, 0.095     # the log one picks up, and lays on the workbench
LOG_SEED = 7306 * 7919                    # of 'rondin': the log on the bench is that very one


def short_log(m: Model, g, sides: int, *at) -> None:
    """The log that is picked up, lying along x on y = 0: ridged pale bark and sawn ends."""
    bark = pieces.cylinder(LOG_RADIUS, LOG_LENGTH, sides, caps=False)
    bark = bark.painted(lambda c, n: (1.0, 1.0, 1.0) if math.sin(math.atan2(c[2], c[0]) * 11) > 0.2 else (0.8, 0.78, 0.76))
    lying = T.compose(T.translate(LOG_LENGTH / 2, LOG_RADIUS, 0), T.rotate_z(math.pi / 2))
    m.add(bark.shaded(g, 0.12), ECORCE_CLAIRE, *at, lying)
    for end, way in ((-LOG_LENGTH / 2, math.pi / 2), (LOG_LENGTH / 2, -math.pi / 2)):
        face = T.compose(T.translate(end, LOG_RADIUS, 0), T.rotate_z(way))
        for mesh, material in sawn_face(LOG_RADIUS * 0.97, sides):
            m.add(mesh, material, *at, face)


def bench(v) -> tuple:
    """The workbench in three parts that share one origin: the trestles with their sawdust, the log
    they carry, and what a day of work leaves (the cut and the saw in it, the boards against it)."""
    g = v.gen
    stand, loaded, work = Model("etabli_nu"), Model("rondin_etabli"), Model("etabli")
    R, top = LOG_RADIUS, 0.78
    axis = top - R
    cross = axis - 0.255                                      # low enough for the log to rest in the V of the legs
    wood, ties = [], []
    for x in (-0.21, 0.21):
        for side in (-1, 1):
            foot = np.array((x + g.uniform(-0.012, 0.012) + side * 0.022, 0.0, side * 0.24))
            through = np.array((x + side * 0.022, cross, 0.0))
            end = foot + (through - foot) * 1.75
            wood.append(pieces.beam(foot, end, 0.055, sides=6))
        ties.append(lashing((x, cross, 0.0), 0.047, 3, 0.012, 0.0075, tilt=math.pi / 2))
    wood.append(pieces.beam((-0.29, 0.17, -0.115), (0.29, 0.175, -0.115), 0.04, sides=5))
    stand.add(merge(*wood).shaded(g, 0.15), POTEAU)
    stand.add(merge(*ties).shaded(g, 0.15), CORDE)

    short_log(loaded, noise.rng(LOG_SEED), v.sides(10), T.translate(0, top - 2 * R, 0))
    # the cut: a pale slot, and the frame saw standing in it, its blade across the log
    cut = 0.13
    work.add(pieces.box(0.016, 0.11, 0.155).moved(cut, top - 0.1, 0.0), AUBIER)
    put(work.root, saw_parts(v), T.compose(T.translate(cut, top - 0.075, 0), T.rotate_y(math.pi / 2),
                                           T.translate(-SAW_LENGTH / 2, 0, 0)))

    dust = [pieces.blob(1.0, g, subdivisions=1, lumpiness=0.25).at(T.translate(x, -0.008, z), T.scale(r, h, r))
            for x, z, r, h in ((cut, 0.05, 0.13, 0.038), (cut - 0.14, -0.06, 0.07, 0.022), (cut + 0.11, 0.13, 0.05, 0.02))]
    stand.add(merge(*dust).shaded(g, 0.16), SCIURE)
    for k, (x, lean) in enumerate(((-0.22, 0.0), (-0.085, 0.05))):    # the boards already sawn
        board = pieces.box(0.12, 0.6, 0.026, bevel=0.006)
        work.add(board.shaded(g, 0.12), PLANCHE_CLAIRE if k else PLANCHE,
                 T.compose(T.translate(x, 0.0, 0.33 + 0.012 * k), T.rotate_z(lean), T.rotate_x(-0.36)))
    for part in (stand, work):
        part.socket("travail", T.translate(cut, top, 0.6), T.rotate_y(math.pi))
    # the sawdust lies lowest: the same lift for the three parts keeps them on one another
    lift = -stand.bounds()[0][1]
    for part in (stand, loaded, work):
        part.root.parts = [(mesh.moved(0, lift, 0), material) for mesh, material in part.root.parts]
        for socket in part.root.children:
            socket.matrix = T.translate(0, lift, 0) @ socket.matrix
    return stand, loaded, work


@kit.model("etabli", lods=2, ground=0.04, tags=TAGS + ("camp", "meuble", "chantier"))
def etabli(v):
    """The workbench at work: two crossed trestles carrying a log, a frame saw standing in its cut,
    sawdust under it, the first boards leaning against it. 0.7 m long, to the measure of the log one picks up, its top at 0.79 m."""
    stand, loaded, work = bench(v)
    work.root.parts = stand.root.parts + loaded.root.parts + work.root.parts
    return work


@kit.model("etabli_nu", lods=2, ground=0.04, seed=ETABLI_SEED, tags=TAGS + ("camp", "meuble", "chantier"))
def etabli_nu(v):
    """The same trestles with nothing on them, waiting for a log ('rondin_etabli', at the same place)."""
    return bench(v)[0]


@kit.model("rondin_etabli", ground=None, seed=ETABLI_SEED, tags=TAGS + ("ressource",))
def rondin_etabli(v):
    """The log that lies on the trestles, to be shown over 'etabli_nu' at the same place."""
    return bench(v)[1]


# ---------------------------------------------------------------------- the saw
SAW_LENGTH, SAW_HEIGHT, SAW_GRIP = 0.54, 0.31, 0.11


def saw_parts(v) -> list:
    """The frame saw standing on its teeth, along x from 0: two arms of wood, a bar between them, a
    toothed blade of knapped stone below and a twisted cord above that a stick winds tight."""
    g = v.gen
    L, H = SAW_LENGTH, SAW_HEIGHT
    arms = []
    for x, inwards in ((0.0, 1.0), (L, -1.0)):
        path = [(x - inwards * 0.004, 0.0, 0.0), (x, 0.045, 0.0), (x + inwards * 0.01, 0.17, 0.0), (x + inwards * 0.03, H, 0.0),
                (x + inwards * 0.034, H + 0.022, 0.0)]
        arms.append(pieces.sweep(path, (0.022, 0.02, 0.019, 0.017, 0.02), sides=v.sides(7), scale_xy=(1.0, 0.8)))
    bar = pieces.sweep([(0.012, 0.17, 0.0), (L - 0.012, 0.17, 0.0)], 0.013, sides=v.sides(6))
    wood = merge(*arms, bar).shaded(g, 0.1)
    # the blade: a strip chipped on its back, its teeth paler where the stone was struck
    edges = np.linspace(0.004, L - 0.004, 9)
    backs = 0.062 + g.uniform(-0.006, 0.008, len(edges))
    strip = [pieces.hull([(x, y, z) for x, top in ((a, ha), (b, hb)) for y in (0.028, top) for z in (-0.0055, 0.0055)])
             for a, b, ha, hb in zip(edges, edges[1:], backs, backs[1:])]
    strip = merge(*strip)
    strip.colors = np.clip(strip.face_colors() * g.uniform(0.62, 0.9, (len(strip.faces), 1)), 0, 1)
    teeth = []
    step = (L - 0.06) / 13
    for k in range(13):
        x = 0.03 + step * k
        teeth.append(pieces.hull([(x, 0.03, -0.005), (x, 0.03, 0.005), (x + step, 0.03, -0.005), (x + step, 0.03, 0.005),
                                  (x + step * 0.78, 0.001, 0.0)]))
    teeth = merge(*teeth).painted((1.0, 1.0, 1.0))
    ties = [lashing((x, 0.045, 0.0), 0.023, 3, 0.012, 0.0062) for x in (0.0, L)]
    twist = np.linspace(0.0, 1.0, v.detail(40, 20))
    cords = []
    for phase in (0.0, math.pi):
        a = twist * TAU * 5 + phase
        path = np.stack((0.03 + (L - 0.06) * twist, H - 0.004 + 0.0055 * np.cos(a), 0.0055 * np.sin(a)), axis=1)
        cords.append(pieces.sweep(path, 0.0046, sides=4))
    ties += [lashing((x, H - 0.004, 0.0), 0.02, 3, 0.011, 0.0055) for x in (0.029, L - 0.029)]
    stick = pieces.sweep([(L / 2 - 0.012, H + 0.035, 0.01), (L / 2, H - 0.004, 0.012), (L / 2 + 0.03, 0.155, 0.018)],
                         (0.0085, 0.01, 0.0085), sides=v.sides(6))
    wrap = [pieces.torus(0.021, 0.0055, 9, 4).at(T.translate(np.interp(y, (0.045, 0.17), (0.0, 0.01)), y, 0), T.rotate_z(0.18))
            for y in np.arange(0.075, 0.15, 0.0125)]
    return [(wood, BOIS_DUR), (stick.shaded(g, 0.1), ECORCE), (strip, SILEX_SCIE), (teeth.shaded(g, 0.12), SILEX_VIF),
            (merge(*ties, *cords).shaded(g, 0.12), CORDE), (merge(*wrap).shaded(g, 0.2), CUIR)]


@kit.model("scie", ground=0.03, seed=7401, tags=TAGS + ("outil",))
def scie(v):
    """A frame saw with a stone blade, standing on its teeth along x, 0.6 m long: for the stores, or
    leaning on a wall. socket_grip is the hand."""
    m = Model("scie")
    put(m.root, saw_parts(v), T.translate(-SAW_LENGTH / 2, 0, 0))
    m.socket("grip", T.translate(-SAW_LENGTH / 2 + 0.006, SAW_GRIP, 0), T.rotate_y(math.pi / 2))
    return m


# The blade goes forward and to the left of the right hand, so that the frame is seen and not its edge.
ACROSS = T.rotate_y(math.radians(125))


@kit.model("scie_vue", ground=None, seed=7401, tags=TAGS + ("outil", "vue_fps"))
def scie_vue(v):
    """The saw in the player's right hand, seen in first person: nodes 'outil' and 'main', held by its
    near arm."""
    m = Model("scie_vue")
    put(m.child("outil"), saw_parts(v), ACROSS)
    at = T.apply(ACROSS, np.array(((0.006, 0.0, 0.0),)))[0]
    put(m.child("main"), hand(v.gen, 0.0235, SAW_GRIP), T.translate(*at))
    m.socket("grip", T.translate(*(at + (0, SAW_GRIP, 0))), T.rotate_y(math.pi / 2))
    return m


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
