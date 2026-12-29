"""Age 1, its end: the iron found in the cliff, and what is built to work it - the mine, the furnace
(bas fourneau) and the forge, the work that ends the age.

Building sites are 'x_chantier_a', '_b', '_c', then 'x', with the same origin and footprint. Fire
that the engine lights is in the node 'braises'. Front of every model: +z."""

from __future__ import annotations

import math

import numpy as np

from age0 import flame, put
from age0_house import heap_into, stone
from age1 import ARGILE, ARGILE_FOUR, BOIS_NEUF, EAU_AUGE, MINERAI, NOIR_FOUR, PAILLETTE, PIERRE_DRESSEE, logs, stick
from age1_village import chips, plank_pile, pole_pile, rafters, sack, stake_out, straw_bundles
from arch import ARDOISE, LAMPE, MORTIER, NOIR, SOUBASSEMENT, TAILLE, Build, gable_roof, masonry
from common import (BRAISE, CHARBON, CHAUME_TOIT, CORDE, CUIR, FER, FLAMME, M, PIERRE, PIERRE_SOMBRE, PLANCHE,
                    PLANCHE_CLAIRE, PLANCHE_SOMBRE, POTEAU, TAU, Model, T, kit, merge, pieces, rock_face,
                    thatch_roof)

TAGS = ("age1",)
SITE = TAGS + ("batiment", "chantier")

ROCHE = M("roche", 0x857C70, 0.95, tint=True)
ROCHE_OMBRE = M("roche_ombre", 0x655E55, 0.95, tint=True)
VEINE = M("veine_de_fer", 0xA84A26, 0.5, 0.45)
LINGOT = M("fer_lingot", 0x565A62, 0.55, 0.55)


def rocks(g, places, points: int, tilt: float = 0.25) -> list:
    """Big rocks: places are (x, y, z, (w, h, d))."""
    return [pieces.rock(size, g, points=points, flat=0.22, sink=0.12)
            .at(T.translate(x + g.uniform(-0.08, 0.08), y, z), T.rotate_y(g.uniform(-tilt, tilt))).shaded(g, 0.16)
            for x, y, z, size in places]


def ore_pieces(g, x: float, z: float, count: int, spread: float, size: float = 0.2, rise: float = 0.0) -> list:
    """Lumps of rusty ore, heaped."""
    out = []
    for k in range(count):
        a, r = k * 2.4, spread * math.sqrt((k + 0.3) / count)
        s = size * g.uniform(0.7, 1.25)
        y = rise * max(0.0, 1 - r / spread)
        out.append(pieces.rock((s, s * 0.72, s * 0.9), g, points=9).moved(x + r * math.cos(a), y, z + r * math.sin(a)).shaded(g, 0.3))
    return out


# ---------------------------------------------------------------------- the vein in the cliff
@kit.model("falaise_filon", lods=2, ground=0.5, tags=TAGS + ("place", "falaise", "pierre_a_minerai"))
def ore_cliff(v):
    """A stretch of cliff, 9 m wide and 6 m high, with the seam of iron running across it: red and
    glinting, to be spotted from the lagoon. Stand it against the hill; 'socket_travail' at its
    foot."""
    g = v.gen
    m = Model("falaise_filon")
    wall = rock_face(g, 9.4, 5.8, 2.6, v.detail(15, 8), v.detail(8, 5), lean=0.28, rough=0.42)
    m.add(wall.shaded(g, 0.15), ROCHE)
    foot = rocks(g, [(x, 0.0, z, (s, s * 0.62, s * 0.8)) for x, z, s in ((-4.1, 0.35, 1.1), (-3.2, 0.75, 0.6), (2.9, 0.6, 0.75),
                                                                       (4.0, 0.35, 1.2))], v.detail(16, 9))
    m.add(merge(*foot), ROCHE_OMBRE)

    def front(x: float, y: float) -> float:
        near = wall.vertices[np.hypot(wall.vertices[:, 0] - x, wall.vertices[:, 1] - y) < 0.62]
        return float(near[:, 2].max()) if len(near) else -0.28 * y

    seam, glints = [], []
    n = v.detail(34, 16)
    for k in range(n):
        t = k / (n - 1)
        x = -3.3 + 6.6 * t + g.uniform(-0.08, 0.08)
        y = 0.9 + 2.6 * t + 0.3 * math.sin(t * 8) + g.uniform(-0.08, 0.08)
        z = front(x, y) - 0.1
        s = g.uniform(0.34, 0.55) * (1 if n > 20 else 1.5)
        seam.append(pieces.rock((s * 1.35, s * 0.75, s * 0.8), g, points=10, flat=0.1)
                    .at(T.translate(x, y - s * 0.35, z), T.rotate_z(0.38)).shaded(g, 0.3))
        if k % 2 == 0:
            glints.append(pieces.rock((0.13, 0.12, 0.13), g, points=6).moved(x + g.uniform(-0.15, 0.15),
                                                                              y + g.uniform(-0.1, 0.12), z + s * 0.34))
    m.add(merge(*seam), VEINE)
    m.add(merge(*glints), PAILLETTE)
    m.add(merge(*ore_pieces(g, -0.4, 1.35, v.detail(14, 7), 0.8, 0.28)), MINERAI)
    m.socket("travail", T.translate(0, 0, 2.2), T.rotate_y(math.pi))
    return m


@kit.model("tas_minerai", variants=3, ground=0.03, tags=TAGS + ("ressource",))
def ore_heap(v):
    """Iron ore brought out of the mine, in three sizes."""
    g = v.gen
    m = Model("tas_minerai")
    count, spread = ((8, 0.26), (20, 0.44), (40, 0.64))[v.index]
    m.add(merge(*ore_pieces(g, 0.0, 0.0, count, spread, 0.27, spread * 0.75)), MINERAI)
    return m


@kit.model("tas_lingots", variants=3, tags=TAGS + ("ressource",))
def ingot_heap(v):
    """Ingots of the first iron stacked crosswise, in three sizes."""
    g = v.gen
    m = Model("tas_lingots")
    layers = (1, 3, 5)[v.index]
    bars = []
    for layer in range(layers):
        for k in range(4 - (layer == layers - 1)):
            bar = pieces.hull([(sx * (0.2 - sy * 0.025), sy * 0.075, sz * (0.055 - sy * 0.012))
                               for sx in (-1, 1) for sy in (0, 1) for sz in (-1, 1)])
            turn = math.pi / 2 if layer % 2 else 0.0
            bars.append(bar.at(T.translate(0, layer * 0.078, 0), T.rotate_y(turn),
                               T.translate(0, 0, (k - 1.5) * 0.125)).shaded(g, 0.12))
    m.add(merge(*bars), LINGOT)
    return m


# ---------------------------------------------------------------------- the mine
def mine_rock(m, g, v) -> None:
    wall = rock_face(g, 8.0, 4.4, 2.4, v.detail(13, 8), v.detail(6, 4), lean=0.22, rough=0.38, flat=(1.35, 2.5))
    m.add(wall.shaded(g, 0.15), ROCHE, T.translate(0, -0.02, -1.25))
    sides = rocks(g, [(-3.5, 0.0, -0.5, (1.5, 1.3, 1.3)), (3.6, 0.0, -0.6, (1.4, 1.1, 1.3))], v.detail(20, 11))
    m.add(merge(*sides), ROCHE_OMBRE)
    seam = [pieces.rock((0.5, 0.26, 0.36), g, points=9).at(T.translate(-3.0 + 0.32 * k, 1.5 + 0.13 * k + g.uniform(-0.1, 0.1),
                                                                       -1.3), T.rotate_z(0.35)).shaded(g, 0.3)
            for k in range(v.detail(6, 4))]
    m.add(merge(*seam), VEINE)


def mine_frame(m, g, v, sets: int) -> None:
    """The timbered gallery; sets: how many frames stand, from the back."""
    for k, z in enumerate((-1.0, -0.35, 0.3)[:sets]):
        posts = [stick((s * 0.95, 0.0, z), (s * 0.82, 2.0, z), 0.12, v.sides(8)) for s in (-1, 1)]
        posts.append(stick((-1.12, 2.08, z), (1.12, 2.08, z), 0.14, v.sides(8)))
        m.add(merge(*posts).shaded(g, 0.15), POTEAU)
    boards = [pieces.plank(2.1, 0.2, 0.05, g).moved(0, 2.22 + 0.01 * (k % 2), -1.0 + 0.22 * k).shaded(g, 0.15)
              for k in range(2 + 2 * sets)]
    m.add(merge(*boards), PLANCHE_SOMBRE)


def mine_dark(m, g, depth: float) -> None:
    """The mouth, black inside the rock."""
    pts = [(-0.95, 0.0), (0.95, 0.0), (0.83, 2.05), (-0.83, 2.05)]
    m.add(pieces.hull([(x, y, z) for x, y in pts for z in (-1.45, -1.3 + depth)]), NOIR_FOUR)


def barrow(m, g, x: float, z: float, yaw: float, full: bool) -> None:
    at = T.compose(T.translate(x, 0, z), T.rotate_y(yaw))
    tray = [pieces.box(0.62, 0.05, 0.8).moved(0, 0.32, 0)]
    tray += [pieces.hull([(s * 0.31, 0.34, -0.4), (s * 0.31, 0.34, 0.4), (s * 0.4, 0.62, -0.46), (s * 0.4, 0.62, 0.46),
                          (s * 0.34, 0.34, -0.4), (s * 0.34, 0.34, 0.4), (s * 0.43, 0.62, -0.46), (s * 0.43, 0.62, 0.46)])
             for s in (-1, 1)]
    tray += [pieces.box(0.72, 0.27, 0.04).moved(0, 0.34, s * 0.42) for s in (-1, 1)]
    m.add(merge(*tray).shaded(g, 0.15), PLANCHE, at)
    handles = [stick((s * 0.28, 0.33, -0.4), (s * 0.28, 0.5, -0.95), 0.028, 6) for s in (-1, 1)]
    handles += [stick((s * 0.26, 0.0, -0.3), (s * 0.28, 0.33, -0.36), 0.035, 6) for s in (-1, 1)]
    m.add(merge(*handles), POTEAU, at)
    wheel = pieces.cylinder(0.22, 0.09, 12).at(T.translate(0, 0.22, 0.42), T.rotate_z(math.pi / 2), T.translate(0, -0.045, 0))
    m.add(wheel.shaded(g, 0.15), PLANCHE_SOMBRE, at)
    if full:
        m.add(merge(*ore_pieces(g, 0.0, 0.0, 9, 0.3, 0.2, 0.16)).moved(0, 0.44, 0), MINERAI, at)


def track(m, g, z0: float, z1: float) -> None:
    planks = [pieces.plank(0.95, 0.2, 0.045, g).moved(g.uniform(-0.03, 0.03), 0.0, z).shaded(g, 0.15)
              for z in np.arange(z0, z1, 0.27)]
    m.add(merge(*planks), PLANCHE_SOMBRE)


@kit.model("mine_fer", lods=2, ground=0.4, tags=TAGS + ("batiment", "atelier", "mine"))
def iron_mine(v):
    """The iron mine: a timbered gallery into the rock, its plank track, the barrow of ore, the spoil
    and a lamp (node 'lumiere'). 'socket_porte' (the mouth), 'socket_travail', 'socket_tas'."""
    g = v.gen
    m = Model("mine_fer")
    mine_rock(m, g, v)
    mine_dark(m, g, 0.25)
    mine_frame(m, g, v, 3)
    track(m, g, -0.95, 2.3)
    barrow(m, g, 0.1, 1.5, 0.15, True)
    m.add(merge(*ore_pieces(g, -2.0, 1.2, v.detail(18, 8), 0.75, 0.28, 0.4)), MINERAI)
    heap_into(m, g, v.detail(10, 6), 0.55, T.translate(2.3, 0, 1.15))
    m.add(merge(stick((1.05, 1.62, 0.34), (1.05, 1.62, 0.58), 0.025), stick((1.05, 1.62, 0.56), (1.05, 1.45, 0.56), 0.008)), NOIR)
    m.add(pieces.cone(0.11, 0.09, 4, start=math.pi / 4).moved(1.05, 1.39, 0.56), NOIR)
    m.child("lumiere").add(pieces.box(0.11, 0.16, 0.11).moved(1.05, 1.22, 0.56), LAMPE)
    pick = [stick((1.55, 0.02, 0.75), (1.25, 1.05, 0.35), 0.026, 6),
            pieces.sweep([(0.98, 1.0, 0.42), (1.25, 1.1, 0.34), (1.52, 1.0, 0.26)], (0.006, 0.042, 0.006), sides=5)]
    m.add(pick[0], POTEAU)
    m.add(pick[1], FER)
    m.socket("porte", T.translate(0, 0, 0.55))
    m.socket("travail", T.translate(0, 0, -0.1), T.rotate_y(math.pi))
    m.socket("tas", T.translate(-2.2, 0, 2.3))
    return m


@kit.model("mine_fer_chantier", variants=3, lods=2, ground=0.4, tags=SITE + ("mine",))
def iron_mine_site(v):
    """The mine being opened: a (the rock marked out, timber waiting), b (the mouth broken open, the
    first frame), c (all the frames, the track being laid)."""
    g = v.gen
    m = Model("mine_fer_chantier")
    mine_rock(m, g, v)
    if v.index == 0:
        stake_out(m, g, 2.2, 0.9, 0.1, 0.0, 0.7)
        pole_pile(m, g, -2.0, 1.6, 0.3, 9, 2.2)
        chips(m, g, 0.2, 0.2, v.detail(14, 7), 0.9, PIERRE)
        return m
    mine_dark(m, g, 0.12 if v.index == 1 else 0.25)
    mine_frame(m, g, v, 1 if v.index == 1 else 3)
    chips(m, g, -1.5, 1.0, v.detail(24, 10), 0.8, PIERRE)
    if v.index == 1:
        pole_pile(m, g, 2.0, 1.3, -0.4, 6, 2.2)
    else:
        track(m, g, -0.95, 0.9)
        plank_pile(m, g, 1.8, 1.3, 1.2, 2, 1.0)
        barrow(m, g, -0.3, 1.6, -0.5, False)
    return m


# ---------------------------------------------------------------------- the furnace
FX, FZ = -1.0, -0.2       # the furnace's axis; the shelter of the ingots is to its right


def furnace_footing(m, g, v) -> None:
    m.add(pieces.cylinder(1.05, 0.28, v.sides(14)).moved(FX, 0, FZ).shaded(g, 0.12), PIERRE_SOMBRE)
    ring = [pieces.rock((0.42, 0.34, 0.36), g, points=v.detail(10, 8))
            .at(T.translate(FX + 1.05 * math.cos(a), 0.0, FZ + 1.05 * math.sin(a)), T.rotate_y(-a)).shaded(g, 0.2)
            for a in np.arange(v.detail(14, 9)) * TAU / v.detail(14, 9)]
    m.add(merge(*ring), PIERRE)


def furnace_body(m, g, v, height: float) -> None:
    profile = [(0.86, 0.0), (0.8, 0.5), (0.68, 1.1), (0.56, 1.7), (0.46, 2.15), (0.5, 2.3), (0.4, 2.32), (0.28, 2.28)]
    kept = [p for p in profile if p[1] <= height]
    body = pieces.lathe(kept, v.sides(14)).jittered(0.022, g).shaded(g, 0.14)
    m.add(body, ARGILE_FOUR, T.translate(FX, 0.28, FZ))
    bands = [pieces.torus(r + 0.02, 0.03, v.sides(14), 4).moved(FX, 0.28 + y, FZ) for r, y in ((0.82, 0.4), (0.66, 1.2), (0.52, 1.9))
             if y < height - 0.1]
    if bands:
        m.add(merge(*bands), CUIR)


def bellows(m, g, x: float, z: float) -> None:
    """Two leather bags between boards, their nozzles to -x (into the furnace). The node 'soufflet'
    turns about its z axis, at the nozzles."""
    pivot = (x - 0.3, 0.36, z)
    node = m.child("soufflet", T.translate(*pivot))
    back = tuple(-v for v in pivot)
    for dz in (-0.2, 0.2):
        bag = pieces.hull([(x - 0.3, 0.36, z + dz - 0.03), (x - 0.3, 0.36, z + dz + 0.03), (x + 0.42, 0.33, z + dz - 0.16),
                           (x + 0.42, 0.33, z + dz + 0.16), (x + 0.42, 0.68, z + dz - 0.16), (x + 0.42, 0.68, z + dz + 0.16)])
        node.add(bag.shaded(g, 0.1).moved(*back), CUIR)
        node.add(pieces.hull([(px, py + 0.012, pz) for px, py, pz in ((x - 0.3, 0.36, z + dz - 0.04), (x - 0.3, 0.36, z + dz + 0.04),
                                                                      (x + 0.46, 0.68, z + dz - 0.17),
                                                                      (x + 0.46, 0.68, z + dz + 0.17))]
                             + [(x - 0.3, 0.4, z + dz), (x + 0.46, 0.73, z + dz)]).moved(*back), PLANCHE_CLAIRE)
        m.add(stick((x - 0.28, 0.37, z + dz), (x - 0.68, 0.34, z + dz * 0.5), 0.035, 7), FER)
        node.add(stick((x + 0.38, 0.7, z + dz), (x + 0.5, 1.05, z + dz), 0.022, 6).moved(*back), POTEAU)
    m.add(merge(pieces.box(0.8, 0.3, 0.68).moved(x + 0.08, 0, z)).shaded(g, 0.12), PLANCHE_SOMBRE)


def furnace_shelter(m, g, v, roof: bool) -> None:
    x0, x1, z0, z1 = 0.35, 2.75, -1.35, 0.85
    posts = [stick((x, 0, z), (x, 2.2, z), 0.08, v.sides(8)) for x in (x0, x1) for z in (z0, z1)]
    m.add(merge(*posts).shaded(g, 0.14), POTEAU)
    w, d = x1 - x0, z1 - z0
    top = T.translate((x0 + x1) / 2, 2.2, (z0 + z1) / 2)
    if not roof:
        m.add(rafters(g, w, d, 0.75, 0.25, 4), POTEAU, top)
        return
    thatch, poles, ties = thatch_roof(g, w, d, 0.75, overhang=0.28, rows=v.detail(4, 3), bundle=v.detail(0.18, 0.46),
                                      straws=v.detail(50, 0), stems=v.detail(3, 0))
    m.add(thatch, CHAUME_TOIT, top)
    m.add(poles.shaded(g, 0.1), POTEAU, top)
    m.add(ties, CORDE, top)


@kit.model("fonderie", lods=2, ground=0.05, tags=TAGS + ("batiment", "atelier", "fonderie"))
def smelter(v):
    """Where the ore becomes iron: a tall furnace of clay on its stones, the leather bellows, charcoal,
    and a thatched shelter over the ingot moulds. Node 'braises' (the fire and the glowing mouth),
    'soufflet' (the bellows). 'socket_fumee', 'socket_travail', 'socket_tas'."""
    g = v.gen
    m = Model("fonderie")
    furnace_footing(m, g, v)
    furnace_body(m, g, v, 9.0)
    mouth = [(FX + 0.27 * math.cos(a), 0.32 + 0.36 * math.sin(a), FZ + 0.82) for a in np.linspace(0, math.pi, v.detail(9, 6))]
    m.add(pieces.sweep(mouth, 0.09, sides=6).shaded(g, 0.15), PIERRE_SOMBRE)
    m.add(pieces.hull([(x, y, z) for x, y, _ in mouth for z in (FZ + 0.74, FZ + 0.8)]), NOIR_FOUR)
    fire = m.child("braises")
    fire.add(merge(*[pieces.rock((0.13, 0.08, 0.1), g, points=8).moved(FX + g.uniform(-0.16, 0.16), 0.3,
                                                                          FZ + 0.83 + g.uniform(0.0, 0.08)) for _ in range(7)]),
             BRAISE)
    fire.add(merge(flame(g, 0.22, 0.06, (0.02, 0.0), 5).moved(FX - 0.06, 0.34, FZ + 0.83),
                   flame(g, 0.3, 0.1, (0.0, 0.0), 6).moved(FX, 2.55, FZ)), FLAMME)
    m.add(pieces.cylinder(0.28, 0.03, v.sides(12)).moved(FX, 2.57, FZ), NOIR_FOUR)
    bellows(m, g, FX + 1.45, FZ)
    # The charcoal and the ore waiting.
    coal = [pieces.rock((0.17, 0.12, 0.15), g, points=7).moved(FX - 1.6 + g.uniform(-0.35, 0.35), g.uniform(0, 0.16),
                                                               FZ - 0.4 + g.uniform(-0.35, 0.35)) for _ in range(v.detail(40, 14))]
    m.add(merge(*coal), CHARBON)
    m.add(merge(*ore_pieces(g, FX - 1.45, FZ + 0.75, v.detail(12, 6), 0.42, 0.2, 0.2)), MINERAI)
    furnace_shelter(m, g, v, roof=True)
    # Moulds in their bed of sand, the first ingots, tongs.
    m.add(pieces.box(1.3, 0.1, 0.8, bevel=0.03).moved(1.75, 0, 0.1).shaded(g, 0.1), M("sable_mouleur", 0x6E5A40, 1.0))
    for k in range(4):
        x = 1.3 + 0.3 * k
        m.add(pieces.box(0.16, 0.035, 0.52).moved(x, 0.1, 0.1), NOIR_FOUR)
        if k < 3:
            m.add(pieces.box(0.11, 0.05, 0.44, bevel=0.012).moved(x, 0.11, 0.1).shaded(g, 0.1), LINGOT)
    m.add(merge(*[stick((1.2 + 0.05 * s, 0.12, 0.72), (2.0, 0.12, 0.66 - 0.05 * s), 0.016, 5) for s in (-1, 1)]), NOIR)
    put(m.root, sack(g, 0.85), T.translate(2.35, 0, -0.9))
    put(m.root, logs(g, 1.15, -0.95, 0.8, 2, 0.08))
    m.socket("fumee", T.translate(FX, 2.9, FZ))
    m.socket("travail", T.translate(FX + 0.1, 0, FZ + 1.6), T.rotate_y(math.pi))
    m.socket("tas", T.translate(3.6, 0, 0.3))
    m.socket("porte", T.translate(0.4, 0, 1.9))
    return m


@kit.model("fonderie_chantier", variants=3, lods=2, ground=0.05, tags=SITE + ("fonderie",))
def smelter_site(v):
    """The furnace going up: a (its stone footing, clay and stones waiting), b (the clay body half
    way, the shelter's posts), c (the furnace complete and cold, the roof timbers, the bellows)."""
    g = v.gen
    m = Model("fonderie_chantier")
    furnace_footing(m, g, v)
    clay = [(FX - 1.75, FZ + 0.2, 1.0), (FX - 1.55, FZ - 0.6, 0.75)]
    if v.index < 2:
        lumps = [pieces.rock((s, s * 0.45, s * 0.85), g, points=16, flat=0.25).moved(x, 0, z).shaded(g, 0.18)
                 for x, z, s in clay[:2 - v.index]]
        m.add(merge(*lumps), ARGILE)
    if v.index == 0:
        stake_out(m, g, 2.4, 2.2, 0.15, 1.55, -0.25)
        heap_into(m, g, v.detail(14, 7), 0.55, T.translate(1.5, 0, -0.3))
        return m
    furnace_body(m, g, v, 1.15 if v.index == 1 else 9.0)
    if v.index == 2:
        furnace_shelter(m, g, v, roof=False)
    if v.index == 1:
        posts = [stick((x, 0, z), (x, 2.2, z), 0.08, v.sides(8)) for x in (0.35, 2.75) for z in (-1.35, 0.85)]
        m.add(merge(*posts).shaded(g, 0.14), POTEAU)
        plank_pile(m, g, 1.55, 0.1, 0.1, 2, 1.4)
    else:
        bellows(m, g, FX + 1.45, FZ)
        straw_bundles(m, g, 2.3, -0.2, 4, math.pi / 2)
    return m


# ---------------------------------------------------------------------- the forge
GW, GD, GH, GR = 6.0, 5.0, 2.8, 1.6       # walls, eaves, rise of the roof
HX, HZ = -GW / 2 + 1.35, -GD / 2 + 1.1    # the hearth


def forge_floor(b: Build) -> None:
    g = b.gen
    b.add(SOUBASSEMENT, pieces.box(GW + 0.35, 0.2, GD + 0.35, bevel=0.05).shaded(g, 0.12))
    if not b.close:
        return
    flags = []
    for i in range(8):
        for j in range(6):
            x0, z0 = -GW / 2 + i * GW / 8, -GD / 2 + j * GD / 6
            pts = [(x + g.uniform(-0.04, 0.04), y, z + g.uniform(-0.04, 0.04)) for x in (x0 + 0.035, x0 + GW / 8 - 0.035)
                   for y in (0.18, 0.225) for z in (z0 + 0.035, z0 + GD / 6 - 0.035)]
            tone = float(g.uniform(0.82, 1.12))
            flags.append(pieces.hull(pts).painted((tone,) * 3))
    b.add(PIERRE, merge(*flags))


def forge_wall(b: Build, width: float, height: float, at, openings=()) -> None:
    """A stone wall 0.45 m thick, faced outside and inside, at the placement given (its outside +z)."""
    with b.at(at):
        spans = [(-width / 2, width / 2)]
        for x0, x1, _, _ in openings:
            spans = [s for a, c in spans for s in ((a, min(c, x0)), (max(a, x1), c)) if s[1] - s[0] > 0.05]
        for a, c in spans:
            b.add(MORTIER, pieces.box(c - a, height, 0.36).moved((a + c) / 2, 0.2, 0))
        for x0, x1, y0, y1 in openings:
            b.add(MORTIER, pieces.box(x1 - x0, y0 - 0.2, 0.36).moved((x0 + x1) / 2, 0.2, 0))
            b.add(MORTIER, pieces.box(x1 - x0, 0.2 + height - y1, 0.36).moved((x0 + x1) / 2, y1, 0))
            b.add(TAILLE, pieces.box(x1 - x0 + 0.34, 0.2, 0.52, bevel=0.03).moved((x0 + x1) / 2, y1, 0))
            b.add(TAILLE, pieces.box(x1 - x0 + 0.24, 0.1, 0.56, bevel=0.02).moved((x0 + x1) / 2, y0 - 0.1, 0))
        for turn in (0.0, math.pi):
            holes = [(x0, x1, y0, y1) if turn == 0.0 else (-x1, -x0, y0, y1) for x0, x1, y0, y1 in openings]
            with b.at(T.rotate_y(turn), T.translate(0, 0, 0.18)):
                masonry(b, width, height, holes, block=0.62, course=0.3, depth=0.08, material=PIERRE, y0=0.2)
        b.add(TAILLE, pieces.box(width + 0.06, 0.12, 0.52, bevel=0.03).moved(0, 0.2 + height, 0))


def forge_walls(b: Build, share: float = 1.0) -> None:
    window = [(-0.45, 0.45, 1.25, 2.15)]
    forge_wall(b, GW, GH * share, T.compose(T.translate(0, 0, -GD / 2 + 0.22), T.rotate_y(math.pi)),
               window if share == 1.0 else ())
    forge_wall(b, GD - 0.5, GH * share, T.compose(T.translate(-GW / 2 + 0.22, 0, 0.0), T.rotate_y(-math.pi / 2)))
    forge_wall(b, GD - 0.5, GH * min(share, 0.45), T.compose(T.translate(GW / 2 - 0.22, 0, 0.0), T.rotate_y(math.pi / 2)))


def forge_timbers(b: Build) -> None:
    g = b.gen
    posts = [pieces.beam((x, 0.2, GD / 2 - 0.18), (x, 0.2 + GH, GD / 2 - 0.18), 0.24) for x in (-GW / 2 + 0.2, 0.35, GW / 2 - 0.2)]
    posts += [pieces.beam((GW / 2 - 0.2, 0.2 + GH * 0.45, z), (GW / 2 - 0.2, 0.2 + GH, z), 0.2) for z in (-GD / 2 + 0.2, 0.0)]
    posts += [pieces.beam((-GW / 2, 0.28 + GH, z), (GW / 2, 0.28 + GH, z), 0.22, up=(0, 0, 1)) for z in (-GD / 2 + 0.22, GD / 2 - 0.18)]
    posts += [pieces.beam((x, 0.28 + GH, -GD / 2), (x, 0.28 + GH, GD / 2), 0.18) for x in (-GW / 2 + 0.2, GW / 2 - 0.2)]
    for x, side in ((0.35, -1), (0.35, 1), (GW / 2 - 0.2, -1), (-GW / 2 + 0.2, 1)):
        posts.append(pieces.beam((x, GH - 0.35, GD / 2 - 0.18), (x + side * 0.55, 0.24 + GH, GD / 2 - 0.18), 0.12))
    b.add(PLANCHE_SOMBRE, *[p.shaded(g, 0.12) for p in posts])


def forge_hearth(b: Build, stack: float) -> None:
    """The hearth in the back left corner and its chimney, stack high."""
    g = b.gen
    with b.at(T.translate(HX, 0.2, HZ)):
        b.add(MORTIER, pieces.box(1.7, 0.72, 1.3))
        with b.at(T.translate(0, 0, 0.65)):
            masonry(b, 1.7, 0.72, block=0.45, course=0.24, material=PIERRE)
        with b.at(T.rotate_y(math.pi / 2), T.translate(0, 0, 0.85)):
            masonry(b, 1.3, 0.72, block=0.45, course=0.24, material=PIERRE)
        b.add(TAILLE, pieces.box(1.85, 0.12, 1.45, bevel=0.03).moved(0, 0.72, 0))
    if stack <= 0:
        return
    with b.at(T.translate(HX, 1.04, HZ - 0.35)):
        for sx in (-0.75, 0.75):
            b.add(PIERRE, pieces.box(0.22, 0.95, 0.5, bevel=0.03).moved(sx, 0, -0.1).shaded(g, 0.12))
        b.add(PIERRE_SOMBRE, pieces.hull([(sx * w, y, z) for sx in (-1, 1) for w, y, z0, z1 in ((0.88, 0.95, -0.4, 0.62),
                                                                                                  (0.52, 1.75, -0.4, 0.3))
                                          for z in (z0, z1)]).shaded(g, 0.1))
    tall = stack - 2.75
    with b.at(T.translate(HX, 2.75, HZ - 0.4)):
        b.add(MORTIER, pieces.box(0.98, tall, 0.72))
        for turn, span, out in ((0.0, 0.98, 0.36), (math.pi / 2, 0.72, 0.49), (math.pi, 0.98, 0.36), (-math.pi / 2, 0.72, 0.49)):
            with b.at(T.rotate_y(turn), T.translate(0, 0, out)):
                masonry(b, span, tall, block=0.4, course=0.26, material=TAILLE)
        b.add(SOUBASSEMENT, pieces.box(1.2, 0.16, 0.95, bevel=0.03).moved(0, tall, 0))
        b.add(NOIR_FOUR, pieces.box(0.55, 0.03, 0.4).moved(0, tall + 0.16, 0))
    b.socket("fumee", T.translate(HX, stack + 0.45, HZ - 0.4))


def anvil_mesh():
    return pieces.hull([(-0.34, 0, -0.14), (0.34, 0, -0.14), (-0.34, 0, 0.14), (0.34, 0, 0.14), (-0.18, 0.16, -0.08),
                        (0.18, 0.16, -0.08), (-0.18, 0.16, 0.08), (0.18, 0.16, 0.08)]), \
        merge(pieces.box(0.66, 0.14, 0.24, bevel=0.02).moved(-0.05, 0.16, 0),
              pieces.hull([(0.27, 0.3, -0.11), (0.27, 0.3, 0.11), (0.27, 0.2, 0.0), (0.64, 0.27, 0.0)]))


def forge_furniture(b: Build) -> None:
    g = b.gen
    with b.at(T.translate(0.25, 0.2, 0.7)):
        b.add(POTEAU, pieces.cylinder(0.34, 0.56, 10, top=0.3).jittered(0.012, g).shaded(g, 0.18))
        b.add(BOIS_NEUF, pieces.cylinder(0.27, 0.02, 10).moved(0, 0.555, 0))
        foot, top = anvil_mesh()
        b.add(NOIR, foot.moved(0, 0.57, 0), top.moved(0, 0.57, 0))
        b.socket("enclume", T.translate(0, 0.9, 0))
        b.add(NOIR, pieces.beam((-0.2, 0.9, 0.0), (0.05, 0.9, 0.2), 0.035), pieces.box(0.17, 0.07, 0.08).moved(0.08, 0.87, 0.23))
    # The bellows against the hearth.
    with b.at(T.translate(HX + 1.45, 0.2, HZ)):
        b.add(PLANCHE_SOMBRE, pieces.box(0.55, 0.5, 0.45).moved(0.1, 0, 0))
        b.add(CUIR, pieces.hull([(-0.45, 0.6, -0.04), (-0.45, 0.6, 0.04), (0.45, 0.5, -0.28), (0.45, 0.5, 0.28),
                                 (0.45, 0.95, -0.28), (0.45, 0.95, 0.28)]), node="soufflet")
        b.add(PLANCHE_CLAIRE, pieces.hull([(-0.46, 0.63, -0.05), (-0.46, 0.63, 0.05), (0.5, 0.96, -0.3), (0.5, 0.96, 0.3),
                                           (-0.46, 0.66, -0.05), (-0.46, 0.66, 0.05), (0.5, 0.99, -0.3), (0.5, 0.99, 0.3)]),
              node="soufflet")
        b.add(NOIR, pieces.beam((-0.45, 0.62, 0), (-0.75, 0.66, 0), 0.07, sides=7))
    # The quenching trough, the tool rack, coal, ingots.
    with b.at(T.translate(1.95, 0.2, -0.35)):
        b.add(PLANCHE, pieces.box(0.7, 0.12, 1.25, bevel=0.02).moved(0, 0.08, 0),
              *[pieces.box(0.09, 0.4, 1.25, bevel=0.015).moved(s * 0.31, 0.16, 0) for s in (-1, 1)],
              *[pieces.box(0.7, 0.4, 0.09, bevel=0.015).moved(0, 0.16, s * 0.58) for s in (-1, 1)])
        b.add(EAU_AUGE, pieces.box(0.55, 0.02, 1.1).moved(0, 0.48, 0))
    with b.at(T.translate(1.0, 0.2, -GD / 2 + 0.55)):
        b.add(PLANCHE_SOMBRE, pieces.beam((-0.7, 1.75, 0), (0.95, 1.75, 0), 0.1))
        for k, x in enumerate(np.linspace(-0.55, 0.8, 6)):
            b.add(NOIR, pieces.beam((x, 1.75, 0.08), (x, 1.05 + 0.08 * (k % 3), 0.08), 0.035, sides=5))
            head = pieces.box(0.2, 0.09, 0.1) if k % 2 == 0 else pieces.torus(0.07, 0.016, 8, 4).at(T.rotate_x(math.pi / 2))
            b.add(NOIR, head.moved(x, 0.98 + 0.08 * (k % 3), 0.08))
        b.add(PLANCHE, pieces.box(1.5, 0.08, 0.5, bevel=0.015).moved(0.1, 0.72, 0.1),
              *[pieces.box(0.09, 0.72, 0.09).moved(x, 0, z) for x in (-0.55, 0.75) for z in (-0.08, 0.28)])
        bars = [pieces.box(0.34, 0.06, 0.09, bevel=0.012).moved(0.45, 0.8 + 0.065 * (k // 3), 0.02 + 0.11 * (k % 3)) for k in range(5)]
        b.add(LINGOT, *bars)
    coal = [pieces.rock((0.18, 0.12, 0.16), g, points=7).moved(HX - 0.4 + g.uniform(-0.45, 0.45), 0.2 + g.uniform(0, 0.12),
                                                               HZ + 1.55 + g.uniform(-0.35, 0.35))
            for _ in range(28 if b.close else 10)]
    b.add(CHARBON, *coal)


@kit.model("forge", lods=2, ground=0.05, tags=TAGS + ("batiment", "atelier", "monument"))
def forge(v):
    """The forge, the work that ends the age of stone: walls of stone open to the front, a slate roof
    on oak posts, the tall chimney over its hearth, bellows, anvil, trough and tools. Nodes 'braises'
    (the fire), 'soufflet' (the bellows), 'lumiere' (the lamp). 'socket_fumee', 'socket_enclume',
    'socket_travail', 'socket_porte'. The bellows turn about their z axis, at the nozzle."""
    g = v.gen
    b = Build("forge", g, v.lod)
    forge_floor(b)
    forge_walls(b)
    forge_timbers(b)
    gable_roof(b, ARDOISE, GW, GD, GR, 0.36 + GH, PIERRE, overhang=0.55, end=0.3)
    forge_hearth(b, 7.2)
    forge_furniture(b)
    b.add(BRAISE, *[pieces.rock((0.24, 0.1, 0.2), g, points=8).moved(HX + g.uniform(-0.5, 0.5), 1.04, HZ + g.uniform(-0.15, 0.35))
                    for _ in range(10)], node="braises")
    b.add(FLAMME, *[flame(g, g.uniform(0.2, 0.42), 0.07, (0.02, 0.0), 5).moved(HX + dx, 1.1, HZ + 0.05) for dx in (-0.22, 0.05, 0.27)],
          node="braises")
    b.add(NOIR, pieces.beam((0.35, GH - 0.1, GD / 2 - 0.02), (0.35, GH - 0.1, GD / 2 + 0.3), 0.04),
          pieces.cone(0.16, 0.13, 4, start=math.pi / 4).moved(0.35, GH - 0.32, GD / 2 + 0.3))
    b.add(LAMPE, pieces.box(0.15, 0.22, 0.15).moved(0.35, GH - 0.55, GD / 2 + 0.3), node="lumiere")
    b.socket("travail", T.translate(0.25, 0.2, 1.5), T.rotate_y(math.pi))
    b.socket("porte", T.translate(-1.2, 0, GD / 2 + 0.6))
    return b.done({"soufflet": (HX + 1.0, 0.82, HZ)})


@kit.model("forge_chantier", variants=3, lods=2, ground=0.05, tags=SITE + ("forge",))
def forge_site(v):
    """The forge going up: a (the floor, stakes, stones and timber waiting), b (the walls half way,
    the hearth), c (walls, posts and roof timbers, the chimney)."""
    g = v.gen
    b = Build("forge_chantier", g, v.lod)
    forge_floor(b)
    if v.index >= 1:
        forge_walls(b, 0.55 if v.index == 1 else 1.0)
        forge_hearth(b, 0.0 if v.index == 1 else 6.0)
    if v.index == 2:
        forge_timbers(b)
        b.add(POTEAU, rafters(g, GW, GD, GR, 0.45, 7).moved(0, 0.36 + GH, 0))
    m = b.done()
    if v.index == 0:
        stake_out(m, g, GW, GD, 0.45)
        heap_into(m, g, v.detail(26, 12), 0.85, T.translate(-1.5, 0.22, -0.4))
        pole_pile(m, g, 1.4, 0.9, 0.15, 9, 2.6)
        plank_pile(m, g, 1.3, -1.0, -0.1, 4, 1.9)
    elif v.index == 1:
        heap_into(m, g, v.detail(14, 7), 0.6, T.translate(1.3, 0.22, 0.9))
        leaning = [pieces.beam((x, 0.2, GD / 2 + 0.4), (x, 1.9, -0.2 + GD / 2), 0.2, 0.05) for x in (-2.1, -1.85)]
        m.add(merge(*leaning).shaded(g, 0.15), PLANCHE_CLAIRE)
    else:
        slates = [pieces.box(0.5, 0.035, 0.32).moved(1.2 + g.uniform(-0.04, 0.04), 0.22 + 0.038 * k, 0.8) for k in range(9)]
        slates += [pieces.box(0.5, 0.035, 0.32).moved(1.85 + g.uniform(-0.04, 0.04), 0.22 + 0.038 * k, 0.75) for k in range(6)]
        m.add(merge(*slates).shaded(g, 0.12), ARDOISE)
        put(m.root, sack(g), T.translate(-1.6, 0.2, 1.2))
    return m
