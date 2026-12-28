"""Age 0, seen from close: the first tools (alone and held in first person), the furniture and stores of
the camp, what the castaway builds after the fire (rain catcher, drying rack, raft, the great fire),
the spring, and the small life of the beach (gulls, crabs).

Front of every model: +z (glTF's convention). Models held in first person are authored upright with
the viewer towards +z, and the right arm leaving down and towards +z."""

from __future__ import annotations

import math

import numpy as np

from age0 import FISH, PROFILES, barrel, flame, put
from common import (ALGUE, BOIS_FLOTTE, BRAISE, BUCHE, CENDRE, CHARBON, CHAUME, CORDE, CUIR, ECORCE, FER,
                    FLAMME, FLAMME_COEUR, FOUGERE, GALET, NOIX, OEIL, PALME, PALME_SECHE, PIERRE, PIERRE_SOMBRE,
                    PLANCHE, PLANCHE_CLAIRE, PLANCHE_SOMBRE, POTEAU, SABLE, TAU, VOILE, VOILE_SALE, M, Material, Mesh,
                    Model, T, fish, hand, kit, lin, merge, pieces)

TAGS = ("age0",)

BAMBOU = M("bambou", 0xB7A06A, 0.55)
BAMBOU_NOEUD = M("bambou_noeud", 0x8C7442, 0.6)
SILEX = M("silex", 0x7A746C, 0.55)
LIEGE = M("liege", 0xC08A52, 0.9)
BOIS_DUR = M("bois_dur", 0x8A5A32, 0.8)
BOIS_DUR_BOUT = M("bois_dur_bout", 0xC4935C, 0.85)
BOUCHON_ROUGE = M("bouchon_rouge", 0xC24332, 0.5)
OSIER = M("osier", 0xB78F55, 0.85)
OSIER_SOMBRE = M("osier_sombre", 0x8A6638, 0.85)
TROU = M("trou", 0x0B0D0C, 1.0)
GRAVIER = M("gravier", 0x8F866E, 0.9, tint=True)
TERRE_MOUILLEE = M("terre_mouillee", 0x4F4A38, 0.7, tint=True)
HERBE_COLLINE = M("herbe_colline", 0x54833B, 0.95, tint=True)
EAU_SOURCE = M("eau_source", 0x6DBDBE, 0.06, 0.2, double_sided=True)
ECUME = M("ecume", 0xF4FBFA, 0.8, double_sided=True)
EAU_DOUCE = M("eau_douce", 0x6FB6BE, 0.08, 0.2)
MOUSSE = M("mousse", 0x5C7C3A, 0.95, tint=True)
POISSON_SECHE = M("poisson_seche", 0xC79A5E, 0.6, double_sided=True)
PLUMES = M("plumes", 0xFFFFFF, 0.75, double_sided=True)
CARAPACE = M("carapace", 0xD2603A, 0.45, tint=True)


def lashing(centre, radius: float, turns: int, step: float, tube: float = 0.008, tilt: float = 0.0) -> Mesh:
    """Rings of cord around a vertical member at centre."""
    cx, cy, cz = centre
    return merge(*[pieces.torus(radius, tube, 9, 4).at(T.translate(cx, cy + (k - (turns - 1) / 2) * step, cz),
                                                       T.rotate_z(tilt)) for k in range(turns)])


# ---------------------------------------------------------------------- the first tools
def rod_parts(v) -> tuple[list, np.ndarray]:
    """The makeshift rod standing on y = 0: a bent cane, its knots, a wrapped grip, the line wound on
    a stick, a cork float and its hook. Returns (parts, tip)."""
    g = v.gen
    L = 2.3
    t = np.linspace(0, 1, 19)
    path = np.stack((0.02 * np.sin(t * 9) * t, L * t, -0.16 * t ** 2.4), axis=1)
    radii = 0.021 * (1 - 0.68 * t)
    cane = pieces.sweep(path, radii, sides=8)
    cane = cane.painted(lambda c, n: (1, 1, 1) if int(c[1] / 0.31) % 2 == 0 else (0.86, 0.84, 0.8)).shaded(g, 0.07)
    knots = [pieces.torus(radii[k] * 1.08, 0.005, 9, 4).moved(*path[k]) for k in range(3, 18, 3)]
    grip = [pieces.torus(0.0225, 0.0062, 9, 4).at(T.translate(0, 0.055 + k * 0.0125, 0), T.rotate_z(0.12))
            for k in range(19)]
    guides = [pieces.torus(0.011, 0.0025, 8, 4).at(T.translate(path[k][0], path[k][1], path[k][2] - 0.02),
                                                   T.rotate_x(math.pi / 2)) for k in (8, 13, 18)]
    reel_y = 0.5
    reel = [pieces.beam((-0.065, reel_y, 0.026), (0.065, reel_y, 0.026), 0.016, sides=6)]
    reel += [pieces.beam((x, reel_y - 0.028, 0.026), (x, reel_y + 0.028, 0.026), 0.012, sides=5) for x in (-0.05, 0.05)]
    wound = pieces.cylinder(0.024, 0.075, 10).at(T.translate(0.0375, reel_y, 0.026), T.rotate_z(math.pi / 2))
    line = pieces.sweep([(0.0, reel_y, 0.048)] + [tuple(path[k] + (0, 0, -0.03)) for k in (8, 13, 18)], 0.0016, sides=3)
    drop = path[-1] + (0.0, -0.02, -0.03)
    hang = np.array((0.035, reel_y + 0.16, 0.055))
    tail = pieces.sweep([drop, (drop + hang) / 2 + (0.05, -0.1, 0.02), hang], 0.0015, sides=3)
    cork = pieces.lathe([(0.0, -0.032), (0.017, -0.018), (0.021, 0.0)], 8).moved(*hang)
    cap = pieces.lathe([(0.021, 0.0), (0.016, 0.018), (0.0, 0.03)], 8).moved(*hang)
    hook = pieces.sweep([hang + (0, -0.03, 0), hang + (0, -0.075, 0), hang + (0.014, -0.085, 0),
                         hang + (0.02, -0.066, 0)], (0.0028, 0.0028, 0.0028, 0.0008), sides=4)
    parts = [(cane, BAMBOU), (merge(*knots), BAMBOU_NOEUD), (merge(*grip).shaded(g, 0.18), CORDE),
             (merge(*reel).shaded(g, 0.1), POTEAU), (wound.shaded(g, 0.1), CORDE), (merge(line, tail), VOILE),
             (cork, LIEGE), (cap, BOUCHON_ROUGE), (merge(hook, *guides), FER)]
    return parts, path[-1]


def hatchet_parts(v) -> list:
    """The stone hatchet standing on y = 0: a bent haft with peeled bark, a knapped flint head, cord
    lashed across it, a leather grip."""
    g = v.gen
    t = np.linspace(0, 1, 11)
    path = np.stack((0.026 * np.sin(t * math.pi * 1.1) - 0.006 * t, 0.52 * t, np.zeros_like(t)), axis=1)
    radii = 0.0195 * np.array((1.35, 1.08, 1.0, 1.0, 0.98, 0.98, 1.0, 1.05, 1.16, 1.2, 0.95))
    haft = pieces.sweep(path, radii, sides=8)
    haft = haft.painted(lambda c, n: (1.45, 1.3, 1.1) if (c[1] < 0.2 or math.sin(c[1] * 57 + c[2] * 190) > 0.55)
                        else (1, 1, 1))
    haft = haft.painted(lambda c, n: (1.0, 1.0, 1.0)) if haft.colors is None else haft
    haft.colors = np.clip(haft.face_colors() * 0.72, 0, 1)
    y = 0.44
    pts = []
    for x, lo, hi, z in ((0.158, -0.082, 0.098, 0.0012), (0.122, -0.078, 0.09, 0.011), (0.05, -0.034, 0.042, 0.029),
                         (-0.02, -0.03, 0.034, 0.029), (-0.07, -0.018, 0.02, 0.013)):
        for yy in (lo, (lo + hi) / 2 + g.uniform(-0.012, 0.012), hi):
            pts.append((x + g.uniform(-0.008, 0.008), yy, z * g.uniform(0.8, 1.15)))
            pts.append((x + g.uniform(-0.008, 0.008), yy, -z * g.uniform(0.8, 1.15)))
    head = pieces.hull(pts)
    head = head.painted(lambda c, n: (1.55, 1.55, 1.6) if c[0] > 0.12 else (1.0, 1.0, 1.0))
    head.colors = np.clip(head.face_colors() * g.uniform(0.45, 0.66, (len(head.faces), 1)), 0, 1)
    head = head.moved(0.006, y, 0)
    cord = []
    for lean in (0.95, -0.95):
        a = np.linspace(0, TAU, 13)[:-1]
        ring = np.stack((0.042 * np.cos(a) + 0.006, y + lean * 0.052 * np.cos(a), 0.038 * np.sin(a)), axis=1)
        cord.append(pieces.sweep(ring, 0.0068, sides=5, closed_path=True))
    cord.append(lashing((path[9][0], y + 0.066, 0), 0.0245, 3, 0.012, 0.0065))
    cord.append(lashing((path[8][0], y - 0.066, 0), 0.0245, 4, 0.012, 0.0065))
    wrap = [pieces.torus(0.0215, 0.006, 9, 4).at(T.translate(np.interp(yy, path[:, 1], path[:, 0]), yy, 0), T.rotate_z(0.18))
            for yy in np.arange(0.045, 0.19, 0.0125)]
    return [(haft.shaded(g, 0.08), ECORCE), (head, SILEX), (merge(*cord).shaded(g, 0.15), CORDE),
            (merge(*wrap).shaded(g, 0.2), CUIR)]


@kit.model("canne_peche", ground=0.03, tags=TAGS + ("outil",))
def canne_peche(v):
    """The makeshift fishing rod, to lean on a wall or give to an islander. socket_grip is the hand,
    socket_bout the tip where the line leaves."""
    parts, tip = rod_parts(v)
    m = Model("canne_peche")
    put(m.root, parts)
    m.socket("grip", T.translate(0, 0.17, 0), T.rotate_y(math.pi))
    m.socket("bout", T.translate(*tip))
    return m


@kit.model("canne_peche_vue", ground=None, tags=TAGS + ("outil", "vue_fps"))
def canne_peche_vue(v):
    """The rod in the player's right hand, seen in first person: nodes 'outil' and 'main'."""
    parts, tip = rod_parts(v)
    m = Model("canne_peche_vue")
    put(m.child("outil"), parts)
    put(m.child("main"), hand(v.gen, 0.028, 0.17))
    m.socket("grip", T.translate(0, 0.17, 0), T.rotate_y(math.pi))
    m.socket("bout", T.translate(*tip))
    return m


@kit.model("hachette_pierre", ground=0.03, tags=TAGS + ("outil",))
def hachette_pierre(v):
    """A stone hatchet: a knapped head lashed to a bent haft. socket_grip is the hand."""
    m = Model("hachette_pierre")
    put(m.root, hatchet_parts(v))
    m.socket("grip", T.translate(0.012, 0.12, 0), T.rotate_y(math.pi / 2))
    return m


# Turns a tool about its handle so that its head, along x, meets what is in front (-z), not beside.
STRIKE = T.rotate_y(math.radians(100))


@kit.model("hachette_pierre_vue", ground=None, tags=TAGS + ("outil", "vue_fps"))
def hachette_pierre_vue(v):
    """The hatchet in the player's right hand, seen in first person: nodes 'outil' and 'main'."""
    m = Model("hachette_pierre_vue")
    put(m.child("outil"), hatchet_parts(v), STRIKE)
    # the haft is bent: the hand goes where it is at the grip, turned with it
    put(m.child("main"), hand(v.gen, 0.028, 0.12), T.translate(*T.apply(STRIKE, np.array(((0.0172, 0.0, 0.0),)))[0]))
    m.socket("grip", T.translate(0.012, 0.12, 0), T.rotate_y(math.pi / 2))
    return m


def mallet_parts(v) -> list:
    """The mallet standing on y = 0: a shaved handle and a thick head of hard wood bound with cord."""
    g = v.gen
    t = np.linspace(0, 1, 8)
    path = np.stack((0.006 * np.sin(t * math.pi), 0.4 * t, np.zeros_like(t)), axis=1)
    handle = pieces.sweep(path, 0.0185 * np.array((1.3, 1.05, 1.0, 1.0, 1.0, 1.0, 1.05, 1.1)), sides=8)
    handle = handle.painted((1.3, 1.2, 1.05)).shaded(g, 0.08)
    head = pieces.lathe([(0.05, 0.0), (0.066, 0.012), (0.07, 0.095), (0.066, 0.178), (0.05, 0.19)], 10)
    head = head.at(T.translate(0.095, 0.41, 0), T.rotate_z(math.pi / 2))
    ends = merge(*[pieces.cylinder(0.046, 0.006, 10).at(T.translate(x, 0.41, 0), T.rotate_z(math.pi / 2)) for x in (0.1, -0.096)])
    bands = merge(*[pieces.torus(0.0705, 0.007, 10, 4).at(T.translate(x, 0.41, 0), T.rotate_z(math.pi / 2)) for x in (-0.055, 0.055)])
    grip = [pieces.torus(0.0205, 0.006, 9, 4).at(T.translate(0, y, 0), T.rotate_z(0.18)) for y in np.arange(0.035, 0.17, 0.0125)]
    cord = lashing((0, 0.33, 0), 0.022, 3, 0.012, 0.0062)
    return [(handle, ECORCE), (head.shaded(g, 0.16), BOIS_DUR), (ends.shaded(g, 0.1), BOIS_DUR_BOUT), (bands.shaded(g, 0.15), CORDE),
            (merge(*grip).shaded(g, 0.2), CUIR), (cord.shaded(g, 0.15), CORDE)]


@kit.model("maillet", ground=0.03, tags=TAGS + ("outil",))
def maillet(v):
    """The wooden mallet, to build with. socket_grip is the hand."""
    m = Model("maillet")
    put(m.root, mallet_parts(v))
    m.socket("grip", T.translate(0.002, 0.1, 0), T.rotate_y(math.pi / 2))
    return m


@kit.model("maillet_vue", ground=None, tags=TAGS + ("outil", "vue_fps"))
def maillet_vue(v):
    """The mallet in the player's right hand, seen in first person: nodes 'outil' and 'main'."""
    m = Model("maillet_vue")
    put(m.child("outil"), mallet_parts(v), STRIKE)
    put(m.child("main"), hand(v.gen, 0.0265, 0.1), T.translate(*T.apply(STRIKE, np.array(((0.0042, 0.0, 0.0),)))[0]))
    m.socket("grip", T.translate(0.002, 0.1, 0), T.rotate_y(math.pi / 2))
    return m


@kit.model("poisson_vue", ground=None, tags=TAGS + ("outil", "vue_fps"))
def poisson_vue(v):
    """A dorade held by the tail in the player's right hand, head down: nodes 'outil' (the fish) and
    'main'."""
    g = v.gen
    length, height, width, profile, back, belly, extra = FISH["dorade"]
    catch = fish(g, length, height, width, PROFILES[profile], (lin(back), lin(belly)), **extra)
    low, high = catch.bounds()
    middle = (low[1] + high[1]) / 2
    grip = 0.42
    hang = T.compose(T.translate(0, grip + 0.035 + low[2], 0), T.rotate_x(math.pi / 2), T.rotate_z(math.pi / 2), T.translate(0, -middle, 0))
    m = Model("poisson_vue")
    held = m.child("outil")
    for mesh, mat in catch.root.parts:
        held.add(mesh, mat, hang)
    put(m.child("main"), hand(g, 0.014, grip))
    m.socket("grip", T.translate(0, grip, 0), T.rotate_y(math.pi / 2))
    return m


# ---------------------------------------------------------------------- stores and furniture
@kit.model("coffre", tags=TAGS + ("meuble",))
def coffre(v):
    """A sea chest from the wreck: planks, iron straps, a lock; its arched lid is the node
    'couvercle', hinged on its back edge."""
    g = v.gen
    W, H, Dp = 0.95, 0.46, 0.56
    m = Model("coffre")
    boards, dark = [], []
    for k in range(3):
        y = 0.06 + k * 0.133
        for z in (-Dp / 2 + 0.02, Dp / 2 - 0.02):
            boards.append(pieces.box(W - 0.02, 0.128, 0.035, bevel=0.008).moved(0, y, z).painted((float(g.uniform(0.85, 1.1)),) * 3))
        for x in (-W / 2 + 0.02, W / 2 - 0.02):
            boards.append(pieces.box(0.035, 0.128, Dp - 0.07, bevel=0.008).moved(x, y, 0).painted((float(g.uniform(0.85, 1.1)),) * 3))
    boards.append(pieces.box(W - 0.06, 0.03, Dp - 0.06).moved(0, 0.055, 0))
    for x in (-W / 2 + 0.03, W / 2 - 0.03):
        for z in (-Dp / 2 + 0.03, Dp / 2 - 0.03):
            dark.append(pieces.box(0.075, H + 0.02, 0.075, bevel=0.012).moved(x, 0, z))
    m.add(merge(*boards).shaded(g, 0.08), PLANCHE)
    m.add(merge(*dark).shaded(g, 0.1), PLANCHE_SOMBRE)
    straps = []
    for x in (-0.26, 0.26):
        straps += [pieces.box(0.055, H - 0.03, 0.012).moved(x, 0.04, z) for z in (-Dp / 2 - 0.001, Dp / 2 + 0.001)]
        straps += [pieces.icosphere(0.011, 0).moved(x, y, Dp / 2 + 0.011) for y in (0.1, 0.25, 0.4)]
    straps.append(pieces.box(0.11, 0.12, 0.022, bevel=0.008).moved(0, H - 0.14, Dp / 2 + 0.006))
    for side in (-1, 1):
        straps.append(pieces.torus(0.065, 0.011, 10, 4, arc=math.pi).at(T.translate(side * (W / 2 + 0.018), 0.3, 0),
                                                                        T.rotate_y(math.pi / 2), T.rotate_x(math.pi / 2)))
    m.add(merge(*straps), FER)
    lid = m.child("couvercle", T.translate(0, H, -Dp / 2))
    slats, bands = [], []
    n = 7
    for k in range(n):
        a0, a1 = math.pi * k / n, math.pi * (k + 1) / n
        prof = [(Dp / 2 - math.cos(a) * r, math.sin(a) * r * 0.62) for r, a in
                ((Dp / 2, a0), (Dp / 2, a1), (Dp / 2 - 0.035, a1), (Dp / 2 - 0.035, a0))]
        slats.append(pieces.section(prof, W - 0.02).painted((float(g.uniform(0.85, 1.1)),) * 3))
        for x in (-0.26, 0.26):
            p2 = [(Dp / 2 - math.cos(a) * r, math.sin(a) * r * 0.62) for r, a in
                  ((Dp / 2 + 0.014, a0), (Dp / 2 + 0.014, a1), (Dp / 2, a1), (Dp / 2, a0))]
            bands.append(pieces.section(p2, 0.055).moved(x, 0, 0))
    ends = [(Dp / 2 - math.cos(math.pi * k / n) * Dp / 2 * 0.98, math.sin(math.pi * k / n) * Dp / 2 * 0.61) for k in range(n + 1)]
    for x in (-W / 2 + 0.028, W / 2 - 0.028):
        slats.append(pieces.section(ends, 0.04).moved(x, 0, 0).painted((0.7,) * 3))
    bands.append(pieces.box(0.075, 0.07, 0.02, bevel=0.006).moved(0, -0.03, Dp + 0.008))
    lid.add(merge(*slats).shaded(g, 0.08), PLANCHE)
    lid.add(merge(*bands), FER)
    return m


@kit.model("panier", variants=3, tags=TAGS + ("meuble", "ressource"))
def panier(v):
    """A woven basket with its handle: empty (a), of coconuts (b), of fish (c)."""
    g = v.gen
    m = Model("panier")
    spokes, rows = 16, 7
    warm, cool = [], []
    heights = np.linspace(0.015, 0.3, rows + 1)
    radius = lambda y: 0.17 + 0.085 * math.sin(min(1.0, y / 0.3) * math.pi * 0.62)
    for r in range(rows):
        for k in range(spokes):
            a0, a1 = k * TAU / spokes, (k + 1) * TAU / spokes
            out = 0.012 if (k + r) % 2 == 0 else -0.004
            pts = []
            for y in (heights[r], heights[r + 1]):
                for a in (a0, (a0 + a1) / 2, a1):
                    bulge = out if a == (a0 + a1) / 2 else 0.0
                    for rr in (radius(y) + bulge, radius(y) - 0.016):
                        pts.append((rr * math.cos(a), y, rr * math.sin(a)))
            (warm if (k + r) % 2 == 0 else cool).append(pieces.hull(pts))
    m.add(merge(*warm).shaded(g, 0.12), OSIER)
    m.add(merge(*cool).shaded(g, 0.12), OSIER_SOMBRE)
    m.add(pieces.cylinder(radius(0.02) - 0.012, 0.02, spokes).shaded(g, 0.1), OSIER_SOMBRE)
    m.add(pieces.torus(radius(0.3), 0.022, spokes, 6).moved(0, 0.305, 0).shaded(g, 0.15), OSIER)
    r = radius(0.3)
    handle = [(-r, 0.3, 0.0), (-r * 0.8, 0.46, 0.0), (0.0, 0.54, 0.0), (r * 0.8, 0.46, 0.0), (r, 0.3, 0.0)]
    m.add(pieces.sweep(pieces.curve(handle, 4), 0.017, sides=6).shaded(g, 0.1), OSIER_SOMBRE)
    if v.index == 1:
        for k, (x, y, z) in enumerate(((-0.1, 0.2, 0.05), (0.11, 0.21, 0.02), (0.0, 0.2, -0.11), (0.01, 0.31, 0.0))):
            nut = pieces.icosphere(1.0, 1).at(T.translate(x, y, z), T.rotate_y(k), T.scale(0.095, 0.105, 0.1))
            m.add(nut.jittered(0.006, g).shaded(g, 0.2), NOIX)
    elif v.index == 2:
        for k in range(7):
            t = np.linspace(-0.5, 0.5, 6)
            L = g.uniform(0.24, 0.32)
            body = pieces.sweep(np.stack((t * L, 0.02 * np.cos(t * 3), np.zeros_like(t)), axis=1),
                                (0.004, 0.022, 0.034, 0.033, 0.022, 0.004), sides=6, scale_xy=(1.0, 0.6))
            tail = pieces.extrude([(-L * 0.46, 0.0), (-L * 0.68, -0.04), (-L * 0.62, 0.0), (-L * 0.68, 0.04)], 0.006)
            tint = ((0.3, 0.45, 0.6), (0.6, 0.62, 0.66), (0.7, 0.3, 0.24))[k % 3]
            fish_ = merge(body, tail).painted(lambda c, n, t_=tint: t_ if c[1] > 0.0 else (0.8, 0.82, 0.8))
            m.add(fish_, M("ecaille_panier", 0xFFFFFF, 0.35, 0.25),
                  T.translate(g.uniform(-0.05, 0.05), 0.24 + 0.016 * k, g.uniform(-0.08, 0.08)),
                  T.rotate_y(g.uniform(0, TAU)), T.rotate_z(g.uniform(-0.25, 0.25)))
    return m


@kit.model("table", variants=2, tags=TAGS + ("meuble",))
def table(v):
    """A table of planks from the wreck on driftwood legs, bare (a) or laid for a meal (b): a half
    coconut cup, a shell plate with a fish, a flint knife."""
    g = v.gen
    m = Model("table")
    top = 0.74
    boards = [pieces.plank(1.3 + g.uniform(-0.05, 0.08), 0.172, 0.05, g, wobble=0.03).moved(g.uniform(-0.03, 0.03), top, z)
              .painted((float(g.uniform(0.82, 1.12)),) * 3).shaded(g, 0.07) for z in (-0.27, -0.09, 0.09, 0.27)]
    m.add(merge(*boards), PLANCHE_CLAIRE)
    legs, ties = [], []
    for x in (-0.52, 0.52):
        for z in (-0.27, 0.27):
            foot = np.array((x * 1.12, 0.0, z * 1.15))
            head = np.array((x, top, z))
            mid = (foot + head) / 2 + (g.uniform(-0.03, 0.03), 0, g.uniform(-0.03, 0.03))
            legs.append(pieces.sweep([foot, mid, head], (0.05, 0.042, 0.045), sides=7))
            ties.append(lashing((x * 1.01, top - 0.09, z * 1.015), 0.049, 3, 0.022))
        legs.append(pieces.beam((x * 1.06, 0.3, -0.34), (x * 1.06, 0.3, 0.34), 0.06, sides=6))
        legs.append(pieces.beam((x, top - 0.035, -0.34), (x, top - 0.035, 0.34), 0.07))
    legs.append(pieces.beam((-0.62, 0.3, 0.0), (0.62, 0.3, 0.0), 0.055, sides=6))
    m.add(merge(*legs).shaded(g, 0.14), BOIS_FLOTTE)
    m.add(merge(*ties).shaded(g, 0.15), CORDE)
    if v.index == 1:
        y = top + 0.052
        cup = pieces.lathe([(0.04, 0.0), (0.07, 0.03), (0.076, 0.075), (0.064, 0.075), (0.052, 0.025), (0.0, 0.02)], 10)
        m.add(cup.shaded(g, 0.15), NOIX, T.translate(0.36, y, 0.12))
        m.add(pieces.cylinder(0.062, 0.008, 10).moved(0.36, y + 0.052, 0.12), EAU_DOUCE)
        plate = pieces.lathe([(0.11, 0.0), (0.16, 0.022), (0.148, 0.022), (0.1, 0.008), (0.0, 0.008)], 13)
        m.add(plate.shaded(g, 0.08), M("plat_nacre", 0xE9D6C4, 0.35), T.translate(-0.18, y, 0.03))
        t = np.linspace(-0.5, 0.5, 6)
        grilled = pieces.sweep(np.stack((t * 0.24, np.zeros(6), np.zeros(6)), axis=1),
                               (0.004, 0.022, 0.032, 0.03, 0.02, 0.004), sides=6, scale_xy=(1.0, 0.55))
        grilled = grilled.painted(lambda c, n: (0.62, 0.45, 0.3) if int(c[0] * 46) % 2 else (0.95, 0.75, 0.45))
        m.add(grilled, POISSON_SECHE, T.translate(-0.18, y + 0.038, 0.03), T.rotate_y(0.5))
        blade = pieces.hull([(0.0, 0.004, -0.018), (0.0, 0.004, 0.018), (0.11, 0.006, 0.0), (0.02, 0.016, 0.0),
                             (0.02, 0.0, 0.0)])
        m.add(blade.shaded(g, 0.25), SILEX, T.translate(0.08, y, -0.2), T.rotate_y(0.4))
        m.add(pieces.beam((-0.1, 0.014, 0), (0.005, 0.01, 0), 0.028, sides=6), CUIR, T.translate(0.08, y, -0.2),
              T.rotate_y(0.4))
    return m


@kit.model("lit_palmes", tags=TAGS + ("meuble",))
def lit_palmes(v):
    """A bed: a frame of branches, a thick mattress of dry palms, a sail-cloth pillow and a blanket."""
    g = v.gen
    m = Model("lit_palmes")
    W, L = 1.0, 2.0
    frame = []
    for x in (-W / 2, W / 2):
        frame.append(pieces.sweep([(x, 0.2, -L / 2 - 0.08), (x + 0.02, 0.21, 0.0), (x, 0.2, L / 2 + 0.08)], 0.062, sides=7))
    for z in (-L / 2, L / 2):
        frame.append(pieces.beam((-W / 2 - 0.08, 0.14, z), (W / 2 + 0.08, 0.14, z), 0.11, sides=7))
        for x in (-W / 2, W / 2):
            frame.append(pieces.beam((x, 0.0, z), (x, 0.34, z), 0.1, sides=7))
            frame.append(lashing((x, 0.2, z), 0.074, 3, 0.024, 0.01))
    m.add(merge(*frame).shaded(g, 0.14), BOIS_FLOTTE)
    slats = [pieces.beam((-W / 2, 0.19, z), (W / 2, 0.19, z), 0.07, 0.03).shaded(g, 0.1) for z in np.linspace(-0.85, 0.85, 8)]
    m.add(merge(*slats), POTEAU)
    mats = []
    for k in range(34):
        z = g.uniform(-0.65, 0.65)
        f = pieces.frond(g.uniform(0.6, 0.95), 0.24, droop=g.uniform(0.02, 0.1), segments=6, gen=g, rise=0.03, fold=0.06)
        side = 1 if k % 2 else -1
        mats.append(f.at(T.translate(-side * g.uniform(0.22, 0.4), 0.22 + 0.0022 * k, z),
                         T.rotate_y((0.0 if side > 0 else math.pi) + g.uniform(-0.6, 0.6))).shaded(g, 0.22))
    m.add(merge(*mats), PALME_SECHE)
    pad = pieces.box(W - 0.12, 0.1, L - 0.14, bevel=0.035).moved(0, 0.2, 0)
    m.add(pad.shaded(g, 0.1), CHAUME)
    pillow = pieces.icosphere(1.0, 2).at(T.translate(0, 0.365, -L / 2 + 0.24), T.scale(0.33, 0.085, 0.17)).jittered(0.012, g)
    m.add(pillow.shaded(g, 0.05), VOILE)
    cols, rows = 9, 10
    grid = np.zeros((rows + 1, cols + 1, 3))
    for r in range(rows + 1):
        for c in range(cols + 1):
            u, w = c / cols - 0.5, r / rows
            x = u * (W + 0.12)
            z = -0.25 + w * 1.2
            over = max(0.0, abs(x) - (W / 2 - 0.08))
            grid[r, c] = (x, 0.325 - over * 1.2 + 0.018 * math.sin(x * 11 + z * 7) + g.uniform(-0.006, 0.006), z)
    faces = []
    for r in range(rows):
        for c in range(cols):
            a = r * (cols + 1) + c
            faces.append((a, a + cols + 1, a + cols + 2, a + 1))
    stripes = [(0.62, 0.34, 0.28) if (r % 4) == 1 else (1.0, 1.0, 1.0) for r in range(rows) for _ in range(cols)]
    blanket = Mesh(grid.reshape(-1, 3), faces, np.array(stripes), closed=False).triangulated()
    m.add(blanket, VOILE_SALE)
    return m


@kit.model("sechoir_poisson", lods=2, tags=TAGS + ("camp", "batiment"))
def sechoir_poisson(v):
    """A drying rack: two trestles of branches, three poles, split fish hung to dry (node
    'poissons': hide it when the rack is empty)."""
    g = v.gen
    m = Model("sechoir_poisson")
    W, H = 2.2, 1.75
    frame, ties = [], []
    for x in (-W / 2, W / 2):
        for side in (-1, 1):
            frame.append(pieces.sweep([(x, 0.0, side * 0.55), (x + g.uniform(-0.03, 0.03), H * 0.55, side * 0.24),
                                       (x, H + 0.14, -side * 0.06)], (0.055, 0.046, 0.038), sides=v.sides(7)))
        ties.append(lashing((x, H, 0.0), 0.07, 3, 0.028, 0.01))
        frame.append(pieces.beam((x, 0.62, -0.38), (x, 0.62, 0.38), 0.05, sides=v.sides(6)))
    poles = [(H + 0.03, 0.0), (0.66, -0.3), (0.66, 0.3)]
    for y, z in poles:
        frame.append(pieces.beam((-W / 2 - 0.16, y, z), (W / 2 + 0.16, y, z), 0.062, sides=v.sides(7)))
    m.add(merge(*frame).shaded(g, 0.14), POTEAU)
    m.add(merge(*ties).shaded(g, 0.16), CORDE)
    catch = m.child("poissons")
    fish_, cords = [], []
    for k, x in enumerate(np.linspace(-W / 2 + 0.22, W / 2 - 0.22, v.detail(8, 6))):
        L = g.uniform(0.3, 0.48)
        y = H - 0.05
        z = g.uniform(-0.02, 0.02)
        outline = [(0.0, 0.0), (0.075, -L * 0.3), (0.055, -L * 0.66), (0.012, -L * 0.84), (0.065, -L * 1.06), (0.0, -L * 0.96),
                   (-0.065, -L * 1.06), (-0.012, -L * 0.84), (-0.055, -L * 0.66), (-0.075, -L * 0.3)]
        one = pieces.extrude([(a, -b) for a, b in outline], 0.018).at(T.rotate_x(math.pi / 2))
        lo, hi = one.bounds()
        one = one.moved(0, -hi[1], -(lo[2] + hi[2]) / 2)
        k_ = float(g.uniform(0.75, 1.1))
        one = one.painted((k_, k_, k_))
        rib = pieces.beam((0, -0.03, 0.011), (0, -L * 0.82, 0.011), 0.012, sides=4).painted((0.55, 0.45, 0.38))
        fish_.append(merge(one, rib).at(T.translate(x, y - 0.09, z), T.rotate_y(g.uniform(-0.5, 0.5))).shaded(g, 0.08))
        cords.append(pieces.rope((x, H + 0.02, z), (x, y - 0.1, z), 0.006, segments=2, sides=3))
    catch.add(merge(*fish_), POISSON_SECHE)
    catch.add(merge(*cords), CORDE)
    return m


@kit.model("recuperateur_pluie", lods=2, tags=TAGS + ("camp", "batiment"))
def recuperateur_pluie(v):
    """A rain catcher: a sail stretched into a funnel on four poles, over a barrel of fresh water
    (node 'eau': hide it when the barrel is empty)."""
    g = v.gen
    m = Model("recuperateur_pluie")
    R, H = 0.95, 1.75
    corners = [np.array((x * R, H + g.uniform(-0.06, 0.1), z * R)) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    frame, lines, ties = [], [], []
    for c in corners:
        foot = np.array((c[0] * 1.06, 0.0, c[2] * 1.06))
        frame.append(pieces.sweep([foot, (foot + c) / 2 + g.uniform(-0.02, 0.02, 3), c + (0, 0.1, 0)],
                                  (0.06, 0.048, 0.04), sides=v.sides(7)))
        ties.append(lashing((c[0], c[1], c[2]), 0.052, 3, 0.022, 0.009))
        away = np.array((c[0] * 1.55, 0.05, c[2] * 1.55))
        lines.append(pieces.rope(c + (0, 0.04, 0), away, 0.012, sag=0.04, segments=4, sides=3))
        frame.append(pieces.beam(away + (0, -0.05, 0), away + (-c[0] * 0.03, 0.14, -c[2] * 0.03), 0.045, sides=5))
    m.add(merge(*frame).shaded(g, 0.14), BOIS_FLOTTE)
    m.add(merge(*lines, *ties).shaded(g, 0.12), CORDE)
    mouth = np.array((0.0, 1.02, 0.0))
    n = v.detail(8, 4)
    verts, faces = [], []
    rows = v.detail(5, 3)
    ring = []
    for k in range(4):
        a, b = corners[k], corners[(k + 1) % 4]
        for i in range(n):
            t = i / n
            ring.append(a * (1 - t) + b * t + (0, -0.16 * math.sin(math.pi * t), 0) * np.ones(3))
    count = len(ring)
    for r in range(rows + 1):
        u = r / rows
        for i, p in enumerate(ring):
            target = mouth + (0.09 * math.cos(math.atan2(p[2], p[0])), 0.0, 0.09 * math.sin(math.atan2(p[2], p[0])))
            q = p * (1 - u) + target * u
            q = q + (0, -0.22 * math.sin(math.pi * u), 0) * np.ones(3)
            verts.append(q)
    for r in range(rows):
        for i in range(count):
            a, b = r * count + i, r * count + (i + 1) % count
            faces.append((a, b, b + count, a + count))
    cloth = Mesh(np.array(verts), faces, closed=False).triangulated()
    m.add(cloth.shaded(g, 0.08), VOILE_SALE)
    m.add(pieces.sweep([corners[k % 4] for k in range(4)], 0.014, sides=4, closed_path=True), CORDE)
    put(m.root, barrel(g), T.scale(1.15))
    m.child("eau").add(pieces.cylinder(0.3, 0.012, 14).moved(0, 0.875, 0), EAU_DOUCE)   # hidden when empty
    m.socket("eau", T.translate(0, 0.9, 0))
    return m


# The rowboat's oars: along x, the origin where they rest between the thole pins, the blade towards +x.
def oar_parts(v) -> list:
    g = v.gen
    shaft = pieces.sweep([(-0.65, 0, 0), (-0.45, 0, 0), (-0.44, 0, 0), (0.0, 0, 0), (1.22, 0, 0)],
                         (0.021, 0.021, 0.031, 0.032, 0.022), sides=8)
    outline = [(1.18, 0.022), (1.32, 0.078), (1.65, 0.066), (1.65, -0.066), (1.32, -0.078), (1.18, -0.022)]
    blade = pieces.hull([(x, y, z) for x, y in outline for z in (-0.009, 0.009)])
    tip = pieces.hull([(x, y, z) for x, y in ((1.52, 0.0705), (1.6, 0.0685), (1.6, -0.0685), (1.52, -0.0705))
                       for z in (-0.011, 0.011)])
    grip = merge(*[pieces.torus(0.022, 0.0055, 8, 4).at(T.translate(x, 0, 0), T.rotate_z(math.pi / 2))
                   for x in np.arange(-0.635, -0.45, 0.012)])
    collar = merge(*[pieces.torus(0.033, 0.009, 10, 4).at(T.translate(x, 0, 0), T.rotate_z(math.pi / 2))
                     for x in np.arange(-0.05, 0.051, 0.02)])
    return [(merge(shaft, blade).shaded(g, 0.09), PLANCHE_CLAIRE), (tip, Material("bande_peinte", 0x3E7E84, roughness=0.65)),
            (grip.shaded(g, 0.2), CUIR), (collar.shaded(g, 0.2), CUIR)]


def rowing_hand(v, left: bool) -> list:
    """The player's hand over the handle, thumb inboard, the forearm coming from the shoulder."""
    a = math.radians(28)                      # where the palm sits around the handle in hand()
    own = np.array(((0.0, 1.0, 0.0), (math.cos(a), 0.0, math.sin(a)), (math.sin(a), 0.0, -math.cos(a)))).T
    held = np.array(((-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, -1.0))).T
    turn = T.identity()
    turn[:3, :3] = held @ own.T
    place = T.compose(T.scale(1, 1, -1) if left else T.identity(), T.translate(-0.55, 0, 0), turn)
    return [(mesh.transformed(place), mat) for mesh, mat in hand(v.gen, 0.0262, 0.0, way=(-0.72, -0.35, 0.6))]


@kit.model("rame", lods=2, ground=None, tags=TAGS + ("outil",))
def rame(v):
    """An oar of the rowboat, on its own: origin at the rowlock (barque's socket_dame_g and _d), the
    blade towards +x. socket_grip is the handle."""
    m = Model("rame")
    put(m.root, oar_parts(v))
    m.socket("grip", T.translate(-0.55, 0, 0))
    return m


def held_oar(v, name: str, left: bool) -> Model:
    m = Model(name)
    put(m.child("outil"), oar_parts(v))
    put(m.child("main"), rowing_hand(v, left))
    m.socket("grip", T.translate(-0.55, 0, 0))
    return m


@kit.model("rame_vue_g", ground=None, tags=TAGS + ("outil", "vue_fps"))
def rame_vue_g(v):
    """The port oar with the player's left hand: nodes 'outil' and 'main'. Put it on socket_dame_g."""
    return held_oar(v, "rame_vue_g", True)


@kit.model("rame_vue_d", ground=None, tags=TAGS + ("outil", "vue_fps"))
def rame_vue_d(v):
    """The starboard oar with the player's right hand: nodes 'outil' and 'main'. Put it on
    socket_dame_d, whose half turn points the blade out."""
    return held_oar(v, "rame_vue_d", False)


def bundles(g) -> list:
    """What Maelle saved: a tied sack, a rolled blanket, a gourd and a bowl, around the raft."""
    sack = pieces.lathe([(0.0, 0.0), (0.16, 0.015), (0.19, 0.12), (0.15, 0.25), (0.05, 0.31), (0.085, 0.37), (0.0, 0.36)], 9)
    neck = pieces.torus(0.058, 0.012, 9, 4).moved(0, 0.312, 0)
    roll = pieces.sweep([(0, 0, z) for z in np.linspace(-0.3, 0.3, 9)], 0.1, sides=9)
    roll = roll.painted(lambda c, n: (1, 1, 1) if int((c[2] + 1) / 0.075) % 2 else (0.55, 0.6, 0.75))
    straps = merge(*[pieces.torus(0.102, 0.012, 9, 4).at(T.translate(0, 0, z), T.rotate_x(math.pi / 2)) for z in (-0.18, 0.18)])
    gourd = merge(pieces.icosphere(0.095, 1).moved(0, 0.09, 0), pieces.icosphere(0.06, 1).moved(0, 0.2, 0))
    stopper = pieces.cylinder(0.018, 0.05, 6).moved(0, 0.25, 0)
    bowl = pieces.lathe([(0.05, 0.0), (0.11, 0.06), (0.1, 0.065), (0.045, 0.02), (0.0, 0.02)], 9)
    canvas, wool = M("sac", 0xB9A57E, 0.95), M("couverture", 0xC9B89A, 0.95)
    made = [(sack.shaded(g, 0.12), canvas, (0.68, 0.28, -0.45)), (neck, CORDE, (0.68, 0.28, -0.45)),
            (roll.shaded(g, 0.08), wool, (-0.68, 0.38, -0.42)), (straps, CUIR, (-0.68, 0.38, -0.42)),
            (gourd.shaded(g, 0.12), M("calebasse", 0xB07A38, 0.6), (-0.35, 0.28, -0.95)), (stopper, CUIR, (-0.35, 0.28, -0.95)),
            (bowl.shaded(g, 0.1), PLANCHE_SOMBRE, (0.3, 0.28, 1.05))]
    return [(mesh.moved(*at), mat) for mesh, mat, at in made]


@kit.model("radeau", lods=2, ground=0.1, tags=TAGS + ("bateau",))
def radeau(v):
    """Maelle's raft of lashed logs, adrift: a rag and a long pennant on its pole, to be seen from far,
    and what she saved. socket_passager is where she sits."""
    g = v.gen
    m = Model("radeau")
    logs, ties, spans = [], [], []
    for k in range(7):
        x = -0.9 + k * 0.3
        L = g.uniform(2.2, 2.75)
        z = g.uniform(-0.1, 0.1)
        spans.append((x, z - L / 2, z + L / 2))
        logs.append(pieces.beam((x, 0.14, z - L / 2), (x + g.uniform(-0.02, 0.02), 0.14, z + L / 2), g.uniform(0.26, 0.3),
                                sides=v.sides(9)).painted((float(g.uniform(0.8, 1.15)),) * 3))
    m.add(merge(*logs).shaded(g, 0.1), BUCHE)
    ends = [pieces.cylinder(0.1, 0.012, v.sides(9)).at(T.translate(x, 0.14, z), T.rotate_x(math.pi / 2 * s))
            for x, z0, z1 in spans for z, s in ((z0, -1), (z1, 1))]
    m.add(merge(*ends).shaded(g, 0.2), PLANCHE_CLAIRE)
    cross = [pieces.beam((-1.08, 0.3, z), (1.08, 0.3, z), 0.1, sides=v.sides(7)) for z in (-0.85, 0.85)]
    m.add(merge(*cross).shaded(g, 0.12), POTEAU)
    for z in (-0.85, 0.85):
        for x in (-0.9, -0.3, 0.3, 0.9):
            ties.append(pieces.torus(0.075, 0.016, 8, 4).at(T.translate(x, 0.28, z), T.rotate_z(math.pi / 2), T.rotate_x(0.6)))
    m.add(merge(*ties).shaded(g, 0.15), CORDE)
    m.add(pieces.sweep([(0.1, 0.2, -0.35), (0.14, 1.2, -0.36), (0.26, 2.15, -0.3)], (0.055, 0.042, 0.028), sides=v.sides(7))
          .shaded(g, 0.1), PLANCHE_SOMBRE)
    rag = pieces.sail(0.8, 0.55, belly=0.18, cols=v.detail(11, 5), rows=v.detail(8, 4), gen=g, torn=0.22, sag=0.3)
    m.add(rag.shaded(g, 0.12), M("chiffon", 0xC86A52, 0.9, double_sided=True), T.translate(0.63, 1.5, -0.32),
          T.rotate_y(0.15))
    put(m.root, barrel(g), T.translate(-0.55, 0.28, 0.45), T.scale(0.75))
    m.add(merge(*[pieces.torus(0.19 - k * 0.012, 0.022, 12, 4).moved(0.55, 0.31 + k * 0.038, 0.4) for k in range(4)])
          .shaded(g, 0.1), CORDE)
    put(m.root, bundles(g))
    # The pennant above the rag, the brightest thing at sea.
    m.add(pieces.sweep([(0.25, 2.05, -0.3), (0.29, 2.75, -0.28)], 0.022, sides=5), PLANCHE_SOMBRE)
    waves = []
    for k in range(5):
        ends = []
        for u in (k / 5, (k + 1) / 5):
            x, half, z = 0.3 + 1.05 * u, 0.16 * (1 - u) + 0.008, -0.28 + 0.07 * math.sin(u * 7.5)
            y = 2.57 - 0.1 * u * u
            ends += [(x, y + half, z - 0.003), (x, y - half, z - 0.003), (x, y + half, z + 0.003), (x, y - half, z + 0.003)]
        waves.append(pieces.hull(ends).painted((1.0, 1.0, 1.0) if k % 2 == 0 else (1.0, 0.72, 0.5)))
    m.add(merge(*waves), M("fanion", 0xF2B632, 0.8, double_sided=True))
    m.socket("flottaison", T.translate(0, 0.12, 0))
    m.socket("passager", T.translate(0.2, 0.3, 0.1))
    m.socket("naufrage", T.translate(0.2, 0.29, 0.1))       # on the logs, where she sits waiting
    return m


@kit.model("grand_feu", lods=2, ground=0.08, tags=TAGS + ("batiment", "monument"))
def grand_feu(v):
    """The work that ends age 0: a tall pyre on the beach, seen from the sea. Show node 'allume'
    (flames in its child 'flammes') or 'eteint' (the pyre waiting)."""
    g = v.gen
    m = Model("grand_feu")
    stones = []
    for k in range(v.detail(18, 12)):
        a = k * TAU / v.detail(18, 12) + g.uniform(-0.06, 0.06)
        s = g.uniform((0.4, 0.3, 0.45), (0.6, 0.48, 0.65))
        stones.append(pieces.rock(s, g, points=v.detail(16, 10), flat=0.3, sink=0.05)
                      .at(T.translate(1.95 * math.cos(a), 0, 1.95 * math.sin(a)), T.rotate_y(-a))
                      .painted((float(g.uniform(0.8, 1.15)),) * 3))
    m.add(merge(*stones).shaded(g, 0.12), PIERRE_SOMBRE)
    m.add(pieces.cylinder(1.75, 0.03, 16).shaded(g, 0.2), CENDRE)
    logs = []
    for k in range(v.detail(13, 9)):
        a = k * TAU / v.detail(13, 9) + g.uniform(-0.1, 0.1)
        foot = np.array((1.45 * math.cos(a), 0.05, 1.45 * math.sin(a)))
        tip = np.array((-0.22 * math.cos(a), g.uniform(2.75, 3.3), -0.22 * math.sin(a)))
        logs.append(pieces.sweep([foot, (foot + tip) / 2 + g.uniform(-0.05, 0.05, 3), tip],
                                 (g.uniform(0.11, 0.15), 0.1, 0.055), sides=v.sides(7))
                    .painted((float(g.uniform(0.8, 1.2)),) * 3))
    for layer, (y, half) in enumerate(((0.14, 0.9), (0.36, 0.8), (0.58, 0.7), (0.8, 0.6))):
        for side in (-1, 1):
            a, b = (-half - 0.2, y, side * half * 0.6), (half + 0.2, y, side * half * 0.6)
            if layer % 2:
                a, b = (side * half * 0.6, y, -half - 0.2), (side * half * 0.6, y, half + 0.2)
            logs.append(pieces.beam(a, b, 0.2, sides=v.sides(7)).painted((float(g.uniform(0.7, 1.1)),) * 3))
    m.add(merge(*logs).shaded(g, 0.1), BUCHE)
    m.add(merge(lashing((0, 2.55, 0), 0.37, 3, 0.07, 0.028)), CORDE)
    out = m.child("eteint")
    brush = [pieces.frond(g.uniform(0.9, 1.4), 0.4, droop=g.uniform(0.1, 0.35), segments=v.detail(6, 4), gen=g, rise=0.1)
             .at(T.translate(0, g.uniform(0.95, 1.6), 0), T.rotate_y(k * TAU / 11 + g.uniform(-0.2, 0.2)),
                 T.rotate_z(g.uniform(-0.5, 0.1))).shaded(g, 0.2) for k in range(11)]
    out.add(merge(*brush), PALME_SECHE)
    lit = m.child("allume")
    heart = [pieces.rock((0.34, 0.2, 0.3), g, points=8).moved(r * math.cos(a), 0.05, r * math.sin(a))
             for r, a in zip(g.uniform(0.0, 1.0, 22), g.uniform(0, TAU, 22))]
    lit.add(merge(*heart[:12]), BRAISE)
    lit.add(merge(*heart[12:]).shaded(g, 0.3), CHARBON)
    flames = lit.child("flammes")
    outer = [flame(g, g.uniform(1.6, 3.4), g.uniform(0.17, 0.27), (0.3 * math.cos(k * 1.4), 0.3 * math.sin(k * 1.4)),
                   v.sides(7)).moved(0.6 * math.cos(k * TAU / 9), 0.15, 0.6 * math.sin(k * TAU / 9)) for k in range(9)]
    flames.add(merge(*outer), FLAMME)
    flames.add(merge(flame(g, 3.7, 0.36, (0.08, 0.05), v.sides(8)).moved(0, 0.1, 0),
                     flame(g, 2.1, 0.24, (-0.2, 0.15), v.sides(7)).moved(0.3, 0.1, 0.25),
                     flame(g, 1.9, 0.22, (0.2, -0.2), v.sides(7)).moved(-0.35, 0.1, -0.2)), FLAMME_COEUR)
    sparks = [pieces.icosphere(g.uniform(0.02, 0.045), 0).moved(g.uniform(-0.8, 0.8), g.uniform(3.2, 6.0), g.uniform(-0.8, 0.8))
              for _ in range(v.detail(26, 10))]
    flames.add(merge(*sparks), FLAMME_COEUR)
    m.socket("feu", T.translate(0, 1.6, 0))
    return m


# The pool of the spring, in the frame of the model "source" (metres before its scale): the game digs it in the ground, its
# water lies POOL_LOW under the grass.
POOL_LOW = 0.17
POOL_AT, POOL_WIDE = 0.615, 1.12        # its middle (z) and about its radius
DUG = 3.0 / 1.3                         # the hole of the ground under it: a square on its corner, so far from its middle to each
FALL_FOOT = (0.05, -0.26)               # where the water that falls meets it (x, z)


def _stone(v, size, at, tall=None, points=(20, 12), **more):
    """A rock of this size; `tall`: exactly how high its top is."""
    made = pieces.rock(size, v.gen, points=v.detail(*points), **{"flat": 0.2} | more)
    if tall is not None:
        made = made.at(T.scale(1.0, tall / made.bounds()[1][1], 1.0))
    return made.moved(*at).painted((float(v.gen.uniform(0.86, 1.1)),) * 3)


@kit.model("source", lods=2, ground=1.0, tags=TAGS + ("decor", "place"))
def source(v):
    """The spring on the hill, as nobody made it: a hole in a rock face, at z = -0.7, over a pool that is dug in the ground
    before it. The water is in source_eau and source_ecume. Its stones go down under the grass."""
    g = v.gen
    m = Model("source")
    # The face: two shoulders, what lies over the hole, and the sill the water runs over. All of it stands in the water.
    face = [_stone(v, (1.45, 2.1, 1.15), (-1.02, -0.72, -1.12), 1.5 + 0.6), _stone(v, (1.35, 1.9, 1.1), (0.98, -0.72, -1.15), 1.3 + 0.6),
            _stone(v, (2.7, 1.15, 1.3), (-0.1, 1.0, -1.32)), _stone(v, (1.7, 1.5, 1.0), (0.0, -0.7, -1.0), 0.87 + 0.6),
            _stone(v, (1.3, 1.5, 1.0), (-1.95, -0.7, -1.2)), _stone(v, (1.2, 1.4, 0.95), (1.85, -0.7, -1.25)),
            _stone(v, (3.6, 3.1, 1.3), (0.1, -0.7, -2.1), 2.2 + 0.6, flat=0.35)]
    m.add(merge(*face).shaded(g, 0.12), PIERRE)
    # The bed: gravel under the water, wet earth, then the grass of the hill up to where the ground takes over.
    sides = 22
    turn = np.arange(sides) * TAU / sides
    edge = POOL_WIDE * (1 + 0.1 * np.sin(turn * 2 + 0.6) + 0.08 * np.sin(turn * 3 + 2.0) + g.uniform(-0.05, 0.05, sides))

    def ring(share, y, more=0.0, rough=0.0):
        return np.array([((e * share + more) * math.cos(a), y + g.uniform(-rough, rough), POOL_AT - (e * share + more) * math.sin(a))
                         for a, e in zip(turn, edge)])

    def around(more, y):
        """The edge of the hole in the ground, corners included, `more` metres further."""
        flat = turn.copy()
        for corner in range(4):
            flat[round(corner * sides / 4)] = corner * TAU / 4
        far = DUG / (np.abs(np.cos(flat)) + np.abs(np.sin(flat))) + more
        return np.stack((far * np.cos(flat), np.full(sides, y), POOL_AT - far * np.sin(flat)), axis=1)

    # The grass is a hair under the ground where the hole ends, then goes down into it: the hill covers its edge.
    rings = [ring(0.25, -0.46, rough=0.02), ring(0.6, -0.38, rough=0.03), ring(0.9, -0.23, rough=0.015), ring(1.0, -0.15), ring(1.0, -0.06, 0.06, 0.015),
             ring(1.0, -0.008, 0.14), around(0.0, -0.02), around(0.25, -0.6)]
    m.add(pieces.loft(rings[:4], True, False).shaded(g, 0.22), GRAVIER)
    m.add(pieces.loft(rings[3:6], False, False).shaded(g, 0.18), TERRE_MOUILLEE)
    m.add(pieces.loft(rings[5:], False, False).shaded(g, 0.08), HERBE_COLLINE)
    pebbles = []
    for _ in range(v.detail(18, 8)):
        a, r = g.uniform(0, TAU), g.uniform(0.15, 0.85) * POOL_WIDE
        pebbles.append(pieces.rock(g.uniform((0.08, 0.05, 0.07), (0.2, 0.1, 0.16)), g, points=8, flat=0.3).moved(
            r * math.cos(a), -0.45 + 0.2 * (r / POOL_WIDE) ** 2, POOL_AT - r * math.sin(a)).painted((float(g.uniform(0.75, 1.2)),) * 3))
    m.add(merge(*pebbles), PIERRE)
    # Wet ones where the water falls and in the pool; dry ones, half in the grass, here and there on its bank.
    wet = [_stone(v, size, (x, y, z), points=(14, 9), flat=0.3) for size, x, y, z in (
        ((0.5, 0.42, 0.4), -0.45, -0.4, -0.42), ((0.62, 0.5, 0.42), 0.55, -0.42, -0.36), ((0.4, 0.34, 0.34), -0.95, -0.36, 0.05),
        ((0.34, 0.3, 0.3), 0.92, -0.36, 0.22), ((0.3, 0.24, 0.26), 0.7, -0.36, 1.2))]
    m.add(merge(*wet).shaded(g, 0.15), PIERRE_SOMBRE)
    bank = [_stone(v, size, (x, y, z), points=(14, 9), flat=0.3) for size, x, y, z in (
        ((0.75, 0.6, 0.6), -1.42, -0.32, 0.0), ((0.5, 0.42, 0.44), -1.45, -0.24, 0.72), ((0.32, 0.28, 0.3), -1.12, -0.2, 1.42),
        ((0.8, 0.62, 0.56), 1.45, -0.34, 0.1), ((0.44, 0.38, 0.4), 1.42, -0.22, 0.95), ((0.3, 0.26, 0.28), 0.55, -0.2, 1.88))]
    m.add(merge(*bank).shaded(g, 0.12), PIERRE)
    moss = []
    for one in [*face, *bank[::2]]:     # moss is the top of the stone itself, a hair above
        top = [f for f, normal in zip(one.faces, one.face_normals()) if normal[1] > 0.62]
        if top:
            moss.append(Mesh(one.vertices + (0.0, 0.008, 0.0), top, closed=False))
    m.add(merge(*moss).shaded(g, 0.2), MOUSSE)
    ferns = []
    for x, y, z in ((-1.55, -0.12, -0.45), (1.5, -0.12, -0.45), (-1.75, -0.03, 0.42), (1.8, -0.03, 0.55), (-1.5, -0.03, 1.15), (0.62, 1.28, -1.0)):
        for k in range(v.detail(7, 4)):
            f = pieces.frond(g.uniform(0.45, 0.75), 0.16, droop=0.35, segments=5, gen=g, rise=0.3, fold=0.2, rachis=0.006)
            ferns.append(f.at(T.translate(x, y, z), T.rotate_y(k * TAU / 7 + g.uniform(-0.3, 0.3)),
                              T.rotate_z(g.uniform(0.4, 0.9))).shaded(g, 0.15))
    m.add(merge(*ferns), FOUGERE)
    # The hole: a crack worn round, no side of it straight, that narrows as it goes in, well under what overhangs it; and what fell from it.
    turn = np.arange(13) * TAU / 13 + g.uniform(-0.12, 0.12, 13)
    mouth = 1 + 0.1 * np.sin(turn * 2 + 0.9) + 0.1 * np.sin(turn * 3 + 0.4) + g.uniform(-0.09, 0.09, 13)

    def lip(share, z, rough=0.0):
        return np.array([(share * w * 0.36 * math.cos(a) + 0.02, 0.95 + share * w * 0.21 * math.sin(a), z + g.uniform(-rough, rough))
                         for a, w in zip(turn, mouth)])

    rings = [lip(0.4, -1.5), lip(0.75, -1.22, 0.03), lip(1.0, -1.02, 0.04), lip(1.5, -0.95, 0.05), lip(2.6, -0.98, 0.05)]
    m.add(pieces.loft(rings[:2], True, False), TROU)
    m.add(pieces.loft(rings[1:3], False, False).shaded(g, 0.2), PIERRE_SOMBRE)
    m.add(pieces.loft(rings[2:], False, False).shaded(g, 0.16), PIERRE)
    m.add(merge(*[_stone(v, size, at, points=(14, 9), flat=0.2) for size, at in (
        ((0.62, 1.5, 0.5), (-0.52, -0.6, -0.86)), ((0.5, 1.45, 0.46), (0.5, -0.6, -0.84)))]).shaded(g, 0.12), PIERRE)
    m.socket("eau", T.translate(0, -POOL_LOW, 0.2))
    return m


def _strand(x, bend, thick):
    """One thread of the water that falls: over the sill, then down in a curve that wavers."""
    foot, z = FALL_FOOT
    at = [(x * 0.6, 0.83, -1.2), (x, 0.83, -0.68), (x + bend, 0.74, -0.52), (x + bend * 1.6, 0.5, -0.4),
          (x * 0.7 + foot + bend * 0.5, 0.18, -0.32), (x * 0.6 + foot, -POOL_LOW - 0.02, z)]
    return pieces.sweep(at, tuple(thick * share for share in (1, 1, 0.9, 0.75, 0.8, 1.1)), sides=5)


@kit.model("source_eau", ground=0.3, tags=TAGS + ("decor",))
def source_eau(v):
    """The water of source: still in the pool (it goes on under the grass, which draws its edge), and falling from the hole
    in two thin threads. To be drawn with some opacity."""
    m = Model("source_eau")
    m.add(pieces.cylinder(1.5, 0.01, 18).moved(0, -POOL_LOW - 0.01, POOL_AT), EAU_SOURCE)
    for x, bend, thick in ((-0.05, 0.03, 0.05), (0.09, -0.04, 0.032)):
        m.add(_strand(x, bend, thick), EAU_DOUCE)
    return m


@kit.model("source_ecume", ground=0.3, tags=TAGS + ("decor",))
def source_ecume(v):
    """The foam where source falls into its pool: broken rings that widen, and white threads in what falls."""
    g = v.gen
    m = Model("source_ecume")
    x0, z0 = FALL_FOOT
    made = []
    for radius, wide, parts, open_ in ((0.07, 0.05, 5, 0.0), (0.17, 0.035, 6, 0.2), (0.31, 0.018, 5, 0.3), (0.5, 0.011, 5, 0.45)):
        for k in range(parts):
            start, turn = TAU * k / parts + g.uniform(-0.2, 0.2), TAU / parts * (1 - open_)
            along = np.linspace(start, start + turn, 5)
            swell = radius * (1 + g.uniform(-0.08, 0.08))
            thin = np.sin(np.linspace(0.25, math.pi - 0.25, 5)) * wide
            inner = [(x0 + (swell - w) * math.cos(a), -POOL_LOW + 0.006, z0 + (swell - w) * math.sin(a) * 0.85) for a, w in zip(along, thin)]
            outer = [(x0 + (swell + w) * math.cos(a), -POOL_LOW + 0.006, z0 + (swell + w) * math.sin(a) * 0.85) for a, w in zip(along, thin)]
            faces = [f for i in range(4) for f in ((i, i + 5 + 1, i + 5), (i, i + 1, i + 5 + 1))]
            made.append(Mesh(np.array(inner + outer), faces, closed=False))
    m.add(merge(*made), ECUME)
    m.add(merge(*[_strand(x, bend, thick).moved(0, 0, 0.03) for x, bend, thick in ((-0.03, 0.03, 0.011), (0.1, -0.04, 0.007))]), ECUME)
    return m


# ---------------------------------------------------------------------- small things
@kit.model("carnet", tags=TAGS + ("decor", "ressource"))
def carnet(v):
    """The leather notebook found in the wreck: its journal, plans and inventory."""
    g = v.gen
    m = Model("carnet")
    W, H, Dp = 0.2, 0.05, 0.27
    cover = M("cuir_carnet", 0x6E3A22, 0.6)
    m.add(pieces.box(W, 0.012, Dp, bevel=0.004).shaded(g, 0.06), cover)
    m.add(pieces.box(W - 0.02, H - 0.022, Dp - 0.022).moved(0.006, 0.011, 0), M("pages", 0xE9DCB8, 0.9))
    m.add(pieces.box(W, 0.012, Dp, bevel=0.004).moved(0, H - 0.012, 0).shaded(g, 0.06), cover)
    m.add(pieces.box(0.022, H - 0.006, Dp, bevel=0.006).moved(-W / 2 + 0.008, 0.003, 0), cover)
    m.add(merge(pieces.box(0.026, 0.006, Dp + 0.006).moved(0.055, H - 0.002, 0),
                pieces.box(0.026, H + 0.004, 0.006).moved(0.055, 0, Dp / 2 + 0.002),
                pieces.box(0.026, H + 0.004, 0.006).moved(0.055, 0, -Dp / 2 - 0.002)), CUIR)
    corners = [pieces.box(0.035, 0.014, 0.035, bevel=0.003).moved(W / 2 - 0.014, H - 0.012, z * (Dp / 2 - 0.014)) for z in (-1, 1)]
    corners.append(pieces.torus(0.028, 0.004, 14, 4).moved(-0.02, H + 0.001, -0.02))
    m.add(merge(*corners), M("laiton", 0xC89A48, 0.35, 0.7))
    return m


@kit.model("fibres", variants=2, tags=TAGS + ("ressource",))
def fibres(v):
    """A bundle of plant fibres tied in the middle, to twist into cord."""
    g = v.gen
    m = Model("fibres")
    strands = []
    for k in range(34):
        r = 0.055 * math.sqrt(g.uniform())
        a = g.uniform(0, TAU)
        y, z = 0.07 + r * math.sin(a), r * math.cos(a)
        L = g.uniform(0.55, 0.75)
        flare = g.uniform(1.2, 2.2)
        path = [(-L / 2, max(0.008, 0.07 + (y - 0.07) * flare), z * flare), (0.0, y, z),
                (L / 2, max(0.008, 0.07 + (y - 0.07) * flare), z * flare)]
        strands.append(pieces.sweep(path, (0.003, 0.007, 0.003), sides=3).painted((float(g.uniform(0.75, 1.15)),) * 3))
    m.add(merge(*strands), M("fibre", 0xB8AC6A, 0.9, tint=True))
    m.add(merge(*[pieces.torus(0.062, 0.01, 10, 4).at(T.translate(x, 0.07, 0), T.rotate_z(math.pi / 2)) for x in (-0.02, 0.005, 0.03)]),
          CORDE)
    return m.rest()


@kit.model("bouteille_mer", tags=TAGS + ("decor", "ressource"))
def bouteille_mer(v):
    """A bottle washed ashore with a rolled message inside, lying in the sand."""
    g = v.gen
    m = Model("bouteille_mer")
    glass = pieces.lathe([(0.0, 0.0), (0.052, 0.004), (0.056, 0.02), (0.056, 0.17), (0.046, 0.2), (0.021, 0.232),
                          (0.019, 0.29), (0.024, 0.296), (0.022, 0.305), (0.0, 0.305)], 12)
    # The glass is opaque (no blending in the contract): the roll inside is painted on the side one sees.
    glass = glass.painted(lambda c, n: (0.86, 0.9, 0.62) if (0.035 < c[1] < 0.15 and n[0] > 0.45 and abs(n[2]) < 0.75)
                          else (0.2, 0.55, 0.42))
    glass.colors = np.clip(glass.face_colors() * g.uniform(0.85, 1.0, (len(glass.faces), 1)), 0, 1)
    lie = T.compose(T.rotate_y(0.5), T.translate(-0.15, 0.048, 0), T.rotate_z(-math.pi / 2 + 0.07))
    m.add(glass, M("verre", 0xFFFFFF, 0.06, 0.25), lie)
    m.add(pieces.cylinder(0.018, 0.035, 8, top=0.021).moved(0, 0.295, 0).shaded(g, 0.15), LIEGE, lie)
    m.add(pieces.torus(0.022, 0.005, 9, 4).moved(0, 0.262, 0), CORDE, lie)
    mound = pieces.blob(1.0, g, subdivisions=1, lumpiness=0.2).at(T.translate(-0.05, -0.012, 0.01), T.scale(0.16, 0.028, 0.1))
    m.add(mound.shaded(g, 0.04), SABLE, T.rotate_y(0.5))
    return m.rest()


# ---------------------------------------------------------------------- the life of the beach
WHITE, GREY, BLACK, YELLOW, RED = lin(0xF4F2EC), lin(0x9AA4B0), lin(0x23262C), lin(0xF0B428), lin(0xD0402A)


def gull_body(g, y: float) -> list:
    """The body, head, beak, eyes and tail of a gull, its belly at height y - 0.08, facing +z."""
    path = [(0, y - 0.01, -0.2), (0, y - 0.012, -0.11), (0, y, 0.0), (0, y + 0.02, 0.09), (0, y + 0.075, 0.14),
            (0, y + 0.105, 0.175)]
    body = pieces.sweep(path, (0.012, 0.055, 0.085, 0.068, 0.038, 0.042), sides=9)
    body = body.painted(lambda c, n: tuple(GREY) if (n[1] > 0.55 and c[2] < 0.07) else tuple(WHITE))
    head = pieces.icosphere(0.047, 2).at(T.translate(0, y + 0.115, 0.185), T.scale(0.95, 0.92, 1.05)).painted(WHITE)
    beak = pieces.sweep([(0, y + 0.11, 0.222), (0, y + 0.104, 0.265), (0, y + 0.089, 0.287)], (0.019, 0.011, 0.001), sides=6)
    beak = beak.painted(lambda c, n: tuple(RED) if (c[2] > 0.262 and n[1] < 0) else tuple(YELLOW))
    eyes = [pieces.icosphere(0.008, 0).moved(s * 0.038, y + 0.128, 0.208).painted(BLACK) for s in (-1, 1)]
    tail = pieces.hull([(-0.05, y - 0.005, -0.18), (0.05, y - 0.005, -0.18), (-0.065, y - 0.02, -0.3), (0.065, y - 0.02, -0.3),
                        (0, y + 0.012, -0.2), (0, y - 0.025, -0.2)]).painted(WHITE)
    return [merge(body, head, beak, tail, *eyes).shaded(g, 0.04)]


@kit.model("mouette", variants=2, tags=TAGS + ("animal",))
def mouette(v):
    """A gull standing on the beach, wings folded."""
    g = v.gen
    m = Model("mouette")
    y = 0.19
    m.add(gull_body(g, y), PLUMES)
    wings = []
    for s in (-1, 1):
        fold = pieces.hull([(s * 0.07, y + 0.06, 0.09), (s * 0.095, y + 0.0, 0.07), (s * 0.075, y + 0.075, -0.05),
                            (s * 0.092, y + 0.005, -0.1), (s * 0.022, y + 0.052, -0.24), (s * 0.05, y + 0.02, -0.05)])
        wings.append(fold.painted(GREY))
        tip = pieces.hull([(s * 0.05, y + 0.05, -0.17), (s * 0.075, y + 0.02, -0.15), (s * 0.006, y + 0.04, -0.34),
                           (s * 0.05, y + 0.05, -0.21)])
        wings.append(tip.painted(BLACK))
    m.add(merge(*wings).shaded(g, 0.05), PLUMES)
    legs = []
    for s in (-1, 1):
        legs.append(pieces.beam((s * 0.035, y - 0.06, 0.0), (s * 0.038, 0.006, 0.012), 0.012, sides=5))
        legs.append(pieces.extrude([(s * 0.038, 0.0), (s * 0.075, 0.075), (s * 0.038, 0.058), (s * 0.002, 0.075)], 0.008))
    m.add(merge(*legs).painted(YELLOW), PLUMES)
    if v.index == 1:
        m.root.parts = [(mesh.transformed(T.rotate_y(0.25)), mat) for mesh, mat in m.root.parts]
    return m


FLIGHT, FLAPS_AT, BEAT, BEATS = 6.0, 3.6, 0.6, 3          # seconds: a long glide, then a few strokes


def beat(t: float, lag: float) -> float:
    """The stroke of a wing at time t of the flight, -1 (down) to 1 (up), 0 while it glides."""
    u = t - FLAPS_AT - lag
    return math.sin(u / BEAT * TAU) if 0.0 <= u <= BEAT * BEATS else 0.0


@kit.model("mouette_vol", ground=None, tags=TAGS + ("animal",))
def mouette_vol(v):
    """A gull in flight, its wings jointed: 'aile_g' and 'aile_d' at the shoulders, each carrying
    'bout_g' or 'bout_d' at the elbow. Its animation 'voler' (6 s, a loop) glides for a long while,
    then beats its wings three times. Its origin is the middle of its body."""
    g = v.gen
    m = Model("mouette_vol")
    m.add(gull_body(g, 0.0), PLUMES)
    for name, tip_name, s in (("aile_g", "bout_g", 1), ("aile_d", "bout_d", -1)):
        wing = m.child(name, T.translate(s * 0.06, 0.035, 0.02))
        inner = pieces.hull([(0, 0.008, 0.08), (0, -0.012, -0.07), (0, -0.006, 0.08), (s * 0.27, 0.075, 0.09),
                             (s * 0.27, 0.062, -0.055), (s * 0.27, 0.085, 0.06), (0, 0.006, -0.06)])
        wing.add(inner.painted(GREY).shaded(g, 0.05), PLUMES)
        hand_wing = wing.child(tip_name, T.translate(s * 0.27, 0.074, 0.01))
        outer = pieces.hull([(0, 0.004, 0.08), (0, -0.012, -0.065), (s * 0.16, 0.008, 0.035),
                             (s * 0.16, -0.002, -0.06), (s * 0.03, 0.011, 0.01)])
        tip = pieces.hull([(s * 0.16, 0.008, 0.035), (s * 0.16, -0.004, -0.06), (s * 0.35, -0.029, -0.095),
                           (s * 0.18, 0.011, -0.01)])
        hand_wing.add(merge(outer.painted(GREY), tip.painted(BLACK)).shaded(g, 0.05), PLUMES)
    m.socket("centre", T.identity())

    clip = m.clip("voler")
    times = [round(k * 0.06, 3) for k in range(int(round(FLIGHT / 0.06)) + 1)]
    for name, tip_name, s in (("aile_g", "bout_g", 1), ("aile_d", "bout_d", -1)):
        sway = [0.04 * math.sin(t / FLIGHT * TAU) for t in times]
        clip.rotate(name, times, [T.rotate_z(s * (w + 0.55 * beat(t, 0.0))) for t, w in zip(times, sway)])
        clip.rotate(tip_name, times, [T.rotate_z(s * (0.6 * w + 0.45 * beat(t, 0.1))) for t, w in zip(times, sway)])
    return m


@kit.model("crabe", variants=2, tags=TAGS + ("animal", "ressource"))
def crabe(v):
    """A shore crab: nodes 'pince_g', 'pince_d', 'pattes_g', 'pattes_d' to move them."""
    g = v.gen
    scale = 1.0 if v.index == 0 else 0.65
    m = Model("crabe")
    pts = []
    for a in np.linspace(0, TAU, 11)[:-1]:
        x, z = math.cos(a), math.sin(a)
        pts.append((0.105 * x, 0.062, 0.072 * z + 0.008 * abs(x)))
        pts.append((0.085 * x, 0.038, 0.058 * z))
    pts += [(-0.045, 0.098, 0.0), (0.045, 0.098, 0.0), (0.0, 0.092, 0.045), (0.0, 0.1, -0.03)]
    shell = pieces.hull(pts)
    m.add(shell.painted(lambda c, n: (1.0, 0.92, 0.85) if c[1] < 0.055 else (1, 1, 1)).shaded(g, 0.16), CARAPACE)
    for s in (-1, 1):
        m.add(pieces.beam((s * 0.028, 0.075, 0.062), (s * 0.038, 0.122, 0.085), 0.01, sides=5), CARAPACE)
        m.add(pieces.icosphere(0.013, 1).moved(s * 0.039, 0.128, 0.087), OEIL)
    for name, s in (("pince_g", 1), ("pince_d", -1)):
        claw = m.child(name, T.translate(s * 0.08, 0.055, 0.045))
        big = 1.35 if s < 0 else 1.0
        arm = pieces.sweep([(0, 0, 0), (s * 0.055, 0.02, 0.028), (s * 0.052, 0.022, 0.085)], (0.018, 0.016, 0.013), sides=6)
        c = np.array((s * 0.047, 0.025, 0.108))
        low = pieces.hull([c + big * np.array(p) for p in ((0, -0.02, -0.025), (s * 0.026, -0.006, -0.008), (-s * 0.02, -0.004, -0.008),
                                                          (s * 0.004, -0.012, 0.055), (0, 0.006, -0.01))])
        up = pieces.hull([c + big * np.array(p) for p in ((0, 0.028, -0.022), (s * 0.022, 0.014, -0.008), (-s * 0.018, 0.012, -0.008),
                                                         (-s * 0.006, 0.02, 0.05), (0, 0.004, -0.012))])
        claw.add(merge(arm, low, up).shaded(g, 0.14), CARAPACE)
    for name, s in (("pattes_g", 1), ("pattes_d", -1)):
        legs = m.child(name, T.translate(s * 0.075, 0.055, 0.0))
        parts = []
        for k, z in enumerate((0.022, -0.008, -0.036, -0.058)):
            reach = 0.085 + 0.012 * (1 - abs(k - 1.5) / 1.5)
            knee = (s * reach * 0.62, 0.03, z * 1.55)
            foot = (s * reach * 1.15, -0.051, z * 2.0)
            parts.append(pieces.sweep([(0, -0.005, z * 0.8), knee, foot], (0.012, 0.01, 0.002), sides=5))
        legs.add(merge(*parts).shaded(g, 0.14), CARAPACE)
    if scale != 1.0:
        m.root.parts = [(mesh.transformed(T.scale(scale)), mat) for mesh, mat in m.root.parts]
        for child in m.root.children:
            child.matrix = T.scale(scale) @ child.matrix
    return m


# ---------------------------------------------------------------------- the spit over the fire
SPIT_HEIGHT, SPIT_PLACES = 0.915, (-0.25, 0.25)
POISSON_GRILLE = M("poisson_grille", 0xFFFFFF, 0.55)
NAGEOIRE_GRILLEE = M("nageoire_grillee", 0xFFFFFF, 0.6, double_sided=True)
OEIL_CUIT = M("oeil_cuit", 0xE8E2D4, 0.6)
# the skin of a cooked fish: (back, belly, dark bars of the grill, shading)
COOKED = {"doree": (0xC9822C, 0xFFD070, 5.0, 0.08), "brulee": (0x171010, 0x3A261B, 0.0, 0.3)}


@kit.model("broche", ground=0.05, tags=TAGS + ("camp",))
def broche(v):
    """Two forked sticks and a branch across them, over the fire (same origin as 'feu_de_camp'), with
    two places for fish: sockets 'poisson_1' and 'poisson_2', on the branch."""
    g = v.gen
    m = Model("broche")
    wood = []
    for side in (-1, 1):
        x = 0.86 * side
        fork = np.array((x, SPIT_HEIGHT - 0.06, 0.0))
        wood.append(pieces.sweep([(x + 0.07 * side, 0.0, g.uniform(-0.02, 0.02)), (x + 0.02 * side, 0.45, 0), fork],
                                 (0.034, 0.028, 0.027), sides=v.sides(7)))
        for prong in (-1, 1):
            wood.append(pieces.sweep([fork - (0, 0.02, 0), fork + (0, 0.07, 0.04 * prong), fork + (0.01 * side, 0.17, 0.085 * prong)],
                                     (0.022, 0.017, 0.009), sides=v.sides(6)))
    m.add(merge(*wood).shaded(g, 0.15), POTEAU)
    spit = pieces.sweep([(-1.0, SPIT_HEIGHT + 0.004, 0.006), (-0.45, SPIT_HEIGHT - 0.006, -0.004), (0.1, SPIT_HEIGHT, 0.004),
                         (0.6, SPIT_HEIGHT - 0.004, -0.003), (0.98, SPIT_HEIGHT + 0.006, 0.0)],
                        (0.015, 0.017, 0.017, 0.016, 0.012), sides=v.sides(6))
    m.add(spit.painted((1.35, 1.25, 1.1)).shaded(g, 0.12), BOIS_FLOTTE)
    for number, x in enumerate(SPIT_PLACES, 1):
        m.socket(f"poisson_{number}", T.translate(x, SPIT_HEIGHT, 0))
    return m


def spit_fish(v, name: str, cooked: str | None) -> Model:
    """A dorade to thread on the spit: along x, belly down, its origin where the branch goes through."""
    g = v.gen
    length, height, width, profile, back, belly, extra = FISH["dorade"]
    looks, shade = dict(extra), 0.0
    if cooked:
        back, belly, looks["stripes"], shade = COOKED[cooked]
    catch = fish(g, length, height, width, PROFILES[profile], (lin(back), lin(belly)), **looks)
    low, high = catch.bounds()
    place = T.compose(T.rotate_y(math.pi / 2), T.translate(0, -(low[1] + high[1]) / 2, 0))
    m = Model(name)
    for mesh, mat in catch.root.parts:
        if cooked:
            mat = {"ecaille": POISSON_GRILLE, "nageoire": NAGEOIRE_GRILLEE, "oeil": OEIL_CUIT}.get(mat.name, mat)
            if mat is not OEIL_CUIT:
                mesh = mesh.shaded(g, shade)
        m.add(mesh, mat, place)
    return m


@kit.model("dorade_broche_crue", ground=None, tags=TAGS + ("poisson",))
def dorade_broche_crue(v):
    """A raw dorade on the spit (its origin is on the branch; head towards +x)."""
    return spit_fish(v, "dorade_broche_crue", None)


@kit.model("dorade_broche_doree", ground=None, tags=TAGS + ("poisson",))
def dorade_broche_doree(v):
    """The same, golden with the marks of the fire: ready."""
    return spit_fish(v, "dorade_broche_doree", "doree")


@kit.model("dorade_broche_brulee", ground=None, tags=TAGS + ("poisson",))
def dorade_broche_brulee(v):
    """The same, burnt."""
    return spit_fish(v, "dorade_broche_brulee", "brulee")


# ---------------------------------------------------------------------- what one carried
SAC = M("sac_rouge", 0xD24A30, 0.85)
SAC_COUVERTURE = M("sac_couverture", 0x2E6E9E, 0.9)


@kit.model("sac_affaires", tags=TAGS + ("camp",))
def sac_affaires(v):
    """The bag of materials left where one fainted: a full red sack tied at the neck with a blue roll
    against it, 60 cm high, to be found from afar on the sand as in the grass."""
    g = v.gen
    m = Model("sac_affaires")
    sides = v.sides(12)
    sack = pieces.lathe([(0.0, 0.0), (0.2, 0.0), (0.285, 0.09), (0.29, 0.2), (0.235, 0.34), (0.13, 0.43), (0.065, 0.47),
                         (0.075, 0.5), (0.13, 0.57), (0.06, 0.575), (0.0, 0.55)], sides)
    points = sack.vertices.copy()
    angle = np.arctan2(points[:, 2], points[:, 0])
    folds = 1.0 + 0.07 * np.sin(3 * angle + 11 * points[:, 1]) + 0.04 * np.sin(5 * angle - 7 * points[:, 1])
    points[:, 0] *= folds
    points[:, 2] *= folds * 0.9
    sack.vertices = points
    m.add(sack.shaded(g, 0.1), SAC)
    cord = [pieces.torus(0.074, 0.016, sides, v.sides(5)).moved(0, y, 0) for y in (0.462, 0.49)]
    cord.append(pieces.sweep([(0.04, 0.47, 0.07), (0.1, 0.4, 0.16), (0.11, 0.3, 0.235)], (0.012, 0.012, 0.016),
                             sides=v.sides(5)))
    m.add(merge(*cord).shaded(g, 0.12), CORDE)
    roll = T.compose(T.translate(0.02, 0.092, 0.33), T.rotate_y(0.18), T.rotate_z(math.pi / 2))
    m.add(pieces.cylinder(0.092, 0.56, sides).at(T.translate(0, -0.28, 0)).shaded(g, 0.08), SAC_COUVERTURE, roll)
    straps = [pieces.torus(0.094, 0.013, sides, v.sides(4)).moved(0, y, 0) for y in (-0.16, 0.16)]
    m.add(merge(*straps).shaded(g, 0.1), CUIR, roll)
    return m
