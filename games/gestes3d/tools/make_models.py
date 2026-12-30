"""Builds what is held in view in gestes3d into games/gestes3d/models (.glb files and models.json),
from the pieces of the models of Ilot (games/ilot/tools/models).

    python3 games/gestes3d/tools/make_models.py            # write
    python3 games/gestes3d/tools/make_models.py --check    # compare without writing

numpy is needed (on Windows, run it in WSL). See docs/adr/0020-modeles-generes.md.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

GAME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GAME.parent / "ilot" / "tools" / "models"))

from age0_camp import BAMBOU, BAMBOU_NOEUD, SILEX, hatchet_parts  # noqa: E402
from age0 import put  # noqa: E402
from common import (CORDE, ECORCE, PEAU, PLAYER_SKIN, POTEAU, SKINS, VETEMENT, M, Model, T, hand, lin, merge,  # noqa: E402
                    pieces)
from modelkit.kit import Kit  # noqa: E402

kit = Kit("gestes3d", GAME / "models")

ROD, HANDLE = 2.3, 0.62  # the length of the whole rod, and of what is not drawn as a cord


@kit.model("hatchet", ground=None, tags=("tool", "in_view"))
def hatchet(v):
    """The stone hatchet in the right hand. Its edge is modelled towards +x: it is turned around
    its haft to face what is struck."""
    m = Model("hatchet")
    strike = T.rotate_y(math.radians(100))
    put(m.child("tool"), hatchet_parts(v), strike)
    # The haft is bent: the hand goes where it is at the grip, turned with it.
    put(m.child("hand"), hand(v.gen, 0.028, 0.12), T.translate(*T.apply(strike, np.array(((0.0172, 0.0, 0.0),)))[0]))
    return m


HATCHET = sum((i + 1) * ord(c) for i, c in enumerate("hatchet"))      # the seed of the hatchet: these are its own parts


def hatchet_with(v, *materials):
    """The same hatchet in the same place, with only these parts of it."""
    m = hatchet(v)
    tool = next(node for node in m.root.children if node.name == "tool")
    tool.parts = [(mesh, material) for mesh, material in tool.parts if material.name in {one.name for one in materials}]
    return m


@kit.model("hatchet_haft", ground=None, seed=HATCHET, tags=("tool", "in_view"))
def hatchet_haft(v):
    """The haft of the hatchet in the right hand, before its head comes onto it: in the place of hatchet."""
    return hatchet_with(v, ECORCE)


@kit.model("hatchet_untied", ground=None, seed=HATCHET, tags=("tool", "in_view"))
def hatchet_untied(v):
    """The hatchet in the right hand, its head set and not yet bound: in the place of hatchet."""
    return hatchet_with(v, ECORCE, SILEX)


@kit.model("hatchet_head", ground=None, seed=HATCHET, tags=("in_view",))
def hatchet_head(v):
    """The head of the hatchet alone, lying flat: what comes of a stone that is knapped."""
    m = Model("hatchet_head")
    put(m.child("head"), [part for part in hatchet_parts(v) if part[1].name == SILEX.name],
        T.translate(0, 0.02, 0), T.rotate_x(math.pi / 2), T.translate(-0.04, -0.44, 0))
    return m


@kit.model("rod_handle", ground=None, tags=("tool", "in_view"))
def rod_handle(v):
    """The lower part of a fishing rod in the right hand: the cane, its wrapped grip and the stick
    the line is wound on. The rest of the cane bends: a cord draws it, from the top of this one."""
    g = v.gen
    m = Model("rod_handle")
    thick = [0.021 * (1 - 0.68 * y / ROD) for y in (0, HANDLE)]
    cane = pieces.sweep([(0, 0, 0), (0, HANDLE / 2, 0), (0, HANDLE, 0)],
                        (thick[0], sum(thick) / 2, thick[1]), sides=8).shaded(g, 0.07)
    knots = [pieces.torus(0.021, 0.005, 9, 4).moved(0, y, 0) for y in (0.34, HANDLE - 0.004)]
    grip = [pieces.torus(0.0225, 0.0062, 9, 4).at(T.translate(0, 0.055 + k * 0.0125, 0), T.rotate_z(0.12))
            for k in range(19)]
    reel = [pieces.beam((-0.065, 0.5, 0.026), (0.065, 0.5, 0.026), 0.016, sides=6)]
    reel += [pieces.beam((x, 0.472, 0.026), (x, 0.528, 0.026), 0.012, sides=5) for x in (-0.05, 0.05)]
    wound = pieces.cylinder(0.024, 0.075, 10).at(T.translate(0.0375, 0.5, 0.026), T.rotate_z(np.pi / 2))
    put(m.child("tool"), [(cane, BAMBOU), (merge(*knots), BAMBOU_NOEUD), (merge(*grip).shaded(g, 0.18), CORDE),
                          (merge(*reel).shaded(g, 0.1), POTEAU), (wound.shaded(g, 0.1), CORDE)])
    put(m.child("hand"), hand(g, 0.028, 0.17))
    return m


def open_hand(gen, side):
    """An open hand, palm up, hollowed to hold something: the right one with side 1, the left one with -1.
    The middle of the palm is at the origin, the fingers go towards -z, the forearm back and down."""
    flesh = [pieces.icosphere(1.0, 1).at(T.scale(0.042, 0.017, 0.05)).at(T.translate(0, -0.018, 0.004)),
             # the ball of the thumb, and the edge of the hand across from it
             pieces.icosphere(1.0, 1).at(T.scale(0.02, 0.018, 0.034)).at(T.translate(side * 0.03, -0.01, 0.018)),
             pieces.icosphere(1.0, 1).at(T.scale(0.014, 0.015, 0.036)).at(T.translate(-side * 0.032, -0.011, 0.012))]
    for k in range(4):
        x, long = side * (0.0295 - k * 0.0195), (0.92, 1.0, 0.95, 0.8)[k]
        path = [(x, -0.017, -0.03), (x * 1.03, -0.012, -0.03 - 0.034 * long), (x, 0.006, -0.03 - 0.061 * long),
                (x * 0.94, 0.029, -0.03 - 0.07 * long), (x * 0.9, 0.043, -0.03 - 0.066 * long)]
        flesh.append(pieces.sweep(path, [0.0113 * f for f in (1.1, 1.05, 1.0, 0.9, 0.7)], sides=6))
    thumb = [(0.03, -0.012, 0.03), (0.051, -0.003, 0.006), (0.058, 0.016, -0.014), (0.053, 0.033, -0.026)]
    flesh.append(pieces.sweep([(side * x, y, z) for x, y, z in thumb], (0.019, 0.0155, 0.0125, 0.009), sides=6))
    wrist, way = np.array((0.0, -0.019, 0.042)), np.array((side * 0.3, -0.42, 0.86))
    way /= np.linalg.norm(way)
    flesh.append(pieces.sweep([wrist - way * 0.015, wrist + way * 0.07, wrist + way * 0.27], (0.027, 0.03, 0.044),
                              sides=9, scale_xy=(1.0, 0.82)))
    cuff = [wrist + way * d for d in (0.19, 0.3, 0.46)]
    arm = merge(pieces.sweep(cuff, (0.052, 0.058, 0.068), sides=9, scale_xy=(1.0, 0.85)),
                pieces.sweep([cuff[0] - way * 0.012, cuff[0] + way * 0.022], 0.058, sides=9, scale_xy=(1.0, 0.85)))
    return [(merge(*flesh).painted(lin(SKINS[PLAYER_SKIN])).shaded(gen, 0.05), PEAU),
            (arm.painted(lin(0xD8CCB0)).shaded(gen, 0.09), VETEMENT)]


@kit.model("hand_open", variants=2, ground=None, tags=("hand", "in_view"))
def hand_open(v):
    """A hand held out, palm up: a the right one, b the left one. What it holds stands in the hollow
    (socket_palm; socket_cup for what is round and just fits, between the thumb and the fingers), or lies across it
    (socket_across, its length from side to side)."""
    m = Model("hand_open")
    put(m.child("hand"), open_hand(v.gen, 1 if v.index == 0 else -1))
    m.socket("palm", T.translate(0, -0.006, -0.012))
    m.socket("cup", T.translate(0, 0.003, -0.012))
    m.socket("across", T.translate(0, -0.006, -0.02), T.rotate_y(math.pi / 2))
    return m


@kit.model("hand_grip", ground=None, tags=("hand", "in_view"))
def hand_grip(v):
    """The right hand closed on something: a handle standing in it (socket_handle), or something that hangs from
    it by its end (socket_hang, whose +z goes down)."""
    m = Model("hand_grip")
    put(m.child("hand"), hand(v.gen, 0.016, 0.0))
    m.socket("handle", T.identity())
    m.socket("hang", T.translate(0, -0.03, 0), T.rotate_x(math.pi / 2))
    m.socket("along", T.translate(0, 0.2, 0), T.rotate_z(math.pi / 2))   # what lies along x, held upright by its lower part
    return m


INK, PAGE_TILT = M("notebook_ink", 0x4A3B2C, 0.9), 0.09  # the pages of the notebook rise a little away from its spine


def ink(side, *points):
    """Strokes of ink along points of a page of the notebook, the left one with side -1 and the right one with 1:
    each is how far it is from the spine, then towards the far edge."""
    return [pieces.beam((side * a, 0.0178, -b), (side * c, 0.0178, -d), 0.0014, sides=4).at(T.rotate_z(side * PAGE_TILT))
            for (a, b), (c, d) in zip(points, points[1:])]


@kit.model("notebook", ground=None, tags=("tool", "in_view"))
def notebook(v):
    """An open notebook lying on the left hand, its pages up: the thumb holds the left page, the
    fingers are under the cover. The right page is blank: a notebook_<drawing> at the same place fills it. Its far edge is towards -z, the forearm leaves towards +z."""
    g = v.gen
    m = Model("notebook")
    wide, deep = 0.15, 0.215  # of one page
    cover, pages = M("notebook_cover", 0x6E3A22, 0.6), M("notebook_pages", 0xE9DCB8, 0.9)
    leather, paper, lines = [pieces.box(0.026, 0.01, deep + 0.012, bevel=0.003)], [], []
    for side in (-1, 1):
        tilt = T.rotate_z(side * PAGE_TILT)
        leather.append(pieces.box(wide + 0.008, 0.007, deep + 0.012, bevel=0.002).moved(side * (wide / 2 + 0.006), 0, 0).at(tilt))
        paper.append(pieces.box(wide, 0.011, deep, bevel=0.002).moved(side * (wide / 2 + 0.002), 0.006, 0).at(tilt))

    for k in range(6):  # a page of writing
        lines += ink(-1, (0.022, 0.08 - k * 0.019), (0.128 - 0.035 * (k % 3 == 2), 0.08 - k * 0.019))
    put(m.child("tool"), [(merge(*leather).shaded(g, 0.06), cover), (merge(*paper), pages), (merge(*lines), INK)])

    edge = -wide - 0.006
    flesh = [pieces.icosphere(1.0, 1).at(T.scale(0.036, 0.017, 0.05)).at(T.translate(edge + 0.004, -0.026, 0.045)),
             # the ball of the thumb, that the edge of the book rests against
             pieces.icosphere(1.0, 1).at(T.scale(0.024, 0.024, 0.044)).at(T.translate(edge - 0.018, -0.012, 0.074))]
    for k in range(4):
        z, thick = 0.066 - k * 0.0215, 0.0113 - 0.0008 * abs(k - 2)
        flesh.append(pieces.sweep([(edge, -0.03, z), (edge + 0.04, -0.025, z - 0.006), (edge + 0.075, -0.019, z - 0.012),
                                   (edge + 0.1, -0.015, z - 0.016)], [thick * f for f in (1.1, 1.05, 0.95, 0.75)], sides=6))
    # round the edge of the cover and down onto the page, without going into either
    flesh.append(pieces.sweep([(edge - 0.022, -0.012, 0.075), (edge - 0.029, 0.013, 0.052), (edge - 0.011, 0.041, 0.034),
                               (edge + 0.022, 0.044, 0.018), (edge + 0.045, 0.040, 0.008)],
                              (0.023, 0.019, 0.0145, 0.013, 0.0095), sides=6))
    wrist, way = np.array((edge - 0.004, -0.026, 0.085)), np.array((-0.3, 0.0, 0.95))
    way /= np.linalg.norm(way)
    flesh.append(pieces.sweep([wrist - way * 0.015, wrist + way * 0.07, wrist + way * 0.27], (0.027, 0.03, 0.044),
                              sides=9, scale_xy=(1.0, 0.82)))
    cuff = [wrist + way * d for d in (0.19, 0.3, 0.46)]
    arm = merge(pieces.sweep(cuff, (0.052, 0.058, 0.068), sides=9, scale_xy=(1.0, 0.85)),
                pieces.sweep([cuff[0] - way * 0.012, cuff[0] + way * 0.022], 0.058, sides=9, scale_xy=(1.0, 0.85)))
    put(m.child("hand"), [(merge(*flesh).painted(lin(SKINS[PLAYER_SKIN])).shaded(g, 0.05), PEAU),
                          (arm.painted(lin(0xD8CCB0)).shaded(g, 0.09), VETEMENT)])
    return m


def drawing(name, *strokes):
    """What is drawn on the right page of the notebook, with the origin of the notebook itself."""
    m = Model(name)
    m.add(merge(*[line for points in strokes for line in ink(1, *points)]), INK)
    return m


@kit.model("notebook_cabin", ground=None, tags=("in_view",))
def notebook_cabin(v):
    """The plan of a hut for the right page of the notebook: its roof, its walls, its door and its ground."""
    return drawing("notebook_cabin", [(0.022, 0.03), (0.077, 0.082), (0.132, 0.03), (0.022, 0.03)],
                   [(0.036, 0.03), (0.036, -0.045), (0.118, -0.045), (0.118, 0.03)],
                   [(0.066, -0.045), (0.066, 0.0), (0.09, 0.0), (0.09, -0.045)], [(0.022, -0.066), (0.132, -0.066)])


@kit.model("notebook_shelter", ground=None, tags=("in_view",))
def notebook_shelter(v):
    """The plan of a shelter for the right page of the notebook: a sloping roof of palm leaves on two posts."""
    left, right = (lambda t: (0.042 - 0.02 * t, 0.078 - 0.07 * t)), (lambda t: (0.112 + 0.02 * t, 0.078 - 0.07 * t))
    roof = [[left(0), right(0), right(1), left(1), left(0)]]
    for share in (0.17, 0.5, 0.83):  # each leaf: its rib down the slope, and its leaflets
        rib = lambda t: tuple(a + (b - a) * share for a, b in zip(left(t), right(t)))
        roof.append([rib(0), rib(1)])
        for t in (0.12, 0.38, 0.64):
            (x, _), (_, low) = rib(t), rib(t + 0.24)
            roof.append([(x - 0.012, low), rib(t), (x + 0.012, low)])
    return drawing("notebook_shelter", *roof, [(0.04, 0.008), (0.04, -0.05)], [(0.114, 0.008), (0.114, -0.05)],
                   [(0.022, -0.05), (0.132, -0.05)])


@kit.model("notebook_other", ground=None, tags=("in_view",))
def notebook_other(v):
    """The plan of any work for the right page of the notebook: a square of ground, its middle and its two sizes."""
    low, high, bottom, top = 0.048, 0.126, -0.02, 0.058
    middle = ((low + high) / 2, (bottom + top) / 2)
    ticks = [[(x - 0.004, bottom - 0.026), (x + 0.004, bottom - 0.018)] for x in (low, high)]
    ticks += [[(low - 0.026, y - 0.004), (low - 0.018, y + 0.004)] for y in (bottom, top)]
    return drawing("notebook_other", [(low, bottom), (high, bottom), (high, top), (low, top), (low, bottom)],
                   [(low, bottom - 0.022), (high, bottom - 0.022)], [(low - 0.022, bottom), (low - 0.022, top)],
                   [(middle[0] - 0.01, middle[1]), (middle[0] + 0.01, middle[1])],
                   [(middle[0], middle[1] - 0.01), (middle[0], middle[1] + 0.01)], *ticks)


DOUGH, CRUST, CLOTH = M("dough", 0xE8DCC0, 0.9), M("crust", 0xB8763A, 0.8), M("cloth", 0xFFFFFF, 0.95)


def loaf(v, name, high, material):
    """A round loaf lying on the ground, with a cross cut into it."""
    m = Model(name)
    round_one = pieces.icosphere(1.0, 2).at(T.scale(0.15, high, 0.15)).at(T.translate(0, high * 0.8, 0))
    cuts = [pieces.beam((-0.07 * c, high * 1.74, -0.07 * s), (0.07 * c, high * 1.74, 0.07 * s), 0.016, sides=4) for c, s in ((1, 0), (0, 1))]
    m.add(round_one.shaded(v.gen, 0.08), material)
    m.add(merge(*cuts), DOUGH)
    return m


@kit.model("dough", ground=None, tags=("food",))
def dough(v):
    """A round of dough, flat and pale."""
    return loaf(v, "dough", 0.06, DOUGH)


@kit.model("bread", ground=None, tags=("food",))
def bread(v):
    """The same once it is baked: it has risen, and it is brown."""
    return loaf(v, "bread", 0.095, CRUST)


@kit.model("cloth", variants=2, ground=None, tags=("cloth",))
def cloth(v):
    """A piece of cloth that hangs from its upper edge, the origin in the middle of that edge: a wet and dark, b dry and light."""
    m = Model("cloth")
    folds = [pieces.box(0.062, 0.62, 0.012).moved(0.056 * (i - 3), -0.31, 0.012 * (-1) ** i) for i in range(7)]
    m.add(merge(*folds).painted(lin((0x5E7F8C, 0xBFDDE4)[v.index])).shaded(v.gen, 0.06), CLOTH)
    return m


if __name__ == "__main__":
    sys.exit(kit.main())
