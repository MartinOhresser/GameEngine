"""A bay to play in: a wooded island 480 metres wide whose beach opens to the east (+x) on a lagoon that a reef closes, with a
hill behind it, a headland to the north and a meadow to the south.

    x, z = bay.over()
    relief.grid(folder, bay.heights(x, z), "heights", 2)            # bay.tables(folder) writes the three of them
    scene = [relief.ground(bay.SIZE, bay.SIZE, bay.CELL), *bay.LAYERS, *bay.nature()]
    start = (bay.coast(34, 13), 34)                                  # on the sand, 13 metres from the water

heights may be taken as they are, or be a part of a larger land. The models are named as those of games/ilot/models (palms, ferns,
jungle, rocks, shells), which a game copies. World units are metres, z towards the south, the sea at height 0. Needs numpy."""

import numpy as np

from . import relief
from .relief import clearing, fbm, layer, mound, smooth_max, ss

SIZE = 480.0  # metres a side
STEP = 3.0  # metres between two numbers of the grids
CELL = 2.0  # metres a side of the cells of the relief
# In the lagoon, seen from the beach: where something drifts, about 130 m from the north of the beach.
OFFING = (150.0, 44.0)


def bulk(x, z):
    """How far inside the island (metres) as if it had no bay: below 0 off its outline, about."""
    wx = x + 9 * fbm(x, z, 70, 11) + 3 * fbm(x, z, 22, 12)
    wz = z + 9 * fbm(x, z, 70, 21) + 3 * fbm(x, z, 22, 22)
    disc = lambda cx, cz, r: r - np.hypot(wx - cx, wz - cz)
    land = smooth_max(disc(-45, 5, 112), disc(20, -92, 62), 30)
    return smooth_max(land, disc(12, 98, 58), 34), disc(118, 4, 92)


def inland(x, z):
    """How far inside the coast (metres, below 0 in the sea), about."""
    land, bay = bulk(x, z)
    return -smooth_max(-land, bay, 14)


def past_reef(x, z):
    """How far beyond the crest of the reef (metres, below 0 in the lagoon). It goes all the way
    around: close to the coast, and far from it to the east, where the bay opens on a wide lagoon."""
    return -bulk(x, z)[0] - (46 + 56 * ss(20, 110, x) * (1 - 0.65 * ss(80, 170, np.abs(z))))


def heights(x, z):
    d = inland(x, z)
    # How wide the beach is: broad in the bay, narrow around the rest of the coast.
    bay = mound(x, z, 30, 5, 34, 62)
    beach = 7 + 17 * bay
    shore = np.where(d < 0, np.maximum(d * 0.17, -3.4), 0)
    dry = 0.075 * np.clip(d, 0, beach) + 0.5 * ss(beach * 0.55, beach, d)
    # Behind it: rising ground, a big hill to the west of the bay, a headland that closes it to
    # the north, low hills and a meadow to the south.
    rise = ss(beach, beach + 58, d)
    hills = (4.5 * ss(beach, beach + 26, d)
             + rise * (50 * mound(x, z, -44, -30, 34, 44) + 26 * mound(x, z, -84, 34, 34)
                       + 24 * mound(x, z, -20, -96, 30, 24))
             + ss(beach * 0.6, beach + 24, d) * 19 * mound(x, z, 30, -104, 24, 17)
             + rise * 9 * mound(x, z, 6, 104, 30))
    rough = ss(beach + 4, beach + 34, d) * ss(3, 14, hills)
    h = shore + dry + hills + rough * (4.2 * fbm(x, z, 38, 31) + 1.2 * fbm(x, z, 12, 41))
    # Hardly a ripple on the sand: under a low sun, the least slope of a facet shows.
    h += (0.03 + 0.09 * ss(beach, beach + 8, d)) * fbm(x, z, 9, 51, 2) * ss(-6, 4, d)
    # The lagoon: a sandy floor with wide shoals, that the reef closes; beyond, the deep.
    off = past_reef(x, z)
    sea = ss(-6, -24, d) * ss(-4, -16, off)
    h += sea * (0.6 * fbm(x, z, 26, 61, 2) + 1.1 * ss(0.1, 0.7, fbm(x, z, 34, 62, 2)))
    # Its crest is just under the water, or just over: the sea breaks on it, and a boat stays in, even
    # a raft that goes a hand deep. (It is not to go below that anywhere: a hull finds the gap.)
    crest = smooth_max(-0.12 + 0.42 * fbm(x, z, 13, 71, 3), np.full_like(x, -0.08), 0.08)
    crest = np.where(d < -14, crest, -99)
    side = np.clip(np.abs(off) - 3.5, 0, None)
    h = smooth_max(h, crest - 0.32 * side - 0.02 * side * side, 0.35)
    h -= 15 * ss(7, 34, off)
    # Out of sight at the edge of the relief, where the water has no bottom any more.
    h -= 24 * ss(14, 46, off)
    return h


def forest(x, z, h):
    """How thick the forest is, 0 to 1: it covers the hills, with clearings; not the meadow of the south."""
    return ss(4.0, 8.0, h) * ss(-0.75, -0.35, fbm(x, z, 40, 81)) * (1 - ss(62, 84, z))


def palms(x, z, h):
    """The same for the palms: a fringe behind the sand, in groves."""
    return ss(1.1, 1.7, h) * (1 - ss(7, 14, h)) * ss(-0.25, 0.45, fbm(x, z, 24, 91))


def over():
    """The points of its tables: (x, z)."""
    return relief.square((0, 0), SIZE, STEP)


def tables(folder):
    """Writes the three tables of the bay in the game that is in folder."""
    x, z = over()
    h = heights(x, z)
    relief.grid(folder, h, "heights", 2)
    relief.grid(folder, np.clip(forest(x, z, h), 0, 1), "forest", 2)
    relief.grid(folder, np.clip(palms(x, z, h), 0, 1), "palms", 2)


def coast(z, inside=0.0, x0=20.0, x1=140.0):
    """The x of the bay's shore at `z`, `inside` metres inland of the water's edge."""
    xs = np.linspace(x0, x1, 2400)
    d = inland(xs, np.full_like(xs, z))
    over = np.nonzero(d < inside)[0]
    return float(xs[over[0]]) if len(over) else x1


LAYERS = [
    # The floor of the lagoon, then the deep.
    layer(0, 0xD9C79C, 0xC4B184, share=0.5, patch=9, vary=0.05, smooth=1),
    # Under the lagoon: pale sand, and meadows of weed.
    layer(1, 0xE6D8AE, 0x4E6B48, to=-1.3, ragged=0.5, share=0.36, patch=13, vary=0.05, smooth=1),
    layer(2, 0x9A9A80, to=-7, ragged=1.5, smooth=1),
    # The beach: dark where the waves wet it, damp above, then dry. Neighbours hardly differ, and
    # shine alike: a line would show between them.
    layer(3, 0x8E7B5C, 0x89775A, **{"from": -0.3}, to=0.22, ragged=0.07, patch=9, share=0.4, vary=0.012, smooth=1),
    layer(4, 0xB29D77, 0xAE9A75, **{"from": 0.22}, to=0.5, ragged=0.07, patch=9, share=0.4, vary=0.012, smooth=1),
    layer(5, 0xDAC7A0, 0xD6C39C, **{"from": 0.5}, ragged=0.09, patch=11, share=0.4, vary=0.012, smooth=1),
    # The dune grass, the grass, and the rock wherever it is steep.
    layer(6, 0xB9B56E, 0xA3AB62, **{"from": 2.5}, ragged=0.5, patch=6, share=0.5, vary=0.06, smooth=1),
    layer(7, 0x5C8A3E, 0x4C7C38, **{"from": 3.5}, ragged=0.8, patch=12, share=0.45, vary=0.09, smooth=0.6),
    layer(8, 0x3F6E31, 0x4A7A36, **{"from": 12}, ragged=4, patch=14, share=0.4, vary=0.1),
    layer(9, 0x7D7468, 0x6D665B, **{"from": -0.5}, slope_from=50, ragged=0.5, patch=6, share=0.5,
          vary=0.08, roughness=0.85),
]


def sow(tag, choices, solid=True, **fields):
    """relief.sow, over the whole bay unless told otherwise."""
    return relief.sow(tag, choices, solid, **{"width": SIZE, "depth": SIZE} | fields)


def sow_slopes(tag, choices, **fields):
    return relief.sow_slopes(tag, choices, **{"width": SIZE, "depth": SIZE} | fields)


def inside_the_reef(apart=10.0):
    """Discs, [((x, z), radius)], that cover the island and its shore and stay `apart` metres from the reef."""
    along = np.arange(-SIZE / 2, SIZE / 2 + 1, 6.0)
    x, z = np.meshgrid(along, along)
    shore = inland(x, z) > -4
    crest = np.abs(past_reef(x, z)) < 3
    cx, cz = x[crest], z[crest]
    room = np.array([[np.hypot(cx - a, cz - b).min() - apart for a in along] for b in along])
    room[past_reef(x, z) > -apart] = 0
    discs = []
    while shore.any():
        left = [(shore & (np.hypot(x - x[i], z - z[i]) < room[i])).sum() if room[i] > 0 else 0
                for i in np.ndindex(x.shape)]
        best = np.unravel_index(int(np.argmax(left)), x.shape)
        if max(left) == 0:
            break
        discs.append(((float(x[best]), float(z[best])), round(float(room[best]), 1)))
        shore &= np.hypot(x - x[best], z - z[best]) >= room[best]
    return discs


def nature():
    """What grows and what lies there, by rules."""
    return [
        *sow_slopes("forest", {"jungle_a": 4, "jungle_b": 2, "jungle_c": 3, "jungle_d": 1, "palmier_jeune_a": 0.6,
                        "palmier_jeune_b": 0.6}, grid="forest", spacing=4.0, jitter=0.9,
             scale_low=0.8, scale_high=1.5, offset=0.3, vary=0.5, lod=40, seed=11),
        *sow("palms", {"palmier_a": 1, "palmier_b": 1, "palmier_c": 1, "palmier_d": 1}, grid="palms", spacing=6.5,
             jitter=1, density=0.62, scale_low=0.75, scale_high=1.2, offset=-0.15, yaw=-80, turn=150, vary=0.5,
             lod=40, seed=5),
        # A few stand out of the forest.
        *sow_slopes("hill_palms", {"palmier_a": 1, "palmier_b": 1, "palmier_d": 1}, grid="forest", spacing=10, jitter=1,
             density=0.6, scale_low=1.0, scale_high=1.6, yaw=-80, turn=200, vary=0.5, lod=50, seed=6),
        *sow("young_palms", {"palmier_jeune_a": 1, "palmier_jeune_b": 1, "arbre_plage_a": 0.4, "arbre_plage_b": 0.5},
             grid="palms", spacing=9, jitter=1, density=0.45, scale_low=0.8, scale_high=1.3, vary=0.5, lod=30, seed=8),
        # Great ferns fill the edge of the forest and the gaps in it.
        *sow("great_ferns", {"fougere_a": 1, "fougere_b": 1}, **{"from": 3.2}, to=30, slope_to=48, spacing=2.6,
             jitter=1, density=0.6, clump=9, clump_share=0.7, scale_low=2.2, scale_high=4.2, lean=0.3, vary=0.9,
             reach=170, lod=30, seed=15),
        # The low green behind the sand, thick.
        *sow("undergrowth", {"undergrowth_a": 4, "undergrowth_b": 4, "fougere_a": 1.5, "fougere_b": 1.5, "bush_a": 0.7,
                             "bush_b": 0.7},
             **{"from": 2.5}, to=14, slope_to=40, spacing=1.15, jitter=1, density=0.95, clump=7, clump_share=0.8,
             scale_low=0.8, scale_high=2.0, lean=0.6, vary=0.9, reach=130, lod=25, seed=21),
        *sow("dune_grass", {"herbe_dune_a": 1, "herbe_dune_b": 1, "herbe_dune_c": 1}, **{"from": 1.9}, to=3.6,
             spacing=0.9, jitter=1, clump=5, clump_share=0.35, scale_low=0.8, scale_high=1.6, vary=0.6, reach=90,
             lod=20, seed=31),
        # Stones: at the edge of the water, on the slopes, and what the sea brings back.
        *sow("shore_rocks", {"rocher_a": 2, "rocher_b": 2, "rocher_c": 2, "rocher_d": 2, "rocher_grand_a": 0.2,
                             "rocher_grand_b": 0.2, "rocher_grand_c": 0.2},
             **{"from": -1.0}, to=0.25, spacing=2.6, jitter=1, clump=13, clump_share=0.3, scale_low=0.4,
             scale_high=1.0, offset=-0.12, red=118, green=106, blue=108, lean=0.8, vary=0.8, reach=260, lod=40, seed=41),
        # The reef: heads of rock that stand out of the surf, for one to see from afar where the lagoon ends.
        *sow("reef", {"rocher_a": 2, "rocher_b": 2, "rocher_c": 2, "rocher_d": 2, "rocher_grand_a": 1,
                      "rocher_grand_b": 1, "rocher_grand_c": 1},
             **{"from": -0.3}, to=0.8, spacing=2.3, jitter=1, clump=11, clump_share=0.36, scale_low=0.6,
             scale_high=1.3, offset=-0.2, red=205, green=186, blue=178, lean=0.5, vary=0.8, lod=60, seed=47),
        *[clearing(at, radius, scatter="reef") for at, radius in inside_the_reef()],
        # A gap behind OFFING: seen from the beach, what floats there stands alone on the horizon.
        clearing((OFFING[0] + 32, OFFING[1] + 5), 26, scatter="reef"),
        # The floor of the lagoon, seen through the water: heads of coral, and weed.
        *sow("coral", {"rocher_a": 2, "rocher_b": 2, "rocher_c": 2, "rocher_d": 2, "rocher_grand_b": 0.5,
                       "rocher_grand_c": 0.5}, solid=False, **{"from": -4.2}, to=-1.6, spacing=2.4, jitter=1,
             clump=17, clump_share=0.3, scale_low=0.6, scale_high=1.5, offset=-0.15, red=190, green=138, blue=120,
             lean=0.8, vary=0.8, reach=150, lod=40, seed=45),
        *sow("weed", {"fougere_a": 1, "fougere_b": 1, "herbe_dune_a": 1}, solid=False, **{"from": -4.2}, to=-1.8,
             spacing=1.9, jitter=1, clump=15, clump_share=0.3, scale_low=0.8, scale_high=1.7, red=130, green=150,
             blue=90, vary=0.6, reach=70, lod=20, seed=46),
        *sow_slopes("hill_rocks", {"rocher_grand_a": 1, "rocher_grand_b": 1, "rocher_grand_c": 1}, **{"from": 5}, slope_from=30,
             spacing=9, jitter=1, density=0.4, scale_low=0.9, scale_high=2.4, offset=-0.3, lean=0.7, red=150, green=140, blue=136, vary=0.6, lod=50,
             seed=43),
        *sow("shells", {"coquillage_a": 1, "coquillage_b": 2, "coquillage_c": 1, "coquillage_d": 1, "galets_a": 2,
                        "galets_b": 2, "galets_c": 2},
             **{"from": 0.1}, to=2.2, spacing=1.7, jitter=1, density=0.7, scale_low=0.9, scale_high=1.8, lean=1,
             vary=0.4, reach=45, seed=51),
        *sow("flotsam", {"bois_flotte_a": 1, "bois_flotte_b": 1, "bois_flotte_c": 1, "bois_flotte_d": 1},
             **{"from": 0.3}, to=1.5, spacing=9, jitter=1, density=0.4, scale_low=0.8, scale_high=1.6, lean=1, vary=0.5,
             reach=150, lod=30, seed=61),
    ]
