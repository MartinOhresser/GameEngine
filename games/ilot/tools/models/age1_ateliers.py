"""What every workplace of age 1 has on a wall, all made alike so that one knows it at once: on the left,
light boards with a charcoal drawing of each thing that can be made there (one node a drawing, 'dessin_1'...),
on the right, two shelves and two pegs where what is made is put by (sockets 'range_1' to 'range_6', empty:
the game places the goods). A place with no wall of its own gets one, under a lean-to of palms."""

from __future__ import annotations

import math

from common import CHAUME_PALME, M, PLANCHE, PLANCHE_SOMBRE, POTEAU, TAU, Model, T, merge, pieces

FUSAIN = M("fusain", 0x231D19, 1.0)
PLANCHE_DESSIN = M("planche_a_dessin", 0xC2A47C, 0.85)
CELL, STROKE = 0.5, 0.024


# ---------------------------------------------------------------------- the drawings: polylines in a 0.4 square
def ring(cx: float, cy: float, r: float, n: int = 9, squash: float = 1.0) -> list:
    return [(cx + r * math.cos(k * TAU / n), cy + r * squash * math.sin(k * TAU / n)) for k in range(n + 1)]


def box(x0: float, y0: float, x1: float, y1: float) -> list:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]


def fish(cx: float, cy: float, s: float) -> list:
    body = [(-0.16, 0.0), (-0.07, 0.07), (0.04, 0.07), (0.11, 0.0), (0.04, -0.07), (-0.07, -0.07), (-0.16, 0.0)]
    tail = [(0.11, 0.0), (0.18, 0.07), (0.18, -0.07), (0.11, 0.0)]
    eye = ring(-0.09, 0.015, 0.012, 4)
    return [[(cx + x * s, cy + y * s) for x, y in line] for line in (body, tail, eye)]


def leg(cx: float, cy: float, s: float, turn: float = 0.0) -> list:
    """A leg of goat: the meat tapering to the bone and its two knobs."""
    meat = [(-0.17, 0.02), (-0.13, 0.1), (-0.03, 0.11), (0.05, 0.06), (0.09, 0.025), (0.09, -0.02), (0.05, -0.05),
            (-0.04, -0.09), (-0.13, -0.07), (-0.17, 0.02)]
    lines = [meat, [(0.09, 0.018), (0.15, 0.018)], [(0.09, -0.015), (0.15, -0.015)], ring(0.168, 0.028, 0.02, 5),
             ring(0.168, -0.025, 0.02, 5)]
    c, n = math.cos(turn), math.sin(turn)
    return [[(cx + (x * c - y * n) * s, cy + (x * n + y * c) * s) for x, y in line] for line in lines]


DRAWINGS = {
    "rondins": [ring(-0.085, -0.07, 0.08), ring(0.085, -0.07, 0.08), ring(0.0, 0.075, 0.08),
                ring(-0.085, -0.07, 0.03, 6), ring(0.085, -0.07, 0.03, 6), ring(0.0, 0.075, 0.03, 6)],
    "planches": [box(-0.17, -0.13, 0.13, -0.07), box(-0.14, -0.04, 0.16, 0.02), box(-0.17, 0.05, 0.13, 0.11)],
    "feuilles": [[(-0.15, -0.15), (-0.11, 0.02), (0.02, 0.13), (0.17, 0.17), (0.12, 0.02), (0.0, -0.09), (-0.15, -0.15)],
                 [(-0.15, -0.15), (0.17, 0.17)], [(-0.05, -0.05), (-0.06, 0.04)], [(0.03, 0.03), (0.02, 0.11)],
                 [(-0.05, -0.05), (0.04, -0.055)], [(0.03, 0.03), (0.11, 0.03)]],
    "filet": [[(-0.17, 0.14), (0.17, 0.14)], [(-0.17, 0.14), (-0.09, -0.15), (0.09, -0.15), (0.17, 0.14)],
              [(-0.13, 0.0), (0.0, 0.14), (0.13, 0.0)], [(-0.11, -0.07), (0.1, 0.14)], [(0.11, -0.07), (-0.1, 0.14)],
              [(-0.09, -0.15), (0.13, 0.0)], [(0.09, -0.15), (-0.13, 0.0)]],
    "poisson": fish(0.0, 0.0, 1.0),
    "poisson_fume": [*fish(0.0, -0.09, 0.9), [(-0.08, 0.02), (-0.04, 0.07), (-0.08, 0.12), (-0.04, 0.17)],
                     [(0.03, 0.02), (0.07, 0.07), (0.03, 0.12), (0.07, 0.17)]],
    "viande_fumee": [*leg(0.0, -0.09, 0.85),
                     [(-0.1, 0.04), (-0.06, 0.09), (-0.1, 0.13), (-0.06, 0.18)],
                     [(0.01, 0.04), (0.05, 0.09), (0.01, 0.13), (0.05, 0.18)]],
    "viande": leg(0.0, -0.02, 1.1, 0.45),
    "lait": [[(-0.15, 0.0), (-0.1, -0.13), (0.1, -0.13), (0.15, 0.0), (-0.15, 0.0)], ring(0.0, 0.0, 0.15, 12, 0.22),
             [(0.0, 0.17), (-0.03, 0.1), (0.0, 0.075), (0.03, 0.1), (0.0, 0.17)]],
    "maison": [box(-0.14, -0.16, 0.14, 0.02), [(-0.19, 0.0), (0.0, 0.16), (0.19, 0.0)], box(-0.09, -0.16, -0.02, -0.04),
               box(0.04, -0.09, 0.1, -0.03)],
    "etai": [[(-0.12, -0.17), (-0.09, 0.05)], [(0.12, -0.17), (0.09, 0.05)], box(-0.14, 0.05, 0.14, 0.09),
             [(-0.19, -0.17), (-0.18, 0.04), (-0.1, 0.16), (0.03, 0.12), (0.12, 0.18), (0.19, 0.03), (0.19, -0.17)]],
    "rail": [[(-0.12, -0.18), (-0.04, 0.18)], [(0.12, -0.18), (0.04, 0.18)], [(-0.19, -0.12), (0.19, -0.12)],
             [(-0.15, -0.01), (0.15, -0.01)], [(-0.11, 0.08), (0.11, 0.08)], [(-0.08, 0.15), (0.08, 0.15)]],
    "wagonnet": [[(-0.17, 0.09), (0.17, 0.09), (0.11, -0.06), (-0.11, -0.06), (-0.17, 0.09)], ring(-0.08, -0.11, 0.045, 8),
                 ring(0.08, -0.11, 0.045, 8), [(-0.12, 0.09), (-0.08, -0.06)], [(0.12, 0.09), (0.08, -0.06)]],
    "pierre": [[(-0.13, -0.07), (-0.08, 0.07), (0.04, 0.1), (0.14, 0.01), (0.09, -0.09), (-0.04, -0.11), (-0.13, -0.07)],
               [(-0.08, 0.07), (-0.01, -0.01), (0.14, 0.01)], [(-0.01, -0.01), (-0.04, -0.11)]],
    "grosse_pierre": [box(-0.17, -0.14, 0.11, 0.07), [(-0.17, 0.07), (-0.11, 0.15), (0.17, 0.15), (0.11, 0.07)],
                      [(0.17, 0.15), (0.17, -0.06), (0.11, -0.14)]],
    "beche": [[(0.0, 0.18), (0.0, -0.01)], [(-0.035, 0.18), (0.035, 0.18)],
              [(-0.07, -0.01), (0.07, -0.01), (0.06, -0.12), (0.0, -0.18), (-0.06, -0.12), (-0.07, -0.01)]],
    "plant": [[(0.0, -0.08), (0.0, 0.08)], [(0.0, 0.02), (-0.07, 0.11), (-0.14, 0.08), (-0.08, 0.01), (0.0, 0.02)],
              [(0.0, 0.07), (0.07, 0.16), (0.14, 0.14), (0.08, 0.06), (0.0, 0.07)], [(-0.17, -0.08), (0.17, -0.08)],
              [(0.0, -0.08), (-0.06, -0.17)], [(0.0, -0.08), (0.05, -0.16)]],
    "jarre": [[(-0.05, 0.16), (0.05, 0.16)], [(-0.04, 0.16), (-0.04, 0.09), (-0.13, 0.0), (-0.13, -0.08), (-0.07, -0.16),
              (0.07, -0.16), (0.13, -0.08), (0.13, 0.0), (0.04, 0.09), (0.04, 0.16)], [(-0.12, -0.03), (0.12, -0.03)]],
    "brique": [box(-0.17, -0.09, 0.08, 0.03), [(-0.17, 0.03), (-0.09, 0.11), (0.16, 0.11), (0.08, 0.03)],
               [(0.16, 0.11), (0.16, -0.01), (0.08, -0.09)]],
    "charbon": [[(-0.16, -0.14), (-0.12, -0.05), (-0.04, -0.06), (-0.02, -0.14), (-0.16, -0.14)],
                [(0.02, -0.14), (0.04, -0.04), (0.13, -0.05), (0.16, -0.14), (0.02, -0.14)],
                [(-0.07, -0.03), (-0.04, 0.06), (0.05, 0.05), (0.07, -0.03), (-0.07, -0.03)],
                [(-0.03, 0.09), (-0.05, 0.14), (0.0, 0.18), (0.01, 0.13), (0.05, 0.11)]],
    "minerai": [[(-0.14, -0.12), (-0.1, 0.02), (0.0, -0.01), (0.02, -0.13), (-0.14, -0.12)],
                [(0.02, -0.13), (0.08, 0.04), (0.16, -0.04), (0.14, -0.13), (0.02, -0.13)],
                [(-0.06, 0.03), (-0.01, 0.15), (0.08, 0.08), (0.04, 0.0), (-0.06, 0.03)], ring(-0.06, -0.06, 0.012, 4),
                ring(0.09, -0.06, 0.012, 4)],
    "lingot": [[(-0.17, -0.09), (-0.11, 0.02), (0.07, 0.02), (0.11, -0.09), (-0.17, -0.09)],
               [(-0.11, 0.02), (-0.06, 0.09), (0.12, 0.09), (0.07, 0.02)], [(0.12, 0.09), (0.17, -0.02), (0.11, -0.09)]],
    "hache": [[(-0.09, -0.18), (0.04, 0.16)], [(0.0, 0.14), (0.14, 0.17), (0.18, 0.02), (0.02, 0.06), (0.0, 0.14)],
              [(0.02, 0.06), (-0.05, 0.08), (-0.03, 0.13), (0.0, 0.14)]],
}


def strokes(lines: list):
    """The lines of a drawing as thin flat bars of charcoal in the plane z = 0."""
    bars = []
    for line in lines:
        for (x0, y0), (x1, y1) in zip(line, line[1:]):
            long, turn = math.hypot(x1 - x0, y1 - y0), math.atan2(y1 - y0, x1 - x0)
            bars.append(pieces.box(long + STROKE * 0.7, STROKE, 0.006)
                        .at(T.translate((x0 + x1) / 2, (y0 + y1) / 2, 0.0), T.rotate_z(turn), T.translate(0, -STROKE / 2, 0)))
    return merge(*bars)


# ---------------------------------------------------------------------- the wall and what is on it
def planks(m: Model, g, x: float, z: float, w: float, h: float) -> None:
    """A wall of upright planks, its face at z."""
    n = max(3, round(w / 0.21))
    boards = [pieces.box(w / n - 0.012, h + g.uniform(-0.05, 0.03), 0.05, bevel=0.008)
              .moved(x - w / 2 + (k + 0.5) * w / n, 0.0, z - 0.03).shaded(g, 0.18) for k in range(n)]
    m.add(merge(*boards), PLANCHE)
    rails = [pieces.box(w, 0.09, 0.05).moved(x, y, z - 0.08) for y in (0.35, h - 0.3)]
    m.add(merge(*rails).shaded(g, 0.12), POTEAU)


def drawings(m: Model, g, names: tuple, x: float, y: float, z: float, cols: int) -> float:
    """The drawing boards, their middle at (x, y) on the wall face z: one node a drawing. Returns their width."""
    rows = math.ceil(len(names) / cols)
    w, h = cols * CELL + 0.08, rows * CELL + 0.08
    n = max(2, round(w / 0.2))
    light = [pieces.box(w / n - 0.008, h + g.uniform(-0.02, 0.02), 0.035, bevel=0.006)
             .moved(x - w / 2 + (k + 0.5) * w / n, y - h / 2, z + 0.015).shaded(g, 0.08) for k in range(n)]
    m.add(merge(*light), PLANCHE_DESSIN)
    for k, name in enumerate(names):
        cx = x - w / 2 + 0.04 + CELL * (k % cols + 0.5)
        cy = y + h / 2 - 0.04 - CELL * (k // cols + 0.5)
        m.child(f"dessin_{k + 1}", T.translate(cx, cy, z + 0.037)).add(strokes(DRAWINGS[name]), FUSAIN)
    return w


def shelves(m: Model, g, x: float, z: float, w: float = 1.15, y: float = 0.65) -> None:
    """Two shelves and two pegs above them, on the wall face z: sockets range_1..4 (shelves), range_5..6 (pegs)."""
    boards, brackets = [], []
    for row, at in enumerate((y, y + 0.52)):
        boards.append(pieces.box(w, 0.05, 0.3, bevel=0.008).moved(x, at - 0.05, z + 0.15).shaded(g, 0.12))
        brackets += [pieces.beam((x + s * w * 0.42, at - 0.24, z), (x + s * w * 0.42, at - 0.04, z + 0.22), 0.04, sides=5)
                     for s in (-1, 1)]
        for k, s in enumerate((-1, 1)):
            m.socket(f"range_{2 * row + k + 1}", T.translate(x + s * w * 0.25, at, z + 0.16))
    for k, s in enumerate((-1, 1)):
        hook = (x + s * w * 0.3, y + 1.02, z)
        brackets.append(pieces.beam(hook, (hook[0], hook[1] + 0.03, z + 0.17), 0.045, sides=6))
        m.socket(f"range_{5 + k}", T.translate(hook[0], hook[1], z + 0.13))
    m.add(merge(*boards), PLANCHE)
    m.add(merge(*brackets).shaded(g, 0.12), POTEAU)


def leanto(m: Model, g, v, x: float, z: float, w: float) -> None:
    """A wall of planks under a lean-to of palms that comes 1.3 m forward, open to +z: one walks in."""
    from age1_village import leaf_roof      # here: the village builds its workplaces with this module
    planks(m, g, x, z, w, 2.3)
    posts, beams = [], []
    for s in (-1, 1):
        px = x + s * w / 2
        posts += [pieces.beam((px, 0.0, z - 0.06), (px, 2.44, z - 0.06), 0.13, sides=7),
                  pieces.beam((px, 0.0, z + 1.2), (px, 1.98, z + 1.2), 0.11, sides=7)]
        beams.append(pieces.beam((px, 2.43, z - 0.1), (px, 1.93, z + 1.32), 0.08, sides=6))
    beams.append(pieces.beam((x - w / 2 - 0.1, 1.95, z + 1.2), (x + w / 2 + 0.1, 1.95, z + 1.2), 0.08, sides=6))
    m.add(merge(*posts, *beams).shaded(g, 0.13), POTEAU)
    leaf_roof(m, g, w, 2.3, 0.5, 0.0, overhang=0.17, rows=v.detail(4, 3), width=0.44, segments=v.detail(6, 3), poles=False,
              sides=(1,), place=T.translate(x, 2.02, z - 0.12), mat=CHAUME_PALME)


def atelier(m: Model, g, v, names: tuple, x: float, z: float, w: float = 3.4, wall: bool = True) -> None:
    """The corner of a workplace: its wall (unless it has one), its drawings on the left, its shelves on the right."""
    if wall:
        leanto(m, g, v, x, z, w)
    cols = 2 if len(names) == 4 else len(names)
    board = cols * CELL + 0.08
    drawings(m, g, names, x - w / 2 + 0.14 + board / 2, 1.35, z, cols)
    shelf = min(1.15, w - board - 0.42)
    shelves(m, g, x + w / 2 - 0.16 - shelf / 2, z, shelf)
