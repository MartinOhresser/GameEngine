"""Age 1, its end: the iron found in the cliff, and what is built to work it - the mine, the furnace
(bas fourneau) and the forge, the work that ends the age.

Building sites are 'x_chantier_a', '_b', '_c', then 'x', with the same origin and footprint. Fire
that the engine lights is in the node 'braises'. Front of every model: +z."""

from __future__ import annotations

import math

import numpy as np

from age0 import flame, put
from age0_house import heap_into, stone
from age0_tools import pick_parts
from age1_racks import put_down
from age1 import standing, ARGILE, ARGILE_FOUR, BOIS_NEUF, EAU_AUGE, MINERAI, NOIR_FOUR, PIERRE_DRESSEE, TERRE_CUITE, logs, stick
from age1_ateliers import atelier, drawings, shelves
from age1_village import chips, jar, leaf_roof, plank_pile, pole_pile, rafters, stake_out
from arch import MORTIER, SOUBASSEMENT, TAILLE, Build, masonry
from common import (BRAISE, CHARBON, CORDE, FLAMME, M, PIERRE, PIERRE_SOMBRE, PLANCHE, PLANCHE_CLAIRE,
                    PLANCHE_SOMBRE, POTEAU, TAU, Model, T, kit, merge, pieces, rock_face)

TAGS = ("age1",)
SITE = TAGS + ("batiment", "chantier")

ROCHE = M("roche", 0x857C70, 0.95, tint=True)
ROCHE_OMBRE = M("roche_ombre", 0x655E55, 0.95, tint=True)
VEINE = M("veine_de_fer", 0x66281B, 0.95)          # the seam: dark rust red, matt, so that it reads as ore
VEINE_CLAIRE = M("veine_de_fer_claire", 0x8E4A30, 0.95)
LINGOT = M("fer_lingot", 0x6A6560, 0.55, 0.35)
LAUZE = M("lauze", 0x7E807E, 0.95, tint=True)      # flat stones laid as a roof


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
    """A stretch of cliff, 9 m wide and 6 m high, with the seam of iron running across it: a dark
    rust red on the grey rock, to be spotted from the lagoon. Stand it against the hill; 'socket_travail' at its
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
            glints.append(pieces.rock((0.2, 0.14, 0.16), g, points=8).moved(x + g.uniform(-0.15, 0.15),
                                                                              y + g.uniform(-0.1, 0.12), z + s * 0.34))
    m.add(merge(*seam), VEINE)
    m.add(merge(*glints), VEINE_CLAIRE)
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


# ---------------------------------------------------------------------- light
def torch(m, g, x: float, y: float, z: float, lean: float = 0.25) -> None:
    """A torch set in the wall: its stick and its wrapped head; the flame is in the node 'lumiere'."""
    top = (x, y + 0.42, z + lean * 0.42)
    m.add(stick((x, y, z), top, 0.028, 6).shaded(g, 0.15), POTEAU)
    m.add(pieces.cylinder(0.055, 0.11, 8, top=0.065).moved(top[0], top[1] - 0.02, top[2]).shaded(g, 0.2), CHARBON)
    m.child("lumiere").add(flame(g, 0.24, 0.07, (0.015, 0.0), 6).moved(top[0], top[1] + 0.07, top[2]), FLAMME)


def fire_bowl(m, g, x: float, y: float, z: float) -> None:
    """A bowl of fired clay holding a small fire (the flame in the node 'lumiere')."""
    bowl = pieces.lathe([(0.07, 0.0), (0.17, 0.08), (0.19, 0.13), (0.16, 0.13), (0.07, 0.05), (0.0, 0.05)], 12)
    m.add(bowl.moved(x, y, z).shaded(g, 0.12), TERRE_CUITE)
    fire = m.child("lumiere")
    fire.add(merge(*[flame(g, g.uniform(0.14, 0.26), 0.055, (0.01, 0.0), 6).moved(x + dx, y + 0.07, z + dz)
                     for dx, dz in ((-0.05, 0.01), (0.05, -0.02), (0.0, 0.04))]), FLAMME)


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
    and a torch (its flame in node 'lumiere'). 'socket_porte' (the mouth), 'socket_travail', 'socket_tas'."""
    g = v.gen
    m = Model("mine_fer")
    mine_rock(m, g, v)
    mine_dark(m, g, 0.25)
    mine_frame(m, g, v, 3)
    track(m, g, -0.95, 2.3)
    barrow(m, g, 0.1, 1.5, 0.15, True)
    m.add(merge(*ore_pieces(g, -2.0, 1.2, v.detail(18, 8), 0.75, 0.28, 0.4)), MINERAI)
    heap_into(m, g, v.detail(10, 6), 0.55, T.translate(2.3, 0, 1.15))
    torch(m, g, 1.13, 1.05, 0.42)
    for side in (-1, 1):
        put_down(m, pick_parts(v), T.translate(side * 1.3, 0.0, 0.55), T.rotate_z(side * 0.42), T.rotate_y(math.pi / 2))
    m.socket("porte", T.translate(0, 0, 0.55))
    m.socket("travail", T.translate(0, 0, -0.1), T.rotate_y(math.pi))
    m.socket("tas", T.translate(-2.2, 0, 2.3))
    standing(m, ((-0.42, -0.35, -0.42, -1.2), (0.42, -0.35, 0.42, -1.2), (-1.75, 0.15, -2.3, -1.0)),
             (1.75, 0.3, 1.9, -1.0))
    atelier(m, g, v, ("minerai", "etai", "rail"), 6.1, 0.0)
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
    body = pieces.lathe(kept, v.sides(14)).jittered(0.03, g).shaded(g, 0.24)
    m.add(body, ARGILE_FOUR, T.translate(FX, 0.28, FZ))
    bands = [pieces.torus(r + 0.02, 0.03, v.sides(14), 4).moved(FX, 0.28 + y, FZ) for r, y in ((0.82, 0.4), (0.66, 1.2), (0.52, 1.9))
             if y < height - 0.1]
    if bands:
        m.add(merge(*bands), M("argile_cuite_sombre", 0x5C4436, 0.98))


TOILE_SOUFFLET = M("toile_de_voile", 0xDCD0B4, 0.95)


def cloth_bag(g, x0: float, y: float, x1: float, low: float, high: float, z: float, half: float) -> list:
    """The folds of a bellows of cloth, from its nozzle at (x0, y) to its open end at x1."""
    folds, out = 4, []
    for k in range(folds):
        a, b = low + (high - low) * k / folds, low + (high - low) * (k + 1) / folds
        wide = half * (1.0 if k % 2 == 0 else 0.82)
        fold = pieces.hull([(x0, y - 0.02 + 0.01 * k, z - 0.03), (x0, y - 0.02 + 0.01 * k, z + 0.03),
                            (x1, a, z - wide), (x1, a, z + wide), (x1, b, z - wide), (x1, b, z + wide)])
        out.append(fold.painted((1.0, 1.0, 1.0) if k % 2 == 0 else (0.72, 0.7, 0.64)).shaded(g, 0.05))
    return out


def bellows(m, g, x: float, z: float) -> None:
    """Two bags of sail cloth between boards, their nozzles to -x (into the furnace). The node 'soufflet'
    turns about its z axis, at the nozzles."""
    pivot = (x - 0.3, 0.36, z)
    node = m.child("soufflet", T.translate(*pivot))
    back = tuple(-v for v in pivot)
    for dz in (-0.2, 0.2):
        for mesh in cloth_bag(g, x - 0.3, 0.36, x + 0.42, 0.33, 0.68, z + dz, 0.16):
            node.add(mesh.moved(*back), TOILE_SOUFFLET)
        node.add(pieces.hull([(px, py + 0.012, pz) for px, py, pz in ((x - 0.3, 0.36, z + dz - 0.04), (x - 0.3, 0.36, z + dz + 0.04),
                                                                      (x + 0.46, 0.68, z + dz - 0.17),
                                                                      (x + 0.46, 0.68, z + dz + 0.17))]
                             + [(x - 0.3, 0.4, z + dz), (x + 0.46, 0.73, z + dz)]).moved(*back), PLANCHE_CLAIRE)
        m.add(stick((x - 0.28, 0.37, z + dz), (x - 0.68, 0.34, z + dz * 0.5), 0.05, 7).shaded(g, 0.12), TERRE_CUITE)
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
    leaf_roof(m, g, w, d, 0.75, 0.0, overhang=0.3, rows=v.detail(4, 3), width=v.detail(0.42, 0.7),
              segments=v.detail(6, 3), place=top)


@kit.model("fonderie", lods=2, ground=0.05, tags=TAGS + ("batiment", "atelier", "fonderie"))
def smelter(v):
    """Where the ore becomes iron: a tall furnace of clay on its stones, its bellows of sail cloth, charcoal,
    and a thatched shelter over the moulds (empty until iron is made: 'tas_lingots'). Node 'braises' (the fire and the glowing mouth),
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
    m.add(merge(*[stick((1.2 + 0.05 * s, 0.12, 0.72), (2.0, 0.12, 0.66 - 0.05 * s), 0.022, 6) for s in (-1, 1)]).shaded(g, 0.15), PLANCHE_SOMBRE)
    put(m.root, jar(g, 1.2), T.translate(2.35, 0, -0.9))
    put(m.root, logs(g, 1.15, -0.95, 0.8, 2, 0.08))
    m.socket("fumee", T.translate(FX, 2.9, FZ))
    m.socket("travail", T.translate(FX + 0.1, 0, FZ + 1.6), T.rotate_y(math.pi))
    m.socket("tas", T.translate(3.6, 0, 0.3))
    m.socket("porte", T.translate(0.4, 0, 1.9))
    standing(m, ((1.42, 0.0, 0.0, 0.0), (-1.0, 1.15, -1.0, -0.2)), (0.05, 1.3, -0.8, -0.2))
    atelier(m, g, v, ("lingot",), 0.0, -2.6, 2.6)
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
        pole_pile(m, g, 2.4, -0.2, math.pi / 2, 9, 1.6)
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


def slab_roof(b: Build, w: float, d: float, rise: float, y: float, overhang: float = 0.55, end: float = 0.3) -> None:
    """A roof of flat stones laid in rows from the eaves up (ridge along x) over walls w by d whose top
    is at y, with its two stone gables."""
    g = b.gen
    slope = math.atan2(rise, d / 2)
    run = (d / 2 + overhang) / math.cos(slope)
    half = w / 2 + end
    rows, width = (9, 0.55) if b.close else (5, 1.1)
    long = run / rows * 1.45
    under, slabs = [], []
    for side in (-1, 1):
        under.append(pieces.hull([(x, py + dy, pz) for x in (-half + 0.06, half - 0.06)
                                  for py, pz in ((rise, 0.0), (rise - run * math.sin(slope), side * run * math.cos(slope)))
                                  for dy in (-0.09, -0.01)]))
        for row in range(rows):
            end_u = run - row * (run - long) / (rows - 1)
            x = -half - (row % 2) * width * 0.45
            while x < half - 0.05:
                wide = width * g.uniform(0.65, 1.5)
                x0, x1 = max(x, -half), min(x + wide, half)
                x += wide
                if x1 - x0 < 0.12:
                    continue
                u = end_u + g.uniform(-0.11, 0.06)                    # ragged: split stone, not a sawn tile
                pts = [(px + g.uniform(-0.06, 0.06), py, pz + g.uniform(-0.07, 0.07)) for px in (x0 + 0.02, x1 - 0.02)
                       for py in (0.0, 0.085) for pz in (-long, 0.0)]
                tone = ((1.0, 1.0, 0.98), (0.84, 0.87, 0.9), (1.06, 1.02, 0.93), (0.7, 0.71, 0.72))[int(g.integers(0, 4))]
                at = T.compose(T.translate(0, rise - u * math.sin(slope) + 0.035 + 0.016 * row, side * u * math.cos(slope)),
                               T.rotate_x(side * slope))
                if side < 0:
                    pts = [(px, py, -pz) for px, py, pz in pts]
                slabs.append(pieces.hull(pts).at(at).painted(tone).shaded(g, 0.1))
    with b.at(T.translate(0, y, 0)):
        b.add(MORTIER, merge(*under))
        b.add(LAUZE, merge(*slabs))
        ridge = [pieces.rock((0.5, 0.24, 0.42), g, points=10).moved(x, rise + 0.12, 0.0).shaded(g, 0.18)
                 for x in np.arange(-half + 0.2, half, 0.42)]
        b.add(PIERRE_SOMBRE, merge(*ridge))
        for side in (-1, 1):
            gable = pieces.section([(-d / 2 + 0.05, 0.0), (d / 2 - 0.05, 0.0), (0.0, rise - 0.06)], 0.34)
            b.add(PIERRE, gable.shaded(g, 0.12).moved(side * (w / 2 - 0.2), 0, 0))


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


def forge_furniture(b: Build) -> None:
    g = b.gen
    with b.at(T.translate(0.25, 0.2, 0.7)):
        b.add(POTEAU, pieces.cylinder(0.34, 0.56, 10, top=0.3).jittered(0.012, g).shaded(g, 0.18))
        b.add(BOIS_NEUF, pieces.cylinder(0.27, 0.02, 10).moved(0, 0.555, 0))
        # The first anvil: a big flat stone on a block of stone, and a hammer with its head of stone.
        stone_top = pieces.rock((0.86, 0.2, 0.56), g, points=22, flat=0.45).moved(0, 0.53, 0)
        b.add(PIERRE_SOMBRE, stone_top.shaded(g, 0.1))
        b.socket("enclume", T.translate(0, 0.74, 0))
        b.add(POTEAU, pieces.beam((-0.22, 0.75, 0.02), (0.08, 0.75, 0.2), 0.035, sides=6))
        b.add(PIERRE, pieces.rock((0.2, 0.11, 0.13), g, points=12).moved(0.11, 0.72, 0.22))
    # The bellows against the hearth.
    with b.at(T.translate(HX + 1.45, 0.2, HZ)):
        b.add(PLANCHE_SOMBRE, pieces.box(0.55, 0.5, 0.45).moved(0.1, 0, 0))
        b.add(TOILE_SOUFFLET, *cloth_bag(g, -0.45, 0.62, 0.45, 0.5, 0.95, 0.0, 0.28), node="soufflet")
        b.add(PLANCHE_CLAIRE, pieces.hull([(-0.46, 0.63, -0.05), (-0.46, 0.63, 0.05), (0.5, 0.96, -0.3), (0.5, 0.96, 0.3),
                                           (-0.46, 0.66, -0.05), (-0.46, 0.66, 0.05), (0.5, 0.99, -0.3), (0.5, 0.99, 0.3)]),
              node="soufflet")
        b.add(TERRE_CUITE, pieces.beam((-0.45, 0.62, 0), (-0.75, 0.66, 0), 0.09, sides=7))
    # The quenching trough, the bench, the charcoal.
    with b.at(T.translate(1.95, 0.2, -0.35)):
        b.add(PLANCHE, pieces.box(0.7, 0.12, 1.25, bevel=0.02).moved(0, 0.08, 0),
              *[pieces.box(0.09, 0.4, 1.25, bevel=0.015).moved(s * 0.31, 0.16, 0) for s in (-1, 1)],
              *[pieces.box(0.7, 0.4, 0.09, bevel=0.015).moved(0, 0.16, s * 0.58) for s in (-1, 1)])
        b.add(EAU_AUGE, pieces.box(0.55, 0.02, 1.1).moved(0, 0.48, 0))
    with b.at(T.translate(1.0, 0.2, -GD / 2 + 0.55)):       # a bench: clay jars under it, moulds on it
        b.add(PLANCHE, pieces.box(1.5, 0.08, 0.5, bevel=0.015).moved(0.1, 0.72, 0.1),
              *[pieces.box(0.09, 0.72, 0.09).moved(x, 0, z) for x in (-0.55, 0.75) for z in (-0.08, 0.28)])
        b.add(TERRE_CUITE, *[pieces.box(0.3, 0.09, 0.2, bevel=0.02).moved(-0.4 + 0.42 * k, 0.8, 0.1) for k in range(3)])
        for x in (-0.2, 0.45):
            for mesh, material in jar(g, 0.95):
                b.add(material, mesh.moved(x, 0.0, 0.12))
    coal = [pieces.rock((0.18, 0.12, 0.16), g, points=7).moved(HX - 0.4 + g.uniform(-0.45, 0.45), 0.2 + g.uniform(0, 0.12),
                                                               HZ + 1.55 + g.uniform(-0.35, 0.35))
            for _ in range(28 if b.close else 10)]
    b.add(CHARBON, *coal)


@kit.model("forge", lods=2, ground=0.05, tags=TAGS + ("batiment", "atelier", "monument"))
def forge(v):
    """The forge, the work that ends the age of stone: walls of stone open to the front, a roof of flat stones
    on oak posts, the tall chimney over its hearth, bellows, the flat stone that serves as anvil, trough and bench. Nodes 'braises'
    (the fire), 'soufflet' (the bellows), 'lumiere' (the small fire in its bowl). 'socket_fumee', 'socket_enclume',
    'socket_travail', 'socket_porte'. The bellows turn about their z axis, at the nozzle."""
    g = v.gen
    b = Build("forge", g, v.lod)
    forge_floor(b)
    forge_walls(b)
    forge_timbers(b)
    slab_roof(b, GW, GD, GR, 0.36 + GH)
    forge_hearth(b, 7.2)
    forge_furniture(b)
    b.add(BRAISE, *[pieces.rock((0.24, 0.1, 0.2), g, points=8).moved(HX + g.uniform(-0.5, 0.5), 1.04, HZ + g.uniform(-0.15, 0.35))
                    for _ in range(10)], node="braises")
    b.add(FLAMME, *[flame(g, g.uniform(0.2, 0.42), 0.07, (0.02, 0.0), 5).moved(HX + dx, 1.1, HZ + 0.05) for dx in (-0.22, 0.05, 0.27)],
          node="braises")
    b.socket("travail", T.translate(0.25, 0.2, 1.5), T.rotate_y(math.pi))
    b.socket("porte", T.translate(-1.2, 0, GD / 2 + 0.6))
    m = b.done({"soufflet": (HX + 1.0, 0.82, HZ)})
    m.add(pieces.rock((0.46, 0.66, 0.46), g, points=14, flat=0.35).moved(0.82, 0.0, GD / 2 + 0.28).shaded(g, 0.15), PIERRE)
    fire_bowl(m, g, 0.82, 0.62, GD / 2 + 0.28)
    for side in (-1, 1):                                  # the shutters of the back window, open outward
        leaf = pieces.box(0.42, 0.88, 0.05, bevel=0.012).moved(side * 0.69, 1.26, -GD / 2 - 0.07)
        m.add(leaf.shaded(g, 0.15), PLANCHE_SOMBRE)
    standing(m, ((-0.6, 0.75, 0.25, 0.7), (-1.5, -0.35, -2.2, -1.5)), (1.1, 0.85, 0.25, 0.7), (2.3, 2.7))
    drawings(m, g, ("hache", "beche"), 1.3, 1.65, -GD / 2 + 0.52, 2)     # before the face of the stone wall
    shelves(m, g, 2.25, -GD / 2 + 0.5, 0.66, y=1.05)
    return m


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
        slates = [pieces.box(0.5, 0.05, 0.34).moved(1.2 + g.uniform(-0.04, 0.04), 0.22 + 0.038 * k, 0.8) for k in range(9)]
        slates += [pieces.box(0.5, 0.035, 0.32).moved(1.85 + g.uniform(-0.04, 0.04), 0.22 + 0.038 * k, 0.75) for k in range(6)]
        m.add(merge(*slates).shaded(g, 0.12), LAUZE)
        put(m.root, jar(g, 1.3), T.translate(-1.6, 0.2, 1.2))
    return m
