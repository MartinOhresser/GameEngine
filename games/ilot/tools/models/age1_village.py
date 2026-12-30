"""Age 1, what the hamlet of stone still needs: the small stone house, the building sites of the hut,
smokehouse, oven, pen and store, the common store and its heaps, the quarry, the sawing yard, the
fisher's shelter, the turns of the path, the palisade, the saplings and the dugout canoe.

A building site has the name of what it becomes: 'x_chantier_a', '_b' (and '_c' for the large ones),
then 'x', all with the same origin and footprint. Front of every model: +z."""

from __future__ import annotations

import math

import numpy as np

from age0 import put
from age0_camp import hatchet_parts, lashing, mallet_parts
from age0_house import PIERRE_CHAUDE, Masonry, heap_into, stone
from age0_tools import pick_parts, saw_parts
from age1 import (standing, ARGILE, ARGILE_FOUR, BOIS_NEUF, FILET, PIERRE_DRESSEE, TERRE, TERRE_BATTUE, TERRE_CUITE, VIVANT,
                  hanging_fish, logs, pot, stick, stones)
from age1_ateliers import atelier, drawings, planks, shelves
from age1_racks import put_down
from common import (CHAUME, CHAUME_PALME, CORDE, FEUILLAGE, FEUILLAGE_SOMBRE, HERBE, M, PIERRE,
                    PIERRE_SOMBRE, PLANCHE, PLANCHE_CLAIRE, PLANCHE_SOMBRE, POTEAU, TAU, Mesh, Model, T, hand, kit, lin,
                    merge, pieces, plank_wall, rock_face)

TAGS = ("age1",)
SITE = TAGS + ("batiment", "chantier")

TORCHIS = M("torchis", 0xB89A70, 0.95, tint=True)
PORTE = M("porte", 0x5A3A26, 0.75, tint=True)
NUIT_DEDANS = M("dedans", 0x1A120C, 1.0)          # what is seen through an open window
LUMIERE_FENETRE = M("lumiere_fenetre", 0x110800, 0.6, emissive=0xFF8A34, emissive_strength=2.2)
COCO = M("coco_tas", 0x6E4A2C, 0.85)
PIERRE_VIVE = M("pierre_vive", 0xD9CCB0, 0.85)
PIROGUE = M("bois_pirogue", 0x8A6440, 0.8)


# ---------------------------------------------------------------------- what every site has
def stake_out(m, g, w: float, d: float, margin: float = 0.3, x: float = 0.0, z: float = 0.0) -> None:
    """Four stakes and their cords around a footprint."""
    hx, hz = w / 2 + margin, d / 2 + margin
    corners = [(x - hx, z - hz), (x + hx, z - hz), (x + hx, z + hz), (x - hx, z + hz)]
    stakes, cords = [], []
    for k, (cx, cz) in enumerate(corners):
        nx, nz = corners[(k + 1) % 4]
        stakes.append(pieces.beam((cx, 0, cz), (cx + g.uniform(-0.03, 0.03), 0.55, cz), 0.08, sides=5))
        cords.append(pieces.rope((cx, 0.47, cz), (nx, 0.47, nz), 0.012, sag=0.05, segments=6, sides=3))
    m.add(merge(*stakes).shaded(g, 0.15), POTEAU)
    m.add(merge(*cords), CORDE)


def plank_pile(m, g, x: float, z: float, yaw: float = 0.0, layers: int = 3, length: float = 1.6) -> None:
    boards = []
    for row in range(layers):
        for k in range(3 - (row == layers - 1)):
            p = pieces.plank(length * g.uniform(0.9, 1.05), 0.2, 0.05, g, wobble=0.03)
            boards.append(p.moved(g.uniform(-0.06, 0.06), row * 0.056, (k - 1) * 0.22).shaded(g, 0.12))
    m.add(merge(*boards), PLANCHE_CLAIRE, T.translate(x, 0, z), T.rotate_y(yaw))


def pole_pile(m, g, x: float, z: float, yaw: float = 0.0, count: int = 6, length: float = 2.0) -> None:
    poles = []
    for k in range(count):
        row, col = divmod(k, 3)
        L = length * g.uniform(0.85, 1.05)
        y = 0.05 + row * 0.09
        poles.append(stick((-L / 2, y, (col - 1) * 0.11 + row * 0.05), (L / 2, y, (col - 1) * 0.11 + row * 0.05), 0.05, 6))
    m.add(merge(*poles).shaded(g, 0.18), POTEAU, T.translate(x, 0, z), T.rotate_y(yaw))


def palm_leaf(g, length: float, width: float, segments: int) -> Mesh:
    """A big leaf along +x, a little folded, in one of the tones leaves dry to."""
    leaf = pieces.frond(length, width, droop=0.06, segments=segments, gen=g, rise=0.0, fold=0.16, rachis=0.016)
    tone = ((1.0, 1.0, 1.0), (0.78, 0.95, 0.66), (0.92, 0.8, 0.6), (1.0, 0.92, 0.74))[int(g.integers(0, 4))]
    return leaf.painted(tone).shaded(g, 0.18)


def leaf_bundles(m, g, x: float, z: float, count: int = 3, yaw: float = 0.0) -> None:
    """Big leaves tied in bundles, waiting to go on a roof."""
    leaves, bands = [], []
    here = T.compose(T.translate(x, 0, z), T.rotate_y(yaw))
    for k in range(count):
        at = T.translate((k % 3) * 0.08 - 0.1, 0.05 + 0.13 * (k // 3), (k % 3) * 0.36 - 0.36)
        for i in range(5):
            spread = T.compose(T.translate(-0.55, 0.012 * i, (i - 2) * 0.035), T.rotate_y((i - 2) * 0.07))
            leaves.append(palm_leaf(g, 1.15, 0.3, 6).transformed(spread).transformed(at))
        bands.append(pieces.torus(0.09, 0.014, 8, 4).at(T.translate(-0.3, 0.04, 0), T.rotate_z(math.pi / 2),
                                                          T.scale(1.0, 1.0, 1.7)).transformed(at))
    m.add(merge(*leaves), CHAUME_PALME, here)
    m.add(merge(*bands), CORDE, here)


def leaf_roof(m, g, w: float, d: float, rise: float, y: float, overhang: float = 0.35, rows: int = 4,
              width: float = 0.42, segments: int = 6, poles: bool = True, place=None, sides=(-1, 1), mat=CHAUME_PALME) -> None:
    """A gable roof of big leaves (ridge along x) over walls w by d whose top is at y: rows of leaves
    laid from the eaves up, each covering the one below, held down by poles lashed across."""
    slope = math.atan2(rise, d / 2)
    run = (d / 2 + overhang) / math.cos(slope)
    half = w / 2 + 0.22
    place = T.translate(0, y, 0) if place is None else place
    under, leaves = [], []
    for side in sides:
        eave_z, eave_y = side * run * math.cos(slope), rise - run * math.sin(slope)
        under.append(pieces.hull([(x, py + dy, pz) for x in (-half, half) for py, pz in ((rise, 0.0), (eave_y, eave_z))
                                  for dy in (-0.05, 0.0)]))
        long = run / rows * 1.75
        for row in range(rows):
            end = run - row * (run - long) / max(1, rows - 1)
            start = max(0.0, end - long)
            count = int(math.ceil(2 * half / (width * 0.52))) + 1
            for k in range(count):
                x = -half + 2 * half * k / (count - 1) + g.uniform(-0.05, 0.05)
                lift = 0.035 + 0.022 * row + 0.008 * (k % 3)
                at = T.compose(T.translate(x, rise - start * math.sin(slope) + lift, side * start * math.cos(slope)),
                               T.rotate_y(-side * math.pi / 2 + g.uniform(-0.09, 0.09)), T.rotate_z(-slope))
                leaves.append(palm_leaf(g, (end - start) * g.uniform(1.0, 1.14), width, segments).transformed(at))
    m.add(merge(*under).shaded(g, 0.1).painted((0.62, 0.62, 0.5)), mat, place)
    m.add(merge(*leaves), mat, place)
    if not poles:
        return
    ridge = [pieces.beam((-half - 0.1, rise + 0.15, 0.0), (half + 0.1, rise + 0.15, 0.0), 0.11)]
    ties = []
    for side in sides:
        u = run * 0.62
        py, pz = rise - u * math.sin(slope) + 0.17, side * u * math.cos(slope)
        ridge.append(pieces.beam((-half, py, pz), (half, py, pz), 0.07, sides=6))
        for x in (-half + 0.25, 0.0, half - 0.25):
            ties.append(pieces.beam((x, rise + 0.19, 0.0), (x, py + 0.04, pz), 0.025, sides=4))
    m.add(merge(*ridge).shaded(g, 0.12), POTEAU, place)
    m.add(merge(*ties), CORDE, place)


def rafters(g, w: float, d: float, rise: float, overhang: float = 0.3, count: int = 5):
    """The bare timbers of a gable roof (ridge along x) over walls whose top is at y = 0."""
    parts = [pieces.beam((-w / 2 - 0.2, rise, 0), (w / 2 + 0.2, rise, 0), 0.11)]
    for z in (-d / 2 + 0.1, d / 2 - 0.1):
        parts.append(pieces.beam((-w / 2 - 0.1, 0.04, z), (w / 2 + 0.1, 0.04, z), 0.1))
    drop = rise * overhang / (d / 2)
    for x in np.linspace(-w / 2 + 0.1, w / 2 - 0.1, count):
        for side in (-1, 1):
            parts.append(pieces.beam((x, -drop, side * (d / 2 + overhang)), (x, rise + 0.08, -side * 0.04), 0.075, sides=6))
    return merge(*parts).shaded(g, 0.14)


def jar(g, s: float = 1.0) -> list:
    """A closed jar of clay, light enough to stand by dozens: [(mesh, material)]."""
    body = pieces.lathe([(0.09, 0.0), (0.18, 0.12), (0.18, 0.24), (0.08, 0.4), (0.1, 0.44), (0.05, 0.5), (0.0, 0.5)], 9)
    return [(body.transformed(T.scale(s, s, s)).shaded(g, 0.12), TERRE_CUITE)]


def coconuts(g, count: int, spread: float, rise: float = 0.0, detail: int = 1) -> list:
    """A heap of coconuts: [(mesh, material)]. detail 0 for the heaps, seen from a little way."""
    nuts = []
    for k in range(count):
        a, r = k * 2.4, spread * math.sqrt((k + 0.2) / count)
        y = rise * max(0.0, 1 - r / spread)
        nuts.append(pieces.icosphere(g.uniform(0.085, 0.1), detail).at(T.translate(r * math.cos(a), 0.075 + y, r * math.sin(a)),
                                                                  T.rotate_y(a), T.scale(1.0, 0.92, 1.12)).shaded(g, 0.2))
    return [(merge(*nuts), COCO)]


# ---------------------------------------------------------------------- the small stone house
HW, HD, HWALL, HH, HRISE = 3.8, 3.2, 0.3, 2.04, 1.05
@kit.model("devant_porte", variants=4, ground=0.05, tags=TAGS + ("decor", "meuble"))
def doorstep(v):
    """What lies by the door of a house, to tell one from another, against a wall that runs along x (the
    wall behind, at -z): a (a woodpile and its chopping block), b (jars and a bowl), c (a bench of split
    logs with a basin of stone), d (fish drying on a line between two stakes)."""
    g = v.gen
    m = Model("devant_porte")
    if v.index == 0:
        pole_pile(m, g, -0.15, 0.0, math.pi / 2, 6, 0.9)
        for mesh, mat in stump(g, 0.6, 0.05, 0.17, 0.34):
            m.add(mesh, mat)
    elif v.index == 1:
        for x, z, k in ((-0.45, 0.0, 1.0), (0.0, -0.05, 0.8), (0.4, 0.06, 0.65)):
            for mesh, mat in jar(g, k):
                m.add(mesh, mat, T.translate(x, 0.0, z))
        m.add(pieces.lathe([(0.0, 0.0), (0.12, 0.02), (0.19, 0.1), (0.16, 0.1), (0.1, 0.04), (0.0, 0.035)], 9)
              .moved(0.2, 0.0, 0.3).shaded(g, 0.1), PORTE)
    elif v.index == 2:
        halves = [pieces.beam((-0.75, 0.4, z), (0.75, 0.4, z), 0.15, sides=7) for z in (-0.07, 0.07)]
        legs = [pieces.cylinder(0.11, 0.38, 7).moved(x, 0.0, 0.0) for x in (-0.55, 0.55)]
        m.add(merge(*halves, *legs).shaded(g, 0.12), POTEAU)
        basin = pieces.lathe([(0.0, 0.0), (0.22, 0.0), (0.26, 0.2), (0.2, 0.2), (0.17, 0.08), (0.0, 0.08)], 8)
        m.add(basin.moved(1.1, 0.0, 0.0).shaded(g, 0.12), PIERRE)
    else:
        stakes = [pieces.beam((x, 0.0, 0.0), (x, 1.35, 0.0), 0.07, sides=6) for x in (-0.8, 0.8)]
        m.add(merge(*stakes).shaded(g, 0.15), POTEAU)
        m.add(pieces.rope((-0.8, 1.28, 0.0), (0.8, 1.28, 0.0), 0.012, sag=0.06, segments=8, sides=3), CORDE)
        for k in range(5):
            x = -0.52 + 0.26 * k
            m.add(smoked(g, 0.3), VIVANT, T.translate(x, 1.07 + 0.02 * abs(k - 2), 0.0), T.rotate_z(-math.pi / 2))
    return m


def yard_frame(m, g, v, roof: bool) -> None:
    posts = [stick((x, 0, z), (x, h, z), 0.08, v.sides(8)) for x in (-1.3, 1.3) for z, h in ((-0.9, 2.25), (0.8, 1.9))]
    beams = [pieces.beam((-1.45, h, z), (1.45, h, z), 0.1) for z, h in ((-0.9, 2.28), (0.8, 1.93))]
    beams += [pieces.beam((x, 2.33, -1.1), (x, 1.93, 1.1), 0.09) for x in (-1.3, 0.0, 1.3)]
    m.add(merge(*posts, *beams).shaded(g, 0.13), POTEAU)
    if not roof:
        return
    n = v.detail(12, 6)
    boards = [pieces.plank(2.4, 2.9 / n - 0.015, 0.045, g, wobble=0.03)
              .at(T.translate(-1.45 + (k + 0.5) * 2.9 / n, 2.17 + 0.012 * (k % 2), 0.0), T.rotate_x(math.radians(10.3)),
                  T.rotate_y(math.pi / 2)).shaded(g, 0.18) for k in range(n)]
    m.add(merge(*boards), PLANCHE)


@kit.model("poste_bati", lods=2, ground=0.05, tags=TAGS + ("batiment", "atelier"))
def building_yard(v):
    """The builder's place: a light roof of planks on four posts, a heavy bench with its pegs and wedges,
    a trestle with a beam being squared, timber put by. 'socket_travail' at the bench."""
    g = v.gen
    m = Model("poste_bati")
    yard_frame(m, g, v, True)
    top = pieces.box(1.7, 0.13, 0.62, bevel=0.02).moved(-0.2, 0.72, -0.35)
    legs = [pieces.beam((-0.2 + x, 0.0, -0.35 + z), (-0.2 + x * 0.9, 0.74, -0.35 + z * 0.8), 0.11)
            for x in (-0.72, 0.72) for z in (-0.24, 0.24)]
    m.add(merge(top, *legs).shaded(g, 0.12), PLANCHE_SOMBRE)
    pegs = [pieces.beam((-0.75 + 0.07 * k, 0.87, -0.45 + 0.03 * (k % 3)), (-0.73 + 0.07 * k, 0.87, -0.2), 0.03, sides=6)
            for k in range(6)]
    wedges = [pieces.hull([(0.0, 0.85, 0.0), (0.2, 0.85, 0.035), (0.2, 0.85, -0.035), (0.0, 0.93, 0.0), (0.0, 0.85, 0.05)])
              .moved(0.15 + 0.24 * k, 0, -0.35 - 0.06 * k) for k in range(2)]
    m.add(merge(*pegs, *wedges).shaded(g, 0.15), PLANCHE_CLAIRE)
    horses = []
    for x in (-0.55, 0.75):
        horses.append(pieces.beam((x, 0.42, 0.57), (x, 0.42, 1.17), 0.09))
        horses += [pieces.beam((x + s * 0.2, 0.0, 0.87 + t * 0.26), (x, 0.42, 0.87 + t * 0.22), 0.06, sides=6)
                   for s in (-1, 1) for t in (-1, 1)]
    m.add(merge(*horses).shaded(g, 0.13), POTEAU)
    m.add(pieces.box(2.2, 0.2, 0.2, bevel=0.02).moved(0.1, 0.46, 0.87).shaded(g, 0.14), BOIS_NEUF)
    chips_ = [pieces.box(g.uniform(0.05, 0.12), 0.012, g.uniform(0.03, 0.07))
              .at(T.translate(g.uniform(-0.9, 1.1), 0.008, g.uniform(0.2, 1.3)), T.rotate_y(g.uniform(0, TAU)))
              for _ in range(v.detail(30, 10))]
    m.add(merge(*chips_).shaded(g, 0.15), BOIS_NEUF)
    plank_pile(m, g, -1.95, 0.0, math.pi / 2, 3, 1.7)
    pole_pile(m, g, 1.95, -0.1, math.pi / 2, 5, 1.9)
    # two mallets: one on the bench, one against a post
    put_down(m, mallet_parts(v), T.translate(-0.28, 0.92, -0.2), T.rotate_z(-math.pi / 2), T.rotate_y(math.pi / 2))
    put_down(m, mallet_parts(v), T.translate(-1.18, 0.0, 1.04), T.rotate_x(-0.28))
    m.socket("travail", T.translate(-0.2, 0, 0.2), T.rotate_y(math.pi))
    standing(m, ((-0.75, 0.26, -0.75, -0.4), (0.35, 0.26, 0.35, -0.4)), (0.2, 1.55, 0.2, 0.85))
    planks(m, g, 0.0, -0.93, 2.75, 2.2)
    drawings(m, g, ("maison", "etai", "rail", "wagonnet"), -0.65, 1.35, -0.93, 2)
    shelves(m, g, 0.72, -0.93, 1.0)
    return m


@kit.model("poste_bati_chantier", variants=2, lods=2, ground=0.05, tags=SITE)
def building_yard_site(v):
    """The builder's place going up: a (stakes and cords, the timber waiting), b (the frame)."""
    g = v.gen
    m = Model("poste_bati_chantier")
    if v.index == 0:
        stake_out(m, g, 2.6, 1.7, 0.2)
        plank_pile(m, g, -0.5, 0.1, 0.1, 2, 1.7)
        pole_pile(m, g, 0.7, -0.2, 0.2, 6, 1.9)
        return m
    yard_frame(m, g, v, False)
    plank_pile(m, g, 0.2, 0.1, 0.1, 3, 1.9)
    return m


# ---------------------------------------------------------------------- the sites of what exists
@kit.model("fumoir_chantier", variants=2, lods=2, ground=0.05, tags=SITE)
def smokehouse_site(v):
    """The smokehouse going up (then 'fumoir'): a (its stone bed, four stakes, the planks waiting),
    b (half the walls and the roof timbers)."""
    g = v.gen
    w, d, h = 2.2, 1.9, 1.65
    m = Model("fumoir_chantier")
    m.add(pieces.box(w + 0.2, 0.18, d + 0.2, bevel=0.03).shaded(g, 0.15), PIERRE_SOMBRE)
    top = 0.55 if v.index == 0 else 0.2 + h
    posts = [stick((sx * (w / 2 + 0.01), 0.1, sz * (d / 2 + 0.01)), (sx * (w / 2 + 0.01), top, sz * (d / 2 + 0.01)), 0.07, 6)
             for sx in (-1, 1) for sz in (-1, 1)]
    m.add(merge(*posts).shaded(g, 0.12), POTEAU)
    if v.index == 0:
        stake_out(m, g, w, d, 0.35)
        plank_pile(m, g, w / 2 + 0.75, 0.2, math.pi / 2, 3, 1.6)
        heap_into(m, g, v.detail(9, 5), 0.45, T.translate(-w / 2 - 0.75, 0, 0.4))
        return m
    door = (-0.55, 0.25, 0.0, 1.42)
    m.add(plank_wall(g, w, h * 0.55, openings=(door,)), PLANCHE, T.translate(0, 0.18, d / 2))
    m.add(plank_wall(g, w, h), PLANCHE, T.translate(0, 0.18, -d / 2), T.rotate_y(math.pi))
    for side in (-1, 1):
        m.add(plank_wall(g, d, h * 0.7), PLANCHE, T.translate(side * w / 2, 0.18, 0), T.rotate_y(side * math.pi / 2))
    m.add(rafters(g, w, d, 0.85, 0.28, 4), POTEAU, T.translate(0, 0.18 + h, 0))
    leaf_bundles(m, g, w / 2 + 0.55, -0.1, 3, math.pi / 2)
    plank_pile(m, g, -w / 2 - 0.55, 0.3, math.pi / 2, 1, 1.4)
    return m


@kit.model("four_argile_chantier", variants=2, lods=2, ground=0.05, tags=SITE)
def oven_site(v):
    """The clay oven going up (then 'four_argile'): a (the ring of stones, a heap of clay, a jar of
    water), b (the floor, the wicker frame of the dome and its first clay)."""
    g = v.gen
    sides = v.sides(16)
    m = Model("four_argile_chantier")
    rows = ((13, 0.0),) if v.index == 0 else ((13, 0.0), (12, 0.19), (13, 0.36))
    for row, (count, y) in enumerate(rows):
        m.add(stones(g, v.detail(count, 8), 0.94, 0.34 - 0.02 * row, y, 0.03, v.detail(10, 8)), PIERRE)
    clay = pieces.rock((0.95, 0.42, 0.8), g, points=18, flat=0.25).moved(1.65, 0, 0.2)
    m.add(clay.shaded(g, 0.18), ARGILE)
    put(m.root, pot(g, 0), T.translate(1.5, 0.0, -0.6))
    if v.index == 0:
        m.add(pieces.cylinder(0.9, 0.06, sides).shaded(g, 0.15), TERRE_BATTUE)
        heap_into(m, g, v.detail(10, 6), 0.5, T.translate(-1.6, 0, 0.3))
        return m
    m.add(pieces.cylinder(0.98, 0.5, sides).shaded(g, 0.12), PIERRE_SOMBRE)
    m.add(pieces.cylinder(1.04, 0.07, sides).shaded(g, 0.1), PIERRE_DRESSEE, T.translate(0, 0.5, 0))
    lower = pieces.lathe([(0.9, 0.0), (0.89, 0.2), (0.8, 0.36), (0.72, 0.36), (0.8, 0.02)], sides)
    m.add(lower.jittered(0.02, g).shaded(g, 0.13), ARGILE_FOUR, T.translate(0, 0.56, -0.02))
    frame = []
    for k in range(5):
        a = k * math.pi / 5
        hoop = [(0.82 * math.cos(t) * math.cos(a), 0.6 + 0.8 * math.sin(t), 0.82 * math.cos(t) * math.sin(a))
                for t in np.linspace(0, math.pi, v.detail(11, 7))]
        frame.append(pieces.sweep(hoop, 0.022, sides=4))
    frame.append(pieces.torus(0.6, 0.02, sides, 4).moved(0, 1.14, 0))
    m.add(merge(*frame).shaded(g, 0.2), CHAUME)
    return m


@kit.model("enclos_chantier", variants=2, lods=2, ground=0.08, tags=TAGS + ("batiment", "chantier", "elevage"))
def pen_site(v):
    """The goat pen going up (then 'enclos'): a (its corners marked, posts and rails waiting), b (all
    the posts and the back half of the rails)."""
    g = v.gen
    W, D = 5.2, 4.2
    m = Model("enclos_chantier")
    wood = []

    def run(x0, z0, x1, z1, rails: bool):
        n = max(1, int(round(math.hypot(x1 - x0, z1 - z0))))
        pts = [(x0 + (x1 - x0) * k / n, z0 + (z1 - z0) * k / n) for k in range(n + 1)]
        for x, z in pts:
            wood.append(stick((x, 0.0, z), (x + g.uniform(-0.04, 0.04), 1.02 + g.uniform(-0.08, 0.08), z), 0.055, v.sides(6)))
        if rails:
            for (ax, az), (bx, bz) in zip(pts, pts[1:]):
                for y in (0.42, 0.8):
                    wood.append(stick((ax, y + g.uniform(-0.05, 0.05), az), (bx, y + g.uniform(-0.05, 0.05), bz), 0.035))

    if v.index == 0:
        stake_out(m, g, W, D, 0.0)
        run(-W / 2, -D / 2, -W / 2 + 1.0, -D / 2, False)
        pole_pile(m, g, -0.6, 0.2, 0.2, 9, 2.0)
        pole_pile(m, g, 1.2, -0.5, 1.4, 6, 1.6)
    else:
        run(-W / 2, -D / 2, W / 2, -D / 2, True)
        run(-W / 2, -D / 2, -W / 2, D / 2, True)
        run(W / 2, -D / 2, W / 2, D / 2, False)
        run(-W / 2, D / 2, -0.65, D / 2, False)
        run(0.65, D / 2, W / 2, D / 2, False)
        pole_pile(m, g, 0.8, 0.4, 0.3, 6, 1.8)
    m.add(merge(*wood).shaded(g, 0.18), POTEAU)
    return m


# ---------------------------------------------------------------------- the common store and its heaps
SW, SD, SH, SFLOOR = 9.2, 4.6, 2.15, 0.3


def store_frame(m, g, v, top: bool) -> None:
    feet = [pieces.rock((0.42, 0.24, 0.42), g, points=10).moved(x, 0.0, z) for x in np.linspace(-SW / 2 + 0.1, SW / 2 - 0.1, 4)
            for z in (-SD / 2 + 0.1, SD / 2 - 0.1)]
    m.add(merge(*feet).shaded(g, 0.18), PIERRE_SOMBRE)
    n = v.detail(22, 8)
    boards = [pieces.plank(SD, SW / n - 0.02, 0.07, g, wobble=0.015)
              .at(T.translate(-SW / 2 + (k + 0.5) * SW / n, SFLOOR - 0.09, 0), T.rotate_y(math.pi / 2)).shaded(g, 0.12)
              for k in range(n)]
    m.add(merge(*boards), PLANCHE)
    posts = [pieces.beam((x, 0.1, z), (x, SFLOOR + SH if top else 0.9, z), 0.17, sides=v.sides(8))
             for x in np.linspace(-SW / 2 + 0.08, SW / 2 - 0.08, 4) for z in (-SD / 2 + 0.08, SD / 2 - 0.08)]
    m.add(merge(*posts).shaded(g, 0.14), POTEAU)


# A place for each good, named after its heap ('socket_<heap>'), where the heap goes: (x, z, turn in degrees).
# Under the roof on the raised floor, and outside the ends for what fears neither rain nor sun.
STORE_PLACES = {
    "tas_planches": (-3.7, 0.0, 90),
    "tas_feuilles": (-2.2, -1.35, 0), "tas_argile": (-0.55, -1.35, 0), "tas_jarres": (1.15, -1.35, 0),
    "tas_briques": (2.45, -1.35, 0), "tas_lingots": (3.25, -1.35, 0), "tas_charbon": (4.05, -1.35, 0),
    "tas_vivres": (-1.9, 0.85, 0), "tas_poisson": (-0.2, 0.9, 0), "tas_toiles_voile": (0.85, 0.9, 0),
    "tas_cordes": (1.75, 0.9, 0), "tas_etais": (2.75, 0.9, 0), "tas_rails": (3.9, 0.75, 90),
}
STORE_OUTSIDE = {
    "tas_rondins": (-5.8, 0.7, 90), "tas_bois": (-5.8, -1.2, 0),
    "tas_pierres": (5.9, 0.7, 0), "tas_grosses_pierres": (5.7, -1.0, 0), "tas_minerai": (7.5, -0.4, 0),
}


@kit.model("reserve_commune", lods=2, ground=0.05, tags=TAGS + ("batiment", "entrepot"))
def common_store(v):
    """The village's store, its centre: a wide shed under big leaves, open in front, on a raised floor. Each
    good has its own place, a socket named after its heap ('socket_tas_planches', 'socket_tas_vivres'...):
    put the heap there, in the height (a, b, c) that says how much is left. 'socket_porte', 'socket_place_N'."""
    g = v.gen
    m = Model("reserve_commune")
    store_frame(m, g, v, top=True)
    m.add(plank_wall(g, SW - 0.2, SH - 0.5, board=0.3), PLANCHE_SOMBRE, T.translate(0, SFLOOR, -SD / 2 + 0.05))
    beams = [pieces.beam((-SW / 2, SFLOOR + SH - 0.08, z), (SW / 2, SFLOOR + SH - 0.08, z), 0.15, up=(0, 0, 1))
             for z in (-SD / 2 + 0.08, SD / 2 - 0.08)]
    for x in np.linspace(-SW / 2 + 0.08, SW / 2 - 0.08, 4):
        beams.append(pieces.beam((x, SFLOOR + SH - 0.55, SD / 2 - 0.08), (x + (0.4 if x < 0 else -0.4), SFLOOR + SH - 0.08,
                                                                          SD / 2 - 0.08), 0.08))
    m.add(merge(*beams).shaded(g, 0.12), PLANCHE_SOMBRE)
    leaf_roof(m, g, SW, SD, 1.35, SFLOOR + SH, overhang=0.4, rows=v.detail(4, 3), width=v.detail(0.62, 1.0),
              segments=v.detail(5, 3))
    for x in (-1.5, 1.5):
        ramp = pieces.plank(2.6, 0.7, 0.05, g).at(T.translate(x, 0.14, SD / 2 + 0.28), T.rotate_x(0.42))
        m.add(ramp.shaded(g, 0.1), PLANCHE_CLAIRE)
    for name, (x, z, turn) in STORE_PLACES.items():
        m.socket(name, T.translate(x, SFLOOR - 0.02, z), T.rotate_y(math.radians(turn)))
    for name, (x, z, turn) in STORE_OUTSIDE.items():
        m.socket(name, T.translate(x, 0.0, z), T.rotate_y(math.radians(turn)))
    front = SD / 2 + 0.75
    m.socket("porte", T.translate(0.0, 0.0, front + 0.8))
    standing(m, tuple((x, front, x, 0.0) for x in (-2.6, -1.1, 0.9, 2.4)), (3.8, front, 3.8, 0.0))
    return m


@kit.model("reserve_commune_chantier", variants=2, lods=2, ground=0.05, tags=SITE)
def common_store_site(v):
    """The common store going up: a (stakes, cords, stones and timber waiting), b (floor, posts and
    roof timbers)."""
    g = v.gen
    m = Model("reserve_commune_chantier")
    if v.index == 0:
        stake_out(m, g, SW, SD, 0.2)
        feet = [pieces.rock((0.42, 0.24, 0.42), g, points=10).moved(x, 0.0, z)
                for x in np.linspace(-SW / 2 + 0.1, SW / 2 - 0.1, 4) for z in (-SD / 2 + 0.1, SD / 2 - 0.1)]
        m.add(merge(*feet).shaded(g, 0.18), PIERRE_SOMBRE)
        pole_pile(m, g, -1.4, 0.1, 0.1, 9, 2.4)
        plank_pile(m, g, 1.3, 0.0, -0.1, 4, 2.0)
        return m
    store_frame(m, g, v, top=True)
    m.add(rafters(g, SW, SD, 1.05, 0.35, 7), POTEAU, T.translate(0, SFLOOR + SH, 0))
    leaf_bundles(m, g, SW / 2 + 0.65, 0.0, 6, math.pi / 2)
    plank_pile(m, g, -0.8, SD / 2 + 0.75, 0.05, 2, 1.8)
    return m


@kit.model("tas_bois", variants=3, tags=TAGS + ("ressource",))
def wood_heap(v):
    """Firewood stacked, in three sizes: a (small), b, c (large); about 1 m long."""
    g = v.gen
    m = Model("tas_bois")
    put(m.root, logs(g, 0.0, 0.0, 0.85, (2, 3, 5)[v.index], 0.085))
    return m


def smoked(g, length: float = 0.3):
    """A smoked fish lying flat along x, centred: a spindle and its tail, for the heaps."""
    a = np.arange(5) * TAU / 5
    rings = [np.stack((np.full(5, u * length), np.sin(a) * length * 0.1 * k, np.cos(a) * length * 0.05 * k), axis=1)
             for u, k in ((-0.38, 0.12), (-0.12, 0.85), (0.18, 1.0), (0.45, 0.1))]
    tail = pieces.hull([(x * length, y * length, z) for x, y in ((-0.36, 0.0), (-0.55, 0.12), (-0.55, -0.12))
                        for z in (-0.006, 0.006)])
    tone = lin((0x8A5A2C, 0xB07A3C, 0xD8A860)[int(g.integers(0, 3))])
    return merge(pieces.loft(rings, True, True), tail).painted(tone).shaded(g, 0.12)


def boards_rack(m, g, tiers: int, w: float = 1.0, d: float = 0.5, step: float = 0.22) -> list:
    """A low rack of split boards on four stakes; returns the height of each shelf."""
    top = 0.1 + step * (tiers - 1)
    stakes = [stick((x, 0.0, z), (x, top + 0.1, z), 0.03, 6) for x in (-w / 2, w / 2) for z in (-d / 2, d / 2)]
    m.add(merge(*stakes).shaded(g, 0.15), POTEAU)
    shelves = [0.1 + step * k for k in range(tiers)]
    boards = [pieces.plank(w + 0.12, d / 3 - 0.012, 0.025, g, wobble=0.02).moved(0, y - 0.025, (k - 1) * d / 3).shaded(g, 0.14)
              for y in shelves for k in range(3)]
    m.add(merge(*boards), PLANCHE_CLAIRE)
    return shelves


@kit.model("tas_poisson", variants=3, tags=TAGS + ("ressource",))
def fish_heap(v):
    """Smoked fish put by on a rack of boards, in three sizes: a (one shelf), b (two), c (three)."""
    g = v.gen
    m = Model("tas_poisson")
    for y in boards_rack(m, g, v.index + 1):
        catch = [smoked(g, 0.3).at(T.translate(-0.42 + 0.14 * k + g.uniform(-0.015, 0.015), y + 0.03, g.uniform(-0.03, 0.03)),
                                   T.rotate_y(math.pi / 2 * (1 if k % 2 else -1) + g.uniform(-0.12, 0.12))) for k in range(7)]
        m.add(merge(*catch), VIVANT)
    return m.rest()


def vegetables(g, count: int, spread: float, detail: int = 1, leaves: int = 4) -> list:
    """A heap of roots and gourds on big leaves: [(mesh, material)]."""
    mat = [palm_leaf(g, 0.75, 0.34, 6).at(T.translate(0, 0.012 + 0.004 * k, 0), T.rotate_y(k * 2.1),
                                             T.translate(-0.36, 0, 0)) for k in range(leaves)]
    food = []
    for k in range(count):
        a, r = k * 2.4, spread * math.sqrt((k + 0.2) / count)
        lift = 0.14 * max(0.0, 1 - r / spread)
        tone = lin((0xC96A24, 0x6E8F3A, 0xB8432C, 0xD8B45A)[k % 4])
        food.append(pieces.icosphere(g.uniform(0.06, 0.09), detail)
                    .at(T.translate(r * math.cos(a), 0.06 + lift, r * math.sin(a)), T.rotate_y(a), T.scale(1.25, 0.85, 0.95))
                    .painted(tone).shaded(g, 0.2))
    return [(merge(*mat), CHAUME_PALME), (merge(*food), VIVANT)]


@kit.model("tas_vivres", variants=3, tags=TAGS + ("ressource",))
def food_heap(v):
    """Food put by, in three sizes: a (a jar and coconuts), b, c (more jars, coconuts and vegetables)."""
    g = v.gen
    m = Model("tas_vivres")
    put(m.root, jar(g, 1.15), T.translate(-0.25, 0, -0.1))
    put(m.root, coconuts(g, 8, 0.24, 0.13, detail=0), T.translate(0.25, 0, 0.1))
    if v.index >= 1:
        put(m.root, jar(g), T.translate(-0.45, 0, -0.45))
        put(m.root, jar(g, 1.05), T.translate(0.05, 0, -0.48))
        put(m.root, vegetables(g, 12, 0.3, detail=0), T.translate(-0.5, 0, 0.3))
    if v.index >= 2:
        put(m.root, jar(g, 1.25), T.translate(0.5, 0, -0.42))
        put(m.root, jar(g, 0.9), T.translate(-0.8, 0, -0.15))
        put(m.root, coconuts(g, 6, 0.26, 0.16, detail=0), T.translate(0.75, 0, 0.12))
        put(m.root, vegetables(g, 8, 0.28, detail=0, leaves=2), T.translate(0.15, 0, 0.55))
    return m.rest()


@kit.model("tas_argile", variants=3, ground=0.03, tags=TAGS + ("ressource",))
def clay_heap(v):
    """Clay dug and put by on a mat, in three sizes."""
    g = v.gen
    m = Model("tas_argile")
    count, radius = ((3, 0.26), (8, 0.42), (16, 0.6))[v.index]
    m.add(pieces.cylinder(radius + 0.18, 0.025, 10).shaded(g, 0.2), CHAUME)
    lumps = []
    for k in range(count):
        a, r = k * 2.4, radius * math.sqrt((k + 0.3) / count)
        layer = 0.14 if k < count // 4 else 0.0
        lumps.append(pieces.rock((0.3, 0.19, 0.26), g, points=14, flat=0.25)
                     .at(T.translate(r * math.cos(a) * (0.5 if layer else 1), 0.02 + layer, r * math.sin(a) * (0.5 if layer else 1)),
                         T.rotate_y(g.uniform(0, TAU))).shaded(g, 0.2))
    m.add(merge(*lumps), ARGILE)
    return m


# ---------------------------------------------------------------------- the quarry
def quarry_face(m, g, v, worked: int) -> None:
    """The stepped rock at the back; worked: how many benches have been cut into it."""
    face = rock_face(g, 5.8, 2.7, 1.4, v.detail(11, 7), v.detail(5, 3), lean=0.3, rough=0.24, flat=(1.4, 2.2))
    m.add(face.shaded(g, 0.14), PIERRE, T.translate(0, -0.02, -1.55))
    fresh = []
    for level, (y, z, hgt) in enumerate(((0.0, -1.0, 0.62), (0.6, -1.32, 0.58), (1.16, -1.6, 0.54))[:worked]):
        x = -1.35
        while x < 1.3:
            w = min(g.uniform(0.6, 0.95), 1.35 - x)
            block = stone(g, -w / 2 + 0.012, w / 2 - 0.012, 0.0, hgt * g.uniform(0.86, 1.0), -0.42, 0.14, 0.035)
            fresh.append(block.moved(x + w / 2, y, z + g.uniform(-0.07, 0.07)).shaded(g, 0.18))
            x += w
    if fresh:
        m.add(merge(*fresh), PIERRE_DRESSEE)
    tumbled = [pieces.rock((s, s * 0.7, s), g, points=v.detail(16, 9)).moved(x, 0.0, z).shaded(g, 0.18)
               for x, z, s in ((-2.6, -0.85, 0.85), (-2.15, -0.35, 0.45), (2.55, -0.9, 0.95), (2.2, -0.4, 0.4))]
    m.add(merge(*tumbled), PIERRE)


def chips(m, g, x: float, z: float, count: int, spread: float, material=PIERRE_VIVE) -> None:
    out = [pieces.rock((s := g.uniform(0.07, 0.16), s * 0.6, s), g, points=8)
           .moved(x + g.uniform(-spread, spread), 0.0, z + g.uniform(-spread, spread) * 0.6).shaded(g, 0.2) for _ in range(count)]
    m.add(merge(*out), material)


def mallet_and_wedges(m, g, x: float, z: float) -> None:
    head = stick((x - 0.14, 0.09, z), (x + 0.14, 0.09, z), 0.085, 8)
    m.add(merge(head, stick((x, 0.09, z), (x + 0.12, 0.05, z + 0.5), 0.028, 6)).shaded(g, 0.12), POTEAU)
    wedges = [pieces.hull([(x + 0.35 + k * 0.12, 0, z - 0.03), (x + 0.41 + k * 0.12, 0, z + 0.03),
                           (x + 0.35 + k * 0.12, 0, z + 0.03), (x + 0.41 + k * 0.12, 0, z - 0.03),
                           (x + 0.38 + k * 0.12, 0.17, z)]) for k in range(3)]
    m.add(merge(*wedges).shaded(g, 0.15), PLANCHE_CLAIRE)


@kit.model("carriere", lods=2, ground=0.3, tags=TAGS + ("batiment", "carriere"))
def quarry(v):
    """The quarry: a face of rock cut in pale benches, squared blocks on their rollers, the mallet and
    the wedges. 'socket_travail' (facing the rock), 'socket_tas' for the stones, 'socket_porte'."""
    g = v.gen
    m = Model("carriere")
    quarry_face(m, g, v, 3)
    rollers = [stick((x, 0.07, -0.05), (x, 0.07, 0.75), 0.07, v.sides(8)) for x in (-1.55, -1.1, -0.65)]
    m.add(merge(*rollers).shaded(g, 0.15), POTEAU)
    block = pieces.box(1.15, 0.45, 0.6, bevel=0.03).moved(-1.1, 0.14, 0.35)
    m.add(block.shaded(g, 0.1), PIERRE_DRESSEE)
    m.add(pieces.rope((-0.55, 0.36, 0.35), (0.35, 0.03, 0.9), 0.025, sag=0.06, segments=8, sides=5), CORDE)
    stacked = [pieces.box(0.55, 0.3, 0.4, bevel=0.025).at(T.translate(x, y, z), T.rotate_y(g.uniform(-0.1, 0.1))).shaded(g, 0.12)
               for x, y, z in ((1.35, 0.0, 0.3), (1.95, 0.0, 0.34), (1.62, 0.3, 0.32), (1.4, 0.0, 0.85))]
    m.add(merge(*stacked), PIERRE_DRESSEE)
    chips(m, g, -0.1, -0.35, v.detail(22, 8), 1.1)
    mallet_and_wedges(m, g, 0.0, 0.0)
    put_down(m, pick_parts(v), T.translate(0.83, 0.0, 0.3), T.rotate_z(-0.48), T.rotate_y(math.pi / 2))
    m.socket("travail", T.translate(0.1, 0, -0.1), T.rotate_y(math.pi))
    m.socket("tas", T.translate(2.7, 0, 0.7))
    m.socket("porte", T.translate(0, 0, 1.6))
    standing(m, ((-1.0, -0.42, -1.0, -1.7), (0.1, -0.42, 0.1, -1.7), (1.2, -0.42, 1.2, -1.7)), (0.1, 0.65, 0.1, -1.7))
    atelier(m, g, v, ("pierre", "grosse_pierre"), 4.6, -0.6, 2.8)
    return m


@kit.model("carriere_chantier", variants=2, lods=2, ground=0.3, tags=SITE + ("carriere",))
def quarry_site(v):
    """The quarry being opened: a (the bare rock, marked out, the tools laid down), b (the first bench
    cut)."""
    g = v.gen
    m = Model("carriere_chantier")
    quarry_face(m, g, v, v.index)
    stake_out(m, g, 3.6, 1.2, 0.0, 0.0, 0.25)
    mallet_and_wedges(m, g, -0.2, 0.3)
    chips(m, g, 0.0, -0.4, 4 + 10 * v.index, 1.0, PIERRE_VIVE if v.index else PIERRE)
    if v.index:
        pole_pile(m, g, 1.6, 0.8, 0.4, 3, 0.9)
    return m


# ---------------------------------------------------------------------- the sawing yard
def trestle(g, x: float) -> list:
    parts = [stick((x, 0.0, s * 0.3), (x, 0.66, -s * 0.12), 0.05, 6) for s in (-1, 1)]
    return parts


def stump(g, x: float, z: float, r: float = 0.3, h: float = 0.45) -> list:
    bark = pieces.cylinder(r, h, 9, top=r * 0.9).jittered(0.025, g).moved(x, 0, z).shaded(g, 0.2)
    face = pieces.cylinder(r * 0.82, 0.02, 9).moved(x, h - 0.004, z).shaded(g, 0.1)
    return [(bark, M("ecorce", 0x5A4030, 0.9)), (face, BOIS_NEUF)]


@kit.model("poste_coupe", lods=2, ground=0.05, tags=TAGS + ("batiment", "atelier"))
def sawing_yard(v):
    """Where wood is cut: a log on two trestles, the chopping block with its hatchet stuck in it, the saw left in the cut, logs and planks
    stacked, shavings. 'socket_travail', 'socket_tas'."""
    g = v.gen
    m = Model("poste_coupe")
    m.add(merge(*trestle(g, -0.75), *trestle(g, 0.55)).shaded(g, 0.15), POTEAU)
    m.add(stick((-1.35, 0.72, 0.0), (1.15, 0.72, 0.0), 0.17, v.sides(10)).shaded(g, 0.18), M("ecorce", 0x5A4030, 0.9))
    for x in (-1.35, 1.15):
        m.add(stick((x, 0.72, 0.0), (x + (-0.008 if x < 0 else 0.008), 0.72, 0.0), 0.135, v.sides(10)).shaded(g, 0.1), BOIS_NEUF)
    put(m.root, stump(g, 1.45, 0.85))
    put_down(m, hatchet_parts(v), T.translate(1.118, 0.739, 0.85), T.rotate_z(math.radians(-115)))
    put_down(m, saw_parts(v), T.translate(-0.35, 0.81, 0.27), T.rotate_y(math.pi / 2))
    put(m.root, logs(g, -0.4, -1.2, 1.3, 3, 0.13))
    plank_pile(m, g, -1.3, 1.0, 0.25, 3, 1.5)
    shavings = [pieces.blade(g.uniform(0.07, 0.16), 0.035, bend=g.uniform(0.5, 1.0), segments=2)
                .at(T.translate(g.uniform(-1.0, 1.5), 0.012, g.uniform(-0.45, 0.7)), T.rotate_y(g.uniform(0, TAU)),
                    T.rotate_z(1.3)).painted(lin(0xD2A868)).shaded(g, 0.2) for _ in range(v.detail(40, 12))]
    m.add(merge(*shavings), VIVANT)
    m.socket("travail", T.translate(0.0, 0, 0.75), T.rotate_y(math.pi))
    m.socket("tas", T.translate(2.3, 0, -0.5))
    m.socket("porte", T.translate(0, 0, 1.7))
    standing(m, ((-0.5, 0.7, -0.5, 0.0), (0.6, 0.7, 0.6, 0.0)), (-1.55, 0.75, -1.0, 0.0))
    atelier(m, g, v, ("rondins", "feuilles", "planches"), 0.0, -2.1)
    return m


@kit.model("poste_coupe_chantier", ground=0.05, tags=SITE)
def sawing_yard_site(v):
    """The sawing yard being set up: the ground marked, the trestles lying, a first log."""
    g = v.gen
    m = Model("poste_coupe_chantier")
    stake_out(m, g, 3.0, 2.4, 0.2)
    m.add(merge(*[stick((-0.9 + 0.2 * k, 0.05, -0.2), (-0.5 + 0.22 * k, 0.05, 0.55), 0.05, 6) for k in range(4)]).shaded(g, 0.15), POTEAU)
    m.add(stick((-0.9, 0.17, -0.75), (1.1, 0.17, -0.6), 0.17, 10).shaded(g, 0.18), M("ecorce", 0x5A4030, 0.9))
    put(m.root, stump(g, 1.0, 0.5))
    return m


# ---------------------------------------------------------------------- the fisher's shelter
def net_frame(m, g, v, x: float, z: float, w: float = 1.8, h: float = 1.45) -> None:
    posts = [stick((x + s * w / 2, 0.0, z), (x + s * w / 2, h + 0.15, z), 0.05, 6) for s in (-1, 1)]
    posts.append(stick((x - w / 2 - 0.1, h, z), (x + w / 2 + 0.1, h, z), 0.035))
    m.add(merge(*posts).shaded(g, 0.15), POTEAU)
    mesh = []
    cols, rows = v.detail(11, 6), v.detail(8, 4)

    def at(i, j):
        u, t = i / cols, j / rows
        return (x - w / 2 + 0.05 + (w - 0.1) * u, h - 0.03 - (h - 0.35) * t * (0.85 + 0.15 * math.cos(u * 9)),
                z + 0.04 + 0.1 * math.sin(u * math.pi) * t)

    for i in range(cols + 1):
        mesh += [pieces.beam(at(i, j), at(i, j + 1), 0.012) for j in range(rows)]
    for j in range(1, rows + 1):
        mesh += [pieces.beam(at(i, j), at(i + 1, j), 0.012) for i in range(cols)]
    m.add(merge(*mesh), FILET)
    floats = [pieces.icosphere(0.055, 1).moved(*at(i, rows)) for i in range(0, cols + 1, 2)]
    m.add(merge(*floats).shaded(g, 0.2), M("liege", 0xB07A44, 0.9))


@kit.model("abri_pecheur", lods=2, ground=0.05, tags=TAGS + ("batiment", "atelier", "peche"))
def fisher_shelter(v):
    """The fisher's shelter: a lean-to of palms open to +z, rods against it, the nets drying beside,
    a board of fish and fish hung up. 'socket_travail', 'socket_tas', 'socket_porte'."""
    g = v.gen
    close = v.lod == 0
    m = Model("abri_pecheur")
    posts = [stick((x, 0, z), (x, top, z), 0.07, 6) for x in (-1.3, 1.3) for z, top in ((-0.95, 1.55), (0.75, 2.2))]
    posts += [stick((x, 1.52, -1.15), (x, 2.3, 1.0), 0.05, 6) for x in (-1.3, 0.0, 1.3)]
    posts += [stick((-1.45, y, z), (1.45, y, z), 0.045, 6) for y, z in ((1.55, -0.95), (2.2, 0.75))]
    m.add(merge(*posts).shaded(g, 0.14), POTEAU)
    palms = []
    count = v.detail(11, 7)
    for row, (z, y) in enumerate(((0.05, 1.72), (0.6, 1.93), (1.15, 2.15))):
        for k in range(count):
            x = -1.35 + 2.7 * k / (count - 1)
            f = pieces.frond(g.uniform(1.15, 1.35), 0.36, droop=0.12, segments=v.detail(7, 4), gen=g, rise=0.0, fold=0.14, rachis=0.015)
            palms.append(f.at(T.translate(x + g.uniform(-0.07, 0.07), y + 0.05 + 0.014 * (k % 3), z),
                              T.rotate_y(math.pi / 2), T.rotate_z(-0.37)).shaded(g, 0.2))
    m.add(merge(*palms), CHAUME_PALME)
    planks(m, g, 0.0, -0.93, 2.6, 1.55)
    drawings(m, g, ("filet", "poisson"), -0.6, 1.08, -0.93, 2)
    shelves(m, g, 0.68, -0.93, 1.0, y=0.46)
    rods = [stick((1.05 + 0.13 * k, 0.0, 0.95), (1.25 + 0.1 * k, 2.45, 0.62), 0.016, 5) for k in range(3)]
    m.add(merge(*rods).shaded(g, 0.15), BOIS_NEUF)
    net_frame(m, g, v, -2.55, 0.2)
    m.add(pieces.plank(1.2, 0.34, 0.06, g).shaded(g, 0.1), PLANCHE, T.translate(-0.3, 0.42, -0.45))
    m.add(merge(*[stick((x, 0, -0.45), (x, 0.43, -0.45), 0.055, 6) for x in (-0.75, 0.15)]), POTEAU)
    board = pieces.plank(0.8, 0.34, 0.05, g).moved(0.55, 0.14, 0.25).shaded(g, 0.12)
    m.add(merge(board, *[stick((x, 0.0, 0.25), (x, 0.15, 0.25), 0.05, 6) for x in (0.28, 0.82)]), PLANCHE_CLAIRE)
    m.add(merge(*[smoked(g, 0.28).at(T.translate(0.27 + 0.11 * k, 0.22, 0.25), T.rotate_y(math.pi / 2)) for k in range(6)]),
          VIVANT)
    put(m.root, coconuts(g, 5, 0.17, 0.1), T.translate(-0.35, 0.48, -0.45))
    for k in range(v.detail(6, 3)):
        put(m.root, hanging_fish(g, (-0.85 + 0.2 * k, 2.02, 0.76), 0.3))
    if close:
        put(m.root, pot(g, 1, 0.8), T.translate(-1.05, 0, 0.35))
    m.socket("travail", T.translate(0.0, 0, 0.35))
    m.socket("tas", T.translate(2.1, 0, 0.4))
    m.socket("porte", T.translate(0, 0, 1.6))
    standing(m, ((-0.75, 0.5, -0.5, -0.9), (0.75, 0.5, 0.5, -0.9), (-1.7, 1.15, -2.6, 0.2)), (1.5, 1.3, 0.5, -0.9))
    return m


@kit.model("abri_pecheur_chantier", variants=2, lods=2, ground=0.05, tags=SITE + ("peche",))
def fisher_shelter_site(v):
    """The fisher's shelter going up: a (marked, posts waiting), b (the frame, without its palms)."""
    g = v.gen
    m = Model("abri_pecheur_chantier")
    if v.index == 0:
        stake_out(m, g, 2.6, 1.7, 0.1, 0.0, -0.1)
        pole_pile(m, g, 0.0, 0.0, 0.15, 9, 2.4)
    else:
        posts = [stick((x, 0, z), (x, top, z), 0.07, 6) for x in (-1.3, 1.3) for z, top in ((-0.95, 1.55), (0.75, 2.2))]
        posts += [stick((x, 1.52, -1.15), (x, 2.3, 1.0), 0.05, 6) for x in (-1.3, 0.0, 1.3)]
        posts += [stick((-1.45, y, z), (1.45, y, z), 0.045, 6) for y, z in ((1.55, -0.95), (2.2, 0.75))]
        m.add(merge(*posts).shaded(g, 0.14), POTEAU)
        leaves = [pieces.frond(1.3, 0.36, droop=0.1, segments=v.detail(7, 4), gen=g, rise=0.0, fold=0.14, rachis=0.015)
                  .at(T.translate(1.6 + 0.12 * k, 0.11 + 0.015 * k, 0.1 * k - 0.2), T.rotate_y(1.4 + g.uniform(-0.2, 0.2)))
                  .shaded(g, 0.2) for k in range(5)]
        m.add(merge(*leaves), CHAUME_PALME)
    return m


# ---------------------------------------------------------------------- the turns of the path
def trodden(m, g, outline, stones_at) -> None:
    """A patch of the first path: the earth, its flat stones and pebbles."""
    m.add(pieces.extrude(outline, 0.025).shaded(g, 0.1), TERRE_BATTUE)
    flat = []
    for x, z in stones_at:
        s = g.uniform(0.24, 0.36)
        flat.append(pieces.rock((s, 0.05, s * g.uniform(0.7, 0.95)), g, points=12, flat=0.4)
                    .at(T.translate(x + g.uniform(-0.08, 0.08), 0.008, z + g.uniform(-0.05, 0.05)), T.rotate_y(g.uniform(0, TAU)))
                    .shaded(g, 0.2))
    m.add(merge(*flat), PIERRE_DRESSEE)


def tufts(m, g, places) -> None:
    out = []
    for x, z in places:
        for _ in range(5):
            out.append(pieces.blade(g.uniform(0.08, 0.18), 0.02, bend=g.uniform(0.2, 0.7), segments=2)
                       .at(T.translate(x + g.uniform(-0.04, 0.04), 0.01, z + g.uniform(-0.04, 0.04)), T.rotate_y(g.uniform(0, TAU)))
                       .shaded(g, 0.2))
    m.add(merge(*out), HERBE)


@kit.model("chemin_coude", ground=0.03, tags=TAGS + ("decor", "sol"))
def path_turn(v):
    """A quarter turn of the path in the same 2 m square as 'chemin': from the +z edge ('socket_avant')
    to the +x edge ('socket_cote'). Turn it for the other corners."""
    g = v.gen
    m = Model("chemin_coude")
    a = np.linspace(math.pi, 1.5 * math.pi, 9)
    outer = [(1 + 1.55 * math.cos(t), 1 + 1.55 * math.sin(t)) for t in a]
    inner = [(1 + 0.45 * math.cos(t), 1 + 0.45 * math.sin(t)) for t in a]
    ground = [pieces.hull([(x, y, z) for x, z in (outer[k], outer[k + 1], inner[k + 1], inner[k]) for y in (0.0, 0.025)])
              for k in range(8)]
    m.add(merge(*ground).shaded(g, 0.08), TERRE_BATTUE)
    flat = []
    for k, t in enumerate(np.linspace(math.pi + 0.14, 1.5 * math.pi - 0.14, 6)):
        r = 1.0 + (0.16 if k % 2 else -0.16)
        s = g.uniform(0.24, 0.36)
        flat.append(pieces.rock((s, 0.05, s * 0.8), g, points=12, flat=0.4)
                    .at(T.translate(1 + r * math.cos(t), 0.008, 1 + r * math.sin(t)), T.rotate_y(g.uniform(0, TAU))).shaded(g, 0.2))
    m.add(merge(*flat), PIERRE_DRESSEE)
    tufts(m, g, [(1 + 1.6 * math.cos(t), 1 + 1.6 * math.sin(t)) for t in np.linspace(math.pi + 0.2, 1.5 * math.pi - 0.2, 5)])
    m.socket("avant", T.translate(0, 0, 1.0))
    m.socket("cote", T.translate(1.0, 0, 0), T.rotate_y(math.pi / 2))
    return m


@kit.model("chemin_croisee", ground=0.03, tags=TAGS + ("decor", "sol"))
def path_fork(v):
    """Where the path forks: the straight 'chemin' with a branch to the +x edge. 'socket_avant',
    'socket_arriere', 'socket_cote'."""
    g = v.gen
    m = Model("chemin_croisee")
    trodden(m, g, [(-0.55, -1.0), (0.55, -1.0), (0.55, 1.0), (-0.55, 1.0)],
            [(0.16, -0.75), (-0.16, -0.38), (0.0, 0.0), (-0.18, 0.4), (0.15, 0.75)])
    trodden(m, g, [(0.5, -0.55), (1.0, -0.55), (1.0, 0.55), (0.5, 0.55)], [(0.55, -0.12), (0.82, 0.14)])
    tufts(m, g, [(-0.6, -0.6), (-0.62, 0.1), (-0.58, 0.7), (0.62, -0.8), (0.62, 0.82), (0.85, 0.62)])
    m.socket("avant", T.translate(0, 0, 1.0))
    m.socket("arriere", T.translate(0, 0, -1.0))
    m.socket("cote", T.translate(1.0, 0, 0), T.rotate_y(math.pi / 2))
    return m


# ---------------------------------------------------------------------- the palisade
def pales(g, x0: float, x1: float, sides: int) -> list:
    out = []
    n = max(1, int(round((x1 - x0) / 0.19)))
    for k in range(n):
        x = x0 + (k + 0.5) * (x1 - x0) / n
        h = g.uniform(1.75, 2.0)
        r = g.uniform(0.08, 0.095)
        out.append(pieces.lathe([(r * 1.05, 0.0), (r, h - 0.2), (0.008, h)], sides)
                   .at(T.translate(x, 0, g.uniform(-0.02, 0.02)), T.rotate_y(g.uniform(0, TAU))).shaded(g, 0.2))
    return out


@kit.model("palissade", variants=2, lods=2, tags=TAGS + ("batiment", "defense"))
def palisade(v):
    """Three metres of palisade along x, sharpened stakes and a lashed rail behind: put them end to
    end."""
    g = v.gen
    m = Model("palissade")
    m.add(merge(*pales(g, -1.5, 1.5, v.sides(7))), POTEAU)
    m.add(merge(*[stick((-1.5, y, -0.12), (1.5, y, -0.12), 0.045, 6) for y in (0.45, 1.35)]).shaded(g, 0.12), PLANCHE_SOMBRE)
    if v.lod == 0:
        m.add(merge(*[lashing((x, y, -0.06), 0.115, 2, 0.025) for x in (-1.1, 0.0, 1.1) for y in (0.45, 1.35)]), CORDE)
    return m


@kit.model("palissade_porte", lods=2, tags=TAGS + ("batiment", "defense"))
def palisade_gate(v):
    """Three metres of palisade with its gate: the leaf is the node 'porte', hinged at its left edge
    (turn it around y to open)."""
    g = v.gen
    m = Model("palissade_porte")
    m.add(merge(*pales(g, -1.5, -0.85, v.sides(7)), *pales(g, 0.85, 1.5, v.sides(7))), POTEAU)
    frame = [stick((s * 0.78, 0.0, 0.0), (s * 0.78, 2.5, 0.0), 0.11, v.sides(8)) for s in (-1, 1)]
    frame.append(stick((-1.0, 2.32, 0.0), (1.0, 2.32, 0.0), 0.075, v.sides(8)))
    m.add(merge(*frame).shaded(g, 0.15), POTEAU)
    door = m.child("porte", T.translate(-0.66, 0.0, 0.0))
    boards = [pieces.box(0.155, g.uniform(1.6, 1.75), 0.06, bevel=0.012).moved(0.085 + k * 0.165, 0.06, 0).shaded(g, 0.15)
              for k in range(8)]
    door.add(merge(*boards), PLANCHE)
    battens = [pieces.box(1.3, 0.11, 0.035).moved(0.66, y, -0.045) for y in (0.35, 1.35)]
    battens.append(pieces.beam((0.08, 0.42, -0.045), (1.24, 1.36, -0.045), 0.09, 0.03))
    door.add(merge(*battens).shaded(g, 0.1), PLANCHE_SOMBRE)
    m.socket("porte", T.translate(0, 0, 0.6))
    return m


# ---------------------------------------------------------------------- replanting
@kit.model("pousse", variants=2, ground=0.04, tags=TAGS + ("plante", "decor"))
def sapling(v):
    """A sapling replanted where the forest was cleared: its ring of earth, its stake."""
    g = v.gen
    m = Model("pousse")
    m.add(pieces.lathe([(0.3, 0.0), (0.2, 0.06), (0.0, 0.05)], 10).jittered(0.012, g).shaded(g, 0.15), TERRE)
    h = g.uniform(0.62, 0.8)
    m.add(pieces.sweep([(0, 0.02, 0), (0.02, h * 0.5, 0.01), (-0.01, h, 0.0)], (0.022, 0.016, 0.01), sides=5), M("ecorce", 0x5A4030, 0.9))
    m.add(stick((0.11, 0.0, 0.0), (0.09, h * 0.75, 0.0), 0.016, 5).shaded(g, 0.1), BOIS_NEUF)
    m.add(pieces.torus(0.06, 0.008, 8, 4).moved(0.045, h * 0.55, 0), CORDE)
    crowns = [pieces.blob(1.0, g, subdivisions=1, lumpiness=0.35).at(T.translate(x, y, z), T.scale(s, s * 0.8, s)).shaded(g, 0.18)
              for x, y, z, s in ((-0.01, h + 0.05, 0.0, 0.17), (-0.09, h - 0.15, 0.05, 0.11), (0.08, h - 0.08, -0.06, 0.1))]
    m.add(merge(*crowns), FEUILLAGE if v.index == 0 else FEUILLAGE_SOMBRE)
    return m


# ---------------------------------------------------------------------- the dugout canoe
CANOE_L, CANOE_B, CANOE_D = 4.4, 0.86, 0.46


def canoe_ring(u: float, depth: float, hollow: float, points: int):
    """The section of the dugout at u in [-1, 1] from stern to bow: the outer bottom then the inner
    one, back to the start. hollow: 0 (a full log) to 1."""
    taper = max(1 - abs(u) ** 2.6, 0.0)
    half = 0.07 + (CANOE_B / 2 - 0.07) * taper ** 0.6
    top = CANOE_D + 0.14 * abs(u) ** 3
    low = top - (depth * (0.55 + 0.45 * taper))
    x = u * CANOE_L / 2
    a = np.linspace(0, math.pi, points)
    outer = [(x, top - (top - low) * math.sin(t) ** 0.8, -half * math.cos(t)) for t in a]
    wall = min(0.06, half * 0.6)
    sunk = max(0.012, (top - low - 0.07) * hollow)
    inner = [(x, top - sunk * math.sin(t) ** 0.8, (half - wall) * math.cos(t)) for t in a]
    return np.array(outer + inner)


def dugout(m, g, v, hollow: float) -> None:
    n, points = v.detail(17, 9), v.detail(11, 7)
    rings = [canoe_ring(u, CANOE_D, hollow * min(1.0, (1 - abs(u)) * 4), points) for u in np.linspace(-1, 1, n)]
    shell = pieces.loft(rings, True, True)
    inside = lambda c, nrm: (1.18, 1.1, 0.95) if nrm[1] > 0.35 else (1, 1, 1)
    m.add(shell.painted(inside).shaded(g, 0.1), PIROGUE, T.rotate_y(-math.pi / 2))


@kit.model("pirogue", lods=2, tags=TAGS + ("bateau",))
def canoe(v):
    """The dugout canoe of the lagoon, 4.4 m: one trunk hollowed, a paddle laid in it (node
    'rames_rangees'). Bow at +z. 'socket_rameur' (astern), 'socket_passager' (forward),
    'socket_flottaison'."""
    g = v.gen
    m = Model("pirogue")
    dugout(m, g, v, 1.0)
    for z in (-1.15, 0.95):
        m.add(pieces.box(0.68, 0.035, 0.2, bevel=0.01).moved(0, CANOE_D - 0.1, z).shaded(g, 0.1), PLANCHE_CLAIRE)
    paddle = m.child("rames_rangees")
    paddle.add(merge(stick((0.14, CANOE_D - 0.04, -1.2), (0.1, CANOE_D - 0.04, 0.25), 0.026, 6),
                     pieces.box(0.17, 0.022, 0.5, bevel=0.008).moved(0.1, CANOE_D - 0.05, 0.48)).shaded(g, 0.1), PLANCHE_CLAIRE)
    m.socket("rameur", T.translate(0, CANOE_D - 0.065, -1.15))
    m.socket("passager", T.translate(0, CANOE_D - 0.065, 0.95), T.rotate_y(math.pi))
    m.socket("flottaison", T.translate(0, 0.17, 0))
    return m


@kit.model("pirogue_chantier", variants=2, lods=2, tags=TAGS + ("bateau", "chantier"))
def canoe_site(v):
    """The canoe being dug out of a trunk: a (the trunk barked and marked), b (half hollowed, the
    embers that burn it out, shavings)."""
    g = v.gen
    m = Model("pirogue_chantier")
    if v.index == 0:
        trunk = stick((0, 0.38, -2.3), (0, 0.38, 2.3), 0.38, v.sides(12))
        m.add(trunk.shaded(g, 0.18), M("ecorce", 0x5A4030, 0.9))
        for z in (-2.3, 2.3):
            m.add(stick((0, 0.38, z), (0, 0.38, z * 1.004), 0.33, v.sides(12)).shaded(g, 0.1), BOIS_NEUF)
        m.add(pieces.box(0.34, 0.02, 3.6).moved(0, 0.74, 0).shaded(g, 0.1), BOIS_NEUF)
    else:
        dugout(m, g, v, 0.45)
        m.add(merge(*[pieces.rock((0.11, 0.06, 0.09), g, points=8).moved(g.uniform(-0.1, 0.1), CANOE_D - 0.2, g.uniform(-0.5, 0.5))
                      for _ in range(8)]), M("charbon", 0x2E2724, 0.95))
    props = [pieces.rock((0.3, 0.2, 0.3), g, points=10).moved(x, 0, z) for x in (-0.5, 0.5) for z in (-1.1, 1.1)]
    m.add(merge(*props).shaded(g, 0.18), PIERRE_SOMBRE)
    shavings = [pieces.blade(g.uniform(0.08, 0.18), 0.045, bend=g.uniform(0.5, 1.0), segments=2)
                .at(T.translate(g.choice((-1, 1)) * g.uniform(0.45, 1.0), 0.015, g.uniform(-1.6, 1.6)), T.rotate_y(g.uniform(0, TAU)),
                    T.rotate_z(1.3)).painted(lin(0xD2A868)).shaded(g, 0.2) for _ in range(v.detail(26, 10))]
    m.add(merge(*shavings), VIVANT)
    return m


def paddle_parts(g, sides: int) -> list:
    """A paddle upright, its blade tip on y = 0 and its grip at the top (y = 1.25)."""
    shaft = pieces.sweep([(0, 0.42, 0), (0, 1.28, 0)], 0.022, sides=sides)
    knob = stick((-0.06, 1.3, 0), (0.06, 1.3, 0), 0.022, sides)
    blade = pieces.hull([(x, y, z) for x, y in ((0.0, 0.0), (-0.085, 0.09), (0.085, 0.09), (-0.07, 0.36), (0.07, 0.36), (0.0, 0.48))
                         for z in (-0.012, 0.012)])
    return [(merge(shaft, knob, blade).shaded(g, 0.1), PLANCHE_CLAIRE)]


@kit.model("pagaie", tags=TAGS + ("outil",))
def paddle(v):
    """The paddle of the canoe, standing on its blade, 1.32 m; 'socket_grip' near the top."""
    m = Model("pagaie")
    put(m.root, paddle_parts(v.gen, v.sides(8)))
    m.socket("grip", T.translate(0, 1.0, 0))
    return m


@kit.model("pagaie_vue", ground=None, tags=TAGS + ("outil", "vue_fps"))
def paddle_view(v):
    """The paddle held, seen in first person (nodes 'outil' and 'main')."""
    g = v.gen
    m = Model("pagaie_vue")
    put(m.child("outil"), paddle_parts(g, v.sides(10)), T.translate(0, -1.0, 0))
    put(m.child("main"), hand(g, 0.022, 0.0))
    m.socket("grip", T.identity())
    return m
