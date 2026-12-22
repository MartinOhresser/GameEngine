"""The architecture of the later ages: stones in relief, rows of tiles, windows with shutters, arches,
columns, awnings. Everything is built facing +z, at the origin, and placed with Build.at()."""

from __future__ import annotations

import math
from contextlib import contextmanager

import numpy as np

from common import CORDE, M, PLANCHE, PLANCHE_SOMBRE, Model, T, lin, merge, pieces

# ---------------------------------------------------------------------- materials
TAILLE = M("pierre_taillee", 0xB9AC93, 0.9)          # dressed stone
MORTIER = M("mortier", 0x8C8270, 0.95)
SOUBASSEMENT = M("pierre_sombre", 0x6A645C, 0.9)
MARBRE = M("marbre", 0xD9D3C6, 0.55)
ENDUIT = M("enduit", 0xEADFC8, 0.9, tint=True)
ENDUIT_OCRE = M("enduit_ocre", 0xD9A96A, 0.9, tint=True)
ENDUIT_ROSE = M("enduit_rose", 0xD99E8A, 0.9, tint=True)
ENDUIT_BLEU = M("enduit_bleu", 0xA9C2C4, 0.9, tint=True)
BOISERIE = M("colombage", 0x4E3524, 0.85)
TUILE = M("tuile", 0xB35E3C, 0.8, tint=True)
ARDOISE = M("ardoise", 0x59667A, 0.7)
VOLET = M("volet", 0x3F6E6A, 0.75, tint=True)
PORTE = M("porte", 0x5A3A26, 0.75, tint=True)
VITRE = M("vitre", 0x49627C, 0.12, 0.45)
LUMIERE = M("lumiere_fenetre", 0x110800, 0.6, emissive=0xFFA24A, emissive_strength=3.0)
LAMPE = M("lumiere_lampe", 0x110800, 0.6, emissive=0xFFC070, emissive_strength=5.0)
NOIR = M("fer_noir", 0x2B2622, 0.5, 0.6)
OR = M("or", 0xE6AE34, 0.45, 0.9)
ARGENT = M("argent", 0xC2C8D0, 0.45, 0.9)
BRONZE = M("bronze", 0x8A5E30, 0.6, 0.6)
TOILE = M("toile_peinte", 0xFFFFFF, 0.9, double_sided=True)     # coloured per vertex
DRAPEAU = M("drapeau", 0xB8402E, 0.85, double_sided=True, tint=True)
PAVE = M("pave", 0x8F877C, 0.8)
EAU = M("eau", 0x3C7C88, 0.08)
BRIQUE = M("brique", 0x9E4A36, 0.9)


class Build:
    """Gathers the pieces of a building by material (and by node), at the current placement."""

    def __init__(self, name: str, gen, lod: int = 0, sink: float = 0.0):
        """sink lowers everything placed, for what stands on something above the ground."""
        self.model = Model(name)
        self.gen = gen
        self.close = lod == 0
        self._at = [T.translate(0, -sink, 0)]
        self._nodes: dict = {}

    @contextmanager
    def at(self, *ms):
        self._at.append(T.compose(self._at[-1], *ms))
        try:
            yield self
        finally:
            self._at.pop()

    @property
    def here(self):
        return self._at[-1]

    def add(self, material, *meshes, node: str = "") -> None:
        meshes = [m for m in meshes if m is not None]
        if meshes:
            self._nodes.setdefault(node, {}).setdefault(material, []).extend(m.transformed(self.here) for m in meshes)

    def lit(self, *meshes) -> None:
        """A lit pane: in the node 'lumieres', shown at night."""
        self.add(LUMIERE, *meshes, node="lumieres")

    def socket(self, name: str, *at) -> None:
        self.model.socket(name, T.compose(self.here, *at))

    def done(self, pivots: dict | None = None) -> Model:
        """The model; pivots places the origin of named nodes (for those that move)."""
        for name, groups in self._nodes.items():
            pivot = (pivots or {}).get(name)
            back = T.identity() if pivot is None else T.translate(*[-v for v in pivot])
            node = self.model.root if not name else self.model.child(name, *([] if pivot is None else [T.translate(*pivot)]))
            for material, meshes in groups.items():
                node.add(merge(*meshes).transformed(back), material)
        return self.model


def tones(mesh, gen, amount: float = 0.14):
    return mesh.shaded(gen, amount)


# ---------------------------------------------------------------------- walls
def masonry(b: Build, width: float, height: float, openings=(), block: float = 0.62, course: float = 0.31,
            depth: float = 0.07, material=TAILLE, y0: float = 0.0) -> None:
    """Stones standing out of the plane z = 0 (x centred), in courses with staggered joints; openings
    (x0, x1, y0, y1) stay bare. The wall behind (the mortar) is the caller's."""
    if not b.close:
        return
    g = b.gen
    rows = max(1, int(round(height / course)))
    h = height / rows
    stones = []
    for r in range(rows):
        lo, hi = y0 + r * h, y0 + (r + 1) * h
        x = -width / 2
        first = block * (0.5 if r % 2 else 1.0)
        while x < width / 2 - 0.02:
            w = first if x == -width / 2 else block * g.uniform(0.8, 1.2)
            end = min(width / 2, x + w)
            if width / 2 - end < block * 0.3:
                end = width / 2
            spans = [(x, end)]
            for ox0, ox1, oy0, oy1 in openings:
                if hi > oy0 + 0.02 and lo < oy1 - 0.02:
                    cut = []
                    for a, c in spans:
                        if ox0 > a:
                            cut.append((a, min(c, ox0)))
                        if ox1 < c:
                            cut.append((max(a, ox1), c))
                    spans = [(a, c) for a, c in cut if c - a > 0.07]
            for a, c in spans:
                d = depth * g.uniform(0.6, 1.25)
                stones.append(pieces.box(c - a - 0.022, h - 0.022, d).moved((a + c) / 2, lo + 0.011, d / 2 - 0.012))
            x = end
    b.add(material, *[tones(s, g, 0.16) for s in stones])


def walls(b: Build, w: float, d: float, h: float, material, stone: bool = False, openings: dict | None = None,
          block: float = 0.62, course: float = 0.31) -> None:
    """A w by d block of height h on y = 0: plain (render) or faced with stones on its four sides.
    openings: {"front" | "back" | "left" | "right": [(x0, x1, y0, y1)]} seen from outside."""
    if not stone:
        b.add(material, tones(pieces.box(w, h, d, bevel=0.03), b.gen, 0.05))
        return
    b.add(MORTIER if b.close else material, pieces.box(w, h, d))
    openings = openings or {}
    for side, span, turn, out in (("front", w, 0.0, d / 2), ("right", d, math.pi / 2, w / 2),
                                  ("back", w, math.pi, d / 2), ("left", d, -math.pi / 2, w / 2)):
        with b.at(T.rotate_y(turn), T.translate(0, 0, out)):
            masonry(b, span, h, openings.get(side, ()), material=material, block=block, course=course)


def cornice(b: Build, w: float, d: float, y: float, material=TAILLE, h: float = 0.14, out: float = 0.12) -> None:
    b.add(material, tones(pieces.box(w + 2 * out, h, d + 2 * out, bevel=h * 0.3), b.gen, 0.06).moved(0, y, 0))
    if b.close:
        b.add(material, pieces.box(w + out, h * 0.6, d + out).moved(0, y - h * 0.55, 0))


def quoins(b: Build, w: float, d: float, y: float, h: float, material=TAILLE) -> None:
    """Dressed corner stones, long and short in turn."""
    n = max(2, int(h / 0.34))
    stones = []
    for sx in (-1, 1):
        for sz in (-1, 1):
            for k in range(n):
                long = 0.5 if k % 2 else 0.3
                short = 0.3 if k % 2 else 0.5
                stones.append(pieces.box(long, h / n - 0.025, short)
                              .moved(sx * (w / 2 - long / 2 + 0.07), y + k * h / n, sz * (d / 2 - short / 2 + 0.07)))
    b.add(material, *[tones(s, b.gen, 0.1) for s in stones])


# ---------------------------------------------------------------------- openings
def upright(outline, depth: float, z: float = 0.0):
    """A prism from an outline [(x, y)] drawn on the wall, standing out from z to z + depth."""
    return pieces.extrude(outline, depth).at(T.translate(0, 0, z + depth), T.rotate_x(-math.pi / 2))


def arch_outline(w: float, h: float, segments: int = 8) -> list:
    """A doorway: straight sides, a round head; w wide and h high in all, standing on y = 0."""
    r = w / 2
    pts = [(-r, 0.0), (r, 0.0)]
    pts += [(r * math.cos(a), h - r + r * math.sin(a)) for a in np.linspace(0, math.pi, segments + 1)]
    return pts


def voussoirs(b: Build, x: float, y: float, r: float, thick: float, depth: float, z: float = 0.0, n: int = 9,
              material=TAILLE) -> None:
    """The stones of a round arch of inner radius r springing at height y."""
    stones = []
    for k in range(n):
        a0, a1 = math.pi * k / n + 0.012, math.pi * (k + 1) / n - 0.012
        out = thick * (1.3 if k == n // 2 else 1.0)
        pts = [(x + rr * math.cos(a), y + rr * math.sin(a), zz) for a in (a0, a1)
               for rr in (r, r + out) for zz in (z, z + depth * (1.25 if k == n // 2 else 1.0))]
        stones.append(tones(pieces.hull(pts), b.gen, 0.12))
    b.add(material, *stones)


def window(b: Build, x: float, y: float, w: float, h: float, shutters=None, arched: bool = False,
           frame=BOISERIE, stone: bool = True, flowers: bool = False) -> None:
    """A window on the wall z = 0, its sill at height y: dark glass, the lit pane of the night, a
    frame, a stone sill and head, shutters in the material given, a box of flowers."""
    g = b.gen
    if arched:
        b.add(VITRE, upright([(x + px, y + py) for px, py in arch_outline(w, h)], 0.035))
        b.lit(upright([(x + px * 0.9, y + 0.04 + py * 0.92) for px, py in arch_outline(w, h)], 0.01, 0.038))
        voussoirs(b, x, y + h - w / 2, w / 2, 0.14, 0.15, n=7)
        side_h = h - w / 2
    else:
        b.add(VITRE, pieces.box(w, h, 0.035).moved(x, y, 0.018))
        b.lit(pieces.box(w * 0.9, h * 0.9, 0.01).moved(x, y + h * 0.05, 0.043))
        side_h = h
        b.add(TAILLE if stone else frame, pieces.box(w + 0.3, 0.14, 0.17).moved(x, y + h, 0.075))
    b.add(TAILLE if stone else frame, pieces.box(w + 0.26, 0.09, 0.2).moved(x, y - 0.09, 0.09))
    jambs = [pieces.box(0.07, side_h, 0.11).moved(x + s * (w / 2 + 0.02), y, 0.055) for s in (-1, 1)]
    if not arched:
        jambs.append(pieces.box(w + 0.11, 0.06, 0.11).moved(x, y + h - 0.06, 0.055))
    b.add(frame, *jambs)
    if b.close:
        b.add(frame, pieces.box(0.04, h - (0.12 if arched else 0.0), 0.05).moved(x, y, 0.05),
              pieces.box(w, 0.04, 0.05).moved(x, y + side_h * 0.55, 0.05))
    if shutters is not None:
        leaf = w / 2
        for s in (-1, 1):
            cx = x + s * (w / 2 + 0.1 + leaf / 2)
            b.add(shutters, tones(pieces.box(leaf, side_h, 0.05), g, 0.08).moved(cx, y, 0.1))
            if b.close:
                b.add(shutters, *[pieces.box(leaf * 0.86, 0.06, 0.03).moved(cx, y + side_h * f, 0.135)
                                  for f in (0.14, 0.5, 0.82)])
    if flowers and b.close:
        b.add(PLANCHE, pieces.box(w + 0.1, 0.17, 0.2, bevel=0.02).moved(x, y - 0.28, 0.2))
        leaves = [pieces.icosphere(0.095, 0).moved(x + dx, y - 0.1, 0.2) for dx in np.linspace(-w / 2 + 0.06, w / 2 - 0.06, 5)]
        b.add(M("feuillage", 0x4C7C3A, 0.8, tint=True), *[tones(leaf_, g, 0.25) for leaf_ in leaves])
        blooms = [pieces.icosphere(0.035, 0).moved(x + g.uniform(-w / 2, w / 2), y - g.uniform(0.0, 0.08), 0.2 + g.uniform(0.04, 0.1))
                  for _ in range(6)]
        b.add(M("fleur", 0xD8485A, 0.7, tint=True), *blooms)


def door(b: Build, x: float, w: float, h: float, arched: bool = True, material=PORTE, y: float = 0.0,
         double: bool = False, step: bool = True) -> None:
    """A plank door with iron hinges on the wall z = 0, framed in stone."""
    g = b.gen
    with b.at(T.translate(x, y, 0)):
        if arched:
            b.add(material, tones(upright(arch_outline(w, h), 0.06), g, 0.08))
            voussoirs(b, 0.0, h - w / 2, w / 2, 0.19, 0.18, n=9)
        else:
            b.add(material, tones(pieces.box(w, h, 0.06).moved(0, 0, 0.03), g, 0.08))
            b.add(TAILLE, pieces.box(w + 0.45, 0.22, 0.2, bevel=0.03).moved(0, h, 0.09))
        tall = h - w / 2 if arched else h
        b.add(TAILLE, *[tones(pieces.box(0.19, tall, 0.17, bevel=0.025), g, 0.1).moved(s * (w / 2 + 0.095), 0, 0.08)
                        for s in (-1, 1)])
        if b.close:
            n = max(3, int(w / 0.2))
            boards = [pieces.box(w / n - 0.02, tall - 0.02, 0.025).moved(-w / 2 + (k + 0.5) * w / n, 0, 0.07) for k in range(n)]
            b.add(material, *[tones(bd, g, 0.14) for bd in boards])
            bands = [pieces.box(w * (0.44 if double else 0.86), 0.06, 0.02)
                     .moved(s * w * 0.26 if double else 0.0, f * tall, 0.09)
                     for f in (0.2, 0.75) for s in ((-1, 1) if double else (1,))]
            knobs = [pieces.torus(0.055, 0.012, 10, 4).at(T.translate(sx, tall * 0.5, 0.1), T.rotate_x(math.pi / 2))
                     for sx in ((-0.09, 0.09) if double else (w * 0.28,))]
            b.add(NOIR, *bands, *knobs)
            if double:
                b.add(NOIR, pieces.box(0.03, tall, 0.02).moved(0, 0, 0.092))
        if step:
            b.add(SOUBASSEMENT, tones(pieces.box(w + 0.6, 0.16, 0.45, bevel=0.03), g, 0.1).moved(0, -0.16, 0.2))


# ---------------------------------------------------------------------- roofs
def _rectangle(hx: float, hz: float, y: float, nx: int, nz: int) -> np.ndarray:
    """A ring of points around a rectangle, nx per long side and nz per short one."""
    pts = [(hx, y, hz - 2 * hz * k / nz) for k in range(nz)]
    pts += [(hx - 2 * hx * k / nx, y, -hz) for k in range(nx)]
    pts += [(-hx, y, -hz + 2 * hz * k / nz) for k in range(nz)]
    pts += [(-hx + 2 * hx * k / nx, y, hz) for k in range(nx)]
    return np.array(pts, dtype=float)


def tiled_roof(b: Build, material, bottom, top, rise: float, y: float = 0.0, row: float = 0.36, tile: float = 0.5,
               lip: float = 0.06) -> None:
    """A roof of rows of tiles from the eaves (half sizes bottom = (hx, hz), at height y) to top
    (half sizes, rise higher): each row steps out over the one below, each tile has its own shade."""
    (bx, bz), (tx, tz) = bottom, top
    length = math.hypot(max(bx - tx, bz - tz), rise)
    rows = max(2, int(length / row)) if b.close else 1
    nx = max(1, int(2 * bx / tile)) if b.close else 1
    nz = max(1, int(2 * bz / tile)) if b.close else 1
    step = lip if b.close else 0.0
    rings = []
    for k in range(rows + 1):
        t = k / rows
        hx, hz, h = bx + (tx - bx) * t, bz + (tz - bz) * t, y + rise * t
        if k:
            rings.append(_rectangle(hx, hz, h, nx, nz))
        if k < rows:
            rings.append(_rectangle(hx, hz, h + step, nx, nz))
    rings.insert(0, _rectangle(bx - 0.03, bz - 0.03, y - 0.07, nx, nz))
    mesh = pieces.loft(rings, True, True)
    mesh = mesh.painted(lambda c, n: (1, 1, 1) if int((c[1] - y + 10) / (rise / rows + 1e-6)) % 2 else (0.9, 0.89, 0.88))
    b.add(material, tones(mesh, b.gen, 0.17))


def gable_roof(b: Build, material, w: float, d: float, rise: float, y: float, wall, overhang: float = 0.4,
               end: float = 0.18) -> None:
    """A tiled roof with its ridge along x over walls w by d whose top is at y, with the two gable
    walls (in the material given), their barge boards and the ridge tiles."""
    hx, hz = w / 2 + end, d / 2 + overhang
    total = rise * hz / (d / 2)
    low = y + rise - total
    tiled_roof(b, material, (hx, hz), (hx, 0.05), total, low)
    face = hx + 0.015
    for s in (-1, 1):
        with b.at(T.translate(s * face, 0, 0)):
            b.add(wall, tones(pieces.section([(-d / 2, y - 0.02), (d / 2, y - 0.02), (0.0, y + rise - 0.12)], 0.05), b.gen, 0.05))
            for z in (-1, 1):
                b.add(BOISERIE, pieces.beam((s * 0.05, low + 0.02, z * hz), (s * 0.05, low + total + 0.1, 0.0), 0.13, 0.07,
                                            up=(s, 0, 0)))
    ridge = [pieces.sweep([(x0, low + total + 0.07, 0), (x1 - 0.02, low + total + 0.09, 0)], 0.1, sides=6)
             for x0, x1 in zip(np.linspace(-hx, hx, 9)[:-1], np.linspace(-hx, hx, 9)[1:])]
    b.add(material, *[tones(r, b.gen, 0.2) for r in ridge])


def hip_roof(b: Build, material, w: float, d: float, rise: float, y: float, overhang: float = 0.45) -> None:
    """A tiled hip roof over walls w by d (w >= d) whose top is at y."""
    hx, hz = w / 2 + overhang, d / 2 + overhang
    ridge = max(0.05, hx - hz)
    tiled_roof(b, material, (hx, hz), (ridge, 0.05), rise, y)
    b.add(material, tones(pieces.beam((-ridge - 0.05, y + rise + 0.05, 0), (ridge + 0.05, y + rise + 0.05, 0), 0.18, sides=6), b.gen, 0.15))


def chimney(b: Build, x: float, z: float, y: float, h: float, w: float = 0.6, material=BRIQUE, smoke: bool = True) -> None:
    core = pieces.box(w, h, w * 0.85).moved(x, y, z)
    b.add(material, tones(core, b.gen, 0.14))
    if b.close:
        rows = [pieces.box(w + 0.02, 0.025, w * 0.85 + 0.02).moved(x, y + h * f, z) for f in np.linspace(0.45, 0.85, 4)]
        b.add(MORTIER, *rows)
    b.add(SOUBASSEMENT, pieces.box(w + 0.16, 0.13, w * 0.85 + 0.16, bevel=0.03).moved(x, y + h, z))
    b.add(TUILE, *[pieces.cylinder(0.09, 0.26, 7, top=0.075).moved(x + s * w * 0.22, y + h + 0.13, z) for s in (-1, 1)])
    if smoke:
        b.socket("fumee", T.translate(x, y + h + 0.45, z))


# ---------------------------------------------------------------------- classical and street pieces
def column(b: Build, x: float, z: float, y: float, h: float, r: float = 0.24, material=MARBRE) -> None:
    sides = 12 if b.close else 7
    shaft = pieces.lathe([(r * 1.35, 0.0), (r * 1.35, 0.12), (r * 1.12, 0.2), (r, 0.3), (r * 0.98, h * 0.4),
                          (r * 0.82, h - 0.3), (r * 1.05, h - 0.2), (r * 1.3, h - 0.12)], sides)
    if b.close:
        shaft = shaft.painted(lambda c, n: (1, 1, 1) if int((math.atan2(c[2], c[0]) + 4) * sides / math.tau) % 2
                              else (0.9, 0.9, 0.9))
    b.add(material, shaft.moved(x, y, z))
    b.add(material, pieces.box(r * 2.9, 0.12, r * 2.9, bevel=0.02).moved(x, y + h - 0.12, z))


def balustrade(b: Build, a, c, material=MARBRE, height: float = 0.75) -> None:
    """Balusters and a rail between two points of the floor."""
    a, c = np.array(a, float), np.array(c, float)
    n = max(2, int(np.linalg.norm(c - a) / (0.4 if b.close else 1.2)))
    post = [(0.05, 0.0), (0.078, 0.24), (0.038, 0.5), (0.055, height - 0.08)]
    b.add(material, *[pieces.lathe(post, 5 if b.close else 4).moved(*(a + (c - a) * (k + 0.5) / n)) for k in range(n)])
    b.add(material, pieces.beam(a + (0, height, 0), c + (0, height, 0), 0.15, 0.1, up=(0, 1, 0)))
    b.add(material, *[pieces.box(0.19, height + 0.1, 0.19, bevel=0.02).moved(*p) for p in (a, c)])


def stairs(b: Build, width: float, rise: float, steps: int, tread: float = 0.34, material=TAILLE) -> None:
    """Steps going up towards -z, the top one ending at z = 0."""
    stone = [pieces.box(width, rise * (k + 1) / steps, tread, bevel=0.025)
             .moved(0, 0, tread * (steps - k - 0.5)) for k in range(steps)]
    b.add(material, *[tones(s, b.gen, 0.08) for s in stone])


def flag(b: Build, x: float, y: float, z: float, pole: float = 1.8, size=(1.3, 0.8)) -> None:
    b.add(BOISERIE, pieces.beam((x, y, z), (x, y + pole, z), 0.07, sides=6))
    b.add(OR, pieces.icosphere(0.075, 1).moved(x, y + pole + 0.05, z))
    cloth = pieces.sail(size[0], size[1], belly=0.16, cols=6, rows=3, gen=b.gen)
    b.add(DRAPEAU, cloth.moved(x + size[0] / 2 + 0.03, y + pole - size[1] - 0.04, z), node="drapeau")


def awning(b: Build, width: float, depth: float, y: float, colors, drop: float = 0.45, stripe: float = 0.34) -> None:
    """A striped cloth awning out of the wall z = 0, with a scalloped edge."""
    n = max(2, int(width / stripe))
    w = width / n
    for k in range(n):
        x0, x1 = -width / 2 + k * w, -width / 2 + (k + 1) * w
        tone = lin(colors[k % len(colors)])
        roof = pieces.hull([(x0, y, 0.0), (x1, y, 0.0), (x0, y - drop, depth), (x1, y - drop, depth),
                            (x0, y + 0.03, 0.0), (x1, y + 0.03, 0.0), (x0, y - drop + 0.03, depth), (x1, y - drop + 0.03, depth)])
        flap = upright([(x0, y - drop + 0.03), (x0, y - drop - 0.14), ((x0 + x1) / 2, y - drop - 0.24),
                        (x1, y - drop - 0.14), (x1, y - drop + 0.03)], 0.02, depth)
        b.add(TOILE, roof.painted(tone), flap.painted(tone))
    b.add(BOISERIE, pieces.beam((-width / 2, y - drop, depth), (width / 2, y - drop, depth), 0.05, sides=5))


def hanging_sign(b: Build, x: float, y: float, emblem, material=OR) -> None:
    """A board hanging from an iron bracket out of the wall z = 0; emblem is a mesh in the x-y plane
    around the origin, shown on both faces."""
    b.add(NOIR, pieces.beam((x, y, 0.0), (x, y, 0.95), 0.05), pieces.beam((x, y - 0.4, 0.02), (x, y, 0.55), 0.035),
          *[pieces.beam((x, y - 0.14, z), (x, y, z), 0.02) for z in (0.28, 0.84)])
    with b.at(T.translate(x, y - 0.46, 0.56), T.rotate_y(math.pi / 2)):
        b.add(BOISERIE, pieces.box(0.7, 0.62, 0.06, bevel=0.015).moved(0, -0.31, 0))
        for turn in (0.0, math.pi):
            b.add(material, emblem.at(T.rotate_y(turn), T.translate(0, 0, 0.055)))


def disc(r: float, thick: float = 0.03, sides: int = 16):
    """A disc in the x-y plane (a coin, a dial)."""
    return pieces.cylinder(r, thick, sides).at(T.translate(0, 0, -thick / 2), T.rotate_x(math.pi / 2))


def lantern(b: Build, x: float, y: float, z: float) -> None:
    """A wall lantern: its light in the node 'lumiere'."""
    b.add(NOIR, pieces.beam((x, y + 0.34, z - 0.22), (x, y + 0.34, z), 0.03),
          pieces.cone(0.15, 0.12, 4, start=math.pi / 4).moved(x, y + 0.24, z), pieces.box(0.2, 0.03, 0.2).moved(x, y - 0.02, z),
          *[pieces.box(0.02, 0.26, 0.02).moved(x + sx * 0.09, y, z + sz * 0.09) for sx in (-1, 1) for sz in (-1, 1)])
    b.add(LAMPE, pieces.box(0.14, 0.2, 0.14).moved(x, y + 0.02, z), node="lumiere")


def sack(b: Build, x: float, y: float, z: float, s: float = 1.0, content=None) -> None:
    """A sack standing open (content: a material heaped in it) or tied."""
    g = b.gen
    body = pieces.lathe([(0.17 * s, 0.0), (0.27 * s, 0.12 * s), (0.25 * s, 0.34 * s), (0.15 * s, 0.48 * s), (0.19 * s, 0.56 * s)], 9)
    b.add(CORDE, tones(body.jittered(0.015 * s, g), g, 0.12).moved(x, y, z))
    if content is None:
        b.add(PLANCHE_SOMBRE, pieces.torus(0.155 * s, 0.022 * s, 9, 4).moved(x, y + 0.48 * s, z))
    else:
        b.add(content, tones(pieces.lathe([(0.18 * s, 0.0), (0.12 * s, 0.08 * s), (0.0, 0.14 * s)], 9).jittered(0.012, g), g, 0.2)
              .moved(x, y + 0.53 * s, z))


def coins(b: Build, x: float, y: float, z: float, stacks: int = 6, spread: float = 0.22, material=OR) -> None:
    """Stacks of coins and a few loose ones."""
    g = b.gen
    for _ in range(stacks):
        dx, dz = g.uniform(-spread, spread, 2)
        n = int(g.integers(2, 9))
        b.add(material, *[pieces.cylinder(0.045, 0.012, 7).moved(x + dx + g.uniform(-0.006, 0.006), y + k * 0.013, z + dz)
                          for k in range(n)])
    b.add(material, *[pieces.cylinder(0.045, 0.012, 7).moved(x + g.uniform(-spread, spread) * 1.4, y, z + g.uniform(-spread, spread) * 1.4)
                      for _ in range(stacks * 2)])


def iron_ring(x: float, y: float, z: float, r: float = 0.1):
    return pieces.torus(r, r * 0.2, 10, 4).at(T.translate(x, y, z), T.rotate_x(math.pi / 2))
