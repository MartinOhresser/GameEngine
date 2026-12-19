"""The places of lueur, drawn: the skies, the planes behind, light and air (the things the levels are
made of: art_things.py).

The look (ADR 0015): black silhouettes in front, planes that fade into the mist as they go back,
one warm or pale light. Each chapter has its colours. Everything is drawn from fixed seeds: the same
script always gives the same pictures.
"""
import math

import numpy as np
from PIL import Image, ImageFilter

from art_tools import INK, SUPER, Sketch, field, save, stack
from artkit.silhouettes import (GROWERS, band, foreground_mask, glow_picture, leaf_frames,
                                mist_picture, mix, ray_picture, tapered_segment, tinted)
from game_files import ATLASES

VIEW_H = 720
PLANE_W, PLANE_H = 2048, 1000


def column(draw, rng, x, ground, height, width):
    """A pillar of the ruins: a shaft on its base, whole with its capital, or broken."""
    broken = rng.random() < 0.45
    tall = height * (rng.uniform(0.35, 0.75) if broken else 1.0)
    top = ground - tall
    draw.rectangle((x - width * 0.75, ground - width * 0.35, x + width * 0.75, ground + 6),
                   fill=255)
    if broken:
        draw.polygon([(x - width / 2, ground), (x - width * 0.44, top + width * 0.3),
                      (x - width * 0.1, top - width * 0.2), (x + width * 0.15, top + width * 0.25),
                      (x + width * 0.44, top - width * 0.05), (x + width / 2, ground)], fill=255)
        return
    draw.polygon([(x - width / 2, ground), (x - width * 0.42, top), (x + width * 0.42, top),
                  (x + width / 2, ground)], fill=255)
    draw.rectangle((x - width * 0.8, top - width * 0.3, x + width * 0.8, top), fill=255)
    draw.rectangle((x - width * 0.62, top, x + width * 0.62, top + width * 0.22), fill=255)


def arch(draw, rng, x, ground, height, width):
    """Two piers and the arch they carry: part of a nave, sometimes broken off."""
    pier = width * 0.13
    top = ground - height
    spring = ground - height * 0.55  # where the curve starts
    for side in (-1, 1):
        draw.rectangle((x + side * width / 2 - pier, spring, x + side * width / 2 + pier,
                        ground + 6), fill=255)
    cut = 0 if rng.random() < 0.6 else rng.uniform(0.35, 0.6)
    outer, inner = [], []
    for step in range(25):
        t = step / 24
        if t < cut:
            continue
        angle = math.pi * t
        pointed = 1 + 0.18 * math.sin(angle) ** 6
        outer.append((x - math.cos(angle) * (width / 2 + pier),
                      spring - math.sin(angle) * (height * 0.43) * pointed))
        inner.append((x - math.cos(angle) * (width / 2 - pier),
                      spring - math.sin(angle) * (height * 0.33) * pointed))
    draw.polygon(outer + inner[::-1], fill=255)
    if not cut:
        draw.polygon([(x - width * 0.1, top + height * 0.06), (x, top - height * 0.02),
                      (x + width * 0.1, top + height * 0.06), (x, top + height * 0.16)], fill=255)


def tower(draw, rng, x, ground, height, width):
    """A square tower whose top has fallen, a window or two through it."""
    top = ground - height
    teeth = [(x - width / 2, ground + 6), (x - width * 0.46, top + height * 0.12)]
    for step in range(1, 6):
        teeth.append((x - width * 0.46 + width * 0.92 * step / 6,
                      top + height * 0.16 * rng.random() * (1 if step % 2 else 0.3)))
    teeth += [(x + width * 0.46, top + height * rng.uniform(0.1, 0.3)), (x + width / 2, ground + 6)]
    draw.polygon(teeth, fill=255)
    for level in range(2):
        wy = top + height * (0.34 + 0.26 * level)
        w = width * 0.09
        draw.rectangle((x - w, wy, x + w, wy + height * 0.09), fill=0)
        draw.ellipse((x - w, wy - w, x + w, wy + w), fill=0)


def willow(draw, rng, x, ground, height, width):
    """A tree of the marsh: a bent trunk on stilts of roots, long threads that hang from it."""
    lean = rng.normal(0, height * 0.08)
    top = ground - height * 0.72
    for index in range(7):
        side = (index - 3) / 3
        foot = x + side * width * 3.2
        tapered_segment(draw, x + side * width * 0.5, ground - height * 0.16, foot, ground + 6,
                        width * 0.42, width * 0.2)
    tapered_segment(draw, x, ground - height * 0.12, x + lean, top, width * 1.1, width * 0.7)
    for _ in range(int(rng.integers(6, 9))):
        angle = -math.pi / 2 + rng.uniform(-1.15, 1.15)
        reach = height * rng.uniform(0.2, 0.4)
        ex, ey = x + lean + math.cos(angle) * reach, top + math.sin(angle) * reach * 0.75
        tapered_segment(draw, x + lean, top, ex, ey, width * 0.5, width * 0.2)
        for _ in range(int(rng.integers(7, 13))):
            t = rng.uniform(0.35, 1.05)
            hx, hy = x + lean + (ex - x - lean) * t, top + (ey - top) * t
            fall = height * rng.uniform(0.15, 0.5)
            sway = rng.normal(0, fall * 0.07)
            tapered_segment(draw, hx, hy, hx + sway, hy + fall, max(2, width * 0.12), 1.5)
            leaves = max(1, int(fall / max(6, width * 0.5)))
            for leaf in range(leaves):
                u = leaf / leaves
                draw.ellipse((hx + sway * u - width * 0.16, hy + fall * u - width * 0.06,
                              hx + sway * u + width * 0.16, hy + fall * u + width * 0.2), fill=255)


GROWERS.update({"column": column, "arch": arch, "tower": tower, "willow": willow})

# The chapters: the sky (top, middle, horizon), and the planes, far to near. Each plane is a tall
# band whose ground line is so far down the screen when a level starts: the further, the higher the
# horizon, the paler and the more blurred.
SKIES = {
    "": ((8, 16, 28), (34, 58, 72), (196, 160, 112)),
    "day_": ((96, 148, 178), (168, 204, 206), (250, 240, 206)),
    "marsh_": ((6, 18, 24), (24, 62, 62), (126, 176, 140)),
    "ruins_": ((16, 12, 30), (62, 50, 88), (198, 160, 138)),
    "peak_": ((58, 74, 108), (146, 160, 188), (246, 214, 206)),
}
# prefix -> plane: seed, ground on the screen, hills, how sharp, (what stands on it, how many, how
# tall, how wide), grass, colour, blur.
PLACES = {
    "": {
        "ridge": (11, 430, 50, 0, [], 0, (156, 162, 150), 3.0),
        "far_trees": (12, 470, 26, 0, [("leafy", 40, 330, 7)], 0, (112, 124, 120), 2.2),
        "mid_trees": (13, 510, 20, 0, [("leafy", 22, 470, 12)], 8, (58, 70, 72), 1.2),
        "near_trees": (14, 548, 14, 0, [("bare", 12, 640, 20)], 14, (22, 28, 31), 0.5),
    },
    "marsh_": {
        "ridge": (61, 440, 34, 0, [("leafy", 26, 120, 6)], 0, (132, 162, 144), 3.2),
        "far_trees": (62, 480, 14, 0, [("willow", 13, 330, 12), ("reeds", 20, 80, 60)], 10,
                      (88, 120, 108), 2.2),
        "mid_trees": (63, 520, 12, 0, [("willow", 8, 470, 19), ("reeds", 22, 120, 80)], 22,
                      (42, 66, 62), 1.2),
        "near_trees": (64, 560, 10, 0, [("bare", 5, 600, 20), ("willow", 2, 600, 24),
                                        ("reeds", 18, 190, 110)], 34, (15, 27, 28), 0.5),
    },
    "ruins_": {
        "ridge": (71, 420, 30, 0, [("tower", 7, 190, 70), ("arch", 5, 150, 150)], 0,
                  (158, 142, 164), 3.0),
        "far_trees": (72, 480, 12, 0, [("arch", 8, 330, 250), ("column", 8, 270, 34)], 0,
                      (116, 102, 132), 2.2),
        "mid_trees": (73, 520, 10, 0, [("arch", 4, 500, 380), ("column", 9, 420, 52)], 5,
                      (62, 54, 80), 1.2),
        "near_trees": (74, 560, 8, 0, [("column", 6, 640, 78), ("boulder", 7, 70, 130)], 8,
                       (26, 22, 36), 0.5),
    },
    "peak_": {
        "ridge": (81, 380, 130, 0.85, [], 0, (190, 198, 218), 3.0),
        "far_trees": (82, 470, 100, 0.8, [("conifer", 26, 70, 5)], 0, (150, 162, 188), 2.2),
        "mid_trees": (83, 530, 60, 0.6, [("conifer", 24, 190, 9), ("spire", 4, 260, 90)], 0,
                      (94, 106, 134), 1.2),
        "near_trees": (84, 580, 24, 0.2, [("conifer", 9, 420, 15), ("spire", 3, 330, 110)], 0,
                       (44, 52, 72), 0.5),
    },
}


def skies():
    for prefix, (top, middle, low) in SKIES.items():
        rows = []
        for y in range(VIEW_H):
            t = y / (VIEW_H - 1)
            rows.append(mix(top, middle, t / 0.55) if t < 0.55
                        else mix(middle, low, ((t - 0.55) / 0.45) ** 1.6))
        picture = np.repeat(np.array(rows, dtype=np.uint8)[:, None, :], 64, axis=1)
        save(Image.fromarray(picture, "RGB").convert("RGBA"), prefix + "sky")


def snow_on(mask, color, snow, reach=10):
    """A silhouette tinted color, with snow where it faces up."""
    alpha = np.asarray(mask).astype(float) / 255
    above = np.zeros_like(alpha)
    above[reach:] = alpha[:-reach]
    soft = np.asarray(Image.fromarray((np.clip(alpha - above, 0, 1) * 255).astype(np.uint8))
                      .filter(ImageFilter.GaussianBlur(1.6))).astype(float) / 255
    return Image.alpha_composite(tinted(mask, color), field(np.minimum(soft, alpha) * 0.85, snow))


def planes():
    for prefix, places in PLACES.items():
        for name, (seed, ground, hill, sharp, things, grass, color, blur) in places.items():
            mask = band(seed, PLANE_W, PLANE_H, PLANE_H - (VIEW_H + 40 - ground), hill, things,
                        SUPER, sharp, grass)
            if blur:
                mask = mask.filter(ImageFilter.GaussianBlur(blur))
            if prefix == "peak_":
                made = snow_on(mask, color, mix(color, (244, 246, 252), 0.75),
                               16 if name == "ridge" else 9)
            else:
                made = tinted(mask, color)
            save(made, prefix + name)


def foregrounds():
    """What is between the camera and the child, black and out of focus."""
    save(tinted(foreground_mask(31, PLANE_W, VIEW_H, SUPER), INK), "foreground")
    save(tinted(foreground_mask(32, PLANE_W, VIEW_H, SUPER, leafy=False), INK), "marsh_foreground")
    rng = np.random.default_rng(33)
    for prefix in ("ruins_", "peak_"):
        made = Sketch(PLANE_W, VIEW_H, 2)
        for _ in range(4):
            x = rng.uniform(150, PLANE_W - 150)
            if prefix == "ruins_":  # roots through the vault
                for _ in range(3):
                    hx, fall = x + rng.normal(0, 60), rng.uniform(70, 210)
                    made.stem(hx, -10, hx + rng.normal(0, 24), fall, rng.uniform(8, 18), 2,
                              bend=rng.normal(0, 16))
            else:  # icicles
                for _ in range(6):
                    hx = x + rng.normal(0, 70)
                    made.stem(hx, -10, hx, rng.uniform(30, 120), rng.uniform(10, 22), 1)
            x = rng.uniform(200, PLANE_W - 200)
            made.disc(x, VIEW_H + 30, rng.uniform(90, 190), rng.uniform(60, 110))
        save(made.done(INK if prefix == "ruins_" else (20, 25, 36), blur=3), prefix + "foreground")


def lights():
    """Light and air: glows, rays, mist, the disc of the moon, the stars."""
    save(glow_picture(), "glow")
    save(ray_picture(), "ray")
    for name, seed, density in (("mist_far", 41, 0.9), ("mist_mid", 42, 0.8),
                                ("mist_near", 43, 0.7)):
        width, height, *_ = ATLASES[name]
        save(mist_picture(seed, width, height, density), name)
    y, x = np.mgrid[0:256, 0:256].astype(float)
    far = np.hypot(x - 127.5, y - 127.5)
    spots = sum(np.exp(-(np.hypot(x - a, y - b) / c) ** 2)
                for a, b, c in ((92, 104, 24), (150, 88, 15), (138, 150, 30), (100, 160, 13)))
    disc = field(np.clip((120 - far) / 2.5, 0, 1), (255, 255, 255))
    save(stack(disc, field(np.clip(spots, 0, 1) * 0.16 * (far < 116), (70, 80, 90))), "disc")
    # The reach of the spirit's light: a soft disc, its edge a thin ring.
    y, x = np.mgrid[0:512, 0:512].astype(float)
    far = np.hypot(x - 255.5, y - 255.5) / 256
    save(field(np.clip(1 - far, 0, 1) ** 1.4 * 0.5 + np.exp(-((far - 0.955) / 0.012) ** 2) * 0.5,
               (255, 255, 255)), "halo")
    rng = np.random.default_rng(44)
    stars = np.zeros((720, 1280))
    y, x = np.mgrid[0:720, 0:1280].astype(float)
    for _ in range(230):
        sx, sy = rng.uniform(10, 1270), 10 + rng.uniform(0, 1) ** 1.6 * 560
        size, power = rng.uniform(0.7, 1.7), rng.uniform(0.25, 1)
        box = (slice(int(sy) - 8, int(sy) + 9), slice(int(sx) - 8, int(sx) + 9))
        stars[box] += power * np.exp(-(np.hypot(x[box] - sx, y[box] - sy) / size) ** 2)
    save(field(stars, (226, 234, 255)), "stars")
    save(field(np.repeat((np.linspace(0, 1, 128) ** 0.8)[:, None], 8, axis=1), INK), "shade_down")
    save(Image.new("RGBA", (8, 8), (0, 0, 0, 255)), "black")
    save(leaf_frames(32, SUPER * 4, INK), "leaves")


def main():
    skies()
    planes()
    foregrounds()
    lights()
