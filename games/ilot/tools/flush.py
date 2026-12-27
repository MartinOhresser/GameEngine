"""A model whose own grass goes on that of the hill, in games/ilot: its edge must go under the ground, all around.
make_game.py checks it each time it writes the island, so that a change of the relief does not leave it in the air."""

import json
import math
import sys
from pathlib import Path

import numpy as np

import land
from modelkit import Glb

GAME = Path(__file__).resolve().parent.parent
DEEP = 0.05                         # metres of ground over the edge, at the least


def rows(name):
    text = (GAME / "grids" / f"{name}.json").read_text(encoding="utf-8")
    return json.loads("\n".join(line for line in text.split("\n") if not line.lstrip().startswith("//")))["rows"]


class Ground:
    """The relief of the game, with what the Shapes of these entities (not turned) do to it."""

    def __init__(self, entities):
        self.rows = rows("heights")
        self.corner = land.CENTRE[0] - land.WIDE / 2, land.CENTRE[1] - land.DEEP / 2
        placed = [(one["components"]["terrain3d.Shape"], one["components"]["transform3d.Position"]) for one in entities
                  if "terrain3d.Shape" in one.get("components", {})]
        self.shapes = sorted(placed, key=lambda one: one[0].get("order", 0))

    def corner_height(self, i, j):
        """That of a corner of its squares, as modules/terrain3d makes it; its small bumps apart."""
        x, z = self.corner[0] + i * land.CELL, self.corner[1] + j * land.CELL
        height = self.rows[j][i]
        for shape, at in self.shapes:
            across = abs(x - at["x"]) / (shape["length_x"] / 2)
            along = abs(z - at["z"]) / (shape["length_z"] / 2)
            far = max(across, along) if shape.get("square") else math.hypot(across, along)
            flat = shape.get("flat", 0)
            if far >= 1:
                continue
            t = min(max((far - flat) / (1 - flat), 0), 1)
            moved = height + (shape["height"] - height) * (1 - t * t * (3 - 2 * t))
            height = {1: max(height, moved), 2: min(height, moved), 3: moved}.get(
                shape["mode"], height + shape["height"] * (1 - t * t * (3 - 2 * t)))
        return height

    def at(self, x, z):
        u, v = (x - self.corner[0]) / land.CELL, (z - self.corner[1]) / land.CELL
        i, j = int(u), int(v)
        u, v = u - i, v - j
        a, b, c, d = (self.corner_height(i + k, j + m) for m in (0, 1) for k in (0, 1))
        if abs(a - d) < abs(b - c) or (abs(a - d) == abs(b - c) and (i + j) % 2 == 0):   # cut as ge/core/height_field.hpp does
            return a + (c - a) * v + (d - c) * u if v > u else a + (b - a) * u + (d - b) * v
        return a + (b - a) * u + (c - a) * v if u + v < 1 else d + (c - d) * (1 - u) + (b - d) * (1 - v)


def edges(path, material):
    """The outer edge of what a model has of this material: its points, one after the other as they come."""
    glb = Glb.load(path)
    corners, sides = {}, {}
    for _, world, part in glb.primitives():
        if glb.json["materials"][part["material"]]["name"] != material:
            continue
        points = glb.accessor(part["attributes"]["POSITION"]).astype(float) @ world[:3, :3].T + world[:3, 3]
        names = [corners.setdefault(tuple(np.round(p, 3)), len(corners)) for p in points]
        faces = glb.accessor(part["indices"]) if "indices" in part else np.arange(len(points))
        for a, b, c in np.asarray(faces).reshape(-1, 3):
            for one, other in ((a, b), (b, c), (c, a)):
                side = tuple(sorted((names[one], names[other])))
                sides[side] = sides.get(side, 0) + 1
    points = np.array(list(corners))
    free = [points[list(side)] for side, count in sides.items() if count == 1]
    middle = (points.min(axis=0) + points.max(axis=0)) / 2
    away = [np.hypot(*(side.mean(axis=0) - middle)[[0, 2]]) for side in free]
    half = (min(away) + max(away)) / 2          # the inner edge is that of the hole in it
    return [side for side, far in zip(free, away) if far > half]


def above(entities, name, material):
    """Where the edge of this material of the entity `name` is not under the ground: (x, z, how much over it)."""
    one = next(one["components"] for one in entities if one.get("name") == name)
    at, model = one["transform3d.Position"], one["model3d.Model"]
    turn = math.radians(one.get("transform3d.Rotation", {}).get("yaw", 0))
    ground, found, seen = Ground(entities), [], 0
    for path in sorted((GAME / "models").glob(f"{model['model']}.glb")) + sorted((GAME / "models").glob(f"{model['model']}.lod*.glb")):
        for a, b in edges(path, material):
            for share in (0, 0.25, 0.5, 0.75):
                x, y, z = (a + (b - a) * share) * model.get("scale", 1)
                x, z = at["x"] + x * math.cos(turn) + z * math.sin(turn), at["z"] - x * math.sin(turn) + z * math.cos(turn)
                over = at["y"] + y - ground.at(x, z)
                seen += 1
                if over > -DEEP:
                    found.append((round(x, 2), round(z, 2), round(over, 2)))
    if not seen:
        sys.exit(f"{name} has no edge of {material}")
    return found


def check(entities):
    """Stops the writing of a game whose spring has its grass in the air."""
    found = above(entities, "spring", "herbe_colline")
    if found:
        sys.exit(f"the grass of the spring is not under the ground at its edge (x, z, metres over it): {found[:12]}")
