"""Age 4, the navigators: the trading post, the palace and the civic buildings of a sea power, the
shipyard, the water mill, the dyke, the gardens, the galleon and the captive balloon. Fronts face +z;
lit windows are in the node 'lumieres', lamps in 'lumiere', flags in 'drapeau'."""

from __future__ import annotations

import math

import numpy as np

from age3 import heap, placed_barrels, placed_crates
from arch import (ARDOISE, BOISERIE, BRONZE, EAU, ENDUIT, ENDUIT_OCRE, ENDUIT_ROSE, LAMPE, MARBRE, NOIR, OR,
                  SOUBASSEMENT, TAILLE, TOILE, TUILE, VITRE, VOLET, Build, balustrade, chimney,
                  column, cornice, disc, door, flag, gable_roof, hip_roof, lantern, quoins, sack,
                  stairs, tiled_roof, tones, upright, walls, window)
from common import CORDE, FEUILLAGE, FEUILLAGE_SOMBRE, M, PLANCHE, PLANCHE_CLAIRE, PLANCHE_SOMBRE, TAU, T, kit, lin, merge, pieces

A4 = ("age4",)

BLEU_ROI = M("ardoise_bleue", 0x33507A, 0.65)
GRAVIER = M("gravier", 0xC9B893, 0.95)
TERRE = M("terre", 0x5A3E2A, 0.98)
HERBE_TONDUE = M("herbe_tondue", 0x6E9446, 0.95, tint=True)
COQUE = M("coque", 0x5E4030, 0.8)
FLEURS = (M("fleur", 0xD8485A, 0.7, tint=True), M("fleur_or", 0xE8B830, 0.7), M("fleur_blanche", 0xEDE8DC, 0.7))


def wing(b: Build, w: float, d: float, floors: int, plaster, x: float = 0.0, z: float = 0.0, roof=ARDOISE,
         roof_kind: str = "hip", spacing: float = 1.7, rise: float = 1.9, door_in_front: bool = False,
         ground_h: float = 3.4, floor_h: float = 3.0, shutters=None, base: float = 0.5) -> float:
    """A classical block: a stone ground floor with arched windows, floors of rendered wall with tall
    windows, quoins, cornices and a roof. Returns the height of the eaves."""
    g = b.gen
    with b.at(T.translate(x, 0, z)):
        b.add(SOUBASSEMENT, tones(pieces.box(w + 0.45, base, d + 0.45, bevel=0.06), g, 0.08))
        sides = (("front", 0.0, w, d / 2), ("back", math.pi, w, d / 2), ("right", math.pi / 2, d, w / 2),
                 ("left", -math.pi / 2, d, w / 2))
        counts = {name: max(1, int((span - 0.8) / spacing)) for name, _, span, _ in sides}

        def places(span, n):
            return [(k - (n - 1) / 2) * min(spacing, (span - 0.6) / n) for k in range(n)]

        def bays(name, span):
            xs = places(span, counts[name])
            return [x0 for x0 in xs if not (door_in_front and name == "front" and abs(x0) < 1.1)]

        openings = {name: [(x0 - 0.6, x0 + 0.6, 0.7, 2.75) for x0 in bays(name, span)] for name, _, span, _ in sides}
        if door_in_front:
            openings["front"].append((-1.25, 1.25, 0.0, 3.1))
        with b.at(T.translate(0, base, 0)):
            walls(b, w, d, ground_h, TAILLE, stone=True, openings=openings, block=1.05, course=0.42)
            for name, turn, span, out in sides:
                with b.at(T.rotate_y(turn), T.translate(0, 0, out)):
                    for x0 in bays(name, span):
                        window(b, x0, 0.85, 0.85, 1.75, arched=True)
                    if door_in_front and name == "front":
                        door(b, 0.0, 1.9, 2.9, double=True, step=False)
        y = base + ground_h
        cornice(b, w, d, y, h=0.2, out=0.14)
        y += 0.2
        for floor in range(floors - 1):
            with b.at(T.translate(0, y, 0)):
                walls(b, w - 0.08, d - 0.08, floor_h, plaster)
                for name, turn, span, out in sides:
                    with b.at(T.rotate_y(turn), T.translate(0, 0, out - 0.04)):
                        for x0 in places(span, counts[name]):
                            window(b, x0, 0.6, 0.82, floor_h - 1.25, shutters=shutters if name != "back" else None)
                            if b.close and name == "front" and floor == 0:
                                b.add(TAILLE, pieces.hull([(x0 - 0.55, floor_h - 0.42, 0.0), (x0 + 0.55, floor_h - 0.42, 0.0),
                                                           (x0, floor_h - 0.14, 0.0), (x0 - 0.55, floor_h - 0.42, 0.14),
                                                           (x0 + 0.55, floor_h - 0.42, 0.14), (x0, floor_h - 0.14, 0.14)]))
            quoins(b, w - 0.08, d - 0.08, y, floor_h)
            y += floor_h
            cornice(b, w - 0.08, d - 0.08, y - 0.1, h=0.16 if floor == floors - 2 else 0.1, out=0.14)
        if roof_kind == "hip":
            turn = 0.0 if w >= d else math.pi / 2
            with b.at(T.rotate_y(turn)):
                hip_roof(b, roof, max(w, d), min(w, d), rise, y + 0.08)
        elif roof_kind == "gable":
            gable_roof(b, roof, w, d, rise, y + 0.08, plaster)
        else:
            b.add(SOUBASSEMENT, pieces.box(w - 0.2, 0.18, d - 0.2).moved(0, y, 0))
            for s in (-1, 1):
                balustrade(b, (-w / 2 + 0.1, y + 0.1, s * (d / 2 - 0.1)), (w / 2 - 0.1, y + 0.1, s * (d / 2 - 0.1)), TAILLE)
                balustrade(b, (s * (w / 2 - 0.1), y + 0.1, -d / 2 + 0.1), (s * (w / 2 - 0.1), y + 0.1, d / 2 - 0.1), TAILLE)
    return y


def pediment(b: Build, width: float, y: float, z: float, peak: float, material=MARBRE, emblem=None) -> None:
    half = width / 2
    b.add(material, upright([(-half + 0.3, 0.0), (half - 0.3, 0.0), (0.0, peak - 0.2)], 0.16, z - 0.18).moved(0, y, 0))
    for s in (-1, 1):
        b.add(material, pieces.beam((s * half, y + 0.02, z), (0.0, y + peak, z), 0.45, 0.18, up=(0, 1, 0)))
    b.add(material, pieces.box(width + 0.1, 0.16, 0.45, bevel=0.03).moved(0, y - 0.1, z))
    if emblem is not None:
        with b.at(T.translate(0, y + peak * 0.36, z + 0.02)):
            b.add(OR, emblem)


def portico(b: Build, width: float, columns: int, h: float, z: float, y: float, peak: float, emblem=None) -> None:
    """Columns carrying an entablature and a pediment in front of a facade at depth z."""
    for x in np.linspace(-width / 2 + 0.35, width / 2 - 0.35, columns):
        column(b, x, z + 1.0, y, h, 0.28)
    b.add(MARBRE, pieces.box(width + 0.3, 0.45, 1.5, bevel=0.03).moved(0, y + h, z + 0.6))
    pediment(b, width + 0.6, y + h + 0.55, z + 1.25, peak, emblem=emblem)
    with b.at(T.translate(0, y + h + 0.45, z + 0.55), T.rotate_y(math.pi / 2)):
        tiled_roof(b, ARDOISE, (0.85, width / 2 + 0.25), (0.85, 0.05), peak - 0.05, 0.1)


def star(r: float, points: int = 8):
    outline = [(r * (1.0 if k % 2 == 0 else 0.45) * math.sin(k * math.pi / points),
                r * (1.0 if k % 2 == 0 else 0.45) * math.cos(k * math.pi / points)) for k in range(2 * points)]
    return upright(outline, 0.06)


def crown(r: float):
    """The crown of the island, in the x-y plane."""
    band = pieces.box(1.6 * r, 0.3 * r, 0.08).moved(0, -0.5 * r, 0)
    tips = [upright([(x - 0.24 * r, -0.2 * r), (x + 0.24 * r, -0.2 * r), (x * 1.15, r * (0.75 if abs(x) < 0.1 else 0.55))], 0.06)
            for x in (-0.55 * r, 0.0, 0.55 * r)]
    return merge(band, *tips)


def tree_box(b: Build, x: float, z: float) -> None:
    """A clipped tree in a square planter."""
    b.add(TAILLE, pieces.box(0.6, 0.45, 0.6, bevel=0.05).moved(x, 0, z))
    b.add(BOISERIE, pieces.cylinder(0.07, 0.7, 6).moved(x, 0.45, z))
    b.add(FEUILLAGE_SOMBRE, tones(pieces.icosphere(0.46, 1), b.gen, 0.24).moved(x, 1.45, z))


# ---------------------------------------------------------------------- trade
@kit.model("comptoir", lods=2, tags=A4 + ("batiment", "port"))
def comptoir(v):
    """The trading post: a long white house under a veranda, the goods of the world on its porch and
    the flag of the island."""
    b = Build("comptoir", v.gen, v.lod)
    g = b.gen
    W, D = 9.0, 5.0
    b.add(PLANCHE_SOMBRE, *[pieces.box(0.24, 0.5, 0.24).moved(x, 0, z) for x in np.linspace(-W / 2, W / 2, 6) for z in (-D / 2, D / 2 + 2.0)])
    b.add(PLANCHE, *[tones(pieces.box(0.3, 0.12, D + 2.4, bevel=0.012), g, 0.18).moved(-W / 2 - 0.15 + 0.31 * k, 0.45, 1.0)
                     for k in range(int((W + 0.5) / 0.31))])
    y = 0.57
    with b.at(T.translate(0, y, -0.2)):
        walls(b, W - 0.6, D - 0.4, 3.0, ENDUIT)
        with b.at(T.translate(0, 0, (D - 0.4) / 2)):
            door(b, 0.0, 1.6, 2.5, arched=False, double=True, step=False)
            for x in (-3.2, -1.8, 1.8, 3.2):
                window(b, x, 0.8, 0.8, 1.45, shutters=VOLET, stone=False)
        for side in (1, -1):
            with b.at(T.translate(side * (W - 0.6) / 2, 0, 0), T.rotate_y(side * math.pi / 2)):
                for x in (-1.1, 1.1):
                    window(b, x, 0.8, 0.8, 1.45, shutters=VOLET, stone=False)
    front = D / 2 + 1.95
    for x in np.linspace(-W / 2 + 0.1, W / 2 - 0.1, 7):
        b.add(MARBRE, pieces.lathe([(0.11, 0.0), (0.085, 0.3), (0.075, 2.5), (0.12, 2.75)], 8).moved(x, y, front))
    b.add(MARBRE, pieces.beam((-W / 2, y + 2.8, front), (W / 2, y + 2.8, front), 0.18, up=(0, 0, 1)))
    for x0, x1 in ((-W / 2 + 0.1, -1.3), (1.3, W / 2 - 0.1)):
        balustrade(b, (x0, y, front), (x1, y, front), material=PLANCHE_CLAIRE, height=0.75)
    b.add(PLANCHE, pieces.hull([(sx * (W / 2 + 0.3), yy, z) for sx in (-1, 1) for yy, z in ((y + 2.85, front + 0.35), (y + 2.98, front + 0.35),
                                                                                          (y + 3.35, D / 2 - 0.4), (y + 3.48, D / 2 - 0.4))]))
    with b.at(T.translate(0, 0, -0.2)):
        hip_roof(b, TUILE, W - 0.4, D - 0.2, 2.2, y + 3.05, overhang=0.6)
    with b.at(T.translate(0, 0, front - 0.5)):
        stairs(b, 2.4, y, 3, material=PLANCHE)
    with b.at(T.translate(0, y, front - 1.1)):
        placed_crates(b, [(-3.6, 0.0, 0.75, 0.15), (-3.55, -0.05, 0.5, 0.6), (-2.75, 0.2, 0.55, -0.3)])
        placed_barrels(b, [(3.7, 0.0, 0.0), (3.0, 0.0, 0.2)])
        sack(b, -1.9, 0.0, 0.1, 1.1, M("cafe", 0x4A2E1C, 0.9))
        sack(b, 2.1, 0.0, 0.25, 1.1, M("sucre", 0xEDE6D6, 0.9))
        sack(b, 1.6, 0.0, -0.2, 0.95)
    with b.at(T.translate(0, y + 0.0, front - 1.1)):
        for k, colour in enumerate((0xB8402E, 0x2F6A8A, 0xD9A640)):
            roll = pieces.cylinder(0.13, 1.1, 9).at(T.translate(-4.1, 0.13 + 0.24 * (k == 2), -0.9 + k % 2 * 0.28), T.rotate_z(-math.pi / 2))
            b.add(TOILE, roll.painted(lin(colour)))
    for x in (-1.15, 1.15):
        lantern(b, x, y + 1.7, D / 2 - 0.1)
    flag(b, W / 2 - 0.9, y + 4.2, -0.6, pole=2.6, size=(1.5, 0.95))
    b.socket("porte", T.translate(0, y, D / 2 + 0.4))
    return b.done()


# ---------------------------------------------------------------------- crown and learning
@kit.model("palais", lods=2, tags=A4 + ("merveille", "monument", "batiment"))
def palais(v):
    """The royal palace: a long body with two wings around a court, a portico with the crown, a blue
    dome, balustrades and flags."""
    b = Build("palais", v.gen, v.lod)
    g = b.gen
    wing(b, 13.0, 7.0, 2, ENDUIT, roof_kind="flat", door_in_front=True, spacing=2.1, base=0.9)
    for s in (-1, 1):
        wing(b, 5.0, 10.0, 2, ENDUIT, x=s * 9.0, z=1.5, roof=BLEU_ROI, spacing=1.9, rise=2.4, base=0.9)
    top = 0.9 + 3.4 + 0.2 + 3.0
    portico(b, 5.6, 4, 5.4, 3.5, 0.9, 1.5, emblem=crown(0.62))
    with b.at(T.translate(0, 0, 3.5 + 1.75 + 1.1)):
        stairs(b, 6.6, 0.9, 5, tread=0.32)
    b.add(TAILLE, pieces.box(4.6, 1.4, 4.6, bevel=0.05).moved(0, top, -0.6))
    drum = pieces.cylinder(2.1, 1.9, 16).moved(0, top + 1.4, -0.6)
    b.add(ENDUIT, drum)
    for k in range(8):
        with b.at(T.translate(0, top + 1.4, -0.6), T.rotate_y(k * TAU / 8 + TAU / 16), T.translate(0, 0, 2.08)):
            window(b, 0.0, 0.3, 0.6, 1.3, arched=True)
        a = k * TAU / 8
        column(b, 2.2 * math.cos(a), -0.6 + 2.2 * math.sin(a), top + 1.4, 1.9, 0.15, MARBRE)
    b.add(MARBRE, pieces.cylinder(2.45, 0.28, 16).moved(0, top + 3.3, -0.6))
    dome = [(2.2, 0.0), (2.15, 0.6), (1.9, 1.3), (1.4, 1.95), (0.7, 2.35), (0.0, 2.45)]
    ribbed = pieces.lathe(dome, 24).painted(lambda c, n: (1, 1, 1) if int((math.atan2(c[2], c[0]) + 4) * 12 / TAU) % 2 else (0.82,) * 3)
    b.add(BLEU_ROI, tones(ribbed, g, 0.06).moved(0, top + 3.58, -0.6))
    for k in range(12):
        a = k * TAU / 12
        b.add(OR, pieces.sweep([(r * math.cos(a), top + 3.58 + y, -0.6 + r * math.sin(a)) for r, y in dome[:-1]], 0.035, sides=4))
    b.add(MARBRE, pieces.cylinder(0.6, 0.25, 12).moved(0, top + 5.95, -0.6))
    for k in range(6):
        a = k * TAU / 6
        column(b, 0.42 * math.cos(a), -0.6 + 0.42 * math.sin(a), top + 6.2, 0.95, 0.07, OR)
    b.add(OR, pieces.lathe([(0.6, 0.0), (0.4, 0.3), (0.12, 0.55), (0.0, 0.62)], 12).moved(0, top + 7.15, -0.6))
    with b.at(T.translate(0, top + 8.3, -0.6)):
        b.add(OR, crown(0.55))
    b.add(LAMPE, pieces.cylinder(0.28, 0.7, 8).moved(0, top + 6.3, -0.6), node="lumiere")
    for s in (-1, 1):
        flag(b, s * 5.9, top + 0.2, 2.9, pole=2.2, size=(1.4, 0.9))
        flag(b, s * 9.0, 0.9 + 6.6 + 2.5, 1.5, pole=1.8, size=(1.2, 0.75))
        tree_box(b, s * 4.3, 5.4)
        tree_box(b, s * 5.8, 5.4)
        lantern(b, s * 1.6, 3.0, 3.6)
    b.socket("porte", T.translate(0, 0.9, 3.9))
    return b.done()


@kit.model("universite", lods=2, tags=A4 + ("batiment",))
def universite(v):
    """The university: two storeys of tall windows, a clock tower with an observatory dome in the
    middle of its roof."""
    b = Build("universite", v.gen, v.lod)
    g = b.gen
    top = wing(b, 13.0, 6.4, 2, ENDUIT_ROSE, door_in_front=True, spacing=2.15, rise=2.0)
    front = 3.2
    portico(b, 3.6, 2, 3.4, front - 0.45, 0.5, 0.95, emblem=star(0.36))
    with b.at(T.translate(0, 0, front + 1.55)):
        stairs(b, 3.8, 0.5, 3)
    with b.at(T.translate(0, top, 0.4)):
        walls(b, 3.0, 3.0, 3.2, ENDUIT_ROSE)
        quoins(b, 3.0, 3.0, 0.0, 3.2)
        cornice(b, 3.0, 3.0, 3.2, h=0.22, out=0.18)
        with b.at(T.translate(0, 2.2, 1.51)):
            b.add(TAILLE, disc(0.62, 0.08, 20))
            b.add(MARBRE, disc(0.52, 0.11, 20))
            b.add(NOIR, pieces.box(0.05, 0.34, 0.02).moved(0, -0.02, 0.08), pieces.box(0.24, 0.05, 0.02).moved(0.1, -0.02, 0.08))
        for turn in (math.pi / 2, -math.pi / 2, math.pi):
            with b.at(T.rotate_y(turn), T.translate(0, 0, 1.5)):
                window(b, 0.0, 1.5, 0.75, 1.3, arched=True)
        b.add(TAILLE, pieces.cylinder(1.45, 0.45, 16).moved(0, 3.42, 0))
        dome = [(1.35, 0.0), (1.25, 0.55), (0.95, 1.0), (0.5, 1.3), (0.0, 1.4)]
        b.add(M("cuivre_vert", 0x5E9C8A, 0.55, 0.35), tones(pieces.lathe(dome, 18), g, 0.1).moved(0, 3.87, 0))
        b.add(VITRE, pieces.hull([(sx * 0.12, y, z) for sx in (-1, 1) for y, z in ((4.0, 1.34), (5.0, 0.86), (5.3, 0.25), (4.0, 1.2), (5.2, 0.2))]))
        b.add(BRONZE, pieces.beam((0, 4.6, 0.6), (0, 5.45, 1.8), 0.26, sides=10), pieces.beam((0, 5.45, 1.8), (0, 5.65, 2.08), 0.34, sides=10))
    b.socket("porte", T.translate(0, 0.5, front + 0.4))
    return b.done()


@kit.model("bibliotheque", lods=2, tags=A4 + ("batiment",))
def bibliotheque(v):
    """The library: tall round-headed windows between pilasters, a pediment with an open book."""
    b = Build("bibliotheque", v.gen, v.lod)
    g = b.gen
    W, D, H, base = 9.4, 6.0, 5.0, 0.8
    front = D / 2
    b.add(SOUBASSEMENT, tones(pieces.box(W + 0.5, base, D + 0.5, bevel=0.07), g, 0.08))
    with b.at(T.translate(0, base, 0)):
        walls(b, W, D, H, ENDUIT_OCRE)
        for name_turn, span, out in ((0.0, W, front), (math.pi, W, front), (math.pi / 2, D, W / 2), (-math.pi / 2, D, W / 2)):
            n = 5 if span == W else 3
            step = (span - 0.7) / n
            with b.at(T.rotate_y(name_turn), T.translate(0, 0, out)):
                for k in range(n + 1):
                    x = -(span - 0.7) / 2 + k * step
                    b.add(TAILLE, pieces.box(0.34, H, 0.14, bevel=0.025).moved(x, 0, 0.05), pieces.box(0.48, 0.22, 0.22, bevel=0.03).moved(x, 0, 0.08),
                          pieces.box(0.48, 0.2, 0.22, bevel=0.03).moved(x, H - 0.2, 0.08))
                for k in range(n):
                    x = -(span - 0.7) / 2 + (k + 0.5) * step
                    if name_turn == 0.0 and k == n // 2:
                        door(b, x, 1.25, 3.0, double=True, step=False)
                    else:
                        window(b, x, 1.0, min(1.05, step - 0.55), 3.2, arched=True)
    top = base + H
    b.add(TAILLE, pieces.box(W + 0.25, 0.4, D + 0.25, bevel=0.03).moved(0, top, 0))
    cornice(b, W + 0.25, D + 0.25, top + 0.4, h=0.18, out=0.2)
    hip_roof(b, ARDOISE, W, D, 1.7, top + 0.58, overhang=0.35)
    book = merge(*[pieces.hull([(s * x, y, z) for x, y in ((0.02, -0.18), (0.52, -0.1), (0.52, 0.3), (0.02, 0.2)) for z in (0.0, 0.07)])
                   for s in (-1, 1)])
    pediment(b, 4.6, top + 0.62, front + 0.2, 1.3, material=TAILLE, emblem=book)
    with b.at(T.translate(0, 0, front + 0.25)):
        stairs(b, 3.2, base, 4)
    for x in (-1.05, 1.05):
        lantern(b, x, base + 2.0, front + 0.3)
    b.socket("porte", T.translate(0, base, front + 0.4))
    return b.done()


@kit.model("theatre", lods=2, tags=A4 + ("batiment",))
def theatre(v):
    """The theatre: a rounded front with its columns and arches, playbills, a red fly tower."""
    b = Build("theatre", v.gen, v.lod)
    g = b.gen
    R, H, base = 4.6, 4.4, 0.6
    half = [(R * math.cos(a), R * math.sin(a)) for a in np.linspace(0, math.pi, 13)]
    b.add(SOUBASSEMENT, pieces.extrude([(x * 1.1, z * 1.1) for x, z in half], base))
    b.add(ENDUIT, tones(pieces.extrude(half, H).moved(0, base, 0), g, 0.04))
    for k in range(7):
        a = math.pi * (k + 0.5) / 7
        with b.at(T.translate(0, base, 0), T.rotate_y(math.pi / 2 - a), T.translate(0, 0, R * math.cos(math.pi / 24) - 0.02)):
            if k in (2, 3, 4):
                door(b, 0.0, 1.15, 2.7, double=True, step=False)
            else:
                window(b, 0.0, 0.9, 0.95, 2.2, arched=True)
                b.add(TOILE, pieces.box(0.5, 0.66, 0.02).moved(0, 0.05, 0.06).painted(lin((0xB8402E, 0x2F6A8A, 0xD9A640, 0x6C8A3C)[k % 4])))
            window(b, 0.0, 3.3, 0.6, 0.75)
    for k in range(8):
        a = math.pi * k / 7
        column(b, (R + 0.25) * math.cos(a), (R + 0.25) * math.sin(a), base, H, 0.22)
    top = base + H
    ring = [(x * 1.13, z * 1.13) for x, z in half]
    b.add(MARBRE, pieces.extrude(ring, 0.4).moved(0, top, 0))
    for (x0, z0), (x1, z1) in zip(ring[:-1], ring[1:]):
        balustrade(b, (x0 * 0.97, top + 0.4, z0 * 0.97), (x1 * 0.97, top + 0.4, z1 * 0.97), height=0.6)
    dome = [(R * f, y) for f, y in ((1.0, 0.0), (0.92, 0.75), (0.68, 1.3), (0.35, 1.68), (0.0, 1.8))]
    cap = pieces.lathe(dome, 24).displaced(lambda p: np.stack((p[:, 0], p[:, 1], np.maximum(p[:, 2], -0.02 * p[:, 1])), axis=1))
    b.add(BLEU_ROI, tones(cap, g, 0.14).moved(0, top + 0.35, 0))
    with b.at(T.translate(0, 0, -2.4)):
        b.add(ENDUIT_ROSE, tones(pieces.box(2 * R + 0.4, H + 3.0, 4.8, bevel=0.04), g, 0.04).moved(0, base, 0))
        b.add(SOUBASSEMENT, pieces.box(2 * R + 0.9, base, 5.3))
        quoins(b, 2 * R + 0.4, 4.8, base, H + 3.0)
        cornice(b, 2 * R + 0.4, 4.8, base + H + 3.0, h=0.25, out=0.22)
        gable_roof(b, BLEU_ROI, 2 * R + 0.4, 4.8, 1.8, base + H + 3.2, ENDUIT_ROSE)
    mask = merge(disc(0.45, 0.12, 14), pieces.icosphere(0.07, 0).moved(-0.17, 0.1, 0.07), pieces.icosphere(0.07, 0).moved(0.17, 0.1, 0.07))
    with b.at(T.translate(0, top + 2.7, 0.06)):
        b.add(OR, mask)
    with b.at(T.translate(0, 0, R + 0.55)):
        stairs(b, 4.4, base, 3)
    for x in (-2.55, 2.55):
        lantern(b, x, base + 2.3, R * 0.9)
    b.socket("porte", T.translate(0, base, R + 0.3))
    return b.done()


@kit.model("douane", lods=2, tags=A4 + ("batiment", "port"))
def douane(v):
    """The customs house on the quay: a square stone block, its great door, the scales and the bales
    waiting to be weighed."""
    b = Build("douane", v.gen, v.lod)
    g = b.gen
    top = wing(b, 6.6, 5.4, 2, ENDUIT, door_in_front=True, roof=ARDOISE, rise=2.0, shutters=VOLET)
    front = 2.7
    flag(b, 0.0, top + 2.0, 0.0, pole=2.4, size=(1.5, 0.95))
    with b.at(T.translate(-2.4, 0, front + 1.3)):
        b.add(BOISERIE, pieces.beam((0, 0, 0), (0, 1.9, 0), 0.14, sides=8), pieces.box(0.7, 0.1, 0.5, bevel=0.02))
        b.add(NOIR, pieces.beam((-0.75, 1.9, 0), (0.75, 1.9, 0), 0.06))
        for s in (-1, 1):
            b.add(NOIR, *[pieces.rope((s * 0.72, 1.9, 0), (s * 0.72 + dx, 1.05, dz), radius=0.008) for dx, dz in ((-0.25, 0), (0.25, 0), (0, 0.25))])
            b.add(BRONZE, pieces.lathe([(0.0, 0.98), (0.2, 1.0), (0.3, 1.07)], 12).moved(s * 0.72, 0, 0))
    placed_crates(b, [(2.2, front + 1.1, 0.8, 0.2), (2.95, front + 0.9, 0.55, -0.3), (2.25, front + 1.05, 0.45, 0.7)])
    placed_barrels(b, [(1.3, 0.0, front + 1.3)])
    sack(b, -1.4, 0.0, front + 1.1, 1.2)
    with b.at(T.translate(0, 0, front + 0.25)):
        stairs(b, 2.8, 0.5, 3)
    b.socket("porte", T.translate(0, 0.5, front + 0.4))
    return b.done()


# ---------------------------------------------------------------------- the sea and the land
@kit.model("chantier_naval", lods=2, tags=A4 + ("batiment", "port", "atelier"))
def chantier_naval(v):
    """The shipyard: a hull half planked on its slip (keel towards +z, the water), scaffolds, a saw
    pit, stacks of timber and a shed."""
    b = Build("chantier_naval", v.gen, v.lod)
    g = b.gen
    for x in (-1.1, 1.1):
        b.add(PLANCHE_SOMBRE, pieces.beam((x, 0.16, -6.5), (x, 0.16, 7.0), 0.3))
    b.add(PLANCHE_SOMBRE, *[tones(pieces.box(3.2, 0.14, 0.34), g, 0.2).moved(0, 0.2, z) for z in np.linspace(-6.2, 6.6, 14)])
    L, B, D = 11.0, 4.2, 2.8
    shape = dict(bow=1.8, stern=0.5, sheer=0.45, bottom=1.6)
    half_beam, gunwale = pieces.hull_shape(L, B, D, **shape)
    with b.at(T.translate(0, 0.55, 0), T.rotate_y(-math.pi / 2)):
        b.add(BOISERIE, pieces.beam((-L / 2, 0.1, 0), (L / 2 - 0.6, 0.1, 0), 0.3), pieces.beam((L / 2 - 0.7, 0.1, 0), (L / 2 + 0.5, gunwale(L / 2) + 0.7, 0), 0.26),
              pieces.beam((-L / 2, 0.1, 0), (-L / 2 - 0.2, gunwale(-L / 2) + 0.6, 0), 0.26))
        stations = 15 if b.close else 8
        for x in np.linspace(-L / 2 + 0.5, L / 2 - 0.9, stations):
            hb, top = half_beam(x), gunwale(x)
            for s in (-1, 1):
                rib = [(x, 0.12, s * 0.06), (x, 0.35, s * hb * 0.55), (x, top * 0.45, s * hb * 0.92), (x, top, s * hb)]
                b.add(PLANCHE_CLAIRE, tones(pieces.sweep(pieces.curve(rib, 9 if b.close else 5), 0.085, sides=4), g, 0.15))
        planks = 7 if b.close else 3
        for k in range(planks):
            s0, s1 = k * 0.55 / planks, (k + 1) * 0.55 / planks
            b.add(PLANCHE, tones(pieces.strake(L, B, D, s0, s1 - 0.008, start=-0.5, end=0.5 - 0.02 * k, thickness=0.09,
                                               stations=16 if b.close else 8, gen=g, **shape), g, 0.14))
    for s in (-1, 1):
        for z in (-4.2, -1.4, 1.4, 4.2):
            b.add(BOISERIE, pieces.beam((s * 2.9, 0, z), (s * 2.9, 3.6, z), 0.13), pieces.beam((s * 2.9, 0.9, z), (s * 2.1, 2.3, z), 0.1))
        b.add(PLANCHE, *[tones(pieces.box(0.55, 0.07, 3.0, bevel=0.01), g, 0.2).moved(s * 2.65, 2.35, z) for z in (-2.8, 0.0, 2.8)])
        b.add(BOISERIE, pieces.beam((s * 2.9, 2.3, -4.3), (s * 2.9, 2.3, 4.3), 0.11))
    for k in range(3):
        b.add(PLANCHE_CLAIRE, pieces.rope((2.55 + k * 0.0, 2.4, -3.9 + k * 0.01), (3.7, 0.05, -4.2), radius=0.04))
    with b.at(T.translate(-5.4, 0, -2.5)):
        for x in (-1.3, 1.3):
            for z in (-2.0, 2.0):
                b.add(BOISERIE, pieces.beam((x, 0, z), (x, 2.5, z), 0.18))
        with b.at(T.translate(0, 2.5, 0), T.rotate_y(math.pi / 2)):
            tiled_roof(b, TUILE, (2.5, 1.9), (2.5, 0.05), 1.05, 0.0)
        for level in range(3):
            for k in range(5 - level):
                log = pieces.cylinder(0.19, 3.4, 9).at(T.translate((k - (4 - level) / 2) * 0.4, 0.2 + level * 0.33, -1.7), T.rotate_x(math.pi / 2))
                b.add(M("grume", 0x8A6440, 0.9), tones(log, g, 0.18))
        placed_barrels(b, [(1.0, 0.0, 2.6), (0.3, 0.0, 2.9)])
    with b.at(T.translate(4.9, 0, -3.0)):
        for z in (-0.9, 0.9):
            b.add(BOISERIE, *[pieces.beam((s * 0.55, 0.04, z), (0, 0.85, z), 0.1) for s in (-1, 1)])
        b.add(PLANCHE_CLAIRE, pieces.cylinder(0.24, 2.6, 10).at(T.translate(0, 1.05, -1.3), T.rotate_x(math.pi / 2)))
        b.add(NOIR, pieces.box(0.02, 0.5, 1.1).moved(0.1, 1.1, 0.2))
        for k in range(6):
            b.add(PLANCHE, tones(pieces.box(0.3, 0.07, 3.0, bevel=0.01), g, 0.2).moved(0.9, k * 0.085, 0.0))
    b.socket("coque", T.translate(0, 0.55, 0))
    return b.done()


@kit.model("moulin_eau", lods=2, tags=A4 + ("batiment", "atelier"))
def moulin_eau(v):
    """The water mill: a stone house, its great wheel in the node 'roue' (turning around x) over the
    mill race, and the flume bringing the water."""
    b = Build("moulin_eau", v.gen, v.lod)
    g = b.gen
    W, D, H = 4.8, 5.4, 3.4
    with b.at(T.translate(-1.2, 0, 0)):
        b.add(SOUBASSEMENT, tones(pieces.box(W + 0.35, 0.4, D + 0.35, bevel=0.06), g, 0.1))
        with b.at(T.translate(0, 0.4, 0)):
            walls(b, W, D, H, TAILLE, stone=True, openings={"front": [(-0.8, 0.8, 0.0, 2.6)]})
            with b.at(T.translate(0, 0, D / 2)):
                door(b, 0.0, 1.15, 2.4)
                window(b, -1.6, 1.1, 0.65, 0.85, shutters=VOLET)
                window(b, 1.6, 1.1, 0.65, 0.85, shutters=VOLET)
        cornice(b, W, D, H + 0.4, h=0.16)
        with b.at(T.rotate_y(math.pi / 2)):
            gable_roof(b, TUILE, D, W, 2.1, H + 0.55, ENDUIT)
        with b.at(T.translate(0, 0, D / 2 + 0.2)):
            window(b, 0.0, H + 0.85, 0.6, 0.7, arched=True)
        chimney(b, -W * 0.25, -D * 0.25, H + 1.6, 1.7)
        sack(b, -1.7, 0.0, D / 2 + 0.8, 1.2)
        sack(b, -1.1, 0.0, D / 2 + 0.95, 1.0, M("farine", 0xEDE8DC, 0.95))
    R, axle = 1.9, np.array((2.0, 2.05, 0.0))
    b.add(TAILLE, tones(pieces.box(0.55, 2.2, 1.0, bevel=0.05), g, 0.12).moved(3.05, 0, 0))
    b.add(NOIR, pieces.beam(axle + (-1.0, 0, 0), axle + (1.3, 0, 0), 0.2, sides=8), node="roue")
    wheel = []
    n = 24 if b.close else 12
    for x in (-0.42, 0.42):
        wheel.append(pieces.torus(R - 0.1, 0.09, n, 4).at(T.translate(*(axle + (x, 0, 0))), T.rotate_z(math.pi / 2)))
        wheel.append(pieces.torus(R - 0.5, 0.06, n, 4).at(T.translate(*(axle + (x, 0, 0))), T.rotate_z(math.pi / 2)))
        wheel += [pieces.beam(axle + (x, 0, 0), axle + (x, (R - 0.1) * math.cos(a), (R - 0.1) * math.sin(a)), 0.11) for a in np.arange(8) * TAU / 8]
    for k in range(16):
        paddle = pieces.box(1.05, 0.5, 0.07).moved(0, R - 0.42, 0)
        wheel.append(paddle.at(T.translate(*axle), T.rotate_x(k * TAU / 16)))
    b.add(PLANCHE_SOMBRE, *[tones(w, g, 0.18) for w in wheel], node="roue")
    for s in (-1, 1):
        b.add(TAILLE, tones(pieces.box(0.22, 0.5, D + 1.6, bevel=0.03), g, 0.12).moved(2.0 + s * 0.85, 0, 0))
    b.add(EAU, pieces.box(1.5, 0.3, D + 1.6).moved(2.0, 0, 0))
    b.add(PLANCHE, pieces.box(1.0, 0.1, 2.6).moved(2.0, 3.85, -2.45), *[pieces.box(0.08, 0.34, 2.6).moved(2.0 + s * 0.46, 3.9, -2.45) for s in (-1, 1)])
    b.add(EAU, pieces.box(0.84, 0.08, 2.55).moved(2.0, 3.95, -2.45))
    for z in (-3.4, -1.9):
        b.add(BOISERIE, *[pieces.beam((2.0 + s * 0.75, 0, z), (2.0 + s * 0.45, 3.85, z), 0.16) for s in (-1, 1)])
    fall = [pieces.sweep(pieces.curve([(2.0 + dx, 3.98, -1.15), (2.0 + dx, 3.8, -0.75), (2.0 + dx, 2.9, -0.5)], 7), 0.07, sides=5) for dx in (-0.25, 0.0, 0.25)]
    b.add(M("eau_vive", 0xA8D8E0, 0.15), *fall)
    b.socket("porte", T.translate(-1.2, 0.4, D / 2 + 0.5))
    return b.done({"roue": tuple(axle)})


@kit.model("digue", variants=2, lods=2, ground=0.05, tags=A4 + ("batiment", "port"))
def digue(v):
    """An 8 m length of dyke, to lay end to end along x, the sea at +z: rocks on the slope towards
    the water, a path on top, grass on the land side."""
    b = Build("digue", v.gen, v.lod)
    g = b.gen
    L = 8.0
    b.add(TERRE, pieces.section([(-4.2, 0.0), (2.4, 0.0), (0.5, 2.6), (-1.6, 2.6)], L))
    b.add(HERBE_TONDUE, pieces.section([(-4.25, 0.0), (-4.05, 0.0), (-1.55, 2.66), (-1.75, 2.66)], L))
    b.add(GRAVIER, pieces.box(L, 0.07, 2.1).moved(0, 2.6, -0.55))
    b.add(SOUBASSEMENT, pieces.section([(0.3, 2.5), (2.45, 0.0), (2.55, 0.0), (0.55, 2.62), (0.3, 2.62)], L - 0.02).painted((0.42, 0.38, 0.34)))
    rows, per = (7, 17) if b.close else (4, 9)
    for row in range(rows):
        u = row / (rows - 1)
        for k in range(per):
            x = -L / 2 + (k + 0.5 + 0.3 * (row % 2)) * L / per + g.uniform(-0.12, 0.12)
            size = g.uniform(0.62, 0.9) * (1.0 if b.close else 1.7)
            x = min(L / 2 - size * 0.55, max(-L / 2 + size * 0.55, x))
            rock = pieces.rock((size, size * 0.62, size * 0.8), g, points=9)
            rock = rock.at(T.translate(x, max(0.1 if b.close else 0.2, u * 2.4 - 0.1), 2.65 - u * 1.95 + g.uniform(-0.1, 0.1)), T.rotate_y(g.uniform(-0.5, 0.5)),
                           T.rotate_x(g.uniform(-0.25, 0.25)))
            wet = 0.55 if u < 0.35 else 1.0
            b.add(TAILLE if (row * 7 + k) % 3 == 0 else SOUBASSEMENT, tones(rock.painted((wet, min(1.0, wet * 1.15), wet * 0.95)), g, 0.2))
    if v.index == 1:
        b.add(NOIR, pieces.beam((0, 2.6, -1.3), (0, 4.9, -1.3), 0.1, sides=8))
        lantern(b, 0.0, 4.65, -1.08)
    b.socket("chemin", T.translate(0, 2.67, -0.55))
    return b.done()


@kit.model("jardin", variants=3, lods=2, tags=A4 + ("decor", "place"))
def jardin(v):
    """A 6 m square of royal garden: gravel walks, box hedges, flower beds and, in the middle, a
    topiary, an urn or a bench."""
    b = Build("jardin", v.gen, v.lod)
    g = b.gen
    b.add(GRAVIER, pieces.box(6.0, 0.06, 6.0))
    for sx in (-1, 1):
        for sz in (-1, 1):
            cx, cz = sx * 1.75, sz * 1.75
            b.add(HERBE_TONDUE, pieces.box(2.0, 0.1, 2.0, bevel=0.02).moved(cx, 0.04, cz))
            for ax, az, w, d in ((0, 1, 2.1, 0.22), (0, -1, 2.1, 0.22), (1, 0, 0.22, 1.66), (-1, 0, 0.22, 1.66)):
                hedge = pieces.box(w, 0.36, d, bevel=0.07).moved(cx + ax * 0.94, 0.06, cz + az * 0.94)
                b.add(FEUILLAGE_SOMBRE, tones(hedge, g, 0.2))
            flowers = FLEURS[(v.index + (sx > 0) + (sz > 0)) % 3]
            for _ in range(20 if b.close else 6):
                b.add(flowers, pieces.icosphere(g.uniform(0.06, 0.1), 0).moved(cx + g.uniform(-0.65, 0.65), 0.22, cz + g.uniform(-0.65, 0.65)))
            b.add(FEUILLAGE, pieces.lathe([(0.24, 0.1), (0.2, 0.45), (0.0, 0.95)], 8).moved(cx, 0.04, cz))
    if v.index == 0:
        for k, (r, y) in enumerate(((0.55, 0.62), (0.42, 1.3), (0.3, 1.9))):
            b.add(FEUILLAGE_SOMBRE, tones(pieces.icosphere(r, 1), g, 0.24).moved(0, y, 0))
    elif v.index == 1:
        b.add(TAILLE, pieces.box(0.8, 0.6, 0.8, bevel=0.06))
        b.add(MARBRE, pieces.lathe([(0.22, 0.6), (0.1, 0.75), (0.45, 1.05), (0.55, 1.35), (0.42, 1.38), (0.0, 1.3)], 12))
        heap(b, FLEURS[0], 0.0, 1.3, 0.0, 0.34, 0.34, 16, 0.08)
    else:
        for x in (-0.75, 0.75):
            b.add(MARBRE, pieces.box(0.16, 0.42, 0.45, bevel=0.03).moved(x, 0.05, 0))
        b.add(MARBRE, pieces.box(1.9, 0.11, 0.55, bevel=0.03).moved(0, 0.47, 0))
    return b.done()


@kit.model("galion", lods=2, tags=A4 + ("bateau",))
def galion(v):
    """The galleon of the trade routes: a high painted stern with its lanterns, two decks of gun
    ports, three masts of square sails, pennants. socket_flottaison is the waterline."""
    b = Build("galion", v.gen, v.lod)
    g = b.gen
    L, B, D = 24.0, 7.0, 4.4
    shape = dict(bow=1.8, stern=0.55, sheer=0.5, bottom=1.7)
    half_beam, gunwale = pieces.hull_shape(L, B, D, **shape)
    ship = T.rotate_y(-math.pi / 2)
    with b.at(ship):
        hull = pieces.boat_hull(L, B, D, stations=22 if b.close else 12, across=10 if b.close else 6, thickness=0.18, **shape)

        def paint(c, n):
            if 2.55 < c[1] < 3.25:
                return lin(0xC9962E)
            if 3.55 < c[1] < 4.0:
                return lin(0x2A4E7A)
            return (0.55, 0.45, 0.38) if c[1] < 1.5 else ((1, 1, 1) if int(c[1] / 0.34) % 2 else (0.86, 0.84, 0.82))

        b.add(COQUE, tones(hull.painted(paint), g, 0.08))
        for x in np.linspace(-L / 2 + 5.0, L / 2 - 5.5, 9):
            for s in (-1, 1):
                z = s * (half_beam(x) - 0.02)
                b.add(PLANCHE_SOMBRE, pieces.box(0.55, 0.55, 0.14).moved(x, 2.62, z))
                b.add(NOIR, pieces.beam((x, 2.9, z - s * 0.1), (x, 2.9, z + s * 0.45), 0.2, sides=8))
        deck_y = D - 0.55
        xs = np.linspace(-L / 2 + 0.3, L / 2 - 1.6, 16)
        outline = [(x, half_beam(x) - 0.22) for x in xs] + [(x, -(half_beam(x) - 0.22)) for x in xs[::-1]]
        b.add(PLANCHE_CLAIRE, tones(pieces.extrude(outline, 0.12).moved(0, deck_y, 0), g, 0.05))
        for x0, x1, h, y in ((-L / 2 + 0.3, -L / 2 + 6.6, 2.2, deck_y), (-L / 2 + 0.25, -L / 2 + 3.6, 1.8, deck_y + 2.2),
                             (L / 2 - 6.0, L / 2 - 3.2, 1.5, gunwale(L / 2 - 4.6) - 0.3)):
            width = 2 * half_beam((x0 + x1) / 2) - 0.3
            castle = pieces.box(x1 - x0, h, width, bevel=0.08).moved((x0 + x1) / 2, y, 0)
            b.add(COQUE, tones(castle.painted(lambda c, n: (1, 1, 1) if int(c[1] / 0.34) % 2 else (0.85, 0.83, 0.8)), g, 0.08))
            b.add(OR, pieces.box(x1 - x0 + 0.1, 0.14, width + 0.1).moved((x0 + x1) / 2, y + h - 0.1, 0))
            for s in (-1, 1):
                z = s * (width / 2 - 0.08)
                balustrade(b, (x0 + 0.2, y + h, z), (x1 - 0.2, y + h, z), material=BOISERIE, height=0.65)
        with b.at(T.translate(-L / 2 + 0.25, 0, 0), T.rotate_y(-math.pi / 2)):
            for y in (deck_y + 0.45, deck_y + 2.6):
                for x in (-1.4, 0.0, 1.4):
                    window(b, x, y, 0.7, 0.95, arched=True, frame=OR)
            b.add(OR, pieces.box(4.4, 0.14, 0.14).moved(0, deck_y + 1.85, 0.05), disc(0.5, 0.1, 16).moved(0, deck_y + 4.35, 0.08))
        for s in (-1, 1):
            z = s * (half_beam(-L / 2 + 0.6) - 0.3)
            lantern(b, -L / 2 + 0.3, deck_y + 4.3, z)
        for x, hgt in ((-4.8, 14.5), (1.2, 19.0), (7.2, 15.0)):
            b.add(PLANCHE_SOMBRE, pieces.beam((x, 0.4, 0), (x, deck_y + hgt, 0), 0.44, sides=8 if b.close else 6, top_scale=0.55))
            top = deck_y + hgt
            for yy, ww, hh in ((top - 0.9, 6.2 * hgt / 19, 3.0 * hgt / 19), (top - 5.0 * hgt / 19, 8.8 * hgt / 19, 4.4 * hgt / 19),
                               (top - 11.0 * hgt / 19, 10.6 * hgt / 19, 5.4 * hgt / 19)):
                b.add(PLANCHE_SOMBRE, pieces.beam((x, yy, -ww / 2 - 0.35), (x, yy, ww / 2 + 0.35), 0.17, sides=6))
                sail = pieces.sail(ww, hh, belly=1.0, cols=7 if b.close else 3, rows=5 if b.close else 3, gen=g, top=ww * 0.88)
                b.add(M("toile", 0xE8DCC4, 0.9, double_sided=True), tones(sail, g, 0.05).at(T.translate(x + 0.15, yy - hh, 0), T.rotate_y(math.pi / 2)))
            b.add(PLANCHE_SOMBRE, pieces.cylinder(0.75, 0.4, 10).moved(x, top - 5.4 * hgt / 19 + 0.2, 0))
            for s in (-1, 1):
                for dx in (-1.2, -0.4, 0.4, 1.2):
                    b.add(CORDE, pieces.beam((x, top - 2.0, 0), (x + dx, gunwale(x + dx) + 0.05, s * (half_beam(x + dx) - 0.03)), 0.035))
            cloth = pieces.sail(1.8, 0.55, belly=0.2, cols=6, rows=2, gen=g, top=1.8)
            b.add(M("drapeau", 0xB8402E, 0.85, double_sided=True, tint=True), cloth.moved(x + 0.95, top + 0.55, 0), node="drapeau")
            b.add(PLANCHE_SOMBRE, pieces.beam((x, top, 0), (x, top + 1.2, 0), 0.07))
        b.add(PLANCHE_SOMBRE, pieces.beam((L / 2 - 2.4, gunwale(L / 2) - 0.3, 0), (L / 2 + 4.6, gunwale(L / 2) + 2.6, 0), 0.28, sides=7, top_scale=0.6))
        b.add(CORDE, pieces.beam((L / 2 + 4.5, gunwale(L / 2) + 2.55, 0), (7.2, deck_y + 14.0, 0), 0.04))
        b.add(OR, tones(pieces.icosphere(0.34, 1), g, 0.1).moved(L / 2 + 0.25, gunwale(L / 2) - 0.45, 0))
        b.add(PLANCHE_SOMBRE, pieces.box(0.3, 3.4, 1.5, bevel=0.04).moved(-L / 2 - 0.35, 0.1, 0))
        b.socket("barre", T.translate(-L / 2 + 5.0, deck_y + 2.3, 0))
    b.socket("flottaison", T.translate(0, 2.0, 0))
    return b.done()


@kit.model("ballon_captif", lods=2, tags=A4 + ("decor", "vehicule"))
def ballon_captif(v):
    """The captive balloon over the palace: its mooring platform and winch, and the balloon with its
    basket in the node 'ballon' (to raise and lower; socket_nacelle is where one stands)."""
    b = Build("ballon_captif", v.gen, v.lod)
    g = b.gen
    b.add(SOUBASSEMENT, tones(pieces.cylinder(2.4, 0.3, 12), g, 0.12))
    b.add(PLANCHE_SOMBRE, pieces.cylinder(0.45, 0.7, 10).moved(1.5, 0.3, 0), pieces.beam((1.0, 1.0, 0), (2.2, 1.0, 0), 0.1))
    up = 9.0
    sides = 24 if b.close else 12
    profile = [(0.4, 3.2), (1.5, 3.8), (2.6, 5.0), (3.1, 6.6), (2.95, 8.0), (2.2, 9.2), (1.1, 9.9), (0.0, 10.1)]
    gores = lambda c, n: lin(0x2A4E7A) if int((math.atan2(c[2], c[0]) + 4) * sides / 2 / TAU) % 2 else lin(0xEFE6D2)
    with b.at(T.translate(0, up, 0)):
        b.add(TOILE, pieces.lathe(profile, sides).painted(gores), node="ballon")
        b.add(OR, pieces.torus(3.12, 0.09, sides, 4).moved(0, 6.6, 0), pieces.icosphere(0.22, 1).moved(0, 10.25, 0), node="ballon")
        basket = pieces.lathe([(0.0, 0.0), (0.75, 0.0), (0.92, 0.95), (0.8, 0.95), (0.68, 0.14), (0.0, 0.14)], 10)
        basket = basket.painted(lambda c, n: (1, 1, 1) if int(c[1] / 0.12) % 2 else (0.75, 0.73, 0.7))
        b.add(M("osier", 0xB08850, 0.95), tones(basket, g, 0.2), node="ballon")
        b.add(CORDE, *[pieces.beam((0.9 * math.cos(a), 0.92, 0.9 * math.sin(a)), (2.55 * math.cos(a), 5.0, 2.55 * math.sin(a)), 0.035)
                       for a in np.arange(8) * TAU / 8], node="ballon")
    for a in (0.3, 2.4, 4.5):
        b.add(CORDE, pieces.rope((2.2 * math.cos(a), 0.3, 2.2 * math.sin(a)), (0.6 * math.cos(a), up + 0.1, 0.6 * math.sin(a)), radius=0.03))
    b.socket("nacelle", T.translate(0, up + 0.14, 0))
    return b.done({"ballon": (0.0, up, 0.0)})
