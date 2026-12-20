"""The pictures of rallumer_la_nuit: a night sky, mountains, a lake, the lamplighter on a headland,
the stars, and the figures of the constellations. Everything is computed (numpy and Pillow) from
fixed seeds: the same pictures every time.

The scenery is drawn 1.5 pixels for one unit of the world, 1600 units wide (a long phone sees more
than the 1280 of a usual window), and stays put on the screen while the stars go by.
"""
import json
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw

from shapes import CELLS, FAR_HIGH, FRAME, HERO, HIGH, HORIZON, TILE, TIP, WIDE

SCALE = 1.5                        # pixels for one unit
W, H = int(WIDE * SCALE), int(HIGH * SCALE)
FIRS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tools", "artkit",
                    "baked")
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)


# --- numbers --------------------------------------------------------------------------------------

def c3(*c):
    return np.array(c, np.float32)


def sm(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * t


def resize(a, w, h, how=Image.BICUBIC):
    if a.ndim == 3:
        return np.stack([resize(a[..., k], w, h, how) for k in range(a.shape[2])], -1)
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((w, h), how))


def blur(a, s):
    """A Gaussian blur of floats; wide ones work on a smaller picture."""
    if s <= 0.3:
        return a
    f = 1
    while s / f > 6:
        f *= 2
    q = a
    if f > 1:
        h, w = a.shape[0] // f * f, a.shape[1] // f * f
        q = a[:h, :w].reshape((h // f, f, w // f, f) + a.shape[2:]).mean((1, 3))
    g = s / f
    r = int(g * 3) + 1
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / g) ** 2).astype(np.float32)
    k /= k.sum()
    for axis in (0, 1):
        pad = [(0, 0)] * q.ndim
        pad[axis] = (r, r)
        e, n = np.pad(q, pad, mode="edge"), q.shape[axis]
        q = sum(w_ * np.take(e, np.arange(i, i + n), axis=axis) for i, w_ in enumerate(k))
    return resize(q, a.shape[1], a.shape[0]) if f > 1 else q


def noise(seed, base=4, octaves=6, fall=0.5, w=W, h=H, stretch=1.0):
    """Smooth chance, from 0 to 1, whose right edge joins its left one."""
    rng = np.random.default_rng(seed)
    out, amp, total = np.zeros((h, w), np.float32), 1.0, 0.0
    for o in range(octaves):
        n = base * 2 ** o
        nx, ny = max(2, int(n * stretch)), max(2, int(n * h / w)) + 3
        if nx > w:
            break
        grid = np.tile(rng.random((ny, nx)).astype(np.float32), (1, 3))
        cell = w / nx
        big = resize(grid, w * 3, int(ny * cell) + 1)
        out += amp * big[int(cell):int(cell) + h, w:2 * w]
        total += amp
        amp *= fall
    return out / total


def warp(a, dx, dy):
    """The field read elsewhere (round the edge, across): what makes clouds curl."""
    h, w = a.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = (xx + dx) % w, np.clip(yy + dy, 0, h - 1.001)
    x0, y0 = x.astype(int) % w, y.astype(int)
    fx, fy = x - np.floor(x), y - y0
    x1, y1 = (x0 + 1) % w, np.minimum(y0 + 1, h - 1)
    return (a[y0, x0] * (1 - fx) + a[y0, x1] * fx) * (1 - fy) + (
        a[y1, x0] * (1 - fx) + a[y1, x1] * fx) * fy


def clouds(seed, base, push, w=W, h=H, octaves=7, stretch=1.0):
    a = noise(seed, base, octaves, 0.55, w, h, stretch)
    u, v = noise(seed + 1, 3, 4, 0.5, w, h) - 0.5, noise(seed + 2, 3, 4, 0.5, w, h) - 0.5
    return warp(a, u * push * 2, v * push * 2)


# --- drawings -------------------------------------------------------------------------------------

class Mask:
    """Shapes drawn three times too big, read back as a soft mask. Points are in units."""

    def __init__(self, w, h, scale=SCALE, finer=3):
        self.w, self.h, self.k = int(w * scale), int(h * scale), scale * finer
        self.im = Image.new("L", (self.w * finer, self.h * finer), 0)
        self.d = ImageDraw.Draw(self.im)

    def at(self, points):
        return [(x * self.k, y * self.k) for x, y in points]

    def poly(self, points, v=255):
        self.d.polygon(self.at(points), fill=v)

    def line(self, points, w, v=255):
        self.d.line(self.at(points), fill=v, width=max(1, int(w * self.k)), joint="curve")
        r = w * self.k / 2
        for x, y in self.at((points[0], points[-1])):
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=v)

    def taper(self, points, w0, w1, v=255):
        n = len(points)
        for i in range(n - 1):
            self.line(points[i:i + 2], mix(w0, w1, i / (n - 1)), v)

    def ell(self, x, y, rx, ry, a=0.0, v=255):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        self.poly([(x + rx * math.cos(t) * c - ry * math.sin(t) * s,
                    y + rx * math.cos(t) * s + ry * math.sin(t) * c)
                   for t in np.linspace(0, 2 * math.pi, 48)], v)

    def get(self):
        return np.asarray(self.im.resize((self.w, self.h), Image.BOX)).astype(np.float32) / 255


def curve(points, n=24, closed=False):
    """A smooth line through points."""
    p = ([points[-1], *points, points[0], points[1]] if closed
         else [points[0], *points, points[-1]])
    out = []
    for i in range(1, len(p) - 2):
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(tuple(0.5 * (2 * p[i][k] + (p[i + 1][k] - p[i - 1][k]) * t
                                    + (2 * p[i - 1][k] - 5 * p[i][k] + 4 * p[i + 1][k] - p[i + 2][k]) * t * t
                                    + (3 * p[i][k] - p[i - 1][k] - 3 * p[i + 1][k] + p[i + 2][k]) * t ** 3)
                             for k in (0, 1)))
    return out if closed else [*out, points[-1]]


def ridge(y, amp, seed, base=3, octaves=6, sharp=False):
    """The top of a hill for every column, in units."""
    line = np.zeros(W, np.float32)
    if not sharp:
        return y - (noise(seed, base, octaves, w=W, h=64)[20] - 0.5) * 2 * amp
    for o in range(octaves):
        line += (1 - np.abs(2 * noise(seed + o * 7, base * 2 ** o, 1, w=W, h=64)[30] - 1)) * 0.5 ** o
    return y + amp - amp * 1.25 * line / 1.5


def below(line):
    return sm(-0.8, 0.8, YY - line[None, :] * SCALE)


def forest(line, rng, count, size, x0=0, x1=WIDE, sink=3):
    """The mask of firs (the ones of tools/artkit) along a ground line."""
    m = Image.new("L", (W, H), 0)
    for _ in range(count):
        x, h = rng.uniform(x0, x1), rng.uniform(*size) * SCALE
        fir = Image.open(os.path.join(FIRS, f"pines_{rng.randrange(10)}.png")).convert("L")
        fir = fir.resize((max(2, int(fir.width * h / fir.height)), int(h)), Image.LANCZOS)
        if rng.random() < .5:
            fir = fir.transpose(Image.FLIP_LEFT_RIGHT)
        y = float(line[int(np.clip(x * SCALE, 0, W - 1))]) + sink
        m.paste(255, (int(x * SCALE - fir.width / 2), int(y * SCALE - h)), fir)
    return np.asarray(m).astype(np.float32) / 255


def grass(m, line, rng, count, size, x0=0, x1=WIDE):
    for _ in range(count):
        x, h = rng.uniform(x0, x1), rng.uniform(*size)
        y = float(line[int(np.clip(x * SCALE, 0, W - 1))]) + 2
        k = rng.gauss(4, 6) * h / 22
        m.taper([(x, y), (x + k * .3, y - h * .55), (x + k, y - h)], 1.5, 0.4)


# --- files ----------------------------------------------------------------------------------------

def save(folder, name, rgb, alpha=None, cell=None, tooth=0.0):
    """A picture and its atlas; tooth: a little chance in the last bit, against bands."""
    rgb = np.clip(rgb, 0, 1) * 255
    if tooth:
        rgb = rgb + np.random.default_rng(1).uniform(-tooth, tooth, rgb.shape[:2])[..., None]
    made = np.clip(rgb + 0.5, 0, 255).astype(np.uint8)
    if alpha is None:
        Image.fromarray(made, "RGB").save(os.path.join(folder, f"{name}.png"), optimize=True)
    else:
        a = (np.clip(alpha, 0, 1) * 255 + 0.5).astype(np.uint8)
        Image.fromarray(np.dstack([made, a]), "RGBA").save(
            os.path.join(folder, f"{name}.png"), optimize=True)
    h, w = made.shape[:2]
    with open(os.path.join(folder, f"{name}.json"), "w", encoding="utf-8", newline="\n") as out:
        json.dump({"schema_version": 1, "name": name, "image": f"{name}.png",
                   "cell_width": (cell or (w, h))[0], "cell_height": (cell or (w, h))[1],
                   "filter": "linear"}, out, indent=2)
        out.write("\n")


# --- the sky --------------------------------------------------------------------------------------

def sky(folder):
    """The dark, a little blue at the horizon, over the whole view."""
    h = 360
    t = np.linspace(0, 1, h, dtype=np.float32)
    f = np.clip(t * HIGH / HORIZON, 0, 1)
    made = np.stack([np.interp(f, [0, .55, 1], v) for v in
                     ([.010, .018, .046], [.016, .032, .092], [.040, .076, .172])], -1)
    save(folder, "sky", np.repeat(made[:, None], 64, 1), tooth=0.6)


def milky(folder):
    """The Milky Way, in two pictures that light up one after the other: the blue gas and its
    stars, then the gold of its heart and its red clouds. Black adds nothing."""
    w, h = 1600, 520                                   # one pixel a unit: it is all soft
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    lane = 235 + 92 * np.sin(xx / w * 2 * math.pi + 0.5) + 26 * np.sin(xx / w * 4 * math.pi + 2)
    across = yy - lane
    wide = 118 + 34 * np.sin(xx / w * 2 * math.pi + 2.2)
    band = np.exp(-(across / wide) ** 2)
    n1, n2 = clouds(18, 6, 80, w, h), clouds(29, 7, 80, w, h)
    n3 = clouds(37, 4, 110, w, h, 6)
    dust = sm(.46, .62, n2) * np.exp(-((across - 8) / (wide * .52)) ** 2)
    gas = band * (.34 + 1.0 * sm(.38, .68, n1)) * (1 - .80 * dust)
    edge = sm(0, 40, yy) * sm(h, h - 60, yy)
    heart = np.exp(-((((xx - 520) + w / 2) % w - w / 2) / 330) ** 2)
    blue = (gas * .46 * edge)[..., None] * mix(c3(.34, .50, 1.0), c3(.72, .66, .95), sm(.35, .65, n3)[..., None])
    rng = np.random.default_rng(8)
    dots = np.zeros((h, w), np.float32)
    n = 70000
    x, y, b = rng.integers(0, w, n), rng.integers(0, h, n), rng.random(n)
    keep = rng.random(n) < (gas * edge)[y, x] * 1.3
    np.maximum.at(dots, (y[keep], x[keep]), .16 + .9 * b[keep] ** 9)
    blue += (dots * .75)[..., None] * c3(.85, .92, 1.0)
    gold = (gas * heart * .40 * edge)[..., None] * c3(1.25, .80, .42)
    red = sm(.56, .72, n3) * band * (1 - dust) * edge
    gold += (red * .22)[..., None] * c3(1.0, .20, .36)
    core = np.exp(-(across / (wide * .42)) ** 2) * heart * (1 - .7 * dust) * edge
    gold += (core * .15)[..., None] * c3(1.2, .92, .60)
    for name, made in (("milky_blue", blue), ("milky_gold", gold)):
        made = made / (1 + .35 * made)
        save(folder, name, made, tooth=0.5)
        low = resize(made[::-1], w, 230)                # what the lake gives back
        ripple = (noise(95, 40, 3, .6, w, 230, .25) - .5) * 26 * np.linspace(.2, 1, 230)[:, None]
        low = np.stack([warp(blur(low[..., k], 1.6), ripple, 0 * ripple) for k in range(3)], -1)
        save(folder, f"{name}_lake", low * np.linspace(.62, .16, 230)[:, None, None], tooth=0.5)


# --- the land -------------------------------------------------------------------------------------

def land(folder):
    rng = random.Random(4)
    horizon = HORIZON
    # Two chains of mountains and the far shore, over the sky.
    rgb = np.zeros((H, W, 3), np.float32) + c3(.05, .08, .14)
    alpha = np.zeros((H, W), np.float32)
    for i, (y, amp, seed, colour) in enumerate(((horizon - 62, 96, 61, c3(.064, .096, .165)),
                                                (horizon - 22, 58, 62, c3(.032, .052, .098)))):
        line = ridge(y, amp, seed, 4, 7, sharp=True)
        m = below(line)
        depth = (YY / SCALE - line[None, :]) / amp
        rock = np.zeros((H, W), np.float32)
        for o in range(5):
            rock += (1 - np.abs(2 * noise(seed + 50 + o, 9 * 2 ** o, 1) - 1)) * .55 ** o
        facet = np.clip(.5 - np.gradient(blur(rock, 1.6), axis=1) * 15, 0, 1)
        snow = sm(.95, .12, depth + (rock / 2 - .5) * 1.1) * (1 - i * .55)
        shade = colour * (.72 + .56 * facet[..., None]) + (snow * facet)[..., None] * c3(.115, .150, .220)
        mist = sm(.2, 1.3, depth) * .55
        shade = mix(shade, c3(.075, .115, .195), mist[..., None])
        rgb = mix(rgb, shade, m[..., None])
        alpha = np.maximum(alpha, m)
    shore = ridge(horizon - 4, 6, 70, 5)
    m = np.maximum(below(shore), forest(shore, rng, 260, (9, 25)))
    rgb = mix(rgb, np.broadcast_to(c3(.014, .022, .044), rgb.shape), m[..., None])
    cut = int((horizon + 2) * SCALE)
    top = cut - int(FAR_HIGH * SCALE)
    far, far_alpha = rgb[top:cut], np.maximum(alpha, m)[top:cut]
    save(folder, "far", far, far_alpha, tooth=0.5)
    # The lake: the dark sky and the mountains upside down, broken by ripples.
    h = H - cut
    rows = np.arange(h)
    t = rows / h
    water = np.stack([np.interp(t, [0, .5, 1], v) for v in
                      ([.040, .018, .008], [.070, .034, .014], [.145, .082, .038])], -1)
    water = np.repeat(water[:, None], W, 1).astype(np.float32)
    source = np.clip(far.shape[0] - 1 - (rows * 1.5).astype(int), 0, far.shape[0] - 1)
    back, back_alpha = far[source].copy(), far_alpha[source].copy()
    back_alpha[far.shape[0] - 1 - (rows * 1.5) < 0] = 0
    ripple = (noise(95, 9, 5, .6, W, H, .3)[:h] - .5) * (8 + t[:, None] * 46)
    back = np.stack([warp(back[..., k], ripple, 0 * ripple) for k in range(3)], -1)
    back_alpha = blur(warp(back_alpha, ripple, 0 * ripple), 1.2)
    water = mix(water, back * .8, (back_alpha * np.linspace(.9, .45, h)[:, None])[..., None])
    glint = sm(.60, .80, noise(96, 60, 3, .6, W, H, .10)[:h]) * np.linspace(1, .25, h)[:, None]
    water += glint[..., None] * c3(.020, .032, .055)
    save(folder, "lake", water, tooth=0.6)
    # Mist that lies on the water.
    h = 120
    m = sm(.36, .74, clouds(58, 3, 130, W // 2, h, 6, .3)) * np.exp(
        -((np.arange(h)[:, None] - h / 2) / (h * .20)) ** 2)
    save(folder, "mist", np.zeros((h, W // 2, 3)) + c3(.20, .28, .42), m * .62)
    headland(folder, rng)


def headland(folder, rng):
    """The ground in front, dark, its firs, the lamplighter; and the light his lamp puts on their
    edges, apart."""
    xs = np.arange(W) / SCALE
    ground = 740 - 168 * sm(1040, 1290, xs) + 26 * sm(1400, 1600, xs)
    ground -= (noise(91, 16, 5, w=W, h=64)[10] - .5) * 16
    left = 740 - 78 * sm(330, 60, xs) - (noise(92, 12, 5, w=W, h=64)[10] - .5) * 24
    ground = np.minimum(ground, left).astype(np.float32)
    ground = np.where(np.abs(xs - HERO[0]) < 40, mix(ground, HERO[1], .8), ground).astype(np.float32)
    m = Mask(WIDE, HIGH)
    grass(m, ground, rng, 2600, (6, 19))
    blades = m.get()
    trees = np.maximum(forest(ground, rng, 6, (190, 350), 1425, 1600, 10),
                       forest(ground, rng, 6, (150, 300), 110, 290, 10))
    solid = np.maximum.reduce([below(ground), blades, trees])
    who = lamplighter()
    both = np.maximum(solid, who)
    save(folder, "near", np.zeros((H, W, 3)) + c3(.008, .012, .024), both)
    dx, dy = XX / SCALE - TIP[0], YY / SCALE - TIP[1]
    reach = np.hypot(dx, dy)
    # An edge is lit on the side it turns to the lamp.
    gy, gx = np.gradient(blur(both, 1.4))
    facing = np.clip((gx * dx + gy * dy) / (reach + 1), 0, 1) * 2.6
    edge = facing * both * np.exp(-reach / 260) * 1.5
    edge = edge * mix(1.0, .42, trees * (1 - who))
    edge += who * np.exp(-reach / 260) * .26
    save(folder, "near_lit", np.clip(edge, 0, 1)[..., None] * c3(1.0, .56, .22))


def lamplighter():
    """A small figure in a long coat, a scarf in the wind, holding up a long pole."""
    x, y = HERO
    m = Mask(WIDE, HIGH)
    m.poly(curve([(x - 6, y - 68), (x - 12, y - 44), (x - 20, y - 18), (x - 30, y - 9), (x - 13, y - 4),
                  (x + 9, y - 6), (x + 13, y - 30), (x + 7, y - 66)], 10))
    m.line([(x - 6, y - 10), (x - 7, y + 2)], 5)
    m.line([(x + 5, y - 10), (x + 6, y + 2)], 5)
    m.ell(x - 1, y - 78, 10, 10.8, -14)
    m.poly(curve([(x - 12, y - 80), (x - 3, y - 91), (x + 7, y - 88), (x + 15, y - 102), (x + 10, y - 79),
                  (x + 1, y - 83)], 8))
    m.taper(curve([(x - 1, y - 60), (x - 16, y - 66), (x - 28, y - 79)]), 6.4, 4)
    m.taper(curve([(x + 2, y - 56), (x - 9, y - 55), (x - 19, y - 62)]), 6.4, 4)
    m.line([(x - 10, y - 40), TIP], 2.1)
    m.poly(curve([(x - 7, y - 66), (x + 18, y - 64), (x + 38, y - 70), (x + 54, y - 60), (x + 34, y - 56),
                  (x + 8, y - 58)], 10))
    return m.get()


# --- the stars ------------------------------------------------------------------------------------

def stars(folder):
    n = 128
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    x, y = (xx - n / 2 + .5) / (n / 2), (yy - n / 2 + .5) / (n / 2)
    r = np.hypot(x, y)
    fade = sm(1, .72, r)

    def rays(strength, width, length, turn=0.0):
        a, b = x * math.cos(turn) + y * math.sin(turn), y * math.cos(turn) - x * math.sin(turn)
        return strength * (np.exp(-np.abs(a) / length) * np.exp(-(b / width) ** 2)
                           + np.exp(-np.abs(b) / length) * np.exp(-(a / width) ** 2))

    def glow(core, halo, tint, spikes=0.0, size=.06):
        light = core * np.exp(-(r / size) ** 2) + halo * np.exp(-r / .19) + rays(spikes, .016, .20)
        return np.clip((light * fade)[..., None] * tint + (core * np.exp(-(r / (size * .7)) ** 2))[..., None], 0, 1)

    ang = np.arctan2(y, x)
    spiral = np.zeros_like(r)
    for side in (0, math.pi):
        turn = ang + side - 5.2 * np.log(r + .12)
        spiral += np.exp(-((np.mod(turn + math.pi, 2 * math.pi) - math.pi) / .62) ** 2)
    disc = np.hypot(x, y * 1.0)
    galaxy = (spiral * np.exp(-disc / .30) * .85 * fade)[..., None] * c3(.62, .70, 1.0)
    galaxy = galaxy + (np.exp(-(r / .11) ** 2) + .5 * np.exp(-r / .13) * fade)[..., None] * c3(1.0, .84, .62)
    dim = .95 * np.exp(-(r / .062) ** 2) + .30 * np.exp(-r / .15)
    ring = np.exp(-((r - .80) / .045) ** 2) * .9 + np.exp(-((r - .74) / .14) ** 2) * .22
    cells = {
        "sleeping": (dim * fade)[..., None] * c3(.62, .74, 1.0),
        "star": glow(1.0, .46, c3(.66, .80, 1.0), .60, .075),
        "gold": glow(1.0, .55, c3(1.0, .74, .34), .65, .085),
        "giant": glow(1.0, .62, c3(1.0, .46, .30), .70, .12),
        "galaxy": galaxy,
        "flash": np.clip(np.exp(-(r / .22) ** 2) + .6 * np.exp(-r / .28) * fade + rays(.6, .03, .4) * fade, 0, 1)[..., None] * c3(1, .95, .86),
        "ring": np.clip(ring * sm(1, .93, r), 0, 1)[..., None] * c3(1, .88, .66),
        "soft": (np.clip(1 - r, 0, 1) ** 2.2)[..., None] * c3(1, 1, 1),
        "spark": (np.exp(-(r / .22) ** 2) * fade)[..., None] * c3(1, 1, 1),
        "node": np.clip(np.exp(-((r - .40) / .035) ** 2) * .8 + .30 * np.exp(-(r / .10) ** 2), 0, 1)[..., None] * c3(.66, .78, 1.0),
        "node_lit": glow(1.0, .50, c3(1.0, .82, .50), .75, .09),
        "streak": (np.exp(-(x / .10) ** 2) * np.exp(-np.abs(y) / .34) * fade)[..., None] * c3(1, 1, 1),
    }
    cells["line"] = (np.exp(-(y / .035) ** 2) * sm(1, .9, np.abs(x)))[..., None] * c3(1, 1, 1)
    empty = np.zeros((n, n, 3), np.float32)
    rows = [np.concatenate([np.clip(cells.get(k, empty), 0, 1) for k in (CELLS + [""] * 3)[i:i + 4]], 1)
            for i in range(0, len(CELLS), 4)]
    save(folder, "stars", np.concatenate(rows, 0), cell=(n, n))


# --- the constellations ---------------------------------------------------------------------------
# The figures behind the stars of the map (shapes.NODES): they show as these are lit.

def figures(folder):
    w, h = FRAME
    shapes = {}
    m = Mask(w, h)                                                 # a fox that trots, tail up
    m.poly(curve([(52, 118), (84, 108), (98, 84), (112, 64), (124, 88), (150, 104), (200, 112), (270, 116),
                  (330, 118), (372, 138), (404, 104), (432, 62), (478, 40), (492, 62), (470, 104), (430, 146),
                  (384, 170), (372, 206), (384, 244), (362, 246), (346, 204), (320, 172), (250, 172), (210, 176),
                  (196, 212), (176, 246), (156, 244), (172, 206), (164, 168), (136, 146), (110, 134), (78, 130)], 10, True))
    m.poly([(96, 90), (92, 58), (116, 84)])
    m.poly([(114, 86), (128, 56), (134, 94)])
    shapes["fox"] = m
    m = Mask(w, h)                                                 # a figure that throws seed
    m.ell(252, 44, 17, 20)
    m.poly(curve([(232, 66), (270, 64), (282, 110), (292, 168), (314, 246), (282, 250), (252, 188), (222, 250),
                  (190, 246), (214, 168), (224, 110)], 10, True))
    m.taper(curve([(262, 82), (304, 96), (350, 108), (380, 132)]), 17, 8)
    m.taper(curve([(238, 82), (212, 112), (222, 142)]), 16, 9)
    m.ell(212, 146, 24, 17, 10)
    rng = random.Random(3)
    for _ in range(38):
        t = rng.random()
        m.ell(384 + 96 * t + rng.gauss(0, 8), 136 + 84 * t * t + rng.gauss(0, 13), 2.4, 2.4)
    shapes["sower"] = m
    m = Mask(w, h)                                                 # a lantern
    m.line(curve([(232, 46), (258, 14), (284, 46)]), 5)
    m.poly([(208, 78), (236, 44), (282, 44), (310, 78)])
    m.poly([(186, 78), (334, 78), (330, 92), (190, 92)])
    for a, b in (((196, 92), (202, 196)), ((322, 92), (316, 196)), ((238, 92), (240, 196)), ((280, 92), (278, 196))):
        m.line([a, b], 5)
    m.poly([(190, 194), (328, 194), (342, 220), (176, 220)])
    m.poly(curve([(259, 106), (276, 142), (268, 176), (250, 176), (242, 142)], 8, True))
    shapes["lantern"] = m
    m = Mask(w, h)                                                 # a whale
    m.poly(curve([(48, 142), (70, 104), (124, 78), (200, 70), (280, 78), (344, 108), (392, 128), (418, 104),
                  (414, 70), (440, 84), (470, 70), (480, 80), (452, 112), (430, 142), (384, 164), (320, 178),
                  (250, 196), (170, 198), (96, 184), (58, 166)], 10, True))
    m.poly(curve([(196, 180), (236, 188), (238, 222), (214, 246), (206, 212)], 8, True))
    for k in (-1, 1):
        m.line(curve([(150, 66), (150 + k * 10, 38), (150 + k * 34, 30)]), 3)
    shapes["whale"] = m
    for name, m in shapes.items():
        solid = m.get()
        hh, ww = solid.shape
        mottled = .55 + .9 * noise(len(name) * 7, 5, 5, .55, ww, hh)
        rim = np.clip(solid - blur(solid, 5), 0, 1) * solid
        light = blur(solid, 2.5) * .15 * mottled + blur(rim, .8) * .62 + blur(solid, 14) * .10
        save(folder, f"figure_{name}", np.clip(light, 0, 1)[..., None] * c3(.62, .78, 1.0), tooth=0.4)


def paper(folder):
    """A paper lantern that carries its flame up."""
    m = Mask(30, 42, 4)
    m.ell(15, 16, 11.5, 13)
    m.poly([(4.6, 20), (25.4, 20), (19, 33), (11, 33)])
    body = m.get()
    h, w = body.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / 4
    heat = np.exp(-(((xx - 15) / 9) ** 2 + ((yy - 27) / 14) ** 2))
    made = c3(.62, .20, .05) + heat[..., None] * c3(.95, .72, .34)
    save(folder, "paper", made, body * .96)


def icon(folder):
    n = 256
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    r = np.hypot(xx - 128, yy - 112)
    made = np.zeros((n, n, 3), np.float32) + c3(.02, .04, .10) * (1 + yy[..., None] / 180)
    rng = np.random.default_rng(2)
    for _ in range(70):
        x, y, b = rng.integers(8, 248), rng.integers(8, 190), rng.random() ** 3
        made += (np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / 2.4) * (.25 + b))[..., None] * c3(.8, .9, 1)
    made += (np.exp(-(r / 20) ** 2) * 1.2 + np.exp(-r / 34) * .7)[..., None] * c3(1, .74, .36)
    for a, b in (((xx - 128), (yy - 112)), ((yy - 112), (xx - 128))):
        made += (np.exp(-np.abs(a) / 34) * np.exp(-(b / 3) ** 2))[..., None] * c3(1, .9, .7)
    hill = 214 - 18 * np.sin(xx / 256 * 3)
    made = mix(made, np.broadcast_to(c3(.01, .014, .03), made.shape), sm(-1, 1, yy - hill)[..., None])
    corner = np.maximum(np.abs(xx - 127.5), np.abs(yy - 127.5))
    d = np.hypot(np.maximum(np.abs(xx - 127.5) - 84, 0), np.maximum(np.abs(yy - 127.5) - 84, 0))
    save(folder, "icon", made, sm(44, 42, d) * (corner < 128))
    os.remove(os.path.join(folder, "icon.json"))


def draw(folder):
    os.makedirs(folder, exist_ok=True)
    for part in (sky, milky, land, stars, figures, paper, icon):
        part(folder)
