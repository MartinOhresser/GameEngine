"""What lives in lueur, drawn: the child, the spirit and its veil, the shades, the Night."""
import math

import numpy as np
from PIL import Image

from art_tools import INK, Sketch, field, save, stack

CELL = 128
SCARF = (58, 92, 122)  # the one colour the child wears: blue, as the light he follows


def child(legs, arms, bob, lean, wind, up=0.0):
    """One picture of the child: a pointed hood, a short cape that ends in the wind, two pale eyes.
    legs and arms: the angles (upper, lower) of the near and the far limb, from straight down,
    forward positive. bob: how much he is lifted; wind: how far behind him the cape flies; up: how
    much it lifts (falling)."""
    body, scarf, eyes = Sketch(CELL, CELL), Sketch(CELL, CELL), Sketch(CELL, CELL)
    feet = CELL - 6
    cx = CELL / 2 - 2
    hip = feet - 34 - bob
    shoulder = hip - 25

    def limb(x, y, upper, lower, first, second, width):
        kx, ky = x + math.sin(upper) * first, y + math.cos(upper) * first
        fx = kx + math.sin(upper + lower) * second
        fy = ky + math.cos(upper + lower) * second
        body.stem(x, y, kx, ky, width, width * 0.85, steps=3)
        body.stem(kx, ky, fx, fy, width * 0.85, width * 0.7, steps=3)
        return fx, fy
    for upper, lower in legs:
        fx, fy = limb(cx, hip, upper, lower, 17, 17, 7)
        body.disc(fx + 2, min(fy, feet - 2), 4.5, 2.6)
    tx = cx + lean
    for upper, lower in arms:
        limb(tx, shoulder + 5, upper, -abs(lower), 13, 12, 4.6)
    # The cape: narrow at the shoulders, its hem torn in three points, flying back.
    hem = hip + 6 - up * 18
    back = tx - 13 - wind * 15
    body.shape([(tx - 5, shoulder - 3), (tx + 6, shoulder - 2), (tx + 10, hip - 2),
                (tx + 5, hem - 3), (tx + 1, hem + 3), (tx - 5, hem - 4), (tx - 9 - wind * 6, hem + 2),
                (back + 4, hem - 7 - up * 6), (back, hem - 3 - up * 10),
                (tx - 10 - wind * 3, shoulder + 12)])
    # The hood: round over the face, its point bent back.
    hx, hy = tx + 3, shoulder - 14
    body.disc(hx, hy, 13.5, 14)
    body.shape([(hx - 12, hy + 4), (hx - 17 - wind * 5, hy - 10 - up * 8),
                (hx - 26 - wind * 9, hy - 15 - up * 12 + wind * 4), (hx - 10, hy - 16),
                (hx + 3, hy - 14)])
    body.shape([(hx - 11, hy + 6), (tx - 8, shoulder + 2), (tx + 8, shoulder + 2), (hx + 9, hy + 8)])
    # A strip of cloth round his neck.
    scarf.stem(tx - 8, shoulder - 1, tx + 9, shoulder, 4.2, 3.6, bend=2, steps=5)
    scarf.stem(tx - 7, shoulder, tx - 20 - wind * 13, shoulder + 11 - wind * 12 - up * 16, 4,
               1.6, bend=3 - wind * 5, steps=7)
    for ex in (hx + 4, hx + 10):
        eyes.disc(ex, hy + 1, 1.9, 2.3)
    return stack(body.done(INK), scarf.done(SCARF), eyes.done((238, 240, 226)))


def hero():
    """Cells 0-7: standing (breathing); 8-19: running; 20: going up; 21: coming down; 22-25:
    gliding, his arms up to the veil."""
    frames = []
    for i in range(8):
        t = i / 8 * 2 * math.pi
        frames.append(child([(0.16, -0.06), (-0.14, 0.1)], [(0.14, 0.2), (-0.1, 0.2)],
                            math.sin(t) * 0.9, 0, 0.08 + 0.08 * math.sin(t)))
    for i in range(12):
        t = i / 12 * 2 * math.pi
        swing = math.sin(t)
        near = (swing * 0.8, -max(0.0, -math.cos(t)) * 1.15)
        far = (-swing * 0.8, -max(0.0, math.cos(t)) * 1.15)
        frames.append(child([near, far], [(-swing * 0.9, 0.7), (swing * 0.9, 0.7)],
                            abs(math.cos(t)) * 3, 4, 0.75 + 0.2 * math.sin(2 * t)))
    frames.append(child([(0.75, -1.3), (-0.25, -0.8)], [(-0.9, 0.4), (1.2, 0.5)], 5, 3, 0.4))
    frames.append(child([(0.35, -0.4), (-0.2, -0.6)], [(-2.0, 0.2), (2.1, 0.3)], 2, 1, 0.3, 0.8))
    for i in range(4):
        t = i / 4 * 2 * math.pi
        frames.append(child([(0.25 + 0.12 * math.sin(t), -0.5), (-0.05 + 0.1 * math.cos(t), -0.7)],
                            [(2.75, 0.1), (3.3, 0.1)], 4, 2, 0.5 + 0.2 * math.sin(t), 0.5))
    save(frames, "hero")


# The spirit: a small being of light that floats after the hero. A white core in a blue halo, with
# a few motes turning around it; it breathes (the halo swells and shrinks) over its cells. It is a
# picture with its own colours, drawn over what is behind it: light added to the pale fog would
# be lost in it.
SPIRIT = 64
SPIRIT_FRAMES = 8


def spirit():
    frames = []
    size = SPIRIT
    y, x = np.mgrid[0:size, 0:size]
    c = size / 2 - 0.5
    for index in range(SPIRIT_FRAMES):
        t = index / SPIRIT_FRAMES * 2 * math.pi
        breath = 1 + 0.12 * math.sin(t)
        r = np.hypot(x - c, y - c) / (size / 2)
        halo = np.clip(1 - r / (0.95 * breath), 0, 1) ** 1.8 * 0.85
        core = np.exp(-(r / (0.16 * breath)) ** 2)
        light = halo + core
        whiteness = core.copy()
        # Three motes on a slow circle, a third of a turn apart.
        for mote in range(3):
            angle = t / 3 + mote * 2 * math.pi / 3
            mx = c + math.cos(angle) * size * 0.27
            my = c + math.sin(angle) * size * 0.2
            mote_light = np.exp(-(np.hypot(x - mx, y - my) / 2.2) ** 2)
            light += mote_light
            whiteness += mote_light
        alpha = np.clip(light, 0, 1) * 255
        whiteness = np.clip(whiteness, 0, 1)[..., None]
        blue = np.array([70, 150, 255], dtype=float)
        picture = np.zeros((size, size, 4), dtype=np.uint8)
        picture[..., :3] = (blue + (255 - blue) * whiteness).astype(np.uint8)
        picture[..., 3] = alpha.astype(np.uint8)
        frames.append(Image.fromarray(picture, "RGBA"))
    save(frames, "spirit")


def veil():
    """The spirit spread over him like a sail of light: an arch, its folds, two threads down."""
    width, height = 192, 112
    y, x = np.mgrid[0:height, 0:width].astype(float)
    frames = []
    for index in range(4):
        t = index / 4 * 2 * math.pi
        u = (x - width / 2) / (width * 0.46)
        ripple = 3.5 * np.sin(u * 6 + t)
        crown = 14 + 46 * u ** 2 + ripple * np.abs(u)
        hem = 50 + 26 * u ** 2 + 5 * np.sin(u * 9 + t)
        inside = np.clip((y - crown) / 3, 0, 1) * np.clip((hem - y) / 14, 0, 1) * (np.abs(u) < 1)
        edge = np.exp(-((y - crown) / 2.6) ** 2) * (np.abs(u) < 1)
        folds = 0.6 + 0.4 * np.cos(u * 14 + 0.6 * np.sin(t))
        light = inside * 0.5 * folds + edge * 0.95
        for side in (-1, 1):  # the threads he holds
            sx, sy = width / 2 + side * width * 0.4, 54.0
            ex, ey = width / 2 + side * 5, 108.0
            along = np.clip(((x - sx) * (ex - sx) + (y - sy) * (ey - sy))
                            / ((ex - sx) ** 2 + (ey - sy) ** 2), 0, 1)
            far = np.hypot(x - sx - along * (ex - sx), y - sy - along * (ey - sy))
            light += np.exp(-(far / 1.1) ** 2) * 0.6
        white = np.clip(edge, 0, 1)[..., None]
        blue = np.array([118, 184, 255], dtype=float)
        picture = np.zeros((height, width, 4), dtype=np.uint8)
        picture[..., :3] = blue + (255 - blue) * white
        picture[..., 3] = np.clip(light, 0, 1) * 255
        frames.append(Image.fromarray(picture, "RGBA"))
    save(frames, "veil")


def shade():
    """A shade: a bent shape of smoke on too many thin legs, two eyes like pale slits; it ripples
    from a cell to the next."""
    width, height = 192, 160
    frames = []
    for index in range(8):
        t = index / 8 * 2 * math.pi
        body, eyes = Sketch(width, height), Sketch(width, height)
        ground = height - 10
        for leg in range(6):
            phase = t + leg * math.pi / 3
            foot = 62 + leg * 13 + 9 * math.sin(phase)
            lift = max(0.0, math.cos(phase)) * 9
            body.stem(78 + leg * 7, 92, foot, ground - lift, 5, 1.6,
                      bend=7 * (1 if leg < 3 else -1), steps=8)
        for lump in range(9):  # the back, humped
            u = lump / 8
            body.disc(60 + u * 72, 84 - 30 * math.sin(u * math.pi) + 3 * math.sin(t + lump),
                      17 + 10 * math.sin(u * math.pi), 20 + 6 * math.sin(u * math.pi))
        for wisp in range(7):  # smoke that rises off it
            u = wisp / 6
            sway = 10 * math.sin(t + wisp * 1.7)
            x = 56 + u * 70
            body.stem(x, 66 - 20 * math.sin(u * math.pi), x - 16 + sway,
                      30 - 18 * math.sin(u * math.pi) + 5 * math.cos(t + wisp), 11, 0.8,
                      bend=sway / 2)
        body.disc(136, 82, 16, 14)  # the head, low, forward
        body.stem(146, 86, 160, 92 + 2 * math.sin(t), 9, 2)
        blink = 0.25 if index == 6 else 1
        eyes.shape([(134, 78), (142, 75 - 1.5 * blink), (146, 79), (140, 80.5 + blink)])
        eyes.shape([(149, 80), (154, 78 - blink), (157, 81), (153, 82 + blink)])
        glow = eyes.done((214, 228, 255), blur=3)
        frames.append(stack(body.done(INK, blur=0.8), glow, eyes.done((236, 242, 255))))
    save(frames, "shade")


def eyes():
    """A pair of pale eyes in the Night: open, they look aside, they close."""
    width, height = 128, 64
    frames = []
    for index, (wide, aside) in enumerate([(1, 0), (1, 0), (1, 3), (1, 5), (1, 5), (0.5, 3),
                                           (0.06, 0), (0.6, 0)]):
        lit, dark = Sketch(width, height), Sketch(width, height)
        for side in (-1, 1):
            cx = 64 + side * 25
            lit.shape([(cx - 17, 32 + side * 2), (cx - 6, 32 - 10 * wide), (cx + 8, 32 - 9 * wide),
                       (cx + 17, 32 - side * 2), (cx + 6, 32 + 8 * wide), (cx - 7, 32 + 8 * wide)])
            if wide > 0.3:
                dark.disc(cx + aside, 32, 2.2, 7 * wide)
        frames.append(stack(lit.done((190, 208, 240), blur=5), lit.done((232, 238, 250)),
                            dark.done(INK)))
        del index
    save(frames, "eyes")


def night_edge():
    """The front of the Night: long fingers of smoke that reach forward out of the black."""
    width, height = 420, 840
    rng = np.random.default_rng(91)
    fingers = [(rng.uniform(0, height), rng.uniform(150, 390), rng.uniform(26, 74),
                rng.uniform(0, 6.28), rng.choice((-1, 1))) for _ in range(26)]
    frames = []
    for index in range(4):
        t = index / 4 * 2 * math.pi
        made = Sketch(width, height, 2)
        edge = [(0, -10)]
        for step in range(0, height + 20, 10):
            edge.append((70 + 26 * math.sin(step * 2 * math.pi / height * 3 + t)
                         + 14 * math.sin(step * 2 * math.pi / height * 7 - t), step))
        made.shape(edge + [(0, height + 10)])
        for y, length, thick, phase, way in fingers:
            reach = length * (0.86 + 0.14 * math.sin(t + phase))
            for shift in (-height, 0, height):  # one above the other without a seam
                made.stem(30, y + shift, reach, y + shift + way * 46 + 14 * math.sin(t + phase),
                          thick, 1.2, bend=way * (26 + 12 * math.cos(t + phase)), steps=16)
        frames.append(made.done((2, 3, 5), blur=2.2))
    save(frames, "night_edge")


def main():
    hero()
    spirit()
    veil()
    shade()
    eyes()
    night_edge()
