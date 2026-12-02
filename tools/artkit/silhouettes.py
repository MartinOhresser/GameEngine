"""Silhouettes drawn from a seed (numpy and Pillow), shared by the games' make_assets.py.

The drawing of Lueur (ADR 0015): trees whose trunk leans and tapers, whose branches split and
end in sprays of small leaves, with a few dead twigs low on the trunk (the Limbo look). Shapes
are drawn white on an L-mode mask, at any size: the caller draws them big and reduces them
(smooth edges), then tints them.
"""
import math

import numpy as np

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


def tree(draw, rng, x, ground, height, width, leafy, foliage=1.0):
    """A whole tree standing on `ground` at `x`: a tall trunk, then a crown of branches."""
    lean = rng.normal(0, 0.05)
    angle = -math.pi / 2 + lean
    trunk_top = height * rng.uniform(0.45, 0.65)
    # Roots: a flare at the foot.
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


def conifer(draw, rng, x, ground, height, width):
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
    draw.polygon([(x - width * 1.4, ground + 4), (x, ground - width * 2), (x + width * 1.4,
                                                                         ground + 4)], fill=255)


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


def palm(draw, rng, x, ground, height, width):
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
    draw.polygon([(x - width * 1.4, ground + 4), (x, ground - width * 1.5), (x + width * 1.4,
                                                                          ground + 4)], fill=255)
    count = int(rng.integers(10, 14))
    for index in range(count):
        out = -math.pi / 2 + (index / (count - 1) - 0.5) * math.pi * 1.75 + rng.normal(0, 0.12)
        frond(draw, rng, cx, cy, out, height * rng.uniform(0.3, 0.42), width * 0.8)
