"""Paints every picture of the game with the standard library only: worlds lit by a far sun, black
holes, rocks, skies, the comet, the ring, the stars. `make_assets.py --art` runs it (a few minutes);
the pictures are committed, so this is needed only to change one."""

import json
import math
import os
import random
import struct
import sys
import zlib
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(HERE, "..", "art")

LIGHT = (-0.58, -0.56, 0.59)  # where the sun is: up and to the left, a little in front


# --- numbers ---------------------------------------------------------------------------------

def clamp(v, low=0.0, high=1.0):
    return low if v < low else high if v > high else v


def ease(a, b, v):
    t = clamp((v - a) / (b - a))
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def ramp(stops, t):
    """A colour along a list of (place, colour)."""
    if t <= stops[0][0]:
        return stops[0][1]
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        if t <= b:
            return mix(ca, cb, (t - a) / (b - a))
    return stops[-1][1]


def rgb(text):
    return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))


class Noise:
    """Smooth noise in space, from 0 to 1, always the same for a seed."""

    def __init__(self, seed):
        rng = random.Random(seed)
        order = list(range(256))
        rng.shuffle(order)
        self.p = order * 3
        self.v = [rng.random() for _ in range(256)]

    def at(self, x, y, z=0.0):
        xi, yi, zi = math.floor(x), math.floor(y), math.floor(z)
        fx, fy, fz = x - xi, y - yi, z - zi
        u, v, w = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), fz * fz * (3 - 2 * fz)
        p, val = self.p, self.v
        xi &= 255
        yi &= 255
        zi &= 255
        a, b = p[xi] + yi, p[xi + 1] + yi
        aa, ab, ba, bb = p[a] + zi, p[a + 1] + zi, p[b] + zi, p[b + 1] + zi
        x00 = val[p[aa]] + (val[p[ba]] - val[p[aa]]) * u
        x10 = val[p[ab]] + (val[p[bb]] - val[p[ab]]) * u
        x01 = val[p[aa + 1]] + (val[p[ba + 1]] - val[p[aa + 1]]) * u
        x11 = val[p[ab + 1]] + (val[p[bb + 1]] - val[p[ab + 1]]) * u
        y0 = x00 + (x10 - x00) * v
        y1 = x01 + (x11 - x01) * v
        return y0 + (y1 - y0) * w

    def cloud(self, x, y, z=0.0, octaves=5, fall=0.5):
        total = size = 0.0
        gain = 1.0
        for _ in range(octaves):
            total += self.at(x, y, z) * gain
            size += gain
            gain *= fall
            x, y, z = x * 2.03 + 17.1, y * 2.03 + 5.3, z * 2.03 + 9.7
        return total / size


# --- pictures --------------------------------------------------------------------------------

def write_png(path, width, height, data):
    def chunk(kind, body):
        body = kind + body
        return struct.pack(">I", len(body) - 4) + body + struct.pack(">I", zlib.crc32(body))
    stride = width * 4
    raw = b"".join(b"\x00" + bytes(data[y * stride:(y + 1) * stride]) for y in range(height))
    with open(path, "wb") as out:
        out.write(b"\x89PNG\r\n\x1a\n"
                  + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
                  + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def paint(width, height, colour_at):
    """A picture: colour_at(x, y) gives (red, green, blue, solid from 0 to 1) at each point."""
    data = bytearray(width * height * 4)
    at = 0
    for y in range(height):
        for x in range(width):
            r, g, b, a = colour_at(x + 0.5, y + 0.5)
            if a > 0:
                data[at] = int(clamp(r, 0, 255))
                data[at + 1] = int(clamp(g, 0, 255))
                data[at + 2] = int(clamp(b, 0, 255))
                data[at + 3] = int(clamp(a) * 255 + 0.5)
            at += 4
    return data


def save(name, width, height, cells, columns=None):
    """Writes an atlas: its cells, all of one size, side by side."""
    columns = columns or len(cells)
    rows = (len(cells) + columns - 1) // columns
    sheet = bytearray(width * columns * height * rows * 4)
    for i, cell in enumerate(cells):
        left, top = (i % columns) * width, (i // columns) * height
        for y in range(height):
            to = ((top + y) * width * columns + left) * 4
            sheet[to:to + width * 4] = cell[y * width * 4:(y + 1) * width * 4]
    write_png(os.path.join(ART, name + ".png"), width * columns, height * rows, sheet)
    with open(os.path.join(ART, name + ".json"), "w", encoding="utf-8", newline="\n") as out:
        json.dump({"schema_version": 1, "name": name, "image": name + ".png",
                   "cell_width": width, "cell_height": height, "filter": "linear"}, out, indent=2)
        out.write("\n")


# --- worlds ----------------------------------------------------------------------------------

# How each world looks: (kind, seed, colours from low to high, its air). A world's picture is 1.5
# times as wide as the world itself: what is left shows its air.
WORLDS = [
    # 1. Dawn: warm and simple.
    ("rock", 11, ("4a3550", "8a5a62", "d08a6a", "f2c796"), "ffb98a"),
    ("sea", 12, ("1c4a78", "2f7fa6", "d9c48c", "6f9a62"), "8fd0ff"),
    ("gas", 13, ("8c4a3c", "d98e5c", "f3cf9d", "b7664a"), "ffc890"),
    # 2. The moons: cold blues and violets.
    ("gas", 21, ("2f3f7a", "5f7fc8", "b9d4f4", "4558a0"), "9fc4ff"),
    ("ice", 22, ("35508a", "7fb2dc", "e6f6ff", "a7d3f0"), "c8ecff"),
    ("rock", 23, ("2c2a52", "5a4f8c", "9a86c4", "d4c3ee"), "b9a2ff"),
    # 3. The black holes: embers in the dark.
    ("lava", 31, ("1c1218", "3a2028", "ff6a2c", "ffd27a"), "ff7a48"),
    ("rock", 32, ("241a2c", "4c3040", "8a4a4c", "d08a62"), "ff9a70"),
    ("gas", 33, ("2a1638", "6a2c5c", "c8506a", "f29a6a"), "ff86a0"),
    # 4. The belt: ochres, sand and rust.
    ("rock", 41, ("3c2c24", "7a5238", "b88450", "ecc888"), "ffd08a"),
    ("gas", 42, ("7a5a34", "c89c58", "f0dca0", "a07840"), "ffe2a4"),
    ("sea", 43, ("244a48", "3c8478", "b89a5c", "8a6a3c"), "a4f0d4"),
    # 5. The solar winds: greens, teals and gold.
    ("sea", 51, ("0f4a52", "1f9a8c", "b4e08c", "4c9a5c"), "8affd8"),
    ("gas", 52, ("14524c", "38a88c", "c4f0b4", "1f7868"), "90ffd0"),
    ("ice", 53, ("3c4a7a", "8ab4c8", "fff4d4", "c4e0c8"), "fff0b4"),
]
HOMES = [  # the small world each system's comet starts from, and its moon
    ("rock", 61, ("5c4658", "94707a", "c8a090", "f0d8b8"), "ffd8b0"),
    ("rock", 62, ("3c4668", "6c7ca4", "a4b8d8", "e4f0ff"), "c0d8ff"),
    ("rock", 63, ("3a2c38", "684c58", "a07870", "dcb498"), "ffb090"),
    ("rock", 64, ("54463a", "8c745a", "c4a880", "f4e0b4"), "ffe0a8"),
    ("rock", 65, ("34504c", "648c80", "a0c8b0", "e4f8d8"), "b8ffe0"),
]
WORLD_CELL = 360
AIR = 1.5  # the picture is this many times as wide as the world


def craters(seed, count, small, large):
    rng = random.Random(seed)
    found = []
    for _ in range(count):
        a, z = rng.uniform(0, 2 * math.pi), rng.uniform(-0.2, 1)
        r = math.sqrt(max(1 - z * z, 0))
        size = small + (large - small) * rng.random() ** 2
        found.append((r * math.cos(a), r * math.sin(a), z, size))
    return found


def surface(kind, noise, colours, holes, x, y, z):
    """The colour of a world at a point of its sphere, how high it is there, and its own light."""
    c = [rgb(one) for one in colours]
    if kind == "gas":
        wave = noise.cloud(x * 1.6, y * 1.6 + 3, z * 1.6, 4) - 0.5
        band = y * 4.6 + wave * 1.5
        fine = noise.cloud(x * 2.5 + wave, band * 2.6, z * 2.5, 4)
        t = 0.5 + 0.5 * math.sin(band * 2.1 + 1.3 * math.sin(band * 0.9))
        t = clamp(t * 0.75 + (fine - 0.5) * 0.9 + 0.12)
        colour = ramp([(0.0, c[0]), (0.35, c[3]), (0.65, c[1]), (1.0, c[2])], t)
        storm = math.hypot((x - 0.28) * 1.0, (y - 0.36) * 2.1)  # an eye in the bands
        if storm < 0.2:
            colour = mix(mix(c[0], c[2], 0.35 + 0.4 * math.sin(storm * 60) ** 2), colour,
                         ease(0.11, 0.2, storm))
        return colour, 0.0, 0.0
    height = noise.cloud(x * 1.9 + 5, y * 1.9, z * 1.9, 6, 0.55)
    if kind == "sea":
        land = ease(0.515, 0.545, height)
        water = mix(c[0], c[1], ease(0.34, 0.52, height))
        ground = ramp([(0.53, c[2]), (0.6, c[3]), (0.75, mix(c[3], (245, 240, 225), 0.5))], height)
        colour = mix(water, ground, land)
        white = ease(0.56, 0.72, noise.cloud(x * 2.4 + 40, y * 4.2, z * 2.4, 5, 0.55))
        pole = ease(0.8, 0.92, abs(y) + (height - 0.5) * 0.5)
        colour = mix(colour, (250, 252, 255), max(white * 0.85, pole))
        return colour, height * land, 0.0
    if kind == "ice":
        crack = abs(noise.cloud(x * 2.6 + 9, y * 2.6, z * 2.6, 5) - 0.5)
        colour = ramp([(0.3, c[1]), (0.5, c[3]), (0.68, c[2])], height)
        return mix(mix(c[0], c[1], 0.4), colour, ease(0.0, 0.035, crack)), height * 0.6, 0.0
    if kind == "lava":
        vein = abs(noise.cloud(x * 2.1 + 9, y * 2.1, z * 2.1, 5) - 0.5)
        hot = 1 - ease(0.0, 0.05, vein)
        colour = ramp([(0.35, c[0]), (0.65, c[1])], height)
        return mix(colour, mix(c[2], c[3], hot * hot), hot), height, hot
    colour = ramp([(0.3, c[0]), (0.46, c[1]), (0.58, c[2]), (0.74, c[3])], height)
    for hx, hy, hz, size in holes:
        d = math.sqrt((x - hx) ** 2 + (y - hy) ** 2 + (z - hz) ** 2)
        if d < size * 1.25:
            inside = 1 - ease(size * 0.75, size, d)
            edge = math.exp(-((d - size) / (size * 0.14)) ** 2)
            colour = mix(colour, c[0], inside * 0.42)
            colour = mix(colour, c[3], edge * 0.4)
            height += edge * 0.12 - inside * 0.1
    return colour, height, 0.0


def great_world(made):
    """A world seen from near, behind the title and the end."""
    return world(made, 1080)


def world(made, size=None):
    """One world: its surface lit from one side, its night, and its air glowing around it."""
    kind, seed, colours, air = made
    size = size or (WORLD_CELL if seed < 60 else 240)
    noise, holes = Noise(seed), craters(seed, 26 if seed < 60 else 14, 0.05, 0.26)
    air = rgb(air)
    radius = size / 2 / AIR
    night = mix((8, 8, 24), air, 0.07)
    tilt = math.radians(-18 + seed % 7 * 6)
    ct, st = math.cos(tilt), math.sin(tilt)
    lx, ly, lz = LIGHT

    def colour_at(px, py):
        x, y = (px - size / 2) / radius, (py - size / 2) / radius
        d = math.hypot(x, y)
        if d < 1.0:
            z = math.sqrt(1 - d * d)
            # The surface turned a little, so that the bands are not level.
            tx, ty = x * ct - y * st, x * st + y * ct
            colour, height, glow = surface(kind, noise, colours, holes, tx, ty, z)
            lit = x * lx + y * ly + z * lz
            if kind not in ("gas",):
                step = 0.018  # the slopes that face the sun are lighter
                _, beyond, _ = surface(kind, noise, colours, holes, tx - step, ty - step, z)
                lit += clamp((height - beyond) * 2.6, -0.3, 0.3) * (0.4 + 0.6 * z)
            day = ease(-0.16, 0.62, lit)
            shaded = mix(night, colour, 0.05 + 1.02 * day)
            warm = math.exp(-((lit - 0.04) / 0.11) ** 2) * 0.22  # dusk, between day and night
            shaded = mix(shaded, air, warm)
            rim = (1 - z) ** 2.6 * (0.18 + 0.82 * ease(-0.45, 0.5, lit))
            shaded = mix(shaded, mix(air, (255, 255, 255), 0.25), rim * 0.85)
            if kind == "sea":
                half = (lx, ly, lz + 1)
                far = math.sqrt(sum(v * v for v in half))
                shine = max((x * half[0] + y * half[1] + z * half[2]) / far, 0) ** 60
                shaded = mix(shaded, (255, 255, 255), shine * 0.5)
            if glow:
                shaded = mix(shaded, colour, glow * 0.9)
            edge = clamp((1 - d) * radius + 0.5)
            return (*shaded, edge + (1 - edge) * 0.4)
        toward = (x * lx + y * ly) / d  # the air is brighter on the side of the sun
        reach = clamp(1 - (d - 1) / (AIR - 1))
        glow = reach ** 3.2 * (0.16 + 0.5 * ease(-0.5, 1.0, toward))
        return (*air, glow)

    return paint(size, size, colour_at)


# --- what is not a world -----------------------------------------------------------------------

def black_hole(_):
    """A hole in the sky: nothing, a thin ring of light, and embers drawn out around it."""
    size, noise = 420, Noise(91)
    hole = 0.2  # its radius, as a share of half the picture

    def colour_at(px, py):
        x, y = (px / size - 0.5) * 2, (py / size - 0.5) * 2
        d, a = math.hypot(x, y), math.atan2(y, x)
        if d < hole - 0.01:
            return 2, 1, 6, 1.0
        turn = a + 2.6 * math.log(max(d, 0.01))
        arms = noise.cloud(math.cos(turn) * 2.2 + 7, math.sin(turn) * 2.2, d * 5, 5, 0.6)
        ring = math.exp(-((d - hole - 0.025) / 0.022) ** 2)
        disk = ease(hole, hole + 0.06, d) * (1 - ease(0.3, 0.98, d)) ** 1.5
        glow = disk * ease(0.3, 0.72, arms) * 1.25
        heat = clamp(1.25 - (d - hole) / 0.5)
        colour = ramp([(0.0, (70, 20, 90)), (0.35, (200, 50, 90)), (0.7, (255, 140, 60)),
                       (1.0, (255, 236, 190))], heat * 0.8 + ring * 0.4)
        dark = (1 - ease(hole, 0.75, d)) * 0.75
        solid = clamp(glow + ring)
        return (*mix((6, 2, 14), colour, solid / max(solid + dark * (1 - solid), 0.001)),
                solid + dark * (1 - solid))

    return paint(size, size, colour_at)


def rock(seed):
    """A rock of the belt: lumpy, cratered, lit as the worlds are."""
    size, noise, holes = 180, Noise(seed), craters(seed, 9, 0.12, 0.36)
    lx, ly, lz = LIGHT
    colours = [rgb(one) for one in ("362c34", "6a5850", "a48c74", "dcc8a4")]

    def colour_at(px, py):
        x, y = (px / size - 0.5) * 2.5, (py / size - 0.5) * 2.5
        d, a = math.hypot(x, y), math.atan2(y, x)
        edge = 0.9 + 0.22 * noise.cloud(math.cos(a) * 1.1 + 3, math.sin(a) * 1.1 + 8, 0, 3)
        share = d / edge
        if share > 1.02:
            return 0, 0, 0, 0
        z = math.sqrt(max(1 - share * share, 0))
        x, y = x / edge, y / edge
        height = noise.cloud(x * 2.6, y * 2.6, z * 2.6, 5, 0.6)
        beyond = noise.cloud((x - 0.04) * 2.6, (y - 0.04) * 2.6, z * 2.6, 5, 0.6)
        colour = ramp([(0.3, colours[0]), (0.45, colours[1]), (0.6, colours[2]),
                       (0.75, colours[3])], height)
        lit = x * lx + y * ly + z * lz + (height - beyond) * 4
        for hx, hy, hz, r in holes:
            far = math.sqrt((x - hx) ** 2 + (y - hy) ** 2 + (z - hz) ** 2)
            if far < r * 1.2:
                side = ((x - hx) * lx + (y - hy) * ly) / r
                lit -= side * 0.75 * (1 - ease(r * 0.8, r * 1.2, far))
        shaded = mix((14, 12, 28), colour, 0.06 + ease(-0.15, 0.75, lit))
        return (*shaded, clamp((1.0 - share) * size / 2.5 * edge + 0.5))

    return paint(size, size, colour_at)


def ring(_):
    """The goal: a ring of golden light with a star's heart."""
    size = 256

    def colour_at(px, py):
        x, y = (px / size - 0.5) * 2, (py / size - 0.5) * 2
        d, a = math.hypot(x, y), math.atan2(y, x)
        band = math.exp(-((d - 0.56) / 0.035) ** 2)
        halo = math.exp(-((d - 0.56) / 0.15) ** 2) * 0.5
        rays = (0.5 + 0.5 * math.cos(a * 12)) ** 6 * math.exp(-((d - 0.7) / 0.1) ** 2) * 0.5
        heart = math.exp(-(d / 0.2) ** 2) * 0.5
        light = (band + halo + rays + heart) * (1 - ease(0.86, 1.0, d))
        return (*mix((255, 176, 72), (255, 248, 222), clamp(band + heart)), clamp(light))

    return paint(size, size, colour_at)


def star(_):
    """What is picked up: a small star of five branches, rounded, in its own light."""
    size = 128

    def colour_at(px, py):
        x, y = (px / size - 0.5) * 2, (py / size - 0.5) * 2
        d = math.hypot(x, y)
        a = (math.atan2(x, -y) + math.pi) % (2 * math.pi / 5) - math.pi / 5
        edge = 0.27 + 0.27 * abs(a / (math.pi / 5)) ** 1.15
        inside = clamp((edge - d) * 26 + 0.5)
        halo = math.exp(-(d / 0.46) ** 2) * 0.55 * (1 - ease(0.8, 1.0, d))
        body = mix((255, 196, 70), (255, 250, 214), clamp(0.75 - y * 0.8 - d * 0.5))
        solid = inside + (1 - inside) * halo
        return (*mix((255, 186, 80), body, inside), solid)

    return paint(size, size, colour_at)


def comet(_):
    """The comet's head: a heart of white fire in a blue haze."""
    size = 128

    def colour_at(px, py):
        x, y = (px / size - 0.5) * 2, (py / size - 0.5) * 2
        d = math.hypot(x, y)
        core = 1 - ease(0.2, 0.3, d)
        haze = math.exp(-(d / 0.36) ** 2) * (1 - ease(0.75, 1.0, d))
        colour = mix((90, 190, 255), (255, 255, 255), clamp(1.15 - d * 2.6))
        return (*colour, clamp(core + haze * 0.9))

    return paint(size, size, colour_at)


def dot(_):
    size = 48

    def colour_at(px, py):
        d = math.hypot(px / size - 0.5, py / size - 0.5) * 2
        return 255, 255, 255, 1 - ease(0.62, 0.82, d)

    return paint(size, size, colour_at)


def orbit(_):
    """A thin circle: the way of a moon."""
    size = 512

    def colour_at(px, py):
        d = math.hypot(px - size / 2, py - size / 2)
        return 255, 255, 255, clamp(1.6 - abs(d - size / 2 + 3))

    return paint(size, size, colour_at)


def breeze(_):
    """A veil of solar wind: light threads, stronger in the middle."""
    size, noise = 256, Noise(77)

    def colour_at(px, py):
        x, y = px / size, py / size
        threads = noise.cloud(x * 9, y * 1.3 + 4, 2, 4)
        thin = noise.cloud(x * 26, y * 1.1, 8, 3)
        fade = (ease(0, 0.12, x) * ease(0, 0.12, 1 - x) * ease(0, 0.12, y) * ease(0, 0.12, 1 - y))
        return 255, 255, 255, fade * (0.16 + 0.5 * ease(0.45, 0.8, threads)
                                      + 0.35 * ease(0.6, 0.85, thin))

    return paint(size, size, colour_at)


def halo(_):
    """What says the comet is held: a soft circle of light."""
    size = 160

    def colour_at(px, py):
        d = math.hypot(px / size - 0.5, py / size - 0.5) * 2
        rim = math.exp(-((d - 0.8) / 0.035) ** 2)
        return 255, 255, 255, clamp(rim * 0.9 + 0.22 * ease(0.2, 0.8, d) * (1 - ease(0.8, 1, d)))

    return paint(size, size, colour_at)


def chevron(_):
    """Which way a wind blows: one mark of a row, pointing right."""
    size = 96

    def colour_at(px, py):
        x, y = (px / size - 0.5) * 2, abs(py / size - 0.5) * 2
        d = abs(x - 0.35 + y * 0.8) / math.hypot(1, 0.8)
        return 255, 255, 255, (1 - ease(0.05, 0.2, d)) * (1 - ease(0.45, 0.85, y))

    return paint(size, size, colour_at)


ICONS = ("again", "strokes")


def icon(name):
    """The small drawings of the interface, white."""
    size = 96

    def colour_at(px, py):
        x, y = (px / size - 0.5) * 2, (py / size - 0.5) * 2
        d, a = math.hypot(x, y), math.degrees(math.atan2(y, x))
        unit = size / 2
        if name == "again":  # a circle that closes on an arrow
            band = clamp((0.085 - abs(d - 0.5)) * unit + 0.5) if not -62 < a < -8 else 0
            ax, ay = 0.5 * math.cos(math.radians(-6)), 0.5 * math.sin(math.radians(-6))
            u, v = x - ax, y - ay
            head = clamp(min(0.2 - v, v + 0.2 - 0.0, 0.2 - abs(u) - max(v, 0) * 0.9) * unit + 0.5)
            return 255, 255, 255, max(band, head if v > -0.06 else 0)
        # a comet on its way: a head and three lines behind it
        head = clamp((0.2 - math.hypot(x - 0.3, y + 0.3)) * unit + 0.5)
        u, v = (x + y) / math.sqrt(2), (x - y) / math.sqrt(2)
        tails = 0.0
        for off, far in ((0.0, -0.62), (0.17, -0.4), (-0.17, -0.4)):
            if far < v < 0.2:
                tails = max(tails, clamp((0.045 - abs(u - off)) * unit + 0.5) * ease(far, 0.1, v))
        return 255, 255, 255, max(head, tails)

    return paint(size, size, colour_at)


SKIES = [  # deep colour, two clouds of light, where they gather
    (1, "0a0a1e", "5a2c5c", "c86a4c"),
    (2, "060a22", "24408c", "6a58c8"),
    (3, "0a0410", "4c1440", "a83c28"),
    (4, "0c0a14", "4c3424", "b0843c"),
    (5, "04101a", "0f4c54", "3ca078"),
]


def sky(made):
    """A far nebula, dark enough that everything in front of it reads."""
    seed, deep, first, second = made
    width, height = 900, 450
    noise = Noise(seed * 7 + 100)
    deep, first, second = rgb(deep), rgb(first), rgb(second)

    def colour_at(px, py):
        x, y = px / height, py / height
        bend = noise.cloud(x * 1.3 + 3, y * 1.3, 1, 4) - 0.5
        a = noise.cloud(x * 1.7 + bend * 2.2, y * 1.7 - bend * 1.6, 4, 6, 0.56)
        b = noise.cloud(x * 2.3 - bend * 2.6 + 20, y * 2.3 + bend, 7, 6, 0.56)
        along = math.exp(-((y - 0.5 - 0.28 * math.sin(x * 1.5 + seed)) / 0.42) ** 2)
        colour = mix(deep, first, ease(0.4, 0.78, a) * (0.25 + 0.6 * along))
        colour = mix(colour, second, ease(0.5, 0.82, b) * ease(0.35, 0.7, a) * along * 0.62)
        dust = ease(0.5, 0.72, noise.cloud(x * 3.1 + 50, y * 3.1 + bend * 3, 2, 5))
        return (*mix(colour, deep, dust * 0.45), 1.0)

    return paint(width, height, colour_at)


JOBS = {
    "worlds": (world, WORLDS, WORLD_CELL, WORLD_CELL, 5),
    "great": (great_world, [WORLDS[1]], 1080, 1080, 1),
    "homes": (world, HOMES, 240, 240, 5),
    "void": (black_hole, [0], 420, 420, 1),
    "rocks": (rock, [71, 72, 73, 74], 180, 180, 4),
    "ring": (ring, [0], 256, 256, 1),
    "star": (star, [0], 128, 128, 1),
    "comet": (comet, [0], 128, 128, 1),
    "dot": (dot, [0], 48, 48, 1),
    "orbit": (orbit, [0], 512, 512, 1),
    "breeze": (breeze, [0], 256, 256, 1),
    "halo": (halo, [0], 160, 160, 1),
    "chevron": (chevron, [0], 96, 96, 1),
    "icons": (icon, list(ICONS), 96, 96, 2),
    **{f"sky_{made[0]}": (sky, [made], 900, 450, 1) for made in SKIES},
}


def main(names):
    os.makedirs(ART, exist_ok=True)
    with Pool(4) as pool:
        for name in names or JOBS:
            made, what, width, height, columns = JOBS[name]
            save(name, width, height, pool.map(made, what, 1), columns)
            print("painted", name, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
