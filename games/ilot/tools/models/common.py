"""Shared pieces of the Ilot kits: the palette (materials of every age) and helpers that several
models use (palms, thatch, plank walls, fish). The colours follow docs/ilot/concept."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))

from modelkit import Kit, Material, Mesh, Model, T, merge, noise, pieces  # noqa: E402,F401

OUT = ROOT / "games" / "ilot" / "models"
kit = Kit("ilot", OUT)

TAU = 2 * math.pi


# ---------------------------------------------------------------------- palette
def M(name, color, r=0.85, m=0.0, **kw) -> Material:
    return Material(name, color, roughness=r, metallic=m, **kw)


# Wood, from fresh to weathered.
PLANCHE = M("planche", 0x7A5E44, 0.8)
PLANCHE_CLAIRE = M("planche_claire", 0x9A7C5C, 0.8)
PLANCHE_SOMBRE = M("planche_sombre", 0x4D3D30, 0.85)
MEMBRURE = M("membrure", 0x5E4936, 0.85)
BOIS_FLOTTE = M("bois_flotte", 0xB0A28C, 0.9)
BUCHE = M("buche", 0x6A5644, 0.9)
CHARBON = M("charbon", 0x2E2724, 0.95)
CENDRE = M("cendre", 0x5A524C, 1.0)
ECORCE = M("ecorce", 0x5A4030, 0.9)
POTEAU = M("poteau", 0x6E5840, 0.85)
# Plants.
STIPE = M("stipe", 0x8A7660, 0.9)                     # palm trunk
PALME = M("palme", 0x4F8A3A, 0.75, double_sided=True, tint=True)
PALME_SECHE = M("palme_seche", 0x9C8252, 0.85, double_sided=True)
FEUILLAGE = M("feuillage", 0x4C7C3A, 0.8, tint=True)
FEUILLAGE_SOMBRE = M("feuillage_sombre", 0x3A6A30, 0.8, tint=True)
HERBE = M("herbe", 0x8FA04E, 0.8, double_sided=True, tint=True)
FOUGERE = M("fougere", 0x5E8F3C, 0.75, double_sided=True, tint=True)
CHAUME = M("chaume", 0xB8965A, 0.95)
CHAUME_PALME = M("chaume_palme", 0x9A8A50, 0.9, double_sided=True)
NOIX = M("noix", 0x5A4028, 0.75)
NOIX_VERTE = M("noix_verte", 0x7E8C3A, 0.6)
# Stone and the shore.
PIERRE = M("pierre", 0x8A8277, 0.9)
PIERRE_SOMBRE = M("pierre_sombre", 0x6A645C, 0.9)
GALET = M("galet", 0x9C948A, 0.7)
COQUILLE = M("coquille", 0xF0E2D2, 0.45)
COQUILLE_ROSE = M("coquille_rose", 0xE8B4A0, 0.4)
NACRE = M("nacre", 0xF4D8C8, 0.25, 0.3)
# Cloth, rope, iron.
CORDE = M("corde", 0xC7B08A, 0.95)
VOILE = M("voile", 0xE3D8C2, 0.9, double_sided=True)
VOILE_SALE = M("voile_sale", 0xCFC2A6, 0.92, double_sided=True)
FER = M("fer", 0x5A5652, 0.45, 0.7)
ROUILLE = M("rouille", 0x7A4A32, 0.8, 0.3)
# Light.
FLAMME = M("flamme", 0x1A0800, 0.6, emissive=0xFF7A20, emissive_strength=8.0)
FLAMME_COEUR = M("flamme_coeur", 0x221000, 0.6, emissive=0xFFC050, emissive_strength=12.0)
BRAISE = M("braise", 0x200800, 0.8, emissive=0xFF5A18, emissive_strength=3.0)
# Fish.
OEIL = M("oeil", 0x101010, 0.2)


# ---------------------------------------------------------------------- helpers
def lin(color) -> tuple[float, float, float]:
    """A colour as a COLOR_0 multiplier: COLOR_0 is linear, the palette is sRGB."""
    from modelkit.model import srgb, to_linear
    return tuple(to_linear(c) for c in srgb(color)[:3])


def shade(mesh: Mesh, gen, amount: float = 0.12) -> Mesh:
    return mesh.shaded(gen, amount)


def rings_paint(mesh: Mesh, step: float, dark: float = 0.82, axis: int = 1) -> Mesh:
    """Alternates light and dark bands of height step (palm rings, plank rows)."""
    return mesh.painted(lambda c, n: (1, 1, 1) if int(math.floor(c[axis] / step)) % 2 == 0 else (dark,) * 3)


def palm_trunk(gen, height: float, lean: float, radius: float, sides: int, segments: int, turn: float = 0.0):
    """A curved, ringed palm trunk; returns the mesh and the top point and direction."""
    t = np.linspace(0, 1, segments + 1)
    wob = gen.normal(scale=0.08, size=2)
    x = lean * t ** 2 + wob[0] * np.sin(t * math.pi) * height * 0.05
    z = wob[1] * np.sin(t * math.pi) * height * 0.05
    path = np.stack((x, height * t, z), axis=1)
    r = radius * (1 + 0.7 * np.exp(-t * 14)) * (1 - 0.3 * t)
    r = r * np.where(np.arange(len(t)) % 2 == 0, 1.05, 0.95)
    trunk = pieces.sweep(path, r, sides=sides, caps=True, start=gen.uniform(0, 1))
    trunk = trunk.displaced(lambda v: np.where(v[:, 1:2] < 0, v * (1, 0, 1), v))
    trunk = rings_paint(trunk, height / segments, 0.78).shaded(gen, 0.08)
    top = path[-1]
    d = path[-1] - path[-2]
    rot = T.rotate_y(turn)
    return trunk.transformed(rot), T.apply(rot, top[None])[0], T.apply(rot, d[None])[0] - T.apply(rot, np.zeros((1, 3)))[0]


def palm_crown(gen, top, count: int, length: float, segments: int, dead: int = 1, droop: float = 0.45):
    """Fronds around a top point: most arching out and drooping, a few younger ones rising, and dead
    ones hanging under the crown. droop is relative to the frond's length. Returns (green, dry)."""
    green, dry = [], []
    az0 = gen.uniform(0, TAU)
    total = count + dead
    for k in range(total):
        is_dead = k >= count
        az = az0 + (k if not is_dead else k + 0.5) * TAU / (count if not is_dead else max(dead, 1)) + gen.uniform(-0.2, 0.2)
        young = not is_dead and k % 4 == 0
        L = length * gen.uniform(0.85, 1.1) * (0.7 if young else 1.0) * (0.8 if is_dead else 1.0)
        if is_dead:
            pitch, rise, dr = -0.75 - gen.uniform(0, 0.3), 0.0, 0.25
        elif young:
            pitch, rise, dr = gen.uniform(0.7, 1.0), 0.15, droop * 0.5
        else:
            pitch, rise, dr = gen.uniform(0.15, 0.5), 0.25, droop * gen.uniform(0.85, 1.2)
        f = pieces.frond(L, L * 0.3, droop=dr * L, segments=segments, gen=gen, rise=rise * L, fold=0.45,
                         rachis=0.035)
        f = f.at(T.translate(*top), T.rotate_y(az), T.rotate_z(pitch))
        (dry if is_dead else green).append(f.shaded(gen, 0.15))
    return merge(*green), merge(*dry) if dry else None


def plank_wall(gen, width: float, height: float, board: float = 0.22, thickness: float = 0.05,
               openings=(), shades=(1.0, 0.9, 0.95, 0.85)) -> Mesh:
    """A wall of horizontal boards in the x-y plane (x centred, from y = 0), its outside facing +z.
    openings: (x0, x1, y0, y1) rectangles left open (doors, windows)."""
    boards = []
    rows = max(1, int(round(height / board)))
    h = height / rows
    for r in range(rows):
        y0, y1 = r * h, (r + 1) * h
        cuts = [(-width / 2, width / 2)]
        for ox0, ox1, oy0, oy1 in openings:
            if y1 > oy0 + 1e-6 and y0 < oy1 - 1e-6:
                nxt = []
                for a, b in cuts:
                    if ox0 > a:
                        nxt.append((a, min(b, ox0)))
                    if ox1 < b:
                        nxt.append((max(a, ox1), b))
                cuts = [(a, b) for a, b in nxt if b - a > 0.04]
        for a, b in cuts:
            p = pieces.plank(b - a, h * 0.96, thickness * gen.uniform(0.85, 1.1), gen, bevel=0.01, wobble=0.02)
            # plank() lies along x, its width along z and thickness along y: stand it up.
            p = p.at(T.translate((a + b) / 2, y0 + h / 2, gen.uniform(-0.008, 0.008)), T.rotate_x(math.pi / 2),
                     T.translate(0, -thickness / 2, 0))
            k = shades[(r + int(gen.integers(0, 3))) % len(shades)]
            boards.append(p.painted((k, k, k)).shaded(gen, 0.06))
    return merge(*boards)


def thatch_roof(gen, width: float, depth: float, height: float, overhang: float = 0.35, rows: int = 5,
                thickness: float = 0.16) -> Mesh:
    """A gable roof of overlapping layers of thatch with ragged eaves (ridge along x), eaves at the top
    of the walls (y = 0 at z = +-depth / 2)."""
    layers = []
    d = depth / 2 + overhang
    slope = height / (depth / 2)
    run = d / rows
    for side in (-1, 1):
        for r in range(rows):
            z0 = d - r * run              # outer edge of this layer, measured from the ridge
            z1 = max(0.0, z0 - run * 1.6)
            y0 = height - z0 * slope
            y1 = height - z1 * slope
            n = max(3, int(width / 0.9))
            for k in range(n):
                w = (width + 2 * overhang) / n
                x = -width / 2 - overhang + (k + 0.5) * w
                drop = gen.uniform(0.0, 0.08)
                pts = []
                for xx in (x - w * 0.55, x + w * 0.55):
                    for zz, yy in ((z0 + gen.uniform(0, 0.06), y0 - drop), (z1, y1)):
                        pts += [(xx, yy, side * zz), (xx, yy + thickness, side * zz)]
                layers.append(pieces.hull(pts).shaded(gen, 0.18))
    ridge = pieces.beam((-width / 2 - overhang, height + thickness * 0.6, 0), (width / 2 + overhang, height + thickness * 0.6, 0),
                        thickness * 1.6, sides=6)
    return merge(*layers, ridge)


def fish(gen, length: float, height: float, width: float, profile, colors, tail: float = 0.28,
         fork: float = 0.5, dorsal=(0.35, 0.6, 0.35), stripes: float = 0.0, sections: int = 10, sides: int = 8,
         belly=None):
    """A fish along +z (head at +z), lying on its belly bottom at y = 0. profile(u) gives the
    relative height and width of the body at u in [0, 1] from tail to head. colors: (back, belly)
    multipliers; stripes > 0 paints that many dark bars."""
    us = np.linspace(0, 1, sections + 1)
    rings = []
    for u in us:
        hh, ww = profile(u)
        a = np.arange(sides) * TAU / sides
        ring = np.stack((np.cos(a) * width / 2 * ww, np.sin(a) * height / 2 * hh, np.full(sides, (u - 0.5) * length)), axis=1)
        rings.append(ring)
    rings[0][:] = rings[0].mean(axis=0) * (1, 1, 1)
    rings[-1][:] = rings[-1].mean(axis=0) + (0, 0, length * 0.02)
    body = pieces.loft(rings, False, False)
    back, low = colors

    def paint(c, n):
        k = (c[1] / (height / 2) + 1) / 2
        col = np.array(low) + (np.array(back) - np.array(low)) * np.clip(k * 1.3 - 0.15, 0, 1)
        if stripes > 0 and c[1] > -height * 0.05:
            if math.sin((c[2] / length + 0.5) * stripes * TAU) > 0.45:
                col = col * 0.55
        return tuple(col)
    body = body.painted(paint).shaded(gen, 0.08)
    tz = -length / 2
    th = height * tail * 2
    tail_fin = pieces.section([(tz + length * 0.04, 0.0), (tz - th * 0.9, -th * (0.5 + 0.3 * fork)),
                               (tz - th * 0.55 * (1 - fork * 0.6), 0.0), (tz - th * 0.9, th * (0.5 + 0.3 * fork))], 0.012)
    d0, d1, dh = dorsal
    fins = [tail_fin.painted(back)]
    top = height / 2 * 0.8
    if dh > 0:
        z0, z1 = (d0 - 0.5) * length, (d1 - 0.5) * length
        fins.append(pieces.section([(z0, top), (z1, top * 0.9), (z0 + (z1 - z0) * 0.3, top + dh * height)], 0.01)
                    .painted(back))
    for side in (-1, 1):
        pec = pieces.section([(0.0, 0.0), (-length * 0.13, -height * 0.06), (-length * 0.09, -height * 0.28)], 0.008)
        fins.append(pec.at(T.translate(side * width * 0.4, -height * 0.1, length * 0.16), T.rotate_z(side * 0.7))
                    .painted(low))
    eyes = [pieces.icosphere(height * 0.07, 1).moved(side * width * 0.36, height * 0.1, length * 0.36) for side in (-1, 1)]
    m = Model("poisson")
    m.add(body, Material("ecaille", 0xFFFFFF, roughness=0.35, metallic=0.25))
    m.add(merge(*fins), Material("nageoire", 0xFFFFFF, roughness=0.5, double_sided=True))
    m.add(merge(*eyes), OEIL)
    lo, _ = m.bounds()
    for i, (mesh, mat) in enumerate(m.root.parts):
        m.root.parts[i] = (mesh.moved(0, -lo[1], 0), mat)
    return m
