"""Age 0: the hand that carries. The open hands of games/gestes3d are cupped round a pebble: the thumb and
the fingers come up through anything larger (docs/ilot/AGE0_RESSOURCES.md: no finger goes through what one
holds). This one lies nearly flat, its thumb low and wide, and nothing of it rises above the point where
things are laid, so whatever stands on its origin rests on it, on either hand."""

from __future__ import annotations

import numpy as np

from common import PEAU, PLAYER_SKIN, SKINS, VETEMENT, Model, T, kit, lin, merge, pieces

TAGS = ("age0",)

REST = 0.012       # the height of socket_palm: the top of the finger tips and of the thumb


def carrying_hand(gen, side: int) -> list:
    """A hand held out, palm up and nearly flat: the right one with side 1, the left one with -1. The middle
    of the palm is at the origin, the fingers go towards -z, the forearm back and down."""
    flesh = [pieces.icosphere(1.0, 1).at(T.scale(0.043, 0.018, 0.052)).at(T.translate(0, -0.014, 0.004)),
             # the ball of the thumb, and the edge of the hand across from it
             pieces.icosphere(1.0, 1).at(T.scale(0.022, 0.016, 0.034)).at(T.translate(side * 0.031, -0.012, 0.018)),
             pieces.icosphere(1.0, 1).at(T.scale(0.014, 0.014, 0.036)).at(T.translate(-side * 0.032, -0.011, 0.012))]
    for k in range(4):
        x, long = side * (0.0295 - k * 0.0195), (0.92, 1.0, 0.95, 0.8)[k]
        path = [(x, -0.016, -0.03), (x * 1.05, -0.012, -0.03 - 0.036 * long), (x * 1.08, -0.007, -0.03 - 0.066 * long),
                (x * 1.1, -0.002, -0.03 - 0.084 * long), (x * 1.11, 0.004, -0.03 - 0.094 * long)]
        flesh.append(pieces.sweep(path, [0.0113 * f for f in (1.1, 1.05, 1.0, 0.9, 0.7)], sides=6))
    thumb = [(0.03, -0.013, 0.03), (0.056, -0.012, 0.01), (0.074, -0.008, -0.012), (0.082, 0.001, -0.03)]
    flesh.append(pieces.sweep([(side * x, y, z) for x, y, z in thumb], (0.019, 0.0155, 0.0125, 0.009), sides=6))
    wrist, way = np.array((0.0, -0.019, 0.042)), np.array((side * 0.3, -0.42, 0.86))
    way /= np.linalg.norm(way)
    flesh.append(pieces.sweep([wrist - way * 0.015, wrist + way * 0.07, wrist + way * 0.27], (0.027, 0.03, 0.044),
                              sides=9, scale_xy=(1.0, 0.82)))
    cuff = [wrist + way * d for d in (0.19, 0.3, 0.46)]
    arm = merge(pieces.sweep(cuff, (0.052, 0.058, 0.068), sides=9, scale_xy=(1.0, 0.85)),
                pieces.sweep([cuff[0] - way * 0.012, cuff[0] + way * 0.022], 0.058, sides=9, scale_xy=(1.0, 0.85)))
    return [(merge(*flesh).painted(lin(SKINS[PLAYER_SKIN])).shaded(gen, 0.05), PEAU),
            (arm.painted(lin(0xD8CCB0)).shaded(gen, 0.09), VETEMENT)]


@kit.model("main_porte", variants=2, ground=None, seed=7601, tags=TAGS + ("outil", "vue_fps"))
def main_porte(v):
    """A hand that carries, palm up: a the right one, b the left one. What it holds stands on it
    (socket_palm), or lies across it (socket_across, its length from side to side)."""
    m = Model("main_porte")
    for mesh, material in carrying_hand(v.gen, 1 if v.index == 0 else -1):
        m.child("hand").add(mesh, material)
    m.socket("palm", T.translate(0, REST, -0.012))
    m.socket("across", T.translate(0, REST, -0.02), T.rotate_y(np.pi / 2))
    m.socket("grip", T.translate(0, REST, -0.012))      # where the hand holds, as for all that is held in view
    return m
