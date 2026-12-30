"""What the villagers of age 1 carry, store and eat, and the gallery of the mine. 'charge_*' are loads held in
the arms (their origin is the villager's socket_charge, the load across the body along x); the other goods
stand on a shelf or on the floor (origin at the base). Everything here is made by the village: wood, cord,
stone, clay and what the goats and the sea give."""

from __future__ import annotations

import math

from age0 import flame, put
from age1 import BOIS_NEUF, TERRE_CUITE, VIVANT
from age1_fer import FLAMME, ROCHE, ROCHE_OMBRE, VEINE, VEINE_CLAIRE
from age1_village import jar, smoked
from common import (CORDE, FEUILLAGE, FEUILLAGE_SOMBRE, M, PIERRE, PIERRE_SOMBRE, PLANCHE, PLANCHE_CLAIRE, POTEAU,
                    TAU, Model, T, kit, merge, pieces)

TAGS = ("age1",)
GOODS = TAGS + ("ressource",)
CHARBON_BOIS = M("charbon_de_bois", 0x211E1C, 0.8)
VIANDE_CRUE = M("viande_crue", 0x8E3A34, 0.6)
VIANDE_SECHEE = M("viande_fumee", 0x5E321C, 0.8)
GRAS = M("gras", 0xE6D5BC, 0.6)
OS = M("os", 0xE4DCC8, 0.7)
LAIT = M("lait", 0xF2EDDE, 0.4)


# ---------------------------------------------------------------------- the pieces
def log(g, length: float, r: float, at: tuple) -> list:
    """A log along x, its two cut ends pale."""
    x, y, z = at
    bark = pieces.beam((x - length / 2, y, z), (x + length / 2, y, z), 2 * r, sides=9).shaded(g, 0.2)
    ends = [pieces.beam((x + s * length / 2, y, z), (x + s * (length / 2 + 0.008), y, z), 1.7 * r, sides=9) for s in (-1, 1)]
    return [(bark, POTEAU), (merge(*ends), BOIS_NEUF)]


def boards(g, length: float, count: int, at: tuple, width: float = 0.2) -> list:
    x, y, z = at
    out = [pieces.box(length * g.uniform(0.96, 1.02), 0.04, width, bevel=0.006)
           .moved(x + g.uniform(-0.02, 0.02), y + 0.045 * k, z + g.uniform(-0.012, 0.012)).shaded(g, 0.16) for k in range(count)]
    return [(merge(*out), PLANCHE_CLAIRE)]


def props(g, length: float, count: int, at: tuple) -> list:
    """Short props of the mine: round poles with a forked end, tied in a bundle, along x."""
    x, y, z = at
    poles, forks = [], []
    for k in range(count):
        row, col = divmod(k, 3)
        py, pz = y + 0.11 * row, z + (col - 1) * 0.12 + 0.05 * row
        poles.append(pieces.beam((x - length / 2, py, pz), (x + length / 2 - 0.08, py, pz), 0.1, sides=7))
        forks += [pieces.beam((x + length / 2 - 0.1, py, pz), (x + length / 2 + 0.03, py + s * 0.05, pz), 0.04, sides=5)
                  for s in (-1, 1)]
    ties = [pieces.box(0.03, 0.11 * ((count - 1) // 3 + 1) + 0.02, 0.36, bevel=0.008).moved(x + s * length * 0.3, y - 0.06, z)
            for s in (-1, 1)]
    return [(merge(*poles, *forks).shaded(g, 0.16), BOIS_NEUF), (merge(*ties), CORDE)]


def rails(g, length: float, at: tuple) -> list:
    """Two lengths of wooden rail on their two sleepers, along x."""
    x, y, z = at
    beams = [pieces.box(length, 0.07, 0.08, bevel=0.01).moved(x, y, z + s * 0.14) for s in (-1, 1)]
    ties = [pieces.box(0.09, 0.05, 0.46, bevel=0.01).moved(x + s * length * 0.32, y - 0.05, z) for s in (-1, 1)]
    return [(merge(*beams).shaded(g, 0.12), PLANCHE_CLAIRE), (merge(*ties).shaded(g, 0.15), POTEAU)]


def coals(g, count: int, spread: float, at: tuple) -> list:
    """Sticks of charcoal heaped up: black, dull."""
    x, y, z = at
    out = []
    for k in range(count):
        layer = int(3 * k / count)
        r = spread * (1 - 0.28 * layer) * math.sqrt(g.random())
        a = g.uniform(0, TAU)
        px, pz = x + r * math.cos(a), z + r * math.sin(a)
        turn = g.uniform(0, TAU)
        half = g.uniform(0.04, 0.08)
        py = y + 0.025 + 0.04 * layer
        out.append(pieces.beam((px - half * math.cos(turn), py, pz - half * math.sin(turn)),
                               (px + half * math.cos(turn), py + g.uniform(-0.01, 0.02), pz + half * math.sin(turn)),
                               g.uniform(0.045, 0.065), sides=4))
    return [(merge(*out).shaded(g, 0.3), CHARBON_BOIS)]


def joint(g, smoked_meat: bool, at: tuple, turn: float = 0.0) -> list:
    """A leg of goat: the meat, its rim of fat, the bone that sticks out to hold it by."""
    body = pieces.icosphere(0.1, 1).at(T.scale(1.55, 0.75, 1.0)).jittered(0.008, g).shaded(g, 0.14)
    fat = pieces.cylinder(0.072, 0.016, 8).at(T.translate(0.146, 0.0, 0.0), T.rotate_z(math.pi / 2))
    bone = pieces.beam((0.12, 0.0, 0.0), (0.27, 0.015, 0.0), 0.035, sides=6)
    knob = pieces.icosphere(0.028, 0).moved(0.275, 0.016, 0.0)
    where = T.compose(T.translate(at[0], at[1], at[2]), T.rotate_y(turn))
    return [(body.transformed(where), VIANDE_SECHEE if smoked_meat else VIANDE_CRUE), (fat.transformed(where), GRAS),
            (merge(bone, knob).transformed(where), OS)]


def place(m: Model, parts: list, *at) -> None:
    for mesh, material in parts:
        m.add(mesh, material, *at)


# ---------------------------------------------------------------------- carried in the arms
# In the clip 'porter' the hands are at x = -0.26 and +0.26, y = 0.1, z = 0.07 from socket_charge.
def load(name: str, about: str):
    def register(fill):
        def build(v):
            m = Model(name)
            fill(m, v.gen)
            return m
        build.__doc__ = about
        kit.model(name, ground=None, seed=sum(map(ord, name)), tags=GOODS)(build)
        return fill
    return register


@load("charge_rondin", "A log carried across the arms. Held at socket_charge.")
def carry_log(m, g):
    place(m, log(g, 1.15, 0.11, (0.0, 0.02, 0.02)))


@load("charge_planches", "Three boards carried across the arms. Held at socket_charge.")
def carry_boards(m, g):
    place(m, boards(g, 1.25, 3, (0.0, 0.02, 0.05)))


@load("charge_pierres", "Two stones carried against the chest. Held at socket_charge.")
def carry_stones(m, g):
    m.add(pieces.rock((0.54, 0.27, 0.32), g, points=18).moved(0.0, -0.03, 0.08).shaded(g, 0.16), PIERRE)
    m.add(pieces.rock((0.27, 0.17, 0.22), g, points=12).moved(0.04, 0.2, 0.06).shaded(g, 0.16), PIERRE_SOMBRE)


@load("charge_jarre", "A jar of clay carried by its belly. Held at socket_charge.")
def carry_jar(m, g):
    belly = [(0.11, 0.0), (0.21, 0.08), (0.245, 0.17), (0.21, 0.27), (0.11, 0.33), (0.1, 0.39), (0.13, 0.41), (0.095, 0.41)]
    m.add(pieces.lathe(belly, 11).shaded(g, 0.14), TERRE_CUITE, T.translate(0.0, -0.08, 0.13))


@load("charge_poissons", "The catch, on a split board held level. Held at socket_charge.")
def carry_fish(m, g):
    place(m, boards(g, 0.66, 1, (0.0, 0.07, 0.09), 0.4))
    for k in range(5):
        m.add(smoked(g, 0.3), VIVANT, T.translate(-0.24 + 0.12 * k, 0.13 + 0.012 * (k % 2), 0.1),
              T.rotate_y(math.pi / 2 * (1 if k % 2 else -1) + g.uniform(-0.15, 0.15)))


@load("charge_briques", "A stack of bricks carried in the arms. Held at socket_charge.")
def carry_bricks(m, g):
    for row in range(3):
        for k in range(2):
            m.add(pieces.box(0.22, 0.085, 0.13, bevel=0.012).moved(-0.115 + 0.23 * k, -0.11 + 0.09 * row, 0.03)
                  .jittered(0.004, g).shaded(g, 0.24), TERRE_CUITE)


@load("charge_feuilles", "An armful of palm leaves tied with a cord. Held at socket_charge.")
def carry_leaves(m, g):
    for k in range(12):
        leaf = pieces.frond(g.uniform(0.85, 1.05), 0.17, droop=0.05, segments=5, gen=g, rise=0.0, fold=0.2, rachis=0.012)
        m.add(leaf, FEUILLAGE if k % 3 else FEUILLAGE_SOMBRE,
              T.translate(-0.48 + g.uniform(-0.06, 0.06), 0.03 + 0.04 * (k % 4), 0.0 + 0.06 * (k % 3)),
              T.rotate_y(g.uniform(-0.1, 0.1)))
    m.add(pieces.box(0.04, 0.2, 0.24, bevel=0.01).moved(-0.08, -0.01, 0.06), CORDE)


@load("charge_etais", "Props for the mine, tied, carried across the arms. Held at socket_charge.")
def carry_props(m, g):
    place(m, props(g, 1.05, 4, (0.0, 0.05, 0.07)))


@load("charge_rails", "Two lengths of wooden rail carried across the arms. Held at socket_charge.")
def carry_rails(m, g):
    place(m, rails(g, 1.2, (0.0, 0.07, 0.08)))


@load("charge_charbon", "Charcoal carried in a wide dish of clay. Held at socket_charge.")
def carry_coal(m, g):
    dish = [(0.14, 0.0), (0.27, 0.09), (0.29, 0.12), (0.255, 0.12), (0.14, 0.035)]
    m.add(pieces.lathe(dish, 12).shaded(g, 0.14), TERRE_CUITE, T.translate(0.0, 0.01, 0.12))
    place(m, coals(g, 34, 0.17, (0.0, 0.055, 0.12)))


# ---------------------------------------------------------------------- on a shelf, or on the floor
@kit.model("etai", tags=GOODS)
def prop_good(v):
    """A small bundle of props, for a shelf."""
    m = Model("etai")
    place(m, props(v.gen, 0.5, 3, (0.0, 0.06, 0.0)))
    return m


@kit.model("rail_bois", tags=GOODS)
def rail_good(v):
    """A short length of wooden rail on its sleepers, for a shelf."""
    m = Model("rail_bois")
    place(m, rails(v.gen, 0.5, (0.0, 0.05, 0.0)))
    return m


@kit.model("charbon", tags=GOODS)
def coal_good(v):
    """A small heap of charcoal, for a shelf."""
    m = Model("charbon")
    place(m, coals(v.gen, 26, 0.16, (0.0, 0.0, 0.0)))
    return m


@kit.model("viande", variants=2, tags=GOODS + ("elevage",))
def meat_good(v):
    """A leg of goat: a (raw), b (smoked, it keeps). Held by the bone or laid on a shelf."""
    m = Model("viande")
    place(m, joint(v.gen, v.index == 1, (-0.06, 0.077, 0.0)))
    m.socket("grip", T.translate(0.2, 0.09, 0.0))
    return m


@kit.model("lait", tags=GOODS + ("elevage",))
def milk_good(v):
    """A wide jar of clay full of goat's milk."""
    g = v.gen
    m = Model("lait")
    body = pieces.lathe([(0.08, 0.0), (0.14, 0.07), (0.14, 0.16), (0.11, 0.23), (0.12, 0.25), (0.095, 0.25), (0.09, 0.22)], 10)
    m.add(body.shaded(g, 0.12), TERRE_CUITE)
    m.add(pieces.cylinder(0.095, 0.006, 10).moved(0, 0.228, 0), LAIT)
    return m


@kit.model("wagonnet_bois", lods=2, ground=0.02, tags=TAGS + ("meuble", "mine"))
def wooden_wagon(v):
    """The mine's wagon, all of wood: a box of boards on two axles and four wheels cut from a trunk, to run
    on the wooden rails (0.76 m apart). socket_charge for what it carries, socket_grip where one pushes."""
    g = v.gen
    m = Model("wagonnet_bois")
    wheels = [pieces.beam((s * 0.33, 0.14, z), (s * 0.43, 0.14, z), 0.28, sides=v.sides(11)) for s in (-1, 1) for z in (-0.28, 0.28)]
    axles = [pieces.beam((-0.45, 0.14, z), (0.45, 0.14, z), 0.07, sides=6) for z in (-0.28, 0.28)]
    m.add(merge(*wheels).shaded(g, 0.18), POTEAU)
    m.add(merge(*axles), BOIS_NEUF)
    floor = pieces.box(0.6, 0.06, 0.92, bevel=0.01).moved(0, 0.18, 0)
    sides = [pieces.box(0.06, 0.15, 0.94, bevel=0.008).moved(s * 0.31, 0.25 + 0.16 * k, 0) for s in (-1, 1) for k in range(2)]
    ends = [pieces.box(0.58, 0.15, 0.06, bevel=0.008).moved(0, 0.25 + 0.16 * k, s * 0.44) for s in (-1, 1) for k in range(2)]
    corners = [pieces.box(0.09, 0.42, 0.09, bevel=0.01).moved(sx * 0.31, 0.18, sz * 0.43) for sx in (-1, 1) for sz in (-1, 1)]
    m.add(merge(floor, *sides, *ends).shaded(g, 0.18), PLANCHE)
    m.add(merge(*corners).shaded(g, 0.12), POTEAU)
    handle = [pieces.beam((s * 0.2, 0.55, 0.46), (s * 0.2, 0.72, 0.62), 0.045, sides=6) for s in (-1, 1)]
    handle.append(pieces.beam((-0.24, 0.72, 0.62), (0.24, 0.72, 0.62), 0.05, sides=6))
    m.add(merge(*handle), BOIS_NEUF)
    m.socket("charge", T.translate(0, 0.25, 0))
    m.socket("grip", T.translate(0, 0.72, 0.62))
    return m


# ---------------------------------------------------------------------- the heaps of the common store
def heap(name: str, about: str, tags: tuple = GOODS):
    """Three heights: a, b, c."""
    def register(fill):
        def build(v):
            m = Model(name)
            fill(m, v.gen, v.index)
            return m
        build.__doc__ = about
        kit.model(name, variants=3, ground=0.03, seed=sum(map(ord, name)), tags=tags)(build)
        return fill
    return register


@heap("tas_etais", "Props for the mine in the store: a (small), b, c (large).")
def prop_heap(m, g, size):
    for row in range(size + 1):
        place(m, props(g, 0.85, 3, (g.uniform(-0.03, 0.03), 0.06 + 0.12 * row, 0.04 * (row % 2))))


@heap("tas_rails", "Lengths of wooden rail in the store: a (small), b, c (large).")
def rail_heap(m, g, size):
    for row in range(2 * size + 1):
        place(m, rails(g, 1.1, (g.uniform(-0.04, 0.04), 0.05 + 0.125 * row, g.uniform(-0.02, 0.02))))


@heap("tas_charbon", "Charcoal in the store: a (small), b, c (large).")
def coal_heap(m, g, size):
    place(m, coals(g, (30, 55, 90)[size], 0.22 + 0.09 * size, (0.0, 0.0, 0.0)))


@heap("tas_cordes", "Coils of rope in the store: a (small), b, c (large).")
def rope_heap(m, g, size):
    spots = [(-0.18, 0.0, 0.0), (0.2, 0.0, 0.05), (0.0, 0.0, -0.22), (0.0, 0.09, 0.0), (-0.1, 0.18, -0.05), (0.05, 0.09, -0.18)]
    for x, y, z in spots[:(2, 4, 6)[size]]:
        points = [(x + (0.16 - 0.004 * (k % 3)) * math.cos(k * TAU / 8), y + 0.03 + 0.015 * (k // 8),
                   z + (0.16 - 0.004 * (k % 3)) * math.sin(k * TAU / 8)) for k in range(23)]
        m.add(pieces.sweep(points, 0.024, sides=4).shaded(g, 0.2), CORDE)


# ---------------------------------------------------------------------- the gallery of the mine
def rock_side(g, side: int) -> list:
    """One wall of the gallery, 3 m long (z 0..-3), rough inside and out."""
    out = []
    for k in range(5):
        for j in range(3):
            size = (g.uniform(0.6, 0.75), g.uniform(0.9, 1.1), g.uniform(0.75, 0.9))
            block = pieces.rock(size, g, points=14)
            out.append(block.moved(side * (1.48 + 0.04 * j + g.uniform(-0.05, 0.08)), -0.1 + 0.78 * j, -0.3 - 0.6 * k))
    return out


def bank(g, side: int) -> object:
    """The solid rock behind the blocks of one wall: nothing shows through."""
    return pieces.box(0.12, 2.3, 2.5).moved(side * 1.64, -0.1, -1.75).shaded(g, 0.1)      # back from the mouth: rocks hide its edge


@kit.model("galerie", variants=2, lods=2, ground=0.3, tags=TAGS + ("batiment", "mine"))
def gallery(v):
    """The mine's gallery, one length after another: a (3 m of gallery: rock walls, two frames of props with
    their lagging, wooden rails on sleepers; 'socket_suite' at its far end, where the next one starts; a torch
    in node 'lumiere'), b (the face where the digging stands: rock with its veins of ore; set on the last
    'socket_suite'). The gallery runs from z = 0 towards -z, 2.1 m wide and 2.1 m high inside."""
    g = v.gen
    if v.index == 1:
        m = Model("galerie")
        face = [pieces.rock((0.95, 0.95, 0.6), g, points=16).moved(x + g.uniform(-0.1, 0.1), y, -0.25 + g.uniform(-0.08, 0.08))
                for x in (-1.05, -0.35, 0.35, 1.05) for y in (-0.1, 0.65, 1.4)]
        top = [pieces.rock((1.2, 0.5, 0.7), g, points=14).moved(x, 2.15, -0.25) for x in (-0.95, 0.0, 0.95)]
        m.add(merge(*face[::2], *top).shaded(g, 0.14), ROCHE)
        m.add(pieces.box(3.6, 2.6, 0.3).moved(0, -0.1, -0.62).shaded(g, 0.1), ROCHE_OMBRE)
        m.add(merge(*face[1::2]).shaded(g, 0.14), ROCHE_OMBRE)
        ore = [pieces.rock((g.uniform(0.18, 0.34), g.uniform(0.1, 0.2), 0.16), g, points=9)
               .moved(-0.9 + 0.3 * k + g.uniform(-0.05, 0.05), 0.55 + 0.11 * k + g.uniform(-0.05, 0.05), 0.08)
               for k in range(7)]
        m.add(merge(*ore[::2]).shaded(g, 0.1), VEINE)
        m.add(merge(*ore[1::2]).shaded(g, 0.1), VEINE_CLAIRE)
        chips = [pieces.rock((0.18, 0.1, 0.15), g, points=8).moved(g.uniform(-0.8, 0.8), 0.0, g.uniform(0.15, 0.5))
                 for _ in range(9)]
        m.add(merge(*chips).shaded(g, 0.15), VEINE)
        return m
    m = Model("galerie")
    m.add(merge(*rock_side(g, -1)).shaded(g, 0.14), ROCHE)
    m.add(merge(*rock_side(g, 1)).shaded(g, 0.14), ROCHE_OMBRE)
    m.add(merge(bank(g, -1), bank(g, 1), pieces.box(2.9, 0.12, 2.5).moved(0, 2.36, -1.75)), ROCHE_OMBRE)
    roof = [pieces.rock((g.uniform(1.0, 1.25), g.uniform(0.4, 0.55), 0.8), g, points=14)
            .moved(x, 2.26 + g.uniform(-0.02, 0.06), -0.33 - 0.59 * k) for k in range(5) for x in (-0.9, 0.0, 0.9)]
    m.add(merge(*roof).shaded(g, 0.14), ROCHE)
    posts, caps = [], []
    for z in (-0.25, -1.75):
        posts += [pieces.beam((s * 1.08, 0.0, z), (s * 1.0, 2.07, z), 0.17, sides=v.sides(8)) for s in (-1, 1)]
        caps.append(pieces.beam((-1.2, 2.13, z), (1.2, 2.13, z), 0.18, sides=v.sides(8)))
        caps += [pieces.beam((s * 0.99, 1.75, z), (s * 0.6, 2.1, z), 0.08, sides=6) for s in (-1, 1)]
    m.add(merge(*posts, *caps).shaded(g, 0.14), POTEAU)
    lagging = [pieces.box(0.19, 0.045, 3.0, bevel=0.008).moved(-0.84 + 0.21 * k, 2.215 + 0.008 * (k % 2), -1.5) for k in range(9)]
    m.add(merge(*lagging).shaded(g, 0.2), PLANCHE)
    floor = pieces.box(2.4, 0.04, 3.0).moved(0, -0.035, -1.5)
    m.add(floor.shaded(g, 0.1), PIERRE_SOMBRE)
    sleepers = [pieces.box(1.0, 0.05, 0.11, bevel=0.01).moved(g.uniform(-0.02, 0.02), 0.0, -0.25 - 0.5 * k) for k in range(6)]
    m.add(merge(*sleepers).shaded(g, 0.18), POTEAU)
    tracks = [pieces.box(0.08, 0.07, 3.0, bevel=0.01).moved(s * 0.38, 0.05, -1.5) for s in (-1, 1)]
    m.add(merge(*tracks).shaded(g, 0.1), PLANCHE_CLAIRE)
    m.add(pieces.beam((-1.0, 1.35, -0.33), (-0.84, 1.62, -0.33), 0.05, sides=6), BOIS_NEUF)
    m.add(pieces.icosphere(0.05, 1).moved(-0.82, 1.66, -0.33), CORDE)
    put(m.child("lumiere"), [(flame(g, 0.22, 0.065, (0.015, 0.0), 6).moved(-0.82, 1.7, -0.33), FLAMME)], T.identity())
    m.socket("suite", T.translate(0, 0, -3.0))
    return m
