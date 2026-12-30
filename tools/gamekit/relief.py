"""The shape of a land and what covers it, for a script that writes a game: smooth noise and hills to add up into heights, the
tables a relief is read from (grids/), its colours, and what stands or grows on it, one thing at a time or sown by rules.

    x, z = square((0, 0), 240, STEP)
    grid(folder, 6 * mound(x, z, 0, 0, 40) + fbm(x, z, 30, 1), "heights", 2)
    scene = [ground(240, 240, 2.0), layer(0, 0x5C8A3E), *sow("forest", {"pine_a": 3, "pine_b": 1}, width=240, depth=240, spacing=5)]

A place made of these alone is bay.py. World units are metres, x to the right, z towards the south. Needs numpy.
The modules are terrain3d and scatter3d: docs/RENDERING_3D.md."""

import json
from pathlib import Path

import numpy as np


# ---------------------------------------------------------------------------------- numbers
def noise(x, z, seed):
    def number(i, j):
        h = (i.astype(np.uint32) * np.uint32(374761393)) ^ (j.astype(np.uint32) * np.uint32(668265263))
        h ^= np.uint32(seed * 1274126177 & 0xFFFFFFFF)
        h = (h ^ (h >> 13)) * np.uint32(1274126177)
        return (h ^ (h >> 16)).astype(np.float64) / 0xFFFFFFFF

    i, j = np.floor(x).astype(np.int64), np.floor(z).astype(np.int64)
    u, v = x - i, z - j
    u, v = u * u * u * (u * (u * 6 - 15) + 10), v * v * v * (v * (v * 6 - 15) + 10)
    top = number(i, j) * (1 - u) + number(i + 1, j) * u
    low = number(i, j + 1) * (1 - u) + number(i + 1, j + 1) * u
    return top * (1 - v) + low * v


def fbm(x, z, scale, seed, octaves=4):
    """From -1 to 1, bumps about `scale` wide."""
    total, whole, strength, f = 0.0, 0.0, 1.0, 1.0 / scale
    for k in range(octaves):
        total = total + strength * noise(x * f + 1000, z * f + 1000, seed + k)
        whole += strength
        strength *= 0.5
        f *= 2.03
    return 2 * total / whole - 1


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mound(x, z, cx, cz, sx, sz=None):
    sz = sz or sx
    return np.exp(-(((x - cx) / sx) ** 2 + ((z - cz) / sz) ** 2) / 2)


def smooth_max(a, b, k):
    h = np.clip(0.5 + 0.5 * (a - b) / k, 0, 1)
    return b * (1 - h) + a * h + k * h * (1 - h)


def disc(x, z, cx, cz, r, stretch=1.0):
    return r - np.hypot((x - cx) / stretch, z - cz)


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


def square(centre, size, step, deep=None):
    along = lambda size: np.arange(-size / 2, size / 2 + step / 2, step)
    return np.meshgrid(centre[0] + along(size), centre[1] + along(deep or size))


def grid(folder, values, name, digits):
    """Writes a table of numbers, grids/<name>.json of the game in folder."""
    rows = [[round(float(v), digits) for v in row] for row in values]
    text = ",\n    ".join("[" + ", ".join(f"{v:g}" for v in row) + "]" for row in rows)
    path = Path(folder) / "grids" / f"{name}.json"
    path.write_text(f'{{\n  "schema_version": 1,\n  "name": "{name}",\n  "rows": [\n    {text}\n  ]\n}}\n',
                    encoding="utf-8", newline="\n")
    print(f"{path.relative_to(folder)}: {values.shape[1]} x {values.shape[0]}, "
          f"{values.min():.1f} to {values.max():.1f}")


def rows(folder, name):
    """The numbers of a table that is written (grid)."""
    text = (Path(folder) / "grids" / f"{name}.json").read_text(encoding="utf-8")
    return json.loads("\n".join(line for line in text.splitlines() if not line.startswith("//")))["rows"]


def read(rows, x, z, step, middle=(0, 0)):
    """What a table says at a point of the land it lies on, around middle, step metres between two of its numbers."""
    across, down = (x - middle[0]) / step + (len(rows[0]) - 1) / 2, (z - middle[1]) / step + (len(rows) - 1) / 2
    i, j = int(across), int(down)
    u, v = across - i, down - j
    return (rows[j][i] * (1 - u) + rows[j][i + 1] * u) * (1 - v) + (rows[j + 1][i] * (1 - u) + rows[j + 1][i + 1] * u) * v


# ---------------------------------------------------------------------------------- the ground
def ground(width, depth, cell, at=None, name="island"):
    """The relief itself, from the table heights: cell metres a side of its squares."""
    return {"name": name, "components": {
        "transform3d.Position": {"x": at[0], "z": at[1]} if at else {},
        "terrain3d.Terrain": {"width": width, "depth": depth, "cell": cell, "grid": "heights",
                              "detail": 0.18, "detail_scale": 5, "noise_from": 1.9, "noise_full": 5},
        "collision3d.Solid": {"friction": 6}}}


def layer(order, first, second=None, **more):
    """A terrain3d.Layer: colours as 0xRRGGBB."""
    fields = {"order": order}
    for name, colour in (("", first), ("2", second)):
        if colour is not None:
            fields |= {f"red{name}": colour >> 16, f"green{name}": colour >> 8 & 255, f"blue{name}": colour & 255}
    return {"components": {"terrain3d.Layer": fields | more}}


# ---------------------------------------------------------------------------------- what is on it
def stand(name, model, at, yaw=0.0, scale=1.0, offset=0.0, lean=0.0, tint=None, **more):
    """A model standing on the ground at `at` (x, z)."""
    return {"name": name, "components": {
        "transform3d.Position": {"x": round(at[0], 2), "z": round(at[1], 2)},
        "transform3d.Rotation": {"yaw": yaw},
        "terrain3d.OnGround": {"offset": offset, "lean": lean},
        "model3d.Model": {"model": model, "scale": scale} | (
            {"red": tint >> 16, "green": tint >> 8 & 255, "blue": tint & 255} if tint else {}), **more}}


# How wide and how tall what stops the player is, by the start of a model's name: trunks, the heart
# of a crown that comes down to the ground, rocks.
STANDING = {
    "palmier_jeune": (0.2, 2.0), "palmier": (0.32, 6.0), "arbre_plage": (0.3, 2.5), "jungle": (1.3, 4.0),
    "rocher_grand_a": (1.0, 1.8), "rocher_grand": (1.0, 1.3), "rocher_a": (0.4, 0.4), "rocher": (0.45, 0.68),
}


def standing(model):
    found = next((size for start, size in STANDING.items() if model.startswith(start)), None)
    return {"radius": found[0], "height": found[1]} if found else {}


def sow(tag, choices, solid=True, **fields):
    """A Scatter over width by depth metres, and its choices: {model: weight}. Those that stand in the way (STANDING) stop the
    bodies, if they are solid. at: its middle; the other fields are those of scatter3d.Scatter."""
    size = standing if solid else lambda model: {}
    x, z = fields.pop("at", (0, 0))
    scatter = {"width": fields["width"], "depth": fields["depth"]} | fields
    return [
        {"name": tag, "components": {
            "transform3d.Position": {"x": round(x, 2), "z": round(z, 2)},
            "tag.Tag": {"tag": tag}, "scatter3d.Scatter": scatter,
            **({"collision3d.Solid": {}} if any(size(model) for model in choices) else {})}},
        *({"components": {"scatter3d.Choice": {"scatter": tag, "model": model, "weight": weight} | size(model)}}
          for model, weight in choices.items())]


CLIFF = 40  # degrees: from there on one slides down more than one walks


def sow_slopes(tag, choices, **fields):
    """What sow() makes, in two: where one walks, and `<tag>_steep` on the cliffs, that looks the same but stops nobody.
    Whoever slides down would be caught there between two trunks and the slope, for good."""
    return [*sow(tag, choices, **fields, slope_to=CLIFF),
            *sow(f"{tag}_steep", choices, solid=False, **fields | {"slope_from": CLIFF})]


def clearing(at, radius, **more):
    return {"components": {"transform3d.Position": {"x": round(at[0], 2), "z": round(at[1], 2)},
                           "scatter3d.Clearing": {"radius": radius} | more}}


def footprints(name, path, stride=0.62):
    """The footprints of someone who walked along `path` (points x, z)."""
    made, side, left = [], 1, 0.0
    for (ax, az), (bx, bz) in zip(path, path[1:]):
        length = float(np.hypot(bx - ax, bz - az))
        ux, uz = (bx - ax) / length, (bz - az) / length
        while left < length:
            at = (ax + ux * left - uz * 0.11 * side, az + uz * left + ux * 0.11 * side)
            made.append(stand(f"{name}_{len(made)}", "footprint", at, lean=1, offset=0.004,
                              yaw=round(float(np.degrees(np.arctan2(-ux, -uz))) - 8 * side, 1)))
            side, left = -side, left + stride
        left -= length
    return made
