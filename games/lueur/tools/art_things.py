"""What the levels of lueur are made of, drawn: plants, water, stones, crystals, keys of light, and
what stands along the way."""
import math

import numpy as np
from PIL import Image, ImageDraw

import art_places  # its growers (column, willow...) join GROWERS
from art_tools import INK, SUPER, Sketch, field, rimmed, save, stack
from artkit.silhouettes import GROWERS, frond, reduce, tapered_segment, tinted
from game_files import ATLASES

CRATE_W, CRATE_H = 140, 90
THORNS_W, THORNS_H = 256, 72
POD_W, POD_H = 56, 640
POD_R = 20  # the radius of the pod itself, at the bottom of the picture


def crate():
    """A wooden crate: black, with the grooves of its planks and a brace a shade lighter."""
    s = SUPER * 2
    w, h = CRATE_W * s, CRATE_H * s
    picture = Image.new("RGBA", (w, h), INK + (255,))
    draw = ImageDraw.Draw(picture)
    groove = (26, 28, 32, 255)
    for y in (h * 0.34, h * 0.67):  # planks
        draw.line([(4 * s, y), (w - 4 * s, y)], fill=groove, width=2 * s)
    draw.rectangle((3 * s, 3 * s, w - 3 * s, h - 3 * s), outline=groove, width=2 * s)
    draw.line([(6 * s, h - 6 * s), (w - 6 * s, 6 * s)], fill=groove, width=3 * s)  # brace
    save(picture.resize((CRATE_W, CRATE_H), Image.LANCZOS), "crate")


def thorns():
    """Brambles at the bottom of a pit: sharp spikes leaning every way over a tangle of stems.
    A band that repeats sideways."""
    rng = np.random.default_rng(51)
    big_w, big_h = THORNS_W * SUPER, THORNS_H * SUPER
    mask = Image.new("L", (big_w, big_h), 0)
    draw = ImageDraw.Draw(mask)
    draw.rectangle((0, big_h - 10 * SUPER, big_w, big_h), fill=255)
    for _ in range(60):
        x = rng.uniform(0, big_w)
        tall = rng.uniform(20, 66) * SUPER
        lean = rng.normal(0, tall * 0.35)
        foot = rng.uniform(3, 7) * SUPER
        for shift in (-big_w, 0, big_w):
            draw.polygon([(x + shift - foot, big_h), (x + shift + lean, big_h - tall),
                          (x + shift + foot, big_h)], fill=255)
    save(tinted(reduce(mask, (THORNS_W, THORNS_H)), INK), "thorns")


def pod():
    """A thorny seed pod hanging from a long thread: the pod at the bottom, the thread up to the
    top of the picture (higher than the view, so its end is never seen)."""
    s = SUPER * 2
    big_w, big_h = POD_W * s, POD_H * s
    mask = Image.new("L", (big_w, big_h), 0)
    draw = ImageDraw.Draw(mask)
    cx, cy = big_w / 2, big_h - (POD_R + 8) * s
    draw.line([(cx, 0), (cx, cy)], fill=255, width=2 * s)
    draw.ellipse((cx - POD_R * 0.8 * s, cy - POD_R * s, cx + POD_R * 0.8 * s, cy + POD_R * s),
                 fill=255)
    for index in range(14):  # spikes all around
        angle = index / 14 * 2 * math.pi
        base = 0.35
        tip = (cx + math.cos(angle) * (POD_R + 9) * s, cy + math.sin(angle) * (POD_R + 9) * s)
        left = (cx + math.cos(angle - base) * POD_R * 0.75 * s,
                cy + math.sin(angle - base) * POD_R * 0.9 * s)
        right = (cx + math.cos(angle + base) * POD_R * 0.75 * s,
                 cy + math.sin(angle + base) * POD_R * 0.9 * s)
        draw.polygon([left, tip, right], fill=255)
    save(tinted(reduce(mask, (POD_W, POD_H)), INK), "pod")


def bloom():
    """A corolla, closed then open over eight cells: a stem that rises from under, petals that fold
    out flat, and their veins of light."""
    width, height = 256, 224
    top = 78  # where an open petal carries him
    frames = []
    for index in range(8):
        t = index / 7
        opened = t * t * (3 - 2 * t)
        dark, lit = Sketch(width, height), Sketch(width, height)
        heart = top + 26
        dark.stem(128, height + 6, 128, heart, 15, 10, bend=8)
        for side in (-1, 1):
            dark.stem(128, height - 30, 128 + side * 34, height - 58, 7, 1, bend=side * -10)
        for petal in range(7):
            u = (petal - 3) / 3  # -1 to 1, from one side to the other
            flat = -math.pi / 2 + u * math.pi * 0.5
            shut = -math.pi / 2 + u * 0.3
            angle = shut + (flat - shut) * opened
            reach = 74 + 28 * abs(u) * opened
            tip_x = 128 + math.cos(angle) * reach
            tip_y = heart + math.sin(angle) * reach * (1 - 0.62 * opened)
            tip_y = max(tip_y, top + 3) if opened > 0.9 else tip_y
            curl = (-12 if u < 0 else 12) * opened
            dark.stem(128, heart, tip_x, tip_y, 24, 3, bend=curl)
            lit.stem(128, heart, 128 + (tip_x - 128) * 0.94, heart + (tip_y - heart) * 0.94, 2.4,
                     0.8, bend=curl)
        if opened > 0.5:  # the rim he stands on
            half = 98 * opened
            dark.stem(128 - half, top + 8, 128 + half, top + 8, 12, 12, steps=4)
            lit.stem(128 - half + 4, top + 3, 128 + half - 4, top + 3, 2, 2, steps=4)
        lit.disc(128, heart, 5 + 6 * opened)
        made = rimmed(dark.done(INK), (96, 190, 170), 0.35 + 0.4 * opened)
        glow = lit.done((130, 255, 220), blur=5, opacity=0.25 + 0.75 * opened)
        frames.append(stack(made, glow, lit.done((206, 255, 240), opacity=0.2 + 0.79 * opened)))
    save(frames, "bloom")


def flower():
    """A lantern flower: a tall bent stem, its bell shut and dark, then open and lit."""
    frames = []
    for lit in (False, True):
        dark, light = Sketch(96, 192), Sketch(96, 192)
        dark.stem(40, 190, 50, 46, 6, 3.2, bend=-12)
        dark.stem(50, 46, 66, 38, 3.2, 2, bend=-8)
        for side, y in ((-1, 150), (1, 128), (-1, 104)):
            dark.stem(40, y + 12, 40 + side * 30, y, 7, 0.8, bend=side * -7)
        wide = 17 if lit else 9
        x, y = 66, 40
        dark.shape([(x - 5, y - 4), (x + 5, y - 4), (x + wide * 0.8, y + 18),
                    (x + wide, y + 32), (x + wide * 0.35, y + 26), (x, y + 34),
                    (x - wide * 0.35, y + 26), (x - wide, y + 32), (x - wide * 0.8, y + 18)])
        light.disc(x, y + 22, wide * 0.5, 9)
        light.stem(x, y + 26, x, y + 38, 2.4, 1)
        made = rimmed(dark.done(INK), (190, 150, 96), 0.75 if lit else 0.3)
        if lit:
            made = stack(made, light.done((255, 190, 100), blur=6),
                         light.done((255, 236, 190), blur=1))
        else:
            made = stack(made, light.done((150, 120, 80), blur=2, opacity=0.4))
        frames.append(made)
    save(frames, "flower")


def water():
    """The dark water: four pieces side by side, over two moments; a line of light on it, broken
    threads of it under, and less and less to see through."""
    width, height = 512, 256
    y, x = np.mgrid[0:height, 0:width].astype(float)
    frames = []
    for moment in range(2):
        for piece in range(4):
            along = (x + piece * width) / (4 * width) * 2 * math.pi  # one turn over the four
            turn = moment * math.pi
            wave = (12 + 2.4 * np.sin(along * 9 + turn) + 1.5 * np.sin(along * 23 - turn)
                    + 0.8 * np.sin(along * 47 + turn))
            under = np.clip((y - wave) / 1.5, 0, 1)
            deep = np.clip((y - wave) / 150, 0, 1)
            made = stack(field(under * (0.72 + 0.26 * deep), (5, 13, 15)),
                         field(under * np.exp(-(y - wave) / 34) * 0.34, (96, 168, 150)))
            line = np.exp(-((y - wave - 1) / 1.3) ** 2) * (0.75 + 0.25 * np.sin(along * 13 + turn))
            threads = np.zeros_like(y)
            for row in range(9):
                at = 24 + row * row * 1.5 + row * 8
                lit = np.clip(np.sin(along * (11 + row * 3) + row * 2.1 + turn) - 0.45, 0, 1)
                threads += np.exp(-((y - at) / (1 + row * 0.16)) ** 2) * lit * (0.42 - row * 0.04)
            frames.append(stack(made, field(np.clip(line + threads * 1.5, 0, 1) * under,
                                            (176, 222, 204))))
    save(frames, "water")


def pad():
    """A lily pad seen from the side, its edge turned up, a bud beside it."""
    made = Sketch(192, 64)
    made.shape([(10, 24), (18, 19), (40, 23), (96, 25), (152, 23), (174, 18), (182, 23), (170, 34),
                (134, 41), (96, 44), (58, 41), (22, 34)])
    made.stem(120, 40, 96, 66, 6, 3, bend=6)
    made.stem(148, 26, 156, 8, 3, 2)
    made.shape([(151, 12), (156, 0), (162, 11), (157, 16)])
    save(rimmed(made.done((8, 18, 16)), (138, 206, 152), 0.8), "pad")


def spring():
    """A round mushroom, taut, its gills lit from under."""
    made, lit = Sketch(128, 96), Sketch(128, 96)
    made.stem(64, 98, 64, 44, 26, 17)
    dome = [(64 + math.cos(a / 20 * math.pi) * 60, 46 - math.sin(a / 20 * math.pi) * 40)
            for a in range(21)]
    made.shape(dome + [(10, 54), (64, 60), (118, 54)])
    for index in range(9):
        x = 20 + index * 11
        lit.stem(x, 52, 64 + (x - 64) * 0.5, 57, 1.8, 0.8, steps=3)
    for x, y, size in ((40, 26, 5), (66, 16, 6.5), (90, 28, 4.5), (56, 38, 3.5)):
        lit.disc(x, y, size, size * 0.7)
    save(stack(rimmed(made.done(INK), (150, 214, 180), 0.75), lit.done((120, 220, 170), blur=3),
               lit.done((170, 240, 200), opacity=0.7)), "spring")


def mill():
    """The old mill of the gorge: a house of beams on stilts, and its great wheel apart (it turns)."""
    made = Sketch(640, 640, 3)
    for x0, x1 in ((120, 96), (250, 262), (390, 378), (520, 548)):
        made.stem(x0, 360, x1, 650, 26, 20)
    made.stem(100, 520, 545, 430, 12, 12)
    made.stem(100, 430, 545, 520, 12, 12)
    made.shape([(90, 372), (96, 190), (70, 196), (190, 92), (300, 40), (420, 84), (580, 204),
                (548, 196), (552, 372)])
    made.shape([(392, 86), (398, 20), (440, 22), (442, 100)])
    for x, y in ((190, 230), (400, 226)):  # windows, and nobody behind
        made.shape([(x, y), (x + 46, y - 3), (x + 46, y + 62), (x, y + 60)], fill=0)
        made.line([(x + 23, y - 4), (x + 23, y + 64)], 5)
    save(rimmed(made.done((8, 15, 16)), (96, 150, 124), 0.5), "mill")
    wheel = Sketch(512, 512, 3)
    for radius, width in ((236, 15), (186, 9)):
        ring = [(256 + math.cos(a / 60 * math.pi) * radius, 256 + math.sin(a / 60 * math.pi) * radius)
                for a in range(121)]
        wheel.line(ring, width)
    for index in range(12):
        a = index / 12 * 2 * math.pi
        wheel.stem(256, 256, 256 + math.cos(a) * 236, 256 + math.sin(a) * 236, 13, 9, steps=3)
        nx, ny = -math.sin(a), math.cos(a)
        if index != 5:  # one paddle is gone
            wheel.shape([(256 + math.cos(a) * 178 + nx * 5, 256 + math.sin(a) * 178 + ny * 5),
                         (256 + math.cos(a) * 252 + nx * 5, 256 + math.sin(a) * 252 + ny * 5),
                         (256 + math.cos(a + 0.09) * 252 + nx * 12,
                          256 + math.sin(a + 0.09) * 252 + ny * 12),
                         (256 + math.cos(a + 0.09) * 178 + nx * 12,
                          256 + math.sin(a + 0.09) * 178 + ny * 12)])
    wheel.disc(256, 256, 30)
    save(wheel.done((7, 13, 14)), "wheel")


# ---------------------------------------------------------------------------------------------
# The ruins


def stone_block(width, height, seed, margin=8, color=(13, 13, 19)):
    """A dressed stone: its edges worn and chipped, a crack or two."""
    rng = np.random.default_rng(seed)
    made, cracks = Sketch(width, height), Sketch(width, height)
    left, top, right, bottom = margin, margin, width - margin, height - margin
    corners = [(left, top), (right, top), (right, bottom), (left, bottom)]
    points = []
    for (x0, y0), (x1, y1) in zip(corners, corners[1:] + corners[:1]):
        length = math.hypot(x1 - x0, y1 - y0)
        count = max(3, int(length / 14))
        nx, ny = (y1 - y0) / length, -(x1 - x0) / length
        for step in range(count):
            t = step / count
            out = rng.uniform(-2.2, 1.2) - (3 if rng.random() < 0.16 else 0)
            points.append((x0 + (x1 - x0) * t + nx * out, y0 + (y1 - y0) * t + ny * out))
    made.shape(points)
    for _ in range(3):
        x, y = rng.uniform(left + 6, right - 6), top + 2
        for _ in range(4):
            nx, ny = x + rng.normal(0, 9), y + rng.uniform(4, max(6, height / 6))
            if ny > bottom - 3:
                break
            cracks.line([(x, y), (nx, ny)], 1.4)
            x, y = nx, ny
    return stack(rimmed(made.done(color), (146, 138, 172), 0.6),
                 cracks.done((44, 42, 58), opacity=0.8))


def carved(width, height):
    """The sign of the old people of the ruins, cut in stone: a drop in a broken ring."""
    made = Sketch(width, height)
    cx, cy = width / 2, height / 2
    for angle in range(0, 360, 6):
        if angle % 60 > 10:
            a = math.radians(angle)
            made.disc(cx + math.cos(a) * 19, cy + math.sin(a) * 19, 1.3)
    made.shape([(cx, cy - 12), (cx + 6, cy + 1), (cx + 4, cy + 7), (cx, cy + 9), (cx - 4, cy + 7),
                (cx - 6, cy + 1)])
    return made


def stones():
    save(stone_block(192, 64, 101), "slab")
    teeth = Sketch(160, 240)
    for index in range(6):
        x = 14 + index * 22
        teeth.shape([(x, 226), (x + 11, 240), (x + 22, 226)])
    save(stack(teeth.done((13, 13, 19)), stone_block(160, 240, 102),
               carved(160, 240).done((92, 84, 120), opacity=0.8)), "block")
    sign = carved(64, 256)
    save(stack(stone_block(64, 256, 103), sign.done((110, 170, 255), blur=4),
               sign.done((170, 208, 255))), "gate")


def trunk():
    """A floating trunk."""
    made, rings = Sketch(256, 64), Sketch(256, 64)
    made.shape([(12, 14), (40, 9), (110, 12), (190, 9), (242, 13), (248, 30), (240, 50),
                (180, 54), (90, 52), (16, 52), (8, 34)])
    made.stem(70, 14, 58, 0, 9, 3)
    for y in (22, 32, 42):
        rings.line([(24, y), (90, y + 2), (160, y - 1), (228, y + 1)], 1.3)
    rings.disc(241, 32, 5, 13)
    save(stack(rimmed(made.done((8, 13, 13)), (126, 178, 140), 0.7),
               rings.done((34, 46, 42))), "log")


def crystal():
    """Three shards on a stand of stone, dark, then full of light."""
    stand, marks = Sketch(96, 206), Sketch(96, 206)
    stand.shape([(14, 118), (82, 118), (78, 130), (66, 136), (62, 180), (74, 206), (22, 206),
                 (34, 180), (30, 136), (18, 130)])
    marks.line([(17, 119), (79, 119)], 1.6)
    marks.line([(48, 148), (54, 158), (48, 168), (42, 158), (48, 148)], 1.6)
    stone = stack(stand.done((15, 14, 24)), marks.done((118, 112, 158), opacity=0.7))
    frames = []
    for lit in (False, True):
        made, edges = Sketch(96, 206), Sketch(96, 206)
        for x, top, half, lean in ((48, 8, 15, 0), (28, 46, 10, -8), (70, 40, 11, 8)):
            points = [(x - half * 0.6, 122), (x - half + lean, top + 26), (x + lean, top),
                      (x + half + lean, top + 24), (x + half * 0.6, 122)]
            made.shape(points)
            edges.line(points, 1.6)
            edges.line([(x + lean, top), (x, 122)], 1.2)
        if lit:
            frames.append(stack(stone, made.done((100, 170, 255), blur=7),
                                made.done((104, 172, 255)),
                                edges.done((232, 244, 255))))
        else:
            frames.append(stack(stone, made.done((16, 20, 32)),
                                edges.done((96, 108, 142), opacity=0.8)))
    save(frames, "crystal")


def plate_and_altar():
    made, lit = Sketch(144, 24), Sketch(144, 24)
    made.shape([(6, 10), (16, 2), (128, 2), (138, 10), (138, 24), (6, 24)])
    lit.line([(20, 6), (124, 6)], 1.8)
    save(stack(made.done((18, 17, 26)), lit.done((150, 130, 220), blur=2),
               lit.done((206, 190, 255))), "plate")
    made, lit = Sketch(192, 192), Sketch(192, 192)
    made.shape([(34, 192), (48, 168), (144, 168), (158, 192)])
    made.shape([(60, 170), (70, 92), (122, 92), (132, 170)])
    made.shape([(54, 94), (64, 78), (128, 78), (138, 94)])
    for side in (-1, 1):  # two horns that hold the light
        made.stem(96 + side * 36, 84, 96 + side * 22, 28, 12, 2, bend=side * 16)
    for angle in range(0, 360, 7):
        a = math.radians(angle)
        lit.disc(96 + math.cos(a) * 15, 130 + math.sin(a) * 15, 1.2)
    lit.shape([(96, 120), (102, 132), (96, 140), (90, 132)])
    save(stack(rimmed(made.done((10, 11, 16)), (150, 170, 196), 0.7),
               lit.done((120, 180, 255), blur=4), lit.done((206, 228, 255))), "altar")


# ---------------------------------------------------------------------------------------------
# The keys, drawn in light


def cap(made, x, y, wide, tall=34):
    """The outline of a key."""
    left, top, right, bottom = x - wide / 2, y - tall / 2, x + wide / 2, y + tall / 2
    corner = 7
    made.line([(left + corner, top), (right - corner, top), (right, top + corner),
               (right, bottom - corner), (right - corner, bottom), (left + corner, bottom),
               (left, bottom - corner), (left, top + corner), (left + corner, top)], 2.4)


def arrow(made, x, y, angle, size=8):
    tip = (x + math.cos(angle) * size, y + math.sin(angle) * size)
    for side in (-1, 1):
        a = angle + side * 2.35
        made.line([tip, (tip[0] + math.cos(a) * size * 1.3, tip[1] + math.sin(a) * size * 1.3)], 3)
    made.line([tip, (x - math.cos(angle) * size, y - math.sin(angle) * size)], 3)


def keys():
    """Walk, jump, shine, leap, stay, veil (scenes.HINTS)."""
    up, down = -math.pi / 2, math.pi / 2
    walk, jump, shine, leap, stay, veil = made = [Sketch(192, 96) for _ in range(6)]
    cap(walk, 74, 48, 36)
    cap(walk, 118, 48, 36)
    arrow(walk, 74, 48, math.pi)
    arrow(walk, 118, 48, 0)
    cap(jump, 96, 48, 92)
    arrow(jump, 96, 48, up)
    cap(shine, 70, 48, 36)  # the letter E, and rays
    shine.line([(78, 38), (63, 38), (63, 58), (78, 58)], 3)
    shine.line([(63, 48), (75, 48)], 3)
    shine.disc(128, 48, 7)
    for ray in range(8):
        a = ray * math.pi / 4
        shine.line([(128 + math.cos(a) * 13, 48 + math.sin(a) * 13),
                    (128 + math.cos(a) * 22, 48 + math.sin(a) * 22)], 2.6)
    for x, y in ((58, 58), (138, 38)):
        cap(leap, x, y, 70)
        arrow(leap, x, y, up)
    cap(stay, 70, 48, 36)
    arrow(stay, 70, 48, down)
    stay.disc(128, 40, 7)
    stay.line([(108, 62), (148, 62)], 2.6)
    stay.line([(128, 52), (128, 60)], 2.6)
    cap(veil, 60, 50, 78)  # held down, and the sail
    arrow(veil, 60, 50, up)
    veil.line([(26, 76), (94, 76)], 4)
    veil.line([(112, 52), (122, 36), (142, 30), (162, 36), (172, 52)], 3.4)
    veil.line([(112, 52), (142, 72), (172, 52)], 1.8)
    save([stack(one.done((120, 180, 255), blur=5), one.done((230, 240, 255))) for one in made],
         "keys")


# ---------------------------------------------------------------------------------------------
# What stands along the way


def fern(draw, rng, x, ground, height, width):
    """Fronds that open from one foot."""
    for _ in range(int(rng.integers(5, 8))):
        frond(draw, rng, x + rng.normal(0, width * 0.05), ground,
              -math.pi / 2 + rng.uniform(-1.0, 1.0), height * rng.uniform(0.6, 1.0),
              max(2, width * 0.03))


def stump(draw, rng, x, ground, height, width):
    """What is left of a trunk: splinters on a wide foot."""
    tall = height * 0.6
    draw.polygon([(x - width * 0.55, ground + 4), (x - width * 0.3, ground - tall * 0.5),
                  (x - width * 0.26, ground - tall), (x - width * 0.12, ground - tall * 0.8),
                  (x - width * 0.02, ground - height), (x + width * 0.1, ground - tall * 0.75),
                  (x + width * 0.25, ground - tall * rng.uniform(0.8, 1.1)),
                  (x + width * 0.28, ground - tall * 0.4), (x + width * 0.55, ground + 4)],
                 fill=255)


def caps(draw, rng, x, ground, height, width):
    """A few small mushrooms."""
    for _ in range(int(rng.integers(3, 6))):
        mx, tall = x + rng.normal(0, width * 0.28), height * rng.uniform(0.35, 1.0)
        wide = tall * rng.uniform(0.35, 0.55)
        tapered_segment(draw, mx, ground + 3, mx, ground - tall * 0.8, wide * 0.3, wide * 0.2)
        draw.pieslice((mx - wide, ground - tall * 1.15, mx + wide, ground - tall * 0.35), 180, 360,
                      fill=255)


def statue(draw, rng, x, ground, height, width):
    """A watcher: a tall hooded figure of stone, worn smooth; some have lost their head."""
    draw.rectangle((x - width * 0.36, ground - height * 0.1, x + width * 0.36, ground + 5),
                   fill=255)
    draw.polygon([(x - width * 0.27, ground - height * 0.08),
                  (x - width * 0.2, ground - height * 0.6),
                  (x - width * 0.1, ground - height * 0.78),
                  (x + width * 0.1, ground - height * 0.78),
                  (x + width * 0.2, ground - height * 0.6),
                  (x + width * 0.27, ground - height * 0.08)], fill=255)
    if rng.random() < 0.75:
        draw.ellipse((x - width * 0.13, ground - height, x + width * 0.13,
                      ground - height * 0.74), fill=255)
        draw.polygon([(x - width * 0.12, ground - height * 0.9), (x, ground - height * 1.04),
                      (x + width * 0.12, ground - height * 0.9)], fill=255)


def cairn(draw, rng, x, ground, height, width):
    """Flat stones stacked by those who came before."""
    y, wide = ground + 3, width * 0.8
    while y > ground - height and wide > width * 0.12:
        tall = height * rng.uniform(0.13, 0.2)
        shift = rng.normal(0, width * 0.03)
        draw.ellipse((x + shift - wide / 2, y - tall, x + shift + wide / 2, y + tall * 0.15),
                     fill=255)
        y -= tall * 0.86
        wide *= rng.uniform(0.68, 0.86)


GROWERS.update({"fern": fern, "stump": stump, "caps": caps, "statue": statue, "cairn": cairn})


def grown(atlas, kinds, color, rim=None, strength=0.5, snow=False):
    """Cells of things that stand on the ground: kinds are (grower, seed, height, width)."""
    width, height, *_ = ATLASES[atlas]
    frames = []
    for grower, seed, tall, wide in kinds:
        s = 3
        mask = Image.new("L", (width * s, height * s), 0)
        GROWERS[grower](ImageDraw.Draw(mask), np.random.default_rng(seed), width * s / 2,
                        (height - 10) * s, tall * s, wide * s)
        small = reduce(mask, (width, height))
        made = (art_places.snow_on(small, color, (206, 214, 230), 5) if snow
                else tinted(small, color))
        frames.append(rimmed(made, rim, strength) if rim else made)
    save(frames, atlas)


def props():
    green, cold, violet = (92, 122, 104), (112, 160, 132), (140, 130, 168)
    grown("props_forest", [("fern", 1, 150, 200), ("reeds", 2, 130, 160), ("fern", 3, 190, 220),
                           ("stump", 4, 120, 130), ("caps", 5, 70, 120), ("boulder", 6, 80, 150),
                           ("fern", 7, 110, 170), ("stump", 8, 80, 150)], INK, green)
    grown("props_marsh", [("reeds", 11, 210, 170), ("reeds", 12, 170, 200), ("caps", 13, 100, 130),
                          ("reeds", 14, 235, 120), ("fern", 15, 130, 190), ("stump", 16, 110, 120),
                          ("caps", 17, 70, 170), ("reeds", 18, 120, 220)], (4, 9, 9), cold)
    grown("props_ruins", [("column", 23, 250, 46), ("boulder", 22, 80, 180),
                          ("column", 21, 190, 54), ("statue", 24, 250, 150),
                          ("boulder", 25, 60, 130), ("statue", 28, 220, 140),
                          ("shards", 27, 120, 150), ("fern", 26, 90, 170)], (8, 7, 13), violet)
    grown("props_peak", [("conifer", 31, 210, 9), ("cairn", 32, 130, 120), ("boulder", 33, 80, 180),
                         ("conifer", 34, 150, 8), ("spire", 35, 170, 70), ("cairn", 36, 90, 130),
                         ("conifer", 37, 230, 10), ("boulder", 38, 60, 150)], (14, 17, 25),
          snow=True)
    grown("big_forest", [("leafy", 41, 850, 34), ("bare", 42, 860, 38), ("bare", 43, 780, 30)],
          (8, 11, 14))
    grown("big_marsh", [("willow", 44, 860, 34), ("bare", 45, 800, 34), ("willow", 46, 780, 30)],
          (13, 27, 28))
    grown("big_ruins", [("column", 47, 840, 90), ("arch", 48, 800, 480), ("column", 52, 700, 100),
                        ("arch", 50, 720, 430)], (28, 23, 40))
    grown("big_peak", [("conifer", 51, 860, 30), ("conifer", 52, 760, 26), ("spire", 53, 600, 210)],
          (24, 29, 42), snow=True)


def main():
    crate()
    thorns()
    pod()
    bloom()
    flower()
    water()
    pad()
    spring()
    mill()
    stones()
    trunk()
    crystal()
    plate_and_altar()
    keys()
    props()
