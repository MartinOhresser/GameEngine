"""The trees of the forest: a trunk one can see and strike, and a crown of a few rounded masses, light on top and dark
below. Three species (round, spreading, tall) in several shapes, a bush of the same leaves, and the stump they leave.

They are drawn by the thousand, all of them each frame and once more for each map of shadows: every triangle counts.
A crown is a list of masses drawn once at random, the same at every distance; what changes is how they are cut:

    near     each mass a ball of 80 triangles, less those hidden inside another
    middle   each mass a ball of 32
    far      one skin of 36 over them all: the same outline

Whatever the cut, a mass keeps its volume, for its outline not to shrink as one walks away.

The foot of every trunk is as wide (FOOT), and goes DEEP into the ground: a tree stands on a slope without showing its
end, and one stump fits them all, at the scale of its tree."""

from __future__ import annotations

import math

import numpy as np

from age0 import cut_face
from common import M, TAU, Mesh, Model, T, kit, lin, merge, noise, pieces

TAGS = ("foret", "plante")
FOOT = 0.3                          # metres, the radius of a trunk where it leaves the ground
DEEP = 0.8                          # metres under it
CUT_AT = 0.5                        # metres, the height of the stump

# One matter for the whole tree, its wood and its leaves told apart by the colour of their faces: a model of two matters is
# drawn in two goes, and as many again for each map of shadows.
FORET = M("foret", 0xFFFFFF, 0.87, tint=True, through=0.25)
GREY, RUSSET = lin(0x8C7560), lin(0x86664E)
# The leaves in full light: what is below is darker (lit). Four greens, for the crowns to part from one another.
LEAVES = {"vives": lin(0x80B446), "tendres": lin(0x9CBE4C), "sombres": lin(0x6CAA54), "bleues": lin(0x5CA468)}


def coloured(mesh: Mesh, colour) -> Mesh:
    out = mesh.copy()
    out.colors = mesh.face_colors() * colour
    return out


# ---------------------------------------------------------------------- balls
def ringball(sides: int, rings: tuple[float, ...]) -> Mesh:
    """A ball of rings, one at each of these heights in degrees, between a flat top and a flat bottom. It has no point at the
    top, which a flattened crown would show from afar as an umbrella."""
    points, faces = [], []
    for k, up in enumerate(rings):
        flat, y = math.cos(math.radians(up)), math.sin(math.radians(up))
        points += [(flat * math.cos(a), y, flat * math.sin(a)) for a in ((i + 0.5 * (k % 2)) * TAU / sides for i in range(sides))]
    for k in range(len(rings) - 1):
        for i in range(sides):
            j = (i + 1) % sides
            top, low = (k * sides + i, k * sides + j), ((k + 1) * sides + i, (k + 1) * sides + j)
            # (every other ring is turned half a side)
            faces += [(top[0], top[1], low[1]), (top[0], low[1], low[0])] if k % 2 else [(top[0], top[1], low[0]), (top[1], low[1], low[0])]
    last = (len(rings) - 1) * sides
    faces += [(0, i + 1, i) for i in range(1, sides - 1)] + [(last, last + i, last + i + 1) for i in range(1, sides - 1)]
    ball = Mesh(np.array(points), faces)
    return ball if ball.volume() > 0 else ball.flipped()


def full(ball: Mesh) -> Mesh:
    """The same ball, with the volume of a round one of radius 1."""
    return ball.displaced(lambda p: p * (4 / 3 * math.pi / abs(ball.volume())) ** (1 / 3))


NEAR, MIDDLE = full(pieces.icosphere(1.0, 1)), full(ringball(6, (52, 4, -46)))
FAR = ringball(5, (56, 18, -18, -54))


# ---------------------------------------------------------------------- crowns
class Mass:
    """A rounded mass of leaves: its middle, how wide and how tall it is, its own bumps and tone. Its underside is flatter."""

    def __init__(self, g, at, wide: float, tall: float):
        self.at, self.size = np.asarray(at, dtype=float), np.array((wide, tall, wide))
        self.size[[0, 2]] *= g.uniform(0.92, 1.08, 2)
        self.turn, self.bumps, self.tone = g.uniform(0, TAU), int(g.integers(0, 1000)), g.uniform(0.86, 1.0)

    def skin(self, way: np.ndarray) -> np.ndarray:
        """Where its surface is, in these directions from its middle (n, 3)."""
        lump = 1 + 0.34 * (noise.fbm3(way * 1.5 + self.bumps, seed=self.bumps, octaves=2)[:, None] - 0.5)
        lump += 0.5 * (noise.fbm3(way * 4.1 + self.bumps, seed=self.bumps + 1, octaves=1)[:, None] - 0.5)      # facets, not a balloon
        flat = np.where(way[:, 1:2] < 0, (1.0, 0.62, 1.0), (1.0, 1.0, 1.0))
        return self.at + way * lump * self.size * flat

    def mesh(self, ball: Mesh) -> Mesh:
        return ball.transformed(T.rotate_y(self.turn)).displaced(self.skin).painted((self.tone,) * 3)

    def holds(self, points: np.ndarray, share: float = 0.86) -> np.ndarray:
        """Whether these points are well inside it."""
        away = (points - self.at) / self.size
        away[:, 1] = np.where(away[:, 1] < 0, away[:, 1] / 0.62, away[:, 1])
        return np.linalg.norm(away, axis=1) < share


def without(mesh: Mesh, others: list[Mass]) -> Mesh:
    """The faces of a mass that are not wholly inside another."""
    if not others:
        return mesh
    inside = np.array([mass.holds(mesh.vertices) for mass in others])
    kept = [k for k, face in enumerate(mesh.faces) if not inside[:, list(face)].all(axis=1).any()]
    return Mesh(mesh.vertices, [mesh.faces[k] for k in kept], mesh.face_colors()[kept], closed=len(kept) == len(mesh.faces))


def envelope(masses: list[Mass], ball: Mesh) -> Mesh:
    """One skin over them all, cut like this ball."""
    fine = pieces.icosphere(1.0, 3).vertices
    cloud = np.concatenate([mass.skin(fine) for mass in masses])
    low, high = cloud.min(axis=0), cloud.max(axis=0)
    middle, half = (low + high) / 2, (high - low) / 2       # (measured as if the crown were as tall as it is wide)
    cloud = (cloud - middle) / half
    far = np.linalg.norm(cloud, axis=1)
    ways = cloud / np.maximum(far, 1e-9)[:, None]

    def reach(p):
        near = p @ ways.T > math.cos(0.36)
        return 1.05 * np.array([np.quantile(far[row], 0.86) if row.any() else 0.5 for row in near])[:, None]

    ball = ball.displaced(lambda p: p / np.linalg.norm(p, axis=1, keepdims=True))
    out = ball.displaced(lambda p: middle + p * reach(p) * half)
    return out.painted((float(np.mean([mass.tone for mass in masses])),) * 3)


def lit(crown: Mesh, g, dark: float = 0.5) -> Mesh:
    """Light on top and dark below: by how high in the crown a face is and which way it looks. Shadows a little blue."""
    low, high = crown.bounds()
    tones = crown.face_colors()
    centres, normals = crown.face_centres(), crown.face_normals()
    up = np.clip((centres[:, 1] - low[1]) / max(high[1] - low[1], 1e-6), 0, 1)
    light = np.clip(0.55 * up + 0.45 * (0.5 + 0.5 * normals[:, 1]), 0, 1) ** 0.9
    light = dark + (1 - dark) * light
    out = crown.copy()
    out.colors = tones * np.stack((light ** 1.12, light, light ** 0.92), axis=1)
    return out.shaded(g, 0.17)


def crown(v, masses: list[Mass]) -> Mesh:
    if v.lod == 2:
        return lit(envelope(masses, FAR), v.gen, 0.44)
    ball = v.detail(NEAR, MIDDLE)
    return lit(merge(*(without(lit(mass.mesh(ball), v.gen, 0.8), [m for m in masses if m is not mass]) for mass in masses)), v.gen)


# ---------------------------------------------------------------------- wood
def trunk(v, path, top: float) -> Mesh:
    """From DEEP under the ground to the end of the path, narrowing to `top`, wide at its foot."""
    path = np.asarray(path, dtype=float)
    if v.lod == 2:                                          # its foot and its end
        path = np.stack((path[0] * (0, 1, 0), path[-1]))
        return pieces.sweep(path, (FOOT, top), sides=3, caps=False).painted((0.8, 0.8, 0.8))
    t = np.linspace(0, 1, len(path))
    r = FOOT * 0.72 * (1 - t) + top * t
    r[0], r[1] = FOOT * 1.35, FOOT
    if v.lod:
        path, r = path[[1, len(path) // 2 + 1, -1]] - ((0, DEEP, 0), (0, 0, 0), (0, 0, 0)), r[[1, len(path) // 2 + 1, -1]]
    end = path[-1][1]
    wood = pieces.sweep(path, r, sides=v.detail(7, 4), caps=False)
    return wood.painted(lambda c, n: (1 - 0.45 * max(0.0, c[1] / end) ** 2,) * 3).shaded(v.gen, 0.14)


def limbs(v, start, ends, thick: float) -> list[Mesh]:
    """The boughs that hold the masses; far away they do not show."""
    if v.lod:
        return []
    start = np.asarray(start, dtype=float)
    made = [pieces.sweep([start, start * 0.45 + np.asarray(end) * 0.55 - (0, 0.12, 0), end], (thick, thick * 0.8, thick * 0.5), sides=4,
                         caps=False) for end in ends]
    return [bough.painted((0.62,) * 3) for bough in made]


def bend(g, tall: float, lean: float, points: int = 5) -> np.ndarray:
    """A trunk that is not quite straight: its points from under the ground up."""
    way = g.uniform(0, TAU)
    t = np.linspace(0, 1, points - 1)
    aside = lean * t ** 1.6 + g.uniform(-0.06, 0.06, points - 1) * tall * 0.25 * np.sin(math.pi * t)
    up = np.stack((aside * math.cos(way), tall * (0.12 * (t > 0) + 0.88 * t), aside * math.sin(way)), axis=1)
    up[:, [0, 2]] -= up[0, [0, 2]]
    up[1:, 1] = np.maximum(up[1:, 1], 0.3)
    return np.concatenate(([(0, -DEEP, 0)], up))


def around(g, count: int, radius: float, first: float = 0.0) -> list[tuple[float, float]]:
    """Places on a ring, about evenly."""
    return [(radius * g.uniform(0.85, 1.12) * math.cos(a), radius * g.uniform(0.85, 1.12) * math.sin(a))
            for a in (first + k * TAU / count + g.uniform(-0.28, 0.28) for k in range(count))]


# ---------------------------------------------------------------------- the species
@kit.model("arbre_rond", variants=3, lods=3, ground=DEEP + 0.05, tags=TAGS)
def arbre_rond(v):
    """A broad leaved tree of the forest, about 6 m: a stout trunk, a round crown of four or five masses."""
    g = v.gen
    path = bend(g, g.uniform(2.9, 3.4), g.uniform(0.1, 0.5))
    top = path[-1]
    masses = [Mass(g, top + (0, 1.45, 0), g.uniform(1.65, 1.85), g.uniform(1.6, 1.85))]
    for x, z in around(g, 3 + v.index % 2, 1.35, g.uniform(0, TAU)):
        size = g.uniform(1.05, 1.4)
        masses.append(Mass(g, top + (x, g.uniform(0.35, 1.05), z), size, size * 0.95))
    wood = merge(trunk(v, path, 0.15), *limbs(v, path[-2], [m.at - (0, 0.4, 0) for m in masses[1:]], 0.11))
    leaves = LEAVES[("vives", "sombres", "tendres")[v.index]]
    return Model("arbre_rond").add(merge(coloured(wood, GREY), coloured(crown(v, masses), leaves)), FORET)


@kit.model("arbre_parasol", variants=2, lods=3, ground=DEEP + 0.05, tags=TAGS)
def arbre_parasol(v):
    """A spreading tree, about 6 m and wider than tall: wide flat masses in two storeys, on boughs one sees."""
    g = v.gen
    path = bend(g, g.uniform(3.0, 3.5), g.uniform(0.4, 0.9))
    top = path[-1]
    masses = [Mass(g, top + (g.uniform(-0.3, 0.3), 1.75, g.uniform(-0.3, 0.3)), g.uniform(1.75, 2.0), 0.85)]
    for x, z in around(g, 4, 1.75, g.uniform(0, TAU)):
        masses.append(Mass(g, top + (x, g.uniform(0.55, 1.1), z), g.uniform(1.2, 1.5), g.uniform(0.6, 0.75)))
    wood = merge(trunk(v, path, 0.17), *limbs(v, path[-1] - (0, 0.35, 0), [m.at - (0, 0.15, 0) for m in masses[1:]], 0.13))
    leaves = LEAVES[("vives", "bleues")[v.index]]
    return Model("arbre_parasol").add(merge(coloured(wood, RUSSET), coloured(crown(v, masses), leaves)), FORET)


@kit.model("arbre_haut", variants=1, lods=3, ground=DEEP + 0.05, tags=TAGS)
def arbre_haut(v):
    """A tall tree that stands out of the others, about 9 m: a long bare trunk, a small crown of three masses piled up."""
    g = v.gen
    path = bend(g, g.uniform(5.2, 5.9), g.uniform(0.2, 0.6))
    top = path[-1]
    masses = [Mass(g, top + (0, 0.75, 0), g.uniform(1.6, 1.8), 1.15)]
    for y, size in ((1.9, 1.25), (0.35, 1.05)):
        x, z = around(g, 1, 0.75 if y > 1 else 1.25, g.uniform(0, TAU))[0]
        masses.append(Mass(g, top + (x, y, z), size * g.uniform(0.92, 1.08), size * 0.88))
    wood = merge(trunk(v, path, 0.14), *limbs(v, path[-1] - (0, 0.3, 0), [masses[2].at - (0, 0.3, 0)], 0.09))
    return Model("arbre_haut").add(merge(coloured(wood, GREY), coloured(crown(v, masses), LEAVES["bleues"])), FORET)


@kit.model("arbuste", variants=2, lods=3, ground=0.35, tags=TAGS)
def arbuste(v):
    """A bush of the forest, as wide as a man is tall: a heap of small masses, for it not to be taken for a rock from near."""
    g = v.gen
    masses = [Mass(g, (0, 0.62, 0), g.uniform(0.36, 0.42), g.uniform(0.38, 0.46))]
    for count, radius, y, size in ((3, 0.36, 0.44, 0.36), (5, 0.62, 0.2, 0.31)):
        for x, z in around(g, count, radius, g.uniform(0, TAU)):
            size_here = size * g.uniform(0.82, 1.2)
            masses.append(Mass(g, (x, y * g.uniform(0.7, 1.25), z), size_here, size_here * g.uniform(0.9, 1.15)))
    if v.lod:                                               # one skin over the heap
        made = lit(envelope(masses, v.detail(None, NEAR, FAR)), g, 0.54)
    else:                                                   # (each mass lit by itself, then the whole)
        made = merge(*(without(lit(m.mesh(MIDDLE), g, 0.72), [o for o in masses if o is not m]) for m in masses))
        made = lit(made, g, 0.64)
    return Model("arbuste").add(coloured(made, LEAVES[("vives", "sombres")[v.index]]), FORET)


@kit.model("arbre_souche", lods=2, ground=DEEP + 0.05, tags=TAGS)
def arbre_souche(v):
    """What is left of a felled tree of the forest: its foot as wide as it was, the pale cut, a splinter."""
    g = v.gen
    sides = v.detail(7, 5)
    foot = pieces.sweep([(0, -DEEP, 0), (0, 0, 0), (0, CUT_AT, 0)], (FOOT * 1.35, FOOT, FOOT * 0.8), sides=sides, caps=False)
    m = Model("arbre_souche").add(coloured(foot.shaded(g, 0.14), GREY), FORET)
    for mesh, mat in cut_face(FOOT * 0.8, sides)[:None if v.lod == 0 else 1]:
        m.add(mesh, mat, T.translate(0, CUT_AT - 0.006, 0))
    return m
