"""The end of age 0: the house of dry stone, the pot on the fire, the gourd and the heaps of the
reserves. See docs/adr/0020-modeles-generes.md."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from age0 import put
from common import (CHAUME_TOIT, CORDE, CUIR, FER, M, NOIX, PIERRE, PIERRE_SOMBRE, PLANCHE, PLANCHE_CLAIRE, PLANCHE_SOMBRE,
                    POTEAU, SABLE, TAU, Mesh, Model, T, hand, kit, lin, merge, noise, pieces, thatch_roof)

TAGS = ("age0",)

PIERRE_CHAUDE = M("pierre_chaude", 0xB09C80, 0.9)
TERRE_BATTUE = M("terre_battue", 0x8A6E50, 0.95)
SUIE = M("suie", 0x241E1A, 0.95)
FONTE = M("fonte", 0x3A3632, 0.5, 0.6)
EAU_MARMITE = M("eau_marmite", 0x5E9C9A, 0.08)
ECUME = M("ecume", 0xDCEDEA, 0.4)
VAPEUR = M("vapeur", 0xEDEDE8, 1.0, emissive=0x55554E, double_sided=True)

# ---------------------------------------------------------------------- the stone house
W, D, WALL, H, RISE = 5.0, 4.0, 0.36, 2.42, 1.25       # outside; walls; eaves; ridge above them
COURSE = 0.22
DOOR = (-1.15, -0.15, 0.0, 1.98)                        # x0, x1, y0, y1 in the front wall
WINDOW = (0.72, 1.56, 0.88, 1.54)


def stone(g, u0, u1, y0, y1, w0, w1, jitter: float = 0.022):
    """A rough block: u along the wall, y up, w outwards; its outer face bulges."""
    pts = [np.array((u, y, w)) + g.uniform(-jitter, jitter, 3) for u in (u0, u1) for y in (y0, y1) for w in (w0, w1)]
    pts.append(np.array(((u0 + u1) / 2 + g.uniform(-0.05, 0.05), (y0 + y1) / 2 + g.uniform(-0.03, 0.03), w1 + 0.035)))
    return pieces.hull(pts)


# ---------------------------------------------------------------------- the rock to break
# Its two halves part along a leaning plane, whose fresh stone shows as a pale crack.
PIERRE_VIVE = M("pierre_vive", 0xD9CCB0, 0.85, double_sided=True)
CRACK_AT = np.array((0.06, 0.42, 0.0))
CRACK_NORMAL = np.array((1.0, -0.28, 0.2)) / np.linalg.norm((1.0, -0.28, 0.2))
ROCK_SEED = 41


def rock_halves(g, count: int) -> tuple:
    """The boulder cut in two: (the points of each half, the outline of the cut in order)."""
    d = g.normal(size=(count, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    # squarer than a ball, 1.25 wide and 0.9 high above the sand, set 0.1 into it
    pts = np.sign(d) * np.abs(d) ** 0.7 * g.uniform(0.86, 1.0, (count, 1)) * (0.63, 0.58, 0.55) + (0.0, 0.38, 0.0)
    pts[:, 1] = np.maximum(pts[:, 1], -0.1)
    side = (pts - CRACK_AT) @ CRACK_NORMAL
    cuts = [a + (b - a) * (sa / (sa - sb)) for a, sa in zip(pts[side < 0], side[side < 0])
            for b, sb in zip(pts[side >= 0], side[side >= 0])]
    # the outline: the outermost cut point in each direction of the plane
    u = np.cross(CRACK_NORMAL, (0.0, 0.0, 1.0))
    u /= np.linalg.norm(u)
    w = np.cross(CRACK_NORMAL, u)
    centre = np.mean(cuts, axis=0)
    ring = []
    for a in np.arange(32) * TAU / 32:
        way = u * math.cos(a) + w * math.sin(a)
        ring.append(max(cuts, key=lambda c: float((c - centre) @ way)))
    outline = [p for k, p in enumerate(ring) if np.linalg.norm(p - ring[k - 1]) > 0.02]
    halves = [np.concatenate((pts[keep], outline)) for keep in (side < 0, side >= 0)]
    return halves, outline


def face(outline, off) -> Mesh:
    """The flat face of a cut, moved off it."""
    centre = np.mean(outline, axis=0)
    verts = np.array([centre, *outline]) + off
    n = len(outline)
    return Mesh(verts, [(0, 1 + k, 1 + (k + 1) % n) for k in range(n)], closed=False)


def vein(g, outline, width: float) -> Mesh:
    """A jagged pale crack along the outline of the cut, where it stands above the sand."""
    centre = np.mean(outline, axis=0)
    verts, faces = [], []
    for k, b in enumerate(outline):
        a = outline[k - 1]
        if max(a[1], b[1]) < 0.04:
            continue
        previous = None
        for i in range(4):
            t = i / 3
            p = a * (1 - t) + b * t
            out = (p - centre) / np.linalg.norm(p - centre)
            p = p + out * 0.016
            if 0 < i < 3:
                p = p + CRACK_NORMAL * g.uniform(-0.04, 0.04)
            half = CRACK_NORMAL * width * (g.uniform(0.3, 1.0) if 0 < i < 3 else 0.6)
            verts += [p - half, p + half]
            if previous is not None:
                faces.append((previous, previous + 1, len(verts) - 1, len(verts) - 2))
            previous = len(verts) - 2
    return Mesh(np.array(verts), faces, closed=False).triangulated()


@kit.model("roc", ground=0.12, seed=ROCK_SEED, tags=TAGS + ("ressource",))
def roc(v):
    """A rock of the shore to break with the hatchet for its stones, 1.25 m wide and 0.9 m high: a
    pale crack says so from afar. Three states with the same origin: this one, 'roc_fendu' and
    'roc_eclats'."""
    g = v.gen
    halves, outline = rock_halves(g, 46)
    m = Model("roc")
    for points in halves:
        m.add(pieces.hull(points).shaded(g, 0.16), PIERRE)
    m.add(vein(g, outline, 0.032), PIERRE_VIVE)
    front = max(outline, key=lambda p: p[2] + p[1])
    m.socket("frappe", T.translate(*front))
    return m


@kit.model("roc_fendu", ground=0.16, seed=ROCK_SEED, tags=TAGS + ("ressource",))
def roc_fendu(v):
    """The same rock split open: its halves lean apart, their fresh faces showing."""
    g = v.gen
    halves, outline = rock_halves(g, 46)
    m = Model("roc_fendu")
    for points, side in zip(halves, (-1, 1)):
        foot = np.array((side * 0.45, -0.08, 0.0))
        lean = T.compose(T.translate(*foot), T.rotate_z(-side * 0.14), T.translate(*-foot))
        m.add(pieces.hull(points).shaded(g, 0.16), PIERRE, lean)
        m.add(face(outline, -side * CRACK_NORMAL * 0.006).shaded(g, 0.12), PIERRE_VIVE, lean)
    chips = [pieces.rock((0.13, 0.08, 0.11), g, points=9).at(T.translate(x, -0.01, z), T.rotate_y(g.uniform(0, TAU)))
             for x, z in ((0.04, 0.58), (-0.1, 0.62), (0.16, -0.56))]
    m.add(merge(*chips).shaded(g, 0.15), PIERRE_VIVE)
    m.socket("frappe", T.translate(0.08, 0.6, 0.3))
    return m


@kit.model("roc_eclats", ground=0.1, seed=ROCK_SEED, tags=TAGS + ("ressource",))
def roc_eclats(v):
    """What is left of the broken rock: low splinters that one steps over."""
    g = v.gen
    m = Model("roc_eclats")
    grey, pale = [], []
    for k, (x, z, w) in enumerate(((-0.33, -0.1, 0.42), (0.24, 0.08, 0.36), (-0.02, 0.34, 0.24), (0.3, -0.3, 0.22),
                                   (-0.28, 0.3, 0.17), (0.02, -0.34, 0.18), (0.46, 0.28, 0.12), (-0.5, -0.36, 0.1),
                                   (0.04, -0.04, 0.14))):
        piece = pieces.rock((w * 1.25, w * 0.62, w), g, points=10, flat=0.3, sink=0.015)
        (pale if k % 3 == 2 else grey).append(piece.at(T.translate(x, 0, z), T.rotate_y(g.uniform(0, TAU))))
    m.add(merge(*grey).shaded(g, 0.18), PIERRE)
    m.add(merge(*pale).shaded(g, 0.12), PIERRE_VIVE)
    return m


def cut(length: float, openings, y0: float, y1: float) -> list:
    """The spans of a course that the openings leave."""
    spans = [(-length / 2, length / 2)]
    for ox0, ox1, oy0, oy1 in openings:
        if y1 > oy0 + 1e-6 and y0 < oy1 - 1e-6:
            spans = [s for a, b in spans for s in ((a, min(b, ox0)), (max(a, ox1), b)) if s[1] - s[0] > 0.08]
    return spans


class Masonry:
    """Courses of dry stone in two colours over a dark core that closes the joints."""

    def __init__(self, gen, size: float, tones: tuple = (PIERRE, PIERRE_CHAUDE), share: float = 0.55):
        self.g, self.size, self.tones, self.share = gen, size, tones, share      # share: how often the second tone
        self.stones = {tones[0]: [], tones[1]: []}
        self.core = []

    def add(self, mesh, place):
        g = self.g
        tone = float(g.uniform(0.78, 1.14))
        warm = g.random() < self.share
        self.stones[self.tones[1] if warm else self.tones[0]].append(mesh.at(place).painted((tone,) * 3).shaded(g, 0.12))

    def course(self, length: float, y0: float, y1: float, place, openings=()):
        g = self.g
        for a, b in cut(length, openings, y0, y1):
            u = a
            while b - u > 1e-3:
                run = float(g.uniform(0.28, 0.62)) * self.size
                end = b if b - u - run < 0.2 else u + run
                self.add(stone(g, u + 0.01, end - 0.01, y0 + 0.006, y1 - 0.006, -WALL / 2, WALL / 2 - 0.02), place)
                u = end
            self.core.append(pieces.box(b - a - 0.06, y1 - y0, WALL * 0.45).at(place, T.translate((a + b) / 2, y0, 0)))

    def put(self, m):
        for material, meshes in self.stones.items():
            if meshes:
                m.add(merge(*meshes), material)
        if self.core:
            m.add(merge(*self.core).painted((0.5,) * 3), PIERRE_SOMBRE)


FRONT = T.translate(0, 0, D / 2 - WALL / 2)
BACK = T.compose(T.translate(0, 0, -(D / 2 - WALL / 2)), T.rotate_y(math.pi))
RIGHT = T.compose(T.translate(W / 2 - WALL / 2, 0, 0), T.rotate_y(math.pi / 2))
LEFT = T.compose(T.translate(-(W / 2 - WALL / 2), 0, 0), T.rotate_y(-math.pi / 2))


def walls(masonry, courses: int, front_openings):
    """The four walls, their corners bound by taking them turn about."""
    for k in range(courses):
        y0, y1 = k * masonry.rise, (k + 1) * masonry.rise
        long_front = k % 2 == 0
        front = W if long_front else W - 2 * WALL
        side = D - 2 * WALL if long_front else D
        masonry.course(front, y0, y1, FRONT, front_openings)
        masonry.course(front, y0, y1, BACK)
        masonry.course(side, y0, y1, RIGHT)
        masonry.course(side, y0, y1, LEFT)


def gables(masonry):
    y = H
    while True:
        half = D / 2 * (1 - (y - H + masonry.rise * 0.7) / RISE)
        if half < 0.2:
            return
        for place in (RIGHT, LEFT):
            masonry.course(2 * half, y, y + masonry.rise, place)
        y += masonry.rise


def chimney(masonry, m):
    """On the left gable, out through the roof."""
    g = masonry.g
    x0, x1, half = -W / 2 - 0.02, -W / 2 + 0.6, 0.38
    y, k = H, 0
    top = H + RISE + 0.6
    while y < top - 1e-6:
        y1 = min(y + masonry.rise, top)
        mid = g.uniform(-0.08, 0.08)
        if k % 2:
            blocks = ((x0, x1, -half, mid), (x0, x1, mid, half))
        else:
            blocks = ((x0, (x0 + x1) / 2 + mid, -half, half), ((x0 + x1) / 2 + mid, x1, -half, half))
        for a, b, c, d in blocks:
            pts = [np.array((px, py, pz)) + g.uniform(-0.02, 0.02, 3) for px in (a + 0.008, b - 0.008)
                   for py in (y + 0.006, y1 - 0.006) for pz in (c + 0.008, d - 0.008)]
            masonry.add(pieces.hull(pts), T.identity())
        y, k = y1, k + 1
    mid = (x0 + x1) / 2
    for dx in (-0.2, 0.2):
        for dz in (-0.25, 0.25):
            masonry.add(pieces.box(0.12, 0.16, 0.12, bevel=0.02), T.translate(mid + dx, top, dz))
    m.add(pieces.box(0.78, 0.09, 0.92, bevel=0.03).moved(mid, top + 0.16, 0).shaded(g, 0.1), PIERRE_SOMBRE)
    m.socket("fumee", T.translate(mid, top + 0.35, 0))


def stone_heap(g, count: int, radius: float) -> list:
    """Loose stones, heaped: [mesh]."""
    meshes, placed, layer, left = [], 0, 0, count
    while left > 0:
        reach = radius * (1 - 0.28 * layer)
        n = min(left, max(1, int(round((reach / 0.19) ** 2 * 0.95))))
        for k in range(n):
            a = k * 2.4 + layer
            r = reach * math.sqrt((k + 0.4) / n)
            size = g.uniform((0.24, 0.15, 0.2), (0.36, 0.22, 0.3))
            x, z = r * math.cos(a), r * math.sin(a)
            block = stone(g, -size[0] / 2, size[0] / 2, 0.0, size[1], -size[2] / 2, size[2] / 2, 0.03)
            tone = float(g.uniform(0.78, 1.14))
            meshes.append(block.at(T.translate(x, layer * 0.15, z), T.rotate_y(g.uniform(0, TAU)),
                                   T.rotate_z(g.uniform(-0.12, 0.12))).painted((tone,) * 3).shaded(g, 0.14))
            placed += 1
        left, layer = left - n, layer + 1
    return meshes


def heap_into(m, g, count: int, radius: float, *at):
    meshes = stone_heap(g, count, radius)
    m.add(merge(*meshes[::2]), PIERRE_CHAUDE, *at)
    if meshes[1:]:
        m.add(merge(*meshes[1::2]), PIERRE, *at)


def house_floor(m, g, paved: bool):
    inner_w, inner_d = W - 2 * WALL, D - 2 * WALL
    m.add(pieces.box(inner_w + 0.1, 0.05, inner_d + 0.1).shaded(g, 0.12), TERRE_BATTUE)
    if not paved:
        return
    flags = []
    for i in range(7):
        for j in range(5):
            x0 = -inner_w / 2 + i * inner_w / 7
            z0 = -inner_d / 2 + j * inner_d / 5
            pts = [(x + g.uniform(-0.04, 0.04), y, z + g.uniform(-0.04, 0.04))
                   for x in (x0 + 0.035, x0 + inner_w / 7 - 0.035) for y in (0.03, 0.08)
                   for z in (z0 + 0.035, z0 + inner_d / 5 - 0.035)]
            tone = float(g.uniform(0.82, 1.1))
            flags.append(pieces.hull(pts).painted((tone,) * 3))
    m.add(merge(*flags), PIERRE)


def lintels(masonry):
    for x0, x1, _, y1 in (DOOR, WINDOW):
        masonry.add(stone(masonry.g, x0 - 0.17, x1 + 0.17, y1 + 0.005, y1 + 0.215, -WALL / 2, WALL / 2 + 0.01, 0.012), FRONT)


def hearth(m, g):
    x = -W / 2 + WALL
    jambs = [stone(g, -0.12, 0.12, k * 0.2, (k + 1) * 0.2, 0.0, 0.34, 0.014).at(T.translate(x, 0.05, z), T.rotate_y(math.pi / 2))
             for z in (-0.52, 0.52) for k in range(4)]
    m.add(merge(*jambs).shaded(g, 0.12), PIERRE_CHAUDE)
    m.add(pieces.box(0.03, 0.78, 0.8).moved(x + 0.02, 0.08, 0), SUIE)
    m.add(pieces.beam((x + 0.2, 0.92, -0.72), (x + 0.2, 0.92, 0.72), 0.2, 0.13).shaded(g, 0.1), PLANCHE_SOMBRE)
    m.add(pieces.box(0.7, 0.07, 1.15, bevel=0.02).moved(x + 0.36, 0.05, 0).shaded(g, 0.1), PIERRE_SOMBRE)
    m.socket("foyer", T.translate(x + 0.32, 0.13, 0))


def roof_timbers(m, g):
    top = H + RISE - 0.14
    parts = [pieces.beam((-W / 2 - 0.25, top, 0), (W / 2 + 0.25, top, 0), 0.13)]
    for z in (-D / 2 + 0.18, D / 2 - 0.18):
        parts.append(pieces.beam((-W / 2 - 0.1, H + 0.05, z), (W / 2 + 0.1, H + 0.05, z), 0.13))
    for x in np.linspace(-W / 2 + 0.75, W / 2 - 0.2, 5):
        for side in (-1, 1):
            parts.append(pieces.beam((x, H - 0.3, side * (D / 2 + 0.22)), (x, top - 0.05, -side * 0.03), 0.09, sides=6))
    m.add(merge(*parts).shaded(g, 0.14), POTEAU)


def door_and_window(m, g):
    zf = D / 2 - 0.12
    x0, x1, _, y1 = DOOR
    posts = [pieces.beam((x, 0.0, zf), (x, y1, zf), 0.08) for x in (x0 + 0.03, x1 - 0.03)]
    posts.append(pieces.beam((x0, y1 - 0.04, zf), (x1, y1 - 0.04, zf), 0.08))
    m.add(merge(*posts).shaded(g, 0.1), PLANCHE_SOMBRE)
    wide = x1 - x0 - 0.12
    door = m.child("porte", T.translate(x0 + 0.06, 0.09, zf), T.rotate_y(-math.pi / 2))     # hinged at its left edge, wide open
    boards = [pieces.box(wide / 5 - 0.008, y1 - 0.16, 0.05, bevel=0.01).moved((k + 0.5) * wide / 5, 0, 0).shaded(g, 0.12)
              for k in range(5)]
    door.add(merge(*boards), PLANCHE)
    battens = [pieces.box(wide - 0.04, 0.11, 0.035).moved(wide / 2, y, 0.04) for y in (0.28, 1.4)]
    battens.append(pieces.beam((0.08, 0.36, 0.04), (wide - 0.08, 1.4, 0.04), 0.09, 0.03))
    door.add(merge(*battens).shaded(g, 0.1), PLANCHE_SOMBRE)
    door.add(pieces.box(0.05, 0.14, 0.05).moved(wide - 0.12, 0.92, 0.06), FER)
    a, b, lo, hi = WINDOW
    z = D / 2 - 0.06
    frame = [pieces.beam((a, y, z), (b, y, z), 0.07) for y in (lo + 0.035, hi - 0.035)]
    frame += [pieces.beam((x, lo, z), (x, hi, z), 0.07) for x in (a + 0.035, b - 0.035)]
    m.add(merge(*frame).shaded(g, 0.1), PLANCHE_CLAIRE)
    m.add(pieces.box(b - a + 0.2, 0.07, 0.24, bevel=0.015).moved((a + b) / 2, lo - 0.06, D / 2 - 0.04).shaded(g, 0.1),
          PIERRE_SOMBRE)
    half = (b - a) / 2
    for hinge, turn, face in ((b + 0.02, -0.35, 1), (a - 0.02, math.pi + 0.35, -1)):     # both leaves swung open
        leaf = merge(*[pieces.box(half / 2 - 0.008, hi - lo, 0.04).moved((k + 0.5) * half / 2, 0, 0).shaded(g, 0.12)
                       for k in range(2)],
                     *[pieces.box(half - 0.06, 0.08, 0.03).moved(half / 2, y, face * 0.035) for y in (0.14, hi - lo - 0.2)])
        m.add(leaf, PLANCHE, T.translate(hinge, lo, D / 2 + 0.05), T.rotate_y(turn))


@kit.model("maison_pierre", variants=4, lods=2, ground=0.05, tags=TAGS + ("batiment", "chantier"))
def maison_pierre(v):
    """The work that ends age 0: a squat house of dry stone under palm thatch, one door (node
    'porte', hinged at its left edge), one window, a chimney; one walks in. In four stages: a (the
    footings, stakes and cords, the stones waiting), b (the walls and lintels), c (gables, chimney
    and roof timbers), d (finished). Outside 5.0 x 4.0 m, walls 0.36 m, door 1.0 m wide at x -0.65."""
    return stone_house(v, v.index, "maison_pierre")


def stone_house(v, stage: int, name: str, tones: tuple = (PIERRE, PIERRE_CHAUDE), thatched=CHAUME_TOIT) -> Model:
    g = v.gen
    m = Model(name)
    masonry = Masonry(g, v.detail(1.0, 2.0), tones)
    masonry.rise = COURSE * v.detail(1, 2) if stage > 0 else COURSE
    house_floor(m, g, paved=stage >= 1 and v.lod == 0)
    step = stone(g, -0.62, 0.62, 0.0, 0.1, 0.0, 0.55, 0.02)
    if stage == 0:
        walls(masonry, 1, [DOOR])
        for place in (FRONT, BACK):                       # the corners are started first
            for x in (-W / 2 + 0.3, W / 2 - 0.3):
                masonry.add(stone(g, x - 0.28, x + 0.28, COURSE, 2 * COURSE, -WALL / 2, WALL / 2, 0.02), place)
        masonry.put(m)
        stakes, cords = [], []
        corners = [(sx * (W / 2 + 0.3), sz * (D / 2 + 0.3)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for k, (x, z) in enumerate(corners):
            nx, nz = corners[(k + 1) % 4]
            stakes.append(pieces.beam((x, 0, z), (x + g.uniform(-0.03, 0.03), 0.6, z), 0.08, sides=5))
            cords.append(pieces.rope((x, 0.52, z), (nx, 0.52, nz), 0.012, sag=0.05, segments=6, sides=3))
        m.add(merge(*stakes).shaded(g, 0.15), POTEAU)
        m.add(merge(*cords), CORDE)
        heap_into(m, g, v.detail(24, 12), 0.75, T.translate(W / 2 + 1.0, 0, 0.4))
        heap_into(m, g, v.detail(9, 5), 0.45, T.translate(-0.4, 0, D / 2 + 1.1))
        return m
    full = int(round(H / masonry.rise))
    door_head = (DOOR[0] - 0.17, DOOR[1] + 0.17, DOOR[3], DOOR[3] + 0.22)
    window_head = (WINDOW[0] - 0.17, WINDOW[1] + 0.17, WINDOW[3], WINDOW[3] + 0.22)
    walls(masonry, full, [DOOR, WINDOW, door_head, window_head])
    lintels(masonry)
    if stage >= 2:
        gables(masonry)
        chimney(masonry, m)
    masonry.put(m)
    m.add(step.at(T.translate(-0.65, 0, D / 2)).shaded(g, 0.1), PIERRE_SOMBRE)
    hearth(m, g)
    if stage == 1:
        heap_into(m, g, v.detail(12, 6), 0.6, T.translate(W / 2 + 0.9, 0, 0.6))
        leaning = [pieces.beam((x, 0.0, D / 2 + 0.75), (x + 0.1, 1.9, D / 2 + 0.02), 0.2, 0.05) for x in (1.9, 2.15)]
        m.add(merge(*leaning).shaded(g, 0.15), PLANCHE_CLAIRE)
        return m
    roof_timbers(m, g)
    if stage == 2:
        heap_into(m, g, v.detail(5, 3), 0.4, T.translate(W / 2 + 0.8, 0, 0.8))
        bundles = [pieces.cylinder(0.14, 1.3, 8, top=0.06).at(T.translate(1.4 + 0.3 * k, 0.14, D / 2 + 0.6 + 0.1 * (k % 2)),
                                                              T.rotate_z(math.pi / 2 + g.uniform(-0.1, 0.1)))
                   for k in range(3)]
        m.add(merge(*bundles).shaded(g, 0.2), thatched)
        return m
    thatch, poles, ties = thatch_roof(g, W, D, RISE, overhang=0.4, rows=v.detail(5, 3), bundle=v.detail(0.17, 0.46),
                                      straws=v.detail(90, 0), stems=v.detail(4, 0))
    m.add(thatch, thatched, T.translate(0, H, 0))
    m.add(poles.shaded(g, 0.1), POTEAU, T.translate(0, H, 0))
    m.add(ties, CORDE, T.translate(0, H, 0))
    door_and_window(m, g)
    bench = [pieces.box(1.25, 0.07, 0.34, bevel=0.015).moved(1.15, 0.42, D / 2 + 0.38).shaded(g, 0.1)]
    m.add(merge(*bench), PLANCHE_CLAIRE)
    feet = [stone(g, x - 0.13, x + 0.13, 0.0, 0.42, D / 2 + 0.24, D / 2 + 0.5, 0.02) for x in (0.68, 1.62)]
    m.add(merge(*feet).shaded(g, 0.15), PIERRE)
    m.socket("porte", T.translate(-0.65, 0.09, D / 2 + 0.1))
    m.socket("lanterne", T.translate(0.18, 1.8, D / 2 + 0.16))
    m.socket("lit", T.translate(1.3, 0.08, -0.7))
    return m


# the same house, vertex for vertex, for the families of the village: only its stone and its thatch differ
PIERRE_GRISE = M("pierre_grise", 0x9A9E9E, 0.92)
PIERRE_ROUSSE = M("pierre_rousse", 0xA67C58, 0.92)
CHAUME_VIEUX = M("chaume_toit_vieux", 0x80755C, 0.95, double_sided=True, tint=True)
CHAUME_FRAIS = M("chaume_toit_frais", 0xD6B458, 0.95, double_sided=True, tint=True)
TINTS = (((PIERRE_GRISE, PIERRE), CHAUME_VIEUX), ((PIERRE_ROUSSE, PIERRE_CHAUDE), CHAUME_FRAIS))


@kit.model("maison_pierre_teinte", variants=2, lods=2, ground=0.05, tags=TAGS + ("batiment", "maison"))
def maison_pierre_teinte(v):
    """The finished stone house in two other tints, to set beside 'maison_pierre_d' in the village: a (grey
    stone, old thatch), b (ochre stone, fresh thatch). Same shape, same nodes and sockets as maison_pierre_d."""
    base = kit.entries["maison_pierre"]
    same = replace(v, index=3, gen=noise.rng(base.seed * 7919 + 3 * 104729))
    return stone_house(same, 3, "maison_pierre_teinte", *TINTS[v.index])


# ---------------------------------------------------------------------- the pot
def kettle(radius, height, sides):
    """The iron pot itself, its bottom at 0."""
    return pieces.lathe([(0.0, 0.0), (radius * 0.66, 0.012), (radius * 0.98, 0.09), (radius, 0.17), (radius * 0.84, 0.26),
                         (radius * 0.92, height), (radius * 0.8, height), (radius * 0.74, 0.25), (radius * 0.86, 0.15),
                         (radius * 0.6, 0.05), (0.0, 0.045)], sides)


@kit.model("marmite_echouee", lods=2, ground=0.1, tags=TAGS + ("camp",))
def marmite_echouee(v):
    """The same pot as the sea left it: on its side in the sand, its handle fallen, sand in its mouth (towards +z)."""
    g = v.gen
    m = Model("marmite_echouee")
    radius, height, tipped = 0.24, 0.3, 74
    lies = [T.translate(0, 0.2, -0.13), T.rotate_x(math.radians(tipped))]
    m.add(kettle(radius, height, v.sides(12)).at(*lies).shaded(g, 0.08), FONTE)
    handle = pieces.curve([(-radius * 0.9, height - 0.02, 0), (-radius * 0.7, height + 0.02, 0.19), (0, height + 0.03, 0.27),
                           (radius * 0.7, height + 0.02, 0.19), (radius * 0.9, height - 0.02, 0)], 4)
    m.add(pieces.sweep(handle, 0.012, sides=4).at(*lies), FER)
    m.add(merge(pieces.rock((0.36, 0.13, 0.3), g, points=14, flat=0.4, sink=0.03).moved(0.02, 0, 0.17),
                pieces.rock((0.62, 0.12, 0.42), g, points=16, flat=0.45, sink=0.04).moved(-0.06, 0, -0.12)).shaded(g, 0.1), SABLE)
    return m


@kit.model("marmite", lods=2, tags=TAGS + ("camp",))
def marmite(v):
    """An iron pot from the wreck under a tripod of branches, to set where the camp fire is (same
    origin). Nodes: 'eau' (the water in it) and 'bouillons' (bubbles and steam): neither when
    empty, the first when full, both when it boils."""
    g = v.gen
    m = Model("marmite")
    apex = np.array((0.0, 1.5, 0.0))
    legs = []
    for k in range(3):
        a = k * TAU / 3 + 0.5
        foot = np.array((0.82 * math.cos(a), 0.0, 0.82 * math.sin(a)))
        out = (apex - foot) / np.linalg.norm(apex - foot)
        legs.append(pieces.sweep([foot, (foot + apex) / 2 + g.uniform(-0.015, 0.015, 3), apex + out * 0.18],
                                 (0.038, 0.032, 0.026), sides=v.sides(7)))
    m.add(merge(*legs).shaded(g, 0.14), POTEAU)
    ties = [pieces.torus(0.055, 0.013, 10, 4).moved(0, apex[1] + dy, 0) for dy in (-0.03, 0.0, 0.03)]
    m.add(merge(*ties), CORDE)
    bottom, height, radius = 0.6, 0.3, 0.24
    pot = kettle(radius, height, v.sides(12))
    m.add(pot.moved(0, bottom, 0).shaded(g, 0.08), FONTE)
    bail = pieces.curve([(-radius * 0.9, bottom + height - 0.02, 0), (-radius * 0.6, bottom + height + 0.17, 0),
                         (0, bottom + height + 0.24, 0), (radius * 0.6, bottom + height + 0.17, 0),
                         (radius * 0.9, bottom + height - 0.02, 0)], 4)
    m.add(pieces.sweep(bail, 0.012, sides=4), FER)
    m.add(pieces.rope((0, bottom + height + 0.24, 0), (0, apex[1] - 0.03, 0), 0.012, segments=2, sides=4), CORDE)
    level = bottom + 0.245
    m.child("eau").add(pieces.cylinder(radius * 0.775, 0.012, v.sides(12)).moved(0, level, 0), EAU_MARMITE)
    boil = m.child("bouillons")
    bubbles = [pieces.icosphere(g.uniform(0.018, 0.034), 0).moved(r * math.cos(a), level + 0.014, r * math.sin(a))
               for r, a in zip(np.sqrt(g.uniform(0, 1, 11)) * radius * 0.66, g.uniform(0, TAU, 11))]
    boil.add(merge(*bubbles), ECUME)
    wisps = []
    for k in range(v.detail(4, 2)):
        a = k * TAU / 4 + 0.3
        t = np.linspace(0, 1, 6)
        path = np.stack((0.09 * math.cos(a) + 0.05 * np.sin(t * 6 + k), level + 0.12 + 0.12 * k % 0.3 + 0.45 * t,
                         0.09 * math.sin(a) + 0.04 * np.cos(t * 5 + k)), axis=1)
        wisps.append(pieces.sweep(path, 0.022 * np.array((0.2, 0.8, 1.0, 0.75, 0.45, 0.05)), sides=5))
    boil.add(merge(*wisps), VAPEUR)
    m.socket("vapeur", T.translate(0, level + 0.15, 0))
    return m


# ---------------------------------------------------------------------- the gourd
def gourd(g, sides: int) -> list:
    """A water gourd: a coconut shell, stopped with a wooden peg, held in a net of rope with a loop to
    carry it. Its bottom on y = 0, 0.29 m tall to the top of the loop: [(mesh, material)]."""
    R, H = 0.082, 0.19
    profile = [(0.0, 0.0), (0.046, 0.007), (0.072, 0.036), (R, 0.086), (0.076, 0.138), (0.052, 0.172),
               (0.022, H), (0.0, H - 0.004)]
    body = pieces.lathe(profile, sides)
    body = body.painted(lambda c, n: (1.12, 1.08, 1.0) if math.sin(math.atan2(c[2], c[0]) * 23 + c[1] * 40) > 0.45
                        else (0.9, 0.9, 0.9))
    eyes = [pieces.icosphere(0.0075, 0).moved(0.031 * math.cos(a), H - 0.013, 0.031 * math.sin(a))
            for a in (0.5, 2.6, 4.6)]
    mouth = pieces.cylinder(0.019, 0.016, 8, top=0.017).moved(0, H - 0.005, 0)
    stopper = pieces.cylinder(0.013, 0.034, 7, top=0.016).moved(0, H + 0.006, 0)

    def on_shell(a: float, i: int):
        r, y = profile[i]
        return ((r + 0.004) * math.cos(a), y, (r + 0.004) * math.sin(a))

    ropes = [pieces.torus(R + 0.003, 0.0055, 18, 4).moved(0, 0.088, 0),
             pieces.torus(0.053, 0.0055, 14, 4).moved(0, 0.171, 0)]
    for k in range(4):                                            # the net under the belt
        a = k * math.pi / 2 + 0.25
        ropes.append(pieces.sweep([on_shell(a, 1), on_shell(a, 2), on_shell(a, 3), on_shell(a, 4), on_shell(a, 5)],
                                  0.0045, sides=4))
    loop = pieces.curve([(-0.055, 0.17, 0), (-0.046, 0.235, 0), (0.0, 0.29, 0), (0.046, 0.235, 0), (0.055, 0.17, 0)], 4)
    ropes.append(pieces.sweep(loop, 0.0065, sides=5))
    return [(merge(body, mouth).shaded(g, 0.14), NOIX), (merge(*eyes).painted((0.4, 0.4, 0.4)), NOIX),
            (stopper.shaded(g, 0.1), PLANCHE_CLAIRE), (merge(*ropes).shaded(g, 0.1), CORDE)]


@kit.model("gourde", ground=0.01, tags=TAGS + ("ressource",))
def gourde(v):
    """The water gourd standing: a coconut shell in a net of rope."""
    m = Model("gourde")
    put(m.root, gourd(v.gen, v.sides(12)))
    return m


@kit.model("gourde_vue", ground=None, tags=TAGS + ("outil", "vue_fps"))
def gourde_vue(v):
    """The gourd in the player's left hand, seen in first person (nodes 'outil' and 'main'), its origin
    in the middle of the shell (socket_grip)."""
    g = v.gen
    m = Model("gourde_vue")
    put(m.child("outil"), gourd(g, v.sides(14)), T.translate(0, -0.09, 0))
    left = T.scale(-1, 1, 1)
    put(m.child("main"), [(mesh.transformed(left), material) for mesh, material in hand(g, 0.101, -0.012, thumb_to=68)])
    m.socket("grip", T.identity())
    return m


# ---------------------------------------------------------------------- the heaps of the reserves
@kit.model("tas_pierres", variants=3, ground=0.05, tags=TAGS + ("ressource",))
def tas_pierres(v):
    """Stones gathered for building, in three sizes: a (small), b, c (large)."""
    m = Model("tas_pierres")
    count, radius = ((6, 0.36), (16, 0.55), (34, 0.8))[v.index]
    heap_into(m, v.gen, count, radius)
    return m


@kit.model("tas_planches", variants=3, tags=TAGS + ("ressource",))
def tas_planches(v):
    """Planks from the wreck, stacked on two battens, in three sizes: a (small), b, c (large)."""
    g = v.gen
    m = Model("tas_planches")
    layers, across = ((2, 3), (4, 4), (6, 5))[v.index]
    battens = [pieces.beam((x, 0.04, -across * 0.14), (x, 0.04, across * 0.14), 0.09, 0.08) for x in (-0.65, 0.65)]
    m.add(merge(*battens).shaded(g, 0.1), PLANCHE_SOMBRE)
    pale, brown = [], []
    for layer in range(layers):
        count = across - (1 if layer == layers - 1 else 0)
        for k in range(count):
            board = pieces.plank(g.uniform(1.7, 2.05), 0.24, 0.055, g, wobble=0.03)
            z = (k - (across - 1) / 2) * 0.265 + g.uniform(-0.015, 0.015)
            board = board.at(T.translate(g.uniform(-0.1, 0.1), 0.08 + layer * 0.064, z),
                             T.rotate_y(g.uniform(-0.035, 0.035))).shaded(g, 0.13)
            (pale if (layer + k) % 3 else brown).append(board)
    m.add(merge(*pale), PLANCHE_CLAIRE)
    m.add(merge(*brown), PLANCHE)
    return m
