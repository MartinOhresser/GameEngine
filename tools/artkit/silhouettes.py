"""Silhouettes drawn from a seed (numpy and Pillow), shared by the games' make_assets.py.

The drawing of Lueur (ADR 0015): trees whose trunk leans and tapers, whose branches split and
end in sprays of small leaves, with a few dead twigs low on the trunk (the Limbo look). Shapes
are drawn white on an L-mode mask, at any size: the caller draws them big and reduces them
(smooth edges), then tints them.
"""
import glob
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

def lerp(a, b, t):
    return a + (b - a) * t


def mix(color_a, color_b, t):
    return tuple(int(round(lerp(x, y, t))) for x, y in zip(color_a, color_b))


def periodic_noise(rng, width, octaves):
    """A smooth line of `width` values in [-1, 1] whose end meets its start (sums of sines with
    whole numbers of periods across the width). `octaves`: (number of periods, weight) pairs."""
    x = np.arange(width) / width * 2.0 * math.pi
    line = np.zeros(width)
    total = 0.0
    for periods, weight in octaves:
        phase = rng.uniform(0, 2 * math.pi)
        line += weight * np.sin(periods * x + phase)
        total += weight
    return line / total


def tapered_segment(draw, x0, y0, x1, y1, w0, w1):
    angle = math.atan2(y1 - y0, x1 - x0)
    nx, ny = -math.sin(angle), math.cos(angle)
    points = [
        (x0 + nx * w0 / 2, y0 + ny * w0 / 2),
        (x1 + nx * w1 / 2, y1 + ny * w1 / 2),
        (x1 - nx * w1 / 2, y1 - ny * w1 / 2),
        (x0 - nx * w0 / 2, y0 - ny * w0 / 2),
    ]
    draw.polygon(points, fill=255)
    draw.ellipse((x1 - w1 / 2, y1 - w1 / 2, x1 + w1 / 2, y1 + w1 / 2), fill=255)


def branch(draw, rng, x, y, angle, length, width, depth, leafy, foliage=1.0):
    """One limb, drawn as a few bent segments, then its children."""
    steps = 4
    for _ in range(steps):
        angle += rng.normal(0, 0.12)
        nx = x + math.cos(angle) * length / steps
        ny = y + math.sin(angle) * length / steps
        next_width = width * 0.86
        tapered_segment(draw, x, y, nx, ny, width, next_width)
        x, y, width = nx, ny, next_width
    if depth == 0:
        if leafy:
            # A loose spray of small leaves rather than one round clump: light gets through.
            spread = length * 0.45
            leaves = rng.integers(14, 26)
            for _ in range(leaves if foliage == 1.0 else int(leaves * foliage)):
                r = rng.uniform(0.04, 0.11) * length * (1.0 if foliage == 1.0 else 1.3)
                cx = x + rng.normal(0, spread * 0.6)
                cy = y + rng.normal(0, spread * 0.35) + abs(rng.normal(0, spread * 0.25))
                tilt = rng.uniform(0, math.pi)
                points = [(cx + math.cos(tilt + k * math.pi / 3) * r * (1.6 if k % 3 == 0 else 0.7),
                           cy + math.sin(tilt + k * math.pi / 3) * r * (1.6 if k % 3 == 0 else 0.7))
                          for k in range(6)]
                draw.polygon(points, fill=255)
        return
    children = rng.integers(2, 4)
    for _ in range(children):
        spread = rng.uniform(0.35, 0.8) * (1 if rng.random() < 0.5 else -1)
        branch(draw, rng, x, y, angle + spread, length * rng.uniform(0.55, 0.75), width * 0.7,
               depth - 1, leafy, foliage)


def tree(draw, rng, x, ground, height, width, leafy, foliage=1.0, flare=True):
    """A whole tree standing on `ground` at `x`: a tall trunk, then a crown of branches. Without
    flare, no straight flare at its foot (draw `roots` there instead)."""
    lean = rng.normal(0, 0.05)
    angle = -math.pi / 2 + lean
    trunk_top = height * rng.uniform(0.45, 0.65)
    if flare:  # roots: a flare at the foot
        draw.polygon([(x - width * 1.6, ground + 4), (x - width / 2, ground - width * 1.2),
                      (x + width / 2, ground - width * 1.2), (x + width * 1.6, ground + 4)], fill=255)
    tx = x + math.cos(angle) * trunk_top
    ty = ground + math.sin(angle) * trunk_top
    tapered_segment(draw, x, ground, tx, ty, width, width * 0.7)
    for _ in range(rng.integers(2, 4)):
        side = rng.uniform(-0.9, 0.9)
        branch(draw, rng, tx, ty, angle + side, (height - trunk_top) * rng.uniform(0.5, 0.8),
               width * 0.6, 2, leafy, foliage)
    # A few dead twigs lower on the trunk: the Limbo look.
    for _ in range(rng.integers(0, 3)):
        t = rng.uniform(0.25, 0.9)
        bx = lerp(x, tx, t)
        by = lerp(ground, ty, t)
        side = math.pi / 2 * (1 if rng.random() < 0.5 else -1)
        branch(draw, rng, bx, by, angle + side * rng.uniform(0.5, 0.9), height * 0.12,
               width * 0.25, 0, False)


def conifer(draw, rng, x, ground, height, width, flare=True):
    """A fir standing on `ground` at `x`: a straight trunk under tiers of drooping boughs, wide
    at the bottom, narrow at the top, uneven, their lower edges ragged with needles."""
    top = ground - height
    tapered_segment(draw, x, ground + 4, x, top + height * 0.04, width, width * 0.2)
    y = ground - height * rng.uniform(0.2, 0.26)
    while y > top + height * 0.06:
        t = (ground - y) / height  # 0 at the foot, 1 at the top
        reach = height * 0.32 * (1 - t) ** 1.05 * rng.uniform(0.75, 1.15) + height * 0.025
        droop = height * 0.08 * (1 - t * 0.6) * rng.uniform(0.7, 1.3)
        thick = height * 0.035 * (1 - t * 0.5)
        for side in (-1, 1):
            spread = reach * rng.uniform(0.8, 1.1)
            points = [(x, y - thick)]
            steps = 14
            for step in range(1, steps + 1):  # the upper edge, out to the tip
                u = step / steps
                points.append((x + side * spread * u, y - thick * (1 - u) + droop * u ** 1.6))
            for step in range(steps, -1, -1):  # the ragged underside, back to the trunk
                u = step / steps
                tooth = rng.uniform(0.3, 1.0) * thick * 1.6 if step % 2 else 0
                points.append((x + side * spread * u + rng.normal(0, thick * 0.15),
                               y + droop * u ** 1.6 + thick * 0.4 + tooth))
            draw.polygon(points, fill=255)
        y -= height * rng.uniform(0.06, 0.09) * (1 - t * 0.4)
    if flare:
        draw.polygon([(x - width * 1.4, ground + 4), (x, ground - width * 2),
                      (x + width * 1.4, ground + 4)], fill=255)


def frond(draw, rng, x, y, angle, length, width):
    """A long leaf that arcs and droops, its leaflets hanging from it."""
    steps = 10
    bend = rng.uniform(0.12, 0.2) * (1 if math.cos(angle) >= 0 else -1)
    for step in range(steps):
        nx = x + math.cos(angle) * length / steps
        ny = y + math.sin(angle) * length / steps
        tapered_segment(draw, x, y, nx, ny, width, width * 0.85)
        reach = length * 0.22 * (1 - step / steps) ** 0.7 + length * 0.04
        for side in (-1, 1):
            for sub in (0.0, 0.5):  # two leaflets a step, a side
                bx = x + (nx - x) * sub
                by = y + (ny - y) * sub
                leaf = angle + side * 1.0 + 0.6 * (1 if math.cos(angle) >= 0 else -1)
                tapered_segment(draw, bx, by, bx + math.cos(leaf) * reach,
                                by + abs(math.sin(leaf)) * reach * 1.2, width * 0.9, 1)
        angle += bend
        x, y, width = nx, ny, width * 0.85


def palm(draw, rng, x, ground, height, width, flare=True):
    """A tree of fronds standing on `ground` at `x`: a slender trunk that curves, a crown of long
    leaves that fall all around."""
    lean = rng.normal(0, 0.12)
    angle = -math.pi / 2 + lean
    trunk = height * rng.uniform(0.62, 0.72)
    cx, cy, w = x, ground, width
    steps = 8
    for _ in range(steps):
        angle -= lean * 0.15
        nx = cx + math.cos(angle) * trunk / steps
        ny = cy + math.sin(angle) * trunk / steps
        tapered_segment(draw, cx, cy, nx, ny, w, w * 0.92)
        cx, cy, w = nx, ny, w * 0.92
    if flare:
        draw.polygon([(x - width * 1.4, ground + 4), (x, ground - width * 1.5),
                      (x + width * 1.4, ground + 4)], fill=255)
    count = int(rng.integers(10, 14))
    for index in range(count):
        out = -math.pi / 2 + (index / (count - 1) - 0.5) * math.pi * 1.75 + rng.normal(0, 0.12)
        frond(draw, rng, cx, cy, out, height * rng.uniform(0.3, 0.42), width * 0.8)


def roots(draw, rng, x, ground, width, depth):
    """The foot of a trunk `width` wide standing on `ground` at `x`, in place of a straight flare:
    its sides curve out as they come down, then roots crawl out of it along the ground and dive
    into it, thinner as they go, down to `depth` under the ground."""
    steps = 18
    reach, rise = width * 1.1, width * 1.5
    left, right = [], []
    for step in range(steps + 1):
        u = step / steps  # 0 where the trunk starts to widen, 1 on the ground
        out = width / 2 + reach * u ** 2.6
        left.append((x - out, ground - rise * (1 - u)))
        right.append((x + out, ground - rise * (1 - u)))
    draw.polygon(left + [(x - width / 2 - reach, ground + depth),
                         (x + width / 2 + reach, ground + depth)] + right[::-1], fill=255)
    for index in range(int(rng.integers(4, 7))):
        side = -1 if index % 2 == 0 else 1
        px = x + side * width * rng.uniform(0.15, 0.6)
        py = ground - width * rng.uniform(0.25, 0.75)
        slope = rng.uniform(-0.05, 0.2)  # along the ground first, then down into it
        angle = slope if side > 0 else math.pi - slope
        length, thick = width * rng.uniform(2.2, 4.2), width * rng.uniform(0.35, 0.55)
        for _ in range(6):
            angle += side * abs(rng.normal(0.11, 0.05))
            nx, ny = px + math.cos(angle) * length / 6, py + math.sin(angle) * length / 6
            tapered_segment(draw, px, py, nx, ny, thick, thick * 0.78)
            px, py, thick = nx, ny, thick * 0.78
            if py > ground + depth:
                break


def tinted(mask, color, opacity=1.0):
    """An RGBA picture of `color`, as opaque as the grey `mask` (L mode) says."""
    picture = Image.new("RGBA", mask.size, color + (0,))
    alpha = mask if opacity >= 1.0 else mask.point(lambda v: int(v * opacity))
    picture.putalpha(alpha)
    return picture



def reduce(mask, size):
    return mask.resize(size, Image.LANCZOS)



def forest_band(seed, width, height, ground_level, hill, trees, tree_height, trunk, leafy,
                grass, supersample=2):
    """The mask of a band of forest that repeats sideways: hills, trees and grass, all one shape.
    Drawn `supersample` times bigger and reduced."""
    rng = np.random.default_rng(seed)
    big_w, big_h = width * supersample, height * supersample
    mask = Image.new("L", (big_w, big_h), 0)
    draw = ImageDraw.Draw(mask)
    line = periodic_noise(rng, big_w, [(1, 1.0), (3, 0.5), (7, 0.25), (17, 0.1)])
    ground = ground_level * supersample + line * hill * supersample
    draw.polygon([(0, big_h)] + [(x, ground[x]) for x in range(0, big_w, 4)] +
                 [(big_w - 1, ground[-1]), (big_w, big_h)], fill=255)
    for _ in range(trees):
        x = rng.uniform(0, big_w)
        h = tree_height * supersample * rng.uniform(0.7, 1.2)
        w = trunk * supersample * rng.uniform(0.7, 1.3)
        for shift in (-big_w, 0, big_w):  # seamless: the parts that stick out come back
            sub = np.random.default_rng(int(x * 1000) + seed)
            g = ground[int(x) % big_w] + 6 * supersample
            GROWERS["leafy" if leafy else "bare"](draw, sub, x + shift, g, h, w)
    if grass:
        for x in range(0, big_w, 3):
            if rng.random() < 0.55:
                g = ground[x] + 2
                blade = rng.uniform(4, grass) * supersample
                lean = rng.normal(0, blade * 0.35)
                for shift in (-big_w, 0, big_w):
                    draw.polygon([(x + shift - 2, g), (x + shift + lean, g - blade),
                                  (x + shift + 2, g)], fill=255)
    return reduce(mask, (width, height))



def glow_picture():
    """A round soft light, white: tinted by the Sprite and added (additive) to what is under it.
    The setting sun, a lantern, the spirit, a firefly."""
    size = 256
    y, x = np.mgrid[0:size, 0:size]
    r = np.hypot(x - size / 2 + 0.5, y - size / 2 + 0.5) / (size / 2)
    core = np.clip(1 - r, 0, 1)
    light = core ** 2.2 * 0.85 + np.exp(-(r * 6) ** 2) * 0.15 * 1.0
    alpha = np.clip(light, 0, 1) * 255
    picture = np.zeros((size, size, 4), dtype=np.uint8)
    picture[..., :3] = 255
    picture[..., 3] = alpha.astype(np.uint8)
    return Image.fromarray(picture, "RGBA")



def ray_picture():
    """A shaft of light: soft across, fading towards its end. Turned (transform2d.Rotation) and
    added on top of the scene."""
    width, height = 128, 1024
    y, x = np.mgrid[0:height, 0:width]
    across = np.exp(-((x - width / 2 + 0.5) / (width * 0.22)) ** 2)
    along = np.clip(1 - y / height, 0, 1) ** 1.5 * np.clip(y / (height * 0.08), 0, 1)
    alpha = across * along * 255
    picture = np.zeros((height, width, 4), dtype=np.uint8)
    picture[..., :3] = 255
    picture[..., 3] = alpha.astype(np.uint8)
    return Image.fromarray(picture, "RGBA")



def mist_picture(seed, width, height, density):
    """A band of fog that repeats sideways: soft at the top and bottom, uneven along."""
    rng = np.random.default_rng(seed)
    along = periodic_noise(rng, width, [(2, 1.0), (5, 0.6), (11, 0.3), (23, 0.15)])
    y = np.arange(height)[:, None] / (height - 1)
    across = np.exp(-((y - 0.5) / 0.22) ** 2)
    thickness = 0.55 + 0.45 * along[None, :]
    alpha = np.clip(across * thickness * density, 0, 1) * 255
    picture = np.zeros((height, width, 4), dtype=np.uint8)
    picture[..., :3] = 255
    picture[..., 3] = alpha.astype(np.uint8)
    return Image.fromarray(picture, "RGBA")


def foreground_mask(seed, width, height, supersample=2, pad=0, leafy=True, grass=True):
    """What hangs and grows between the camera and the hero: branches from the top, tall grass
    and ferns at the bottom. Black, blurred a little (too close to be in focus). A band that
    repeats sideways, with an empty middle. A mask: the caller tints it. With pad, the picture
    goes that much past the view up and down: the branches hang from that much higher (a stem
    down to where they start) and the grass grows from that much lower. Without grass, only the
    branches."""
    rng = np.random.default_rng(seed)
    big_w, big_h = width * supersample, height * supersample
    mask = Image.new("L", (big_w, big_h), 0)
    draw = ImageDraw.Draw(mask)
    for _ in range(5):  # branches that hang from above the view
        x = rng.uniform(0, big_w)
        reach = rng.uniform(140, 260) * supersample
        for shift in (-big_w, 0, big_w):
            sub = np.random.default_rng(int(x) + 7)
            start = -20 + pad * supersample
            if pad:
                tapered_segment(draw, x + shift, -20, x + shift, start, 22 * supersample,
                                18 * supersample)
            branch(draw, sub, x + shift, start, math.pi / 2 + sub.normal(0, 0.4), reach,
                   18 * supersample, 2, leafy)
    for _ in range(9):  # clumps of tall grass at the bottom
        x = rng.uniform(0, big_w)
        for blade in range(40):
            sub = np.random.default_rng(int(x) * 50 + blade)
            bx = x + sub.normal(0, 40 * supersample)
            grown = sub.uniform(60, 170) * supersample
            lean = sub.normal(0, grown * 0.35)
            tall = grown + pad * supersample
            for shift in (-big_w, 0, big_w) if grass else ():
                draw.polygon([(bx + shift - 5, big_h + 4), (bx + shift + lean, big_h - tall),
                              (bx + shift + 5, big_h + 4)], fill=255)
    return reduce(mask, (width, height)).filter(ImageFilter.GaussianBlur(2.5))


def leaf_frames(size, supersample, colour):
    """Four falling leaves (pointed ovals with a short stalk, at four angles), `size` pixels
    square, tinted `colour`: the frames of a particle."""
    frames = []
    for index, angle in enumerate([0.3, 1.4, 2.4, 3.6]):
        s = supersample
        big = size * s
        mask = Image.new("L", (big, big), 0)
        draw = ImageDraw.Draw(mask)
        c = big / 2
        length = big * (0.42 - 0.03 * index)
        width = length * 0.42
        # A pointed oval along `angle`, with a short stalk.
        points = []
        for step in range(33):
            t = step / 32 * 2 * math.pi
            along = math.cos(t) * length / 2
            across = math.sin(t) * width / 2 * (1 - 0.35 * math.cos(t))
            points.append((c + along * math.cos(angle) - across * math.sin(angle),
                           c + along * math.sin(angle) + across * math.cos(angle)))
        draw.polygon(points, fill=255)
        tip = (c - length / 2 * math.cos(angle), c - length / 2 * math.sin(angle))
        draw.line([tip, (tip[0] - length * 0.18 * math.cos(angle),
                         tip[1] - length * 0.18 * math.sin(angle))], fill=255, width=s)
        frames.append(tinted(reduce(mask, (size, size)), colour))
    return frames


def spire(draw, rng, x, ground, height, width):
    """A needle of rock (a stalagmite, a hoodoo): wide at its foot, its sides bending slowly and
    a few notches (not the ragged steps of a fir); its foot sunk into the ground, so that no flat
    edge shows where the ground slopes."""
    steps = 40
    phases = rng.uniform(0, 2 * math.pi, 4)
    lean = rng.normal(0, width * 0.12)  # its tip a little to one side
    notches = [(rng.uniform(0.15, 0.85), rng.choice((-1, 1))) for _ in range(2)]
    left, right = [], []
    for step in range(steps + 1):
        t = step / steps
        half = width / 2 * (1 - t) ** 0.9 + width * 0.02
        middle = x + lean * t * t
        bend = width * 0.06 * (math.sin(t * 5.0 + phases[0]) + 0.5 * math.sin(t * 11.0 + phases[1]))
        cut = sum(width * 0.12 * max(0.0, 1 - abs(t - at) * 18) for at, side in notches
                  if side < 0)
        cut_r = sum(width * 0.12 * max(0.0, 1 - abs(t - at) * 18) for at, side in notches
                    if side > 0)
        y = ground - height * t
        left.append((middle - half + bend + cut, y))
        right.append((middle + half + bend * 0.6 - cut_r, y))
    foot = ground + max(12.0, width * 0.6)
    draw.polygon([(left[0][0], foot)] + left + right[::-1] + [(right[0][0], foot)], fill=255)


def boulder(draw, rng, x, ground, height, width):
    """A heap of round stones on the ground."""
    for _ in range(int(rng.integers(2, 5))):
        r = rng.uniform(0.35, 0.6) * width / 2
        cx = x + rng.uniform(-width / 3, width / 3)
        cy = ground - r * rng.uniform(0.3, 0.9) * height / width * 2
        draw.ellipse((cx - r, cy - r * height / width * 1.6, cx + r, ground + 4), fill=255)


def cone(draw, rng, x, ground, height, width):
    """A volcano: a steep cone, its top cut by a crater; its foot goes on down its slope, sunk
    into the ground, so that no flat edge shows where the ground under it is lower."""
    top = ground - height
    crater = width * 0.12
    sink = max(12.0, height * 0.4)
    spread = sink * (width / 2 - crater) / height  # its sides go on at their slope
    points = [(x - width / 2 - spread, ground + sink), (x - width / 2, ground)]
    for step in range(1, 10):
        t = step / 10
        points.append((x - width / 2 + (width / 2 - crater) * t ** 0.7 + rng.normal(0, 3),
                       ground - height * t))
    points += [(x - crater, top), (x - crater * 0.4, top + height * 0.04),
               (x + crater * 0.4, top + height * 0.04), (x + crater, top)]
    for step in range(9, 0, -1):
        t = step / 10
        points.append((x + width / 2 - (width / 2 - crater) * t ** 0.7 + rng.normal(0, 3),
                       ground - height * t))
    points += [(x + width / 2, ground), (x + width / 2 + spread, ground + sink)]
    draw.polygon(points, fill=255)


def reeds(draw, rng, x, ground, height, width):
    """A clump of tall reeds and grasses, some with a seed head."""
    for _ in range(int(rng.integers(10, 18))):
        bx = x + rng.normal(0, width / 4)
        tall = height * rng.uniform(0.5, 1.0)
        lean = rng.normal(0, tall * 0.12)
        draw.polygon([(bx - width * 0.025, ground + 4), (bx + lean, ground - tall),
                      (bx + width * 0.025, ground + 4)], fill=255)
        if rng.random() < 0.35:
            draw.ellipse((bx + lean - width * 0.03, ground - tall - height * 0.05,
                          bx + lean + width * 0.03, ground - tall + height * 0.08), fill=255)


def shards(draw, rng, x, ground, height, width):
    """A cluster of crystals: long shards leaning out from one foot."""
    for _ in range(int(rng.integers(4, 7))):
        angle = -math.pi / 2 + rng.normal(0, 0.45)
        tall = height * rng.uniform(0.45, 1.0)
        thick = width * rng.uniform(0.08, 0.16)
        tx, ty = x + math.cos(angle) * tall, ground + math.sin(angle) * tall
        nx, ny = -math.sin(angle) * thick, math.cos(angle) * thick
        draw.polygon([(x + nx, ground + ny + 4), (tx + nx * 0.6, ty + ny * 0.6), (tx, ty - 2),
                      (tx - nx * 0.6, ty - ny * 0.6), (x - nx, ground - ny + 4)], fill=255)


def headframe(draw, rng, x, ground, height, width):
    """The tower over a mine shaft: two legs, braces, a wheel on top."""
    top = ground - height
    for side in (-1, 1):
        tapered_segment(draw, x + side * width / 2, ground + 4, x + side * width * 0.15,
                        top + height * 0.1, width * 0.06, width * 0.04)
    for t in (0.25, 0.5, 0.75):
        y = lerp(ground, top + height * 0.1, t)
        half = lerp(width / 2, width * 0.15, t)
        tapered_segment(draw, x - half, y, x + half, y, width * 0.03, width * 0.03)
        tapered_segment(draw, x - half, y, x + half * 0.8, y - height * 0.22, width * 0.02,
                        width * 0.02)
    r = width * 0.22
    draw.ellipse((x - r, top - r * 0.6, x + r, top + r * 1.4), outline=255,
                 width=max(2, int(width * 0.04)))


GROWERS = {
    "leafy": lambda d, r, x, g, h, w: tree(d, r, x, g, h, w, True),
    "bare": lambda d, r, x, g, h, w: tree(d, r, x, g, h, w, False),
    "conifer": conifer, "palm": palm, "spire": spire, "boulder": boulder, "cone": cone,
    "reeds": reeds, "shards": shards, "headframe": headframe,
}


# Trees grown elsewhere and kept as silhouettes (white on black, trimmed, the foot at the bottom
# middle), by kind of GROWERS: <directory>/<name>_<n>.png. A game that has some uses them
# (use_baked) instead of drawing its trees here.
BAKED_NAMES = {"leafy": "canopy", "bare": "dead", "conifer": "pines", "palm": "fronds"}


def baked_grower(masks, fallback):
    """A grower that stands one of the silhouettes given (picked from the seed, turned half the
    time) height tall on the ground at x, lighter of it and what is drawn there."""
    def grow(draw, rng, x, ground, height, width):
        if not masks:
            fallback(draw, rng, x, ground, height, width)
            return
        mask = masks[int(rng.integers(0, len(masks)))]
        if rng.random() < 0.5:
            mask = mask.transpose(Image.FLIP_LEFT_RIGHT)
        h = max(1, round(height))
        w = max(1, round(mask.width * h / mask.height))
        piece = mask.resize((w, h), Image.LANCZOS)
        target = draw._image  # (the picture this draw paints)
        left, top = round(x - w / 2), round(ground - h)
        box = (max(left, 0), max(top, 0), min(left + w, target.width), min(top + h, target.height))
        if box[2] <= box[0] or box[3] <= box[1]:
            return
        part = piece.crop((box[0] - left, box[1] - top, box[2] - left, box[3] - top))
        from PIL import ImageChops
        target.paste(ImageChops.lighter(target.crop(box), part), box[:2])
    return grow


def use_baked(directory):
    """Its trees from now on are the silhouettes of `directory` (those it has)."""
    for kind, name in BAKED_NAMES.items():
        paths = sorted(glob.glob(os.path.join(directory, f"{name}_*.png")))
        masks = [Image.open(path).convert("L") for path in paths]
        if masks:
            GROWERS[kind] = baked_grower(masks, GROWERS[kind])


def band(seed, width, height, ground_level, hill, things, supersample=2, sharp=0.0, grass=0):
    """The mask of a band of land that repeats sideways: a ground line that rises and falls by
    hill (with sharp, peaks rather than round hills), and things standing on it: (kind of
    GROWERS, how many, how tall, how wide). All one shape, drawn big and reduced."""
    rng = np.random.default_rng(seed)
    big_w, big_h = width * supersample, height * supersample
    mask = Image.new("L", (big_w, big_h), 0)
    draw = ImageDraw.Draw(mask)
    line = periodic_noise(rng, big_w, [(1, 1.0), (3, 0.5), (7, 0.25), (17, 0.1)])
    if sharp > 0:
        peaks = 1 - np.abs(periodic_noise(rng, big_w, [(4, 1.0), (9, 0.4), (23, 0.15)]))
        line = line * (1 - sharp) - peaks * sharp * 1.6
    ground = ground_level * supersample + line * hill * supersample
    draw.polygon([(0, big_h)] + [(x, ground[x]) for x in range(0, big_w, 4)] +
                 [(big_w - 1, ground[-1]), (big_w, big_h)], fill=255)
    for kind, count, tall, wide in things:
        for _ in range(count):
            x = rng.uniform(0, big_w)
            h = tall * supersample * rng.uniform(0.7, 1.2)
            w = wide * supersample * rng.uniform(0.7, 1.3)
            for shift in (-big_w, 0, big_w):  # seamless: the parts that stick out come back
                sub = np.random.default_rng(int(x * 1000) + seed)
                g = ground[int(x) % big_w] + 6 * supersample
                GROWERS[kind](draw, sub, x + shift, g, h, w)
    if grass:
        for x in range(0, big_w, 3):
            if rng.random() < 0.55:
                g = ground[x] + 2
                blade = rng.uniform(4, grass) * supersample
                lean = rng.normal(0, blade * 0.35)
                for shift in (-big_w, 0, big_w):
                    draw.polygon([(x + shift - 2, g), (x + shift + lean, g - blade),
                                  (x + shift + 2, g)], fill=255)
    return reduce(mask, (width, height))
