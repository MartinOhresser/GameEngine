"""The land of games/ilot: the bay of games/ile3d, metre for metre, at the east end of an island six times as wide, with
three others around it, each a bridge away. (games/ile3d keeps its own: make_island.py is only read here.)

The bay is closed at first, by what one sees: a spur of cliffs that ends in the sea to the north and another to the south,
the reef from one to the other, and between them, behind the hill, a jungle too thick to go through (THICKETS). That jungle
is in parts, each its own Scatter: a scatter3d.Clearing that answers to its tag opens a way through it, and hiding the
Scatter and disabling it takes it all away.

World units are metres, x to the right, z towards the south; the sea is at height 0."""

import numpy as np

import make_island as isle
from make_island import fbm, mound, smooth_max, ss

WIDE, DEEP = 750.0, 948.0           # metres, west to east and north to south
CENTRE = (-135.0, 6.0)              # its numbers fall on those of the old grid: the bay is the same
CELL = 3.0                          # metres a side of its squares: those of its table, for it to be light to draw
STEP = isle.STEP

# What closes the bay, seen from above (x, z). The spurs, each from the hill to the sea; the jungle, from one to the other.
NORTH = [(-30, -66), (8, -66), (38, -64), (62, -67), (88, -76)]
SOUTH = [(-22, 90), (8, 92), (38, 93), (62, 95), (86, 101)]
WEST = [(-30, -66), (-58, -62), (-80, -44), (-88, -14), (-86, 20), (-78, 50), (-56, 74), (-22, 90)]
REEF_N, REEF_S = [(88, -76), (98, -112), (122, -146), (146, -152)], [(86, 101), (104, 132), (130, 152), (142, 146)]
# The crest of the reef, from one spur to the other.
REEF = [(82, -74), *REEF_N, (155, -140), (167, -120), (181, -98), (183, -60), (180, -30), (173, 0), (171, 60), (170, 80), (164, 100),
        (150, 120), (142, 136), *REEF_S[-2::-1], (82, 99)]
BROW = [(-33, -55), (-48, -53), (-62, -49)]    # the jungle climbs to there: below, one slides and does not come back up
AROUND_BAY = [*WEST, *SOUTH[1:], *REEF_S[1:], (230, 110), (245, 0), (230, -110), *REEF_N[::-1], *NORTH[-2:0:-1]]
SPUR, SPUR_WIDE = 13.0, 8.0         # metres over the ground, and from its middle to its edge
TIP_DEEP = 17.0                      # metres of deep water around the end of a spur
VERGE = 9.0                         # metres of grass before it, for the wall of leaves to be seen
THICK = 9.0                         # metres from the middle of the jungle to its edge


# ------------------------------------------------------------------------------------- distances
def to_line(x, z, line):
    """Metres to the nearest point of a line, and how far along it that is, 0 to 1."""
    best, where, gone = np.full(np.shape(x), 1e9), np.zeros(np.shape(x)), 0.0
    whole = sum(np.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(line, line[1:]))
    for (ax, az), (bx, bz) in zip(line, line[1:]):
        length = np.hypot(bx - ax, bz - az)
        t = np.clip(((x - ax) * (bx - ax) + (z - az) * (bz - az)) / length ** 2, 0, 1)
        far = np.hypot(x - ax - t * (bx - ax), z - az - t * (bz - az))
        where = np.where(far < best, (gone + t * length) / whole, where)
        best, gone = np.minimum(best, far), gone + length
    return best, where


def in_jungle(x, z):
    """Metres to the middle of the jungle that closes the bay, and how far along it, from north to south."""
    far, along = to_line(x, z, WEST)
    brow, _ = to_line(x, z, BROW)
    return np.minimum(far, brow + 1), along


def out_of_bay(x, z):
    """Metres outside what closes the bay; below 0 inside."""
    inside = np.zeros(np.shape(x), bool)
    for (ax, az), (bx, bz) in zip(AROUND_BAY, [*AROUND_BAY[1:], AROUND_BAY[0]]):
        if az != bz:
            inside ^= ((az > z) != (bz > z)) & (x < (bx - ax) * (z - az) / (bz - az) + ax)
    return np.where(inside, -1, 1) * to_line(x, z, [*AROUND_BAY, AROUND_BAY[0]])[0]


# ------------------------------------------------------------------------------------- the relief
def disc(x, z, cx, cz, r, stretch=1.0):
    return r - np.hypot((x - cx) / stretch, z - cz)


def shore_of(x, z):
    """Metres inland of the coast of all the islands but the bay (below 0 in the sea), about."""
    wx = x + 16 * fbm(x, z, 95, 111) + 5 * fbm(x, z, 30, 112)
    wz = z + 16 * fbm(x, z, 95, 121) + 5 * fbm(x, z, 30, 122)
    at = lambda *of: disc(wx, wz, *of)
    land = at(-60, 0, 128)
    for part, k in ((at(0, -118, 74), 30), (at(6, 128, 72), 30), (at(-215, 40, 150, 1.15), 50), (at(-300, -75, 135), 50),
                    (at(-150, -150, 88), 40), (at(-90, 170, 92), 40), (at(-330, 130, 105), 40)):
        land = smooth_max(land, part, k)
    # A deep cove to the south-west, for ships one day.
    land = -smooth_max(-land, disc(wx, wz, -205, 262, 62), 16)
    for part in (at(-128, -330, 58, 1.2), at(128, 262, 60), at(-290, 352, 66, 1.35)):
        land = np.maximum(land, part)
    return land


def beyond(x, z):
    """The heights of what lies outside the bay."""
    d = shore_of(x, z)
    beach = 7 + 5 * fbm(x, z, 80, 131)
    dry = 0.075 * np.clip(d, 0, beach) + 0.5 * ss(beach * 0.55, beach, d)
    # A plain to build on, in the middle; a range behind it, that one sees from everywhere; hills at both ends.
    rise = ss(beach, beach + 70, d)
    plain = 5.0 * ss(beach, beach + 34, d) + 2.5 * rise
    flat = np.clip(mound(x, z, -215, 60, 78, 62) * 1.5, 0, 1)
    hills = (78 * mound(x, z, -345, -92, 50, 46) + 46 * mound(x, z, -268, -132, 44, 34) + 34 * mound(x, z, -400, -20, 34, 50)
             + 34 * mound(x, z, -140, -172, 34, 28) + 22 * mound(x, z, 14, -140, 32, 24) + 30 * mound(x, z, -82, 182, 34, 28)
             + 26 * mound(x, z, -372, 150, 34, 30) + 16 * mound(x, z, 20, 150, 30, 22)
             + 26 * mound(x, z, -132, -334, 24, 20) + 18 * mound(x, z, 134, 268, 22, 24) + 16 * mound(x, z, -318, 360, 34, 20))
    rough = ss(beach + 4, beach + 34, d) * (1 - 0.9 * flat)
    h = np.where(d < 0, np.maximum(d * 0.17, -3.4), 0) + dry + plain + rise * hills * (1 - flat)
    h += rough * (5.0 * fbm(x, z, 46, 141) + 1.4 * fbm(x, z, 13, 151)) + 0.05 * fbm(x, z, 9, 51, 2) * ss(-6, 4, d)
    # Shallows all around, then the deep.
    h += ss(-6, -24, d) * 1.1 * ss(0.0, 0.6, fbm(x, z, 34, 62, 2))
    return h - 15 * ss(34, 62, -d) - 24 * ss(60, 95, -d)


def spurs(x, z):
    """How high the two walls of rock stand over the ground."""
    high = np.zeros(np.shape(x))
    for line, seed in ((NORTH, 161), (SOUTH, 171)):
        far, along = to_line(x, z, line)
        edge = SPUR_WIDE + 7 * fbm(x, z, 26, seed, 3) - 2.5 * ss(0.8, 1, along)
        tall = SPUR + np.maximum(7 * fbm(x, z, 24, seed + 1, 3), -1.5) + ss(0.65, 0.9, along)
        # In two steps, the lower one narrow where the upper one is wide.
        ledge = 1.5 + 3 * np.clip(fbm(x, z, 15, seed + 2, 2) + 0.3, 0, 1)
        low = 0.5 + 0.16 * np.maximum(fbm(x, z, 19, seed + 3, 2), -0.4)    # neither step is one to climb
        high = np.maximum(high, tall * (low * (1 - ss(edge + ledge - 1.5, edge + ledge + 1.5, far)) + (1 - low) * (1 - ss(edge - 3, edge, far))))
    return high


def heights(x, z):
    out = out_of_bay(x, z)
    share = ss(0, 26, out)
    h = isle.heights(x, z) * (1 - share) + beyond(x, z) * share
    # The reef goes from its old crest to the end of each spur.
    for line in (REEF_N, REEF_S):
        far, _ = to_line(x, z, line)
        crest = np.where(far < 60, -0.08 + 0.3 * np.maximum(fbm(x, z, 13, 71, 3), 0), -99.0)
        side = np.clip(far - 3.5, 0, None)
        h = np.maximum(h, crest - 0.32 * side - 0.02 * side * side)
        # At the foot of the spur's end the sea is too deep to wade around it.
        tip = np.hypot(x - line[0][0], z - line[0][1])
        h = np.minimum(h, -2.3 + 4.5 * ss(TIP_DEEP, TIP_DEEP + 9, tip) + 99 * (tip > TIP_DEEP + 9))
    return h + spurs(x, z)


# ---------------------------------------------------------------------------------- where things grow
def meadow(x, z):
    """The open ground where a town can stand, 0 to 1."""
    return ss(0.45, 0.8, np.clip(mound(x, z, -215, 60, 62, 50) * 1.7, 0, 1))


def forest(x, z, h):
    """How thick the forest is, 0 to 1: that of the bay as it was; beyond, hills under trees and a wide meadow."""
    out = out_of_bay(x, z)
    old = ss(4.0, 8.0, h) * ss(-0.75, -0.35, fbm(x, z, 40, 81)) * (1 - ss(62, 84, z))
    new = ss(4.0, 7.0, h) * ss(-0.5, -0.1, fbm(x, z, 48, 181)) * (1 - meadow(x, z))
    near = in_jungle(x, z)[0]
    return np.clip(np.where(out < 0, old, new), 0, 1) * (near > THICK + np.where(out < 0, 4.5, -1))    # no pocket to be caught in, inside


def palms(x, z, h):
    out = out_of_bay(x, z)
    share = np.where(out < 0, ss(-0.25, 0.45, fbm(x, z, 24, 91)), ss(0.0, 0.6, fbm(x, z, 24, 91)))
    return np.clip(ss(1.1, 1.7, h) * (1 - ss(7, 14, h)) * share, 0, 1)


# ---------------------------------------------------------------------------------- the grids and the scene
OLD = isle.SIZE                     # what make_island.py sows stays where it sows it: over its own square,
NEAR = 14.0                         # and no further than this many metres out of the bay
THICKETS = {"thicket_north": (0.0, 0.27), "thicket_west": (0.27, 0.52), "thicket_hill": (0.52, 0.74), "thicket_south": (0.74, 1.0)}
# The trees of the forest (tools/models/trees.py): model, share, and what of it stops a body (radius, height), its trunk.
TREES = {"arbre_rond_a": 3, "arbre_rond_b": 3, "arbre_rond_c": 1.5, "arbre_parasol_a": 1.2, "arbre_parasol_b": 1, "arbre_haut": 1.4}
TRUNK = {"radius": 0.34, "height": 3.6}
THICK_TRUNK = {"radius": 1.1, "height": 9.0}    # in the jungle that closes the bay
BUSHES = {"arbuste_a": 1.5, "arbuste_b": 1.3}


def square(centre, size, step, deep=None):
    along = lambda size: np.arange(-size / 2, size / 2 + step / 2, step)
    return np.meshgrid(centre[0] + along(size), centre[1] + along(deep or size))


def outside_old(x, z):
    return (np.abs(x) > OLD / 2) | (np.abs(z) > OLD / 2)


def box_of(share):
    """The middle and the size of the square that holds a part of the jungle."""
    x, z = square((-60, 10), 240, 3.0)
    far, along = in_jungle(x, z)
    mine = (far < THICK + 3) & (along >= share[0] - 0.02) & (along <= share[1] + 0.02)
    low, high = (x[mine].min(), z[mine].min()), (x[mine].max(), z[mine].max())
    size = 6 * np.ceil(max(high[0] - low[0], high[1] - low[1]) / 6 + 1)
    return (float(3 * round((low[0] + high[0]) / 6)), float(3 * round((low[1] + high[1]) / 6))), float(size)


def crest(x, z):
    """Where rocks stand out of the surf: the old reef in front of the bay, and what ties it to the spurs."""
    old = (np.abs(isle.past_reef(x, z)) < 9) & (out_of_bay(x, z) < 6) & (x > 90)
    new = np.minimum(to_line(x, z, REEF_N)[0], to_line(x, z, REEF_S)[0]) < 9
    return old | new


def make():
    """Writes the tables: the heights, and where things grow."""
    x, z = square(CENTRE, WIDE, STEP, DEEP)
    h = heights(x, z)
    isle.grid(h, "heights", 2)
    away = out_of_bay(x, z) > NEAR
    isle.grid(forest(x, z, h) * away, "forest_beyond", 1)
    isle.grid(palms(x, z, h) * away, "palms_beyond", 1)
    x, z = square((0, 0), OLD, STEP)
    h = heights(x, z)
    near = out_of_bay(x, z) <= NEAR
    seen = in_jungle(x, z)[0] > THICK + VERGE
    isle.grid(forest(x, z, h) * near * seen, "forest", 2)
    isle.grid(palms(x, z, h) * near * seen, "palms", 2)
    isle.grid(crest(x, z) * 1.0, "crest", 0)
    isle.grid(near * 1.0, "wild", 0)
    x, z = square(CENTRE, WIDE, 2 * STEP, DEEP)
    isle.grid(outside_old(x, z) * 1.0, "beyond", 0)
    for name, share in THICKETS.items():
        centre, size = box_of(share)
        x, z = square(centre, size, STEP)
        far, along = in_jungle(x, z)
        isle.grid((far < THICK) * (along >= share[0] - 0.02) * (along <= share[1] + 0.02) * 1.0, name, 0)


GRIDS = ("heights", "forest", "palms", "forest_beyond", "palms_beyond", "crest", "wild", "beyond", *THICKETS)


def choices(scatter, models, **more):
    return [{"components": {"scatter3d.Choice": {"scatter": scatter, "model": model, "weight": weight} | more}} for model, weight in models.items()]


def regrown(sown):
    """What make_island.py sows, with the trees and the bushes of this island in the place of its own."""
    made, done = [], set()
    for one in sown:
        choice = one["components"].get("scatter3d.Choice")
        kind = next((kind for kind in ("jungle", "bush") if choice and choice["model"].startswith(kind)), None)
        if kind is None:
            made.append(one)
        elif (kind, choice["scatter"]) not in done:
            done.add((kind, choice["scatter"]))
            steep = choice["scatter"].endswith("_steep")
            made += choices(choice["scatter"], TREES, **({} if steep else TRUNK)) if kind == "jungle" else choices(choice["scatter"], BUSHES)
        if one.get("name", "").startswith("forest"):
            one["components"]["scatter3d.Scatter"]["offset"] = -0.05
        if one.get("name") == "undergrowth":
            one["components"]["scatter3d.Scatter"]["reach"] = 110
        if one.get("name") == "great_ferns":
            one["components"]["scatter3d.Scatter"].update(scale_low=1.2, scale_high=2.0, reach=140)
            # (round bushes among them: some of these ferns were as wide as a house)
            made += choices("great_ferns", {name: 0.8 * share for name, share in BUSHES.items()})
    return made


def nature():
    """What make_island.py sows, over the land that is there now; then the same further away, and what closes the bay."""
    made = []
    for one in isle.nature():
        parts = one["components"]
        if parts.get("scatter3d.Clearing", {}).get("scatter") == "reef" and parts["scatter3d.Clearing"]["radius"] != 26:
            continue                # the crest has its own table here
        if one.get("name", "").endswith("_steep"):
            parts["scatter3d.Scatter"]["slope_to"] = 62     # nothing holds to the face of a cliff
        if one.get("name") == "reef":
            parts["scatter3d.Scatter"]["grid"] = "crest"
        if one.get("name") in ("great_ferns", "undergrowth"):
            parts["scatter3d.Scatter"]["grid"] = "wild"     # every plant counts: none where nobody goes yet
        made.append(one)
    made = regrown(made)
    wide = {"width": WIDE, "depth": DEEP, "at": CENTRE}
    palm = {"palmier_a": 1, "palmier_b": 1, "palmier_d": 1}
    rocks = {"rocher_grand_a": 1, "rocher_grand_b": 1, "rocher_grand_c": 1}
    small = {"rocher_a": 2, "rocher_b": 2, "rocher_c": 2, "rocher_d": 2}
    made += [
        *isle.sow("forest_beyond", TREES, grid="forest_beyond", spacing=7.6, jitter=0.9, scale_low=1.5, scale_high=2.4, offset=-0.9,
                  vary=0.5, lod=40, seed=12, **wide),
        *isle.sow("palms_beyond", palm, grid="palms_beyond", spacing=11, jitter=1, density=0.6, scale_low=0.9, scale_high=1.5,
                  offset=-0.15, vary=0.5, lod=40, seed=13, **wide),
        *isle.sow("shore_beyond", small | {"rocher_grand_a": 0.4}, grid="beyond", **{"from": -1.0}, to=0.3, spacing=6, jitter=1, clump=17,
                  clump_share=0.4, scale_low=0.9, scale_high=1.9, offset=-0.12, red=118, green=106, blue=108, lean=0.8, vary=0.8,
                  reach=300, lod=40, seed=14, **wide),
        *isle.sow("rocks_beyond", rocks, grid="beyond", **{"from": 5}, slope_from=32, spacing=11, jitter=1, density=0.4, scale_low=1.2,
                  scale_high=3.2, offset=-0.3, lean=0.7, red=150, green=140, blue=136, vary=0.6, lod=50, seed=16, **wide),
        # Great rocks where the reef comes to the spurs: a boat sees that it does not pass.
        *[one for name, line, seed in (("gate_north", REEF_N, 17), ("gate_south", REEF_S, 18)) for one in isle.sow(
            name, rocks, at=tuple(np.mean(line, axis=0)), width=100, depth=110, grid="", **{"from": -2.6}, to=1.5, spacing=3.4, jitter=0.8,
            density=0.8, scale_low=0.9, scale_high=2.0, offset=-0.4, red=205, green=186, blue=178, lean=0.4, vary=0.8, lod=60, seed=seed)],
    ]
    for i, (name, share) in enumerate(THICKETS.items()):
        centre, size = box_of(share)
        made += isle.sow(name, TREES | {"palmier_a": 1, "palmier_b": 1, "palmier_d": 1}, grid=name, at=centre, width=size,
                         depth=size, spacing=2.6, jitter=0.35, scale_low=1.0, scale_high=1.4, offset=-0.05, vary=0.6, lod=40, seed=70 + i)
        # What one sees between the trunks: bushes, that stop nobody by themselves. Whoever opens a way takes them away too.
        made += isle.sow(f"{name}_low", BUSHES | {"undergrowth_a": 0.6, "undergrowth_b": 0.6}, grid=name, at=centre, width=size, depth=size, spacing=1.9,
                         jitter=1, density=0.7, scale_low=1.0, scale_high=1.8, offset=-0.1, vary=0.8, reach=70, lod=25, seed=80 + i)
    # No boulder hangs from the walls of the spurs.
    for ax, az, bx, bz in [(*a, *b) for line in (NORTH, SOUTH) for a, b in zip(line, line[1:])]:
        made += [isle.clearing((round((ax + bx) / 2, 1), round((az + bz) / 2, 1)), 19, scatter=rocks_of)
                 for rocks_of in ("hill_rocks", "hill_rocks_steep")]
    made += surf()
    for one in made:                # (a gate has no table)
        if one["components"].get("scatter3d.Scatter", {}).get("grid") == "":
            del one["components"]["scatter3d.Scatter"]["grid"]
        choice = one["components"].get("scatter3d.Choice", {})
        if choice.get("scatter") in THICKETS:
            # Wider than its trunk, for nobody to go between two of them, yet near enough for a hatchet to reach it; and tall, or from the
            # slope above one would jump on a lower one, and over.
            choice |= THICK_TRUNK
    return made


def surf():
    """Nobody walks over the reef, not even who slid from a rock into deep water: it stops a body where the waves break."""
    made = []
    for (ax, az), (bx, bz) in zip(REEF, REEF[1:]):
        made.append({"components": {
            "transform3d.Position": {"x": round((ax + bx) / 2, 2), "y": 1.0, "z": round((az + bz) / 2, 2)},
            "transform3d.Rotation": {"yaw": round(float(np.degrees(np.arctan2(az - bz, bx - ax))), 1)},
            "collision3d.Box": {"width": round(float(np.hypot(bx - ax, bz - az)) + 1, 1), "height": 14, "depth": 1.5},
            "collision3d.Solid": {}}})
    return made


def ground():
    return {"name": "island", "components": {
        "transform3d.Position": {"x": CENTRE[0], "z": CENTRE[1]},
        "terrain3d.Terrain": {"width": WIDE, "depth": DEEP, "cell": CELL, "grid": "heights",
                              "detail": 0.18, "detail_scale": 5, "noise_from": 1.9, "noise_full": 5},
        "collision3d.Solid": {"friction": 6}}}
