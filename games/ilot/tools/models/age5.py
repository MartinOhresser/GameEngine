"""The first buildings of age 5, steam: the coal mine, the steelworks, the factories, the station and
its little train, the workers' houses, the gas works, the gas lamp and the telegraph, the steam trawler, the airship and
the world exhibition. Fronts face +z
(the engine and the wagon too); lit windows are in 'lumieres', lamps in 'lumiere', furnaces in
'braises'; wheels that turn have their node."""

from __future__ import annotations

import math

import numpy as np

from age3 import placed_barrels, placed_crates
from arch import (ARDOISE, BOISERIE, BRIQUE, ENDUIT, LAMPE, MORTIER, NOIR, OR, SOUBASSEMENT, TAILLE, TOILE, VOLET,
                  Build, chimney, cornice, disc, door, flag, gable_roof, hip_roof, lantern, quoins, sack, stairs,
                  tiled_roof, tones, upright, voussoirs, walls, window)
from common import (BRAISE, CORDE, FER, FEUILLAGE_SOMBRE, M, PLANCHE, PLANCHE_CLAIRE, PLANCHE_SOMBRE, TAU, T, kit, lin,
                    merge, pieces)

A5 = ("age5",)

SUIE = M("brique_suie", 0x7A3A2E, 0.92)
FONTE = M("fonte", 0x3A3836, 0.55, 0.7)
ACIER = M("acier", 0x8A9096, 0.35, 0.85)
LAITON = M("laiton", 0xC99A3A, 0.35, 0.9)
HOUILLE = M("houille", 0x1C1A1C, 0.6, 0.2)
VERT_MACHINE = M("vert_machine", 0x1F4A38, 0.45, 0.4, tint=True)
ROUGE_MACHINE = M("rouge_machine", 0x8A261E, 0.5, 0.3)
FUMEE_VITRE = M("verriere", 0x56707C, 0.12, 0.3)


def brick_walls(b: Build, w: float, d: float, h: float, material=BRIQUE) -> None:
    """A brick block: its courses drawn by thin mortar bands, on a stone footing."""
    b.add(SOUBASSEMENT, pieces.box(w + 0.2, 0.35, d + 0.2, bevel=0.04))
    b.add(material, tones(pieces.box(w, h, d), b.gen, 0.04))
    if b.close:
        b.add(MORTIER, *[pieces.box(w + 0.012, 0.022, d + 0.012).moved(0, y, 0) for y in np.arange(0.62, h - 0.1, 0.27)])


def arched_row(b: Build, span: float, n: int, y: float, w: float, h: float, skip=()) -> None:
    for k in range(n):
        if k not in skip:
            window(b, -span / 2 + (k + 0.5) * span / n, y, w, h, arched=True, frame=NOIR)


def stack(b: Build, x: float, z: float, h: float, r: float = 0.6, socket: str = "fumee") -> None:
    """A tall round factory chimney with its iron rings."""
    sides = 14 if b.close else 8
    b.add(SOUBASSEMENT, pieces.box(r * 2.8, 1.0, r * 2.8, bevel=0.1).moved(x, 0, z))
    shaft = pieces.lathe([(r * 1.15, 1.0), (r, h * 0.35), (r * 0.8, h * 0.75), (r * 0.66, h)], sides)
    shaft = shaft.painted(lambda c, n: (0.45, 0.4, 0.4) if c[1] > h * 0.86 else ((1, 1, 1) if int(c[1] / 0.9) % 2 else (0.9, 0.88, 0.87)))
    b.add(BRIQUE, tones(shaft, b.gen, 0.1).moved(x, 0, z))
    for f, rr in ((0.36, 1.02), (0.62, 0.9), (0.99, 0.72), (0.9, 0.73)):
        b.add(FONTE, pieces.torus(r * rr, 0.07, sides, 4).moved(x, h * f, z))
    b.socket(socket, T.translate(x, h + 0.3, z))


def wheel(r: float, width: float, spokes: int, n: int):
    """A wheel around the x axis, centred."""
    parts = [pieces.torus(r - width / 2, width / 2, n, 4).at(T.rotate_z(math.pi / 2))]
    parts += [pieces.beam((0, 0, 0), (0, (r - width) * math.cos(a), (r - width) * math.sin(a)), width * 0.6) for a in np.arange(spokes) * TAU / spokes]
    parts.append(pieces.cylinder(r * 0.18, width * 1.6, 8).at(T.translate(-width * 0.8, 0, 0), T.rotate_z(-math.pi / 2)))
    return merge(*parts)


def coal_heap(b: Build, x: float, z: float, r: float, n: int) -> None:
    g = b.gen
    b.add(HOUILLE, pieces.cone(r, r * 0.6, 10).moved(x, 0, z))
    for _ in range(n):
        a, u = g.uniform(0, TAU), g.uniform(0, 0.95)
        lump = pieces.rock((0.3, 0.22, 0.26), g, points=8)
        b.add(HOUILLE, tones(lump, g, 0.5).moved(x + u * r * math.cos(a), r * 0.6 * (1 - u) * 0.9, z + u * r * math.sin(a)))


# ---------------------------------------------------------------------- coal and steel
@kit.model("mine_charbon", lods=2, tags=A5 + ("batiment", "atelier"))
def mine_charbon(v):
    """The pithead: an iron headframe with its two great wheels (nodes 'roue_a', 'roue_b', around x),
    the winding house, the coal heaps and a tub on rails."""
    b = Build("mine_charbon", v.gen, v.lod)
    g = b.gen
    H = 9.5
    legs = []
    for sx in (-1, 1):
        for sz in (-1, 1):
            legs.append(pieces.beam((sx * 1.6, 0.06, sz * 1.6), (sx * 0.8, H, sz * 0.8), 0.24))
        for k in range(4):
            y0, y1 = max(0.06, H * k / 4), H * (k + 1) / 4
            w0, w1 = 1.6 - 0.8 * k / 4, 1.6 - 0.8 * (k + 1) / 4
            legs.append(pieces.beam((sx * w0, y0, -w0), (sx * w1, y1, w1), 0.09))
            legs.append(pieces.beam((sx * w0, y0, w0), (sx * w1, y1, -w1), 0.09))
            legs.append(pieces.beam((sx * w1, y1, -w1), (sx * w1, y1, w1), 0.12))
            legs.append(pieces.beam((-w1, y1, sx * w1), (w1, y1, sx * w1), 0.12))
        legs.append(pieces.beam((sx * 0.6, 0.08, -4.4), (sx * 0.6, H - 0.2, -0.6), 0.22))
    b.add(FONTE, *legs)
    b.add(PLANCHE_SOMBRE, pieces.box(2.2, 0.15, 2.2).moved(0, H, 0))
    pivots = {}
    for k, x in enumerate((-0.45, 0.45)):
        name, centre = f"roue_{'ab'[k]}", (x, H + 1.15, 0.2)
        pivots[name] = centre
        b.add(ROUGE_MACHINE, wheel(1.1, 0.14, 8, 20 if b.close else 10).moved(*centre), node=name)
        b.add(FONTE, *[pieces.beam((x + s * 0.2, H, 0.2), (x + s * 0.1, H + 1.15, 0.2), 0.11) for s in (-1, 1)])
        b.add(NOIR, pieces.rope((x, H + 2.23, 0.2), (x, 0.6, 0.55), radius=0.028), pieces.rope((x, H + 1.9, -0.55), (x, 2.6, -4.6), radius=0.028))
    b.add(FONTE, pieces.box(1.3, 1.7, 1.1, bevel=0.06).moved(0, 0.6, 0.0))
    b.add(TAILLE, pieces.cylinder(1.7, 0.45, 12))
    with b.at(T.translate(0, 0, -5.8)):
        brick_walls(b, 4.6, 3.0, 3.4)
        with b.at(T.translate(0, 0, 1.5)):
            arched_row(b, 4.2, 3, 1.1, 0.75, 1.5, skip=(1,))
            door(b, 0.0, 1.1, 2.3, material=VOLET, step=False)
        for s in (-1, 1):
            with b.at(T.translate(s * 2.3, 0, 0), T.rotate_y(s * math.pi / 2)):
                arched_row(b, 2.6, 2, 1.1, 0.65, 1.4)
        gable_roof(b, ARDOISE, 4.6, 3.0, 1.2, 3.4, BRIQUE, overhang=0.3)
        stack(b, 3.2, -0.6, 8.0, 0.42)
    coal_heap(b, 3.7, 0.4, 1.7, 46 if b.close else 12)
    coal_heap(b, 3.3, 2.8, 1.0, 20 if b.close else 6)
    for x in (-0.38, 0.38):
        b.add(ACIER, pieces.beam((x, 0.1, 1.8), (x, 0.1, 6.0), 0.08))
    b.add(PLANCHE_SOMBRE, *[pieces.box(1.1, 0.08, 0.18).moved(0, 0, z) for z in np.arange(1.9, 6.0, 0.5)])
    tub = pieces.hull([(sx * w, y, 4.2 + sz * d) for y, w, d in ((0.4, 0.36, 0.45), (1.0, 0.55, 0.65)) for sx in (-1, 1) for sz in (-1, 1)])
    b.add(FONTE, tones(tub, g, 0.15), *[wheel(0.22, 0.07, 4, 10).moved(s * 0.38, 0.36, 4.2 + dz) for s in (-1, 1) for dz in (-0.28, 0.28)])
    b.add(HOUILLE, *[tones(pieces.rock((0.35, 0.24, 0.32), g, points=8), g, 0.5).moved(g.uniform(-0.3, 0.3), 0.92, 4.2 + g.uniform(-0.4, 0.4))
                     for _ in range(9)])
    lantern(b, 0.0, 2.6, 0.95)
    b.socket("porte", T.translate(0, 0, -3.9))
    return b.done(pivots)


@kit.model("acierie", lods=2, tags=A5 + ("batiment", "atelier"))
def acierie(v):
    """The steelworks: a long brick hall with its tall windows, the blast furnace wrapped in pipes,
    two chimneys, the glowing mouth of the furnace in the node 'braises'."""
    b = Build("acierie", v.gen, v.lod)
    g = b.gen
    W, D, H = 12.0, 6.6, 5.2
    front = D / 2
    with b.at(T.translate(-1.5, 0, 0)):
        brick_walls(b, W, D, H, SUIE)
        for x in np.linspace(-W / 2, W / 2, 6):
            b.add(BRIQUE, *[pieces.box(0.42, H, 0.3).moved(x, 0, s * (front + 0.05)) for s in (-1, 1)])
        for s, turn in ((1, 0.0), (-1, math.pi)):
            with b.at(T.rotate_y(turn), T.translate(0, 0, front)):
                arched_row(b, W, 5, 1.2, 1.3, 3.0, skip=(2,) if s > 0 else ())
        with b.at(T.translate(0, 0, front)):
            door(b, 0.0, 2.0, 3.4, material=VOLET, double=True, step=False)
        cornice(b, W, D, H, material=BRIQUE, h=0.3, out=0.22)
        gable_roof(b, ARDOISE, W, D, 1.9, H + 0.3, SUIE, overhang=0.35)
        with b.at(T.translate(0, H + 1.9, 0)):
            b.add(SUIE, pieces.box(W * 0.6, 0.7, 1.6))
            b.add(FUMEE_VITRE, *[pieces.box(W * 0.6 - 0.4, 0.42, 0.05).moved(0, 0.14, s * 0.81) for s in (-1, 1)])
            tiled_roof(b, ARDOISE, (W * 0.31, 1.05), (W * 0.31, 0.04), 0.6, 0.7)
    fx = 6.6
    sides = 14 if b.close else 8
    b.add(TAILLE, pieces.box(3.4, 0.6, 3.4, bevel=0.1).moved(fx, 0, 0))
    furnace = pieces.lathe([(1.55, 0.6), (1.45, 2.4), (1.75, 3.6), (1.25, 6.8), (0.8, 7.6), (0.95, 8.1), (0.0, 8.2)], sides)
    b.add(FONTE, tones(furnace.painted(lambda c, n: (1.25, 0.95, 0.85) if 2.6 < c[1] < 4.4 else (1, 1, 1)), g, 0.1).moved(fx, 0, 0))
    for y, r in ((1.4, 1.54), (2.4, 1.5), (3.6, 1.8), (4.8, 1.62), (6.0, 1.42), (7.0, 1.18)):
        b.add(ACIER, pieces.torus(r, 0.07, sides, 4).moved(fx, y, 0))
    pipe = pieces.curve([(fx, 8.1, 0.3), (fx + 1.2, 9.2, 0.5), (fx + 2.3, 8.0, 0.8), (fx + 2.4, 3.0, 1.0), (fx + 1.4, 1.6, 1.0)], 18)
    b.add(ACIER, tones(pieces.sweep(pipe, 0.28, sides=9), g, 0.08))
    b.add(ACIER, pieces.torus(1.95, 0.22, sides, 6).moved(fx, 3.1, 0))
    b.add(NOIR, upright([(-0.6, 0.0), (0.6, 0.0), (0.6, 0.75), (0.0, 1.15), (-0.6, 0.75)], 0.1).moved(fx, 0.6, 1.5))
    b.add(BRAISE, upright([(-0.45, 0.0), (0.45, 0.0), (0.45, 0.68), (0.0, 0.98), (-0.45, 0.68)], 0.02).moved(fx, 0.62, 1.61),
          pieces.box(0.3, 0.05, 2.4).moved(fx, 0.6, 2.8), node="braises")
    b.add(SOUBASSEMENT, *[pieces.box(0.2, 0.55, 2.4).moved(fx + s * 0.28, 0.0, 2.8) for s in (-1, 1)])
    b.add(PLANCHE_SOMBRE, pieces.box(2.0, 0.12, 0.9).moved(fx - 1.9, 4.5, 0))
    b.add(NOIR, *[pieces.beam((fx - 2.8 + k * 0.45, 4.6, s * 0.42), (fx - 2.8 + k * 0.45, 5.5, s * 0.42), 0.05) for k in range(5) for s in (-1, 1)],
          *[pieces.beam((fx - 2.85, 5.5, s * 0.42), (fx - 1.0, 5.5, s * 0.42), 0.06) for s in (-1, 1)])
    stack(b, -8.4, -1.0, 14.0, 0.75)
    stack(b, 2.0, -4.6, 11.0, 0.55, socket="fumee_b")
    for level, count in enumerate((5, 4, 3)):
        for k in range(count):
            bar = pieces.box(0.22, 0.14, 2.0, bevel=0.02).moved(-4.6 + (k - (count - 1) / 2) * 0.26, level * 0.15, front + 1.6)
            b.add(ACIER, tones(bar, g, 0.15))
    coal_heap(b, 3.4, front + 1.4, 1.1, 24 if b.close else 6)
    for x in (-2.95, -0.05):
        lantern(b, x, 2.6, front + 0.3)
    b.socket("porte", T.translate(-1.5, 0, front + 0.6))
    return b.done()


# ---------------------------------------------------------------------- factories
def sawtooth(b: Build, w: float, d: float, y: float, teeth: int, rise: float, wall) -> None:
    """A sawtooth roof: each tooth a slope of slates and a wall of glass facing +z."""
    step = d / teeth
    for k in range(teeth):
        z0 = -d / 2 + k * step
        b.add(wall, pieces.section([(z0, y), (z0 + step, y), (z0 + step, y + rise)], w - 0.1))
        slope = math.hypot(step, rise)
        slab = pieces.box(w + 0.3, 0.1, slope + 0.1)
        b.add(ARDOISE, tones(slab, b.gen, 0.06).at(T.translate(0, y + rise / 2 + 0.05, z0 + step / 2), T.rotate_x(-math.atan2(rise, step))))
        if b.close:
            b.add(NOIR, *[pieces.box(0.05, 0.05, slope).at(T.translate(x, y + rise / 2 + 0.12, z0 + step / 2), T.rotate_x(-math.atan2(rise, step)))
                          for x in np.arange(-w / 2, w / 2 + 0.1, 0.8)])
        b.add(FUMEE_VITRE, pieces.box(w - 0.5, rise - 0.3, 0.04).moved(0, y + 0.12, z0 + step + 0.02))
        b.lit(pieces.box(w - 0.6, rise - 0.42, 0.01).moved(0, y + 0.18, z0 + step + 0.047))
        b.add(NOIR, *[pieces.box(0.07, rise - 0.2, 0.06).moved(x, y + 0.08, z0 + step + 0.05) for x in np.linspace(-w / 2 + 0.25, w / 2 - 0.25, 8)])


def factory(b: Build, w: float, d: float, h: float, teeth: int) -> None:
    front = d / 2
    brick_walls(b, w, d, h)
    n = int(w / 1.9)
    for s, turn in ((1, 0.0), (-1, math.pi)):
        with b.at(T.rotate_y(turn), T.translate(0, 0, front)):
            arched_row(b, w, n, 0.9, 1.05, 2.3, skip=(n // 2,) if s > 0 else ())
    for s in (-1, 1):
        with b.at(T.translate(s * w / 2, 0, 0), T.rotate_y(s * math.pi / 2)):
            arched_row(b, d, int(d / 1.9), 0.9, 1.05, 2.3)
    with b.at(T.translate(0, 0, front)):
        door(b, 0.0, 1.6, 2.9, material=VOLET, double=True, step=False)
        lantern(b, 1.15, 2.4, 0.3)
    cornice(b, w, d, h, material=BRIQUE, h=0.3, out=0.18)
    sawtooth(b, w, d, h + 0.3, teeth, 1.3, BRIQUE)


@kit.model("usine_textile", lods=2, tags=A5 + ("batiment", "atelier"))
def usine_textile(v):
    """The cloth mill: a brick shed under a sawtooth roof, its chimney, the bales of cloth."""
    b = Build("usine_textile", v.gen, v.lod)
    g = b.gen
    W, D, H = 11.0, 8.0, 4.0
    factory(b, W, D, H, 4)
    stack(b, W / 2 + 1.3, -D / 2 + 1.0, 11.0, 0.55)
    for k, colour in enumerate((0xB8402E, 0x2F6A8A, 0xD9A640, 0x8A5A8A, 0xE6DCC8)):
        roll = pieces.cylinder(0.22, 1.3, 10).at(T.translate(-4.4 + 0.46 * (k % 3) + 0.23 * (k // 3), 0.22 + 0.38 * (k // 3), D / 2 + 1.1), T.rotate_x(math.pi / 2))
        b.add(M(f"ballot_{k}", colour, 0.95), tones(roll, g, 0.12).moved(0, 0, -0.6))
    placed_crates(b, [(3.6, D / 2 + 0.7, 0.8, 0.2), (4.35, D / 2 + 0.9, 0.55, -0.3)])
    b.socket("porte", T.translate(0, 0, D / 2 + 0.6))
    return b.done()


@kit.model("conserverie", lods=2, tags=A5 + ("batiment", "port"))
def conserverie(v):
    """The cannery: a brick hall on the quay side, its boiler and pipes, racks of fish and crates."""
    b = Build("conserverie", v.gen, v.lod)
    g = b.gen
    W, D, H = 8.0, 6.0, 3.6
    front = D / 2
    factory(b, W, D, H, 3)
    with b.at(T.translate(-W / 2 - 1.1, 0, 0.6)):
        b.add(SOUBASSEMENT, pieces.box(1.7, 0.4, 3.0, bevel=0.05))
        boiler = pieces.lathe([(0.0, 0.0), (0.5, 0.05), (0.7, 0.25), (0.7, 2.35), (0.5, 2.55), (0.0, 2.6)], 14)
        b.add(FONTE, tones(boiler, g, 0.08).at(T.translate(0, 1.1, -1.3), T.rotate_x(math.pi / 2)))
        for z in (-0.9, 0.0, 0.9):
            b.add(LAITON, pieces.torus(0.72, 0.04, 14, 4).at(T.translate(0, 1.1, z), T.rotate_x(math.pi / 2)))
        b.add(LAITON, pieces.sweep(pieces.curve([(0, 1.75, -0.2), (0, 2.7, -0.2), (0.6, 3.0, -0.2), (1.2, 2.9, -0.2)], 10), 0.11, sides=8))
        b.add(BRAISE, pieces.box(0.4, 0.3, 0.04).moved(0, 0.55, 1.33), node="braises")
        stack(b, -0.2, -2.4, 7.5, 0.38)
    for z in (front + 0.9, front + 1.7):
        b.add(BOISERIE, pieces.beam((1.6, 0, z), (1.6, 1.6, z), 0.09), pieces.beam((3.8, 0, z), (3.8, 1.6, z), 0.09),
              pieces.beam((1.6, 1.6, z), (3.8, 1.6, z), 0.08))
        for k in range(7):
            fish = pieces.icosphere(1.0, 1).at(T.scale(0.09, 0.24, 0.05))
            tail = pieces.hull([(0, 0.2, 0), (-0.1, 0.34, 0.0), (0.1, 0.34, 0.0), (0, 0.28, 0.02)])
            b.add(M("poisson_sale", 0xB8C0C4, 0.4, 0.5), tones(merge(fish, tail), g, 0.2).moved(1.85 + k * 0.3, 1.22, z))
    placed_crates(b, [(-3.0, front + 0.75, 0.75, 0.15), (-2.95, front + 0.7, 0.5, 0.5), (-2.2, front + 0.9, 0.6, -0.2)])
    placed_barrels(b, [(-1.55, 0.0, front + 0.6)])
    b.socket("porte", T.translate(0, 0, front + 0.6))
    return b.done()


# ---------------------------------------------------------------------- the railway
RAIL_Y = 0.22
GAUGE = 0.62


def sleeper_and_rails(b: Build, points) -> None:
    """Ballast, sleepers and two rails along a path [(x, z, heading)] sampled every half metre."""
    g = b.gen
    for x, z, a in points:
        with b.at(T.translate(x, 0, z), T.rotate_y(a)):
            b.add(MORTIER, pieces.hull([(sx * w, y, sz * 0.27) for y, w in ((0.0, 1.25), (0.09, 1.0)) for sx in (-1, 1) for sz in (-1, 1)]))
            b.add(BOISERIE, tones(pieces.box(1.75, 0.08, 0.22), g, 0.2).moved(0, 0.09, 0))
    for side in (-1, 1):
        rail = [(x + side * GAUGE * math.cos(a), RAIL_Y - 0.03, z - side * GAUGE * math.sin(a)) for x, z, a in points]
        x, z, a = points[0]
        first = (x + side * GAUGE * math.cos(a) - 0.25 * math.sin(a), RAIL_Y - 0.03, z - side * GAUGE * math.sin(a) - 0.25 * math.cos(a))
        x, z, a = points[-1]
        last = (x + side * GAUGE * math.cos(a) + 0.25 * math.sin(a), RAIL_Y - 0.03, z - side * GAUGE * math.sin(a) + 0.25 * math.cos(a))
        b.add(ACIER, pieces.sweep([first] + rail + [last], 0.05, sides=4, start=math.pi / 4))


@kit.model("rail", variants=2, ground=0.03, tags=A5 + ("decor", "rail"))
def rail(v):
    """The track: a straight length of 4 m along z (variant a), or a quarter turn of 8 m radius (b)
    from the origin's side. socket_debut and socket_fin join the pieces."""
    b = Build("rail", v.gen, v.lod)
    if v.index == 0:
        points = [(0.0, -1.75 + 0.5 * k, 0.0) for k in range(8)]
        sleeper_and_rails(b, points)
        ends = ((0.0, -2.0, 0.0), (0.0, 2.0, 0.0))
    else:
        R, n = 8.0, 25
        cx, cz = 4.0, -4.0
        points = [(cx - R * math.cos(t), cz + R * math.sin(t), t) for t in (np.arange(n) + 0.5) * (math.pi / 2) / n]
        sleeper_and_rails(b, points)
        ends = ((cx - R, cz, 0.0), (cx, cz + R, math.pi / 2))
    for name, (x, z, a) in zip(("debut", "fin"), ends):
        b.socket(name, T.translate(x, RAIL_Y, z), T.rotate_y(a))
    return b.done()


def axles(b: Build, zs, r: float, x: float = GAUGE) -> dict:
    """Pairs of wheels on the rails, one node per axle ('essieu_1'...), turning around x."""
    pivots = {}
    for k, z in enumerate(zs):
        name = f"essieu_{k + 1}"
        centre = (0.0, r, z)  # the origin of an engine or a wagon is on top of the rails
        pivots[name] = centre
        for s in (-1, 1):
            b.add(ROUGE_MACHINE, wheel(r, 0.11, 8, 16 if b.close else 12).moved(s * (x + 0.04), RAIL_Y + r, z), node=name)
            b.add(ACIER, pieces.torus(r - 0.02, 0.025, 16 if b.close else 12, 4).at(T.translate(s * (x + 0.04), RAIL_Y + r, z), T.rotate_z(math.pi / 2)), node=name)
        b.add(NOIR, pieces.beam((-x, RAIL_Y + r, z), (x, RAIL_Y + r, z), 0.09, sides=8), node=name)
    return pivots


@kit.model("locomotive", lods=2, tags=A5 + ("vehicule", "rail"))
def locomotive(v):
    """A small tank engine, its front towards +z: the green boiler with brass bands, the funnel, the
    cab, three axles (nodes 'essieu_1..3', around x). Its origin is on top of the rails, under its middle."""
    b = Build("locomotive", v.gen, v.lod, sink=RAIL_Y)
    g = b.gen
    sides = 16 if b.close else 9
    pivots = axles(b, (-1.45, -0.15, 1.35), 0.46)
    b.add(NOIR, pieces.box(1.15, 0.22, 4.6, bevel=0.04).moved(0, 0.82, 0), pieces.box(1.95, 0.08, 4.7).moved(0, 1.04, 0))
    boiler = pieces.lathe([(0.0, 0.0), (0.62, 0.0), (0.62, 2.7), (0.0, 2.7)], sides)
    b.add(VERT_MACHINE, tones(boiler, g, 0.06).at(T.translate(0, 1.82, -0.35), T.rotate_x(math.pi / 2)))
    front = pieces.lathe([(0.0, 0.0), (0.66, 0.0), (0.66, 0.42), (0.42, 0.55), (0.0, 0.58)], sides)
    b.add(NOIR, front.at(T.translate(0, 1.82, 2.3), T.rotate_x(math.pi / 2)))
    for z in (-0.25, 0.55, 1.4, 2.25):
        b.add(LAITON, pieces.torus(0.635, 0.028, sides, 4).at(T.translate(0, 1.82, z), T.rotate_x(math.pi / 2)))
    b.add(LAITON, pieces.torus(0.13, 0.025, 10, 4).at(T.translate(0, 1.82, 2.9), T.rotate_x(math.pi / 2)))
    b.add(NOIR, pieces.lathe([(0.17, 0.0), (0.15, 0.55), (0.23, 0.68), (0.24, 0.82), (0.17, 0.82), (0.0, 0.7)], 12).moved(0, 2.4, 2.35))
    b.add(LAITON, pieces.lathe([(0.22, 0.0), (0.24, 0.2), (0.15, 0.34), (0.0, 0.38)], 12).moved(0, 2.38, 1.1),
          pieces.lathe([(0.15, 0.0), (0.13, 0.22), (0.0, 0.26)], 10).moved(0, 2.38, 0.35),
          pieces.beam((0, 2.4, -0.15), (0, 2.75, -0.15), 0.07, sides=8))
    for s in (-1, 1):
        b.add(VERT_MACHINE, pieces.box(0.34, 0.62, 2.2, bevel=0.05).moved(s * 0.76, 1.1, 0.15))
        b.add(OR, pieces.box(0.012, 0.035, 2.0).moved(s * 0.935, 1.6, 0.15), pieces.box(0.012, 0.035, 2.0).moved(s * 0.935, 1.2, 0.15))
        b.add(NOIR, pieces.cylinder(0.2, 0.55, 10).at(T.translate(s * 0.82, 0.7, 1.95), T.rotate_x(math.pi / 2)))
        b.add(ACIER, pieces.beam((s * 0.86, 0.68, 2.0), (s * 0.86, 0.68, -1.45), 0.055, 0.09))
        b.add(NOIR, pieces.cylinder(0.13, 0.24, 10).at(T.translate(s * 0.55, 0.98, 2.35), T.rotate_x(math.pi / 2)))
    # the cab
    cz = -1.55
    b.add(VERT_MACHINE, pieces.box(1.95, 0.95, 0.07).moved(0, 1.1, cz - 0.75), pieces.box(1.95, 2.0, 0.07).moved(0, 1.1, cz + 0.6))
    for s in (-1, 1):
        b.add(VERT_MACHINE, pieces.box(0.07, 0.95, 1.35).moved(s * 0.94, 1.1, cz - 0.08))
        b.add(NOIR, *[pieces.box(0.07, 1.05, 0.07).moved(s * 0.94, 2.05, z) for z in (cz - 0.73, cz + 0.58)])
        b.add(FUMEE_VITRE, pieces.cylinder(0.2, 0.05, 12).at(T.translate(s * 0.5, 2.65, cz + 0.63), T.rotate_x(math.pi / 2)))
        b.add(LAITON, pieces.torus(0.21, 0.025, 12, 4).at(T.translate(s * 0.5, 2.65, cz + 0.67), T.rotate_x(math.pi / 2)))
    roof = pieces.hull([(x, y, cz - 0.08 + z) for z in (-0.85, 0.82) for x, y in ((-1.08, 3.08), (-0.6, 3.3), (0.0, 3.37), (0.6, 3.3), (1.08, 3.08), (0.0, 3.1))])
    b.add(NOIR, roof)
    b.add(HOUILLE, *[tones(pieces.rock((0.34, 0.22, 0.3), g, points=8), g, 0.5).moved(g.uniform(-0.6, 0.6), 1.55, cz - 1.05 + g.uniform(-0.15, 0.15))
                     for _ in range(12)])
    b.add(VERT_MACHINE, pieces.box(1.7, 0.55, 0.55).moved(0, 1.1, cz - 1.07))
    b.add(ROUGE_MACHINE, pieces.box(2.0, 0.26, 0.14).moved(0, 0.84, 2.4), pieces.box(2.0, 0.26, 0.14).moved(0, 0.84, -2.95))
    b.add(NOIR, *[pieces.cylinder(0.11, 0.22, 8).at(T.translate(s * 0.7, 0.97, z), T.rotate_x(d * math.pi / 2)) for s in (-1, 1) for z, d in ((2.46, 1), (-3.0, -1))])
    b.add(LAMPE, pieces.box(0.2, 0.22, 0.12).moved(0, 2.55, 2.93), node="lumiere")
    b.add(NOIR, pieces.box(0.28, 0.3, 0.16).moved(0, 2.51, 2.82))
    b.socket("fumee", T.translate(0, 3.3, 2.35))
    b.socket("conducteur", T.translate(0, 1.1, cz))
    b.socket("attelage", T.translate(0, 0.97, -3.2))
    return b.done(pivots)


@kit.model("wagon", variants=3, lods=2, tags=A5 + ("vehicule", "rail"))
def wagon(v):
    """What the engine pulls: a coal truck, a flat truck of goods, or a passenger car with its
    windows. Two axles (nodes 'essieu_1', 'essieu_2')."""
    b = Build("wagon", v.gen, v.lod, sink=RAIL_Y)
    g = b.gen
    pivots = axles(b, (-1.1, 1.1), 0.38)
    b.add(NOIR, pieces.box(1.2, 0.18, 3.4, bevel=0.03).moved(0, 0.74, 0))
    b.add(PLANCHE_SOMBRE, pieces.box(1.9, 0.12, 3.6).moved(0, 0.92, 0))
    b.add(NOIR, *[pieces.cylinder(0.11, 0.2, 8).at(T.translate(s * 0.65, 0.95, d * 1.8), T.rotate_x(d * math.pi / 2)) for s in (-1, 1) for d in (-1, 1)])
    if v.index == 0:
        for s in (-1, 1):
            b.add(PLANCHE, *[tones(pieces.box(0.08, 0.2, 3.5), g, 0.2).moved(s * 0.93, 1.04 + k * 0.21, 0) for k in range(4)])
            b.add(PLANCHE, *[tones(pieces.box(1.85, 0.2, 0.08), g, 0.2).moved(0, 1.04 + k * 0.21, s * 1.72) for k in range(4)])
            b.add(NOIR, *[pieces.box(0.1, 0.86, 0.09).moved(s * 0.95, 1.02, z) for z in (-1.3, 0.0, 1.3)])
        b.add(HOUILLE, pieces.hull([(sx * w, y, sz * d) for y, w, d in ((1.45, 0.85, 1.65), (2.1, 0.35, 0.9)) for sx in (-1, 1) for sz in (-1, 1)]))
        b.add(HOUILLE, *[tones(pieces.rock((0.34, 0.22, 0.3), g, points=8), g, 0.5).moved(g.uniform(-0.55, 0.55), g.uniform(1.85, 2.1), g.uniform(-1.3, 1.3))
                         for _ in range(26 if b.close else 8)])
    elif v.index == 1:
        with b.at(T.translate(0, 1.04, 0)):
            placed_crates(b, [(-0.4, -1.15, 0.85, 0.05), (0.45, -1.0, 0.65, -0.2), (-0.35, -0.25, 0.7, 0.2)])
            placed_barrels(b, [(0.45, 0.0, 0.0), (-0.35, 0.0, 0.7), (0.4, 0.0, 0.9)])
            sack(b, -0.45, 0.0, 1.4, 1.1)
            sack(b, 0.35, 0.0, 1.45, 1.0)
    else:
        b.add(ROUGE_MACHINE, pieces.box(1.9, 0.9, 3.3, bevel=0.03).moved(0, 1.04, 0))
        b.add(M("creme", 0xE8D9B4, 0.7), pieces.box(1.86, 1.0, 3.26).moved(0, 1.94, 0))
        for s in (-1, 1):
            with b.at(T.translate(s * 0.93, 0, 0), T.rotate_y(s * math.pi / 2)):
                for x in (-1.15, -0.38, 0.38, 1.15):
                    window(b, x, 2.05, 0.52, 0.72, stone=False, frame=BOISERIE)
                b.add(OR, pieces.box(3.25, 0.05, 0.02).moved(0, 1.86, 0.02))
        roof = pieces.hull([(x, y, z) for z in (-1.82, 1.82) for x, y in ((-1.05, 2.94), (-0.6, 3.2), (0.0, 3.27), (0.6, 3.2), (1.05, 2.94), (0.0, 2.96))])
        b.add(NOIR, roof)
    b.socket("attelage", T.translate(0, 0.95, -2.0))
    b.socket("tete", T.translate(0, 0.95, 2.0))
    return b.done(pivots)


@kit.model("gare", lods=2, tags=A5 + ("batiment", "rail"))
def gare(v):
    """The station: the brick hall with its clock, and the platform under its canopy, towards +z
    where the track runs."""
    b = Build("gare", v.gen, v.lod)
    g = b.gen
    W, D, H = 10.0, 4.4, 4.0
    front = D / 2
    with b.at(T.translate(0, 0, -1.4)):
        brick_walls(b, W, D, H)
        quoins(b, W, D, 0.35, H - 0.35)
        with b.at(T.translate(0, 0, front)):
            arched_row(b, W - 0.4, 5, 1.2, 1.0, 2.0, skip=(2,))
            door(b, 0.0, 1.6, 3.0, double=True, step=False)
        with b.at(T.translate(0, 0, -front), T.rotate_y(math.pi)):
            arched_row(b, W - 0.4, 5, 1.2, 1.0, 2.0, skip=(2,))
            door(b, 0.0, 1.6, 3.0, double=True, step=False)
        for s in (-1, 1):
            with b.at(T.translate(s * W / 2, 0, 0), T.rotate_y(s * math.pi / 2)):
                arched_row(b, D - 0.4, 2, 1.2, 0.8, 1.9)
        cornice(b, W, D, H, h=0.25, out=0.16)
        hip_roof(b, ARDOISE, W, D, 1.7, H + 0.25, overhang=0.4)
        with b.at(T.translate(0, H + 0.1, front - 0.25)):
            b.add(BRIQUE, pieces.box(2.2, 1.9, 0.6))
            voussoirs(b, 0.0, 1.9, 0.86, 0.24, 0.66, z=-0.31, n=9)
            b.add(BRIQUE, upright([(-0.9, 0.0), (0.9, 0.0)] + [(0.9 * math.cos(a), 0.9 * math.sin(a)) for a in np.linspace(0.3, math.pi - 0.3, 7)], 0.56, -0.28).moved(0, 1.9, 0))
            with b.at(T.translate(0, 1.5, 0.34)):
                b.add(NOIR, disc(0.66, 0.08, 24))
                b.add(M("marbre", 0xD9D3C6, 0.55), disc(0.56, 0.11, 24))
                b.add(NOIR, *[pieces.box(0.04, 0.1, 0.02).at(T.rotate_z(k * TAU / 12), T.translate(0, 0.41, 0.065)) for k in range(12)],
                      pieces.box(0.05, 0.36, 0.02).moved(0, -0.02, 0.07), pieces.box(0.26, 0.05, 0.02).moved(0.11, -0.03, 0.075))
        chimney(b, -W * 0.32, -0.7, H + 0.9, 1.6)
        chimney(b, W * 0.32, -0.7, H + 0.9, 1.6, smoke=False)
    pz = front - 1.4 + 1.5
    b.add(TAILLE, pieces.box(W + 4.0, 0.42, 3.0, bevel=0.05).moved(0, 0, pz))
    b.add(SOUBASSEMENT, *[tones(pieces.box(0.95, 0.04, 0.3), g, 0.15).moved(x, 0.41, pz + 1.34) for x in np.arange(-W / 2 - 1.5, W / 2 + 1.6, 1.0)])
    for x in np.linspace(-W / 2 - 0.6, W / 2 + 0.6, 6):
        b.add(VERT_MACHINE, pieces.lathe([(0.14, 0.42), (0.08, 0.6), (0.065, 3.0), (0.12, 3.15)], 8).moved(x, 0, pz + 0.8))
        b.add(VERT_MACHINE, pieces.sweep(pieces.curve([(x, 2.55, pz + 0.8), (x, 3.0, pz + 0.55), (x, 3.18, pz + 0.15)], 7), 0.035, sides=5),
              pieces.sweep(pieces.curve([(x, 2.55, pz + 0.8), (x, 3.0, pz + 1.05), (x, 3.12, pz + 1.4)], 7), 0.035, sides=5))
    canopy = pieces.hull([(sx * (W / 2 + 1.2), y, z) for sx in (-1, 1) for y, z in ((3.5, pz - 1.4), (3.62, pz - 1.4), (3.12, pz + 1.55), (3.24, pz + 1.55))])
    b.add(ARDOISE, canopy)
    b.add(ENDUIT, *[upright([(x - 0.16, 3.14), (x - 0.16, 2.92), (x, 2.8), (x + 0.16, 2.92), (x + 0.16, 3.14)], 0.03, pz + 1.55)
                    for x in np.arange(-W / 2 - 1.0, W / 2 + 1.1, 0.33)])
    for x in (-3.2, 3.2):
        with b.at(T.translate(x, 0.42, pz - 0.75)):
            b.add(PLANCHE, pieces.box(1.7, 0.07, 0.42).moved(0, 0.42, 0), pieces.box(1.7, 0.45, 0.06).moved(0, 0.6, -0.22))
            b.add(NOIR, *[pieces.box(0.07, 0.45, 0.4).moved(s * 0.75, 0.0, 0) for s in (-1, 1)])
    for x in (-1.3, 1.3):
        lantern(b, x, 2.5, front - 1.4 + 0.3)
    with b.at(T.translate(W / 2 + 0.6, 0.42, pz - 0.4)):
        placed_crates(b, [(0.0, 0.0, 0.65, 0.2)])
        sack(b, 0.65, 0.0, 0.3, 1.0)
    b.socket("quai", T.translate(0, 0.42, pz + 0.9))
    b.socket("porte", T.translate(0, 0.35, -1.4 - front - 0.5))
    return b.done()


# ---------------------------------------------------------------------- the town of the workers
@kit.model("cite_ouvriere", variants=2, lods=2, tags=A5 + ("batiment", "maison"))
def cite_ouvriere(v):
    """A row of four workers' houses in brick: a door and two windows each, chimneys on the party
    walls, small front steps and washing."""
    b = Build("cite_ouvriere", v.gen, v.lod)
    g = b.gen
    unit, n, D, H = 3.0, 4, 4.6, 4.8
    W = unit * n
    front = D / 2
    brick_walls(b, W, D, H, BRIQUE if v.index == 0 else SUIE)
    doors = (VOLET, M("porte_bordeaux", 0x8A3A34, 0.75, tint=True), M("porte_ocre", 0xC08A34, 0.75, tint=True), M("porte_bleue", 0x2F5A7A, 0.75, tint=True))
    for k in range(n):
        x = -W / 2 + (k + 0.5) * unit
        with b.at(T.translate(0, 0, front)):
            door(b, x - 0.65, 0.95, 2.35, material=doors[(k + v.index) % 4], y=0.16)
            window(b, x + 0.65, 1.0, 0.9, 1.25)
            window(b, x - 0.65, 3.05, 0.8, 1.15)
            window(b, x + 0.65, 3.05, 0.8, 1.15, flowers=(k + v.index) % 2 == 0)
        with b.at(T.translate(0, 0, -front), T.rotate_y(math.pi)):
            window(b, x, 1.0, 0.85, 1.2)
            window(b, x, 3.05, 0.85, 1.15)
    for s in (-1, 1):
        with b.at(T.translate(s * W / 2, 0, 0), T.rotate_y(s * math.pi / 2)):
            window(b, 0.0, 1.0, 0.8, 1.2)
            window(b, 0.0, 3.05, 0.8, 1.1)
    cornice(b, W, D, H, material=BRIQUE, h=0.18, out=0.1)
    gable_roof(b, ARDOISE, W, D, 1.7, H + 0.18, BRIQUE, overhang=0.35)
    for k in range(n + 1):
        x = -W / 2 + k * unit
        chimney(b, min(W / 2 - 0.3, max(-W / 2 + 0.3, x)), -0.5, H + 0.9, 1.6, w=0.5, smoke=k == 2)
    line = pieces.rope((-W / 2 - 0.2, 2.3, front + 1.6), (-W / 2 + 4.2, 2.3, front + 1.6), radius=0.012, sag=0.18)
    b.add(CORDE, line)
    b.add(BOISERIE, *[pieces.beam((x, 0, front + 1.6), (x, 2.4, front + 1.6), 0.09) for x in (-W / 2 - 0.2, -W / 2 + 4.2)])
    for k, colour in enumerate((0xEDE6D6, 0xB8402E, 0x6A8AA8, 0xEDE6D6, 0xD9A640)):
        x = -W / 2 + 0.45 + k * 0.75
        cloth = pieces.sail(0.5, 0.6 + 0.1 * (k % 2), belly=0.08, cols=3, rows=3, gen=g)
        b.add(M(f"linge_{k}", colour, 0.95, double_sided=True), cloth.moved(x, 1.5 - 0.1 * (k % 2), front + 1.6))
    placed_barrels(b, [(W / 2 - 0.4, 0.0, front + 0.55)])
    b.socket("porte", T.translate(-W / 2 + 0.85, 0, front + 0.6))
    return b.done()


# ---------------------------------------------------------------------- gas and wire
@kit.model("usine_gaz", lods=2, tags=A5 + ("batiment", "atelier"))
def usine_gaz(v):
    """The gas works: the gasometer, its bell rising in an iron cage (node 'cloche'), the retort house
    and its pipes."""
    b = Build("usine_gaz", v.gen, v.lod)
    g = b.gen
    sides = 24 if b.close else 12
    with b.at(T.translate(-2.6, 0, 0)):
        b.add(BRIQUE, tones(pieces.cylinder(3.0, 1.0, sides), g, 0.1))
        b.add(TAILLE, pieces.torus(3.02, 0.1, sides, 4).moved(0, 1.0, 0))
        bell = pieces.lathe([(2.75, 0.8), (2.75, 4.6), (2.2, 5.1), (0.0, 5.45)], sides)
        bell = bell.painted(lambda c, n: (1, 1, 1) if int((math.atan2(c[2], c[0]) + 4) * sides / TAU) % 2 else (0.9, 0.9, 0.9))
        b.add(VERT_MACHINE, tones(bell, g, 0.06), node="cloche")
        b.add(ACIER, *[pieces.torus(2.77, 0.06, sides, 4).moved(0, y, 0) for y in (1.8, 3.2, 4.6)], node="cloche")
        for k in range(8):
            a, a2 = k * TAU / 8, (k + 1) * TAU / 8
            p, q = (3.25 * math.cos(a), 3.25 * math.sin(a)), (3.25 * math.cos(a2), 3.25 * math.sin(a2))
            b.add(FONTE, pieces.beam((p[0], 0, p[1]), (p[0], 6.4, p[1]), 0.18, sides=6),
                  pieces.beam((p[0], 3.6, p[1]), (q[0], 3.6, q[1]), 0.08), pieces.beam((p[0], 6.3, p[1]), (q[0], 6.3, q[1]), 0.1),
                  pieces.beam((p[0], 3.6, p[1]), (q[0], 6.3, q[1]), 0.05))
    with b.at(T.translate(3.4, 0, -0.4)):
        brick_walls(b, 3.6, 4.0, 3.2)
        with b.at(T.translate(0, 0, 2.0)):
            door(b, 0.0, 1.2, 2.4, material=VOLET, step=False)
            for x in (-1.25, 1.25):
                window(b, x, 1.1, 0.5, 1.2, arched=True, frame=NOIR)
        gable_roof(b, ARDOISE, 3.6, 4.0, 1.3, 3.2, BRIQUE, overhang=0.3)
        stack(b, 1.0, -3.0, 8.0, 0.4)
    pipe = pieces.curve([(1.6, 2.4, 0.4), (0.9, 2.6, 0.6), (0.5, 0.8, 0.8), (0.3, 0.45, 1.6)], 12)
    b.add(FONTE, pieces.sweep(pipe, 0.2, sides=9), pieces.torus(0.24, 0.05, 9, 4).at(T.translate(1.55, 2.4, 0.42), T.rotate_z(math.pi / 2)))
    coal_heap(b, 3.6, 2.9, 0.9, 16 if b.close else 5)
    b.socket("porte", T.translate(3.4, 0, 2.1))
    return b.done()


@kit.model("reverbere", tags=A5 + ("decor", "lumiere", "rue"))
def reverbere(v):
    """The gas lamp of the streets: a fluted iron post and its glass lantern (node 'lumiere')."""
    b = Build("reverbere", v.gen, v.lod)
    b.add(FONTE, pieces.lathe([(0.24, 0.0), (0.2, 0.1), (0.11, 0.22), (0.085, 0.8), (0.11, 0.9), (0.06, 1.0), (0.045, 3.0), (0.09, 3.08)], 12))
    b.add(FONTE, pieces.beam((-0.34, 2.82, 0), (0.34, 2.82, 0), 0.035, sides=6), *[pieces.icosphere(0.035, 0).moved(s * 0.36, 2.82, 0) for s in (-1, 1)])
    glass = pieces.hull([(sx * w, y, sz * w) for y, w in ((3.1, 0.1), (3.52, 0.19)) for sx in (-1, 1) for sz in (-1, 1)])
    b.add(LAMPE, glass, node="lumiere")
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.add(FONTE, pieces.beam((sx * 0.105, 3.08, sz * 0.105), (sx * 0.198, 3.53, sz * 0.198), 0.028))
    b.add(FONTE, pieces.cone(0.33, 0.22, 4, start=math.pi / 4).moved(0, 3.52, 0), pieces.box(0.22, 0.03, 0.22).moved(0, 3.08, 0),
          pieces.icosphere(0.05, 0).moved(0, 3.78, 0))
    b.socket("lumiere", T.translate(0, 3.3, 0))
    return b.done()


@kit.model("telegraphe", tags=A5 + ("decor", "rail"))
def telegraphe(v):
    """A pole of the telegraph with its arms and insulators; the game draws the wires between the
    socket_fil_1..4 of two poles."""
    b = Build("telegraphe", v.gen, v.lod)
    g = b.gen
    b.add(BOISERIE, tones(pieces.cylinder(0.12, 5.6, 9, top=0.08), g, 0.1))
    k = 0
    for y, w in ((5.35, 1.3), (4.9, 1.0)):
        b.add(PLANCHE_SOMBRE, pieces.box(w, 0.09, 0.09).moved(0, y, 0.09))
        for s in (-1, 1):
            x = s * (w / 2 - 0.1)
            b.add(M("porcelaine", 0xE4E8E4, 0.25), pieces.lathe([(0.045, 0.0), (0.06, 0.05), (0.03, 0.09), (0.045, 0.13), (0.0, 0.15)], 8).moved(x, y + 0.09, 0.09))
            k += 1
            b.socket(f"fil_{k}", T.translate(x, y + 0.19, 0.09))
    return b.done()


# ---------------------------------------------------------------------- the sea and the sky
@kit.model("chalutier", lods=2, tags=A5 + ("bateau",))
def chalutier(v):
    """The steam trawler: black hull, wheelhouse and funnel aft, the winch, the gallows and their
    otter boards, the nets over the side and the catch in crates. socket_flottaison is the waterline,
    socket_fumee the funnel."""
    b = Build("chalutier", v.gen, v.lod)
    g = b.gen
    L, B, D = 13.0, 4.2, 2.1
    shape = dict(bow=2.0, stern=0.5, sheer=0.32, bottom=2.0)
    half_beam, gunwale = pieces.hull_shape(L, B, D, **shape)
    deck = D - 0.55
    water = 1.0

    def inside(x):
        return max(0.05, half_beam(x) - 0.16)

    with b.at(T.rotate_y(-math.pi / 2)):
        hull = pieces.boat_hull(L, B, D, stations=20 if b.close else 11, across=9 if b.close else 5, thickness=0.12, **shape)

        def paint(c, n):
            if c[1] < water - 0.08:
                return lin(0x7A2A22)
            if c[1] < water + 0.12:
                return lin(0xE8E2D2)
            return (0.9, 0.9, 0.92)

        b.add(M("coque_noire", 0x2C3038, 0.55, 0.3), tones(hull.painted(paint), g, 0.06))
        xs = np.linspace(-L / 2 + 0.2, L / 2 - 1.0, 16)
        outline = [(x, inside(x)) for x in xs] + [(x, -inside(x)) for x in xs[::-1]]
        b.add(PLANCHE_CLAIRE, tones(pieces.extrude(outline, 0.1).moved(0, deck, 0), g, 0.05))
        for s in (-1, 1):
            rail = [(x, gunwale(x) + 0.05, s * max(0.05, half_beam(x) - 0.05)) for x in np.linspace(-L / 2 + 0.1, L / 2 - 0.3, 18)]
            b.add(PLANCHE, pieces.sweep(rail, 0.07, sides=4))
        top = deck + 0.1
        # wheelhouse and funnel, aft
        with b.at(T.translate(-L / 2 + 3.2, top, 0)):
            b.add(PLANCHE, tones(pieces.box(2.3, 1.9, 2.1, bevel=0.06), g, 0.06))
            b.add(M("toit_timonerie", 0xD8D2C2, 0.8), pieces.box(2.6, 0.14, 2.4, bevel=0.05).moved(0, 1.9, 0))
            for turn, out, span, n in ((0.0, 1.05, 2.3, 3), (math.pi, 1.05, 2.3, 3), (math.pi / 2, 1.15, 2.1, 3), (-math.pi / 2, 1.15, 2.1, 0)):
                with b.at(T.rotate_y(turn), T.translate(0, 0, out)):
                    for k in range(n):
                        window(b, -span / 2 + (k + 0.5) * span / n, 1.05, span / n * 0.72, 0.6, stone=False)
                    if n == 0:
                        door(b, 0.0, 0.8, 1.55, arched=False, step=False)
        with b.at(T.translate(-L / 2 + 5.2, top, 0)):
            b.add(FONTE, pieces.cylinder(0.55, 0.35, 14))
            funnel = pieces.cylinder(0.42, 2.9, 14, top=0.38).painted(lambda c, n: lin(0xC8382A) if 1.75 < c[1] < 2.3 else lin(0x22242A))
            b.add(TOILE, funnel.moved(0, 0.3, 0))
            b.add(FONTE, pieces.torus(0.4, 0.05, 14, 4).moved(0, 3.2, 0))
            b.socket("fumee", T.translate(0, 3.4, 0))
            for s in (-1, 1):
                b.add(LAITON, pieces.sweep(pieces.curve([(-0.2, 0.2, s * 0.7), (-0.2, 1.0, s * 0.7), (-0.45, 1.15, s * 0.7)], 7), 0.09, sides=8))
        # mast and boom, forward
        mast = L / 2 - 3.6
        b.add(PLANCHE_SOMBRE, pieces.beam((mast, deck, 0), (mast, deck + 6.4, 0), 0.22, sides=8, top_scale=0.6),
              pieces.beam((mast, deck + 1.5, 0), (mast - 3.0, deck + 3.4, 0), 0.13, sides=6))
        b.add(CORDE, pieces.rope((mast, deck + 6.3, 0), (L / 2 - 0.3, gunwale(L / 2) + 0.1, 0), radius=0.025),
              pieces.rope((mast, deck + 6.3, 0), (-L / 2 + 4.6, deck + 2.2, 0), sag=0.25, radius=0.02),
              pieces.rope((mast, deck + 5.6, 0), (mast - 3.0, deck + 3.4, 0), radius=0.02),
              *[pieces.beam((mast, deck + 4.8, 0), (mast - 0.6, gunwale(mast - 0.6), s * (half_beam(mast - 0.6) - 0.05)), 0.03) for s in (-1, 1)])
        cloth = pieces.sail(0.9, 0.45, belly=0.12, cols=5, rows=2, gen=g, top=0.9)
        b.add(M("drapeau", 0xB8402E, 0.85, double_sided=True, tint=True), cloth.moved(mast + 0.5, deck + 5.95, 0), node="drapeau")
        lantern(b, mast, deck + 4.2, 0.36)
        # winch
        with b.at(T.translate(mast - 1.1, top, 0)):
            b.add(FONTE, *[pieces.box(0.5, 0.55, 0.12, bevel=0.02).moved(0, 0, s * 0.62) for s in (-1, 1)])
            b.add(FER, pieces.cylinder(0.24, 1.2, 12).at(T.translate(0, 0.38, -0.6), T.rotate_x(math.pi / 2)))
            b.add(CORDE, pieces.cylinder(0.28, 0.7, 12).at(T.translate(0, 0.38, -0.35), T.rotate_x(math.pi / 2)))
        # gallows, boards and nets on the starboard side
        for x in (mast + 0.6, -L / 2 + 5.9):
            z = half_beam(x) - 0.1
            arc = pieces.curve([(x - 0.45, deck, z), (x - 0.42, deck + 1.5, z), (x, deck + 2.15, z + 0.12),
                                (x + 0.42, deck + 1.5, z), (x + 0.45, deck, z)], 14)
            b.add(FER, pieces.sweep(arc, 0.085, sides=6))
            b.add(LAITON, pieces.torus(0.14, 0.035, 10, 4).at(T.translate(x, deck + 1.9, z + 0.12), T.rotate_x(math.pi / 2)))
            b.add(PLANCHE_SOMBRE, tones(pieces.box(0.95, 1.0, 0.09, bevel=0.02), g, 0.1).moved(x, deck + 0.35, z + 0.34))
            b.add(FER, *[pieces.box(1.0, 0.07, 0.11).moved(x, deck + y, z + 0.34) for y in (0.45, 1.15)])
        net = M("filet", 0x3E6E5A, 0.95, double_sided=True)
        for x in np.linspace(-0.9, 1.5, 6 if b.close else 3):
            z = half_beam(x)
            bundle = pieces.icosphere(0.3, 1).at(T.translate(x, gunwale(x) + 0.02, z - 0.15), T.scale(1.3, 0.55, 0.9))
            b.add(net, tones(bundle.jittered(0.05, g), g, 0.25))
            b.add(net, tones(pieces.hull([(x - 0.3, gunwale(x), z), (x + 0.3, gunwale(x), z), (x, water + 0.3, z + 0.14), (x, gunwale(x), z + 0.08)]), g, 0.3))
            b.add(M("flotteur", 0xD8902A, 0.5), pieces.icosphere(0.09, 0).moved(x + g.uniform(-0.2, 0.2), gunwale(x) + 0.17, z - 0.1))
        silver = M("poisson_sale", 0xB8C0C4, 0.4, 0.5)
        for x, z in ((0.0, -0.9), (0.75, -0.75), (0.4, -0.15)):
            b.add(PLANCHE, tones(pieces.box(0.62, 0.3, 0.5, bevel=0.02), g, 0.18).moved(x, top, z))
            for _ in range(9 if b.close else 3):
                fish = pieces.icosphere(1.0, 0).at(T.scale(0.19, 0.04, 0.06))
                b.add(silver, tones(fish, g, 0.25).at(T.translate(x + g.uniform(-0.12, 0.12), top + 0.31 + g.uniform(0, 0.07), z + g.uniform(-0.17, 0.17)),
                                                     T.rotate_y(g.uniform(-1.2, 1.2))))
        for s in (1, -1):
            ring = pieces.torus(0.3, 0.075, 14, 6).painted(lambda c, n: lin(0xC8382A) if (c[0] > 0) != (c[2] > 0) else lin(0xEFE6D2))
            b.add(TOILE, ring.at(T.translate(-L / 2 + 3.2, top + 0.7, s * 1.14), T.rotate_x(math.pi / 2)))
        bow = L / 2 - 0.9
        hb = half_beam(bow)
        b.add(FER, pieces.beam((bow, gunwale(bow), hb + 0.06), (bow, water + 0.35, hb + 0.1), 0.09),
              pieces.sweep(pieces.curve([(bow - 0.35, water + 0.6, hb + 0.1), (bow, water + 0.35, hb + 0.1), (bow + 0.35, water + 0.6, hb + 0.02)], 7),
                           0.055, sides=5))
        b.add(PLANCHE_SOMBRE, pieces.box(0.22, 1.5, 0.8, bevel=0.03).moved(-L / 2 - 0.2, 0.2, 0))
        b.socket("barre", T.translate(-L / 2 + 3.2, top, 0))
    b.socket("flottaison", T.translate(0, water, 0))
    return b.done()


@kit.model("dirigeable", lods=2, tags=A5 + ("vehicule", "decor"))
def dirigeable(v):
    """The airship over the island: its long envelope and fins, the gondola with its lit windows, two
    screws in the nodes 'helice_g' and 'helice_d' (turning around z). The origin is the underside of
    the gondola: place it in the sky. socket_nacelle is where one stands."""
    b = Build("dirigeable", v.gen, v.lod)
    g = b.gen
    length, radius, axis = 22.0, 3.3, 6.4
    sides = 20 if b.close else 12
    stations = 18 if b.close else 9
    profile = []
    for k in range(stations + 1):
        t = -1 + 2 * k / stations          # tail -1, nose +1
        r = radius * max(0.0, 1 - abs(t) ** (1.7 if t < 0 else 2.6)) ** 0.62
        profile.append((max(r, 0.12) if k in (0, stations) else r, t * length / 2))

    def gores(c, n):
        if 3.2 < c[1] < 4.4 or -5.2 < c[1] < -4.4:
            return lin(0x2A4E7A)
        return lin(0xE9E4D6) if int((math.atan2(c[2], c[0]) + 4) * sides / TAU) % 2 else lin(0xD6D2C6)

    envelope = pieces.lathe(profile, sides).painted(gores)
    b.add(TOILE, envelope.at(T.translate(0, axis, 0), T.rotate_x(math.pi / 2)))
    b.add(OR, pieces.icosphere(0.28, 1).moved(0, axis, length / 2))
    fin = [(-length / 2 + 0.4, 0.2), (-length / 2 + 4.6, 1.5), (-length / 2 + 3.4, 4.2), (-length / 2 + 0.6, 4.2)]
    for turn in (0.0, math.pi / 2, math.pi, -math.pi / 2):
        with b.at(T.translate(0, axis, 0), T.rotate_z(turn)):
            b.add(M("toile_bleue", 0x2A4E7A, 0.9), pieces.hull([(x, y, z) for z, y in fin for x in (-0.08, 0.08)]))
            b.add(M("toile_rouge", 0xB8402E, 0.9), pieces.box(0.2, 2.0, 0.7).moved(0, 2.1, -length / 2 + 0.55))
    # the gondola
    keel = [(sx * w, y, sz * half) for y, w, half in ((0.0, 0.55, 2.0), (0.55, 0.9, 2.6), (0.75, 0.92, 2.65)) for sx in (-1, 1) for sz in (-1, 1)]
    b.add(PLANCHE, tones(pieces.hull(keel), g, 0.08))
    b.add(LAITON, pieces.box(1.94, 0.09, 5.4).moved(0, 0.72, 0))
    b.add(PLANCHE_CLAIRE, pieces.box(1.7, 0.95, 4.6, bevel=0.06).moved(0, 0.8, 0))
    b.add(M("toit_timonerie", 0xD8D2C2, 0.8), pieces.box(1.9, 0.14, 4.9, bevel=0.05).moved(0, 1.74, 0))
    for turn, out, span, n in ((math.pi / 2, 0.85, 4.6, 6), (-math.pi / 2, 0.85, 4.6, 6), (0.0, 2.3, 1.7, 2), (math.pi, 2.3, 1.7, 2)):
        with b.at(T.rotate_y(turn), T.translate(0, 0, out)):
            for k in range(n):
                window(b, -span / 2 + (k + 0.5) * span / n, 1.0, span / n * 0.7, 0.58, stone=False, frame=LAITON)
    for z in (-2.2, -0.7, 0.8, 2.3):
        for s in (-1, 1):
            a = math.asin(min(0.9, 1.5 / radius))
            b.add(CORDE, pieces.beam((s * 0.8, 1.8, z), (s * radius * 0.93 * math.sin(a), axis - radius * 0.93 * math.cos(a), z * 1.6), 0.045))
    pivots = {}
    for name, s in (("helice_g", -1), ("helice_d", 1)):
        x = s * 1.7
        b.add(FONTE, pieces.beam((s * 0.85, 1.0, -1.4), (x, 1.0, -1.4), 0.1))
        b.add(LAITON, pieces.lathe([(0.0, 0.0), (0.24, 0.15), (0.26, 0.7), (0.14, 1.0), (0.0, 1.05)], 10)
              .at(T.translate(x, 1.0, -1.85), T.rotate_x(math.pi / 2)))
        for k in range(3):
            blade = pieces.box(0.2, 0.9, 0.04, bevel=0.012).at(T.translate(x, 1.0, -1.93), T.rotate_z(k * TAU / 3 + 0.3))
            b.add(PLANCHE_SOMBRE, blade, node=name)
        pivots[name] = (x, 1.0, -1.93)
    lantern(b, 0.0, 0.35, 2.75)
    b.socket("nacelle", T.translate(0, 0.8, 1.6))
    return b.done(pivots)


# ---------------------------------------------------------------------- the world exhibition
VERRE = M("verre_palais", 0x8FBCC8, 0.08, 0.35)
CHARPENTE = M("fer_peint", 0xE6E1D2, 0.55, 0.25)


def glazed_wall(b: Build, x0: float, x1: float, y0: float, y1: float, bay: float = 1.6) -> None:
    """A wall of glass between iron posts, in the plane z = 0, lit by night."""
    n = max(1, int(round((x1 - x0) / bay)))
    w = (x1 - x0) / n
    h = y1 - y0
    for k in range(n):
        x = x0 + (k + 0.5) * w
        spring = y1 - w * 0.42
        outline = [(x - w / 2, y0), (x + w / 2, y0), (x + w / 2, spring)]
        outline += [(x + w / 2 * math.cos(a), spring + w * 0.36 * math.sin(a)) for a in np.linspace(0.3, math.pi - 0.3, 5)]
        outline.append((x - w / 2, spring))
        b.add(VERRE, upright(outline, 0.04))
        b.lit(upright([(x + (px - x) * 0.86, y0 + 0.1 + (py - y0) * 0.9) for px, py in outline], 0.012, 0.042))
        if b.close:
            arc = [(x + (w / 2 - 0.06) * math.cos(a), spring + w * 0.36 * math.sin(a), 0.08) for a in np.linspace(0, math.pi, 8)]
            b.add(CHARPENTE, pieces.sweep(arc, 0.05, sides=4))
            b.add(CHARPENTE, pieces.box(0.05, h - 0.1, 0.05).moved(x, y0, 0.08), pieces.box(w, 0.05, 0.05).moved(x, y0 + h * 0.5, 0.08))
    for k in range(n + 1):
        b.add(CHARPENTE, pieces.box(0.16, h + 0.2, 0.2, bevel=0.03).moved(x0 + k * w, y0, 0.06))
    b.add(CHARPENTE, pieces.box(x1 - x0 + 0.3, 0.2, 0.3, bevel=0.03).moved((x0 + x1) / 2, y1, 0.08))


def vault(b: Build, length: float, radius: float, y: float, ribs: int) -> None:
    """A glass barrel vault along x, its axis at height y, with its iron ribs and purlins."""
    steps = 14 if b.close else 8
    angles = np.linspace(0, math.pi, steps + 1)
    b.add(VERRE, tones(pieces.section([(radius * math.cos(a), y + radius * math.sin(a)) for a in angles], length), b.gen, 0.03))
    r = radius + 0.05
    for x in np.linspace(-length / 2, length / 2, ribs):
        b.add(CHARPENTE, pieces.sweep([(x, y + r * math.sin(a), r * math.cos(a)) for a in angles], 0.09, sides=4))
    for a in angles[2:-2:2] if b.close else angles[steps // 2:steps // 2 + 1]:
        b.add(CHARPENTE, pieces.beam((-length / 2, y + r * math.sin(a), r * math.cos(a)), (length / 2, y + r * math.sin(a), r * math.cos(a)), 0.08))
    if b.close:
        gap = length / (ribs - 1)
        for k in range(ribs - 1):
            x = -length / 2 + (k + 0.5) * gap
            for a0, a1 in ((0.12, 0.62), (math.pi - 0.62, math.pi - 0.12)):
                pts = [(x + s * gap * 0.3, y + rr * math.sin(a), rr * math.cos(a)) for s in (-1, 1) for a in (a0, a1)
                       for rr in (radius, radius + 0.025)]
                b.lit(pieces.hull(pts))


@kit.model("exposition", lods=2, tags=A5 + ("merveille", "monument", "batiment"))
def exposition(v):
    """The world exhibition of the island, the work that ends age 5: a palace of glass and iron, its
    long nave and side halls, the great vaulted transept with its fan window over the doors, flags."""
    b = Build("exposition", v.gen, v.lod)
    g = b.gen
    L, D = 30.0, 11.0
    base = 0.6
    b.add(SOUBASSEMENT, tones(pieces.box(L + 0.8, base, D + 0.8, bevel=0.08), g, 0.08))
    for turn, out, x0, x1 in ((0.0, D / 2, -L / 2, -5.2), (0.0, D / 2, 5.2, L / 2), (math.pi, D / 2, -L / 2, L / 2),
                              (math.pi / 2, L / 2, -D / 2, D / 2), (-math.pi / 2, L / 2, -D / 2, D / 2)):
        with b.at(T.rotate_y(turn), T.translate(0, 0, out - 0.08)):
            glazed_wall(b, x0, x1, base, base + 3.8)
    y = base + 3.8
    b.add(VERRE, pieces.box(L - 0.2, 0.16, D - 0.2).moved(0, y + 0.1, 0))
    for s in (-1, 1):
        b.add(CHARPENTE, pieces.box(L + 0.3, 0.14, 0.3).moved(0, y + 0.2, s * (D / 2 - 0.1)))
    # the nave above the side halls
    for turn in (0.0, math.pi):
        with b.at(T.rotate_y(turn), T.translate(0, 0, 3.2)):
            glazed_wall(b, -L / 2 + 0.6, L / 2 - 0.6, y + 0.2, y + 2.4, bay=1.45)
    for x in (-L / 2 + 0.6, L / 2 - 0.6):
        b.add(VERRE, pieces.box(0.1, 2.2, 6.4).moved(x, y + 0.2, 0))
    vault(b, L - 1.2, 3.25, y + 2.5, 17)
    # the transept
    R, spring, deep = 5.0, base + 6.4, D + 1.6
    angles = np.linspace(0, math.pi, (16 if b.close else 9))
    outline = [(-R, base), (R, base)] + [(R * math.cos(a), spring + R * math.sin(a)) for a in angles]
    b.add(VERRE, tones(upright(outline, deep, -deep / 2), g, 0.03))
    for z in np.linspace(-deep / 2, deep / 2, 9):
        arc = [(R + 0.06, base, z)] + [((R + 0.06) * math.cos(a), spring + (R + 0.06) * math.sin(a), z) for a in angles] + [(-R - 0.06, base, z)]
        b.add(CHARPENTE, pieces.sweep(arc, 0.11 if abs(z) > deep / 2 - 0.1 else 0.08, sides=4))
    for a in angles[2:-2:2]:
        b.add(CHARPENTE, pieces.beam(((R + 0.05) * math.cos(a), spring + (R + 0.05) * math.sin(a), -deep / 2),
                                     ((R + 0.05) * math.cos(a), spring + (R + 0.05) * math.sin(a), deep / 2), 0.09))
    for turn in (0.0, math.pi):
        with b.at(T.rotate_y(turn), T.translate(0, 0, deep / 2)):
            # the fan window
            for a in np.linspace(0, math.pi, 11):
                b.add(CHARPENTE, pieces.beam((1.2 * math.cos(a), spring + 1.2 * math.sin(a), 0.08), (R * math.cos(a), spring + R * math.sin(a), 0.08), 0.1))
            for r in (1.2, 3.1):
                b.add(CHARPENTE, pieces.sweep([(r * math.cos(a), spring + r * math.sin(a), 0.09) for a in angles], 0.08, sides=4))
            b.lit(upright([(R * 0.95 * math.cos(a), spring + 0.15 + R * 0.93 * math.sin(a)) for a in angles], 0.012, 0.02))
            b.add(CHARPENTE, pieces.box(2 * R + 0.4, 0.4, 0.34, bevel=0.05).moved(0, spring - 0.4, 0.1))
            glazed_wall(b, -R, -2.6, base, spring - 0.4, bay=1.2)
            glazed_wall(b, 2.6, R, base, spring - 0.4, bay=1.2)
    front = deep / 2
    b.add(M("bandeau", 0x8A261E, 0.7), pieces.box(5.4, 1.0, 0.1, bevel=0.02).moved(0, spring - 1.55, front + 0.12))
    b.add(OR, *[disc(0.3, 0.08, 14).moved(x, spring - 1.05, front + 0.2) for x in (-1.9, 0.0, 1.9)],
          pieces.icosphere(0.34, 1).moved(0, spring + R + 0.55, front))
    for x in (-1.7, 0.0, 1.7):
        with b.at(T.translate(0, base, front)):
            door(b, x, 1.45, 3.4, double=True, step=False)
            b.lit(upright([(x + px * 0.8, 3.5 + py * 0.8) for px, py in ((-0.6, 0.0), (0.6, 0.0), (0.45, 0.45), (0.0, 0.62), (-0.45, 0.45))], 0.02, 0.05))
    with b.at(T.translate(0, 0, front + 1.3)):
        stairs(b, 7.0, base, 3)
    for x in (-3.9, 3.9):
        lantern(b, x, base + 2.6, front + 0.3)
        b.add(TAILLE, pieces.box(0.9, 0.7, 0.9, bevel=0.08).moved(x, 0, front + 1.3))
        b.add(FEUILLAGE_SOMBRE, tones(pieces.icosphere(0.62, 1), g, 0.24).moved(x, 1.2, front + 1.3))
    flag(b, 0.0, spring + R + 0.1, 0.0, pole=3.0, size=(2.2, 1.2))
    for x in (-L / 2 + 0.6, -10.0, 10.0, L / 2 - 0.6):
        flag(b, x, y + 2.5 + 3.25, 0.0, pole=1.7)
    for x in (-L / 2 + 0.2, -10.0, 10.0, L / 2 - 0.2):
        for s in (-1, 1):
            flag(b, x, y + 0.2, s * (D / 2 - 0.2), pole=1.3, size=(0.8, 0.5))
    b.socket("porte", T.translate(0, 0, front + 2.6))
    return b.done()
