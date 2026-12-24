"""The shore of age 0: the rock pools, where the first meal is gathered. See docs/adr/0020-modeles-generes.md."""

from __future__ import annotations

import math

import numpy as np

from common import M, PIERRE_SOMBRE, T, TAU, Model, kit, merge, pieces

TAGS = ("age0",)

FOND = M("fond_flaque", 0x8C7B5E, 0.8)
ALGUE = M("algue", 0x6E8F3E, 0.6, double_sided=True)
BALANE = M("balane", 0xE6DECB, 0.8)
EAU_FLAQUE = M("eau_flaque", 0x7CC4C4, 0.04)


def around(k, sides, radius, height):
    a = TAU * k / sides
    return radius * math.cos(a), height, -radius * math.sin(a)


@kit.model("flaque", variants=3, ground=0.3, tags=TAGS + ("pierre",))
def flaque(v):
    """A hollow in a shelf of dark rock, that the tide leaves full: 2.4 m across, low enough to step over. What fills
    it is flaque_eau, at the same place: drawn apart, one sees through it."""
    g = v.gen
    sides = 17
    turn = np.arange(sides) * TAU / sides
    wide = 1 + 0.12 * np.sin(turn * 2 + g.uniform(0, TAU)) + 0.07 * np.sin(turn * 3 + g.uniform(0, TAU)) + g.uniform(-0.05, 0.05, sides)
    lip = 0.23 + 0.05 * np.sin(turn * 2 + g.uniform(0, TAU)) + g.uniform(-0.03, 0.08, sides)
    # (radius, height) of the rock, from under the sand up to its lip and down into the hollow
    rings = [[around(k, sides, r * wide[k] * g.uniform(0.96, 1.04), y if y < 0.1 else lip[k] * y / 0.22) for k in range(sides)]
             for r, y in ((1.3, -0.25), (1.24, 0.02), (1.1, 0.17), (1.0, 0.22), (0.86, 0.19), (0.76, 0.06), (0.6, 0.035))]
    m = Model("flaque")
    m.add(pieces.loft([np.array(ring) for ring in rings], True, True).shaded(g, 0.2), PIERRE_SOMBRE)
    m.add(pieces.cylinder(0.7, 0.02, sides).moved(0, 0.022, 0).shaded(g, 0.1), FOND)
    # Stones of the same rock around it: it is a shelf that comes out of the sand, not a basin.
    for a in turn[0] + g.uniform(0, TAU) + np.array((0.0, 0.9, 2.6, 4.1)) + g.uniform(-0.3, 0.3, 4):
        size = g.uniform((0.5, 0.2, 0.4), (0.95, 0.34, 0.6))
        k = int(a % TAU / TAU * sides)
        m.add(pieces.rock(size, g, points=16, flat=0.3, sink=0.1).at(
            T.translate(1.28 * wide[k] * math.cos(a), 0, -1.28 * wide[k] * math.sin(a)), T.rotate_y(a + TAU / 4)).shaded(g, 0.2), PIERRE_SOMBRE)
    weeds, specks = [], []
    for _ in range(9):
        a, r = g.uniform(0, TAU), g.uniform(0.6, 0.74)
        weeds.append(pieces.blade(g.uniform(0.09, 0.16), 0.035, 0.5).at(
            T.translate(r * math.cos(a), 0.05, r * math.sin(a)), T.rotate_y(g.uniform(0, TAU))))
    for _ in range(16):
        k = int(g.integers(sides))
        x, y, z = around(k, sides, wide[k] * g.uniform(0.95, 1.05), lip[k] - 0.012)
        specks.append(pieces.cone(g.uniform(0.012, 0.022), 0.03, 5).moved(x, y, z))
    m.add(merge(*weeds), ALGUE)
    m.add(merge(*specks), BALANE)
    return m


@kit.model("flaque_eau", tags=TAGS)
def flaque_eau(v):
    """The water of a flaque, still: to be drawn with some opacity, 0.15 m over the foot of the rock."""
    return Model("flaque_eau").add(pieces.cylinder(0.94, 0.01, 17), EAU_FLAQUE)
