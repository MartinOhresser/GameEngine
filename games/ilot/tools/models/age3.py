"""Age 3, silver and gold: the three-storey house that grows on the plot of maison_2, the market, the
town hall, the bank, the workshops of money, the stone port, the square (fountain, statue) and the
goods. Fronts face +z; lit windows are in the node 'lumieres', lamps in 'lumiere'."""

from __future__ import annotations

import math

import numpy as np

from age0 import barrel, crate
from arch import (ARDOISE, ARGENT, BOISERIE, BRIQUE, BRONZE, EAU, ENDUIT, ENDUIT_BLEU, ENDUIT_OCRE, ENDUIT_ROSE, LAMPE,
                  MARBRE, MORTIER, NOIR, OR, PAVE, SOUBASSEMENT, TAILLE, TOILE, TUILE, VOLET, Build,
                  awning, balustrade, chimney, coins, column, cornice, disc, door, flag, gable_roof,
                  hanging_sign, hip_roof, iron_ring, lantern, quoins, sack, stairs, tiled_roof, tones,
                  upright, voussoirs, walls, window)
from common import CORDE, FEUILLAGE, FEUILLAGE_SOMBRE, M, PLANCHE, PLANCHE_CLAIRE, PLANCHE_SOMBRE, TAU, T, kit, lin, merge, pieces

A3 = ("age3",)

VIN = M("vin", 0x5C1F2C, 0.5)
ROSE_EPICE = M("epice_rouge", 0xB03A24, 0.95)
JAUNE_EPICE = M("epice_jaune", 0xD9A01E, 0.95)
VERT_EPICE = M("epice_verte", 0x6E8A2E, 0.95)
RUBIS = M("rubis", 0xC0203A, 0.08, 0.4)
SAPHIR = M("saphir", 0x2050C0, 0.08, 0.4)
EMERAUDE = M("emeraude", 0x18905A, 0.08, 0.4)
BOUTEILLE = M("verre_vert", 0x3E7A50, 0.08, 0.3)
FRUIT = M("fruit", 0xE08A24, 0.6)
FRUIT_ROUGE = M("fruit_rouge", 0xB82E2A, 0.5)
LEGUME = M("legume", 0x5A8A30, 0.7)
ECAILLE = M("ecaille", 0x8AA4B8, 0.3, 0.4)
STRIPES = ((0xB8402E, 0xEFE6D2), (0x2F6A8A, 0xEFE6D2), (0x3F7A4A, 0xEFE6D2), (0xC98A24, 0xEFE6D2))


def heap(b, material, x, y, z, rx, rz, n, size):
    """A heap of round things (fruit, cabbages, loaves)."""
    g = b.gen
    for _ in range(n):
        a, d = g.uniform(0, TAU), math.sqrt(g.uniform(0, 1))
        px, pz = x + math.cos(a) * d * rx, z + math.sin(a) * d * rz
        b.add(material, tones(pieces.icosphere(size * g.uniform(0.9, 1.2), 0), g, 0.18)
              .moved(px, y + size * (0.6 + 1.3 * (1 - d) * g.uniform(0.4, 1.0)), pz))


def bench(b, x, z, width=1.5, turn=0.0):
    with b.at(T.translate(x, 0, z), T.rotate_y(turn)):
        b.add(PLANCHE, tones(pieces.box(width, 0.07, 0.34, bevel=0.015), b.gen, 0.1).moved(0, 0.42, 0))
        b.add(PLANCHE_SOMBRE, *[pieces.box(0.09, 0.42, 0.3, bevel=0.01).moved(s * (width / 2 - 0.15), 0, 0) for s in (-1, 1)])


def placed_crates(b, spots):
    for x, z, s, turn in spots:
        with b.at(T.translate(x, 0, z), T.rotate_y(turn)):
            for mesh, mat in crate(b.gen, s):
                b.add(mat, mesh)


def placed_barrels(b, spots):
    for x, y, z in spots:
        with b.at(T.translate(x, y, z)):
            for mesh, mat in barrel(b.gen):
                b.add(mat, mesh)


# ---------------------------------------------------------------------- the house that grew
@kit.model("maison_3", variants=3, lods=2, tags=A3 + ("batiment", "maison"))
def maison_3(v):
    """Level 3 of a house plot: a stone ground floor with its shop front, two rendered storeys with
    shutters and a balcony, a tiled roof with dormers and chimneys. Same footprint as maison_2."""
    b = Build("maison_3", v.gen, v.lod)
    g = b.gen
    w, d = g.uniform(4.8, 5.3), g.uniform(4.0, 4.4)
    h0, h1 = 2.9, 2.5
    plaster = (ENDUIT_OCRE, ENDUIT_ROSE, ENDUIT_BLEU)[v.index]
    shutter = (VOLET, M("volet_bordeaux", 0x8A3A34, 0.75, tint=True), M("volet_creme", 0xF0E6D0, 0.75, tint=True))[v.index]
    front = d / 2
    b.add(SOUBASSEMENT, tones(pieces.box(w + 0.3, 0.3, d + 0.3, bevel=0.05), g, 0.1))
    door_x, shop_x = -w * 0.27, w * 0.17
    with b.at(T.translate(0, 0.3, 0)):
        walls(b, w, d, h0, TAILLE, stone=True, openings={"front": [(door_x - 0.75, door_x + 0.75, 0.0, 2.5),
                                                                   (shop_x - 1.15, shop_x + 1.15, 0.6, 2.35)]})
        with b.at(T.translate(0, 0, front)):
            door(b, door_x, 1.05, 2.3)
            window(b, shop_x, 0.75, 2.0, 1.45, arched=False)
            b.add(PLANCHE, pieces.box(2.15, 0.09, 0.45, bevel=0.015).moved(shop_x, 0.64, 0.22))
            if v.index != 1:
                with b.at(T.translate(shop_x, 0, 0.05)):
                    awning(b, 2.45, 0.85, 2.75, STRIPES[v.index], drop=0.4)
            lantern(b, door_x + 0.82, 1.75, 0.3)
        for side, out in ((math.pi / 2, w / 2), (-math.pi / 2, w / 2), (math.pi, d / 2)):
            with b.at(T.rotate_y(side), T.translate(0, 0, out)):
                window(b, 0.0, 1.0, 0.75, 1.0)
    y1 = 0.3 + h0
    cornice(b, w, d, y1, h=0.18, out=0.16)
    for floor in range(2):
        y = y1 + 0.18 + floor * h1
        with b.at(T.translate(0, y, 0)):
            walls(b, w - 0.06, d - 0.06, h1, plaster)
            with b.at(T.translate(0, 0, front - 0.03)):
                for k, x in enumerate((-w * 0.29, 0.0, w * 0.29)):
                    balcony = floor == 0 and k == 1
                    if balcony:
                        window(b, x, 0.12, 0.9, 1.85, shutters=shutter, arched=True)
                    else:
                        window(b, x, 0.75, 0.78, 1.2, shutters=shutter, flowers=(floor + k + v.index) % 2 == 0)
                if floor == 0:
                    b.add(TAILLE, pieces.box(1.9, 0.14, 0.75, bevel=0.03).moved(0, 0.0, 0.36))
                    b.add(TAILLE, *[pieces.hull([(x - 0.07, -0.34, 0.0), (x + 0.07, -0.34, 0.0), (x - 0.07, 0.0, 0.0),
                                                 (x + 0.07, 0.0, 0.0), (x - 0.07, 0.0, 0.62), (x + 0.07, 0.0, 0.62)])
                                    for x in (-0.7, 0.7)])
                    rail = [pieces.beam((x, 0.14, 0.68), (x, 0.99, 0.68), 0.035) for x in np.linspace(-0.9, 0.9, 11 if b.close else 3)]
                    rail += [pieces.beam((s * 0.9, 0.14, z), (s * 0.9, 0.99, z), 0.035) for s in (-1, 1) for z in (0.1, 0.4)]
                    rail += [pieces.beam((-0.92, 0.99, 0.68), (0.92, 0.99, 0.68), 0.06)]
                    rail += [pieces.beam((s * 0.9, 0.99, 0.0), (s * 0.9, 0.99, 0.69), 0.06) for s in (-1, 1)]
                    b.add(NOIR, *rail)
            for side, out in ((math.pi / 2, w / 2), (-math.pi / 2, w / 2), (math.pi, d / 2)):
                with b.at(T.rotate_y(side), T.translate(0, 0, out - 0.03)):
                    window(b, 0.0, 0.75, 0.72, 1.15, shutters=shutter if side != math.pi else None)
        quoins(b, w - 0.06, d - 0.06, y, h1)
        cornice(b, w - 0.06, d - 0.06, y + h1 - 0.08, h=0.12, out=0.08)
    top = y1 + 0.18 + 2 * h1
    rise = d * 0.46
    roof = ARDOISE if v.index == 2 else TUILE
    gable_roof(b, roof, w, d, rise, top, plaster, overhang=0.42)
    for x in ((-w * 0.22, w * 0.22) if v.index != 1 else (0.0,)):
        with b.at(T.translate(x, top + 0.28, d / 2 - 0.45)):
            b.add(plaster, pieces.box(0.95, 0.95, 0.8).moved(0, 0, -0.1))
            with b.at(T.translate(0, 0, 0.31)):
                window(b, 0.0, 0.18, 0.52, 0.62, stone=False)
            with b.at(T.translate(0, 0.95, -0.15), T.rotate_y(math.pi / 2)):
                tiled_roof(b, roof, (0.62, 0.66), (0.62, 0.04), 0.45, 0.0, row=0.24, tile=0.3, lip=0.04)
            b.add(BOISERIE, pieces.section([(-0.5, 0.95), (0.5, 0.95), (0.0, 1.32)], 0.05)
                  .at(T.translate(0, 0, 0.32), T.rotate_y(math.pi / 2)))
    chimney(b, w * 0.34, -d * 0.2, top + rise * 0.35, rise * 0.95)
    chimney(b, -w * 0.36, -d * 0.2, top + rise * 0.35, rise * 0.75, w=0.45, smoke=False)
    b.socket("porte", T.translate(door_x, 0.3, front + 0.55))
    return b.done()


# ---------------------------------------------------------------------- the market
@kit.model("halle", lods=2, tags=A3 + ("batiment", "marche"))
def halle(v):
    """The market hall: a paved floor, ten stone pillars carrying arches of timber, a great tiled hip
    roof with its clock turret, stalls and goods underneath."""
    b = Build("halle", v.gen, v.lod)
    g = b.gen
    W, D, H = 11.0, 6.6, 3.3
    b.add(SOUBASSEMENT, tones(pieces.box(W + 1.0, 0.18, D + 1.0, bevel=0.05), g, 0.1))
    if b.close:
        for ix in range(int(W / 0.7)):
            for iz in range(int(D / 0.7)):
                b.add(PAVE, tones(pieces.box(0.66, 0.04, 0.66), g, 0.18).moved(-W / 2 + 0.45 + ix * 0.7, 0.16, -D / 2 + 0.45 + iz * 0.7))
    xs = np.linspace(-W / 2 + 0.4, W / 2 - 0.4, 5)
    for x in xs:
        for z in (-D / 2 + 0.4, D / 2 - 0.4):
            b.add(TAILLE, pieces.box(0.62, 0.7, 0.62, bevel=0.06).moved(x, 0.18, z))
            b.add(TAILLE, *[tones(pieces.box(0.42, 0.37, 0.42, bevel=0.035), g, 0.12).moved(x, 0.88 + k * 0.39, z) for k in range(5)])
            b.add(TAILLE, pieces.box(0.6, 0.16, 0.6, bevel=0.04).moved(x, 2.83, z))
            for s in (-1, 1):
                if abs(x + s * 1.0) < W / 2 - 0.3:
                    b.add(BOISERIE, pieces.sweep(pieces.curve([(x + s * 0.2, 2.35, z), (x + s * 0.35, 2.85, z), (x + s * 0.95, 3.1, z)], 7),
                                                 0.075, sides=5))
    for z in (-D / 2 + 0.4, D / 2 - 0.4):
        b.add(BOISERIE, pieces.beam((-W / 2 + 0.1, H - 0.14, z), (W / 2 - 0.1, H - 0.14, z), 0.3, 0.3, up=(0, 0, 1)))
    for x in xs:
        b.add(BOISERIE, pieces.beam((x, H - 0.1, -D / 2 + 0.2), (x, H - 0.1, D / 2 - 0.2), 0.2))
    hip_roof(b, TUILE, W, D, 2.6, H + 0.06, overhang=0.6)
    top = H + 2.55
    b.add(ENDUIT, pieces.box(1.5, 1.3, 1.5).moved(0, top - 0.35, 0))
    cornice(b, 1.5, 1.5, top + 0.95, h=0.12)
    with b.at(T.translate(0, top + 0.45, 0.76)):
        b.add(BOISERIE, disc(0.45, 0.06, 20))
        b.add(MARBRE, disc(0.38, 0.09, 20))
        b.add(NOIR, pieces.box(0.035, 0.28, 0.02).moved(0, -0.02, 0.06), pieces.box(0.2, 0.035, 0.02).moved(0.09, -0.02, 0.06))
    with b.at(T.translate(0, top + 1.07, 0)):
        tiled_roof(b, ARDOISE, (1.0, 1.0), (0.04, 0.04), 1.15, 0.0, row=0.25, tile=0.3, lip=0.035)
    b.add(OR, pieces.icosphere(0.14, 1).moved(0, top + 2.35, 0), pieces.beam((0, top + 2.2, 0), (0, top + 2.8, 0), 0.04))
    # goods under the roof
    for i, x in enumerate((-3.2, -0.1, 3.1)):
        with b.at(T.translate(x, 0.2, -1.2)):
            b.add(PLANCHE, tones(pieces.box(2.0, 0.08, 0.9, bevel=0.015), g, 0.1).moved(0, 0.82, 0))
            b.add(PLANCHE_SOMBRE, *[pieces.box(0.08, 0.82, 0.08).moved(sx * 0.9, 0, sz * 0.36) for sx in (-1, 1) for sz in (-1, 1)])
            goods = ((FRUIT, FRUIT_ROUGE), (LEGUME, FRUIT), (PLANCHE_CLAIRE, LEGUME))[i]
            heap(b, goods[0], -0.48, 0.9, 0.0, 0.36, 0.3, 14 if b.close else 5, 0.095)
            heap(b, goods[1], 0.45, 0.9, 0.0, 0.36, 0.3, 14 if b.close else 5, 0.085)
    placed_barrels(b, [(4.4, 0.18, 1.6), (-4.5, 0.18, 0.2)])
    placed_crates(b, [(-4.3, 1.8, 0.7, 0.3), (2.0, 1.9, 0.55, -0.2), (2.65, 2.0, 0.45, 0.5)])
    sack(b, -1.7, 0.18, 1.7, 1.1, JAUNE_EPICE)
    sack(b, -1.1, 0.18, 2.0, 1.0, ROSE_EPICE)
    sack(b, -2.2, 0.18, 2.1, 0.9)
    for x in (xs[0], xs[2], xs[4]):
        lantern(b, x, 2.05, D / 2 - 0.02)
    b.socket("porte", T.translate(0, 0.18, D / 2 + 0.6))
    return b.done()


@kit.model("etal", variants=4, tags=A3 + ("decor", "marche"))
def etal(v):
    """A market stall under a striped awning: fruit, vegetables, fish or cloth."""
    b = Build("etal", v.gen, v.lod)
    g = b.gen
    posts = [(sx * 1.05, sz) for sx in (-1, 1) for sz in (-0.5, 0.55)]
    b.add(BOISERIE, *[pieces.beam((x, 0.0, z), (x, 2.3 if z < 0 else 1.95, z), 0.08, sides=6) for x, z in posts])
    with b.at(T.translate(0, 0, -0.55)):
        awning(b, 2.4, 1.3, 2.35, STRIPES[v.index], drop=0.38, stripe=0.3)
    b.add(PLANCHE, tones(pieces.box(2.0, 0.07, 0.95, bevel=0.015), g, 0.1).moved(0, 0.8, 0.05))
    for k in range(9):
        b.add(PLANCHE_CLAIRE, tones(pieces.box(0.2, 0.62, 0.04), g, 0.2).moved(-0.9 + k * 0.225, 0.18, 0.5))
    if v.index < 2:
        kinds = ((FRUIT, FRUIT_ROUGE, FRUIT), (LEGUME, FRUIT_ROUGE, LEGUME))[v.index]
        for k, kind in enumerate(kinds):
            x = -0.65 + k * 0.65
            b.add(PLANCHE_SOMBRE, pieces.box(0.58, 0.14, 0.7, bevel=0.02).moved(x, 0.87, 0.08))
            heap(b, kind, x, 0.98, 0.08, 0.22, 0.27, 22, 0.075)
    elif v.index == 2:
        b.add(ARGENT, pieces.box(1.8, 0.04, 0.75).moved(0, 0.87, 0.08))
        for k in range(8):
            fish = pieces.icosphere(1.0, 1).at(T.scale(0.07, 0.045, 0.24))
            tail = pieces.hull([(0, 0.0, -0.22), (-0.09, 0.0, -0.34), (0.09, 0.0, -0.34), (0, 0.02, -0.3)])
            b.add(ECAILLE, tones(merge(fish, tail), g, 0.2).at(T.translate(-0.75 + k * 0.215, 0.95, 0.08 + g.uniform(-0.1, 0.1)),
                                                             T.rotate_y(g.uniform(-0.3, 0.3))))
    else:
        for k, colour in enumerate((0xB8402E, 0x2F6A8A, 0xD9A640, 0x6C8A3C, 0x8A5A8A, 0xE6DCC8)):
            x = -0.75 + k * 0.3
            roll = pieces.cylinder(0.11, 0.75, 9).at(T.translate(x, 0.98, -0.28), T.rotate_x(math.pi / 2))
            b.add(TOILE, roll.painted(lin(colour)))
            b.add(TOILE, pieces.box(0.2, 0.5, 0.012).at(T.translate(x, 0.35, 0.53), T.rotate_x(-0.03)).painted(lin(colour)))
    placed_crates(b, [(-1.45, 0.2, 0.45, 0.2)])
    sack(b, 1.42, 0.0, 0.25, 0.95, (ROSE_EPICE, JAUNE_EPICE, VERT_EPICE, None)[v.index])
    return b.done()


# ---------------------------------------------------------------------- the town hall and the bank
@kit.model("mairie", lods=2, tags=A3 + ("batiment", "monument_civil"))
def mairie(v):
    """The town hall: an arcade below, the council's windows above, a bell tower with a clock in the
    middle, the flag of the island (node 'drapeau')."""
    b = Build("mairie", v.gen, v.lod)
    g = b.gen
    W, D, h0, h1 = 10.4, 6.0, 3.2, 3.0
    front = D / 2
    b.add(SOUBASSEMENT, tones(pieces.box(W + 0.5, 0.5, D + 0.5, bevel=0.06), g, 0.1))
    with b.at(T.translate(0, 0, front + 0.25)):
        stairs(b, 3.6, 0.5, 3)
    y0 = 0.5
    with b.at(T.translate(0, y0, 0)):
        b.add(ENDUIT, pieces.box(W - 0.4, h0, D - 1.6).moved(0, 0, -0.6))
        xs = np.linspace(-W / 2 + 0.35, W / 2 - 0.35, 6)
        for x in xs:
            b.add(TAILLE, *[tones(pieces.box(0.6, 0.3, 0.6, bevel=0.035), g, 0.1).moved(x, k * 0.31, front - 0.35) for k in range(6)])
            b.add(TAILLE, pieces.box(0.76, 0.14, 0.76, bevel=0.03).moved(x, 1.86, front - 0.35))
        for x0, x1 in zip(xs[:-1], xs[1:]):
            r = (x1 - x0) / 2 - 0.3
            cx = (x0 + x1) / 2
            voussoirs(b, cx, 2.0, r, 0.22, 0.6, z=front - 0.65, n=9)
            arc = [(r * 1.18 * math.cos(a), 2.0 + r * 1.18 * math.sin(a)) for a in np.linspace(0, math.pi, 10)]
            spandrel = [(x0 - cx, 2.0), (x0 - cx, h0), (x1 - cx, h0), (x1 - cx, 2.0)] + arc
            b.add(ENDUIT, upright(spandrel, 0.45, front - 0.6).moved(cx, 0, 0))
        with b.at(T.translate(0, 0, front - 1.4)):
            door(b, 0.0, 1.7, 2.7, double=True, step=False)
            for x in (-3.9, -2.0, 2.0, 3.9):
                window(b, x, 0.8, 0.85, 1.35, arched=True)
        for side in (1, -1):
            with b.at(T.translate(side * W / 2 - side * 0.2, 0, -0.6), T.rotate_y(side * math.pi / 2)):
                window(b, 0.0, 0.8, 0.85, 1.4, arched=True)
    y1 = y0 + h0
    cornice(b, W, D, y1, h=0.22, out=0.16)
    with b.at(T.translate(0, y1 + 0.22, 0)):
        walls(b, W - 0.1, D - 0.1, h1, ENDUIT)
        with b.at(T.translate(0, 0, front - 0.05)):
            for x in (-4.1, -2.5, 2.5, 4.1):
                window(b, x, 0.7, 0.95, 1.75, arched=True, shutters=None)
            balustrade(b, (-1.35, 0.05, 0.45), (1.35, 0.05, 0.45), material=TAILLE, height=0.8)
            b.add(TAILLE, pieces.box(3.0, 0.2, 0.8, bevel=0.04).moved(0, -0.15, 0.3))
        for side, out in ((math.pi / 2, W / 2), (-math.pi / 2, W / 2), (math.pi, D / 2)):
            with b.at(T.rotate_y(side), T.translate(0, 0, out - 0.05)):
                for x in (-1.5, 1.5) if side != math.pi else (-3.6, -1.2, 1.2, 3.6):
                    window(b, x, 0.7, 0.9, 1.6, arched=True)
    quoins(b, W - 0.1, D - 0.1, y1 + 0.22, h1)
    top = y1 + 0.22 + h1
    cornice(b, W - 0.1, D - 0.1, top, h=0.24, out=0.2)
    hip_roof(b, ARDOISE, W, D, 2.3, top + 0.22, overhang=0.4)
    # the tower
    tw = 2.7
    with b.at(T.translate(0, y1 + 0.22, front - tw / 2 + 0.12)):
        tall = h1 + 3.0
        walls(b, tw, tw, tall, ENDUIT)
        quoins(b, tw, tw, 0.0, tall)
        with b.at(T.translate(0, 0, tw / 2)):
            door(b, 0.0, 1.0, 2.35, double=True, step=False)
        cornice(b, tw, tw, h1 + 0.5, h=0.16)
        for side in range(4):
            with b.at(T.rotate_y(side * math.pi / 2), T.translate(0, h1 + 1.75, tw / 2)):
                b.add(TAILLE, disc(0.78, 0.1, 24))
                b.add(MARBRE, disc(0.66, 0.14, 24))
                marks = [pieces.box(0.05, 0.12, 0.02).at(T.rotate_z(k * TAU / 12), T.translate(0, 0.47, 0.085)) for k in range(12)]
                b.add(NOIR, *marks, pieces.box(0.06, 0.4, 0.02).moved(0, -0.02, 0.09), pieces.box(0.3, 0.06, 0.02).moved(0.13, -0.03, 0.095))
        cornice(b, tw, tw, tall, h=0.22, out=0.2)
        for sx in (-1, 1):
            for sz in (-1, 1):
                column(b, sx * (tw / 2 - 0.25), sz * (tw / 2 - 0.25), tall + 0.2, 1.7, 0.17, TAILLE)
        b.add(BRONZE, pieces.lathe([(0.55, 0.0), (0.45, 0.12), (0.36, 0.5), (0.2, 0.68), (0.0, 0.74)], 14).moved(0, tall + 0.7, 0))
        b.add(NOIR, pieces.beam((0, tall + 1.4, 0), (0, tall + 1.9, 0), 0.08), pieces.beam((-1.1, tall + 1.85, 0), (1.1, tall + 1.85, 0), 0.14),
              pieces.icosphere(0.12, 1).moved(0, tall + 0.72, 0))
        cornice(b, tw, tw, tall + 1.9, h=0.2, out=0.14)
        dome = [(1.5, 0.0), (1.42, 0.45), (1.18, 0.85), (0.8, 1.2), (0.35, 1.45), (0.14, 1.75), (0.1, 2.15), (0.0, 2.2)]
        b.add(ARDOISE, tones(pieces.lathe(dome, 16), g, 0.14).moved(0, tall + 2.08, 0))
        b.add(OR, pieces.icosphere(0.17, 1).moved(0, tall + 4.3, 0))
        flag(b, 0.0, tall + 4.4, 0.0, pole=1.7, size=(1.5, 0.9))
    for x in (-1.55, 1.55):
        lantern(b, x, y0 + 1.9, front + 0.05)
    b.socket("porte", T.translate(0, y0, front + 0.3))
    return b.done()


@kit.model("banque", lods=2, tags=A3 + ("monument", "batiment"))
def banque(v):
    """The bank of the island, the work that ends the age of money: a flight of steps, six marble
    columns under a pediment with a golden coin, bronze doors, a dome with a gilded lantern."""
    b = Build("banque", v.gen, v.lod)
    g = b.gen
    W, D, H, base = 11.0, 8.0, 5.2, 1.2
    front = D / 2
    b.add(SOUBASSEMENT, tones(pieces.box(W + 0.8, base - 0.2, D + 0.8, bevel=0.08), g, 0.08))
    b.add(TAILLE, pieces.box(W + 0.5, 0.2, D + 0.5, bevel=0.05).moved(0, base - 0.2, 0))
    with b.at(T.translate(0, 0, front + 0.4)):
        stairs(b, 8.0, base, 6, tread=0.36)
    for s in (-1, 1):
        b.add(TAILLE, pieces.box(0.9, base, 2.4, bevel=0.06).moved(s * 4.45, 0, front + 1.4))
        b.add(OR, tones(pieces.icosphere(0.34, 1), g, 0.06).moved(s * 4.45, base + 0.42, front + 2.1))
        b.add(TAILLE, pieces.box(0.5, 0.14, 0.5, bevel=0.03).moved(s * 4.45, base, front + 2.1))
    with b.at(T.translate(0, base, -0.9)):
        walls(b, W, D - 1.8, H, TAILLE, stone=True, openings={"front": [(-1.4, 1.4, 0.0, 3.9), (-4.3, -2.7, 1.0, 3.6), (2.7, 4.3, 1.0, 3.6)]})
        with b.at(T.translate(0, 0, (D - 1.8) / 2)):
            door(b, 0.0, 2.3, 3.6, double=True, step=False)
            for x in (-3.5, 3.5):
                window(b, x, 1.15, 1.25, 2.3, arched=True)
        for side in (1, -1):
            with b.at(T.translate(side * W / 2, 0, 0), T.rotate_y(side * math.pi / 2)):
                for x in (-1.6, 1.6):
                    window(b, x, 1.15, 1.0, 2.2, arched=True)
    with b.at(T.translate(0, base, 0)):
        for x in np.linspace(-W / 2 + 0.6, W / 2 - 0.6, 6):
            column(b, x, front - 0.45, 0.0, H, 0.34)
    y = base + H
    b.add(MARBRE, pieces.box(W + 0.3, 0.55, D + 0.3, bevel=0.03).moved(0, y, 0))
    cornice(b, W + 0.3, D + 0.3, y + 0.55, material=MARBRE, h=0.2, out=0.22)
    with b.at(T.translate(0, y + 0.3, front + 0.17)):
        b.add(OR, *[pieces.box(0.2, 0.2, 0.05).moved(x, -0.1, 0) for x in np.linspace(-3.4, 3.4, 18)])
    y += 0.73
    half, peak = W / 2 + 0.35, 1.9
    b.add(MARBRE, upright([(-half + 0.35, 0.0), (half - 0.35, 0.0), (0.0, peak - 0.25)], 0.18, front - 0.05).moved(0, y, 0))
    for s in (-1, 1):
        b.add(MARBRE, pieces.beam((s * half, y + 0.02, front + 0.22), (0.0, y + peak, front + 0.22), 0.5, 0.2, up=(0, 1, 0)))
    with b.at(T.translate(0, y + 0.68, front + 0.2)):
        b.add(OR, disc(0.55, 0.12, 24))
        b.add(BRONZE, pieces.torus(0.43, 0.035, 24, 5).at(T.translate(0, 0, 0.07), T.rotate_x(math.pi / 2)))
        b.add(OR, pieces.box(0.1, 0.5, 0.06).moved(0, -0.25, 0.08), pieces.box(0.34, 0.08, 0.06).moved(0, -0.04, 0.08))
    with b.at(T.translate(0, 0, -0.1), T.rotate_y(math.pi / 2)):
        gable_roof(b, ARDOISE, D + 0.2, W + 0.3, peak - 0.05, y, MARBRE, overhang=0.15, end=0.06)
    top = y + peak - 0.3
    b.add(TAILLE, pieces.cylinder(2.3, 1.25, 16).moved(0, top - 0.3, -0.9))
    for k in range(8):
        with b.at(T.translate(0, top - 0.3, -0.9), T.rotate_y(k * TAU / 8), T.translate(0, 0, 2.27)):
            window(b, 0.0, 0.3, 0.55, 0.75, arched=True)
    b.add(MARBRE, pieces.cylinder(2.5, 0.2, 16).moved(0, top + 0.95, -0.9))
    dome = [(2.3, 0.0), (2.2, 0.55), (1.9, 1.15), (1.35, 1.65), (0.6, 1.98), (0.0, 2.05)]
    ribbed = pieces.lathe(dome, 24).painted(lambda c, n: (1, 1, 1) if int((math.atan2(c[2], c[0]) + 4) * 24 / TAU) % 2 else (0.8, 0.8, 0.8))
    b.add(M("cuivre_vert", 0x5E9C8A, 0.55, 0.35), tones(ribbed, g, 0.08).moved(0, top + 1.15, -0.9))
    b.add(MARBRE, pieces.cylinder(0.55, 0.2, 10).moved(0, top + 3.15, -0.9))
    for k in range(6):
        a = k * TAU / 6
        column(b, 0.4 * math.cos(a), -0.9 + 0.4 * math.sin(a), top + 3.35, 0.85, 0.07, OR)
    b.add(OR, pieces.lathe([(0.55, 0.0), (0.38, 0.28), (0.1, 0.5), (0.07, 0.95), (0.0, 1.0)], 12).moved(0, top + 4.2, -0.9))
    b.add(LAMPE, pieces.cylinder(0.26, 0.6, 8).moved(0, top + 3.45, -0.9), node="lumiere")
    for x in (-2.0, 2.0):
        lantern(b, x, base + 2.4, front - 1.7)
    b.socket("porte", T.translate(0, base, front - 1.3))
    return b.done()


# ---------------------------------------------------------------------- the workshops of money
@kit.model("frappe", lods=2, tags=A3 + ("batiment", "atelier"))
def frappe(v):
    """The mint: a squat stone house with barred windows and a heavy door; beside it, under a lean-to,
    the coining press and the first piles of coins."""
    b = Build("frappe", v.gen, v.lod)
    g = b.gen
    W, D, H = 5.0, 4.4, 3.3
    front = D / 2
    with b.at(T.translate(-1.0, 0, 0)):
        b.add(SOUBASSEMENT, tones(pieces.box(W + 0.35, 0.35, D + 0.35, bevel=0.05), g, 0.1))
        with b.at(T.translate(0, 0.35, 0)):
            walls(b, W, D, H, TAILLE, stone=True, openings={"front": [(-0.95, 0.95, 0.0, 2.6), (1.0, 2.1, 1.0, 2.2), (-2.1, -1.0, 1.0, 2.2)]})
            with b.at(T.translate(0, 0, front)):
                door(b, 0.0, 1.25, 2.4)
                for x in (-1.55, 1.55):
                    window(b, x, 1.15, 0.7, 0.9)
                    b.add(NOIR, *[pieces.beam((x + dx, 1.12, 0.17), (x + dx, 2.08, 0.17), 0.04, sides=5) for dx in (-0.2, 0.0, 0.2)],
                          *[pieces.beam((x - 0.36, yy, 0.17), (x + 0.36, yy, 0.17), 0.035) for yy in (1.4, 1.85)])
                hanging_sign(b, 0.0, 3.2, merge(disc(0.21, 0.04), pieces.torus(0.16, 0.025, 16, 4).at(T.translate(0, 0, 0.03), T.rotate_x(math.pi / 2))))
                lantern(b, 0.95, 1.8, 0.3)
        cornice(b, W, D, H + 0.35, h=0.2)
        gable_roof(b, ARDOISE, W, D, 1.7, H + 0.55, TAILLE)
        chimney(b, -1.4, -0.9, H + 0.9, 1.9, w=0.7, material=BRIQUE)
    ax = -1.0 + W / 2 + 1.25
    b.add(PAVE, *[tones(pieces.box(0.58, 0.07, 0.58), g, 0.2).moved(ax - 0.9 + i * 0.62, 0, -1.3 + k * 0.62) for i in range(4) for k in range(6)])
    for z in (-1.4, 1.9):
        b.add(BOISERIE, pieces.beam((ax + 1.1, 0, z), (ax + 1.1, 2.35, z), 0.16))
    with b.at(T.translate(ax - 0.05, 2.35, 0.25), T.rotate_y(math.pi / 2)):
        tiled_roof(b, TUILE, (2.0, 1.35), (2.0, 0.04), 0.75, 0.0)
    # the press: an oak frame, the screw, the weighted bar, the die
    with b.at(T.translate(ax - 0.1, 0.07, -0.2)):
        b.add(PLANCHE_SOMBRE, pieces.box(1.0, 0.55, 0.7, bevel=0.04))
        b.add(BOISERIE, *[pieces.box(0.16, 1.45, 0.2).moved(s * 0.42, 0.55, 0) for s in (-1, 1)],
              pieces.box(1.1, 0.24, 0.26, bevel=0.04).moved(0, 1.85, 0))
        b.add(NOIR, pieces.cylinder(0.07, 0.95, 8).moved(0, 1.1, 0), pieces.cylinder(0.16, 0.14, 10).moved(0, 0.98, 0),
              pieces.cylinder(0.14, 0.14, 10).moved(0, 0.55, 0), pieces.beam((-0.8, 2.16, 0), (0.8, 2.16, 0), 0.07, sides=6),
              *[pieces.icosphere(0.13, 1).moved(s * 0.8, 2.16, 0) for s in (-1, 1)])
    b.add(PLANCHE, tones(pieces.box(1.1, 0.08, 0.6, bevel=0.015), g, 0.1).moved(ax, 0.75, 1.25))
    b.add(PLANCHE_SOMBRE, *[pieces.box(0.08, 0.75, 0.08).moved(ax + sx * 0.46, 0.0, 1.25 + sz * 0.22) for sx in (-1, 1) for sz in (-1, 1)])
    coins(b, ax - 0.2, 0.83, 1.25, stacks=10, spread=0.18)
    coins(b, ax + 0.3, 0.83, 1.25, stacks=5, spread=0.14, material=ARGENT)
    sack(b, ax + 0.75, 0.07, 0.55, 0.9, OR)
    b.socket("porte", T.translate(-1.0, 0.35, front + 0.5))
    b.socket("presse", T.translate(ax - 0.1, 0.62, -0.2))
    return b.done()


def shop(b: Build, w: float, d: float, plaster, roof, trim=BOISERIE):
    """A narrow two-storey timber-framed house: what the shops and the tavern share. Returns the y
    of the upper floor and of the roof."""
    g = b.gen
    h0, h1 = 2.7, 2.4
    front = d / 2
    b.add(SOUBASSEMENT, tones(pieces.box(w + 0.3, 0.3, d + 0.3, bevel=0.05), g, 0.1))
    with b.at(T.translate(0, 0.3, 0)):
        walls(b, w, d, h0, TAILLE, stone=True, openings={"front": [(-w / 2 + 0.25, w / 2 - 0.25, 0.0, 2.45)]})
    y1 = 0.3 + h0
    with b.at(T.translate(0, y1, 0)):
        walls(b, w + 0.3, d + 0.3, h1, plaster)
        beams = [pieces.box(w + 0.5, 0.18, 0.08).moved(0, yy, s * (d / 2 + 0.17)) for s in (-1, 1) for yy in (-0.02, h1 - 0.16)]
        beams += [pieces.box(0.08, 0.18, d + 0.5).moved(s * (w / 2 + 0.17), yy, 0) for s in (-1, 1) for yy in (-0.02, h1 - 0.16)]
        beams += [pieces.box(0.14, h1, 0.08).moved(x, 0, s * (d / 2 + 0.16)) for s in (-1, 1) for x in (-w / 2 - 0.08, -w / 6, w / 6, w / 2 + 0.08)]
        beams += [pieces.box(0.08, h1, 0.14).moved(s * (w / 2 + 0.16), 0, z) for s in (-1, 1) for z in (-d / 2 - 0.05, 0.0, d / 2 + 0.05)]
        beams += [pieces.beam((s * (w / 2), 0.15, d / 2 + 0.17), (s * w / 6, h1 - 0.2, d / 2 + 0.17), 0.11, up=(0, 0, 1)) for s in (-1, 1)]
        b.add(trim, *[tones(x, g, 0.12) for x in beams])
        b.add(trim, *[pieces.box(0.16, 0.22, 0.3).moved(x, -0.2, d / 2 + 0.02) for x in np.linspace(-w / 2 + 0.1, w / 2 - 0.1, 6)])
        with b.at(T.translate(0, 0, front + 0.16)):
            for x in (-w * 0.32, 0.0, w * 0.32):
                window(b, x, 0.7, 0.68, 1.15, stone=False, flowers=abs(x) > 0.1)
        for side in (math.pi / 2, -math.pi / 2):
            with b.at(T.rotate_y(side), T.translate(0, 0, w / 2 + 0.16)):
                window(b, 0.0, 0.7, 0.7, 1.1, stone=False)
    top = y1 + h1
    gable_roof(b, roof, w + 0.3, d + 0.3, d * 0.5, top, plaster)
    chimney(b, -w * 0.28, -d * 0.2, top + d * 0.14, d * 0.48)
    b.socket("porte", T.translate(0, 0.3, front + 0.55))
    return y1, top


@kit.model("orfevre", lods=2, tags=A3 + ("batiment", "atelier"))
def orfevre(v):
    """The goldsmith: a timber-framed house whose shop window shows gold and stones."""
    b = Build("orfevre", v.gen, v.lod)
    w, d = 4.4, 4.0
    front = d / 2
    shop(b, w, d, ENDUIT_BLEU, ARDOISE)
    with b.at(T.translate(0, 0.3, front)):
        door(b, -1.35, 0.95, 2.25)
        window(b, 0.6, 0.95, 2.2, 1.3)
        b.add(PLANCHE_SOMBRE, pieces.box(2.35, 0.1, 0.5, bevel=0.02).moved(0.6, 0.82, 0.24))
        b.add(M("velours", 0x5A1F2E, 0.95), pieces.box(2.2, 0.02, 0.4).moved(0.6, 0.92, 0.26))
        with b.at(T.translate(0.6, 0.93, 0.28)):
            coins(b, -0.75, 0.0, 0.0, stacks=4, spread=0.1)
            b.add(OR, pieces.lathe([(0.09, 0.0), (0.03, 0.04), (0.025, 0.16), (0.09, 0.2), (0.11, 0.33), (0.095, 0.33), (0.0, 0.24)], 10).moved(-0.3, 0, 0),
                  *[pieces.torus(0.055, 0.013, 12, 4).moved(0.05 + k * 0.14, 0.016, 0.05 * (k % 2)) for k in range(3)])
            b.add(ARGENT, pieces.lathe([(0.08, 0.0), (0.12, 0.09), (0.05, 0.2), (0.07, 0.27), (0.0, 0.29)], 10).moved(0.62, 0, -0.03))
            for k, gem in enumerate((RUBIS, SAPHIR, EMERAUDE, RUBIS)):
                b.add(gem, pieces.icosphere(0.035, 0).moved(0.78 + 0.08 * (k % 2), 0.035, -0.1 + k * 0.07))
        hanging_sign(b, 1.85, 2.75, merge(pieces.torus(0.15, 0.04, 16, 5).at(T.rotate_x(math.pi / 2)), pieces.icosphere(0.08, 0).moved(0, 0.19, 0)))
        lantern(b, -0.62, 1.7, 0.3)
    return b.done()


@kit.model("taverne", lods=2, tags=A3 + ("batiment", "taverne"))
def taverne(v):
    """The tavern: a wide timber-framed house, its sign with a tankard, tables, benches and barrels."""
    b = Build("taverne", v.gen, v.lod)
    g = b.gen
    w, d = 6.4, 4.6
    front = d / 2
    shop(b, w, d, ENDUIT_OCRE, TUILE)
    with b.at(T.translate(0, 0.3, front)):
        door(b, 0.0, 1.35, 2.35, double=True)
        for x in (-2.15, 2.15):
            window(b, x, 0.8, 1.25, 1.25, shutters=VOLET)
        tankard = merge(pieces.box(0.22, 0.28, 0.04).moved(-0.03, -0.15, 0), pieces.torus(0.075, 0.022, 10, 4).at(T.translate(0.12, -0.01, 0), T.rotate_x(math.pi / 2)),
                        *[pieces.icosphere(0.065, 1).at(T.translate(x, 0.16, 0), T.scale(1, 0.9, 0.5)) for x in (-0.1, -0.02, 0.06)])
        hanging_sign(b, -0.95, 2.95, tankard)
        for x in (-0.98, 0.98):
            lantern(b, x, 1.7, 0.28)
    for x, turn in ((-2.2, 0.08), (2.3, -0.1)):
        with b.at(T.translate(x, 0, front + 1.45), T.rotate_y(turn)):
            b.add(PLANCHE, *[tones(pieces.box(1.5, 0.06, 0.22, bevel=0.012), g, 0.18).moved(0, 0.72, z) for z in (-0.23, 0.0, 0.23)])
            b.add(PLANCHE_SOMBRE, *[pieces.beam((s * 0.55, 0.0, z * 1.6), (s * 0.55, 0.72, z * 0.5), 0.08) for s in (-1, 1) for z in (-0.2, 0.2)])
            bench(b, 0.0, 0.66, 1.4)
            bench(b, 0.0, -0.66, 1.4)
            for k in range(2):
                b.add(PLANCHE_CLAIRE, pieces.cylinder(0.06, 0.15, 8).moved(-0.4 + k * 0.75, 0.78, 0.05 - k * 0.1))
                b.add(MARBRE, pieces.cylinder(0.062, 0.025, 8).moved(-0.4 + k * 0.75, 0.93, 0.05 - k * 0.1))
    placed_barrels(b, [(-w / 2 - 0.55, 0.0, 1.3), (-w / 2 - 0.55, 0.0, 0.5), (-w / 2 - 0.55, 0.8, 0.9)])
    return b.done()


@kit.model("ecole", lods=2, tags=A3 + ("batiment",))
def ecole(v):
    """The school: a long low house with tall windows, a little bell gable, a fenced yard."""
    b = Build("ecole", v.gen, v.lod)
    g = b.gen
    W, D, H = 7.6, 4.6, 3.2
    front = D / 2
    b.add(SOUBASSEMENT, tones(pieces.box(W + 0.3, 0.4, D + 0.3, bevel=0.05), g, 0.1))
    with b.at(T.translate(0, 0.4, 0)):
        walls(b, W, D, H, ENDUIT)
        quoins(b, W, D, 0.0, H)
        with b.at(T.translate(0, 0, front)):
            door(b, 0.0, 1.2, 2.55)
            for x in (-2.75, -1.45, 1.45, 2.75):
                window(b, x, 0.85, 0.8, 1.6, arched=True, shutters=None)
        for side, out in ((math.pi / 2, W / 2), (-math.pi / 2, W / 2)):
            with b.at(T.rotate_y(side), T.translate(0, 0, out)):
                for x in (-1.0, 1.0):
                    window(b, x, 0.85, 0.75, 1.4, arched=True)
        with b.at(T.translate(0, 0, -front), T.rotate_y(math.pi)):
            for x in (-2.2, 0.0, 2.2):
                window(b, x, 0.85, 0.85, 1.5, arched=True)
    top = 0.4 + H
    cornice(b, W, D, top, h=0.16)
    gable_roof(b, TUILE, W, D, 1.9, top + 0.14, ENDUIT)
    with b.at(T.translate(0, top + 1.75, 0.3)):
        b.add(ENDUIT, pieces.box(1.0, 1.35, 0.5).moved(0, 0, 0))
        b.add(BRONZE, pieces.lathe([(0.24, 0.0), (0.18, 0.08), (0.13, 0.28), (0.0, 0.35)], 10).moved(0, 0.62, 0.3))
        b.add(NOIR, pieces.beam((-0.4, 1.0, 0.3), (0.4, 1.0, 0.3), 0.07))
        with b.at(T.translate(0, 1.33, 0), T.rotate_y(math.pi / 2)):
            tiled_roof(b, TUILE, (0.45, 0.7), (0.45, 0.04), 0.55, 0.0, row=0.22, tile=0.3, lip=0.035)
    pickets = []
    for x in np.arange(-W / 2 - 0.6, W / 2 + 0.7, 0.28):
        if abs(x) > 0.85:
            pickets.append(pieces.hull([(x - 0.05, 0, front + 1.9), (x + 0.05, 0, front + 1.9), (x - 0.05, 0.75, front + 1.9),
                                        (x + 0.05, 0.75, front + 1.9), (x, 0.86, front + 1.9), (x - 0.05, 0, front + 1.95),
                                        (x + 0.05, 0, front + 1.95), (x - 0.05, 0.75, front + 1.95), (x + 0.05, 0.75, front + 1.95)]))
    for s in (-1, 1):
        pickets.append(pieces.beam((s * 0.85, 0.55, front + 1.87), (s * (W / 2 + 0.65), 0.55, front + 1.87), 0.07, 0.05))
    b.add(PLANCHE_CLAIRE, *[tones(p, g, 0.15) for p in pickets])
    bench(b, -2.2, front + 0.75, 1.4)
    b.socket("porte", T.translate(0, 0.4, front + 0.5))
    return b.done()


@kit.model("entrepot", lods=2, tags=A3 + ("batiment", "port"))
def entrepot(v):
    """The warehouse of the port: thick stone walls, wide doors, a loft hatch with its hoist, the
    goods waiting outside."""
    b = Build("entrepot", v.gen, v.lod)
    g = b.gen
    W, D, H = 6.4, 8.0, 3.8
    front = D / 2
    b.add(SOUBASSEMENT, tones(pieces.box(W + 0.35, 0.3, D + 0.35, bevel=0.05), g, 0.1))
    with b.at(T.translate(0, 0.3, 0)):
        walls(b, W, D, H, TAILLE, stone=True, openings={"front": [(-1.65, 1.65, 0.0, 3.4)]})
        with b.at(T.translate(0, 0, front)):
            door(b, 0.0, 2.6, 3.2, double=True, step=False)
        for side in (1, -1):
            with b.at(T.translate(side * W / 2, 0, 0), T.rotate_y(side * math.pi / 2)):
                for x in (-2.4, 0.0, 2.4):
                    window(b, x, 1.9, 0.7, 0.8)
    top = 0.3 + H
    cornice(b, W, D, top, h=0.18)
    with b.at(T.rotate_y(math.pi / 2)):
        gable_roof(b, TUILE, D, W, 2.3, top + 0.16, TAILLE, overhang=0.45)
    with b.at(T.translate(0, 0, front + 0.19)):
        door(b, 0.0, 1.1, 1.2, arched=False, y=top + 0.45, step=False)
        b.add(BOISERIE, pieces.beam((0, top + 1.95, -0.2), (0, top + 1.95, 1.3), 0.18),
              pieces.beam((0, top + 1.3, 0.0), (0, top + 1.9, 0.9), 0.1))
        b.add(CORDE, pieces.rope((0, top + 1.85, 1.2), (0, 2.0, 1.2), radius=0.02, sag=0.0))
        b.add(NOIR, pieces.torus(0.11, 0.03, 10, 5).at(T.translate(0, top + 1.8, 1.2), T.rotate_z(math.pi / 2)))
    placed_crates(b, [(-2.3, front + 0.65, 0.8, 0.1), (-2.25, front + 0.6, 0.55, 0.5), (2.2, front + 0.55, 0.65, -0.25), (-1.55, front + 1.1, 0.5, 0.8)])
    with b.at(T.translate(0, 1.45, front + 1.39)):
        for mesh, mat in crate(g, 0.7):
            b.add(mat, mesh)
    b.add(CORDE, *[pieces.rope((0, 2.45, front + 1.39), (sx * 0.3, 2.0, front + 1.39 + sz * 0.25), radius=0.012) for sx in (-1, 1) for sz in (-1, 1)])
    placed_barrels(b, [(2.6, 0.0, front + 1.25), (1.95, 0.0, front + 1.35)])
    sack(b, -2.9, 0.0, front + 1.2, 1.2)
    lantern(b, 1.75, 2.3, front + 0.3)
    b.socket("porte", T.translate(0, 0.3, front + 0.5))
    return b.done()


@kit.model("serre", lods=2, tags=A3 + ("batiment",))
def serre(v):
    """The glasshouse of the spices: a low stone wall, a slender iron frame, the plants in beds."""
    b = Build("serre", v.gen, v.lod)
    g = b.gen
    W, D, H = 6.0, 3.6, 2.0
    for s in (-1, 1):
        b.add(TAILLE, tones(pieces.box(W, 0.55, 0.22, bevel=0.03), g, 0.1).moved(0, 0, s * (D / 2 - 0.11)))
        b.add(TAILLE, tones(pieces.box(0.22, 0.55, D - 0.4, bevel=0.03), g, 0.1).moved(s * (W / 2 - 0.11), 0, 0))
    frame = []
    for x in np.linspace(-W / 2 + 0.08, W / 2 - 0.08, 9):
        for s in (-1, 1):
            frame.append(pieces.beam((x, 0.55, s * (D / 2 - 0.1)), (x, H, s * (D / 2 - 0.1)), 0.05))
            frame.append(pieces.beam((x, H, s * (D / 2 - 0.1)), (x, H + 1.0, 0.0), 0.05))
    for yy, z in ((0.57, D / 2 - 0.1), (1.35, D / 2 - 0.1), (H, D / 2 - 0.1), (H + 0.5, (D / 2 - 0.1) / 2)):
        for s in (-1, 1):
            frame.append(pieces.beam((-W / 2 + 0.08, yy, s * z), (W / 2 - 0.08, yy, s * z), 0.05))
    frame.append(pieces.beam((-W / 2, H + 1.0, 0), (W / 2, H + 1.0, 0), 0.09))
    for s in (-1, 1):
        for z in (-0.8, 0.0, 0.8):
            frame.append(pieces.beam((s * (W / 2 - 0.08), 0.55, z), (s * (W / 2 - 0.08), H + 1.0 - abs(z) / (D / 2), z), 0.05))
    b.add(M("fer_blanc", 0xE4E0D4, 0.5, 0.4), *frame)
    b.add(PLANCHE_SOMBRE, pieces.box(W - 0.6, 0.3, D - 0.9).moved(0, 0, 0))
    b.add(M("terre", 0x5A3E2A, 0.98), pieces.box(W - 0.7, 0.05, D - 1.0).moved(0, 0.3, 0))
    n = 44 if b.close else 14
    for k in range(n):
        x, z = g.uniform(-W / 2 + 0.6, W / 2 - 0.6), g.uniform(-D / 2 + 0.7, D / 2 - 0.7)
        size = g.uniform(0.18, 0.4)
        b.add(FEUILLAGE if k % 2 else FEUILLAGE_SOMBRE, tones(pieces.blob(size, g, 0).at(T.translate(x, 0.35 + size * 0.7, z), T.scale(1, 1.2, 1)), g, 0.3))
        if k % 4 == 0:
            heap(b, FRUIT_ROUGE if k % 8 else JAUNE_EPICE, x, 0.35 + size * 1.3, z, 0.15, 0.15, 5, 0.045)
    b.socket("porte", T.translate(W / 2 + 0.3, 0, 0))
    return b.done()


# ---------------------------------------------------------------------- streets, quays, square
@kit.model("rue_pavee", variants=4, lods=2, tags=A3 + ("decor", "rue"))
def rue_pavee(v):
    """A 4 m square of cobbles. Variants a and b have a kerb on both sides (along x): a narrow street,
    to lay end to end. c has a kerb on its +z side only, for the sides of a wider street; d has none
    (the middle of a street, a square)."""
    b = Build("rue_pavee", v.gen, v.lod)
    g = b.gen
    b.add(MORTIER, pieces.box(4.0, 0.05, 4.0))
    kerbs = {0: (-1, 1), 1: (-1, 1), 2: (1,), 3: ()}[v.index]
    for s in kerbs:
        b.add(TAILLE, *[tones(pieces.box(0.98, 0.14, 0.24, bevel=0.03), g, 0.14).moved(-1.5 + k, 0, s * 1.88) for k in range(4)])
    if not b.close:
        return b.done()
    z0, z1 = (-1.76 if -1 in kerbs else -1.98), (1.76 if 1 in kerbs else 1.98)
    nz = 11 if len(kerbs) == 2 else 12
    step = (z1 - z0) / nz
    for r in range(nz):
        x = -2.0 + (0.17 if r % 2 else 0.0)
        while x < 1.98:
            w = min(2.0 - x, g.uniform(0.27, 0.4))
            if w > 0.08:
                hx, hz, h = (w - 0.03) / 2, (step - 0.03) / 2, g.uniform(0.05, 0.075)
                stone = pieces.hull([(sx * (hx - cut), y, sz * (hz - cut)) for y, cut in ((0.0, 0.0), (h, 0.028))
                                     for sx in (-1, 1) for sz in (-1, 1)])
                b.add(PAVE, tones(stone, g, 0.22).moved(x + w / 2, 0.015, z0 + (r + 0.5) * step))
            x += w
    return b.done()


QUAY_H, QUAY_W, QUAY_L = 2.67, 4.0, 4.0


def quay_block(b: Build, width: float, length: float):
    """The stone block of a quay, its face towards +z (the water), y = 0 on the sea bed."""
    g = b.gen
    b.add(MORTIER, pieces.box(width - 0.14, QUAY_H - 0.2, length - 0.14))
    algae = lambda c, n: (0.32, 0.42, 0.34) if c[1] < 1.35 else ((0.55, 0.6, 0.55) if c[1] < 1.8 else (1, 1, 1))
    for side, span, out in ((0.0, width, length / 2), (math.pi / 2, length, width / 2), (-math.pi / 2, length, width / 2),
                            (math.pi, width, length / 2)):
        with b.at(T.rotate_y(side), T.translate(0, 0, out - 0.05)):
            rows = 6 if b.close else 1
            h = (QUAY_H - 0.2) / rows
            for r in range(rows):
                x = -span / 2
                while x < span / 2 - 0.02:
                    w = g.uniform(0.75, 1.2) if b.close else span
                    if span / 2 - (x + w) < 0.4:
                        w = span / 2 - x
                    stone = pieces.box(w - 0.025, h - 0.025, 0.12, bevel=0.025).moved(x + w / 2, r * h, 0)
                    b.add(TAILLE, tones(stone.painted(algae), g, 0.14))
                    x += w
    x = -width / 2
    while x < width / 2 - 0.02:
        w = min(width / 2 - x, 1.0)
        for z, d in ((length / 2 - 0.3, 0.72), (length / 2 - 1.2, 1.04), (length / 2 - 2.3, 1.12), (length / 2 - 3.45, 1.14)):
            if z - d / 2 >= -length / 2 - 0.05:
                b.add(TAILLE, tones(pieces.box(w - 0.03, 0.2, d - 0.03, bevel=0.035), g, 0.12).moved(x + w / 2, QUAY_H - 0.2, z))
        x += w


def bollard(b: Build, x: float, z: float):
    b.add(NOIR, pieces.lathe([(0.17, 0.0), (0.12, 0.08), (0.11, 0.3), (0.18, 0.38), (0.16, 0.46), (0.0, 0.5)], 10).moved(x, QUAY_H, z))


@kit.model("quai", variants=2, lods=2, ground=0.05, tags=A3 + ("batiment", "port"))
def quai(v):
    """A 4 m length of the stone quay, to put side by side along x, the water at +z. Its deck is at
    the height of the pier (socket_pont): bollards, a mooring ring, crates or barrels."""
    b = Build("quai", v.gen, v.lod)
    quay_block(b, QUAY_W, QUAY_L)
    bollard(b, -1.2, QUAY_L / 2 - 0.35)
    b.add(NOIR, iron_ring(0.7, QUAY_H - 0.55, QUAY_L / 2 + 0.09, 0.14))
    if v.index == 0:
        b.add(CORDE, *[pieces.torus(0.24 - k * 0.015, 0.03, 12, 4).moved(1.2, QUAY_H + 0.03 + k * 0.055, QUAY_L / 2 - 0.55) for k in range(3)])
        with b.at(T.translate(0.6, QUAY_H, -0.8)):
            placed_crates(b, [(0.0, 0.0, 0.7, 0.2), (0.7, 0.25, 0.5, -0.4)])
    else:
        placed_barrels(b, [(0.9, QUAY_H, -0.6), (1.6, QUAY_H, -0.5), (1.25, QUAY_H, -1.2)])
        sack(b, -0.9, QUAY_H, -1.0, 1.1)
    b.socket("pont", T.translate(0, QUAY_H, 0))
    return b.done()


@kit.model("quai_escalier", lods=2, ground=0.05, tags=A3 + ("batiment", "port"))
def quai_escalier(v):
    """A length of quay with a stair going down to the water, for the rowboats."""
    b = Build("quai_escalier", v.gen, v.lod)
    g = b.gen
    quay_block(b, QUAY_W, QUAY_L)
    steps = 7
    for k in range(steps):
        h = QUAY_H - (k + 1) * 0.26
        b.add(TAILLE, tones(pieces.box(0.46, h, 1.05, bevel=0.025), g, 0.1).moved(1.7 - k * 0.46, 0, QUAY_L / 2 + 0.52))
    b.add(NOIR, iron_ring(-1.0, 1.2, QUAY_L / 2 + 1.08, 0.13))
    bollard(b, -1.3, QUAY_L / 2 - 0.35)
    lamp = QUAY_H
    b.add(NOIR, pieces.beam((1.5, lamp, QUAY_L / 2 - 0.4), (1.5, lamp + 2.3, QUAY_L / 2 - 0.4), 0.09, sides=8))
    lantern(b, 1.5, lamp + 2.05, QUAY_L / 2 - 0.18)
    b.socket("pont", T.translate(0, QUAY_H, 0))
    return b.done()


@kit.model("grue_port", lods=2, tags=A3 + ("batiment", "port"))
def grue_port(v):
    """The wooden crane of the quay: a treadwheel, a jib turning on its post (the node 'fleche',
    around y), a crate hanging."""
    b = Build("grue_port", v.gen, v.lod)
    g = b.gen
    b.add(TAILLE, tones(pieces.cylinder(1.35, 0.5, 12), g, 0.12))
    b.add(BOISERIE, pieces.beam((0, 0.5, 0), (0, 3.9, 0), 0.34, sides=8),
          *[pieces.beam((1.0 * math.cos(a), 0.5, 1.0 * math.sin(a)), (0, 2.0, 0), 0.14) for a in (0.8, 2.3, 3.9, 5.5)])
    wheel = []
    for x in (-0.32, 0.32):
        wheel.append(pieces.torus(0.95, 0.07, 20 if b.close else 10, 4).at(T.translate(x - 0.6, 3.0, -0.0), T.rotate_z(math.pi / 2)))
        wheel += [pieces.beam((x - 0.6, 3.0, 0), (x - 0.6, 3.0 + 0.95 * math.cos(a), 0.95 * math.sin(a)), 0.07) for a in np.arange(6) * TAU / 6]
    wheel += [pieces.beam((-0.95, 3.0 + 0.95 * math.cos(a), 0.95 * math.sin(a)), (-0.25, 3.0 + 0.95 * math.cos(a), 0.95 * math.sin(a)), 0.09, 0.04)
              for a in np.arange(14) * TAU / 14]
    wheel.append(pieces.beam((-1.05, 3.0, 0), (0.1, 3.0, 0), 0.14, sides=8))
    b.add(PLANCHE_SOMBRE, *[tones(w, g, 0.15) for w in wheel], node="fleche")
    b.add(BOISERIE, pieces.beam((0, 2.7, -1.3), (0, 4.7, 3.3), 0.24), pieces.beam((0, 3.9, 0), (0, 4.45, 2.6), 0.12),
          pieces.beam((0, 3.9, 0), (0, 2.75, -1.25), 0.14), node="fleche")
    b.add(CORDE, pieces.rope((-0.6, 3.95, 0), (0, 4.72, 3.25), radius=0.022), pieces.rope((0, 4.65, 3.3), (0, 2.45, 3.3), radius=0.022),
          *[pieces.rope((0, 2.45, 3.3), (sx * 0.28, 2.02, 3.3 + sz * 0.24), radius=0.012) for sx in (-1, 1) for sz in (-1, 1)], node="fleche")
    b.add(NOIR, pieces.torus(0.12, 0.035, 10, 5).at(T.translate(0, 4.66, 3.3), T.rotate_z(math.pi / 2)), node="fleche")
    with b.at(T.translate(0, 1.47, 3.3)):
        for mesh, mat in crate(g, 0.68):
            b.add(mat, mesh, node="fleche")
    b.socket("charge", T.translate(0, 1.47, 3.3))
    return b.done()


@kit.model("fontaine", lods=2, tags=A3 + ("decor", "place"))
def fontaine(v):
    """The fountain of the square: an octagonal basin, two bowls on a carved stem, the water falling."""
    b = Build("fontaine", v.gen, v.lod)
    g = b.gen
    sides = 8
    b.add(SOUBASSEMENT, tones(pieces.cylinder(2.35, 0.16, sides, start=TAU / 16), g, 0.1))
    for k in range(sides):
        with b.at(T.rotate_y(k * TAU / sides), T.translate(0, 0.16, 1.8)):
            b.add(TAILLE, tones(pieces.box(1.52, 0.5, 0.28, bevel=0.04), g, 0.12))
            b.add(MARBRE, pieces.box(1.62, 0.1, 0.4, bevel=0.03).moved(0, 0.5, 0))
            if b.close:
                b.add(MARBRE, pieces.box(0.8, 0.26, 0.05, bevel=0.015).moved(0, 0.12, 0.15))
    b.add(EAU, pieces.cylinder(1.78, 0.06, sides, start=TAU / 16).moved(0, 0.5, 0))
    b.add(TAILLE, pieces.lathe([(0.55, 0.16), (0.42, 0.5), (0.22, 0.8), (0.2, 1.3), (0.34, 1.45)], 12))
    b.add(MARBRE, tones(pieces.lathe([(0.25, 1.4), (0.7, 1.55), (1.0, 1.75), (1.02, 1.86), (0.9, 1.86), (0.5, 1.72), (0.0, 1.7)], 16), g, 0.05))
    b.add(EAU, pieces.cylinder(0.86, 0.04, 16).moved(0, 1.77, 0))
    b.add(TAILLE, pieces.lathe([(0.22, 1.7), (0.13, 2.0), (0.12, 2.4), (0.24, 2.52)], 10))
    b.add(MARBRE, pieces.lathe([(0.15, 2.48), (0.42, 2.6), (0.55, 2.74), (0.47, 2.76), (0.0, 2.64)], 12))
    b.add(OR, pieces.lathe([(0.06, 2.64), (0.14, 2.85), (0.1, 2.98), (0.04, 3.02), (0.1, 3.14), (0.0, 3.3)], 10))
    falls = []
    for r0, y0, r1, y1, n in ((0.52, 2.72, 0.78, 1.8, 6), (0.99, 1.82, 1.4, 0.56, 8)):
        for k in range(n):
            a = k * TAU / n + 0.2
            path = [(r * math.cos(a), y, r * math.sin(a)) for r, y in ((r0, y0), (r0 + (r1 - r0) * 0.55, y0 - (y0 - y1) * 0.3), (r1, y1))]
            falls.append(pieces.sweep(pieces.curve(path, 7), np.linspace(0.028, 0.016, 7 if len(pieces.curve(path, 7)) == 7 else len(pieces.curve(path, 7))), sides=5))
            falls.append(pieces.torus(0.09, 0.012, 10, 3).moved(r1 * math.cos(a), y1, r1 * math.sin(a)))
    b.add(M("eau_vive", 0xA8D8E0, 0.15), *falls)
    return b.done()


@kit.model("statue", lods=2, tags=A3 + ("monument", "place"))
def statue(v):
    """The statue of the square: the founder in bronze, the lantern raised, on a tall plinth with its
    plaque."""
    b = Build("statue", v.gen, v.lod)
    g = b.gen
    b.add(SOUBASSEMENT, pieces.box(2.3, 0.22, 2.3, bevel=0.06))
    b.add(TAILLE, pieces.box(1.8, 0.22, 1.8, bevel=0.05).moved(0, 0.22, 0))
    b.add(TAILLE, tones(pieces.box(1.3, 1.5, 1.3, bevel=0.05), g, 0.06).moved(0, 0.44, 0))
    cornice(b, 1.3, 1.3, 1.94, material=MARBRE, h=0.16)
    b.add(MARBRE, pieces.box(1.2, 0.2, 1.2, bevel=0.05).moved(0, 2.1, 0))
    b.add(BRONZE, pieces.box(0.8, 0.5, 0.04, bevel=0.01).moved(0, 0.95, 0.66))
    b.add(OR, *[pieces.box(w, 0.035, 0.01).moved(0, y, 0.685) for w, y in ((0.55, 1.3), (0.62, 1.2), (0.4, 1.1))])
    sides = 12 if b.close else 7
    bronze = M("bronze_patine", 0x5E8A70, 0.5, 0.55)
    with b.at(T.translate(0, 2.3, 0)):
        for s in (-1, 1):
            b.add(bronze, pieces.sweep([(s * 0.17, 0.0, 0.04 * s), (s * 0.14, 0.5, 0.02), (s * 0.11, 0.98, 0.0)], (0.1, 0.12, 0.14), sides=sides))
            b.add(bronze, pieces.box(0.2, 0.09, 0.34, bevel=0.03).moved(s * 0.17, 0, 0.1 + 0.04 * s))
        b.add(bronze, pieces.lathe([(0.0, 0.88), (0.26, 0.94), (0.2, 1.12), (0.28, 1.45), (0.3, 1.56), (0.13, 1.68), (0.09, 1.76)], sides))
        cape = pieces.sheet(1, 1, 6, 6, bend=None)
        cape = cape.displaced(lambda p: np.stack((p[:, 0] * (0.55 + 0.55 * (0.5 - (p[:, 1] - 0.5))),
                                                  1.58 - (1 - p[:, 1]) * 1.35,
                                                  -0.22 - 0.32 * (1 - p[:, 1]) - 0.07 * np.sin(p[:, 0] * 19) * (1 - p[:, 1])), axis=1))
        b.add(M("bronze_cape", 0x527A64, 0.55, 0.5, double_sided=True), cape)
        b.add(bronze, tones(pieces.icosphere(0.17, 2), g, 0.04).moved(0, 1.91, 0.02))
        b.add(bronze, pieces.lathe([(0.3, 0.0), (0.19, 0.05), (0.15, 0.15), (0.0, 0.18)], sides).moved(0, 2.02, 0.0))
        raised = [(0.27, 1.52, 0.0), (0.52, 1.72, 0.14), (0.6, 2.12, 0.24)]
        rest = [(-0.27, 1.52, 0.0), (-0.42, 1.18, 0.02), (-0.36, 0.92, 0.18)]
        for arm in (raised, rest):
            b.add(bronze, pieces.sweep(arm, (0.11, 0.085, 0.06), sides=sides), pieces.icosphere(0.075, 1).moved(*arm[-1]))
        b.add(bronze, pieces.box(0.16, 0.26, 0.05, bevel=0.01).moved(-0.36, 0.82, 0.26))
        lx, ly, lz = 0.6, 2.2, 0.24
        b.add(bronze, pieces.cone(0.13, 0.11, 4, start=math.pi / 4).moved(lx, ly + 0.26, lz), pieces.box(0.17, 0.03, 0.17).moved(lx, ly, lz),
              *[pieces.box(0.025, 0.24, 0.025).moved(lx + sx * 0.07, ly + 0.02, lz + sz * 0.07) for sx in (-1, 1) for sz in (-1, 1)])
        b.add(LAMPE, pieces.box(0.11, 0.18, 0.11).moved(lx, ly + 0.05, lz), node="lumiere")
    return b.done()


@kit.model("charrette", variants=3, tags=A3 + ("meuble", "vehicule"))
def charrette(v):
    """A two-wheeled cart with its shafts: empty, loaded with sacks, loaded with barrels. Its wheels
    are the node 'roues' (turning around x), socket_attelage is between the shafts."""
    b = Build("charrette", v.gen, v.lod)
    g = b.gen
    R, y = 0.55, 0.72
    b.add(PLANCHE, *[tones(pieces.box(0.19, 0.06, 1.9, bevel=0.012), g, 0.2).moved(-0.5 + k * 0.2, y, -0.1) for k in range(6)])
    for s in (-1, 1):
        b.add(PLANCHE_SOMBRE, pieces.beam((s * 0.62, y + 0.02, -1.05), (s * 0.62, y + 0.02, 0.9), 0.08),
              pieces.beam((s * 0.55, y + 0.02, 0.85), (s * 0.34, 0.55, 2.3), 0.07, sides=6))
        for z in (-1.0, -0.4, 0.2, 0.82):
            b.add(PLANCHE_SOMBRE, pieces.beam((s * 0.62, y, z), (s * 0.66, y + 0.48, z), 0.06))
        b.add(PLANCHE, *[tones(pieces.beam((s * (0.63 + h * 0.08), y + h, -1.05), (s * (0.63 + h * 0.08), y + h, 0.9), 0.035, 0.13), g, 0.2) for h in (0.2, 0.42)])
    b.add(PLANCHE, *[tones(pieces.box(1.3, 0.13, 0.04), g, 0.2).moved(0, y + h, -1.04) for h in (0.1, 0.3)])
    b.add(NOIR, pieces.beam((-0.85, R, -0.15), (0.85, R, -0.15), 0.07, sides=8))
    b.add(PLANCHE_SOMBRE, pieces.box(0.4, 0.14, 0.14).moved(-0.4, R, -0.15), pieces.box(0.4, 0.14, 0.14).moved(0.4, R, -0.15))
    n = 16 if b.close else 9
    for s in (-1, 1):
        x = s * 0.77
        rim = pieces.torus(R - 0.04, 0.055, n, 4).at(T.translate(x, R, -0.15), T.rotate_z(math.pi / 2))
        spokes = [pieces.beam((x, R, -0.15), (x, R + (R - 0.05) * math.cos(a), -0.15 + (R - 0.05) * math.sin(a)), 0.055) for a in np.arange(8) * TAU / 8]
        hub = pieces.cylinder(0.11, 0.18, 10).at(T.translate(x - 0.09, R, -0.15), T.rotate_z(-math.pi / 2))
        b.add(PLANCHE_SOMBRE, tones(rim, g, 0.12), *spokes, node="roues")
        b.add(NOIR, hub, pieces.torus(R, 0.018, n, 4).at(T.translate(x, R, -0.15), T.rotate_z(math.pi / 2)), node="roues")
    if v.index == 1:
        for x, z, k in ((-0.28, -0.7, 1.0), (0.3, -0.6, 0.9), (-0.25, -0.1, 0.95), (0.27, 0.05, 1.05), (0.0, 0.55, 1.0)):
            sack(b, x, y + 0.06, z, k)
    elif v.index == 2:
        for x, z in ((-0.3, -0.65), (0.32, -0.55), (0.0, 0.1)):
            with b.at(T.translate(x, y + 0.06, z), T.scale(0.85, 0.85, 0.85)):
                for mesh, mat in barrel(g):
                    b.add(mat, mesh)
    b.socket("attelage", T.translate(0, 0.55, 2.2))
    return b.done({"roues": (0.0, R, -0.15)})


# ---------------------------------------------------------------------- goods
@kit.model("pieces_or", variants=2, ground=0.01, tags=A3 + ("ressource",))
def pieces_or(v):
    """Coins: gold, or silver."""
    b = Build("pieces_or", v.gen, v.lod)
    coins(b, 0.0, 0.0, 0.0, stacks=8, spread=0.13, material=OR if v.index == 0 else ARGENT)
    return b.done()


@kit.model("lingots", variants=2, tags=A3 + ("ressource",))
def lingots(v):
    """Ingots stacked: gold, or silver."""
    b = Build("lingots", v.gen, v.lod)
    metal = OR if v.index == 0 else ARGENT
    for level, count in enumerate((3, 2, 1)):
        for k in range(count):
            x = (k - (count - 1) / 2) * 0.13
            bar = pieces.hull([(sx * w, yy, sz * d) for yy, w, d in ((0.0, 0.058, 0.13), (0.06, 0.04, 0.11)) for sx in (-1, 1) for sz in (-1, 1)])
            b.add(metal, tones(bar, b.gen, 0.08).moved(x, level * 0.062, 0))
    return b.done()


@kit.model("bijoux", tags=A3 + ("ressource",))
def bijoux(v):
    """An open casket of jewels."""
    b = Build("bijoux", v.gen, v.lod)
    g = b.gen
    b.add(PLANCHE_SOMBRE, pieces.box(0.44, 0.18, 0.3, bevel=0.025))
    b.add(M("velours", 0x5A1F2E, 0.95), pieces.box(0.4, 0.02, 0.26).moved(0, 0.17, 0))
    lid = pieces.hull([(sx * 0.22, yy, zz) for sx in (-1, 1) for yy, zz in ((0.0, 0.0), (0.0, 0.3), (0.09, 0.05), (0.09, 0.25))])
    b.add(PLANCHE_SOMBRE, lid.at(T.translate(0, 0.19, -0.15), T.rotate_x(-1.9)))
    b.add(OR, *[pieces.box(0.03, 0.19, 0.31).moved(x, 0.0, 0) for x in (-0.14, 0.14)], pieces.box(0.06, 0.07, 0.02).moved(0, 0.08, 0.16),
          *[pieces.torus(0.05, 0.011, 12, 4).moved(g.uniform(-0.13, 0.13), 0.2 + k * 0.008, g.uniform(-0.07, 0.07)) for k in range(5)])
    for k in range(12):
        gem = (RUBIS, SAPHIR, EMERAUDE)[k % 3]
        b.add(gem, pieces.icosphere(g.uniform(0.022, 0.038), 0).moved(g.uniform(-0.15, 0.15), 0.215, g.uniform(-0.09, 0.09)))
    return b.done()


@kit.model("epices", tags=A3 + ("ressource",))
def epices(v):
    """Three sacks of spices from the glasshouse, open."""
    b = Build("epices", v.gen, v.lod)
    sack(b, -0.42, 0.0, 0.0, 1.0, ROSE_EPICE)
    sack(b, 0.12, 0.0, 0.22, 0.95, JAUNE_EPICE)
    sack(b, 0.42, 0.0, -0.22, 1.05, VERT_EPICE)
    return b.done()


@kit.model("vin", tags=A3 + ("ressource",))
def vin(v):
    """A rack of two casks lying, and bottles."""
    b = Build("vin", v.gen, v.lod)
    g = b.gen
    for x in (-0.4, 0.4):
        with b.at(T.translate(x, 0.5, -0.4), T.rotate_x(math.pi / 2)):
            for mesh, mat in barrel(g):
                b.add(mat, mesh)
        b.add(VIN, pieces.cylinder(0.05, 0.02, 8).at(T.translate(x, 0.5, 0.41), T.rotate_x(math.pi / 2)))
    for z in (-0.25, 0.25):
        b.add(PLANCHE_SOMBRE, pieces.beam((-0.85, 0.11, z), (0.85, 0.11, z), 0.1),
              *[pieces.box(0.1, 0.16, 0.14).moved(x, 0, z) for x in (-0.78, 0.0, 0.78)])
    for k in range(5):
        bottle = pieces.lathe([(0.045, 0.0), (0.048, 0.17), (0.018, 0.23), (0.018, 0.3), (0.0, 0.31)], 8)
        b.add(BOUTEILLE, bottle.moved(-0.35 + k * 0.13 + g.uniform(-0.02, 0.02), 0.0, 0.55 + g.uniform(-0.04, 0.04)))
    return b.done()
