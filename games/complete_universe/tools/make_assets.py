#!/usr/bin/env python3
"""Rebuilds the generated files of Complete Universe: every picture, their atlases, the manifest,
the prefabs, the texts and the scenes.

    python3 games/complete_universe/tools/make_assets.py      (numpy and Pillow)

The look (docs/complete_universe): Limbo at the start, Ori as the colours come back. A side view,
as in Ori: the top of the ground shows a little; the hero, a being of white and black ovals with
glowing eyes, turns his chest a little towards us. Everything is drawn here from fixed seeds, so the
same script always gives the same pictures and scenes. The game is drawn for 1920 by 1080 pixels:
the camera's zoom is 1.5, so the world shows 1280 by 720 units, and the pictures are drawn with two
pixels for each unit, sharp at that size.
"""
import json
import textwrap
import math
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..",
                                "tools"))
from artkit.silhouettes import (GROWERS, band, branch, conifer, foreground_mask, forest_band,  # noqa: E402
                                frond, glow_picture, leaf_frames, mist_picture, palm, ray_picture,
                                roots, tinted, tree, use_baked)

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.normpath(os.path.join(HERE, ".."))
# The trees of the looks' planes: silhouettes of trees grown by plant2d (see BAKE_DIR).
use_baked(os.path.normpath(os.path.join(HERE, "..", "..", "..", "tools", "artkit", "baked")))
ART = os.path.join(GAME, "art")
SCENES = os.path.join(GAME, "scenes")
TEXT = os.path.join(GAME, "text")
PREFABS = os.path.join(GAME, "prefabs")

SCREEN_W, SCREEN_H = 1920, 1080  # the window, in pixels
ZOOM = 1.5  # the camera's zoom at rest: the world shows VIEW_W by VIEW_H units
VIEW_W, VIEW_H = 1280, 720
SUPER = 3  # shapes are drawn this many times bigger, then reduced: smooth edges

HERO_W, HERO_H = 34, 84  # the hero's box: his Position is its middle
HERO_GLOW = 340  # the radius of the light of his white half
CELL = 128  # one picture of the hero, in world units
CELL_PX = 160  # ... and in pixels (about its size on the screen)

SANDBOX_W = 4096  # the test ground runs from x 0 to here
GROUND_Y = 600  # top of the ground

BLACK = (10, 10, 12)
WHITE = (236, 236, 232)
GREY = (120, 120, 124)

# The drawing order of the scenes: lower is further back.
LAYERS = {"sky": -100, "far": -60, "near": -30, "ground": 0, "hero": 10, "dust": 30}


# ---------------------------------------------------------------------------------------------
# Small tools


def save(picture, name, cell=None, extra=None):
    """Writes the picture and its atlas: one cell the size of the picture, or `cell` (w, h)."""
    os.makedirs(ART, exist_ok=True)
    picture.save(os.path.join(ART, name + ".png"), optimize=True)
    width, height = cell or picture.size
    atlas = {"schema_version": 1, "name": name, "image": name + ".png", "cell_width": width,
             "cell_height": height, "filter": "linear"}
    atlas.update(extra or {})
    with open(os.path.join(ART, name + ".json"), "w", encoding="utf-8") as out:
        json.dump(atlas, out, indent=2, ensure_ascii=False)
        out.write("\n")


def canvas(width, height):
    """A transparent picture SUPER times bigger than wanted, and a drawing tool for it."""
    picture = Image.new("RGBA", (width * SUPER, height * SUPER), (0, 0, 0, 0))
    return picture, ImageDraw.Draw(picture)


def reduce(picture, width, height):
    return picture.resize((width, height), Image.LANCZOS)


def oval(draw, cx, cy, rx, ry, color, angle=0.0, scale=SUPER):
    """An ellipse centred on (cx, cy), turned by `angle` degrees, drawn `scale` times bigger."""
    s = scale
    if angle == 0.0:
        draw.ellipse([(cx - rx) * s, (cy - ry) * s, (cx + rx) * s, (cy + ry) * s], fill=color)
        return
    points = []
    a = math.radians(angle)
    for i in range(64):
        t = 2 * math.pi * i / 64
        x, y = rx * math.cos(t), ry * math.sin(t)
        points.append(((cx + x * math.cos(a) - y * math.sin(a)) * s,
                       (cy + x * math.sin(a) + y * math.cos(a)) * s))
    draw.polygon(points, fill=color)


def box(array, half, axis):
    """The mean over 2 * half + 1 pixels along an axis (nothing beyond the edges)."""
    pad = [(0, 0)] * array.ndim
    pad[axis] = (half + 1, half)
    total = np.cumsum(np.pad(array, pad), axis=axis)
    upper = np.take(total, np.arange(2 * half + 1, total.shape[axis]), axis=axis)
    lower = np.take(total, np.arange(0, total.shape[axis] - 2 * half - 1), axis=axis)
    return (upper - lower) / (2 * half + 1)


def blur(array, radius):
    """A float picture blurred by about a Gaussian of that radius, in pixels (three boxes)."""
    if radius <= 0.3:
        return array
    half = max(1, int(round((math.sqrt(4 * radius * radius + 1) - 1) / 2)))
    out = array
    for _ in range(3):
        out = box(box(out, half, 0), half, 1)
    return out


def to_image(rgb, alpha):
    """A picture from colours (0 to 255) and an opacity (0 to 1)."""
    rgba = np.zeros(alpha.shape + (4,), np.uint8)
    rgba[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    rgba[..., 3] = (np.clip(alpha, 0, 1) * 255).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def shrink(rgb, alpha, width, height):
    """Reduces a big picture without dark edges: its colours weighted by their opacity."""
    premultiplied = np.dstack([rgb * alpha[..., None] / 255.0, alpha])
    channels = []
    for index in range(4):
        layer = Image.fromarray(premultiplied[..., index].astype(np.float32), "F")
        channels.append(np.asarray(layer.resize((width, height), Image.LANCZOS),
                                   dtype=np.float64))
    a = np.clip(channels[3], 0, 1)
    colour = np.dstack(channels[:3]) / np.maximum(a[..., None], 1e-4) * 255.0
    return to_image(colour, a)


def noise(width, height, seed, scales=((128, 1.0), (64, 0.5), (32, 0.25), (16, 0.12),
                                        (8, 0.06))):
    """A smooth cloudy field, 0 to about 1."""
    rng = np.random.default_rng(seed)
    field = np.zeros((height, width))
    total = 0.0
    for scale, weight in scales:
        small = rng.uniform(0, 1, (height // scale + 3, width // scale + 3))
        big = np.asarray(Image.fromarray((small * 255).astype(np.uint8)).resize(
            ((width // scale + 3) * scale, (height // scale + 3) * scale), Image.BICUBIC),
            dtype=np.float64)[:height, :width] / 255.0
        field += big * weight
        total += weight
    return field / total


def sheet_of(frames, columns, cell_w, cell_h):
    rows = (len(frames) + columns - 1) // columns
    sheet = Image.new("RGBA", (cell_w * columns, cell_h * rows), (0, 0, 0, 0))
    for index, frame in enumerate(frames):
        sheet.paste(frame, ((index % columns) * cell_w, (index // columns) * cell_h))
    return sheet


# ---------------------------------------------------------------------------------------------
# The hero: ovals, the half on the left of the screen white and glowing, the other black, two
# glowing eyes (docs/complete_universe/images). He never turns over: the white hand is always on
# the left of the screen, the black one on the right, as the mouse buttons. Walking, he turns his
# face and chest towards where he goes; at rest, he looks at us.

HS = CELL_PX * SUPER // CELL  # pixels of the big drawing for one world unit (6)
HN = CELL * HS  # side of the big drawing
FEET = CELL / 2 + HERO_H / 2  # where the feet are in a cell, in world units
# The proportions, after Martin's picture (docs/complete_universe): the head is nearly as wide as
# the body is tall; the arms and legs are plump drops. World units.
HEAD_R = 17.5
BODY_A, BODY_B = 11.2, 18.0  # half width and half height of the body
LEG_L, LEG_W = 36.0, 6.2
ARM_L, ARM_W = 28.0, 5.7
HERO_LIGHT = np.array([-0.5, -0.62, 0.6]) / np.linalg.norm([-0.5, -0.62, 0.6])


class Pose:
    """Where the parts of the hero are in one picture. Angles in degrees."""

    def __init__(self, **values):
        self.turn = 0.0  # -1: the face towards the left of the screen, 1 the right
        self.x = 0.0  # the whole body, sideways
        self.bob = 0.0  # the body up (negative) or down, beyond what the legs give
        self.squash = 1.0  # the body taller (above 1) or flatter
        self.lean = 0.0  # the top towards the right when positive
        self.tilt = 0.0  # the head
        self.head_drop = 0.0  # the head lower on the body (curled up)
        self.leg_w = -6.0  # the white leg, from straight down, positive towards the right
        self.leg_b = 6.0
        self.leg_len_w = LEG_L
        self.leg_len_b = LEG_L
        self.arm_w = -26.0  # the white arm
        self.arm_b = 26.0
        self.limbs_front = False  # the legs and arms before the body (curled up)
        self.blink = 1.0  # how open the eyes are
        self.look_x = 0.0
        self.look_y = 0.0
        self.ground = True  # the lower foot stands on the ground
        # How the soft shapes give with the motion (set by follow_through): each limb bends, its
        # tip lagging behind where it goes, and stretches with its speed; the head squashes.
        self.bend = {"arm_w": 0.0, "arm_b": 0.0, "leg_w": 0.0, "leg_b": 0.0}
        self.stretch = {"arm_w": 1.0, "arm_b": 1.0, "leg_w": 1.0, "leg_b": 1.0}
        self.head_squash = 1.0  # below 1: wider and flatter
        self.__dict__.update(values)


def hero_grid():
    ys, xs = np.mgrid[0:HN, 0:HN].astype(np.float64) / HS
    return xs, ys


HERO_X, HERO_Y = hero_grid()


def ovoid(cx, cy, a, b, angle=0.0, egg=0.0, bend=0.0):
    """An ovoid around (cx, cy) in a hero cell, half axes a (across) and b (along), turned angle
    degrees; egg widens its +v end, bend curves it (its +v end goes sideways by bend times a,
    its -v end stays). Its coverage (smooth edged), the normal of its round surface (nx, ny,
    nz), as if it were a lit pebble, and about how far each point is outside it (negative
    inside), in world units."""
    t = math.radians(angle)
    dx, dy = HERO_X - cx, HERO_Y - cy
    u = dx * math.cos(t) + dy * math.sin(t)
    v = -dx * math.sin(t) + dy * math.cos(t)
    if bend:
        u = u - bend * a * (np.clip(v / b, -1, 1) + 1) ** 2 / 4
    widen = 1 + egg * np.clip(v / b, -1, 1)
    un, vn = u / (a * widen), v / b
    r = np.sqrt(un * un + vn * vn)
    distance = (r - 1) * min(a, b)
    cover = np.clip(-distance * HS * 0.9, 0, 1)
    nz = np.sqrt(np.clip(1 - r * r, 0, 1))
    nx = un * math.cos(t) - vn * math.sin(t)
    ny = un * math.sin(t) + vn * math.cos(t)
    return cover, nx, ny, nz, distance


def hero_shade(nx, ny, nz, white):
    """White: bright, lit from the top left, greyer towards its edges. Black: a soft highlight,
    and a grey rim on the side of the white half's glow."""
    diffuse = np.clip(nx * HERO_LIGHT[0] + ny * HERO_LIGHT[1] + nz * HERO_LIGHT[2], 0, 1)
    edge = (1 - nz) ** 2.2
    if white:
        tone = 200 + 52 * diffuse ** 0.7 - 70 * edge
        return np.dstack([tone * 0.98, tone * 0.99, tone * 1.02])
    spec = np.clip(nx * -0.35 + ny * -0.55 + nz * 0.76, 0, 1) ** 18
    tone = 8 + 22 * diffuse ** 2 + 58 * edge * np.clip(0.4 - nx * 0.8, 0, 1) + 60 * spec
    return np.dstack([tone, tone, tone * 1.06])


def hero_frame(pose):
    """One picture of the hero, CELL_PX square, from a Pose: ovoids laid from the back to the
    front, split white and black along a curved meridian, then the eyes and the glow."""
    cx = CELL / 2 + pose.x
    reach = max(math.cos(math.radians(pose.leg_w)) * pose.leg_len_w,
                math.cos(math.radians(pose.leg_b)) * pose.leg_len_b)
    hip_y = (FEET - reach + 3 if pose.ground else FEET - LEG_L + 2) + pose.bob
    body_b = BODY_B * pose.squash
    body_a = BODY_A / math.sqrt(pose.squash)
    lean = math.radians(pose.lean)
    body_cx = cx + math.sin(lean) * body_b * 0.6
    body_cy = hip_y - body_b * 0.62
    head_cx = body_cx + math.sin(lean) * 26 + pose.turn * 1.5
    head_cy = body_cy - body_b - HEAD_R * 0.78 + pose.head_drop
    shoulder_y = body_cy - body_b * 0.56
    turn = math.radians(pose.turn * 38)

    layers = {"rgb": np.zeros((HN, HN, 3)), "alpha": np.zeros((HN, HN)),
              "white": np.zeros((HN, HN))}

    def lay(cover, colour, whiteness):
        layers["rgb"] = layers["rgb"] * (1 - cover[..., None]) + colour * cover[..., None]
        layers["alpha"] = layers["alpha"] + cover * (1 - layers["alpha"])
        layers["white"] = layers["white"] * (1 - cover) + whiteness * cover

    def limb(jx, jy, angle, length, width, white, egg, part):
        a = math.radians(angle)
        length = length * pose.stretch[part]
        width = width / math.sqrt(pose.stretch[part])
        shape = ovoid(jx + math.sin(a) * length * 0.42, jy + math.cos(a) * length * 0.42, width,
                      length / 2, -angle, egg, pose.bend[part])
        return shape, np.full((HN, HN), 1.0 if white else 0.0)

    def halves(shape, middle_y, half_h, middle_x, half_w):
        # The meridian between the halves, curved over the round shape as it turns.
        lat = np.sqrt(np.clip(1 - ((HERO_Y - middle_y) / half_h) ** 2, 0, 1))
        boundary = middle_x + half_w * math.sin(turn) * lat
        return shape, np.clip((boundary - HERO_X) * HS * 0.5 + 0.5, 0, 1)

    def paint(shape, whiteness):
        cover, nx, ny, nz = shape[:4]
        share = whiteness[..., None]
        colour = hero_shade(nx, ny, nz, True) * share + hero_shade(nx, ny, nz, False) * (
            1 - share)
        lay(cover, colour, whiteness)

    def melt(parts, k=3.5):
        """One soft shape out of several (a smooth union): where the arm meets the body, a
        round fillet, as if it grew out of it."""
        (shape, white) = parts[0]
        _, nx, ny, nz, dist = shape
        for (other, other_white) in parts[1:]:
            _, ox, oy, oz, od = other
            h = np.clip(0.5 + 0.5 * (od - dist) / k, 0, 1)  # the share of the first
            dist = od * (1 - h) + dist * h - k * h * (1 - h)
            nx, ny, nz = nx * h + ox * (1 - h), ny * h + oy * (1 - h), nz * h + oz * (1 - h)
            white = white * h + other_white * (1 - h)
        # The fillet is inside both rounds' edges: keep it lit, not dark as an edge.
        nz = np.maximum(nz, np.sqrt(np.clip(-dist / 4.0, 0, 1)) * 0.75)
        norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
        cover = np.clip(-dist * HS * 0.9, 0, 1)
        paint((cover, nx / norm, ny / norm, nz / norm, dist), white)

    hip_dx = 5.2 * math.cos(turn)
    shoulder_dx = body_a * 0.62 * math.cos(turn)  # inside the body: the arm grows out of it
    legs = [(body_cx - hip_dx, pose.leg_w, pose.leg_len_w, True),
            (body_cx + hip_dx, pose.leg_b, pose.leg_len_b, False)]
    arms = [(body_cx - shoulder_dx + math.sin(lean) * 8, pose.arm_w, True),
            (body_cx + shoulder_dx + math.sin(lean) * 8, pose.arm_b, False)]

    def behind(white):
        # Turned to the right, the black arm and leg go behind the body; to the left, the white.
        return (white and pose.turn < -0.15) or (not white and pose.turn > 0.15)

    def leg_shapes(back):
        return [limb(jx, hip_y - 4, angle, length, LEG_W, white, 0.28,
                     "leg_w" if white else "leg_b")
                for jx, angle, length, white in legs if behind(white) == back]

    def arm_shapes(back):
        return [limb(jx, shoulder_y, angle, ARM_L, ARM_W, white, 0.3,
                     "arm_w" if white else "arm_b")
                for jx, angle, white in arms if behind(white) == back]

    for part in leg_shapes(True) + arm_shapes(True):
        paint(*part)
    if not pose.limbs_front:
        for part in leg_shapes(False):
            paint(*part)
    body = halves(ovoid(body_cx, body_cy, body_a, body_b, -pose.lean, egg=0.22), body_cy,
                  body_b, body_cx, body_a)
    if pose.limbs_front:
        paint(*body)
        for part in leg_shapes(False) + arm_shapes(False):
            paint(*part)
    else:
        melt([body] + arm_shapes(False))
    head_a = HEAD_R / math.sqrt(pose.head_squash)
    head_b = HEAD_R * 0.97 * pose.head_squash
    head_cy += HEAD_R * (1 - pose.head_squash) * 0.8  # it squashes onto the body
    paint(*halves(ovoid(head_cx, head_cy, head_a, head_b, -pose.tilt), head_cy, head_b,
                  head_cx, head_a))

    # The eyes, on the round of the head: big ovals a little tilted towards each other, glowing.
    eyes = np.zeros((HN, HN))
    for side in (-1, 1):
        longitude = turn + side * math.radians(31)
        if math.cos(longitude) < 0.15:
            continue
        squeeze = math.cos(longitude) ** 0.8
        ex = head_cx + HEAD_R * math.sin(longitude) + pose.look_x
        ey = head_cy + 2.2 + pose.look_y + math.sin(math.radians(pose.tilt)) * side * 4
        eyes = np.maximum(eyes, ovoid(ex, ey, 4.1 * squeeze, 5.3 * max(pose.blink, 0.06),
                                      -side * 14 * squeeze - pose.tilt)[0])
    # On the white half, a soft grey hollow around each eye, so that it shows.
    hollow = np.clip(blur(eyes, 2.0 * HS) * 2.4 - eyes, 0, 1) * layers["white"]
    rgb = layers["rgb"] * (1 - hollow[..., None] * 0.62)
    eye_glow = blur(eyes, 2.2 * HS)
    rgb = rgb * (1 - eyes[..., None]) + np.array([252, 253, 255]) * eyes[..., None]
    alpha = layers["alpha"]

    # The glow: strong around the white half, none around the black; and around the eyes.
    white_body = layers["white"] * layers["alpha"]
    halo = np.clip(blur(white_body, 5.5 * HS) * 0.85 + blur(white_body, 1.6 * HS) * 0.35, 0, 1)
    out_alpha = alpha + halo * (1 - alpha)
    out_rgb = (rgb * alpha[..., None] + np.array([236, 240, 255]) * (halo * (1 - alpha))[
        ..., None]) / np.maximum(out_alpha[..., None], 1e-4)
    shine = np.clip(eye_glow * 1.1 - eyes, 0, 1)
    out_rgb = out_rgb + (255 - out_rgb) * shine[..., None] * 0.85
    out_alpha = np.maximum(out_alpha, shine)
    return shrink(out_rgb, out_alpha, CELL_PX, CELL_PX)


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def follow_through(poses, looping=True):
    """Makes the soft shapes give with the motion: each limb bends against the way it turns
    (its tip lags behind), and stretches a little with its speed; the head squashes as the body
    squashes. Speeds are taken between the frames before and after (around the loop)."""
    count = len(poses)
    for index, pose in enumerate(poses):
        before = poses[(index - 1) % count if looping else max(index - 1, 0)]
        after = poses[(index + 1) % count if looping else min(index + 1, count - 1)]
        for part in pose.bend:
            speed = (getattr(after, part) - getattr(before, part)) / 2  # degrees a frame
            # Speeds in degrees a frame, at sixty frames a second.
            pose.bend[part] = -max(-0.9, min(0.9, speed * 0.18))
            pose.stretch[part] = 1 + min(0.12, abs(speed) * 0.024)
        pose.head_squash = 1 - (1 - pose.squash) * 0.9
    return poses


def idle_poses(count=160):
    """At rest, looking at us: he breathes, sways his head, his arms follow a little late, and
    he blinks once. Every motion is a whole number of waves over the loop: no jump."""
    poses = []
    for index in range(count):
        t = index / count
        breath = math.sin(2 * math.pi * t)
        late = math.sin(2 * math.pi * t - 0.7)
        blink = 1 - math.exp(-((t - 0.72) / 0.024) ** 2) * 0.96
        poses.append(Pose(squash=1 + 0.028 * breath, bob=-0.6 * breath,
                          tilt=3.2 * math.sin(2 * math.pi * t + 1.1),
                          turn=0.08 * math.sin(2 * math.pi * t + 2.0),
                          look_x=0.6 * math.sin(2 * math.pi * t + 2.0),
                          arm_w=-26 - 3.5 * late, arm_b=26 + 3.5 * late,
                          leg_w=-6 + 0.4 * breath, leg_b=6 - 0.4 * breath, blink=blink))
    return poses


def walk_poses(facing, count=48):
    """Two steps, the face and chest turned towards where he goes (he walks plainly, D32)."""
    poses = []
    swing = 32.0
    for index in range(count):
        p = index / count
        s, c = math.sin(2 * math.pi * p), math.cos(2 * math.pi * p)
        leg_w, leg_b = facing * swing * s, -facing * swing * s
        # The leg that swings forward is in the air: a little shorter.
        lift_w, lift_b = max(0.0, c) ** 1.5, max(0.0, -c) ** 1.5
        poses.append(Pose(turn=0.72 * facing, lean=6 * facing, leg_w=leg_w, leg_b=leg_b,
                          leg_len_w=LEG_L * (1 - 0.16 * lift_w),
                          leg_len_b=LEG_L * (1 - 0.16 * lift_b),
                          arm_w=-22 - facing * 24 * s, arm_b=22 - facing * 24 * s,
                          squash=1 + 0.045 * math.cos(4 * math.pi * p),
                          tilt=2.5 * facing + 1.5 * math.sin(4 * math.pi * p),
                          look_x=1.2 * facing))
    return poses


def charge_poses(count=32):
    """Space held: he crouches and lifts his arms towards the black hole over his head."""
    poses = []
    for index in range(count):
        k = smooth(index / (count - 1))
        poses.append(Pose(leg_w=-(6 + 16 * k), leg_b=6 + 16 * k,
                          leg_len_w=LEG_L * (1 - 0.24 * k), leg_len_b=LEG_L * (1 - 0.24 * k),
                          squash=1 - 0.1 * k, arm_w=-(26 + 128 * k), arm_b=26 + 128 * k,
                          look_y=-2.2 * k, tilt=0))
    return poses


def rise_poses(count=24):
    poses = []
    for index in range(count):
        sway = math.sin(2 * math.pi * index / count)
        poses.append(Pose(ground=False, squash=1.07, leg_w=-3 + 3 * sway, leg_b=3 + 3 * sway,
                          arm_w=-(148 + 6 * sway), arm_b=148 - 6 * sway, look_y=-1.6,
                          tilt=1.5 * sway))
    return poses


def fall_poses(count=24):
    poses = []
    for index in range(count):
        sway = math.sin(2 * math.pi * index / count)
        poses.append(Pose(ground=False, squash=0.97, leg_w=-14 - 4 * sway, leg_b=14 - 4 * sway,
                          arm_w=-(100 + 10 * sway), arm_b=100 - 10 * sway, look_y=1.6,
                          tilt=-1.5 * sway))
    return poses


def float_poses(count=96):
    """In space, nothing pulls him: he floats, arms spread, legs apart, breathing slowly, his
    limbs drifting a little (D26). Every motion is a whole number of waves over the loop."""
    poses = []
    for index in range(count):
        t = index / count
        breath = math.sin(2 * math.pi * t)
        late = math.sin(2 * math.pi * t - 0.8)
        poses.append(Pose(ground=False, squash=1 + 0.02 * breath, bob=-0.8 * breath,
                          tilt=2.5 * math.sin(2 * math.pi * t + 0.6),
                          leg_w=-23 - 2.5 * late, leg_b=23 + 2.5 * late,
                          arm_w=-(62 + 5 * late), arm_b=62 + 5 * breath, look_y=0.4))
    return poses


POSE_NUMBERS = ["turn", "x", "bob", "squash", "lean", "tilt", "head_drop", "leg_w", "leg_b",
                "leg_len_w", "leg_len_b", "arm_w", "arm_b", "blink", "look_x", "look_y"]


def between(a, b, count, extra=None):
    """count poses from a to b (both kept), eased in and out; extra(k) adds to each, k from 0 to
    1, what the passage itself does (a dip, a hop, a stretch)."""
    poses = []
    for index in range(count):
        k = smooth(index / (count - 1))
        values = {name: getattr(a, name) * (1 - k) + getattr(b, name) * k
                  for name in POSE_NUMBERS}
        values["ground"] = a.ground if k < 0.5 else b.ground
        if extra is not None:
            for name, value in extra(index / (count - 1)).items():
                values[name] = values[name] + value
        poses.append(Pose(**values))
    return poses


def bump(k):
    """0 at both ends, 1 in the middle."""
    return math.sin(math.pi * k)


def start_poses(facing):
    """From rest to walking: he turns his face and chest, leans in, and the first leg goes."""
    return between(idle_poses()[0], walk_poses(facing)[0], 16,
                   lambda k: {"squash": -0.05 * bump(k), "lean": 3 * facing * bump(k)})


def stop_poses(facing):
    """From walking to rest: he leans back a little to stop, then turns to face us."""
    return between(walk_poses(facing)[0], idle_poses()[0], 16,
                   lambda k: {"lean": -5 * facing * bump(k), "squash": 0.04 * bump(k),
                              "arm_w": 12 * facing * bump(k), "arm_b": 12 * facing * bump(k)})


def turn_poses(facing):
    """Walking one way, then the other: a little hop as he turns through facing us."""
    return between(walk_poses(-facing)[0], walk_poses(facing)[0], 16,
                   lambda k: {"bob": -2.5 * bump(k), "squash": 0.05 * bump(k),
                              "arm_w": -10 * bump(k), "arm_b": 10 * bump(k)})


def land_poses():
    """Landing: the body gives (legs bent, body squashed, arms out), comes up a little too far,
    then settles."""
    crouch = Pose(squash=0.8, bob=3, leg_w=-24, leg_b=24, leg_len_w=LEG_L * 0.78,
                  leg_len_b=LEG_L * 0.78, arm_w=-62, arm_b=62, look_y=1.5, tilt=0)
    rebound = Pose(squash=1.05, arm_w=-20, arm_b=20)
    return (between(fall_poses()[0], crouch, 6) + between(crouch, rebound, 8)[1:] +
            between(rebound, idle_poses()[0], 8)[1:])


def apex_poses():
    """At the top of a jump: the arms come down, the legs part, he looks down."""
    return between(rise_poses()[0], fall_poses()[0], 12)


def leap_poses():
    """Letting the charge go: he stretches up out of his crouch."""
    return between(charge_poses()[-1], rise_poses()[0], 8, lambda k: {"squash": 0.12 * bump(k)})


def side_legs(facing, front, back, front_len=1.0, back_len=1.0):
    """The leg angles and lengths of a leap to one side: front is the angle of the leg ahead
    (towards where he goes), back of the one behind. The leg ahead is the one on that side."""
    ahead, behind = facing * front, facing * back
    if facing > 0:  # the black leg is on the right
        return {"leg_b": ahead, "leg_w": behind, "leg_len_b": LEG_L * front_len,
                "leg_len_w": LEG_L * back_len}
    return {"leg_w": ahead, "leg_b": behind, "leg_len_w": LEG_L * front_len,
            "leg_len_b": LEG_L * back_len}


def side_rise_poses(facing, count=24):
    """A leap to one side: the face and chest turned that way, the leg ahead drawn up, the one
    behind stretched back, the arm ahead reaching up and forward."""
    poses = []
    for index in range(count):
        sway = math.sin(2 * math.pi * index / count)
        legs = side_legs(facing, 40 + 4 * sway, -24 + 3 * sway, 0.78, 1.0)
        ahead_arm = facing * (125 + 8 * sway)
        behind_arm = -facing * (55 + 6 * sway)
        arms = ({"arm_b": ahead_arm, "arm_w": behind_arm} if facing > 0 else
                {"arm_w": ahead_arm, "arm_b": behind_arm})
        poses.append(Pose(ground=False, squash=1.06, turn=0.72 * facing, lean=9 * facing,
                          look_x=1.4 * facing, look_y=-1.0, tilt=3 * facing, **legs, **arms))
    return poses


def side_fall_poses(facing, count=24):
    """Coming down to one side: the legs reach ahead for the ground, the arms open."""
    poses = []
    for index in range(count):
        sway = math.sin(2 * math.pi * index / count)
        legs = side_legs(facing, 24 + 3 * sway, 8 - 3 * sway)
        poses.append(Pose(ground=False, squash=0.98, turn=0.72 * facing, lean=-3 * facing,
                          arm_w=-(100 + 10 * sway), arm_b=100 - 10 * sway, look_x=1.2 * facing,
                          look_y=1.6, tilt=-2 * facing, **legs))
    return poses


def side_charge_poses(facing, count=32):
    """Space held while going one way: he crouches turned that way, leaning in, his arms swung
    back to throw himself forward."""
    poses = []
    for index in range(count):
        k = smooth(index / (count - 1))
        legs = side_legs(facing, 14 + 18 * k, -(8 + 14 * k), 1 - 0.26 * k, 1 - 0.18 * k)
        back = -facing * (30 + 70 * k)
        arms = {"arm_w": back - 12 * facing, "arm_b": back + 12 * facing}
        poses.append(Pose(turn=0.72 * facing, lean=(6 + 8 * k) * facing, squash=1 - 0.1 * k,
                          look_x=1.4 * facing, look_y=-0.6 * k, tilt=2 * facing, **legs,
                          **arms))
    return poses


def side_leap_poses(facing):
    """Letting the charge go while going one way: he unfolds forward and up."""
    return between(side_charge_poses(facing)[-1], side_rise_poses(facing)[0], 8,
                   lambda k: {"squash": 0.1 * bump(k), "lean": 4 * facing * bump(k)})


def side_apex_poses(facing):
    return between(side_rise_poses(facing)[0], side_fall_poses(facing)[0], 12)


# The animations of the hero: (name, frames, ticks per frame), in the order of the atlas. One frame
# a tick: sixty pictures a second, a new one at every step of the game.
HERO_CLIPS = [("idle", follow_through(idle_poses()), 1),
              ("walk_right", follow_through(walk_poses(1)), 1),
              ("walk_left", follow_through(walk_poses(-1)), 1),
              ("charge", follow_through(charge_poses(), looping=False), 1),
              ("rise", follow_through(rise_poses()), 1), ("fall", follow_through(fall_poses()), 1),
              ("rise_right", follow_through(side_rise_poses(1)), 1),
              ("rise_left", follow_through(side_rise_poses(-1)), 1),
              ("fall_right", follow_through(side_fall_poses(1)), 1),
              ("fall_left", follow_through(side_fall_poses(-1)), 1),
              ("charge_right", follow_through(side_charge_poses(1), looping=False), 1),
              ("charge_left", follow_through(side_charge_poses(-1), looping=False), 1)]
# The transitions between them (sprite2d): (name, frames, ticks per frame, from, to), to None
# meaning any clip. They follow the clips in the atlas. Frames given as a name use the frames of
# that transition again (a landing from a side jump is a landing).
HERO_TRANSITIONS = [
    ("start_right", follow_through(start_poses(1), False), 1, "idle", "walk_right"),
    ("start_left", follow_through(start_poses(-1), False), 1, "idle", "walk_left"),
    ("stop_right", follow_through(stop_poses(1), False), 1, "walk_right", "idle"),
    ("stop_left", follow_through(stop_poses(-1), False), 1, "walk_left", "idle"),
    ("turn_left", follow_through(turn_poses(-1), False), 1, "walk_right", "walk_left"),
    ("turn_right", follow_through(turn_poses(1), False), 1, "walk_left", "walk_right"),
    ("land", follow_through(land_poses(), False), 1, "fall", None),
    ("land_from_right", "land", 1, "fall_right", None),
    ("land_from_left", "land", 1, "fall_left", None),
    ("apex", follow_through(apex_poses(), False), 1, "rise", "fall"),
    ("apex_right", follow_through(side_apex_poses(1), False), 1, "rise_right", "fall_right"),
    ("apex_left", follow_through(side_apex_poses(-1), False), 1, "rise_left", "fall_left"),
    ("leap", follow_through(leap_poses(), False), 1, "charge", "rise"),
    ("leap_right", follow_through(side_leap_poses(1), False), 1, "charge_right", "rise_right"),
    ("leap_left", follow_through(side_leap_poses(-1), False), 1, "charge_left", "rise_left"),
]



def passages():
    """Every other passage he can make between two clips (D29): from standing or walking into a
    fall, a landing that goes on walking, a turn to the other side in the air, a jump that comes
    down on the other side... each from the pose the first clip starts with (ends with, for a
    charge) to the one the second starts with, eased, as the walk's are. With the Animator's
    finish, each plays to its end: no jump from the middle of one."""
    clips = {name: poses for name, poses, _ in HERO_CLIPS}
    start = {name: poses[0] for name, poses in clips.items()}
    end = {name: poses[-1] for name, poses in clips.items()}
    crouch = Pose(squash=0.8, bob=3, leg_w=-24, leg_b=24, leg_len_w=LEG_L * 0.78,
                  leg_len_b=LEG_L * 0.78, arm_w=-62, arm_b=62, look_y=1.5, tilt=0)

    def landing_into(source, target):
        """The body gives as he lands, then he goes on into the target (walking, standing)."""
        low = between(crouch, target, 3)[1]
        return between(source, low, 6) + between(low, target, 11)[1:]

    ground, rise = ["idle", "walk_right", "walk_left"], ["rise", "rise_right", "rise_left"]
    fall, charge = ["fall", "fall_right", "fall_left"], ["charge", "charge_right", "charge_left"]
    known = {(source, target) for _, _, _, source, target in HERO_TRANSITIONS}
    made = []

    def add(source, target, poses):
        if (source, target) not in known:
            made.append((f"{source}_to_{target}", follow_through(poses, False), 1, source,
                         target))
            known.add((source, target))

    for source in ground:
        for target in fall:
            add(source, target, between(start[source], start[target], 10))
        for target in charge:
            add(source, target, between(start[source], start[target], 6))
    for source in fall:
        for target in ("walk_right", "walk_left"):
            add(source, target, landing_into(start[source], start[target]))
        for target in fall:
            if target != source:
                add(source, target, between(start[source], start[target], 10))
    for source in rise:
        for target in ground:
            add(source, target, landing_into(start[source], start[target]))
        for target in rise:
            if target != source:
                add(source, target, between(start[source], start[target], 10))
        for target in fall:
            add(source, target, between(start[source], start[target], 12))
    for source in charge:
        for target in rise:
            add(source, target, between(end[source], start[target], 8,
                                        lambda k: {"squash": 0.1 * bump(k)}))
    return made


HERO_TRANSITIONS += passages()


# In space (D26, D30): its own set of animations: floating when he hardly moves, flying the way
# he goes (up: the arms of a jump; down: those of a fall; to one side: a leap to that side), each
# with a passage to every other, and from his flight up into orbit.
SPACE_FLOAT = follow_through(float_poses())
SPACE_STILL = 70  # slower than this along both axes: he floats
# (name, the hero clip whose frames it plays or None for its own, priority, field, min, max)
SPACE_CLIPS = [("fly", "fall", 0, None, None, None),
               ("fly_up", "rise", 4, "transform2d.Velocity.y", None, -SPACE_STILL),
               ("fly_right", "rise_right", 5, "transform2d.Velocity.x", SPACE_STILL, None),
               ("fly_left", "rise_left", 5, "transform2d.Velocity.x", None, -SPACE_STILL),
               ("float", None, 10, None, None, None)]
SPACE_IDS = {"float": 101, "fly": 102, "fly_up": 103, "fly_right": 104, "fly_left": 105}


def space_passages():
    """Every passage of the space set (name, frames, ticks, (from set, from clip), to clip)."""
    start = {"float": SPACE_FLOAT[0], "fly": fall_poses()[0], "fly_up": rise_poses()[0],
             "fly_right": side_rise_poses(1)[0], "fly_left": side_rise_poses(-1)[0]}
    hero = {"rise": rise_poses()[0], "rise_right": side_rise_poses(1)[0],
            "rise_left": side_rise_poses(-1)[0]}
    made = []
    for source, pose in start.items():
        for target in start:
            if target != source:
                count = 16 if "float" in (source, target) else 12
                made.append((f"{source}_to_{target}",
                             follow_through(between(pose, start[target], count), False), 1,
                             ("hero_space", source), target))
    for source, pose in hero.items():
        for target in start:
            made.append((f"{source}_into_{target}",
                         follow_through(between(pose, start[target], 14), False), 1,
                         ("hero", source), target))
    return made


SPACE_TRANSITIONS = space_passages()

HERO_COLUMNS = 40  # 6400 pixels wide (under 8192 both ways)


def hero_sheet():
    frames = []
    for clip in HERO_CLIPS + HERO_TRANSITIONS:
        if not isinstance(clip[1], str):
            frames += [hero_frame(pose) for pose in clip[1]]
    frames += [hero_frame(pose) for pose in SPACE_FLOAT]
    for clip in SPACE_TRANSITIONS:
        frames += [hero_frame(pose) for pose in clip[1]]
    return sheet_of(frames, HERO_COLUMNS, CELL_PX, CELL_PX)


def hands_of(pose):
    """Where the white and the black hands of a pose are (the tips of the arms, as hero_frame
    lays them), in pixels from the middle of its cell."""
    cx = CELL / 2 + pose.x
    reach = max(math.cos(math.radians(pose.leg_w)) * pose.leg_len_w,
                math.cos(math.radians(pose.leg_b)) * pose.leg_len_b)
    hip_y = (FEET - reach + 3 if pose.ground else FEET - LEG_L + 2) + pose.bob
    body_b = BODY_B * pose.squash
    body_a = BODY_A / math.sqrt(pose.squash)
    lean = math.radians(pose.lean)
    body_cx = cx + math.sin(lean) * body_b * 0.6
    body_cy = hip_y - body_b * 0.62
    shoulder_y = body_cy - body_b * 0.56
    shoulder_dx = body_a * 0.62 * math.cos(math.radians(pose.turn * 38))
    made = []
    for jx, angle, part in ((body_cx - shoulder_dx + math.sin(lean) * 8, pose.arm_w, "arm_w"),
                            (body_cx + shoulder_dx + math.sin(lean) * 8, pose.arm_b, "arm_b")):
        a = math.radians(angle)
        length = ARM_L * pose.stretch[part] * 0.85  # the hand, a little in from the tip
        made.append([round((jx + math.sin(a) * length - CELL / 2) * CELL_PX / CELL, 1),
                     round((shoulder_y + math.cos(a) * length - CELL / 2) * CELL_PX / CELL, 1)])
    return made


def hero_poses():
    """The poses of the hero's atlas, in the order of its cells (as hero_sheet draws them)."""
    poses = []
    for clip in HERO_CLIPS + HERO_TRANSITIONS:
        if not isinstance(clip[1], str):
            poses += list(clip[1])
    poses += list(SPACE_FLOAT)
    for clip in SPACE_TRANSITIONS:
        poses += list(clip[1])
    return poses


def hero_points():
    """The named points of the hero's cells (sprite2d atlas points): his two hands, so that what
    is in a hand stays in it whatever he does (the hand of a power, follow2d.Follow.point)."""
    hands = [hands_of(pose) for pose in hero_poses()]
    return {"hand_white": [white for white, _ in hands],
            "hand_black": [black for _, black in hands]}


def hero_curled():
    """The hero asleep, as he drifts in his barrier: floating as in Martin's picture, limbs loose,
    eyes shut."""
    pose = Pose(ground=False, tilt=-7, lean=-4, blink=0.06, look_y=1.2, leg_w=-14, leg_b=10,
                leg_len_w=LEG_L * 0.95, arm_w=-38, arm_b=30, bob=-6)
    return hero_frame(pose)


# ---------------------------------------------------------------------------------------------
# The powers

# The powers (GDD §6), in the order of the game's power list; the last ones are what two hands make
# together. A hand that uses its power glows in its colour (GDD §3).
POWERS = ["black", "white", "blue", "green", "red", "yellow", "orange", "violet", "pink",
          "harvest", "panorama", "analysis", "green_source", "anti_green"]
POWER_COLOURS = {"black": (14, 14, 16), "white": (240, 240, 236), "blue": (70, 130, 230),
                 "green": (80, 190, 110), "red": (220, 60, 50), "yellow": (240, 210, 80),
                 "orange": (240, 140, 50), "violet": (150, 90, 210), "pink": (240, 130, 190)}
ORB = 64  # one picture of a hand's glow, in pixels


def orbs():
    """One glow for each power a hand can hold (the black one a tiny black hole), then nothing
    for an empty hand: the cells of the orb atlas, chosen by the power of the hand."""
    y, x = np.mgrid[0:ORB, 0:ORB].astype(np.float64)
    r = np.hypot(x - ORB / 2 + 0.5, y - ORB / 2 + 0.5) / (ORB / 2)
    frames = []
    for name, colour in POWER_COLOURS.items():
        glow = np.clip(1 - r, 0, 1) ** 2.2
        core = np.clip((0.32 - r) / 0.08, 0, 1)
        if name == "black":
            ring = np.exp(-((r - 0.34) / 0.06) ** 2)
            alpha = np.clip(core + ring + glow * 0.5, 0, 1)
            tone = np.clip(ring * 255 + glow * 120, 0, 255) * (1 - core)
            rgb = np.dstack([tone * 0.92, tone * 0.95, tone])
        else:
            alpha = np.clip(core + glow * 0.8, 0, 1)
            rgb = np.dstack([np.full_like(r, c) for c in colour]) * 0.7 + 255 * 0.3 * core[
                ..., None]
        frames.append(to_image(rgb, alpha))
    frames.append(Image.new("RGBA", (ORB, ORB), (0, 0, 0, 0)))
    return sheet_of(frames, len(frames), ORB, ORB)


HOLE = 512  # the picture of a black hole, drawn for a radius of 1 (a sprite 2 units wide)
HEART = 0.4  # the share of the radius that swallows (attractor2d inner)


def swirl(r, theta, seed, arms=120, t=0.0, wind=1.6):
    """Streaks turning around a centre, 0 to 1, as matter falling into a black hole: many thin
    ones wound tight around it. At t (0 to 1, a loop) each streak swells and fades in its own
    time, so that they seem to come and go as they turn."""
    rng = np.random.default_rng(seed)
    total = np.zeros_like(r)
    log_r = np.log(np.maximum(r, 1e-3))
    for k in range(8, arms):
        breathe = 0.55 + 0.45 * math.sin(2 * math.pi * (t * rng.integers(1, 3)) +
                                         rng.uniform(0, 2 * math.pi))
        total += rng.uniform(0.2, 1.0) * breathe / math.sqrt(k) * np.sin(
            k * theta + wind * k * log_r + rng.uniform(0, 2 * math.pi))
    total /= np.abs(total).max()
    return np.clip(0.5 + 0.5 * total, 0, 1)


HOLE_FRAMES = 24  # the black hole's loop: its streaks breathe as it turns (D29)
HOLE_CELL = 384  # ... each frame this many pixels


def black_hole(t=0.0, size=HOLE):
    """A black hole (docs: "Les trous noirs"): a black heart, a thin ring of light hugging it,
    fine bright streaks wound tight around it, close to the ring (D29), and a faint halo out to
    the edge of its pull. At t (0 to 1, a loop), the streaks reach out and draw back, each in
    its own time. It is turned as it plays, so the streaks spin."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float64)
    dx, dy = x - size / 2 + 0.5, y - size / 2 + 0.5
    r = np.hypot(dx, dy) / (size / 2)
    theta = np.arctan2(dy, dx)
    streaks = swirl(r, theta, 5, t=t)
    # How far the streaks reach, all round: it wavers along the ring and in time.
    reach = (1 + 0.3 * np.sin(3 * theta + 2 * math.pi * t) +
             0.18 * np.sin(5 * theta - 4 * math.pi * t + 1.0) +
             0.12 * np.sin(8 * theta + 2 * math.pi * t + 2.0))
    core = np.clip((HEART - r) / 0.012, 0, 1)
    photon = np.exp(-((r - HEART - 0.01) / 0.01) ** 2)
    disc = np.exp(-((r - HEART - 0.035) / (0.04 * reach)) ** 2) * (0.2 + 1.0 * streaks ** 3)
    outer = np.exp(-((r - HEART - 0.085) / (0.05 * reach)) ** 2) * streaks ** 5 * 0.45
    halo = np.clip(1 - (r - HEART) / (1 - HEART), 0, 1) ** 2.6 * 0.38
    # One side of the disc a little brighter, as it comes towards us.
    side = 1 + 0.25 * np.cos(theta + 2.3)
    light = np.clip((photon * 1.1 + disc * side + outer) * (1 - core), 0, 1.4)
    alpha = np.clip(core + light + halo, 0, 1) * np.clip((1 - r) * 12, 0, 1)
    cold = np.array([200, 222, 255])
    warm = np.array([210, 200, 185])
    rgb = (cold[None, None, :] * np.clip(light, 0, 1)[..., None] +
           warm[None, None, :] * (halo * (1 - np.clip(light, 0, 1)))[..., None])
    rgb = rgb / np.maximum(np.clip(light, 0, 1) + halo * (1 - np.clip(light, 0, 1)), 1e-4)[
        ..., None]
    rgb = rgb * np.clip(light + halo * 0.6, 0, 1)[..., None] / np.maximum(alpha, 1e-4)[..., None]
    rgb = np.minimum(rgb + 255 * np.clip(photon - 0.6, 0, 1)[..., None], 255)
    rgb = rgb * (1 - core[..., None])
    return to_image(rgb, alpha)


def black_holes():
    """The loop of a black hole, HOLE_FRAMES frames (cells of the black_hole atlas)."""
    frames = [black_hole(index / HOLE_FRAMES, HOLE_CELL) for index in range(HOLE_FRAMES)]
    return sheet_of(frames, 6, HOLE_CELL, HOLE_CELL)


# Every black hole drawn plays the loop (sprite2d).
HOLE_LOOP = {"sprite2d.SpriteAnimation": {"first_frame": 0, "frame_count": HOLE_FRAMES,
                                          "ticks_per_frame": 3, "looping": True}}


BARRIER = 512  # a cell of the barrier atlas


def bubble(strength=1.0, size=BARRIER):
    """A bubble of the white (docs: "La barrière"): clear glass, a bright rim thicker at the
    edge, a light on its top, the reflection of the ground in its bottom, faint hexagons."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float64)
    nx, ny = (x - size / 2 + 0.5) / (size / 2), (y - size / 2 + 0.5) / (size / 2)
    edge = 0.93
    r = np.hypot(nx, ny) / edge
    inside = np.clip((1 - r) * size * 0.5, 0, 1)
    fresnel = np.clip((r - 0.45) / 0.55, 0, 1) ** 2.4
    rim = np.exp(-((r - 0.985) / 0.022) ** 2)
    # The glow outside fades out before the edge of the cell, so that no square shows.
    border = np.clip((1 - np.maximum(np.abs(nx), np.abs(ny))) / 0.06, 0, 1)
    outer = np.exp(-np.clip(r - 1, 0, None) / 0.035) * (r > 1) * 0.55 * border
    top = np.exp(-(((nx + 0.3) / 0.38) ** 2 + ((ny + 0.62) / 0.13) ** 2)) * 0.45
    bottom = np.exp(-((nx / 0.6) ** 2 + ((ny - 0.55) / 0.16) ** 2)) * 0.22
    scale = 22.0
    px, py = x / scale, y / scale
    q = px * math.sqrt(3) / 3 - py / 3
    hexes = np.abs(((q + py * 2 / 3 / 2) % 1) - 0.5) + np.abs(((py * 2 / 3) % 1) - 0.5)
    lines = np.clip(1 - np.abs(hexes - 0.5) * 9, 0, 1) * 0.07 * fresnel
    light = inside * (0.07 + 0.62 * fresnel + top + bottom + lines) + rim * 1.0 + outer
    alpha = np.clip(light * strength, 0, 1)
    tint = np.clip(fresnel * 0.6 + rim, 0, 1)
    rgb = np.dstack([175 + 65 * tint, 215 + 40 * tint, 212 + 38 * tint])
    return to_image(rgb, alpha)


BUTTON = (512, 128)  # a cell of the button atlas


def button(focused):
    """A button of the menus: a long capsule of glass, like a flattened bubble; focused, its rim
    is bright and light fills it."""
    width, height = BUTTON
    y, x = np.mgrid[0:height, 0:width].astype(np.float64)
    half = height / 2 - 6
    # The distance to the capsule's middle segment, as a share of its half height.
    cx = np.clip(x, half + 6, width - half - 6)
    r = np.hypot(x - cx, y - height / 2) / half
    inside = np.clip((1 - r) * half * 0.6, 0, 1)
    rim = np.exp(-((r - 0.97) / (0.05 if focused else 0.035)) ** 2)
    border = np.clip(np.minimum(np.minimum(x, width - 1 - x), np.minimum(y, height - 1 - y))
                     / 22.0, 0, 1)
    outer = (np.exp(-np.clip(r - 1, 0, None) / 0.07) * (r > 1) * (0.5 if focused else 0.15)
             * border ** 2)
    sheen = np.exp(-((y - height * 0.3) / (height * 0.12)) ** 2) * inside * 0.12
    fill = inside * ((0.22 + 0.25 * r ** 3) if focused else (0.06 + 0.1 * r ** 3))
    alpha = np.clip(fill + sheen + rim * (1.0 if focused else 0.55) + outer, 0, 1)
    rgb = np.dstack([np.full_like(r, 236), np.full_like(r, 244), np.full_like(r, 248)])
    return to_image(rgb, alpha)


ROW = (1024, 64)  # a cell of the atlas of the lines of the options


def option_row(focused):
    """A line of the options: a thin rule of light under it; focused, a soft band of light
    across it, brighter on the left."""
    width, height = ROW
    y, x = np.mgrid[0:height, 0:width].astype(np.float64)
    across = np.clip(np.minimum(x, width - 1 - x) / 90.0, 0, 1) ** 1.5
    rule = np.exp(-((y - (height - 5)) / 1.6) ** 2) * across * (0.55 if focused else 0.22)
    band = 0.0
    if focused:
        middle = np.exp(-((y - height / 2) / (height * 0.32)) ** 4)
        band = middle * across * (0.10 + 0.14 * np.exp(-x / (width * 0.35)))
    alpha = np.clip(rule + band, 0, 1)
    rgb = np.dstack([np.full_like(x, 236), np.full_like(x, 244), np.full_like(x, 248)])
    return to_image(rgb, alpha)


def wall_pane(size=BARRIER):
    """A wall of the white: a flat pane of glass seen edge on, its two faces bright and the
    inside clear. Stretched along its length, it stays the same across."""
    y = np.mgrid[0:size, 0:size][0].astype(np.float64)
    v = np.abs(y - size / 2 + 0.5) / (size / 2)  # 0 in the middle, 1 at the faces
    faces = np.exp(-((v - 0.86) / 0.07) ** 2)
    core = np.exp(-(v / 0.12) ** 2) * 0.35
    inside = np.clip((0.92 - v) * 20, 0, 1) * 0.22
    alpha = np.clip(faces + core + inside, 0, 1) * np.clip((1 - v) * 30, 0, 1)
    tint = np.clip(faces + core, 0, 1)
    rgb = np.dstack([180 + 70 * tint, 220 + 35 * tint, 218 + 37 * tint])
    return to_image(rgb, alpha)


def barriers():
    """The cells of the barrier atlas: a bubble, a wall, what a hand is about to raise."""
    return sheet_of([bubble(), wall_pane(), bubble(0.45)], 3, BARRIER, BARRIER)


def harvest():
    """The harvest: a bubble with a small black hole turning in its middle, which swallows
    everything inside and sorts it (GDD §7)."""
    glass = np.asarray(bubble(0.8, HOLE), dtype=np.float64) / 255.0
    small = np.asarray(black_hole().resize((HOLE // 3, HOLE // 3), Image.LANCZOS),
                       dtype=np.float64) / 255.0
    core = np.zeros_like(glass)
    o = HOLE // 2 - HOLE // 6
    core[o:o + small.shape[0], o:o + small.shape[1]] = small
    alpha = np.clip(glass[..., 3] + core[..., 3] * (1 - glass[..., 3]), 0, 1)
    rgb = (glass[..., :3] * glass[..., 3:4] * (1 - core[..., 3:4]) +
           core[..., :3] * core[..., 3:4])
    rgb = rgb / np.maximum(alpha[..., None], 1e-6)
    return to_image(rgb * 255, alpha)


ROCK_PX = 96  # pixels of a rock picture, for a 40-unit sprite
ROCK = 40


def rock(seed, colour=(46, 46, 50), light=(150, 152, 158), spiral=False):
    """A rock (matter) or a fossil (carbon): a lumpy stone, lit from above."""
    rng = np.random.default_rng(seed)
    n = ROCK_PX * SUPER
    mask_picture = Image.new("L", (n, n), 0)
    points = []
    for i in range(14):
        t = 2 * math.pi * i / 14
        radius = 0.36 * rng.uniform(0.78, 1.05)
        points.append(((0.5 + radius * math.cos(t)) * n, (0.56 + radius * 0.78 * math.sin(t)) * n))
    ImageDraw.Draw(mask_picture).polygon(points, fill=255)
    mask = blur(np.asarray(mask_picture, dtype=np.float64) / 255.0, n * 0.012)
    mask = np.clip((mask - 0.5) * 6 + 0.5, 0, 1)
    shade = np.clip(blur(mask, n * 0.05) * 1.8 - 0.5, 0, 1)
    up = np.clip(mask - np.roll(blur(mask, n * 0.02), int(n * 0.05), axis=0), 0, 1) * 2.5
    base = np.array(colour, dtype=np.float64)
    lit = np.array(light, dtype=np.float64)
    tone = np.clip(up + shade * 0.25, 0, 1)[..., None]
    rgb = base * (1 - tone) + lit * tone
    grain = noise(n, n, seed + 3, ((24, 1.0), (8, 0.6), (3, 0.4)))
    rgb = rgb * (0.85 + 0.3 * grain[..., None])
    if spiral:
        spiral_picture = Image.new("L", (n, n), 0)
        draw = ImageDraw.Draw(spiral_picture)
        cx, cy = 0.5 * n, 0.57 * n
        line = []
        for i in range(120):
            t = i / 119 * 3.4 * math.pi
            radius = (0.012 + t * 0.022) * n
            line.append((cx + radius * math.cos(t), cy + radius * 0.8 * math.sin(t)))
        draw.line(line, fill=255, width=max(2, n // 120))
        groove = blur(np.asarray(spiral_picture, dtype=np.float64) / 255.0, 1.5) * mask
        rgb = rgb * (1 - 0.45 * groove[..., None])
    return shrink(rgb, mask, ROCK_PX, ROCK_PX)


def alloy_rock(seed):
    """A stone made one with the White (an alloy): the same lumpy stone, paler, its cracks filled
    with veins of white light, a pearly sheen."""
    rng = np.random.default_rng(seed)
    stone = np.asarray(rock(seed, colour=(70, 72, 80), light=(206, 210, 222)),
                       dtype=np.float64)
    h, w = stone.shape[:2]
    veins = Image.new("L", (w * 4, h * 4), 0)
    draw = ImageDraw.Draw(veins)
    for _ in range(9):  # veins that wander across it, branching
        px, py = rng.uniform(0.2, 0.8) * w * 4, rng.uniform(0.25, 0.85) * h * 4
        heading = rng.uniform(0, 2 * math.pi)
        for _ in range(int(rng.integers(5, 10))):
            heading += rng.uniform(-0.8, 0.8)
            step = rng.uniform(0.04, 0.09) * w * 4
            nx_, ny_ = px + step * math.cos(heading), py + step * math.sin(heading)
            draw.line([(px, py), (nx_, ny_)], fill=255, width=max(2, w // 12))
            px, py = nx_, ny_
    lines = np.asarray(veins.resize((w, h), Image.LANCZOS), dtype=np.float64) / 255.0
    glow = blur(lines, 2.0)
    alpha = stone[..., 3] / 255.0
    rgb = stone[..., :3] * (1 - lines[..., None] * 0.9) + np.array([250, 252, 255]) * (
        lines[..., None] * 0.9) + np.array([200, 220, 255]) * glow[..., None] * 0.5
    return to_image(np.clip(rgb, 0, 255), alpha)


INVENTORY = 128


def inventory_bubbles():
    """What the body keeps (GDD §7, inventory): a bubble for each resource, drawn full; its size
    shows how much there is. Matter is a black hole, carbon a white light, each in glass."""
    frames = []
    glass = np.asarray(bubble(0.9, INVENTORY), dtype=np.float64) / 255.0
    y, x = np.mgrid[0:INVENTORY, 0:INVENTORY].astype(np.float64)
    r = np.hypot(x - INVENTORY / 2 + 0.5, y - INVENTORY / 2 + 0.5) / (INVENTORY / 2 * 0.93)
    for fill in (14, 236):
        inside = np.clip((0.9 - r) * 40, 0, 1)
        alpha = np.clip(glass[..., 3] + inside * 0.92, 0, 1)
        rgb = glass[..., :3] * 255 * glass[..., 3:4] + fill * inside[..., None] * (
            1 - glass[..., 3:4])
        rgb = rgb / np.maximum(alpha[..., None], 1e-4)
        frames.append(to_image(rgb, alpha))
    return sheet_of(frames, 2, INVENTORY, INVENTORY)


FONT_GLYPHS = (" !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`"
               "abcdefghijklmnopqrstuvwxyz{|}~àâäçéèêëîïôöùûüÿœÀÉÈÊÇ«»…’←→↑↓·")
FONT_W, FONT_H = 32, 64


# Ubuntu Mono (Ubuntu Font Licence, fonts/UFL.txt), kept here so that the letters come out the
# same on every machine.
FONT_FILE = os.path.join(HERE, "fonts", "UbuntuMono-Regular.ttf")
FONT_SIZE = 56
FONT_BASELINE = 0.79  # of the cell's height, from its top: room for the tails of g, j, p, q, y
ARROWS_DRAWN = {"←": (-1, 0), "→": (1, 0), "↑": (0, -1), "↓": (0, 1)}  # the font has none


def arrow_cell(direction, width, height, baseline):
    """An arrow drawn as the font would (it has none): a stroke as thick as a letter's, around
    the middle of the small letters."""
    cell = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(cell)
    dx, dy = direction
    stroke = FONT_SIZE * SUPER * 0.085
    cx, cy = width / 2, baseline - FONT_SIZE * SUPER * 0.27
    half = (width * 0.42) if dx else (FONT_SIZE * SUPER * 0.3)
    head = FONT_SIZE * SUPER * 0.2
    tip = (cx + dx * half, cy + dy * half)
    back = (cx - dx * half, cy - dy * half)
    neck = (tip[0] - dx * head * 0.9, tip[1] - dy * head * 0.9)
    across = (-dy, dx)
    draw.line([back, neck], fill=255, width=round(stroke))
    draw.polygon([tip, (neck[0] + across[0] * head * 0.75, neck[1] + across[1] * head * 0.75),
                  (neck[0] - across[0] * head * 0.75, neck[1] - across[1] * head * 0.75)],
                 fill=255)
    return cell


def save_font():
    """The letters of the texts, each in a cell of FONT_W by FONT_H, white on clear, on one
    baseline low enough that the tails of the letters stay inside."""
    face = ImageFont.truetype(FONT_FILE, FONT_SIZE * SUPER)
    width, height = FONT_W * SUPER, FONT_H * SUPER
    baseline = height * FONT_BASELINE
    sheet = Image.new("RGBA", (FONT_W * len(FONT_GLYPHS), FONT_H), (0, 0, 0, 0))
    for index, glyph in enumerate(FONT_GLYPHS):
        if glyph in ARROWS_DRAWN:
            cell = arrow_cell(ARROWS_DRAWN[glyph], width, height, baseline)
        else:
            cell = Image.new("L", (width, height), 0)
            ImageDraw.Draw(cell).text((width / 2, baseline), glyph, fill=255, font=face,
                                      anchor="ms")
        alpha = cell.resize((FONT_W, FONT_H), Image.LANCZOS)
        letter = Image.new("RGBA", (FONT_W, FONT_H), (255, 255, 255, 0))
        letter.putalpha(alpha)
        sheet.paste(letter, (index * FONT_W, 0))
    save(sheet, "font", cell=(FONT_W, FONT_H), extra={"glyphs": FONT_GLYPHS})


CRYSTAL = 128  # pixels of a carbon crystal


def crystal(seed=3):
    """A cluster of carbon crystals coming out of the ground: white hexagonal prisms, each with a
    lit face, a grey one and a dark edge, glowing a little (the white's food)."""
    rng = np.random.default_rng(seed)
    big = CRYSTAL * SUPER
    picture = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    base_y = big * 0.92
    for index in range(5):
        x = big * (0.5 + rng.uniform(-0.26, 0.26))
        height = big * rng.uniform(0.35, 0.78) * (1.0 if index < 3 else 0.6)
        width = big * rng.uniform(0.09, 0.14)
        lean = math.radians(rng.uniform(-24, 24))
        dx, dy = math.sin(lean), -math.cos(lean)
        nx, ny = -dy, dx  # across
        top = (x + dx * height, base_y + dy * height)
        tip = (top[0] + dx * width * 1.3, top[1] + dy * width * 1.3)
        left = [(x - nx * width, base_y - ny * width), (top[0] - nx * width, top[1] - ny * width),
                tip, (x, base_y)]
        right = [(x, base_y), tip, (top[0] + nx * width, top[1] + ny * width),
                 (x + nx * width, base_y + ny * width)]
        draw.polygon(left, fill=(246, 248, 252, 255))
        draw.polygon(right, fill=(176, 182, 196, 255))
        draw.line(left[:3], fill=(255, 255, 255, 255), width=SUPER * 2)
    alpha = np.asarray(picture, dtype=np.float64)[..., 3] / 255.0
    rgb = np.asarray(picture, dtype=np.float64)[..., :3]
    halo = blur(alpha, 10 * SUPER) * 0.7
    out_alpha = alpha + halo * (1 - alpha)
    out_rgb = (rgb * alpha[..., None] + 240 * (halo * (1 - alpha))[..., None]) / np.maximum(
        out_alpha[..., None], 1e-4)
    return shrink(out_rgb, out_alpha, CRYSTAL, CRYSTAL)


def glow():
    """A soft white glow, bright in the middle."""
    size = 512  # drawn big (the air of a planet): smooth even enlarged
    y, x = np.mgrid[0:size, 0:size].astype(np.float64)
    r = np.hypot(x - size / 2 + 0.5, y - size / 2 + 0.5) / (size / 2)
    return to_image(np.full((size, size, 3), 255.0), np.clip(1 - r, 0, 1) ** 2.2)


def value_noise(x, y, z, seed, frequency, octaves=6, gain=0.5):
    """Smooth noise read at any points of space (x, y, z, arrays of any shape), the same
    whatever the resolution it is read at: a far picture and a near one of the same thing agree.
    Laid on a sphere, it has no seams nor stretching. 0 to about 1."""
    rng = np.random.default_rng(seed)
    total = np.zeros_like(x)
    amplitude, norm = 1.0, 0.0
    n = 64
    for _ in range(octaves):
        grid = rng.uniform(0, 1, (n, n, n))
        px, py, pz = x * frequency + 100, y * frequency + 100, z * frequency + 100
        i0 = [np.floor(p).astype(int) for p in (px, py, pz)]
        f = [p - np.floor(p) for p in (px, py, pz)]
        f = [t * t * (3 - 2 * t) for t in f]
        a, b, c = (i % n for i in i0)
        a1, b1, c1 = (a + 1) % n, (b + 1) % n, (c + 1) % n
        fx, fy, fz = f
        x00 = grid[a, b, c] * (1 - fx) + grid[a1, b, c] * fx
        x10 = grid[a, b1, c] * (1 - fx) + grid[a1, b1, c] * fx
        x01 = grid[a, b, c1] * (1 - fx) + grid[a1, b, c1] * fx
        x11 = grid[a, b1, c1] * (1 - fx) + grid[a1, b1, c1] * fx
        total += ((x00 * (1 - fy) + x10 * fy) * (1 - fz) + (x01 * (1 - fy) + x11 * fy) * fz) *             amplitude
        norm += amplitude
        amplitude *= gain
        frequency *= 2.03
    return total / norm


PLANET_TURN, PLANET_TILT = 0.0, -0.3  # how the planet is turned: a land at its top
PLANET_LIGHT = np.array([-0.55, -0.6, 0.58]) / np.linalg.norm([-0.55, -0.6, 0.58])


def hashed(cx, cy, cz, seed, salt):
    """A number in [0, 1) for a whole point of space, a seed and a salt (each its own)."""
    h = ((cx.astype(np.int64) + (1 << 20)).astype(np.uint64) * np.uint64(73856093)) ^         ((cy.astype(np.int64) + (1 << 20)).astype(np.uint64) * np.uint64(19349663)) ^         ((cz.astype(np.int64) + (1 << 20)).astype(np.uint64) * np.uint64(83492791)) ^         np.uint64(seed * 2654435761 + salt * 40503)
    h = (h ^ (h >> np.uint64(33))) * np.uint64(0xFF51AFD7ED558CCD)
    h = (h ^ (h >> np.uint64(33))) * np.uint64(0xC4CEB9FE1A85EC53)
    h = h ^ (h >> np.uint64(33))
    return (h & np.uint64(0xFFFFFF)).astype(np.float64) / float(0x1000000)


def craters(x, y, z, frequency, seed, share):
    """Craters on a sphere (its points x, y, z): a height, a bowl inside each and a raised rim
    around it. share of the cells of a grid of that frequency hold one, at a place and of a size
    of their own (small enough to stay within the cells around)."""
    px, py, pz = x * frequency, y * frequency, z * frequency
    ix, iy, iz = np.floor(px), np.floor(py), np.floor(pz)
    height = np.zeros_like(x)
    for ox in (-1, 0, 1):
        for oy in (-1, 0, 1):
            for oz in (-1, 0, 1):
                cx, cy, cz = ix + ox, iy + oy, iz + oz
                present = hashed(cx, cy, cz, seed, 1) < share
                qx = cx + 0.2 + 0.6 * hashed(cx, cy, cz, seed, 2)
                qy = cy + 0.2 + 0.6 * hashed(cx, cy, cz, seed, 3)
                qz = cz + 0.2 + 0.6 * hashed(cx, cy, cz, seed, 4)
                size = 0.15 + 0.3 * hashed(cx, cy, cz, seed, 5) ** 2
                t = np.sqrt((px - qx) ** 2 + (py - qy) ** 2 + (pz - qz) ** 2) / size
                bowl = np.where(t < 1, -(1 - t * t), 0.0)
                rim = 0.4 * np.exp(-(((t - 1) / 0.25) ** 2))
                height += present * (bowl + rim) * size
    return height / frequency


def planet_at(nx, ny, detail=7, blue=False, bare=False):
    """The planet of the tutorial seen from space, at the points (nx, ny) of its disc (-1 to 1,
    any resolution): in black and white, seas dark and smooth, lands grey with mountain ridges,
    ice at its poles, swirls of cloud; lit from the upper left, a thin bright edge of air.
    bare, a planet without air (Martin, 7 December 2026): no sea, no cloud, no halo, a sharp
    edge; grey, its plains dark, its craters lit on one side. With blue ore, a planet is bare
    (the rare biome has no air). Colours (0 to 255) and opacity (0 to 1)."""
    bare = bare or blue
    r = np.hypot(nx, ny)
    nz = np.sqrt(np.clip(1 - r * r, 0, 1))
    # A point of the sphere, the planet a little turned: the noise is laid on it, not on the disc.
    x, y, z = nx * math.cos(PLANET_TURN) + nz * math.sin(PLANET_TURN), ny,         nz * math.cos(PLANET_TURN) - nx * math.sin(PLANET_TURN)
    y, z = y * math.cos(PLANET_TILT) - z * math.sin(PLANET_TILT),         y * math.sin(PLANET_TILT) + z * math.cos(PLANET_TILT)
    wx = value_noise(x, y, z, 301, 1.5, 3) - 0.5
    wy = value_noise(x, y, z, 311, 1.5, 3) - 0.5
    lands = value_noise(x + wx * 0.35, y + wy * 0.35, z, 302, 1.4, detail)
    land = np.clip((lands - 0.49) / 0.012, 0, 1)
    coast = np.exp(-((lands - 0.49) / 0.006) ** 2)
    if bare:
        return bare_planet_at(nx, ny, r, nz, x, y, z, lands, detail, blue)
    ridges = 1 - np.abs(value_noise(x, y, z, 303, 4.0, detail) * 2 - 1)
    mountains = np.clip(ridges ** 5 * 2.0 * np.clip((lands - 0.505) * 12, 0, 1), 0, 1)
    plains = value_noise(x, y, z, 304, 7.0, detail)
    ground = 78 + 50 * plains + 115 * mountains
    deep = np.clip((0.49 - lands) * 6, 0, 1)
    sea = 50 - 26 * deep + 8 * value_noise(x, y, z, 305, 5.0, 4)
    value = sea * (1 - land) + ground * land + 30 * coast
    # Relief: the lands lit on their slopes that face the light, shaded on the others.
    height = (lands * 0.5 + mountains * 0.05 + plains * 0.012) * land
    slope_y, slope_x = np.gradient(height, ny[:, 0], nx[0, :])
    relief = np.clip(-(slope_x * PLANET_LIGHT[0] + slope_y * PLANET_LIGHT[1]) * 2.2, -0.6, 0.6)
    value = value * (1 + relief * land)
    # Clouds: long swirls along the latitudes, drawn over all.
    sx = value_noise(x, y, z, 306, 1.2, 3) - 0.5
    cloud = value_noise(x * 1.6 + sx * 0.9, y * 4.0, z * 1.6 + sx * 0.9, 307, 1.3, detail)
    clouds = np.clip((cloud - 0.63) / 0.14, 0, 1) ** 1.4 * 0.85
    value = value * (1 - clouds) + 232 * clouds
    # Light: day, a wide soft edge to the night (the terminator), the night faintly seen (lit by
    # the stars), so that the whole disc stands out from the black of space.
    sun = nx * PLANET_LIGHT[0] + ny * PLANET_LIGHT[1] + nz * PLANET_LIGHT[2]
    light = np.clip((sun + 0.1) / 1.1, 0, 1)
    shine = np.exp(-((nx + 0.38) ** 2 + (ny + 0.42) ** 2) / 0.03) * 0.3 * (1 - land) * (
        1 - clouds)  # the sun in the seas
    value = value * (0.13 + 0.92 * light ** 0.9) + 255 * shine
    # The air: a thin bright line along the whole edge, strong on the side of the sun, and a
    # glow out of it into space, as wide as the air is thick.
    edge_light = np.clip(nx * PLANET_LIGHT[0] + ny * PLANET_LIGHT[1] + 0.45, 0, 1) / 1.45
    rim = np.exp(-((r - 1) / 0.016) ** 2) * (0.3 + 0.7 * edge_light)
    haze = np.exp(-((1 - np.clip(r, 0, 1)) / 0.06)) * (r < 1) * (0.15 + 0.5 * edge_light)
    air = (np.exp(-np.clip(r - 1, 0, None) / 0.05) * (r > 1) * (0.25 + 0.45 * edge_light)
           * np.clip((PLANET_MARGIN - 0.02 - r) / 0.12, 0, 1))
    inside = np.clip((1 - r) * 300, 0, 1)
    alpha = np.clip(inside + rim + air, 0, 1)
    value = np.where(r < 1, value * (1 - haze) + 215 * haze + 110 * rim, 225)
    rgb = np.dstack([value * 0.96, value * 0.99, value * 1.05])
    if blue:
        # Blue ore (D41): veins of blue in its lands, glowing a little on the night side too.
        veins = value_noise(x, y, z, 320, 3.0, detail)
        ore = (np.clip((veins - 0.6) / 0.05, 0, 1) * land * (1 - clouds) * (r < 1))[..., None]
        tint = np.array(BLUE, dtype=np.float64) * (0.5 + 0.9 * light[..., None] ** 0.7)
        rgb = rgb * (1 - ore * 0.85) + np.clip(tint, 0, 255) * ore * 0.85
    return rgb, alpha


def bare_planet_at(nx, ny, r, nz, x, y, z, lands, detail, blue):
    """A planet without air (planet_at, bare): its plains of dark rock where the seas would be,
    lighter highlands, ridges, craters of three sizes lit on the side of the sun, a harsh
    night (no air to carry the light) and a sharp edge."""
    plains = np.clip((0.5 - lands) / 0.05, 0, 1)  # dark, smooth plains of old lava
    ridges = 1 - np.abs(value_noise(x, y, z, 303, 4.0, detail) * 2 - 1)
    mountains = np.clip(ridges ** 5 * 1.6 * np.clip((lands - 0.5) * 10, 0, 1), 0, 1)
    dust = value_noise(x, y, z, 304, 7.0, detail)
    pits = (craters(x, y, z, 3.0, 401, 0.4) + craters(x, y, z, 7.0, 402, 0.5) +
            craters(x, y, z, 16.0, 403, 0.55))
    value = 122 + 40 * dust + 60 * mountains - 70 * plains
    # Fresh craters: their rims and the dust they threw out, lighter.
    value += 900 * np.clip(pits, 0, None)
    height = lands * 0.3 + mountains * 0.04 + pits * 0.9
    slope_y, slope_x = np.gradient(height, ny[:, 0], nx[0, :])
    relief = np.clip(-(slope_x * PLANET_LIGHT[0] + slope_y * PLANET_LIGHT[1]) * 2.6, -0.75, 0.75)
    value = value * (1 + relief)
    sun = nx * PLANET_LIGHT[0] + ny * PLANET_LIGHT[1] + nz * PLANET_LIGHT[2]
    light = np.clip((sun + 0.03) / 1.03, 0, 1)  # a sharp edge to the night: no air
    value = value * (0.1 + 0.95 * light ** 0.8)
    alpha = np.clip((1 - r) * 300, 0, 1)
    rgb = np.dstack([value * 1.0, value * 0.98, value * 0.95])
    if blue:
        # Blue ore (D41): veins of blue in its rock, glowing a little on the night side too.
        veins = value_noise(x, y, z, 320, 3.0, detail)
        ore = (np.clip((veins - 0.6) / 0.05, 0, 1) * (r < 1))[..., None]
        tint = np.array(BLUE, dtype=np.float64) * (0.5 + 0.9 * light[..., None] ** 0.7)
        rgb = rgb * (1 - ore * 0.85) + np.clip(tint, 0, 255) * ore * 0.85
    return rgb, alpha


PLANET_PX = 2048
# The part of the planet seen when it covers the screen, drawn on its own and much finer (its
# disc's coordinates): its top, where he comes down.
PLANET_NEAR = (-0.5, -1.14, 0.5, -0.1)
PLANET_MARGIN = 1.2  # the picture of the whole planet: its disc and as much again round it (air)
PLANET_NEAR_PX = 2048


def planet(blue=False, bare=False):
    """The whole planet, PLANET_PX wide."""
    t = ((np.arange(PLANET_PX) + 0.5) / PLANET_PX * 2 - 1) * PLANET_MARGIN
    nx, ny = np.meshgrid(t, t)
    rgb, alpha = planet_at(nx, ny, blue=blue, bare=bare)
    return to_image(rgb, alpha)


def planet_near(blue=False, bare=False):
    """The top of the planet, PLANET_NEAR of its disc, finer: seen when it fills the screen."""
    x0, y0, x1, y1 = PLANET_NEAR
    height = round(PLANET_NEAR_PX * (y1 - y0) / (x1 - x0))
    xs = x0 + (np.arange(PLANET_NEAR_PX) + 0.5) / PLANET_NEAR_PX * (x1 - x0)
    ys = y0 + (np.arange(height) + 0.5) / height * (y1 - y0)
    nx, ny = np.meshgrid(xs, ys)
    rgb, alpha = planet_at(nx, ny, detail=9, blue=blue, bare=bare)
    # Its edges fade out: the whole planet, under it, shows the same there (no line).
    u = np.linspace(0, 1, PLANET_NEAR_PX)[None, :]
    v = np.linspace(0, 1, height)[:, None]
    edges = np.clip(np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v)) / 0.04, 0, 1)
    return to_image(rgb, alpha * edges)


BAND_SLOPE = -0.42  # the milky band of the skies rises to the right, as in the docs' pictures


def octave(width, height, rng, scale):
    """One smooth random layer, features about scale pixels apart, -1 to 1."""
    small = rng.uniform(0, 1, (height // scale + 3, width // scale + 3))
    big = np.asarray(Image.fromarray((small * 65535).astype(np.uint16)).convert(
        "I").resize(((width // scale + 3) * scale, (height // scale + 3) * scale),
                    Image.BICUBIC), dtype=np.float64)[:height, :width] / 65535.0
    return np.clip(big, 0, 1) * 2 - 1


def sample(field, xs, ys):
    """The field read between its pixels (bilinear), at float coordinates (clamped)."""
    h, w = field.shape
    xs = np.clip(xs, 0, w - 1.001)
    ys = np.clip(ys, 0, h - 1.001)
    x0, y0 = xs.astype(int), ys.astype(int)
    fx, fy = xs - x0, ys - y0
    top = field[y0, x0] * (1 - fx) + field[y0, x0 + 1] * fx
    bottom = field[y0 + 1, x0] * (1 - fx) + field[y0 + 1, x0 + 1] * fx
    return top * (1 - fy) + bottom * fy


def ridged(width, height, seed, scale, octaves=6, gain=0.55, warp=0.0):
    """Ridged multifractal noise, as Spacescape draws its nebulae: thin bright ridges where the
    noise crosses zero, each finer octave stronger where the coarser ones are bright. warp bends
    it all by a slow field (pixels): filaments instead of a grid of blobs. 0 to about 1."""
    rng = np.random.default_rng(seed)
    pad = int(warp) + 2
    big_w, big_h = width + 2 * pad, height + 2 * pad
    total = np.zeros((big_h, big_w))
    weight = np.ones((big_h, big_w))
    amplitude, norm = 1.0, 0.0
    for index in range(octaves):
        size = max(2, int(scale / (2 ** index)))
        layer = (1 - np.abs(octave(big_w, big_h, rng, size))) ** 2
        layer = layer * weight
        weight = np.clip(layer * 1.6, 0, 1)
        total += layer * amplitude
        norm += amplitude
        amplitude *= gain
    total /= norm
    ys, xs = np.mgrid[0:height, 0:width].astype(np.float64)
    if warp:
        wx = octave(width, height, rng, int(scale * 1.5)) * warp
        wy = octave(width, height, rng, int(scale * 1.5)) * warp
        return sample(total, xs + pad + wx, ys + pad + wy)
    return total[pad:pad + height, pad:pad + width]


def band_of(width, height, thickness=0.28):
    """How much of the milky band each pixel is in, 0 to 1."""
    y = np.linspace(0, 1, height)[:, None]
    x = np.linspace(0, 1, width)[None, :]
    middle = 0.62 + BAND_SLOPE * (x - 0.5)
    return np.exp(-((y - middle) / thickness) ** 2)


def nebula(width, height, seed, palette, density=1.0):
    """Clouds of gas along a band across the sky, as Spacescape makes them: bright ridged
    filaments, a softer glow under them, darker lanes of dust, coloured along a palette (dark to
    bright). Its colours (0 to 255) and how much it covers (0 to 1)."""
    unit = max(width, height) / 1920
    gas = ridged(width, height, seed, int(300 * unit), 8, 0.62, warp=150 * unit)
    fine = ridged(width, height, seed + 3, int(90 * unit), 5, 0.6, warp=40 * unit)
    glow = noise(width, height, seed + 1, ((256, 1.0), (128, 0.5), (64, 0.25)))
    lanes = noise(width, height, seed + 2, ((96, 1.0), (48, 0.5), (24, 0.3), (12, 0.15)))
    band = band_of(width, height, 0.3)
    # Where the gas is: the band, broken into clouds by the slow glow.
    mask = band * np.clip((glow - 0.2) * 2.0, 0, 1) * density
    body = np.clip(gas ** 1.4 * 1.5 * (0.55 + 0.75 * fine), 0, 1) * mask
    haze = blur(mask, 40 * unit) * 0.3
    dust = np.clip((lanes - 0.56) * 4.0, 0, 1)
    cover = np.clip((body + haze) * (1 - 0.75 * dust), 0, 1)
    colours = np.array(palette, dtype=np.float64)
    t = np.clip(body * 0.9 + glow * 0.4 - 0.15, 0, 0.999) * (len(colours) - 1)
    low = np.floor(t).astype(int)
    frac = (t - low)[..., None]
    rgb = colours[low] * (1 - frac) + colours[np.minimum(low + 1, len(colours) - 1)] * frac
    return rgb, cover


def stars(width, height, seed, count, coloured=False, density=None):
    """Stars as Spacescape lays them: a dust of faint points, thicker where the gas is (density,
    0 to 1); a few bright stars with a soft round halo and a faint cross."""
    rng = np.random.default_rng(seed)
    if density is None:
        density = band_of(width, height, 0.3)
    light = np.zeros((height, width, 3))
    xs = rng.uniform(0, width - 1, count * 4)
    ys = rng.uniform(0, height - 1, count * 4)
    keep = rng.uniform(0, 1, xs.size) < 0.2 + 0.8 * density[ys.astype(int), xs.astype(int)]
    xs, ys = xs[keep][:count], ys[keep][:count]
    brightness = rng.uniform(0.0, 1.0, xs.size) ** 4 * 0.9 + 0.12
    palette = np.array([[255, 214, 186], [196, 214, 255], [255, 255, 255], [255, 236, 214],
                        [210, 228, 255]], dtype=np.float64)
    tones = palette[rng.integers(0, 5, xs.size)] if coloured else np.full((xs.size, 3), 255.0)
    # Each point shared between its four pixels: no hard single pixels.
    x0, y0 = xs.astype(int), ys.astype(int)
    fx, fy = xs - x0, ys - y0
    for dx, dy, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)),
                      (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        np.add.at(light, (y0 + dy, x0 + dx), tones * (brightness * w)[:, None])
    light /= 255.0
    # The bright ones: a soft halo, wider the brighter.
    bright = max(4, count // 260)
    flares = np.zeros((height, width))
    bx = rng.integers(8, width - 8, bright)
    by = rng.integers(8, height - 8, bright)
    power = rng.uniform(0.4, 1.0, bright) ** 2
    flares[by, bx] = power
    tint = palette[rng.integers(0, 5, bright)] / 255.0 if coloured else np.ones((bright, 3))
    halo = np.zeros((height, width, 3))
    reach = 40
    wy, wx = np.mgrid[-reach:reach + 1, -reach:reach + 1].astype(np.float64)
    r2 = wx * wx + wy * wy
    shape = (2.2 * np.exp(-r2 / (2 * 1.2 ** 2)) + 0.45 * np.exp(-r2 / (2 * 4.0 ** 2)) +
             0.1 * np.exp(-r2 / (2 * 13.0 ** 2)))
    for x, y, p, t in zip(bx, by, power, tint):
        x0, x1 = max(0, x - reach), min(width, x + reach + 1)
        y0, y1 = max(0, y - reach), min(height, y + reach + 1)
        part = shape[y0 - y + reach:y1 - y + reach, x0 - x + reach:x1 - x + reach]
        halo[y0:y1, x0:x1] += (part * p)[..., None] * t
    cross = np.zeros_like(flares)
    for shift in range(1, 10):
        fade = (1 - shift / 10) ** 3 * 0.25
        cross += (np.roll(flares, shift, 1) + np.roll(flares, -shift, 1) +
                  np.roll(flares, shift, 0) + np.roll(flares, -shift, 0)) * fade
    total = light + blur_rgb(light, 0.7) * 0.6 + halo + cross[..., None]
    return np.clip(total, 0, 1)


def blur_rgb(rgb, radius):
    return np.dstack([blur(rgb[..., channel], radius) for channel in range(3)])


def sky(wide=1.0, tall=1.0, coloured=False):
    """The sky behind everything, the size of the screen, after Spacescape: black, a band of gas
    in filaments with dark lanes, stars thick in it. In colour for the opening and the title
    (docs: "le ciel"), in greys for the tutorial (docs: the character's picture)."""
    w, h = round(SCREEN_W * wide), round(SCREEN_H * tall)
    if coloured:
        rgb, gas = nebula(w, h, 31, [(8, 30, 48), (14, 70, 90), (30, 130, 140), (60, 150, 210),
                                     (150, 140, 235), (240, 200, 245)], 1.3)
    else:
        rgb, gas = nebula(w, h, 31, [(40, 41, 48), (78, 80, 90), (122, 124, 136),
                                     (170, 172, 184), (220, 222, 232)], 0.85)
    star = stars(w, h, 7, round((16000 if coloured else 13000) * wide * tall), coloured=coloured,
                 density=np.clip(gas * 1.5 + band_of(w, h, 0.3) * 0.3, 0, 1))
    base = np.dstack([np.full((h, w), 3.0), np.full((h, w), 3.5), np.full((h, w), 6.0)])
    picture = base * (1 - gas[..., None]) + rgb * gas[..., None]
    picture = picture + (255 - picture) * star * (1 - gas[..., None] * 0.25)
    return to_image(picture, np.ones((h, w)))


def star_layers():
    """The stars of the opening's sky in four pictures, the brightest first: after the explosion
    the sky is black, then it builds up, a few stars, then more and more (D20). Transparent, drawn
    added."""
    w, h = SCREEN_W, SCREEN_H
    made = []
    for seed, count in ((71, 500), (72, 1600), (73, 4000), (74, 9000)):
        light = stars(w, h, seed, count)
        alpha = np.clip(light.max(axis=2), 0, 1)
        made.append(to_image(light * 255 / np.maximum(alpha[..., None], 1e-4), alpha))
    return made


def gas(coloured=False):
    """The gas of the sky alone, without its stars: in colour first, then grey (the opening)."""
    w, h = SCREEN_W, SCREEN_H
    if coloured:
        rgb, cover = nebula(w, h, 31, [(8, 30, 48), (14, 70, 90), (30, 130, 140), (60, 150, 210),
                                       (150, 140, 235), (240, 200, 245)], 1.3)
    else:
        rgb, cover = nebula(w, h, 31, [(40, 41, 48), (78, 80, 90), (122, 124, 136),
                                       (170, 172, 184), (220, 222, 232)], 0.85)
    return to_image(rgb, cover)


def nebula_veil(coloured=False):
    """A veil of gas that drifts before the sky (a little parallax): more depth."""
    w, h = 1600, 900
    palette = ([(20, 60, 90), (50, 130, 160), (130, 120, 220), (220, 190, 240)] if coloured else
               [(90, 92, 102), (140, 142, 152), (196, 198, 208)])
    rgb, gas = nebula(w, h, 58 if coloured else 59, palette, 0.8 if coloured else 0.55)
    # Its edges fade out: no frame shows, whatever the camera does.
    y = np.linspace(-1, 1, h)[:, None]
    x = np.linspace(-1, 1, w)[None, :]
    edges = np.clip((1 - np.abs(x)) * 4, 0, 1) * np.clip((1 - np.abs(y)) * 4, 0, 1)
    return to_image(rgb, gas * (0.5 if coloured else 0.38) * edges)


BANG_PALETTE = [(255, 255, 255), (170, 215, 255), (110, 160, 255), (175, 120, 255),
                (255, 130, 210), (255, 170, 90), (255, 220, 150)]


def light_picture(light):
    """Light to add (0 to about 1 per channel): its colours at full strength, its strength as the
    opacity (the pictures of the explosion are drawn added)."""
    alpha = np.clip(light.max(axis=2), 0, 1)
    return to_image(np.clip(light, 0, 1) * 255 / np.maximum(alpha, 1e-4)[..., None], alpha)


def polar_to_square(polar, size):
    """A picture drawn in (angle, radius) rows, laid round its middle: a square size wide."""
    angles, radii = polar.shape[:2]
    y, x = np.mgrid[0:size, 0:size].astype(np.float64)
    dx, dy = x - size / 2 + 0.5, y - size / 2 + 0.5
    r = np.hypot(dx, dy) / (size / 2) * (radii - 1)
    a = (np.arctan2(dy, dx) + math.pi) / (2 * math.pi) * angles
    wrapped = np.concatenate([polar, polar[:1]], axis=0)
    return np.dstack([sample(wrapped[..., channel], r, a) for channel in range(polar.shape[2])])


def bang_rays(size=1024, seed=81):
    """The rays of the explosion (docs: the big bang): a crowd of thin streaks of light out of
    the middle, of every length, white near it, coloured further out."""
    rng = np.random.default_rng(seed)
    angles, radii = 4096, size // 2
    polar = np.zeros((angles, radii, 3))
    rr = np.arange(radii, dtype=np.float64)
    palette = np.array(BANG_PALETTE[1:], dtype=np.float64) / 255.0
    for _ in range(1800):
        a = int(rng.integers(angles))
        length = rng.uniform(0.12, 1.0) ** 0.8 * radii * 0.97
        start = rng.uniform(0.0, 0.3) * length
        width = int(rng.integers(1, 5))
        strength = rng.uniform(0.15, 1.0) ** 2.2 * 0.9
        colour = palette[rng.integers(len(palette))]
        profile = (np.clip((rr - start) / 14, 0, 1) * np.clip((length - rr) / (length * 0.6), 0, 1)
                   ** 1.4)
        rows = np.arange(a, a + width) % angles
        polar[rows] += profile[None, :, None] * strength * colour[None, None, :]
    polar = np.dstack([blur(polar[..., channel], 0.8) for channel in range(3)])
    light = polar_to_square(polar, size)
    r = np.hypot(*(np.mgrid[0:size, 0:size] - size / 2 + 0.5)) / (size / 2)
    # White near the middle; nothing at the edge of the square.
    white = np.clip(1 - r / 0.45, 0, 1) ** 2
    light = light * (1 - white[..., None]) + light.max(axis=2, keepdims=True) * white[..., None]
    light += (np.exp(-(r / 0.05) ** 2) * 1.0 + np.exp(-(r / 0.2) ** 2) * 0.25)[..., None]
    return light_picture(light * np.clip((1 - r) * 6, 0, 1)[..., None])


def bang_core(size=512, seed=82):
    """The heart of the explosion: a white light in rings of colour, not quite round."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float64)
    dx, dy = x - size / 2 + 0.5, y - size / 2 + 0.5
    lumps = noise(size, size, seed, ((64, 1.0), (32, 0.5), (16, 0.25)))
    r = np.hypot(dx, dy) / (size / 2) * (0.85 + 0.3 * lumps)
    light = np.zeros((size, size, 3))
    for reach, strength, colour in ((0.07, 1.2, (255, 255, 255)), (0.22, 0.6, (190, 225, 255)),
                                    (0.42, 0.35, (120, 150, 255)), (0.7, 0.22, (190, 120, 255)),
                                    (0.95, 0.12, (255, 160, 120))):
        light += np.exp(-(r / reach) ** 2)[..., None] * strength * np.array(colour) / 255.0
    edge = np.clip((1 - np.hypot(dx, dy) / (size / 2)) * 5, 0, 1)
    return light_picture(light * edge[..., None])


def flares():
    """The reflections of a light too strong (a lens): a long flat streak, a ring, a soft disc.
    Three cells of 512 by 128 (the ring and the disc in the middle of theirs)."""
    w, h = 512, 128
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    u, v = (x - w / 2 + 0.5) / (w / 2), (y - h / 2 + 0.5) / (h / 2)
    along = np.clip(1 - np.abs(u), 0, 1) ** 1.6
    streak = (np.exp(-(v / 0.05) ** 2) * along + np.exp(-(v / 0.3) ** 2) * along ** 3 * 0.35)
    tint = np.array([200, 225, 255]) / 255.0
    made = [light_picture(streak[..., None] * tint)]
    r = np.hypot(u * w / h, v)
    ring = np.zeros((h, w, 3))
    for channel, radius in enumerate((0.86, 0.83, 0.8)):  # a little rainbow on its edge
        ring[..., channel] = np.exp(-((r - radius) / 0.05) ** 2) * 0.55
    ring += (np.clip(1 - r / 0.8, 0, 1) * 0.08)[..., None]
    made.append(light_picture(ring * (r < 1)[..., None]))
    disc = np.clip(1 - r, 0, 1) ** 1.5 * 0.5
    made.append(light_picture(disc[..., None] * np.array([180, 200, 255]) / 255.0))
    return sheet_of(made, 3, w, h)


CLOUD = 512


def clouds():
    """Clouds of gas (docs: the big bang): wisps and filaments round a thicker heart, white, to be
    tinted. Four of them, in cells of CLOUD."""
    made = []
    size = CLOUD
    y, x = np.mgrid[0:size, 0:size].astype(np.float64)
    u, v = (x - size / 2 + 0.5) / (size / 2), (y - size / 2 + 0.5) / (size / 2)
    for seed in range(4):
        rng = np.random.default_rng(90 + seed)
        bend = noise(size, size, 95 + seed, ((128, 1.0), (64, 0.5)))
        stretch = rng.uniform(0.7, 1.3)
        r = np.hypot(u * stretch, v / stretch) * (0.75 + 0.5 * bend)
        heart = np.clip(1 - r, 0, 1) ** 1.3
        wisps = ridged(size, size, 100 + seed, 150, 6, 0.6, warp=60)
        soft = noise(size, size, 110 + seed, ((96, 1.0), (48, 0.5), (24, 0.25)))
        edge = np.clip((1 - np.hypot(u, v)) * 4, 0, 1)
        cover = np.clip((wisps ** 1.5 * 1.5 + soft * 0.35 - 0.15) * heart * 1.8, 0, 1) * edge
        value = 140 + 115 * np.clip(wisps * 1.3, 0, 1)
        made.append(to_image(np.dstack([value, value, value]), cover))
    return sheet_of(made, 4, size, size)


HILLS_W, HILLS_H = 2048, 400  # world units of a band of hills (drawn at one pixel each)


def hills(seed, height, tone, trees, fog):
    """A band of hills in silhouette, as in Limbo, endless side by side: soft tops, thin dead
    trees, lighter towards their foot (the fog)."""
    rng = np.random.default_rng(seed)
    w, h = HILLS_W, HILLS_H
    xs = np.arange(w)
    top = np.zeros(w)
    for k, amp in ((1, 0.5), (2, 0.25), (3, 0.15), (5, 0.07), (9, 0.03)):
        top += amp * np.sin(2 * math.pi * k * xs / w + rng.uniform(0, 2 * math.pi))
    top = h - height * (0.55 + 0.45 * top)
    ys = np.arange(h)[:, None]
    mask = np.clip(ys - top[None, :], 0, 1)
    picture = Image.fromarray((mask * 255).astype(np.uint8), "L")
    draw = ImageDraw.Draw(picture)
    for _ in range(trees):
        x = rng.uniform(0, w)
        base = top[int(x) % w] + 4
        tall = rng.uniform(60, 150) * height / 200
        lean = rng.uniform(-0.15, 0.15)
        draw.line([(x, base), (x + lean * tall, base - tall)], fill=255, width=3)
        for _ in range(rng.integers(2, 5)):
            t = rng.uniform(0.35, 0.9)
            bx, by = x + lean * tall * t, base - tall * t
            length = rng.uniform(12, 34) * height / 200
            side = rng.choice([-1, 1])
            draw.line([(bx, by), (bx + side * length, by - length * rng.uniform(0.3, 0.9))],
                      fill=255, width=2)
    alpha = np.asarray(picture.filter(ImageFilter.GaussianBlur(0.7)), dtype=np.float64) / 255.0
    depth = np.clip((ys - top.min()) / (h - top.min()), 0, 1)
    value = tone + fog * depth ** 1.5 * np.ones((1, w))
    return to_image(np.dstack([value, value, value * 1.05]), alpha)


MOUNTAINS_W, MOUNTAINS_H = 2048, 240  # world units of the far mountains (one pixel each)


def mountains():
    """Far mountains, sharp and pale, half lost in the haze: the first plane of depth."""
    rng = np.random.default_rng(41)
    w, h = MOUNTAINS_W, MOUNTAINS_H
    xs = np.arange(w)
    top = np.zeros(w)
    for k in (1, 2, 3, 5, 7, 11, 17, 29):
        top += (1.0 / k ** 0.9) * np.abs(np.sin(math.pi * k * xs / w + rng.uniform(0, math.pi)))
    top = top / top.max()
    top = h - 40 - (h - 80) * top ** 1.6
    ys = np.arange(h)[:, None]
    alpha = np.clip(ys - top[None, :], 0, 1)
    depth = np.clip((ys - top.min()) / (h - top.min()), 0, 1)
    # The sides lit from the left: a lighter tone on slopes that rise to the right.
    slope = np.convolve(np.gradient(top), np.ones(25) / 25, mode="same")[None, :]
    lit = np.clip(-slope * 0.6, 0, 1) * np.clip(1 - (ys - top[None, :]) / 120, 0, 1)
    value = 20 + 16 * lit + 12 * depth ** 1.4
    picture = to_image(np.dstack([value, value, value * 1.07]), alpha)
    return picture.filter(ImageFilter.GaussianBlur(1.0))


MIST_W, MIST_H = 2048, 240


def mist(seed):
    """A band of mist lying between two planes, thicker in the middle, in slow wisps."""
    w, h = MIST_W // 2, MIST_H // 2
    field = noise(w, h, seed, ((128, 1.0), (64, 0.6), (32, 0.3), (16, 0.15)))
    fade = np.linspace(0, 1, w)[None, :]
    field = field * (1 - fade) + field[:, ::-1] * fade  # its ends meet, side by side
    y = np.linspace(-1, 1, h)[:, None]
    band = np.exp(-(y / 0.45) ** 2)
    alpha = np.clip(band * (0.25 + 0.75 * field) - 0.1, 0, 1) * 0.7
    picture = to_image(np.full((h, w, 3), 120.0), alpha)
    return picture.resize((MIST_W, MIST_H), Image.BICUBIC)


GROUND_FAR_W, GROUND_FAR_H = 2048, 160


def ground_far():
    """The top of the ground going away from us, as in Ori: a band a little behind the ground
    we walk on, its lit edge broken by pebbles and tufts, darker as it comes closer."""
    rng = np.random.default_rng(23)
    w, h = GROUND_FAR_W, GROUND_FAR_H
    xs = np.arange(w)
    edge = 30 + 6 * np.sin(2 * math.pi * 3 * xs / w) + 3 * np.sin(2 * math.pi * 11 * xs / w + 1)
    mask_picture = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask_picture)
    draw.polygon([(0, h)] + [(x, edge[x]) for x in range(0, w, 4)] + [(w, edge[-1]), (w, h)],
                 fill=255)
    for _ in range(160):
        x = rng.uniform(0, w)
        base = edge[int(x) % w] + 2
        if rng.uniform() < 0.6:
            for _ in range(rng.integers(3, 7)):
                lean = rng.uniform(-6, 6)
                tall = rng.uniform(6, 18)
                draw.line([(x, base), (x + lean, base - tall)], fill=255, width=2)
                x += rng.uniform(1, 4)
        else:
            r = rng.uniform(3, 8)
            draw.ellipse([x - r, base - r * 1.2, x + r, base + r * 0.4], fill=255)
    alpha = np.asarray(mask_picture.filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float64) / 255
    ys = np.arange(h)[:, None]
    below = ys - edge[None, :]
    rim = np.exp(-np.clip(below, 0, None) / 4.0) * (below > -20)
    value = 12 + 46 * rim + 10 * np.clip(1 - below / 80, 0, 1)
    return to_image(np.dstack([value, value, value * 1.05]), alpha)


FRONT_W, FRONT_H = 2048, 300


def foreground():
    """Black shapes close to the camera, blurred as out of focus: tall grass, a rock, a broken
    branch. They pass in front of the hero, faster than the ground (Limbo's depth)."""
    rng = np.random.default_rng(29)
    w, h = FRONT_W, FRONT_H
    picture = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(picture)
    for cluster in range(5):
        cx = (cluster + rng.uniform(0.1, 0.6)) * w / 5
        if cluster % 2 == 0:
            for _ in range(rng.integers(14, 26)):
                x = cx + rng.uniform(-60, 60)
                tall = rng.uniform(90, 230)
                bend = rng.uniform(-40, 40)
                points = [(x + bend * (t / 8) ** 2, h - tall * t / 8) for t in range(9)]
                for (x1, y1), (x2, y2) in zip(points, points[1:]):
                    draw.line([(x1, y1), (x2, y2)], fill=255, width=7)
        else:
            r = rng.uniform(50, 80)
            draw.ellipse([cx - r * 1.4, h - r * 1.3, cx + r * 1.4, h + r], fill=255)
            draw.line([(cx - 20, h - r), (cx + 90, h - r - 140)], fill=255, width=9)
            draw.line([(cx + 50, h - r - 80), (cx + 110, h - r - 100)], fill=255, width=6)
    alpha = np.asarray(picture.filter(ImageFilter.GaussianBlur(3.5)), dtype=np.float64) / 255
    # Their feet melt away, along a ragged line: the bottom of the band never shows as an edge,
    # whatever the camera does.
    ys = np.arange(h)[:, None].astype(np.float64)
    feet = 30 + 80 * ragged(w, 30, 128)[None, :]
    alpha = alpha * np.clip((h - ys - feet) / 70.0, 0, 1)
    return to_image(np.full((h, w, 3), 5.0), alpha)


# ---------------------------------------------------------------------------------------------
# The scenery of the biomes (D42): bands of depth drawn for each kind of land, and things that
# stand on the planes between them (trees, rocks, volcanoes, falls, geysers), in silhouette.
# Black and white until the colours come back: what has a colour (plants, water, lava) is drawn
# in grey and tinted per plane, ready to be tinted in its colour.

BAND_W = 2048  # world units of a band (one pixel each), repeated side by side
FAR_BAND_H = 300
FAR_KINDS = ["peaks", "jagged", "cones", "mesas", "domes", "sea"]


def top_line(seed, w, terms, power=1.0):
    """A ridge line from 0 to 1 along w pixels: a sum of (frequency, amplitude) waves."""
    rng = np.random.default_rng(seed)
    xs = np.arange(w)
    line = np.zeros(w)
    for k, amp in terms:
        line += amp * np.abs(np.sin(math.pi * k * xs / w + rng.uniform(0, math.pi)))
    line = (line - line.min()) / max(line.max() - line.min(), 1e-6)
    return line ** power


def far_band(kind, seed):
    """The farthest land of a biome, pale in the haze: peaks, jagged ranges, volcano cones,
    mesas, domes, or the horizon of a sea with its islands."""
    w, h = BAND_W, FAR_BAND_H
    xs = np.arange(w)
    ys = np.arange(h)[:, None]
    glow = np.zeros((h, w))
    if kind == "peaks":
        top = h - 40 - (h - 110) * top_line(seed, w, [(k, 1 / k ** 0.9) for k in
                                                      (1, 2, 3, 5, 7, 11, 17, 29)], 1.6)
    elif kind == "jagged":
        top = h - 30 - (h - 50) * top_line(seed, w, [(k, 1 / k ** 0.6) for k in
                                                     (2, 3, 5, 8, 13, 21, 34, 55)], 2.2)
    elif kind == "cones":
        rng = np.random.default_rng(seed)
        top = np.full(w, float(h - 30))
        for _ in range(5):
            c, peak, slope = rng.uniform(0, w), rng.uniform(80, 230), rng.uniform(0.45, 0.9)
            for shift in (-w, 0, w):
                d = np.abs(xs - c - shift)
                cone = h - 30 - np.maximum(peak - d * slope, 0)
                crater = np.clip(14 - d, 0, None) * 0.9  # a notch at its top
                cone = np.where(d < 14, cone + crater, cone)
                top = np.minimum(top, cone)
                # Its crater glows (lava, pale until its colour comes back).
                near = (np.abs(xs - c - shift) < 12)[None, :]
                glow += near * np.exp(-np.clip(ys - (h - 30 - peak + 12), 0, None) / 10.0) * \
                    (ys > h - 30 - peak) * (peak > 60)
    elif kind == "mesas":
        line = top_line(seed, w, [(1, 1), (2, 0.6), (3, 0.4), (5, 0.2)])
        steps = np.round(line * 3) / 3
        smooth_steps = np.convolve(steps, np.ones(31) / 31, mode="same")
        top = h - 40 - (h - 120) * smooth_steps
    elif kind == "domes":
        rng = np.random.default_rng(seed)
        bumps = np.zeros(w)
        for _ in range(9):
            c, tall, wide = rng.uniform(0, w), rng.uniform(60, 170), rng.uniform(60, 180)
            for shift in (-w, 0, w):
                bumps = np.maximum(bumps, tall * np.sqrt(np.clip(
                    1 - ((xs - c - shift) / wide) ** 2, 0, 1)))
        top = h - 40 - bumps
    else:  # sea: a flat horizon, a few islands
        rng = np.random.default_rng(seed)
        top = np.full(w, float(h - 80))
        for _ in range(4):
            c, tall, wide = rng.uniform(0, w), rng.uniform(10, 45), rng.uniform(30, 120)
            for shift in (-w, 0, w):
                top = np.minimum(top, h - 80 - tall * np.clip(
                    1 - ((xs - c - shift) / wide) ** 2, 0, 1) ** 0.6)
    alpha = np.clip(ys - top[None, :], 0, 1)
    depth = np.clip((ys - top.min()) / max(h - top.min(), 1), 0, 1)
    slope = np.convolve(np.gradient(top), np.ones(25) / 25, mode="same")[None, :]
    lit = np.clip(-slope * 0.6, 0, 1) * np.clip(1 - (ys - top[None, :]) / 120, 0, 1)
    value = 20 + 16 * lit + 12 * depth ** 1.4 + 150 * np.clip(glow, 0, 1)
    if kind == "sea":
        # The sea below its horizon: a lit line, then long streaks of light on dark water.
        sea = ys >= h - 80
        streaks = noise(w // 4, h // 4, seed + 5, ((64, 1.0), (16, 0.4)))
        streaks = np.asarray(Image.fromarray((streaks * 255).astype(np.uint8)).resize(
            (w, h), Image.BICUBIC), dtype=np.float64) / 255.0
        horizon = np.exp(-np.abs(ys - (h - 80)) / 2.0)
        value = np.where(sea, 22 + 40 * horizon + 18 * (streaks > 0.62) * np.exp(
            -(ys - (h - 80)) / 90.0), value)
    picture = to_image(np.dstack([value, value, value * 1.06]), alpha)
    return picture.filter(ImageFilter.GaussianBlur(1.0))


def plant(draw, style, x, base, tall, rng, scale=1.0):
    """One plant (or a thing standing like one) on a band, in white on the mask."""
    s = scale
    if style == "dead":
        lean = rng.uniform(-0.15, 0.15)
        draw.line([(x, base), (x + lean * tall, base - tall)], fill=255, width=max(2, int(3 * s)))
        for _ in range(rng.integers(2, 5)):
            t = rng.uniform(0.35, 0.9)
            bx, by = x + lean * tall * t, base - tall * t
            length = rng.uniform(0.1, 0.25) * tall
            side = rng.choice([-1, 1])
            draw.line([(bx, by), (bx + side * length, by - length * rng.uniform(0.3, 0.9))],
                      fill=255, width=max(1, int(2 * s)))
    elif style == "pines":
        wide = tall * rng.uniform(0.28, 0.4)
        draw.line([(x, base), (x, base - tall)], fill=255, width=max(2, int(3 * s)))
        for k in range(4):
            y0 = base - tall * (0.25 + 0.2 * k)
            half = wide * (1 - 0.2 * k)
            draw.polygon([(x - half, y0), (x + half, y0), (x, y0 - tall * 0.32)], fill=255)
    elif style == "canopy":
        draw.line([(x, base), (x + rng.uniform(-6, 6) * s, base - tall * 0.6)], fill=255,
                  width=max(3, int(5 * s)))
        for _ in range(rng.integers(4, 8)):
            cx = x + rng.uniform(-0.3, 0.3) * tall
            cy = base - tall * rng.uniform(0.55, 0.95)
            r = tall * rng.uniform(0.12, 0.24)
            draw.ellipse([cx - r * 1.3, cy - r, cx + r * 1.3, cy + r], fill=255)
    elif style == "fronds":
        bend = rng.uniform(-0.3, 0.3) * tall
        points = [(x + bend * (t / 8) ** 2, base - tall * t / 8) for t in range(9)]
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            draw.line([(x1, y1), (x2, y2)], fill=255, width=max(2, int(3 * s)))
        tx, ty = points[-1]
        for k in range(7):
            a = math.pi * (0.1 + 0.8 * k / 6)
            length = tall * rng.uniform(0.25, 0.4)
            mid = (tx + math.cos(a) * length * 0.6, ty - math.sin(a) * length * 0.3)
            end = (tx + math.cos(a) * length, ty + length * 0.35)
            draw.line([(tx, ty), mid, end], fill=255, width=max(1, int(2 * s)))
    elif style == "reeds":
        for _ in range(rng.integers(5, 11)):
            lean = rng.uniform(-8, 8) * s
            t = tall * rng.uniform(0.3, 0.6)
            draw.line([(x, base), (x + lean, base - t)], fill=255, width=max(1, int(2 * s)))
            x += rng.uniform(1, 5) * s
    elif style == "spikes":
        for _ in range(rng.integers(1, 4)):
            t = tall * rng.uniform(0.3, 0.7)
            half = rng.uniform(3, 7) * s
            draw.polygon([(x - half, base), (x + half, base), (x + rng.uniform(-4, 4) * s,
                                                                 base - t)], fill=255)
            x += rng.uniform(6, 16) * s
    elif style == "towers":
        half = tall * 0.22
        draw.line([(x - half, base), (x, base - tall)], fill=255, width=max(2, int(3 * s)))
        draw.line([(x + half, base), (x, base - tall)], fill=255, width=max(2, int(3 * s)))
        for k in range(1, 4):
            y0 = base - tall * k / 4
            off = half * (1 - k / 4)
            draw.line([(x - off, y0), (x + off, y0)], fill=255, width=max(1, int(2 * s)))
        r = tall * 0.12
        draw.ellipse([x - r, base - tall - r, x + r, base - tall + r], outline=255,
                     width=max(2, int(3 * s)))
    elif style == "crystals":
        for _ in range(rng.integers(2, 5)):
            t = tall * rng.uniform(0.25, 0.7)
            lean = rng.uniform(-0.4, 0.4) * t
            half = t * rng.uniform(0.08, 0.15)
            draw.polygon([(x - half, base), (x + half, base), (x + lean + half * 0.4, base - t),
                          (x + lean - half * 0.4, base - t * 0.92)], fill=255)
            x += rng.uniform(4, 14) * s


def hill_band(seed, height, tone, fog, style, count):
    """A band of hills in silhouette, endless side by side (as hills), its plants or things in
    the style of the biome."""
    rng = np.random.default_rng(seed)
    w, h = HILLS_W, HILLS_H
    xs = np.arange(w)
    top = np.zeros(w)
    for k, amp in ((1, 0.5), (2, 0.25), (3, 0.15), (5, 0.07), (9, 0.03)):
        top += amp * np.sin(2 * math.pi * k * xs / w + rng.uniform(0, 2 * math.pi))
    top = h - height * (0.55 + 0.45 * top)
    ys = np.arange(h)[:, None]
    mask = np.clip(ys - top[None, :], 0, 1)
    picture = Image.fromarray((mask * 255).astype(np.uint8), "L")
    draw = ImageDraw.Draw(picture)
    for _ in range(count):
        x = rng.uniform(30, w - 30)  # whole within the band: its ends meet
        base = top[int(x) % w] + 4
        plant(draw, style, x, base, rng.uniform(60, 150) * height / 200, rng)
    alpha = np.asarray(picture.filter(ImageFilter.GaussianBlur(0.7)), dtype=np.float64) / 255.0
    depth = np.clip((ys - top.min()) / (h - top.min()), 0, 1)
    value = tone + fog * depth ** 1.5 * np.ones((1, w))
    return to_image(np.dstack([value, value, value * 1.05]), alpha)


PROP_BODY = 64  # the grey of a prop's body: tinted per plane, its lit parts stay lighter
PROP_CELL = (256, 320)  # a cell of the props' sheets, in pixels (world units: a plane scales it)


def prop_cell(kind, index):
    """One thing standing on a far plane, in silhouette on a cell of PROP_CELL: its foot at the
    bottom middle."""
    w, h = PROP_CELL
    rng = np.random.default_rng(300 + index * 17 + sorted(PROP_KINDS).index(kind) * 1000)
    mask = Image.new("L", (w * SUPER, h * SUPER), 0)
    draw = ImageDraw.Draw(mask)
    lit = Image.new("L", (w * SUPER, h * SUPER), 0)
    lit_draw = ImageDraw.Draw(lit)
    s = SUPER
    if kind == "tree":
        style = ["canopy", "canopy", "pines", "pines", "fronds", "fronds", "dead", "dead"][index]
        plant(draw, style, w / 2 * s, h * s, h * 0.68 * s, rng, scale=s * 1.8)
    elif kind == "rock":
        if index % 3 == 0:  # a spire
            wide = rng.uniform(30, 55)
            corners = [(w / 2 - wide, h), (w / 2 + wide, h), (w / 2 + wide * 0.3, h * 0.15),
                       (w / 2 - wide * 0.4, h * 0.2)]
            draw.polygon([(x * s, y * s) for x, y in corners], fill=255)
        elif index == 6:  # a cliff, a notch in its top where water pours
            top = h * 0.12
            draw.polygon([(x * s, y * s) for x, y in [
                (0, h), (8, top + 20), (w * 0.38, top), (w * 0.45, top + 10), (w * 0.55, top + 10),
                (w * 0.62, top), (w - 8, top + 24), (w, h)]], fill=255)
        elif index % 3 == 1:  # a hoodoo: a pillar and the stone it holds up
            wide = rng.uniform(22, 34)
            corners = [(w / 2 - wide, h), (w / 2 + wide, h), (w / 2 + wide * 0.6, h * 0.42),
                       (w / 2 - wide * 0.7, h * 0.4)]
            draw.polygon([(x * s, y * s) for x, y in corners], fill=255)
            cap = rng.uniform(55, 75)
            draw.ellipse([(w / 2 - cap) * s, (h * 0.3) * s, (w / 2 + cap) * s, (h * 0.46) * s],
                         fill=255)
        else:  # boulders
            for _ in range(4):
                r = rng.uniform(30, 70)
                cx = w / 2 + rng.uniform(-60, 60)
                draw.ellipse([(cx - r * 1.2) * s, (h - r * 1.6) * s, (cx + r * 1.2) * s,
                              (h + r * 0.2) * s], fill=255)
    elif kind == "volcano":
        peak = h * rng.uniform(0.35, 0.55)
        draw.polygon([(0, h * s), (w * s, h * s), (w * 0.58 * s, peak * s),
                      (w * 0.42 * s, peak * s)], fill=255)
        # Its crater and a trail of lava down its side: they glow.
        lit_draw.polygon([(w * 0.44 * s, peak * s), (w * 0.56 * s, peak * s),
                          (w * 0.5 * s, (peak + 14) * s)], fill=255)
        lit_draw.line([(w * 0.5 * s, (peak + 6) * s), (w * 0.62 * s, (peak + 60) * s),
                       (w * 0.66 * s, (peak + 120) * s)], fill=200, width=int(4 * s))
    elif kind == "crystal":
        plant(draw, "crystals", w / 2 * s - 30 * s, h * s, h * 0.9 * s, rng, scale=s * 2.2)
        plant(lit_draw, "crystals", w / 2 * s - 30 * s, h * s, h * 0.9 * s,
              np.random.default_rng(300 + index * 17 + sorted(PROP_KINDS).index(kind) * 1000), scale=s * 2.2)
    elif kind == "ruin":  # the structure of a mine, an old tower
        plant(draw, "towers", w / 2 * s, h * s, h * 0.85 * s, rng, scale=s * 2.0)
        draw.rectangle([(w / 2 - 50) * s, (h - 40) * s, (w / 2 + 50) * s, h * s], fill=255)
    alpha = np.asarray(mask.resize((w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.8)),
                       dtype=np.float64) / 255.0
    shine = np.asarray(lit.resize((w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(1.5)),
                       dtype=np.float64) / 255.0
    if kind == "crystal":
        shine = shine * 0.6
    value = PROP_BODY + (255 - PROP_BODY) * shine
    return to_image(np.dstack([value, value, value]), np.maximum(alpha, shine))


PROP_KINDS = {"tree": 8, "rock": 7, "volcano": 4, "crystal": 4, "ruin": 4}


TALL_CELL = (384, 768)  # a cell of the tall trees (his plane, the one behind him), in pixels
TALL_TREE = (380, 760)  # ... in world units: about nine times as tall as he is (Martin: tall)
TALL_DRAWN = 2400  # the height of the big drawing of one (reduced to fit its cell)
ROOT_SHARE = 0.06  # ... the bottom of its picture under the ground: its roots, fading
TREE_TRUNKS = {"canopy": 130, "pines": 90, "fronds": 80, "dead": 130}  # trunks, as drawn


def tall_tree_cell(index):
    """A tall tree (TREES gives the frames of each kind), drawn as Lueur draws its forest
    (tools/artkit): its foot at the middle of the cell's bottom, as big as the cell allows. A
    silhouette, its edges a little lighter (the light catches them): lit by what is around."""
    kind = next(name for name, (first, last) in TREES.items() if first <= index <= last)
    w, h = TALL_CELL
    size, foot = TALL_DRAWN * 2, TALL_DRAWN * 2 - 600
    middle = size / 2
    trunk = TREE_TRUNKS[kind]
    above = h * (1 - ROOT_SHARE)  # the rows of the cell over the ground
    # A few draws from the seed: the first that is tall rather than wide (it fills its cell).
    for attempt in range(40):
        rng = np.random.default_rng(800 + index * 13 + attempt * 1000)
        mask = Image.new("L", (size, size), 0)
        draw = ImageDraw.Draw(mask)
        if kind == "pines":
            conifer(draw, rng, middle, foot, TALL_DRAWN * 0.95, trunk, flare=False)
        elif kind == "fronds":
            palm(draw, rng, middle, foot, TALL_DRAWN * 0.9, trunk, flare=False)
        else:
            tree(draw, rng, middle, foot, TALL_DRAWN * 0.9, trunk, kind == "canopy", foliage=2.6,
                 flare=False)
        left, top, right, _ = mask.crop((0, 0, size, foot)).getbbox()
        if (foot - top) / max(middle - left, right - middle) >= 2 * above / w * 0.85:
            break
    # Its roots (Martin: no triangle at its foot): they crawl out along the ground and into it.
    roots(draw, np.random.default_rng(900 + index), middle, foot, trunk, 500)
    scale = min(w / 2 / max(middle - left, right - middle), above / (foot - top)) * 0.98
    big_w, big_h = round(w / scale), round(h / scale)
    box_left, box_top = round(middle - big_w / 2), round(foot - above / scale)
    mask = mask.crop((box_left, box_top, box_left + big_w, box_top + big_h)).resize(
        (w, h), Image.LANCZOS)
    alpha = np.asarray(mask, dtype=np.float64) / 255.0
    # Under the ground, it fades: the roots go into it.
    rows = np.arange(h)[:, None]
    alpha = alpha * np.clip(1 - (rows - above) / (h - above), 0, 1) ** 1.5
    rim = np.clip(alpha - blur(alpha, 2.0), 0, 1) * 2.0
    # Bark: long streaks up the trunk, a little lighter and darker (not on the leaves).
    near = np.clip(1.5 - np.abs(np.arange(w) - w / 2) / (trunk * scale), 0, 1)[None, :]
    grain = np.random.default_rng(700 + index).normal(0, 1, (h // 32, w // 5))
    grain = np.asarray(Image.fromarray(((grain + 3) * 40).clip(0, 255).astype(np.uint8)).resize(
        (w, h), Image.BICUBIC), dtype=np.float64) / 40 - 3
    value = np.clip(48 + 60 * rim + 7 * grain * near * (1 - rim), 0, 255)
    return to_image(np.dstack([value, value, value]), alpha)


def tall_trees():
    return [tall_tree_cell(index) for index in range(PROP_KINDS["tree"])]


PROP_FOOT = 0.15  # the bottom share of a prop's picture that fades out: no foot cut straight


def foot_faded(picture):
    """A prop whose foot fades into what is behind it (Martin: pillars cut straight at their
    foot, where nothing hid it, looked wrong)."""
    rgba = np.asarray(picture, dtype=np.float64).copy()
    h = rgba.shape[0]
    fade = np.clip((h - 1 - np.arange(h)) / (h * PROP_FOOT), 0, 1) ** 0.8
    rgba[..., 3] *= fade[:, None]
    return Image.fromarray(rgba.astype(np.uint8), "RGBA")


def prop_sheet(kind):
    return sheet_of([foot_faded(prop_cell(kind, index)) for index in range(PROP_KINDS[kind])],
                    PROP_KINDS[kind], *PROP_CELL)


FALL_CELL = (96, 384)  # a frame of a waterfall
FALL_FRAMES = 8


def waterfall():
    """A waterfall seen from afar (FALL_FRAMES frames, looping): pale streaks pouring down, a
    little spray at its foot. Grey: tinted, it is water, lava or light."""
    w, h = FALL_CELL
    frames = []
    rng = np.random.default_rng(91)
    streaks = rng.uniform(0, 1, (w // 3,))
    ys = np.arange(h)[:, None].astype(np.float64)
    xs = np.arange(w)[None, :].astype(np.float64)
    body = np.clip(1 - np.abs(xs - w / 2) / (w * 0.32), 0, 1) ** 0.6
    for frame in range(FALL_FRAMES):
        shift = frame / FALL_FRAMES * h
        column = np.repeat(streaks, 3)[None, :w]
        flow = 0.5 + 0.5 * np.sin((ys - shift) / h * 2 * math.pi * 6 + column * 40)
        alpha = body * (0.45 + 0.4 * flow) * np.clip(ys / 30, 0, 1)
        spray = np.exp(-((ys - h + 20) / 22) ** 2) * np.clip(1 - np.abs(xs - w / 2) / (w / 2),
                                                             0, 1)
        alpha = np.clip(alpha + spray * (0.5 + 0.3 * math.sin(frame)), 0, 1)
        value = 170 + 70 * flow
        frames.append(to_image(np.dstack([value, value, value]), alpha))
    return sheet_of(frames, FALL_FRAMES, w, h)


GEYSER_CELL = (160, 384)
GEYSER_FRAMES = 32
def geyser():
    """A geyser seen from afar (GEYSER_FRAMES frames, looping): it breathes a little steam, then
    its jet rises, wavering, its top bursting into spray and drops that fall back around it,
    and dies down; its foot splashes. Soft everywhere (no edge of its frame shows)."""
    w, h = GEYSER_CELL
    frames = []
    ys = np.arange(h)[:, None].astype(np.float64)
    xs = np.arange(w)[None, :].astype(np.float64)
    rng = np.random.default_rng(93)
    drops = rng.uniform(0, 1, (60, 3))  # (side, speed, start) of the drops of the spray
    soft_x = np.clip(1 - (np.abs(xs - w / 2) / (w / 2)) ** 2, 0, 1)  # nothing at its sides
    for frame in range(GEYSER_FRAMES):
        t = frame / GEYSER_FRAMES
        rise = np.clip(t / 0.2, 0, 1)
        fall = np.clip((0.7 - t) / 0.25, 0, 1)
        tall = (h - 40) * smooth(rise) * smooth(fall)
        top = h - tall
        # The jet: thin at its foot, wider up, its sides wavering (moving up with time).
        sway = 1.2 * np.sin(ys / 31.0 - t * 25) + 0.8 * np.sin(ys / 11.0 + t * 40)
        half = 6 + 20 * np.clip((h - ys) / max(tall, 1), 0, 1) ** 0.6
        jet = np.clip(1 - np.abs(xs - w / 2 - sway) / half, 0, 1) ** 0.8 * (ys > top) * \
            np.clip((ys - top) / 30, 0, 1)
        alpha = jet * 0.9
        # Spray at its top: a soft round burst, and drops thrown out that fall back.
        burst = np.exp(-(((xs - w / 2) / 26) ** 2 + ((ys - top) / 20) ** 2)) * (tall > 30)
        alpha = np.maximum(alpha, burst * 0.6 * smooth(fall))
        for side, speed, start in drops:
            age = (t - start * 0.6) % 1.0
            if age > 0.35 or tall < 60:
                continue
            dx = (side - 0.5) * 2 * (20 + 40 * speed) * age / 0.35
            dy = -tall + (80 + 120 * speed) * (age / 0.35) ** 2 - 40 * age / 0.35
            px, py = w / 2 + dx, h + dy
            alpha = np.maximum(alpha, np.exp(-(((xs - px) / 2.2) ** 2 + ((ys - py) / 2.6) ** 2))
                               * 0.9)
        # Steam: a soft breath at its foot, always, rising and spreading.
        steam = np.exp(-(((xs - w / 2) / (14 + 10 * (1 - rise))) ** 2 +
                         ((ys - (h - 30 - 20 * t)) / 30) ** 2)) * 0.35
        alpha = np.clip(np.maximum(alpha, steam) * soft_x, 0, 1)
        value = 200 + 45 * np.clip(jet + burst, 0, 1)
        frames.append(to_image(np.dstack([value, value, value]), alpha))
    return sheet_of(frames, GEYSER_FRAMES, w, h)


BEAM_PX = (140, 160)  # the picture of a gallery's frame, in pixels


def beam():
    """The timber frame of a gallery: two posts and a beam over them, their edges lit."""
    w, h = BEAM_PX
    picture, draw = canvas(w, h)
    s = SUPER
    for x0 in (10, w - 26):
        draw.rectangle([x0 * s, 18 * s, (x0 + 16) * s, h * s], fill=(26, 25, 24, 255))
        draw.rectangle([x0 * s, 18 * s, (x0 + 4) * s, h * s], fill=(70, 68, 64, 255))
    draw.rectangle([0, 6 * s, w * s, 24 * s], fill=(30, 29, 27, 255))
    draw.rectangle([0, 6 * s, w * s, 10 * s], fill=(84, 82, 78, 255))
    return reduce(picture, w, h)


# The bands of the biomes: (kind of the far land, style of the hills, how many plants).
BIOME_BANDS = {
    "plain": ("peaks", "dead", 9), "caverns": ("domes", "spikes", 10),
    "highlands": ("jagged", "pines", 16), "lakes": ("domes", "reeds", 22),
    "shore": ("sea", "reeds", 14), "volcanic": ("cones", "spikes", 18),
    "forest": ("peaks", "canopy", 26), "mines": ("mesas", "towers", 7),
    "veins": ("jagged", "crystals", 18),
}


CAVE_W, CAVE_H = 1024, 1536  # world units of the inside of the ground, behind what is dug
CAVE_TOP = 40  # how far under the ground's surface its picture starts (it fades in, ragged)


def wrap_x(field):
    """A field whose left and right edges meet (endless side by side): blended with itself shifted
    by half its width, across a seam in the middle."""
    w = field.shape[1]
    shifted = np.roll(field, w // 2, axis=1)
    weight = np.abs(np.linspace(-1, 1, w))[None, :]
    return field * (1 - weight) + shifted * weight


def ragged(width, seed, scale=96):
    """A line along x, 0 to 1, that wanders slowly with small bumps on it; its two ends meet (for
    a picture repeated side by side)."""
    line = wrap_x(noise(width, 8, seed, ((scale, 1.0), (max(2, scale // 4), 0.35),
                                         (max(2, scale // 12), 0.12))))[0]
    low, high = line.min(), line.max()
    return (line - low) / max(high - low, 1e-6)


def cave_pictures():
    """What is seen in what is dug (docs: "il y a du carbone dans la planète"), one pixel a unit:
    the near rock, in strata, with roots near the surface, cracks, pockets of matter ore (dark,
    with bluish glints) and of carbon crystals (white), fossils; caverns open in it deeper down.
    Returns the rock (lit by the scene's lights) and the glints of its crystals (which glow)."""
    w, h = CAVE_W, CAVE_H
    rng = np.random.default_rng(17)
    y = np.arange(h)[:, None].astype(np.float64)
    soft = wrap_x(noise(w, h, 17, ((128, 1.0), (64, 0.6), (32, 0.35), (16, 0.2), (8, 0.12))))
    warp = wrap_x(noise(w, h, 18, ((256, 1.0), (128, 0.5))))
    strata = np.sin(y / 34.0 + warp * 9.0) * 0.5 + 0.5
    cracks = wrap_x(ridged(w, h, 19, 160, 5, 0.55, warp=30))
    value = 26 + 22 * soft + 9 * strata - 14 * np.clip((cracks - 0.62) * 4, 0, 1)
    # Near the surface: soil, lighter and finer, with roots hanging into it. Its top is ragged
    # and soft (the soil of the ground's back wall shows through it): never a straight line.
    top_line = 34 + 60 * ragged(w, 27, 160)
    fuzz = wrap_x(noise(w, h, 28, ((24, 1.0), (8, 0.5))))
    top_alpha = np.clip((y - top_line[None, :] + 40 + 24 * (fuzz - 0.5)) / 40.0, 0, 1)
    soil = np.clip(1 - (y - top_line[None, :]) / 140.0, 0, 1)
    value = value + 10 * soil
    # The roots, drawn bigger then reduced: smooth, thinner and thinner towards their tips.
    picture = Image.new("L", (w * SUPER, h * SUPER), 0)
    draw = ImageDraw.Draw(picture)
    for _ in range(90):
        x = rng.uniform(0, w)
        length = rng.uniform(40, 190)
        px, py = x, top_line[int(x) % w] - rng.uniform(14, 40)
        steps = int(length / 6)
        for step in range(steps):
            nx_ = px + rng.uniform(-4, 4)
            ny_ = py + 6
            width = max(1, int(round(SUPER * (2.6 - 2.0 * step / steps))))
            draw.line([(px * SUPER, py * SUPER), (nx_ * SUPER, ny_ * SUPER)], fill=255,
                      width=width, joint="curve")
            px, py = nx_, ny_
    picture = picture.resize((w, h), Image.LANCZOS)
    roots = np.clip(np.asarray(picture, dtype=np.float64) / 255.0, 0, 1)
    value = value * (1 - 0.6 * roots)
    rgb = np.dstack([value, value * 1.0, value * 1.07])
    glints = np.zeros((h, w))
    # Pockets of matter ore: dark stones, a cold glint on each.
    for _ in range(46):
        cx, cy = rng.uniform(20, w - 20), rng.uniform(120, h - 20)
        r = rng.uniform(5, 13)
        mask = np.clip((r - np.hypot(np.arange(w)[None, :] - cx, y - cy)) / 1.5, 0, 1)
        rgb = rgb * (1 - mask[..., None]) + np.array([16, 18, 26]) * mask[..., None]
        spot = np.clip((r * 0.35 - np.hypot(np.arange(w)[None, :] - cx + r * 0.3,
                                            y - cy + r * 0.3)) / 1.0, 0, 1)
        rgb = rgb + np.array([60, 80, 120]) * spot[..., None]
    # Carbon: clusters of small white crystals, that glow.
    for _ in range(38):
        cx, cy = rng.uniform(20, w - 20), rng.uniform(80, h - 20)
        for _ in range(rng.integers(2, 6)):
            ox, oy = rng.uniform(-8, 8), rng.uniform(-5, 5)
            length, width = rng.uniform(5, 12), rng.uniform(1.5, 3)
            a = rng.uniform(-0.9, 0.9) - math.pi / 2
            u = (np.arange(w)[None, :] - cx - ox) * math.cos(a) + (y - cy - oy) * math.sin(a)
            v = -(np.arange(w)[None, :] - cx - ox) * math.sin(a) + (y - cy - oy) * math.cos(a)
            mask = np.clip(1 - np.maximum(np.abs(u - length / 2) / (length / 2),
                                          np.abs(v) / width), 0, 1) ** 0.3
            rgb = rgb * (1 - mask[..., None]) + np.array([232, 236, 244]) * mask[..., None]
            glints = np.maximum(glints, mask)
    # Fossils: pale spirals.
    for _ in range(14):
        cx, cy = rng.uniform(30, w - 30), rng.uniform(150, h - 30)
        r = rng.uniform(7, 14)
        dx, dy = np.arange(w)[None, :] - cx, y - cy
        dist = np.hypot(dx, dy)
        angle = np.arctan2(dy, dx)
        spiral = np.abs(((dist / r * 4 - angle / math.pi) % 2) - 1)
        mask = np.clip((r - dist) / 1.5, 0, 1)
        shade = 70 + 60 * spiral
        rgb = rgb * (1 - mask[..., None]) + np.dstack([shade, shade, shade * 0.96]) * mask[..., None]
    # Caverns, deeper down: open (the far caves show through), their rims darker.
    voids = wrap_x(noise(w, h, 23, ((192, 1.0), (96, 0.5), (48, 0.25))))
    depth_in = np.clip((y - 420) / 200.0, 0, 1)
    open_ = np.clip((voids - 0.6) * 9, 0, 1) * depth_in
    rim = np.clip(blur(open_, 6) * 2.2 - open_, 0, 1)
    rgb = rgb * (1 - 0.55 * rim[..., None])
    alpha = np.maximum(top_alpha, roots * 0.9) * (1 - open_)
    rock = to_image(np.clip(rgb, 0, 255), alpha)
    glints = glints * top_alpha
    glow = blur(glints, 3) * 1.6 + glints
    glints_picture = to_image(np.dstack([np.full((h, w), 230.0), np.full((h, w), 238.0),
                                         np.full((h, w), 255.0)]), np.clip(glow, 0, 1) * 0.9)
    return rock, glints_picture


CAVE_FAR_W, CAVE_FAR_H = 1024, 2048


def cave_far():
    """The far caves seen through the caverns: dark walls, stalactites, a few glowing seams far
    away; endless side by side. Half a pixel a unit: it is far and soft."""
    w, h = CAVE_FAR_W // 2, CAVE_FAR_H // 2
    rng = np.random.default_rng(31)
    y = np.arange(h)[:, None].astype(np.float64)
    field = wrap_x(noise(w, h, 31, ((96, 1.0), (48, 0.5), (24, 0.3), (12, 0.15))))
    walls = wrap_x(ridged(w, h, 32, 120, 4, 0.5, warp=20))
    value = 10 + 12 * field + 10 * np.clip((walls - 0.5) * 2, 0, 1)
    picture = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(picture)
    for _ in range(120):
        x, top = rng.uniform(0, w), rng.uniform(0, h)
        length, width = rng.uniform(10, 45), rng.uniform(3, 8)
        draw.polygon([(x - width, top), (x + width, top), (x, top + length)], fill=255)
    hanging = blur(np.asarray(picture, dtype=np.float64) / 255.0, 1.0)
    value = value * (1 - 0.5 * hanging)
    seams = np.zeros((h, w))
    for _ in range(26):
        cx, cy = rng.integers(0, w), rng.integers(0, h)
        seams[cy, cx] = rng.uniform(0.5, 1.0)
    seams = blur(seams, 4) * 60 + blur(seams, 1.2) * 6
    value = value + 140 * np.clip(seams, 0, 1)
    rgb = np.dstack([value, value * 1.02, value * 1.1])
    # Its top and bottom fade along ragged lines: no edge shows through the caverns.
    top = h * (0.03 + 0.1 * ragged(w, 33, 64))[None, :]
    bottom = h * (0.03 + 0.1 * ragged(w, 34, 64))[None, :]
    alpha = (np.clip((y - top) / (h * 0.06), 0, 1) *
             np.clip((h - 1 - y - bottom) / (h * 0.06), 0, 1))
    return to_image(rgb, alpha).resize((CAVE_FAR_W, CAVE_FAR_H), Image.BICUBIC)


ORE = 96  # pixels of a buried stone of matter


def ore():
    """A stone of matter in the ground: dark, angular, with cold glints along its veins."""
    rng = np.random.default_rng(41)
    big = ORE * SUPER
    picture = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    points = []
    for index in range(9):
        a = 2 * math.pi * index / 9 + rng.uniform(-0.2, 0.2)
        r = big * rng.uniform(0.32, 0.45)
        points.append((big / 2 + math.cos(a) * r, big / 2 + math.sin(a) * r * 0.8))
    draw.polygon(points, fill=(26, 28, 36, 255))
    for _ in range(5):
        a = rng.uniform(0, math.pi)
        x0, y0 = big / 2 + rng.uniform(-big * 0.2, big * 0.2), big / 2 + rng.uniform(-big * 0.15, big * 0.15)
        draw.line([(x0 - math.cos(a) * big * 0.18, y0 - math.sin(a) * big * 0.12),
                   (x0 + math.cos(a) * big * 0.18, y0 + math.sin(a) * big * 0.12)],
                  fill=(110, 140, 200, 255), width=SUPER * 2)
    draw.polygon(points[:4] + [(big / 2, big / 2)], fill=(44, 47, 60, 255))
    alpha = np.asarray(picture, dtype=np.float64)[..., 3] / 255.0
    rgb = np.asarray(picture, dtype=np.float64)[..., :3]
    return shrink(rgb, alpha, ORE, ORE)


# ---------------------------------------------------------------------------------------------
# Scenes

def entity(name, x, y, components):
    return {"name": name, "components": {"transform2d.Position": {"x": x, "y": y}, **components}}


def bind(name, source_tag, source, target, low, high, out_low, out_high, power,
         onto="camera"):
    """A number of an entity (the camera by default) that follows a number of another one."""
    return {"name": name, "components": {
        "bind.Bind": {"source": source, "from": source_tag, "target": target, "onto": onto,
                      "low": low, "high": high, "out_low": out_low, "out_high": out_high,
                      "power": power}}}


def track(name, onto, field, keys, start=None, end_action=None, smooth=True, loop=False,
          let_go=False):
    """A number of the tagged entity played along (tick, value) keys (module tween2d)."""
    made = {"field": field, "onto": onto, "smooth": smooth, "keys": len(keys)}
    for index, (tick, value) in enumerate(keys):
        made[f"t{index}"] = tick
        made[f"v{index}"] = value
    if start:
        made["start"] = start
    if end_action:
        made["end_action"] = end_action
    if loop:
        made["loop"] = True
    if let_go:
        made["let_go"] = True
    return {"name": name, "components": {"tween2d.Track": made}}


def curve(name, onto, field, keys, start=None):
    """A track that goes through its keys along one smooth curve (tween2d curve): one motion,
    slowing down only at its ends."""
    made = track(name, onto, field, keys, start)
    made["components"]["tween2d.Track"]["curve"] = True
    return made


def spin(name, onto, ticks):
    """Turns the tagged entity round and round, once every `ticks`."""
    return track(name, onto, "transform2d.Rotation.angle", [(0, 0), (ticks, 360)], smooth=False,
                 loop=True)


def hero_entity(x, y, locked=False, falling=0):
    hero = entity("hero", x, y, {
        "sprite2d.Sprite": {"atlas": "hero", "width": CELL, "height": CELL,
                            "layer": LAYERS["hero"], "unlit": True},
        # Each passage between two animations plays to its end (D29).
        "sprite2d.Animator": {"set": "hero", "finish": True},
        # His white half lights what is around him (Ori's glow in Limbo's dark).
        "light2d.Light": {"radius": HERO_GLOW, "red": 232, "green": 236, "blue": 246,
                          "intensity": 0.95, "offset_y": -24, "flicker": 0.05,
                          "flicker_speed": 2},
        "tag.Tag": {"tag": "hero"},
        "wind2d.Parter": {"reach": 20},
        "transform2d.Velocity": {"y": falling},
        # Turned by the wells of space (his feet toward them), upright on the planet.
        "transform2d.Rotation": {},
        # (He feels a planet's air, near its middle, without being stopped: not solid.)
        "collision2d.Collider": {"width": HERO_W, "height": HERO_H, "layer": ["hero"],
                                 "mask": ["ground", "barrier", "planet", "planet_blue",
                                          "turn_near", "turn", "planet_bare", "structure"]},
        "collision2d.Contacts": {},
        "collision2d.Body": {},
        "collision2d.Blocked": {},
        "terrain2d.Immersed": {},
        # How far the nearest ground is (leaving a planet, D42).
        "terrain2d.Clearance": {"layers": ["ground"], "reach": LEAVE_CLEARANCE + 100},
        "gravity2d.Gravity": {"y": 1800, "terminal_speed": 1100},
        "camera2d.CameraTarget": {},
        # He gathers the clouds of blue matter he flies through.
        "pickup.Collector": {"radius": 30},
        "action_control.Controlled": {"speed": 240, "vertical": False, "acceleration": 1600,
                                      "braking": 2400},
        # Jumping (GDD §5, D5): Space held makes a small black hole above his head that grows;
        # let go, he leaps, higher and less straight the bigger it was. Full, he takes off.
        "jump.Jumper": {"speed": JUMP_SPEED, "charge_time": HERO_CHARGE_TIME, "charge_low": 0.78,
                        "charge_high": 1.8, "wobble": 160, "full_action": "take_off"},
        # Dead, he does nothing until the checkpoint puts him back (D7).
        "toggle.ActiveBy": {"toggle": "dead", "inverse": True},
        "checkpoint.Saved": {},
    })
    if locked:
        # He does not know how to walk yet (D4): the tutorial gives him move_x and jump.
        hero["components"]["action_control.Controlled"]["action_x"] = "demo_walk"
        hero["components"]["jump.Jumper"]["action"] = "demo_jump"
    return hero


def hero_trail():
    """Dust lifted at his feet as he walks (as much as he goes fast, either way), and small
    motes of light rising from his white half."""
    dust = bind("hero_dust_flies", "hero", "transform2d.Velocity.x", "particles2d.Emitter.rate",
                20, 240, 0, 16, 1, onto="hero_dust")
    dust["components"]["bind.Bind"]["absolute"] = True
    return [
        entity("hero_dust", 0, 0, {
            "tag.Tag": {"tag": "hero_dust"},
            "follow2d.Follow": {"target": "hero", "offset_y": HERO_H / 2 - 2, "stiffness": 1},
            "particles2d.Emitter": {
                "rate": 0, "lifetime": 0.9, "lifetime_spread": 0.3, "speed": 22,
                "speed_spread": 14, "angle": -90, "spread": 120, "gravity_y": -10, "drag": 1.5,
                "size": 3, "end_size": 9, "red": 150, "green": 150, "blue": 156, "alpha": 70,
                "fade": True, "additive": False, "layer": LAYERS["hero"] - 1, "area_width": 24,
                "max": 60}}),
        dust,
        entity("hero_motes", 0, 0, {
            "follow2d.Follow": {"target": "hero", "offset_x": -8, "stiffness": 1},
            "particles2d.Emitter": {
                "rate": 5, "lifetime": 1.8, "lifetime_spread": 0.6, "speed": 18,
                "speed_spread": 8, "angle": -90, "spread": 40, "wander": 12, "size": 4,
                "end_size": 1, "red": 245, "green": 248, "blue": 255, "alpha": 200,
                "fade": True, "additive": True, "unlit": True, "layer": LAYERS["hero"] + 1,
                "area_width": 22, "area_height": 50, "max": 30}}),
    ]


def hero_clips():
    """The animations of the hero (sprite2d.AnimationClip), chosen by what he does."""
    conditions = {
        "idle": (0, None, None, None),
        "walk_right": (20, "transform2d.Velocity.x", 20, None),
        "walk_left": (20, "transform2d.Velocity.x", None, -20),
        "charge": (50, "jump.Jumper.charge", 0.02, None),
        # Going up as soon as he is thrown up; coming down as soon as he has been off the ground
        # a moment (never walking in the air, even at the top of a jump).
        "rise": (40, "transform2d.Velocity.y", None, -60),
        "fall": (39, "jump.Jumper.since_ground", 0.1, None),
        "rise_right": (42, "transform2d.Velocity.y", None, -60),
        "rise_left": (42, "transform2d.Velocity.y", None, -60),
        "fall_right": (41, "jump.Jumper.since_ground", 0.1, None),
        "fall_left": (41, "jump.Jumper.since_ground", 0.1, None),
        "charge_right": (51, "jump.Jumper.charge", 0.02, None),
        "charge_left": (51, "jump.Jumper.charge", 0.02, None),
    }
    # A jump to one side: going that way too (a second condition).
    sideways = {"rise_right": (60, None), "fall_right": (60, None),
                "rise_left": (None, -60), "fall_left": (None, -60),
                "charge_right": (60, None), "charge_left": (None, -60)}
    ids = {name: index + 1 for index, (name, _, _) in enumerate(HERO_CLIPS)}
    made = []
    first = 0
    for name, poses, ticks in HERO_CLIPS:
        priority, field, low, high = conditions[name]
        clip = {"set": "hero", "priority": priority, "first_frame": first,
                "frame_count": len(poses), "ticks_per_frame": ticks,
                "looping": not name.startswith("charge")}
        if field:
            clip["field"] = field
        if low is not None:
            clip["min"] = low
        if high is not None:
            clip["max"] = high
        if name in sideways:
            clip["and_field"] = "transform2d.Velocity.x"
            low, high = sideways[name]
            if low is not None:
                clip["and_min"] = low
            if high is not None:
                clip["and_max"] = high
        clip["id"] = ids[name]
        made.append({"name": f"clip_{name}", "components": {"sprite2d.AnimationClip": clip}})
        first += len(poses)
    # The passages from one to the other (sprite2d transitions): played once, between.
    frames_of = {}
    for name, poses, ticks, source, target in HERO_TRANSITIONS:
        if isinstance(poses, str):
            start, count = frames_of[poses]
        else:
            start, count = first, len(poses)
            frames_of[name] = (start, count)
            first += count
        clip = {"set": "hero", "first_frame": start, "frame_count": count,
                "ticks_per_frame": ticks, "looping": False, "from_id": ids[source]}
        if target is not None:
            clip["to_id"] = ids[target]
        made.append({"name": f"clip_{name}", "components": {"sprite2d.AnimationClip": clip}})
    # In space: floating when he hardly moves, else flying the way he goes (D30).
    for name, frames_of, priority, field, low, high in SPACE_CLIPS:
        if frames_of is None:
            clip_first, count = first, len(SPACE_FLOAT)
        else:
            clip_first, count = hero_frames(frames_of)
        clip = {"set": "hero_space", "priority": priority, "first_frame": clip_first,
                "frame_count": count, "ticks_per_frame": 1, "looping": True,
                "id": SPACE_IDS[name]}
        if name == "float":
            clip.update({"field": "transform2d.Velocity.x", "absolute": True,
                         "max": SPACE_STILL, "and_field": "transform2d.Velocity.y",
                         "and_absolute": True, "and_max": SPACE_STILL})
        elif field:
            clip["field"] = field
            if low is not None:
                clip["min"] = low
            if high is not None:
                clip["max"] = high
        made.append({"name": f"clip_space_{name}", "components": {
            "sprite2d.AnimationClip": clip}})
    first += len(SPACE_FLOAT)
    for name, poses, ticks, (source_set, source), target in SPACE_TRANSITIONS:
        source_id = SPACE_IDS[source] if source_set == "hero_space" else ids[source]
        made.append({"name": f"clip_{name}", "components": {
            "sprite2d.AnimationClip": {
                "set": "hero_space", "first_frame": first, "frame_count": len(poses),
                "ticks_per_frame": ticks, "looping": False, "from_id": source_id,
                "to_id": SPACE_IDS[target]}}})
        first += len(poses)
    return made


JUMP_HOLE_Y = -78  # the jump's black hole, over his head
JUMP_HOLE_SIZE = 24  # its scale (and radius) at a full charge
HOLE_GROWTH = 30  # held full three seconds, the hole's radius then grows this much a second (D31)
JUMP_SPEED = 560  # the jump's speed (times 0.78 to 1.8 with the charge: the lowest jump twice as high as at first)
LAUNCH_SPEED = 1900  # ... up to this, the hole growing (two seconds): out of the atmosphere
LAUNCH_GROWTH = 2.0  # the seconds of growth to the strongest jump (D31)


def jump_hole():
    """The small black hole above the hero's head while he charges a jump: its size follows the
    charge, and it costs matter while it is there."""
    return [
        entity("jump_hole", 0, 0, {
            "tag.Tag": {"tag": "jump_hole"},
            "sprite2d.Sprite": {"atlas": "black_hole", "width": 2, "height": 2,
                                "layer": LAYERS["hero"] + 5, "unlit": True},
            "transform2d.Scale": {"factor": 0},
            **HOLE_LOOP,
            "transform2d.Rotation": {},
            # Over his head whichever way he stands (on a round world too: turned with him).
            "follow2d.Follow": {"target": "hero", "offset_y": JUMP_HOLE_Y, "stiffness": 1,
                                "turned": True},
            "reserve.Drain": {"kind": "matter", "field": "transform2d.Scale.factor",
                              "per_unit": 0.05},
            "light2d.Light": {"radius": 0, "red": 190, "green": 210, "blue": 255,
                              "intensity": 0.7},
            "particles2d.Emitter": dict(VORTEX_EMITTER, pull=1200, swirl=400, size=3.5, max=120),
        }),
        bind("jump_hole_lights", "jump_hole", "transform2d.Scale.factor", "light2d.Light.radius",
             0, 24, 0, 150, 1, onto="jump_hole"),
        bind("jump_hole_draws", "jump_hole", "transform2d.Scale.factor",
             "particles2d.Emitter.rate", 0, 24, 0, 60, 1, onto="jump_hole"),
        bind("jump_hole_draws_wide", "jump_hole", "transform2d.Scale.factor",
             "particles2d.Emitter.area_width", 0, 24, 0, 110, 1, onto="jump_hole"),
        bind("jump_hole_draws_high", "jump_hole", "transform2d.Scale.factor",
             "particles2d.Emitter.area_height", 0, 24, 0, 110, 1, onto="jump_hole"),
        bind("jump_hole_grows", "hero", "jump.Jumper.charge", "transform2d.Scale.factor",
             0, 1, 0, JUMP_HOLE_SIZE, 1, onto="jump_hole"),
        spin("jump_hole_turns", "jump_hole", 150),
        # The departure (D21, D22): held full for three seconds, the same hole goes on growing,
        # without end, its middle going up so that it never covers him (it is drawn to him, it
        # cannot be on him); the bigger it is, the faster he is thrown, up to a limit.
        bind("jump_hole_swells", "hold", "transform2d.Position.x", "sprite2d.Sprite.width",
             DEPARTURE_HOLD, DEPARTURE_HOLD + 1000, 2, 2 + 2000 * HOLE_GROWTH / JUMP_HOLE_SIZE,
             1, onto="jump_hole"),
        bind("jump_hole_swells_high", "hold", "transform2d.Position.x", "sprite2d.Sprite.height",
             DEPARTURE_HOLD, DEPARTURE_HOLD + 1000, 2, 2 + 2000 * HOLE_GROWTH / JUMP_HOLE_SIZE,
             1, onto="jump_hole"),
        bind("jump_hole_rises", "hold", "transform2d.Position.x", "follow2d.Follow.offset_y",
             DEPARTURE_HOLD, DEPARTURE_HOLD + 1000, JUMP_HOLE_Y,
             JUMP_HOLE_Y - 1000 * HOLE_GROWTH, 1, onto="jump_hole"),
        bind("jump_strengthens", "hold", "transform2d.Position.x", "jump.Jumper.speed",
             DEPARTURE_HOLD, DEPARTURE_HOLD + LAUNCH_GROWTH, JUMP_SPEED, LAUNCH_SPEED, 1,
             onto="hero"),
    ]


# What the lens adds at rest: a dark vignette, as in Limbo, a little glow and grain.
BASE_VIGNETTE = 0.42
BASE_VIGNETTE_SIZE = 0.48

# Costs and gains (docs: the resources must last and come back well).
LIFE_DRAIN = 100 / 720  # full, the body lasts twelve minutes
DIG_MATTER = 0.25  # for each cell of ground dug


def hands(fixed=True, harvest_by_hands=True):
    """The two hands (module loadout): the left one answers to the left button, the right one to
    the right button. In the tutorial they are fixed: white on the left, black on the right, as
    on the hero; later the colours come to either. A hand that uses its power glows by the hero's
    hand, in its colour. The harvest is the harvest key only: the two buttons together use each
    hand on its own."""
    # Both buttons held together harvest, as the harvest key (Martin, 2 December 2026): the
    # other one joins the first whenever it comes (late), so no hand ever waits.
    kit = {"tag.Tag": {"tag": "kit"}, "loadout.Kit": {"unlocked": ["black", "white"],
                                                       "together": 0, "late": True}}
    if fixed:
        # No combination is made by the two hands (the harvest is its key, D10): no waiting to see
        # whether the other hand comes too, a power starts at once (and a wall starts where the
        # button was pressed, however fast it is drawn).
        kit["loadout.Kit"].update({"unlocked": [], "change": "locked"})
    # The wheel of the colours: Shift held alone (D8, P1); shut while the hands are fixed.
    kit["ui.Wheel"] = {"action": kit["loadout.Kit"].get("change", "change"),
                       "pointer_x": "pointer_x", "pointer_y": "pointer_y"}
    made = [entity("kit", 0, 0, kit),
            {"name": "harvest_combo", "components": {
                "tag.Tag": {"tag": "harvest_combo"},
                "loadout.Combo": {"a": "black", "b": "white", "result": "harvest",
                                  "by_triggers": harvest_by_hands}}}]
    # The White is always in his left hand, the Black in his right (Martin, 11 December 2026);
    # the other colours go in either.
    for name, slot, side, item in (("hand_left", 0, -1, "white"), ("hand_right", 1, 1, "black")):
        hand = {"order": slot, "trigger": name,
                "barred": ["black" if item == "white" else "white"]}
        if fixed:
            hand["item"] = item
        made.append(entity(name, 0, 0, {
            "tag.Tag": {"tag": name},
            "loadout.Slot": hand,
            "sprite2d.Sprite": {"atlas": "orb", "width": 30, "height": 30,
                                "layer": LAYERS["hero"] + 2, "unlit": True, "alpha": 0},
            "sprite2d.FrameBind": {"field": "loadout.Slot.item",
                                   "frame_count": len(POWER_COLOURS) + 1},
            # In his hand, whatever he does (the hand of each picture, turned with him).
            "follow2d.Follow": {"target": "hero", "point": f"hand_{item}",
                                "offset_x": side * 18, "offset_y": 11, "stiffness": 1},
        }))
        made.append(bind(f"{name}_glows", name, "loadout.Slot.acting", "sprite2d.Sprite.alpha",
                         0, 1, 0, 240, 1, onto=name))
    return made


# Caps on the particles alive at once (Martin, 11 December 2026: a tree in many pieces, each with
# its burst of leaves and its chips as it lands, and the chips of the ground a power digs, filled
# the screen): those of the debris (things that break, ground and wood dug), of the dust spiralling
# into a power's hole, and all of them.
DEBRIS_POOL = 1
VORTEX_POOL = 2  # the dust that spirals into the holes of the powers
PARTICLE_BUDGETS = [(DEBRIS_POOL, 200), (VORTEX_POOL, 140), (0, 1200)]


def particle_budgets():
    """The caps on the particles of a scene (PARTICLE_BUDGETS)."""
    return [entity(f"particles_budget_{pool}", 0, 0,
                   {"particles2d.Budget": {"pool": pool, "max": most}})
            for pool, most in PARTICLE_BUDGETS]


# The White keeps what it holds (Martin, 12 December 2026: nothing resists the Black but the White
# and what it protects): the wells, diggers and carvers of the Black leave alone what is inside a
# bubble of the White (a barrier, a source bubble).
SHIELDS = ["barrier", "shield"]
ALLOY_MASS = 400  # a stone this heavy no well can swallow: an alloy with the White. None can be
# made (Martin, 12 December 2026): there are only natural ones (structures, civilisations).


def powers(harvest_locked=False):
    """The effects of the hands (loadout.Ability), each switched on while a hand uses it.

    The black (GDD, Noir): a black hole where the pointer is, within reach, that grows while the
    button is held and costs more matter the bigger it is. It pulls loose things, swallows what
    reaches its heart and digs the ground there: it destroys, it gives nothing back (Martin,
    3 December 2026: used without stop, even on matter, it only costs matter)."""
    hole = entity("black_hole", 0, 0, {
        "tag.Tag": {"tag": "black_hole"},
        "transform2d.Disabled": {},
        "loadout.Ability": {"item": "black", "kind": "matter", "per_use": 0.5},
        "aim2d.Aim": {"from": "hero", "range": 240},
        "attractor2d.Attractor": {"start_radius": 12, "grow": 45, "max_radius": 90,
                                  "shrink": 260, "pull": 1500, "pulls": ["rock", "debris", "watcher", "sentinel"],
                                  "inner": HEART, "wastes": True, "shields": SHIELDS},
        # Matter a second for each unit of radius: about a unit a second at full size.
        "reserve.Drain": {"kind": "matter", "field": "attractor2d.Attractor.radius",
                          "per_unit": 0.012},
        "terrain2d.Digger": {"radius": 0, "layers": ["ground"], "shields": SHIELDS},
        "cellbody2d.Carver": {"layers": ["wood", "wood_back"], "shields": SHIELDS},
        # (What the ray of the Red vanishes into: as wide as its heart.)
        "collision2d.Collider": {"width": 0, "height": 0, "layer": ["hole"], "mask": []},
        "sprite2d.Sprite": {"atlas": "black_hole", "width": 2, "height": 2,
                            "layer": LAYERS["hero"] + 5, "unlit": True},
        "transform2d.Scale": {"factor": 0},
        **HOLE_LOOP,
        "transform2d.Rotation": {},
        # Its ring lights the ground; dust spirals into it.
        "light2d.Light": {"radius": 0, "red": 190, "green": 210, "blue": 255, "intensity": 0},
        "particles2d.Emitter": dict(VORTEX_EMITTER, pull=1800, swirl=520),
    })
    # The white (GDD, Blanc): pressed, a bubble grows where the pointer was; dragged further than
    # wall_drag, it becomes a wall to the pointer. Let go, the barrier is raised and paid in carbon
    # for its size; one at a time (a new one takes its place, D29).
    white = entity("white_caster", 0, 0, {
        "tag.Tag": {"tag": "white_caster"},
        "transform2d.Disabled": {},
        "loadout.Ability": {"item": "white"},
        "aim2d.Aim": {"from": "hero", "range": 260, "lock": True},
        "sketch2d.Sketch": {"pool": 0, "start_radius": 18, "grow": 70, "max_radius": 140,
                            "drag": 50, "thickness": 14, "kind": "carbon",
                            # Three times what it was (Martin, 2 December 2026).
                            "per_unit": 0.075, "atlas": "barrier", "preview": 2,
                            "layer": LAYERS["hero"] + 4},
    })
    # The harvest (GDD §7), the harvest key: a bubble grows where the pointer is; everything inside
    # it is swallowed and sorted, and comes into the reserves when the harvest ends; the ground it
    # digs gives matter, and only matter (the ground feeds the black, not the white: Martin,
    # 3 December 2026). It is free to start (it is how one comes back from too little), and wears
    # a little matter while it lasts.
    gather = entity("harvest_bubble", 0, 0, {
        "tag.Tag": {"tag": "harvest_bubble"},
        "transform2d.Disabled": {},
        "loadout.Ability": {"item": "harvest"},
        "aim2d.Aim": {"from": "hero", "range": 240},
        "attractor2d.Attractor": {"start_radius": 14, "grow": 40, "max_radius": 80,
                                  "shrink": 300, "pull": 300, "pulls": ["rock", "debris", "watcher", "sentinel"], "inner": 1,
                                  "deferred": True, "shields": SHIELDS},
        "reserve.Drain": {"kind": "matter", "per_second": 0.1,
                          "field": "attractor2d.Attractor.radius", "per_unit": 0.004},
        "terrain2d.Digger": {"radius": 0, "layers": ["ground"], "shields": SHIELDS},
        "reserve.Gain": {"kind": "matter", "field": "terrain2d.Digger.last",
                         "per_unit": DIG_MATTER},
        "sprite2d.Sprite": {"atlas": "harvest", "width": 2, "height": 2,
                            "layer": LAYERS["hero"] + 5, "unlit": True},
        "transform2d.Scale": {"factor": 0},
        "light2d.Light": {"radius": 0, "red": 200, "green": 245, "blue": 240, "intensity": 0},
        "particles2d.Emitter": dict(VORTEX_EMITTER, pull=700, swirl=260, red=215, green=250,
                                    blue=245),
    })
    # What the harvest takes of the trees (cells, cellbody2d) comes in as green, for its weight:
    # a carver that follows the pointer as the bubble does, as wide as its heart.
    wood = entity("harvest_wood", 0, 0, {
        "tag.Tag": {"tag": "harvest_wood"},
        "aim2d.Aim": {"from": "hero", "range": 240},
        "cellbody2d.Carver": {"layers": ["wood", "wood_back"], "shields": SHIELDS},
        "reserve.Gain": {"kind": "green", "field": "cellbody2d.Carver.last",
                         "per_unit": TREE_GREEN_PER},
        # Chips fly where it takes wood (ARBRES.md A4), as many as it takes.
        "particles2d.Emitter": {
            "rate": 0, "lifetime": 0.7, "lifetime_spread": 0.3, "speed": 150,
            "speed_spread": 80, "angle": -90, "spread": 200, "gravity_y": 800, "size": 5,
            "end_size": 3, "red": 46, "green": 50, "blue": 48, "fade": True, "additive": False,
            "unlit": True, "area_width": 30, "area_height": 30, "layer": LAYERS["hero"] - 1,
            "max": 60, "pool": DEBRIS_POOL},
        "bind.Bind": {"source": "cellbody2d.Carver.last", "target": "particles2d.Emitter.rate",
                      "low": 0, "high": 80, "out_low": 0, "out_high": 240}})
    shortcut = {"name": "harvest_key", "components": {
        "tag.Tag": {"tag": "harvest_key"},
        # Locked, the key does nothing until the tutorial gives it.
        "loadout.Shortcut": {"action": "locked" if harvest_locked else "harvest",
                             # In order of the hands: the white one on the left (first slot).
                             "first": "white", "second": "black"}}}
    # One barrier at a time (D29): a new one takes the place of the last.
    walls = [entity("barrier_1", 0, 0, {"tag.Tag": {"tag": "barrier"},
                                        **barrier_parts({}, holds=["hero"]),
                                        "sketch2d.Placed": {"pool": 0}})]
    return particle_budgets() + [
        white,
        bind("white_reaches_x", "white_caster", "aim2d.Aim.reach_x", "sketch2d.Sketch.end_x",
             -100000, 100000, -100000, 100000, 1, onto="white_caster"),
        bind("white_reaches_y", "white_caster", "aim2d.Aim.reach_y", "sketch2d.Sketch.end_y",
             -100000, 100000, -100000, 100000, 1, onto="white_caster"),
    ] + walls + [
        gather, shortcut, wood,
        # The harvest leaves a hole, most of its bubble wide.
        bind("harvest_digs", "harvest_bubble", "attractor2d.Attractor.heart",
             "terrain2d.Digger.radius", 0, 1000, 0, 700, 1, onto="harvest_bubble"),
        bind("harvest_cuts", "harvest_bubble", "attractor2d.Attractor.heart",
             "cellbody2d.Carver.radius", 0, 1000, 0, 700, 1, onto="harvest_wood"),
        bind("harvest_shows", "harvest_bubble", "attractor2d.Attractor.radius",
             "transform2d.Scale.factor", 0, 1000, 0, 1000, 1, onto="harvest_bubble"),
        hole,
        bind("black_hole_digs", "black_hole", "attractor2d.Attractor.heart",
             "terrain2d.Digger.radius", 0, 1000, 0, 1000, 1, onto="black_hole"),
        bind("black_hole_cuts", "black_hole", "attractor2d.Attractor.heart",
             "cellbody2d.Carver.radius", 0, 1000, 0, 1000, 1, onto="black_hole"),
        bind("black_hole_shows", "black_hole", "attractor2d.Attractor.radius",
             "transform2d.Scale.factor", 0, 1000, 0, 1000, 1, onto="black_hole"),
        spin("black_hole_turns", "black_hole", 180),
        # It drinks the light: a shadow around it, as wide as it grows (fiches, "règles
        # transverses": the black hole absorbs the light and makes a zone of shadow around it).
        entity("black_hole_shadow", 0, 0, {
            "tag.Tag": {"tag": "black_hole_shadow"},
            "follow2d.Follow": {"target": "black_hole", "stiffness": 1},
            "sprite2d.Sprite": {"atlas": "glow", "width": 1, "height": 1,
                                "layer": LAYERS["hero"] + 4, "alpha": 0, "unlit": True,
                                "red": 0, "green": 0, "blue": 3}}),
        # (Never a size of 0, which would be the picture's own size: none while it is closed.)
        bind("black_hole_shadow_wide", "black_hole", "attractor2d.Attractor.radius",
             "sprite2d.Sprite.width", 0, 100, 1, 700, 1, onto="black_hole_shadow"),
        bind("black_hole_shadow_tall", "black_hole", "attractor2d.Attractor.radius",
             "sprite2d.Sprite.height", 0, 100, 1, 700, 1, onto="black_hole_shadow"),
        bind("black_hole_shadow_dark", "black_hole", "attractor2d.Attractor.radius",
             "sprite2d.Sprite.alpha", 0, 15, 0, 170, 1, onto="black_hole_shadow"),
        # (What the ray of the Red vanishes into: its heart.)
        bind("black_hole_wide", "black_hole", "attractor2d.Attractor.heart",
             "collision2d.Collider.width", 0, 1000, 0, 2000, 1, onto="black_hole"),
        bind("black_hole_tall", "black_hole", "attractor2d.Attractor.heart",
             "collision2d.Collider.height", 0, 1000, 0, 2000, 1, onto="black_hole"),
    ] + power_glow("black_hole", "black_hole", "attractor2d.Attractor.radius", 90, 260, 110,
                   320) + power_glow("harvest", "harvest_bubble", "attractor2d.Attractor.radius",
                                     80, 220, 70, 220) + digging_dust("black_hole") + digging_dust("harvest_bubble") + [
        # The white: sparks of glass where a barrier is being raised.
        entity("white_sparks", 0, 0, {
            "tag.Tag": {"tag": "white_sparks"},
            "follow2d.Follow": {"target": "white_caster", "stiffness": 1},
            "particles2d.Emitter": {
                "rate": 0, "lifetime": 0.9, "lifetime_spread": 0.3, "speed": 40,
                "speed_spread": 30, "wander": 30, "size": 4, "end_size": 1, "red": 210,
                "green": 250, "blue": 245, "alpha": 230, "fade": True, "additive": True,
                "unlit": True, "light": False, "layer": LAYERS["hero"] + 4, "area_width": 60,
                "area_height": 60, "max": 120}}),
        bind("white_sparkles", "white_caster", "sketch2d.Sketch.radius",
             "particles2d.Emitter.rate", 0, 140, 0, 90, 1, onto="white_sparks"),
        bind("white_sparkles_wide", "white_caster", "sketch2d.Sketch.radius",
             "particles2d.Emitter.area_width", 0, 140, 0, 260, 1, onto="white_sparks"),
        bind("white_sparkles_high", "white_caster", "sketch2d.Sketch.radius",
             "particles2d.Emitter.area_height", 0, 140, 0, 260, 1, onto="white_sparks"),
    ]


def power_glow(name, holder, size_field, size_high, radius, rate, area):
    """A power that lights around it and draws dust in, as much as it is big."""
    return [
        bind(f"{name}_lights", holder, size_field, "light2d.Light.intensity", 0, size_high,
             0, 0.8, 1, onto=holder),
        bind(f"{name}_lights_far", holder, size_field, "light2d.Light.radius", 0, size_high,
             0, radius, 1, onto=holder),
        bind(f"{name}_draws", holder, size_field, "particles2d.Emitter.rate", 0, size_high,
             0, rate, 1, onto=holder),
        bind(f"{name}_draws_wide", holder, size_field, "particles2d.Emitter.area_width", 0,
             size_high, 0, area, 1, onto=holder),
        bind(f"{name}_draws_high", holder, size_field, "particles2d.Emitter.area_height", 0,
             size_high, 0, area, 1, onto=holder),
    ]


# How a barrier shows (D29): it springs up, glass glints fly off it, then it breathes a little.
BARRIER_LOOK = {"appear": 0.35, "wobble": 0.025, "sparks": 16, "spark_speed": 70,
                "spark_life": 0.7, "spark_size": 5, "spark_color": 0xD2FAF5E6}


def barrier_parts(shape, holds=None):
    """What a barrier of the White is made of: a solid shape that stops from outside
    (collision2d.Shape: a bubble or a wall), a time that stands still in a bubble for the stones
    (area2d.Area, D6), and its picture of glass that springs up (sketch2d.Look)."""
    area = {"shape": True, "layers": ["rock"], "speed": 0}
    if holds:
        area["holds"] = holds
    return {
        "collision2d.Shape": dict({"layer": ["barrier"]}, **shape),
        "area2d.Area": area,
        "sketch2d.Look": dict({"atlas": "barrier", "disc": 0, "segment": 1,
                               "layer": LAYERS["hero"] + 4}, **BARRIER_LOOK),
    }

VORTEX_EMITTER = {"rate": 0, "lifetime": 1.6, "lifetime_spread": 0.4, "speed": 0,
                  "speed_spread": 20, "drag": 1.6, "size": 5, "end_size": 1.5, "red": 205, "green": 220,
                  "blue": 255, "alpha": 230, "fade": True, "additive": True, "unlit": True,
                  "layer": LAYERS["hero"] + 4, "max": 260, "pool": VORTEX_POOL}


def digging_dust(holder):
    """Chips of ground thrown up where a power digs: dark ones and a few bright grains of
    carbon, as many as the cells dug."""
    name = f"{holder}_chips"
    return [
        entity(name, 0, 0, {
            "tag.Tag": {"tag": name},
            "follow2d.Follow": {"target": holder, "stiffness": 1},
            "particles2d.Emitter": {
                "rate": 0, "lifetime": 1.1, "lifetime_spread": 0.4, "speed": 160,
                "speed_spread": 110, "angle": -90, "spread": 150, "gravity_y": 700,
                "drag": 0.6, "size": 5, "end_size": 2.5, "red": 150, "green": 152,
                "blue": 160, "alpha": 255, "fade": True, "additive": False, "unlit": False,
                "layer": LAYERS["hero"] - 1, "area_width": 50, "area_height": 30,
                "max": 220, "pool": DEBRIS_POOL}}),
        bind(f"{name}_fly", holder, "terrain2d.Digger.last", "particles2d.Emitter.rate", 0,
             40, 0, 600, 1, onto=name),
    ]


ROCK_MELTS = 1.2  # a rock is vaporised past this heat (the ray of the Red: about half a second)


def rock_entity(name, x, y, kind="matter", amount=25, atlas="rock"):
    """A loose rock on the ground: it falls, a black hole pulls and swallows it."""
    return entity(name, x, y, {
        "sprite2d.Sprite": {"atlas": atlas, "width": ROCK, "height": ROCK,
                            "layer": LAYERS["hero"] - 2},
        "transform2d.Velocity": {},
        "collision2d.Collider": {"width": 26, "height": 22, "layer": ["rock"],
                                 "mask": ["ground", "barrier"]},
        "collision2d.Body": {},
        "collision2d.Blocked": {},
        "gravity2d.Gravity": {"y": 1800, "terminal_speed": 1100},
        "attractor2d.Absorbable": {"mass": 10},
        "reserve.Yield": {"kind": kind, "amount": amount},
        # The ray of the Red vaporises it (nothing to gather).
        "beam2d.Heat": {"melts": ROCK_MELTS, "cool": 0.5, "prefab": "red_puff"},
        # A natural alloy with the White shows its veins (the second cell of the rock).
        **({"bind.Bind": {"source": "attractor2d.Absorbable.mass",
                          "target": "sprite2d.Sprite.frame", "low": ALLOY_MASS - 1,
                          "high": ALLOY_MASS, "out_low": 0, "out_high": 1}}
           if atlas == "rock" else {}),
    })


def lying(stone):
    """A stone set down on the ground: on it from the start (whatever order the systems run in
    on the first tick, its sound of landing does not play)."""
    stone["components"]["collision2d.Blocked"] = {"below": True}
    return stone


def fossil_entity(name, x, y, amount=30):
    """A fossil (carbon): a pale stone that glows a little in the dark, to be found."""
    made = rock_entity(name, x, y, kind="carbon", amount=amount, atlas="fossil")
    made["components"]["light2d.Light"] = {"radius": 70, "red": 220, "green": 232,
                                           "blue": 236, "intensity": 0.45, "flicker": 0.25,
                                           "flicker_speed": 1.5}
    return made


def deposit(name, x, ground_y, count=3, amount=12):
    """A deposit of carbon for the white: crystals half in the ground, that do not move; the
    harvest (or a black hole) swallows them one by one, each worth amount of carbon. The first
    one glows into the dark, to be seen from afar."""
    made = []
    for index in range(count):
        offset = (index - (count - 1) / 2) * 22
        size = 34 if index != count // 2 else 44
        crystal_entity = entity(f"{name}_{index}", x + offset, ground_y - size * 0.32, {
            "sprite2d.Sprite": {"atlas": "crystal", "width": size, "height": size,
                                "layer": LAYERS["hero"] - 3, "unlit": True},
            "collision2d.Collider": {"width": 20, "height": 20, "layer": ["rock"],
                                     "mask": []},
            "attractor2d.Absorbable": {"mass": 10},
            "reserve.Yield": {"kind": "carbon", "amount": amount},
        })
        if index == count // 2:
            crystal_entity["components"]["light2d.Light"] = {
                "radius": 120, "red": 226, "green": 234, "blue": 246, "intensity": 0.6,
                "flicker": 0.15, "flicker_speed": 1.2}
        made.append(crystal_entity)
    return made


def buried(ground_y, width):
    """Resources in the ground: a stone of matter or a crystal of carbon every few hundred units,
    at depths that change; none in the hard rock of the landing."""
    rng = np.random.default_rng(5)
    made = []
    for index, x in enumerate(range(380, int(width) - 200, 230)):
        depth = rng.uniform(60, 1100)
        if LANDING_ROCK[0] - 40 < x < LANDING_ROCK[1] + 40 and depth < 420:
            continue
        y = ground_y + depth
        if index % 2 == 0:
            made.append(entity(f"ore_{index}", x, y, {
                "sprite2d.Sprite": {"atlas": "ore", "width": 30, "height": 30,
                                    "layer": LAYERS["hero"] - 3},
                "collision2d.Collider": {"width": 20, "height": 20, "layer": ["rock"],
                                         "mask": []},
                "attractor2d.Absorbable": {"mass": 10},
                "reserve.Yield": {"kind": "matter", "amount": 14}}))
        else:
            made += deposit(f"buried_{index}", x, y + 12, count=2, amount=10)
    return made


def inventory():
    """The inventory (GDD §7): the inventory key shows, above the body, a bubble for the matter
    and one for the carbon, as big as there is of it."""
    # How far out they are (its x: 0 in him, 1 out), settling towards the toggle (D33).
    made = [entity("inventory", 0, 0, {"tag.Tag": {"tag": "inventory"},
                                       "toggle.Toggle": {"action": "inventory"},
                                       "tween2d.Settle": {"field": "transform2d.Position.x",
                                                            "toward": 0, "rate": 0.14}}),
            bind("inventory_goes", "inventory", "toggle.Toggle.on", "tween2d.Settle.toward",
                 0, 1, 0, 1, 1, onto="inventory")]
    for index, (kind, side) in enumerate((("matter", 1), ("carbon", -1))):
        name = f"{kind}_bubble"
        made.append(entity(name, 0, 0, {
            "tag.Tag": {"tag": name},
            "sprite2d.Sprite": {"atlas": "inventory", "frame": index, "width": 0,
                                "height": 0, "alpha": 0, "layer": LAYERS["hero"] + 6,
                                "unlit": True},
            "transform2d.Scale": {"factor": 1},
            "follow2d.Follow": {"target": "hero", "offset_x": 0, "offset_y": -10,
                                "stiffness": 0.6, "wave_y": 3, "wave_period": 2.2},
        }))
        # Out of his chest, up over his shoulder; back in the same way.
        for field, out_low, out_high, power in (
                ("follow2d.Follow.offset_x", 0, side * 36, 1),
                ("follow2d.Follow.offset_y", -10, -84, 1),
                ("sprite2d.Sprite.width", 8, 64, 0.7), ("sprite2d.Sprite.height", 8, 64, 0.7),
                ("sprite2d.Sprite.alpha", 0, 255, 0.5)):
            made.append(bind(f"{name}_{field.split('.')[-1]}", "inventory",
                             "transform2d.Position.x", field, 0, 1, out_low, out_high, power,
                             onto=name))
        made.append(bind(f"{kind}_fills", kind, "reserve.Reserve.fill",
                         "transform2d.Scale.factor", 0, 1, 0.15, 1, 0.5, onto=name))
    # The blue matter (D37): a third bubble, blue, above the two, as big as he has of it up to
    # the hundred that calls (BLUE_CALL).
    made.append(entity("blue_bubble", 0, 0, {
        "tag.Tag": {"tag": "blue_bubble"},
        "sprite2d.Sprite": {"atlas": "inventory", "frame": 1, "width": 0, "height": 0,
                            "alpha": 0, "layer": LAYERS["hero"] + 6, "unlit": True,
                            "red": BLUE[0], "green": BLUE[1], "blue": BLUE[2]},
        "transform2d.Scale": {"factor": 1},
        "follow2d.Follow": {"target": "hero", "offset_x": 0, "offset_y": -10, "stiffness": 0.6,
                            "wave_y": 3, "wave_period": 2.6}}))
    for field, out_low, out_high, power in (
            ("follow2d.Follow.offset_y", -10, -128, 1),
            ("sprite2d.Sprite.width", 8, 64, 0.7), ("sprite2d.Sprite.height", 8, 64, 0.7),
            ("sprite2d.Sprite.alpha", 0, 255, 0.5)):
        made.append(bind(f"blue_bubble_{field.split('.')[-1]}", "inventory",
                         "transform2d.Position.x", field, 0, 1, out_low, out_high, power,
                         onto="blue_bubble"))
    made.append(bind("blue_fills", "blue", "reserve.Reserve.amount", "transform2d.Scale.factor",
                     0, BLUE_CALL, 0.15, 1, 0.5, onto="blue_bubble"))
    # Biomass (D44): a grey bubble up on the left, there once he has some (grey: not known yet).
    made.append(entity("green_bubble", 0, 0, {
        "tag.Tag": {"tag": "green_bubble"},
        "sprite2d.Sprite": {"atlas": "inventory", "frame": 1, "width": 0, "height": 0,
                            "alpha": 0, "layer": LAYERS["hero"] + 6, "unlit": True,
                            "red": 150, "green": 152, "blue": 150},
        "transform2d.Scale": {"factor": 0},
        "follow2d.Follow": {"target": "hero", "offset_x": 0, "offset_y": -10, "stiffness": 0.6,
                            "wave_y": 3, "wave_period": 2.4}}))
    for field, out_low, out_high, power in (
            ("follow2d.Follow.offset_x", 0, -78, 1), ("follow2d.Follow.offset_y", -10, -140, 1),
            ("sprite2d.Sprite.width", 8, 56, 0.7), ("sprite2d.Sprite.height", 8, 56, 0.7),
            ("sprite2d.Sprite.alpha", 0, 255, 0.5)):
        made.append(bind(f"green_bubble_{field.split('.')[-1]}", "inventory",
                         "transform2d.Position.x", field, 0, 1, out_low, out_high, power,
                         onto="green_bubble"))
    made.append(bind("green_fills", "green", "reserve.Reserve.amount",
                     "transform2d.Scale.factor", 0, 60, 0, 1, 0.5, onto="green_bubble"))
    return made


def camera(bound_right, bound_bottom, y=None, stiffness=0.06):
    return entity("camera", VIEW_W / 2, VIEW_H / 2 if y is None else y, {
        "tag.Tag": {"tag": "camera"},
        "camera2d.Camera": {"zoom": ZOOM},
        "camera2d.CameraShake": {"strength": 0, "decay": 3, "speed": 30},
        # Brought back to life, the picture comes back from black.
        "spawner2d.Shooter": {"prefab": "fade_back", "action": "revive"},
        "postfx.Effects": {"vignette": BASE_VIGNETTE, "vignette_size": BASE_VIGNETTE_SIZE,
                           "edge_glow": 0, "edge_glow_size": 0.5, "bloom": 0.45,
                           "grain": 0.05, "rays": 0.22, "rays_x": 0.5, "rays_y": 0.08,
                           "rays_length": 0.22, "paused_blur": 0.8},
        # The dark between the lights: what the hero's glow does not reach stays dim.
        "light2d.Ambient": {"red": 92, "green": 94, "blue": 106},
        # Ori's camera: soft, a little ahead, the hero a little below the middle.
        # It turns as he does (on a round world, his ground stays at the bottom of the screen).
        "camera2d.CameraFollow": {"stiffness": stiffness, "dead_x": 30, "dead_y": 60,
                                  "turn": True, "turn_share": 0.08,
                                  "offset_y": -40, "look_ahead": 0.25,
                                  "bounded": True, "bound_left": 0, "bound_right": bound_right,
                                  "bound_top": -2000, "bound_bottom": bound_bottom},
    })


def sky_entity(coloured=False):
    return [
        entity("sky", 0, 0, {
            "tag.Tag": {"tag": "sky"},
            "sprite2d.Sprite": {"atlas": "sky_colour" if coloured else "sky", "width": VIEW_W,
                                "height": VIEW_H, "layer": LAYERS["sky"], "unlit": True},
            # Stars infinitely far (Martin, 17 December 2026): drawn at the zoom of the camera at
            # rest, whatever the camera's; going back (the panorama, space) never shrinks it.
            "sprite2d.Parallax": {"x": 0, "y": 0, "from_here": True, "zoom": ZOOM},
            "transform2d.Scale": {"factor": 1}}),
        entity("veil", 0, 0, {
            "tag.Tag": {"tag": "veil"},
            "sprite2d.Sprite": {"atlas": "veil_colour" if coloured else "veil",
                                "width": 1600 * 1.6, "height": 900 * 1.6,
                                "layer": LAYERS["sky"] + 5, "unlit": True, "alpha": 200},
            "sprite2d.Parallax": {"x": 0.06, "y": 0.06, "zoom": ZOOM}}),
    ]


def layer_entity(name, atlas, size, foot_y, parallax, layer, camera_y, alpha=255, lit=False):
    """A band of scenery repeated along x, its bottom at foot_y as seen from a camera at
    camera_y: farther planes (parallax below 1) move less, nearer ones (above 1) more."""
    width, height = size
    y = foot_y - height / 2 - camera_y * (1 - parallax)
    sprite = {"atlas": atlas, "width": width, "height": height, "layer": layer, "alpha": alpha}
    if not lit:
        sprite["unlit"] = True
    return entity(name, 0, y, {"sprite2d.Sprite": sprite,
                               "sprite2d.Parallax": {"x": parallax, "y": parallax,
                                                     "repeat_x": True}})


# The far planes that get a skirt: (name, atlas, size, foot from the ground, parallax, layer).
SKIRTED = [
    ("mountains", "mountains", None, lambda g: g + 30, 0.12, LAYERS["far"] - 20),
    ("hills_far", "hills_far", None, lambda g: g + 40, 0.25, LAYERS["far"]),
    ("hills_near", "hills_near", None, lambda g: g + 40, 0.55, LAYERS["near"]),
    ("ground_far", "ground_far", None, lambda g: g + 110, 0.88, LAYERS["ground"] - 8),
]


def foot_colour(atlas):
    """The colour of the bottom rows of a picture of the art (what its skirt continues)."""
    picture = np.asarray(Image.open(os.path.join(ART, atlas + ".png")).convert("RGBA"),
                         dtype=np.float64)[-6:]
    alpha = picture[..., 3:4] / 255.0
    colour = (picture[..., :3] * alpha).sum(axis=(0, 1)) / max(alpha.sum(), 1e-6)
    return [int(round(c)) for c in colour]


# ---------------------------------------------------------------------------------------------
# The looks of the biomes (D45): at least the quality of Lueur (docs/GAME_LUEUR.md), from its
# drawing (tools/artkit): planes of silhouettes that fade into the fog as they go back, mist
# between them, a low light and its shafts, a blurred foreground, fireflies and leaves. Before
# the fragments, a light tint by biome (D45). A biome with an atmosphere has its sky (a
# gradient over the stars); one without keeps space.

LOOK_PLANE_H = 1600  # the height of a plane's picture: tall, its tops never seen; its ground line,
# then down past the view
LOOK_PLANE_W = 2048
LOOK_FRONT_PAD = 700  # the foreground's picture goes this far past the view, up and down
LOOK_HERO_ON_SCREEN = 560  # in Lueur, where the hero's ground is on the screen (VIEW_H 720)
BIOME_LOOKS = {
    # Lueur's forest at dusk, almost grey, a little green.
    "forest": {
        "sky": ((10, 15, 16), (40, 52, 50), (172, 180, 162)),
        "sun": (232, 238, 214), "sun_strength": 1.0,
        # name, seed, parallax, ground on Lueur's screen, hill, trees, tree height, trunk,
        # leafy, grass, colour, blur
        "planes": [("ridge", 11, 0.12, 430, 50, 0, 0, 0, False, 0, (150, 158, 146), 3.0),
                   ("far", 12, 0.3, 470, 26, 40, 330, 7, True, 0, (110, 122, 112), 2.2),
                   ("mid", 13, 0.55, 510, 20, 22, 470, 12, True, 8, (56, 68, 62), 1.2),
                   ("near", 14, 0.78, 548, 14, 12, 640, 20, False, 14, (20, 27, 24), 0.5)],
        "mists": [("mist_far", 0.2, 440, (214, 222, 206, 120)),
                  ("mist_mid", 0.42, 490, (190, 204, 192, 110)),
                  ("mist_near", 0.9, 560, (150, 164, 156, 80))],
        "ink": (5, 7, 6),
        # Its ground: dark earth under grass (Lueur's), the lit edge just a hint; dug, its back
        # wall a little green.
        "ground": {"red": 7, "green": 9, "blue": 8, "top_red": 46, "top_green": 54,
                   "top_blue": 48, "lip": 5, "tufts": 20, "tuft_density": 0.75,
                   "pebbles": 0.25, "pebble_size": 12},
        "back": {"red": 30, "green": 35, "blue": 32, "top_red": 38, "top_green": 44,
                 "top_blue": 40},
        "fireflies": (210, 240, 180), "leaves": True,
        "ambient": (84, 96, 98), "tint": (246, 252, 242),
    },
}


def mix_colour(a, b, t):
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


# The four planes of a look, far to near: (name, parallax, ground on Lueur's screen, how far into
# the ink from the fog, blur).
LOOK_DEPTHS = [("ridge", 0.12, 430, 0.12, 3.0), ("far", 0.3, 470, 0.35, 2.2),
               ("mid", 0.55, 510, 0.7, 1.2), ("near", 0.78, 548, 0.92, 0.5)]


def biome_look(sky, fog, ink, light, strength, ambient, tint, planes, ground, back,
               sparks=None, leaves=False, snow=False, front="bare"):
    """A look made from a few numbers: its sky (None: space shows), the fog its far planes fade
    into and the ink of the near ones, its low light, its four planes ({name: (seed, hill,
    sharp, grass, [(kind of artkit's GROWERS, how many, how tall, how wide)])}), its ground and
    back wall (terrain2d.Look), and what floats in its air."""
    made_planes = []
    for name, parallax, on_screen, into, soft in LOOK_DEPTHS:
        seed, hill, sharp, grass, things = planes[name]
        made_planes.append({"name": name, "seed": seed, "parallax": parallax,
                            "ground": on_screen, "hill": hill, "sharp": sharp, "grass": grass,
                            "things": things, "colour": mix_colour(fog, ink, into),
                            "blur": soft})
    mists = [("mist_far", 0.2, 440, mix_colour(fog, (255, 255, 255), 0.35) + (110,)),
             ("mist_mid", 0.42, 490, mix_colour(fog, (255, 255, 255), 0.2) + (100,)),
             ("mist_near", 0.9, 560, fog + (70,))]
    return {"sky": sky, "sun": light, "sun_strength": strength, "planes": made_planes,
            "mists": mists, "ink": ink, "fireflies": sparks, "leaves": leaves, "snow": snow,
            "ground": ground, "back": back, "ambient": ambient, "tint": tint, "front": front}


def ground_look(body, top, lip=6, tufts=0, density=0.6, grain=0.08, made_of=None):
    """`made_of`: what its body shows when the camera is near (terrain2d.Look's strata, pebbles,
    cracks and their sizes), say {"strata": 0.6, "strata_size": 36}."""
    return {"red": body[0], "green": body[1], "blue": body[2], "top_red": top[0],
            "top_green": top[1], "top_blue": top[2], "lip": lip, "tufts": tufts,
            "tuft_density": density, "grain": grain, **(made_of or {})}


def back_look(colour):
    return {"red": colour[0], "green": colour[1], "blue": colour[2],
            "top_red": colour[0] + 8, "top_green": colour[1] + 8, "top_blue": colour[2] + 8}


BIOME_LOOKS.update({
    # Grassland at dusk: open hills, a few dead trees, tall grass; a little warm.
    "plain": biome_look(
        ((12, 13, 16), (48, 48, 46), (182, 174, 150)), (150, 146, 128), (16, 16, 13),
        (236, 226, 196), 1.0, (94, 92, 88), (252, 248, 236),
        {"ridge": (21, 60, 0, 0, []), "far": (22, 34, 0, 6, [("bare", 6, 260, 6)]),
         "mid": (23, 24, 0, 10, [("bare", 5, 380, 10), ("reeds", 6, 90, 70)]),
         "near": (24, 16, 0, 16, [("bare", 3, 560, 18), ("reeds", 10, 130, 90)])},
        ground_look((10, 10, 8), (58, 56, 46), 5, 16, 0.7,
                    made_of={"pebbles": 0.3, "pebble_size": 12}), back_look((34, 33, 28)),
        sparks=(236, 228, 190)),
    # Mountains: peaks behind peaks, firs, cold air; flakes in the wind.
    "highlands": biome_look(
        ((8, 12, 18), (36, 46, 58), (164, 176, 190)), (130, 142, 158), (12, 15, 19),
        (226, 236, 250), 0.9, (86, 92, 104), (240, 246, 255),
        {"ridge": (31, 170, 0.85, 0, []), "far": (32, 90, 0.6, 0, [("conifer", 34, 260, 7)]),
         "mid": (33, 50, 0.3, 0, [("conifer", 18, 400, 12)]),
         "near": (34, 20, 0, 8, [("conifer", 8, 600, 20), ("boulder", 4, 70, 120)])},
        ground_look((12, 13, 16), (76, 82, 94), 8, 7, 0.3,
                    made_of={"strata": 0.3, "strata_size": 56}), back_look((32, 35, 42)),
        snow=True),
    # Lakes: fronds and reeds over still water, damp air.
    "lakes": biome_look(
        ((9, 15, 17), (36, 56, 58), (170, 192, 188)), (128, 150, 148), (10, 15, 15),
        (220, 240, 236), 1.0, (84, 98, 100), (240, 252, 250),
        {"ridge": (41, 40, 0, 0, []), "far": (42, 22, 0, 0, [("palm", 14, 300, 8)]),
         "mid": (43, 16, 0, 10, [("palm", 9, 430, 12), ("reeds", 8, 110, 80)]),
         "near": (44, 10, 0, 14, [("palm", 3, 600, 18), ("reeds", 12, 150, 100)])},
        ground_look((9, 11, 11), (52, 62, 60), 5, 16, 0.5,
                    made_of={"cracks": 0.5, "crack_size": 70, "pebbles": 0.15}), back_look((30, 36, 36)),
        sparks=(196, 240, 230)),
    # Fire: cones on the horizon, ash in a red-brown sky, embers rising.
    "volcanic": biome_look(
        # Its red softened (Martin, 3 December 2026): a warm grey more than a red.
        ((13, 11, 11), (42, 35, 32), (142, 110, 94)), (104, 88, 80), (15, 12, 11),
        (242, 198, 168), 0.9, (98, 90, 86), (252, 244, 238),
        {"ridge": (51, 70, 0.4, 0, [("cone", 4, 300, 520)]),
         "far": (52, 40, 0.3, 0, [("cone", 2, 190, 330), ("spire", 8, 160, 60)]),
         "mid": (53, 28, 0, 0, [("bare", 5, 360, 10), ("boulder", 6, 80, 140)]),
         "near": (54, 16, 0, 0, [("bare", 2, 520, 16), ("spire", 4, 240, 80)])},
        ground_look((12, 10, 10), (82, 66, 58), 6,
                    made_of={"strata": 0.35, "strata_size": 28, "cracks": 1.0, "crack_size": 52}), back_look((34, 30, 28)),
        sparks=(240, 172, 124)),
    # Caverns open to the sky: needles of rock, no air to hide the stars.
    "caverns": biome_look(
        None, (84, 90, 104), (12, 13, 16), (200, 214, 236), 0.5, (88, 92, 104),
        (244, 248, 255),
        {"ridge": (61, 80, 0.5, 0, [("spire", 10, 300, 120)]),
         "far": (62, 40, 0.2, 0, [("spire", 18, 260, 80)]),
         "mid": (63, 26, 0, 0, [("spire", 10, 380, 90), ("boulder", 6, 90, 150)]),
         "near": (64, 14, 0, 0, [("spire", 5, 520, 110), ("boulder", 5, 110, 170)])},
        ground_look((12, 12, 14), (72, 74, 82), 7,
                    made_of={"strata": 0.4, "strata_size": 48, "pebbles": 0.2}), back_look((32, 33, 38))),
    # Old mines: headframes on bare hills, lamps long out.
    "mines": biome_look(
        None, (94, 90, 84), (14, 13, 12), (236, 206, 160), 0.6, (94, 90, 86),
        (252, 246, 236),
        {"ridge": (71, 70, 0.2, 0, []), "far": (72, 36, 0, 0, [("headframe", 3, 240, 90)]),
         "mid": (73, 24, 0, 0, [("headframe", 2, 340, 120), ("bare", 3, 320, 9),
                                 ("boulder", 5, 80, 130)]),
         "near": (74, 14, 0, 6, [("bare", 2, 500, 15), ("boulder", 5, 100, 160)])},
        ground_look((14, 13, 12), (82, 76, 68), 6, 0, 0.6, 0.14,
                    made_of={"pebbles": 0.65, "pebble_size": 10, "strata": 0.3}), back_look((36, 34, 31))),
    # The rare one: crystals everywhere, a cold blue glint in the dark (no air).
    "veins": biome_look(
        None, (80, 90, 110), (11, 13, 17), (190, 214, 255), 0.6, (86, 92, 108),
        (236, 244, 255),
        {"ridge": (81, 90, 0.7, 0, []), "far": (82, 40, 0.3, 0, [("shards", 16, 200, 140)]),
         "mid": (83, 26, 0, 0, [("shards", 10, 300, 200), ("spire", 4, 300, 80)]),
         "near": (84, 14, 0, 0, [("shards", 6, 420, 260)])},
        ground_look((11, 12, 15), (70, 80, 100), 7,
                    made_of={"strata": 0.3, "strata_size": 52, "cracks": 0.6, "crack_size": 40}), back_look((30, 33, 42)),
        sparks=(190, 220, 255)),
})
BIOME_LOOKS["forest"]["planes"] = [
    {"name": name, "seed": seed, "parallax": parallax, "ground": ground, "hill": hill,
     "forest": (trees, tall, trunk, leafy), "grass": grass, "colour": colour, "blur": soft}
    for name, seed, parallax, ground, hill, trees, tall, trunk, leafy, grass, colour, soft
    in BIOME_LOOKS["forest"]["planes"]]
BIOME_LOOKS["forest"].update({"snow": False, "front": "leafy"})
BIOME_LOOKS["lakes"]["front"] = "leafy"
for rocky in ("caverns", "mines", "veins"):
    BIOME_LOOKS[rocky]["front"] = None
LOOK_LAYERS = {"sky": LAYERS["sky"] + 7, "sun": LAYERS["sky"] + 8, "ridge": LAYERS["far"] - 24,
               "mist_far": LAYERS["far"] - 20, "far": LAYERS["far"] - 16,
               "haze": LAYERS["far"] - 14, "mist_mid": LAYERS["far"] - 12,
               "mid": LAYERS["far"] - 8, "rays": LAYERS["far"] - 4, "near": LAYERS["near"],
               "mist_near": LAYERS["near"] + 4, "foreground": 60}


def look_sky(colours):
    """A sky of an atmosphere, from top to horizon, light low down (Lueur's): a thin picture
    stretched across the view."""
    top, middle, low = colours
    rows = []
    for y in range(VIEW_H):
        t = y / (VIEW_H - 1)
        if t < 0.55:
            colour = [a + (b - a) * t / 0.55 for a, b in zip(top, middle)]
        else:
            colour = [a + (b - a) * ((t - 0.55) / 0.45) ** 1.6 for a, b in zip(middle, low)]
        rows.append(colour)
    rgb = np.repeat(np.array(rows, dtype=np.float64)[:, None, :], 64, axis=1)
    return to_image(rgb, np.ones(rgb.shape[:2]))


def look_pictures():
    """The pictures of the looks of the biomes, and the lights they share."""
    save(glow_picture(), "look_glow")
    save(ray_picture(), "look_ray")
    for index, name in enumerate(("mist_far", "mist_mid", "mist_near")):
        save(mist_picture(41 + index, LOOK_PLANE_W, 240, (0.9, 0.85, 0.8)[index]),
             f"look_{name}")
    save(sheet_of(leaf_frames(32, 8, (255, 255, 255)), 4, 32, 32), "look_leaves", cell=(32, 32))
    for biome, look in BIOME_LOOKS.items():
        if look["sky"]:
            save(look_sky(look["sky"]), f"{biome}_sky")
        frames, _ = near_things(look)
        save(sheet_of(frames, len(frames), *NEAR_CELL), f"{biome}_near_things", cell=NEAR_CELL)
        for plane in look["planes"]:
            if plane["name"] == "near":
                continue
            line = LOOK_PLANE_H - (VIEW_H + 40 - plane["ground"])
            if "forest" in plane:
                mask = forest_band(plane["seed"], LOOK_PLANE_W, LOOK_PLANE_H, line,
                                   plane["hill"], *plane["forest"], plane["grass"], SUPER)
            else:
                mask = band(plane["seed"], LOOK_PLANE_W, LOOK_PLANE_H, line, plane["hill"],
                            plane["things"], SUPER, plane["sharp"], plane["grass"])
            if plane["blur"] > 0:
                mask = mask.filter(ImageFilter.GaussianBlur(plane["blur"]))
            save(tinted(mask, plane["colour"]), f"{biome}_{plane['name']}")
        if look["front"]:
            save(tinted(foreground_mask(31, LOOK_PLANE_W, VIEW_H + 2 * LOOK_FRONT_PAD, SUPER,
                                        LOOK_FRONT_PAD, look["front"] == "leafy", grass=False),
                        look["ink"]), f"{biome}_foreground")


def on_screen(name, x, y, sprite, parallax_x, parallax_y, extra=None):
    """Something of a look where it shows on the screen (x, y from the middle of the view),
    moving by the share of the camera's movement given."""
    return entity(name, x, y, {"sprite2d.Sprite": sprite,
                               "sprite2d.Parallax": {"x": parallax_x, "y": parallax_y,
                                                     "from_here": True},
                               **(extra or {})})


def look_scenery(ground_y, biome):
    """The planes of a biome's look (BIOME_LOOKS), from its sky to its foreground."""
    look = BIOME_LOOKS[biome]
    camera_y = ground_y - 100
    sun = look["sun_strength"]
    r, g, b = look["sun"]
    made = [
        on_screen("look_sky", 0, 0, {"atlas": f"{biome}_sky", "width": VIEW_W * 1.2,
                                     "height": VIEW_H * 1.2, "layer": LOOK_LAYERS["sky"],
                                     "unlit": True}, 0, 0)] if look["sky"] else []
    made += [
        on_screen("look_sun", -220, 10, {
            "atlas": "look_glow", "width": 900, "height": 700, "red": r, "green": g,
            "blue": b, "alpha": round(200 * sun), "additive": True,
            "layer": LOOK_LAYERS["sun"], "unlit": True}, 0, 0.05),
        # The low light again, in front of the far planes: it bleeds through the trees; and as a
        # light, it lights the near planes on its side.
        on_screen("look_haze", -220, -10, {
            "atlas": "look_glow", "width": 1400, "height": 900, "red": r, "green": g,
            "blue": b, "alpha": round(90 * sun), "additive": True,
            "layer": LOOK_LAYERS["haze"], "unlit": True}, 0, 0.3),
        on_screen("look_sunlight", -260, 10, {
            "atlas": "look_glow", "width": 1500, "height": 1100, "red": r, "green": g,
            "blue": b, "alpha": round(210 * sun), "light": True,
            "layer": LOOK_LAYERS["haze"]}, 0, 0.3),
    ]
    for plane in look["planes"]:
        name, parallax, colour = plane["name"], plane["parallax"], plane["colour"]
        if name == "near":
            continue  # things on the ground itself (look_near_things)
        foot = ground_y + 200  # Lueur's planes end 40 under the view: 200 under his ground
        made.append(layer_entity(f"look_{name}", f"{biome}_{name}", (LOOK_PLANE_W, LOOK_PLANE_H),
                                 foot, parallax, LOOK_LAYERS[name], camera_y,
                                 lit=name == "near"))
        # Under it, its colour all the way down: the camera down in the ground (a dig), no edge.
        y = foot - camera_y * (1 - parallax) - 2
        made.append(entity(f"look_{name}_skirt", 0, y + 3000, {
            "sprite2d.Sprite": {"atlas": "plain", "width": 200000, "height": 6000,
                                "layer": LOOK_LAYERS[name], "unlit": name != "near",
                                "red": colour[0], "green": colour[1], "blue": colour[2]},
            "sprite2d.Parallax": {"x": parallax, "y": parallax}}))
    for name, parallax, ground, (mr, mg, mb, ma) in look["mists"]:
        made.append(layer_entity(f"look_{name}", f"look_{name}", (LOOK_PLANE_W, 240),
                                 ground_y + (ground - LOOK_HERO_ON_SCREEN) + 120, parallax,
                                 LOOK_LAYERS[name], camera_y, alpha=ma))
        made[-1]["components"]["sprite2d.Sprite"].update({"red": mr, "green": mg, "blue": mb})
    # Shafts of light through the trees, from the low light.
    for index, (x, angle, alpha) in enumerate([(-340, -28, 70), (-120, -24, 50), (120, -31, 40)]):
        made.append(on_screen(f"look_ray_{index}", x, -420, {
            "atlas": "look_ray", "width": 180, "height": 900, "pivot_y": 0.0, "red": r,
            "green": g, "blue": b, "alpha": round(alpha * sun), "additive": True,
            "layer": LOOK_LAYERS["rays"], "unlit": True}, 0, 0.1,
            {"transform2d.Rotation": {"angle": angle}}))
    # What hangs between the camera and him (a look with a front), blurred: branches from the
    # canopy over him, in the world (Martin: not following him into the sky or the ground), a
    # little faster than it (nearer); put back over him once he is down (look_settles). Going
    # down, they rise out of the view; its picture goes far up, its top never seen.
    made += [] if not look["front"] else [
        entity("look_foreground", 0, round(camera_y * 1.35, 2), {
            "sprite2d.Sprite": {"atlas": f"{biome}_foreground", "width": LOOK_PLANE_W,
                                "height": VIEW_H + 2 * LOOK_FRONT_PAD,
                                "layer": LOOK_LAYERS["foreground"], "unlit": True},
            "sprite2d.Parallax": {"x": 1.35, "y": 1.35, "repeat_x": True}})]
    if look["snow"]:
        made.append(entity("look_snow", 0, -460, {
            "follow2d.Follow": {"target": "camera", "offset_y": -460, "stiffness": 1},
            "particles2d.Emitter": {
                "rate": 22, "lifetime": 9, "lifetime_spread": 2, "speed": 40,
                "speed_spread": 15, "angle": 110, "spread": 30, "gravity_y": 6, "wander": 30,
                "area_width": 1700, "size": 4, "end_size": 3, "red": 230, "green": 236,
                "blue": 246, "alpha": 190, "fade": True, "unlit": True,
                "layer": LAYERS["hero"] + 2, "max": 220}}))
    if not look["fireflies"]:
        return made
    fr, fg, fb = look["fireflies"]
    made.append(entity("look_fireflies", 0, 0, {
        "follow2d.Follow": {"target": "camera", "offset_y": 60, "stiffness": 1},
        "particles2d.Emitter": {
            "rate": 3, "lifetime": 6, "lifetime_spread": 2, "speed": 6, "speed_spread": 4,
            "wander": 22, "area_width": 1500, "area_height": 300, "size": 12, "end_size": 9,
            "red": fr, "green": fg, "blue": fb, "alpha": 220, "additive": True,
            "unlit": True, "layer": LAYERS["hero"] + 1, "max": 40}}))
    if look["leaves"]:
        ir, ig, ib = look["ink"]
        made.append(entity("look_leaves", 0, -460, {
            "follow2d.Follow": {"target": "camera", "offset_y": -460, "stiffness": 1},
            "particles2d.Emitter": {
                "rate": 1.4, "lifetime": 11, "lifetime_spread": 3, "speed": 30,
                "speed_spread": 10, "angle": 100, "spread": 40, "gravity_y": 4, "drag": 0.05,
                "wander": 45, "area_width": 1600, "size": 22, "end_size": 20, "red": ir + 20,
                "green": ig + 20, "blue": ib + 20, "atlas": "look_leaves",
                "layer": LAYERS["hero"] + 2, "max": 30}}))
    return made


def look_settles(biome):
    """Once he is down, the planes of a look are put back around the camera, wherever the ground
    is (they were placed for a ground at GROUND_Y): each counts the camera's moves from there on
    (sprite2d.Parallax.from_here) and never moves by itself (Martin: planes that slid after the
    ground's level gave nausea); after a cave, under the dark. The near plane is not a picture
    but things on the ground itself (look_near_things): it follows its curves. The foreground
    fades out as he rises above the ground (gone over the trees: its edge never seen)."""
    # A little after he is down: the camera, which follows him from the fall, has caught up.
    made = [{"name": "looks_settle_soon", "components": {"rules.Press": {
        "start": "planet_landed", "action": "looks_settle", "value": 1, "delay": 16,
        "ticks": 2}}},
        bind("look_foreground_fades", "hero", "terrain2d.Clearance.distance",
             "sprite2d.Sprite.alpha", 150, 460, 255, 0, 1, onto="look_foreground")]
    camera_y = GROUND_Y - 100
    for item in look_scenery(GROUND_Y, biome):
        parallax = item["components"].get("sprite2d.Parallax")
        if parallax is None or parallax.get("from_here"):
            continue
        name = item["name"]
        item_y = item["components"]["transform2d.Position"]["y"]
        made += [on(f"{name}_here", "looks_settle", name, "sprite2d.Parallax.from_here", 1),
                 on(f"{name}_at", "looks_settle", name, "transform2d.Position.y",
                    round(item_y - camera_y * parallax["y"], 2)),
                 on(f"{name}_again", "looks_settle", name, "sprite2d.Parallax.started", 0)]
    return made


NEAR_CELL = (360, 720)  # a thing of a look's near plane: its picture, in pixels and world units
NEAR_FRAMES = 8


def near_things(look):
    """The things of a look's near plane, one a frame, as many frames of a kind as it has of
    them (its share), drawn in the plane's colour."""
    plane = next(plane for plane in look["planes"] if plane["name"] == "near")
    if "forest" in plane:
        trees, tall, trunk, leafy = plane["forest"]
        things = [("leafy" if leafy else "bare", trees, tall, trunk)]
    else:
        things = plane["things"]
    total = sum(count for _, count, _, _ in things)
    kinds = []
    for kind, count, tall, wide in things:
        kinds += [(kind, tall, wide)] * max(1, round(NEAR_FRAMES * count / total))
    frames = []
    w, h = NEAR_CELL
    for index, (kind, tall, wide) in enumerate(kinds[:NEAR_FRAMES]):
        rng = np.random.default_rng(900 + index * 17 + plane["seed"])
        big = Image.new("L", (w * SUPER * 2, h * SUPER), 0)
        draw = ImageDraw.Draw(big)
        GROWERS[kind](draw, rng, w * SUPER, h * SUPER - 10, min(tall, h * 0.9) * SUPER,
                      wide * SUPER)
        mask = big.resize((w * 2, h), Image.LANCZOS).crop((w // 2, 0, w // 2 + w, h))
        if plane["blur"] > 0:
            mask = mask.filter(ImageFilter.GaussianBlur(plane["blur"]))
        frames.append(tinted(mask, plane["colour"]))
    return frames, plane


def near_prefab(biome):
    """A thing of a biome's near plane, in the world behind him, on the top of the back wall:
    the near plane follows the curves of the land (Martin)."""
    w, h = NEAR_CELL
    return {"schema_version": 1, "name": f"near_{biome}", "components": {
        "sprite2d.Sprite": {"atlas": f"{biome}_near_things", "width": w, "height": h,
                            "layer": LAYERS["ground"] - 8, "pivot_y": 1.0, "unlit": True},
        "terrain2d.Settle": {"layers": ["back"], "reach": 3000, "offset_y": 24, "keep": True},
        "scatter2d.Placed": {"room": 30}}}


def look_near_things(biome):
    """The field of a look's near plane: as many things, across, as its picture had."""
    frames, plane = near_things(BIOME_LOOKS[biome])
    things = ([(None, plane["forest"][0])] if "forest" in plane else
              [(kind, count) for kind, count, _, _ in plane["things"]])
    count = max(1, sum(n for _, n in things))
    return [field_of("look_near", round(LOOK_PLANE_W / count), GROUND_REACH - 400,
                     GROUND_FORGET, 0.85, PLANET_SEED + 7, 1, SURFACE_SEARCH, flat=True),
            seeded("look_near", 7),
            {"name": "look_near_choice", "components": {"scatter2d.Choice": {
                "scatter": "look_near", "prefab": f"near_{biome}", "weight": 1, "room": 30,
                "field": "sprite2d.Sprite.frame", "low": 0, "high": len(frames) - 1}}}]


def look_light(biome):
    """The light of the place, set as the scene starts (the camera is kept from the last one):
    its ambient and the tint of the picture; a biome without a look, the usual ones."""
    look = BIOME_LOOKS.get(biome, {"ambient": (92, 94, 106), "tint": (255, 255, 255)})
    made = []
    for channel, value in zip(("red", "green", "blue"), look["ambient"]):
        made.append(at_start(f"ambient_{channel}", "camera", f"light2d.Ambient.{channel}",
                             value))
    for channel, value in zip(("red", "green", "blue"), look["tint"]):
        made.append(at_start(f"tint_{channel}", "camera", f"postfx.Effects.tint_{channel}",
                             value))
    return made


def scenery(ground_y, biome=None, landing=False):
    """Planes of depth, from the far mountains to black grass in front of the camera, with mist
    between them; dust and ash floating in the light. A biome (D42) has its own far land and
    hills, and things standing on the planes between them."""
    if biome in BIOME_LOOKS:
        # Its geysers stay, far away, among its planes.
        lively = [item for item in biome_things(ground_y, biome, landing)
                  if "scatter2d.Choice" not in item["components"] or
                  "_geyser" in item["components"]["scatter2d.Choice"]["prefab"]]
        looked = look_scenery(ground_y, biome)
        for item in looked:
            if "sprite2d.Sprite" in item["components"]:
                item["components"].setdefault("tag.Tag", {"tag": item["name"]})
        return looked + lively + [wind_entity(biome)]
    made = scenery_planes(ground_y)
    if biome is None:
        return made
    # Its ground rises and falls (D42): no picture of the inside at a fixed depth (it would show
    # above a valley); its back wall shows in what is dug. No band of ground near the action
    # nor grass in front at a fixed height either: down in a valley they looked like a second
    # ground (Martin).
    made = [item for item in made if not item["name"].startswith("inside") and
            item["name"] not in ("ground_far", "ground_far_skirt", "front", "front_fades")]
    far_kind = BIOME_BANDS[biome][0]
    atlases = {"mountains": f"far_{far_kind}", "hills_far": f"hills_far_{biome}",
               "hills_near": f"hills_near_{biome}"}
    for item in made:
        if item["name"] in atlases:
            item["components"]["sprite2d.Sprite"]["atlas"] = atlases[item["name"]]
    for item in made:
        if item["name"] == "mountains":
            # The far bands of the biomes are taller: their foot where the mountains' is.
            item["components"]["sprite2d.Sprite"]["height"] = FAR_BAND_H
            item["components"]["transform2d.Position"]["y"] -= (FAR_BAND_H - MOUNTAINS_H) / 2
    return made + biome_things(ground_y, biome, landing) + [wind_entity(biome)]


def scenery_planes(ground_y):
    camera_y = ground_y - 100  # where the camera usually is: the planes' feet at the ground there
    made = [
        layer_entity("mountains", "mountains", (MOUNTAINS_W, MOUNTAINS_H), ground_y + 30, 0.12,
                     LAYERS["far"] - 20, camera_y),
        layer_entity("mist_far", "mist", (MIST_W, MIST_H), ground_y + 110, 0.18,
                     LAYERS["far"] - 10, camera_y, alpha=70),
        layer_entity("mist_near", "mist", (MIST_W, MIST_H), ground_y + 120, 0.45,
                     LAYERS["near"] - 5, camera_y, alpha=60),
        layer_entity("ground_far", "ground_far", (GROUND_FAR_W, GROUND_FAR_H), ground_y + 110,
                     0.88, LAYERS["ground"] - 8, camera_y),
        layer_entity("front", "front", (FRONT_W, FRONT_H), ground_y + 230, 1.35, 60, camera_y),
    ]
    made[-1]["components"]["tag.Tag"] = {"tag": "front"}
    for name, atlas, parallax, layer, alpha in (("hills_far", "hills_far", 0.25, LAYERS["far"],
                                                 255),
                                                ("hills_near", "hills_near", 0.55,
                                                 LAYERS["near"], 255)):
        made.append(layer_entity(name, atlas, (HILLS_W, HILLS_H), ground_y + 40, parallax,
                                 layer, camera_y, alpha=alpha))
    # The inside of the planet, behind the ground: what is seen in what is dug. Near, the rock
    # (lit: the hero's light shows it), its crystals glowing on their own; through its caverns,
    # far caves that move less (depth). They go deep enough for the deepest dig.
    for index in range(2):
        top = ground_y + CAVE_TOP + index * CAVE_H
        made.append(entity(f"inside_{index}", 0, top + CAVE_H / 2, {
            "sprite2d.Sprite": {"atlas": "cave", "width": CAVE_W, "height": CAVE_H,
                                "layer": LAYERS["ground"] - 5},
            "sprite2d.Parallax": {"x": 1, "y": 1, "repeat_x": True}}))
        made.append(entity(f"inside_glints_{index}", 0, top + CAVE_H / 2, {
            "sprite2d.Sprite": {"atlas": "cave_glints", "width": CAVE_W, "height": CAVE_H,
                                "layer": LAYERS["ground"] - 4, "additive": True,
                                "unlit": True, "alpha": 200},
            "sprite2d.Parallax": {"x": 1, "y": 1, "repeat_x": True}}))
    made.append(layer_entity("inside_far", "cave_far", (CAVE_FAR_W, CAVE_FAR_H),
                             ground_y + 200 + CAVE_FAR_H, 0.8, LAYERS["ground"] - 7, camera_y,
                             lit=True))
    # Under every far plane, the colour of its foot all the way down: when the camera rises (a
    # jump, the flight to orbit), no edge of a band shows above the ground.
    for name, atlas, size, foot, parallax, layer in SKIRTED:
        colour = foot_colour(atlas)
        y = foot(ground_y) - camera_y * (1 - parallax) - 2
        made.append(entity(f"{name}_skirt", 0, y + 3000, {
            "sprite2d.Sprite": {"atlas": "plain", "width": 200000, "height": 6000,
                                "layer": layer, "unlit": True, "red": colour[0],
                                "green": colour[1], "blue": colour[2]},
            "sprite2d.Parallax": {"x": parallax, "y": parallax}}))
    # The grass in front fades as the camera goes down into the ground (its foot would show).
    made.append(bind("front_fades", "camera", "transform2d.Position.y", "sprite2d.Sprite.alpha",
                     camera_y + 40, camera_y + 220, 255, 0, 1, onto="front"))
    made.append(entity("dust", 0, 0, {
        "follow2d.Follow": {"target": "camera", "stiffness": 1},
        "particles2d.Emitter": {
            "rate": 7, "lifetime": 9, "lifetime_spread": 3, "speed": 8, "speed_spread": 6,
            "spread": 360, "wander": 10, "size": 4, "end_size": 2, "red": 220,
            "green": 225, "blue": 235, "alpha": 170, "fade": True, "additive": True,
            "unlit": True, "layer": LAYERS["dust"], "area_width": 1500, "area_height": 900,
            "max": 90}}))
    # Ash falling slowly through the light, some near the camera (big and soft).
    made.append(entity("ash", 0, -500, {
        "tag.Tag": {"tag": "ash"},
        "follow2d.Follow": {"target": "camera", "offset_y": -500, "stiffness": 1},
        "particles2d.Emitter": {
            "rate": 16, "lifetime": 14, "lifetime_spread": 4, "speed": 10, "speed_spread": 8,
            "angle": 100, "spread": 40, "gravity_y": 6, "wander": 14, "size": 3,
            "end_size": 5, "red": 200, "green": 200, "blue": 208, "alpha": 110,
            "fade": True, "unlit": True, "layer": 55, "area_width": 1700, "area_height": 200,
            "max": 260}}))
    return made


# The planes the things of a biome stand on (D42), between the bands that hide their feet:
# (parallax, layer, foot under GROUND_Y, tint, size of a cell of their sheet, square, chance).
# Each is drawn behind the plane of the look that moves faster than it (a nearer one): that
# plane hides its feet, and it never slides over a plane behind it (Martin, 7 December 2026:
# geysers and volcanoes drawn in front of a faster plane slid over it, their foot cut).
THING_PLANES = {
    "far": (0.16, LOOK_LAYERS["far"] - 1, 40, 135, (600, 750), 700, 0.5),
    "mid": (0.4, LOOK_LAYERS["mid"] - 1, 40, 96, (200, 250), 260, 0.65),
    "near": (0.72, LAYERS["near"] + 10, 110, 56, (300, 375), 380, 0.5),
}
# What stands on them, by biome: (plane, kind, first frame, last frame, weight).
TREES = {"canopy": (0, 1), "pines": (2, 3), "fronds": (4, 5), "dead": (6, 7),
         # (B1, ARBRES.md: their frames are only those shown until they are grown.)
         "oak": (0, 1), "birch": (0, 1), "bush": (0, 1), "acacia": (0, 1), "baobab": (6, 7),
         "crooked_pine": (2, 3), "willow": (0, 1), "mangrove": (0, 1), "charred": (6, 7),
         "ash": (6, 7), "mushroom": (6, 7), "bulbs": (6, 7), "lantern": (6, 7),
         "crystal_tree": (6, 7), "coral": (6, 7), "spiral": (6, 7)}
BIOME_THINGS = {
    "plain": [("far", "rock", 0, 5, 1), ("mid", "dead", 0, 0, 2), ("mid", "acacia", 0, 0, 2),
              ("mid", "baobab", 0, 0, 1), ("mid", "rock", 0, 5, 1), ("near", "dead", 0, 0, 1),
              ("near", "acacia", 0, 0, 1), ("near", "rock", 2, 2, 1)],
    "caverns": [("far", "rock", 0, 5, 1), ("mid", "rock", 0, 5, 2), ("mid", "mushroom", 0, 0, 2),
                ("mid", "bulbs", 0, 0, 1), ("near", "rock", 0, 5, 1), ("near", "mushroom", 0, 0, 1),
                ("near", "lantern", 0, 0, 1)],
    "highlands": [("far", "rock", 0, 0, 1), ("mid", "pines", 0, 0, 3),
                  ("mid", "crooked_pine", 0, 0, 1), ("mid", "fall", 0, 0, 1),
                  ("mid", "rock", 0, 3, 1), ("near", "pines", 0, 0, 2),
                  ("near", "crooked_pine", 0, 0, 1)],
    "lakes": [("far", "rock", 2, 2, 1), ("mid", "fronds", 0, 0, 2), ("mid", "willow", 0, 0, 2),
              ("mid", "fall", 0, 0, 1), ("mid", "geyser", 0, 0, 2),
              ("near", "fronds", 0, 0, 1), ("near", "willow", 0, 0, 1),
              ("near", "mangrove", 0, 0, 1)],
    "shore": [("far", "rock", 0, 0, 1), ("mid", "fronds", 0, 0, 2), ("mid", "mangrove", 0, 0, 1),
              ("mid", "rock", 0, 5, 1), ("near", "fronds", 0, 0, 1)],
    # Its geysers stand behind a plane, which hides their foot (Martin, 11 December 2026: nearer
    # ones in a crater were on no plane, and did not look natural).
    "volcanic": [("far", "volcano", 0, 3, 3), ("mid", "geyser", 0, 0, 2),
                 ("mid", "charred", 0, 0, 1), ("mid", "rock", 0, 5, 1),
                 ("near", "rock", 0, 5, 1), ("near", "charred", 0, 0, 1), ("near", "ash", 0, 0, 1)],
    "forest": [("far", "rock", 2, 2, 1), ("mid", "canopy", 0, 0, 3), ("mid", "oak", 0, 0, 2),
               ("mid", "birch", 0, 0, 1), ("mid", "pines", 0, 0, 1), ("near", "canopy", 0, 0, 2),
               ("near", "oak", 0, 0, 1), ("near", "birch", 0, 0, 1), ("near", "bush", 0, 0, 1)],
    "mines": [("far", "ruin", 0, 3, 1), ("far", "rock", 0, 5, 1), ("mid", "ruin", 0, 3, 2),
              ("mid", "rock", 0, 5, 2), ("mid", "lantern", 0, 0, 1), ("near", "rock", 0, 5, 1),
              ("near", "dead", 0, 0, 1)],
    "veins": [("far", "crystal", 0, 3, 2), ("far", "rock", 0, 0, 1), ("mid", "crystal", 0, 3, 3),
              ("mid", "crystal_tree", 0, 0, 2), ("mid", "coral", 0, 0, 1), ("mid", "rock", 0, 5, 1),
              ("near", "crystal", 0, 3, 2), ("near", "coral", 0, 0, 1), ("near", "spiral", 0, 0, 1)],
}


# What stands on the ground he walks, behind him (D42), by biome: (kind, weight), and how
# often a square of FLORA_CELL holds one. Plants and rocks in silhouette, lit by his glow.
FLORA_CELL = 170
THING_FALL = 700  # units a second: what stands on the ground falls when it is dug from under it
FLORA = {
    # The kinds of each biome (ARBRES.md §4, validated by Martin).
    "plain": (0.3, [("dead", 2), ("acacia", 2), ("baobab", 1), ("rock", 1)]),
    "caverns": (0.45, [("mushroom", 3), ("bulbs", 2), ("lantern", 1), ("rock", 2)]),
    "highlands": (0.45, [("pines", 3), ("crooked_pine", 2), ("rock", 1)]),
    "lakes": (0.5, [("fronds", 2), ("willow", 2), ("mangrove", 1), ("canopy", 1)]),
    "shore": (0.3, [("fronds", 2), ("mangrove", 1), ("rock", 1)]),
    "volcanic": (0.35, [("charred", 2), ("ash", 1), ("rock", 2)]),
    "forest": (0.85, [("canopy", 3), ("oak", 2), ("birch", 2), ("bush", 2), ("dead", 1)]),
    "mines": (0.3, [("ruin", 1), ("dead", 1), ("lantern", 1), ("rock", 1)]),
    "veins": (0.5, [("crystal", 2), ("crystal_tree", 2), ("coral", 2), ("spiral", 1),
                    ("rock", 1)]),
}
FLORA_SIZE = {"tree": (230, 288), "rock": (180, 225), "crystal": (150, 188), "ruin": (200, 250)}
# Geysers (lakes, volcanic): a jet that throws him up, every GEYSER_FRAMES frames of its loop;
# mines (mines, and now and then elsewhere): a shaft and a gallery under the ground, its frames
# and lamps. (square, chance) by biome.
VENTS = {"lakes": (1600, 0.35), "volcanic": (1200, 0.5)}
MINES = {"mines": (2200, 0.8), "plain": (6000, 0.15), "highlands": (6000, 0.2)}
MINE_DEPTH, MINE_LENGTH, MINE_STEP = 230, 980, 48


# The trees of the planes behind him, grown while the game runs from a seed (plant2d, T63): each
# its own shape. How each kind grows (shares of its height; Martin: variety, and now and then a
# big one, its trunk very wide, rarer).
PLANTS = {
    # Masses of foliage edged with single leaves, its bark streaked and knotted, lit from the
    # left (ARBRES.md, A1).
    "canopy": {"stem": 0.42, "taper": 0.6, "lean": 3, "crown": 3, "crown_spread": 40,
               "crown_length": 0.24, "limb_width": 0.75, "forks": 3, "fork_angle": 30,
               "fork_length": 0.64, "wiggle": 8, "leaves": 10, "leaf_size": 0.018,
               "masses": 1, "mass_size": 0.085, "lobes": 18, "edge_leaves": 90, "knots": 4,
               "twigs": 2, "roots": 6, "foliage": 46, "light": -35, "volume": 48,
               "hollow": 24},
    "dead": {"stem": 0.5, "taper": 0.6, "lean": 4, "crown": 3, "crown_spread": 45,
             "crown_length": 0.3, "limb_width": 0.6, "forks": 3, "fork_angle": 30,
             "fork_length": 0.62, "wiggle": 10, "leaves": 0, "twigs": 3, "roots": 6},
    "pines": {"stem": 1.0, "taper": 0.15, "lean": 2, "crown": 0, "limbs": 30, "limb_from": 0.2,
              "limb_angle": 100, "limb_length": 0.32, "limb_shrink": 0.92, "limb_width": 2.0,
              "droop": 22, "forks": 0, "wiggle": 4, "leaves": 0, "leaflets": 0.26, "twigs": 0,
              "roots": 5},
    "fronds": {"stem": 0.68, "taper": 0.75, "lean": 10, "curve": 25, "crown": 12,
               "crown_spread": 155, "crown_length": 0.36, "limb_width": 0.8, "droop": 50,
               "forks": 0, "wiggle": 3, "leaves": 0, "leaflets": 0.25, "twigs": 0, "roots": 4},
    # The species of B1 (ARBRES.md §4). Knotted, twisted, wide: an old oak.
    "oak": {"stem": 0.34, "taper": 0.55, "lean": 7, "curve": 10, "crown": 4, "crown_spread": 62,
            "crown_length": 0.3, "limb_width": 0.8, "forks": 3, "fork_angle": 42,
            "fork_length": 0.62, "wiggle": 20, "leaves": 8, "leaf_size": 0.016, "masses": 1,
            "mass_size": 0.075, "lobes": 16, "edge_leaves": 80, "knots": 9, "twigs": 4,
            "roots": 8, "foliage": 42, "light": -35, "volume": 48, "hollow": 26},
    # Slender and pale, a narrow crown high up, dark marks on its bark.
    "birch": {"stem": 0.78, "taper": 0.5, "lean": 3, "crown": 2, "crown_spread": 18,
              "crown_length": 0.2, "limbs": 7, "limb_from": 0.45, "limb_angle": 48,
              "limb_length": 0.16, "limb_shrink": 0.6, "limb_width": 0.45, "forks": 2,
              "fork_angle": 26, "fork_length": 0.6, "wiggle": 6, "leaves": 14,
              "leaf_size": 0.014, "masses": 1, "mass_size": 0.045, "lobes": 10,
              "edge_leaves": 50, "knots": 14, "twigs": 3, "roots": 4, "shade": 92,
              "volume": 40, "hollow": 18},
    # Low and round: foliage from the ground up.
    "bush": {"stem": 0.08, "taper": 0.8, "lean": 6, "crown": 7, "crown_spread": 75,
             "crown_length": 0.42, "limb_width": 0.55, "forks": 1, "fork_angle": 30,
             "fork_length": 0.6, "wiggle": 10, "leaves": 10, "leaf_size": 0.04, "masses": 1,
             "mass_size": 0.2, "lobes": 12, "edge_leaves": 50, "twigs": 0, "roots": 3,
             "volume": 44, "hollow": 22, "big_size": 1.5},
    # A parasol: a bare stem that forks wide, its foliage a flat roof.
    "acacia": {"stem": 0.5, "taper": 0.7, "lean": 6, "curve": 8, "crown": 4, "crown_spread": 55,
               "crown_length": 0.4, "limb_width": 0.7, "forks": 1, "fork_angle": 40,
               "fork_length": 0.6, "wiggle": 9, "leaves": 6, "leaf_size": 0.012, "masses": 1,
               "mass_size": 0.1, "lobes": 26, "edge_leaves": 70, "twigs": 2, "roots": 5,
               "volume": 40, "hollow": 20},
    # A bottle: a huge trunk, a few stubby limbs at its top.
    "baobab": {"stem": 0.62, "taper": 0.75, "lean": 2, "crown": 7, "crown_spread": 70,
               "crown_length": 0.2, "limb_width": 0.3, "forks": 2, "fork_angle": 30,
               "fork_length": 0.55, "wiggle": 14, "leaves": 4, "leaf_size": 0.012,
               "masses": 1, "mass_size": 0.035, "lobes": 8, "edge_leaves": 24, "knots": 5,
               "twigs": 0, "roots": 6, "root_length": 0.9},
    # A pine the wind has bent: leaning, curving back, its limbs few and uneven.
    "crooked_pine": {"stem": 1.0, "taper": 0.15, "lean": 14, "curve": 30, "crown": 0,
                     "limbs": 22, "limb_from": 0.3, "limb_angle": 100, "limb_length": 0.3,
                     "limb_shrink": 0.9, "limb_width": 1.8, "droop": 18, "forks": 0,
                     "wiggle": 6, "leaves": 0, "leaflets": 0.24, "twigs": 1, "roots": 6},
    # Weeping: long limbs that arch and hang, leaves all along them.
    "willow": {"stem": 0.45, "taper": 0.6, "lean": 5, "crown": 6, "crown_spread": 55,
               "crown_length": 0.3, "limb_width": 0.55, "droop": 75, "forks": 2,
               "fork_angle": 16, "fork_length": 0.85, "wiggle": 3, "leaves": 0,
               "leaflets": 0.07, "twigs": 0, "roots": 6},
    # Its roots stand out of the water, its crown low and spread.
    "mangrove": {"stem": 0.38, "taper": 0.6, "lean": 5, "crown": 5, "crown_spread": 65,
                 "crown_length": 0.28, "limb_width": 0.6, "forks": 2, "fork_angle": 34,
                 "fork_length": 0.6, "wiggle": 12, "leaves": 10, "leaf_size": 0.014,
                 "masses": 1, "mass_size": 0.06, "lobes": 14, "edge_leaves": 50, "twigs": 2,
                 "roots": 14, "root_length": 5},
    # Burnt: black, its limbs broken short.
    "charred": {"stem": 0.62, "taper": 0.45, "lean": 6, "crown": 3, "crown_spread": 40,
                "crown_length": 0.22, "limb_width": 0.6, "forks": 1, "fork_angle": 30,
                "fork_length": 0.5, "wiggle": 14, "leaves": 0, "twigs": 1, "roots": 5,
                "shade": 24},
    # Grey with ash: bare, its limbs thin and many.
    "ash": {"stem": 0.5, "taper": 0.55, "lean": 4, "crown": 4, "crown_spread": 50,
            "crown_length": 0.3, "limb_width": 0.5, "forks": 3, "fork_angle": 28,
            "fork_length": 0.62, "wiggle": 8, "leaves": 0, "twigs": 3, "roots": 5,
            "shade": 96},
    # Not of the earth (B2, ARBRES.md): what glows is pale in the dark (glow).
    # A giant mushroom: a stout stalk, a dome on it, glowing spots.
    "mushroom": {"stem": 0.62, "taper": 0.75, "lean": 6, "curve": 10, "crown": 0, "wiggle": 4,
                 "forks": 0, "leaves": 0, "twigs": 0, "roots": 3, "root_length": 1.0,
                 "cap": 0.8, "cap_depth": 0.38, "spots": 8, "glow": 190, "mass_size": 0.2,
                 "volume": 30},
    # Limbs curling up, a glowing bulb at each end.
    "bulbs": {"stem": 0.45, "taper": 0.5, "lean": 5, "crown": 4, "crown_spread": 60,
              "crown_length": 0.3, "limb_width": 0.55, "droop": -25, "forks": 1,
              "fork_angle": 30, "fork_length": 0.6, "wiggle": 10, "leaves": 0, "twigs": 0,
              "roots": 5, "fruits": 1, "fruit_size": 0.07, "glow": 200},
    # Drooping limbs, glowing fruits hanging from them on threads.
    "lantern": {"stem": 0.55, "taper": 0.6, "lean": 5, "crown": 4, "crown_spread": 70,
                "crown_length": 0.35, "limb_width": 0.5, "droop": 60, "forks": 1,
                "fork_angle": 25, "fork_length": 0.6, "wiggle": 8, "leaves": 0, "twigs": 1,
                "roots": 5, "fruits": 2, "fruit_size": 0.035, "fruit_hang": 0.08, "glow": 220},
    # Straight shards to a point, pale.
    "crystal_tree": {"stem": 0.6, "taper": 0.35, "lean": 8, "crown": 3, "crown_spread": 25,
                     "crown_length": 0.3, "limbs": 4, "limb_from": 0.15, "limb_angle": 35,
                     "limb_length": 0.35, "limb_shrink": 0.4, "limb_width": 0.85, "forks": 0,
                     "wiggle": 0, "sharp": True, "leaves": 0, "twigs": 0, "roots": 0,
                     "root_length": 0.6, "grain": 1, "volume": 45, "rim": 90, "shade": 80},
    # Thick limbs forking up, round tips.
    "coral": {"stem": 0.08, "taper": 0.85, "lean": 4, "crown": 7, "crown_spread": 80,
              "crown_length": 0.35, "limb_width": 0.8, "droop": -45, "forks": 2,
              "fork_angle": 28, "fork_length": 0.7, "wiggle": 14, "leaves": 0, "twigs": 0,
              "roots": 2, "root_length": 1.0, "fruits": 1, "fruit_size": 0.03, "grain": 3,
              "shade": 70},
    # A stem swaying, banded round; its limbs curl, a glow at their tips.
    "spiral": {"stem": 0.7, "taper": 0.45, "lean": 3, "wave": 22, "waves": 1.5, "twist": 40,
               "crown": 5, "crown_spread": 80, "crown_length": 0.34, "limb_width": 0.6,
               "droop": 260, "forks": 0, "wiggle": 3, "leaves": 0, "twigs": 0, "roots": 5,
               "fruits": 1, "fruit_size": 0.03, "glow": 170},
}
TREE_GIRTH = {"canopy": 0.075, "pines": 0.03, "fronds": 0.022, "dead": 0.045, "oak": 0.1,
              "birch": 0.035, "bush": 0.05, "acacia": 0.045, "baobab": 0.12, "crooked_pine": 0.035,
              "willow": 0.06, "mangrove": 0.05, "charred": 0.05, "ash": 0.04,
              "mushroom": 0.2, "bulbs": 0.05, "lantern": 0.045, "crystal_tree": 0.11,
              "coral": 0.08, "spiral": 0.05}  # of its height
# How tall each kind is, against the others (1: a tree's height).
TREE_SIZE = {"mushroom": 0.6, "bulbs": 0.7, "lantern": 0.8, "crystal_tree": 0.7, "coral": 0.5,
             "bush": 0.16, "birch": 1.05, "baobab": 0.8, "acacia": 0.85, "willow": 0.9,
             "mangrove": 0.8, "charred": 0.85}
# Three sizes (ARBRES.md B3, Martin, 9 December 2026): small ones, middle ones, and big ones fairly
# often, over twice as tall, taller than the screen. The planes of the look vary less (their
# bands hide their feet).
BIG_TREES = {"big_chance": 0.2, "big_size": 2.4, "big_girth": 2.6, "small_chance": 0.3,
             "small_size": 0.55, "small_girth": 0.6}
DECOR_SIZES = {"big_chance": 0.1, "big_size": 1.5, "big_girth": 2.0, "small_chance": 0.3,
               "small_size": 0.6, "small_girth": 0.65}
SEEDS = {"field": "plant2d.Plant.seed", "low": 1, "high": 2147483647}  # one each, as laid


def plant_of(kind, height, pixels=1.0, shade=48, rim=60, sizes=None):
    """A tree of a kind (PLANTS), about height units tall (plant2d), of three sizes (sizes)."""
    height *= TREE_SIZE.get(kind, 1.0)
    # (A kind may have its own shade: a birch pale, a burnt tree black.)
    shade = round(shade * PLANTS[kind]["shade"] / 48) if "shade" in PLANTS[kind] else shade
    # (A kind may have sizes of its own: a big bush is not a big tree.)
    return {**(sizes or BIG_TREES), **PLANTS[kind], "height": round(height, 1),
            "girth": round(height * TREE_GIRTH[kind], 1), "pixels": pixels, "shade": shade,
            "foliage": max(shade - 2, 0), "rim": rim}


def flora_prefab(kind):
    """A thing on the ground he walks (prefab), settled on it, behind him and the ground's
    edge (its foot in the ground); crystals glow a little (pale blue where the blue ore is). A
    tree here is one of the second plane (tree_prefab)."""
    sheet = "tree" if kind in TREES else kind
    if sheet == "tree":
        return tree_prefab(kind, "back", f"flora_{kind}")
    # A rock, a crystal, a ruin: behind him too (he never touches them), so on the back wall,
    # its foot in it; dug in front, it stays where it stands (Martin: what he does not touch does
    # not fall).
    w, h = FLORA_SIZE[sheet]
    tint = (120, 122, 128) if sheet == "crystal" else (80, 80, 84)
    return {"schema_version": 1, "name": f"flora_{kind}", "components": {
        "sprite2d.Sprite": {"atlas": f"prop_{sheet}", "width": w, "height": h,
                            "layer": LAYERS["ground"] - 7, "pivot_y": 1.0, "red": tint[0],
                            "green": tint[1], "blue": tint[2]},
        "terrain2d.Settle": {"layers": ["back"], "reach": 3000, "offset_y": FLORA_ROOTS,
                             "keep": True},
        # Nothing resists the Black (Martin, 12 December 2026): a black hole at its foot eats it
        # bit by bit.
        "attractor2d.Absorbable": {"mass": round(min(w, h) * 0.3), "toughness": 0.8},
        "scatter2d.Placed": {"room": w * 0.3}}}


FLORA_ROOTS = 24  # a rock, a crystal, a ruin of the ground: its foot this deep in the back wall
BACK_TREE = 0.8  # a tree of the second plane: this share of the size of one of his plane
TREE_ROOTS = 14  # a tree of the second plane: the foot of its trunk this deep in the back wall
TREE_CELL = 2  # his plane's trees are made of cells this many units a side (cellbody2d)
TREE_POST = 0.8  # its trunk, as far as it stands (cellbody2d.Body.stands): this share of its girth
TREE_CRUMBS = 60  # a part of a tree cut off smaller than this many cells is gone
TREE_CRUMBLE = 2  # ... and what a cut leaves hanging by a thread crumbles (cellbody2d.crumble)
TREE_KICK = 450  # what is dug off a tree starts falling this fast away from him
TREE_SINK = 1.4  # girths: how far the foot of a tree of his plane goes on into the ground
TREE_HARD = 6  # wood narrower than this (units) gives as leaves do: only big limbs hit things
# The green for each unit of weight taken from a tree (its wood weighs its area, its leaves a
# quarter of theirs): about what a whole tree gave before (22).
TREE_GREEN_PER = 0.0004
# The wind (wind2d, ARBRES.md A4): its steady push in each biome (1: a strong wind), its gusts
# half again as strong, one every few seconds.
WIND = {"plain": 0.35, "highlands": 0.5, "forest": 0.2, "lakes": 0.25, "caverns": 0.15,
        "volcanic": 0.1, "mines": 0.15, "veins": 0.1}
# How a tree sways: its top this far for a wind of 1, a little to and fro, slowly; pushed aside
# by him as he goes by its trunk.
TREE_SWAY = {"reach": 26, "flutter": 4, "speed": 0.3, "part": 10, "part_width": 0.3,
             "give": 1.4}
LEAF_INK = (60, 68, 66)  # the leaves that fall from the trees of his plane


def wind_entity(biome=None):
    """The wind of a scene (wind2d): steady, with gusts; the trees sway with it."""
    strength = WIND.get(biome, 0.2)
    return {"name": "wind", "components": {
        "tag.Tag": {"tag": "wind"},
        "wind2d.Wind": {"strength": strength, "gust": round(strength * 1.5, 2),
                        "gust_period": 6}}}


def falling_leaves(width, seen, rate, ink, layer):
    """A few leaves that come loose from a crown seen units tall (its foot on the Position)
    and drift down, swaying."""
    return {"rate": rate, "lifetime": 7, "lifetime_spread": 2, "speed": 25, "speed_spread": 10,
            "angle": 90, "spread": 60, "gravity_y": 12, "drag": 0.3, "wander": 40,
            "offset_y": round(-seen * 0.72), "area_width": round(width * 0.55),
            "area_height": round(seen * 0.3), "size": 14, "end_size": 12, "red": ink[0],
            "green": ink[1], "blue": ink[2], "atlas": "look_leaves", "fade": True,
            "additive": False, "unlit": True, "layer": layer, "max": 12}


def piece_part(components):
    """A part that goes with a falling piece of a tree, at its middle."""
    return {"components": {"transform2d.Position": {"x": 0, "y": 0},
                           "transform2d.Attach": {"offset_x": 0, "offset_y": 0},
                           **components}}


# The two planes of trees (D44, Martin 9 December 2026): his own, drawn in front of him, and the
# second, behind him, its foot in the back wall. Both are made of cells and can be dug, neither
# bars his way; their pieces fall and lie in their own plane, among themselves (he never touches
# them). (sprite layer, tint, terrain they stand and lie on, layer of their wood, size)
TREE_PLANES = {
    "front": {"layer": LAYERS["hero"] + 1, "ink": (72, 80, 78), "ground": "ground",
              "wood": "wood", "scale": 1.0, "leaves": LEAF_INK},
    "back": {"layer": LAYERS["ground"] - 7, "ink": (104, 116, 112), "ground": "back",
             "wood": "wood_back", "scale": BACK_TREE, "leaves": (96, 106, 102)}}


def tree_prefab(kind, plane, name=None):
    """A tree of a plane (TREE_PLANES): tall, grown from its own seed (plant2d), made of cells
    (cellbody2d, ARBRES.md A2). What digs it (the black hole, the harvest) takes exactly the cells
    it reaches, in both planes; what is dug off its foot (its roots in the ground) comes away as a
    piece and falls (tree_piece); its stump stays. It sways with the wind and as he goes by
    (ARBRES.md A4), in its picture only; leaves fall from its crown as long as its trunk stands.
    The harvest gives green for the weight it takes (the black hole nothing)."""
    look = TREE_PLANES[plane]
    w, h = TALL_TREE[0] * look["scale"], TALL_TREE[1] * look["scale"]
    seen = h * (1 - ROOT_SHARE)
    # (Only its big limbs are hard: its twigs and leaves give, ARBRES.md.)
    plant = {**plant_of(kind, seen * 0.95), "hard": TREE_HARD}
    # (Its dark: in its picture, which its colours take back as they show; its sprite keeps the
    # hue of its plane.)
    dark = max(look["ink"]) / 255
    plant.update(tree_colours(kind, dark))
    if plane == "front":
        # (Its foot goes on into the ground, which hides it along its own line: on a slope, no
        # level cut under the foot, Martin.)
        plant["sink"] = TREE_SINK
    ink = [round(channel / dark) for channel in look["ink"]]
    return {"schema_version": 1, "name": name or f"tree_{kind}", "components": {
        "sprite2d.Sprite": {"atlas": "tree_tall", "layer": look["layer"], "red": ink[0],
                            "green": ink[1], "blue": ink[2], "unlit": True},
        "plant2d.Plant": plant,
        "cellbody2d.Body": {"cell": TREE_CELL, "detail": 2, "layers": [look["wood"]],
                            "piece": f"tree_piece_{plane}", "kick": TREE_KICK,
                            "post": round(plant["girth"] * TREE_POST, 1),
                            "away_from": "hero", "crumbs": TREE_CRUMBS,
                            "crumble": TREE_CRUMBLE, "buried": plane == "front",
                            **({"bury_in": [look["ground"]]} if plane == "front" else {})},
        # (One of his plane is drawn in front of the ground: its roots hidden, its foot near the
        # top of the ground.)
        "terrain2d.Settle": {"layers": [look["ground"]], "reach": 3000,
                             "offset_y": TREE_ROOTS if plane == "back" else 4,
                             "keep": True, **({"fall": THING_FALL} if plane == "front" else {})},
        "scatter2d.Placed": {"room": round(w * 0.3, 1)},
        "wind2d.Sway": TREE_SWAY if plane == "front" else dict(TREE_SWAY, reach=20, part=6),
        **({"particles2d.Emitter": falling_leaves(w, seen, 0.2 if plane == "front" else 0.12,
                                                  look["leaves"], look["layer"] + 1),
            "bind.Bind": {"source": "cellbody2d.Body.stands",
                          "target": "particles2d.Emitter.rate", "low": seen * 0.3,
                          "high": seen * 0.6, "out_low": 0,
                          "out_high": 0.2 if plane == "front" else 0.12}}
           if kind == "canopy" else {})}}


def tree_piece_prefab(plane):
    """A piece of a tree of a plane (TREE_PLANES), dug off it (cellbody2d): it falls as a solid
    (rigid2d, ARBRES.md A3): it turns about its weight, pivots on its stump, topples, rolls, slides
    a little, and comes to rest on the ground of its plane, on the stumps or on the other pieces
    of its plane, to be dug and taken in its turn. A rain of leaves as it comes away, chips where
    it strikes. He never touches it."""
    look = TREE_PLANES[plane]
    # (Its picture is the tree's, darkened in it: its sprite only keeps the plane's hue.)
    hue = [round(channel * 255 / max(look["ink"])) for channel in look["ink"]]
    ink = look["ink"]
    over = look["layer"] + 1
    return {"schema_version": 1, "name": f"tree_piece_{plane}", "components": {
        "sprite2d.Sprite": {"atlas": "tree_tall", "layer": look["layer"], "red": hue[0],
                            "green": hue[1], "blue": hue[2], "unlit": True},
        "cellbody2d.Body": {"cell": TREE_CELL, "detail": 2, "layers": [look["wood"]],
                            "anchored": False, "piece": f"tree_piece_{plane}", "kick": 40,
                            "crumbs": TREE_CRUMBS, "crumble": TREE_CRUMBLE},
        "transform2d.Velocity": {},
        "transform2d.Rotation": {},
        "rigid2d.Rigid": {"gravity": 1800, "bounce": 0.05, "friction": 0.9,
                          "mask": [look["ground"]], "plant_speed": 950,
                          "plant_depth": 16, "tip": True, "light_ground": True}},
        "parts": [
            piece_part({"particles2d.Emitter": {
                "rate": 0, "burst": 24, "lifetime": 5, "lifetime_spread": 1.5, "speed": 70,
                "speed_spread": 40, "angle": -90, "spread": 360, "gravity_y": 24, "drag": 0.5,
                "wander": 50, "area_width": 180, "area_height": 180, "size": 14,
                "end_size": 12, "red": look["leaves"][0], "green": look["leaves"][1],
                "blue": look["leaves"][2], "atlas": "look_leaves", "fade": True,
                "additive": False, "unlit": True, "layer": over, "max": 30,
                "pool": DEBRIS_POOL}}),
            piece_part({
                "particles2d.Emitter": {
                    "rate": 0, "lifetime": 0.8, "lifetime_spread": 0.3, "speed": 170,
                    "speed_spread": 90, "angle": -90, "spread": 150, "gravity_y": 900,
                    "size": 5, "end_size": 3, "red": ink[0] - 26, "green": ink[1] - 30,
                    "blue": ink[2] - 30, "fade": True, "additive": False, "unlit": True,
                    "area_width": 80, "area_height": 30, "layer": over, "max": 60,
                    "pool": DEBRIS_POOL},
                "bind.Bind": {"source": "rigid2d.Rigid.impact", "from_owner": True,
                              "target": "particles2d.Emitter.rate", "low": 120, "high": 900,
                              "out_low": 0, "out_high": 3000}})]}


VENT_LOOP = 224  # the ticks of a geyser's cycle: a jet, then rest
VENT_JET = (16, 100)  # ... the jet's ticks in it


def vent_prefab():
    """A geyser on the ground (prefab): a low mound, a breath of steam always, and in its cycle
    a jet of drops that rise fast and fall back (particles, fluid); while it plays, its zone
    throws him up (area2d push)."""
    def jet(rate):
        return {"field": "particles2d.Emitter.rate", "smooth": True, "keys": 5,
                "t0": 0, "v0": 0, "t1": VENT_JET[0], "v1": rate, "t2": VENT_JET[1] - 12,
                "v2": rate, "t3": VENT_JET[1], "v3": 0, "t4": VENT_LOOP, "v4": 0, "loop": True}

    def at_mouth(components, up=8):
        return {"components": {"transform2d.Position": {"x": 0, "y": -up},
                               "transform2d.Attach": {"offset_x": 0, "offset_y": -up},
                               **components}}

    return {"schema_version": 1, "name": "vent", "components": {
        "sprite2d.Sprite": {"atlas": "prop_rock", "frame": 2, "width": 110, "height": 90,
                            "layer": LAYERS["hero"] - 1, "pivot_y": 1.0, "red": 70,
                            "green": 70, "blue": 74},
        "light2d.Light": {"radius": 180, "red": 220, "green": 226, "blue": 236,
                          "intensity": 0.3, "offset_y": -60},
        "terrain2d.Settle": {"layers": ["ground"], "reach": 3000, "offset_y": 30,
                             "keep": True, "fall": THING_FALL},
        "scatter2d.Placed": {"room": 200}},
        "parts": [
            at_mouth({
                "area2d.Area": {"on": False, "radius": 120, "layers": ["hero"],
                                "push_y": -4000},
                "tween2d.Track": {"field": "area2d.Area.on", "smooth": False, "keys": 4,
                                  "t0": 0, "v0": 0, "t1": VENT_JET[0], "v1": 1,
                                  "t2": VENT_JET[1], "v2": 0, "t3": VENT_LOOP, "v3": 0,
                                  "loop": True}}, up=150),
            # The jet: drops thrown up, slowing, falling back, spreading a little.
            at_mouth({
                "particles2d.Emitter": {
                    "rate": 0, "lifetime": 1.15, "lifetime_spread": 0.35, "speed": 640,
                    "speed_spread": 160, "angle": -90, "spread": 12, "gravity_y": 760,
                    "drag": 0.15, "wander": 30, "size": 9, "end_size": 20, "red": 226,
                    "green": 232, "blue": 242, "alpha": 220, "fade": True, "unlit": True,
                    "layer": LAYERS["hero"] + 1, "area_width": 20, "area_height": 6,
                    "max": 260},
                "tween2d.Track": jet(170)}),
            # Its spray at the top and the drops that splash around its foot.
            at_mouth({
                "particles2d.Emitter": {
                    "rate": 0, "lifetime": 0.9, "lifetime_spread": 0.3, "speed": 260,
                    "speed_spread": 120, "angle": -90, "spread": 70, "gravity_y": 900,
                    "size": 5, "end_size": 7, "red": 236, "green": 240, "blue": 248,
                    "alpha": 230, "fade": True, "unlit": True, "layer": LAYERS["hero"] + 1,
                    "area_width": 40, "area_height": 6, "max": 120},
                "tween2d.Track": jet(70)}),
            # Steam, always.
            at_mouth({
                "particles2d.Emitter": {
                    "rate": 10, "lifetime": 2.6, "lifetime_spread": 0.6, "speed": 45,
                    "speed_spread": 20, "angle": -90, "spread": 40, "wander": 24,
                    "size": 18, "end_size": 60, "red": 210, "green": 214, "blue": 222,
                    "alpha": 70, "fade": True, "unlit": True, "layer": LAYERS["hero"] + 1,
                    "area_width": 30, "area_height": 6, "max": 60}}, up=20)]}


def mine_prefab():
    """An old mine (prefab): its tower at the surface, a shaft down, then a gallery that runs
    under the ground at the same depth, on timber frames, a lamp now and then. Each piece is
    settled under the ground where it is (it follows the land), and carved in every strip of
    ground, the ones laid later too (terrain2d.Shape lasting)."""
    def carved(x, y_under, width, height):
        return {"components": {
            "transform2d.Position": {"x": x, "y": 0},
            "terrain2d.Shape": {"width": width, "height": height, "fill": False,
                                "layers": ["ground"], "lasting": True},
            "terrain2d.Settle": {"layers": ["ground"], "reach": 3000, "offset_y": y_under}}}

    parts = [carved(0, MINE_DEPTH / 2 - 10, 72, MINE_DEPTH + 20)]
    for index, x in enumerate(range(0, MINE_LENGTH, MINE_STEP)):
        parts.append(carved(x + 30, MINE_DEPTH, 64, 78))
        if index % 4 == 1:
            frame = {"components": {
                "transform2d.Position": {"x": x + 30, "y": 0},
                "sprite2d.Sprite": {"atlas": "beam", "width": 76, "height": 86,
                                    "layer": LAYERS["ground"] - 2},
                "terrain2d.Settle": {"layers": ["ground"], "reach": 3000,
                                     "offset_y": MINE_DEPTH - 2}}}
            if index % 8 == 1:
                frame["components"]["light2d.Light"] = {
                    "radius": 150, "red": 236, "green": 232, "blue": 220, "intensity": 0.55,
                    "offset_y": -30, "flicker": 0.2, "flicker_speed": 2.5}
            parts.append(frame)
    return {"schema_version": 1, "name": "mine", "components": {
        "sprite2d.Sprite": {"atlas": "prop_ruin", "width": 200, "height": 250,
                            "layer": LAYERS["ground"] - 2, "pivot_y": 1.0, "red": 80,
                            "green": 80, "blue": 84},
        "light2d.Light": {"radius": 200, "red": 236, "green": 232, "blue": 220,
                          "intensity": 0.5, "offset_y": -40, "flicker": 0.2,
                          "flicker_speed": 2.0},
        "terrain2d.Settle": {"layers": ["ground"], "reach": 3000, "offset_y": 10,
                             "keep": True},
        "scatter2d.Placed": {"room": MINE_LENGTH}},
        "parts": parts}


def ground_things(biome):
    """What stands on the ground of a biome, and what is under it (D42)."""
    chance, kinds = FLORA[biome]
    made = [field_of("planet_flora", FLORA_CELL, GROUND_REACH - 400, GROUND_FORGET, chance,
                     PLANET_SEED + 4, 1, SURFACE_SEARCH, flat=True),
            seeded("planet_flora", 4)]
    for kind, weight in kinds:
        first, last = TREES.get(kind, (0, 5 if kind == "rock" else PROP_KINDS.get(kind, 1) - 1))
        # A tree: a third of them on his plane (his to take, in his way), the rest on the one
        # behind (D44).
        prefabs = ([(f"flora_{kind}", weight * 2 / 3), (f"tree_{kind}", weight / 3)]
                   if kind in TREES else [(f"flora_{kind}", weight)])
        for prefab, share in prefabs:
            # (A tree of the plane behind grows from its own seed; one of his, a frame.)
            numbers = (SEEDS if prefab.startswith("flora_") and kind in TREES else
                       {"field": "sprite2d.Sprite.frame", "low": first, "high": last})
            made.append({"name": f"{prefab}_choice", "components": {"scatter2d.Choice": {
                "scatter": "planet_flora", "prefab": prefab, "weight": share,
                "room": (TALL_TREE[0] if kind in TREES else FLORA_SIZE[kind][0]) * 0.3,
                **numbers}}})
    for field, table, prefab, offset in (("planet_vents", VENTS, "vent", 5),
                                         ("planet_mines", MINES, "mine", 6)):
        if biome not in table:
            continue
        cell, chance = table[biome]
        made += [field_of(field, cell, GROUND_REACH, GROUND_FORGET, chance, PLANET_SEED + offset,
                          1, SURFACE_SEARCH, flat=True),
                 seeded(field, offset),
                 choice(f"{field}_choice", field, prefab, 1,
                        room=MINE_LENGTH if prefab == "mine" else 200)]
    made += outposts(biome)
    made += sentinels(biome)
    # (The blue ore of the rare biome is in its ground and on the sides of its caves.)
    return made


FLORA_KINDS = sorted({kind for _, kinds in FLORA.values() for kind, _ in kinds})


def thing_prefab(plane, kind):
    """A thing of a plane (prefab): its picture standing on its foot, tinted to the plane's
    haze (lighter for water and steam), at the plane's distance."""
    parallax, layer, _, tint, (w, h), _, _ = THING_PLANES[plane]
    atlas, width, height, colour = f"prop_{kind}", w, h, (tint, tint, tint + 6)
    if kind in TREES:
        atlas = "prop_tree"
    components = {}
    parts = []
    if kind == "fall":
        atlas, width, height = "waterfall", w * 0.3, h * 1.25
        colour = (190, 196, 206)
        components["sprite2d.SpriteAnimation"] = {"frame_count": FALL_FRAMES,
                                                  "ticks_per_frame": 5, "looping": True}
        # The cliff it pours from, behind it (the rocks' sheet, its last cell).
        parts.append({"components": {
            "transform2d.Position": {"x": 0, "y": 0},
            "transform2d.Attach": {"offset_x": 0, "offset_y": 0},
            "sprite2d.Sprite": {"atlas": "prop_rock", "frame": 6, "width": w * 1.6,
                                "height": h * 1.5, "layer": layer - 1, "pivot_y": 1.0,
                                "unlit": True, "red": tint, "green": tint, "blue": tint + 6,
                                "alpha": 0},
            "tween2d.Track": {"field": "sprite2d.Sprite.alpha", "keys": 2, "t0": 0, "v0": 0,
                              "t1": THING_FADE, "v1": 255},
            "sprite2d.Parallax": {"x": parallax, "y": parallax}}})
    elif kind == "geyser":
        atlas, width, height = "geyser", w * 0.45, h * 1.35
        colour = (200, 204, 212)
        components["sprite2d.SpriteAnimation"] = {"frame_count": GEYSER_FRAMES,
                                                  "ticks_per_frame": 5, "looping": True}
    components.update({
        # Laid, it fades in (laid in view as he lands, it does not pop up).
        "tween2d.Track": {"field": "sprite2d.Sprite.alpha", "keys": 2, "t0": 0, "v0": 0,
                          "t1": THING_FADE, "v1": 255},
        "sprite2d.Sprite": {"atlas": atlas, "width": width, "height": height, "layer": layer,
                            "pivot_y": 1.0, "unlit": True, "red": colour[0],
                            "green": colour[1], "blue": colour[2], "alpha": 0},
        "sprite2d.Parallax": {"x": parallax, "y": parallax},
        "scatter2d.Placed": {"room": width * 0.45}})
    if kind in TREES:  # grown from its own seed (T63); far off, a coarser picture
        components["plant2d.Plant"] = plant_of(kind, h * 0.7, 0.6 if h > 500 else 1.0, PROP_BODY,
                                               40, DECOR_SIZES)
    made = {"schema_version": 1, "name": f"thing_{plane}_{kind}", "components": components}
    if parts:
        made["parts"] = parts
    return made


THING_FADE = 60  # the ticks a thing of a plane takes to fade in


THING_PREFABS = sorted({(plane, kind) for things in BIOME_THINGS.values()
                        for plane, kind, *_ in things})


def biome_things(ground_y, biome, landing=False):
    """The things standing on the planes of a biome, laid as he goes from the planet's seed;
    landing, only once the planes come out of the dark (nothing over the planet he falls to)."""
    camera_y = ground_y - 100
    made = []
    for index, (plane, (parallax, _, foot, _, _, cell, chance)) in enumerate(THING_PLANES.items()):
        field = f"things_{plane}"
        y = ground_y + foot - camera_y * (1 - parallax)
        made.append(entity(field, 0, 0, {
            "tag.Tag": {"tag": field},
            "scatter2d.Scatter": {"target": "hero", "cell": cell, "reach": 1500,
                                  "forget": 2300, "chance": chance, "seed": PLANET_SEED + 10,
                                  "stable": True, "rows": 1, "top": y, "flat": True,
                                  "parallax": parallax}}))
        made.append(seeded(field, 10 + index))
        if landing:
            made.append(track(f"{field}_waits", field, "scatter2d.Scatter.chance",
                              [(0, 0), (PLANET_PULL + 30, 0), (PLANET_PULL + 31, chance)],
                              smooth=False))
        for number, (on_plane, kind, first, last, weight) in enumerate(BIOME_THINGS[biome]):
            if on_plane != plane:
                continue
            if kind in TREES:
                first, last = TREES[kind]
            parallax_room = THING_PLANES[plane][4][0] * 0.45
            numbers = (SEEDS if kind in TREES else
                       {"field": "sprite2d.Sprite.frame", "low": first, "high": last})
            if kind in ("geyser", "fall"):
                # Each at its own moment of its loop (never all together).
                numbers = {"field": "sprite2d.SpriteAnimation.elapsed", "low": 0,
                           "high": (GEYSER_FRAMES * 5 if kind == "geyser" else
                                    FALL_FRAMES * 5)}
            made.append({"name": f"{field}_{number}", "components": {"scatter2d.Choice": {
                "scatter": field, "prefab": f"thing_{plane}_{kind}", "weight": weight,
                "room": parallax_room, **numbers}}})
    return made


TERRAIN_CELL = 8  # side of a cell of the ground, in world units


def terrain_entity(name, left, top, width, height, surface_y, extra=None):
    """A ground that can be dug (terrain2d): its grid covers width by height from (left, top),
    solid under surface_y. Black, its top lit as in Ori."""
    components = {
        "terrain2d.Terrain": {"columns": int(width // TERRAIN_CELL),
                              "rows": int(height // TERRAIN_CELL), "cell": TERRAIN_CELL,
                              "layer": ["ground"],
                              "surface": (surface_y - top) / TERRAIN_CELL,
                              # Dug, no crumb left that its drawing (smoothed over 2 cells)
                              # would not show: nothing unseen stops him.
                              "crumble": 2,
                              # Walking down a slope or a step, he stays on the ground.
                              "stick": True,
                              # He walks on the ground as it is drawn (smoothed over 2 cells):
                              # slopes, not steps of cells (D30).
                              "smooth": 2},
        "terrain2d.Look": {"layer": LAYERS["ground"], "pixels": 6, "red": 12, "green": 12,
                           "blue": 14, "top_red": 176, "top_green": 180, "top_blue": 190,
                           "lip": 10, "grain": 0.08, "smooth": 2},
    }
    if extra:
        components["terrain2d.Terrain"].update(extra)
    return entity(name, left, top, components)


# The relief of the tutorial's ground (D20): over the small bumps of its noise, gentle hills
# (height above 0) and hollows (below), each a big disc's arc: (x, height, half width).
RELIEF = [(100, 30, 100), (430, 16, 120), (800, -10, 110), (1300, -30, 260), (5300, 55, 380),
          (5800, -30, 220), (6280, 60, 250)]
TERRAIN_RELIEF = {"amplitude": 2.0, "wavelength": 40, "seed": 3}  # +/- 16 units of bumps


def relief_shapes(ground_y):
    """The hills and hollows of RELIEF: a disc filled under a hill, carved over a hollow."""
    made = []
    for index, (x, height, half) in enumerate(RELIEF):
        depth = (half * half - height * height) / (2 * abs(height))
        radius = depth + abs(height)
        centre = ground_y + depth if height > 0 else ground_y - depth
        made.append(entity(f"relief_{index}", x, centre, {"terrain2d.Shape": {
            "radius": radius, "fill": height > 0}}))
    return made


def surface_at(x, ground_y=None):
    """The top of the ground at x, from RELIEF (the small bumps of the noise left aside)."""
    ground_y = GROUND_Y if ground_y is None else ground_y
    for centre_x, height, half in RELIEF:
        if abs(x - centre_x) < half:
            depth = (half * half - height * height) / (2 * abs(height))
            radius = depth + abs(height)
            rise = math.sqrt(radius * radius - (x - centre_x) ** 2) - depth
            return ground_y - rise if height > 0 else ground_y + rise
    return ground_y


def shape(name, x, y, width, height, fill, hard=False):
    made = {"width": width, "height": height, "fill": fill}
    if hard:
        made["hard"] = True
    return entity(name, x, y, {"terrain2d.Shape": made})


def reserves(matter=100, carbon=100, floor=0):
    """Life (GDD §8): black (matter) and white (carbon) wear away to keep the body whole. With
    less than half of either, the edges of the screen turn: white when the matter runs out, black
    when the carbon does, until the whole screen is gone."""
    made = []
    for kind, amount, fade_prefab in (("matter", matter, "fade_white"),
                                      ("carbon", carbon, "fade_black")):
        made.append(entity(kind, 0, 0, {
            "tag.Tag": {"tag": kind}, "checkpoint.Saved": {},
            "reserve.Reserve": {"kind": kind, "amount": amount, "max": 100, "drain": LIFE_DRAIN,
                                "floor": floor, "empty_action": f"out_of_{kind}"},
            "spawner2d.Shooter": {"prefab": fade_prefab, "action": f"out_of_{kind}"}}))
    # Biomass (the green, D44): taken from the trees, not known yet (its fragment is not there:
    # grey, unnamed); it does not wear away.
    made.append(entity("green", 0, 0, {
        "tag.Tag": {"tag": "green"}, "checkpoint.Saved": {},
        "reserve.Reserve": {"kind": "green", "amount": 0, "max": 100, "drain": 0}}))
    # Resonance (the Pink): it does not wear away.
    made.append(entity("pink", 0, 0, {
        "tag.Tag": {"tag": "pink"}, "checkpoint.Saved": {},
        "reserve.Reserve": {"kind": "pink", "amount": 0, "max": 100, "drain": 0}}))
    # Exotic matter (the Violet): it does not wear away.
    made.append(entity("violet", 0, 0, {
        "tag.Tag": {"tag": "violet"}, "checkpoint.Saved": {},
        "reserve.Reserve": {"kind": "violet", "amount": 0, "max": 100, "drain": 0}}))
    # Chronocrystals (the Orange): they do not wear away.
    made.append(entity("orange", 0, 0, {
        "tag.Tag": {"tag": "orange"}, "checkpoint.Saved": {},
        "reserve.Reserve": {"kind": "orange", "amount": 0, "max": 100, "drain": 0}}))
    # Photons (the Yellow): they do not wear away.
    made.append(entity("yellow", 0, 0, {
        "tag.Tag": {"tag": "yellow"}, "checkpoint.Saved": {},
        "reserve.Reserve": {"kind": "yellow", "amount": 0, "max": 100, "drain": 0}}))
    # Unstable matter (the Red): it does not wear away.
    made.append(entity("red", 0, 0, {
        "tag.Tag": {"tag": "red"}, "checkpoint.Saved": {},
        "reserve.Reserve": {"kind": "red", "amount": 0, "max": 100, "drain": 0}}))
    # The blue matter (the Echo, D37): gathered in space, it does not wear away.
    made.append(entity("blue", 0, 0, {
        "tag.Tag": {"tag": "blue"}, "checkpoint.Saved": {},
        "reserve.Reserve": {"kind": "blue", "amount": 0, "max": 1000, "drain": 0}}))
    return made + [
        bind("carbon_darkens", "carbon", "reserve.Reserve.fill", "postfx.Effects.vignette",
             0.5, 0, BASE_VIGNETTE, 1, 1.5),
        bind("carbon_closes", "carbon", "reserve.Reserve.fill", "postfx.Effects.vignette_size",
             0.5, 0, BASE_VIGNETTE_SIZE, -3, 4),
        bind("matter_whitens", "matter", "reserve.Reserve.fill", "postfx.Effects.edge_glow",
             0.5, 0, 0, 1, 1.5),
        bind("matter_closes", "matter", "reserve.Reserve.fill", "postfx.Effects.edge_glow_size",
             0.5, 0, 0.5, -3, 4),
    ]


def death(watch_story=False, save=None):
    """Dying (GDD §8, D7): an action of a reserve that runs out sets the dead toggle (the hero
    stops) and starts a fade; at its end, revive puts back what the checkpoint kept and the
    picture comes back. It keeps them as the scene starts, or, with save, when that action is
    raised instead (on a planet: he is kept from space or from the last place as the scene
    starts, up in the sky or in a cave, unseen)."""
    def rule(name, action, value):
        return {"name": name, "components": {"rules.OnAction": {
            "action": action, "source": "dead", "field": "toggle.Toggle.on", "value": value}}}
    return [
        entity("dead", 0, 0, {"tag.Tag": {"tag": "dead"}, "toggle.Toggle": {}}),
        rule("dies_white", "out_of_matter", 1),
        rule("dies_black", "out_of_carbon", 1),
        rule("revives", "revive", 0),
        entity("checkpoint", 0, 0, {"checkpoint.Checkpoint": dict(
            {"load": "revive"}, **({"save": save, "at_start": False} if save else {}),
            # In the tutorial, each new step is a point to start again from.
            **({"watch": "phase.Phase.current", "source": "story"} if watch_story else {}))}),
    ]


# The fades and covers of the screen: over the game and its interface, under the menus (the
# pause opened in the dark of a cave or of a death still shows its buttons).
COVER_LAYER = 890


LEAVE_TICKS = 30  # a scene left this long after it is asked (scene_switch delay): it fades out


def leaving_cover(switch, colour=(0, 0, 0)):
    """The screen fades to a colour while the scene switch tagged switch waits to go (its
    waited counts up to its delay): a transition."""
    return [entity(f"{switch}_cover", SCREEN_W / 2, SCREEN_H / 2, {
        "sprite2d.Sprite": {"atlas": "plain", "width": SCREEN_W + 64, "height": SCREEN_H + 64,
                            "screen": True, "red": colour[0], "green": colour[1],
                            "blue": colour[2], "alpha": 0, "unlit": True,
                            "layer": COVER_LAYER},
        "bind.Bind": {"source": "scene_switch.GoToScene.waited", "from": switch,
                      "target": "sprite2d.Sprite.alpha", "low": 0, "high": LEAVE_TICKS,
                      "out_low": 0, "out_high": 255}})]


def dark_out(name, start, at, ticks=50):
    """The screen goes dark over ticks before `at` ticks after `start` (the end of a film, just
    before its scene is left): no cut from light to the next scene."""
    return [cover(name, 0, (0, 0, 0)),
            track(f"{name}_falls", name, "sprite2d.Sprite.alpha",
                  [(at - ticks, 0), (at, 255)], start=start)]


def fade(name, colour, ticks, start, end, action=None):
    """A prefab that covers the screen with a colour, from start to end of its opacity."""
    tween = {"field": "sprite2d.Sprite.alpha", "from": start, "to": end, "ticks": ticks,
             "easing": 3, "despawn_when_done": True}
    if action:
        tween.update({"use_action": True, "action": action})
    return {"schema_version": 1, "name": name, "components": {
        "transform2d.Position": {"x": SCREEN_W / 2, "y": SCREEN_H / 2},
        "sprite2d.Sprite": {"atlas": "plain", "width": SCREEN_W + 64, "height": SCREEN_H + 64,
                            "screen": True, "red": colour[0], "green": colour[1],
                            "blue": colour[2], "alpha": start, "unlit": True,
                            "layer": COVER_LAYER},
        "tween2d.Tween": tween,
    }}


PREFAB_LIST = [fade("fade_white", (240, 240, 236), 60, 0, 255, "revive"),
               fade("fade_black", (0, 0, 0), 60, 0, 255, "revive"),
               fade("fade_back", (0, 0, 0), 50, 255, 0),
               {"schema_version": 1, "name": "fossil", "components": {
                   name: value for name, value in fossil_entity("fossil", 0, 0)["components"].items()
                   if name != "transform2d.Position"}}]


def cover(name, alpha=0, colour=(255, 255, 255)):
    """A screen-wide plain colour over everything (a flash, a fade)."""
    return entity(name, SCREEN_W / 2, SCREEN_H / 2, {"tag.Tag": {"tag": name},
                                                     "sprite2d.Sprite": {
        "atlas": "plain", "width": SCREEN_W + 64, "height": SCREEN_H + 64, "screen": True,
        "red": colour[0], "green": colour[1], "blue": colour[2], "alpha": alpha,
        "unlit": True, "layer": COVER_LAYER}})


MENU_LAYER = 900  # the menus, over the interface of the game


def shown_by(toggle, inverse=False, also=None, also_inverse=False):
    """Shown only while the toggle is on (off with inverse), and the second one too when given."""
    shown = {"toggle": toggle}
    if inverse:
        shown["inverse"] = True
    if also:
        shown["also"] = also
        if also_inverse:
            shown["also_inverse"] = True
    return {"toggle.ShownBy": shown, "transform2d.Hidden": {}}


def menu_controller(menu, focused=0):
    """The controller of a menu (ui): the keyboard, the pad and the mouse all choose."""
    return entity(f"{menu}_menu", 0, 0, {"ui.Menu": {
        "group": menu, "up": "menu_up", "down": "menu_down", "accept": "accept",
        "use_pointer": True, "pointer_x": "pointer_x", "pointer_y": "pointer_y",
        "click": "menu_click", "focused": focused}})


def menu_buttons(menu, labels, top, shown_by=None, shown=None):
    """The buttons of a menu (ui), one under the other from top, centred on the screen. Each
    label is (string, action). The keyboard, the pad and the mouse all choose. shown_by names
    the toggle they are shown by, or shown gives the whole condition (see shown_by())."""
    made = [menu_controller(menu)]
    for order, (string, action) in enumerate(labels):
        y = top + order * 118
        hidden = shown if shown else ({"toggle.ShownBy": {"toggle": shown_by},
                                       "transform2d.Hidden": {}} if shown_by else {})
        made.append(entity(f"{menu}_{action}", SCREEN_W / 2, y, {
            "ui.Button": {"menu": menu, "order": order, "action": action, "width": 440,
                          "height": 104, "normal_frame": 0, "focus_frame": 1},
            "sprite2d.Sprite": {"atlas": "button", "width": 440, "height": 110, "screen": True,
                                "layer": MENU_LAYER + 20, "unlit": True},
            **hidden}))
        made.append(entity(f"{menu}_{action}_label", SCREEN_W / 2, y + 2, {
            "text2d.Text": {"string": string, "font": "font", "size": 38, "pivot_x": 0.5,
                            "pivot_y": 0.5, "screen": True, "alpha": 240},
            **hidden}))
    return made


def tagged_buttons(made):
    """The Continue button and its label answer to their names, for the binds that switch them
    on only when there is a game to continue."""
    for item in made:
        if item["name"].startswith("title_load_game"):
            item["components"]["tag.Tag"] = {"tag": item["name"]}
    return made


ROW_W, ROW_H = 1100, 58  # a line of the options
ROW_GAP = 66
ROW_LEFT = SCREEN_W / 2 - ROW_W / 2 + 40  # where the name of an option starts
ROW_VALUE = SCREEN_W / 2 + 300  # the middle of its value
ARROWS = (SCREEN_W / 2 + 110, SCREEN_W / 2 + 490)  # the pointer's arrows beside the value
FIRST_ROW = 100  # the lines are numbered from here: the arrows, before them, win the pointer

# The options (docs/SETTINGS.md), in the order of the page: (name, string, choices). The choices
# are Options (value, string), "list" (the sizes of the screen) or (min, max, step) numbers.
OPTIONS = [
    ("display_mode", "options.display", [(0, "options.display.full"),
                                         (1, "options.display.window"),
                                         (2, "options.display.borderless")]),
    ("display_size", "options.size", "list"),
    ("vsync", "options.vsync", [(0, "options.off"), (1, "options.on")]),
    ("frame_rate", "options.fps", [(rate, f"options.fps.{rate}")
                                   for rate in (30, 60, 120, 144, 240, 0)]),
    ("volume_master", "options.volume_master", (0, 100, 10)),
    ("volume_music", "options.volume_music", (0, 100, 10)),
    ("volume_effects", "options.volume_effects", (0, 100, 10)),
    ("language", "options.language", [(0, "options.language.fr"),
                                      (1, "options.language.en")]),
]
SETTING_DEFAULTS = {"display_mode": 2, "vsync": 1, "frame_rate": 0, "volume_master": 100,
                    "volume_music": 80, "volume_effects": 100, "language": 0}
# The controls the player may give other keys to: (string, action, the negative side).
CONTROLS = [
    ("controls.left", "move_x", True), ("controls.right", "move_x", False),
    ("controls.up", "move_y", True), ("controls.down", "move_y", False),
    ("controls.jump", "jump", False), ("controls.hand_left", "hand_left", False),
    ("controls.hand_right", "hand_right", False), ("controls.change", "change", False),
    ("controls.harvest", "harvest", False), ("controls.inventory", "inventory", False),
]


def menu_text(name, x, y, string, shown, size=34, pivot_x=0.0, alpha=230, extra=None):
    """A text of a menu page, on the screen, over the game."""
    text = {"string": string, "font": "font", "size": size, "pivot_x": pivot_x,
            "pivot_y": 0.5, "screen": True, "alpha": alpha}
    return entity(name, x, y, {"text2d.Text": text, **(extra or {}), **shown})


def menu_row(menu, name, order, y, string, shown, action=None, extra=None):
    """A line of a menu page: its name on the left, the whole line lit while it has the focus."""
    button = {"menu": menu, "order": order, "width": ROW_W, "height": ROW_H, "normal_frame": 0,
              "focus_frame": 1}
    if action:
        button["action"] = action
    return [
        entity(name, SCREEN_W / 2, y, {
            "ui.Button": button,
            "sprite2d.Sprite": {"atlas": "row", "width": ROW_W, "height": ROW_H + 6,
                                "screen": True, "layer": MENU_LAYER + 20, "unlit": True},
            **(extra or {}), **shown}),
        menu_text(f"{name}_name", ROW_LEFT, y + 2, string, shown),
    ]


def option_line(key, string, choices, order, y, shown):
    """One option: its line, its value and its two arrows (for the pointer)."""
    name = f"setting_{key}"
    setting = {"key": key, "less": "menu_left", "more": "menu_right"}
    value = {"settings.Show": {"setting": name}}
    if choices == "list":
        setting.update({"list": "display_sizes"})
        value["text2d.Dynamic"] = {"list": "display_sizes", "index": 0}
    elif isinstance(choices, tuple):
        setting.update({"min": choices[0], "max": choices[1], "step": choices[2]})
    made = menu_row("options", name, FIRST_ROW + order, y, string, shown,
                    extra={"settings.Setting": setting, "tag.Tag": {"tag": name}})
    made.append(menu_text(f"{name}_value", ROW_VALUE, y + 2,
                          "options.percent" if isinstance(choices, tuple) else "options.none",
                          shown, pivot_x=0.5, alpha=245, extra=value))
    if isinstance(choices, list):
        for index, (number, label) in enumerate(choices):
            made.append({"name": f"{name}_{index}", "components": {"settings.Option": {
                "setting": name, "order": index, "value": number, "string": label}}})
    for side, (x, by, glyph) in enumerate(((ARROWS[0], -1, "options.less"),
                                           (ARROWS[1], 1, "options.more"))):
        arrow = f"{name}_arrow_{side}"
        made += [
            entity(arrow, x, y, {
                "ui.Button": {"menu": "options", "order": 2 * order + side, "width": 56,
                              "height": ROW_H},
                "settings.Step": {"setting": name, "by": by}, **shown}),
            menu_text(f"{arrow}_glyph", x, y + 2, glyph, shown, size=34, pivot_x=0.5,
                      alpha=200),
        ]
    return made


def options_menu(pauses):
    """The options (docs/SETTINGS.md): a page over the title or the pause, and its page of the
    keys. Escape (back) closes the page that is open, the options, or the keys back to them."""
    page = shown_by("options", also="controls", also_inverse=True)
    keys = shown_by("controls")
    made = [
        # Open while in the keys too, so that Escape there closes the keys only.
        entity("options", 0, 0, {"tag.Tag": {"tag": "options"}, "toggle.Toggle": {
            "action": "open_options", "off": "back", "pauses": pauses},
            "toggle.ActiveBy": {"toggle": "controls", "inverse": True}}),
        entity("controls", 0, 0, {"tag.Tag": {"tag": "controls"}, "toggle.Toggle": {
            "action": "open_controls", "off": "back", "pauses": pauses}}),
        # The game dims behind the pages.
        cover("options_shade", 190, (0, 0, 0)),
        menu_controller("options", focused=FIRST_ROW),
        menu_controller("controls"),
        menu_text("options_title", SCREEN_W / 2, 150, "options.title", page, size=64,
                  pivot_x=0.5, alpha=245),
        menu_text("controls_title", SCREEN_W / 2, 110, "controls.title", keys, size=64,
                  pivot_x=0.5, alpha=245),
        entity("resets_keys", 0, 0, {"settings.Reset": {"action": "reset_keys", "keys": True}}),
    ]
    shade = made[2]["components"]
    shade["sprite2d.Sprite"]["layer"] = MENU_LAYER
    shade.update(shown_by("options"))
    del shade["tag.Tag"]
    top = 260
    for order, (key, string, choices) in enumerate(OPTIONS):
        made += option_line(key, string, choices, order, top + order * ROW_GAP, page)
    rows = len(OPTIONS)
    made += menu_row("options", "options_keys", FIRST_ROW + rows, top + rows * ROW_GAP,
                     "options.controls", page, action="open_controls")
    made.append(menu_text("options_keys_value", ROW_VALUE, top + rows * ROW_GAP + 2,
                          "options.more", page, pivot_x=0.5, alpha=200))
    made += menu_row("options", "options_back", FIRST_ROW + rows + 1,
                     top + (rows + 1) * ROW_GAP, "options.back", page, action="back")
    top = 200
    gap = 60
    for order, (string, action, negative) in enumerate(CONTROLS):
        name = f"key_{order}"
        y = top + order * gap
        made += menu_row("controls", name, order, y, string, keys, extra={"settings.Rebind": {
            "action": action, "negative": negative, "list": "keys", "item": order}})
        made.append(menu_text(f"{name}_value", ROW_VALUE, y + 2, "options.none", keys,
                              pivot_x=0.5, alpha=245,
                              extra={"text2d.Dynamic": {"list": "keys", "index": order}}))
    rows = len(CONTROLS)
    made += menu_row("controls", "keys_reset", rows, top + rows * gap + 20, "controls.reset",
                     keys, action="reset_keys")
    made += menu_row("controls", "keys_back", rows + 1, top + (rows + 1) * gap + 20,
                     "options.back", keys, action="back")
    return made


def pause_menu():
    """The pause (D6, D25): Escape shuts him in a bubble, everything stops (toggle.Toggle.pauses),
    all around him goes soft (postfx paused_blur); he and his bubble stay sharp (drawn over the
    effects). The two buttons, nothing more."""
    shown = {"toggle.ShownBy": {"toggle": "pause"}, "transform2d.Hidden": {}}
    return [
        entity("pause", 0, 0, {"tag.Tag": {"tag": "pause"}, "toggle.Toggle": {
            "action": "pause", "off": "resume", "pauses": True},
            # Escape closes the options, not the pause, while they are open.
            "toggle.ActiveBy": {"toggle": "options", "inverse": True}}),
        # Him as he is, sharp over the blur, and his bubble.
        entity("pause_hero", 0, 0, {"tag.Tag": {"tag": "pause_hero"}, "sprite2d.Sprite": {
            "atlas": "hero", "width": CELL, "height": CELL, "layer": LAYERS["hero"] + 1,
            "unlit": True, "over_effects": True},
            "follow2d.Follow": {"target": "hero", "stiffness": 1}, **shown}),
        bind("pause_pose", "hero", "sprite2d.Sprite.frame", "sprite2d.Sprite.frame", 0, 100000,
             0, 100000, 1, onto="pause_hero"),
        entity("pause_bubble", 0, 0, {"sprite2d.Sprite": {
            "atlas": "barrier", "frame": 0, "width": 200, "height": 200,
            "layer": LAYERS["hero"] + 2, "unlit": True, "over_effects": True},
            "follow2d.Follow": {"target": "hero", "stiffness": 1}, **shown}),
        # Fresh: nothing kept goes to the title (he, the camera, the sky...). The rules that let
        # them go (kept) do not run while the game is paused, which it is when this is pressed.
        entity("to_title", 0, 0, {"scene_switch.GoToScene": {
            "scene": "title", "use_action": True, "action": "to_title", "fresh": True}}),
    ] + menu_buttons("pause", [("menu.resume", "resume"), ("menu.options", "open_options"),
                               ("menu.leave", "to_title")],
                     SCREEN_H - 340, shown=shown_by("pause", also="options", also_inverse=True)
                     ) + options_menu(pauses=True)


# Between the name of the game and the first button (it sat on the button, his bubble over it).
TITLE_SLEEPER_Y = 262


def title():
    """The title: the sky of the beginning, still in colours, the hero asleep in his bubble,
    and the menu."""
    return sky_entity(coloured=True) + [
        entity("camera", VIEW_W / 2, VIEW_H / 2, {
            "tag.Tag": {"tag": "camera"}, "camera2d.Camera": {"zoom": ZOOM},
            "postfx.Effects": {"bloom": 0.6, "vignette": 0.55, "vignette_size": 0.35,
                               "grain": 0.05, "rays": 0.18, "rays_x": 0.5, "rays_y": 0.45,
                               "rays_length": 0.25}}),
        entity("sleeper", VIEW_W / 2, TITLE_SLEEPER_Y, {"tag.Tag": {"tag": "sleeper"},
                                            "sprite2d.Sprite": {
            "atlas": "hero_curled", "width": 104, "height": 104, "layer": 30, "unlit": True},
            "transform2d.Rotation": {}}),
        entity("sleeper_bubble", VIEW_W / 2, TITLE_SLEEPER_Y, {"sprite2d.Sprite": {
            "atlas": "barrier", "frame": 0, "width": 118, "height": 118, "layer": 31,
            "unlit": True}, "follow2d.Follow": {"target": "sleeper", "stiffness": 1}}),
        entity("sleeper_glow", VIEW_W / 2, TITLE_SLEEPER_Y, {"sprite2d.Sprite": {
            "atlas": "glow", "width": 260, "height": 260, "layer": 29, "alpha": 90,
            "additive": True, "unlit": True},
            "follow2d.Follow": {"target": "sleeper", "stiffness": 1}}),
        track("sleeper_floats", "sleeper", "transform2d.Position.y",
              [(0, TITLE_SLEEPER_Y), (150, TITLE_SLEEPER_Y - 10), (300, TITLE_SLEEPER_Y)],
              loop=True),
        track("sleeper_turns", "sleeper", "transform2d.Rotation.angle",
              [(0, -6), (240, 6), (480, -6)], loop=True),
        # Dust of light drifting across the colours.
        entity("title_dust", VIEW_W / 2, VIEW_H / 2, {"particles2d.Emitter": {
            "rate": 14, "lifetime": 9, "speed": 14, "speed_spread": 10, "angle": -90,
            "spread": 360, "wander": 10, "size": 3, "end_size": 1, "red": 236, "green": 232,
            "blue": 255, "alpha": 200, "fade": True, "additive": True, "unlit": True,
            "layer": 20, "area_width": VIEW_W, "area_height": VIEW_H, "max": 140}}),
        entity("title_name", SCREEN_W / 2, 230, {"text2d.Text": {
            "string": "menu.title", "font": "font", "size": 92, "spacing": 10,
            "pivot_x": 0.5, "pivot_y": 0.5, "screen": True, "alpha": 245},
            **shown_by("options", inverse=True)}),
        # The progress: Continue is there only when a game was started; New game forgets it.
        entity("keeper", 0, 0, {"tag.Tag": {"tag": "keeper"}, "phase.Keep": {
            "key": "progress", "forget": "new_game"}}),
        *fragments_saved(),
        # Continue goes back to the step of the tutorial reached; past it (the departure saved),
        # to space (Q3), with what was saved.
        bind("continue_where", "keeper", "phase.Keep.stored", "scene_switch.GoToScene.scene",
             STEPS.index("departure") - 1, STEPS.index("departure"),
             SCENE_NAMES.index("tutorial"), SCENE_NAMES.index("space"), 1, onto="to_continue"),
        bind("load_enabled", "keeper", "phase.Keep.saved", "ui.Button.enabled", 0, 1, 0, 1, 1,
             onto="title_load_game"),
        bind("load_dimmed", "keeper", "phase.Keep.saved", "text2d.Text.alpha", 0, 1, 90, 240,
             1, onto="title_load_game_label"),
        entity("to_opening", 0, 0, {"tag.Tag": {"tag": "to_opening"}, "scene_switch.GoToScene": {
            "scene": "opening", "use_action": True, "action": "new_game", "delay": LEAVE_TICKS}}),
        entity("to_continue", 0, 0, {"tag.Tag": {"tag": "to_continue"}, "scene_switch.GoToScene": {
            "scene": "tutorial", "use_action": True, "action": "load_game", "delay": LEAVE_TICKS}}),
        *leaving_cover("to_opening"), *leaving_cover("to_continue"),
        entity("quits", 0, 0, {"host.Quit": {"action": "quit"}}),
    ] + tagged_buttons(menu_buttons(
        "title", [("menu.continue", "load_game"), ("menu.new_game", "new_game"),
                  ("menu.options", "open_options"), ("menu.quit", "quit")], 560,
        shown=shown_by("options", inverse=True))) + options_menu(pauses=False)


def sandbox():
    """The test ground of the modules: flat, wide, nothing on it."""
    return (sky_entity() + scenery(GROUND_Y) +
            [terrain_entity("ground", 0, 0, SANDBOX_W, GROUND_Y + 200, GROUND_Y),
             # A pit on the left of the hero, a low step and a wall on his right: what the
             # modules are tried on.
             shape("pit", 232, GROUND_Y + 80, 64, 160, False),
             shape("step", 800, GROUND_Y - 4, 200, 8, True),
             shape("wall", 1250, GROUND_Y - 60, 32, 120, True),
             lying(rock_entity("rock_1", 560, GROUND_Y - 11, amount=12)),
             lying(rock_entity("rock_2", 640, GROUND_Y - 11, amount=12)),
             # A rock high up, that falls as the scene starts.
             rock_entity("falling_rock", 480, 200, amount=12),
             fossil_entity("fossil_1", 330, GROUND_Y - 11, amount=15),
             hero_entity(400, GROUND_Y - HERO_H / 2),
             camera(SANDBOX_W, GROUND_Y + 120)] + hero_clips() + hero_trail() +
            hands(fixed=False) + powers()
            + inventory() + jump_hole() + death() + pause_menu())


def sandbox_scene(matter=100, carbon=100):
    return sandbox() + reserves(matter, carbon)


def sandbox_green():
    """The test ground where the Green may be used (its fragment saved): rock_1 grows."""
    # (A tree past the stones: the anti-biomass eats it.)
    middle = {"plant2d.Plant": {"big_chance": 0, "small_chance": 0}}
    return sandbox_scene() + fragments_holder() + colours_unlocked(offer=False) + green_power() + [wind_entity(), {"name": "test_tree", "prefab": "tree_canopy",
                                      "components": {
                                          "transform2d.Position": {"x": 680, "y": GROUND_Y - 50},
                                          **middle}}]


def sandbox_trees():
    """The test ground with a tree of his plane in front of him (D44, ARBRES.md A2): dug
    through, what is above the cut comes away and falls; its stump stays."""
    # (Of the middle size: the scenarios measure it.)
    middle = {"plant2d.Plant": {"big_chance": 0, "small_chance": 0}}
    # (The colours of the trees: F11 gives them, ARBRES.md C1.)
    return sandbox_scene() + fragments_holder() + palettes() + [
        wind_entity(), {"name": "test_tree", "prefab": "tree_canopy",
                                              "components": {
        "transform2d.Position": {"x": 620, "y": GROUND_Y - 50}, **middle}},
        # One of the second plane just behind it: what digs takes both.
        {"name": "test_back_tree", "prefab": "flora_canopy", "components": {
            "transform2d.Position": {"x": 650, "y": GROUND_Y - 50}, **middle}}]


# ---------------------------------------------------------------------------------------------
# The tutorial (docs/complete_universe/TUTORIEL.md): one planet, played flat.

TUTORIAL_W = 6600  # the planet's ground runs from x 0 to here
TUTORIAL_TOP = -1000  # the ground's grid starts this high (walls at both ends go up to it)
TUTORIAL_DEPTH = 1400  # how deep the ground goes under its surface: it can be dug into
LANDING_X = 600
LANDING_ROCK = (300, 900)  # the hard rock under the landing: the hero cannot dig a trap there
WALK_TO = 1600  # walking ends here
GAP = (1800, 1900)  # jumping: a pit to jump over...
LEDGE = (2100, 2600, 110)  # ...then a ledge this high
PILLAR = (2800, 70)  # x and width of a pillar up to the sky: only digging gets through
CHASM = (3000, 3420, 220)  # a chasm too wide to jump: a wall of white is the bridge
BASIN = (3700, 5000, 80)  # the basin with fossils, then rocks

# The steps of the tutorial (D31), in order: (step, kind, seconds of demonstration, seconds of
# pause). A "demo" step is done by the game, seen close, while its text says how it works; the
# text stays the pause after, then the next step comes. A "test" step is the player's: it is done
# when he has done it. The landing and the death (done when he comes back) have their own ends;
# the departure goes on until he is in orbit. (A set of phases holds 32 of them at most.)
TUTORIAL = [
    ("landing", "start", 0, 0),
    ("entity_show", "demo", 5, 2),
    ("entity_black", "demo", 4, 1.5),
    ("entity_white", "demo", 5.5, 1),
    ("entity_balance", "demo", 4, 2),
    ("black_show", "demo", 4, 1.5),
    ("black", "test", 0, 0),
    ("black_charge", "demo", 4, 1.5),
    ("black_charge_test", "test", 0, 0),
    ("white_show", "demo", 4, 1.5),
    ("white", "test", 0, 0),
    ("white_cost", "demo", 4, 1.5),
    ("white_protect_show", "demo", 4, 2),
    ("white_protect", "test", 0, 0),
    ("harvest_show", "demo", 5, 2),
    ("harvest", "test", 0, 0),
    ("inventory", "demo", 3, 1.5),
    ("walk_show", "demo", 3, 1),
    ("walk", "test", 0, 0),
    ("jump_show", "demo", 4, 1.5),
    ("jump", "test", 0, 0),
    ("obstacles", "demo", 3, 1.5),
    ("obstacles_test", "test", 0, 0),
    ("lack_white", "demo", 4, 2),
    ("lack_white_test", "test", 0, 0),
    ("lack_black", "demo", 4, 2),
    ("lack_black_test", "test", 0, 0),
    ("death", "death", 4, 0),
    ("after_death", "demo", 4, 2),
    ("departure", "test", 0, 0),
    ("orbit", "demo", 4, 1.5),
    ("orbit_test", "test", 0, 0),
]
STEPS = [step for step, *_ in TUTORIAL]
# The action that ends each step, and so starts the next one.
ENDS = {step: {"death": "revive", "departure": "in_orbit"}.get(step, f"{step}_done")
        for step in STEPS}
BEGINS = {step: ENDS[STEPS[index - 1]] for index, step in enumerate(STEPS) if index > 0}

# The texts of the steps (GDD §12, D31): a title and a line.
TEXTS = {
    "entity_show": ("Une entité, deux parties",
                    "Le Noir et le Blanc. Deux forces opposées, liées au sein d'un même corps."),
    "entity_black": ("Noir",
                     "Une force gravitationnelle. Il attire, déforme et absorbe ce qui l'entoure."),
    "entity_white": ("Blanc",
                     "Une force protectrice. Une barrière capable de préserver tout ce qu'elle "
                     "enferme."),
    "entity_balance": ("Deux forces complémentaires",
                       "Le Noir a besoin de matière. Le Blanc a besoin de carbone. Leur équilibre "
                       "est indispensable à la survie."),
    "black_show": ("Le trou noir",
                   "La main droite permet de créer un trou noir. Il attire et absorbe ce qu'il "
                   "touche."),
    "black": ("Utiliser le Noir",
              "Le clic droit permet de créer un trou noir sur le point visé. Les pierres peuvent "
              "ainsi être détruites."),
    "black_charge": ("Un pouvoir qui consomme",
                     "Plus le trou noir est maintenu, plus il grandit, devient puissant et "
                     "consomme de matière."),
    "black_charge_test": ("La puissance du Noir",
                          "Le maintien du clic droit permet d'agrandir le trou noir. Sa taille "
                          "augmente avec le temps."),
    "white_show": ("La barrière",
                   "La main gauche déploie une barrière. Elle peut former une bulle ou un mur "
                   "entre deux points."),
    "white": ("Utiliser le Blanc",
              "Le clic gauche crée une bulle. Un clic gauche glissé crée un mur entre deux "
              "points."),
    "white_cost": ("Le coût du Blanc",
                   "Chaque barrière consomme du carbone à sa création. Plus elle est grande, plus "
                   "son coût est élevé."),
    "white_protect_show": ("À l'abri",
                           "Tout ce qui se trouve dans une barrière est protégé de l'extérieur. "
                           "Même le temps ne peut l'atteindre."),
    "white_protect": ("La protection",
                      "Une bulle peut être créée autour du personnage pour le protéger. À "
                      "l'intérieur, aucune action extérieure n'est possible."),
    "harvest_show": ("La récolte",
                     "Noir et Blanc réunis, les ressources peuvent être absorbées sans être "
                     "détruites. Elles sont triées et rangées dans l'inventaire."),
    "harvest": ("Récolter plus",
                "La touche F, ou les deux boutons de la souris maintenus ensemble, permet de "
                "récolter un fossile. Les ressources rejoignent l'inventaire une fois la récolte "
                "terminée."),
    "inventory": ("Les réserves",
                  "La touche Tab ouvre l'inventaire. La matière alimente le Noir, le carbone "
                  "alimente le Blanc."),
    "walk_show": ("Marcher",
                  "Le personnage marche librement sur le sol de la planète."),
    "walk": ("Le déplacement",
             "Les touches Q / D ou les flèches permettent d'avancer et de reculer."),
    "jump_show": ("Sauter",
                  "Un trou noir grandit au-dessus du personnage. La charge accumulée permet "
                  "ensuite de le propulser."),
    "jump": ("Le saut",
             "Le maintien de la touche Espace charge le saut. Son relâchement déclenche la "
             "propulsion."),
    "obstacles": ("Les deux mains",
                  "Le Noir détruit ce qu'il absorbe. Le Blanc protège de ce qui vient de "
                  "l'extérieur. Leur combinaison ouvre de nouvelles possibilités."),
    "obstacles_test": ("Combiner les pouvoirs",
                       "Le pilier doit être détruit avec le Noir, puis un mur de Blanc doit "
                       "permettre de franchir le gouffre."),
    "lack_white": ("Le carbone s'épuise",
                   "Sans carbone, le Blanc s'éteint. La vision noircit. Les fossiles et certains "
                   "gisements contiennent du carbone."),
    "lack_white_test": ("Récupérer du carbone",
                        "La touche F, ou les deux boutons de la souris ensemble, permet de "
                        "récolter les fossiles et les gisements blancs pour récupérer du carbone."),
    "lack_black": ("La matière s'épuise",
                   "Sans matière, le Noir s'éteint. La vision blanchit. Les pierres et le sol "
                   "contiennent de la matière."),
    "lack_black_test": ("Récupérer de la matière",
                        "La touche F, ou les deux boutons de la souris ensemble, permet de "
                        "récolter les pierres et le sol pour récupérer de la matière."),
    "death": ("Sans matière, le corps se défait",
              "Le monde devient blanc. Les mouvements s'arrêtent. Puis tout disparaît..."),
    "after_death": ("Sans carbone, ce serait le noir",
                    "Sans carbone, le personnage est consumé par son propre trou noir. Les deux "
                    "réserves sont indispensables à la survie."),
    "departure": ("Le départ",
                  "Le maintien de la touche Espace charge le trou noir. Après quelques secondes, "
                  "sa taille augmente considérablement. Son relâchement déclenche la "
                  "propulsion."),
    "orbit": ("L'espace",
              "Les touches Z Q S D ou les flèches permettent de se déplacer. Un trou noir "
              "apparaît dans la direction choisie et attire le personnage."),
    "orbit_test": ("Le déplacement orbital",
                   "Les quatre directions permettent de rejoindre la prochaine plateforme."),
}
# The same in English (the language option, docs/SETTINGS.md).
TEXTS_EN = {
    "entity_show": ("One entity, two halves",
                    "Black and White. Two opposing forces, bound within a single body."),
    "entity_black": ("Black",
                     "A gravitational force. It attracts, warps and absorbs what surrounds it."),
    "entity_white": ("White",
                     "A protective force. A barrier able to preserve whatever it encloses."),
    "entity_balance": ("Two complementary forces",
                       "Black needs matter. White needs carbon. Their balance is essential to "
                       "survival."),
    "black_show": ("The black hole",
                   "The right hand creates a black hole. It attracts and absorbs whatever it "
                   "touches."),
    "black": ("Using Black",
              "Right-click creates a black hole where you aim. Stones can be destroyed this "
              "way."),
    "black_charge": ("A power that consumes",
                     "The longer the black hole is held, the bigger and stronger it grows, and "
                     "the more matter it consumes."),
    "black_charge_test": ("The power of Black",
                          "Holding the right mouse button makes the black hole grow. Its size "
                          "increases over time."),
    "white_show": ("The barrier",
                   "The left hand raises a barrier. It can form a bubble, or a wall between two "
                   "points."),
    "white": ("Using White",
              "Left-click creates a bubble. Left-click and drag creates a wall between two "
              "points."),
    "white_cost": ("The cost of White",
                   "Each barrier consumes carbon when it is created. The bigger it is, the more "
                   "it costs."),
    "white_protect_show": ("Sheltered",
                           "Whatever lies inside a barrier is protected from the outside. Not "
                           "even time can reach it."),
    "white_protect": ("Protection",
                      "A bubble can be created around the character to protect it. Inside, "
                      "nothing from the outside can act."),
    "harvest_show": ("The harvest",
                     "With Black and White together, resources can be absorbed without being "
                     "destroyed. They are sorted and stored in the inventory."),
    "harvest": ("Harvesting more",
                "The F key, or both mouse buttons held together, harvests a fossil. The "
                "resources join the inventory once the harvest is over."),
    "inventory": ("The reserves",
                  "The Tab key opens the inventory. Matter feeds Black, carbon feeds White."),
    "walk_show": ("Walking",
                  "The character walks freely on the ground of the planet."),
    "walk": ("Moving",
             "The A / D keys (Q / D on AZERTY) or the arrows move forwards and backwards."),
    "jump_show": ("Jumping",
                  "A black hole grows above the character. The charge it builds up then "
                  "propels it."),
    "jump": ("The jump",
             "Holding Space charges the jump. Releasing it sets off the launch."),
    "obstacles": ("Both hands",
                  "Black destroys what it absorbs. White protects from what comes from "
                  "outside. Together, they open up new possibilities."),
    "obstacles_test": ("Combining the powers",
                       "The pillar must be destroyed with Black, then a wall of White must "
                       "carry you across the chasm."),
    "lack_white": ("Carbon runs out",
                   "Without carbon, White goes out. Vision darkens. Fossils and some deposits "
                   "hold carbon."),
    "lack_white_test": ("Recovering carbon",
                        "The F key, or both mouse buttons together, harvests fossils and white "
                        "deposits to recover carbon."),
    "lack_black": ("Matter runs out",
                   "Without matter, Black goes out. Vision turns white. Stones and the ground "
                   "hold matter."),
    "lack_black_test": ("Recovering matter",
                        "The F key, or both mouse buttons together, harvests stones and the "
                        "ground to recover matter."),
    "death": ("Without matter, the body comes apart",
              "The world turns white. Movement stops. Then everything fades away..."),
    "after_death": ("Without carbon, it would be darkness",
                    "Without carbon, the character is consumed by its own black hole. Both "
                    "reserves are essential to survival."),
    "departure": ("Departure",
                  "Holding Space charges the black hole. After a few seconds, it grows "
                  "considerably. Releasing it sets off the launch."),
    "orbit": ("Space",
              "The W A S D keys (Z Q S D on AZERTY) or the arrows move the character. A black "
              "hole appears in the chosen direction and pulls it along."),
    "orbit_test": ("Moving in orbit",
                   "The four directions lead to the next platform."),
}
assert TEXTS_EN.keys() == TEXTS.keys()
DEPARTURE_HOLD = 3.0  # seconds of the jump held for the departure (D31)
HOLD_OFF = -100000  # the clock of the hold when the jump is not held at full charge
HERO_CHARGE_TIME = 1.2  # seconds to charge a jump fully
TEXT_WIDTH = 78  # letters a line of text holds on the screen: longer ones go on two
FOSSIL_AGAIN = 5  # seconds: no fossil harvested yet, a new one comes (one at once, too: D32)


def seconds(value):
    return round(value * 60)


LETTERS_A_SECOND = 40  # the texts of the tutorial are written this fast (D33)
TITLE_FROM = 30  # ticks into a step before its title is written (the camera may come close first)


def wrapped(line):
    """A step's line as it is shown, cut into lines."""
    return "\n".join(textwrap.wrap(line, TEXT_WIDTH))


def writing(step):
    """When the title and the line of step are written, in ticks from its start:
    ((title from, title to, its letters), (line from, line to, its letters))."""
    title, line = TEXTS[step]
    per = 60 / LETTERS_A_SECOND
    title_n = len(title)
    line_n = len(wrapped(line).replace("\n", ""))
    title_to = TITLE_FROM + round(title_n * per)
    line_from = title_to + 12
    return ((TITLE_FROM, title_to, title_n), (line_from, line_from + round(line_n * per), line_n))


def written_at(step):
    """Seconds into step when its text is all written (0 for a step without text)."""
    return writing(step)[1][1] / 60 if step in TEXTS else 0


def step_texts():
    """The title and the line of each step, shown during it, written letter by letter as it
    starts (D33), not over the pause menu."""
    made = []
    for step in TEXTS:
        for (part, y, size, alpha), (start, end, letters) in zip(
                (("title", SCREEN_H - 196, 50, 240), ("line", SCREEN_H - 100, 32, 215)),
                writing(step)):
            name = f"text_{step}_{part}"
            made += [
                entity(name, SCREEN_W / 2, y, {
                    "tag.Tag": {"tag": name},
                    "text2d.Text": {"string": f"tutorial.{step}.{part}", "font": "font",
                                    "size": size, "pivot_x": 0.5, "pivot_y": 0.5,
                                    "screen": True, "alpha": alpha, "letters": 0,
                                    "in_pause": False},
                    "phase.ShowIn": {"phases": [step]},
                    "transform2d.Hidden": {}}),
                # Written at the pace of the French text; a longer one (another language)
                # shows its last letters at once.
                track(f"{name}_writes", name, "text2d.Text.letters",
                      [(0, 0), (start, 0), (end, letters + 0.5), (end + 1, 1000)],
                      start=BEGINS[step], smooth=False),
            ]
    return made


def watch(name, step, source, field, action, low=None, high=None, inside=False):
    """Raises action when the number field of the tagged entity comes into [low, high], only
    during step (it is not watched in the other steps)."""
    rule = {"source": source, "own": False, "field": field, "action": action}
    if low is not None:
        rule["min"] = low
    if high is not None:
        rule["max"] = high
    if inside:
        # Already in the range when the step starts: it must leave it and come back.
        rule["inside"] = True
    return {"name": name, "components": {"rules.Watch": rule,
                                         "phase.ActiveIn": {"phases": [step]},
                                         "transform2d.Disabled": {}}}


def tagged(made, tag):
    """The entity made, answering to tag (a tag.Tag)."""
    made["components"]["tag.Tag"] = {"tag": tag}
    return made


def on(name, action, source, field, value, add=False):
    made = {"name": name, "components": {"rules.OnAction": {
        "action": action, "source": source, "field": field, "value": value}}}
    if add:
        made["components"]["rules.OnAction"]["add"] = True
    return made


def at(step, after, action):
    """Raises action that many seconds into step (a moment of a demonstration)."""
    return entity(f"at_{step}_{action}", 0, 0, {"tween2d.Track": {
        "field": "transform2d.Position.x", "keys": 2, "t0": 0, "v0": 0, "t1": seconds(after),
        "v1": 1, "start": BEGINS[step], "end_action": action}})


# The camera close (D18) from the first word of the tutorial to the end of the jump: he is in the
# middle of the screen, what is shown around him.
CLOSE_RUN = ("entity_show", "jump")
AWAKE_ZOOM = ZOOM * 1.7  # the camera close to him
# The first time he does it, light gathers into the part of his body that does it: (name, step,
# watched tag, field, from, part followed, offset y, particles colour, additive).
AWAKENINGS = [
    ("black", "black", "black_hole", "attractor2d.Attractor.radius", 6, "hand_right", 0,
     (150, 160, 190), False),
    ("white", "white", "white_caster", "sketch2d.Sketch.radius", 6, "hand_left", 0,
     (240, 244, 255), True),
    ("harvest", "harvest", "harvest_bubble", "attractor2d.Attractor.radius", 20, "hero", -10,
     (230, 236, 250), True),
    ("walk", "walk", "hero", "transform2d.Velocity.x", 60, "hero", 40, (210, 220, 240), True),
    ("jump", "jump", "hero", "jump.Jumper.jumps", 1, "hero", -6, (210, 220, 240), True),
]
# The moments the demonstrations raise (D31), for the manifest's list of actions.
DEMO_ACTIONS = ["self_up", "self_down", "guard_up", "guard_down", "small_up", "big_up",
                "rocks_fall", "bridge_up", "wall_now", "fossil_again", "departure_done", "demo_fly_x",
                "demo_fly_y"]


def close_steps():
    """The camera close during CLOSE_RUN. Close, it also looks a little lower (he is in the
    middle of the screen, his feet above the texts) and follows him exactly (no dead zone);
    going back, it comes back to where a camera at rest stays, at the edge of its dead zone (60
    above where it aims), then the dead zone comes back."""
    begins, ends = BEGINS[CLOSE_RUN[0]], ENDS[CLOSE_RUN[1]]
    return [
        track("comes_close", "camera", "camera2d.Camera.zoom", [(0, ZOOM), (50, AWAKE_ZOOM)],
              start=begins),
        track("looks_down", "camera", "camera2d.CameraFollow.offset_y", [(0, -40), (50, 30)],
              start=begins),
        track("follows_close", "camera", "camera2d.CameraFollow.dead_y", [(0, 0), (1, 0)],
              start=begins),
        track("goes_back", "camera", "camera2d.Camera.zoom", [(0, AWAKE_ZOOM), (60, ZOOM)],
              start=ends),
        track("looks_back", "camera", "camera2d.CameraFollow.offset_y",
              [(0, 30), (60, -40 - 60), (150, -40 - 60), (151, -40)], start=ends),
        track("follows_back", "camera", "camera2d.CameraFollow.dead_y",
              [(0, 0), (150, 0), (151, 60)], start=ends),
    ]


# His middle, standing on the landing (not HERO_Y: that is the grid his pictures are drawn on).
STAND_Y = GROUND_Y - HERO_H / 2


def demo_barrier(name, x, y, radius=None, end=None):
    """A barrier the story raises and takes down (not one of the player's)."""
    shape = {"radius": radius} if radius else {"round": False, "end_x": end[0], "end_y": end[1]}
    return entity(name, x, y, {"tag.Tag": {"tag": name},
                               **barrier_parts(dict({"thickness": 14}, **shape))})


def raised(name, up, down):
    """The barrier name goes up on the action up, down on the action down."""
    return [on(f"{name}_up", up, name, "collision2d.Shape.on", 1),
            on(f"{name}_down", down, name, "collision2d.Shape.on", 0)]


def half_glow(name, part, colour, additive):
    """A glow on one half of him (a hand), shown by the demonstrations."""
    return entity(name, 0, 0, {
        "tag.Tag": {"tag": name},
        "follow2d.Follow": {"target": part, "stiffness": 1},
        "sprite2d.Sprite": {"atlas": "glow", "width": 90, "height": 90, "alpha": 0,
                            "additive": additive, "unlit": True, "layer": LAYERS["hero"] + 4,
                            "red": colour[0], "green": colour[1], "blue": colour[2]}})


def glows(name, step, start, end):
    """The glow name shown from start to end seconds into step."""
    return track(f"{name}_{step}", name, "sprite2d.Sprite.alpha",
                 [(seconds(start), 0), (seconds(start) + 20, 230), (seconds(end) - 20, 230),
                  (seconds(end), 0)], start=BEGINS[step])


def inventory_shown(step):
    """The two reserves shown over him (the inventory's bubbles) during step."""
    return [on(f"inventory_{step}", BEGINS[step], "inventory", "toggle.Toggle.on", 1),
            on(f"inventory_{step}_off", ENDS[step], "inventory", "toggle.Toggle.on", 0)]


def hole_entity(name, x, y, phase, grow, max_radius, pulls, extra=None):
    """A black hole of the demonstrations, at work during its step."""
    made = entity(name, x, y, dict({
        "tag.Tag": {"tag": name},
        "transform2d.Disabled": {}, "phase.ActiveIn": {"phases": [phase]},
        "attractor2d.Attractor": {"start_radius": 6, "grow": grow, "max_radius": max_radius,
                                  "shrink": 160, "pull": 1500, "pulls": pulls, "inner": HEART},
        "light2d.Light": {"radius": 140, "red": 190, "green": 210, "blue": 255,
                          "intensity": 0.6},
        "particles2d.Emitter": dict(VORTEX_EMITTER, pull=1800, swirl=520, rate=40),
        "sprite2d.Sprite": {"atlas": "black_hole", "width": 2, "height": 2,
                            "layer": LAYERS["hero"] + 5, "unlit": True},
        "transform2d.Scale": {"factor": 0}, "transform2d.Rotation": {}, **HOLE_LOOP},
        **(extra or {})))
    return [made,
            bind(f"{name}_shows", name, "attractor2d.Attractor.radius",
                 "transform2d.Scale.factor", 0, 5000, 0, 5000, 1, onto=name),
            spin(f"{name}_turns", name, 150)]


def demonstrations():
    """What the game does by itself (D31): his two halves and what they do, a black hole that
    swallows debris, one that grows and wears matter, a bubble and a wall, two barriers and their
    cost, a bubble that shelters him from falling rocks, a harvest, his reserves, a few steps, a
    jump, the two hands on the obstacles."""
    made = [half_glow("black_half", "hand_right", (170, 185, 220), False),
            half_glow("white_half", "hand_left", (240, 244, 255), True)]
    # His black half; a small black hole by him.
    made += [
        glows("black_half", "entity_black", 0.2, 2.2),
        entity("demo_spark", LANDING_X + 110, STAND_Y - 30, {
            "tag.Tag": {"tag": "demo_spark"},
            "sprite2d.Sprite": {"atlas": "black_hole", "width": 2, "height": 2,
                                "layer": LAYERS["hero"] + 5, "unlit": True},
            "transform2d.Scale": {"factor": 0}, "transform2d.Rotation": {}, **HOLE_LOOP}),
        spin("demo_spark_turns", "demo_spark", 150),
        track("demo_spark_comes", "demo_spark", "transform2d.Scale.factor",
              [(0, 0), (seconds(1.6), 0), (seconds(2.2), 16), (seconds(4.6), 16),
               (seconds(5.3), 0)], start=BEGINS["entity_black"]),
    ]
    # His white half; a bubble round him, then round a rock.
    made += [
        glows("white_half", "entity_white", 0.2, 1.6),
        demo_barrier("demo_self", LANDING_X, STAND_Y, radius=66),
        demo_barrier("demo_guard", 470, GROUND_Y - 14, radius=32),
        # Each barrier stays up nearly two seconds (D33).
        at("entity_white", 1.0, "self_up"), at("entity_white", 2.9, "self_down"),
        at("entity_white", 3.2, "guard_up"), at("entity_white", 5.1, "guard_down"),
        on("self_up", "self_up", "demo_self", "collision2d.Shape.on", 1),
        on("self_down", "self_down", "demo_self", "collision2d.Shape.on", 0),
        on("guard_up", "guard_up", "demo_guard", "collision2d.Shape.on", 1),
        on("guard_down", "guard_down", "demo_guard", "collision2d.Shape.on", 0),
    ]
    # A black hole swallows a few things.
    made += hole_entity("demo_black", 920, GROUND_Y - 34, "black_show", 30, 60, ["rock"])
    # One held: it grows, and wears matter as it grows (seen in his reserves).
    made += hole_entity("demo_charge", LANDING_X + 150, STAND_Y - 40, "black_charge", 21, 90, [],
                        {"reserve.Drain": {"kind": "matter",
                                           "field": "attractor2d.Attractor.radius",
                                           "per_unit": 0.06}})
    made += inventory_shown("black_charge")
    # A bubble, then a wall.
    made += [demo_barrier("demo_bubble", LANDING_X + 160, GROUND_Y - 130, radius=46),
             demo_barrier("demo_wall", LANDING_X + 280, GROUND_Y - 70,
                          end=(LANDING_X + 400, GROUND_Y - 150)),
             at("white_show", 2.0, "wall_now")]
    made += raised("demo_bubble", BEGINS["white_show"], ENDS["white_show"])
    made += raised("demo_wall", "wall_now", ENDS["white_show"])
    # Two barriers, a small and a big one, and what each costs (seen in his reserves).
    made += [demo_barrier("demo_small", LANDING_X + 120, GROUND_Y - 90, radius=28),
             demo_barrier("demo_big", LANDING_X + 260, GROUND_Y - 120, radius=95),
             at("white_cost", 0.3, "small_up"), at("white_cost", 2.0, "big_up"),
             on("small_costs", "small_up", "carbon", "reserve.Reserve.amount", -9, add=True),
             on("big_costs", "big_up", "carbon", "reserve.Reserve.amount", -30, add=True)]
    made += raised("demo_small", "small_up", ENDS["white_cost"])
    made += raised("demo_big", "big_up", ENDS["white_cost"])
    made += inventory_shown("white_cost")
    # Sheltered: a bubble round him, rocks fall on it and stay out.
    made += [at("white_protect_show", 0.3, "self_up"),
             at("white_protect_show", 1.0, "rocks_fall"),
             on("self_down_after", ENDS["white_protect_show"], "demo_self",
                "collision2d.Shape.on", 0)]
    for index, dx in enumerate((-30, 10, 45)):
        name = f"falling_{index + 1}"
        rock = rock_entity(name, LANDING_X + dx, GROUND_Y - 460 - 70 * index, amount=10)
        rock["components"]["gravity2d.Gravity"]["y"] = 0
        rock["components"]["sprite2d.Sprite"]["alpha"] = 0  # unseen until they fall (D32)
        rock["components"]["tag.Tag"] = {"tag": name}
        made += [rock, on(f"{name}_falls", "rocks_fall", name, "gravity2d.Gravity.y", 1800),
                 on(f"{name}_shows", "rocks_fall", name, "sprite2d.Sprite.alpha", 255)]
    # The harvest: both hands, then the bubble that swallows a fossil.
    made += [
        glows("black_half", "harvest_show", 0.2, 1.4),
        glows("white_half", "harvest_show", 0.2, 1.4),
        entity("demo_harvest", 330, GROUND_Y - 12, {
            "tag.Tag": {"tag": "demo_harvest"},
            "transform2d.Disabled": {}, "phase.ActiveIn": {"phases": ["harvest_show"]},
            "attractor2d.Attractor": {"start_radius": 10, "grow": 25, "max_radius": 50,
                                      "shrink": 200, "pull": 300, "pulls": ["rock"],
                                      "inner": 1},
            "terrain2d.Digger": {"radius": 0, "layers": ["ground"]},
            "sprite2d.Sprite": {"atlas": "harvest", "width": 2, "height": 2,
                                "layer": LAYERS["hero"] + 5, "unlit": True},
            "transform2d.Scale": {"factor": 0}}),
        bind("demo_harvest_shows", "demo_harvest", "attractor2d.Attractor.radius",
             "transform2d.Scale.factor", 0, 5000, 0, 5000, 1, onto="demo_harvest"),
        bind("demo_harvest_digs", "demo_harvest", "attractor2d.Attractor.heart",
             "terrain2d.Digger.radius", 0, 5000, 0, 5000, 1, onto="demo_harvest"),
        # No fossil harvested yet after a while: a new one comes down by him.
        entity("fossil_source", LANDING_X - 150, GROUND_Y - 80, {
            "spawner2d.Shooter": {"prefab": "fossil", "action": "fossil_again"}}),
        entity("fossil_first", LANDING_X - 150, GROUND_Y - 80, {
            "spawner2d.Shooter": {"prefab": "fossil", "action": BEGINS["harvest"]}}),
    ]
    # His reserves, and the hands they feed.
    made += inventory_shown("inventory")
    made += [glows("black_half", "inventory", 1.0, 3.6),
             glows("white_half", "inventory", 1.0, 3.6)]
    # Walking: he walks a little by himself; jumping: he charges, then lets go.
    made += [
        {"name": "demo_walks", "components": {"rules.Press": {
            "start": BEGINS["walk_show"], "action": "demo_walk", "value": 1, "delay": 10,
            "ticks": seconds(2.8)}}},
        {"name": "demo_jumps", "components": {"rules.Press": {
            "start": BEGINS["jump_show"], "action": "demo_jump", "value": 1, "delay": 20,
            "ticks": 55}}},
        # The jump shown in slow motion (D22): the hole at its biggest, then the leap it gives,
        # slowly enough to see that the hole throws him; then the world goes at its speed again.
        entity("world_speed", 0, 0, {"tag.Tag": {"tag": "world_speed"},
                                     "transform2d.WorldSpeed": {"factor": 1}}),
        track("demo_jump_slows", "world_speed", "transform2d.WorldSpeed.factor",
              [(0, 1), (52, 1), (70, 0.25), (155, 0.25), (180, 1)],
              start=BEGINS["jump_show"]),
    ]
    # The two hands on the obstacles: the camera looks ahead; a black hole digs into the pillar,
    # a wall of white goes over the chasm.
    made += [
        track("looks_ahead", "camera", "camera2d.CameraFollow.offset_x",
              [(0, 0), (45, 480), (seconds(4.5) - 45, 480), (seconds(4.5), 0)],
              start=BEGINS["obstacles"]),
        at("obstacles", 1.5, "bridge_up"),
        demo_barrier("demo_bridge", CHASM[0] - 10, GROUND_Y + 6,
                     end=(CHASM[1] + 10, GROUND_Y + 6)),
    ]
    made += hole_entity("demo_dig", PILLAR[0] - PILLAR[1] / 2 - 10, GROUND_Y - 60, "obstacles",
                        30, 26, ["rock"], {"terrain2d.Digger": {"radius": 0,
                                                                 "layers": ["ground"]}})
    made += [bind("demo_dig_digs", "demo_dig", "attractor2d.Attractor.heart",
                  "terrain2d.Digger.radius", 0, 5000, 0, 5000, 1, onto="demo_dig")]
    made += raised("demo_bridge", "bridge_up", ENDS["obstacles"])
    return made


def awakenings():
    """The first time he uses a power, harvests, walks or jumps, light gathers, turning, into the
    part of his body that does it (the black hand, the white hand, the body, the feet), which
    glows (D16, D18)."""
    made = close_steps()
    for name, step, source, field, low, part, offset_y, colour, additive in AWAKENINGS:
        action = f"awakens_{name}"
        made.append({"name": f"{name}_awakens", "components": {
            "rules.Watch": {"source": source, "own": False, "field": field, "min": low,
                            "action": action, "once": True},
            "phase.ActiveIn": {"phases": [step]},
            "transform2d.Disabled": {}}})
        gather = f"{name}_gathers"
        made.append(entity(gather, 0, 0, {
            "tag.Tag": {"tag": gather},
            "follow2d.Follow": {"target": part, "offset_y": offset_y, "stiffness": 1},
            "particles2d.Emitter": {
                "rate": 0, "lifetime": 0.9, "speed": 10, "spread": 360, "pull": 900,
                "swirl": 380, "drag": 1.2, "size": 3.5, "end_size": 1.2, "red": colour[0],
                "green": colour[1], "blue": colour[2], "alpha": 235, "fade": True,
                "additive": additive, "unlit": True, "layer": LAYERS["hero"] + 4,
                "area_width": 150, "area_height": 150, "max": 260}}))
        made.append(track(f"{name}_gathers_light", gather, "particles2d.Emitter.rate",
                          [(0, 0), (20, 240), (120, 240), (150, 0)], start=action))
        shine = f"{name}_shines"
        made.append(entity(shine, 0, 0, {
            "tag.Tag": {"tag": shine},
            "follow2d.Follow": {"target": part, "offset_y": offset_y, "stiffness": 1},
            "sprite2d.Sprite": {"atlas": "glow", "width": 70, "height": 70, "alpha": 0,
                                "additive": True, "unlit": True,
                                "layer": LAYERS["hero"] + 4}}))
        made.append(track(f"{name}_shines_out", shine, "sprite2d.Sprite.alpha",
                          [(0, 0), (90, 0), (120, 230), (160, 120), (210, 0)], start=action))
    return made


CONTINUE_AFTER = 1.5  # seconds the praise is shown before the next step (D32, D33)
# The tests and the step each one is (their watches raise "<step>_ok").
TESTS = [step for step, kind, *_ in TUTORIAL if kind == "test" and step != "departure"]
# A test done, what is still going on must end before the praise (D33): (tag, field, at most)
# the watched number falls to; "<step>_finished" then.
FINISH = {
    "black": ("hand_right", "loadout.Slot.acting", 0),  # the button let go
    "black_charge_test": ("hand_right", "loadout.Slot.acting", 0),
    "jump": ("hero", "jump.Jumper.since_ground", 0.05),  # back on the ground
}
PRAISES = ["Très bien !", "Super !", "Exactement !", "Parfait !", "Bravo !"]
PRAISES_EN = ["Very good!", "Great!", "Exactly!", "Perfect!", "Well done!"]
PACE_ACTIONS = ["continue"] + [f"{step}_ready" for step, kind, *_ in TUTORIAL
                               if kind == "demo"] + [f"{step}_ok" for step in TESTS] + [
                                   f"{step}_finished" for step in FINISH]


def finished(step):
    """The action raised once the test step is done and over."""
    return f"{step}_finished" if step in FINISH else f"{step}_ok"


def ready_at(step, shown):
    """Seconds into a demonstration before it may be passed: its text written, and what it
    shows (D33)."""
    return max(shown, written_at(step))


def pacing():
    """The pace of the steps (D32, D33). A demonstration goes on until the player presses any
    key or button (continue), once its text is written and what it shows is over: "Passer"
    says so; pressed before, nothing. During a demonstration the hands do nothing (a click
    goes on, it makes no black hole nor barrier). A test done and over (FINISH), a praise is
    shown, and the next step comes a moment after (CONTINUE_AFTER)."""
    made = [
        entity("continue_hint", SCREEN_W - 48, SCREEN_H - 40, {
            "tag.Tag": {"tag": "continue_hint"},
            "text2d.Text": {"string": "tutorial.continue", "font": "font", "size": 28,
                            "pivot_x": 1, "pivot_y": 0.5, "screen": True, "alpha": 0,
                            "in_pause": False}}),
        # Counts the seconds since a test was done; far back while none is.
        entity("settle", HOLD_OFF, 0, {"tag.Tag": {"tag": "settle"},
                                       "transform2d.Velocity": {"x": 1}}),
    ]
    hands = (("hand_left", "hand_left"), ("hand_right", "hand_right"))
    for index, (step, kind, shown, _) in enumerate(TUTORIAL):
        if kind == "demo":
            passes = f"{step}_continues"
            made += [
                on(f"{step}_clock", BEGINS[step], "clock", "transform2d.Position.x", 0),
                watch(f"{step}_demo_watch", step, "clock", "transform2d.Position.x",
                      f"{step}_ready", ready_at(step, shown), inside=True),
                on(f"{step}_hint", f"{step}_ready", "continue_hint", "text2d.Text.alpha", 210),
                # continue passes it once ready (before, it does nothing).
                tagged({"name": passes, "components": {
                    "rules.Press": {"start": "locked", "action": ENDS[step], "ticks": 1},
                    "phase.ActiveIn": {"phases": [step]}, "transform2d.Disabled": {}}}, passes),
                on(f"{step}_passable", f"{step}_ready", passes, "rules.Press.start",
                   ACTIONS.index("continue")),
            ]
            made += [on(f"{step}_{hand}_rests", BEGINS[step], hand, "loadout.Slot.trigger",
                        ACTIONS.index("locked")) for hand, _ in hands]
        if kind == "test":
            # The click that passed the demonstration may still be held: the hand waits for it
            # to be let go (no barrier, no black hole from it, D33).
            made += [on(f"{step}_{hand}_works", BEGINS[step], hand, "loadout.Slot.trigger",
                        ACTIONS.index(trigger)) for hand, trigger in hands]
            made += [on(f"{step}_{hand}_waits", BEGINS[step], hand, "loadout.Slot.waiting", 1)
                     for hand, _ in hands]
        if step in FINISH:
            source, field, most = FINISH[step]
            over = f"{step}_over"
            made += [tagged(watch(over, step, source, field, f"{step}_finished", high=-1), over),
                     on(f"{step}_watched", f"{step}_ok", over, "rules.Watch.max", most)]
        if step in TESTS:
            praise = f"praise_{step}"
            made += [
                entity(praise, SCREEN_W / 2, SCREEN_H - 300, {
                    "tag.Tag": {"tag": praise},
                    "text2d.Text": {"string": f"tutorial.praise.{index % len(PRAISES)}",
                                    "font": "font", "size": 54, "pivot_x": 0.5,
                                    "pivot_y": 0.5, "screen": True, "alpha": 0,
                                    "red": 255, "green": 236, "blue": 190, "in_pause": False},
                    "transform2d.Scale": {"factor": 1},
                    "phase.ShowIn": {"phases": [step]}, "transform2d.Hidden": {}}),
                on(f"{praise}_shows", finished(step), praise, "text2d.Text.alpha", 240),
                track(f"{praise}_pops", praise, "transform2d.Scale.factor",
                      [(0, 0.6), (10, 1.12), (20, 1)], start=finished(step)),
                on(f"{step}_settles", finished(step), "settle", "transform2d.Position.x", 0),
                watch(f"{step}_settled", step, "settle", "transform2d.Position.x", ENDS[step],
                      CONTINUE_AFTER),
            ]
        if kind == "demo":
            made.append(on(f"{step}_hint_off", ENDS[step], "continue_hint",
                           "text2d.Text.alpha", 0))
        if step in ENDS:
            if step in TESTS:
                made.append(on(f"{step}_unsettles", ENDS[step], "settle",
                               "transform2d.Position.x", HOLD_OFF))
    return made


def story(fall=0):
    """The steps of the tutorial (module phase), what ends each one (the clock, for a
    demonstration; rules.Watch, for a test) and what each one gives (rules.OnAction)."""
    made = [entity("story", 0, 0, {"tag.Tag": {"tag": "story"},
                                   "phase.Phase": {"current": "landing"}}),
            entity("clock", 0, 0, {"tag.Tag": {"tag": "clock"},
                                   "transform2d.Velocity": {"x": 1}})]
    for index, step in enumerate(STEPS[:-1]):
        made.append({"name": f"after_{step}", "components": {"phase.Transition": {
            "action": ENDS[step], "from": [step], "from_any": False, "to": STEPS[index + 1]}}})
    made += pacing()
    made += [
        # The landing: he wakes, a moment, then he is shown (D4: he does not move yet).
        entity("landing_timer", 0, 0, {"tween2d.Tween": {
            "field": "transform2d.Position.x", "from": 0, "to": 1, "ticks": 170 + fall,
            "use_action": True, "action": "landing_done"}}),
        on("gives_black", "black_show_done", "kit", "loadout.Kit.unlocked", 1),
        # The black swallows two rocks.
        watch("black_watch", "black", "black_hole", "attractor2d.Attractor.swallowed",
              "black_ok", 2),
        # ... and grows held, nearly as big as it gets.
        watch("black_charge_watch", "black_charge_test", "black_hole",
              "attractor2d.Attractor.radius", "black_charge_test_ok", 80),
        on("gives_white", "white_show_done", "kit", "loadout.Kit.unlocked", 3),
        # The white raises a bubble, then a wall (two barriers).
        watch("white_watch", "white", "white_caster", "sketch2d.Sketch.placed", "white_ok",
              2),
        # A bubble round him, three seconds inside.
        watch("protect_watch", "white_protect", "barrier", "area2d.Area.held",
              "white_protect_ok", 3),
        on("gives_harvest", "harvest_show_done", "harvest_key", "loadout.Shortcut.action",
           ACTIONS.index("harvest")),
        on("gives_harvest_hands", "harvest_show_done", "harvest_combo",
           "loadout.Combo.by_triggers", 1),
        # A fossil harvested whole (its carbon comes in as the harvest ends); none for a while: a
        # new one comes.
        watch("harvest_watch", "harvest", "carbon", "reserve.Reserve.gained", "harvest_ok",
              15),
        on("harvest_clock", BEGINS["harvest"], "clock", "transform2d.Position.x", 0),
        watch("fossil_watch", "harvest", "clock", "transform2d.Position.x", "fossil_again",
              FOSSIL_AGAIN, inside=True),
        on("fossil_clock", "fossil_again", "clock", "transform2d.Position.x", 0),
        # Walking, and jumping at once (a hole dug in front of him must not trap him); the jump
        # is the game's again while it is shown.
        on("learns_walking", ENDS["walk_show"], "hero", "action_control.Controlled.action_x",
           ACTIONS.index("move_x")),
        on("learns_jumping", ENDS["walk_show"], "hero", "jump.Jumper.action",
           ACTIONS.index("jump")),
        on("shows_jumping", BEGINS["jump_show"], "hero", "jump.Jumper.action",
           ACTIONS.index("demo_jump")),
        on("jumps_again", ENDS["jump_show"], "hero", "jump.Jumper.action",
           ACTIONS.index("jump")),
        watch("walk_watch", "walk", "hero", "transform2d.Position.x", "walk_ok", WALK_TO),
        watch("jump_watch", "jump", "hero", "transform2d.Position.x", "jump_ok",
              LEDGE[0] + 60),
        # The obstacles: past the chasm.
        watch("obstacles_watch", "obstacles_test", "hero", "transform2d.Position.x",
              "obstacles_test_ok", CHASM[1] + 60),
        # From now on the reserves can run out.
        on("matter_unguarded", "obstacles_test_done", "matter", "reserve.Reserve.floor", 0),
        on("carbon_unguarded", "obstacles_test_done", "carbon", "reserve.Reserve.floor", 0),
        # The carbon runs low, the edges darken, the white goes out; then he gathers it back
        # above half.
        # The barriers cost three times more (Martin, 2 December 2026): the shown ones and his
        # own tests have used most of his carbon; it is given back before the shelter's test.
        on("carbon_for_shelter", BEGINS["white_protect_show"], "carbon",
           "reserve.Reserve.amount", 75),
        on("white_falls", BEGINS["lack_white"], "carbon", "reserve.Reserve.amount", 45),
        on("white_drains", BEGINS["lack_white"], "carbon", "reserve.Reserve.drain", 4),
        on("white_out", BEGINS["lack_white"], "kit", "loadout.Kit.unlocked", 1),
        on("white_slows", ENDS["lack_white"], "carbon", "reserve.Reserve.drain", 1.2),
        on("white_back", ENDS["lack_white"], "kit", "loadout.Kit.unlocked", 3),
        watch("white_watch_back", "lack_white_test", "carbon", "reserve.Reserve.amount",
              "lack_white_test_ok", 50, inside=True),
        on("white_steadies", "lack_white_test_done", "carbon", "reserve.Reserve.drain",
           LIFE_DRAIN),
        # Then the matter.
        on("black_falls", BEGINS["lack_black"], "matter", "reserve.Reserve.amount", 45),
        on("black_drains", BEGINS["lack_black"], "matter", "reserve.Reserve.drain", 4),
        on("black_out", BEGINS["lack_black"], "kit", "loadout.Kit.unlocked", 2),
        on("black_slows", ENDS["lack_black"], "matter", "reserve.Reserve.drain", 1.2),
        on("black_back", ENDS["lack_black"], "kit", "loadout.Kit.unlocked", 3),
        watch("black_watch_back", "lack_black_test", "matter", "reserve.Reserve.amount",
              "lack_black_test_ok", 50, inside=True),
        on("black_steadies", "lack_black_test_done", "matter", "reserve.Reserve.drain",
           LIFE_DRAIN),
        # Death, on purpose: the matter runs out in four seconds whatever he does, he can no
        # longer move, everything goes white, and he comes back.
        on("death_starts", BEGINS["death"], "matter", "reserve.Reserve.amount", 30),
        entity("death_drain", 0, 0, {
            "reserve.Drain": {"kind": "matter", "per_second": 7.5},
            "phase.ActiveIn": {"phases": ["death"]}, "transform2d.Disabled": {}}),
        # Without carbon, it would have been black: shown a moment; then his reserves back.
        cover("carbon_glimpse", 0, (0, 0, 0)),
        track("carbon_glimpse_shows", "carbon_glimpse", "sprite2d.Sprite.alpha",
              [(0, 0), (30, 0), (70, 225), (140, 225), (190, 0)], start=BEGINS["after_death"]),
        watch("refill_watch", "after_death", "clock", "transform2d.Position.x", "refill", 0.6,
              inside=True),
        on("matter_back", "refill", "matter", "reserve.Reserve.amount", 75),
        on("carbon_back", "refill", "carbon", "reserve.Reserve.amount", 75),
        # The departure: the jump held three seconds, its black hole as big as it gets over his
        # head; full, it slips out of his hands (no need to let go).
        # The jump is the same as before (D19): only the time it is held counts. Full, the clock
        # starts; let go, it is put far back; three seconds held in all, he goes.
        entity("hold", HOLD_OFF, 0, {"tag.Tag": {"tag": "hold"},
                                     "transform2d.Velocity": {"x": 1}}),
        watch("charge_full_watch", "departure", "hero", "jump.Jumper.charge", "charge_full",
              0.995),
        on("hold_starts", "charge_full", "hold", "transform2d.Position.x", 0),
        watch("charge_lost_watch", "departure", "hero", "jump.Jumper.charge", "charge_lost",
              high=0.5),
        on("hold_lost", "charge_lost", "hold", "transform2d.Position.x", HOLD_OFF),
        # Thrown up out of the atmosphere (above the top of the planet's ground): gone. Not
        # high enough, or stopped by what is over his head, he falls back: to be done again.
        watch("departure_watch", "departure", "hero", "transform2d.Position.y",
              "departure_done", high=LEAVING_Y),
        # In orbit, the platform reached.
        watch("platform_watch", "orbit_test", "platform", "collision2d.Contacts.count",
              "orbit_test_ok", 1),
    ]
    return made + step_texts()


def tutorial(arrival=False):
    """The planet of the tutorial, from left to right: the landing on hard rock, the path, the
    pit and the ledge, the basin, the far edge. Its ground goes deep: what
    is dug opens the way down, and the camera follows. With arrival, he starts high in its sky,
    as the opening leaves him (the same picture: no cut), and falls to the ground."""
    bottom = GROUND_Y + TUTORIAL_DEPTH
    height = bottom - TUTORIAL_TOP
    ground = terrain_entity("ground", 0, TUTORIAL_TOP, TUTORIAL_W, height, GROUND_Y,
                            {**TERRAIN_RELIEF, "climb": 20})
    # The back wall of the ground, as deep as the inside's pictures start: the same relief, never
    # dug, nothing stands on it. What is dug near the surface shows it, not the far planes.
    back = terrain_entity("ground_back", 0, TUTORIAL_TOP, TUTORIAL_W,
                          GROUND_Y + CAVE_TOP + 160 - TUTORIAL_TOP, GROUND_Y,
                          {**TERRAIN_RELIEF, "layer": ["back"]})
    # Nothing stands on it: no smoothing to keep for collisions (D32).
    back["components"]["terrain2d.Terrain"].update({"smooth": 0, "stick": False, "crumble": 0})
    back["components"]["terrain2d.Look"].update({
        "layer": LAYERS["ground"] - 6, "pixels": 3, "red": 40, "green": 40, "blue": 45,
        "top_red": 50, "top_green": 50, "top_blue": 56, "lip": 4, "grain": 0.18, "smooth": 3})
    # Once the planet is far below, out of sight, it is gone (D19).
    for made in (ground, back):
        made["components"]["bounds2d.OutOfView"] = {"side_x": 0, "side_y": 1, "margin": 600,
                                                    "despawn": True}
    rock_w = LANDING_ROCK[1] - LANDING_ROCK[0]
    shapes = relief_shapes(GROUND_Y) + [
        # Walls at both ends, up to the top of the grid.
        shape("wall_left", 8, (TUTORIAL_TOP + bottom) / 2, 16, height, True, hard=True),
        shape("wall_right", TUTORIAL_W - 8, (TUTORIAL_TOP + bottom) / 2, 16, height, True,
              hard=True),
        shape("bedrock", TUTORIAL_W / 2, bottom - 32, TUTORIAL_W, 64, True, hard=True),
        # The landing has the bumps of the ground (D32), on hard rock a little under it.
        shape("landing_rock", (LANDING_ROCK[0] + LANDING_ROCK[1]) / 2, GROUND_Y + 220, rock_w,
              400, True, hard=True),
        # The pit, then the ledge.
        shape("pit", (GAP[0] + GAP[1]) / 2, GROUND_Y + 90, GAP[1] - GAP[0], 180, False),
        shape("ledge", (LEDGE[0] + LEDGE[1]) / 2, GROUND_Y - LEDGE[2] / 2 - 4,
              LEDGE[1] - LEDGE[0], LEDGE[2] + 8, True),
        # The basin.
        shape("basin", (BASIN[0] + BASIN[1]) / 2, GROUND_Y + BASIN[2] / 2 - 8,
              BASIN[1] - BASIN[0], BASIN[2] + 16, False),
        # The obstacles (D19): a pillar of earth up to the top of the sky (dig through it), then
        # a chasm too wide to jump, not too deep to climb out of (a wall of white across it).
        shape("pillar", PILLAR[0], (TUTORIAL_TOP + GROUND_Y) / 2, PILLAR[1],
              GROUND_Y - TUTORIAL_TOP, True),
        shape("chasm", (CHASM[0] + CHASM[1]) / 2, GROUND_Y + CHASM[2] / 2 - 8,
              CHASM[1] - CHASM[0], CHASM[2] + 16, False),
    ]
    basin_floor = GROUND_Y + BASIN[2]
    things = [rock_entity(f"rock_{name}", x, GROUND_Y - 11)
              for name, x in (("a", 700), ("b", 760), ("c", 470), ("d", 830))]
    things += [fossil_entity(f"fossil_{name}", x, GROUND_Y - 11)
               for name, x in (("a", 420), ("b", 530))]
    # What the demonstrations use, worth nothing: a rock for the black, a fossil for the harvest.
    things += [rock_entity("rock_demo", 920, GROUND_Y - 11, amount=0),
               rock_entity("debris_1", 950, GROUND_Y - 11, amount=0),
               rock_entity("debris_2", 895, GROUND_Y - 11, amount=0),
               fossil_entity("fossil_demo", 330, GROUND_Y - 11, amount=0)]
    for index, x in enumerate((3850, 4000, 4150, 4300)):
        things.append(fossil_entity(f"fossil_{index + 1}", x, basin_floor - 11))
    for index, x in enumerate((4500, 4650, 4800, 4950)):
        things.append(rock_entity(f"rock_{index + 1}", x, basin_floor - 11))
    # In the ground, deeper and deeper: stones of matter and pockets of carbon crystals, seen in
    # the cut of the ground, found by digging (D19).
    things += buried(GROUND_Y, TUTORIAL_W)
    # Deposits of carbon all along: the white never lacks food for long.
    for index, (x, y) in enumerate(((1100, surface_at(1100)), (1500, surface_at(1500)),
                                    (2350, GROUND_Y - LEDGE[2]), (4250, basin_floor),
                                    (5400, surface_at(5400)), (6100, surface_at(6100)))):
        things += deposit(f"deposit_{index + 1}", x, y)
    # Early on the reserves cannot fall below a quarter: nothing to lose before learning.
    planes = scenery(GROUND_Y)
    alphas = {item["name"]: item["components"]["sprite2d.Sprite"].get("alpha", 255)
              for item in planes if item["name"] in FAR_PLANES}
    planes = far_planes(planes, arrival)
    return kept(arrival_sky_end(sky_entity(), arrival) + planes +
            [ground, back] + shapes +
            things +
            [falling_now(hero_entity(LANDING_X, ARRIVAL_Y if arrival else 220, locked=True,
                                     falling=ARRIVAL_VY if arrival else 0), arrival),
             camera(TUTORIAL_W, bottom, ARRIVAL_Y - ARRIVAL_CAMERA_DY if arrival else None,
                    stiffness=0.25 if arrival else 0.06)] +
            hero_clips() + hero_trail() + hands(harvest_by_hands=False) +
            powers(harvest_locked=True) +
            inventory() + jump_hole() +
            death(watch_story=True) + reserves(matter=80, carbon=80, floor=25) +
            story(ARRIVAL_FALL if arrival else 0) + landing(arrival) + awakenings() +
            demonstrations() + pause_menu() + departure() + to_space() +
            planes_go(planes, alphas) + keep_progress(resume=not arrival))


# Where F9 brings the player: the departure, the last step on the planet (D38).
SKIP_TO = "departure"


def keep_progress(resume):
    """The step reached is saved (phase.Keep), for Continue. Through Continue (resume), the
    tutorial goes again, one tick a step, the way to the step saved, under a black screen that
    then clears; F9 does the same up to the departure."""
    # F9 skips the tutorial (to test what comes after): the same walk, up to the departure.
    made = [entity("progress", 0, 0, {"phase.Keep": {"key": "progress", "resume": resume,
                                                     "skip": "skip_tutorial",
                                                     "skip_to": SKIP_TO}}),
            cover("skip_cover", 0, (0, 0, 0)),
            track("skip_clears", "skip_cover", "sprite2d.Sprite.alpha",
                  [(0, 255), (60, 255), (120, 0)], start="skip_tutorial")]
    if resume:
        made += [cover("resume_cover", 255, (0, 0, 0)),
                 track("resume_clears", "resume_cover", "sprite2d.Sprite.alpha",
                       [(0, 255), (75, 255), (150, 0)])]
    return made


def planes_go(planes, alphas):
    """Out of the atmosphere, the planes of the planet's surface fade out (D33): in space only
    the sky is left. (Played after what brings them in, so these win.)"""
    made = []
    for item in planes:
        if item["name"] in alphas:
            tag = item["components"].setdefault("tag.Tag", {"tag": item["name"]})["tag"]
            made.append(track(f"{item['name']}_goes", tag, "sprite2d.Sprite.alpha",
                              [(0, alphas[item["name"]]), (90, 0)], start="departure_done"))
    return made


FAR_PLANES = ["mountains", "mist_far", "mist_near", "ground_far", "hills_far",
              "hills_near", "inside_far"] + [f"{name}_skirt" for name, *_ in SKIRTED]


def far_planes(made, arrival):
    """With arrival, the planes of the planet's surface come out of the dark as he falls to it:
    high in its sky, there is only the sky (as the opening leaves him: no cut)."""
    if not arrival:
        return made
    for item in list(made):
        if item["name"] in FAR_PLANES:
            sprite = item["components"]["sprite2d.Sprite"]
            alpha = sprite.get("alpha", 255)
            sprite["alpha"] = 0
            item["components"].setdefault("tag.Tag", {"tag": item["name"]})
            tag = item["components"]["tag.Tag"]["tag"]
            made.append(track(f"{item['name']}_comes", tag, "sprite2d.Sprite.alpha",
                              [(20, 0), (ARRIVAL_FALL + 10, alpha)]))
    return made


def falling_now(hero, arrival):
    """With arrival, he is already falling, at the first frame of the fall's loop, where the
    opening leaves him (its last frame is the loop's last): no pose of rest in between."""
    if arrival:
        fall_first, fall_count = hero_frames("fall")
        fall_id = [name for name, _, _ in HERO_CLIPS].index("fall") + 1
        hero["components"]["sprite2d.Sprite"]["frame"] = fall_first
        hero["components"]["sprite2d.Animator"]["clip"] = fall_id
        hero["components"]["sprite2d.SpriteAnimation"] = {
            "first_frame": fall_first, "frame_count": fall_count, "ticks_per_frame": 1,
            "looping": True}
    return hero


def arrival_sky_end(made, arrival):
    """With arrival, the sky is bigger and still coming down as the opening leaves it; it stops
    as he lands (one motion with the opening's)."""
    if not arrival:
        # The tutorial taken up again (Continue, F9): the sky as the arrival leaves it.
        rest = sky_slide(SKY_SLIDE_TICKS[1])
        sky = next(item for item in made if item["name"] == "sky")
        sky["components"]["sprite2d.Sprite"].update(atlas="sky_big", width=VIEW_W * SKY_WIDE,
                                                    height=VIEW_H * SKY_TALL)
        sky["components"]["transform2d.Position"]["y"] = rest
        veil = next(item for item in made if item["name"] == "veil")
        veil["components"]["sprite2d.Sprite"].update(width=1600 * 1.6 * VEIL_BIG,
                                                     height=900 * 1.6 * VEIL_BIG)
        veil["components"]["transform2d.Position"]["y"] = rest
        return made
    sky = next(item for item in made if item["name"] == "sky")
    sky["components"]["sprite2d.Sprite"].update(atlas="sky_big", width=VIEW_W * SKY_WIDE,
                                                height=VIEW_H * SKY_TALL)
    # The opening's last frame showed it at OPENING_TICKS - 2: this one, one tick on; the
    # track's first key, the next.
    sky["components"]["transform2d.Position"]["y"] = sky_slide(OPENING_TICKS - 1)
    veil = next(item for item in made if item["name"] == "veil")
    veil["components"]["tag.Tag"] = {"tag": "veil"}
    veil["components"]["sprite2d.Sprite"].update(width=1600 * 1.6 * VEIL_BIG,
                                                 height=900 * 1.6 * VEIL_BIG)
    veil["components"]["transform2d.Position"]["y"] = sky_slide(OPENING_TICKS - 1)
    ticks = [0, 1, 30, 60, 85, ARRIVAL_DOWN]
    keys = [(tick, sky_slide(OPENING_TICKS + tick)) for tick in ticks]
    return made + [curve("sky_comes_down", "sky", "transform2d.Position.y", keys),
                   curve("veil_comes_down", "veil", "transform2d.Position.y", keys)]


def landing(arrival=False):
    """The start of the tutorial: out of the white of the opening (or, with arrival, from high
    in the sky, as the opening leaves him), he falls to the ground."""
    if arrival:
        # The camera keeps up with his fall, then is soft again.
        return [track("camera_keeps_up", "camera", "camera2d.CameraFollow.stiffness",
                      [(0, 0.25), (ARRIVAL_FALL + 20, 0.25), (ARRIVAL_FALL + 80, 0.06)])]
    return [
        cover("whitein", 255),
        track("whitein_fades", "whitein", "sprite2d.Sprite.alpha", [(0, 255), (80, 0)]),
    ]


LEAVING_Y = TUTORIAL_TOP - 300  # above the top of the ground: out of the atmosphere, he is gone
ORBIT_SPEED = 320  # ... down to this speed upwards: he is out of the pull, he drifts
VOYAGE_TICKS = 600  # the drift to the next planet (GDD: 5 to 10 seconds, no control)
SPACE_SPEED = 220  # his speed in space, moving by himself
SPACE_HOLE_AHEAD = 95  # the small black hole that pulls him in space: this far ahead of him
SPACE_HOLE_SIZE = 20  # ... and its radius
SPACE_HOLE_TURN = 240  # it goes round him where the arrows point, this many degrees a second
PLATFORM = (700, -420)  # the floating rock to reach (D31), from where he is shown how to fly
PLATFORM_SIZE = 240


def departure():
    """The end of the tutorial (D19 to D22): the jump held full, its black hole grown, throws
    him up out of the atmosphere; the planet's pull slows him down and bends his way; out of it,
    in orbit, he moves where he wants, a small black hole ahead of him (no planet ahead, D33).
    No cut scene, no other scene: the planet's ground is gone once out of sight."""
    # At the top: the texts of the last step stay at the bottom (D33).
    to_follow = entity("to_follow", SCREEN_W / 2, 150, {
        "tag.Tag": {"tag": "to_follow"},
        "text2d.Text": {"string": "tutorial.next", "font": "font", "size": 44, "pivot_x": 0.5,
                        "pivot_y": 0.5, "screen": True, "alpha": 0, "in_pause": False}})
    pull = entity("space_hole", 0, 0, {
        "tag.Tag": {"tag": "space_hole"},
        "sprite2d.Sprite": {"atlas": "black_hole", "width": 2, "height": 2,
                            "layer": LAYERS["hero"] + 5, "alpha": 0, "unlit": True},
        "transform2d.Scale": {"factor": 0}, "transform2d.Rotation": {},
        **HOLE_LOOP,
        # Ahead of him, the way he goes, always as far.
        "follow2d.Follow": {"target": "hero", "ahead": SPACE_HOLE_AHEAD, "stiffness": 1,
                            "way_x": ACTIONS.index("demo_fly_x"),
                            "way_y": ACTIONS.index("demo_fly_y"),
                            "way_turn": SPACE_HOLE_TURN}})
    platform = entity("platform", 0, 0, {
        "tag.Tag": {"tag": "platform"},
        "sprite2d.Sprite": {"atlas": "rock", "width": PLATFORM_SIZE, "height": PLATFORM_SIZE,
                            "layer": LAYERS["hero"] - 2, "alpha": 0},
        "light2d.Light": {"radius": 260, "red": 220, "green": 230, "blue": 245,
                          "intensity": 0.5},
        # Not solid: he reaches it, it does not stop him (only what touches it is counted).
        "collision2d.Collider": {"width": PLATFORM_SIZE * 0.8, "height": PLATFORM_SIZE * 0.6,
                                 "layer": ["rock"], "mask": ["hero"]},
        "collision2d.Contacts": {},
        "follow2d.Follow": {"target": "hero", "offset_x": PLATFORM[0], "offset_y": PLATFORM[1],
                            "stiffness": 1}})
    flights = [(1, 0), (0, -1), (-1, 0), (0, 1)]  # right, up, left, down
    shown = []
    for index, (way_x, way_y) in enumerate(flights):
        for axis, value in (("x", way_x), ("y", way_y)):
            if value:
                shown.append({"name": f"demo_flies_{index}", "components": {"rules.Press": {
                    "start": "in_orbit", "action": f"demo_fly_{axis}", "value": value,
                    "delay": 20 + 55 * index, "ticks": 50}}})
    return shown + [
        platform, to_follow, pull,
        # Out of the atmosphere: no control, his reserves kept (his powers stay, Martin, 30
        # November: the Black, the White and the harvest in flight too); the planet's pull slows
        # him down and bends his way.
        on("no_steering", "departure_done", "hero", "action_control.Controlled.horizontal", 0),
        on("no_jump", "departure_done", "hero", "jump.Jumper.action", ACTIONS.index("locked")),
        on("no_dust", "departure_done", "hero_dust", "particles2d.Emitter.max", 0),
        on("matter_kept", "departure_done", "matter", "reserve.Reserve.drain", 0),
        on("carbon_kept", "departure_done", "carbon", "reserve.Reserve.drain", 0),
        on("no_ash", "departure_done", "ash", "particles2d.Emitter.rate", 0),
        on("sky_opens", "departure_done", "camera", "camera2d.CameraFollow.bound_top", -100000),
        on("space_opens", "departure_done", "camera", "camera2d.CameraFollow.bound_right",
           100000),
        on("bent", "departure_done", "hero", "gravity2d.Gravity.x", 140),
        # Out of the atmosphere, then slowed down by the pull: in orbit. (Watched once out only:
        # he slows down too when he falls back.)
        tagged(watch("orbit_watch", "departure", "hero", "transform2d.Velocity.y", "in_orbit",
                     low=100000), "orbit_watch"),
        on("orbit_watched", "departure_done", "orbit_watch", "rules.Watch.min", -ORBIT_SPEED),
        # In orbit: nothing pulls him any more. He moves where he wants (D22): a small black hole
        # ahead of him, the way he goes, pulls him; slow to start, slow to stop.
        on("floats", "in_orbit", "hero", "gravity2d.Gravity.y", 0),
        # Nothing pulls him: he floats, or flies (D26).
        on("space_moves", "in_orbit", "hero", "sprite2d.Animator.set", 1),
        on("floats_x", "in_orbit", "hero", "gravity2d.Gravity.x", 0),
        on("steers_x", "in_orbit", "hero", "action_control.Controlled.horizontal", 1),
        on("steers_y", "in_orbit", "hero", "action_control.Controlled.vertical", 1),
        on("shown_x", "in_orbit", "hero", "action_control.Controlled.action_x",
           ACTIONS.index("demo_fly_x")),
        on("shown_y", "in_orbit", "hero", "action_control.Controlled.action_y",
           ACTIONS.index("demo_fly_y")),
        on("steers_x_now", ENDS["orbit"], "hero", "action_control.Controlled.action_x",
           ACTIONS.index("move_x")),
        on("steers_y_now", ENDS["orbit"], "hero", "action_control.Controlled.action_y",
           ACTIONS.index("move_y")),
        on("hole_way_x", ENDS["orbit"], "space_hole", "follow2d.Follow.way_x",
           ACTIONS.index("move_x")),
        on("hole_way_y", ENDS["orbit"], "space_hole", "follow2d.Follow.way_y",
           ACTIONS.index("move_y")),
        on("platform_stays", ENDS["orbit"], "platform", "follow2d.Follow.stiffness", 0),
        track("platform_shows", "platform", "sprite2d.Sprite.alpha", [(0, 0), (90, 255)],
              start="in_orbit"),
        on("space_speed", "in_orbit", "hero", "action_control.Controlled.speed", SPACE_SPEED),
        on("space_start", "in_orbit", "hero", "action_control.Controlled.acceleration", 260),
        on("space_stop", "in_orbit", "hero", "action_control.Controlled.braking", 70),
        bind("space_hole_grows", "space_hole", "follow2d.Follow.speed",
             "transform2d.Scale.factor", 20, SPACE_SPEED * 0.6, 0, SPACE_HOLE_SIZE, 1,
             onto="space_hole"),
        track("space_hole_shows", "space_hole", "sprite2d.Sprite.alpha", [(0, 0), (30, 255)],
              start="in_orbit"),
        spin("space_hole_turns", "space_hole", 120),
        track("voyage_zoom", "camera", "camera2d.Camera.zoom",
              [(0, ZOOM), (240, 0.72 * ZOOM), (300, 0.72 * ZOOM), (SPACE_ZOOM_AT, SPACE_ZOOM)],
              start="in_orbit"),
        # Flying learnt, the texts of the step go (no more "to be continued": space goes on).
        track("orbit_title_goes", "text_orbit_test_title", "text2d.Text.alpha",
              [(0, 240), (60, 0)], start=ENDS["orbit_test"]),
        track("orbit_line_goes", "text_orbit_test_line", "text2d.Text.alpha",
              [(0, 215), (60, 0)], start=ENDS["orbit_test"]),
        track("orbit_praise_goes", "praise_orbit_test", "text2d.Text.alpha",
              [(0, 240), (60, 0)], start=ENDS["orbit_test"]),
    ]


# The first asteroid (phase 3, D37): a round ground in space, set where he is as he reaches
# orbit, ahead of him and up; a well at its middle pulls him onto it when he comes near.
# The asteroids around: (tag, its middle from where he is as he reaches orbit, the radius of its
# ground, the seed of its relief). Their pulls (radius + ASTEROID_ROOM) never meet.
ASTEROIDS = [("asteroid", (2200, -1000), 360, 11), ("asteroid_2", (3800, 300), 220, 12),
             ("asteroid_3", (5200, -1600), 420, 13), ("asteroid_4", (1200, -2600), 180, 14)]
SPACE_SEED = 2026  # the field of space (scatter2d): another each voyage, later
BLUE_CLOUD_AMOUNT = 8
BLUE_CLOUD_RATE = 4  # a second, while he is in it: two seconds to drain one
BLUE_CRYSTAL_AMOUNT = 6  # what one blue crystal holds
BLUE = (90, 150, 255)  # the first colour he meets: visible before he has the Blue (D37)


def reach_of(radius):
    """How far above its ground a round world pulls, and how hard: as its size (3 times its
    radius, up to 0.8 radius above it) for an asteroid, capped for a planet, so that a full jump
    always gets away (two times pull times room under the full jump's speed squared)."""
    return min(ASTEROID_ROOM * radius, 500), min(ASTEROID_PULL * radius, 900)


# Its pull grows with its size: it reaches 0.8 radius above its ground, as hard as 3 times its
# radius (a full jump gets away from all of them, a smaller one not). Dug, it pulls as much
# (Martin: its back wall stays), but less inside it, to nothing at its middle.
ASTEROID_ROOM = 0.8
ASTEROID_PULL = 3.0
# The black holes that wander between them (phase 3.6): (tag, where, how they drift a second).
WANDERING_HOLES = [("wandering_hole", (2400, -1700), (-25, 18)),
                   ("wandering_hole_2", (4600, -300), (-14, -18))]
WANDERING_REACH = 520  # they pull him from this far
WANDERING_PULL = 500  # at their heart: near it, he cannot fly out any more (he flies at 260)
WANDERING_SIZE = 150  # the picture of their black hole
WANDERING_MATTER = 40  # what he gets from one he swallows
SPACE_BOX = 40  # his box in space: square, since it does not turn with him (T23)
# His picture, lifted so that his feet stay at the bottom of that box (feet 42 under his middle).
SPACE_PIVOT_Y = 0.5 + (HERO_H / 2 - SPACE_BOX / 2) / CELL



# The space (phase 3, D40, T31): a scene of its own, entered once flying is learnt; the tutorial's
# planet is left behind for good. What he is and has comes with him (scene_switch.Persistent):
# a scene's entity named like one kept is not made, the kept one stands in for it; played on its
# own (the scenarios), the scene has its own.
KEPT = ["hero", "camera", "sky", "veil", "matter", "carbon", "blue", "green", "red", "yellow",
        "orange", "violet", "pink", "space_music",
        "space_field", "planet_field", "first_blue_watch", "blue_calls_watch", "dust",
        "planet_seed", "planet_rich", "planet_air", "planet_look", "planet_way",
        "planet_before", "fragments"]
SPACE_FIELD_TAG = "space_field"
SPACE_ZOOM = 0.9 * ZOOM  # the camera in space, a little back
SPACE_ZOOM_AT = 420  # ... reached this long after the orbit, before he can be sent to space
TO_SPACE_DELAY = 90  # flying learnt, its texts gone: then space
# The sky drifts a little as he travels (Martin, 30 November 2026): somewhere else, another
# place; slow enough that its picture covers the screen for minutes of a straight flight.
SKY_DRIFT = 0.006
# The field (scatter2d, D40): squares of FIELD_CELL around him, laid within FIELD_REACH, forgotten
# beyond FIELD_FORGET (a square found again is laid anew: going back does not bring back what
# was left); nothing within FIELD_CLEAR of where he comes in (the hand-placed ones are there).
# (Denser after Martin's tests of 1 December 2026: about one thing every 1 900 units.)
FIELD_CELL, FIELD_REACH, FIELD_FORGET, FIELD_CHANCE = 1800, 6000, 9000, 0.7
FIELD_CLEAR = 2200
# The planets' own field: one square of PLANET_CELL in ten holds none, laid as far as PLANET_REACH
# (before the rest): one or two seen in two minutes of flight.
PLANET_FIELD_TAG = "planet_field"
PLANET_CELL, PLANET_REACH, PLANET_FORGET, PLANET_CHANCE = 5000, 9000, 13000, 0.9
PLANET_CLEAR = 3500
# What it lays: (prefab, radius of its ground, blue crystals, weight); a round planet, rarely.
ASTEROID_KINDS = [("asteroid_small", 180, 0, 3), ("asteroid_medium", 300, 0, 3),
                  ("asteroid_medium_blue", 300, 2, 2), ("asteroid_big", 420, 0, 2),
                  ("asteroid_big_blue", 420, 3, 1)]
BLUE_CLOUD_WEIGHT = 4
# The first asteroids and clouds, by hand, from where he comes in: (tag, middle, radius, seed).
ASTEROIDS = [("asteroid", (2200, -1000), 360, 11), ("asteroid_2", (3800, 300), 180, 12),
             ("asteroid_3", (1200, -2600), 180, 14)]
NEAR_CLOUDS = [(-120, -1300), (900, 700), (-1600, -400)]


def kept(made):
    """The entities of KEPT stay when the scene changes (from the tutorial to space, to a planet
    and back), not when the game goes back to its title: then they are let go (keep off)."""
    for item in made:
        if item.get("name") in KEPT:
            item["components"]["scene_switch.Persistent"] = {}
            item["components"].setdefault("tag.Tag", {"tag": item["name"]})
    names = {item.get("name") for item in made}
    made += [on(f"{name}_let_go", "to_title", item_tag(made, name),
                "scene_switch.Persistent.keep", 0)
             for name in KEPT if name in names and f"{name}_let_go" not in names]
    return made


def item_tag(made, name):
    return next(item for item in made if item.get("name") == name)["components"]["tag.Tag"]["tag"]


def set_near_him(at):
    """Put at (x, y) from where he is when the scene starts (he comes from the tutorial, anywhere):
    it follows him the first ticks, then stays (stays_there)."""
    return {"transform2d.Position": {"x": at[0], "y": at[1]},
            "follow2d.Follow": {"target": "hero", "offset_x": at[0], "offset_y": at[1],
                                "stiffness": 1}}


def stays_there(tag):
    return track(f"{tag}_set", tag, "follow2d.Follow.stiffness", [(0, 1), (2, 1), (3, 0)],
                 smooth=False, let_go=True)


def room_of(radius):
    """The room a world keeps around its middle: its pull, and a margin (pulls never meet)."""
    return radius + reach_of(radius)[0] + 200


def crystal_parts(radius, count, seed):
    """Blue crystals half in the ground of a round world, spread around it: the harvest (or a
    black hole) swallows them one by one, each holding blue matter. They stand out of the ground
    (turned with it), glowing blue."""
    rng = np.random.default_rng(seed)
    made = []
    for _ in range(count):
        angle = float(rng.uniform(0, 2 * math.pi))
        size = round(float(rng.uniform(30, 46)))
        out = radius + size * 0.18  # half in the ground
        at = (round(out * math.cos(angle), 1), round(out * math.sin(angle), 1))
        made.append({"components": {
            "tag.Tag": {"tag": "seek_blue"},
            "transform2d.Position": {"x": at[0], "y": at[1]},
            "transform2d.Attach": {"offset_x": at[0], "offset_y": at[1]},
            "sprite2d.Sprite": {"atlas": "crystal", "width": size, "height": size,
                                "layer": LAYERS["hero"] - 3, "unlit": True,
                                "red": BLUE[0], "green": BLUE[1], "blue": BLUE[2]},
            # Standing out of the ground: its foot toward the middle of its world.
            "transform2d.Rotation": {"angle": round(math.degrees(math.atan2(
                math.cos(angle), -math.sin(angle))), 1)},
            "collision2d.Collider": {"width": 20, "height": 20, "layer": ["rock"], "mask": []},
            "attractor2d.Absorbable": {"mass": 10},
            "reserve.Yield": {"kind": "blue", "amount": BLUE_CRYSTAL_AMOUNT},
            "light2d.Light": {"radius": 110, "red": BLUE[0], "green": BLUE[1], "blue": BLUE[2],
                              "intensity": 0.55, "flicker": 0.15, "flicker_speed": 1.2}}})
    return made


def asteroid_prefab(name, radius, crystals, seed=1):
    """A round world (prefab): its middle (the well that pulls him, a faint light, its place in
    the field), and its parts: its ground (dug where he is), its back wall (the same disc, paler,
    never dug: what he digs shows it, as on the tutorial's planet, Martin, 30 November 2026) and
    its blue crystals. The field gives each one its own relief (terrain2d.Terrain.seed)."""
    side = TERRAIN_CELL * math.ceil((2 * radius + 80) / TERRAIN_CELL)
    half = side / 2
    corner = {"transform2d.Position": {"x": -half, "y": -half},
              "transform2d.Attach": {"offset_x": -half, "offset_y": -half}}
    rock = terrain_entity(name, 0, 0, side, side, 0, {
        "round": True, "surface": (half - radius) / TERRAIN_CELL,
        "amplitude": 2.5, "wavelength": 30, "seed": seed, "climb": TERRAIN_CELL, "crumble": 0})
    back = terrain_entity(name, 0, 0, side, side, 0, {
        "round": True, "surface": (half - radius) / TERRAIN_CELL, "amplitude": 2.5,
        "wavelength": 30, "seed": seed, "layer": ["back"], "smooth": 0, "stick": False,
        "crumble": 0})
    back["components"]["terrain2d.Look"].update({
        "layer": LAYERS["ground"] - 6, "pixels": 3, "red": 40, "green": 40, "blue": 45,
        "top_red": 50, "top_green": 50, "top_blue": 56, "lip": 4, "grain": 0.18, "smooth": 3})
    parts = [{"components": {**made["components"], **corner}} for made in (rock, back)]
    return {"schema_version": 1, "name": name, "components": {
        # Its pull lessens inside it, to nothing at its middle (dug into, he does not spin).
        "gravity2d.Well": {"strength": reach_of(radius)[1], "reach": radius + reach_of(radius)[0],
                           "body": radius},
        "light2d.Light": {"radius": radius * 1.6, "red": 200, "green": 210, "blue": 230,
                          "intensity": 0.35},
        "scatter2d.Placed": {"room": room_of(radius)}},
        "parts": parts + crystal_parts(radius, crystals, seed + 7)}


def blue_cloud_prefab(name="blue_cloud", kind="blue", tint=None, amount=BLUE_CLOUD_AMOUNT,
                      size=420):
    """A cloud of blue matter in the void: he gathers it flying through (pickup), and it is
    gone. The same for the other colours found in the void (COLOUR_CLOUDS)."""
    tint = tint or BLUE
    made = {"schema_version": 1, "name": name, "components": {
        "sprite2d.Sprite": {"atlas": "clouds", "frame": 0, "width": size, "height": size,
                            "layer": LAYERS["hero"] - 4, "unlit": True, "additive": True,
                            "alpha": 170, "red": tint[0], "green": tint[1], "blue": tint[2]},
        "transform2d.Rotation": {},
        "light2d.Light": {"radius": round(size * 0.62), "red": tint[0], "green": tint[1],
                          "blue": tint[2], "intensity": 0.45},
        # Drained little by little as he goes through it (Martin, 1 December 2026): it shrinks with
        # what is left.
        "pickup.Pickup": {"kind": kind, "value": amount, "radius": round(size * 5 / 14),
                          "rate": BLUE_CLOUD_RATE},
        "transform2d.Scale": {"factor": 1},
        "bind.Bind": {"source": "pickup.Pickup.value", "target": "transform2d.Scale.factor",
                      "low": 0, "high": amount, "out_low": 0.1, "out_high": 1,
                      "power": 0.7},
        "scatter2d.Placed": {"room": 260}}}
    if kind != "blue":
        made["components"]["tag.Tag"] = {"tag": f"seek_{kind}"}
    return made


# The resources of the other colours that are found in the void (fiches, "Où la trouver"): the
# photons of the Yellow and the chronocrystals of the Orange there only, the unstable matter of
# the Red (remains of supernovae) and the exotic matter of the Violet (anomalies) rarer, as both
# are found on the planets too (COLOUR_ORES). (name, kind, amount, weight in the field, size.)
COLOUR_CLOUDS = [("photon_cloud", "yellow", 10, 3, 380), ("chrono_cloud", "orange", 12, 2, 300),
                 ("unstable_cloud", "red", 12, 1, 320), ("exotic_cloud", "violet", 12, 1, 340)]


def colour_cloud_prefabs():
    return [blue_cloud_prefab(name, kind, POWER_COLOURS[kind], amount, size)
            for name, kind, amount, _, size in COLOUR_CLOUDS]




# The planets (D41): seen in the background, as big as the screen and more, not landed on; nearing
# the middle of one starts the landing (its scene). (prefab, picture, scene, weight in the field)
# Some have blue ore (blue in their picture), not all.
# (prefab, atlas, layer of its air, weight). With an atmosphere (seas, clouds, a halo of air)
# or without (grey, cratered, a sharp edge): its biomes are of its kind (Martin, 7 December
# 2026). The blue ore is in the rare biome, which has no air: its planets have none.
PLANET_KINDS = [("planet_far", "planet", "planet", 0.3),
                ("planet_far_bare", "planet_bare", "planet_bare", 0.22),
                ("planet_far_blue", "planet_blue", "planet_blue", 0.35)]
# What each is, kept while he is on it: (layer, its bit, rich, air, look: its pictures' place).
PLANET_ENTRIES = [("planet", 32, 0, 1, 0), ("planet_blue", 64, 1, 0, 1),
                  ("planet_bare", 512, 0, 0, 2)]
# Its disc in space: at the camera's zoom, about as big as its picture (no pixels on its edge,
# Martin, 1 December 2026).
PLANET_DISC = 1260
PLANET_AIR = 0.32  # within this share of its disc's width from its middle: its air takes him
PLANET_PULL_RADIUS = 520  # ... and draws him to its middle
PLANET_ENTRY = 80  # the ticks of the entry: the air covers the screen, then its scene


def planet_far_prefab(name, atlas, scene):
    """A planet in the field (prefab): far behind everything but the sky; he flies over it. Near
    its middle, its air (a zone of the layer named as its scene) takes him: drawn to its middle,
    he enters it (planet_entry)."""
    return {"schema_version": 1, "name": name, "components": {
        "sprite2d.Sprite": {"atlas": atlas, "width": PLANET_DISC * PLANET_MARGIN,
                            "height": PLANET_DISC * PLANET_MARGIN, "layer": LAYERS["sky"] + 10,
                            "unlit": True},
        "collision2d.Collider": {"width": PLANET_DISC * PLANET_AIR * 2,
                                 "height": PLANET_DISC * PLANET_AIR * 2, "layer": [scene],
                                 "mask": []},
        "attractor2d.Attractor": {"start_radius": PLANET_PULL_RADIUS,
                                  "max_radius": PLANET_PULL_RADIUS, "pull": 420,
                                  "pulls": ["hero"], "inner": 0},
        "scatter2d.Placed": {"room": PLANET_DISC / 2 + 300}}}


def planet_entry():
    """Entering a planet (D41, fluid, Martin, 1 December 2026): its air takes him (he no longer
    steers; it draws him in), the camera comes a little closer, and the air rises over the
    screen; under it, the planet's scene (which starts in the same air, clearing)."""
    made = [cover("air", 0, PLANET_AIR_COLOUR)]
    for scene, low, rich, air, look in PLANET_ENTRIES:
        made += [
            # In its air: the planet layer among what he touches (layers are bits: the highest
            # he can touch in space).
            {"name": f"{scene}_air_watch", "components": {"rules.Watch": {
                "source": "hero", "own": False, "field": "collision2d.Contacts.layers",
                "min": low, "max": 2 * low - 1, "action": f"{scene}_nears"}}},
            {"name": f"{scene}_entry", "components": {"rules.Press": {
                "start": f"{scene}_nears", "action": "planet_entry", "value": 1, "ticks": 1}}},
            {"name": f"{scene}_goes", "components": {"rules.Press": {
                "start": f"{scene}_nears", "action": "land_pick", "value": 1,
                "delay": PLANET_ENTRY, "ticks": 2}}},
            # Whether it has blue ore (D41): its rare biome can be found on it (D42).
            on(f"{scene}_marks_rich", f"{scene}_nears", "planet_rich", "rules.Number.value",
               rich),
            # Whether it has air: its biomes are all with, or all without.
            on(f"{scene}_marks_air", f"{scene}_nears", "planet_air", "rules.Number.value", air),
            on(f"{scene}_marks_look", f"{scene}_nears", "planet_look", "rules.Number.value",
               look),
        ]
    # Entering it, the fields of space stop laying (they are kept, and would lay asteroids over
    # its ground); the voyage starts them again.
    made += [on(f"{tag}_stops", "planet_entry", tag, "scatter2d.Scatter.chance", 0)
             for tag in (SPACE_FIELD_TAG, PLANET_FIELD_TAG)]
    # A planet of its own (a new seed), landed on in one of its common biomes (D42).
    made += planet_holders() + [{"name": "land_reseeds", "components": {"rules.OnAction": {
        "action": "land_pick", "source": "planet_seed", "field": "rules.Number.value",
        "value": 1, "high": PLANET_SEED_MAX, "random": True}}}]
    for biome in COMMON_BIOMES:
        made += [{"name": f"land_{biome}", "components": {
                     "tag.Tag": {"tag": f"land_{biome}"},
                     "rules.Chance": {"start": "land_pick", "action": f"to_planet_{biome}",
                                      "weight": BIOMES[biome]["weight"]}}},
                 of_its_air(f"land_{biome}", biome),
                 entity(f"to_planet_{biome}", 0, 0, {"scene_switch.GoToScene": {
                     "scene": f"planet_{biome}", "use_action": True,
                     "action": f"to_planet_{biome}"}})]
    return made + [
        on("entry_holds_x", "planet_entry", "hero", "action_control.Controlled.horizontal", 0),
        on("entry_holds_y", "planet_entry", "hero", "action_control.Controlled.vertical", 0),
        track("entry_closer", "camera", "camera2d.Camera.zoom",
              [(0, SPACE_ZOOM), (PLANET_ENTRY, SPACE_ZOOM * 1.25)], start="planet_entry",
              let_go=True),
        track("air_rises", "air", "sprite2d.Sprite.alpha",
              [(0, 0), (PLANET_ENTRY - 10, 255)], start="planet_entry", let_go=True),
    ]


PLANET_AIR_COLOUR = (196, 202, 214)  # the air of the planets, lit: their edge's glow


SPACE_PREFABS = ([asteroid_prefab(name, radius, crystals) for name, radius, crystals, _ in
                  ASTEROID_KINDS] + [blue_cloud_prefab()] + colour_cloud_prefabs() +
                 [planet_far_prefab(*kind[:3]) for kind in PLANET_KINDS])
PREFAB_LIST += SPACE_PREFABS


FIRST_PLANET = (-4500, -3000)  # up and left: away from the first asteroids


def first_planet():
    """The first planet he sees, set by hand beyond the first asteroids: one with blue ore."""
    return [{"name": "first_planet", "prefab": "planet_far_blue", "components": {
                "tag.Tag": {"tag": "first_planet"}, **set_near_him(FIRST_PLANET),
                "scatter2d.Placed": {"scatter": SPACE_FIELD_TAG, "room": PLANET_DISC / 2 + 300}}},
            stays_there("first_planet")]


def space_field(first=True):
    """The field around him (scatter2d): asteroids, clouds of blue matter, now and then a planet,
    laid square by square as he goes, in every direction; forgotten far behind."""
    # The planets first, on their own wider squares and further ahead: the rest is laid around
    # them (else, laid last, they rarely found room: Martin saw none in a long flight).
    made = [entity(PLANET_FIELD_TAG, 0, 0, {
        "tag.Tag": {"tag": PLANET_FIELD_TAG},
        "scatter2d.Scatter": {"target": "hero", "cell": PLANET_CELL, "reach": PLANET_REACH,
                              "forget": PLANET_FORGET, "chance": PLANET_CHANCE,
                              "clear": PLANET_CLEAR, "at_target": True,
                              "seed": SPACE_SEED + 1}})]
    made += [entity(SPACE_FIELD_TAG, 0, 0, {
        "tag.Tag": {"tag": SPACE_FIELD_TAG},
        "scatter2d.Scatter": {"target": "hero", "cell": FIELD_CELL, "reach": FIELD_REACH,
                              "forget": FIELD_FORGET, "chance": FIELD_CHANCE,
                              "clear": FIELD_CLEAR, "at_target": True, "seed": SPACE_SEED}})]
    for name, radius, _, weight in ASTEROID_KINDS:
        made.append({"name": f"field_{name}", "components": {"scatter2d.Choice": {
            "scatter": SPACE_FIELD_TAG, "prefab": name, "weight": weight,
            "room": room_of(radius), "field": "terrain2d.Terrain.seed", "low": 1,
            "high": 100000}}})
    made.append({"name": "field_blue_cloud", "components": {"scatter2d.Choice": {
        "scatter": SPACE_FIELD_TAG, "prefab": "blue_cloud", "weight": BLUE_CLOUD_WEIGHT,
        "room": 260, "field": "sprite2d.Sprite.frame", "low": 0, "high": 3}}})
    for name, _, _, weight, _ in COLOUR_CLOUDS:
        made.append({"name": f"field_{name}", "components": {"scatter2d.Choice": {
            "scatter": SPACE_FIELD_TAG, "prefab": name, "weight": weight,
            "room": 260, "field": "sprite2d.Sprite.frame", "low": 0, "high": 3}}})
    for name, _, _, weight in PLANET_KINDS:
        made.append({"name": f"field_{name}", "components": {"scatter2d.Choice": {
            "scatter": PLANET_FIELD_TAG, "prefab": name, "weight": weight,
            "room": PLANET_DISC / 2 + 300}}})
    if not first:
        return made
    # By hand, near where he comes in: the first asteroids, black holes and clouds.
    for tag, at, radius, seed in ASTEROIDS:
        kind = min(ASTEROID_KINDS, key=lambda one: abs(one[1] - radius))[0]
        made += [{"name": tag, "prefab": kind, "components": {
                      "tag.Tag": {"tag": tag}, **set_near_him(at),
                      "scatter2d.Placed": {"scatter": SPACE_FIELD_TAG,
                                           "room": room_of(radius)}}},
                 stays_there(tag)]
    for index, at in enumerate(NEAR_CLOUDS):
        tag = f"blue_cloud_{index}"
        made += [{"name": tag, "prefab": "blue_cloud", "components": {
                      "tag.Tag": {"tag": tag}, **set_near_him(at),
                      "transform2d.Rotation": {"angle": index * 47 % 360},
                      "scatter2d.Placed": {"scatter": SPACE_FIELD_TAG, "room": 260}}},
                 stays_there(tag)]
    return made


BLUE_CALL = 100  # the blue matter that calls him to the Observatory (D37, D39)
# Where the light of the Observatory is (phase 4 builds it): beyond the field, from where he
# reaches orbit.
OBSERVATORY_AT = (13000, -6500)


def blue_call():
    """The blue matter (D37): the first he gathers, his inventory opens a moment on its new
    bubble (a new matter); at BLUE_CALL, far away a light comes on, the Observatory's, and a blue
    glow by him points to it."""
    first = {"name": "first_blue_watch", "components": {
        "rules.Watch": {"source": "blue", "own": False, "field": "reserve.Reserve.gained",
                        "min": 0.5, "action": "first_blue", "once": True}}}
    calls = {"name": "blue_calls_watch", "components": {
        "rules.Watch": {"source": "blue", "own": False, "field": "reserve.Reserve.gained",
                        "min": BLUE_CALL, "action": "blue_calls", "once": True}}}
    beacon = entity("observatory", -100000, -100000, {
        "tag.Tag": {"tag": "observatory"},
        "sprite2d.Sprite": {"atlas": "glow", "width": 900, "height": 900,
                            "layer": LAYERS["hero"] - 6, "unlit": True, "additive": True,
                            "alpha": 0, "red": BLUE[0], "green": BLUE[1], "blue": BLUE[2]},
        "light2d.Light": {"radius": 0, "red": BLUE[0], "green": BLUE[1], "blue": BLUE[2],
                          "intensity": 0.9},
        # Its door, opened once the Echo has called him (observatory_door).
        "collision2d.Collider": {"width": 0, "height": 0, "layer": ["structure"], "mask": []},
        **set_near_him(OBSERVATORY_AT)})
    guide = entity("blue_guide", 0, 0, {
        "tag.Tag": {"tag": "blue_guide"},
        "sprite2d.Sprite": {"atlas": "glow", "width": 70, "height": 70,
                            "layer": LAYERS["hero"] + 3, "unlit": True, "additive": True,
                            "alpha": 0, "red": BLUE[0], "green": BLUE[1], "blue": BLUE[2]},
        # Ahead of him, the way to the Observatory, turning round slowly as he goes.
        "follow2d.Follow": {"target": "hero", "toward": "observatory", "ahead": 150,
                            "stiffness": 0.2, "way_turn": 120, "wave_y": 6, "wave_period": 1.8},
        "particles2d.Emitter": {
            "rate": 0, "lifetime": 1.4, "lifetime_spread": 0.4, "speed": 12, "speed_spread": 8,
            "spread": 360, "size": 6, "end_size": 1, "red": BLUE[0], "green": BLUE[1],
            "blue": BLUE[2], "alpha": 200, "fade": True, "additive": True, "unlit": True,
            "layer": LAYERS["hero"] + 2, "max": 40}})
    return [
        first, calls, beacon, guide,
        stays_there("observatory"),
        # A new matter: the inventory shows it a moment (opened, then closed).
        {"name": "first_blue_shows", "components": {"rules.Press": {
            "start": "first_blue", "action": "inventory", "value": 1, "delay": 20, "ticks": 2}}},
        {"name": "first_blue_hides", "components": {"rules.Press": {
            "start": "first_blue", "action": "inventory", "value": 1, "delay": 200,
            "ticks": 2}}},
        # The call: the light far away, and the glow by him that points to it.
        track("observatory_lights", "observatory", "sprite2d.Sprite.alpha", [(0, 0), (240, 255)],
              start="blue_calls"),
        track("observatory_shines", "observatory", "light2d.Light.radius", [(0, 0), (240, 1400)],
              start="blue_calls"),
        track("blue_guide_shows", "blue_guide", "sprite2d.Sprite.alpha", [(0, 0), (90, 230)],
              start="blue_calls"),
        on("blue_guide_sparks", "blue_calls", "blue_guide", "particles2d.Emitter.rate", 14),
    ]


def blue_called():
    """The Observatory's light and the glow that points to it, as the blue gathered says (the
    voyage: the call may have come before, on another voyage)."""
    made = [item for item in blue_call() if item["name"] in ("observatory", "blue_guide",
                                                              "observatory_set")]
    return made + [
        bind("observatory_lit", "blue", "reserve.Reserve.gained", "sprite2d.Sprite.alpha",
             BLUE_CALL - 1, BLUE_CALL, 0, 255, 1, onto="observatory"),
        bind("observatory_shines_now", "blue", "reserve.Reserve.gained", "light2d.Light.radius",
             BLUE_CALL - 1, BLUE_CALL, 0, 1400, 1, onto="observatory"),
        bind("blue_guide_lit", "blue", "reserve.Reserve.gained", "sprite2d.Sprite.alpha",
             BLUE_CALL - 1, BLUE_CALL, 0, 230, 1, onto="blue_guide"),
        bind("blue_guide_sparks_now", "blue", "reserve.Reserve.gained",
             "particles2d.Emitter.rate", BLUE_CALL - 1, BLUE_CALL, 0, 14, 1, onto="blue_guide"),
    ]


def at_start(name, tag, field, value):
    """Sets a number of an entity as the scene starts (one kept from the last scene too)."""
    return track(name, tag, field, [(0, value), (1, value)], smooth=False, let_go=True)


def flying():
    """His numbers in flight (as the departure and the asteroids' rules leave them)."""
    return [("gravity2d.Gravity.x", 0), ("gravity2d.Gravity.y", 0), ("gravity2d.Gravity.wells", 1),
          ("gravity2d.Gravity.orient", 1), ("gravity2d.Gravity.turn", 120),
          ("collision2d.Collider.width", SPACE_BOX), ("collision2d.Collider.height", SPACE_BOX),
          ("sprite2d.Sprite.pivot_y", SPACE_PIVOT_Y), ("sprite2d.Animator.set", 1),
          ("action_control.Controlled.horizontal", 1), ("action_control.Controlled.vertical", 1),
          ("action_control.Controlled.local", 0), ("action_control.Controlled.speed", SPACE_SPEED),
          ("action_control.Controlled.acceleration", 260),
          ("action_control.Controlled.braking", 70),
          ("action_control.Controlled.action_x", ACTIONS.index("move_x")),
          ("action_control.Controlled.action_y", ACTIONS.index("move_y")),
          ("jump.Jumper.action", ACTIONS.index("locked")), ("jump.Jumper.local", 0),
          ("collision2d.Body.local", 0)]


def flies_again(first):
    """In space he flies (as the tutorial leaves him, or back from a planet), his reserves no
    longer wear away, the camera is free (and back from a planet goes back a little)."""
    made = [at_start(f"flies_{index}", "hero", field, value)
            for index, (field, value) in enumerate(flying())]
    made += [at_start(f"{kind}_kept_in_space", kind, "reserve.Reserve.drain", 0)
             for kind in ("matter", "carbon")]
    made += [at_start("camera_free", "camera", "camera2d.CameraFollow.bounded", 0),
             at_start("camera_follows_x", "camera", "camera2d.CameraFollow.follow_x", 1),
             at_start("camera_soft", "camera", "camera2d.CameraFollow.stiffness", 0.06)]
    if not first:
        made.append(track("camera_backs", "camera", "camera2d.Camera.zoom",
                          [(0, ZOOM), (120, SPACE_ZOOM)], let_go=True))
        # Out of the dark a structure's film ends in (from a planet: hardly seen, its sky is
        # already the stars).
        made += [cover("voyage_dark_in", 255, (0, 0, 0)),
                 track("voyage_dark_in_fades", "voyage_dark_in", "sprite2d.Sprite.alpha",
                       [(0, 255), (6, 255), (40, 0)], let_go=True)]
        # Back from a planet: the fields kept from space lay again (a planet stops them).
        made += [at_start("space_field_again", SPACE_FIELD_TAG, "scatter2d.Scatter.chance",
                          FIELD_CHANCE),
                 at_start("planet_field_again", PLANET_FIELD_TAG, "scatter2d.Scatter.chance",
                          PLANET_CHANCE)]
    return made


def wandering_holes():
    """Black holes drifting between the asteroids. He is one himself: they pull him in, and as he
    reaches the heart of one he swallows it: it shrinks away, and its matter is his."""
    made = []
    for index, (tag, at, drift) in enumerate(WANDERING_HOLES):
        absorbed = f"{tag}_absorbed"
        made += [
            entity(tag, 0, 0, {
                "tag.Tag": {"tag": tag},
                "transform2d.Velocity": {"x": drift[0], "y": drift[1]},
                "sprite2d.Sprite": {"atlas": "black_hole", "width": WANDERING_SIZE,
                                    "height": WANDERING_SIZE, "layer": LAYERS["hero"] - 3,
                                    "unlit": True},
                **HOLE_LOOP,
                **set_near_him(at),
                # Of the field: forgotten once far behind (D40).
                "scatter2d.Placed": {"scatter": SPACE_FIELD_TAG, "room": WANDERING_REACH},
                "attractor2d.Attractor": {"start_radius": WANDERING_REACH,
                                          "max_radius": WANDERING_REACH,
                                          "pull": WANDERING_PULL, "pulls": ["hero"],
                                          "inner": 0.12},
                # Its heart: what he touches there.
                "collision2d.Collider": {"width": 50, "height": 50, "layer": ["rock"],
                                         "mask": ["hero"]},
                "collision2d.Contacts": {}}),
            spin(f"{tag}_turns", tag, 90),
            stays_there(tag),
            {"name": f"{tag}_heart_watch", "components": {
                "rules.Watch": {"source": tag, "own": False,
                                "field": "collision2d.Contacts.count", "min": 1,
                                "action": absorbed, "once": True}}},
            # Swallowed: it shrinks to nothing in a second, its picture with it.
            track(f"{tag}_shrinks", tag, "attractor2d.Attractor.max_radius",
                  [(0, WANDERING_REACH), (60, 0)], start=absorbed),
            track(f"{tag}_shrinks_start", tag, "attractor2d.Attractor.start_radius",
                  [(0, WANDERING_REACH), (60, 0)], start=absorbed),
            # (A sprite of size 0 is drawn at its picture's size: it never goes below 1, and it
            # fades out as it goes.)
            bind(f"{tag}_shows", tag, "attractor2d.Attractor.radius", "sprite2d.Sprite.width",
                 0, WANDERING_REACH, 1, WANDERING_SIZE, 1, onto=tag),
            bind(f"{tag}_shows_high", tag, "attractor2d.Attractor.radius",
                 "sprite2d.Sprite.height", 0, WANDERING_REACH, 1, WANDERING_SIZE, 1, onto=tag),
            bind(f"{tag}_fades", tag, "attractor2d.Attractor.radius", "sprite2d.Sprite.alpha",
                 0, WANDERING_REACH * 0.3, 0, 255, 1, onto=tag),
            on(f"{tag}_feeds", absorbed, "matter", "reserve.Reserve.amount", WANDERING_MATTER,
               add=True),
            entity(f"{tag}_goes", 0, 0, {
                "sound.Sound": {"sound": "blackhole_despawn", "action": absorbed}}),
        ]
    return made


def asteroid_rules():
    """The rules that turn his flight into a walk on a round world (his own down toward its
    middle, the camera turning with him) and back once he jumps away."""
    landed = [
        # On it: he walks along its ground and jumps away from it, the sides of his box his own.
        ("lands_walks", "action_control.Controlled.vertical", 0),
        ("lands_local", "action_control.Controlled.local", 1),
        ("lands_speed", "action_control.Controlled.speed", 240),
        ("lands_start", "action_control.Controlled.acceleration", 1600),
        ("lands_stop", "action_control.Controlled.braking", 2400),
        ("lands_jump", "jump.Jumper.action", ACTIONS.index("jump")),
        ("lands_jump_local", "jump.Jumper.local", 1),
        ("lands_body", "collision2d.Body.local", 1),
        ("lands_clips", "sprite2d.Animator.set", 0),
    ]
    flying = [
        ("leaves_flies", "action_control.Controlled.vertical", 1),
        ("leaves_local", "action_control.Controlled.local", 0),
        ("leaves_speed", "action_control.Controlled.speed", SPACE_SPEED),
        ("leaves_start", "action_control.Controlled.acceleration", 260),
        ("leaves_stop", "action_control.Controlled.braking", 70),
        ("leaves_jump", "jump.Jumper.action", ACTIONS.index("locked")),
        ("leaves_jump_local", "jump.Jumper.local", 0),
        ("leaves_body", "collision2d.Body.local", 0),
        ("leaves_clips", "sprite2d.Animator.set", 1),
    ]
    made = [on(name, "lands", "hero", field, value) for name, field, value in landed]
    made += [on(name, "leaves", "hero", field, value) for name, field, value in flying]
    return made + [
        on("lands_hole", "lands", "space_hole", "sprite2d.Sprite.alpha", 0),
        on("leaves_hole", "leaves", "space_hole", "sprite2d.Sprite.alpha", 255),
        # A well pulls him (he comes to it), none does (he got away).
        {"name": "lands_watch", "components": {"rules.Watch": {
            "source": "hero", "own": False, "field": "gravity2d.Gravity.pulled", "min": 1,
            "action": "lands"}}},
        {"name": "leaves_watch", "components": {"rules.Watch": {
            "source": "hero", "own": False, "field": "gravity2d.Gravity.pulled", "max": 0,
            "action": "leaves"}}},
    ]


def space_hero():
    """He as the tutorial leaves him, in orbit (for the scene played on its own): wells pull him
    and turn him, his feet toward them; he flies where he wants, slowly; his box square."""
    hero = hero_entity(0, 0)
    made = hero["components"]
    made["gravity2d.Gravity"] = {"x": 0, "y": 0, "terminal_speed": 1100, "wells": True,
                                 "orient": True, "turn": 120}
    made["collision2d.Collider"].update(width=SPACE_BOX, height=SPACE_BOX)
    made["sprite2d.Sprite"]["pivot_y"] = SPACE_PIVOT_Y
    made["sprite2d.Animator"]["set"] = 1
    made["action_control.Controlled"] = {"speed": SPACE_SPEED, "vertical": True,
                                         "acceleration": 260, "braking": 70}
    made["jump.Jumper"]["action"] = "locked"
    return hero


def space_kit():
    """What goes with him: his hands and powers (all of them), his inventory, his reserves, the
    camera and the sky (both kept from the tutorial when he comes from it)."""
    camera_made = camera(0, 0, y=-40)
    follow = camera_made["components"]["camera2d.CameraFollow"]
    follow["bounded"] = False
    camera_made["components"]["camera2d.Camera"]["zoom"] = SPACE_ZOOM
    camera_made["components"]["transform2d.Position"]["x"] = 0
    sky = arrival_sky_end(sky_entity(), False)
    kit = hands() + powers()
    for item in kit:
        if item["name"] == "kit":
            item["components"]["loadout.Kit"]["unlocked"] = ["black", "white"]
    dust = next(item for item in scenery(GROUND_Y) if item["name"] == "dust")
    return (sky + [dust, space_hero(), camera_made] + hero_clips() + hero_trail() + kit +
            inventory() + jump_hole() +
            # The jump at rest (the departure's clock stopped).
            [entity("hold", HOLD_OFF, 0, {"tag.Tag": {"tag": "hold"}})] +
            death() + in_flight(reserves(matter=80, carbon=80)) + pause_menu())


def in_flight(made):
    """In space his reserves do not wear away (as from the departure on, D33)."""
    for item in made:
        if "reserve.Reserve" in item["components"]:
            item["components"]["reserve.Reserve"]["drain"] = 0
    return made


def space_drifts():
    """The sky drifts a little as he travels, from where it is as he comes in (no jump)."""
    return [track(f"sky_drifts_{axis}", "sky", f"sprite2d.Parallax.{axis}",
                  [(0, SKY_DRIFT), (2, SKY_DRIFT)], smooth=False, let_go=True)
            for axis in ("x", "y")] + [
        track("sky_starts", "sky", "sprite2d.Parallax.started", [(0, 0), (2, 0)], smooth=False,
              let_go=True)]


def space_pull():
    """The small black hole ahead of him that pulls him where he goes (as the tutorial taught)."""
    pull = entity("space_hole", 0, 0, {
        "tag.Tag": {"tag": "space_hole"},
        "sprite2d.Sprite": {"atlas": "black_hole", "width": 2, "height": 2,
                            "layer": LAYERS["hero"] + 5, "unlit": True},
        "transform2d.Scale": {"factor": 0}, "transform2d.Rotation": {},
        **HOLE_LOOP,
        "follow2d.Follow": {"target": "hero", "ahead": SPACE_HOLE_AHEAD, "stiffness": 1,
                            "way_x": ACTIONS.index("move_x"), "way_y": ACTIONS.index("move_y"),
                            "way_turn": SPACE_HOLE_TURN}})
    return [pull,
            bind("space_hole_grows", "space_hole", "follow2d.Follow.speed",
                 "transform2d.Scale.factor", 20, SPACE_SPEED * 0.6, 0, SPACE_HOLE_SIZE, 1,
                 onto="space_hole"),
            spin("space_hole_turns", "space_hole", 120)]


def space(first=True):
    """Space (D40): the field laid as he goes, the black holes that wander, the blue matter and
    the light it calls; he lands on what pulls him and leaves it with a full jump. Not first
    (the voyage, back from a planet, D41): another place, nothing set by hand; he flies again."""
    made = (space_kit() + space_drifts() + space_pull() + space_field(first) + flies_again(first) +
            (wandering_holes() + blue_call() + first_planet() if first else blue_called()) +
            observatory_door() + world_seed_door() + structure_doors() + fragments_holder() + colours_unlocked() + blue_power(zoom=SPACE_ZOOM) + green_power() + red_power() + yellow_power() + orange_power() + pink_power() + fusions() +
            colour_universe() +
            debris(first) + crashes(first) +
            asteroid_rules() + planet_entry())
    # On a round world, a point to start again from: each time he lands.
    for item in made:
        if item["name"] == "checkpoint":
            item["components"]["checkpoint.Checkpoint"].update(
                {"watch": "gravity2d.Gravity.pulled", "source": "hero"})
    return kept(made)


TUTORIAL_ZONE = 3000  # flying farther than this from the floating rock: he goes on, to space


def to_space():
    """Flying learnt, its texts gone: he leaves the tutorial for space (D40). The planet and its
    planes stay behind for good; he, his reserves, the camera and the sky go on. He goes too if
    he flies away instead of to the floating rock."""
    zone = entity("orbit_zone", 0, 0, {
        "tag.Tag": {"tag": "orbit_zone"},
        "follow2d.Follow": {"target": "platform", "stiffness": 1},
        "collision2d.Collider": {"width": TUTORIAL_ZONE * 2, "height": TUTORIAL_ZONE * 2,
                                 "layer": ["rock"], "mask": ["hero"]},
        "collision2d.Contacts": {}})
    away = {"name": "orbit_zone_watch", "components": {
        "rules.Watch": {"source": "orbit_zone", "own": False,
                        "field": "collision2d.Contacts.count", "max": 0, "action": "flies_away",
                        "once": True},
        "phase.ActiveIn": {"phases": ["orbit_test"]}, "transform2d.Disabled": {}}}
    return [zone, away,
        {"name": "to_space_away", "components": {"rules.Press": {
            "start": "flies_away", "action": "to_space", "value": 1, "ticks": 2}}},
        entity("to_space", 0, 0, {"scene_switch.GoToScene": {
            "scene": "space", "use_action": True, "action": "to_space"}}),
        {"name": "to_space_press", "components": {"rules.Press": {
            "start": ENDS["orbit_test"], "action": "to_space", "value": 1,
            "delay": TO_SPACE_DELAY, "ticks": 2}}},
    ]


# The colours of the seven fragments, and the order they go out after the explosion (GDD §2:
# "plein de couleurs, puis de moins en moins").
FRAGMENT_COLOURS = [("pink", (240, 130, 190)), ("violet", (150, 90, 210)),
                    ("orange", (240, 140, 50)), ("red", (220, 60, 50)),
                    ("yellow", (240, 210, 80)), ("green", (80, 190, 110)),
                    ("blue", (70, 130, 230))]
# Before the explosion (D30): black until SEED[0], the point comes until SEED[1], stays still
# until SEED[2], trembles a little, then more from SEED[3]; it bursts at BANG.
SEED = (150, 270, 390, 450)
BANG = 510  # the explosion, this tick (D24, D30)
REVEAL = (170, 470)  # the white light of the explosion fades out between these ticks: him, far
WANDER = 720  # he is near, he wanders to the planet of the tutorial
ARRIVAL = (1450, 1760)  # the pivot: the planet slides down, the sky after it, and stops
OPENING_TICKS = ARRIVAL[1] + 5  # then the tutorial, as he falls (from the explosion)
PLANET_W = 400  # the planet seen from space, at first (world units at the zoom at rest)
# Where the tutorial starts him, high in its sky, and where its camera has him then.
ARRIVAL_Y = -1400
ARRIVAL_CAMERA_DX = 40  # the tutorial's camera stops at the left edge: he is this far left
ARRIVAL_PULL = ARRIVAL[1] - 35  # the planet pulls him: he starts falling (the sky still stopping)
# How he is when the tutorial takes over (measured on the opening): falling this fast, the camera
# this far above him.
ARRIVAL_VY = 1100
ARRIVAL_CAMERA_DY = 152.7
ARRIVAL_FALL = 70  # the ticks his fall takes, more than from the usual start
ARRIVAL_DOWN = 107  # ... and from the tutorial's start to the ground
# The sky of the arrival and of all that follows (its own picture): one sky from the opening to
# space, no change of picture (Martin, 30 November 2026). Wide and tall enough that, where it
# stops (SKY_RISE / 2 above the middle of the screen), it still covers the screen turned any way
# around an asteroid: half the screen's diagonal (734) on every side.
SKY_WIDE, SKY_TALL = 1.2, 3.6  # taller than the
# screen, it can slide up more than a screen; a little wider (pictures stay under 4096 pixels)
SKY_RISE = 1000  # ... up this much, more than a screen, as the planet goes down (the view turns)
VEIL_BIG = 1.4  # its veil of gas, bigger too: it slides with it
# The planet hides the change of sky (from the stars of space to its own) while it fills the
# screen, between these ticks of the opening (D30).
SKY_CHANGE = (1410, 1465)
# The ticks (of the opening) the sky starts to rise (the planet starts down) and stops (he lands).
SKY_SLIDE_TICKS = (1420, OPENING_TICKS + ARRIVAL_DOWN)


def sky_slide(tick):
    """Where the sky of the arrival is at a tick of the opening (past its end: of the tutorial
    that follows, from OPENING_TICKS): as the planet goes down, it rises, more than a screen
    (D30): the view turns from the planet ahead to the planet below; faster, then slower and
    slower until he lands (D26)."""
    start, end = SKY_SLIDE_TICKS
    k = min(max((tick - start) / (end - start), 0.0), 1.0)
    return round(SKY_RISE / 2 - SKY_RISE * k * k * (3 - 2 * k), 2)
# The camera's zoom along the opening: back from the explosion, close on him as he nears, then
# at rest, as in the tutorial.
OPENING_ZOOM = [(0, 1.3 * ZOOM), (240, 0.55 * ZOOM), (WANDER, 1.6 * ZOOM), (880, ZOOM)]
SKY_MARGIN = 1.08  # the skies of the opening, a little bigger than the screen whatever the zoom
# The gas of the explosion, the colours going out in turn (GDD §2), then the grey that stays.
CLOUD_TINTS = [(255, 150, 70), (255, 110, 190), (180, 110, 255), (90, 140, 255),
               (80, 210, 255), (255, 210, 140)]
CLOUD_GREY = (130, 134, 146)
CLOUD_COUNT, CLOUD_GREYS = 22, 6  # clouds of the explosion; the last ones grey
GLOW_COUNT = 4


def hero_frames(clip):
    """The first frame of a clip of the hero in its atlas, and how many it has."""
    first = 0
    for name, poses, _ in HERO_CLIPS:
        if name == clip:
            return first, len(poses)
        first += len(poses)
    raise KeyError(clip)


def bang_clouds():
    """The clouds of gas of the explosion (docs: the big bang): they fly out of it, grow and turn
    slowly; coloured and glowing first, going out in turn, the grey ones staying (D23)."""
    rng = np.random.default_rng(23)
    made = []
    for index in range(CLOUD_COUNT):
        grey = index >= CLOUD_COUNT - CLOUD_GREYS
        name = f"cloud_{index}"
        angle = math.radians(index * 137.5 + float(rng.uniform(-20, 20)))
        near = float(rng.uniform(250, 700) if grey else rng.uniform(150, 420))
        speed = float(rng.uniform(40, 130))
        size = round(float(rng.uniform(900, 1400) if grey else rng.uniform(750, 1300)))
        tint = CLOUD_GREY if grey else CLOUD_TINTS[index % len(CLOUD_TINTS)]
        sprite = {"atlas": "clouds", "frame": index % 4, "width": size, "height": size,
                  "layer": -103 if grey else -98 + index, "alpha": 0, "unlit": True,
                  "red": tint[0], "green": tint[1], "blue": tint[2]}
        if not grey:
            sprite["additive"] = True
        turn = round(float(rng.uniform(0, 360)))
        before = BANG / 60 * speed  # they move from the start: there at the bang
        made.append(entity(name, round(math.cos(angle) * (near - before)),
                           round(math.sin(angle) * (near - before)), {
            "tag.Tag": {"tag": name}, "sprite2d.Sprite": sprite,
            "transform2d.Velocity": {"x": round(math.cos(angle) * speed, 1),
                                     "y": round(math.sin(angle) * speed, 1)},
            "transform2d.Scale": {"factor": 0.3}, "transform2d.Rotation": {"angle": turn}}))
        if grey:
            strength = round(float(rng.uniform(70, 120)))
            keys = [(250, 0), (450 + round(float(rng.uniform(0, 80))), strength),
                    (SKY_CHANGE[0], strength), (SKY_CHANGE[1], 0)]
        else:
            strength = round(float(rng.uniform(200, 255)))
            out = 330 + (index % len(CLOUD_TINTS)) * 45 + round(float(rng.uniform(0, 30)))
            keys = [(4, 0), (30 + round(float(rng.uniform(0, 40))), strength),
                    (out, round(strength * 0.8)), (out + 160, 0)]
        made += [
            track(f"{name}_shows", name, "sprite2d.Sprite.alpha", keys),
            track(f"{name}_grows", name, "transform2d.Scale.factor",
                  [(0, 0.3), (220, 1.0), (OPENING_TICKS, 1.9)]),
            track(f"{name}_turns", name, "transform2d.Rotation.angle",
                  [(0, turn), (OPENING_TICKS, turn + round(float(rng.uniform(-35, 35))))]),
        ]
    # Glows of colour in the gas, coming and going.
    for index, tint in enumerate(CLOUD_TINTS[:GLOW_COUNT]):
        name = f"glow_{index}"
        angle = math.radians(40 + index * 95)
        made += [
            entity(name, round(math.cos(angle) * (140 - BANG / 60 * 45)),
                   round(math.sin(angle) * (140 - BANG / 60 * 45)), {
                "tag.Tag": {"tag": name},
                "sprite2d.Sprite": {"atlas": "glow", "width": 1100, "height": 1100,
                                    "layer": -97, "alpha": 0, "additive": True, "unlit": True,
                                    "red": tint[0], "green": tint[1], "blue": tint[2]},
                "transform2d.Velocity": {"x": round(math.cos(angle) * 45, 1),
                                         "y": round(math.sin(angle) * 45, 1)}}),
            track(f"{name}_shows", name, "sprite2d.Sprite.alpha",
                  [(0, 0), (25 + index * 10, 170), (160 + index * 50, 120),
                   (330 + index * 60, 0)]),
        ]
    return made


def bang_light():
    """The light of the explosion: a white heart that stays, then fades out slowly; rays, two
    crowds turning each its way; a long flat streak and reflections, as through a lens."""
    made = [
        entity("core", 0, 0, {"tag.Tag": {"tag": "core"}, "sprite2d.Sprite": {
            "atlas": "bang_core", "width": 700, "height": 700, "layer": 50, "additive": True,
            "alpha": 0, "unlit": True}, "transform2d.Scale": {"factor": 0.5}}),
        track("core_grows", "core", "transform2d.Scale.factor",
              [(0, 0.3), (20, 1.1), (REVEAL[0], 1.25), (REVEAL[1], 0.5)]),
        track("core_fades", "core", "sprite2d.Sprite.alpha",
              [(0, 255), (REVEAL[0], 255), (REVEAL[1], 0)]),
    ]
    for name, tint, layer, scale, alpha, turn in (
            ("rays_a", (255, 255, 255), 49, [(0, 0.15), (30, 1.0), (320, 2.6)],
             [(0, 0), (6, 200), (140, 150), (380, 0)], 360),
            ("rays_b", (255, 200, 160), 48, [(10, 0.3), (60, 1.4), (380, 3.4)],
             [(10, 0), (35, 130), (210, 90), (430, 0)], -360)):
        made += [
            entity(name, 0, 0, {"tag.Tag": {"tag": name}, "sprite2d.Sprite": {
                "atlas": "bang_rays", "width": 1600, "height": 1600, "layer": layer,
                "alpha": 0, "additive": True, "unlit": True, "red": tint[0],
                "green": tint[1], "blue": tint[2]},
                "transform2d.Scale": {"factor": scale[0][1]}, "transform2d.Rotation": {}}),
            track(f"{name}_grows", name, "transform2d.Scale.factor", scale),
            track(f"{name}_shows", name, "sprite2d.Sprite.alpha", alpha),
            track(f"{name}_turns", name, "transform2d.Rotation.angle",
                  [(0, 0), (9000, turn)], smooth=False),
        ]
    made += [
        entity("streak", 0, 0, {"tag.Tag": {"tag": "streak"}, "sprite2d.Sprite": {
            "atlas": "flares", "frame": 0, "width": 3200, "height": 200, "layer": 52,
            "alpha": 0, "additive": True, "unlit": True}, "transform2d.Scale": {"factor": 0.4}}),
        track("streak_grows", "streak", "transform2d.Scale.factor",
              [(0, 0.4), (40, 1.0), (420, 1.3)]),
        track("streak_shows", "streak", "sprite2d.Sprite.alpha",
              [(0, 0), (12, 255), (200, 170), (430, 0)]),
    ]
    for index, (x, y, size, frame, tint) in enumerate((
            (190, 105, 110, 1, (255, 255, 255)), (340, 190, 60, 2, (200, 220, 255)),
            (-280, -155, 170, 1, (255, 200, 170)), (-130, -72, 46, 2, (220, 190, 255)))):
        name = f"ghost_{index}"
        made += [
            entity(name, x, y, {"tag.Tag": {"tag": name}, "sprite2d.Sprite": {
                "atlas": "flares", "frame": frame, "width": size * 4, "height": size,
                "layer": 53, "alpha": 0, "additive": True, "unlit": True, "red": tint[0],
                "green": tint[1], "blue": tint[2]}}),
            track(f"{name}_shows", name, "sprite2d.Sprite.alpha",
                  [(8, 0), (40, 120), (180, 90), (320, 0)]),
        ]
    return made


def later(made, ticks):
    """The tracks among made played that many ticks later (before its first key, a track
    leaves its field alone)."""
    for item in made:
        track_of = item["components"].get("tween2d.Track")
        if track_of and not track_of.get("loop"):
            for index in range(track_of["keys"]):
                track_of[f"t{index}"] += ticks
    return made


def screen_entity(name, x, y, sprite, scale=1.0):
    """A picture of the background that stays on the screen whatever the camera does: (x, y)
    from the middle of the screen, in world units at the camera's zoom at rest."""
    return entity(name, x, y, {"tag.Tag": {"tag": name}, "sprite2d.Sprite": sprite,
                               "sprite2d.Parallax": {"x": 0, "y": 0},
                               "transform2d.Scale": {"factor": scale}})


def arrival_planet():
    """He nears the planet of the tutorial (D24, D27): a point of light far off at the bottom
    right of the screen, that grows coming towards him until it fills the background, its lands,
    seas and mountains getting finer. Then the pivot: the planet slides down out of the screen, the sky after it, slower and slower, until it stops: the planet is
    below him now, he falls to it."""
    # (tick, x, y, scale): where the planet is on the screen and how big.
    # (The camera is still closer than at rest when it shows: 2.1 times, then 1.5 from 880.) It
    # comes slowly from far, then faster and faster as it nears (D30); it fills the screen as
    # the pivot starts, and hides the change of sky (SKY_CHANGE).
    keys = [(640, 400, 205, 0.006), (950, 360, 215, 0.06), (1150, 260, 240, 0.3),
            (1300, 120, 330, 1.6), (1420, 0, 700, 7.0), (ARRIVAL[1], 0, 2700, 10.0)]
    near_x = (PLANET_NEAR[0] + PLANET_NEAR[2]) / 2 * PLANET_W / 2
    near_y = (PLANET_NEAR[1] + PLANET_NEAR[3]) / 2 * PLANET_W / 2
    near_w = (PLANET_NEAR[2] - PLANET_NEAR[0]) * PLANET_W / 2
    near_h = (PLANET_NEAR[3] - PLANET_NEAR[1]) * PLANET_W / 2
    made = [
        screen_entity("planet", 400, 205, {
            "atlas": "planet", "width": PLANET_W * PLANET_MARGIN,
            "height": PLANET_W * PLANET_MARGIN, "layer": -96, "alpha": 0,
            "unlit": True}, 0.006),
        screen_entity("planet_near", 400, 205, {
            "atlas": "planet_near", "width": near_w, "height": near_h, "layer": -95,
            "alpha": 0, "unlit": True}, 0.006),
        # First a point of light, which lights up at once: the planet far off (its picture, a few
        # pixels wide, would flicker). As it nears, the disc takes its place.
        screen_entity("planet_dot", 400, 205, {
            "atlas": "glow", "width": PLANET_W * 1.6, "height": PLANET_W * 1.6, "layer": -95,
            "alpha": 0, "additive": True, "unlit": True, "red": 205, "green": 212,
            "blue": 228}, 0.006),
        track("planet_dot_shows", "planet_dot", "sprite2d.Sprite.alpha",
              [(640, 0), (646, 255), (820, 255), (870, 0)]),
        track("planet_shows", "planet", "sprite2d.Sprite.alpha", [(800, 0), (860, 255)]),
        track("planet_near_shows", "planet_near", "sprite2d.Sprite.alpha",
              [(1360, 0), (1440, 255)]),
    ]
    for name in ("planet", "planet_dot", "planet_near"):
        dx, dy = (near_x, near_y) if name == "planet_near" else (0, 0)
        made += [
            curve(f"{name}_x", name, "transform2d.Position.x",
                  [(t, round(x + dx * s, 1)) for t, x, y, s in keys]),
            curve(f"{name}_y", name, "transform2d.Position.y",
                  [(t, round(y + dy * s, 1)) for t, x, y, s in keys]),
            curve(f"{name}_grows", name, "transform2d.Scale.factor",
                  [(t, s) for t, x, y, s in keys]),
        ]
    return made


def arrival_sky():
    """The sky of the planet, behind it, a little bigger than the screen and higher; it comes
    down with the pivot and stops where it is when he falls (as the tutorial starts: the same
    picture, no cut)."""
    veil_x, veil_y = -0.06 * VIEW_W / 2, -0.06 * (ARRIVAL_Y - ARRIVAL_CAMERA_DY)
    # (the tutorial's veil, seen from its camera at the start: the same place on the screen)
    return [
        screen_entity("sky_t", 0, sky_slide(0), {
            "atlas": "sky_big", "width": VIEW_W * SKY_WIDE, "height": VIEW_H * SKY_TALL,
            "layer": -118, "alpha": 0, "unlit": True}),
        # As in the tutorial, a veil of gas lit by him in the dark (light2d).
        screen_entity("veil_t", round(veil_x, 1), round(veil_y + sky_slide(0), 1), {
            "atlas": "veil", "width": 1600 * 1.6 * VEIL_BIG, "height": 900 * 1.6 * VEIL_BIG,
            "layer": -95,
            "alpha": 0}),
        track("sky_t_shows", "sky_t", "sprite2d.Sprite.alpha", [(SKY_CHANGE[0], 0), (SKY_CHANGE[1], 255)]),
        track("veil_t_shows", "veil_t", "sprite2d.Sprite.alpha", [(SKY_CHANGE[0], 0), (SKY_CHANGE[1], 200)]),
        # It comes down with the pivot, then goes up as he falls, until he lands (the tutorial
        # goes on with it: one motion).
        track("sky_t_comes", "sky_t", "transform2d.Position.y",
              [(tick, sky_slide(tick)) for tick in SKY_SLIDE_TICKS]),
        track("veil_t_comes", "veil_t", "transform2d.Position.y",
              [(tick, round(veil_y + sky_slide(tick), 1)) for tick in SKY_SLIDE_TICKS]),
    ]


def big_bang_seed():
    """Before the explosion (D24, D30): black for a while; a point of light comes, slowly; it
    stays, still; then it trembles, a little, then more and more; then it bursts."""
    show, still, tremble, more = SEED
    shake_x = [(0, 0), (2, 2.5), (4, -2), (6, 1.5), (8, -2.5), (10, 0)]
    shake_y = [(0, 0), (3, -2), (5, 2.5), (7, -1.5), (9, 2), (11, 0)]

    def trembling(name, field, keys, size, action):
        return track(name, "seed", field, [(t, round(v * size, 2)) for t, v in keys],
                     start=action, smooth=False, loop=True)
    return [
        entity("seed", 0, 0, {"tag.Tag": {"tag": "seed"}, "sprite2d.Sprite": {
            "atlas": "glow", "width": 60, "height": 60, "layer": 51, "alpha": 0,
            "additive": True, "unlit": True}, "transform2d.Scale": {"factor": 0.15}}),
        track("seed_shows", "seed", "sprite2d.Sprite.alpha",
              [(show, 0), (still, 255), (BANG, 255), (BANG + 1, 0)]),
        track("seed_grows", "seed", "transform2d.Scale.factor",
              [(show, 0.15), (still, 0.35), (tremble, 0.4), (BANG - 15, 0.9), (BANG, 0.7)]),
        # Still, then it trembles: a little, then more (the later track wins).
        entity("seed_timer", 0, 0, {"tween2d.Track": {
            "field": "transform2d.Position.x", "keys": 3, "t0": 0, "v0": 0, "t1": tremble,
            "v1": 1, "t2": more, "v2": 2, "end_action": "seed_trembles_more"}}),
        entity("seed_timer_first", 0, 0, {"tween2d.Track": {
            "field": "transform2d.Position.x", "keys": 2, "t0": 0, "v0": 0, "t1": tremble,
            "v1": 1, "end_action": "seed_trembles"}}),
        trembling("seed_trembles_x", "transform2d.Position.x", shake_x, 0.4, "seed_trembles"),
        trembling("seed_trembles_y", "transform2d.Position.y", shake_y, 0.4, "seed_trembles"),
        trembling("seed_trembles_more_x", "transform2d.Position.x", shake_x, 1.0,
                  "seed_trembles_more"),
        trembling("seed_trembles_more_y", "transform2d.Position.y", shake_y, 1.0,
                  "seed_trembles_more"),
        # The camera trembles with it, more and more, and is thrown by the explosion.
        track("seed_shakes", "camera", "camera2d.CameraShake.strength",
              [(tremble, 0), (BANG, 7), (BANG + 1, 34), (BANG + 70, 0)]),
    ]


def opening():
    """The opening (GDD §2, D23, D24): black, a point that grows and trembles; an explosion,
    rays and reflections, clouds of gas in every colour flying out with rocks; the colours go out
    in turn, the sky builds up. The white light of its heart fades out slowly: far off in it,
    him. He grows nearer and wanders to the planet of the tutorial, which grows behind him until
    it fills the background; the pivot: it slides down, the sky after it, which stops; he falls
    (the tutorial's scene, the same picture: no cut)."""
    fall_first, fall_count = hero_frames("fall")
    hero_light = hero_entity(0, 0)["components"]["light2d.Light"]
    made = [
        # The skies stay on the screen, the screen's size whatever the zoom. Black after the
        # flash (nothing behind: true black); the gas and the stars come in turn.
        entity("void", 0, 0, {"tag.Tag": {"tag": "void"}, "sprite2d.Sprite": {
            "atlas": "plain", "width": SCREEN_W * 2, "height": SCREEN_H * 2,
            "layer": -120, "unlit": True, "red": 0, "green": 0, "blue": 0},
            "sprite2d.Parallax": {"x": 0, "y": 0}, "transform2d.Scale": {"factor": 1}}),
        entity("nebula", 0, 0, {"tag.Tag": {"tag": "nebula"}, "sprite2d.Sprite": {
            "atlas": "veil", "width": SCREEN_W * 1.4, "height": SCREEN_H * 1.4, "layer": -105,
            "alpha": 0, "unlit": True}, "sprite2d.Parallax": {"x": 0, "y": 0},
            "transform2d.Scale": {"factor": 1}}),
        entity("nebula_colour", 0, 0, {"tag.Tag": {"tag": "nebula_colour"},
                                       "sprite2d.Sprite": {
            "atlas": "veil_colour", "width": SCREEN_W * 1.4, "height": SCREEN_H * 1.4,
            "layer": -104, "alpha": 0, "unlit": True}, "sprite2d.Parallax": {"x": 0, "y": 0},
            "transform2d.Scale": {"factor": 1}}),
        entity("flash", 0, 0, {"tag.Tag": {"tag": "flash"}, "sprite2d.Sprite": {
            "atlas": "glow", "width": 300, "height": 300, "layer": 51, "additive": True,
            "unlit": True, "alpha": 0}, "transform2d.Scale": {"factor": 0.2}}),
        # The camera stays on him: on the heart of the explosion first, where he is. At the end,
        # as the tutorial's camera has him: it follows him the same way, the same light, the
        # same effects (the tutorial takes over as he falls: one motion).
        entity("camera", 0, 0, {"tag.Tag": {"tag": "camera"},
                                "camera2d.Camera": {"zoom": 1.3 * ZOOM},
                                "camera2d.CameraShake": {"strength": 0, "decay": 3,
                                                         "speed": 30},
                                "camera2d.CameraFollow": {"stiffness": 0.06, "look_ahead": 0.25},
                                "light2d.Ambient": {"red": 92, "green": 94, "blue": 106},
                                "postfx.Effects": {"bloom": 0.8, "vignette": 0.5,
                                                   "vignette_size": 0.4, "grain": 0.05,
                                                   "rays": 0, "rays_x": 0.5, "rays_y": 0.08,
                                                   "rays_length": 0.22}}),
        # Him, in the heart of the explosion: a speck in the white light, his limbs moving.
        entity("wanderer", 0, 0, {"tag.Tag": {"tag": "wanderer"}, "sprite2d.Sprite": {
            "atlas": "hero", "frame": fall_first, "width": CELL, "height": CELL, "layer": 45,
            "alpha": 0, "unlit": True}, "sprite2d.SpriteAnimation": {
                "first_frame": fall_first, "frame_count": fall_count, "ticks_per_frame": 3,
                "looping": True},
            "light2d.Light": dict(hero_light), "camera2d.CameraTarget": {},
            "transform2d.Velocity": {}, "gravity2d.Gravity": {"y": 0, "terminal_speed": 1100},
            "transform2d.Scale": {"factor": 0.02}, "transform2d.Rotation": {"angle": -20}}),
        cover("whiteout"),
    ]
    for name, atlas, layer, additive in (("gas", "gas", -112, False),
                                         ("gas_colour", "gas_colour", -111, False),
                                         ("stars_4", "stars_4", -110, True),
                                         ("stars_3", "stars_3", -109, True),
                                         ("stars_2", "stars_2", -108, True),
                                         ("stars_1", "stars_1", -107, True)):
        sprite = {"atlas": atlas, "width": SCREEN_W * SKY_MARGIN,
                  "height": SCREEN_H * SKY_MARGIN, "layer": layer, "alpha": 0, "unlit": True}
        if additive:
            sprite["additive"] = True
        made.append(entity(name, 0, 0, {"tag.Tag": {"tag": name}, "sprite2d.Sprite": sprite,
                                        "sprite2d.Parallax": {"x": 0, "y": 0},
                                        "transform2d.Scale": {"factor": 1}}))
    for name in ("void", "nebula", "nebula_colour", "gas", "gas_colour", "stars_1", "stars_2",
                 "stars_3", "stars_4"):
        made.append(track(f"{name}_covers", name, "transform2d.Scale.factor",
                          [(tick, round(1 / zoom, 4)) for tick, zoom in OPENING_ZOOM]))
    # New stars light up one by one all over the black, and fade into the sky that builds.
    made.append(entity("births", 0, 0, {"tag.Tag": {"tag": "births"}, "particles2d.Emitter": {
        "rate": 0, "lifetime": 3.5, "lifetime_spread": 1.5, "speed": 0, "size": 5,
        "end_size": 2, "red": 240, "green": 244, "blue": 255, "alpha": 255, "fade": True,
        "additive": True, "unlit": True, "layer": -100, "area_width": SCREEN_W * 1.4,
        "area_height": SCREEN_H * 1.4, "max": 400}}))
    # Sparks of every colour fly out, and go out in turn; the grey stays longest.
    for index, (name, colour) in enumerate(FRAGMENT_COLOURS + [("grey", (200, 200, 200))]):
        made += [
            entity(f"burst_{name}", 0, 0, {"tag.Tag": {"tag": f"burst_{name}"},
                                           "particles2d.Emitter": {
                "rate": 0, "burst": 160, "active": False,
                "lifetime": 2.2 + 0.6 * index if name != "grey" else 9,
                "lifetime_spread": 0.5, "speed": 440, "speed_spread": 320, "spread": 360,
                "drag": 0.45, "wander": 30, "size": 7, "end_size": 2.5, "red": colour[0],
                "green": colour[1], "blue": colour[2], "alpha": 255, "fade": True,
                "additive": True, "unlit": True, "layer": 40, "max": 180}}),
            track(f"burst_{name}_goes", f"burst_{name}", "particles2d.Emitter.active",
                  [(0, 1)], smooth=False),
        ]
    made += bang_light() + bang_clouds() + arrival_planet() + arrival_sky()
    made += [
        track("flash_grows", "flash", "transform2d.Scale.factor", [(0, 0.2), (30, 5)]),
        track("flash_fades", "flash", "sprite2d.Sprite.alpha", [(0, 255), (60, 0)]),
        # Black, then the sky builds up: a few bright stars, then more and more, new ones
        # lighting up all over; the gas of the universe in colours, which then go out: black
        # and white is left. Near the planet, its own sky takes their place.
        track("births_come", "births", "particles2d.Emitter.rate",
              [(70, 0), (110, 60), (380, 60), (470, 0)]),
        track("stars_1_come", "stars_1", "sprite2d.Sprite.alpha",
              [(80, 0), (170, 255), (SKY_CHANGE[0], 255), (SKY_CHANGE[1], 0)]),
        track("stars_2_come", "stars_2", "sprite2d.Sprite.alpha",
              [(150, 0), (250, 255), (SKY_CHANGE[0], 255), (SKY_CHANGE[1], 0)]),
        track("stars_3_come", "stars_3", "sprite2d.Sprite.alpha",
              [(230, 0), (340, 255), (SKY_CHANGE[0], 255), (SKY_CHANGE[1], 0)]),
        track("stars_4_come", "stars_4", "sprite2d.Sprite.alpha",
              [(310, 0), (440, 230), (SKY_CHANGE[0], 230), (SKY_CHANGE[1], 0)]),
        track("gas_colour_comes", "gas_colour", "sprite2d.Sprite.alpha",
              [(170, 0), (290, 255), (340, 255), (480, 0)]),
        track("nebula_colour_comes", "nebula_colour", "sprite2d.Sprite.alpha",
              [(200, 0), (300, 230), (350, 230), (490, 0)]),
        track("gas_comes", "gas", "sprite2d.Sprite.alpha",
              [(330, 0), (480, 255), (SKY_CHANGE[0], 255), (SKY_CHANGE[1], 0)]),
        track("dust_comes", "nebula", "sprite2d.Sprite.alpha",
              [(340, 0), (520, 210), (SKY_CHANGE[0], 210), (SKY_CHANGE[1], 0)]),
        # Out of the white light, far: he grows nearer, the camera closing in on him; he
        # wanders, turning slowly, and ends upright, his feet to the planet.
        track("wanderer_shows", "wanderer", "sprite2d.Sprite.alpha", [(0, 255)], smooth=False),
        track("wanderer_nears", "wanderer", "transform2d.Scale.factor",
              [(0, 0.02), (REVEAL[0], 0.02), (REVEAL[1], 0.25), (WANDER, 1.0)]),
        track("wanderer_turns", "wanderer", "transform2d.Rotation.angle",
              [(0, -20), (WANDER, 15), (1000, -12), (1250, 6), (ARRIVAL[0], 0)]),
        # He drifts, slowly; then stops drifting: the planet pulls him down, he falls.
        track("wanderer_drifts", "wanderer", "transform2d.Velocity.x",
              [(WANDER, 0), (WANDER + 150, 28), (ARRIVAL[0], 28), (ARRIVAL_PULL - 20, 0)]),
        track("wanderer_pulled", "wanderer", "gravity2d.Gravity.y",
              [(ARRIVAL_PULL - 1, 0), (ARRIVAL_PULL, 1800)], smooth=False),
        # His limbs at the pace of the tutorial's fall, before the end, and at the start of their
        # loop as the tutorial takes over (its animation starts there).
        track("wanderer_pace", "wanderer", "sprite2d.SpriteAnimation.ticks_per_frame",
              [(ARRIVAL[0], 3), (ARRIVAL[0] + 1, 1)], smooth=False),
        track("wanderer_loop", "wanderer", "sprite2d.SpriteAnimation.elapsed",
              [(OPENING_TICKS - fall_count, 0), (OPENING_TICKS, fall_count)], smooth=False),
        track("camera_zoom", "camera", "camera2d.Camera.zoom", OPENING_ZOOM),
        # Where the tutorial's camera has him: a little left and below the middle; then it
        # follows him as it does (a dead zone, a firmer hold while he falls).
        track("camera_aims_x", "camera", "camera2d.CameraFollow.offset_x",
              [(ARRIVAL[0], 0), (ARRIVAL_PULL - 10, ARRIVAL_CAMERA_DX)]),
        track("camera_aims_y", "camera", "camera2d.CameraFollow.offset_y",
              [(ARRIVAL[0], 0), (ARRIVAL_PULL - 10, -40)]),
        track("camera_dead_x", "camera", "camera2d.CameraFollow.dead_x",
              [(ARRIVAL_PULL - 1, 0), (ARRIVAL_PULL, 30)], smooth=False),
        track("camera_dead_y", "camera", "camera2d.CameraFollow.dead_y",
              [(ARRIVAL_PULL - 1, 0), (ARRIVAL_PULL, 60)], smooth=False),
        track("camera_holds", "camera", "camera2d.CameraFollow.stiffness",
              [(ARRIVAL_PULL - 30, 0.06), (ARRIVAL_PULL, 0.25)]),
        track("camera_bloom", "camera", "postfx.Effects.bloom", [(ARRIVAL[0], 0.8),
                                                                (ARRIVAL[1], 0.45)]),
        track("camera_vignette", "camera", "postfx.Effects.vignette",
              [(ARRIVAL[0], 0.5), (ARRIVAL[1], BASE_VIGNETTE)]),
        track("camera_vignette_size", "camera", "postfx.Effects.vignette_size",
              [(ARRIVAL[0], 0.4), (ARRIVAL[1], BASE_VIGNETTE_SIZE)]),
        track("camera_rays", "camera", "postfx.Effects.rays", [(ARRIVAL[0], 0),
                                                              (ARRIVAL[1], 0.22)]),
    ]
    later(made, BANG)
    made += big_bang_seed() + [
        # The end: the tutorial, he falls to the ground (the same picture); or, Escape, the
        # tutorial at once.
        entity("to_arrival", 0, 0, {"scene_switch.GoToScene": {
            "scene": "arrival", "after_ticks": BANG + OPENING_TICKS}}),
        entity("to_tutorial", 0, 0, {"scene_switch.GoToScene": {
            "scene": "tutorial", "use_action": True, "action": "skip"}}),
    ]
    return made


# ---------------------------------------------------------------------------------------------
# The Blue (phase 4, fiche Bleu): its power, its structure (the Observatory), its fragment

def power_bits(*names):
    """The set of powers (loadout.Kit.unlocked): one bit for each, in the order of POWERS."""
    return sum(1 << POWERS.index(name) for name in names)


START_POWERS = power_bits("black", "white")
# The fragments he has (scene_switch.Persistent, KEPT): the powers his hands may hold.
FRAGMENTS_TAG = "fragments"
# What the Blue costs (fiche Bleu: faible, continu): Echo a second while a hand perceives.
BLUE_SENSE_COST = 0.6
# What it finds, by the colour of the other hand (fiche Bleu: the deposits of that colour).
SEEKS = [("black", "seek_matter"), ("white", "seek_carbon"), ("blue", "seek_blue"),
         ("green", "seek_green")]
SEEK_TAGS = [tag for _, tag in SEEKS] + ["sought"]
# Which prefab is found by which sense (their tag, when they have none of their own).
SEEK_PREFABS = {"rock_lying": "seek_matter", "ore_buried": "seek_matter",
                "fossil": "seek_carbon", "fossil_buried": "seek_carbon",
                "fossil_lying": "seek_carbon", "crystal_buried": "seek_carbon",
                "blue_cloud": "seek_blue", "blue_ore": "seek_blue"}


def fragments_holder():
    """The fragments he has (a bit for each power his hands may hold): kept from scene to scene;
    played on its own, a scene starts with the Black and the White."""
    return [entity(FRAGMENTS_TAG, 0, 0, {"tag.Tag": {"tag": FRAGMENTS_TAG},
                                         "rules.Number": {"value": START_POWERS}})] + \
        fragments_saved()


def fragments_saved():
    """The fragments are saved as he gets them, and given back when the game is played again
    (records restore); New game forgets them (on the title, where they are not)."""
    return [entity("fragments_saved", 0, 0, {"records.Record": {
        "key": "fragments", "source": FRAGMENTS_TAG, "field": "rules.Number.value",
        "restore": True, "forget": "new_game"}})]


# The stocks of the colours other than the Black and the White are saved (Q3, T6): played again,
# the game gives them back as they were. (The Black and the White are his life: not saved.)
SAVED_STOCKS = ["blue", "green", "red", "yellow", "orange", "violet", "pink"]


def stocks_saved():
    """Each stock of SAVED_STOCKS is saved as it is (records current) and given back when the game
    is played again; New game forgets them (on the title, where they are not)."""
    return [entity(f"stock_{kind}_saved", 0, 0, {"records.Record": {
        "key": f"stock_{kind}", "source": kind, "field": "reserve.Reserve.amount",
        "restore": True, "current": True, "forget": "new_game"}}) for kind in SAVED_STOCKS]


def colours_unlocked(offer=True):
    """His hands hold what his fragments give (the kit follows the fragments). Once he has more
    than the Black and the White, the colours can be changed (Shift and a button, the wheel).
    Without offer (the test grounds of each power, whose saves give a power on its own), the
    colours of the open tiers are not held grey."""
    follow = {"name": "kit_follows_fragments", "components": {"bind.Bind": {
        "source": "rules.Number.value", "from": FRAGMENTS_TAG, "target": "loadout.Kit.unlocked",
        "onto": "kit", "copy": True}}}
    # The colours of an open tier are held before they are his, grey, without effect (D3): the
    # Blue with one of them in the other hand finds its resource (fiches, "cycle d'un fragment").
    # The tiers open in their order, so each sets all the colours open so far.
    offered = []
    tiers = (("green", "red", "yellow"), ("orange", "violet"), ("pink",)) if offer else ()
    for tier, colours in enumerate(tiers):
        opens = TIER_OPENS[colours[0]]
        shown = power_bits(*[colour for colour in POWERS[3:9]
                             if TIER_OPENS[colour] <= opens])
        offered += [raw_watch(f"tier_{tier + 2}_watch", FRAGMENTS_TAG, "rules.Number.value",
                              f"tier_{tier + 2}_opens", low=opens),
                    on(f"tier_{tier + 2}_offered", f"tier_{tier + 2}_opens", "kit",
                       "loadout.Kit.offered", shown)]
    return [follow, *offered,
            raw_watch("colours_open_watch", FRAGMENTS_TAG, "rules.Number.value", "colours_open",
                      low=START_POWERS + 1),
            on("colours_change", "colours_open", "kit", "loadout.Kit.change",
               ACTIONS.index("change")),
            on("colours_wheel", "colours_open", "kit", "ui.Wheel.action",
               ACTIONS.index("change"))]


# The colours come back to the trees (ARBRES.md C1): Limbo, then Ori colour by colour. Their
# leaves and their wood are of the Green (fiche Vert: "la vie verte paraît grise, comme
# pétrifiée"), the leaves first, the wood after (ARBRES.md); what glows in them, of the Yellow
# (lumière chaude). Each fades in over a few seconds once its fragment is his; on a new planet
# they are there at once.
PALETTES = [("leaf", "green", 0.012), ("wood", "green", 0.005), ("glow", "yellow", 0.012)]
COLOUR_SCALE = 1000  # the eased number of a palette, 0 to this


def palettes():
    """For each colour of the trees: a goal (whether its fragment is his: a bit of the
    fragments) and a palette (plant2d.Palette) that eases toward it (follow2d)."""
    made = []
    for power in sorted({power for _, power, _ in PALETTES}):
        made.append(entity(f"goal_{power}", 0, 0, {
            "tag.Tag": {"tag": f"goal_{power}"},
            "bind.Bind": {"source": "rules.Number.value", "from": FRAGMENTS_TAG,
                          "target": "transform2d.Position.x", "mask": power_bits(power),
                          "low": 0, "high": 1, "out_low": 0, "out_high": COLOUR_SCALE}}))
    for matter, power, ease in PALETTES:
        name = f"palette_{matter}"
        made += [entity(name, 0, 0, {
                     "tag.Tag": {"tag": name},
                     "follow2d.Follow": {"target": f"goal_{power}", "stiffness": ease},
                     "plant2d.Palette": {},
                     "bind.Bind": {"source": "transform2d.Position.x",
                                   "target": f"plant2d.Palette.{matter}_colour",
                                   "low": 0, "high": COLOUR_SCALE, "out_low": 0, "out_high": 1}}),
                 # (At once as the scene begins: only a fragment taken here fades in.)
                 track(f"{name}_at_once", name, "follow2d.Follow.stiffness",
                       [(0, 1), (3, 1), (4, ease)], smooth=False, let_go=True)]
    # (A test: F11 gives the colours of the trees, ARBRES.md.)
    made.append(on("dev_colours_given", "dev_colours", FRAGMENTS_TAG, "rules.Number.value",
                   power_bits("black", "white", "blue", "green", "yellow")))
    return made


BLUE_SKY = 170  # the alpha of the blue veil of space, once the Blue is his
COLD_STARS = (196, 220, 255)  # the sky's tint then: cold stars


# The colours come back to the universe (GDD §13: "chaque fragment ajoute sa couleur à
# l'univers, petit à petit"; Martin, 17 December 2026: the transitions must be seen). Each colour
# has its nebulae in the sky (fiches, "Couleurs ajoutées": nébuleuses bleutées, aurores vertes,
# tempêtes pourpres, halos dorés, crépuscules, nébuleuses violettes, le rose); the Blue colder
# stars too. Once its fragment is his, the first time he is back in space a wave of its colour
# leaves him: a ring that crosses the sky, its sparks, a flash, the camera far back, and its
# nebulae fade in behind it. What was shown is saved (shown_{colour}): the wave plays once.
UNIVERSE_COLOURS = {"blue": (90, 150, 255), "green": (70, 230, 150), "red": (230, 50, 90),
                    "yellow": (255, 200, 90), "orange": (255, 140, 60),
                    "violet": (160, 90, 245), "pink": (255, 120, 200)}
# Its nebulae: (x, y from the middle of the view, size, alpha, a picture of the clouds).
UNIVERSE_NEBULAE = {
    "blue": [(-430, -170, 950, 120, 0), (470, 230, 760, 100, 1)],
    "green": [(400, -250, 820, 110, 2), (-520, 270, 680, 100, 3)],
    "red": [(80, 310, 780, 110, 1), (-160, -320, 640, 95, 0)],
    "yellow": [(580, -40, 680, 105, 3), (-610, -30, 720, 100, 2)],
    "orange": [(-260, 120, 620, 90, 0), (260, -120, 580, 90, 1)],
    "violet": [(0, -60, 1150, 85, 2), (630, 330, 520, 100, 3)],
    "pink": [(-630, -330, 520, 100, 1), (150, 80, 920, 85, 0)]}
UNIVERSE_EASE = 0.007  # how fast its colour comes (a share a tick): 95 % in about 7 seconds
UNIVERSE_WAITS = 130  # ticks before it begins: the screen is back from black, the camera back
WAVE_RING = 5600  # how wide the ring of a wave grows, in world units
WAVE_TICKS = 300


def colour_universe():
    """For each colour after the Black and the White: a goal (whether its fragment is his), what
    is shown of it (eased toward the goal, saved), its nebulae and its wave."""
    made = []
    for colour, tint in UNIVERSE_COLOURS.items():
        goal, shown, wave = f"goal_{colour}", f"{colour}_shown", f"{colour}_wave"
        made += [
            entity(goal, 0, 0, {
                "tag.Tag": {"tag": goal},
                "bind.Bind": {"source": "rules.Number.value", "from": FRAGMENTS_TAG,
                              "target": "transform2d.Position.x", "mask": power_bits(colour),
                              "low": 0, "high": 1, "out_low": 0, "out_high": COLOUR_SCALE}}),
            entity(shown, 0, 0, {
                "tag.Tag": {"tag": shown},
                "follow2d.Follow": {"target": goal, "stiffness": 0}}),
            track(f"{shown}_waits", shown, "follow2d.Follow.stiffness",
                  [(0, 0), (UNIVERSE_WAITS, 0), (UNIVERSE_WAITS + 1, UNIVERSE_EASE)],
                  smooth=False, let_go=True),
            entity(f"{shown}_saved", 0, 0, {"records.Record": {
                "key": f"shown_{colour}", "source": shown, "field": "transform2d.Position.x",
                "restore": True, "current": True, "forget": "new_game"}}),
            raw_watch(f"{wave}_watch", shown, "transform2d.Position.x", wave, low=1,
                      high=COLOUR_SCALE * 0.8, once=True)]
        for index, (x, y, size, alpha, frame) in enumerate(UNIVERSE_NEBULAE[colour]):
            nebula = f"nebula_{colour}_{index}"
            made += [
                entity(nebula, x, y, {
                    "tag.Tag": {"tag": nebula},
                    "sprite2d.Sprite": {"atlas": "clouds", "frame": frame, "width": size,
                                        "height": size, "layer": LAYERS["sky"] + 3,
                                        "unlit": True, "additive": True, "alpha": 0,
                                        "red": tint[0], "green": tint[1], "blue": tint[2]},
                    "sprite2d.Parallax": {"x": 0.01, "y": 0.01, "from_here": True,
                                          "zoom": ZOOM},
                    "transform2d.Rotation": {"angle": index * 70},
                    "bind.Bind": {"source": "transform2d.Position.x", "from": shown,
                                  "target": "sprite2d.Sprite.alpha", "low": 0,
                                  "high": COLOUR_SCALE, "out_low": 0, "out_high": alpha}}),
                # (It turns, very slowly: a gas alive.)
                track(f"{nebula}_turns", nebula, "transform2d.Rotation.angle",
                      [(0, index * 70), (20000 + 3000 * index, index * 70 + 360)],
                      smooth=False, loop=True)]
        made += colour_wave(colour, tint)
    made.append(entity("blue_veil", 0, 0, {
        "tag.Tag": {"tag": "blue_veil"},
        "sprite2d.Sprite": {"atlas": "veil_colour", "width": 1600 * 1.7, "height": 900 * 1.7,
                            "layer": LAYERS["sky"] + 6, "unlit": True, "alpha": 0,
                            "red": 120, "green": 170, "blue": 255, "additive": True},
        "sprite2d.Parallax": {"x": 0.05, "y": 0.05, "zoom": ZOOM},
        "bind.Bind": {"source": "transform2d.Position.x", "from": "blue_shown",
                      "target": "sprite2d.Sprite.alpha", "low": 0, "high": COLOUR_SCALE,
                      "out_low": 0, "out_high": BLUE_SKY}}))
    for channel, cold in zip(("red", "green"), COLD_STARS):
        made.append(bind(f"stars_cold_{channel}", "blue_shown", "transform2d.Position.x",
                         f"sprite2d.Sprite.{channel}", 0, COLOUR_SCALE, 255, cold, 1, onto="sky"))
    return made


def colour_wave(colour, tint):
    """The wave of a colour (its fragment just his): two rings of it that leave him and cross
    the sky, its sparks thrown all round, a flash, a chord, and the camera far back while it
    goes, then back to him."""
    wave = f"{colour}_wave"
    light = tuple(min(255, c + 70) for c in tint)
    made = []
    for index, (late, wide, strong) in enumerate(((0, WAVE_RING, 255), (40, WAVE_RING * 0.7, 150))):
        ring = f"{wave}_ring_{index}"
        made += [
            entity(ring, 0, 0, {
                "tag.Tag": {"tag": ring},
                "follow2d.Follow": {"target": "hero", "stiffness": 1},
                "sprite2d.Sprite": {"atlas": "colour_ring", "width": 0, "height": 0,
                                    "layer": LAYERS["hero"] - 3, "unlit": True,
                                    "additive": True, "alpha": 0, "red": light[0],
                                    "green": light[1], "blue": light[2]}}),
            track(f"{ring}_grows", ring, "sprite2d.Sprite.width",
                  [(late, 40), (late + WAVE_TICKS, wide)], start=wave, let_go=True),
            track(f"{ring}_grows_high", ring, "sprite2d.Sprite.height",
                  [(late, 40), (late + WAVE_TICKS, wide)], start=wave, let_go=True),
            track(f"{ring}_fades", ring, "sprite2d.Sprite.alpha",
                  [(late, 0), (late + 12, strong), (late + WAVE_TICKS * 11 // 20, round(strong * 0.7)),
                   (late + WAVE_TICKS, 0)], start=wave, let_go=True)]
    sparks = f"{wave}_sparks"
    made += [
        entity(sparks, 0, 0, {
            "tag.Tag": {"tag": sparks},
            "follow2d.Follow": {"target": "hero", "stiffness": 1},
            "particles2d.Emitter": {
                "rate": 0, "lifetime": 2.6, "lifetime_spread": 0.8, "speed": 420,
                "speed_spread": 300, "spread": 360, "drag": 0.8, "size": 9, "end_size": 1,
                "red": light[0], "green": light[1], "blue": light[2], "alpha": 255,
                "fade": True, "additive": True, "unlit": True, "layer": LAYERS["hero"] + 4,
                "max": 500}}),
        track(f"{sparks}_burst", sparks, "particles2d.Emitter.rate",
              [(0, 0), (2, 1400), (40, 0)], start=wave, let_go=True),
        cover(f"{wave}_flash", 0, light),
        track(f"{wave}_flashes", f"{wave}_flash", "sprite2d.Sprite.alpha",
              [(0, 0), (6, 70), (90, 0)], start=wave, let_go=True),
        track(f"{wave}_far", "camera", "camera2d.Camera.zoom",
              [(0, SPACE_ZOOM), (140, SPACE_ZOOM * 0.42), (430, SPACE_ZOOM * 0.42),
               (600, SPACE_ZOOM)], start=wave, let_go=True),
        entity(f"{wave}_chord", 0, 0, {"sound.Sound": {"sound": "barrier_spawn",
                                                       "action": wave, "volume": 1.0,
                                                       "pitch": 0.3}}),
        entity(f"{wave}_chord_high", 0, 0, {"sound.Sound": {"sound": "barrier_spawn",
                                                            "action": wave, "volume": 0.6,
                                                            "pitch": 0.6}})]
    return made


def colour_ring():
    """The ring of a wave of colour: a bright soft line, frayed by wisps, a faint glow inside it;
    white, to be tinted."""
    n = 512
    y, x = np.mgrid[0:n, 0:n].astype(np.float64)
    u, v = (x - n / 2 + 0.5) / (n / 2), (y - n / 2 + 0.5) / (n / 2)
    r = np.hypot(u, v)
    wisps = ridged(n, n, 312, 60, 5, 0.6, warp=30)
    line = np.exp(-((r - 0.88) / 0.012) ** 2)
    blur = np.exp(-((r - 0.86) / 0.06) ** 2) * (0.1 + 0.45 * wisps ** 2)
    inside = np.clip(r / 0.88, 0, 1) ** 6 * 0.1 * (r < 0.88)
    alpha = np.clip(line * (0.75 + 0.4 * wisps) + blur + inside, 0, 1) * np.clip((1 - r) * 12, 0, 1)
    white = np.full((n, n), 255.0)
    return to_image(np.dstack([white, white, white]), alpha)


# The colours of each kind of tree (ARBRES.md: Ori): wood, leaves, what glows.
TREE_WOOD = (112, 84, 62)
TREE_LEAF = (78, 150, 70)
TREE_GLOW = (255, 214, 130)
TREE_COLOUR_DEPTH = 0.5  # the colours of wood and leaves, as dark as the greys they replace
TREE_COLOURS = {
    "birch": {"wood": (222, 216, 200), "leaf": (150, 196, 80)},
    "pines": {"leaf": (44, 112, 76)}, "crooked_pine": {"leaf": (52, 116, 84)},
    "willow": {"leaf": (124, 176, 90)}, "acacia": {"leaf": (150, 164, 62)},
    "baobab": {"wood": (156, 122, 96)}, "mangrove": {"leaf": (60, 128, 84)},
    "dead": {"wood": (96, 80, 70)}, "charred": {"wood": (60, 48, 44)},
    "fronds": {"leaf": (96, 168, 66)},
    "mushroom": {"wood": (226, 210, 196), "leaf": (168, 92, 196), "glow": (120, 220, 255)},
    "bulbs": {"glow": (255, 170, 90)}, "lantern": {"glow": (255, 200, 110)},
    "crystal_tree": {"wood": (150, 172, 214), "leaf": (124, 204, 255),
                     "glow": (170, 230, 255)},
    "coral": {"wood": (232, 150, 140), "leaf": (240, 110, 124)},
    "spiral": {"leaf": (110, 200, 170)},
}


def tree_colours(kind, ink):
    """The colours of a tree of a kind, and its ink (plant2d: the silhouette's dark, which its
    colours take back as they show)."""
    own = TREE_COLOURS.get(kind, {})
    made = {"ink": round(ink, 3)}
    for matter, default in (("wood", TREE_WOOD), ("leaf", TREE_LEAF), ("glow", TREE_GLOW)):
        red, green, blue = own.get(matter, default)
        # (Its grey becomes its colour: the lights of its masses and its edges, lighter still.)
        if matter != "glow":
            red, green, blue = (round(channel * TREE_COLOUR_DEPTH) for channel in (red, green, blue))
        made.update({f"{matter}_red": red, f"{matter}_green": green, f"{matter}_blue": blue})
    return made


# ---------------------------------------------------------------------------------------------
# The Watchers (fiche Bleu: "les Veilleurs, qui vivent dans des observatoires et fuient le
# personnage"; ROADMAP, phase 4.6): the first civilisation, and what all of them share. Their
# outposts lie under the ground of some planets, made of rooms laid by hand and chosen at random
# (GDD: "pièces faites main, placées et agencées au hasard"): steps down, a hall, the heart. Pale
# beings float in them and keep clear of him; at the heart, a fresco, which only the Yellow's
# light will show (GDD §11). He may leave them in peace, or take them: the harvest gives their
# Echo, a black hole swallows them for nothing (GDD: "les détruire ou les laisser en paix").

WATCHER = 96  # the picture of a watcher
FRESCO = (640, 300)  # the picture of a fresco
OUTPOSTS = {"plain": (7000, 0.3), "highlands": (7000, 0.35), "forest": (7000, 0.3),
            "veins": (4200, 0.6), "shore": (7000, 0.25), "caverns": (7000, 0.3)}
OUTPOST_KINDS = 3  # outposts laid out differently
WATCHER_FEAR = 320  # they keep this far from him
WATCHER_ECHO = 12  # what one gives to the harvest
WATCHER_SIZE = (44, 60)
WATCHER_LIGHT = (176, 200, 255)
RESONANCE_MOTES = 3  # the motes of resonance (the Pink) in the hall of an outpost
RESONANCE_MOTE = 12  # what one holds


def watcher_picture():
    """A watcher: a pale drop of light, one great eye ringed (grey: a colour not his yet)."""
    size = WATCHER
    y, x = np.mgrid[0:size, 0:size].astype(np.float64)
    u = (x - size / 2 + 0.5) / (size * 0.3)
    v = (y - size * 0.55) / (size * 0.4)
    # (A drop: narrower toward its top.)
    body = np.hypot(u * (1 + np.clip(-v, 0, 1) * 0.6), v)
    alpha = np.clip((1 - body) / 0.12, 0, 1)
    glow = np.clip(1 - np.hypot(u, v) / 1.6, 0, 1) ** 2 * 0.6
    eye = np.hypot(x - size / 2 + 0.5, y - size * 0.47) / (size * 0.13)
    ring = np.exp(-((eye - 1) / 0.18) ** 2)
    pupil = np.clip((0.55 - eye) / 0.12, 0, 1)
    shade = 0.78 + 0.22 * np.clip(-v, 0, 1)
    tone = np.clip(255 * shade * (1 - pupil * 0.9) - ring * 70, 0, 255)
    rgb = np.dstack([tone * 0.95, tone * 0.97, tone])
    return to_image(rgb, np.clip(np.maximum(alpha, glow), 0, 1))


def fresco_picture():
    """A fresco: worn lines carved in a slab of dark stone (a world, beings in a row under it,
    rays). Unreadable (GDD: the Yellow shows it, it does not explain it)."""
    width, height = FRESCO
    big = Image.new("L", (width * 2, height * 2), 0)
    draw = ImageDraw.Draw(big)
    scale = 2
    # The world, its rays.
    cx, cy, r = width * 0.5 * scale, height * 0.36 * scale, 60 * scale
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=255, width=5 * scale)
    draw.ellipse([cx - r * 0.55, cy - r * 0.55, cx + r * 0.55, cy + r * 0.55], outline=200,
                 width=3 * scale)
    for index in range(14):
        angle = index * math.pi / 7
        inner, outer = r * 1.25, r * (1.7 if index % 2 else 2.1)
        draw.line([cx + math.cos(angle) * inner, cy + math.sin(angle) * inner,
                   cx + math.cos(angle) * outer, cy + math.sin(angle) * outer],
                  fill=220, width=3 * scale)
    # The beings, in a row, their eyes turned to it.
    for index in range(7):
        bx = (70 + index * 83) * scale
        by = height * 0.82 * scale
        draw.ellipse([bx - 16 * scale, by - 34 * scale, bx + 16 * scale, by + 20 * scale],
                     outline=230, width=3 * scale)
        draw.ellipse([bx - 6 * scale, by - 16 * scale, bx + 6 * scale, by - 4 * scale],
                     fill=230)
    # A frame of marks.
    for index in range(40):
        mx = (12 + index * 15.5) * scale
        draw.line([mx, 10 * scale, mx + 6 * scale, 22 * scale], fill=180, width=2 * scale)
        draw.line([mx, (height - 22) * scale, mx + 6 * scale, (height - 10) * scale], fill=180,
                  width=2 * scale)
    lines = np.asarray(big.resize((width, height), Image.LANCZOS), dtype=np.float64) / 255
    rng = np.random.default_rng(77)
    wear = np.asarray(Image.fromarray((rng.random((height // 8, width // 8)) * 255)
                                      .astype(np.uint8)).resize((width, height), Image.BICUBIC),
                      dtype=np.float64) / 255
    lines *= np.clip(wear * 1.6, 0.25, 1)
    y, x = np.mgrid[0:height, 0:width].astype(np.float64)
    edge = np.minimum.reduce([x, y, width - 1 - x, height - 1 - y]) / 18
    alpha = np.clip(edge, 0, 1) * 0.92
    stone = 52 + wear * 22
    tone = stone + lines * 150
    rgb = np.dstack([tone * 1.0, tone * 0.96, tone * 0.88])
    return to_image(rgb, alpha)


def outpost_prefab(index):
    """An outpost of the Watchers (prefab): its mark at the surface, steps down into the ground,
    a hall where they float, and its heart, a step lower, with a fresco. Each piece is carved in
    the ground under the land where it is (terrain2d.Settle, as the mines); the rooms of each
    kind of outpost are drawn from its own seed."""
    rng = np.random.default_rng(90 + index)

    def carved(x, floor, height, width):
        return {"components": {
            "transform2d.Position": {"x": x, "y": 0},
            "terrain2d.Shape": {"width": width, "height": height, "fill": False,
                                "layers": ["ground"], "lasting": True},
            "terrain2d.Settle": {"layers": ["ground"], "reach": 3000,
                                 "offset_y": round(floor - height / 2, 1)}}}

    def settled(x, depth, components):
        return {"components": {"transform2d.Position": {"x": x, "y": 0},
                               "terrain2d.Settle": {"layers": ["ground"], "reach": 3000,
                                                    "offset_y": depth},
                               **components}}

    def light(radius, intensity):
        return {"light2d.Light": {"radius": radius, "red": WATCHER_LIGHT[0],
                                  "green": WATCHER_LIGHT[1], "blue": WATCHER_LIGHT[2],
                                  "intensity": intensity, "flicker": 0.08,
                                  "flicker_speed": 0.6}}

    parts = []
    # Steps down, each a little lower (he can climb back: less than a jump each).
    steps = int(rng.integers(5, 8))
    for step in range(steps):
        parts.append(carved(130 + step * 60, 70 + step * 42, 160, 84))
    floor = 70 + (steps - 1) * 42 + 20
    start = 130 + steps * 60
    hall = int(rng.integers(5, 8)) * 100
    for x in range(start, start + hall, 90):
        parts.append(carved(x, floor, round(float(rng.uniform(220, 280))), 100))
    heart_x = start + hall + 110
    parts.append(carved(heart_x, floor + 50, 280, 280))
    # Their lights, and the fresco at the heart (the Yellow shows it: GDD §11).
    for x in range(start + 100, start + hall, 300):
        parts.append(settled(x, floor - 170, light(300, 0.55)))
    fresco = settled(heart_x, floor + 50 - 140, {
        "sprite2d.Sprite": {"atlas": "fresco", "width": 220, "height": 103,
                            "layer": LAYERS["ground"] - 1, "alpha": 40},
        **light(220, 0.3),
        # Only the light of the Yellow shows it (fiche Jaune): as near as it comes.
        "follow2d.Follow": {"owner": True, "stiffness": 0, "toward": "yellow_reach"},
        "bind.Bind": {"source": "follow2d.Follow.distance", "target": "sprite2d.Sprite.alpha",
                      "low": 900, "high": 350, "out_low": 40, "out_high": 255}})
    fresco["name"] = "fresco"
    parts.append(fresco)
    # The Watchers, floating in the hall: each keeps to its place, and clear of him.
    for number in range(int(rng.integers(3, 5))):
        x = start + 80 + number * (hall - 160) / 3
        parts.append({"name": f"watcher_{number}", "components": {
            "tag.Tag": {"tag": "watcher"},
            "transform2d.Position": {"x": round(x, 1), "y": floor - 120},
            "transform2d.Velocity": {},
            "sprite2d.Sprite": {"atlas": "watcher", "width": WATCHER_SIZE[0],
                                "height": WATCHER_SIZE[1], "layer": LAYERS["hero"] - 1,
                                "unlit": True},
            "light2d.Light": {"radius": 140, "red": WATCHER_LIGHT[0],
                              "green": WATCHER_LIGHT[1], "blue": WATCHER_LIGHT[2],
                              "intensity": 0.5},
            "follow2d.Follow": {"owner": True, "offset_x": round(x, 1),
                                "offset_y": floor - 120, "stiffness": 0.08,
                                "wave_x": round(float(rng.uniform(20, 50)), 1),
                                "wave_y": round(float(rng.uniform(8, 20)), 1),
                                "wave_period": round(float(rng.uniform(4, 7)), 2),
                                "away": "hero", "away_reach": WATCHER_FEAR, "away_level": True},
            "collision2d.Collider": {"width": 30, "height": 44, "layer": ["watcher"],
                                     "mask": []},
            "attractor2d.Absorbable": {"mass": 4},
            "reserve.Yield": {"kind": "blue", "amount": WATCHER_ECHO}}})
    # The resonance of the Pink (fiche Rose: "autour des êtres conscients et des civilisations"):
    # a few motes floating in the hall, gathered flying through them, as the clouds of space.
    pink = POWER_COLOURS["pink"]
    for number in range(RESONANCE_MOTES):
        x = start + 60 + (number + 0.5) * (hall - 120) / RESONANCE_MOTES
        parts.append(settled(round(x, 1), floor - 70 - 40 * (number % 2), {
            "tag.Tag": {"tag": "seek_pink"},
            "sprite2d.Sprite": {"atlas": "clouds", "frame": number % 4, "width": 150,
                                "height": 150, "layer": LAYERS["hero"] - 2, "unlit": True,
                                "additive": True, "alpha": 190, "red": pink[0],
                                "green": pink[1], "blue": pink[2]},
            "light2d.Light": {"radius": 140, "red": pink[0], "green": pink[1],
                              "blue": pink[2], "intensity": 0.5, "flicker": 0.15,
                              "flicker_speed": 0.8},
            "pickup.Pickup": {"kind": "pink", "value": RESONANCE_MOTE, "radius": 60,
                              "rate": BLUE_CLOUD_RATE},
            "transform2d.Scale": {"factor": 1},
            "bind.Bind": {"source": "pickup.Pickup.value", "target": "transform2d.Scale.factor",
                          "low": 0, "high": RESONANCE_MOTE, "out_low": 0.1, "out_high": 1,
                          "power": 0.7}}))
    return {"schema_version": 1, "name": f"outpost_{index}", "components": {
        "sprite2d.Sprite": {"atlas": "prop_ruin", "width": 150, "height": 190,
                            "layer": LAYERS["ground"] - 2, "pivot_y": 1.0, "red": 150,
                            "green": 156, "blue": 170},
        **light(220, 0.45),
        "attractor2d.Absorbable": {"mass": 45, "toughness": 1.2},
        "terrain2d.Settle": {"layers": ["ground"], "reach": 3000, "offset_y": 10,
                             "keep": True},
        "scatter2d.Placed": {"room": heart_x + 300}},
        "parts": parts}


PREFAB_LIST += [outpost_prefab(index) for index in range(OUTPOST_KINDS)]


VOICES_NEAR = 160  # the voices of the Watchers are loudest this near one
VOICES_FAR = 1100  # ... and heard from this far


def watcher_voices():
    """Their voices (ROADMAP 4.6: incomprehensible): heard as he comes near a Watcher, louder as
    he comes nearer (the distance from him to the nearest one, follow2d toward)."""
    return [
        entity("watcher_ear", 0, 0, {"tag.Tag": {"tag": "watcher_ear"}, "follow2d.Follow": {
            "target": "hero", "toward": "watcher", "nearest": True, "stiffness": 0}}),
        entity("watcher_voices", 0, 0, {"tag.Tag": {"tag": "watcher_voices"}, "sound.Loop": {
            "sound": "watcher_voices", "music": False, "volume": 0, "fade": 1.0, "on": False}}),
        bind("voices_near", "watcher_ear", "follow2d.Follow.distance", "sound.Loop.volume",
             VOICES_FAR, VOICES_NEAR, 0, 0.9, 1.5, onto="watcher_voices"),
        # (None near: the distance is -1.)
        bind("voices_any", "watcher_ear", "follow2d.Follow.distance", "sound.Loop.on",
             -0.5, 0.5, 0, 1, 1, onto="watcher_voices")]


def outposts(biome):
    """The outposts of a biome (OUTPOSTS): a field of their own on its ground."""
    if biome not in OUTPOSTS:
        return []
    cell, chance = OUTPOSTS[biome]
    return [*watcher_voices(),
            field_of("planet_outposts", cell, GROUND_REACH, GROUND_FORGET, chance,
                     PLANET_SEED + 9, 1, SURFACE_SEARCH, flat=True),
            seeded("planet_outposts", 9)] + [
        choice(f"planet_outposts_{index}", "planet_outposts", f"outpost_{index}", 1, room=1500)
        for index in range(OUTPOST_KINDS)]


# The sentinels of a vanished civilisation (fiche Bleu, "sentinelles d'une civilisation disparue";
# GDD §8: enemies do no harm, they push him away from what he wants).
SENTINEL = (112, 152)  # the picture, in pixels
SENTINEL_SIZE = (66, 90)  # ... drawn this big
SENTINEL_REACH = 380  # they push him back within this far
SENTINEL_PUSH = 9000  # ... this hard at their heart (more than he can walk against)
SENTINEL_HEIGHT = 80  # they float this high over the ground (his height: they push him back, not down)
SENTINEL_ECHO = 20  # what one gives to the harvest
SENTINELS = {"plain": (3600, 0.2), "highlands": (3600, 0.3), "caverns": (3600, 0.3),
             "volcanic": (3600, 0.3), "mines": (3600, 0.4), "veins": (3000, 0.5),
             "forest": (3600, 0.15), "lakes": (3600, 0.2), "shore": (3600, 0.2)}


VOICE_RATE = 22050  # the voices of the Watchers: samples a second
VOICE_SECONDS = 9.0  # ... one loop
# Vowels as two formants (Hz): a speech of no language (ROADMAP 4.6: "des voix incompréhensibles").
VOWELS = [(800, 1200), (400, 2000), (300, 2300), (500, 900), (350, 700), (650, 1700)]


def resonate(signal, frequency, width):
    """A two-pole resonator (a formant): the signal rings at frequency, width Hz wide."""
    r = math.exp(-math.pi * width / VOICE_RATE)
    a1 = 2 * r * math.cos(2 * math.pi * frequency / VOICE_RATE)
    a2 = -r * r
    out = [0.0] * len(signal)
    y1 = y2 = 0.0
    for index, x in enumerate(signal):
        y = x * (1 - r) + a1 * y1 + a2 * y2
        out[index] = y
        y2, y1 = y1, y
    return np.array(out)


def voice_sound():
    """The voices of the Watchers: three soft voices that murmur syllables of no language, high and
    breathy, with long pauses and an echo of stone. A loop (its ends cross-faded)."""
    rng = np.random.default_rng(4242)
    count = int(VOICE_RATE * VOICE_SECONDS)
    mixed = np.zeros(count)
    for voice in range(3):
        base = 190 + voice * 55
        at = rng.uniform(0.0, 1.5)
        while at < VOICE_SECONDS - 0.6:
            syllables = int(rng.integers(2, 6))
            for _ in range(syllables):
                length = rng.uniform(0.14, 0.32)
                start, end = int(at * VOICE_RATE), int(min(at + length, VOICE_SECONDS) * VOICE_RATE)
                n = end - start
                if n <= 0:
                    break
                t = np.arange(n) / VOICE_RATE
                # A pitch that glides (a question, a sigh), a little vibrato.
                glide = rng.uniform(-0.25, 0.2)
                f0 = base * (1 + glide * t / length) * (1 + 0.02 * np.sin(2 * np.pi * 5.5 * t))
                phase = np.cumsum(f0) / VOICE_RATE
                pulse = (phase % 1.0) ** 6 - 1 / 7  # a buzz, rich in harmonics
                breath = rng.normal(0, 0.35, n)
                source = pulse * 0.7 + breath * 0.5
                first, second = VOWELS[int(rng.integers(len(VOWELS)))]
                sound = resonate(source, first, 90) + 0.6 * resonate(source, second, 120)
                envelope = np.sin(np.pi * np.clip(t / length, 0, 1)) ** 1.5
                mixed[start:end] += sound * envelope * rng.uniform(0.5, 1.0)
                at += length + rng.uniform(0.02, 0.09)
            at += rng.uniform(1.4, 3.2)  # a pause
    # The echo of a carved hall.
    echoed = mixed.copy()
    for delay, gain in ((0.11, 0.45), (0.23, 0.3), (0.37, 0.2), (0.53, 0.12)):
        shift = int(delay * VOICE_RATE)
        echoed[shift:] += mixed[:-shift] * gain
        echoed[:shift] += mixed[-shift:] * gain  # (wrapped: it loops)
    echoed /= np.max(np.abs(echoed)) + 1e-9
    return (echoed * 0.8 * 32767).astype(np.int16)


def write_voice_sound():
    import wave
    with wave.open(os.path.join(GAME, "sounds", "watcher_voices.wav"), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(VOICE_RATE)
        out.writeframes(voice_sound().tobytes())


def sentinel_picture():
    """A sentinel: a shard of carved dark stone, a slit of pale light for an eye, worn lines."""
    width, height = SENTINEL
    y, x = np.mgrid[0:height, 0:width].astype(np.float64)
    u = (x - width / 2 + 0.5) / (width * 0.46)
    v = (y - height * 0.5) / (height * 0.47)
    # (A long diamond, its top a little wider: a stone set point down.)
    body = np.abs(u) * (1.0 + 0.35 * np.clip(v, 0, 1)) + np.abs(v) ** 1.4
    alpha = np.clip((1 - body) / 0.05, 0, 1)
    edge = np.clip(1 - np.abs(1 - body) / 0.08, 0, 1) * alpha
    lines = (np.abs(np.sin(v * 9 + u * 2)) < 0.08) * 0.35 * alpha
    eye = np.clip(1 - np.hypot(u / 0.55, (v + 0.18) / 0.07), 0, 1)
    glow = np.clip(1 - np.hypot(u / 0.9, (v + 0.18) / 0.35), 0, 1) ** 2
    tone = 46 + 40 * np.clip(-u, 0, 1) + edge * 60 - lines * 30
    tone = tone * (1 - eye) + 250 * eye
    tone = np.maximum(tone, glow * 150 * alpha + tone * (1 - glow))
    rgb = np.dstack([tone * 0.96, tone * 0.98, tone])
    return to_image(rgb, np.clip(np.maximum(alpha, glow * 0.6), 0, 1))


def sentinel_prefab():
    """A sentinel: a stone that floats over the ground and keeps him away (an attractor that
    pushes: he cannot walk into its reach). Faint rings show how far. The black hole swallows it
    for nothing, the harvest takes it (its Echo): he spends to pass, as the GDD wants."""
    body = {
        "transform2d.Position": {"x": 0, "y": -SENTINEL_HEIGHT},
        "transform2d.Velocity": {},
        "sprite2d.Sprite": {"atlas": "sentinel", "width": SENTINEL_SIZE[0],
                            "height": SENTINEL_SIZE[1], "layer": LAYERS["hero"] - 1},
        "light2d.Light": {"radius": 220, "red": WATCHER_LIGHT[0], "green": WATCHER_LIGHT[1],
                          "blue": WATCHER_LIGHT[2], "intensity": 0.45, "flicker": 0.2,
                          "flicker_speed": 2.5},
        "follow2d.Follow": {"owner": True, "offset_y": -SENTINEL_HEIGHT, "stiffness": 0.05,
                            "wave_x": 26, "wave_y": 14, "wave_period": 5},
        "attractor2d.Attractor": {"start_radius": SENTINEL_REACH, "max_radius": SENTINEL_REACH,
                                  "pull": -SENTINEL_PUSH, "pulls": ["hero"], "inner": 0},
        "particles2d.Emitter": {
            "rate": 9, "lifetime": 1.9, "speed": SENTINEL_REACH / 2.1, "spread": 360,
            "size": 16, "end_size": 4, "red": WATCHER_LIGHT[0], "green": WATCHER_LIGHT[1],
            "blue": WATCHER_LIGHT[2], "alpha": 115, "fade": True, "additive": True,
            "unlit": True, "layer": LAYERS["hero"] - 2, "max": 40},
        "collision2d.Collider": {"width": 50, "height": 80, "layer": ["sentinel"], "mask": []},
        "attractor2d.Absorbable": {"mass": 6},
        "reserve.Yield": {"kind": "blue", "amount": SENTINEL_ECHO}}
    return {"schema_version": 1, "name": "sentinel", "components": {
        "terrain2d.Settle": {"layers": ["ground"], "reach": 3000, "keep": True},
        "scatter2d.Placed": {"room": 400}},
        "parts": [{"name": "body", "components": body}]}


PREFAB_LIST += [sentinel_prefab()]


def sentinels(biome):
    """The sentinels of a biome (SENTINELS): a field of their own on its ground."""
    if biome not in SENTINELS:
        return []
    cell, chance = SENTINELS[biome]
    return [field_of("planet_sentinels", cell, GROUND_REACH, GROUND_FORGET, chance,
                     PLANET_SEED + 11, 1, SURFACE_SEARCH, flat=True),
            seeded("planet_sentinels", 11),
            choice("planet_sentinels_one", "planet_sentinels", "sentinel", 1, room=400)]


def sandbox_sentinel():
    """The test ground with a sentinel ahead of him."""
    return sandbox_scene() + [
        {"name": "test_sentinel", "prefab": "sentinel", "components": {
            "transform2d.Position": {"x": 1000, "y": GROUND_Y}}}]


def sandbox_watchers():
    """The test ground with an outpost of the Watchers past him."""
    made = sandbox_scene()
    for one in made:  # (deeper: the outpost goes 450 under it)
        if one.get("name") == "ground":
            one["components"]["terrain2d.Terrain"]["rows"] = int((GROUND_Y + 700) // TERRAIN_CELL)
    return made + fragments_holder() + watcher_voices() + yellow_power() + [
        {"name": "test_outpost", "prefab": "outpost_0", "components": {
            "transform2d.Position": {"x": 700, "y": GROUND_Y}}}]


PANORAMA = 0.55  # the share of the zoom the panorama goes back to
PANORAMA_TICKS = 45  # ... in this long
PANORAMA_COST = 0.4  # its Echo a second


def panorama(zoom, cost=PANORAMA_COST):
    """A fusion of the Blue (fiche Bleu: Noir + Bleu, "vue panoramique"): both hands, the Black
    and the Blue, used together, and the camera goes far back (the view of a lens) while they
    are held. It costs Echo."""
    wide = round(zoom * PANORAMA, 3)
    return [
        {"name": "panorama_combo", "components": {"loadout.Combo": {
            "a": "black", "b": "blue", "result": "panorama", "by_triggers": True}}},
        entity("panorama", 0, 0, {
            "tag.Tag": {"tag": "panorama"},
            "transform2d.Disabled": {},
            "loadout.Ability": {"item": "panorama", "kind": "blue",
                                "per_second": cost}}),
        # (Whether it is used, on an entity never Disabled: the ability's own is, at rest.)
        entity("panorama_used", 0, 0, {
            "tag.Tag": {"tag": "panorama_used"}, "rules.Number": {},
            "bind.Bind": {"source": "loadout.Ability.active", "from": "panorama",
                          "target": "rules.Number.value", "copy": True}}),
        raw_watch("panorama_on_watch", "panorama_used", "rules.Number.value", "panorama_on",
                  low=1),
        # (At rest from the start: it closes only once it has opened.)
        {"name": "panorama_off_watch", "components": {"rules.Watch": {
            "source": "panorama_used", "own": False, "field": "rules.Number.value",
            "max": 0, "action": "panorama_off", "inside": True}}},
        track("panorama_opens", "camera", "camera2d.Camera.zoom",
              [(0, zoom), (PANORAMA_TICKS, wide)], start="panorama_on", let_go=True),
        track("panorama_closes", "camera", "camera2d.Camera.zoom",
              [(0, wide), (PANORAMA_TICKS, zoom)], start="panorama_off", let_go=True)]


ANALYSIS = 300  # the side of the zone of analysis
ANALYSIS_COST = 0.3  # its Echo a second


def analysis(cost=ANALYSIS_COST):
    """The other fusion of the Blue (fiche Blanc: Blanc + Bleu, "zone d'analyse"): both hands, the
    White and the Blue, used together, raise a zone where the pointer is (it follows the pointer
    while they are held): whatever comes into it (debris, a sentinel, a Watcher, a stone) is scanned,
    with a crystal ping and a flash (an alarm that tells what comes). It costs Echo."""
    things = ["debris", "sentinel", "watcher", "rock"]
    return [
        {"name": "analysis_combo", "components": {"loadout.Combo": {
            "a": "white", "b": "blue", "result": "analysis", "by_triggers": True}}},
        entity("analysis", 0, 0, {
            "tag.Tag": {"tag": "analysis"},
            "transform2d.Disabled": {},
            "loadout.Ability": {"item": "analysis", "kind": "blue",
                                "per_second": cost},
            "aim2d.Aim": {"from": "hero", "range": 320},
            "collision2d.Collider": {"width": ANALYSIS, "height": ANALYSIS, "layer": [],
                                     "mask": things},
            "collision2d.Contacts": {},
            "sprite2d.Sprite": {"atlas": "glow", "width": ANALYSIS * 1.4,
                                "height": ANALYSIS * 1.4, "layer": LAYERS["hero"] + 3,
                                "alpha": 70, "additive": True, "unlit": True, "red": BLUE[0],
                                "green": BLUE[1], "blue": BLUE[2]},
            "light2d.Light": {"radius": ANALYSIS * 0.7, "red": BLUE[0], "green": BLUE[1],
                              "blue": BLUE[2], "intensity": 0.35},
            # Its edge: sparks that run around it.
            "particles2d.Emitter": {
                "rate": 40, "lifetime": 0.8, "speed": 20, "spread": 360, "size": 6,
                "end_size": 2, "red": BLUE[0], "green": BLUE[1], "blue": BLUE[2],
                "alpha": 200, "fade": True, "additive": True, "unlit": True,
                "layer": LAYERS["hero"] + 3, "area_width": ANALYSIS, "area_height": ANALYSIS,
                "max": 120},
            # Something comes in: scanned.
            "rules.Watch": {"own": True, "field": "collision2d.Contacts.count", "min": 1,
                            "action": "analysis_ping"},
            "sound.Sound": {"sound": "barrier_spawn", "action": "analysis_ping", "volume": 0.7,
                            "pitch": 1.8, "pitch_spread": 0.1}}),
        track("analysis_flash", "analysis", "sprite2d.Sprite.alpha",
              [(0, 255), (24, 70)], start="analysis_ping", let_go=True),
        # While it is used, it is a scan: what hides from sight may feel it (layer scan).
        {"name": "analysis_scans", "components": {"bind.Bind": {
            "source": "loadout.Ability.active", "from": "analysis",
            "target": "collision2d.Collider.layer", "onto": "analysis", "low": 0, "high": 1,
            "out_low": 0, "out_high": 2 ** LAYER_NAMES.index("scan"), "power": 1}}}]


GREEN_ZONE = 260  # the side of the zone the Green makes grow
GREEN_COST = 1.0  # its biomass a second
GREEN_SIZE = 120  # what it grows (a crystal, a stone) grows up to this big
GREEN_YIELD = 40  # ... and gives up to this much


def green_power(lent=False):
    """The Green, a first sketch (fiche Vert: "accélère le développement géologique d'une zone",
    ROADMAP phase 5): while a hand uses it, what lies in a zone at the pointer (crystals, stones)
    grows, bigger and worth more (module area_effect). It costs biomass (the green the harvest
    takes from the trees). Its hands hold it once its fragment is his (F11 gives it, to try)."""
    def grows(name, field, rate, high, follows=True, layers=("rock",)):
        made = {"tag.Tag": {"tag": name},
                "area_effect.AreaEffect": {"shields": SHIELDS, "width": GREEN_ZONE, "height": GREEN_ZONE,
                                           "layers": list(layers), "field": field,
                                           "rate": 0 if follows else rate, "min": 0,
                                           "max": high}}
        if follows:
            made["follow2d.Follow"] = {"target": "green_growth", "stiffness": 1}
            made["bind.Bind"] = {"source": "loadout.Ability.active", "from": "green_growth",
                                 "target": "area_effect.AreaEffect.rate", "low": 0, "high": 1,
                                 "out_low": 0, "out_high": rate}
        return made
    if lent:  # (the plants of the World-Seed: their growth)
        growth = grows("green_growth", "rules.Number.value", PLANT_GROW, PLANT_TOP,
                       follows=False, layers=("plant",))
    else:
        growth = grows("green_growth", "sprite2d.Sprite.width", GREEN_SIZE * 0.4, GREEN_SIZE,
                       follows=False)
    growth.update({
        "transform2d.Disabled": {},
        "loadout.Ability": {"item": "green", "kind": "green",
                            "per_second": 0 if lent else GREEN_COST},
        "aim2d.Aim": {"from": "hero", "range": 420 if lent else 300}})
    glow = {"tag.Tag": {"tag": "green_glow"},
            "follow2d.Follow": {"target": "green_growth", "stiffness": 1},
            "sprite2d.Sprite": {"atlas": "glow", "width": GREEN_ZONE * 1.5,
                                "height": GREEN_ZONE * 1.5, "layer": LAYERS["hero"] + 3,
                                "alpha": 0, "additive": True, "unlit": True,
                                "red": POWER_COLOURS["green"][0],
                                "green": POWER_COLOURS["green"][1],
                                "blue": POWER_COLOURS["green"][2]},
            "bind.Bind": {"source": "loadout.Ability.active", "from": "green_growth",
                          "target": "sprite2d.Sprite.alpha", "low": 0, "high": 1,
                          "out_low": 0, "out_high": 120}}
    if lent:
        return ([entity("green_growth", 0, 0, growth), entity("green_glow", 0, 0, glow)] +
                green_source(lent=True) + anti_green(lent=True))
    return [entity("green_growth", 0, 0, growth),
            entity("green_growth_tall", 0, 0, grows("green_growth_tall", "sprite2d.Sprite.height",
                                                    GREEN_SIZE * 0.4, GREEN_SIZE)),
            entity("green_growth_worth", 0, 0, grows("green_growth_worth",
                                                     "reserve.Yield.amount", 6, GREEN_YIELD)),
            entity("green_glow", 0, 0, glow),
            # (A test: F11 gives biomass too.)
            on("dev_green_given", "dev_colours", "green", "reserve.Reserve.amount", 100,
               add=True)] + green_source() + anti_green()


RED = POWER_COLOURS["red"]
RED_COST = 4.0  # its unstable matter a second: the dearest of the powers (fiche Rouge)
RED_RANGE = 1500  # up to the edge of the screen
RED_DIG = 16  # how wide its end digs the ground
RED_HEAT = 2.0  # the heat it gives a second to what it stops on
UNSTABLE_MELTS = 0.6  # unstable rock blows up past this one
BLAST_RADIUS = 240  # what a blast reaches (and sets off: a chain)
BLAST_HEAT = 2.0  # the heat it gives at its middle
RED_AURA = 1.6  # the heat a second its cut gives to the stones around it (fiche Rouge, Blanc +
RED_AURA_SIDE = 160  # Rouge "découpe sans faire exploser la matière instable autour")


def laser_picture():
    """The ray of the Red (fiche Rouge): a strip, white hot at its core, red at its edges, its
    light fading to nothing at the sides and the ends (it is stretched along the ray)."""
    w, h = 256, 64
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    across = np.abs(y - h / 2 + 0.5) / (h / 2)
    core = np.exp(-(across / 0.12) ** 2)
    glow = np.exp(-(across / 0.45) ** 2) * 0.75
    ends = np.clip(np.minimum(x, w - 1 - x) / 10.0, 0, 1)
    ripple = 0.85 + 0.15 * np.sin(x / w * math.pi * 6) ** 2
    light = np.clip((core + glow * ripple) * ends, 0, 1)
    rgb = np.dstack([255 * np.ones_like(light), 70 + 185 * core, 50 + 190 * core])
    return to_image(rgb, light)


def filament_picture():
    """A filament of light (fiche Rose): the strip of the ray, but white through and through (the
    sprite tints it), its core brighter, beads of light along it, as dew on a thread."""
    w, h = 256, 64
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    across = np.abs(y - h / 2 + 0.5) / (h / 2)
    core = np.exp(-(across / 0.1) ** 2)
    glow = np.exp(-(across / 0.5) ** 2) * 0.6
    ends = np.clip(np.minimum(x, w - 1 - x) / 10.0, 0, 1)
    beads = 0.8 + 0.2 * np.cos(x / w * math.pi * 16) ** 8
    light = np.clip((core + glow * beads) * ends, 0, 1)
    rgb = np.dstack([200 + 55 * core] * 3)
    return to_image(rgb, light)


def sunbeam_picture():
    """A ray of sun (the Temple, fiche Jaune): a white core in a wide soft gold, motes of dust
    caught in it; stretched along the ray."""
    w, h = 256, 64
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    across = np.abs(y - h / 2 + 0.5) / (h / 2)
    core = np.exp(-(across / 0.1) ** 2)
    glow = np.exp(-(across / 0.5) ** 2) * 0.6
    ends = np.clip(np.minimum(x, w - 1 - x) / 10.0, 0, 1)
    motes = (noise(w, h, 515, ((6, 1.0), (3, 0.5))) > 0.78) * glow * 0.8
    light = np.clip((core + glow + motes) * ends, 0, 1)
    rgb = np.dstack([255 * np.ones_like(light), 214 + 41 * core, 130 + 125 * core])
    return to_image(rgb, light)


def grille_picture():
    """The grille of the Temple: bars of old bronze in a frame, the dark seen between them."""
    w, h = 100, 350
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    bars = np.zeros((h, w))
    for bx in (12, 37, 62, 87):
        bars = np.maximum(bars, np.clip(1 - np.abs(x - bx) / 5, 0, 1))
    rails = np.maximum(np.clip(1 - np.abs(y - 14) / 9, 0, 1), np.clip(1 - np.abs(y - h + 14) / 9, 0, 1))
    rails = np.maximum(rails, np.clip(1 - np.abs(y - h / 2) / 5, 0, 1))
    metal = np.clip(np.maximum(bars, rails), 0, 1)
    shade = 0.6 + 0.4 * np.clip(1 - np.abs(x % 25 - 10) / 6, 0, 1)
    rgb = np.dstack([150 * shade, 120 * shade, 70 * shade])
    return to_image(rgb, metal)


def unstable_picture():
    """Unstable matter (fiche Rouge): a dark, lumpy stone, lit from above, three or four short
    cracks in it glowing red-hot, brighter where they meet; a red heat seeps at its rim."""
    n = 96
    y, x = np.mgrid[0:n, 0:n].astype(np.float64)
    rng = np.random.default_rng(41)
    nx, ny = (x - n / 2 + 0.5) / (n / 2), (y - n / 2 + 0.5) / (n / 2)
    angle = np.arctan2(ny, nx)
    edge = 0.82 + 0.07 * np.sin(angle * 5 + 1.3) + 0.04 * np.sin(angle * 11 + 0.4)
    r = np.hypot(nx, ny * 1.15)
    mask = np.clip((edge - r) * n * 0.25, 0, 1)
    cracks = np.zeros((n, n))
    start = np.array([rng.uniform(-0.15, 0.15), rng.uniform(-0.1, 0.2)])
    for _ in range(4):
        a = rng.uniform(0, 2 * math.pi)
        end = start + 0.7 * np.array([math.cos(a), math.sin(a)])
        seg = end - start
        t = np.clip(((nx - start[0]) * seg[0] + (ny - start[1]) * seg[1]) / (seg @ seg), 0, 1)
        wobble = 0.03 * np.sin(t * 17 + a * 3)
        d = np.hypot(nx - start[0] - t * seg[0], ny - start[1] - t * seg[1]) + wobble * 0
        cracks = np.maximum(cracks, np.exp(-(d / (0.035 * (1.2 - t))) ** 2) * (1 - 0.6 * t))
    heart = np.exp(-(np.hypot(nx - start[0], ny - start[1]) / 0.18) ** 2)
    lit = np.clip(0.55 - 0.55 * ny - 0.25 * nx, 0, 1)
    grain = rng.random((n, n)) * 0.08
    shade = 0.35 + 0.5 * lit + grain
    rim = np.clip((r - edge + 0.12) / 0.12, 0, 1) * mask * 0.45
    hot = np.clip(cracks + heart * 0.7 + rim, 0, 1)
    rgb = np.dstack([92 * shade + 255 * hot, 80 * shade + 120 * hot ** 1.5,
                     74 * shade + 60 * hot ** 3])
    return to_image(np.clip(rgb, 0, 255), mask)


def gem_picture(n=256, seed=5):
    """A cut gem seen from the front (a round brilliant): a table, star and girdle facets, each
    lit its own way from the top left, bright edges and two glints; grey, so a sprite tints it."""
    from PIL import ImageDraw
    s = 4
    big = n * s
    c = big / 2
    rng = np.random.default_rng(seed)
    outer, table = 0.86 * c, 0.46 * c
    def at(r, a):
        return (c + r * np.cos(a), c + r * np.sin(a))
    base = -np.pi / 2 + np.pi / 8
    t = [at(table, base + i * np.pi / 4) for i in range(8)]
    o = [at(outer, base + i * np.pi / 4) for i in range(8)]
    m = [at(outer * 0.985, base + (i + 0.5) * np.pi / 4) for i in range(8)]
    light = np.array([-0.55, -0.7, 0.45]); light /= np.linalg.norm(light)
    shade = Image.new("L", (big, big), 0)
    mask = Image.new("L", (big, big), 0)
    draw, mdraw = ImageDraw.Draw(shade), ImageDraw.Draw(mask)
    def facet(points, tilt):
        cx = sum(p[0] for p in points) / len(points) - c
        cy = sum(p[1] for p in points) / len(points) - c
        r = np.hypot(cx, cy) + 1e-6
        normal = np.array([cx / r * np.sin(tilt), cy / r * np.sin(tilt), np.cos(tilt)])
        value = 0.25 + 0.75 * max(0.0, float(normal @ light)) ** 1.6 + rng.uniform(-0.12, 0.12)
        # The light caught inside: facets facing away still glow a little, unevenly.
        value = max(value, rng.uniform(0.18, 0.4))
        draw.polygon(points, fill=int(255 * min(1.0, value)))
        mdraw.polygon(points, fill=255)
    for i in range(8):
        j = (i + 1) % 8
        facet([t[i], o[i], m[i]], 0.75)
        facet([t[i], m[i], t[j]], 0.45)
        facet([t[j], m[i], o[j]], 0.75)
    table_value = 0.62
    draw.polygon(t, fill=int(255 * table_value))
    mdraw.polygon(t, fill=255)
    # Under the table, the pavilion's facets seen through it: a star of light and dark.
    inner = [at(table * (0.9 if i % 2 else 0.55), base + i * np.pi / 8) for i in range(16)]
    for i in range(16):
        tone = (0.85, 0.5, 0.7, 0.45)[i % 4] + rng.uniform(-0.05, 0.05)
        draw.polygon([(c, c), inner[i], inner[(i + 1) % 16]], fill=int(255 * tone))
    draw.polygon([at(table * 0.3, base + i * np.pi / 4) for i in range(8)], fill=int(255 * 0.8))
    # The edges between facets: thin and bright.
    for i in range(8):
        j = (i + 1) % 8
        for a, b in ((t[i], t[j]), (t[i], o[i]), (t[i], m[i]), (t[j], m[i]), (o[i], m[i]),
                     (m[i], o[j])):
            draw.line([a, b], fill=255, width=s * 2)
    shade = shade.resize((n, n), Image.LANCZOS)
    mask = mask.resize((n, n), Image.LANCZOS)
    value = np.asarray(shade, np.float64) / 255
    inside = np.asarray(mask, np.float64) / 255
    y, x = np.mgrid[0:n, 0:n].astype(np.float64)
    nx, ny = (x - n / 2) / (n / 2), (y - n / 2) / (n / 2)
    r = np.hypot(nx, ny)
    # A soft sheen across the table, from the top left.
    sheen = np.exp(-(((nx + ny) / 0.9 + 0.35) / 0.18) ** 2) * (r < 0.45) * 0.35
    value = np.clip(value + sheen, 0, 1)
    # Glints: a cross of light at a corner of the table and a small one opposite.
    glint = np.zeros_like(value)
    for gx, gy, size in ((-0.26, -0.34, 1.0), (0.42, 0.2, 0.5)):
        dx, dy = nx - gx, ny - gy
        glint += size * (np.exp(-(dx / 0.012) ** 2 - (dy / 0.22) ** 2) +
                         np.exp(-(dy / 0.012) ** 2 - (dx / 0.22) ** 2) +
                         2 * np.exp(-(dx ** 2 + dy ** 2) / 0.003))
    halo = np.exp(-((r - 0.86) / 0.07) ** 2) * 0.35 * (r > 0.86)
    alpha = np.clip(np.maximum(inside, halo) + glint * 0.8, 0, 1)
    light_value = np.clip(value * inside + glint + halo, 0, 1)
    return to_image(np.dstack([255 * light_value] * 3), alpha)


NEW_ART = {"gem": lambda: gem_picture(), "laser": laser_picture, "unstable": unstable_picture,
           "filament": filament_picture,
           "mechanism": lambda: mechanism_picture(), "clock": lambda: clock_picture(),
           "old_wall": lambda: old_wall_picture()}
# The atlases of NEW_ART made of several cells (the others are one picture).
NEW_ART_CELLS = {"mechanism": (192, 192), "old_wall": (96, 352)}


def unstable_entity(name, x, y, amount=10):
    """A stone of unstable matter (fiche Rouge): its cracks glow red and it flickers. Heated (by
    the ray, by a blast), it blows up: a chain reaction among its neighbours."""
    made = rock_entity(name, x, y, kind="red", amount=amount, atlas="unstable")
    made["components"].update({
        "light2d.Light": {"radius": 90, "red": RED[0], "green": 80, "blue": 50,
                          "intensity": 0.6, "flicker": 0.5, "flicker_speed": 6},
        "beam2d.Heat": {"melts": UNSTABLE_MELTS, "cool": 0.3, "prefab": "red_blast"},
        # The Blue with the Red finds it (fiche Rouge: "la direction de la matière instable").
        "tag.Tag": {"tag": "seek_red"}})
    return made


def red_prefabs():
    """What the Red leaves: a puff where a rock is vaporised, a blast where unstable matter
    blows up (it digs the ground, pushes him away and sets off what is near it)."""
    puff = {"schema_version": 1, "name": "red_puff", "components": {
        "lifetime.Lifetime": {"ticks": 40},
        "particles2d.Emitter": {
            "rate": 0, "burst": 30, "lifetime": 0.6, "lifetime_spread": 0.3, "speed": 160,
            "speed_spread": 90, "spread": 360, "size": 10, "end_size": 2, "red": 255,
            "green": 150, "blue": 90, "alpha": 230, "fade": True, "additive": True,
            "unlit": True, "layer": LAYERS["hero"] + 4, "max": 30}}}
    blast = {"schema_version": 1, "name": "red_blast", "components": {
        "beam2d.Blast": {"radius": BLAST_RADIUS, "heat": BLAST_HEAT},
        "lifetime.Lifetime": {"ticks": 50},
        "terrain2d.Digger": {"radius": 70, "layers": ["ground"]},
        "attractor2d.Attractor": {"start_radius": 260, "max_radius": 260, "pull": -2600,
                                  "pulls": ["hero", "rock", "debris"], "inner": 0},
        "light2d.Light": {"radius": 420, "red": 255, "green": 140, "blue": 80,
                          "intensity": 1.4},
        "particles2d.Emitter": {
            "rate": 0, "burst": 90, "lifetime": 0.9, "lifetime_spread": 0.4, "speed": 420,
            "speed_spread": 220, "spread": 360, "drag": 1.5, "size": 22, "end_size": 4,
            "red": 255, "green": 120, "blue": 60, "alpha": 240, "fade": True, "additive": True,
            "unlit": True, "layer": LAYERS["hero"] + 4, "max": 90},
        "sound.Repeat": {"sound": "earth_1", "variants": 3, "field": "beam2d.Blast.done",
                         "low": 1, "high": 1, "every": 30, "first": 0, "volume": 1.0,
                         "pitch": 0.7, "pitch_spread": 0.1}}}
    still = json.loads(json.dumps(blast))
    still["name"] = "red_blast_still"  # (a blast in a forge's hopper: its metal holds it, it
    del still["components"]["terrain2d.Digger"]  # digs nothing and throws nothing out)
    del still["components"]["attractor2d.Attractor"]
    return [puff, blast, still]


PREFAB_LIST += red_prefabs()


def red_power():
    """The Red (fiche Rouge, Laser): while a hand uses it, a ray leaves him toward the pointer,
    up to the edge of the screen (module beam2d). It bounces off his barriers, vanishes into black
    holes, stops on the ground (it digs there), on stones (it vaporises them: nothing to gather)
    and on what moves; unstable matter it heats blows up, and sets off what is near it. It costs
    unstable matter, a lot a second. Its hands hold it once its fragment is his (F11 gives it)."""
    return [
        entity("red_aim", 0, 0, {
            "tag.Tag": {"tag": "red_aim"},
            "aim2d.Aim": {"from": "hero", "range": 0}}),
        entity("red_beam", 0, 0, {
            "tag.Tag": {"tag": "red_beam"},
            "transform2d.Disabled": {},
            "loadout.Ability": {"item": "red", "kind": "red", "per_second": RED_COST},
            "follow2d.Follow": {"target": "hero", "offset_y": -8, "stiffness": 1},
            "beam2d.Beam": {"toward": "red_aim", "range": RED_RANGE, "bounces": 6,
                            "mirrors": ["barrier"], "voids": ["hole"],
                            "stops": ["rock", "debris", "sentinel", "watcher", "guardian"],
                            "ground": ["ground", "seam"], "heat": RED_HEAT, "atlas": "laser",
                            "thickness": 22, "color": 0xFFFFFFFF, "additive": True,
                            "layer": LAYERS["hero"] + 4, "flare": 60},
            "sound.Loop": {"sound": "blackhole_idle", "volume": 0.5, "fade": 0.1}}),
        # Where it ends: it digs the ground there, lights it, throws sparks.
        entity("red_tip", 0, 0, {
            "tag.Tag": {"tag": "red_tip"},
            "terrain2d.Digger": {"radius": 0, "layers": ["ground"]},
            "light2d.Light": {"radius": 0, "red": RED[0], "green": 120, "blue": 80,
                              "intensity": 1.0},
            "particles2d.Emitter": {
                "rate": 0, "lifetime": 0.5, "lifetime_spread": 0.3, "speed": 260,
                "speed_spread": 140, "spread": 360, "gravity_y": 600, "size": 6,
                "end_size": 1, "red": 255, "green": 190, "blue": 120, "alpha": 255,
                "fade": True, "additive": True, "unlit": True, "layer": LAYERS["hero"] + 4,
                "max": 80},
            # Its cut heats the stones around it: unstable matter near it blows up.
            "area_effect.AreaEffect": {"width": RED_AURA_SIDE, "height": RED_AURA_SIDE,
                                       "layers": ["rock"], "field": "beam2d.Heat.amount",
                                       "rate": 0, "min": 0, "max": 100}}),
        bind("red_tip_x", "red_beam", "beam2d.Beam.end_x", "transform2d.Position.x",
             -1e6, 1e6, -1e6, 1e6, 1, onto="red_tip"),
        bind("red_tip_y", "red_beam", "beam2d.Beam.end_y", "transform2d.Position.y",
             -1e6, 1e6, -1e6, 1e6, 1, onto="red_tip"),
        bind("red_tip_digs", "red_beam", "beam2d.Beam.hit", "terrain2d.Digger.radius",
             0, 1, 0, RED_DIG, 1, onto="red_tip"),
        bind("red_tip_sparks", "red_beam", "beam2d.Beam.hit", "particles2d.Emitter.rate",
             0, 1, 0, 120, 1, onto="red_tip"),
        bind("red_tip_lights", "red_beam", "beam2d.Beam.length", "light2d.Light.radius",
             0, 1, 0, 160, 1, onto="red_tip"),
        bind("red_tip_heats", "red_beam", "beam2d.Beam.hit", "area_effect.AreaEffect.rate",
             0, 1, 0, RED_AURA, 1, onto="red_tip"),
        # (A test: F11 gives unstable matter too.)
        on("dev_red_given", "dev_colours", "red", "reserve.Reserve.amount", 100, add=True)]


def sandbox_red():
    """The test ground of the Red (its fragment saved): stones, a wall of rock and a heap of
    unstable matter ahead of him."""
    return sandbox_scene() + fragments_holder() + colours_unlocked(offer=False) + red_power() + fusions() + [
        unstable_entity("unstable_1", 900, GROUND_Y - 11),
        unstable_entity("unstable_2", 960, GROUND_Y - 11),
        unstable_entity("unstable_3", 1020, GROUND_Y - 11),
        unstable_entity("unstable_far", 1500, GROUND_Y - 11)]


YELLOW = POWER_COLOURS["yellow"]
HALO = 520  # how far the light of the Yellow reaches
YELLOW_COST = 1.0  # its photons a second while it is lit
YELLOW_WAKES = 260  # an ancient mechanism this near the light wakes up
YELLOW_AWAY = 1000000  # where the light is while no hand holds the Yellow: nowhere near


def yellow_power():
    """The Yellow (fiche Jaune, Lumière): passive, a warm light comes from his hand while one of
    his hands holds the Yellow (without pressing anything): it lights the dark, shows the frescoes
    of the civilisations and wakes the ancient mechanisms it touches. It costs photons a second
    while it shines, and dies out when they run out. Its hands hold it once its fragment is his
    (F11 gives it, and photons)."""
    return [
        entity("yellow_halo", 0, 0, {
            "tag.Tag": {"tag": "yellow_halo"},
            "follow2d.Follow": {"target": "hero", "offset_y": -12, "stiffness": 1},
            "light2d.Light": {"radius": 0, "red": YELLOW[0], "green": YELLOW[1],
                              "blue": 150, "intensity": 0, "flicker": 0.08,
                              "flicker_speed": 3},
            "sprite2d.Sprite": {"atlas": "glow", "width": 120, "height": 120,
                                "layer": LAYERS["hero"] + 3, "alpha": 0, "additive": True,
                                "unlit": True, "red": YELLOW[0], "green": YELLOW[1],
                                "blue": 140},
            # Motes of light that drift up around his hand.
            "particles2d.Emitter": {
                "rate": 0, "lifetime": 1.8, "lifetime_spread": 0.6, "speed": 18,
                "angle": -90, "spread": 140, "wander": 20, "size": 4, "end_size": 1,
                "red": 255, "green": 230, "blue": 160, "alpha": 220, "fade": True,
                "additive": True, "unlit": True, "layer": LAYERS["hero"] + 3,
                "area_width": 60, "area_height": 60, "max": 40},
            # Photons a second for as much light as it gives.
            "reserve.Drain": {"kind": "yellow", "field": "light2d.Light.radius",
                              "per_unit": YELLOW_COST / HALO},
            "sound.OnChange": {"sound": "barrier_spawn", "field": "light2d.Light.radius",
                               "at": 1, "crosses": True, "volume": 0.5, "pitch": 0.6}}),
        # Lit while a hand holds it (the kit's held), as bright as there are photons.
        {"name": "yellow_halo_wide", "components": {"bind.Bind": {
            "source": "loadout.Kit.held", "from": "kit", "target": "light2d.Light.radius",
            "onto": "yellow_halo", "mask": power_bits("yellow"), "low": 0, "high": 1,
            "out_low": 0, "out_high": HALO}}},
        bind("yellow_halo_bright", "yellow", "reserve.Reserve.amount",
             "light2d.Light.intensity", 0, 3, 0, 1.1, 1, onto="yellow_halo"),
        bind("yellow_halo_glows", "yellow_halo", "light2d.Light.radius",
             "sprite2d.Sprite.alpha", 0, HALO, 0, 200, 1, onto="yellow_halo"),
        bind("yellow_halo_motes", "yellow_halo", "light2d.Light.radius",
             "particles2d.Emitter.rate", 0, HALO, 0, 16, 1, onto="yellow_halo"),
        # Where the light is, for what it shows and wakes: on him while it shines, far away else.
        entity("yellow_reach", 0, 0, {
            "tag.Tag": {"tag": "yellow_reach"},
            "follow2d.Follow": {"target": "hero", "offset_y": YELLOW_AWAY, "stiffness": 1}}),
        {"name": "yellow_reach_on", "components": {"bind.Bind": {
            "source": "light2d.Light.radius", "from": "yellow_halo",
            "target": "follow2d.Follow.offset_y", "onto": "yellow_reach", "low": 0,
            "high": 1, "out_low": YELLOW_AWAY, "out_high": 0}}},
        # (A test: F11 gives photons too.)
        on("dev_yellow_given", "dev_colours", "yellow", "reserve.Reserve.amount", 100,
           add=True)]


def mechanism(name, x, y, action):
    """An ancient mechanism (fiche Jaune): a disc of dark metal, its runes dead, until the light
    of the Yellow comes near it: then they light up, it hums, and it raises action (a door that
    opens, a platform that rises), once."""
    return entity(name, x, y, {
        "tag.Tag": {"tag": name},
        "sprite2d.Sprite": {"atlas": "mechanism", "width": 110, "height": 110,
                            "layer": LAYERS["ground"] - 1},
        "follow2d.Follow": {"target": name, "stiffness": 0, "toward": "yellow_reach",
                            "nearest": True},
        "rules.Watch": {"own": True, "field": "follow2d.Follow.distance", "min": 0,
                        "max": YELLOW_WAKES, "action": action, "once": True},
        "light2d.Light": {"radius": 0, "red": YELLOW[0], "green": YELLOW[1], "blue": 120,
                          "intensity": 0.9},
        "sound.Sound": {"sound": "barrier_spawn", "action": action, "volume": 0.9,
                        "pitch": 0.5}})


def mechanism_wakes(name, action):
    """Its runes and its light come on when it wakes."""
    return [track(f"{name}_glows", name, "light2d.Light.radius", [(0, 0), (40, 260)],
                  start=action, let_go=True),
            track(f"{name}_lit", name, "sprite2d.Sprite.frame", [(0, 1), (1, 1)],
                  start=action, smooth=False, let_go=True)]


def mechanism_picture():
    """An ancient mechanism: a disc of dark bronze with a ring of runes, dead (frame 0), then lit
    gold from within (frame 1)."""
    n = 192
    y, x = np.mgrid[0:n, 0:n].astype(np.float64)
    nx, ny = (x - n / 2 + 0.5) / (n / 2), (y - n / 2 + 0.5) / (n / 2)
    r = np.hypot(nx, ny)
    a = np.arctan2(ny, nx)
    disc = np.clip((0.95 - r) * n * 0.3, 0, 1)
    rim = np.exp(-((r - 0.88) / 0.03) ** 2) + np.exp(-((r - 0.5) / 0.025) ** 2)
    runes = (np.exp(-((r - 0.69) / 0.06) ** 2) *
             (np.abs(np.sin(a * 9)) > 0.55) * (np.abs(np.sin(a * 23 + 1)) > 0.3))
    eye = np.exp(-(r / 0.18) ** 2)
    shade = 0.55 + 0.45 * np.clip(-(nx + ny) * 0.5 + 0.5, 0, 1)
    frames = []
    for lit in (0.0, 1.0):
        glow = (runes + eye * 0.9 + rim * 0.25) * lit
        rgb = np.dstack([62 * shade + 60 * rim + 230 * glow, 50 * shade + 48 * rim + 190 * glow,
                         38 * shade + 30 * rim + 90 * glow])
        dead = (runes * 0.35 + rim * 0.3) * (1 - lit)
        rgb = rgb + np.dstack([dead * 40, dead * 36, dead * 30])
        frames.append(to_image(np.clip(rgb, 0, 255), disc))
    return sheet_of(frames, 2, n, n)


def sandbox_yellow():
    """The test ground of the Yellow (its fragment saved), in the dark: an ancient mechanism
    ahead of him wakes when his light comes near."""
    made = sandbox_scene() + fragments_holder() + colours_unlocked(offer=False) + yellow_power() + fusions() + [
        mechanism("test_mechanism", 760, GROUND_Y - 120, "test_mechanism_wakes")]
    made += mechanism_wakes("test_mechanism", "test_mechanism_wakes")
    for one in made:  # (the dark: what only the Yellow lights)
        if "light2d.Ambient" in one.get("components", {}):
            one["components"]["light2d.Ambient"] = {"red": 8, "green": 8, "blue": 12}
    return made


ORANGE = POWER_COLOURS["orange"]
ORANGE_ZONE = 220  # the side of the zone whose time the Orange speeds up
ORANGE_COST = 1.5  # its chronocrystals a second
ORANGE_SPEED = 3600 * 60  # ticks of age it adds a second: an hour a second
WALL_AGE = 3600 * 60 * 3  # a wall that the Orange wears down falls at this age (three hours)


def orange_power():
    """The Orange (fiche Orange, Temps): while a hand uses it, the time of what is in a zone at
    the pointer runs an hour a second (module area_effect on the age of spawner2d.Remains):
    a wall wears down and falls, whatever ages comes to its end. Not him, not the universe. It
    costs chronocrystals. Its hands hold it once its fragment is his (F11 gives it)."""
    return [
        entity("orange_time", 0, 0, {
            "tag.Tag": {"tag": "orange_time"},
            "transform2d.Disabled": {},
            "loadout.Ability": {"item": "orange", "kind": "orange",
                                "per_second": ORANGE_COST},
            "aim2d.Aim": {"from": "hero", "range": 360},
            "area_effect.AreaEffect": {"shields": SHIELDS, "width": ORANGE_ZONE, "height": ORANGE_ZONE,
                                       "layers": ["old"], "field": "spawner2d.Remains.age",
                                       "rate": ORANGE_SPEED, "min": 0, "max": 4e9},
            "sprite2d.Sprite": {"atlas": "clock", "width": ORANGE_ZONE * 1.2,
                                "height": ORANGE_ZONE * 1.2, "layer": LAYERS["hero"] + 3,
                                "alpha": 170, "additive": True, "unlit": True},
            "transform2d.Rotation": {},
            "light2d.Light": {"radius": ORANGE_ZONE * 0.8, "red": ORANGE[0],
                              "green": ORANGE[1], "blue": ORANGE[2], "intensity": 0.5},
            # Dust of what ages, falling fast.
            "particles2d.Emitter": {
                "rate": 50, "lifetime": 0.7, "speed": 30, "angle": 90, "spread": 40,
                "gravity_y": 500, "size": 4, "end_size": 2, "red": 220, "green": 170,
                "blue": 120, "alpha": 200, "fade": True, "unlit": True,
                "layer": LAYERS["hero"] + 3, "area_width": ORANGE_ZONE,
                "area_height": ORANGE_ZONE, "max": 80},
            # A ticking that runs fast.
            "sound.Repeat": {"sound": "footstep_1", "variants": 5,
                             "field": "loadout.Ability.active", "low": 1, "high": 1,
                             "every": 0.12, "first": 0, "volume": 0.35, "pitch": 2.2,
                             "pitch_spread": 0.05}}),
        spin("orange_hands_turn", "orange_time", 40),
        # (A test: F11 gives chronocrystals too.)
        on("dev_orange_given", "dev_colours", "orange", "reserve.Reserve.amount", 100,
           add=True)]


def old_wall(name, x, y, width=60, height=220, age=0):
    """A wall of old stone that time wears down (fiche Orange: "user une paroi pour l'ouvrir"):
    left alone it would stand for hours; the Orange makes them pass in seconds. It darkens and
    crumbles as it ages, and falls to dust at WALL_AGE."""
    return entity(name, x, y, {
        "tag.Tag": {"tag": name},
        "sprite2d.Sprite": {"atlas": "old_wall", "width": width, "height": height,
                            "layer": LAYERS["ground"] - 1},
        "collision2d.Collider": {"width": width, "height": height,
                                 "layer": ["structure", "old"], "mask": [], "solid": True},
        "spawner2d.Remains": {"prefab": "dust_fall", "after": WALL_AGE, "age": age},
        "bind.Bind": {"source": "spawner2d.Remains.age", "target": "sprite2d.Sprite.frame",
                      "low": 0, "high": WALL_AGE, "out_low": 0, "out_high": 3.99}})


def orange_prefabs():
    """What time leaves of a wall: a cloud of dust that falls."""
    return [{"schema_version": 1, "name": "dust_fall", "components": {
        "lifetime.Lifetime": {"ticks": 90},
        "particles2d.Emitter": {
            "rate": 0, "burst": 120, "lifetime": 1.4, "lifetime_spread": 0.5, "speed": 60,
            "speed_spread": 50, "spread": 360, "gravity_y": 420, "size": 9, "end_size": 4,
            "red": 170, "green": 150, "blue": 126, "alpha": 230, "fade": True,
            "layer": LAYERS["hero"] + 2, "area_width": 60, "area_height": 220, "max": 120},
        "sound.Repeat": {"sound": "earth_1", "variants": 3, "field": "lifetime.Lifetime.ticks",
                         "low": 80, "high": 90, "every": 30, "first": 0, "volume": 0.8,
                         "pitch": 0.8}}}]


PREFAB_LIST += orange_prefabs()


def clock_picture():
    """The zone of the Orange: rings of light, a dial's marks and two hands, orange."""
    n = 256
    y, x = np.mgrid[0:n, 0:n].astype(np.float64)
    nx, ny = (x - n / 2 + 0.5) / (n / 2), (y - n / 2 + 0.5) / (n / 2)
    r = np.hypot(nx, ny)
    a = np.arctan2(ny, nx)
    rings = sum(np.exp(-((r - radius) / 0.012) ** 2) * weight
                for radius, weight in ((0.92, 1.0), (0.78, 0.5), (0.5, 0.35)))
    marks = (np.exp(-((r - 0.85) / 0.04) ** 2) * (np.cos(a * 12) > 0.96)) * 1.2
    hand_1 = np.exp(-(np.abs(nx) / 0.015) ** 2) * (ny < 0) * (r < 0.7)
    hand_2 = np.exp(-(np.abs(ny) / 0.015) ** 2) * (nx > 0) * (r < 0.5)
    glow = np.exp(-(r / 0.6) ** 2) * 0.12 * (r < 0.95)
    light = np.clip(rings + marks + hand_1 + hand_2 + glow, 0, 1)
    rgb = np.dstack([255 * np.ones_like(light), 150 + 90 * light, 60 + 120 * light])
    return to_image(rgb, light)


def old_wall_picture():
    """A wall of old stone at four ages: whole, cracked, crumbling, about to fall. Its cracks are
    short, broken and branching (random walks); its edges are bitten more and more."""
    from PIL import ImageDraw
    w, h = 96, 352
    rng = np.random.default_rng(23)
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    rows = (y // 32).astype(int)
    shift = (rows % 2) * 24
    joints = ((((x + shift) % 48) < 2) | ((y % 32) < 2)).astype(float)
    grain = rng.random((h, w)) * 0.1
    stains = blur(rng.random((h, w)), 6) * 0.35
    frames = []
    crack_layer = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(crack_layer)
    bites = np.zeros((h, w))
    for age in range(4):
        for _ in range(age * 5):  # the cracks of this age, kept for the older ones
            px, py = rng.uniform(4, w - 4), rng.uniform(4, h - 4)
            heading = rng.uniform(0, 2 * math.pi)
            for _ in range(int(rng.integers(4, 9))):
                heading += rng.uniform(-0.9, 0.9)
                step = rng.uniform(5, 12)
                nx_, ny_ = px + step * math.cos(heading), py + step * math.sin(heading)
                draw.line([(px, py), (nx_, ny_)], fill=255, width=2)
                if rng.random() < 0.25:  # a branch
                    b = heading + rng.choice([-1, 1]) * rng.uniform(0.6, 1.2)
                    draw.line([(nx_, ny_), (nx_ + 7 * math.cos(b), ny_ + 7 * math.sin(b))],
                              fill=200, width=1)
                px, py = nx_, ny_
        for _ in range(age * 4):  # bites at its edges
            cx = rng.choice([rng.uniform(-6, 8), rng.uniform(w - 8, w + 6)])
            cy = rng.uniform(0, h)
            bites = np.maximum(bites, (np.hypot((x - cx) * 1.3, y - cy) <
                                       rng.uniform(6, 16)).astype(float))
        cracks = np.asarray(crack_layer, dtype=np.float64) / 255.0
        shade = (0.74 - 0.07 * age) - joints * 0.22 - cracks * 0.5 - stains * (age / 3) + grain
        rgb = np.dstack([152 * shade, 140 * shade, 122 * shade])
        frames.append(to_image(np.clip(rgb, 0, 255), np.clip(1 - bites, 0, 1)))
    return sheet_of(frames, 4, w, h)


def sandbox_orange():
    """The test ground of the Orange (its fragment saved): an old wall stands in his way."""
    return sandbox_scene() + fragments_holder() + colours_unlocked(offer=False) + orange_power() + fusions() + [
        old_wall("test_wall", 700, GROUND_Y - 110)]


VIOLET = POWER_COLOURS["violet"]
VIOLET_COST = 10  # exotic matter a crossing (fiche Violet: "à chaque passage")
GHOST_LOOK = {"red": 22, "green": 14, "blue": 34, "top_red": 120, "top_green": 92,
              "top_blue": 160}  # the other plane, seen through: violet, dim
PLANE_LOOK = {"red": 12, "green": 12, "blue": 14, "top_red": 176, "top_green": 180,
              "top_blue": 190}  # the plane he is in (the ground's own look)


def layer_bit(name):
    return 1 << LAYER_NAMES.index(name)


def violet_power():
    """The Violet (fiche Violet, Portails et dimensions): used, he passes at once into the other
    plane of the planet (each has two), with a flash of violet. It makes no portal: without one
    (Blanc + Violet), there is no way back. It costs exotic matter at each crossing. The planes
    are two grounds in the same place: the one he is in is the ground ("ground"), the other a
    ghost nothing touches ("ghost"), drawn dim and violet behind it, and they swap (terrain2d's
    layer may change). Its hands hold it once its fragment is his (F11 gives it)."""
    return [
        entity("violet_shift", 0, 0, {
            "tag.Tag": {"tag": "violet_shift"},
            "transform2d.Disabled": {},
            "loadout.Ability": {"item": "violet", "kind": "violet", "per_use": VIOLET_COST},
            "rules.Watch": {"own": True, "field": "loadout.Ability.active", "min": 1,
                            "action": "violet_crosses"}}),
        # Which plane he is in (0: the first; 1: the other). Without a portal, he stays there.
        entity("plane", 0, 0, {"tag.Tag": {"tag": "plane"}, "rules.Number": {},
                               "checkpoint.Saved": {}}),
        on("violet_into_other", "violet_crosses", "plane", "rules.Number.value", 1),
        # The crossing: a flash of violet over everything, a reversed echo.
        cover("violet_flash", 0, VIOLET),
        track("violet_flashes", "violet_flash", "sprite2d.Sprite.alpha",
              [(0, 200), (30, 0)], start="violet_crosses", let_go=True),
        entity("violet_sound", 0, 0, {"sound.Sound": {"sound": "swoosh",
                                                      "action": "violet_crosses",
                                                      "volume": 0.9, "pitch": 0.6}}),
        # (A test: F11 gives exotic matter too.)
        on("dev_violet_given", "dev_colours", "violet", "reserve.Reserve.amount", 100,
           add=True)]


def two_planes(first, other, shown="plane", joins=None):
    """Two grounds in one place, the planes of a planet (fiche Violet): first is the plane he is
    in, other the ghost of the other one; as the plane changes they swap their layers (what
    stops him), their looks and their depth. Their looks follow shown (the plane, or a number
    eased towards it); with joins (an action), both take the looks of his plane then."""
    made = []
    for name, start, end in ((first, "ground", "ghost"), (other, "ghost", "ground")):
        made.append({"name": f"{name}_is", "components": {"bind.Bind": {
            "source": "rules.Number.value", "from": "plane", "target": "terrain2d.Terrain.layer",
            "onto": name, "low": 0, "high": 1, "out_low": layer_bit(start),
            "out_high": layer_bit(end)}}})
        looks = (PLANE_LOOK, GHOST_LOOK) if start == "ground" else (GHOST_LOOK, PLANE_LOOK)
        depths = ((LAYERS["ground"], LAYERS["near"] + 10) if start == "ground"
                  else (LAYERS["near"] + 10, LAYERS["ground"]))
        made.append({"name": f"{name}_depth", "components": {"bind.Bind": {
            "source": "rules.Number.value", "from": shown, "target": "terrain2d.Look.layer",
            "onto": name, "low": 0, "high": 1, "out_low": depths[0], "out_high": depths[1]}}})
        for field in ("red", "green", "blue", "top_red", "top_green", "top_blue"):
            made.append({"name": f"{name}_{field}", "components": {"bind.Bind": {
                "source": "rules.Number.value", "from": shown,
                "target": f"terrain2d.Look.{field}", "onto": name, "low": 0, "high": 1,
                "out_low": looks[0][field], "out_high": looks[1][field]}}})
            if joins:
                made[-1]["components"]["tag.Tag"] = {"tag": f"{name}_{field}"}
                for bound, value in (("out_low", looks[0][field]),
                                     ("out_high", looks[1][field])):
                    made.append(track(f"{name}_{field}_{bound}_joins", f"{name}_{field}",
                                      f"bind.Bind.{bound}",
                                      [(0, value), (150, PLANE_LOOK[field])], start=joins,
                                      let_go=True))
    return made


def sandbox_violet():
    """The test ground of the Violet (its fragment saved): two planes; in the first, a high wall
    of rock bars his way; in the other there is none."""
    made = sandbox_scene() + fragments_holder() + colours_unlocked(offer=False) + violet_power() + \
        violet_fusions()
    for one in made:
        if one.get("name") == "ground":
            one["components"]["tag.Tag"] = {"tag": "ground"}
    other = terrain_entity("other_plane", 0, 0, SANDBOX_W, GROUND_Y + 200, GROUND_Y)
    other["components"]["tag.Tag"] = {"tag": "other_plane"}
    other["components"]["terrain2d.Terrain"]["layer"] = ["ghost"]
    other["components"]["terrain2d.Look"].update(GHOST_LOOK)
    other["components"]["terrain2d.Look"]["layer"] = LAYERS["near"] + 10
    # (The sandbox's pit is in both: the same planet.)
    pit = shape("other_pit", 232, GROUND_Y + 80, 64, 160, False)
    pit["components"]["terrain2d.Shape"]["layers"] = ["ghost"]
    wall = shape("plane_wall", 640, GROUND_Y - 200, 60, 400, True)
    wall["components"]["terrain2d.Shape"]["layers"] = ["ground"]
    return made + [other, pit, wall] + two_planes("ground", "other_plane")


PINK = POWER_COLOURS["pink"]
PINK_MAKE = 5  # resonance to make a link
PINK_HOLD = 0.5  # ... and a second while it holds
PINK_BREAKS = 400  # a link stretched this much past its length breaks


def pink_power():
    """The Pink (fiche Rose, Lien): used on a thing, then on another, it links them (module
    tether2d): a thread of pink light that holds them within the distance they had; what moves
    drags what it is linked to, and it breaks if pulled too far. One link at a time. It costs
    resonance to make it, then a second while it holds. Its hands hold it once its fragment is
    his (F11 gives it)."""
    return [
        entity("pink_linker", 0, 0, {
            "tag.Tag": {"tag": "pink_linker"},
            "transform2d.Disabled": {},
            "loadout.Ability": {"item": "pink", "kind": "pink", "per_use": PINK_MAKE},
            "aim2d.Aim": {"from": "hero", "range": 420},
            "tether2d.Linker": {"shields": SHIELDS, "tether": "pink_bond",
                                "layers": ["rock", "debris", "sentinel", "watcher"],
                                "reach": 70},
            "sprite2d.Sprite": {"atlas": "glow", "width": 90, "height": 90,
                                "layer": LAYERS["hero"] + 3, "alpha": 150, "additive": True,
                                "unlit": True, "red": PINK[0], "green": PINK[1],
                                "blue": PINK[2]},
            # Two notes: a chord when a link is made.
            "sound.OnChange": {"sound": "barrier_spawn", "field": "tether2d.Linker.made",
                               "at": 0, "volume": 0.8, "pitch": 1.5}}),
        entity("pink_bond", 0, 0, {
            "tag.Tag": {"tag": "pink_bond"},
            "tether2d.Tether": {"stiffness": 0.35, "breaks": PINK_BREAKS, "atlas": "filament",
                                "thickness": 12, "color": (PINK[0] << 24) | (PINK[1] << 16)
                                | (PINK[2] << 8) | 255, "additive": True,
                                "layer": LAYERS["hero"] + 4},
            "reserve.Drain": {"kind": "pink", "field": "tether2d.Tether.holds",
                              "per_unit": PINK_HOLD},
            "sound.OnChange": {"sound": "blackhole_despawn", "field": "tether2d.Tether.broken",
                               "at": 0, "volume": 0.7, "pitch": 1.4}}),
        # (A test: F11 gives resonance too.)
        on("dev_pink_given", "dev_colours", "pink", "reserve.Reserve.amount", 100, add=True)]


def sandbox_pink():
    """The test ground of the Pink (its fragment saved): a stone set high on a pillar, above
    the stones of the ground."""
    anchor_stone = entity("anchor_stone", 650, 400, {
        "sprite2d.Sprite": {"atlas": "rock", "width": 40, "height": 40,
                            "layer": LAYERS["hero"] - 2},
        "collision2d.Collider": {"width": 30, "height": 30, "layer": ["rock"], "mask": []}})
    deposits = [deposit_entity(f"deposit_{colour}", 1400 + 160 * index, GROUND_Y - 14, colour)
                for index, colour in enumerate(("red", "yellow", "orange", "violet", "pink"))]
    return sandbox_scene() + fragments_holder() + colours_unlocked(offer=False) + pink_power() + \
        blue_power() + fusions() + [anchor_stone] + deposits


# --- The fusions of the colours (fiches Rouge, Jaune, Orange, Violet, Rose: "Fusions") ---------
# Two hands used together (loadout.Combo): the Black or the White with a colour, each its own
# effect; the Blue with a colour shows the way to that colour's resource (SEEKS).
FUSION_AWAY = -100000  # where a placed fusion waits until it is first placed
BIG_HOLE_USE = 30  # the unstable black hole: unstable matter to open it ...
BIG_HOLE_COST = 8.0  # ... and a second while it lasts
PRECISE_COST = 2.0  # the precise laser: unstable matter a second
PRECISE_DIG = 7  # how wide it cuts the ground
BLACK_LIGHT = 420  # the side of the darkness the black light makes
BLACK_LIGHT_COST = 0.8  # its photons a second
LAMP_COST = 1.5  # the lamp in a barrier: photons a second while it is held (moved)
LAMP_RADIUS = 380  # how far it lights
REWIND_COST = 2.0  # rewinding time: chronocrystals a second
CLOCK_SHARE = 0.4  # the clock in a barrier speeds time this much slower than the hand
CLOCK_COST = 1.5  # its chronocrystals a second while it is held (moved)
PORTAL = 120  # the side of a portal
PORTAL_USE = 15  # exotic matter to open it
PORTAL_BREAK = 2  # ... to close it
GRAPPLE_COST = 1.2  # the grapple: resonance a second
GRAPPLE_RANGE = 460
GRAPPLE_PULL = 9000
GUARD_COST = 0.8  # the protective link: resonance a second

# Their places in the power list, and the hands that make them (the White on the left, the Black
# on the right: T96).
FUSIONS = [("red_hole", "black", "red"), ("red_precise", "white", "red"),
           ("black_light", "black", "yellow"), ("yellow_lamp", "white", "yellow"),
           ("rewind", "black", "orange"), ("time_clock", "white", "orange"),
           ("portal_break", "black", "violet"), ("portal_make", "white", "violet"),
           ("grapple", "black", "pink"), ("guard", "white", "pink")]
POWERS += [name for name, _, _ in FUSIONS]


def combo(result):
    _, a, b = next(item for item in FUSIONS if item[0] == result)
    return {"name": f"{result}_combo", "components": {"loadout.Combo": {
        "a": a, "b": b, "result": result, "by_triggers": True}}}


def ability(name, kind, per_use=0, per_second=0, **more):
    """The effect of a fusion: it works while both hands make it."""
    return entity(name, 0, 0, {"tag.Tag": {"tag": name}, "transform2d.Disabled": {},
                               "loadout.Ability": {"item": name, "kind": kind,
                                                   "per_use": per_use,
                                                   "per_second": per_second}, **more})


def used(name):
    """Whether a fusion is used, as a number on an entity never Disabled (a Watch can see it go
    and come back, which it cannot on the ability itself)."""
    return entity(f"{name}_used", 0, 0, {
        "tag.Tag": {"tag": f"{name}_used"}, "rules.Number": {},
        "bind.Bind": {"source": "loadout.Ability.active", "from": name,
                      "target": "rules.Number.value", "copy": True}})


def placed(name, holder, components):
    """Something a fusion places (fiches Jaune, Orange: "qui peut être déplacée"): it follows the
    pointer while both hands make the fusion, and stays where it was let go."""
    return entity(name, 0, FUSION_AWAY, {
        "tag.Tag": {"tag": name},
        "follow2d.Follow": {"target": holder, "stiffness": 0},
        "bind.Bind": {"source": "loadout.Ability.active", "from": holder,
                      "target": "follow2d.Follow.stiffness", "low": 0, "high": 1,
                      "out_low": 0, "out_high": 1},
        **components})


def bubble_sprite(colour, side):
    return {"atlas": "barrier", "frame": 0, "width": side, "height": side,
            "layer": LAYERS["hero"] + 3, "alpha": 200, "unlit": True,
            "red": min(255, colour[0] + 60), "green": min(255, colour[1] + 60),
            "blue": min(255, colour[2] + 60)}


def red_fusions():
    """Black + Red (fiche Rouge): an unstable black hole at the pointer, that grows fast and
    wide, digs and swallows a great obstacle at once, shakes everything, and costs dear.
    White + Red: the energy channelled into a precise laser, a thin ray that cuts the ground
    without heating what it touches (unstable matter does not blow up)."""
    big = ability("red_hole", "red", BIG_HOLE_USE, BIG_HOLE_COST, **{
        "aim2d.Aim": {"from": "hero", "range": 320},
        "attractor2d.Attractor": {"start_radius": 40, "grow": 260, "max_radius": 300,
                                  "shrink": 600, "pull": 4200,
                                  "pulls": ["rock", "debris", "watcher", "sentinel"],
                                  "inner": 0.5, "wastes": True, "shields": SHIELDS},
        "terrain2d.Digger": {"radius": 0, "layers": ["ground"], "shields": SHIELDS},
        "cellbody2d.Carver": {"layers": ["wood", "wood_back"], "shields": SHIELDS},
        "collision2d.Collider": {"width": 0, "height": 0, "layer": ["hole"], "mask": []},
        "sprite2d.Sprite": {"atlas": "black_hole", "width": 2, "height": 2,
                            "layer": LAYERS["hero"] + 5, "unlit": True, "red": 255,
                            "green": 150, "blue": 130},
        "transform2d.Scale": {"factor": 0},
        **HOLE_LOOP,
        "transform2d.Rotation": {},
        "light2d.Light": {"radius": 520, "red": RED[0], "green": 70, "blue": 50,
                          "intensity": 1.3, "flicker": 0.6, "flicker_speed": 9},
        "particles2d.Emitter": dict(VORTEX_EMITTER, pull=3200, swirl=900, red=255, green=110,
                                    blue=70, rate=160),
        "sound.Loop": {"sound": "blackhole_idle", "volume": 0.9, "fade": 0.1}})
    precise = ability("red_precise", "red", 0, PRECISE_COST, **{
        "follow2d.Follow": {"target": "hero", "offset_y": -8, "stiffness": 1},
        "beam2d.Beam": {"toward": "fusion_aim", "range": RED_RANGE, "bounces": 6,
                        "mirrors": ["barrier"], "voids": ["hole"],
                        "stops": ["rock", "debris", "sentinel", "watcher", "guardian"],
                        "ground": ["ground", "seam"], "heat": 0, "atlas": "laser", "thickness": 9,
                        "color": 0xFFE8E0FF, "additive": True, "layer": LAYERS["hero"] + 4,
                        "flare": 26},
        "sound.Loop": {"sound": "blackhole_idle", "volume": 0.35, "fade": 0.1}})
    tip = entity("red_precise_tip", 0, 0, {
        "tag.Tag": {"tag": "red_precise_tip"},
        # (It alone cuts a seam: a plate the ray only heats.)
        "terrain2d.Digger": {"radius": 0, "layers": ["ground", "seam"]},
        "particles2d.Emitter": {
            "rate": 0, "lifetime": 0.3, "speed": 160, "speed_spread": 80, "spread": 360,
            "size": 3, "end_size": 1, "red": 255, "green": 230, "blue": 220, "alpha": 255,
            "fade": True, "additive": True, "unlit": True, "layer": LAYERS["hero"] + 4,
            "max": 40}})
    return [combo("red_hole"), big,
            bind("red_hole_digs", "red_hole", "attractor2d.Attractor.heart",
                 "terrain2d.Digger.radius", 0, 1000, 0, 1000, 1, onto="red_hole"),
            bind("red_hole_cuts", "red_hole", "attractor2d.Attractor.heart",
                 "cellbody2d.Carver.radius", 0, 1000, 0, 1000, 1, onto="red_hole"),
            bind("red_hole_shows", "red_hole", "attractor2d.Attractor.radius",
                 "transform2d.Scale.factor", 0, 1000, 0, 1000, 1, onto="red_hole"),
            bind("red_hole_wide", "red_hole", "attractor2d.Attractor.heart",
                 "collision2d.Collider.width", 0, 1000, 0, 2000, 1, onto="red_hole"),
            bind("red_hole_tall", "red_hole", "attractor2d.Attractor.heart",
                 "collision2d.Collider.height", 0, 1000, 0, 2000, 1, onto="red_hole"),
            used("red_hole"),
            raw_watch("red_hole_watch", "red_hole_used", "rules.Number.value", "red_hole_opens",
                      low=1),
            track("red_hole_shakes", "camera", "camera2d.CameraShake.strength",
                  [(0, 0), (20, 12), (90, 0)], start="red_hole_opens", let_go=True),
            spin("red_hole_turns", "red_hole", 70),
            combo("red_precise"), precise, tip,
            bind("red_precise_x", "red_precise", "beam2d.Beam.end_x", "transform2d.Position.x",
                 -1e6, 1e6, -1e6, 1e6, 1, onto="red_precise_tip"),
            bind("red_precise_y", "red_precise", "beam2d.Beam.end_y", "transform2d.Position.y",
                 -1e6, 1e6, -1e6, 1e6, 1, onto="red_precise_tip"),
            bind("red_precise_digs", "red_precise", "beam2d.Beam.hit", "terrain2d.Digger.radius",
                 0, 1, 0, PRECISE_DIG, 1, onto="red_precise_tip"),
            bind("red_precise_sparks", "red_precise", "beam2d.Beam.hit",
                 "particles2d.Emitter.rate", 0, 1, 0, 90, 1, onto="red_precise_tip")]


def yellow_fusions():
    """Black + Yellow (fiche Jaune): a black light at the pointer, a darkness that dims what is
    too bright. White + Yellow: a source of light in a barrier, that can be moved: it keeps a
    place lit and wakes the ancient mechanisms near it, while he goes elsewhere."""
    dark = ability("black_light", "yellow", 0, BLACK_LIGHT_COST, **{
        "aim2d.Aim": {"from": "hero", "range": 360},
        "sprite2d.Sprite": {"atlas": "glow", "width": BLACK_LIGHT, "height": BLACK_LIGHT,
                            "layer": LAYERS["hero"] + 2, "alpha": 235, "unlit": True,
                            "red": 0, "green": 0, "blue": 4},
        # Motes of shadow drawn into it.
        "particles2d.Emitter": {
            "rate": 40, "lifetime": 1.2, "speed": 0, "pull": 260, "swirl": 120, "size": 6,
            "end_size": 1, "red": 20, "green": 12, "blue": 30, "alpha": 230, "fade": True,
            "unlit": True, "layer": LAYERS["hero"] + 2, "area_width": BLACK_LIGHT,
            "area_height": BLACK_LIGHT, "max": 80}})
    lamp = placed("yellow_lamp_bubble", "yellow_lamp", {
        "sprite2d.Sprite": bubble_sprite(YELLOW, 110),
        "light2d.Light": {"radius": LAMP_RADIUS, "red": YELLOW[0], "green": YELLOW[1],
                          "blue": 150, "intensity": 1.0, "flicker": 0.06, "flicker_speed": 3},
        "particles2d.Emitter": {
            "rate": 10, "lifetime": 1.8, "speed": 16, "angle": -90, "spread": 140,
            "wander": 20, "size": 4, "end_size": 1, "red": 255, "green": 230, "blue": 160,
            "alpha": 220, "fade": True, "additive": True, "unlit": True,
            "layer": LAYERS["hero"] + 3, "area_width": 70, "area_height": 70, "max": 30}})
    # What wakes the mechanisms: a second light of the Yellow (they wake at the nearest).
    reach = entity("yellow_lamp_reach", 0, FUSION_AWAY, {
        "tag.Tag": {"tag": "yellow_reach"},
        "follow2d.Follow": {"target": "yellow_lamp_bubble", "stiffness": 1}})
    glow = entity("yellow_lamp_glow", 0, FUSION_AWAY, {
        "tag.Tag": {"tag": "yellow_lamp_glow"},
        "follow2d.Follow": {"target": "yellow_lamp_bubble", "stiffness": 1},
        "sprite2d.Sprite": {"atlas": "glow", "width": 150, "height": 150,
                            "layer": LAYERS["hero"] + 3, "alpha": 210, "additive": True,
                            "unlit": True, "red": YELLOW[0], "green": YELLOW[1],
                            "blue": 140}})
    return [combo("black_light"), dark, combo("yellow_lamp"),
            ability("yellow_lamp", "yellow", 0, LAMP_COST,
                    **{"aim2d.Aim": {"from": "hero", "range": 320}}),
            lamp, glow, reach]


def orange_fusions():
    """Black + Orange (fiche Orange): time runs back in the zone at the pointer (what aged
    grows young again: a cracked wall stands whole). White + Orange: a clock in a barrier, set
    down near what must age, that works alone while he does something else."""
    zone = ORANGE_ZONE
    back = ability("rewind", "orange", 0, REWIND_COST, **{
        "aim2d.Aim": {"from": "hero", "range": 360},
        "area_effect.AreaEffect": {"shields": SHIELDS, "width": zone, "height": zone, "layers": ["old"],
                                   "field": "spawner2d.Remains.age", "rate": -ORANGE_SPEED,
                                   "min": 0, "max": 4e9},
        "sprite2d.Sprite": {"atlas": "clock", "width": zone * 1.2, "height": zone * 1.2,
                            "layer": LAYERS["hero"] + 3, "alpha": 170, "additive": True,
                            "unlit": True, "red": 150, "green": 190, "blue": 255},
        "transform2d.Rotation": {},
        "light2d.Light": {"radius": zone * 0.8, "red": 150, "green": 190, "blue": 255,
                          "intensity": 0.5},
        # Dust that rises back to where it fell from.
        "particles2d.Emitter": {
            "rate": 50, "lifetime": 0.7, "speed": 30, "angle": -90, "spread": 40,
            "gravity_y": -500, "size": 4, "end_size": 2, "red": 220, "green": 170,
            "blue": 120, "alpha": 200, "fade": True, "unlit": True,
            "layer": LAYERS["hero"] + 3, "area_width": zone, "area_height": zone, "max": 80}})
    clock = placed("time_clock_bubble", "time_clock", {
        "sprite2d.Sprite": bubble_sprite(ORANGE, zone),
        # A bubble of the White: nothing from outside reaches what is in it, time neither.
        "collision2d.Shape": {"on": True, "radius": zone / 2, "layer": ["shield"]},
        "area_effect.AreaEffect": {"shields": SHIELDS, "width": zone, "height": zone, "layers": ["old"],
                                   "field": "spawner2d.Remains.age",
                                   "rate": ORANGE_SPEED * CLOCK_SHARE, "min": 0, "max": 4e9},
        "light2d.Light": {"radius": zone * 0.8, "red": ORANGE[0], "green": ORANGE[1],
                          "blue": ORANGE[2], "intensity": 0.4}})
    hands = entity("time_clock_face", 0, FUSION_AWAY, {
        "tag.Tag": {"tag": "time_clock_face"},
        "follow2d.Follow": {"target": "time_clock_bubble", "stiffness": 1},
        "sprite2d.Sprite": {"atlas": "clock", "width": zone * 0.8, "height": zone * 0.8,
                            "layer": LAYERS["hero"] + 3, "alpha": 150, "additive": True,
                            "unlit": True},
        "transform2d.Rotation": {}})
    return [combo("rewind"), back, track("rewind_turns", "rewind", "transform2d.Rotation.angle", [(0, 360), (40, 0)],
                  smooth=False, loop=True), combo("time_clock"),
            ability("time_clock", "orange", 0, CLOCK_COST,
                    **{"aim2d.Aim": {"from": "hero", "range": 320}}),
            clock, hands, spin("time_clock_turns", "time_clock_face", 90)]


def violet_fusions():
    """White + Violet (fiche Violet): a portal between the two planes, at the pointer, one at a
    time (a new one takes its place): going into it takes him to the other plane, the only way
    back. Black + Violet: the portal is destroyed."""
    portal = placed("portal", "portal_make", {
        "sprite2d.Sprite": {"atlas": "glow", "width": PORTAL * 1.8, "height": PORTAL * 2.4,
                            "layer": LAYERS["hero"] - 1, "alpha": 230, "additive": True,
                            "unlit": True, "red": VIOLET[0], "green": VIOLET[1],
                            "blue": VIOLET[2]},
        "light2d.Light": {"radius": 260, "red": VIOLET[0], "green": VIOLET[1],
                          "blue": VIOLET[2], "intensity": 0.8},
        "particles2d.Emitter": {
            "rate": 50, "lifetime": 1.0, "speed": 0, "pull": 200, "swirl": 260, "size": 6,
            "end_size": 1, "red": 210, "green": 170, "blue": 255, "alpha": 230, "fade": True,
            "additive": True, "unlit": True, "layer": LAYERS["hero"] - 1,
            "area_width": PORTAL * 1.4, "area_height": PORTAL * 2, "max": 90},
        "collision2d.Collider": {"width": PORTAL * 0.6, "height": PORTAL, "layer": [],
                                 "mask": ["hero"]},
        "collision2d.Contacts": {},
        # He comes into it: the other plane.
        "rules.Watch": {"own": True, "field": "collision2d.Contacts.count", "min": 1,
                        "action": "portal_crosses"}})
    return [combo("portal_make"), ability("portal_make", "violet", PORTAL_USE, 0, **{
                "aim2d.Aim": {"from": "hero", "range": 360}}), portal,
            on("portal_turns_plane", "portal_crosses", "plane", "rules.Number.value", 1,
               add=True),
            {"name": "plane_turns_round", "components": {"bind.Bind": {
                "source": "rules.Number.value", "from": "plane", "target": "rules.Number.value",
                "onto": "plane", "low": 0, "high": 1, "out_low": 0, "out_high": 1,
                "mask": 1}}},
            entity("portal_sound", 0, 0, {"sound.Sound": {"sound": "swoosh",
                                                          "action": "portal_crosses",
                                                          "volume": 0.9, "pitch": 0.8}}),
            track("portal_flashes", "violet_flash", "sprite2d.Sprite.alpha",
                  [(0, 160), (24, 0)], start="portal_crosses", let_go=True),
            combo("portal_break"), ability("portal_break", "violet", PORTAL_BREAK, 0),
            used("portal_break"),
            raw_watch("portal_break_watch", "portal_break_used", "rules.Number.value",
                      "portal_breaks", low=1),
            on("portal_gone", "portal_breaks", "portal", "transform2d.Position.y", FUSION_AWAY),
            entity("portal_break_sound", 0, 0, {"sound.Sound": {
                "sound": "blackhole_despawn", "action": "portal_breaks", "volume": 0.8,
                "pitch": 0.7}})]


def pink_fusions():
    """Black + Pink (fiche Rose): a link that pulls, a gravitational grapple: a thread of pink
    leaves him toward the pointer, holds where it meets the ground or a thing, and pulls him
    there. White + Pink: a protective link: while it holds, what hits him is taken by the link
    (his White pays nothing; the link costs resonance)."""
    pull = ability("grapple", "pink", 0, GRAPPLE_COST, **{
        "follow2d.Follow": {"target": "hero", "offset_y": -8, "stiffness": 1},
        "beam2d.Beam": {"toward": "fusion_aim", "range": GRAPPLE_RANGE, "bounces": 0,
                        "stops": ["rock", "debris", "sentinel", "watcher", "structure"],
                        "ground": ["ground"], "heat": 0, "atlas": "filament", "thickness": 12,
                        "color": (PINK[0] << 24) | (PINK[1] << 16) | (PINK[2] << 8) | 255,
                        "additive": True, "layer": LAYERS["hero"] + 4, "flare": 30},
        "sound.Loop": {"sound": "blackhole_idle", "volume": 0.4, "fade": 0.1}})
    # Where the thread holds: a second effect of the same fusion (free: the thread pays), that
    # pulls him only while the fusion is made and the thread holds something.
    hook = entity("grapple_hook", 0, FUSION_AWAY, {
        "tag.Tag": {"tag": "grapple_hook"},
        "transform2d.Disabled": {},
        "loadout.Ability": {"item": "grapple"},
        "attractor2d.Attractor": {"start_radius": GRAPPLE_RANGE + 60, "grow": 0,
                                  "max_radius": GRAPPLE_RANGE + 60, "shrink": 100000,
                                  "pull": GRAPPLE_PULL, "pulls": ["hero"], "inner": 0},
        "sprite2d.Sprite": {"atlas": "glow", "width": 60, "height": 60,
                            "layer": LAYERS["hero"] + 4, "alpha": 230, "additive": True,
                            "unlit": True, "red": PINK[0], "green": PINK[1], "blue": PINK[2]}})
    guard = ability("guard", "pink", 0, GUARD_COST, **{
        "follow2d.Follow": {"target": "hero", "offset_y": -12, "stiffness": 1},
        "sprite2d.Sprite": bubble_sprite(PINK, 130),
        "light2d.Light": {"radius": 200, "red": PINK[0], "green": PINK[1], "blue": PINK[2],
                          "intensity": 0.5},
        # What hits him: his White gets back what it would have cost.
        "rules.OnAction": {"action": "debris_hits", "source": "carbon",
                           "field": "reserve.Reserve.amount", "value": DEBRIS_HIT,
                           "add": True}})
    return [combo("grapple"), pull, hook,
            # The hook is where the thread holds while it holds something, far away else.
            bind("grapple_hook_x", "grapple", "beam2d.Beam.end_x", "transform2d.Position.x",
                 -1e6, 1e6, -1e6, 1e6, 1, onto="grapple_hook"),
            {"name": "grapple_hook_y", "components": {"bind.Bind": {
                "source": "beam2d.Beam.end_y", "from": "grapple",
                "target": "transform2d.Position.y", "onto": "grapple_hook", "copy": True}}},
            {"name": "grapple_holds", "components": {"bind.Bind": {
                "source": "beam2d.Beam.hit", "from": "grapple",
                "target": "attractor2d.Attractor.pull", "onto": "grapple_hook", "low": 0,
                "high": 1, "out_low": 0, "out_high": GRAPPLE_PULL}}},
            combo("guard"), guard]


def fusions():
    """The fusions of the colours, but those of the Violet (they need the planes)."""
    aim = entity("fusion_aim", 0, 0, {"tag.Tag": {"tag": "fusion_aim"},
                                      "aim2d.Aim": {"from": "hero", "range": 0}})
    return [aim] + red_fusions() + yellow_fusions() + orange_fusions() + pink_fusions()


def deposit_entity(name, x, y, colour, amount=25):
    """A deposit of a colour's resource (fiches: unstable matter, photons, chronocrystals, exotic
    matter, resonance): a gem of that colour, lying loose; the harvest gathers it, the Blue with
    that colour finds it."""
    made = lying(rock_entity(name, x, y, kind=colour, amount=amount, atlas="gem"))
    tint = POWER_COLOURS[colour]
    made["components"]["sprite2d.Sprite"].update(
        {"red": tint[0], "green": tint[1], "blue": tint[2]})
    made["components"]["tag.Tag"] = {"tag": f"seek_{colour}"}
    made["components"]["light2d.Light"] = {"radius": 120, "red": tint[0], "green": tint[1],
                                           "blue": tint[2], "intensity": 0.6}
    return made


SEEKS += [(colour, f"seek_{colour}") for colour in ("red", "yellow", "orange", "violet", "pink")]
SEEK_TAGS[-1:-1] = [f"seek_{colour}" for colour in ("red", "yellow", "orange", "violet", "pink")]


FUSION_ACTIONS = ["portal_crosses", "portal_breaks", "red_hole_opens",
                  *[f"seek_{colour}" for colour in ("red", "yellow", "orange", "violet", "pink")]]


def fusion_tags():
    made = []
    for item in fusions() + violet_fusions():
        tag = item["components"].get("tag.Tag", {}).get("tag")
        if tag is not None and tag not in made:
            made.append(tag)
    return made


GREEN_SOURCE_SHARE = 0.4  # the source makes things grow this much slower than the hand
GREEN_SOURCE_COST = 1.5  # its biomass a second while it is held (moved)
GREEN_SOURCE_AWAY = -100000  # where it waits until it is first placed: nothing grows there


def green_source(lent=False):
    """A fusion of the Green (fiche Vert: Blanc + Vert, "bulle-source de Vert, qui peut être
    déplacée"): both hands, the White and the Green, held together, and a bubble of the White,
    full of the Green, follows the pointer; let go, it stays where it is and goes on making what
    lies in it grow, slower than the hand, for nothing. Held again, it moves. It costs biomass
    while it is held (to grow is always paid more than the harvest gives back)."""
    side = GREEN_ZONE
    colour = POWER_COLOURS["green"]

    def grows(name, field, rate, high, layers=("rock",)):
        return entity(name, 0, GREEN_SOURCE_AWAY, {
            "tag.Tag": {"tag": name},
            "follow2d.Follow": {"target": "green_source_bubble", "stiffness": 1},
            "area_effect.AreaEffect": {"shields": SHIELDS, "width": side, "height": side,
                                       "layers": list(layers), "field": field,
                                       "rate": rate * GREEN_SOURCE_SHARE, "min": 0,
                                       "max": high}})
    if lent:  # (in the World-Seed: the growth of its plants, for nothing)
        growing = [grows("green_source_grows", "rules.Number.value",
                         PLANT_SOURCE / GREEN_SOURCE_SHARE, PLANT_TOP, layers=("plant",))]
    else:
        growing = [grows("green_source_wide", "sprite2d.Sprite.width", GREEN_SIZE * 0.4,
                         GREEN_SIZE),
                   grows("green_source_tall", "sprite2d.Sprite.height", GREEN_SIZE * 0.4,
                         GREEN_SIZE),
                   grows("green_source_worth", "reserve.Yield.amount", 6, GREEN_YIELD)]
    return [
        {"name": "green_source_combo", "components": {"loadout.Combo": {
            "a": "white", "b": "green", "result": "green_source", "by_triggers": True}}},
        entity("green_source", 0, 0, {
            "tag.Tag": {"tag": "green_source"},
            "transform2d.Disabled": {},
            "loadout.Ability": {"item": "green_source", "kind": "green",
                                "per_second": 0 if lent else GREEN_SOURCE_COST},
            "aim2d.Aim": {"from": "hero", "range": 300}}),
        # The bubble: it follows the pointer only while both hands hold it (stiffness 0 stays).
        entity("green_source_bubble", 0, GREEN_SOURCE_AWAY, {
            "tag.Tag": {"tag": "green_source_bubble"},
            "follow2d.Follow": {"target": "green_source", "stiffness": 0},
            "bind.Bind": {"source": "loadout.Ability.active", "from": "green_source",
                          "target": "follow2d.Follow.stiffness", "low": 0, "high": 1,
                          "out_low": 0, "out_high": 1},
            "sprite2d.Sprite": {"atlas": "barrier", "frame": 0, "width": side, "height": side,
                                "layer": LAYERS["hero"] + 3, "alpha": 200, "unlit": True,
                                "red": 170, "green": 240, "blue": 180},
            # A bubble of the White: what is in it is kept from the Black (it stops nothing).
            "collision2d.Shape": {"on": True, "radius": side / 2, "layer": ["shield"]},
            "light2d.Light": {"radius": side * 0.8, "red": colour[0], "green": colour[1],
                              "blue": colour[2], "intensity": 0.4},
            # Spores that rise in it.
            "particles2d.Emitter": {
                "rate": 14, "lifetime": 1.6, "speed": 30, "angle": -90, "spread": 60,
                "size": 5, "end_size": 2, "red": colour[0], "green": colour[1],
                "blue": colour[2], "alpha": 200, "fade": True, "additive": True, "unlit": True,
                "layer": LAYERS["hero"] + 3, "area_width": side * 0.6,
                "area_height": side * 0.6, "max": 40}})] + growing


ANTI_GREEN_RADIUS = 70  # how wide the anti-biomass eats
ANTI_GREEN_COST = 0.6  # its biomass a second


def anti_green(lent=False):
    """The other fusion of the Green (fiche Vert: Noir + Vert, "anti-biomasse"): both hands, the
    Black and the Green, held together, and what lives withers where the pointer is (the wood and
    the leaves of the trees, of both planes), and only that: unlike the black hole, it leaves the
    ground, the stones and the ores they grow on as they are. It gives nothing back, and costs
    biomass."""
    ash = (70, 78, 60)
    return [
        {"name": "anti_green_combo", "components": {"loadout.Combo": {
            "a": "black", "b": "green", "result": "anti_green", "by_triggers": True}}},
        entity("anti_green", 0, 0, {
            "tag.Tag": {"tag": "anti_green"},
            "transform2d.Disabled": {},
            "loadout.Ability": {"item": "anti_green", "kind": "green",
                                "per_second": 0 if lent else ANTI_GREEN_COST},
            "aim2d.Aim": {"from": "hero", "range": 300},
            "cellbody2d.Carver": {"radius": ANTI_GREEN_RADIUS, "layers": ["wood", "wood_back"]},
            "sprite2d.Sprite": {"atlas": "glow", "width": ANTI_GREEN_RADIUS * 3,
                                "height": ANTI_GREEN_RADIUS * 3, "layer": LAYERS["hero"] + 3,
                                "alpha": 90, "unlit": True, "red": 40, "green": 60,
                                "blue": 30},
            # Grey ash falls where it eats, as much as it eats.
            "particles2d.Emitter": {
                "rate": 0, "lifetime": 1.2, "lifetime_spread": 0.4, "speed": 40,
                "speed_spread": 30, "angle": 90, "spread": 120, "gravity_y": 120, "size": 5,
                "end_size": 2, "red": ash[0], "green": ash[1], "blue": ash[2], "alpha": 220,
                "fade": True, "unlit": True, "area_width": ANTI_GREEN_RADIUS * 1.4,
                "area_height": ANTI_GREEN_RADIUS * 1.4, "layer": LAYERS["hero"] - 1,
                "max": 80},
            "bind.Bind": {"source": "cellbody2d.Carver.last",
                          "target": "particles2d.Emitter.rate", "low": 0, "high": 80,
                          "out_low": 0, "out_high": 200}})] + ([
        # (In the World-Seed: what grows there withers, its growth taken.)
        entity("anti_green_withers", 0, 0, {
            "tag.Tag": {"tag": "anti_green_withers"},
            "follow2d.Follow": {"target": "anti_green", "stiffness": 1},
            "area_effect.AreaEffect": {"width": ANTI_GREEN_RADIUS * 3,
                                       "height": ANTI_GREEN_RADIUS * 3, "layers": ["plant"],
                                       "field": "rules.Number.value", "rate": 0, "min": 0,
                                       "max": PLANT_TOP},
            "bind.Bind": {"source": "loadout.Ability.active", "from": "anti_green",
                          "target": "area_effect.AreaEffect.rate", "low": 0, "high": 1,
                          "out_low": 0, "out_high": -PLANT_WITHER}})] if lent else [])


def blue_power(lent=False, zoom=ZOOM):
    """The Blue (fiche Bleu, Perception): while a hand uses it, blue particles fly from his hand
    toward the nearest thing of the colour the other hand holds (its deposits: matter for the
    Black, carbon for the White, Echo for the Blue). It costs Echo, a little a second. They give
    light as they go: in the dark they show the way. Lent (in the Observatory) it is free, and
    seeks what the structure hides (the tag sought). On his chest, the fragment glows once it is
    his."""
    sense = entity("blue_sense", 0, 0, {
        "tag.Tag": {"tag": "blue_sense"},
        "transform2d.Disabled": {},
        # A click switches it on, a click switches it off (fiche Bleu).
        "loadout.Ability": {"item": "blue", "kind": "blue", "toggle": True,
                            "per_second": 0 if lent else BLUE_SENSE_COST}})
    needle = {"target": "hero", "toward": "sought" if lent else "seek_matter", "nearest": True,
              "stiffness": 1, "offset_y": -12}
    sparks = entity("blue_needle", 0, 0, {
        "tag.Tag": {"tag": "blue_needle"},
        "follow2d.Follow": dict(needle),
        "particles2d.Emitter": {
            "rate": 0, "lifetime": 1.3, "lifetime_spread": 0.3, "speed": 460,
            "speed_spread": 140, "spread": 10, "drag": 0.25, "wander": 40, "size": 7,
            "end_size": 2, "red": BLUE[0], "green": BLUE[1], "blue": BLUE[2], "alpha": 235,
            "fade": True, "additive": True, "unlit": True, "layer": LAYERS["hero"] + 3,
            "area_width": 14, "area_height": 14, "max": 220}})
    lights = entity("blue_needle_light", 0, 0, {
        "tag.Tag": {"tag": "blue_needle_light"},
        "follow2d.Follow": dict(needle),
        # The same way, a few particles that are lights: they light the walls they pass.
        "particles2d.Emitter": {
            "rate": 0, "lifetime": 1.3, "lifetime_spread": 0.3, "speed": 460,
            "speed_spread": 140, "spread": 12, "drag": 0.25, "size": 170, "end_size": 90,
            "red": BLUE[0], "green": BLUE[1], "blue": BLUE[2], "alpha": 200, "fade": True,
            "light": True, "max": 40}})
    made = [sense, sparks, lights]
    for name, rate in (("blue_needle", 140), ("blue_needle_light", 16)):
        made += [bind(f"{name}_flows", "blue_sense", "loadout.Ability.active",
                      "particles2d.Emitter.rate", 0, 1, 0, rate, 1, onto=name),
                 {"name": f"{name}_aims", "components": {"bind.Bind": {
                     "source": "follow2d.Follow.angle", "from": name,
                     "target": "particles2d.Emitter.angle", "onto": name, "copy": True}}}]
    if not lent:
        # What it seeks follows the other hand: its colour's deposits.
        for item, tag in SEEKS:
            index = POWERS.index(item)
            made += [raw_watch(f"seeks_{tag}_watch", "blue_sense", "loadout.Ability.with",
                               f"seek_{item}", low=index, high=index),
                     on(f"seeks_{tag}", f"seek_{item}", "blue_needle", "follow2d.Follow.toward",
                        TAGS.index(tag)),
                     on(f"seeks_{tag}_lit", f"seek_{item}", "blue_needle_light",
                        "follow2d.Follow.toward", TAGS.index(tag))]
        made += panorama(zoom) + analysis()
        # (A test: F11 gives Echo too, to try the Blue and its fusions.)
        made.append(on("dev_echo_given", "dev_colours", "blue", "reserve.Reserve.amount", 300,
                       add=True))
    # The fragments on his chest (GDD §3: each one is added to his torso): a small gem of each
    # colour he has, in an arc.
    for index, colour in enumerate(POWERS[2:9]):
        tint = POWER_COLOURS[colour]
        chest = f"chest_{colour}"
        made += [entity(chest, 0, 0, {
                     "tag.Tag": {"tag": chest},
                     "follow2d.Follow": {"target": "hero", "offset_x": (index - 3) * 4.5,
                                         "offset_y": -16 - abs(index - 3) * 1.5 + 4,
                                         "stiffness": 1, "turned": True},
                     "sprite2d.Sprite": {"atlas": "gem", "width": 9, "height": 9,
                                         "layer": LAYERS["hero"] + 1, "unlit": True,
                                         "alpha": 0, "red": min(255, tint[0] + 40),
                                         "green": min(255, tint[1] + 40),
                                         "blue": min(255, tint[2] + 40)}}),
                 {"name": f"{chest}_shows", "components": {"bind.Bind": {
                     "source": "rules.Number.value", "from": FRAGMENTS_TAG,
                     "target": "sprite2d.Sprite.alpha", "onto": chest, "mask": power_bits(colour),
                     "low": 0, "high": 1, "out_low": 0, "out_high": 255}}}]
    return made


def tag_seekable(prefab):
    """A prefab the Blue can find gets the tag of its sense (unless it answers to its own)."""
    tag = SEEK_PREFABS.get(prefab["name"])
    if prefab["name"].startswith("tree_") and not prefab["name"].startswith("tree_piece"):
        tag = "seek_green"  # the trees of his plane: biomass
    if tag and "tag.Tag" not in prefab["components"]:
        prefab["components"]["tag.Tag"] = {"tag": tag}
    return prefab


# The Observatory (fiche Bleu): an immense blue crystal whose ways cannot be seen without
# perception. Made by hand: (1) a blind entrance, dark corridors only the particles light, (2) the
# phantom platforms, there only while perceived, (3) the three shards hidden along the way,
# brought to its heart, (4) the fragment comes into his hand. One cannot die in it: the Black and
# the White do not wear away, and a fall brings him back to the last ledge.
# Its three trials (Martin, 17 December 2026: too simple, too few steps; the fusions of the Blue
# shown and needed), put in between the hall of the floating crystals and the gallery of the
# veils: everything after them is OBS_DX further right.
OBS_DX = 5500
OBS_W, OBS_H = 9400 + OBS_DX, 2600
OBS_ENTRY = (420, 300)  # where he comes in: high in its shaft, falling
OBS_SHAFTS = [5250, 5550, 5850, 6150, 6450]  # the shafts in the floor of the map of the sky (x)
OBS_SHAFT_W = 110
OBS_SHAFT_RIGHT = 6150  # ... the one that goes on, down to the low way; the others end in a fall
OBS_LOW = 1900  # the floor of the low way of the guardians and of the hall of the echoes
OBS_GUARDS = [6900, 7350, 7800]  # the invisible guardians of the low way (x)
OBS_ECHOES = [8350, 8600, 8850, 9100]  # the vaults of the echoes, over the hall (left x)
OBS_ECHO_SONG = [2, 0, 3, 1]  # the order they sing in
OBS_ECHO_PITCH = [1.0, 1.26, 1.5, 1.68]  # ... each its note
OBS_ECHO_DOOR = 9300  # the crystal that shuts the hall of the echoes until they are sung back
# The steps up from the hall of the echoes to the gallery of the veils: (left x, floor).
OBS_STAIRS = [(9400 + 100 * step, OBS_LOW - 70 * (step + 1)) for step in range(10)]
# The hollows carved in its crystal: (x, y, width, height) from their top left corner.
OBS_ROOMS = [
    (300, 0, 260, 1150),      # the shaft he falls down
    (200, 1100, 1100, 400),   # the hall (floor 1500)
    (1300, 1280, 700, 220),   # the blind corridor (floor 1500)
    (1880, 1500, 120, 180),   # ... a well down to a lower way
    (1380, 1500, 620, 180),   # ... the lower way (floor 1680)
    (2000, 1220, 600, 240),   # ... up a step (floor 1460)
    (2600, 1180, 800, 240),   # ... up again (floor 1420), over a pit
    (2620, 1420, 120, 1100),  # ... the pit: a fall brings him back
    (3000, 1060, 160, 140),   # ... a niche over the corridor
    (3400, 600, 1500, 1900),  # the hall of the floating crystals, a chasm under them
    # The map of the sky (Noir + Bleu): a high hall (floor 1200), stars engraved under its vault
    # that only a view from afar reads; five shafts in its floor, one goes on.
    (4900, 500, 1800, 700),
    *[(x, 1200, OBS_SHAFT_W, 300) for x in OBS_SHAFTS],
    (OBS_SHAFT_RIGHT, 1200, OBS_SHAFT_W, OBS_LOW - 1380),
    # The low way of the invisible guardians (Blanc + Bleu, then the Black).
    (6050, OBS_LOW - 200, 2100, 200),
    # The hall of the echoes: four crystals hang in vaults over it; sung back, they open it.
    (8150, OBS_LOW - 180, 1250, 180),
    *[(x, OBS_LOW - 340, 140, 170) for x in OBS_ECHOES],
    *[(x, floor - 300, 100, 300) for x, floor in OBS_STAIRS],
    (4900 + OBS_DX, 960, 2000, 240),   # the gallery of the veils (floor 1200)
    (6900 + OBS_DX, 300, 700, 1100),   # the well of the reflections (floor 1400), climbed
    (7600 + OBS_DX, 360, 400, 200),    # ... out at its top (floor 560)
    (8000 + OBS_DX, 100, 1200, 600),   # the heart (floor 700)
]
OBS_FLOOR_IN = 1420  # the ledge he comes into the hall of platforms on (x 3400 to 3560)
# The ledges left standing in the hall of the platforms: (x, top, width).
OBS_LEDGES = [(3400, OBS_FLOOR_IN, 160), (4740, 1200, 160),
              # Steps up the well out of the lower way (Martin, 17 December 2026: walking on,
              # one falls in, and only a jump charged almost full got him out): small jumps.
              (1880, 1625, 60), (1940, 1550, 60)]
# The floating crystals: (middle x, top), 120 wide.
OBS_PLATFORMS = [(3700, 1400), (3950, 1340), (4210, 1290), (4470, 1240), (4620, 1080),
                 # ... and those of the well of the reflections, up to its way out
                 *[(x + OBS_DX, top) for x, top in ((7060, 1270), (7300, 1140), (7480, 1000),
                                                    (7250, 860), (7040, 720), (7300, 590))]]
# The veils of the gallery: walls of crystal that let him through only while perceived (x).
OBS_VEILS = [x + OBS_DX for x in (5400, 5900, 6400)]
OBS_VEIL_TOP, OBS_VEIL_H = 960, 240
# The crystals that grow from its walls, lit a little more by each shard found: (x, y, size,
# angle).
OBS_CRYSTALS = [(250, 1450, 110, -20), (1240, 1460, 90, 25), (980, 1130, 70, 160),
                (1960, 1650, 60, -10), (2400, 1420, 80, 15), (3180, 1390, 70, -25),
                (3420, 1380, 100, -15), (3700, 2460, 160, 5), (4300, 2470, 200, -8),
                (4850, 1160, 90, 20),
                *[(x + OBS_DX, y, size, angle) for x, y, size, angle in (
                    (5150, 1170, 60, -12), (6150, 1170, 70, 10), (6650, 1165, 80, -18),
                    (6930, 1360, 110, 18), (7570, 1350, 130, -22), (7570, 420, 90, -150),
                    (8050, 650, 120, 12), (9150, 640, 140, -14), (8300, 160, 100, 175),
                    (8900, 150, 90, 185))],
                # (the trials)
                (5000, 1160, 80, 15), (6660, 1150, 90, -20), (6090, 1860, 70, 10),
                (8120, 1865, 80, -15), (8180, 1870, 60, 20), (9980, 1150, 70, -10)]
# The blue dust that drifts in its great halls: (x, y, width, height).
OBS_DUST = [(750, 1300, 1100, 400), (4150, 1500, 1500, 1800), (7250 + OBS_DX, 850, 700, 1100),
            (8600 + OBS_DX, 400, 1200, 600), (5800, 850, 1800, 700), (7100, 1800, 2100, 200),
            (8775, 1810, 1250, 180)]
OBS_PLATFORM_W = 120
# The three shards: one at the end of each trial.
OBS_SHARDS = [(OBS_SHAFT_RIGHT + OBS_SHAFT_W / 2, OBS_LOW - 40), (8080, OBS_LOW - 40),
              (9360, OBS_LOW - 40)]
OBS_HEART = (8650 + OBS_DX, 520)
OBS_SKY_BACK = (5000, 1200 - HERO_H / 2 - 2)  # where a wrong shaft puts him back
OBS_FALLS = [  # (zone x, y, width, height, where he is put back)
    (2680, 2300, 300, 300, (2560, 1380)),
    (4150, 2420, 1500, 160, (3480, OBS_FLOOR_IN - HERO_H / 2 - 2)),
    *[(x + OBS_SHAFT_W / 2, 1460, OBS_SHAFT_W, 80, OBS_SKY_BACK) for x in OBS_SHAFTS
      if x != OBS_SHAFT_RIGHT]]
PERCEIVED = 4.0  # seconds a perception shows the floating crystals
OBS_TAKEN = 760  # the ticks from the fragment taken to his leaving (back to space)


def observatory_ground():
    """The crystal of the Observatory: a ground that cannot be dug (its powers dig nothing here),
    dark blue, its edges lit a little; the hollows carved in it by hand. Behind, its back wall
    of a deeper blue (inside, not the stars but its crystal)."""
    made = structure_ground("observatory", OBS_W, OBS_H,
                            {"red": 8, "green": 12, "blue": 26, "top_red": 70, "top_green": 120,
                             "top_blue": 220, "lip": 6, "grain": 0.12}, OBS_ROOMS,
                            back=(10, 16, 34))
    # (Its rooms carved in its crystal only, not in its back wall: inside, never the stars of
    # space; the map of the sky has its own, under its vault.)
    made[0]["name"] = "observatory_ground"
    for index, (x, top, width) in enumerate(OBS_LEDGES):
        made.append(shape(f"obs_ledge_{index}", x + width / 2, top + 40, width, 80, True,
                          hard=True))
    return made


LEDGE_PX = (264, 154)  # the picture of a floating crystal
LEDGE_W, LEDGE_H = 132, 77  # ... drawn this big (its flat face 120 wide)
LEDGE_TOP = 0.2  # ... its flat face this far down the picture
LEDGE_PIVOT = (12 + LEDGE_TOP * LEDGE_H) / LEDGE_H  # (its flat face on the top of the box)


def soft_rect():
    """A white rectangle whose edges fade out (a fifth of each side): a backdrop without a
    hard edge, to be tinted."""
    size = 256
    ramp = np.clip(np.minimum(np.arange(size), size - 1 - np.arange(size)) / (size * 0.2), 0, 1)
    ramp = ramp * ramp * (3 - 2 * ramp)
    return to_image(np.full((size, size, 3), 255.0), np.outer(ramp, ramp))


def crystal_ledge(seed=5):
    """A shard of crystal floating in the dark: a flat face on top, lit, to stand on; facets
    that narrow under it to a few points; white, to be tinted."""
    rng = np.random.default_rng(seed)
    w, h = LEDGE_PX[0] * SUPER, LEDGE_PX[1] * SUPER
    picture = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    top = h * LEDGE_TOP
    left, right = w * 0.06, w * 0.94
    # Its underside: points and notches, from left to right.
    under = [(left, top)]
    for index, x in enumerate(np.linspace(0.14, 0.86, 7)):
        deep = rng.uniform(0.72, 0.96) if index % 2 == 1 else rng.uniform(0.42, 0.58)
        under.append((w * (x + rng.uniform(-0.025, 0.025)), h * deep))
    under.append((right, top))
    draw.polygon(under, fill=(190, 200, 222, 255))
    # Facets: from the edge of the face down to each point, lit on the left, dark on the right.
    for index in range(1, len(under) - 1):
        x, y = under[index]
        face_x = left + (right - left) * (index / (len(under) - 1))
        shade = 236 if index % 2 == 1 else 160
        draw.polygon([(face_x, top), under[index - 1], (x, y)],
                     fill=(shade, shade + 6, min(255, shade + 26), 255))
        draw.line([(face_x, top), (x, y)], fill=(255, 255, 255, 200), width=SUPER)
    # The flat face, lit: a band of light along its top.
    draw.polygon([(left - w * 0.01, top - h * 0.05), (right + w * 0.01, top - h * 0.05),
                  (right, top), (left, top)], fill=(255, 255, 255, 255))
    draw.line([(left, top), (right, top)], fill=(255, 255, 255, 255), width=SUPER * 2)
    alpha = np.asarray(picture, dtype=np.float64)[..., 3] / 255.0
    rgb = np.asarray(picture, dtype=np.float64)[..., :3]
    halo = blur(alpha, 8 * SUPER) * 0.6
    out_alpha = alpha + halo * (1 - alpha)
    out_rgb = (rgb * alpha[..., None] + 235 * (halo * (1 - alpha))[..., None]) / np.maximum(
        out_alpha[..., None], 1e-4)
    return shrink(out_rgb, out_alpha, *LEDGE_PX)


def phantom_platforms():
    """The floating crystals, there only while perceived (fiche Bleu, 2): shards of the crystal
    that float in the dark, so dark they are not there until the light of a perception (a hand
    that starts to perceive) shows them, solid, for PERCEIVED seconds; they fade, then are gone:
    reveal them, then jump before they go. One clock for all (sight: its x falls a unit a
    second)."""
    made = [entity("sight", 0, 0, {"tag.Tag": {"tag": "sight"},
                                    "transform2d.Velocity": {"x": -1}}),
            # Each click of the hand perceives anew (the Blue stays on between clicks).
            raw_watch("perceives_watch", "blue_sense", "loadout.Ability.asked", "perceives",
                      low=1),
            on("sight_opens", "perceives", "sight", "transform2d.Position.x", PERCEIVED)]
    for index, (x, top) in enumerate(OBS_PLATFORMS):
        tag = f"phantom_{index}"
        made += [
            entity(tag, x, top + 12, {
                "tag.Tag": {"tag": tag},
                # A shard of the crystal, floating: its flat face is where he stands.
                "sprite2d.Sprite": {"atlas": "crystal_ledge", "width": LEDGE_W, "height": LEDGE_H,
                                    "pivot_y": LEDGE_PIVOT, "layer": LAYERS["hero"] - 2,
                                    "unlit": True, "alpha": 0, "red": 130, "green": 185,
                                    "blue": 255},
                "light2d.Light": {"radius": 0, "red": BLUE[0], "green": BLUE[1],
                                  "blue": BLUE[2], "intensity": 0.7},
                "collision2d.Collider": {"width": OBS_PLATFORM_W, "height": 24,
                                         "layer": ["ground"], "mask": [], "solid": False}}),
            bind(f"{tag}_shows", "sight", "transform2d.Position.x", "sprite2d.Sprite.alpha",
                 0, 1.5, 0, 230, 0.7, onto=tag),
            bind(f"{tag}_glows", "sight", "transform2d.Position.x", "light2d.Light.radius",
                 0, 1.5, 0, 180, 1, onto=tag),
            bind(f"{tag}_holds", "sight", "transform2d.Position.x", "collision2d.Collider.solid",
                 0, 0.02, 0, 1, 1, onto=tag),
        ]
        if index >= OBS_WELL_FIRST:
            # The three shards found, the Observatory wakes: the reflections of its well stay,
            # solid and lit, the way up to its heart (Martin, 17 December 2026: he was stuck
            # at its foot). Each bind then gives, unperceived, what it gives perceived.
            binds = made[-3:]
            for item, (name, out) in zip(binds, (("shows", 230), ("glows", 180), ("holds", 1))):
                item["components"]["tag.Tag"] = {"tag": f"{tag}_{name}"}
                made.append(on(f"{tag}_{name}_stays", "shards_found", f"{tag}_{name}",
                               "bind.Bind.out_low", out))
    return made


OBS_WELL_FIRST = 5  # the first phantom platform of the well of the reflections (OBS_PLATFORMS)


def observatory_veils():
    """The gallery of the veils: walls of blue crystal across its way, solid and bright; while
    perceived they thin to a glimmer and let him through (the clock of the phantom platforms,
    the other way round). One perception takes him past two at most: perceive again."""
    made = []
    for index, x in enumerate(OBS_VEILS):
        tag = f"veil_{index}"
        made += [
            entity(tag, x, OBS_VEIL_TOP + OBS_VEIL_H / 2, {
                "tag.Tag": {"tag": tag},
                "sprite2d.Sprite": {"atlas": "glow", "width": 90, "height": OBS_VEIL_H + 40,
                                    "layer": LAYERS["hero"] + 2, "unlit": True,
                                    "additive": True, "alpha": 230, "red": 110, "green": 165,
                                    "blue": 255},
                "light2d.Light": {"radius": 160, "red": BLUE[0], "green": BLUE[1],
                                  "blue": BLUE[2], "intensity": 0.5, "flicker": 0.15,
                                  "flicker_speed": 0.9},
                "collision2d.Collider": {"width": 30, "height": OBS_VEIL_H,
                                         "layer": ["ground"], "mask": [], "solid": True}}),
            bind(f"{tag}_thins", "sight", "transform2d.Position.x", "sprite2d.Sprite.alpha",
                 0, 1.0, 230, 40, 0.7, onto=tag),
            bind(f"{tag}_dims", "sight", "transform2d.Position.x", "light2d.Light.radius",
                 0, 1.0, 160, 40, 1, onto=tag),
            bind(f"{tag}_opens", "sight", "transform2d.Position.x", "collision2d.Collider.solid",
                 0, 0.02, 1, 0, 1, onto=tag)]
    return made


def observatory_light():
    """Its crystals, and the dust drifting in its halls. Dark as he comes in, it wakes with each
    shard found: its crystals glow wider, its dark turns to a deep blue."""
    made = []
    for index, (x, y, size, angle) in enumerate(OBS_CRYSTALS):
        tag = f"obs_crystal_{index}"
        made += [
            entity(tag, x, y, {
                "tag.Tag": {"tag": tag},
                "sprite2d.Sprite": {"atlas": "crystal", "width": size, "height": size * 1.3,
                                    "layer": LAYERS["ground"] - 2, "unlit": True, "alpha": 150,
                                    "red": 90, "green": 140, "blue": 235},
                "transform2d.Rotation": {"angle": angle},
                "light2d.Light": {"radius": size * 0.8, "red": BLUE[0], "green": BLUE[1],
                                  "blue": BLUE[2], "intensity": 0.35, "flicker": 0.08,
                                  "flicker_speed": 0.3 + 0.07 * (index % 5)}}),
            bind(f"{tag}_wakes", "shards", "reserve.Reserve.amount", "light2d.Light.radius",
                 0, 3, size * 0.8, size * 2.6, 1, onto=tag),
            bind(f"{tag}_brightens", "shards", "reserve.Reserve.amount", "sprite2d.Sprite.alpha",
                 0, 3, 150, 255, 1, onto=tag)]
    for index, (x, y, width, height) in enumerate(OBS_DUST):
        made.append(entity(f"obs_dust_{index}", x, y, {"particles2d.Emitter": {
            "rate": width * height / 90000, "lifetime": 7, "speed": 10, "speed_spread": 8,
            "spread": 360, "size": 3, "end_size": 1, "red": 120, "green": 170, "blue": 255,
            "alpha": 120, "fade": True, "additive": True, "unlit": True,
            "layer": LAYERS["hero"] + 3, "area_width": width, "area_height": height,
            "max": 160}}))
    for channel, (dark, awake) in zip(("red", "green", "blue"), ((6, 22), (8, 34), (16, 70))):
        made.append(bind(f"observatory_wakes_{channel}", "shards", "reserve.Reserve.amount",
                         f"light2d.Ambient.{channel}", 0, 3, dark, awake, 1))
    # The three found: the heart wakes, and says so.
    made += [
        entity("observatory_wakes", SCREEN_W / 2, 200, {
            "tag.Tag": {"tag": "observatory_wakes"},
            "text2d.Text": {"string": "observatory.wakes", "font": "font", "size": 34,
                            "pivot_x": 0.5, "pivot_y": 0.5, "screen": True, "alpha": 0,
                            "red": 170, "green": 205, "blue": 255}}),
        track("observatory_wakes_shows", "observatory_wakes", "text2d.Text.alpha",
              [(30, 0), (90, 255), (330, 255), (420, 0)], start="shards_found"),
        track("observatory_wakes_pulse", "observatory_light_pulse", "sprite2d.Sprite.alpha",
              [(0, 0), (12, 120), (90, 0)], start="shards_found"),
        cover("observatory_light_pulse", 0, (120, 170, 255)),
        # (It holds the platforms while it plays: he may be standing on one.)
        on("observatory_wakes_holds", "shards_found", "sight", "transform2d.Position.x",
           PERCEIVED + 3)]
    return made


def observatory_shards(found=0):
    """The three shards (fiche Bleu, 3): hidden along the way, each a small crystal that glows;
    the Blue lent finds the nearest (they answer to sought, as the heart does). Taken, they come
    into the shards he holds; three lit marks at the top of the screen tell how many."""
    made = [entity("shards", 0, 0, {"tag.Tag": {"tag": "shards"},
                                     "reserve.Reserve": {"kind": "shard", "amount": found, "max": 3,
                                                         "drain": 0}})]
    for index, (x, y) in enumerate(OBS_SHARDS):
        # (The reward of a trial, in sight once it is passed: the Blue lent seeks the heart.)
        made.append(entity(f"shard_{index}", x, y, {
            "sprite2d.Sprite": {"atlas": "crystal", "width": 46, "height": 46,
                                "layer": LAYERS["hero"] - 3, "unlit": True,
                                "red": BLUE[0], "green": BLUE[1], "blue": BLUE[2]},
            "transform2d.Rotation": {"angle": 8 * (index - 1)},
            "light2d.Light": {"radius": 60, "red": BLUE[0], "green": BLUE[1],
                              "blue": BLUE[2], "intensity": 0.5, "flicker": 0.2,
                              "flicker_speed": 1.4},
            "pickup.Pickup": {"kind": "shard", "value": 1, "radius": 34}}))
        mark = f"shard_mark_{index}"
        made += [entity(mark, SCREEN_W / 2 + (index - 1) * 56, 70, {
                     "tag.Tag": {"tag": mark},
                     "sprite2d.Sprite": {"atlas": "crystal", "width": 40, "height": 40,
                                         "screen": True, "layer": 700, "unlit": True,
                                         "alpha": 60, "red": BLUE[0], "green": BLUE[1],
                                         "blue": BLUE[2]}}),
                 bind(f"{mark}_lit", "shards", "reserve.Reserve.amount", "sprite2d.Sprite.alpha",
                      index, index + 1, 60, 255, 1, onto=mark)]
    return made + [raw_watch("shards_found_watch", "shards", "reserve.Reserve.amount",
                             "shards_found", low=3, once=True)]


# Glints along the way through its first halls, that the Blue lent seeks: (x, y).
OBS_GLINTS = [(900, 1450), (1700, 1450), (2300, 1410), (3250, 1370), (4820, 1150)]


def observatory_glints():
    """Glints of light along the way (sought: the Blue lent seeks the nearest): taken as he
    passes, it seeks the next. None in the trials, where it would tell the answer: there it
    seeks the heart, far off."""
    return [entity(f"glint_{index}", x, y, {
                "tag.Tag": {"tag": "sought"},
                "sprite2d.Sprite": {"atlas": "glow", "width": 40, "height": 40,
                                    "layer": LAYERS["hero"] - 3, "unlit": True,
                                    "additive": True, "red": BLUE[0], "green": BLUE[1],
                                    "blue": BLUE[2]},
                "light2d.Light": {"radius": 50, "red": BLUE[0], "green": BLUE[1],
                                  "blue": BLUE[2], "intensity": 0.4, "flicker": 0.3,
                                  "flicker_speed": 2},
                # (Nothing to count: taken, it is only gone.)
                "pickup.Pickup": {"kind": "shard", "value": 0, "radius": 40}})
            for index, (x, y) in enumerate(OBS_GLINTS)]


def observatory_heart():
    """Its heart (fiche Bleu, 4): a great crystal. Once the three shards are found it opens (its
    zone is felt); come into it, the fragment leaves the crystal and glides into his hand: a
    flash, the camera goes far back, his hands are given the Blue for good, and he goes back to
    space."""
    x, y = OBS_HEART
    heart = entity("heart", x, y, {
        "tag.Tag": {"tag": "heart"},
        "sprite2d.Sprite": {"atlas": "crystal", "width": 300, "height": 300,
                            "layer": LAYERS["hero"] - 4, "unlit": True, "alpha": 150,
                            "red": BLUE[0], "green": BLUE[1], "blue": BLUE[2]},
        "light2d.Light": {"radius": 420, "red": BLUE[0], "green": BLUE[1], "blue": BLUE[2],
                          "intensity": 0.55, "flicker": 0.1, "flicker_speed": 0.6},
        "collision2d.Collider": {"width": 0, "height": 0, "layer": ["structure"],
                                 "mask": ["hero"]},
        "collision2d.Contacts": {}})
    fragment = entity("fragment_blue", x, y, {
        "tag.Tag": {"tag": "fragment_blue"},
        "sprite2d.Sprite": {"atlas": "gem", "width": 120, "height": 120,
                            "layer": LAYERS["hero"] + 6, "unlit": True,
                            "red": min(255, BLUE[0] + 40), "green": min(255, BLUE[1] + 40),
                            "blue": min(255, BLUE[2] + 40)},
        "light2d.Light": {"radius": 260, "red": BLUE[0], "green": BLUE[1], "blue": BLUE[2],
                          "intensity": 0.9},
        "follow2d.Follow": {"target": "hero", "stiffness": 0, "offset_y": -18},
        "particles2d.Emitter": {
            "rate": 30, "lifetime": 1.2, "speed": 30, "speed_spread": 20, "spread": 360,
            "size": 6, "end_size": 1, "red": BLUE[0], "green": BLUE[1], "blue": BLUE[2],
            "alpha": 220, "fade": True, "additive": True, "unlit": True,
            "layer": LAYERS["hero"] + 5, "area_width": 60, "area_height": 60, "max": 80}})
    taken = "fragment_taken"
    return [heart, fragment,
            # The three shards found: the heart opens.
            on("heart_opens", "shards_found", "heart", "collision2d.Collider.width", 260),
            on("heart_opens_high", "shards_found", "heart", "collision2d.Collider.height", 260),
            track("heart_brightens", "heart", "sprite2d.Sprite.alpha", [(0, 150), (90, 255)],
                  start="shards_found"),
            raw_watch("heart_reached_watch", "heart", "collision2d.Contacts.count", taken,
                      low=1, once=True),
            # He stops; the fragment glides into his hand, then onto his chest.
            *heart_stops("taken_stops", taken, "heart"),
            on("taken_no_jump", taken, "hero", "jump.Jumper.action", ACTIONS.index("locked")),
            track("fragment_comes", "fragment_blue", "follow2d.Follow.stiffness",
                  [(0, 0), (60, 0.02), (150, 0.2), (160, 1)], start=taken),
            track("fragment_shrinks", "fragment_blue", "sprite2d.Sprite.width",
                  [(0, 120), (150, 60), (170, 1)], start=taken),
            track("fragment_shrinks_high", "fragment_blue", "sprite2d.Sprite.height",
                  [(0, 120), (150, 60), (170, 1)], start=taken),
            # (Then hidden: a size of 0 would be the picture's own size.)
            track("fragment_gone", "fragment_blue", "sprite2d.Sprite.alpha",
                  [(169, 255), (170, 0)], start=taken, smooth=False),
            on("fragment_quiet", taken, "fragment_blue", "particles2d.Emitter.rate", 0),
            track("heart_dims", "heart", "sprite2d.Sprite.alpha", [(0, 255), (170, 90)],
                  start=taken),
            # His: the Blue for good, the Echo no longer calls him here.
            {"name": "taken_is_his", "components": {"rules.Press": {
                "start": taken, "action": "blue_owned", "delay": 160, "ticks": 1}}},
            on("blue_is_his", "blue_owned", FRAGMENTS_TAG, "rules.Number.value",
               START_POWERS | power_bits("blue")),
            on("echo_calls_no_more", "blue_owned", "blue", "reserve.Reserve.gained", -1e6),
            # The flash, the name of the power, the camera far back.
            track("taken_flash", "flash", "sprite2d.Sprite.alpha",
                  [(160, 0), (168, 150), (215, 0)], start=taken),
            track("taken_zoom", "camera", "camera2d.Camera.zoom",
                  [(0, ZOOM), (130, ZOOM * 1.3), (165, ZOOM * 1.3), (520, ZOOM * 0.4)],
                  start=taken),
            *fragment_burst("blue", taken, 160),
            track("taken_title", "blue_name", "text2d.Text.alpha",
                  [(200, 0), (260, 255), (560, 255), (640, 0)], start=taken),
            track("taken_line", "blue_line", "text2d.Text.alpha",
                  [(240, 0), (300, 230), (560, 230), (640, 0)], start=taken),
            {"name": "taken_leaves", "components": {"rules.Press": {
                "start": taken, "action": "to_voyage", "delay": OBS_TAKEN, "ticks": 2}}},
            entity("to_voyage", 0, 0, {"scene_switch.GoToScene": {
                "scene": "voyage", "use_action": True, "action": "to_voyage"}}),
            *dark_out("observatory_dark_out", taken, OBS_TAKEN),
            cover("flash", 0, (200, 225, 255)),
            entity("blue_name", SCREEN_W / 2, SCREEN_H / 2 - 60, {
                "tag.Tag": {"tag": "blue_name"},
                "text2d.Text": {"string": "blue.name", "font": "font", "size": 84,
                                "spacing": 10, "pivot_x": 0.5, "pivot_y": 0.5, "screen": True,
                                "alpha": 0, "red": 150, "green": 195, "blue": 255}}),
            entity("blue_line", SCREEN_W / 2, SCREEN_H / 2 + 30, {
                "tag.Tag": {"tag": "blue_line"},
                "text2d.Text": {"string": "blue.line", "font": "font", "size": 30,
                                "pivot_x": 0.5, "pivot_y": 0.5, "screen": True, "alpha": 0}}),
            ]


def room_hint(name, string, zone):
    """A line that tells, the first time he comes into the zone (x, y, width, height from its
    top left corner), what a room asks: it names the gesture, never the answer."""
    x, y, width, height = zone
    shows = f"{name}_shows"
    return [
        entity(f"{name}_zone", x + width / 2, y + height / 2, {
            "tag.Tag": {"tag": f"{name}_zone"},
            "collision2d.Collider": {"width": width, "height": height, "layer": ["structure"],
                                     "mask": ["hero"]},
            "collision2d.Contacts": {}}),
        raw_watch(f"{name}_watch", f"{name}_zone", "collision2d.Contacts.count", shows, low=1,
                  once=True),
        entity(name, SCREEN_W / 2, 272, {
            "tag.Tag": {"tag": name},
            "text2d.Text": {"string": string, "font": "font", "size": 28, "pivot_x": 0.5,
                            "pivot_y": 0.5, "screen": True, "alpha": 0, "red": 170,
                            "green": 205, "blue": 255}}),
        track(f"{name}_track", name, "text2d.Text.alpha",
              [(0, 0), (40, 255), (480, 255), (560, 0)], start=shows)]


def zone_watch(name, action, middle, size, once=False):
    """A zone that raises action each time he comes into it."""
    return [entity(name, middle[0], middle[1], {
                "tag.Tag": {"tag": name},
                "collision2d.Collider": {"width": size[0], "height": size[1],
                                         "layer": ["structure"], "mask": ["hero"]},
                "collision2d.Contacts": {}}),
            raw_watch(f"{name}_watch", name, "collision2d.Contacts.count", action, low=1,
                      once=once)]


# The stars engraved under the vault of the map of the sky: an arrow down to the shaft that goes
# on; and others, scattered, that point nowhere. (x, y.)
OBS_SKY_X = OBS_SHAFT_RIGHT + OBS_SHAFT_W / 2
OBS_SKY_ARROW = [(OBS_SKY_X, 560), (OBS_SKY_X, 680), (OBS_SKY_X, 830), (OBS_SKY_X - 85, 735),
                 (OBS_SKY_X + 85, 735)]
OBS_SKY_LINES = [(0, 1), (1, 2), (2, 3), (2, 4)]
OBS_SKY_SCATTERED = [(5020, 610), (5180, 700), (5330, 560), (5470, 760), (5640, 620),
                     (5760, 700), (5910, 580), (6020, 760), (6390, 600), (6480, 720),
                     (6600, 580), (5560, 540)]


def observatory_sky_map():
    """The map of the sky (fiche Bleu: Noir + Bleu, vue panoramique): stars engraved under the
    vault of a high hall, too close to be read; seen from afar (the panorama) they light, and
    an arrow among them shows which of the five shafts in the floor goes on. The others end in
    a fall that puts him back at the door of the hall."""
    low, high = round(ZOOM * PANORAMA + 0.05, 3), round(ZOOM * 0.85, 3)
    made = room_hint("sky_hint", "observatory.sky", (4900, 500, 260, 700))
    # Its vault: dark crystal, not the stars of space (the stars on it are engraved).
    made.append(entity("sky_vault", 5800, 850, {"sprite2d.Sprite": {
        "atlas": "soft_rect", "width": 2400, "height": 1000, "layer": LAYERS["ground"] - 3,
        "red": 12, "green": 18, "blue": 38}}))

    def star(name, x, y, size, alpha):
        return [entity(name, x, y, {
                    "tag.Tag": {"tag": name},
                    "sprite2d.Sprite": {"atlas": "glow", "width": size, "height": size,
                                        "layer": LAYERS["ground"] - 1, "unlit": True,
                                        "additive": True, "alpha": 0, "red": 170,
                                        "green": 210, "blue": 255}}),
                bind(f"{name}_read", "camera", "camera2d.Camera.zoom", "sprite2d.Sprite.alpha",
                     low, high, alpha, 0, 1, onto=name)]
    for index, (x, y) in enumerate(OBS_SKY_ARROW):
        made += star(f"sky_star_{index}", x, y, 170, 255)
    for index, (x, y) in enumerate(OBS_SKY_SCATTERED):
        made += star(f"sky_dust_{index}", x, y, 90 + 20 * (index % 3), 190)
    for index, (a, b) in enumerate(OBS_SKY_LINES):
        (ax, ay), (bx, by) = OBS_SKY_ARROW[a], OBS_SKY_ARROW[b]
        name = f"sky_line_{index}"
        made += [entity(name, (ax + bx) / 2, (ay + by) / 2, {
                     "tag.Tag": {"tag": name},
                     "sprite2d.Sprite": {"atlas": "plain", "width": math.hypot(bx - ax, by - ay),
                                         "height": 8, "layer": LAYERS["ground"] - 1,
                                         "unlit": True, "additive": True, "alpha": 0,
                                         "red": 140, "green": 190, "blue": 255},
                     "transform2d.Rotation": {"angle": math.degrees(math.atan2(by - ay,
                                                                               bx - ax))}}),
                 bind(f"{name}_read", "camera", "camera2d.Camera.zoom", "sprite2d.Sprite.alpha",
                      low, high, 210, 0, 1, onto=name)]
    return made


GUARD_REACH = 260  # the invisible guardians push him back within this far


def observatory_guardians():
    """The low way (fiche Blanc: Blanc + Bleu, zone d'analyse): guardians stand in it, unseen;
    they push him back, he cannot tell from where. The zone of analysis scans them: seen, they
    stay seen, and only then can the black hole swallow them (unseen, nothing takes them)."""
    made = room_hint("guard_hint", "observatory.guards", (6050, OBS_LOW - 200, 400, 200))
    for index, x in enumerate(OBS_GUARDS):
        tag, seen = f"guard_{index}", f"guard_{index}_seen"
        made += [
            entity(tag, x, OBS_LOW - SENTINEL_HEIGHT, {
                "tag.Tag": {"tag": tag},
                "sprite2d.Sprite": {"atlas": "sentinel", "width": SENTINEL_SIZE[0],
                                    "height": SENTINEL_SIZE[1], "layer": LAYERS["hero"] - 1,
                                    "alpha": 0},
                "light2d.Light": {"radius": 0, "red": WATCHER_LIGHT[0],
                                  "green": WATCHER_LIGHT[1], "blue": WATCHER_LIGHT[2],
                                  "intensity": 0.45, "flicker": 0.2, "flicker_speed": 2.5},
                "attractor2d.Attractor": {"start_radius": GUARD_REACH,
                                          "max_radius": GUARD_REACH, "pull": -SENTINEL_PUSH,
                                          "pulls": ["hero"], "inner": 0},
                "particles2d.Emitter": {
                    "rate": 0, "lifetime": 1.6, "speed": GUARD_REACH / 1.8, "spread": 360,
                    "size": 14, "end_size": 4, "red": WATCHER_LIGHT[0],
                    "green": WATCHER_LIGHT[1], "blue": WATCHER_LIGHT[2], "alpha": 115,
                    "fade": True, "additive": True, "unlit": True,
                    "layer": LAYERS["hero"] - 2, "max": 40},
                "collision2d.Collider": {"width": 50, "height": 80, "layer": ["sentinel"],
                                         "mask": ["scan"]},
                "collision2d.Contacts": {},
                # (Unseen, too heavy for any well.)
                "attractor2d.Absorbable": {"mass": 1e6}}),
            raw_watch(f"{tag}_watch", tag, "collision2d.Contacts.count", seen, low=1, once=True),
            track(f"{tag}_shows", tag, "sprite2d.Sprite.alpha", [(0, 0), (30, 255)],
                  start=seen),
            on(f"{tag}_glows", seen, tag, "light2d.Light.radius", 220),
            on(f"{tag}_rings", seen, tag, "particles2d.Emitter.rate", 9),
            on(f"{tag}_can_go", seen, tag, "attractor2d.Absorbable.mass", 6)]
    return made


def observatory_echoes():
    """The hall of the echoes: four crystals hang in vaults over it; as he comes in they sing,
    one after the other, each its note. He makes them sing back in the same order, jumping into
    their vaults; a wrong one and they sing it all again. Sung back, the crystal that shuts the
    hall fades: the last shard is behind it."""
    made = room_hint("echo_hint", "observatory.echoes", (8150, OBS_LOW - 180, 300, 180))
    made += zone_watch("echo_listen", "echoes_sing", (8200, OBS_LOW - 90), (100, 180))
    made += [
        entity("echoes", 0, 0, {"tag.Tag": {"tag": "echoes"}, "rules.Sequence": {
            "done": "echoes_open", "wrong": "echoes_wrong", "once": True}}),
        # A wrong one: a low note, then the song again.
        entity("echoes_wrong_note", 8775, OBS_LOW - 90, {"sound.Sound": {
            "sound": "barrier_spawn", "action": "echoes_wrong", "volume": 0.8, "pitch": 0.5}}),
        {"name": "echoes_again", "components": {"rules.Press": {
            "start": "echoes_wrong", "action": "echoes_sing", "delay": 60, "ticks": 1}}},
        # The crystal that shuts the hall.
        entity("echo_door", OBS_ECHO_DOOR, OBS_LOW - 90, {
            "tag.Tag": {"tag": "echo_door"},
            "sprite2d.Sprite": {"atlas": "crystal", "width": 150, "height": 210,
                                "layer": LAYERS["hero"] + 2, "unlit": True, "alpha": 255,
                                "red": 70, "green": 115, "blue": 210},
            "light2d.Light": {"radius": 140, "red": BLUE[0], "green": BLUE[1],
                              "blue": BLUE[2], "intensity": 0.4},
            "collision2d.Collider": {"width": 40, "height": 180, "layer": ["ground"],
                                     "mask": [], "solid": True}}),
        on("echo_door_opens", "echoes_open", "echo_door", "collision2d.Collider.solid", 0),
        track("echo_door_fades", "echo_door", "sprite2d.Sprite.alpha", [(0, 255), (90, 0)],
              start="echoes_open"),
        track("echo_door_dims", "echo_door", "light2d.Light.radius", [(0, 140), (90, 0)],
              start="echoes_open")]
    for index, x in enumerate(OBS_ECHOES):
        tag, glow = f"echo_{index}", f"echo_glow_{index}"
        middle = x + 70
        made += [
            # Hung in its vault, pointing down.
            entity(tag, middle, OBS_LOW - 270, {
                "tag.Tag": {"tag": tag},
                "sprite2d.Sprite": {"atlas": "crystal", "width": 90, "height": 120,
                                    "layer": LAYERS["ground"] - 2, "unlit": True, "alpha": 130,
                                    "red": 120, "green": 170, "blue": 255},
                "transform2d.Rotation": {"angle": 180},
                "light2d.Light": {"radius": 60, "red": BLUE[0], "green": BLUE[1],
                                  "blue": BLUE[2], "intensity": 0.5},
                "sound.Sound": {"sound": "barrier_spawn", "action": glow, "volume": 0.9,
                                "pitch": OBS_ECHO_PITCH[index]}}),
            # Struck (he jumps into its vault): a step; it sings.
            *zone_watch(f"echo_touch_{index}", tag, (middle, OBS_LOW - 205), (120, 70)),
            {"name": f"{tag}_sings", "components": {"rules.Press": {
                "start": tag, "action": glow, "ticks": 1}}},
            {"name": f"{tag}_step", "components": {"rules.Step": {
                "sequence": "echoes", "order": OBS_ECHO_SONG.index(index), "action": tag}}},
            track(f"{tag}_flash", tag, "sprite2d.Sprite.alpha", [(0, 255), (50, 130)],
                  start=glow),
            track(f"{tag}_flash_light", tag, "light2d.Light.radius", [(0, 320), (50, 60)],
                  start=glow),
            # Sung back: all at once, a chord.
            {"name": f"{tag}_chord", "components": {"rules.Press": {
                "start": "echoes_open", "action": glow, "ticks": 1}}}]
    # The song, as he comes in and after a wrong one.
    for order, index in enumerate(OBS_ECHO_SONG):
        made.append({"name": f"echo_song_{order}", "components": {"rules.Press": {
            "start": "echoes_sing", "action": f"echo_glow_{index}", "delay": 30 + 55 * order,
            "ticks": 1}}})
    return made


OBS_ACTIONS = (["echoes_sing", "echoes_wrong", "echoes_open", "sky_hint_shows",
                "guard_hint_shows", "echo_hint_shows"] +
               [f"echo_{index}" for index in range(len(OBS_ECHOES))] +
               [f"echo_glow_{index}" for index in range(len(OBS_ECHOES))] +
               [f"guard_{index}_seen" for index in range(len(OBS_GUARDS))] +
               [f"falls_back_{index}" for index in range(2, 6)])


def observatory_falls():
    """A fall into the pit or the chasm brings him back to the last ledge (one cannot die in a
    structure): a short dark, and he stands there again."""
    made = [cover("fall_dark", 0, (0, 0, 0))]
    for index, (x, y, width, height, back) in enumerate(OBS_FALLS):
        zone = f"fall_{index}"
        action = f"falls_back_{index}"
        made += [
            entity(zone, x, y, {"tag.Tag": {"tag": zone},
                                "collision2d.Collider": {"width": width, "height": height,
                                                         "layer": ["structure"],
                                                         "mask": ["hero"]},
                                "collision2d.Contacts": {}}),
            raw_watch(f"{zone}_watch", zone, "collision2d.Contacts.count", action, low=1),
            on(f"{zone}_back_x", action, "hero", "transform2d.Position.x", back[0]),
            on(f"{zone}_back_y", action, "hero", "transform2d.Position.y", back[1]),
            on(f"{zone}_still", action, "hero", "transform2d.Velocity.y", 0),
            on(f"{zone}_still_x", action, "hero", "transform2d.Velocity.x", 0),
            track(f"{zone}_dark", "fall_dark", "sprite2d.Sprite.alpha",
                  [(0, 255), (10, 255), (45, 0)], start=action)]
    return made


def observatory(entry=OBS_ENTRY, found=0, intro=True):
    """The Observatory (fiche Bleu), the structure of the Blue: he falls into it from space.
    (entry and found: where he starts and how many shards he has, for the tests.)"""
    hero = hero_entity(*entry)
    hero["components"]["light2d.Light"]["radius"] = 120  # blind: his own glow shows little
    camera_made = camera(OBS_W, OBS_H, entry[1], stiffness=0.12)
    camera_made["components"]["light2d.Ambient"] = {"red": 6, "green": 8, "blue": 16}
    camera_made["components"]["camera2d.CameraFollow"].update(bound_top=0)
    kit = hands(fixed=False) + powers()
    for item in kit:
        components = item["components"]
        if item["name"] == "kit":
            components["loadout.Kit"].update({"unlocked": ["black", "white", "blue"],
                                              "change": "change"})
            components["ui.Wheel"]["action"] = "change"
        if item["name"] == "hand_left":
            components["loadout.Slot"]["item"] = "blue"  # the Blue lent (GDD §10)
        if item["name"] == "hand_right":
            components["loadout.Slot"]["item"] = "black"
    stays = [at_start(f"obs_{index}", "hero", field, value) for index, (field, value) in
             enumerate([("transform2d.Position.x", entry[0]),
                        ("transform2d.Position.y", entry[1]),
                        ("transform2d.Velocity.x", 0), ("transform2d.Velocity.y", 0),
                        ("transform2d.Rotation.angle", 0), ("gravity2d.Gravity.x", 0),
                        ("gravity2d.Gravity.y", 1800), ("gravity2d.Gravity.wells", 0),
                        ("gravity2d.Gravity.orient", 0), ("collision2d.Collider.width", HERO_W),
                        ("collision2d.Collider.height", HERO_H), ("sprite2d.Sprite.pivot_y", 0.5),
                        ("sprite2d.Animator.set", 0),
                        ("action_control.Controlled.horizontal", 1),
                        ("action_control.Controlled.vertical", 0),
                        ("action_control.Controlled.local", 0),
                        ("action_control.Controlled.speed", 240),
                        ("action_control.Controlled.acceleration", 1600),
                        ("action_control.Controlled.braking", 2400),
                        ("jump.Jumper.action", ACTIONS.index("jump")), ("jump.Jumper.local", 0),
                        ("collision2d.Body.local", 0), ("light2d.Light.radius", 120)])]
    stays += [at_start("obs_camera_upright", "camera", "camera2d.Camera.angle", 0),
              at_start("obs_camera_bounded", "camera", "camera2d.CameraFollow.bounded", 1)]
    for channel, value in zip(("red", "green", "blue"), (6, 8, 16)):
        stays.append(at_start(f"obs_ambient_{channel}", "camera", f"light2d.Ambient.{channel}",
                              value))
    # In a structure one cannot die: the Black and the White do not wear away.
    life = reserves(matter=80, carbon=80, floor=30)
    for item in life:
        if "reserve.Reserve" in item["components"]:
            item["components"]["reserve.Reserve"]["drain"] = 0
    life += [at_start(f"{kind}_kept_in_structure", kind, "reserve.Reserve.drain", 0)
             for kind in ("matter", "carbon")]
    film = structure_intro("observatory", "blue", (OBS_W, OBS_H), entry, 1500, intro)
    return (sky_entity() + [hero, camera_made] + observatory_ground() + hero_clips() +
            hero_trail() + kit + blue_power(lent=True) + panorama(ZOOM, cost=0) +
            analysis(cost=0) + inventory() + jump_hole() + life +
            fragments_holder() + pause_menu() + stays + phantom_platforms() +
            observatory_veils() + observatory_light() +
            observatory_shards(found) + observatory_heart() + observatory_falls() + film +
            observatory_sky_map() + observatory_guardians() + observatory_echoes() +
            observatory_glints() +
            [entity("obs_glow", 760, 1300, {"light2d.Light": {
                "radius": 600, "red": 60, "green": 90, "blue": 170, "intensity": 0.35}})])


def observatory_door():
    """In space, the Observatory's light (blue_call) is its door once the Echo has called him:
    coming into it, a blue light takes the screen, and he is inside."""
    return [
        bind("observatory_door_opens", "blue", "reserve.Reserve.gained",
             "collision2d.Collider.width", BLUE_CALL - 1, BLUE_CALL, 0, 700, 1,
             onto="observatory"),
        bind("observatory_door_opens_high", "blue", "reserve.Reserve.gained",
             "collision2d.Collider.height", BLUE_CALL - 1, BLUE_CALL, 0, 700, 1,
             onto="observatory"),
        {"name": "observatory_near_watch", "components": {"rules.Watch": {
            "source": "hero", "own": False, "field": "collision2d.Contacts.layers",
            "min": STRUCTURE_BIT, "max": 2 * STRUCTURE_BIT - 1, "action": "observatory_nears",
            "once": True}}},
        # The crystal itself, seen from afar once it calls.
        entity("observatory_crystal", 0, 0, {
            "tag.Tag": {"tag": "observatory_crystal"},
            "follow2d.Follow": {"target": "observatory", "stiffness": 1},
            "sprite2d.Sprite": {"atlas": "crystal", "width": 560, "height": 560,
                                "layer": LAYERS["hero"] - 7, "unlit": True, "alpha": 0,
                                "red": 150, "green": 195, "blue": 255}}),
        bind("observatory_crystal_shows", "blue", "reserve.Reserve.gained",
             "sprite2d.Sprite.alpha", BLUE_CALL - 1, BLUE_CALL, 0, 255, 1,
             onto="observatory_crystal"),
        cover("observatory_light", 0, (170, 205, 255)),
        track("observatory_takes", "observatory_light", "sprite2d.Sprite.alpha",
              [(0, 0), (70, 255)], start="observatory_nears"),
        {"name": "to_observatory_soon", "components": {"rules.Press": {
            "start": "observatory_nears", "action": "to_observatory", "delay": 75,
            "ticks": 2}}},
        entity("to_observatory", 0, 0, {"tag.Tag": {"tag": "to_observatory"}, "scene_switch.GoToScene": {
            "scene": "observatory", "use_action": True, "action": "to_observatory",
            "delay": LEAVE_TICKS}}),
        *leaving_cover("to_observatory", (236, 244, 255)),
    ]


# ---------------------------------------------------------------------------------------------
# The World-Seed (fiche Vert, ROADMAP phase 5: "Structure : la Graine-monde"), a first sketch made
# on the Observatory's pattern: he falls into a seed of green crystal; two chasms bar the way, a
# seed of a bridge in the middle of each: the Green lent makes it grow from side to side, and he
# crosses; at its heart, the fragment.
GREEN = POWER_COLOURS["green"]
# Its halls (Martin, 17 December 2026: plants, not bars; the fusions of the Green shown and
# needed, and the Blue of before): a branch to grow over a chasm, a vine up a wall, briars to
# wither (Noir + Vert), a root of sap that withdraws as soon as it is let go (Blanc + Vert: the
# source keeps it), roots in the dark (the Blue finds the seed that splits their wall), and the
# world-tree that lifts him to the fragment.
WS_W, WS_H = 6920, 2200
WS_ENTRY = (420, 300)
WS_FLOOR = 1200
WS_HIGH = 700  # the floor of the corridor of the briars and of the upper way of the roots
WS_LOW = 1300  # the floor of the lower way of the roots and of the heart
WS_ROOMS = [  # (x, y, width, height) from their top left corner
    (300, 0, 240, 900),       # the shaft he falls down
    (200, 850, 1100, 350),    # the first hall (floor WS_FLOOR)
    (1300, 850, 600, 1300),   # the first chasm: a branch to grow over it
    (1900, 850, 400, 350),    # the second hall
    (2300, 450, 620, 750),    # the slope of the vine
    (2920, 450, 1100, 250),   # the corridor of the briars (floor WS_HIGH)
    (3080, 300, 180, 160),    # ... a niche in its vault: the root of sap
    (4020, 450, 420, 1500),   # the second chasm: the branch of the root
    (4440, 450, 1300, 250),   # the upper way of the roots (floor WS_HIGH), the seed at its end
    (4620, 690, 100, 430),    # ... a shaft down (jumped over, or dropped into)
    (4440, 1100, 1300, 200),  # the lower way (floor WS_LOW), shut by a wall at its end
    (5740, 1100, 300, 200),   # ... past the wall
    (6040, 200, 760, 1100),   # the heart: the world-tree
]
# (No way back up the shaft: the lower way opens on the second chasm, and a fall there brings
# him back before its branch.)
WS_BRANCH = (1300, WS_FLOOR)  # the foot of the first branch (on the wall of the chasm)
WS_BRANCH_LONG = 630
WS_VINE = (2340, WS_FLOOR)  # the foot of the vine, that climbs the slope to the right
# Its broad leaves (world x of their middle, top): steps up to the corridor of the briars, each
# a charged jump above the last and clear of it (nothing over his head).
WS_VINE_STEPS = [(2400 + 100 * step, WS_FLOOR - 70 * (step + 1)) for step in range(6)]
VINE_PX = (640, 600)  # its picture: its left edge 40 left of its foot, its bottom on the floor
WS_VINE_PX = [(x - WS_VINE[0] + 40, top - (WS_FLOOR - VINE_PX[1])) for x, top in WS_VINE_STEPS]
VINE_BORN = [0.12 + 0.13 * step for step in range(6)]  # (shares of its growth) each leaf opens
WS_BRIAR = 3570  # the briars across the corridor (x)
WS_ROOT = (3170, 300)  # the root of sap: it hangs from here
WS_BRIDGE = (4020, WS_HIGH)  # the foot of the branch the root feeds
WS_BRIDGE_LONG = 440
WS_SEED = (5450, WS_HIGH)  # the seed whose root splits the wall under it
WS_HUSKS = [4950, 5200, 5700]  # dry seeds like it along the dark way: the Blue tells them apart
WS_WALL = 5450  # the wall it splits (x), in the lower way
WS_TREE = (6420, WS_LOW)  # the foot of the world-tree
PLANT_GROW = 12  # what the Green lent adds to a growth a second
PLANT_SOURCE = 9  # ... the source
PLANT_WITHER = 10  # what the anti-biomass takes a second
PLANT_DRAIN = 6  # what the root of sap loses a second, left to itself
WS_FALLS = [(1600, 2080, 600, 120, (1240, WS_FLOOR - HERO_H / 2 - 2)),
            (4230, 1880, 420, 120, (3960, WS_HIGH - HERO_H / 2 - 2))]
WS_HEART = (6420, 330)
WORLD_SEED_AT = (-2600, 2000)  # in space, from where he comes in
GREEN_CALL = 100  # the biomass gathered that opens it


# --- What grows in the World-Seed (Martin, 17 December 2026: "on veut de la biomasse, des
# branches, des vignes, quelque chose de végétal"): each plant a sheet of PLANT_FRAMES pictures,
# from nothing (or a bud) to grown; its growth (rules.Number) chooses the picture
# (sprite2d.FrameBind) and its solid parts follow it (bind).
PLANT_FRAMES = 12
PLANT_TOP = PLANT_FRAMES - 1  # the growth of a plant fully grown
PLANT_WOOD = {"wood": (66, 48, 34), "light": (128, 98, 66), "dark": (28, 20, 14)}
BRIAR_WOOD = {"wood": (54, 62, 34), "light": (98, 112, 58), "dark": (22, 26, 12)}
ROOT_WOOD = {"wood": (92, 72, 50), "light": (160, 128, 86), "dark": (40, 30, 20)}
PLANT_LEAF = {"leaf": (62, 150, 70), "light": (110, 200, 100), "vein": (36, 96, 44)}


def stroke(points, w0, w1, born, takes, look=None, thorns=False):
    """A stem, a branch, a root: a line through points, w0 wide at its start and w1 at its end,
    that grows along itself from born to born + takes (shares of the whole growth)."""
    return {"points": points, "w0": w0, "w1": w1, "born": born, "takes": takes,
            "look": look or PLANT_WOOD, "thorns": thorns}


def leaf(x, y, angle, length, width, born, flat=False):
    """A leaf from (x, y), pointing angle degrees (0: right, 90: down), length long; it opens
    from born on. flat: a broad leaf held level, its top flat (a step)."""
    return {"x": x, "y": y, "angle": angle, "length": length, "width": width, "born": born,
            "flat": flat}


def bent(start, end, wiggle=0.0, waves=1.0, steps=40, phase=0.0):
    """Points from start to end, waving across by wiggle."""
    (ax, ay), (bx, by) = start, end
    dx, dy = bx - ax, by - ay
    long = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / long, dx / long
    return [(ax + dx * u + nx * wiggle * math.sin(u * waves * 2 * math.pi + phase),
             ay + dy * u + ny * wiggle * math.sin(u * waves * 2 * math.pi + phase))
            for u in np.linspace(0, 1, steps)]


def along(points, share):
    """The point share of the way along points, and the direction there (radians)."""
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    goal, walked = share * sum(lengths), 0.0
    for (a, b), length in zip(zip(points, points[1:]), lengths):
        if walked + length >= goal or length == lengths[-1] and b == points[-1]:
            u = (goal - walked) / length if length else 0.0
            return ((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u),
                    math.atan2(b[1] - a[1], b[0] - a[0]))
        walked += length
    return points[-1], 0.0


def draw_stroke(draw, item, grown, scale):
    """Draws the part of a stroke grown so far (grown: its share, 0 to 1), its tip tapered."""
    if grown <= 0:
        return
    look, points = item["look"], item["points"]
    count = max(2, int(len(points) * grown))
    shown = points[:count]
    tip, _ = along(points, grown)
    shown = shown + [tip]
    for layer, colour, shrink_by, dx in (("dark", look["dark"], 1.0, 0.0),
                                         ("wood", look["wood"], 0.78, 0.0),
                                         ("light", look["light"], 0.32, -0.22)):
        for index, (a, b) in enumerate(zip(shown, shown[1:])):
            u = index / max(1, len(points) - 1)
            taper = min(1.0, max(0.3, (grown - u) * 7 + 0.3))
            width = (item["w0"] + (item["w1"] - item["w0"]) * u) * taper * shrink_by * scale
            off = dx * width
            a2 = (a[0] * scale + off, a[1] * scale + off)
            b2 = (b[0] * scale + off, b[1] * scale + off)
            draw.line([a2, b2], fill=colour + (255,), width=max(1, int(width)))
            r = width / 2
            draw.ellipse([b2[0] - r, b2[1] - r, b2[0] + r, b2[1] + r], fill=colour + (255,))
    if item["thorns"]:
        for index in range(2, count, 3):
            (x, y), angle = along(points, index / (len(points) - 1))
            side = 1 if index % 2 else -1
            u = index / max(1, len(points) - 1)
            width = (item["w0"] + (item["w1"] - item["w0"]) * u) * scale
            nx, ny = -math.sin(angle) * side, math.cos(angle) * side
            base = (x * scale + nx * width * 0.4, y * scale + ny * width * 0.4)
            tip_at = (base[0] + nx * 9 * scale + math.cos(angle) * 4 * scale,
                      base[1] + ny * 9 * scale + math.sin(angle) * 4 * scale)
            draw.polygon([(base[0] - math.cos(angle) * 3 * scale,
                           base[1] - math.sin(angle) * 3 * scale),
                          (base[0] + math.cos(angle) * 3 * scale,
                           base[1] + math.sin(angle) * 3 * scale), tip_at],
                         fill=(150, 60, 50, 255))


def draw_leaf(draw, item, opened, scale):
    """Draws a leaf opened by its share (0 to 1)."""
    if opened <= 0:
        return
    length, width = item["length"] * opened * scale, item["width"] * opened * scale
    x, y = item["x"] * scale, item["y"] * scale
    if item["flat"]:  # level, its top flat: a step
        top = y
        outline = [(x - length / 2, top), (x + length / 2, top)]
        for u in np.linspace(1, 0, 16):
            outline.append((x - length / 2 + length * u,
                            top + width * math.sin(math.pi * u) ** 0.7))
        draw.polygon(outline, fill=PLANT_LEAF["leaf"] + (255,))
        draw.polygon(outline[:2] + [(x + length * 0.4, top + width * 0.35),
                                    (x - length * 0.4, top + width * 0.35)],
                     fill=PLANT_LEAF["light"] + (255,))
        draw.line([(x - length * 0.45, top + width * 0.4), (x + length * 0.45, top + width * 0.4)],
                  fill=PLANT_LEAF["vein"] + (255,), width=max(1, int(2 * scale)))
        return
    angle = math.radians(item["angle"])
    ux, uy = math.cos(angle), math.sin(angle)
    nx, ny = -uy, ux
    left, right = [], []
    for u in np.linspace(0, 1, 14):
        half = width / 2 * math.sin(math.pi * u) ** 0.8
        cx, cy = x + ux * length * u, y + uy * length * u
        left.append((cx + nx * half, cy + ny * half))
        right.append((cx - nx * half, cy - ny * half))
    draw.polygon(left + right[::-1], fill=PLANT_LEAF["leaf"] + (255,))
    draw.polygon(left + [(x + ux * length, y + uy * length)][:0] + [
        (x + ux * length * u, y + uy * length * u) for u in np.linspace(1, 0, 14)],
        fill=PLANT_LEAF["light"] + (255,))
    draw.line([(x, y), (x + ux * length, y + uy * length)], fill=PLANT_LEAF["vein"] + (255,),
              width=max(1, int(1.5 * scale)))


def plant_frames(size, strokes, leaves, buds=(), glow=(120, 230, 130)):
    """The PLANT_FRAMES pictures of a plant growing (size in world units: a pixel a unit): its
    strokes grow, its leaves open; buds (x, y, size) are there from the first; a faint glow of
    life around it all."""
    w, h = size
    scale = SUPER
    frames = []
    for frame in range(PLANT_FRAMES):
        t = frame / PLANT_TOP
        picture = Image.new("RGBA", (w * scale, h * scale), (0, 0, 0, 0))
        draw = ImageDraw.Draw(picture)
        for item in strokes:
            draw_stroke(draw, item, min(1.0, max(0.0, (t - item["born"]) / item["takes"])),
                        scale)
        for item in leaves:
            draw_leaf(draw, item, min(1.0, max(0.0, (t - item["born"]) / 0.12)), scale)
        for x, y, side in buds:
            r = side / 2 * scale
            draw.ellipse([x * scale - r, y * scale - r * 1.3, x * scale + r, y * scale + r * 0.7],
                         fill=PLANT_LEAF["light"] + (255,))
        alpha = np.asarray(picture, dtype=np.float64)[..., 3] / 255.0
        rgb = np.asarray(picture, dtype=np.float64)[..., :3]
        halo = blur(alpha, 6 * scale) * 0.45
        out_alpha = alpha + halo * (1 - alpha)
        out_rgb = (rgb * alpha[..., None] + np.array(glow) * (halo * (1 - alpha))[..., None]) / \
            np.maximum(out_alpha[..., None], 1e-4)
        frames.append(shrink(out_rgb, out_alpha, w, h))
    return frames


BRANCH_PX = (660, 220)  # the branch that bridges a chasm: its foot at (0, BRANCH_Y)
BRANCH_Y = 80
BRANCH_GROWS = 0.85  # the share of the growth its length takes


def branch_frames(length=630, seed=11):
    """A branch that grows level from a wall across a chasm: thick at its foot, twigs up and
    down along it, leaves; its top is where he walks."""
    rng = np.random.default_rng(seed)
    main = [(x, BRANCH_Y + 5 * math.sin(x / 110) + x * 0.012) for x in np.linspace(0, length, 60)]
    strokes = [stroke(main, 34, 12, 0, BRANCH_GROWS)]
    leaves = []
    for index, share in enumerate((0.16, 0.3, 0.45, 0.6, 0.74, 0.88)):
        (x, y), _ = along(main, share)
        up = index % 2 == 0
        angle = math.radians(-55 if up else 40) + rng.uniform(-0.2, 0.2)
        reach = rng.uniform(60, 100)
        end = (x + math.cos(angle) * reach, y + math.sin(angle) * reach)
        born = BRANCH_GROWS * share
        strokes.append(stroke(bent((x, y), end, 6, 1, 12), 11, 3, born, 0.18))
        for k in range(3):
            at_share = 0.5 + 0.25 * k
            (lx, ly), a = along(bent((x, y), end, 6, 1, 12), at_share)
            leaves.append(leaf(lx, ly, math.degrees(a) + (k - 1) * 40, rng.uniform(26, 38),
                               rng.uniform(12, 16), born + 0.12 + 0.03 * k))
        leaves.append(leaf(x, y + 14, 100 + rng.uniform(-20, 20), rng.uniform(24, 34), 12,
                           born + 0.1))
    return plant_frames(BRANCH_PX, strokes, leaves, buds=[(6, BRANCH_Y - 4, 26)])


def vine_frames(steps, seed=12):
    """A vine that climbs a slope from its foot (40 from the left of its picture, on its bottom):
    a waving stem that reaches each broad level leaf (steps: x of its middle, top, in the
    picture) as it grows (VINE_BORN), small leaves along it."""
    rng = np.random.default_rng(seed)
    w, h = VINE_PX
    knots = [(40, h - 4)] + [(x - 34, top + 16) for x, top in steps] + \
        [(steps[-1][0] + 40, steps[-1][1] - 30)]
    strokes, leaves = [], []
    for index, (start, end) in enumerate(zip(knots, knots[1:])):
        born = 0 if index == 0 else VINE_BORN[index - 1]
        takes = (VINE_BORN[index] if index < len(VINE_BORN) else 0.95) - born
        strokes.append(stroke(bent(start, end, 10, 0.5, 14, index), 16 - index, 14 - index,
                              born, max(0.05, takes)))
        for k in range(2):
            (lx, ly), angle = along(bent(start, end, 10, 0.5, 14, index), 0.35 + 0.35 * k)
            side = 1 if k else -1
            leaves.append(leaf(lx, ly, math.degrees(angle) + side * rng.uniform(50, 80),
                               rng.uniform(22, 32), 12, born + takes * (0.4 + 0.3 * k)))
    for (x, top), born in zip(steps, VINE_BORN):
        leaves.append(leaf(x, top, 0, 86, 22, born - 0.02, flat=True))
    return plant_frames(VINE_PX, strokes, leaves, buds=[(40, h - 10, 22)])


BRIAR_PX = (240, 280)


def briar_frames(seed=13):
    """Briars: thorny stems that tangle, from the ground up and across (grown, they bar the
    way; withered, nothing is left of them but their foot)."""
    rng = np.random.default_rng(seed)
    w, h = BRIAR_PX
    strokes = []
    for index in range(11):
        foot = (rng.uniform(30, w - 30), h - 4)
        end = (rng.uniform(10, w - 10), rng.uniform(16, h * 0.55))
        strokes.append(stroke(bent(foot, end, rng.uniform(20, 45), rng.uniform(0.6, 1.4), 30,
                                    rng.uniform(0, 6)), rng.uniform(8, 11), 3,
                              rng.uniform(0, 0.3), 0.6, BRIAR_WOOD, thorns=True))
    leaves = [leaf(rng.uniform(30, w - 30), rng.uniform(40, h - 40), rng.uniform(0, 360),
                   rng.uniform(16, 24), 9, rng.uniform(0.5, 0.85)) for _ in range(10)]
    return plant_frames(BRIAR_PX, strokes, leaves, glow=(140, 170, 90))


ROOT_PX = (220, 320)  # the root of sap that hangs from a vault


def sap_root_frames(seed=14):
    """A root that hangs from a vault and swells with sap: roots that reach down, pods of sap
    that glow along them."""
    rng = np.random.default_rng(seed)
    w, h = ROOT_PX
    main = bent((w / 2, 0), (w / 2 + 10, h - 30), 14, 1.5, 40)
    strokes = [stroke(main, 26, 6, 0, 0.7, ROOT_WOOD)]
    leaves = []
    for index, share in enumerate((0.2, 0.35, 0.5, 0.65, 0.8)):
        (x, y), _ = along(main, share)
        side = 1 if index % 2 else -1
        end = (x + side * rng.uniform(50, 90), y + rng.uniform(40, 80))
        strokes.append(stroke(bent((x, y), end, 8, 1, 14), 11, 3, 0.7 * share, 0.25,
                              ROOT_WOOD))
    return plant_frames(ROOT_PX, strokes, leaves, buds=[(w / 2, 8, 30)], glow=(200, 230, 120))


SPLIT_PX = (220, 660)  # the root that splits a wall: from its seed at the top, down


def split_root_frames(seed=15):
    """A root that grows down from a seed through the rock and splits it: thick, knotted,
    rootlets spreading out of it."""
    rng = np.random.default_rng(seed)
    w, h = SPLIT_PX
    main = bent((w / 2, 10), (w / 2 + 20, h - 10), 18, 2, 60)
    strokes = [stroke(main, 34, 14, 0, 0.9, ROOT_WOOD)]
    for index, share in enumerate(np.linspace(0.12, 0.92, 9)):
        (x, y), _ = along(main, share)
        side = 1 if index % 2 else -1
        end = (x + side * rng.uniform(50, 100), y + rng.uniform(20, 70))
        strokes.append(stroke(bent((x, y), end, 6, 1, 12), 10, 2, 0.9 * share, 0.15,
                              ROOT_WOOD))
    return plant_frames(SPLIT_PX, strokes, [], buds=[(w / 2, 14, 34)], glow=(200, 230, 120))


TREE_PX = (560, 980)  # the world-tree of the heart: its foot at the bottom middle
TREE_LOW, TREE_HIGH = 40, 900  # how tall it is, a sapling, then grown
TREE_GROWS = 0.9


def tree_height(t):
    return TREE_LOW + (TREE_HIGH - TREE_LOW) * min(1.0, t / TREE_GROWS)


def tree_frames(seed=16):
    """The world-tree: a trunk that rises, branches spreading from it, leaves; at its top, a
    broad crown of leaves (the hero stands on it and is lifted up)."""
    rng = np.random.default_rng(seed)
    w, h = TREE_PX
    foot = (w / 2, h - 6)
    trunk = bent(foot, (w / 2, h - 6 - TREE_HIGH), 16, 1.2, 80)
    strokes = [stroke(trunk, 64, 22, 0, TREE_GROWS)]
    leaves = []
    for index, share in enumerate(np.linspace(0.18, 0.86, 9)):
        (x, y), _ = along(trunk, share)
        side = 1 if index % 2 else -1
        end = (x + side * rng.uniform(120, 220), y - rng.uniform(40, 120))
        born = TREE_GROWS * share
        branch = bent((x, y), end, 12, 1, 20)
        strokes.append(stroke(branch, 20, 5, born, 0.2))
        for k in range(5):
            (lx, ly), a = along(branch, 0.4 + 0.15 * k)
            leaves.append(leaf(lx, ly, math.degrees(a) + rng.uniform(-70, 70),
                               rng.uniform(28, 42), rng.uniform(13, 18), born + 0.1 + 0.02 * k))
    frames = plant_frames(TREE_PX, strokes, leaves, buds=[(w / 2, h - 10, 30)])
    # Its crown, where its trunk has reached: a broad pad of leaves, level on top.
    for frame, picture in enumerate(frames):
        top = h - 6 - tree_height(frame / PLANT_TOP)
        draw = ImageDraw.Draw(picture)
        for k in range(9):
            dx = (k - 4) * 22
            draw.ellipse([w / 2 + dx - 30, top - 4 + abs(k - 4) * 2, w / 2 + dx + 30,
                          top + 26 + abs(k - 4) * 2], fill=PLANT_LEAF["leaf"] + (255,))
        draw.rectangle([w / 2 - 100, top - 2, w / 2 + 100, top + 4], fill=PLANT_LEAF["light"] + (255,))
    return frames


PLANT_SHEETS = {"plant_branch": (branch_frames, BRANCH_PX), "plant_briar": (briar_frames, BRIAR_PX),
                "plant_root": (sap_root_frames, ROOT_PX), "plant_split": (split_root_frames, SPLIT_PX),
                "plant_tree": (tree_frames, TREE_PX)}


def save_plants():
    """The sheets of the plants of the World-Seed."""
    for name, (make, (w, h)) in PLANT_SHEETS.items():
        save(sheet_of(make(), 4, w, h), name, cell=(w, h))
    save(sheet_of(vine_frames(WS_VINE_PX), 4, *VINE_PX), "plant_vine", cell=VINE_PX)


def world_seed_ground():
    """The wood of the World-Seed, its rooms carved in it; behind, its back wall of a darker
    wood (inside a seed, not the stars)."""
    made = structure_ground("world_seed", WS_W, WS_H,
                            {"red": 8, "green": 22, "blue": 12, "top_red": 90, "top_green": 200,
                             "top_blue": 120, "lip": 6, "grain": 0.14}, WS_ROOMS,
                            back=(20, 24, 13))
    made[0]["name"] = "world_seed_ground"
    return made


def plant(name, at, atlas, size, foot, grown=0, sought=False):
    """A plant of the World-Seed: what the Green touches (at: its bud, its seed, its root; on the
    layer plant) holds its growth (rules.Number, 0 to PLANT_TOP); its picture (atlas, size,
    the point foot of the picture on at) shows that growth."""
    tag = f"{name}_look"
    # (Sought: the Blue lent seeks it; its growth is read by that tag, the only one sought.)
    sensor = {"tag.Tag": {"tag": "sought" if sought else name}, "rules.Number": {"value": grown},
              "collision2d.Collider": {"width": 40, "height": 40, "layer": ["plant"],
                                       "mask": []}}
    made = [entity(name, at[0], at[1], sensor)]
    look = entity(tag, at[0] - foot[0] + size[0] / 2, at[1] - foot[1] + size[1] / 2, {
        "tag.Tag": {"tag": tag},
        "rules.Number": {"value": grown},
        "sprite2d.Sprite": {"atlas": atlas, "width": size[0], "height": size[1],
                            "layer": LAYERS["hero"] - 2, "unlit": True},
        "sprite2d.FrameBind": {"field": "rules.Number.value", "frame_count": PLANT_FRAMES}})
    made.append(look)
    return made


def follows_growth(name, source, target, onto, low, high, out_low, out_high):
    """A number of onto that follows the growth of the plant source."""
    return {"name": name, "components": {"bind.Bind": {
        "source": "rules.Number.value", "from": source, "target": target, "onto": onto,
        "low": low, "high": high, "out_low": out_low, "out_high": out_high, "power": 1}}}


def copies_growth(name, source, onto):
    return {"name": name, "components": {"bind.Bind": {
        "source": "rules.Number.value", "from": source, "target": "rules.Number.value",
        "onto": onto, "copy": True}}}


def branch_body(name, foot, long, growth):
    """The body of a branch growing level from foot: as long as it has grown (its top where he
    walks)."""
    x, y = foot
    full = PLANT_TOP * BRANCH_GROWS * min(1.0, long / WS_BRANCH_LONG)
    # (Its top a little under the floor it grows from: the ground lies a few units lower than
    # its rooms say, and he steps onto it without a jump.)
    return [entity(name, x, y + 17, {
                "tag.Tag": {"tag": name},
                "collision2d.Collider": {"width": 0, "height": 24, "layer": ["ground"],
                                         "mask": [], "solid": True}}),
            follows_growth(f"{name}_long", growth, "collision2d.Collider.width", name, 0, full,
                           0, long),
            follows_growth(f"{name}_middle", growth, "transform2d.Position.x", name, 0, full,
                           x, x + long / 2)]


def world_seed_plants():
    """What grows in the World-Seed (fiche Vert): the Green lent makes a plant grow where it is
    held (its bud, its seed); each shows its growth and gives what it has grown a body."""
    branch_foot = (0, BRANCH_Y - 17)  # (the top of the branch at its foot)
    made = []
    # The branch over the first chasm.
    made += plant("branch_0", (WS_BRANCH[0] + 20, WS_BRANCH[1] - 10), "plant_branch",
                  BRANCH_PX, (branch_foot[0] - 20, branch_foot[1] - 10))
    made += branch_body("branch_0_body", WS_BRANCH, WS_BRANCH_LONG, "branch_0")
    # The vine up the wall: its broad leaves are steps, there once they have opened.
    made += plant("vine_0", (WS_VINE[0], WS_VINE[1] - 12), "plant_vine", VINE_PX,
                  (40, VINE_PX[1] - 12))
    for index, (x, top) in enumerate(WS_VINE_STEPS):
        opened = PLANT_TOP * min(1.0, VINE_BORN[index] + 0.1)
        step = f"vine_step_{index}"
        made += [entity(step, x, top + 6, {
                     "tag.Tag": {"tag": step},
                     "collision2d.Collider": {"width": 80, "height": 12, "layer": ["ground"],
                                              "mask": [], "solid": False}}),
                 follows_growth(f"{step}_holds", "vine_0", "collision2d.Collider.solid", step,
                                opened - 0.02, opened, 0, 1)]
    # The briars across the corridor: grown, they bar it.
    made += plant("briar_0", (WS_BRIAR, WS_HIGH - 125), "plant_briar", BRIAR_PX,
                  (BRIAR_PX[0] / 2, BRIAR_PX[1] - 125), grown=PLANT_TOP)
    made += [entity("briar_0_body", WS_BRIAR, WS_HIGH - 125, {
                 "tag.Tag": {"tag": "briar_0_body"},
                 "collision2d.Collider": {"width": 130, "height": 250, "layer": ["ground"],
                                          "mask": [], "solid": True}}),
             follows_growth("briar_0_bars", "briar_0", "collision2d.Collider.solid",
                            "briar_0_body", 2, 2.02, 0, 1)]
    # The root of sap in its niche: it withdraws when left to itself; it feeds the branch over
    # the second chasm, far from it.
    made += plant("sap_root", (WS_ROOT[0], WS_ROOT[1] + 60), "plant_root", ROOT_PX,
                  (ROOT_PX[0] / 2, 60))
    made += [entity("sap_root_drains", WS_ROOT[0], WS_ROOT[1] + 60, {
                 "area_effect.AreaEffect": {"width": 120, "height": 120, "layers": ["plant"],
                                            "field": "rules.Number.value", "rate": -PLANT_DRAIN,
                                            "min": 0, "max": PLANT_TOP}}),
             entity("sap_glow", WS_ROOT[0], WS_ROOT[1] + 140, {
                 "tag.Tag": {"tag": "sap_glow"},
                 "light2d.Light": {"radius": 0, "red": 200, "green": 230, "blue": 120,
                                   "intensity": 0.6}}),
             follows_growth("sap_glows", "sap_root", "light2d.Light.radius", "sap_glow", 0,
                            PLANT_TOP, 40, 260)]
    made.append(entity("branch_1", 0, 0, {"tag.Tag": {"tag": "branch_1"},
                                          "rules.Number": {}}))
    made.append(copies_growth("branch_1_fed", "sap_root", "branch_1"))
    look = plant("branch_1_seen", (WS_BRIDGE[0] + 20, WS_BRIDGE[1] - 10), "plant_branch",
                 BRANCH_PX, (branch_foot[0] - 20, branch_foot[1] - 10))[1]
    made += [look, copies_growth("branch_1_shows", "sap_root", "branch_1_seen_look")]
    made += branch_body("branch_1_body", WS_BRIDGE, WS_BRIDGE_LONG, "sap_root")
    # The seed at the end of the upper way of the roots (the Blue seeks it): its root grows
    # down through the rock and splits the wall that shuts the lower way.
    made += plant("seed_0", (WS_SEED[0], WS_SEED[1] - 14), "plant_split", SPLIT_PX,
                  (SPLIT_PX[0] / 2 - 20, 14), sought=True)
    made.append(copies_growth("seed_0_shows", "sought", "seed_0_look"))
    made += [entity(f"husk_{index}", x + 20,
                    WS_SEED[1] - 14 - 14 + SPLIT_PX[1] / 2, {
                        "sprite2d.Sprite": {"atlas": "plant_split", "frame": 0,
                                            "width": SPLIT_PX[0], "height": SPLIT_PX[1],
                                            "layer": LAYERS["hero"] - 2, "unlit": True}})
             for index, x in enumerate(WS_HUSKS)]
    made += [entity("seed_growth", 0, 0, {"tag.Tag": {"tag": "seed_growth"},
                                          "rules.Number": {}}),
             {"name": "seed_growth_read", "components": {"bind.Bind": {
                 "source": "rules.Number.value", "from": "seed_0_look",
                 "target": "rules.Number.value", "onto": "seed_growth", "copy": True}}},
             entity("ws_wall", WS_WALL, WS_LOW - 100, {
                 "tag.Tag": {"tag": "ws_wall"},
                 "sprite2d.Sprite": {"atlas": "rock", "frame": 0, "width": 90, "height": 220,
                                     "layer": LAYERS["hero"] - 3, "red": 70, "green": 90,
                                     "blue": 60},
                 "collision2d.Collider": {"width": 40, "height": 200, "layer": ["ground"],
                                          "mask": [], "solid": True}}),
             follows_growth("ws_wall_splits", "seed_growth", "collision2d.Collider.solid",
                            "ws_wall", PLANT_TOP - 0.6, PLANT_TOP - 0.5, 1, 0),
             follows_growth("ws_wall_falls", "seed_growth", "sprite2d.Sprite.alpha", "ws_wall",
                            PLANT_TOP - 1, PLANT_TOP - 0.5, 255, 0)]
    # The world-tree: its crown is what the Green touches (it lifts him); its picture follows.
    x, y = WS_TREE
    made += [entity("world_tree", x, y - TREE_LOW + 12, {
                 "tag.Tag": {"tag": "world_tree"}, "rules.Number": {},
                 "collision2d.Collider": {"width": 200, "height": 24,
                                          "layer": ["ground", "plant"], "mask": [],
                                          "solid": True}}),
             follows_growth("world_tree_rises", "world_tree", "transform2d.Position.y",
                            "world_tree", 0, PLANT_TOP * TREE_GROWS, y - TREE_LOW + 12,
                            y - TREE_HIGH + 12),
             entity("world_tree_look", x, y - TREE_PX[1] / 2 + 6, {
                 "tag.Tag": {"tag": "world_tree_look"}, "rules.Number": {},
                 "sprite2d.Sprite": {"atlas": "plant_tree", "width": TREE_PX[0],
                                     "height": TREE_PX[1], "layer": LAYERS["hero"] - 2,
                                     "unlit": True},
                 "sprite2d.FrameBind": {"field": "rules.Number.value",
                                        "frame_count": PLANT_FRAMES}}),
             copies_growth("world_tree_shows", "world_tree", "world_tree_look")]
    # Each plant's picture follows its growth.
    for name in ("branch_0", "vine_0", "briar_0", "sap_root"):
        made.append(copies_growth(f"{name}_shows", name, f"{name}_look"))
    return made


def world_seed_hints():
    """What its halls ask, named once (the gesture, never the answer)."""
    return (room_hint("ws_briar_hint", "world_seed.briars", (2920, 450, 300, 250)) +
            room_hint("ws_root_hint", "world_seed.root", (3720, 450, 300, 250)) +
            room_hint("ws_dark_hint", "world_seed.dark", (4440, 450, 200, 250)) +
            room_hint("ws_tree_hint", "world_seed.tree", (6040, 1000, 200, 300)))


def world_seed_falls():
    """A fall into a chasm brings him back to its edge (one cannot die in a structure)."""
    made = [cover("ws_fall_dark", 0, (0, 0, 0))]
    for index, (x, y, width, height, back) in enumerate(WS_FALLS):
        zone, action = f"ws_fall_{index}", f"ws_falls_back_{index}"
        made += [
            entity(zone, x, y, {"tag.Tag": {"tag": zone},
                                "collision2d.Collider": {"width": width, "height": height,
                                                         "layer": ["structure"],
                                                         "mask": ["hero"]},
                                "collision2d.Contacts": {}}),
            raw_watch(f"{zone}_watch", zone, "collision2d.Contacts.count", action, low=1),
            on(f"{zone}_back_x", action, "hero", "transform2d.Position.x", back[0]),
            on(f"{zone}_back_y", action, "hero", "transform2d.Position.y", back[1]),
            on(f"{zone}_still", action, "hero", "transform2d.Velocity.y", 0),
            on(f"{zone}_still_x", action, "hero", "transform2d.Velocity.x", 0),
            track(f"{zone}_dark", "ws_fall_dark", "sprite2d.Sprite.alpha",
                  [(0, 255), (10, 255), (45, 0)], start=action)]
    return made


def world_seed_heart():
    """Its heart: a great seed of light. Come into it, the fragment glides into his hand: a flash,
    the camera far back, the Green his for good (the leaves of the trees take their colour), and
    he goes back to space."""
    x, y = WS_HEART
    taken = "green_taken"
    return [
        entity("ws_heart", x, y, {
            "tag.Tag": {"tag": "ws_heart"},
            "sprite2d.Sprite": {"atlas": "glow", "width": 340, "height": 340,
                                "layer": LAYERS["hero"] - 4, "unlit": True, "additive": True,
                                "alpha": 200, "red": GREEN[0], "green": GREEN[1],
                                "blue": GREEN[2]},
            "light2d.Light": {"radius": 420, "red": GREEN[0], "green": GREEN[1],
                              "blue": GREEN[2], "intensity": 0.6, "flicker": 0.1,
                              "flicker_speed": 0.6},
            "collision2d.Collider": {"width": 200, "height": 200, "layer": ["structure"],
                                     "mask": ["hero"]},
            "collision2d.Contacts": {}}),
        entity("fragment_green", x, y, {
            "tag.Tag": {"tag": "fragment_green"},
            "sprite2d.Sprite": {"atlas": "gem", "width": 120, "height": 120,
                                "layer": LAYERS["hero"] + 6, "unlit": True,
                                "red": min(255, GREEN[0] + 40), "green": min(255, GREEN[1] + 40),
                                "blue": min(255, GREEN[2] + 40)},
            "follow2d.Follow": {"target": "hero", "stiffness": 0, "offset_y": -18},
            "particles2d.Emitter": {
                "rate": 30, "lifetime": 1.2, "speed": 30, "speed_spread": 20, "spread": 360,
                "size": 6, "end_size": 1, "red": GREEN[0], "green": GREEN[1],
                "blue": GREEN[2], "alpha": 220, "fade": True, "additive": True,
                "unlit": True, "layer": LAYERS["hero"] + 5, "area_width": 60,
                "area_height": 60, "max": 80}}),
        raw_watch("ws_heart_reached_watch", "ws_heart", "collision2d.Contacts.count", taken,
                  low=1, once=True),
        *heart_stops("green_taken_stops", taken, "ws_heart"),
        on("green_taken_no_jump", taken, "hero", "jump.Jumper.action", ACTIONS.index("locked")),
        track("green_fragment_comes", "fragment_green", "follow2d.Follow.stiffness",
              [(0, 0), (60, 0.02), (150, 0.2), (160, 1)], start=taken),
        track("green_fragment_shrinks", "fragment_green", "sprite2d.Sprite.width",
              [(0, 120), (150, 60), (170, 1)], start=taken),
        track("green_fragment_shrinks_high", "fragment_green", "sprite2d.Sprite.height",
              [(0, 120), (150, 60), (170, 1)], start=taken),
        track("green_fragment_gone", "fragment_green", "sprite2d.Sprite.alpha",
              [(169, 255), (170, 0)], start=taken, smooth=False),
        on("green_fragment_quiet", taken, "fragment_green", "particles2d.Emitter.rate", 0),
        {"name": "green_taken_is_his", "components": {"rules.Press": {
            "start": taken, "action": "green_owned", "delay": 160, "ticks": 1}}},
        on("green_is_his", "green_owned", FRAGMENTS_TAG, "rules.Number.value",
           power_bits("green"), add=True),
        on("green_calls_no_more", "green_owned", "green", "reserve.Reserve.gained", -1e6),
        track("green_taken_flash", "ws_flash", "sprite2d.Sprite.alpha",
              [(160, 0), (168, 150), (215, 0)], start=taken),
        track("green_taken_zoom", "camera", "camera2d.Camera.zoom",
              [(0, ZOOM), (130, ZOOM * 1.3), (165, ZOOM * 1.3), (520, ZOOM * 0.4)],
              start=taken),
        *fragment_burst("green", taken, 160),
        track("green_taken_title", "green_name", "text2d.Text.alpha",
              [(200, 0), (260, 255), (560, 255), (640, 0)], start=taken),
        track("green_taken_line", "green_line", "text2d.Text.alpha",
              [(240, 0), (300, 230), (560, 230), (640, 0)], start=taken),
        {"name": "green_taken_leaves", "components": {"rules.Press": {
            "start": taken, "action": "to_voyage", "delay": OBS_TAKEN, "ticks": 2}}},
        entity("to_voyage", 0, 0, {"scene_switch.GoToScene": {
            "scene": "voyage", "use_action": True, "action": "to_voyage"}}),
        *dark_out("ws_dark_out", taken, OBS_TAKEN),
        cover("ws_flash", 0, (200, 255, 210)),
        entity("green_name", SCREEN_W / 2, SCREEN_H / 2 - 60, {
            "tag.Tag": {"tag": "green_name"},
            "text2d.Text": {"string": "green.name", "font": "font", "size": 84,
                            "spacing": 10, "pivot_x": 0.5, "pivot_y": 0.5, "screen": True,
                            "alpha": 0, "red": 150, "green": 235, "blue": 170}}),
        entity("green_line", SCREEN_W / 2, SCREEN_H / 2 + 30, {
            "tag.Tag": {"tag": "green_line"},
            "text2d.Text": {"string": "green.line", "font": "font", "size": 30,
                            "pivot_x": 0.5, "pivot_y": 0.5, "screen": True, "alpha": 0}}),
        entity("world_seed_name", SCREEN_W / 2, 200, {
            "tag.Tag": {"tag": "world_seed_name"},
            "text2d.Text": {"string": "world_seed.name", "font": "font", "size": 60,
                            "spacing": 8, "pivot_x": 0.5, "pivot_y": 0.5, "screen": True,
                            "alpha": 0, "red": 150, "green": 235, "blue": 170}}),
        entity("world_seed_hint", SCREEN_W / 2, 270, {
            "tag.Tag": {"tag": "world_seed_hint"},
            "text2d.Text": {"string": "world_seed.hint", "font": "font", "size": 28,
                            "pivot_x": 0.5, "pivot_y": 0.5, "screen": True, "alpha": 0}}),
        track("world_seed_name_shows", "world_seed_name", "text2d.Text.alpha",
              [(90, 0), (150, 255), (420, 255), (500, 0)]),
        track("world_seed_hint_shows", "world_seed_hint", "text2d.Text.alpha",
              [(150, 0), (210, 230), (700, 230), (780, 0)]),
    ]


def world_seed(entry=WS_ENTRY):
    """The World-Seed: he falls into it from space; the Green lent in his right hand."""
    hero = hero_entity(*entry)
    camera_made = camera(WS_W, WS_H, entry[1], stiffness=0.12)
    camera_made["components"]["light2d.Ambient"] = {"red": 8, "green": 16, "blue": 10}
    camera_made["components"]["camera2d.CameraFollow"].update(bound_top=0)
    kit = hands(fixed=False) + powers()
    for item in kit:
        components = item["components"]
        if item["name"] == "kit":
            components["loadout.Kit"].update({"unlocked": ["black", "white", "blue", "green"],
                                              "change": "change"})
            components["ui.Wheel"]["action"] = "change"
        if item["name"] == "hand_left":
            components["loadout.Slot"]["item"] = "white"
        if item["name"] == "hand_right":
            components["loadout.Slot"]["item"] = "green"  # the Green lent
    # (As in the Observatory: what he was in space or on a planet is set back as it starts.)
    stays = [at_start(f"ws_{index}", "hero", field, value) for index, (field, value) in
             enumerate([("transform2d.Position.x", entry[0]),
                        ("transform2d.Position.y", entry[1]),
                        ("transform2d.Velocity.x", 0), ("transform2d.Velocity.y", 0),
                        ("transform2d.Rotation.angle", 0), ("gravity2d.Gravity.x", 0),
                        ("gravity2d.Gravity.y", 1800), ("gravity2d.Gravity.wells", 0),
                        ("gravity2d.Gravity.orient", 0), ("collision2d.Collider.width", HERO_W),
                        ("collision2d.Collider.height", HERO_H), ("sprite2d.Sprite.pivot_y", 0.5),
                        ("sprite2d.Animator.set", 0),
                        ("action_control.Controlled.horizontal", 1),
                        ("action_control.Controlled.vertical", 0),
                        ("action_control.Controlled.local", 0),
                        ("action_control.Controlled.speed", 240),
                        ("action_control.Controlled.acceleration", 1600),
                        ("action_control.Controlled.braking", 2400),
                        ("jump.Jumper.action", ACTIONS.index("jump")), ("jump.Jumper.local", 0),
                        ("collision2d.Body.local", 0)])]
    stays += [at_start("ws_camera_zoom", "camera", "camera2d.Camera.zoom", ZOOM),
              at_start("ws_camera_upright", "camera", "camera2d.Camera.angle", 0),
              at_start("ws_camera_bounded", "camera", "camera2d.CameraFollow.bounded", 1),
              at_start("ws_camera_x", "camera", "transform2d.Position.x", entry[0]),
              at_start("ws_camera_y", "camera", "transform2d.Position.y", entry[1]),
              at_start("ws_camera_follows", "camera", "camera2d.CameraFollow.follow_x", 1)]
    life = reserves(matter=80, carbon=80, floor=30)
    for item in life:
        if "reserve.Reserve" in item["components"]:
            item["components"]["reserve.Reserve"]["drain"] = 0
    life += [at_start(f"{kind}_kept_in_seed", kind, "reserve.Reserve.drain", 0)
             for kind in ("matter", "carbon")]
    return (sky_entity() + [hero, camera_made] + world_seed_ground() + hero_clips() +
            hero_trail() + kit + green_power(lent=True) + blue_power(lent=True) +
            panorama(ZOOM, cost=0) + inventory() + jump_hole() + life +
            fragments_holder() + pause_menu() + stays + world_seed_plants() +
            world_seed_hints() + world_seed_falls() + world_seed_heart() +
            [entity(f"ws_glow_{index}", x, y, {"light2d.Light": {
                "radius": radius, "red": 60, "green": 150, "blue": 80, "intensity": 0.4}})
             for index, (x, y, radius) in enumerate(((760, 1000, 700), (2100, 1000, 500),
                                                      (2610, 900, 500), (3520, 560, 600),
                                                      (4220, 600, 450), (6420, 800, 800)))])


def world_seed_door():
    """In space, the World-Seed: a great green seed far from where he comes in, unseen until the
    biomass he gathered (on the planets, from the trees) calls him; coming into it, he is in."""
    return [
        entity("world_seed", *WORLD_SEED_AT, {
            "tag.Tag": {"tag": "world_seed"},
            "sprite2d.Sprite": {"atlas": "glow", "width": 900, "height": 900,
                                "layer": LAYERS["hero"] - 7, "unlit": True, "additive": True,
                                "alpha": 0, "red": GREEN[0], "green": GREEN[1],
                                "blue": GREEN[2]},
            "light2d.Light": {"radius": 0, "red": GREEN[0], "green": GREEN[1],
                              "blue": GREEN[2], "intensity": 0.8},
            "collision2d.Collider": {"width": 0, "height": 0, "layer": ["structure"],
                                     "mask": ["hero"]},
            "collision2d.Contacts": {}}),
        *door_call("world_seed", "green", GREEN_CALL, TIER_OPENS["green"]),
        *[bind(f"world_seed_{name}", "world_seed_call", "rules.Number.value", target, 0, 1, 0,
               out, 1, onto="world_seed")
          for name, target, out in (("shows", "sprite2d.Sprite.alpha", 220),
                                    ("shines", "light2d.Light.radius", 1400),
                                    ("opens", "collision2d.Collider.width", 500),
                                    ("opens_tall", "collision2d.Collider.height", 500))],
        raw_watch("world_seed_near_watch", "world_seed", "collision2d.Contacts.count",
                  "world_seed_nears", low=1, once=True),
        entity("to_world_seed", 0, 0, {"tag.Tag": {"tag": "to_world_seed"},
                                       "scene_switch.GoToScene": {
            "scene": "world_seed", "use_action": True, "action": "world_seed_nears",
            "delay": LEAVE_TICKS * 2}}),
        *leaving_cover("to_world_seed", (210, 255, 220)),
        # (A test: F11 makes it call him, as if he had gathered its biomass.)
        on("dev_green_calls", "dev_colours", "green", "reserve.Reserve.amount", GREEN_CALL),
    ]


# ---------------------------------------------------------------------------------------------
# The structures of the five other fragments (fiches Rouge, Jaune, Orange, Violet, Rose), on the
# pattern of the Observatory and the World-Seed, larger: each lends its power (its reserve never
# runs dry there), one cannot die in it (a fall puts him back), and its coming in and its end are
# played as small films: the camera far out over the whole structure, then down to him; at the
# end, what the structure does (a reactor that goes out, a temple that lights up, a city that
# falls), then the gem of the fragment that glides into his hand.
STRUCTURE_INTRO = 300  # the ticks of the film as he comes in (he cannot move)
LENT_REFILL = 40  # what the reserve of the power lent gets back a second, in its structure


ALLOY_LOOK = {"veins": 0.8, "vein_size": 70, "vein_red": 235, "vein_green": 240,
              "vein_blue": 255}


def structure_ground(code, width, height, look, rooms, fills=(), layers=None, back=None):
    """The rock a structure is carved in: a ground that cannot be crumbled, of its own colours;
    its rooms carved (x, y, width, height from their top left corner), then fills put back.
    Behind, its back wall (back: its colour), never carved: inside, not the sky but its walls."""
    layers = layers or ["ground"]
    # Its rock is an alloy with the White (T108, Martin, 17 December 2026: only what holds the
    # White resists the Black): it cannot be dug, and its white veins show it.
    ground = terrain_entity(f"{code}_ground", 0, 0, width, height, 0, {"crumble": 0,
                                                                       "hard": True})
    ground["components"]["terrain2d.Look"].update(ALLOY_LOOK)
    ground["components"]["terrain2d.Look"].update(look)
    ground["components"]["terrain2d.Terrain"]["layer"] = layers
    made = [ground]
    if back is not None:
        wall = terrain_entity(f"{code}_back", 0, 0, width, height, 0,
                              {"crumble": 0, "layer": ["back"], "smooth": 0, "stick": False})
        wall["components"]["terrain2d.Look"].update({
            "layer": LAYERS["ground"] - 6, "pixels": 3, "red": back[0], "green": back[1],
            "blue": back[2], "top_red": back[0], "top_green": back[1], "top_blue": back[2],
            "lip": 0, "grain": 0.22, "smooth": 3})
        made.append(wall)
    for index, (x, y, w, h) in enumerate(rooms):
        room = shape(f"{code}_room_{index}", x + w / 2, y + h / 2, w, h, False)
        room["components"]["terrain2d.Shape"]["layers"] = layers
        made.append(room)
    for index, (x, y, w, h) in enumerate(fills):
        # (A fill is plain rock, without the White: a block to cut through, a tower to bring
        # down. Only the walls are an alloy.)
        fill = shape(f"{code}_fill_{index}", x + w / 2, y + h / 2, w, h, True)
        fill["components"]["terrain2d.Shape"]["layers"] = layers
        made.append(fill)
    return made


def structure_stays(code, entry, light=None):
    """What he was in space or on a planet is set back as a structure starts (as in the
    Observatory), and the camera with him."""
    fields = [("transform2d.Position.x", entry[0]), ("transform2d.Position.y", entry[1]),
              ("transform2d.Velocity.x", 0), ("transform2d.Velocity.y", 0),
              ("transform2d.Rotation.angle", 0), ("gravity2d.Gravity.x", 0),
              ("gravity2d.Gravity.y", 1800), ("gravity2d.Gravity.wells", 0),
              ("gravity2d.Gravity.orient", 0), ("collision2d.Collider.width", HERO_W),
              ("collision2d.Collider.height", HERO_H), ("sprite2d.Sprite.pivot_y", 0.5),
              ("sprite2d.Animator.set", 0), ("action_control.Controlled.vertical", 0),
              ("action_control.Controlled.local", 0),
              ("action_control.Controlled.speed", 240),
              ("action_control.Controlled.acceleration", 1600),
              ("action_control.Controlled.braking", 2400), ("jump.Jumper.local", 0),
              ("collision2d.Body.local", 0)]
    if light is not None:
        fields.append(("light2d.Light.radius", light))
    stays = [at_start(f"{code}_{index}", "hero", field, value)
             for index, (field, value) in enumerate(fields)]
    stays += [at_start(f"{code}_camera_upright", "camera", "camera2d.Camera.angle", 0),
              at_start(f"{code}_camera_bounded", "camera", "camera2d.CameraFollow.bounded", 1),
              ]
    return stays


def structure_kit(colour, left="white"):
    """His hands in a structure: the power lent in the right one, the White (or what is given)
    in the left; the Black, the White and that power only. The Black digs as anywhere: the
    walls, an alloy with the White, resist it."""
    kit = hands(fixed=False) + powers()
    for item in kit:
        components = item["components"]
        if item["name"] == "kit":
            components["loadout.Kit"].update({"unlocked": ["black", "white", colour],
                                              "change": "change"})
            components["ui.Wheel"]["action"] = "change"
        if item["name"] == "hand_left":
            components["loadout.Slot"]["item"] = left
        if item["name"] == "hand_right":
            components["loadout.Slot"]["item"] = colour
    return kit


def structure_life(code, colour):
    """One cannot die in a structure: the Black and the White do not wear away; the reserve of
    the power lent is full and fills back."""
    life = reserves(matter=80, carbon=80, floor=30)
    for item in life:
        stock = item["components"].get("reserve.Reserve")
        if stock is None:
            continue
        stock["drain"] = 0
        if item["name"] == colour:
            stock.update({"amount": 100, "drain": -LENT_REFILL})
    life += [at_start(f"{kind}_kept_in_{code}", kind, "reserve.Reserve.drain", 0)
             for kind in ("matter", "carbon")]
    life += [at_start(f"{colour}_lent_in_{code}", colour, "reserve.Reserve.drain", -LENT_REFILL),
             at_start(f"{colour}_full_in_{code}", colour, "reserve.Reserve.amount", 100)]
    return life


def structure_intro(code, colour, size, entry, floor, intro=True):
    """The film as he comes in: the camera far out over the whole structure, its name, then down
    to him; he cannot move until it is over. Then how its power is used. (intro False: a test
    that starts further in, at once.)"""
    title, hint = f"{code}_name", f"{code}_hint"
    tint = POWER_COLOURS[colour]
    made = [
        entity(title, SCREEN_W / 2, 200, {
            "tag.Tag": {"tag": title},
            "text2d.Text": {"string": f"{code}.name", "font": "font", "size": 64,
                            "spacing": 8, "pivot_x": 0.5, "pivot_y": 0.5, "screen": True,
                            "alpha": 0, "red": min(255, tint[0] + 60),
                            "green": min(255, tint[1] + 60), "blue": min(255, tint[2] + 60)}}),
        entity(hint, SCREEN_W / 2, 272, {
            "tag.Tag": {"tag": hint},
            "text2d.Text": {"string": f"{code}.hint", "font": "font", "size": 28,
                            "pivot_x": 0.5, "pivot_y": 0.5, "screen": True, "alpha": 0}})]
    if not intro:
        return made + [at_start(f"{code}_camera_zoom", "camera", "camera2d.Camera.zoom", ZOOM),
                       at_start(f"{code}_camera_x", "camera", "transform2d.Position.x", entry[0]),
                       at_start(f"{code}_camera_y", "camera", "transform2d.Position.y", entry[1]),
                       at_start(f"{code}_camera_follows", "camera",
                                "camera2d.CameraFollow.follow_x", 1),
                       at_start(f"{code}_camera_follows_y", "camera",
                                "camera2d.CameraFollow.follow_y", 1)]
    still = STRUCTURE_INTRO
    width, height = size
    far = 0.7  # far enough to see its halls (its ground is painted as the camera comes to it)
    half = SCREEN_W / far / 2
    over, down = 190, still - 30
    dark = f"{code}_dark_in"
    return made + [
        # Out of the light that took him in space, the dark, while its walls are painted.
        cover(dark, 255, (0, 0, 0)),
        track(f"{dark}_fades", dark, "sprite2d.Sprite.alpha", [(0, 255), (50, 255), (110, 0)],
              let_go=True),
        # The camera flies over it from its far end to where he is, then comes down to him.
        track(f"{code}_flies_over", "camera", "camera2d.Camera.zoom",
              [(0, far), (over, far), (down, ZOOM), (still, ZOOM)], let_go=True),
        track(f"{code}_flies_along", "camera", "transform2d.Position.x",
              [(0, width - half), (over, max(half, entry[0])), (down, entry[0])], let_go=True),
        track(f"{code}_flies_low", "camera", "transform2d.Position.y",
              [(0, height / 2), (over, height / 2), (down, floor - 120)], let_go=True),
        track(f"{code}_flies_free", "camera", "camera2d.CameraFollow.follow_x",
              [(0, 0), (down, 0), (down + 1, 1)], smooth=False, let_go=True),
        track(f"{code}_flies_free_y", "camera", "camera2d.CameraFollow.follow_y",
              [(0, 0), (down, 0), (down + 1, 1)], smooth=False, let_go=True),
        track(f"{code}_held", "hero", "action_control.Controlled.horizontal",
              [(0, 0), (still, 0), (still + 1, 1)], smooth=False, let_go=True),
        track(f"{code}_no_jump", "hero", "jump.Jumper.action",
              [(0, ACTIONS.index("locked")), (still, ACTIONS.index("locked")),
               (still + 1, ACTIONS.index("jump"))], smooth=False, let_go=True),
        track(f"{code}_name_shows", title, "text2d.Text.alpha",
              [(20, 0), (80, 255), (still - 40, 255), (still + 40, 0)]),
        track(f"{code}_hint_shows", hint, "text2d.Text.alpha",
              [(still, 0), (still + 60, 230), (still + 600, 230), (still + 680, 0)])]


def structure_falls(code, falls):
    """A fall into a chasm brings him back to its edge (one cannot die in a structure): a short
    dark, and he stands there again. falls: (zone x, y, width, height, (x, y) put back)."""
    dark = f"{code}_fall_dark"
    made = [cover(dark, 0, (0, 0, 0))]
    for index, (x, y, width, height, back) in enumerate(falls):
        zone, action = f"{code}_fall_{index}", f"{code}_falls_back_{index}"
        made += [
            entity(zone, x, y, {"tag.Tag": {"tag": zone},
                                "collision2d.Collider": {"width": width, "height": height,
                                                         "layer": ["structure"],
                                                         "mask": ["hero"]},
                                "collision2d.Contacts": {}}),
            raw_watch(f"{zone}_watch", zone, "collision2d.Contacts.count", action, low=1),
            on(f"{zone}_back_x", action, "hero", "transform2d.Position.x", back[0]),
            on(f"{zone}_back_y", action, "hero", "transform2d.Position.y", back[1]),
            on(f"{zone}_still", action, "hero", "transform2d.Velocity.y", 0),
            on(f"{zone}_still_x", action, "hero", "transform2d.Velocity.x", 0),
            track(f"{zone}_dark", dark, "sprite2d.Sprite.alpha",
                  [(0, 255), (10, 255), (45, 0)], start=action)]
    return made


def fragment_gem(name, colour, x, y, size=110, layer_shift=6):
    """A fragment: a cut gem of its colour, slowly turning, glowing, sparks of its colour around
    it (fiche: "plutôt des gemmes que des cristaux"). It waits; it follows him once let go."""
    tint = POWER_COLOURS[colour]
    halo = f"{name}_halo"
    return [
        entity(halo, x, y, {
            "tag.Tag": {"tag": halo},
            "follow2d.Follow": {"target": name, "stiffness": 1},
            "sprite2d.Sprite": {"atlas": "glow", "width": size * 2.6, "height": size * 2.6,
                                "layer": LAYERS["hero"] + layer_shift - 1, "unlit": True,
                                "additive": True, "alpha": 150, "red": tint[0],
                                "green": tint[1], "blue": tint[2]}}),
        entity(name, x, y, {
            "tag.Tag": {"tag": name},
            "sprite2d.Sprite": {"atlas": "gem", "width": size, "height": size,
                                "layer": LAYERS["hero"] + layer_shift, "unlit": True,
                                "red": min(255, tint[0] + 40), "green": min(255, tint[1] + 40),
                                "blue": min(255, tint[2] + 40)},
            "transform2d.Rotation": {},
            "light2d.Light": {"radius": 300, "red": tint[0], "green": tint[1], "blue": tint[2],
                              "intensity": 0.9, "flicker": 0.1, "flicker_speed": 0.8},
            "follow2d.Follow": {"target": "hero", "stiffness": 0, "offset_y": -18},
            "particles2d.Emitter": {
                "rate": 26, "lifetime": 1.4, "speed": 26, "speed_spread": 18, "spread": 360,
                "size": 5, "end_size": 1, "red": tint[0], "green": tint[1], "blue": tint[2],
                "alpha": 230, "fade": True, "additive": True, "unlit": True,
                "layer": LAYERS["hero"] + layer_shift - 1, "area_width": size * 0.7,
                "area_height": size * 0.7, "max": 80}}),
        # It sways a little as it turns: a gem catching the light.
        track(f"{name}_sways", name, "transform2d.Rotation.angle",
              [(0, -12), (150, 12), (300, -12)], loop=True)]


def fragment_burst(colour, taken, at):
    """As a fragment is his (at ticks after taken): a ring of its colour leaves him, with its
    sparks: the wave it will be in space."""
    tint = POWER_COLOURS[colour]
    light = tuple(min(255, c + 80) for c in tint)
    ring = f"{colour}_taken_ring"
    return [
        entity(ring, 0, 0, {
            "tag.Tag": {"tag": ring},
            "follow2d.Follow": {"target": "hero", "stiffness": 1},
            "sprite2d.Sprite": {"atlas": "colour_ring", "width": 0, "height": 0,
                                "layer": LAYERS["hero"] + 7, "unlit": True,
                                "additive": True, "alpha": 0, "red": light[0],
                                "green": light[1], "blue": light[2]},
            "particles2d.Emitter": {
                "rate": 0, "lifetime": 2.2, "lifetime_spread": 0.6, "speed": 260,
                "speed_spread": 200, "spread": 360, "drag": 0.9, "size": 7, "end_size": 1,
                "red": light[0], "green": light[1], "blue": light[2], "alpha": 255,
                "fade": True, "additive": True, "unlit": True, "layer": LAYERS["hero"] + 7,
                "max": 400}}),
        track(f"{ring}_grows", ring, "sprite2d.Sprite.width",
              [(at, 20), (at + 180, 2600)], start=taken),
        track(f"{ring}_grows_high", ring, "sprite2d.Sprite.height",
              [(at, 20), (at + 180, 2600)], start=taken),
        track(f"{ring}_fades", ring, "sprite2d.Sprite.alpha",
              [(at, 0), (at + 10, 255), (at + 180, 0)], start=taken),
        track(f"{ring}_sparks", ring, "particles2d.Emitter.rate",
              [(at, 0), (at + 2, 900), (at + 40, 0)], start=taken)]


def heart_stops(name, taken, heart):
    """He comes into a heart: he brakes (his walking speed to 0, the steering on: it slows him
    down in a few ticks), then stands, his steering off and his speed given back: he is kept
    from one scene to the next, and goes on in the next one as he was. (The steering off alone
    would leave his speed as it was: walking in, he would glide on past the heart.) The heart
    is taken out of his contacts: still touching it as he goes back to space, he would be
    seen there touching a structure, and be taken into it again."""
    return [on(f"{name}_heart_off", taken, heart, "collision2d.Collider.width", 0),
            on(f"{name}_heart_off_high", taken, heart, "collision2d.Collider.height", 0),
            track(name, "hero", "action_control.Controlled.speed",
                  [(0, 0), (20, 0), (21, 240)], start=taken, smooth=False, let_go=True),
            track(f"{name}_steering", "hero", "action_control.Controlled.horizontal",
                  [(0, 1), (20, 1), (21, 0)], start=taken, smooth=False, let_go=True)]


def structure_heart(code, colour, at, opens=None, ending=(), size=130):
    """Its heart: the gem of the fragment, in a zone (open from the start, or once `opens` is
    raised). Come into it: he stops, what the structure does at its end plays (ending: more
    tracks started by `{colour}_taken`), the gem glides into his hand, a flash, the camera far
    back, the name of the power; the fragment is his for good, and he goes back to space."""
    x, y = at
    taken, owned = f"{colour}_taken", f"{colour}_owned"
    gem, heart = f"fragment_{colour}", f"{code}_heart"
    tint = POWER_COLOURS[colour]
    wide = 0 if opens else 220
    made = [entity(heart, x, y, {
                "tag.Tag": {"tag": heart},
                "collision2d.Collider": {"width": wide, "height": wide, "layer": ["structure"],
                                         "mask": ["hero"]},
                "collision2d.Contacts": {}})]
    made += fragment_gem(gem, colour, x, y, size)
    if opens:
        made += [on(f"{heart}_opens", opens, heart, "collision2d.Collider.width", 220),
                 on(f"{heart}_opens_high", opens, heart, "collision2d.Collider.height", 220)]
    made += [
        raw_watch(f"{heart}_reached_watch", heart, "collision2d.Contacts.count", taken, low=1,
                  once=True),
        *heart_stops(f"{colour}_taken_stops", taken, heart),
        on(f"{colour}_taken_no_jump", taken, "hero", "jump.Jumper.action",
           ACTIONS.index("locked")),
        track(f"{gem}_comes", gem, "follow2d.Follow.stiffness",
              [(0, 0), (90, 0), (150, 0.02), (230, 0.2), (240, 1)], start=taken),
        track(f"{gem}_shrinks", gem, "sprite2d.Sprite.width",
              [(0, size), (90, size * 1.3), (230, size * 0.5), (250, 1)], start=taken),
        track(f"{gem}_shrinks_high", gem, "sprite2d.Sprite.height",
              [(0, size), (90, size * 1.3), (230, size * 0.5), (250, 1)], start=taken),
        track(f"{gem}_gone", gem, "sprite2d.Sprite.alpha", [(249, 255), (250, 0)],
              start=taken, smooth=False),
        track(f"{gem}_halo_fades", f"{gem}_halo", "sprite2d.Sprite.alpha",
              [(0, 150), (90, 255), (250, 0)], start=taken),
        on(f"{gem}_quiet", taken, gem, "particles2d.Emitter.rate", 0),
        {"name": f"{colour}_taken_is_his", "components": {"rules.Press": {
            "start": taken, "action": owned, "delay": 240, "ticks": 1}}},
        on(f"{colour}_is_his", owned, FRAGMENTS_TAG, "rules.Number.value", power_bits(colour),
           add=True),
        on(f"{colour}_calls_no_more", owned, colour, "reserve.Reserve.gained", -1e6),
        track(f"{colour}_taken_flash", f"{code}_flash", "sprite2d.Sprite.alpha",
              [(240, 0), (248, 150), (300, 0)], start=taken),
        # The camera comes close as the gem comes to him, then far back as it is his.
        track(f"{colour}_taken_zoom", "camera", "camera2d.Camera.zoom",
              [(0, ZOOM), (200, ZOOM * 1.3), (245, ZOOM * 1.3), (600, ZOOM * 0.35)],
              start=taken),
        *fragment_burst(colour, taken, 240),
        track(f"{colour}_taken_title", f"{colour}_name", "text2d.Text.alpha",
              [(280, 0), (340, 255), (640, 255), (720, 0)], start=taken),
        track(f"{colour}_taken_line", f"{colour}_line", "text2d.Text.alpha",
              [(320, 0), (380, 230), (640, 230), (720, 0)], start=taken),
        {"name": f"{colour}_taken_leaves", "components": {"rules.Press": {
            "start": taken, "action": "to_voyage", "delay": OBS_TAKEN + 80, "ticks": 2}}},
        entity("to_voyage", 0, 0, {"tag.Tag": {"tag": "to_voyage"}, "scene_switch.GoToScene": {
            "scene": "voyage", "use_action": True, "action": "to_voyage"}}),
        *ends_the_game(),
        *dark_out(f"{code}_dark_out", taken, OBS_TAKEN + 80),
        cover(f"{code}_flash", 0, tuple(min(255, c + 90) for c in tint)),
        entity(f"{colour}_name", SCREEN_W / 2, SCREEN_H / 2 - 60, {
            "tag.Tag": {"tag": f"{colour}_name"},
            "text2d.Text": {"string": f"{colour}.name", "font": "font", "size": 84,
                            "spacing": 10, "pivot_x": 0.5, "pivot_y": 0.5, "screen": True,
                            "alpha": 0, "red": min(255, tint[0] + 70),
                            "green": min(255, tint[1] + 70), "blue": min(255, tint[2] + 70)}}),
        entity(f"{colour}_line", SCREEN_W / 2, SCREEN_H / 2 + 30, {
            "tag.Tag": {"tag": f"{colour}_line"},
            "text2d.Text": {"string": f"{colour}.line", "font": "font", "size": 30,
                            "pivot_x": 0.5, "pivot_y": 0.5, "screen": True, "alpha": 0}})]
    return made + list(ending)


def structure_scene(code, colour, size, entry, ambient, ground, power, rest, floor, intro=True,
                    light=None, left="white"):
    """A structure: its ground, him, his hands with the power lent, the film as he comes in,
    and the rest (its trials, its heart)."""
    width, height = size
    hero = hero_entity(*entry)
    if light is not None:
        hero["components"]["light2d.Light"]["radius"] = light
    camera_made = camera(width, height, entry[1], stiffness=0.12)
    camera_made["components"]["light2d.Ambient"] = dict(zip(("red", "green", "blue"), ambient))
    camera_made["components"]["camera2d.CameraFollow"].update(bound_top=0)
    stays = structure_stays(code, entry, light)
    stays += [at_start(f"{code}_ambient_{channel}", "camera", f"light2d.Ambient.{channel}",
                       value) for channel, value in zip(("red", "green", "blue"), ambient)]
    return (sky_entity() + [hero, camera_made] + ground + hero_clips() + hero_trail() +
            structure_kit(colour, left) + power + inventory() + jump_hole() +
            structure_life(code, colour) + fragments_holder() + pause_menu() + stays +
            structure_intro(code, colour, size, entry, floor, intro) + rest)


def structure_door(code, colour, at, size=900):
    """In space, a structure: unseen until what he gathered of its colour calls him (CALL of it
    gained); then a great gem of its colour, glowing, far off; coming into it, he is in. (F11
    makes them all call him, to try.)"""
    tint = POWER_COLOURS[colour]
    nears = f"{code}_nears"
    door = f"{code}_door"
    made = [
        entity(door, *at, {
            "tag.Tag": {"tag": door},
            "sprite2d.Sprite": {"atlas": "glow", "width": size, "height": size,
                                "layer": LAYERS["hero"] - 8, "unlit": True, "additive": True,
                                "alpha": 0, "red": tint[0], "green": tint[1], "blue": tint[2]},
            "light2d.Light": {"radius": 0, "red": tint[0], "green": tint[1], "blue": tint[2],
                              "intensity": 0.8},
            "collision2d.Collider": {"width": 0, "height": 0, "layer": ["structure"],
                                     "mask": ["hero"]},
            "collision2d.Contacts": {}}),
        entity(f"{door}_gem", *at, {
            "tag.Tag": {"tag": f"{door}_gem"},
            "sprite2d.Sprite": {"atlas": "gem", "width": size * 0.45, "height": size * 0.45,
                                "layer": LAYERS["hero"] - 7, "unlit": True, "alpha": 0,
                                "red": min(255, tint[0] + 40), "green": min(255, tint[1] + 40),
                                "blue": min(255, tint[2] + 40)},
            "transform2d.Rotation": {}}),
        spin(f"{door}_turns", f"{door}_gem", 1800)]
    for target, out, onto in (("sprite2d.Sprite.alpha", 220, door),
                              ("light2d.Light.radius", 1400, door),
                              ("collision2d.Collider.width", 500, door),
                              ("collision2d.Collider.height", 500, door),
                              ("sprite2d.Sprite.alpha", 255, f"{door}_gem")):
        made.append(bind(f"{onto}_{target.split('.')[-1]}_calls", f"{code}_call",
                         "rules.Number.value", target, 0, 1, 0, out, 1, onto=onto))
    made += door_call(code, colour, STRUCTURE_CALL, TIER_OPENS[colour])
    made += [
        raw_watch(f"{door}_near_watch", door, "collision2d.Contacts.count", nears, low=1,
                  once=True),
        entity(f"to_{code}", 0, 0, {"tag.Tag": {"tag": f"to_{code}"}, "scene_switch.GoToScene": {
            "scene": STRUCTURE_SCENES[code], "use_action": True, "action": nears,
            "delay": LEAVE_TICKS * 2}}),
        *leaving_cover(f"to_{code}", tuple(min(255, c + 120) for c in tint)),
        on(f"dev_{code}_calls", "dev_colours", colour, "reserve.Reserve.amount", STRUCTURE_CALL)]
    return made


# The tiers (fiches, "Ordre semi-libre"): the Green, the Red and the Yellow once the Blue is his;
# the Orange and the Violet once those three are; the Pink once those two are. Each a set of
# fragments; got in that order, the number of the fragments reaches it only once all are his.
TIER_OPENS = {"green": power_bits("black", "white", "blue"),
              "red": power_bits("black", "white", "blue"),
              "yellow": power_bits("black", "white", "blue")}
TIER_OPENS["orange"] = TIER_OPENS["violet"] = power_bits(*POWERS[:6])
TIER_OPENS["pink"] = power_bits(*POWERS[:8])


def door_call(code, colour, call, opens):
    """Whether the door of a structure calls him ({code}_call, 0 or 1): what he holds of its
    colour has reached call (the reserve, not what was ever gathered: kept by the save), its tier
    is open (the fragments reach opens), and its fragment is not his yet (else coming in again
    would play it again). Three binds in a row: each sets how far the next one goes."""
    gathered, called = f"{code}_gathered", f"{code}_call"
    return [
        entity(gathered, 0, 0, {"tag.Tag": {"tag": gathered}, "rules.Number": {"value": 0},
                                "bind.Bind": {"source": "reserve.Reserve.amount",
                                              "from": colour, "target": "rules.Number.value",
                                              "low": call - 1, "high": call, "out_low": 0,
                                              "out_high": 0}}),
        bind(f"{code}_tier_open", FRAGMENTS_TAG, "rules.Number.value", "bind.Bind.out_high",
             opens - 1, opens, 0, 1, 1, onto=gathered),
        entity(called, 0, 0, {"tag.Tag": {"tag": called}, "rules.Number": {"value": 0},
                              "bind.Bind": {"source": "rules.Number.value", "from": gathered,
                                            "target": "rules.Number.value", "low": 0,
                                            "high": 1, "out_low": 0, "out_high": 1}}),
        {"name": f"{code}_owned", "components": {"bind.Bind": {
            "source": "rules.Number.value", "from": FRAGMENTS_TAG,
            "target": "bind.Bind.out_high", "onto": called, "mask": power_bits(colour),
            "low": 0, "high": 1, "out_low": 1, "out_high": 0}}}]


STRUCTURE_CALL = 100  # what is gathered of a colour that opens its structure
# The structures: their code, the power, the scene, where they are in space.
STRUCTURES = [("forge", "red", "forge", (3400, -2600)),
              ("temple", "yellow", "temple", (-4600, -2000)),
              ("city", "orange", "frozen_city", (5400, 2800)),
              ("impossible", "violet", "impossible", (-5600, 3800)),
              ("web", "pink", "web", (400, -5600))]
STRUCTURE_SCENES = {code: scene for code, _, scene, _ in STRUCTURES}


def structure_doors():
    made = []
    for code, colour, _, at in STRUCTURES:
        made += structure_door(code, colour, at)
    return made


def structure_actions():
    """The actions the structures raise."""
    made = []
    for code, colour, _, _ in STRUCTURES:
        made += [f"{code}_nears", f"{colour}_taken", f"{colour}_owned"]
        made += [f"{code}_falls_back_{index}" for index in range(4)]
    return made + ["forge_gate_falls", "temple_lit", "temple_wakes_0", "temple_wakes_1",
                   "temple_wakes_2", "web_bridge_0", "web_bridge_1", "web_bridge_2"]


# --- The Forge (fiche Rouge): a sealed reactor, built by a people of forges -----------------
FORGE_DX = 3200  # (the trials of its fusions, before the reactor: Martin, 17 December 2026)
FORGE_W, FORGE_H = 6200 + FORGE_DX, 2400
FORGE_FLOOR = 1300
FORGE_ENTRY = (420, 300)
FORGE_LOOK = {"red": 22, "green": 8, "blue": 6, "top_red": 230, "top_green": 96,
              "top_blue": 50, "lip": 6, "grain": 0.16}
FORGE_ROOMS = [(300, 0, 260, 1300),      # the shaft he falls down
               (200, 950, 3000, 350),    # the hall of the seals (floor FORGE_FLOOR)
               (3200, 650, 1500, 650),   # the hall of the cut: a block of rock in the middle
               (4700, 1000, 1400, 300),  # the corridor of the guardian (floor FORGE_FLOOR)
               (6100, 850, 800, 450),    # the hall of the ingot
               (6900, 500, 500, 800),    # the hall of the hopper
               (7400, 1050, 500, 250),   # ... a low doorway, the second gate in it
               (4700 + FORGE_DX, 600, 1300, 700)]   # the reactor
FORGE_BLOCK = (3700, 880, 420, 420)  # the block he cuts a way through (too high to jump)
FORGE_SEALS = [1500, 1900]  # walls of rock the ray vaporises, one after the other
FORGE_GATE = 2900  # the gate: the ray goes through it; only a chain of blasts melts it
FORGE_UNSTABLE = [1289, 1266, 1243, 1220, 1197, 1174, 1151]  # the unstable matter heaped before it (its y)
FORGE_CORE = (5450 + FORGE_DX, 1000)
GUARD_AT = (6020, FORGE_FLOOR - 150)  # the guardian (fiche Rouge, 3), at the end of its corridor
GUARD_BARREL = (5920, FORGE_FLOOR - HERO_H / 2)  # where its fire leaves (his height)
GUARD_HEAT = 6.0  # the heat its fire gives a second (its own: far hotter than his ray)
GUARD_COOL = 2.5  # ... how fast it cools (his ray, 2 a second, never warms it)
GUARD_MELTS = 3.0
GUARD_PUSH = 1500  # how hard its fire pushes him back (he walks on against it, slowly; standing,
GUARD_BACK = 150  # he slides back up to this a second)
GUARD_RANGE = 2600  # (there and back, after his wall)
INGOT = (6500, FORGE_FLOOR - 160, 240, 320)  # the ingot (middle, size): forged metal
INGOT_MASS = 200  # (the black hole reaches 90; the unstable one, Noir + Rouge, 300)
HOPPER = (7280, 990)  # the middle of the top of the floor of the hopper (rock), in view
HOPPER_THICK = 24
HOPPER_IN = 100  # inside it, from wall to wall
HOPPER_STONES = [(7255, 978), (7305, 978), (7280, 945)]
HOPPER_GATE = 7440  # the second gate, in the doorway: the stones fallen from the hopper melt it
HOPPER_GATE_H = 250  # (low: the blasts in the hopper do not reach it, those at its foot do)
HOPPER_GATE_MELTS = 0.5
FORGE_CUT = 50  # how wide the ray cuts the rock of the Forge
FORGE_COLD_CUT = 16  # ... and the cold cut (Blanc + Rouge)
GATE_MELTS = 0.7  # (its middle is high: the blasts at its foot heat it less)


def forge_trials():
    """The seals (fiche Rouge, 1): two walls of rock across the hall, that the ray vaporises;
    then the gate, of a metal the ray goes through without harm: only the chain of blasts of the
    unstable matter heaped before it melts it. Past it, a block of rock too high to jump: the
    ray cuts a way through (2). (The guardian, 3, is not there yet.)"""
    made = []
    for index, x in enumerate(FORGE_SEALS):
        name = f"forge_seal_{index}"
        made.append(entity(name, x, FORGE_FLOOR - 150, {
            "tag.Tag": {"tag": name},
            "sprite2d.Sprite": {"atlas": "old_wall", "width": 90, "height": 300,
                                "layer": LAYERS["ground"] - 1, "red": 150, "green": 90,
                                "blue": 80},
            "collision2d.Collider": {"width": 90, "height": 300, "layer": ["ground", "rock"],
                                     "mask": [], "solid": True},
            "beam2d.Heat": {"melts": 2.0, "cool": 0.3, "prefab": "red_blast"},
            "light2d.Light": {"radius": 140, "red": 255, "green": 90, "blue": 60,
                              "intensity": 0.4}}))
        made.append(bind(f"{name}_reddens", name, "beam2d.Heat.amount",
                         "sprite2d.Sprite.green", 0, 2.0, 90, 220, 1, onto=name))
    gate = "forge_gate"
    made += [
        entity(gate, FORGE_GATE, FORGE_FLOOR - 175, {
            "tag.Tag": {"tag": gate},
            "sprite2d.Sprite": {"atlas": "mechanism", "frame": 0, "width": 140, "height": 350,
                                "layer": LAYERS["ground"] - 1, "red": 200, "green": 160,
                                "blue": 140},
            "collision2d.Collider": {"width": 120, "height": 350, "layer": ["ground"],
                                     "mask": [], "solid": True},
            "beam2d.Heat": {"melts": GATE_MELTS, "cool": 0, "prefab": "red_blast"},
            "rules.Watch": {"own": True, "field": "beam2d.Heat.amount", "min": GATE_MELTS - 0.01,
                            "action": "forge_gate_falls", "once": True}}),
        bind("forge_gate_glows", gate, "beam2d.Heat.amount", "sprite2d.Sprite.blue",
             0, GATE_MELTS, 140, 40, 1, onto=gate),
        track("forge_gate_shakes", "camera", "camera2d.CameraShake.strength",
              [(0, 18), (60, 0)], start="forge_gate_falls", let_go=True)]
    # The unstable matter: stones set one over the other in a niche at the gate's foot.
    for index, y in enumerate(FORGE_UNSTABLE):
        stone = unstable_entity(f"forge_unstable_{index}", FORGE_GATE - 80, y)
        for still in ("gravity2d.Gravity", "collision2d.Body", "transform2d.Velocity"):
            stone["components"].pop(still)
        made.append(stone)
    return made


def forge_guardian():
    """The guardian (fiche Rouge, 3): a construction at the end of a corridor, its fire on him
    (it pushes him back). His ray does not warm it; its own fire, sent back by a wall of the
    White, does: it overheats and blows up."""
    body, gun, tip = "forge_guard", "forge_guard_gun", "forge_guard_tip"
    falls = "forge_guard_falls"
    x, y = GUARD_AT
    return [
        entity(body, x, y, {
            "tag.Tag": {"tag": body},
            "sprite2d.Sprite": {"atlas": "mechanism", "frame": 0, "width": 170, "height": 300,
                                "layer": LAYERS["ground"] - 1, "red": 255, "green": 120,
                                "blue": 100, "unlit": True},
            "collision2d.Collider": {"width": 160, "height": 300, "layer": ["guardian"],
                                     "mask": [], "solid": True},
            "beam2d.Heat": {"melts": GUARD_MELTS, "cool": GUARD_COOL, "prefab": "red_blast"},
            "rules.Watch": {"own": True, "field": "beam2d.Heat.amount", "min": GUARD_MELTS - 0.05,
                            "action": falls, "once": True},
            "light2d.Light": {"radius": 200, "red": 255, "green": 80, "blue": 50,
                              "intensity": 0.5}}),
        bind("forge_guard_reddens", body, "beam2d.Heat.amount", "sprite2d.Sprite.green", 0,
             GUARD_MELTS, 120, 30, 1, onto=body),
        bind("forge_guard_glows", body, "beam2d.Heat.amount", "light2d.Light.intensity", 0,
             GUARD_MELTS, 0.5, 2.5, 1, onto=body),
        entity(gun, *GUARD_BARREL, {
            "tag.Tag": {"tag": gun},
            "beam2d.Beam": {"toward": "hero", "range": GUARD_RANGE, "bounces": 4,
                            "mirrors": ["barrier"], "voids": ["hole"],
                            "stops": ["hero", "guardian"], "ground": ["ground"],
                            "heat": GUARD_HEAT, "atlas": "laser", "thickness": 16,
                            "color": 0xFF7050FF, "additive": True,
                            "layer": LAYERS["hero"] + 4, "flare": 40},
            "sound.Loop": {"sound": "blackhole_idle", "volume": 0.4, "fade": 0.2}}),
        # Where its fire ends, it pushes him back.
        entity(tip, 0, 0, {
            "tag.Tag": {"tag": tip},
            "area_effect.AreaEffect": {"width": 70, "height": 100, "layers": ["hero"],
                                       "field": "transform2d.Velocity.x", "rate": -GUARD_PUSH,
                                       "min": -GUARD_BACK, "max": 1000}}),
        bind("forge_guard_tip_x", gun, "beam2d.Beam.end_x", "transform2d.Position.x",
             -1e6, 1e6, -1e6, 1e6, 1, onto=tip),
        bind("forge_guard_tip_y", gun, "beam2d.Beam.end_y", "transform2d.Position.y",
             -1e6, 1e6, -1e6, 1e6, 1, onto=tip),
        on("forge_guard_quiet", falls, gun, "beam2d.Beam.range", 0),
        on("forge_guard_silent", falls, gun, "sound.Loop.volume", 0),
        on("forge_guard_lets_go", falls, tip, "area_effect.AreaEffect.rate", 0),
        track("forge_guard_shakes", "camera", "camera2d.CameraShake.strength",
              [(0, 16), (60, 0)], start=falls, let_go=True)]


def forge_ingot():
    """The ingot: a block of forged metal across the hall, twice his height. His ray only warms
    its face; the black hole is too small for it; the unstable hole (Noir + Rouge) swallows it."""
    x, y, width, height = INGOT
    return [entity("forge_ingot", x, y, {
        "tag.Tag": {"tag": "forge_ingot"},
        "sprite2d.Sprite": {"atlas": "ingot", "width": width, "height": height,
                            "layer": LAYERS["ground"] - 1},
        "collision2d.Collider": {"width": width - 20, "height": height,
                                 "layer": ["ground", "rock"], "mask": [], "solid": True},
        "attractor2d.Absorbable": {"mass": INGOT_MASS},
        "light2d.Light": {"radius": 260, "red": 255, "green": 120, "blue": 60,
                          "intensity": 0.35}})]


def hopper_stone(name, x, y):
    """A stone of unstable matter of the hopper: its blast does not dig the hopper's floor."""
    stone = unstable_entity(name, x, y)
    stone["components"]["beam2d.Heat"]["prefab"] = "red_blast_still"
    stone["components"]["collision2d.Collider"]["mask"].append("seam")  # (it lies on the plate)
    return stone


def forge_hopper():
    """The hopper (Blanc + Rouge): high over the second gate, unstable stones lie on a thin floor
    of rock between two walls of metal. Cut with the ray, the floor heats them: they blow up
    there, far from the gate (the Forge refills its hopper as soon as it is empty). The precise
    laser cuts it cold: they fall at the foot of the gate, and his ray sets them off there."""
    x, y = HOPPER
    floor = terrain_entity("hopper_floor", x - HOPPER_IN / 2 - 8, y, HOPPER_IN + 16,
                           HOPPER_THICK, y, {"crumble": 0, "stick": False, "smooth": 0})
    floor["components"]["terrain2d.Terrain"]["layer"] = ["seam"]
    floor["components"]["terrain2d.Look"].update({
        "layer": LAYERS["ground"] - 1, "pixels": 3, "red": 90, "green": 30, "blue": 24,
        "top_red": 255, "top_green": 150, "top_blue": 90, "lip": 4, "grain": 0.2,
        "smooth": 0})
    made = [floor]
    for index, side in enumerate((-1, 1)):
        made.append(entity(f"hopper_wall_{index}", x + side * (HOPPER_IN / 2 + 10), y - 45, {
            "sprite2d.Sprite": {"atlas": "old_wall", "width": 20, "height": 110,
                                "layer": LAYERS["ground"] - 1, "red": 150, "green": 110,
                                "blue": 100},
            "collision2d.Collider": {"width": 20, "height": 110, "layer": ["ground"],
                                     "mask": [], "solid": True}}))
    # Its feeders, over it: three stones each time it is found empty (and as it starts).
    made.append(entity("hopper_holds", x, y - 40, {
        "tag.Tag": {"tag": "hopper_holds"},
        "collision2d.Collider": {"width": HOPPER_IN, "height": 70, "layer": ["structure"],
                                 "mask": ["rock"]},
        "collision2d.Contacts": {}}))
    made.append(raw_watch("hopper_empty_watch", "hopper_holds", "collision2d.Contacts.count",
                          "hopper_empty", low=0, high=0))
    made.append({"name": "hopper_refills", "components": {"rules.Press": {
        "start": "hopper_empty", "action": "hopper_feed", "delay": 60, "ticks": 1}}})
    for index, (sx, _) in enumerate(HOPPER_STONES):
        feeder = f"hopper_feeder_{index}"
        made += [entity(feeder, sx, y - 200 - 30 * index, {
                     "tag.Tag": {"tag": feeder},
                     "spawner2d.Shooter": {"prefab": "hopper_stone", "action": "hopper_feed",
                                           "cooldown": 60, "speed": 0, "dir_x": 0,
                                           "dir_y": 1}}),
                 on(f"{feeder}_stops", "hopper_fuel", feeder, "spawner2d.Shooter.action",
                    ACTIONS.index("locked"))]
    # The pipe they come down.
    made.append(entity("hopper_pipe", x, y - 330, {
        "sprite2d.Sprite": {"atlas": "old_wall", "width": 60, "height": 300,
                            "layer": LAYERS["ground"] - 2, "red": 110, "green": 80,
                            "blue": 70}}))
    # The second gate: as the first, only a chain of blasts at its foot melts it. Once stones
    # lie there, the feeders stop.
    gate = "forge_gate_2"
    made += [
        entity("hopper_fuel_zone", HOPPER[0], FORGE_FLOOR - 40, {
            "tag.Tag": {"tag": "hopper_fuel_zone"},
            "collision2d.Collider": {"width": 160, "height": 80, "layer": ["structure"],
                                     "mask": ["rock"]},
            "collision2d.Contacts": {}}),
        raw_watch("hopper_fuel_watch", "hopper_fuel_zone", "collision2d.Contacts.count",
                  "hopper_fuel", low=1, once=True),
        entity(gate, HOPPER_GATE, FORGE_FLOOR - HOPPER_GATE_H / 2, {
            "tag.Tag": {"tag": gate},
            "sprite2d.Sprite": {"atlas": "mechanism", "frame": 0, "width": 140,
                                "height": HOPPER_GATE_H, "layer": LAYERS["ground"] - 1,
                                "red": 200, "green": 160, "blue": 140},
            "collision2d.Collider": {"width": 120, "height": HOPPER_GATE_H, "layer": ["ground"],
                                     "mask": [], "solid": True},
            # (It cools a little: the far blasts of the hopper never add up to melt it.)
            "beam2d.Heat": {"melts": HOPPER_GATE_MELTS, "cool": 0.05, "prefab": "red_blast"},
            "rules.Watch": {"own": True, "field": "beam2d.Heat.amount",
                            "min": HOPPER_GATE_MELTS - 0.01, "action": "forge_gate_2_falls",
                            "once": True}}),
        bind("forge_gate_2_glows", gate, "beam2d.Heat.amount", "sprite2d.Sprite.blue",
             0, HOPPER_GATE_MELTS, 140, 40, 1, onto=gate),
        track("forge_gate_2_shakes", "camera", "camera2d.CameraShake.strength",
              [(0, 18), (60, 0)], start="forge_gate_2_falls", let_go=True)]
    return made


def forge_hints():
    return (room_hint("forge_guard_hint", "forge.guardian", (4700, 1000, 300, 300)) +
            room_hint("forge_ingot_hint", "forge.ingot", (6100, 850, 200, 450)) +
            room_hint("forge_hopper_hint", "forge.hopper", (6900, 900, 200, 400)))


def hopper_stone_prefab():
    stone = hopper_stone("hopper_stone", 0, 0)
    components = dict(stone["components"])
    components.pop("transform2d.Position", None)
    return {"schema_version": 1, "name": "hopper_stone", "components": components}


PREFAB_LIST.append(hopper_stone_prefab())
FORGE_ACTIONS = ["forge_guard_falls", "hopper_empty", "hopper_feed", "hopper_fuel",
                 "forge_gate_2_falls", "forge_guard_hint_shows", "forge_ingot_hint_shows",
                 "forge_hopper_hint_shows"]


def ingot_picture():
    """A block of forged metal: dark, its edges bevelled and lit, seams of heat across it."""
    w, h = 240, 320
    scale = SUPER
    y, x = np.mgrid[0:h * scale, 0:w * scale].astype(np.float64) / scale
    edge = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y))
    bevel = np.clip(1 - edge / 14, 0, 1)
    top_light = np.clip(1 - y / h, 0, 1) * 0.25
    base = 0.18 + top_light + bevel * 0.35 * (y < h / 2)
    rgb = np.dstack([base * 140 + 20, base * 110 + 16, base * 100 + 14])
    rng = np.random.default_rng(21)
    seams = np.zeros_like(x)
    for _ in range(5):
        y0 = rng.uniform(40, h - 40)
        wave = y0 + 10 * np.sin(x / rng.uniform(20, 40) + rng.uniform(0, 6))
        seams = np.maximum(seams, np.exp(-((y - wave) / 2.2) ** 2) * (edge > 10))
    glow = blur(seams, 4 * scale)
    heat = np.clip(seams + glow * 0.8, 0, 1)
    rgb = rgb * (1 - heat[..., None]) + np.array([255, 130, 60]) * heat[..., None]
    alpha = np.clip(edge * 2, 0, 1)
    return shrink(rgb, alpha, w, h)


def forge_reactor():
    """The reactor (fiche Rouge, 4): a core of red fire that roars, sparks rising from it, the
    whole hall red and trembling a little. When the fragment is taken from it, it goes out."""
    x, y = FORGE_CORE
    core = "forge_core"
    taken = "red_taken"
    return [
        entity(core, x, y, {
            "tag.Tag": {"tag": core},
            "sprite2d.Sprite": {"atlas": "glow", "width": 900, "height": 900,
                                "layer": LAYERS["hero"] - 6, "unlit": True, "additive": True,
                                "alpha": 230, "red": 255, "green": 80, "blue": 40},
            "light2d.Light": {"radius": 1100, "red": 255, "green": 90, "blue": 50,
                              "intensity": 1.2, "flicker": 0.25, "flicker_speed": 3},
            "particles2d.Emitter": {
                "rate": 90, "lifetime": 2.2, "lifetime_spread": 0.8, "speed": 120,
                "speed_spread": 80, "angle": -90, "spread": 70, "size": 7, "end_size": 1,
                "red": 255, "green": 150, "blue": 80, "alpha": 240, "fade": True,
                "additive": True, "unlit": True, "layer": LAYERS["hero"] + 2,
                "area_width": 420, "area_height": 160, "max": 260},
            "sound.Loop": {"sound": "blackhole_idle", "volume": 0.6, "fade": 0.5}}),
        # The core, breathing.
        track("forge_core_breathes", core, "sprite2d.Sprite.width",
              [(0, 860), (90, 940), (180, 860)], loop=True),
        # Taken: the core goes out, the roar stops, the hall goes dark and still.
        track("forge_core_dies", core, "sprite2d.Sprite.alpha",
              [(0, 230), (60, 255), (220, 0)], start=taken),
        track("forge_core_dark", core, "light2d.Light.intensity",
              [(0, 1.2), (60, 1.8), (220, 0)], start=taken),
        on("forge_core_still", taken, core, "particles2d.Emitter.rate", 0),
        on("forge_core_silent", taken, core, "sound.Loop.volume", 0),
        track("forge_dies_shakes", "camera", "camera2d.CameraShake.strength",
              [(0, 4), (60, 22), (200, 0)], start=taken),
        track("forge_ambient_goes", "camera", "light2d.Ambient.red",
              [(0, 60), (220, 10)], start=taken)]


def forge(intro=True, entry=FORGE_ENTRY):
    """The Forge (fiche Rouge), the structure of the Red: he falls into it from space."""
    ground = structure_ground("forge", FORGE_W, FORGE_H, FORGE_LOOK, FORGE_ROOMS,
                              fills=[FORGE_BLOCK], back=(46, 16, 11))
    rest = (forge_trials() + forge_guardian() + forge_ingot() + forge_hopper() + forge_hints() +
            forge_reactor() +
            structure_heart("forge", "red", (FORGE_CORE[0], FORGE_FLOOR - 120)) +
            [entity("forge_glow", 1400, 1100, {"light2d.Light": {
                "radius": 900, "red": 200, "green": 70, "blue": 40, "intensity": 0.35}})])
    power = red_power() + [entity("fusion_aim", 0, 0, {
        "tag.Tag": {"tag": "fusion_aim"}, "aim2d.Aim": {"from": "hero", "range": 0}})] + \
        red_fusions()
    for item in power:  # (its rock is soft: the ray cuts a way wide enough for him)
        if item["name"] == "red_tip_digs":
            item["components"]["bind.Bind"]["out_high"] = FORGE_CUT
        if item["name"] == "red_precise_digs":  # (and the cold cut, a hole a stone falls by)
            item["components"]["bind.Bind"]["out_high"] = FORGE_COLD_CUT
    return structure_scene("forge", "red", (FORGE_W, FORGE_H), entry, (60, 20, 14), ground,
                           power, rest, FORGE_FLOOR, intro)


# --- The Extinguished Temple (fiche Jaune): a solar temple without energy -------------------
# Its rooms (STRUCTURES.md): the black nave (his light shows its walls, wakes a mechanism, and
# draws the shades), the grille (a mechanism too high for his light: the lamp, White + Yellow),
# the solid shadows (an idol's shadow is a step, cast where the lamp puts it), the night door (an
# eye dazzled by a sun crystal: the black light, Black + Yellow), the lens (it sends the light
# away from where it comes, by the temple's mirrors, to three receivers), the sanctuary.
TEMPLE_W, TEMPLE_H = 9000, 2600
TEMPLE_FLOOR = 1400
TEMPLE_HIGH = 1000  # the floor of the high corridor (the night door)
TEMPLE_ENTRY = (420, 300)
TEMPLE_LOOK = {"red": 16, "green": 13, "blue": 8, "top_red": 150, "top_green": 128,
               "top_blue": 80, "lip": 6, "grain": 0.1}
TEMPLE_PIT_ROOM = (6320, 1400, 320, 240)  # the pit of the third receiver, under a grate
TEMPLE_ROOMS = [(300, 0, 260, 1400),      # the shaft
                (200, 1050, 1900, 350),   # the nave
                (2100, 1050, 1100, 350),  # the grille
                (3200, 650, 1200, 750),   # the solid shadows
                (4400, 750, 1400, 250),   # the high corridor, the night door
                (5800, 300, 2000, 1100),  # the hall of the lens
                TEMPLE_PIT_ROOM,          # ... the pit of its third receiver
                (7800, 700, 1200, 700)]   # the sanctuary
TEMPLE_NAVE_DOOR = 2000  # its doors: each rises once its mechanism is awake
TEMPLE_GRILLE_DOOR = 2600  # a grille across the way: its mechanism is behind it
TEMPLE_GRILLE_MECHANISM = (2930, TEMPLE_FLOOR - 120)  # too far behind it for his light
TEMPLE_IDOL = (4100, 1140)  # the idol of the solid shadows (hanging, a disc of stone)
TEMPLE_SHADOW_REACH = 240  # its shadow lies this far from it, away from the nearest light
TEMPLE_SHADOW = (200, 24)  # (its picture is bigger: a soft dark around it)
TEMPLE_NIGHT_GATE = 5300
TEMPLE_EYE = (5170, 830)
TEMPLE_SUN_CRYSTAL = (5020, TEMPLE_HIGH - 50)
TEMPLE_NIGHT_SLEEPS = 150  # the black light this near the eye: it is night for it
TEMPLE_LENS = (6800, 1150)
TEMPLE_LENS_LIT = 300  # a light of the Yellow this near the lens: it sends a ray
TEMPLE_RAY = 3000
TEMPLE_RAY_HEAT = 2.0
TEMPLE_RECEIVERS = [(5930, 560), (7720, 640), (6450, 1570)]
TEMPLE_PILLAR = (6300, 700, 120, 400)  # it hides the first receiver from the lens
TEMPLE_MIRROR = ((6440, 386), (6680, 534))  # the mirror under the vault, toward the first
TEMPLE_PIT = TEMPLE_PIT_ROOM
TEMPLE_SANCTUARY_GATE = 7850
TEMPLE_SANCTUARY = (8500, TEMPLE_FLOOR - 160)
TEMPLE_SUN = (8500, 980)  # the great sun of the sanctuary, on its back wall
# Its lamps, lit one after the other at the end: (x, y).
TEMPLE_LAMPS = [(900, 1100), (1500, 1100), (2400, 1100), (3500, 1100), (4700, 820),
                (5400, 820), (6100, 900), (7000, 760), (7600, 900), (8100, 1100),
                (8900, 1100)]


def shade_picture():
    """A shade of the temple (fiche Jaune: ombres vivantes): smoke of black, thicker at its heart,
    frayed at its edges, two pale eyes."""
    n = 192
    y, x = np.mgrid[0:n, 0:n].astype(np.float64)
    u, v = (x - n / 2 + 0.5) / (n / 2), (y - n / 2 + 0.5) / (n / 2)
    wisps = ridged(n, n, 401, 40, 5, 0.6, warp=24)
    soft = noise(n, n, 402, ((48, 1.0), (24, 0.5), (12, 0.25)))
    r = np.hypot(u * 1.1, v * 0.9) * (0.8 + 0.4 * soft)
    body = np.clip((1 - r) * 1.6, 0, 1) ** 1.2 * (0.7 + 0.5 * wisps)
    eyes = sum(np.exp(-(((u - ex) / 0.07) ** 2 + ((v + 0.12) / 0.045) ** 2)) for ex in (-0.17, 0.17))
    alpha = np.clip(body + eyes, 0, 1)
    value = np.clip(eyes * 230, 0, 230) + 8
    return to_image(np.dstack([value, value * 0.97, value * 0.9 + 6]), alpha)


def solid_shadow_picture():
    """A solid shadow: a slab of black, soft and smoking at its edges, a faint violet sheen on
    its top where one stands."""
    w, h = 256, 64
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    u, v = (x - w / 2 + 0.5) / (w / 2), (y - h / 2 + 0.5) / (h / 2)
    wisps = ridged(w, h, 410, 30, 5, 0.6, warp=16)
    edge = np.clip((1 - np.abs(u)) * 5 * (0.7 + 0.6 * wisps), 0, 1) * \
        np.clip((1 - np.abs(v)) * 3 * (0.7 + 0.6 * wisps), 0, 1)
    sheen = np.exp(-((v + 0.35) / 0.12) ** 2) * 0.5
    rgb = np.dstack([10 + 50 * sheen, 6 + 30 * sheen, 16 + 70 * sheen])
    return to_image(rgb, np.clip(edge, 0, 1) * 0.95)


def temple_mirror_picture():
    """A mirror of the temple: a bar of polished gold in a dark frame, a bright line on it."""
    w, h = 256, 48
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    v = (y - h / 2 + 0.5) / (h / 2)
    u = (x - w / 2 + 0.5) / (w / 2)
    frame = np.clip((1 - np.abs(u)) * 30, 0, 1) * np.clip((1 - np.abs(v)) * 8, 0, 1)
    face = np.clip((0.55 - np.abs(v)) * 10, 0, 1) * np.clip((0.97 - np.abs(u)) * 30, 0, 1)
    shine = np.exp(-((v + 0.15) / 0.12) ** 2) * face
    gold = np.array([255, 205, 110], dtype=np.float64)
    rgb = (np.array([60, 44, 26]) * (1 - face[..., None]) + gold * face[..., None] * 0.8 +
           255 * shine[..., None] * 0.6)
    return to_image(np.clip(rgb, 0, 255), frame)


def temple_eye_picture():
    """The eye over the night door: an almond of gold, wide open and burning (frame 0), shut, a
    dark lid and a line of gold (frame 1)."""
    w, h = 208, 128
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    u, v = (x - w / 2 + 0.5) / (w / 2 * 0.9), (y - h / 2 + 0.5) / (h / 2 * 0.9)
    frames = []
    for open_ in (1.0, 0.06):
        lid = np.abs(v) - open_ * 0.8 * (1 - u ** 2)
        almond = np.clip(-lid * 14, 0, 1) * (np.abs(u) < 1)
        rim = np.exp(-(lid / 0.06) ** 2) * (np.abs(u) < 1)
        pupil = np.exp(-((u / 0.22) ** 2 + (v / 0.5) ** 2)) * almond * open_
        rgb = (np.array([255, 200, 90]) * almond[..., None] * (1 - pupil[..., None]) +
               np.array([40, 20, 6]) * pupil[..., None] + np.array([255, 230, 150]) * rim[..., None])
        alpha = np.clip(almond + rim, 0, 1)
        frames.append(to_image(np.clip(rgb, 0, 255), alpha))
    return sheet_of(frames, 2, w, h)


def temple_shades():
    """The black nave (fiche Jaune, 1): shades, eyes in the dark, drawn to his light; they keep at
    its edge while it shines, and come close as soon as it goes out."""
    made = []
    for index, (dx, dy) in enumerate(((-320, -120), (280, -160), (-180, -70), (360, -90),
                                      (60, -220))):
        shade = f"temple_shade_{index}"
        made += [entity(shade, 900 + 250 * index, TEMPLE_FLOOR - 200, {
            "tag.Tag": {"tag": shade},
            "sprite2d.Sprite": {"atlas": "shade", "width": 120, "height": 120,
                                "layer": LAYERS["hero"] - 2, "unlit": True, "alpha": 230},
            "follow2d.Follow": {"target": "hero", "offset_x": dx, "offset_y": dy,
                                "stiffness": 0.012 + 0.003 * index, "wave_x": 70,
                                "wave_y": 40, "wave_period": 4 + index,
                                "away": "yellow_reach", "away_reach": 330,
                                "away_level": True}}),
                 # The temple lit, they melt away.
                 track(f"{shade}_melts", shade, "sprite2d.Sprite.alpha",
                       [(index * 20, 230), (index * 20 + 90, 0)], start="temple_lit",
                       let_go=True)]
    return made


def temple_frescoes():
    """The walls of the nave tell of the temple (its people, its sun): seen only in light."""
    return [entity(f"temple_fresco_{index}", x, TEMPLE_FLOOR - 230, {
        "sprite2d.Sprite": {"atlas": "fresco", "width": 440, "height": 206,
                            "layer": LAYERS["ground"] - 3, "red": 230, "green": 200,
                            "blue": 150}})
        for index, x in enumerate((1100, 1700, 2500))]


def temple_door(name, x, floor, wakes, height=350, look="old_wall"):
    """A door of stone (or a grille: look) across a room: it rises into the ceiling once wakes
    is raised."""
    tint = (190, 170, 130) if look == "old_wall" else (255, 255, 255)
    return [
        entity(name, x, floor - height / 2, {
            "tag.Tag": {"tag": name},
            "sprite2d.Sprite": {"atlas": look, "width": 100, "height": height,
                                "layer": LAYERS["ground"] + (1 if look == "grille" else -1),
                                "red": tint[0], "green": tint[1], "blue": tint[2]},
            "collision2d.Collider": {"width": 100, "height": height, "layer": ["ground"],
                                     "mask": [], "solid": True}}),
        track(f"{name}_rises", name, "transform2d.Position.y",
              [(0, floor - height / 2), (30, floor - height / 2 - 10),
               (150, floor - height * 1.5)], start=wakes, let_go=True),
        track(f"{name}_shakes", "camera", "camera2d.CameraShake.strength",
              [(0, 6), (150, 0)], start=wakes, let_go=True),
        # Dust falls from the ceiling as it goes.
        entity(f"{name}_dust", x, floor - height - 10, {
            "tag.Tag": {"tag": f"{name}_dust"},
            "particles2d.Emitter": {
                "rate": 0, "lifetime": 1.6, "speed": 40, "angle": 90, "spread": 30,
                "gravity_y": 220, "size": 5, "end_size": 2, "red": 120, "green": 104,
                "blue": 80, "alpha": 200, "fade": True, "layer": LAYERS["hero"] + 2,
                "area_width": 100, "area_height": 10, "max": 120}}),
        track(f"{name}_dust_falls", f"{name}_dust", "particles2d.Emitter.rate",
              [(0, 0), (5, 80), (150, 0)], start=wakes, let_go=True)]


def temple_trials():
    """The nave and the grille: a mechanism wakes each door (fiche Jaune, 1)."""
    made = [entity("temple_awake", 0, 0, {"tag.Tag": {"tag": "temple_awake"},
                                          "rules.Number": {}})]
    for receiver, at, door, x, wakes, look in (
            ("temple_receiver_0", (TEMPLE_NAVE_DOOR - 160, TEMPLE_FLOOR - 200), "temple_door_0",
             TEMPLE_NAVE_DOOR, "temple_wakes_0", "old_wall"),
            ("temple_receiver_1", TEMPLE_GRILLE_MECHANISM, "temple_door_1",
             TEMPLE_GRILLE_DOOR, "temple_wakes_1", "grille")):
        made += [mechanism(receiver, *at, wakes), *mechanism_wakes(receiver, wakes),
                 *temple_door(door, x, TEMPLE_FLOOR, wakes, look=look)]
    return made


def temple_shadows():
    """The solid shadows (fiche Jaune, 2): an idol of stone hangs in the room; its shadow lies on
    the far side of it from the nearest light of the Yellow, and it is solid: a step. His own
    light swings it round as he walks; the lamp, set down near the idol, keeps it where it is."""
    x, y = TEMPLE_IDOL
    width, height = TEMPLE_SHADOW
    return [
        entity("temple_idol_chain", x, (650 + y) / 2, {
            "sprite2d.Sprite": {"atlas": "plain", "width": 6, "height": y - 650,
                                "layer": LAYERS["ground"] - 2, "red": 70, "green": 60,
                                "blue": 44}}),
        entity("temple_idol", x, y, {
            "tag.Tag": {"tag": "temple_idol"},
            "sprite2d.Sprite": {"atlas": "mechanism", "frame": 0, "width": 120,
                                "height": 120, "layer": LAYERS["ground"] - 1}}),
        entity("temple_shadow", x + TEMPLE_SHADOW_REACH, y, {
            "tag.Tag": {"tag": "temple_shadow"},
            "follow2d.Follow": {"target": "temple_idol", "toward": "yellow_reach",
                                "nearest": True, "ahead": -TEMPLE_SHADOW_REACH,
                                "stiffness": 0.2},
            "sprite2d.Sprite": {"atlas": "solid_shadow", "width": width + 90,
                                "height": height + 70, "layer": LAYERS["ground"] - 1,
                                "unlit": True, "alpha": 235},
            "collision2d.Collider": {"width": width, "height": height, "layer": ["ground"],
                                     "mask": [], "solid": True},
            # Smoke of shadow that clings to it.
            "particles2d.Emitter": {
                "rate": 14, "lifetime": 1.4, "speed": 12, "angle": 90, "spread": 60,
                "size": 10, "end_size": 3, "red": 10, "green": 6, "blue": 16, "alpha": 200,
                "fade": True, "unlit": True, "layer": LAYERS["ground"] - 1,
                "area_width": width, "area_height": 10, "max": 40}})]


def temple_night():
    """The night door (Black + Yellow): an eye over the gate, dazzled by a sun crystal that
    burns beside it, keeps the gate shut; the black light on it makes it night: it closes, and
    the gate rises."""
    ex, ey = TEMPLE_EYE
    cx, cy = TEMPLE_SUN_CRYSTAL
    sleeps = "temple_night"
    return [
        entity("temple_sun_crystal", cx, cy, {
            "sprite2d.Sprite": {"atlas": "crystal", "width": 90, "height": 100,
                                "layer": LAYERS["ground"] - 1, "unlit": True,
                                "red": 255, "green": 214, "blue": 120},
            "light2d.Light": {"radius": 520, "red": 255, "green": 210, "blue": 120,
                              "intensity": 1.2, "flicker": 0.12, "flicker_speed": 4},
            "particles2d.Emitter": {
                "rate": 30, "lifetime": 1.2, "speed": 30, "angle": -90, "spread": 90,
                "size": 5, "end_size": 1, "red": 255, "green": 220, "blue": 140,
                "alpha": 230, "fade": True, "additive": True, "unlit": True,
                "layer": LAYERS["hero"] + 2, "area_width": 60, "area_height": 60, "max": 60}}),
        entity("black_light_reach", 0, FUSION_AWAY, {
            "tag.Tag": {"tag": "black_light_reach"},
            "follow2d.Follow": {"target": "black_light", "stiffness": 1,
                                "offset_y": -FUSION_AWAY}}),
        {"name": "black_light_reach_on", "components": {"bind.Bind": {
            "source": "loadout.Ability.active", "from": "black_light",
            "target": "follow2d.Follow.offset_y", "onto": "black_light_reach", "low": 0,
            "high": 1, "out_low": -FUSION_AWAY, "out_high": 0}}},
        entity("temple_eye", ex, ey, {
            "tag.Tag": {"tag": "temple_eye"},
            "sprite2d.Sprite": {"atlas": "temple_eye", "frame": 0, "width": 130,
                                "height": 80, "layer": LAYERS["ground"] - 1, "unlit": True},
            "follow2d.Follow": {"target": "temple_eye", "stiffness": 0,
                                "toward": "black_light_reach", "nearest": True},
            "rules.Watch": {"own": True, "field": "follow2d.Follow.distance", "min": 0,
                            "max": TEMPLE_NIGHT_SLEEPS, "action": sleeps, "once": True},
            "light2d.Light": {"radius": 160, "red": 255, "green": 200, "blue": 110,
                              "intensity": 0.8}}),
        track("temple_eye_closes", "temple_eye", "sprite2d.Sprite.frame", [(0, 1), (1, 1)],
              start=sleeps, smooth=False, let_go=True),
        track("temple_eye_dims", "temple_eye", "light2d.Light.radius", [(0, 160), (40, 0)],
              start=sleeps, let_go=True),
        entity("temple_night_sound", 0, 0, {"sound.Sound": {"sound": "blackhole_despawn",
                                                             "action": sleeps, "volume": 0.8,
                                                             "pitch": 0.6}}),
        *temple_door("temple_door_2", TEMPLE_NIGHT_GATE, TEMPLE_HIGH, sleeps, height=250)]


def temple_lens():
    """The hall of the lens (fiche Jaune, 3): a lens hangs in it; a light of the Yellow near it
    (his, or the lamp's), and it sends a ray of sun the other way, as far as the hall goes,
    off the mirrors of the temple. Three receivers: one straight ahead, one hidden behind a
    pillar (the mirror under the vault), one down in a pit under a grate (a light above the
    lens: the lamp alone gets there). Each one hit long enough wakes; all three: the temple
    lights up."""
    lx, ly = TEMPLE_LENS
    made = [
        entity("temple_lens_chain", lx, (300 + ly) / 2, {
            "sprite2d.Sprite": {"atlas": "plain", "width": 6, "height": ly - 300,
                                "layer": LAYERS["ground"] - 2, "red": 70, "green": 60,
                                "blue": 44}}),
        entity("temple_lens", lx, ly, {
            "tag.Tag": {"tag": "temple_lens"},
            "sprite2d.Sprite": {"atlas": "gem", "width": 90, "height": 90,
                                "layer": LAYERS["ground"] + 1, "unlit": True, "red": 255,
                                "green": 236, "blue": 180, "alpha": 230},
            "follow2d.Follow": {"target": "temple_lens", "stiffness": 0,
                                "toward": "yellow_reach", "nearest": True}}),
        # Where the ray goes: the other side of the lens from the nearest light.
        entity("temple_lens_aim", lx, ly, {
            "tag.Tag": {"tag": "temple_lens_aim"},
            "follow2d.Follow": {"target": "temple_lens", "toward": "yellow_reach",
                                "nearest": True, "ahead": -200, "stiffness": 1}}),
        entity("temple_ray", lx, ly, {
            "tag.Tag": {"tag": "temple_ray"},
            "beam2d.Beam": {"toward": "temple_lens_aim", "range": 0, "bounces": 4,
                            "mirrors": ["temple_mirror"], "stops": ["receiver"],
                            "ground": ["ground"], "heat": TEMPLE_RAY_HEAT, "atlas": "sunbeam",
                            "thickness": 30, "color": 0xFFFFFFFF, "additive": True,
                            "layer": LAYERS["hero"] + 4, "flare": 70},
            "light2d.Light": {"radius": 0, "red": 255, "green": 220, "blue": 140,
                              "intensity": 0.9}}),
        bind("temple_ray_on", "temple_lens", "follow2d.Follow.distance", "beam2d.Beam.range",
             TEMPLE_LENS_LIT - 40, TEMPLE_LENS_LIT, TEMPLE_RAY, 0, 1, onto="temple_ray"),
        bind("temple_lens_glows", "temple_lens", "follow2d.Follow.distance",
             "light2d.Light.radius", TEMPLE_LENS_LIT - 40, TEMPLE_LENS_LIT, 260, 0, 1,
             onto="temple_ray"),
        # The pillar, the grate over the pit, the mirror under the vault.
        entity("temple_grate", TEMPLE_PIT[0] + TEMPLE_PIT[2] / 2, TEMPLE_FLOOR + 6, {
            "sprite2d.Sprite": {"atlas": "plain", "width": TEMPLE_PIT[2], "height": 12,
                                "layer": LAYERS["ground"] + 1, "red": 90, "green": 76,
                                "blue": 52, "alpha": 200},
            "collision2d.Collider": {"width": TEMPLE_PIT[2], "height": 12,
                                     "layer": ["ground"], "mask": [], "solid": True}})]
    (ax, ay), (bx, by) = TEMPLE_MIRROR
    mid_x, mid_y = (ax + bx) / 2, (ay + by) / 2
    made.append(entity("temple_mirror", ax, ay, {
        "collision2d.Shape": {"on": True, "round": False, "end_x": bx, "end_y": by, "thickness": 10,
                              "layer": ["temple_mirror"]}}))
    made.append(entity("temple_mirror_picture", mid_x, mid_y, {
        "sprite2d.Sprite": {"atlas": "temple_mirror", "width": math.hypot(bx - ax, by - ay) + 20,
                            "height": 34, "layer": LAYERS["ground"] + 1, "unlit": True},
        "transform2d.Rotation": {"angle": math.degrees(math.atan2(by - ay, bx - ax))}}))
    for index, (x, y) in enumerate(TEMPLE_RECEIVERS):
        receiver, wakes = f"temple_sun_{index}", f"temple_sun_wakes_{index}"
        made += [
            entity(receiver, x, y, {
                "tag.Tag": {"tag": receiver},
                "sprite2d.Sprite": {"atlas": "mechanism", "width": 140, "height": 140,
                                    "layer": LAYERS["ground"] - 1},
                "collision2d.Collider": {"width": 140, "height": 140, "layer": ["receiver"],
                                         "mask": []},
                "beam2d.Heat": {"melts": 0, "cool": 0.4},
                "rules.Watch": {"own": True, "field": "beam2d.Heat.amount", "min": 1,
                                "max": 1e9, "action": wakes, "once": True},
                "light2d.Light": {"radius": 0, "red": YELLOW[0], "green": YELLOW[1],
                                  "blue": 120, "intensity": 0.9},
                "sound.Sound": {"sound": "barrier_spawn", "action": wakes, "volume": 0.9,
                                "pitch": 0.45 + 0.1 * index}}),
            *mechanism_wakes(receiver, wakes),
            on(f"{receiver}_counts", wakes, "temple_awake", "rules.Number.value", 1, add=True)]
    made.append(raw_watch("temple_lit_watch", "temple_awake", "rules.Number.value",
                          "temple_lit", low=3, once=True))
    return made


def temple_lights_up():
    """The temple lights up (fiche Jaune, 4): from the receivers, rays of sun run to the great
    sun of the sanctuary, which turns and burns; the lamps of the whole temple light one after
    the other, its dark warms to gold, motes of light rise everywhere; the sanctuary opens."""
    lit = "temple_lit"
    sx, sy = TEMPLE_SUN
    made = []
    for index, (x, y) in enumerate(TEMPLE_LAMPS):
        lamp = f"temple_lamp_{index}"
        at = 60 + index * 18
        made += [
            entity(lamp, x, y, {
                "tag.Tag": {"tag": lamp},
                "sprite2d.Sprite": {"atlas": "glow", "width": 200, "height": 200,
                                    "layer": LAYERS["hero"] - 2, "unlit": True,
                                    "additive": True, "alpha": 0, "red": YELLOW[0],
                                    "green": YELLOW[1], "blue": 120},
                "light2d.Light": {"radius": 0, "red": YELLOW[0], "green": YELLOW[1],
                                  "blue": 120, "intensity": 0.9, "flicker": 0.15,
                                  "flicker_speed": 2},
                "particles2d.Emitter": {
                    "rate": 0, "lifetime": 3, "lifetime_spread": 1, "speed": 14,
                    "angle": -90, "spread": 160, "wander": 18, "size": 4, "end_size": 1,
                    "red": 255, "green": 226, "blue": 150, "alpha": 220, "fade": True,
                    "additive": True, "unlit": True, "layer": LAYERS["hero"] + 3,
                    "area_width": 500, "area_height": 300, "max": 60}}),
            track(f"{lamp}_lit", lamp, "light2d.Light.radius",
                  [(at, 0), (at + 50, 640)], start=lit, let_go=True),
            track(f"{lamp}_shows", lamp, "sprite2d.Sprite.alpha",
                  [(at, 0), (at + 8, 255), (at + 50, 200)], start=lit, let_go=True),
            track(f"{lamp}_motes", lamp, "particles2d.Emitter.rate",
                  [(at, 0), (at + 50, 12)], start=lit, let_go=True)]
    # The rays from the receivers to the sun.
    for index, (x, y) in enumerate(TEMPLE_RECEIVERS):
        ray = f"temple_sun_ray_{index}"
        made += [
            entity(ray, x, y, {
                "tag.Tag": {"tag": ray},
                "beam2d.Beam": {"toward": "temple_sun", "range": 0, "atlas": "sunbeam",
                                "thickness": 18, "color": 0xFFFFFFC0, "additive": True,
                                "layer": LAYERS["ground"] - 1, "flare": 40}}),
            track(f"{ray}_runs", ray, "beam2d.Beam.range",
                  [(0, 0), (90, 4000)], start=lit, let_go=True)]
    made += [
        entity("temple_sun", sx, sy, {
            "tag.Tag": {"tag": "temple_sun"},
            "sprite2d.Sprite": {"atlas": "mechanism", "frame": 0, "width": 520,
                                "height": 520, "layer": LAYERS["ground"] - 2},
            "transform2d.Rotation": {},
            "light2d.Light": {"radius": 0, "red": 255, "green": 210, "blue": 120,
                              "intensity": 1.0, "flicker": 0.05, "flicker_speed": 1}}),
        entity("temple_sun_glow", sx, sy, {
            "tag.Tag": {"tag": "temple_sun_glow"},
            "sprite2d.Sprite": {"atlas": "glow", "width": 1100, "height": 1100,
                                "layer": LAYERS["ground"] - 3, "unlit": True,
                                "additive": True, "alpha": 0, "red": 255, "green": 200,
                                "blue": 110}}),
        spin("temple_sun_turns", "temple_sun", 3600),
        track("temple_sun_wakes", "temple_sun", "sprite2d.Sprite.frame", [(0, 0), (90, 1)],
              start=lit, smooth=False, let_go=True),
        track("temple_sun_burns", "temple_sun", "light2d.Light.radius",
              [(80, 0), (200, 1500)], start=lit, let_go=True),
        track("temple_sun_glows", "temple_sun_glow", "sprite2d.Sprite.alpha",
              [(80, 0), (100, 255), (300, 170)], start=lit, let_go=True),
        *temple_door("temple_door_3", TEMPLE_SANCTUARY_GATE, TEMPLE_FLOOR, lit)]
    for channel, value in zip(("red", "green", "blue"), (82, 64, 38)):
        made.append(track(f"temple_warms_{channel}", "camera", f"light2d.Ambient.{channel}",
                          [(0, 4), (120, 4), (360, value)], start=lit, let_go=True))
    made += [track("temple_lit_zoom", "camera", "camera2d.Camera.zoom",
                   [(0, ZOOM), (140, ZOOM * 0.4), (380, ZOOM * 0.4), (500, ZOOM)],
                   start=lit, let_go=True),
             entity("temple_hymn", 0, 0, {"sound.Sound": {"sound": "barrier_spawn",
                                                          "action": lit, "volume": 1.0,
                                                          "pitch": 0.35}}),
             entity("temple_hymn_high", 0, 0, {"sound.Sound": {"sound": "barrier_spawn",
                                                               "action": lit, "volume": 0.6,
                                                               "pitch": 0.7}})]
    return made


def temple_hints():
    return (room_hint("temple_grille_hint", "temple.grille", (2150, 1050, 300, 350)) +
            room_hint("temple_shadow_hint", "temple.shadows", (3250, 900, 300, 500)) +
            room_hint("temple_night_hint", "temple.night", (4500, 750, 200, 250)) +
            room_hint("temple_lens_hint", "temple.lens", (6000, 1000, 400, 400)))


TEMPLE_ACTIONS = ["temple_night", "temple_sun_wakes_0", "temple_sun_wakes_1",
                  "temple_sun_wakes_2", "temple_grille_hint_shows", "temple_shadow_hint_shows",
                  "temple_night_hint_shows", "temple_lens_hint_shows"]


def temple(intro=True, entry=TEMPLE_ENTRY, awake=0):
    """The Extinguished Temple (fiche Jaune), the structure of the Yellow. (awake: receivers
    already woken, for the tests: 3, it lights up at once.)"""
    ground = structure_ground("temple", TEMPLE_W, TEMPLE_H, TEMPLE_LOOK, TEMPLE_ROOMS,
                              fills=[TEMPLE_PILLAR], back=(30, 26, 18))
    rest = (temple_shades() + temple_frescoes() + temple_trials() + temple_shadows() +
            temple_night() + temple_lens() + temple_lights_up() + temple_hints() +
            structure_heart("temple", "yellow", TEMPLE_SANCTUARY, opens="temple_lit"))
    if awake:
        rest.append(at_start("temple_awake_already", "temple_awake", "rules.Number.value",
                             awake))
    power = yellow_power() + [entity("fusion_aim", 0, 0, {
        "tag.Tag": {"tag": "fusion_aim"}, "aim2d.Aim": {"from": "hero", "range": 0}})] + \
        yellow_fusions()
    return structure_scene("temple", "yellow", (TEMPLE_W, TEMPLE_H), entry, (4, 4, 6), ground,
                           power, rest, TEMPLE_FLOOR, intro, light=110)


# --- The Frozen City (fiche Orange): a city stopped at the instant of its fall ---------------
CITY_W, CITY_H = 8400, 2800
CITY_FLOOR = 1600
CITY_ENTRY = (420, 300)
CITY_LOOK = {"red": 26, "green": 16, "blue": 12, "top_red": 220, "top_green": 150,
             "top_blue": 90, "lip": 6, "grain": 0.14}
CITY_CHASM = (2500, 3520)  # the street fallen away under the bridge
CITY_ROOMS = [(300, 0, 260, 1600),       # the shaft
              (200, 1100, 2300, 500),    # the threshold, its old walls
              (2500, 900, 1020, 1900),   # the chasm (to the bottom)
              (2400, 900, 1820, 700),    # over it, and past it
              (4220, 800, 2280, 800),    # the hall of the gears
              (6500, 700, 1900, 900)]    # the hall of the great clock
CITY_WALLS = [1250, 1750]  # old walls across the way, that the Orange brings down
# The bridge (fiche Orange, 1: "remonter le temps de bâtiments effondrés"): its stones, stopped
# in their fall (depth under the deck, angle); Black + Orange brings each back to its place.
CITY_BRIDGE = [(260, -14), (330, 10), (220, -6), (380, 18), (300, -10), (250, 8)]
CITY_STONE = (CITY_CHASM[1] - CITY_CHASM[0]) / len(CITY_BRIDGE)
CITY_FELL = 3600 * 60 * 3  # the age of a stone of the bridge: it began to fall three hours ago
# The hall of the gears (fiche Orange, 2).
CITY_WINCH = (4470, 1390)  # the gear that winds the gate
CITY_GATE = 6320
CITY_GATE_H = 400
CITY_GATE_OPEN = ORANGE_SPEED * 1.5  # the age of the gear at which the gate is all open
CITY_WEIGHT = ORANGE_SPEED * 0.5  # the counterweight: it turns the gear back this fast
CITY_PIVOT = (5300, 820)  # the pendulum hangs here
CITY_ROD = 700
CITY_SWING = 40  # degrees either way
CITY_PERIOD = 270  # ticks
CITY_BOB = 130
# The hall of the great clock (fiche Orange, 3).
CITY_CLOCK = (7330, 1240)  # behind him: he stands before its dial
CITY_CLOCK_SIZE = 380
CITY_GUARDIAN = (7320, CITY_FLOOR - 130)
CITY_GUARD_AGE = 3600 * 60 * 2  # he crumbles at two hours old
CITY_GUARD_REACH = 300
CITY_HEART = (8050, CITY_FLOOR - 140)
CITY_FALLS = [((CITY_CHASM[0] + CITY_CHASM[1]) / 2, 2700, CITY_CHASM[1] - CITY_CHASM[0], 160,
               (CITY_CHASM[0] - 40, CITY_FLOOR - HERO_H / 2 - 2))]
# Pieces of buildings stopped in the air, high over the streets: (x, y, width, angle).
CITY_FROZEN = [(900, 760, 200, 20), (1500, 620, 260, -14), (2050, 820, 180, 30),
               (2900, 640, 240, 12), (3350, 720, 200, -24), (4700, 560, 260, -8),
               (5900, 600, 220, 16), (6900, 520, 260, -18), (7800, 600, 200, 22)]
# The towers of the city behind, leaning as they were when time stopped: (x, height, angle).
CITY_TOWERS = [(700, 900, -4), (1300, 1150, 6), (1900, 800, -9), (2600, 1250, 3),
               (3300, 950, -6), (4000, 1200, 8), (4700, 1000, -3), (5400, 1300, 5),
               (6100, 900, -7), (6800, 1250, 4), (7500, 1100, -5), (8150, 950, 7)]


def city_tower_picture():
    """A tower of the city, as a silhouette at dusk: a tall body, stepped at its top, broken at
    one corner; rows of windows, a few still lit orange; a warm rim on its left side."""
    w, h = 192, 640
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    rng = np.random.default_rng(77)
    frames = []
    for variant in range(2):
        half = w * (0.36 if variant else 0.42)
        body = (np.abs(x - w / 2) < half).astype(np.float64)
        step = (y > 60) | (np.abs(x - w / 2) < w * 0.22)
        spire = (y > 20) | (np.abs(x - w / 2) < 6)
        broken = ~((x > w * (0.62 - 0.1 * variant)) & (y < 140 - 0.6 * (x - w * 0.6)))
        shape = body * step * spire * broken
        windows = ((x % 24 > 10) & (x % 24 < 18) & (y % 40 > 14) & (y % 40 < 30) & (y > 90))
        lit = rng.random((h // 40 + 1, w // 24 + 1)) > 0.82
        lit = lit[(y // 40).astype(int), (x // 24).astype(int)] & windows
        rim = np.clip(1 - (x - (w / 2 - half)) / 10, 0, 1) * body
        grain = noise(w, h, 300 + variant, ((32, 1.0), (8, 0.5))) * 0.25
        dark = 18 + 14 * grain
        rgb = np.dstack([dark + 150 * lit + 90 * rim, dark * 0.75 + 80 * lit + 50 * rim,
                         dark * 0.6 + 30 * lit + 24 * rim])
        frames.append(to_image(np.clip(rgb, 0, 255), np.clip(shape, 0, 1)))
    return sheet_of(frames, 2, w, h)


def dusk_picture():
    """The sky of the Frozen City, stopped at dusk: deep violet high up, a band of orange low
    down where the sun went, darker under it; a little haze."""
    w, h = 64, 512
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    t = y / (h - 1)
    band = np.exp(-((t - 0.72) / 0.12) ** 2)
    haze = noise(w, h, 4242, ((32, 1.0), (8, 0.4))) * 0.08
    rgb = np.dstack([40 + 50 * t + 135 * band, 22 + 28 * t + 72 * band, 52 + 10 * t + 6 * band])
    rgb = rgb * (1 + haze[..., None]) * (1 - 0.5 * np.clip((t - 0.85) / 0.15, 0, 1))[..., None]
    return to_image(np.clip(rgb, 0, 255), np.ones((h, w)))


def gear_picture():
    """A gear of old bronze: teeth all round, a rim, six spokes, a hub; lit from the top left."""
    n = 256
    y, x = np.mgrid[0:n, 0:n].astype(np.float64)
    nx, ny = (x - n / 2 + 0.5) / (n / 2), (y - n / 2 + 0.5) / (n / 2)
    r = np.hypot(nx, ny)
    a = np.arctan2(ny, nx)
    teeth = 0.86 + 0.08 * np.clip(np.sin(a * 18) * 3, -1, 1)
    outer = np.clip((teeth - r) * n * 0.4, 0, 1)
    rim = (r > 0.62).astype(np.float64)
    spokes = (np.abs(np.sin(a * 3)) < 0.16).astype(np.float64) * (r < 0.64)
    hub = (r < 0.2).astype(np.float64)
    hole = r < 0.07
    metal = np.clip(np.maximum.reduce([rim, spokes, hub]) * outer, 0, 1) * ~hole
    shade = 0.55 + 0.45 * np.clip(-(nx + ny) * 0.5 + 0.5, 0, 1)
    edge = np.exp(-((r - 0.62) / 0.02) ** 2) + np.exp(-((r - 0.2) / 0.02) ** 2)
    rgb = np.dstack([150 * shade + 60 * edge, 108 * shade + 40 * edge, 60 * shade + 20 * edge])
    return to_image(np.clip(rgb, 0, 255), metal)


def pendulum_picture():
    """The pendulum of the hall: a rod of dark iron from the cell's top, ending in a heavy disc of
    bronze, a sun engraved on it, its edge a blade (drawn hanging down from its top)."""
    w, h = 160, 820
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    cx, cy = w / 2, h - 80
    nx, ny = (x - cx) / 78, (y - cy) / 78
    r = np.hypot(nx, ny)
    disc = np.clip((1 - r) * 40, 0, 1)
    rod = ((np.abs(x - w / 2) < 11) & (y < cy)).astype(np.float64)
    rod_shade = np.clip(1 - np.abs(x - w / 2 + 4) / 9, 0, 1)
    a = np.arctan2(ny, nx)
    sun = (np.exp(-((r - 0.45) / 0.05) ** 2) + np.exp(-(r / 0.18) ** 2) +
           (np.abs(np.sin(a * 8)) > 0.9) * (r > 0.5) * (r < 0.8) * 0.6)
    blade = np.exp(-((r - 0.96) / 0.03) ** 2)
    shade = 0.5 + 0.5 * np.clip(-(nx + ny) * 0.5 + 0.5, 0, 1)
    alpha = np.clip(np.maximum(rod, disc), 0, 1)
    metal = disc > 0.5
    rgb = np.dstack([np.where(metal, 150 * shade + 70 * sun + 90 * blade, 70 + 90 * rod_shade),
                     np.where(metal, 110 * shade + 50 * sun + 90 * blade, 58 + 70 * rod_shade),
                     np.where(metal, 60 * shade + 20 * sun + 90 * blade, 50 + 45 * rod_shade)])
    return to_image(np.clip(rgb, 0, 255), alpha)


def great_clock_picture():
    """The great clock of the city: a dial of pale stone, twelve marks and a ring of runes that
    glow blue (its time runs back), a dark centre; no hands (they are apart)."""
    n = 512
    y, x = np.mgrid[0:n, 0:n].astype(np.float64)
    nx, ny = (x - n / 2 + 0.5) / (n / 2), (y - n / 2 + 0.5) / (n / 2)
    r = np.hypot(nx, ny)
    a = np.arctan2(ny, nx)
    face = np.clip((0.95 - r) * n * 0.3, 0, 1)
    rims = np.exp(-((r - 0.9) / 0.015) ** 2) + np.exp(-((r - 0.62) / 0.01) ** 2)
    marks = (np.abs(np.sin(a * 6)) < 0.06) * (r > 0.72) * (r < 0.86)
    runes = (np.exp(-((r - 0.78) / 0.035) ** 2) * (np.abs(np.sin(a * 30)) > 0.6) *
             (np.abs(np.sin(a * 6)) > 0.2))
    grain = noise(n, n, 909, ((64, 1.0), (16, 0.5), (4, 0.3))) * 0.2
    stone = 0.55 + 0.25 * np.clip(-(nx + ny) * 0.5 + 0.5, 0, 1) + grain
    glow = runes * 0.9 + marks * 0.7
    rgb = np.dstack([96 * stone + 40 * rims + 80 * glow, 86 * stone + 40 * rims + 170 * glow,
                     76 * stone + 40 * rims + 255 * glow])
    centre = np.exp(-(r / 0.08) ** 2)
    rgb = rgb * (1 - centre[..., None] * 0.7)
    return to_image(np.clip(rgb, 0, 255), face)


def city_guardian_picture():
    """The guardian of the city: a tall robed figure of bronze and stone, a ring of time behind
    its head, an hourglass in its chest that glows blue, two pale eyes. Four frames as it ages:
    whole; cracked; crumbling, pieces gone; ruined, its light out."""
    w, h = 160, 256
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    nx, ny = (x - w / 2) / (w / 2), (y - h / 2) / (h / 2)
    robe = ((np.abs(nx) < 0.34 + 0.32 * np.clip((ny + 0.45) / 1.4, 0, 1)) &
            (ny > -0.5) & (ny < 0.97)).astype(np.float64)
    head = (np.hypot(nx / 0.2, (ny + 0.68) / 0.15) < 1).astype(np.float64)
    arms = ((np.abs(np.abs(nx) - 0.48) < 0.09) & (ny > -0.42) & (ny < 0.35)).astype(np.float64)
    shape = np.clip(robe + head + arms, 0, 1)
    ring_r = np.hypot(nx / 0.42, (ny + 0.68) / 0.26)
    ring = np.exp(-((ring_r - 1) / 0.06) ** 2) * (1 - head)
    folds = 0.5 + 0.5 * np.sin(nx * 26 + ny * 3)
    glass = np.exp(-((nx / 0.09) ** 2 + ((np.abs(ny + 0.02) - 0.1) / 0.09) ** 2))
    eyes = np.exp(-(((np.abs(nx) - 0.07) / 0.035) ** 2 + ((ny + 0.7) / 0.025) ** 2))
    grain = noise(w, h, 515, ((24, 1.0), (6, 0.5)))
    cracks_all = (np.abs(noise(w, h, 616, ((40, 1.0), (12, 0.4))) - 0.5) < 0.025)
    rim = np.clip(1 - np.abs(nx + 0.3) / 0.25, 0, 1) * 0.5
    shade = 0.45 + 0.35 * folds * (ny > -0.5) + rim
    frames = []
    for age in range(4):
        crack = cracks_all * (age >= 1) * shape
        gone = (grain > 0.8 - 0.12 * age) * (age >= 2)
        alpha = np.clip(np.maximum(shape * (1 - gone), ring * (1 - age / 3.0)) *
                        (1 - 0.3 * (age == 3)), 0, 1)
        life = 1.0 - age / 3.0
        grey = 1 - 0.3 * age / 3
        rgb = np.dstack([
            (120 * shade + 30 * grain) * grey - 70 * crack + 110 * (glass + ring) * life +
            170 * eyes * life,
            (92 * shade + 24 * grain) * grey - 70 * crack + 180 * (glass + ring) * life +
            210 * eyes * life,
            (64 * shade + 18 * grain) * grey - 55 * crack + 255 * (glass + ring) * life +
            255 * eyes * life])
        frames.append(to_image(np.clip(rgb, 0, 255), alpha))
    return sheet_of(frames, 4, w, h)


def city_back():
    """The city behind, at dusk: its towers, leaning as time stopped them; pieces of them stopped
    in the air over the streets; dust hanging still. At the end, time takes them again."""
    made = []
    for index, (x, height, angle) in enumerate(CITY_TOWERS):
        name = f"city_tower_{index}"
        y = CITY_FLOOR + 100 - height / 2
        made += [
            entity(name, x, y, {
                "tag.Tag": {"tag": name},
                "sprite2d.Sprite": {"atlas": "city_tower", "frame": index % 2,
                                    "width": height * 0.24, "height": height,
                                    "layer": LAYERS["ground"] - 5, "unlit": True, "red": 190,
                                    "green": 160, "blue": 150},
                "transform2d.Rotation": {"angle": angle}}),
            # The end: they lean further, and fall, one after the other.
            track(f"{name}_leans", name, "transform2d.Rotation.angle",
                  [(index * 14, angle), (index * 14 + 160, angle * 6)], start="orange_taken",
                  let_go=True),
            track(f"{name}_falls", name, "transform2d.Position.y",
                  [(index * 14 + 40, y), (index * 14 + 220, y + 2400)], start="orange_taken",
                  let_go=True)]
    # Farther, paler in the haze of the dusk, smaller: the rest of the city.
    for index in range(16):
        x = 300 + index * 530 + (index % 3) * 70
        height = 520 + 230 * ((index * 7) % 5) / 4
        name = f"city_far_tower_{index}"
        y = CITY_FLOOR - 60 - height / 2
        made += [
            entity(name, x, y, {
                "tag.Tag": {"tag": name},
                "sprite2d.Sprite": {"atlas": "city_tower", "frame": (index + 1) % 2,
                                    "width": height * 0.3, "height": height,
                                    "layer": LAYERS["ground"] - 6, "unlit": True, "red": 255,
                                    "green": 190, "blue": 170, "alpha": 120},
                "transform2d.Rotation": {"angle": ((index * 5) % 9) - 4}}),
            track(f"{name}_falls", name, "transform2d.Position.y",
                  [(index * 9 + 60, y), (index * 9 + 260, y + 2000)], start="orange_taken",
                  let_go=True)]
    for index, (x, y, width, angle) in enumerate(CITY_FROZEN):
        name = f"city_frozen_{index}"
        made += [
            entity(name, x, y, {
                "tag.Tag": {"tag": name},
                "sprite2d.Sprite": {"atlas": "old_wall", "frame": 1 + index % 2,
                                    "width": 46, "height": width, "layer": LAYERS["ground"] - 1,
                                    "red": 200, "green": 160, "blue": 130},
                "transform2d.Rotation": {"angle": 90 + angle},
                "particles2d.Emitter": {
                    "rate": 0, "lifetime": 1.6, "speed": 40, "speed_spread": 30,
                    "angle": -90, "spread": 120, "gravity_y": 300, "size": 6, "end_size": 2,
                    "red": 180, "green": 150, "blue": 120, "alpha": 200, "fade": True,
                    "layer": LAYERS["hero"] + 2, "area_width": width, "area_height": 30,
                    "max": 60}}),
            track(f"{name}_falls", name, "transform2d.Position.y",
                  [(index * 8, y), (index * 8 + 30, y + 40), (index * 8 + 90, y + 2600)],
                  start="orange_taken", let_go=True),
            on(f"{name}_dusts", "orange_taken", name, "particles2d.Emitter.rate", 40)]
    return made + [
        track("city_falls_shakes", "camera", "camera2d.CameraShake.strength",
              [(0, 4), (40, 26), (240, 0)], start="orange_taken"),
        entity("city_falls_sound", 0, 0, {"sound.Sound": {"sound": "earth_1",
                                                          "action": "orange_taken",
                                                          "volume": 1.0, "pitch": 0.5}}),
        # Dust hanging in the air, unmoving (time stopped); the end lets it fall.
        entity("city_dust", CITY_W / 2, 1100, {
            "tag.Tag": {"tag": "city_dust"},
            "particles2d.Emitter": {
                "rate": 0, "burst": 320, "lifetime": 1e6, "speed": 0, "spread": 360, "size": 5,
                "end_size": 5, "red": 210, "green": 170, "blue": 130, "alpha": 120,
                "layer": LAYERS["hero"] - 3, "area_width": CITY_W - 400, "area_height": 1000,
                "max": 320}}),
        on("city_dust_falls", "orange_taken", "city_dust", "particles2d.Emitter.gravity_y", 400),
        # The sky, stopped at dusk, behind the towers.
        entity("city_sky", CITY_W / 2, 1050, {"sprite2d.Sprite": {
            "atlas": "dusk", "width": CITY_W, "height": 1500, "layer": LAYERS["ground"] - 7,
            "unlit": True}}),
        # Under the streets, the dark of the chasm, warm at its top.
        entity("city_abyss", CITY_W / 2, CITY_FLOOR + 750, {"sprite2d.Sprite": {
            "atlas": "plain", "width": CITY_W, "height": 1500, "layer": LAYERS["ground"] - 7,
            "unlit": True, "red": 26, "green": 14, "blue": 14}}),
        # The dusk over the city.
        entity("city_glow", CITY_W / 2, 700, {"light2d.Light": {
            "radius": 5200, "red": 255, "green": 140, "blue": 70, "intensity": 0.28}})]


def city_threshold():
    """The threshold: two old walls across the street; the Orange wears them down."""
    return ([old_wall(f"city_wall_{index}", x, CITY_FLOOR - 176, width=90, height=352)
             for index, x in enumerate(CITY_WALLS)] +
            room_hint("city_hint_room", "city.hint", (700, 1150, 300, 450)))


def city_bridge():
    """The bridge (fiche Orange, 1): its stones hang under the chasm where they were falling when
    time stopped. Black + Orange turns each one's time back (spawner2d.Remains.age, by area
    rewind): it rises, turns back, and stands in its place; only there is it solid. The Orange
    alone would let it fall on: it is as low as it goes already."""
    made = room_hint("city_ruins_hint", "city.ruins", (2150, 1000, 300, 600))
    for index, (depth, angle) in enumerate(CITY_BRIDGE):
        name = f"city_stone_{index}"
        x = CITY_CHASM[0] + CITY_STONE * (index + 0.5)
        deck = CITY_FLOOR + 20
        made += [
            entity(name, x, deck + depth, {
                "tag.Tag": {"tag": name},
                "sprite2d.Sprite": {"atlas": "old_wall", "frame": index % 2,
                                    "width": 44, "height": CITY_STONE + 6,
                                    "layer": LAYERS["ground"] + 1, "red": 210, "green": 170,
                                    "blue": 130},
                "transform2d.Rotation": {"angle": 90 + angle},
                "collision2d.Collider": {"width": CITY_STONE, "height": 40,
                                         "layer": ["ground", "old"], "mask": [],
                                         "solid": False},
                "spawner2d.Remains": {"after": 0, "age": CITY_FELL},
                # Dust that rises with it as it comes back.
                "particles2d.Emitter": {
                    "rate": 0, "lifetime": 0.8, "speed": 30, "angle": -90, "spread": 60,
                    "gravity_y": -200, "size": 5, "end_size": 2, "red": 200, "green": 170,
                    "blue": 130, "alpha": 200, "fade": True, "layer": LAYERS["hero"] + 2,
                    "area_width": CITY_STONE, "area_height": 30, "max": 40}}),
            # (It is in its place a little before its time is all undone: no step between two.)
            bind(f"{name}_rises", name, "spawner2d.Remains.age", "transform2d.Position.y",
                 CITY_FELL * 0.05, CITY_FELL, deck, deck + depth, 1, onto=name),
            bind(f"{name}_turns", name, "spawner2d.Remains.age", "transform2d.Rotation.angle",
                 CITY_FELL * 0.05, CITY_FELL, 90, 90 + angle, 1, onto=name),
            # It lands in its place: a knock of stone.
            raw_watch(f"{name}_set_watch", name, "spawner2d.Remains.age", f"{name}_set",
                      high=CITY_FELL * 0.05),
            entity(f"{name}_knock", x, deck - 20, {
                "tag.Tag": {"tag": f"{name}_knock"},
                "sound.Sound": {"sound": "earth_1", "action": f"{name}_set", "volume": 0.6,
                                "pitch": 0.9 + 0.05 * index},
                "particles2d.Emitter": {
                    "rate": 0, "lifetime": 0.9, "speed": 90, "speed_spread": 50, "angle": -90,
                    "spread": 150, "gravity_y": 260, "drag": 1.2, "size": 7, "end_size": 2,
                    "red": 200, "green": 170, "blue": 130, "alpha": 220, "fade": True,
                    "layer": LAYERS["hero"] + 2, "area_width": CITY_STONE, "area_height": 10,
                    "max": 60}}),
            track(f"{name}_puffs", f"{name}_knock", "particles2d.Emitter.rate",
                  [(0, 400), (8, 0)], start=f"{name}_set", smooth=False),
            # Solid only back in its place (any number but 0 is true).
            bind(f"{name}_holds", name, "spawner2d.Remains.age", "collision2d.Collider.solid",
                 0, CITY_FELL * 0.06, 1, 0, 1, onto=name),
            bind(f"{name}_dusts", name, "spawner2d.Remains.age", "particles2d.Emitter.rate",
                 CITY_FELL * 0.05, CITY_FELL * 0.95, 0, 30, 0.3, onto=name),
            # The end: the bridge falls again, with the rest.
            on(f"{name}_lets_go", "orange_taken", name, "collision2d.Collider.solid", 0),
            track(f"{name}_falls", name, "transform2d.Position.y",
                  [(30 + index * 10, deck), (130 + index * 10, deck + 2600)],
                  start="orange_taken", let_go=True)]
    # The two ends of the bridge, still standing.
    for index, x in enumerate((CITY_CHASM[0] - 30, CITY_CHASM[1] + 30)):
        made.append(entity(f"city_bridge_end_{index}", x, CITY_FLOOR + 80, {
            "sprite2d.Sprite": {"atlas": "old_wall", "frame": 0, "width": 70, "height": 160,
                                "layer": LAYERS["ground"] + 1, "red": 180, "green": 140,
                                "blue": 110}}))
    return made


def city_gears():
    """The hall of the gears (fiche Orange, 2). A gate that its gear winds up; a counterweight
    turns the gear back as soon as nothing speeds it (an area_effect on its age): held by the
    hand, the gate rises and falls again before he is there. White + Orange: the clock in its
    bubble, set by the gear, works it alone, and its bubble keeps the counterweight out.
    Between them a great pendulum swings over the way, its own time running (rules.Number,
    by an area_effect, played by a tween2d.Track with a clock): a bubble of the White at the
    top of its swing, and the time of the pendulum stops in it; it stays up there."""
    wx, wy = CITY_WINCH
    gate_y = CITY_FLOOR - CITY_GATE_H / 2
    px, py = CITY_PIVOT
    reach_x = CITY_ROD * math.sin(math.radians(CITY_SWING))
    low_y = py + CITY_ROD
    high_y = py + CITY_ROD * math.cos(math.radians(CITY_SWING))
    made = room_hint("city_gears_hint", "city.gears", (4250, 1100, 300, 500))
    pendulum_hint = room_hint("city_pendulum_hint", "city.pendulum", (4700, 1100, 200, 500))
    for item in pendulum_hint:
        if item["name"] == "city_pendulum_hint":
            item["components"]["transform2d.Position"]["y"] = 322
    made += pendulum_hint
    made += [
        # The gear: its age is how far it has wound the gate.
        entity("city_winch", wx, wy, {
            "tag.Tag": {"tag": "city_winch"},
            "sprite2d.Sprite": {"atlas": "gear", "width": 220, "height": 220,
                                "layer": LAYERS["ground"] - 1},
            "transform2d.Rotation": {},
            "collision2d.Collider": {"width": 200, "height": 200, "layer": ["old"],
                                     "mask": [], "solid": False},
            "spawner2d.Remains": {"after": 0, "age": 0}}),
        bind("city_winch_turns", "city_winch", "spawner2d.Remains.age",
             "transform2d.Rotation.angle", 0, CITY_GATE_OPEN, 0, 540, 1, onto="city_winch"),
        entity("city_winch_small", wx + 150, wy - 110, {
            "tag.Tag": {"tag": "city_winch_small"},
            "sprite2d.Sprite": {"atlas": "gear", "width": 110, "height": 110,
                                "layer": LAYERS["ground"] - 1},
            "transform2d.Rotation": {}}),
        bind("city_winch_small_turns", "city_winch", "spawner2d.Remains.age",
             "transform2d.Rotation.angle", 0, CITY_GATE_OPEN, 0, -1080, 1,
             onto="city_winch_small"),
        # The counterweight: it turns the gear back (its middle is high: a bubble set on the
        # gear does not hold it, and keeps it out).
        entity("city_weight", wx, wy - 500, {"area_effect.AreaEffect": {
            "width": 400, "height": 1300, "layers": ["old"], "field": "spawner2d.Remains.age",
            "rate": -CITY_WEIGHT, "min": 0, "max": 4e9, "shields": SHIELDS}}),
        # The chain from the gear to the gate, along the ceiling.
        entity("city_chain", (wx + CITY_GATE) / 2, 862, {
            "sprite2d.Sprite": {"atlas": "plain", "width": CITY_GATE - wx, "height": 6,
                                "layer": LAYERS["ground"] - 1, "red": 70, "green": 56,
                                "blue": 44}}),
        entity("city_gate", CITY_GATE, gate_y, {
            "tag.Tag": {"tag": "city_gate"},
            "sprite2d.Sprite": {"atlas": "grille", "width": 110, "height": CITY_GATE_H,
                                "layer": LAYERS["ground"] + 1},
            "collision2d.Collider": {"width": 100, "height": CITY_GATE_H, "layer": ["ground"],
                                     "mask": [], "solid": True}}),
        bind("city_gate_rises", "city_winch", "spawner2d.Remains.age", "transform2d.Position.y",
             0, CITY_GATE_OPEN, gate_y, gate_y - CITY_GATE_H + 30, 1, onto="city_gate"),
        # The pendulum's own time runs, a tick a tick, except in a bubble.
        entity("city_clockwork", px, 1200, {"area_effect.AreaEffect": {
            "width": 2000, "height": 900, "layers": ["clockwork"], "field": "rules.Number.value",
            "rate": 60, "min": -1e9, "max": 1e12, "shields": SHIELDS}}),
        entity("city_bob", px, low_y, {
            "tag.Tag": {"tag": "city_bob"},
            "transform2d.Rotation": {},
            "rules.Number": {"value": CITY_PERIOD / 4},
            "collision2d.Collider": {"width": CITY_BOB * 0.8, "height": CITY_BOB * 0.8,
                                     "layer": ["clockwork"], "mask": [], "solid": False},
            # It throws him back if he is in its way.
            "attractor2d.Attractor": {"start_radius": CITY_BOB * 0.85,
                                      "max_radius": CITY_BOB * 0.85, "pull": -SENTINEL_PUSH * 2,
                                      "pulls": ["hero"], "inner": 0}}),
        {"name": "city_bob_swings", "components": {"tween2d.Track": {
            "field": "transform2d.Rotation.angle", "onto": "city_bob",
            "clock": "rules.Number.value", "loop": True, "smooth": True, "keys": 3, "t0": 0,
            "v0": CITY_SWING, "t1": CITY_PERIOD // 2, "v1": -CITY_SWING, "t2": CITY_PERIOD,
            "v2": CITY_SWING}}},
        # Where its angle puts it on its arc (x straight from the angle; y as its square).
        bind("city_bob_x", "city_bob", "transform2d.Rotation.angle", "transform2d.Position.x",
             -CITY_SWING, CITY_SWING, px + reach_x, px - reach_x, 1, onto="city_bob"),
        {"name": "city_bob_y", "components": {"bind.Bind": {
            "source": "transform2d.Rotation.angle", "from": "city_bob",
            "target": "transform2d.Position.y", "onto": "city_bob", "low": 0,
            "high": CITY_SWING, "out_low": low_y, "out_high": high_y, "power": 2,
            "absolute": True}}},
        entity("city_pendulum", px, py, {
            "tag.Tag": {"tag": "city_pendulum"},
            "sprite2d.Sprite": {"atlas": "pendulum", "width": 160 * (CITY_ROD + 80) / 820,
                                "height": CITY_ROD + 80, "pivot_y": 0,
                                "layer": LAYERS["ground"] + 1},
            "transform2d.Rotation": {}}),
        {"name": "city_pendulum_turns", "components": {"bind.Bind": {
            "source": "transform2d.Rotation.angle", "from": "city_bob",
            "target": "transform2d.Rotation.angle", "onto": "city_pendulum", "copy": True}}},
        entity("city_pivot", px, py, {
            "sprite2d.Sprite": {"atlas": "gear", "width": 70, "height": 70,
                                "layer": LAYERS["ground"] + 2}}),
        entity("city_bob_sound", 0, 0, {"sound.Sound": {
            "sound": "swoosh", "action": "city_gears_hint_shows", "volume": 0.6,
            "pitch": 0.5}}),
    ]
    return made


def city_guardian():
    """The guardian (fiche Orange, 3): "un être qui remonte le temps pour effacer ses
    blessures". The great clock of the city turns his time back, always (a stream of blue runs
    from it to him): what the Orange does to him is undone as it is done. In a bubble, nothing
    from outside reaches him, the clock's stream neither: the clock of White + Orange set on
    him, his time runs on, he ages, cracks, and falls to dust."""
    gx, gy = CITY_GUARDIAN
    cx, cy = CITY_CLOCK
    made = room_hint("city_guardian_hint", "city.guardian", (6550, 1100, 500, 500))
    made += [track("city_hall_frames", "camera", "camera2d.Camera.zoom",
                   [(0, ZOOM), (120, ZOOM * 0.72)], start="city_guardian_hint_shows",
                   let_go=True),
             track("city_hall_lets_go", "camera", "camera2d.Camera.zoom",
                   [(0, ZOOM * 0.72), (160, ZOOM)], start="city_guardian_falls", let_go=True)]
    made += [
        entity("city_great_clock", cx, cy, {
            "tag.Tag": {"tag": "city_great_clock"},
            "sprite2d.Sprite": {"atlas": "great_clock", "width": CITY_CLOCK_SIZE,
                                "height": CITY_CLOCK_SIZE, "layer": LAYERS["ground"] - 1},
            "light2d.Light": {"radius": 420, "red": 120, "green": 170, "blue": 255,
                              "intensity": 0.6},
            # It turns his time back.
            "area_effect.AreaEffect": {"width": 2200, "height": 1600, "layers": ["ancient"],
                                       "field": "spawner2d.Remains.age",
                                       "rate": -ORANGE_SPEED * 1.2, "min": 0, "max": 4e9,
                                       "shields": SHIELDS},
            "beam2d.Beam": {"toward": "city_guardian", "range": 0, "atlas": "sunbeam",
                            "thickness": 22, "color": 0x8CC0FFC0, "additive": True,
                            "stops": ["ancient"], "layer": LAYERS["ground"], "flare": 30}}),
        bind("city_stream", "city_great_clock", "area_effect.AreaEffect.touched",
             "beam2d.Beam.range", 0, 1, 0, 3000, 1, onto="city_great_clock"),
        # Its hands run backwards (their own time, by an area_effect): stopped when he falls,
        # rushing forwards when time takes the city again.
        entity("city_clock_runs", cx, cy, {
            "tag.Tag": {"tag": "city_clock_runs"},
            "area_effect.AreaEffect": {"width": 100, "height": 100, "layers": ["clock_hand"],
                                       "field": "rules.Number.value", "rate": -40,
                                       "min": -1e12, "max": 1e12}}),
        on("city_clock_stops", "city_guardian_falls", "city_clock_runs",
           "area_effect.AreaEffect.rate", 0),
        on("city_clock_rushes", "orange_taken", "city_clock_runs",
           "area_effect.AreaEffect.rate", 2400)]
    for name, length, width, turn in (("city_hand_hours", 105, 14, 4320),
                                      ("city_hand_minutes", 155, 9, 360)):
        made += [
            entity(name, cx, cy, {
                "tag.Tag": {"tag": name},
                "sprite2d.Sprite": {"atlas": "plain", "width": width, "height": length,
                                    "pivot_y": 1, "layer": LAYERS["ground"],
                                    "red": 40, "green": 50, "blue": 70},
                "transform2d.Rotation": {},
                "rules.Number": {},
                "collision2d.Collider": {"width": 4, "height": 4, "layer": ["clock_hand"],
                                         "mask": [], "solid": False}}),
            {"name": f"{name}_turns", "components": {"tween2d.Track": {
                "field": "transform2d.Rotation.angle", "onto": name,
                "clock": "rules.Number.value", "loop": True, "smooth": False, "keys": 2,
                "t0": 0, "v0": 0, "t1": turn, "v1": 360}}}]
    made += [
        entity("city_guardian", gx, gy, {
            "tag.Tag": {"tag": "city_guardian"},
            # (Over the clock in its bubble when it is set on him: he is seen to age.)
            "sprite2d.Sprite": {"atlas": "city_guardian", "width": 160, "height": 256,
                                "layer": LAYERS["hero"] + 4},
            "collision2d.Collider": {"width": 120, "height": 200, "layer": ["ancient", "old"],
                                     "mask": [], "solid": False},
            "spawner2d.Remains": {"prefab": "city_guardian_dust", "after": CITY_GUARD_AGE,
                                  "age": 0},
            "attractor2d.Attractor": {"start_radius": CITY_GUARD_REACH,
                                      "max_radius": CITY_GUARD_REACH, "pull": -SENTINEL_PUSH,
                                      "pulls": ["hero"], "inner": 0},
            "light2d.Light": {"radius": 260, "red": 130, "green": 180, "blue": 255,
                              "intensity": 0.7, "flicker": 0.1, "flicker_speed": 2},
            # Its rings of time, flowing in (backwards).
            "particles2d.Emitter": {
                "rate": 14, "lifetime": 1.4, "speed": 0, "pull": 150, "swirl": -120,
                "size": 6, "end_size": 1, "red": 150, "green": 190, "blue": 255,
                "alpha": 200, "fade": True, "additive": True, "unlit": True,
                "layer": LAYERS["hero"] - 1, "area_width": 260, "area_height": 300,
                "max": 40}}),
        bind("city_guardian_ages", "city_guardian", "spawner2d.Remains.age",
             "sprite2d.Sprite.frame", 0, CITY_GUARD_AGE, 0, 3.99, 1, onto="city_guardian"),
        bind("city_guardian_weakens", "city_guardian", "spawner2d.Remains.age",
             "attractor2d.Attractor.pull", 0, CITY_GUARD_AGE, -SENTINEL_PUSH,
             -SENTINEL_PUSH * 0.3, 1, onto="city_guardian"),
        bind("city_guardian_dims", "city_guardian", "spawner2d.Remains.age",
             "light2d.Light.intensity", 0, CITY_GUARD_AGE, 0.7, 0.1, 1, onto="city_guardian"),
        raw_watch("city_guardian_watch", "city_guardian", "spawner2d.Remains.age",
                  "city_guardian_falls", low=CITY_GUARD_AGE * 0.97, once=True),
        track("city_guardian_shakes", "camera", "camera2d.CameraShake.strength",
              [(0, 10), (90, 0)], start="city_guardian_falls"),
        entity("city_guardian_sound", gx, gy, {"sound.Sound": {
            "sound": "earth_1", "action": "city_guardian_falls", "volume": 1.0, "pitch": 0.7}})]
    return made


def city_prefabs():
    """What is left of the guardian: stone and bronze falling as dust."""
    return [{"schema_version": 1, "name": "city_guardian_dust", "components": {
        "lifetime.Lifetime": {"ticks": 160},
        "particles2d.Emitter": {
            "rate": 0, "burst": 260, "lifetime": 2.0, "lifetime_spread": 0.6, "speed": 70,
            "speed_spread": 60, "spread": 360, "gravity_y": 380, "size": 9, "end_size": 3,
            "red": 160, "green": 140, "blue": 120, "alpha": 240, "fade": True,
            "layer": LAYERS["hero"] + 2, "area_width": 120, "area_height": 240, "max": 260}}}]


PREFAB_LIST += city_prefabs()


def frozen_city(intro=True, entry=CITY_ENTRY):
    """The Frozen City (fiche Orange), the structure of the Orange."""
    ground = structure_ground("city", CITY_W, CITY_H, CITY_LOOK, CITY_ROOMS)
    rest = (city_back() + city_threshold() + city_bridge() + city_gears() + city_guardian() +
            structure_falls("city", CITY_FALLS) +
            structure_heart("city", "orange", CITY_HEART, opens="city_guardian_falls"))
    power = orange_power() + [entity("fusion_aim", 0, 0, {
        "tag.Tag": {"tag": "fusion_aim"}, "aim2d.Aim": {"from": "hero", "range": 0}})] + \
        orange_fusions()
    return structure_scene("city", "orange", (CITY_W, CITY_H), entry, (40, 26, 18), ground,
                           power, rest, CITY_FLOOR, intro)


CITY_ACTIONS = [f"city_stone_{index}_set" for index in range(len(CITY_BRIDGE))] + [
                "city_guardian_falls", "city_hint_room_shows", "city_ruins_hint_shows",
                "city_gears_hint_shows", "city_pendulum_hint_shows", "city_guardian_hint_shows"]


# --- The Impossible Object (fiche Violet): rooms in two planes ------------------------------
# (Martin, 17 December 2026: the fusions shown and needed, the powers of before at times.) Four
# rooms, as the fiche has them: the two planes (the Violet alone), the transfer (a portal, White
# and Violet together, takes a block from one plane to the other), the wanderers (drawn through a
# portal into the other plane, left there by breaking it: Black and Violet), the end (the planes
# join). Things too are in one plane or the other (plane_thing): seen through, violet and dim,
# in the other; only a portal takes them across.
IMPOSSIBLE_W, IMPOSSIBLE_H = 8800, 2400
IMPOSSIBLE_FLOOR = 1300
IMPOSSIBLE_ENTRY = (420, 300)
IMPOSSIBLE_ROOMS = [(300, 0, 260, 1300),      # the shaft he falls in by
                    (200, 950, 2950, 350),    # the threshold of the two planes
                    (3150, 450, 2150, 850),   # the hall of the transfer
                    (5300, 900, 2450, 400),   # the corridor of the wanderers
                    (7750, 650, 850, 650)]    # the heart
IMPOSSIBLE_PIT = (4380, 280, 140)  # x, width, depth: in the first plane only, the plate in it
# What only one plane has: (x, y, width, height, fill, plane: 0 the first, 1 the other).
IMPOSSIBLE_PARTS = [(1300, 950, 120, 350, True, 0),     # a wall in the first
                    (1900, 950, 120, 350, True, 1),     # a wall in the other
                    (2350, 1300, 520, 1100, False, 0),  # a chasm in the first
                    (IMPOSSIBLE_PIT[0], IMPOSSIBLE_FLOOR, IMPOSSIBLE_PIT[1],
                     IMPOSSIBLE_PIT[2], False, 0),       # the pit of the plate, in the first
                    (6050, 900, 120, 400, True, 1)]     # the corridor walled in the other
IMPOSSIBLE_HEART = (8250, IMPOSSIBLE_FLOOR - 140)
IMPOSSIBLE_FALLS = [(2610, 2300, 520, 160, (2200, IMPOSSIBLE_FLOOR - HERO_H / 2 - 2))]
IMPOSSIBLE_BLOCK = (3750, 100)     # the block, x and side: in the other plane, on the floor
IMPOSSIBLE_GATE = (5150, 400)      # the gate, x and height: in both planes
IMPOSSIBLE_WANDERERS = [(6450, 1150, 3.1), (6750, 1070, 3.7), (7050, 1160, 4.3)]  # x, y, sway
IMPOSSIBLE_WAKE = 5450             # they come once he is this far
WANDER_REACH = 210                 # how far they push him back
GHOST_TINT = (175, 130, 255)       # what is in the other plane, seen through


def tumbling_blocks_picture():
    """The walls of the Impossible Object: cubes seen from above that are also seen from below
    (tumbling blocks), dark violet stone, their edges a thin violet light, a few faces aglow.
    It repeats side by side and one above the other."""
    side = 48
    w_cell = side * math.sqrt(3)
    width, height = int(round(w_cell * 6)), side * 3 * 4
    scale = 2
    picture = Image.new("RGB", (width * scale, height * scale), (0, 0, 0))
    draw = ImageDraw.Draw(picture)
    glow = Image.new("L", picture.size, 0)
    glow_draw = ImageDraw.Draw(glow)
    rng = np.random.default_rng(777)
    rows = int(height / (1.5 * side)) + 3
    columns = 9
    for row in range(-1, rows):
        for column in range(-2, columns):
            cx = (column * w_cell + (row % 2) * w_cell / 2) * scale
            cy = row * 1.5 * side * scale
            s, hw = side * scale, w_cell * scale / 2
            top = [(cx, cy - s), (cx + hw, cy - s / 2), (cx, cy), (cx - hw, cy - s / 2)]
            left = [(cx - hw, cy - s / 2), (cx, cy), (cx, cy + s), (cx - hw, cy + s / 2)]
            right = [(cx, cy), (cx + hw, cy - s / 2), (cx + hw, cy + s / 2), (cx, cy + s)]
            shade = rng.uniform(0.85, 1.15)
            for face, colour in ((top, (52, 34, 76)), (left, (32, 20, 50)),
                                 (right, (20, 13, 34))):
                draw.polygon(face, fill=tuple(int(c * shade) for c in colour))
                draw.line(face + [face[0]], fill=(96, 64, 150), width=2)
                glow_draw.line(face + [face[0]], fill=110, width=3)
            if rng.uniform() < 0.07:
                glow_draw.polygon(top if rng.uniform() < 0.5 else left, fill=90)
    rgb = np.asarray(picture, dtype=np.float64)
    light = blur(np.asarray(glow, dtype=np.float64) / 255.0, 6 * scale)
    grain = noise(width * scale, height * scale, 4040, ((64, 1.0), (16, 0.5), (4, 0.3)))
    rgb = rgb * (0.8 + 0.4 * grain[..., None]) + light[..., None] * np.array([120, 70, 210])
    return shrink(np.clip(rgb, 0, 255), np.ones((height * scale, width * scale)), width, height)


def impossible_block_picture():
    """The block of the transfer: a cube of violet crystal and stone, its three faces seen at
    once, a rune of two diamonds on its top, its edges glowing."""
    n = 256
    picture = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    cx, cy, s = n / 2, n / 2 + 6, n * 0.46
    hw = s * math.sqrt(3) / 2
    top = [(cx, cy - s), (cx + hw, cy - s / 2), (cx, cy), (cx - hw, cy - s / 2)]
    left = [(cx - hw, cy - s / 2), (cx, cy), (cx, cy + s), (cx - hw, cy + s / 2)]
    right = [(cx, cy), (cx + hw, cy - s / 2), (cx + hw, cy + s / 2), (cx, cy + s)]
    for face, colour in ((top, (150, 110, 215)), (left, (96, 62, 150)),
                         (right, (62, 38, 104))):
        draw.polygon(face, fill=colour + (255,))
    for face in (top, left, right):
        draw.line(face + [face[0]], fill=(225, 200, 255, 255), width=5)
    rune = [(cx, cy - s * 0.82), (cx + hw * 0.34, cy - s * 0.5), (cx, cy - s * 0.18),
            (cx - hw * 0.34, cy - s * 0.5)]
    draw.polygon(rune, outline=(245, 230, 255, 255), width=4)
    small = [(x + (x - cx) * -0.45, y + (y - (cy - s * 0.5)) * -0.45) for x, y in rune]
    draw.polygon(small, outline=(245, 230, 255, 255), width=3)
    rgba = np.asarray(picture, dtype=np.float64)
    grain = noise(n, n, 5151, ((32, 1.0), (8, 0.5)))
    rgb = rgba[..., :3] * (0.82 + 0.3 * grain[..., None])
    return shrink(rgb, rgba[..., 3] / 255.0, 128, 128)


def impossible_plate_picture():
    """The plate at the bottom of the pit: a slab of dark stone, two diamonds cut in it; the
    second frame lit, the cuts glowing violet, as something lies on it."""
    w, h = 220, 48
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    slab = ((np.abs(x - w / 2) < w / 2 - 4) & (y > 10)).astype(np.float64)
    cuts = np.zeros((h, w))
    for middle in (w * 0.33, w * 0.67):
        d = np.abs(x - middle) / 30 + np.abs(y - 28) / 12
        cuts = np.maximum(cuts, np.exp(-((d - 1) / 0.12) ** 2))
    grain = noise(w, h, 6262, ((16, 1.0), (4, 0.5)))
    shade = 0.6 + 0.4 * (1 - y / h) + 0.2 * grain
    frames = []
    for lit in (0, 1):
        rgb = np.dstack([60 * shade + (40 + 200 * lit) * cuts, 48 * shade + (30 + 140 * lit) * cuts,
                         70 * shade + (60 + 195 * lit) * cuts])
        frames.append(to_image(np.clip(rgb, 0, 255), slab))
    return sheet_of(frames, 2, w, h)


def wanderer_picture():
    """A wanderer between the planes: two diamonds of pale light that turn through one another
    (the motif of the Violet), a bright core, two pale eyes. Four frames as they turn."""
    w, h = 128, 160
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    nx, ny = (x - w / 2) / (w / 2), (y - h / 2) / (h / 2)
    frames = []
    for step in range(4):
        turn = step * math.pi / 8
        shapes = np.zeros((h, w))
        for sign in (1, -1):
            a = sign * turn
            rx = nx * math.cos(a) - ny * math.sin(a)
            ry = nx * math.sin(a) + ny * math.cos(a)
            d = np.abs(rx) / 0.62 + np.abs(ry) / 0.88
            shapes = np.maximum(shapes, np.exp(-((d - 1) / 0.07) ** 2))
            shapes = np.maximum(shapes, 0.35 * np.clip(1 - d, 0, 1))
        core = np.exp(-(nx ** 2 + ny ** 2) / 0.05)
        eyes = np.exp(-(((np.abs(nx) - 0.13) / 0.05) ** 2 + ((ny + 0.12) / 0.035) ** 2))
        alpha = np.clip(shapes + core * 0.9, 0, 1) * (1 - eyes * 0.0)
        rgb = np.dstack([190 + 60 * core, 160 + 80 * core, 255 + 0 * core])
        rgb = rgb * (1 - eyes[..., None]) + np.array([20, 10, 40]) * eyes[..., None]
        frames.append(to_image(np.clip(rgb, 0, 255), np.clip(alpha + eyes, 0, 1)))
    return sheet_of(frames, 4, w, h)


def linked_diamonds_picture():
    """The motif of the Violet, great, behind the rooms: two diamonds of light linked one in the
    other, each passing over and under the other in turn."""
    n = 512
    y, x = np.mgrid[0:n, 0:n].astype(np.float64)
    nx, ny = (x - n / 2) / (n / 2), (y - n / 2) / (n / 2)
    first = np.abs(nx + 0.24) / 0.5 + np.abs(ny) / 0.85
    second = np.abs(nx - 0.24) / 0.5 + np.abs(ny) / 0.85
    line_a = np.exp(-((first - 1) / 0.025) ** 2)
    line_b = np.exp(-((second - 1) / 0.025) ** 2)
    # Over and under: the first is over the second in the top half, under it below.
    over_a = ny < 0
    cut_b = np.exp(-((first - 1) / 0.06) ** 2) * over_a
    cut_a = np.exp(-((second - 1) / 0.06) ** 2) * (~over_a)
    a = np.clip(line_a * (1 - cut_a), 0, 1)
    b = np.clip(line_b * (1 - cut_b), 0, 1)
    lines = np.maximum(a, b)
    halo = blur(lines, 10)
    alpha = np.clip(lines + halo * 1.4, 0, 1)
    rgb = np.dstack([200 + 55 * lines, 160 + 60 * lines, 255 + 0 * lines])
    return to_image(rgb, alpha)


def plane_thing(name, home, physics=(), looks=()):
    """Something that is in one of the two planes (fiche Violet): home 0 the first, 1 the other.
    Where it is is counted from the plane he is in: in his, it is solid and seen as it is; in
    the other, a ghost nothing of his plane touches, seen through, dim and violet. Only a portal
    takes it across: its action {name}_crosses (raised by a Watch of its own, or of what senses
    for it) turns its plane round. physics: (field of it, in his plane, in the other) set at
    once; looks: the same, eased as he crosses (so are the planes' grounds); a fourth value,
    when given, is the one it takes as the planes join, at the end."""
    side, rel, look = f"{name}_side", f"{name}_rel", f"{name}_look"
    made = [
        # (home + the plane he is in + its own crossings): odd, the other plane. Its crossings
        # are added to the bounds of the Bind, the plane is its source, the parity is the next.
        entity(side, 0, 0, {"tag.Tag": {"tag": side}, "rules.Number": {"value": home},
                            "bind.Bind": {"source": "rules.Number.value", "from": "plane",
                                          "target": "rules.Number.value", "low": 0, "high": 1,
                                          "out_low": home, "out_high": home + 1}}),
        entity(rel, 0, 0, {"tag.Tag": {"tag": rel}, "rules.Number": {"value": home},
                           "bind.Bind": {"source": "rules.Number.value", "from": side,
                                         "target": "rules.Number.value", "low": 0, "high": 1,
                                         "out_low": 0, "out_high": 1, "mask": 1}}),
        on(f"{name}_crosses_low", f"{name}_crosses", side, "bind.Bind.out_low", 1, add=True),
        on(f"{name}_crosses_high", f"{name}_crosses", side, "bind.Bind.out_high", 1, add=True),
        entity(look, 0, 0, {"tag.Tag": {"tag": look}, "rules.Number": {"value": home},
                            "tween2d.Settle": {"field": "rules.Number.value", "toward": home,
                                               "rate": 0.12}}),
        bind(f"{look}_eases", rel, "rules.Number.value", "tween2d.Settle.toward", 0, 1, 0, 1, 1,
             onto=look)]
    for index, (target, here, there) in enumerate(physics):
        made.append(bind(f"{name}_is_{index}", rel, "rules.Number.value", target, 0, 1, here,
                         there, 1, onto=name))
    for index, (target, here, there, *end) in enumerate(looks):
        made.append(bind(f"{name}_looks_{index}", look, "rules.Number.value", target, 0, 1,
                         here, there, 1, onto=name))
        if end:
            made[-1]["components"]["tag.Tag"] = {"tag": f"{name}_looks_{index}"}
            for bound, start in (("out_low", here), ("out_high", there)):
                made.append(track(f"{name}_looks_{index}_{bound}_joins",
                                  f"{name}_looks_{index}", f"bind.Bind.{bound}",
                                  [(0, start), (150, end[0])], start="violet_taken",
                                  let_go=True))
    return made


def ghost_looks(colour=(255, 255, 255), alpha=255, ghost_alpha=110, end_alpha=None,
                layer=None, ghost_layer=None):
    """The looks of a thing of a plane: as it is in his; through, violet and dim, in the other."""
    end = () if end_alpha is None else (end_alpha,)
    looks = [("sprite2d.Sprite.alpha", alpha, ghost_alpha, *end)]
    for channel, value, ghost in zip(("red", "green", "blue"), colour, GHOST_TINT):
        looks.append((f"sprite2d.Sprite.{channel}", value, ghost * value / 255,
                      *((value,) if end else ())))
    if layer is not None:
        looks.append(("sprite2d.Sprite.layer", layer, ghost_layer))
    return looks


def impossible_ground():
    """Its two planes: the same rooms in both, but each has walls and chasms the other has not
    (fiche Violet, 1): he crosses from one to the other to go round them."""
    look = {"lip": 6, "grain": 0.1}
    first = structure_ground("impossible", IMPOSSIBLE_W, IMPOSSIBLE_H, look, IMPOSSIBLE_ROOMS)
    for item in first:  # (its rooms are in both planes)
        if item["name"].startswith("impossible_room_"):
            item["components"]["terrain2d.Shape"]["layers"] = ["ground", "ghost"]
    first[0]["components"]["tag.Tag"] = {"tag": "impossible_ground"}
    first[0]["components"]["terrain2d.Look"].update(PLANE_LOOK)
    other = structure_ground("impossible_other", IMPOSSIBLE_W, IMPOSSIBLE_H, look,
                             IMPOSSIBLE_ROOMS, layers=["ghost"])
    other[0]["components"]["tag.Tag"] = {"tag": "impossible_other"}
    other[0]["components"]["terrain2d.Look"].update(GHOST_LOOK)
    other[0]["components"]["terrain2d.Look"]["layer"] = LAYERS["near"] + 10
    made = first[:1] + other[:1] + first[1:]
    for index, (x, y, w, h, fill, plane) in enumerate(IMPOSSIBLE_PARTS):
        part = shape(f"impossible_part_{index}", x + w / 2, y + h / 2, w, h, fill, hard=fill)
        part["components"]["terrain2d.Shape"]["layers"] = ["ground" if plane == 0 else "ghost"]
        made.append(part)
    return made


def impossible_back():
    """Behind the rooms, its walls: tumbling blocks of violet stone, never still to the eye, and
    great linked diamonds of light, the motif of the Violet, that breathe."""
    made = []
    tile_w, tile_h = 998, 1152
    for column in range(IMPOSSIBLE_W // tile_w + 1):
        for row in range(2):
            made.append(entity(f"impossible_wall_{column}_{row}", column * tile_w + tile_w / 2,
                               row * tile_h + tile_h / 2 - 60, {"sprite2d.Sprite": {
                                   "atlas": "tumbling_blocks", "width": tile_w + 2,
                                   "height": tile_h + 2, "layer": LAYERS["near"] - 4}}))
    for index, (x, y, size) in enumerate(((1100, 760, 900), (3900, 640, 1200),
                                          (6400, 700, 1000), (8200, 600, 1100))):
        name = f"impossible_diamonds_{index}"
        made += [entity(name, x, y, {"tag.Tag": {"tag": name}, "sprite2d.Sprite": {
                     "atlas": "linked_diamonds", "width": size, "height": size,
                     "layer": LAYERS["near"] - 2, "additive": True, "unlit": True,
                     "alpha": 60, "red": VIOLET[0], "green": VIOLET[1], "blue": VIOLET[2]}}),
                 track(f"{name}_breathes", name, "sprite2d.Sprite.alpha",
                       [(0, 40), (150 + 40 * index, 95), (300 + 80 * index, 40)], loop=True)]
    return made + [entity("impossible_glow", 4400, 1000, {"light2d.Light": {
        "radius": 4800, "red": VIOLET[0], "green": VIOLET[1], "blue": VIOLET[2],
        "intensity": 0.28}})]


def impossible_crossing():
    """Each change of plane, a ring of violet goes out from him, the planes trade their places
    as it passes (they ease: plane_look), and a reversed echo sounds."""
    ring = "plane_ripple"
    made = [entity("plane_look", 0, 0, {"tag.Tag": {"tag": "plane_look"}, "rules.Number": {},
                                        "tween2d.Settle": {"field": "rules.Number.value",
                                                           "toward": 0, "rate": 0.1}}),
            bind("plane_look_eases", "plane", "rules.Number.value", "tween2d.Settle.toward",
                 0, 1, 0, 1, 1, onto="plane_look"),
            entity(ring, 0, 0, {"tag.Tag": {"tag": ring},
                                "follow2d.Follow": {"target": "hero", "stiffness": 1},
                                "sprite2d.Sprite": {"atlas": "colour_ring", "width": 0,
                                                    "height": 0, "layer": LAYERS["hero"] + 4,
                                                    "additive": True, "unlit": True,
                                                    "alpha": 0, "red": VIOLET[0],
                                                    "green": VIOLET[1], "blue": VIOLET[2]}})]
    for action in ("violet_crosses", "portal_crosses"):
        for field in ("width", "height"):
            made.append(track(f"{ring}_{action}_{field}", ring, f"sprite2d.Sprite.{field}",
                              [(0, 40), (40, 1400)], start=action, let_go=True))
        made.append(track(f"{ring}_{action}_alpha", ring, "sprite2d.Sprite.alpha",
                          [(0, 230), (40, 0)], start=action, let_go=True))
    return made


def impossible_threshold():
    return room_hint("impossible_hint_room", "impossible.hint", (700, 950, 300, 350))


def impossible_transfer(placed=False):
    """The transfer (fiche Violet, 2). In the hall, a gate in both planes; before it, in the first
    plane only, a pit, a plate at its bottom: what lies on it holds the gate up. The block that
    weighs on it is in the other plane, on its floor, over the pit there is not. He pushes it
    there; a portal (White and Violet) opened in its way takes it into the first plane: it falls
    into the pit, onto the plate. (placed: it is there already, for the tests.)"""
    bx, side = IMPOSSIBLE_BLOCK
    px, pw, pd = IMPOSSIBLE_PIT
    gx, gh = IMPOSSIBLE_GATE
    floor = IMPOSSIBLE_FLOOR
    home = 0 if placed else 1
    at = (px + pw / 2, floor + pd - side / 2) if placed else (bx, floor - side / 2)
    ground, ghost = layer_bit("ground"), layer_bit("ghost")
    made = room_hint("impossible_transfer_hint", "impossible.transfer", (3250, 900, 300, 400))
    made += [
        entity("imp_block", *at, {
            "tag.Tag": {"tag": "imp_block"},
            "transform2d.Velocity": {},
            "sprite2d.Sprite": {"atlas": "impossible_block", "width": side * 1.12,
                                "height": side * 1.12, "layer": LAYERS["ground"] + 2},
            "collision2d.Collider": {"width": side, "height": side,
                                     "layer": ["ground" if home == 0 else "ghost"],
                                     "mask": ["ground" if home == 0 else "ghost"],
                                     "solid": True},
            "collision2d.Body": {}, "collision2d.Blocked": {},
            "collision2d.Pushable": {"speed": 150},
            # (Heavy: through a portal it drops at once, under his feet before he follows it.)
            "gravity2d.Gravity": {"y": 3600, "terminal_speed": 1400},
            "light2d.Light": {"radius": 160, "red": VIOLET[0], "green": VIOLET[1],
                              "blue": VIOLET[2], "intensity": 0.5}}),
        # What feels the portal for it: small, ahead of its middle (it crosses as that does).
        entity("imp_block_sense", *at, {
            "tag.Tag": {"tag": "imp_block_sense"},
            "follow2d.Follow": {"target": "imp_block", "stiffness": 1, "offset_x": side * 0.3},
            "collision2d.Collider": {"width": 20, "height": 20, "layer": [],
                                     "mask": ["portal"]},
            "collision2d.Contacts": {},
            "rules.Watch": {"own": True, "field": "collision2d.Contacts.count", "min": 1,
                            "action": "imp_block_crosses"}}),
        entity("imp_block_sound", 0, 0, {"sound.Sound": {"sound": "swoosh",
                                                         "action": "imp_block_crosses",
                                                         "volume": 0.8, "pitch": 1.1}})]
    made += plane_thing("imp_block", home,
                        physics=[("collision2d.Collider.layer", ground, ghost),
                                 ("collision2d.Collider.mask", ground, ghost),
                                 ("light2d.Light.intensity", 0.5, 0.15)],
                        # (In front of the ground in both: seen through it, a ghost, from the
                        # other plane, so that he sees where it fell.)
                        looks=ghost_looks(ghost_alpha=130, end_alpha=255))
    plate_y = floor + pd - 14
    made += [
        entity("imp_plate", px + pw / 2, plate_y, {
            "tag.Tag": {"tag": "imp_plate"},
            "sprite2d.Sprite": {"atlas": "impossible_plate", "width": pw - 20, "height": 44,
                                "layer": LAYERS["ground"] + 1},
            "collision2d.Collider": {"width": pw - 40, "height": 30, "layer": [],
                                     "mask": ["ground"]},
            "collision2d.Contacts": {},
            "light2d.Light": {"radius": 0, "red": VIOLET[0], "green": VIOLET[1],
                              "blue": VIOLET[2], "intensity": 0.9}}),
        bind("imp_plate_lit", "imp_plate", "collision2d.Contacts.count",
             "sprite2d.Sprite.frame", 0, 1, 0, 1, 1, onto="imp_plate"),
        bind("imp_plate_glows", "imp_plate", "collision2d.Contacts.count",
             "light2d.Light.radius", 0, 1, 0, 300, 1, onto="imp_plate"),
        entity("imp_plate_sound", 0, 0, {"sound.Sound": {"sound": "earth_1",
                                                         "action": "imp_plate_pressed",
                                                         "volume": 0.7, "pitch": 0.8}}),
        raw_watch("imp_plate_watch", "imp_plate", "collision2d.Contacts.count",
                  "imp_plate_pressed", low=1)]
    made += plane_thing("imp_plate", 0, physics=[("collision2d.Collider.mask", ground, ghost)],
                        looks=ghost_looks(ghost_alpha=90, end_alpha=255))
    gate_y = floor - gh / 2
    made += [
        entity("imp_gate", gx, gate_y, {
            "tag.Tag": {"tag": "imp_gate"},
            "sprite2d.Sprite": {"atlas": "grille", "width": 110, "height": gh,
                                "layer": LAYERS["ground"] + 1, "red": 200, "green": 170,
                                "blue": 255},
            "collision2d.Collider": {"width": 100, "height": gh, "layer": ["ground"],
                                     "mask": [], "solid": True}}),
        # (It rises as the plate is weighed on, eased; it falls again if the weight goes.)
        entity("imp_gate_open", 0, 0, {"tag.Tag": {"tag": "imp_gate_open"},
                                       "rules.Number": {"value": 1 if placed else 0},
                                       "tween2d.Settle": {"field": "rules.Number.value",
                                                          "toward": 0, "rate": 0.04}}),
        bind("imp_gate_wants", "imp_plate", "collision2d.Contacts.count",
             "tween2d.Settle.toward", 0, 1, 0, 1, 1, onto="imp_gate_open"),
        bind("imp_gate_rises", "imp_gate_open", "rules.Number.value", "transform2d.Position.y",
             0, 1, gate_y, gate_y - gh + 40, 1, onto="imp_gate"),
        entity("imp_gate_sound", 0, 0, {"sound.Sound": {"sound": "earth_1",
                                                        "action": "imp_plate_pressed",
                                                        "volume": 0.5, "pitch": 0.6}})]
    return made


def impossible_wanderers():
    """The wanderers (fiche Violet, 3): beings of the planes in the corridor, in the first plane;
    in the other, a wall. They come to him once he is near and push him back. They follow the
    living, even from the other plane, and go through portals as he does: a portal opened
    behind him, he goes into the other plane, they come after him through it; the portal broken
    (Black and Violet), he crosses back alone with the Violet, and they stay there, ghosts."""
    made = room_hint("impossible_wanderers_hint", "impossible.wanderers",
                     (5350, 900, 300, 400))
    made.append(raw_watch("wanderers_wake_watch", "hero", "transform2d.Position.x",
                          "wanderers_wake", low=IMPOSSIBLE_WAKE, once=True))
    for index, (x, y, sway) in enumerate(IMPOSSIBLE_WANDERERS):
        name = f"wanderer_{index}"
        made += [
            entity(name, x, y, {
                "tag.Tag": {"tag": name},
                "sprite2d.Sprite": {"atlas": "wanderer", "width": 96, "height": 120,
                                    "layer": LAYERS["hero"] + 2, "additive": True,
                                    "unlit": True},
                "follow2d.Follow": {"target": "hero", "stiffness": 0, "offset_y": -30,
                                    "wave_x": 30, "wave_y": 24, "wave_period": sway},
                "collision2d.Collider": {"width": 50, "height": 70, "layer": [],
                                         "mask": ["portal"]},
                "collision2d.Contacts": {},
                "rules.Watch": {"own": True, "field": "collision2d.Contacts.count", "min": 1,
                                "action": f"{name}_crosses"},
                "attractor2d.Attractor": {"start_radius": WANDER_REACH,
                                          "max_radius": WANDER_REACH, "pull": -SENTINEL_PUSH,
                                          "pulls": ["hero"], "inner": 0},
                "light2d.Light": {"radius": 220, "red": 200, "green": 160, "blue": 255,
                                  "intensity": 0.6, "flicker": 0.15, "flicker_speed": 3},
                "particles2d.Emitter": {
                    "rate": 10, "lifetime": 1.2, "speed": 20, "speed_spread": 15,
                    "spread": 360, "size": 5, "end_size": 1, "red": 210, "green": 180,
                    "blue": 255, "alpha": 180, "fade": True, "additive": True, "unlit": True,
                    "layer": LAYERS["hero"] + 1, "area_width": 60, "area_height": 80,
                    "max": 24}}),
            track(f"{name}_shimmers", name, "sprite2d.Sprite.frame",
                  [(0, 0), (24 + 4 * index, 3.99)], loop=True, smooth=False),
            on(f"{name}_wakes", "wanderers_wake", name, "follow2d.Follow.stiffness", 0.014),
            entity(f"{name}_sound", 0, 0, {"sound.Sound": {"sound": "swoosh",
                                                           "action": f"{name}_crosses",
                                                           "volume": 0.6,
                                                           "pitch": 0.5 + 0.1 * index}})]
        made += plane_thing(name, 0,
                            physics=[("attractor2d.Attractor.pull", -SENTINEL_PUSH, 0),
                                     ("light2d.Light.intensity", 0.6, 0.12)],
                            looks=ghost_looks(ghost_alpha=70, end_alpha=0))
    return made


def impossible_power():
    """The Violet in its structure: each use takes him to the other plane, back and forth (the
    structure is the fragment's own: it lets him come back), and so does each portal he goes
    into: the plane is the parity of both, counted together. Its fusions are lent: the portal
    (White and Violet), and its breaking (Black and Violet)."""
    made = [item for item in violet_power() if item["name"] != "violet_into_other"]
    for item in made:
        if item["name"] == "violet_shift":
            item["components"].pop("rules.Watch")
    fusions = [item for item in violet_fusions()
               if item["name"] not in ("portal_turns_plane", "plane_turns_round")]
    for item in fusions:
        if item["name"] == "portal":
            item["components"]["collision2d.Collider"]["layer"] = ["portal"]
    return made + fusions + [
        entity("fusion_aim", 0, 0, {"tag.Tag": {"tag": "fusion_aim"},
                                    "aim2d.Aim": {"from": "hero", "range": 0}}),
        entity("crossings", 0, 0, {"tag.Tag": {"tag": "crossings"}, "rules.Number": {}}),
        {"name": "crossings_counted", "components": {"bind.Bind": {
            "source": "loadout.Ability.uses", "from": "violet_shift",
            "target": "rules.Number.value", "onto": "crossings", "copy": True}}},
        # (The portals he went into add to its bounds: see plane_thing.)
        entity("plane_raw", 0, 0, {"tag.Tag": {"tag": "plane_raw"}, "rules.Number": {},
                                   "bind.Bind": {"source": "rules.Number.value",
                                                 "from": "crossings",
                                                 "target": "rules.Number.value", "low": 0,
                                                 "high": 1, "out_low": 0, "out_high": 1,
                                                 "mask": 1}}),
        on("portal_turns_plane_low", "portal_crosses", "plane_raw", "bind.Bind.out_low", 1,
           add=True),
        on("portal_turns_plane_high", "portal_crosses", "plane_raw", "bind.Bind.out_high", 1,
           add=True),
        entity("plane_follows", 0, 0, {"tag.Tag": {"tag": "plane_follows"}, "bind.Bind": {
            "source": "rules.Number.value", "from": "plane_raw", "target": "rules.Number.value",
            "onto": "plane", "low": 0, "high": 1, "out_low": 0, "out_high": 1, "mask": 1}}),
        # The planes joined, he is in the first for good.
        on("planes_join_first", "violet_taken", "plane_follows", "bind.Bind.out_high", 0),
        raw_watch("plane_other_watch", "plane", "rules.Number.value", "violet_crosses", low=1,
                  high=1),
        raw_watch("plane_first_watch", "plane", "rules.Number.value", "violet_crosses", low=0,
                  high=0)]


def impossible_end():
    """The planes join (fiche Violet, 4): the other plane comes into the first (its ground, its
    things take the looks of his), violet rings, the camera thrown; the wanderers fade."""
    return [
        track("impossible_joins_shakes", "camera", "camera2d.CameraShake.strength",
              [(0, 0), (60, 16), (240, 0)], start="violet_taken"),
        track("impossible_joins_flash", "violet_flash", "sprite2d.Sprite.alpha",
              [(0, 0), (60, 220), (140, 0)], start="violet_taken"),
        entity("impossible_rings", *IMPOSSIBLE_HEART, {"tag.Tag": {"tag": "impossible_rings"},
                                                       "particles2d.Emitter": {
            "rate": 0, "lifetime": 1.6, "speed": 520, "speed_spread": 40, "spread": 360,
            "size": 10, "end_size": 2, "red": VIOLET[0], "green": VIOLET[1],
            "blue": VIOLET[2], "alpha": 230, "fade": True, "additive": True, "unlit": True,
            "layer": LAYERS["hero"] + 4, "max": 400}}),
        on("impossible_rings_go", "violet_taken", "impossible_rings", "particles2d.Emitter.rate",
           240),
        track("impossible_rings_stop", "impossible_rings", "particles2d.Emitter.rate",
              [(0, 240), (120, 240), (121, 0)], start="violet_taken", smooth=False)]


def impossible(intro=True, entry=IMPOSSIBLE_ENTRY, placed=False):
    """The Impossible Object (fiche Violet), the structure of the Violet: a shape that has no
    meaning in two dimensions; its rooms are in two planes."""
    # (The grounds trade their layers after the plane is set, in the same tick as the things of
    # the planes do: a thing never meets for a tick the ground of the plane it has just left.)
    rest = (two_planes("impossible_ground", "impossible_other", shown="plane_look",
                       joins="violet_taken") +
            impossible_back() + impossible_crossing() + impossible_threshold() +
            impossible_transfer(placed) + impossible_wanderers() +
            structure_falls("impossible", IMPOSSIBLE_FALLS) + impossible_end() +
            structure_heart("impossible", "violet", IMPOSSIBLE_HEART))
    return structure_scene("impossible", "violet", (IMPOSSIBLE_W, IMPOSSIBLE_H), entry,
                           (20, 12, 30), impossible_ground(), impossible_power(), rest,
                           IMPOSSIBLE_FLOOR, intro)


IMPOSSIBLE_ACTIONS = (["imp_block_crosses", "imp_plate_crosses", "imp_plate_pressed", "wanderers_wake",
                       "impossible_hint_room_shows", "impossible_transfer_hint_shows",
                       "impossible_wanderers_hint_shows"] +
                      [f"wanderer_{index}_crosses" for index in range(len(IMPOSSIBLE_WANDERERS))])


# --- The Web (fiche Rose): filaments of light, the cosmic web -------------------------------
# Islands in the void, the Web behind: knots of light linked by filaments. Five rooms, each a
# gesture of the Pink (Martin, 17 December 2026: its fusions shown, then needed; a power of
# before, the Blue, comes back):
#   1. the filaments: the Pink links the two knots of a chasm, a bridge of light; one link at
#      a time, but a bridge stays (the second chasm has a knot in its middle);
#   2. the grapple (Black + Pink): a cliff too high to jump, a knot of light above it;
#   3. the counterweight (fiche, 2): a warden over a chasm keeps him off its bridge; linked to
#      a heavy stone pushed into a hole, it is dragged down into the void;
#   4. the wind (White + Pink): a vent of resonance blows him back; the link takes it for him;
#   5. the network (fiche, 3): knots in the dark of a dome; the Blue with the Pink shows the
#      way to them, the Pink links each to him: their filaments all come to him, and the heart
#      opens.
WEB_W, WEB_H = 10000, 2600
WEB_FLOOR = 1300  # the islands, in the void
WEB_HIGH = 940  # above the cliff: the warden, the wind
WEB_DEEP = 1900  # the floor of the dome of the network
WEB_ENTRY = (420, 300)
WEB_LOOK = {"red": 18, "green": 10, "blue": 22, "top_red": 230, "top_green": 140,
            "top_blue": 200, "lip": 6, "grain": 0.1}
WEB_CHASMS = [(1300, 1600), (2400, 3100)]  # under the islands: the void
WEB_MIDDLE = 2760  # a knot in the middle of the second chasm (too wide for one link)
WEB_CLIFF = 4300  # the cliff: from WEB_FLOOR up to WEB_HIGH
WEB_HOLE = (5040, 120)  # a hole into the void, before the warden's chasm (x, width)
WEB_GAP = (5300, 5680)  # the chasm the warden keeps
WEB_DROP = (7240, 7400)  # where he drops into the dome
WEB_DOME = (7000, 9800)
# The bridges: (knot a x, knot b x, y); each its own length (the way the Web knows which one
# a link makes).
WEB_BRIDGES = [(1280, 1620, WEB_FLOOR), (2380, WEB_MIDDLE, WEB_FLOOR),
               (WEB_MIDDLE, 3120, WEB_FLOOR), (5280, 5700, WEB_HIGH)]
WEB_ANCHOR = (4240, 900)  # the knot the grapple holds, above the cliff's edge
WEB_GRAPPLE = 800  # how far the grapple reaches in the Web
WEB_STONE = (4900, WEB_HIGH - 50)
WEB_WARDEN = (5480, WEB_HIGH - 110)
WEB_WARDEN_REACH = 300
WEB_VENT = (7380, WEB_HIGH - 120)
WEB_WIND = 9000  # the vent pushes him back this hard at its mouth ...
WEB_WIND_REACH = 1000  # ... within this far
WEB_NET = [(7600, 1600), (8050, 1530), (8500, 1680), (8950, 1560), (9380, 1640)]
WEB_HEART = (9550, WEB_DEEP - 140)
WEB_LINK_RANGE = 700  # how far the Pink reaches in the Web


def web_ground():
    rooms = [(300, 0, 260, 1300), (200, 500, WEB_CLIFF - 200, WEB_FLOOR - 500)]
    rooms += [(a, WEB_FLOOR, b - a, WEB_H - WEB_FLOOR) for a, b in WEB_CHASMS]
    rooms += [(WEB_CLIFF, 150, WEB_DROP[1] - WEB_CLIFF, WEB_HIGH - 150),
              (WEB_HOLE[0], WEB_HIGH, WEB_HOLE[1], WEB_H - WEB_HIGH),
              (WEB_GAP[0], WEB_HIGH, WEB_GAP[1] - WEB_GAP[0], WEB_H - WEB_HIGH),
              (WEB_DROP[0], WEB_HIGH, WEB_DROP[1] - WEB_DROP[0], 1110 - WEB_HIGH),
              (WEB_DOME[0], 1100, WEB_DOME[1] - WEB_DOME[0], WEB_DEEP - 1100)]
    return structure_ground("web", WEB_W, WEB_H, WEB_LOOK, rooms)  # (no wall: the Web behind)


def web_filament(name, a, b, alpha=60, thickness=5, layer=None):
    """A filament of light drawn between two points (a still picture)."""
    (x1, y1), (x2, y2) = a, b
    return entity(name, (x1 + x2) / 2, (y1 + y2) / 2, {
        "tag.Tag": {"tag": name},
        "sprite2d.Sprite": {"atlas": "filament", "width": math.hypot(x2 - x1, y2 - y1),
                            "height": thickness,
                            "layer": LAYERS["far"] + 5 if layer is None else layer,
                            "unlit": True, "additive": True, "alpha": alpha,
                            "red": PINK[0], "green": PINK[1], "blue": PINK[2]},
        "transform2d.Rotation": {"angle": math.degrees(math.atan2(y2 - y1, x2 - x1))}})


def web_back():
    """The Web itself, behind: knots of light linked by filaments, as the universe at its
    largest scale. They brighten at the end (the network, fiche Rose 3-4)."""
    rng = np.random.default_rng(41)
    knots = [(float(rng.uniform(100, WEB_W - 100)), float(rng.uniform(100, WEB_H - 300)))
             for _ in range(70)]
    made = []
    for index, (x, y) in enumerate(knots):
        knot = f"web_knot_{index}"
        made += [entity(knot, x, y, {
            "tag.Tag": {"tag": knot},
            "sprite2d.Sprite": {"atlas": "glow", "width": 70, "height": 70,
                                "layer": LAYERS["far"] + 6, "unlit": True, "additive": True,
                                "alpha": 120, "red": PINK[0], "green": PINK[1],
                                "blue": PINK[2]}}),
                 track(f"{knot}_breathes", knot, "sprite2d.Sprite.alpha",
                       [(0, 90), (160 + 7 * (index % 9), 150), (320 + 14 * (index % 9), 90)],
                       loop=True)]
    pairs = sorted({tuple(sorted((index, other))) for index, a in enumerate(knots)
                    for other in sorted(range(len(knots)),
                                        key=lambda k: math.dist(a, knots[k]))[1:3]})
    for count, (one, other) in enumerate(pairs):
        name = f"web_strand_{count}"
        made += [web_filament(name, knots[one], knots[other]),
                 track(f"{name}_brightens", name, "sprite2d.Sprite.alpha",
                       [(count * 2, 60), (count * 2 + 60, 230)], start="pink_taken",
                       let_go=True)]
    # A few lights along the way: the Web is dark, its knots glow.
    for index, (x, y, radius) in enumerate(((700, 1100, 600), (2000, 1100, 600),
                                            (3600, 1100, 600), (4700, 650, 600),
                                            (6400, 650, 700), (8400, 1600, 900))):
        made.append(entity(f"web_glow_{index}", x, y, {"light2d.Light": {
            "radius": radius, "red": 120, "green": 60, "blue": 110, "intensity": 0.35}}))
    return made


def web_knot(name, x, y, size=80, layers=("rock",)):
    """A knot of light the Pink can link (its collider on the layers the Pink takes)."""
    return entity(name, x, y, {
        "tag.Tag": {"tag": name},
        "sprite2d.Sprite": {"atlas": "glow", "width": size, "height": size,
                            "layer": LAYERS["hero"] - 2, "unlit": True, "additive": True,
                            "red": PINK[0], "green": PINK[1], "blue": PINK[2]},
        "light2d.Light": {"radius": 160, "red": PINK[0], "green": PINK[1], "blue": PINK[2],
                          "intensity": 0.6, "flicker": 0.2, "flicker_speed": 1.2},
        "collision2d.Collider": {"width": 40, "height": 40, "layer": list(layers),
                                 "mask": []},
        "particles2d.Emitter": {
            "rate": 6, "lifetime": 1.6, "speed": 14, "speed_spread": 10, "spread": 360,
            "size": 4, "end_size": 1, "red": PINK[0], "green": PINK[1], "blue": PINK[2],
            "alpha": 200, "fade": True, "additive": True, "unlit": True,
            "layer": LAYERS["hero"] - 2, "area_width": 30, "area_height": 30, "max": 16}})


def web_bridges():
    """The filaments (fiche Rose, 1): at the edges of each chasm a knot of light; linked by the
    Pink, the two knots of a chasm make a bridge of light he walks on (collision2d.Shape: a
    segment), and it stays. One link at a time: the second chasm, too wide for one, has a knot
    in its middle; the first bridge stays as the second is made."""
    made = room_hint("web_middle_hint", "web.middle", (2050, 900, 250, 400))
    knots = sorted({(x, y) for a, b, y in WEB_BRIDGES for x in (a, b)})
    for index, (x, y) in enumerate(knots):
        made.append(web_knot(f"web_node_{index}", x, y - 30))
    for index, (a, b, y) in enumerate(WEB_BRIDGES):
        width = b - a
        bridge = f"web_bridge_{index}"
        light = f"{bridge}_light"
        made += [
            # A link made the length of this chasm: its two knots are linked. (Its length,
            # set as it is made, not how far apart its ends are: a stone linked to the warden
            # and pushed along passes through every distance.)
            {"name": f"{bridge}_watch", "components": {"rules.Watch": {
                "source": "pink_bond", "own": False, "field": "tether2d.Tether.length",
                "min": width - 6, "max": width + 6, "action": bridge, "once": True}}},
            entity(light, (a + b) / 2, y + 6, {
                "tag.Tag": {"tag": light},
                "sprite2d.Sprite": {"atlas": "filament", "width": width, "height": 14,
                                    "layer": LAYERS["hero"] - 1, "unlit": True,
                                    "additive": True, "alpha": 0, "red": PINK[0],
                                    "green": PINK[1], "blue": PINK[2]},
                "light2d.Light": {"radius": 0, "red": PINK[0], "green": PINK[1],
                                  "blue": PINK[2], "intensity": 0.5},
                # (Its start from its middle, its end where it is: flush with the islands.)
                "collision2d.Shape": {"on": False, "round": False, "start_x": -width / 2,
                                      "end_x": b, "end_y": y + 6, "thickness": 12,
                                      "layer": ["ground"]}}),
            on(f"{bridge}_holds", bridge, light, "collision2d.Shape.on", 1),
            # It is drawn from one knot to the other, then thickens and glows.
            track(f"{bridge}_shows", light, "sprite2d.Sprite.alpha",
                  [(0, 0), (12, 255), (60, 200)], start=bridge, let_go=True),
            track(f"{bridge}_thickens", light, "sprite2d.Sprite.height",
                  [(0, 3), (18, 22), (60, 14)], start=bridge, let_go=True),
            track(f"{bridge}_glows", light, "light2d.Light.radius",
                  [(0, 0), (20, width * 0.7), (60, width * 0.5)], start=bridge, let_go=True),
            entity(f"{bridge}_sound", 0, 0, {"sound.Sound": {
                "sound": "barrier_spawn", "action": bridge, "volume": 0.7,
                "pitch": 1.2 + 0.1 * index}})]
    return made


def web_grapple():
    """The grapple (Black + Pink): a cliff too high for a jump; above its edge, a knot of light.
    The link that pulls holds on it and takes him up; let go, he lands on the cliff."""
    return (room_hint("web_grapple_hint", "web.grapple", (3700, 900, 300, 400)) +
            [web_knot("web_anchor", *WEB_ANCHOR, size=110),
             track("web_anchor_breathes", "web_anchor", "sprite2d.Sprite.width",
                   [(0, 100), (90, 125), (180, 100)], loop=True),
             track("web_anchor_breathes_high", "web_anchor", "sprite2d.Sprite.height",
                   [(0, 100), (90, 125), (180, 100)], loop=True)])


def web_counterweight():
    """The counterweight (fiche Rose, 2): over the chasm after the cliff, a warden of the Web
    keeps him off (he cannot walk into its reach, nor onto the bridge). Before it, a heavy
    stone and a hole into the void. The Pink links the warden to the stone; pushed into the
    hole, the stone falls and drags it down after it: it goes, its light out. (A stone pushed
    in alone comes back.)"""
    x, y = WEB_STONE
    falls = "web_warden_falls"
    made = room_hint("web_weight_hint", "web.weight", (4450, 500, 300, WEB_HIGH - 500))
    made += [
        entity("web_stone", x, y, {
            "tag.Tag": {"tag": "web_stone"},
            "transform2d.Velocity": {},
            "sprite2d.Sprite": {"atlas": "rock", "width": 104, "height": 100,
                                "layer": LAYERS["ground"] + 2, "red": 200, "green": 170,
                                "blue": 200},
            "collision2d.Collider": {"width": 96, "height": 96, "layer": ["ground", "rock"],
                                     "mask": ["ground"], "solid": True},
            "collision2d.Body": {}, "collision2d.Blocked": {},
            "collision2d.Pushable": {"speed": 120},
            "gravity2d.Gravity": {"y": 3600, "terminal_speed": 1400}}),
        raw_watch("web_stone_lost_watch", "web_stone", "transform2d.Position.y",
                  "web_stone_lost", low=WEB_H + 400),
        on("web_stone_back_x", "web_stone_lost", "web_stone", "transform2d.Position.x", x),
        on("web_stone_back_y", "web_stone_lost", "web_stone", "transform2d.Position.y", y),
        on("web_stone_back_still", "web_stone_lost", "web_stone", "transform2d.Velocity.y", 0),
        entity("web_warden_post", *WEB_WARDEN, {"tag.Tag": {"tag": "web_warden_post"}}),
        entity("web_warden", *WEB_WARDEN, {
            "tag.Tag": {"tag": "web_warden"},
            "transform2d.Velocity": {},
            "sprite2d.Sprite": {"atlas": "sentinel", "width": SENTINEL_SIZE[0] * 1.3,
                                "height": SENTINEL_SIZE[1] * 1.3, "layer": LAYERS["hero"] - 1,
                                "red": 255, "green": 190, "blue": 230},
            "light2d.Light": {"radius": 260, "red": PINK[0], "green": PINK[1],
                              "blue": PINK[2], "intensity": 0.6, "flicker": 0.2,
                              "flicker_speed": 2.5},
            "follow2d.Follow": {"target": "web_warden_post", "stiffness": 0.05,
                                "wave_x": 20, "wave_y": 14, "wave_period": 5},
            "attractor2d.Attractor": {"start_radius": WEB_WARDEN_REACH,
                                      "max_radius": WEB_WARDEN_REACH, "pull": -SENTINEL_PUSH,
                                      "pulls": ["hero"], "inner": 0},
            "particles2d.Emitter": {
                "rate": 9, "lifetime": 1.9, "speed": WEB_WARDEN_REACH / 2.1, "spread": 360,
                "size": 16, "end_size": 4, "red": PINK[0], "green": PINK[1],
                "blue": PINK[2], "alpha": 115, "fade": True, "additive": True,
                "unlit": True, "layer": LAYERS["hero"] - 2, "max": 40},
            "collision2d.Collider": {"width": 60, "height": 100, "layer": ["sentinel"],
                                     "mask": []},
            "gravity2d.Gravity": {"y": 0, "terminal_speed": 1400}}),
        # Only a link can move it: dragged down, it lets go of its post and falls.
        raw_watch("web_warden_falls_watch", "web_warden", "transform2d.Velocity.y", falls,
                  low=60, once=True),
        on("web_warden_lets_go", falls, "web_warden", "follow2d.Follow.stiffness", 0),
        on("web_warden_heavy", falls, "web_warden", "gravity2d.Gravity.y", 1800),
        on("web_warden_still", falls, "web_warden", "attractor2d.Attractor.pull", 0),
        on("web_warden_quiet", falls, "web_warden", "particles2d.Emitter.rate", 0),
        track("web_warden_fades", "web_warden", "sprite2d.Sprite.alpha",
              [(0, 255), (30, 255), (110, 0)], start=falls),
        track("web_warden_dims", "web_warden", "light2d.Light.intensity",
              [(0, 1.2), (110, 0)], start=falls),
        entity("web_warden_sound", 0, 0, {"sound.Sound": {
            "sound": "blackhole_despawn", "action": falls, "volume": 0.8, "pitch": 0.7}})]
    return made


def web_wind():
    """The wind (White + Pink): at the end of the high corridor, a vent of resonance blows him
    back, harder the nearer he is: he cannot walk to the drop into the dome. The protective
    link takes it for him: while it holds, the wind does not touch him."""
    made = room_hint("web_wind_hint", "web.wind", (5850, 500, 300, WEB_HIGH - 500))
    made += [
        used("guard"),
        entity("web_vent", *WEB_VENT, {
            "tag.Tag": {"tag": "web_vent"},
            "sprite2d.Sprite": {"atlas": "glow", "width": 220, "height": 260,
                                "layer": LAYERS["hero"] - 3, "unlit": True, "additive": True,
                                "alpha": 200, "red": PINK[0], "green": PINK[1],
                                "blue": PINK[2]},
            "light2d.Light": {"radius": 500, "red": PINK[0], "green": PINK[1],
                              "blue": PINK[2], "intensity": 0.7, "flicker": 0.25,
                              "flicker_speed": 4},
            "attractor2d.Attractor": {"start_radius": WEB_WIND_REACH,
                                      "max_radius": WEB_WIND_REACH, "pull": -WEB_WIND,
                                      "pulls": ["hero"], "inner": 0},
            # The wind: shards of resonance blown along the corridor.
            "particles2d.Emitter": {
                "rate": 150, "lifetime": 1.9, "lifetime_spread": 0.4, "speed": 700,
                "speed_spread": 180, "angle": 180, "spread": 6, "drag": 0.1, "wander": 30,
                "size": 10, "end_size": 3, "red": 255, "green": 170, "blue": 220,
                "alpha": 240, "fade": True, "additive": True, "unlit": True,
                "layer": LAYERS["hero"] + 2, "area_width": 20, "area_height": 300,
                "max": 420}}),
        # Gusts: broad, soft, slow lights carried along the corridor.
        entity("web_gusts", WEB_VENT[0], WEB_VENT[1], {
            "tag.Tag": {"tag": "web_gusts"},
            "particles2d.Emitter": {
                "rate": 9, "lifetime": 2.6, "lifetime_spread": 0.5, "speed": 480,
                "speed_spread": 120, "angle": 180, "spread": 4, "size": 150, "end_size": 260,
                "red": PINK[0], "green": PINK[1], "blue": PINK[2], "alpha": 45, "fade": True,
                "additive": True, "unlit": True, "layer": LAYERS["hero"] - 3,
                "area_width": 20, "area_height": 260, "max": 40}}),
        track("web_vent_breathes", "web_vent", "sprite2d.Sprite.alpha",
              [(0, 160), (40, 230), (80, 160)], loop=True),
        # The link takes the wind: while it holds, it does not push him.
        bind("web_wind_taken", "guard_used", "rules.Number.value",
             "attractor2d.Attractor.pull", 0, 1, -WEB_WIND, 0, 1, onto="web_vent")]
    return made


def web_network(whole=False):
    """The network (fiche Rose, 3): in the dark of a dome, five knots of the Web, faint. The
    Blue with the Pink shows the way to the nearest (they are resonance); the Pink used on one
    links it to him: a filament leaves it for him and follows him. All five his, the network
    lights and the heart opens: a small image of the end, all things linked to him."""
    count, whole_action = "web_net", "web_net_whole"
    made = room_hint("web_net_hint", "web.net", (WEB_DOME[0] + 100, 1100, 400, 800))
    made += [entity(count, 0, 0, {"tag.Tag": {"tag": count}, "rules.Number": {}}),
             raw_watch("web_net_whole_watch", count, "rules.Number.value", whole_action,
                       low=len(WEB_NET), once=True),
             entity("web_net_light", 8500, 1500, {
                 "tag.Tag": {"tag": "web_net_light"},
                 "light2d.Light": {"radius": 0, "red": PINK[0], "green": PINK[1],
                                   "blue": PINK[2], "intensity": 0.7}}),
             track("web_net_lights", "web_net_light", "light2d.Light.radius",
                   [(0, 0), (120, 1600)], start=whole_action, let_go=True),
             entity("web_net_sound", 0, 0, {"sound.Sound": {
                 "sound": "barrier_spawn", "action": whole_action, "volume": 0.9,
                 "pitch": 0.8}})]
    for index, (x, y) in enumerate(WEB_NET):
        knot, joins = f"web_net_{index}", f"web_net_{index}_joins"
        made += [
            entity(knot, x, y, {
                "tag.Tag": {"tag": knot},
                "sprite2d.Sprite": {"atlas": "glow", "width": 90, "height": 90,
                                    "layer": LAYERS["hero"] - 2, "unlit": True,
                                    "additive": True, "alpha": 40, "red": PINK[0],
                                    "green": PINK[1], "blue": PINK[2]},
                "light2d.Light": {"radius": 0, "red": PINK[0], "green": PINK[1],
                                  "blue": PINK[2], "intensity": 0.7, "flicker": 0.15,
                                  "flicker_speed": 1.5},
                # What feels the Pink used on it.
                "collision2d.Collider": {"width": 70, "height": 70, "layer": [],
                                         "mask": ["link"]},
                "collision2d.Contacts": {},
                # Its filament to him: drawn once it is his, to wherever he is.
                "beam2d.Beam": {"toward": "hero", "range": 0, "bounces": 0, "stops": ["hero"],
                                "heat": 0, "atlas": "filament", "thickness": 6,
                                "color": (PINK[0] << 24) | (PINK[1] << 16) | (PINK[2] << 8)
                                | 200, "additive": True, "layer": LAYERS["hero"] - 1,
                                "flare": 16}}),
            # The Blue finds it (resonance) until it is his: then it goes (far away, as its
            # filament reaches out).
            entity(f"{knot}_resonance", x, y, {
                "tag.Tag": {"tag": "seek_pink"},
                "bind.Bind": {"source": "beam2d.Beam.range", "from": knot,
                              "target": "transform2d.Position.y", "low": 0, "high": 1,
                              "out_low": y, "out_high": FUSION_AWAY}}),
            raw_watch(f"{knot}_watch", knot, "collision2d.Contacts.count", joins, low=1,
                      once=True),
            on(f"{knot}_count", joins, count, "rules.Number.value", 1, add=True),
            on(f"{knot}_reaches", joins, knot, "beam2d.Beam.range", 4000),
            track(f"{knot}_lights", knot, "sprite2d.Sprite.alpha",
                  [(0, 40), (10, 255), (50, 220)], start=joins, let_go=True),
            track(f"{knot}_grows", knot, "sprite2d.Sprite.width",
                  [(0, 90), (10, 170), (50, 120)], start=joins, let_go=True),
            track(f"{knot}_grows_high", knot, "sprite2d.Sprite.height",
                  [(0, 90), (10, 170), (50, 120)], start=joins, let_go=True),
            track(f"{knot}_glows", knot, "light2d.Light.radius",
                  [(0, 0), (20, 300), (60, 220)], start=joins, let_go=True),
            entity(f"{knot}_sound", 0, 0, {"sound.Sound": {
                "sound": "barrier_spawn", "action": joins, "volume": 0.6,
                "pitch": 1.0 + 0.12 * index}})]
        if whole:
            made.append(at_start(f"{knot}_joined", count, "rules.Number.value", len(WEB_NET)))
    return made


def web_end():
    """The end (fiche Rose, 4): the fragment his, the Web lights, and every guidance of the
    Blue points to one place: streams of the seven colours leave him for the same point, far
    up, where the universe began."""
    made = []
    for index, colour in enumerate(POWERS[2:9]):
        tint = POWER_COLOURS[colour]
        name = f"web_guidance_{colour}"
        made += [entity(name, 0, 0, {
                     "tag.Tag": {"tag": name},
                     "follow2d.Follow": {"target": "hero", "stiffness": 1,
                                         "offset_x": (index - 3) * 6, "offset_y": -20},
                     "particles2d.Emitter": {
                         "rate": 0, "lifetime": 2.4, "lifetime_spread": 0.4, "speed": 520,
                         "speed_spread": 80, "angle": -62 + (index - 3) * 1.5, "spread": 5,
                         "drag": 0.05, "wander": 12, "size": 8, "end_size": 2,
                         "red": tint[0], "green": tint[1], "blue": tint[2], "alpha": 240,
                         "fade": True, "additive": True, "unlit": True,
                         "layer": LAYERS["hero"] + 5, "area_width": 10, "area_height": 10,
                         "max": 260}}),
                 track(f"{name}_flows", name, "particles2d.Emitter.rate",
                       [(260 + index * 12, 0), (300 + index * 12, 90), (560, 90), (640, 0)],
                       start="pink_taken")]
    return made


WEB_ACTIONS = ([f"web_bridge_{index}" for index in range(len(WEB_BRIDGES))] +
               ["web_warden_falls", "web_stone_lost", "web_net_whole"] +
               [f"web_net_{index}_joins" for index in range(len(WEB_NET))] +
               [f"{name}_shows" for name in ("web_middle_hint", "web_grapple_hint",
                                             "web_weight_hint", "web_wind_hint", "web_net_hint")])


def web_power():
    """The Pink in its structure, with its fusions (the grapple, the protective link) and the
    Blue (a power of before: with the Pink, it shows the way to resonance). The Pink reaches
    further there; used, it is felt where it points (the knots of the network)."""
    made = pink_power() + pink_fusions() + blue_power() + [
        entity("fusion_aim", 0, 0, {"tag.Tag": {"tag": "fusion_aim"},
                                    "aim2d.Aim": {"from": "hero", "range": 0}})]
    for item in made:
        components = item["components"]
        if item["name"] == "pink_linker":
            components["aim2d.Aim"]["range"] = WEB_LINK_RANGE
            components["tether2d.Linker"]["reach"] = 90
            components["collision2d.Collider"] = {"width": 0, "height": 0, "layer": ["link"],
                                                  "mask": []}
        if item["name"] == "grapple":
            components["beam2d.Beam"]["range"] = WEB_GRAPPLE
        if item["name"] == "grapple_hook":
            attractor = components["attractor2d.Attractor"]
            attractor.update(start_radius=WEB_GRAPPLE + 60, max_radius=WEB_GRAPPLE + 60)
    made += [bind(f"pink_felt_{side}", "pink_linker", "loadout.Ability.active",
                  f"collision2d.Collider.{side}", 0, 1, 0, 60, 1, onto="pink_linker")
             for side in ("width", "height")]
    # The Blue is his: full, and it fills back (one cannot run out in a structure).
    made += [at_start("blue_full_in_web", "blue", "reserve.Reserve.amount", 100),
             at_start("blue_lent_in_web", "blue", "reserve.Reserve.drain", -LENT_REFILL)]
    return made


def web(intro=True, entry=WEB_ENTRY, whole=False):
    """The Web (fiche Rose), the structure of the Pink. (whole: the network already his, its
    heart open: a test that starts at the end.)"""
    falls = [((a + b) / 2, WEB_H - 100, b - a, 160, (a - 60, WEB_FLOOR - HERO_H / 2 - 2))
             for a, b in WEB_CHASMS]
    falls += [(WEB_HOLE[0] + WEB_HOLE[1] / 2, WEB_H - 100, WEB_HOLE[1], 160,
               (WEB_HOLE[0] - 90, WEB_HIGH - HERO_H / 2 - 2)),
              ((WEB_GAP[0] + WEB_GAP[1]) / 2, WEB_H - 100, WEB_GAP[1] - WEB_GAP[0], 160,
               (WEB_GAP[0] - 70, WEB_HIGH - HERO_H / 2 - 2))]
    rest = (web_back() + web_bridges() + web_grapple() + web_counterweight() + web_wind() +
            web_network(whole) + web_end() + structure_falls("web", falls) +
            structure_heart("web", "pink", WEB_HEART,
                            opens=None if whole else "web_net_whole"))
    made = structure_scene("web", "pink", (WEB_W, WEB_H), entry, (16, 10, 22), web_ground(),
                           web_power(), rest, WEB_FLOOR, intro)
    for item in made:  # (the Blue comes back: a power of before)
        if item["name"] == "kit":
            item["components"]["loadout.Kit"]["unlocked"] = ["black", "white", "blue", "pink"]
    return made


def structure_tags():
    """The tags of the structures' entities (and of their doors in space)."""
    made = []
    for scene in (forge(), temple(), frozen_city(), impossible(), web(), structure_doors(),
                  observatory(), world_seed(), ending(), colour_universe()):
        for item in scene:
            tag = item["components"].get("tag.Tag", {}).get("tag")
            if tag is not None and tag not in made:
                made.append(tag)
    return made


# --- The end (fiches, "Structure finale", Fin) ----------------------------------------------------
# The fragments leave his hands and fuse with his body; the black of space fills with colours,
# nebulae everywhere instead of the void; then the camera goes back and back, until it comes into
# the heart of the character: he has become the universe. (Played once all the colours are his;
# until the final structure is made, the Pink's structure leads to it.)
END_ORBIT = 260      # the fragments turn around him until this tick ...
END_FUSE = 420       # ... and are in him at this one: a flash
END_BACK = (640, 1500)  # the camera goes back between these ticks
END_HEART = 1380     # the giant he has become shows from this tick
END_TICKS = 2100     # then the title
END_ZOOMS = [(0, ZOOM), (END_BACK[0], ZOOM), (900, ZOOM * 0.35), (1200, ZOOM * 0.08),
             (END_BACK[1], ZOOM * 0.012)]
END_GIANT = 0.75 / (ZOOM * 0.012) * SCREEN_H / CELL  # his height fills most of the last view


def ending():
    """The end of the game (fiche, "Structure finale", Fin): seven gems turn around him, come into
    him one after the other's light, a flash; nebulae of every colour fill the black, stars are
    born; the camera goes back and back; far out, the universe is in the heart of a giant: him.
    Then its name, and the title."""
    float_first, float_count = hero_frames("fall")
    hero_light = hero_entity(0, 0)["components"]["light2d.Light"]
    made = [
        entity("camera", 0, 0, {"tag.Tag": {"tag": "camera"},
                                "camera2d.Camera": {"zoom": ZOOM},
                                "light2d.Ambient": {"red": 120, "green": 120, "blue": 130},
                                "postfx.Effects": {"bloom": 0.9, "vignette": 0.5,
                                                   "vignette_size": 0.4, "grain": 0.04}}),
        track("end_goes_back", "camera", "camera2d.Camera.zoom", END_ZOOMS),
        entity("void", 0, 0, {"tag.Tag": {"tag": "void"}, "sprite2d.Sprite": {
            "atlas": "plain", "width": SCREEN_W * 2, "height": SCREEN_H * 2, "layer": -120,
            "unlit": True, "red": 0, "green": 0, "blue": 0},
            "sprite2d.Parallax": {"x": 0, "y": 0}, "transform2d.Scale": {"factor": 1}}),
        track("void_covers", "void", "transform2d.Scale.factor",
              [(tick, round(1 / zoom, 4)) for tick, zoom in END_ZOOMS]),
        # Him, floating in the dark, his own light about him.
        entity("end_hero", 0, 0, {"tag.Tag": {"tag": "end_hero"}, "sprite2d.Sprite": {
            "atlas": "hero", "frame": float_first, "width": CELL, "height": CELL, "layer": 45,
            "unlit": True}, "sprite2d.SpriteAnimation": {
                "first_frame": float_first, "frame_count": float_count, "ticks_per_frame": 4,
                "looping": True},
            "light2d.Light": dict(hero_light)}),
        entity("end_core", 0, -18, {"tag.Tag": {"tag": "end_core"},
                                    "transform2d.Rotation": {}}),
        spin("end_core_turns", "end_core", 240),
        # His glow, the colours in him after the fusion.
        entity("end_glow", 0, -18, {"tag.Tag": {"tag": "end_glow"}, "sprite2d.Sprite": {
            "atlas": "glow", "width": 1, "height": 1, "layer": 46, "additive": True,
            "unlit": True, "alpha": 0, "red": 255, "green": 240, "blue": 250}}),
        # (Hidden by its alpha: a size of 0 would be the picture's own size.)
        track("end_glow_lights", "end_glow", "sprite2d.Sprite.alpha",
              [(END_FUSE - 20, 0), (END_FUSE - 10, 230)]),
        track("end_glow_grows", "end_glow", "sprite2d.Sprite.width",
              [(END_FUSE - 20, 1), (END_FUSE, 900), (END_FUSE + 200, 260)]),
        track("end_glow_grows_high", "end_glow", "sprite2d.Sprite.height",
              [(END_FUSE - 20, 1), (END_FUSE, 900), (END_FUSE + 200, 260)]),
        cover("end_flash", 0, (255, 250, 252)),
        track("end_flash_shows", "end_flash", "sprite2d.Sprite.alpha",
              [(END_FUSE - 10, 0), (END_FUSE + 4, 255), (END_FUSE + 150, 0)]),
        cover("end_dark", 255, (0, 0, 0)),
        track("end_dark_in", "end_dark", "sprite2d.Sprite.alpha",
              [(0, 255), (20, 255), (90, 0), (END_TICKS - 140, 0), (END_TICKS - 40, 255)]),
    ]
    # The seven fragments turn around him, then come into him.
    count = len(FRAGMENT_COLOURS)
    for index, (name, colour) in enumerate(FRAGMENT_COLOURS):
        gem = f"end_gem_{name}"
        angle = 2 * math.pi * index / count
        dx, dy = round(170 * math.cos(angle), 2), round(170 * math.sin(angle), 2)
        come = END_ORBIT + index * (END_FUSE - END_ORBIT) // count
        made += [
            entity(gem, dx, dy, {"tag.Tag": {"tag": gem}, "sprite2d.Sprite": {
                "atlas": "gem", "width": 52, "height": 52, "layer": 47, "unlit": True,
                "red": min(255, colour[0] + 40), "green": min(255, colour[1] + 40),
                "blue": min(255, colour[2] + 40)},
                "follow2d.Follow": {"target": "end_core", "stiffness": 1, "turned": True,
                                    "offset_x": dx, "offset_y": dy},
                "light2d.Light": {"radius": 140, "red": colour[0], "green": colour[1],
                                  "blue": colour[2], "intensity": 0.8},
                "particles2d.Emitter": {
                    "rate": 14, "lifetime": 1.0, "speed": 14, "speed_spread": 10,
                    "spread": 360, "size": 4, "end_size": 1, "red": colour[0],
                    "green": colour[1], "blue": colour[2], "alpha": 220, "fade": True,
                    "additive": True, "unlit": True, "layer": 46, "area_width": 30,
                    "area_height": 30, "max": 30}}),
            track(f"{gem}_in_x", gem, "follow2d.Follow.offset_x",
                  [(0, dx), (come - 60, dx), (come, 0)]),
            track(f"{gem}_in_y", gem, "follow2d.Follow.offset_y",
                  [(0, dy), (come - 60, dy), (come, 0)]),
            track(f"{gem}_goes", gem, "sprite2d.Sprite.width", [(come - 10, 52), (come, 1)]),
            track(f"{gem}_goes_high", gem, "sprite2d.Sprite.height",
                  [(come - 10, 52), (come, 1)]),
            track(f"{gem}_gone", gem, "sprite2d.Sprite.alpha", [(come - 1, 255), (come, 0)],
                  smooth=False),
            track(f"{gem}_quiet", gem, "particles2d.Emitter.rate", [(come - 1, 14), (come, 0)],
                  smooth=False)]
    # The black fills with colours: nebulae, gas, stars, and stars being born, on the screen.
    for name, atlas, layer, additive, alpha in (
            ("end_gas", "gas_colour", -112, False, 255),
            ("end_nebula", "veil_colour", -104, False, 230),
            ("end_stars_3", "stars_3", -109, True, 255), ("end_stars_2", "stars_2", -108, True, 255),
            ("end_stars_1", "stars_1", -107, True, 255)):
        sprite = {"atlas": atlas, "width": SCREEN_W * SKY_MARGIN, "height": SCREEN_H * SKY_MARGIN,
                  "layer": layer, "alpha": 0, "unlit": True}
        if additive:
            sprite["additive"] = True
        made += [entity(name, 0, 0, {"tag.Tag": {"tag": name}, "sprite2d.Sprite": sprite,
                                     "sprite2d.Parallax": {"x": 0, "y": 0},
                                     "transform2d.Scale": {"factor": 1}}),
                 track(f"{name}_covers", name, "transform2d.Scale.factor",
                       [(tick, round(1 / zoom, 4)) for tick, zoom in END_ZOOMS]),
                 track(f"{name}_comes", name, "sprite2d.Sprite.alpha",
                       [(END_FUSE, 0), (END_FUSE + 240, alpha)])]
    made += [
        entity("end_births", 0, 0, {"tag.Tag": {"tag": "end_births"}, "particles2d.Emitter": {
            "rate": 0, "lifetime": 3.0, "lifetime_spread": 1.2, "speed": 0, "size": 5,
            "end_size": 2, "red": 240, "green": 244, "blue": 255, "alpha": 255, "fade": True,
            "additive": True, "unlit": True, "layer": -100,
            "area_width": SCREEN_W, "area_height": SCREEN_H, "max": 300}}),
        # (As wide as the screen, and its stars as big, however far the camera goes.)
        *[track(f"end_births_{field}", "end_births", f"particles2d.Emitter.{field}",
                [(tick, round(base * ZOOM / zoom, 2)) for tick, zoom in END_ZOOMS])
          for field, base in (("area_width", SCREEN_W / ZOOM), ("area_height", SCREEN_H / ZOOM),
                              ("size", 5), ("end_size", 2))],
        track("end_births_come", "end_births", "particles2d.Emitter.rate",
              [(END_FUSE, 0), (END_FUSE + 60, 90), (END_HEART, 90), (END_TICKS - 200, 20)]),
        # Far out, the giant: him, the universe in his heart.
        entity("end_giant", 0, round(18 * END_GIANT * CELL / CELL, 1), {
            "tag.Tag": {"tag": "end_giant"}, "sprite2d.Sprite": {
                "atlas": "hero", "frame": float_first, "width": CELL * END_GIANT,
                "height": CELL * END_GIANT, "layer": -101, "unlit": True, "alpha": 0,
                "red": 150, "green": 150, "blue": 175}}),
        track("end_giant_shows", "end_giant", "sprite2d.Sprite.alpha",
              [(END_HEART, 0), (END_HEART + 200, 210)]),
        entity("end_heart", 0, 0, {"tag.Tag": {"tag": "end_heart"}, "sprite2d.Sprite": {
            "atlas": "glow", "width": 1, "height": 1, "layer": -100, "additive": True,
            "unlit": True, "alpha": 0, "red": 255, "green": 225, "blue": 240}}),
        track("end_heart_lights", "end_heart", "sprite2d.Sprite.alpha",
              [(END_HEART, 0), (END_HEART + 40, 255)]),
        track("end_heart_beats", "end_heart", "sprite2d.Sprite.width",
              [(END_HEART, 1), (END_HEART + 200, CELL * END_GIANT * 0.22),
               (END_HEART + 260, CELL * END_GIANT * 0.3),
               (END_HEART + 320, CELL * END_GIANT * 0.22)]),
        track("end_heart_beats_high", "end_heart", "sprite2d.Sprite.height",
              [(END_HEART, 1), (END_HEART + 200, CELL * END_GIANT * 0.22),
               (END_HEART + 260, CELL * END_GIANT * 0.3),
               (END_HEART + 320, CELL * END_GIANT * 0.22)]),
        # Its name, and what he has become.
        entity("end_title", SCREEN_W / 2, SCREEN_H / 2 - 40, {
            "tag.Tag": {"tag": "end_title"},
            "text2d.Text": {"string": "menu.title", "font": "font", "size": 92, "spacing": 10,
                            "pivot_x": 0.5, "pivot_y": 0.5, "screen": True, "alpha": 0}}),
        entity("end_line", SCREEN_W / 2, SCREEN_H / 2 + 50, {
            "tag.Tag": {"tag": "end_line"},
            "text2d.Text": {"string": "ending.line", "font": "font", "size": 32,
                            "pivot_x": 0.5, "pivot_y": 0.5, "screen": True, "alpha": 0}}),
        track("end_title_shows", "end_title", "text2d.Text.alpha",
              [(END_HEART + 260, 0), (END_HEART + 340, 255), (END_TICKS - 150, 255),
               (END_TICKS - 60, 0)]),
        track("end_line_shows", "end_line", "text2d.Text.alpha",
              [(END_HEART + 320, 0), (END_HEART + 400, 230), (END_TICKS - 150, 230),
               (END_TICKS - 60, 0)]),
        entity("end_to_title", 0, 0, {"scene_switch.GoToScene": {
            "scene": "title", "after_ticks": END_TICKS, "fresh": True}}),
    ]
    return made


def ends_the_game():
    """Once all the colours are his, leaving the structure of the last one goes to the end."""
    every = power_bits(*POWERS[:9])
    return [raw_watch("all_colours_watch", FRAGMENTS_TAG, "rules.Number.value", "all_colours",
                      low=every, once=True),
            on("all_colours_end", "all_colours", "to_voyage", "scene_switch.GoToScene.scene",
               # (The index of the scene in the manifest; not known yet while the tags are
               # gathered, which needs none.)
               SCENE_NAMES.index("ending") if "SCENE_NAMES" in globals() else 0)]


LAYER_NAMES = ["hero", "ground", "rock", "barrier", "back", "planet", "planet_blue", "turn_near",
               "turn", "planet_bare", "wood", "wood_back", "structure", "debris", "watcher", "sentinel",
               "hole", "old", "ghost", "shield", "scan", "plant", "guardian", "seam", "receiver", "temple_mirror", "clockwork", "ancient", "clock_hand", "portal", "link"]


# ---------------------------------------------------------------------------------------------
# The dangers of space (fiche Bleu: "essaims de débris attirés par la gravité du personnage")

DEBRIS_COUNT = 9  # stones in a swarm
DEBRIS_REACH = 560  # his own gravity draws them from this far...
DEBRIS_PULL = 700  # ... this hard at his middle
DEBRIS_HIT = 1.5  # the carbon a stone that hits him costs (his body holds together: the White)
DEBRIS_MATTER = 2  # what one gives to the harvest
DEBRIS_FIELD = ("debris_field", 2600, 0.35)  # their own field (the asteroids' stays as it was): cell, chance
DEBRIS_BREAKS = 8  # nearer his middle than this, a stone that hit him breaks
DEBRIS_NEAR = (900, 250)  # the first swarm, by hand, from where he comes into space


def debris_prefab():
    """A swarm of debris (prefab): stones drifting together. He is a black hole himself: within
    DEBRIS_REACH his gravity draws them (his_pull), and they fall through him again and again,
    each costing carbon as it hits and breaks in him. A barrier stops them, a black hole swallows them (the Black: for
    nothing), the harvest takes their matter."""
    rng = np.random.default_rng(41)
    parts = []
    for index in range(DEBRIS_COUNT):
        angle = float(rng.uniform(0, 2 * math.pi))
        out = float(rng.uniform(20, 150))
        size = round(float(rng.uniform(14, 28)))
        parts.append({"name": f"stone_{index}", "components": {
            "transform2d.Position": {"x": round(out * math.cos(angle), 1),
                                     "y": round(out * math.sin(angle), 1)},
            "transform2d.Velocity": {"x": round(float(rng.uniform(-25, 25)), 1),
                                     "y": round(float(rng.uniform(-25, 25)), 1)},
            "transform2d.Rotation": {"angle": round(float(rng.uniform(0, 360)), 1)},
            "sprite2d.Sprite": {"atlas": "rock", "width": size, "height": size,
                                "layer": LAYERS["hero"] - 1},
            "collision2d.Collider": {"width": round(size * 0.7), "height": round(size * 0.7),
                                     "layer": ["debris"], "mask": ["hero", "barrier"]},
            "collision2d.Body": {"bounce": 0.6},
            "collision2d.Contacts": {},
            "attractor2d.Absorbable": {"mass": 4},
            "reserve.Yield": {"kind": "matter", "amount": DEBRIS_MATTER},
            # Each time it comes into him, a hit.
            "rules.Watch": {"own": True, "field": "collision2d.Contacts.count", "min": 1,
                            "action": "debris_hits"}}})
    return {"schema_version": 1, "name": "debris_swarm", "components": {
        "scatter2d.Placed": {"room": 320}}, "parts": parts}


PREFAB_LIST += [debris_prefab()]


# Asteroids that collide (fiche Bleu, "astéroïdes en collision"): two rocks that drift toward each
# other, meet and break into a swarm of debris, with a flash.
CRASH_HALF = 700  # each starts this far from where they meet
CRASH_SPEEDS = (90, 120)  # ... at these speeds (one prefab each: they meet sooner or later)
CRASH_FIELD = ("crash_field", 3400, 0.3)  # their own field: cell, chance
CRASH_NEAR = (-200, -200)  # the first pair, by hand, from where he comes into space


def crash_rock(side, speed, size, remains):
    """One of the two rocks: it hits him as debris do, and, when they meet, it leaves remains."""
    rng = np.random.default_rng(size)
    return {"name": f"rock_{'a' if side < 0 else 'b'}", "components": {
        "transform2d.Position": {"x": side * CRASH_HALF, "y": 0},
        "transform2d.Velocity": {"x": -side * speed, "y": 0},
        "transform2d.Rotation": {"angle": round(float(rng.uniform(0, 360)), 1)},
        "sprite2d.Sprite": {"atlas": "rock", "width": size, "height": size,
                            "layer": LAYERS["hero"] - 1},
        "collision2d.Collider": {"width": round(size * 0.7), "height": round(size * 0.7),
                                 "layer": ["rock"], "mask": ["hero", "barrier"]},
        "collision2d.Body": {"bounce": 0.6},
        "collision2d.Contacts": {},
        "attractor2d.Absorbable": {"mass": 8},
        "reserve.Yield": {"kind": "matter", "amount": DEBRIS_MATTER * 3},
        "rules.Watch": {"own": True, "field": "collision2d.Contacts.count", "min": 1,
                        "action": "debris_hits"},
        # They meet when each has come CRASH_HALF (60 ticks a second).
        "spawner2d.Remains": {"prefab": remains, "after": round(CRASH_HALF / speed * 60)}}}


def crash_prefabs():
    made = []
    for index, speed in enumerate(CRASH_SPEEDS):
        made.append({"schema_version": 1, "name": f"crash_pair_{index}", "components": {
            "scatter2d.Placed": {"room": CRASH_HALF + 300}},
            "parts": [crash_rock(-1, speed, 104 + index * 12, "debris_swarm"),
                      crash_rock(1, speed, 92 + index * 10, "crash_flash")]})
    # The flash where they meet (a burst, a light, a while).
    made.append({"schema_version": 1, "name": "crash_flash", "components": {
        "transform2d.Position": {},
        "lifetime.Lifetime": {"ticks": 100},
        "light2d.Light": {"radius": 420, "red": 255, "green": 236, "blue": 210,
                          "intensity": 1.2},
        "tween2d.Tween": {"field": "light2d.Light.intensity", "from": 1.4, "to": 0,
                          "ticks": 90, "easing": 2},
        "particles2d.Emitter": {
            "rate": 0, "burst": 90, "lifetime": 1.3, "lifetime_spread": 0.4, "speed": 340,
            "speed_spread": 200, "spread": 360, "drag": 0.6, "size": 9, "end_size": 2,
            "red": 250, "green": 236, "blue": 214, "alpha": 255, "fade": True,
            "additive": True, "unlit": True, "layer": LAYERS["hero"] + 1,
            "area_width": 30, "area_height": 30, "max": 120},
        # (Heard as it comes: its life starts to count down.)
        "sound.OnChange": {"sound": "earth_3", "field": "lifetime.Lifetime.ticks", "at": 98.5,
                           "falls": True, "volume": 0.7, "pitch": 0.7}}})
    return made


PREFAB_LIST += crash_prefabs()


def crashes(first=True):
    """The pairs of rocks that collide: their own field in space, and a first pair near him."""
    near = [{"name": "crash_near", "prefab": "crash_pair_0", "components": {
                 "tag.Tag": {"tag": "crash_near"}, **set_near_him(CRASH_NEAR),
                 "scatter2d.Placed": {"scatter": CRASH_FIELD[0], "room": CRASH_HALF + 300}}},
            stays_there("crash_near")] if first else []
    return near + [
        entity(CRASH_FIELD[0], 0, 0, {
            "tag.Tag": {"tag": CRASH_FIELD[0]},
            "scatter2d.Scatter": {"target": "hero", "cell": CRASH_FIELD[1], "reach": FIELD_REACH,
                                  "forget": FIELD_FORGET, "chance": CRASH_FIELD[2],
                                  "at_target": True, "seed": SPACE_SEED + 13}})] + [
        choice(f"crash_field_{index}", CRASH_FIELD[0], f"crash_pair_{index}", 1,
               room=CRASH_HALF + 300) for index in range(len(CRASH_SPEEDS))]


def debris(first=True):
    """His gravity on the debris, what a hit costs, how it shows; and the swarms in the field of
    space."""
    near = [{"name": "debris_near", "prefab": "debris_swarm", "components": {
                 "tag.Tag": {"tag": "debris_near"}, **set_near_him(DEBRIS_NEAR),
                 "scatter2d.Placed": {"scatter": DEBRIS_FIELD[0], "room": 320}}},
            stays_there("debris_near")] if first else []
    return near + [
        entity("his_pull", 0, 0, {
            "tag.Tag": {"tag": "his_pull"},
            "follow2d.Follow": {"target": "hero", "stiffness": 1},
            "attractor2d.Attractor": {"start_radius": DEBRIS_REACH, "max_radius": DEBRIS_REACH,
                                      "pull": DEBRIS_PULL, "pulls": ["debris"],
                                      # (A stone that hit him breaks in him: it hits once.)
                                      "inner": DEBRIS_BREAKS / DEBRIS_REACH, "wastes": True}}),
        on("debris_costs", "debris_hits", "carbon", "reserve.Reserve.amount", -DEBRIS_HIT,
           add=True),
        on("debris_shakes", "debris_hits", "camera", "camera2d.CameraShake.strength", 7),
        entity("debris_hit_sound", 0, 0, {"sound.Sound": {"sound": "earth_2",
                                                           "action": "debris_hits",
                                                           "volume": 0.5}}),
        entity(DEBRIS_FIELD[0], 0, 0, {
            "tag.Tag": {"tag": DEBRIS_FIELD[0]},
            "scatter2d.Scatter": {"target": "hero", "cell": DEBRIS_FIELD[1], "reach": FIELD_REACH,
                                  "forget": FIELD_FORGET, "chance": DEBRIS_FIELD[2],
                                  "at_target": True, "seed": SPACE_SEED + 7}}),
        choice("field_debris_swarm", DEBRIS_FIELD[0], "debris_swarm", 1, room=320),
    ]
STRUCTURE_BIT = 1 << LAYER_NAMES.index("structure")


# ---------------------------------------------------------------------------------------------
# The manifest

# The sounds of sounds/, given by Martin (29 November 2026): see scene_sounds().
SOUNDS_DIR = os.path.join(GAME, "sounds")
SOUNDS = sorted(os.path.splitext(name)[0] for name in os.listdir(SOUNDS_DIR)
                if name.endswith((".mp3", ".wav")))
FOOTSTEPS = len([name for name in SOUNDS if name.startswith("footstep_")])
BLACK_HOLES = ("black_hole", "demo_black", "demo_charge", "demo_dig")  # the Black's holes
HARVESTS = ("harvest_bubble", "demo_harvest")  # the bubbles of the harvest (F)
MUSIC_FADE = 1.5  # seconds a music takes to come in or to go
# In space, after the departure: the music of the rest of the game (Martin, 29 November 2026).
SPACE_STEPS = ["orbit", "orbit_test"]
BANG_SOUND_AT = 2.8  # seconds into bigbang.mp3 when it explodes: the tick of the explosion (BANG)

ACTIONS = ["move_x", "move_y", "jump", "out_of_matter", "out_of_carbon", "hand_left", "hand_right",
           "change", "pointer_x", "pointer_y", "harvest", "inventory", "take_off", "revive",
           "locked", "skip", "in_orbit", "refill", "awakens_black", "awakens_white",
           "awakens_harvest", "awakens_walk", "awakens_jump", "demo_walk", "demo_jump", "demo_wall_now", "charge_full", "charge_lost", "seed_trembles", "seed_trembles_more", "pause", "resume", "to_title", "menu_up",
           "menu_down", "accept", "menu_click", "quit", "new_game", "load_game",
           "open_options", "open_controls", "back", "menu_left", "menu_right", "reset_keys",
           "bang_sound"]
for _action in list(ENDS.values()) + DEMO_ACTIONS + PACE_ACTIONS:
    if _action not in ACTIONS:
        ACTIONS.append(_action)
ACTIONS += ["lands", "leaves", "first_blue", "blue_calls", "to_space", "planet_landed",
            "planet_left", "to_voyage", "looks_settle", "flies_away", "planet_nears", "planet_blue_nears", "planet_bare_nears", "planet_entry",
            "turning", "turn_pick_r", "turn_pick_l", "land_pick", "planet_saved", "burns", "cools", "cave_near", "cave_far",
            "goes_right", "goes_left", "exit_right", "exit_left", "cave_left", "launched",
            "screen_right_put", "screen_left_put",
            "touches_ground"] + [f"{tag}_absorbed" for tag, *_ in WANDERING_HOLES]
TAGS = ["front", "black_gathers", "white_gathers", "harvest_gathers", "walk_gathers", "jump_gathers",
        "black_shines", "white_shines", "harvest_shines", "walk_shines", "jump_shines",
        *[f"text_{step}_{part}" for step in TEXTS for part in ("title", "line")],
        "black_half", "white_half", "demo_spark", "demo_self", "demo_guard", "demo_charge",
        "demo_small", "demo_big", "falling_1", "falling_2", "falling_3", "demo_bridge",
        "demo_dig", "platform", "barrier", "carbon_glimpse", "orbit_watch", "continue_hint",
        "settle", *[f"praise_{step}" for step in TESTS], *[f"{step}_continues" for step, kind, *_ in TUTORIAL if kind == "demo"], *[f"{step}_over" for step in FINISH], "demo_black", "demo_harvest", "demo_bubble", "demo_wall", "hero", "hero_dust", "white_sparks", "black_hole_chips", "harvest_bubble_chips", "camera", "matter", "carbon", "black_hole", "white_caster", "harvest_bubble",
        "harvest_key", "harvest_wood", "wind", "harvest_combo", "inventory", "matter_bubble",
        "carbon_bubble",
        "jump_hole", "dead", "kit", "hand_left", "hand_right", "story", "clock", "stars_1",
        "stars_2", "stars_3", "stars_4", "sky", "hold", "space_hole", "world_speed", "gas", "gas_colour", "births", "ash",
        "nebula", "nebula_colour", "flash", "planet", "planet_dot", "sleeper",
        "wanderer", "void", "core", "seed", "pause_hero", "veil", *FAR_PLANES, "sky_t", "veil_t", "planet_near", "rays_a", "rays_b", "streak", "ghost_0", "ghost_1", "ghost_2", "ghost_3",
        "sleeper_bubble", "whiteout", "whitein", "runaway", "blast", "to_follow", "pause",
        "keeper", "title_load_game", "title_load_game_label", "options", "controls",
        "resume_cover", "skip_cover", *[f"setting_{key}" for key, *_ in OPTIONS], "music", "ambience",
        *[f"{tag}_hums" for tag in BLACK_HOLES], "jump_hole_hums", "space_music"]
TAGS += ["green", "green_bubble", "black_hole_shadow"]
TAGS += ["blue", "blue_bubble", "observatory", "blue_guide", SPACE_FIELD_TAG, "planet_t",
         "planet_near_t", "orbit_zone", "planet_left_watch", "first_planet", "air",
         "planet_ground", "ground", "ground_back", "planet_things", "planet_buried", "planet_buried_deep",
         "cave_far", "cave_far_left", "turn_goes_r", "turn_goes_l",
         "things_far", "things_mid", "things_near", "planet_flora", "planet_vents",
         "planet_mines", "planet_pools", "planet_way", "cave_dark", "cave_exit",
         "planet_landed_watch", "planet_swims_watch", "walks_out"]
TAGS += [name for name in KEPT if name not in TAGS]
TAGS += ([f"blue_cloud_{index}" for index in range(len(NEAR_CLOUDS))] +
         [tag for tag, *_ in ASTEROIDS] + [tag for tag, *_ in WANDERING_HOLES])
TAGS += ([f"cloud_{index}" for index in range(CLOUD_COUNT)] +
         [f"glow_{index}" for index in range(GLOW_COUNT)] +
         [f"burst_{name}" for name, _ in FRAGMENT_COLOURS + [("grey", None)]])
ATLASES = ["sky", "sky_colour", "sky_big", "stars_1", "stars_2", "stars_3", "stars_4", "gas", "gas_colour", "veil", "veil_colour", "hills_far", "hills_near", "cave", "mountains", "mist", "ground_far", "front", "hero",
           "hero_curled", "orb", "black_hole", "rock", "fossil", "barrier", "harvest",
           "inventory", "plain", "font", "glow", "planet", "planet_blue", "planet_bare", "button", "crystal", "crystal_ledge", "ingot", "soft_rect", "plant_branch", "plant_vine", "plant_briar", "plant_root", "plant_split", "plant_tree", "cave_glints",
           "cave_far", "ore", "planet_near", "planet_near_blue", "planet_near_bare", "bang_rays", "bang_core", "flares", "clouds", "colour_ring", "shade", "solid_shadow", "temple_mirror", "temple_eye", "sunbeam", "grille", "city_tower", "gear", "pendulum", "great_clock", "city_guardian", "dusk", "tumbling_blocks", "impossible_block", "impossible_plate", "wanderer", "linked_diamonds", "row", "cave_back", "cave_front"]
ATLASES += sorted({f"far_{bands[0]}" for bands in BIOME_BANDS.values()})
ATLASES += [f"hills_{plane}_{biome}" for biome in sorted(BIOME_BANDS) for plane in ("far", "near")]
ATLASES += sorted(NEW_ART)
ATLASES += [f"prop_{kind}" for kind in PROP_KINDS] + ["waterfall", "geyser", "beam",
                                                     "tree_tall", "watcher", "fresco", "sentinel"]
# The Blue, its Observatory and its fragment.
ACTIONS += ["colours_open", "tier_2_opens", "tier_3_opens", "tier_4_opens", "seek_black", "seek_white", "seek_blue", "seek_green", "perceives",
            "shards_found", "fragment_taken", "blue_owned", "observatory_nears",
            "to_observatory", "dev_observatory", "falls_back_0", "falls_back_1", "debris_hits", "dev_colours", "panorama_on", "panorama_off", "analysis_ping", "dev_world_seed", "dev_forge", "dev_temple", "dev_city", "dev_impossible", "dev_web", "world_seed_nears", "green_taken", "green_owned", "ws_falls_back_0", "ws_falls_back_1", "test_mechanism_wakes", "violet_crosses"]
TAGS += ["blue_sense", "blue_needle", "blue_needle_light", *[f"chest_{colour}" for colour in POWERS[2:9]], *SEEK_TAGS,
         "sight", *[f"phantom_{index}" for index in range(len(OBS_PLATFORMS))], "shards",
         *[f"shard_mark_{index}" for index in range(len(OBS_SHARDS))], "heart", *[f"phantom_{index}_{name}" for index in range(OBS_WELL_FIRST, len(OBS_PLATFORMS)) for name in ("shows", "glows", "holds")],
         "fragment_blue", "blue_name", "blue_line", "fall_dark",
         *[f"fall_{index}" for index in range(len(OBS_FALLS))], "observatory_name",
         "observatory_hint", "observatory_light", "observatory_crystal", "his_pull", "blue_music", "debris_near", "debris_field",
         "goal_green", "goal_yellow", "palette_leaf", "palette_wood", "palette_glow", "planet_outposts", "goal_blue", "blue_shown", "blue_veil", "panorama", "panorama_used", "planet_sentinels", "to_opening", "to_continue", "to_observatory", "watcher", "watcher_ear", "watcher_voices", "analysis", "crash_near", "crash_field", "green_growth", "green_growth_tall", "green_growth_worth", "green_glow", "green_growth_body", "bridge_0", "bridge_1", "ws_fall_dark", "ws_fall_0", "ws_fall_1", "ws_heart", "fragment_green", "ws_flash", "green_name", "green_line", "green_source", "green_source_bubble", "green_source_wide", "green_source_tall", "green_source_worth", "anti_green", "red", "red_aim", "red_beam", "red_tip", "yellow", "yellow_halo", "yellow_reach", "test_mechanism", "orange", "orange_time", "test_wall", "violet", "violet_shift", "plane", "violet_flash", "other_plane", "pink", "pink_linker", "pink_bond", "world_seed_name", "world_seed_hint", "world_seed", "world_seed_gathered", "world_seed_call", "to_world_seed", "ws_dark_out", "voyage_dark_in"]
TAGS += ["look_sky", "look_sun", "look_haze", "look_sunlight", "look_ray_0", "look_ray_1",
         "look_ray_2", "look_foreground", "look_mist_far", "look_mist_mid", "look_mist_near"]
TAGS += sorted({f"look_{plane['name']}{end}" for look in BIOME_LOOKS.values()
                for plane in look["planes"] for end in ("", "_skirt")})
ATLASES += ["look_glow", "look_ray", "look_mist_far", "look_mist_mid", "look_mist_near",
            "look_leaves"]
ATLASES += [f"{biome}_{name}" for biome, look in sorted(BIOME_LOOKS.items())
            for name in (["sky"] if look["sky"] else []) +
            (["foreground"] if look["front"] else []) + ["near_things"] +
            [plane["name"] for plane in look["planes"] if plane["name"] != "near"]]
SCENARIOS = ["walks", "jumps", "terrain", "life_drains", "edges_turn", "assigns_hands", "wheel",
             "hands_harvest", "black_hole", "barrier_catches_rock", "harvest_sorts",
             "inventory_opens", "charged_jump", "dies_and_restarts",
             "tutorial_through", "cannot_walk_early", "powers_in_order",
             "opening", "opening_skips", "pause_stops_everything", "pause_resumes",
             "title_starts", "jumps_sideways", "title_continues", "title_continues_space",
             "stocks_kept", "title_new_game_forgets",
             "options_change", "controls_page", "pause_options", "space_music", "skip_tutorial", "asteroid_landing", "wandering_hole_absorbed", "blue_cloud_gathered", "to_space", "planet_landing", "planet_long_walk", "to_space_away", "back_to_title", "tree_taken", "trees_sway", "observatory_perceives", "observatory_well", "observatory_fragment", "debris_hits", "trees_colour", "watchers_flee", "fragments_kept", "panorama", "sentinel_pushes", "analysis_scans", "rocks_crash", "green_grows", "green_source", "green_anti", "red_laser", "yellow_light", "orange_wears", "violet_crosses", "pink_links", "forge_crosses", "temple_lights", "city_falls", "impossible_crosses", "web_links", "structures_call", "red_precise", "red_hole", "yellow_fusions", "orange_rewind", "orange_clock", "violet_portal", "pink_fusions", "blue_seeks_colours", "white_keeps", "observatory_veils", "ending_plays", "game_ends", "world_seed_crosses", "world_seed_fragment", "world_seed_calls", "world_seed_briars", "world_seed_vine", "world_seed_roots", "world_seed_sap_drains", "forge_guardian", "forge_ingot", "forge_hopper", "forge_fragment", "colours_return", "temple_grille", "temple_shadows", "temple_night", "temple_lens", "temple_fragment", "city_ruins", "city_gears", "city_guardian", "impossible_transfer", "impossible_wanderers", "web_grapple", "web_weight", "web_wind", "web_network", "structures_tier3", "structures_last", "blue_seeks_red_ore", "observatory_wakes_well", "observatory_sky_map", "observatory_guardians", "observatory_echoes",
             "planet_turn", "cave_leads_back", "dies_on_planet", "biomes_of_its_air"]


# A planet's scene (D41): a flat ground, wide, to dig; matter and carbon in it, blue ore when it
# has some. It starts as the opening ends (its pivot): the planet fills the screen and slides down
# out of it, the sky after it, slower and slower; he hangs in front of it, then falls and lands.
# A jump at full charge throws him back to space (the voyage: another place).
PLANET_SCENE_W = 6400
PLANET_PIVOT = ARRIVAL[1] - SKY_SLIDE_TICKS[0]  # the planet out of the screen (the opening's pivot)
PLANET_PULL = ARRIVAL_PULL - SKY_SLIDE_TICKS[0]  # he starts falling
PLANET_SKY_END = SKY_SLIDE_TICKS[1] - SKY_SLIDE_TICKS[0]  # the sky stops: he is down
PLANET_FALL_Y = ARRIVAL_Y - 400  # where he hangs (falling from there, at ARRIVAL_Y as the arrival)
PLANET_LEAVE_Y = TUTORIAL_TOP - 1500  # thrown that high: out of its sky, back in space


# An endless planet (D42): its ground is laid strip by strip around him as he walks, from the
# planet's seed (scatter2d, stable: coming back finds the same ground), each strip a piece of one
# ground drawn in the world's cells (terrain2d world), each one going a little over the next so
# that nothing shows or stops him where they join. No wall at its ends: it has none.
STRIP = 1024  # the width of a strip (a square of its Scatter)
STRIP_OVERLAP = 64  # ... and how far each one goes over the next (more than its smoothing)
STRIP_TOP = -STRIP  # its top, in the sky (above the highest mountain)
# Where what stands on the ground (or lies in it, at a depth under its top) is laid before it
# settles: in the sky, above every mountain, so that it comes down onto the top of the ground.
# Laid in the rock of a mountain, it went up to the first open place: a cave (Martin: trees in
# caves, under the ground).
SURFACE_SEARCH = STRIP_TOP + 40
PLANET_DEPTH = 2400  # how deep its ground goes under GROUND_Y
DEEP_LOW, DEEP_HIGH = 600, 1700  # the white crystals and the blue ore: this deep under its top
DEEPEST = 2300  # ... and, as many again, from DEEP_HIGH to this deep
STRIP_BOTTOM = GROUND_Y + PLANET_DEPTH
GROUND_REACH = 3200  # strips laid this far from him, across ...
GROUND_FORGET = 4800  # ... and forgotten (with what was dug in them) beyond this
# The ground's one grid (sliding_ground): this wide, centred on him, moved along by this many
# columns (whole pictures) when he is that far from its middle. Its edges stay between 3 584 and
# 4 608 from him: further than the things laid (GROUND_REACH), nearer than they are forgotten
# (GROUND_FORGET): a reservoir's columns always go before it does.
GROUND_WINDOW = 8192
GROUND_SLIDE = 64
THINGS_FIELD = "planet_things"  # ... of what lies on the ground
BURIED_FIELD = "planet_buried"  # ... of what is in it
DEEP_FIELD = "planet_buried_deep"  # ... and of what is deeper still

# The biomes (D42): one per scene of a planet, between two turns. Each has its ground (the numbers
# of its terrain2d.Terrain, in cells of 8 units) and how often a turn (or a landing) leads to it.
# The rare one holds the resource seen from space (the blue ore): never where he lands, about
# one scene in four after a turn, and only on a planet that has it.
BIOMES = {
    # Rolling hills over a few caves.
    "plain": {"weight": 1, "pools": ("water", 0.25, 1, 1), "ground": {
        "amplitude": 3.0, "wavelength": 70, "relief": 22, "relief_wavelength": 520,
        "caves": 0.22, "cave_size": 18, "cave_depth": 14, "tunnels": 0.35, "tunnel_size": 90}},
    # Caverns open to the sky, galleries everywhere.
    "caverns": {"weight": 1, "pools": ("water", 0.6, 0.3, 1), "ground": {
        "amplitude": 4.0, "wavelength": 60, "relief": 18, "relief_wavelength": 400,
        "caves": 0.5, "cave_size": 26, "cave_depth": 3, "tunnels": 0.7, "tunnel_size": 70}},
    # Mountains: high slopes, cliffs, deep valleys.
    "highlands": {"weight": 1, "pools": ("water", 0.45, 1, 0.5), "ground": {
        "amplitude": 9.0, "wavelength": 45, "relief": 85, "relief_wavelength": 280,
        "caves": 0.2, "cave_size": 20, "cave_depth": 20, "tunnels": 0.3, "tunnel_size": 80}},
    # Hollows that hold water: ponds, pools.
    "lakes": {"weight": 1, "pools": ("water", 0.85, 1, 0.4), "ground": {
        "amplitude": 5.0, "wavelength": 80, "relief": 32, "relief_wavelength": 240,
        "caves": 0.15, "cave_size": 18, "cave_depth": 16, "tunnels": 0.25, "tunnel_size": 90}},
    # Fire: steep cones, lava in the hollows, cracked rock.
    "volcanic": {"weight": 1, "pools": ("lava", 0.6, 1, 0.5), "ground": {
        "amplitude": 6.0, "wavelength": 40, "relief": 55, "relief_wavelength": 330,
        "caves": 0.3, "cave_size": 16, "cave_depth": 10, "tunnels": 0.2, "tunnel_size": 60}},
    # Gentle ground under trees and roots.
    "forest": {"weight": 1, "pools": ("water", 0.4, 1, 0.3), "ground": {
        "amplitude": 3.0, "wavelength": 90, "relief": 15, "relief_wavelength": 600,
        "caves": 0.15, "cave_size": 18, "cave_depth": 16, "tunnels": 0.25, "tunnel_size": 100}},
    # Old mines: long straight-ish galleries under the hills.
    "mines": {"weight": 1, "pools": ("water", 0.4, 0.2, 1), "ground": {
        "amplitude": 3.0, "wavelength": 70, "relief": 20, "relief_wavelength": 450,
        "caves": 0.1, "cave_size": 16, "cave_depth": 14, "tunnels": 0.9, "tunnel_size": 130}},
    # The rare one: veins and crystal caves where the blue ore is.
    "veins": {"rare": True, "weight": 0, "pools": ("water", 0.25, 0.3, 1), "ground": {
        "amplitude": 4.0, "wavelength": 50, "relief": 30, "relief_wavelength": 360,
        "caves": 0.4, "cave_size": 22, "cave_depth": 6, "tunnels": 0.45, "tunnel_size": 80}},
}
COMMON_BIOMES = [name for name, biome in BIOMES.items() if not biome.get("rare")]
RARE_BIOMES = [name for name, biome in BIOMES.items() if biome.get("rare")]
# The weight of the rare biome on a planet that has it: one turn in four leads to it.
RARE_WEIGHT = sum(BIOMES[name]["weight"] for name in COMMON_BIOMES) / 3
ACTIONS += ([f"to_planet_{biome}" for biome in COMMON_BIOMES] +
            [f"to_turn_{biome}{suffix}" for suffix in ("", "_left") for biome in BIOMES] +
            [f"back_is_{biome}" for biome in BIOMES])
TAGS += ([f"land_{biome}" for biome in COMMON_BIOMES] +
         [f"turn_to_{biome}{suffix}" for suffix in ("", "_left") for biome in BIOMES] +
         [f"back_to_{biome}" for biome in BIOMES] +
         [f"back_is_{biome}_watch" for biome in BIOMES] + ["back_none_watch", "turn_watch"])
# The liquids (terrain2d.Liquid), black and white until their colour comes back: water, dark
# and clear, its surface lit; lava, pale and glowing (unlit), that burns (his reserves drain
# fast while he is in it). He floats in water (its lift beats his gravity), not in lava. No sea:
# small reservoirs only (Martin, 1 December 2026), each a set amount of liquid in its hollow,
# that pours into what is dug under it.
LIQUIDS = {
    "water": {"drag": 2.5, "lift": 2100, "layers": ["hero"], "layer": LAYERS["hero"] + 1,
              "pixels": 4, "red": 96, "green": 106, "blue": 122, "alpha": 170, "top_red": 214,
              "top_green": 222, "top_blue": 234, "top_alpha": 240, "surface": 5},
    "lava": {"drag": 4.0, "lift": 600, "layers": ["hero"], "layer": LAYERS["hero"] + 1,
             "pixels": 4, "red": 150, "green": 150, "blue": 146, "alpha": 235, "top_red": 250,
             "top_green": 250, "top_blue": 244, "top_alpha": 255, "surface": 10, "unlit": True},
}
LAVA_DRAIN = LIFE_DRAIN * 40  # in lava, his body wears away forty times as fast
PLANET_SEED = 21  # the seed of a planet played on its own (a scenario): a new one is drawn on entry
PLANET_SEED_MAX = 999999  # seeds drawn between 1 and this (exact as the f32 of a Bind)

# The caves (D42; Martin, 7 December 2026): a biome is a stretch of ground with a cave at each
# end, BIOME_LONG apart; the one he lands in from space is twice as long, he lands in its middle,
# so that either way it lasts as long as the others. Each cave is the mouth of a cliff at the
# edge of the screen: he walks in front of its face, then behind its near rock, and is gone. The
# one he comes out of leads back: to the biome he came from, made again (a new seed).
BIOME_LONG = 18000  # a biome's length, world units (about 75 seconds of walking)
CAVE_EDGE = 120  # the screen stops with a cave's passage this far inside its edge
CAVE_FLAT = 860  # the flat, whole floor under a cave, world units wide
CAVE_EXIT_GAP = 36  # he comes out of a cave this far beside its passage (behind its near rock)
CLIFF_W = 1300  # a cave's pictures: world units wide ...
CLIFF_UP = 1200  # ... and high above its floor (the whole height of the screen, and more) ...
CLIFF_DOWN = 40  # ... and a little under it, fading into the ground
CLIFF_IN = 330  # its passage, this far in from its open side: he is gone there
CLIFF_FRONT = 250  # the rock in front of him starts this far in (he walks behind it)
CLIFF_PX = 0.75  # pixels of its pictures to a world unit


def cave_cliff():
    """A cave in a cliff that takes the whole height of the screen, for a way out on the right
    (flipped for one on the left): its back, the cliff's face with the mouth of the cave, a dark
    arch he walks in front of; and its front, the near side of the rock, that he walks behind
    and is hidden by (then the dark, and the next place)."""
    w, h = int(CLIFF_W * CLIFF_PX), int((CLIFF_UP + CLIFF_DOWN) * CLIFF_PX)
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    u, v = x / CLIFF_PX, y / CLIFF_PX - CLIFF_UP  # world units; v 0 at the floor, up negative
    rng = np.random.default_rng(73)

    def ragged(seed, size, scale):
        """A rough line along the height: units out, about -scale to scale."""
        line = np.random.default_rng(seed).normal(0, 1, h + 64)
        line = blur(line[None, :], size)[0][32:32 + h]
        return (line / (np.abs(line).max() + 1e-6) * scale)[:, None]

    grain = noise(w, h, 74, ((64, 1.0), (24, 0.5), (8, 0.25))) - 0.5
    under = np.clip(-v / 900.0, 0, 1)  # 0 at the floor, 1 high up
    # The face of the cliff: leaning back as it goes up, an overhang over the mouth, rough.
    face = 36 + 70 * under ** 1.5 - 26 * np.exp(-((v + 470) / 90) ** 2) + ragged(75, 6, 18)
    rock = u > face
    # The mouth: a tall arch from the floor, a little off its middle, its edge rough.
    wobble = blur(rng.normal(0, 1, (h, w)), 10) * 0.25
    mouth = (((u - 205) / 150) ** 2 + (np.minimum(v, 0) / 390) ** 2 + wobble) < 1.0
    mouth &= v < 8
    rock_f = blur(rock.astype(np.float64), 1.5)
    mouth_f = blur(mouth.astype(np.float64), 2.0)
    # The rock: dark, lit along its face (the sky's light), a few cracks and ledges.
    lit = np.clip(rock_f - blur(rock_f, 7), 0, 1) * 4.0 * np.clip((face + 60 - u) / 30, 0, 1)
    lit *= np.clip(-v / 50, 0, 1)  # no light under the floor: the face goes into the ground
    ledges = blur(np.clip(grain * 3 - 0.6, 0, 1), 2)  # a few lighter knots
    shade = 22 + 14 * grain + 10 * ledges + 120 * lit
    # Inside the mouth: black, a little grey at its rim only.
    deep = np.clip((u - face - 20) / 160, 0, 1)
    inside = 14 * (1 - deep) * np.clip(1 + v / 390, 0, 1)
    back_value = shade * (1 - mouth_f) + inside * mouth_f
    back_alpha = np.clip(np.maximum(rock_f, mouth_f), 0, 1)
    # Under the floor it fades into the ground.
    fade = np.clip(1 - v / CLIFF_DOWN, 0, 1)
    back_alpha *= fade
    back = to_image(np.dstack([back_value] * 3), back_alpha)
    # The front: the near side of the rock, darker (nearer, against the light), its edge rough,
    # a foot of fallen stones at the floor.
    edge = CLIFF_FRONT + ragged(76, 5, 14) + 34 * np.exp(-((v + 10) / 50) ** 2) * (
        1 - 2 * np.exp(-((v + 60) / 25) ** 2)) + 10 * under
    front_f = blur((u > edge).astype(np.float64), 1.2)
    rim = np.clip(front_f - blur(front_f, 5), 0, 1) * 3.0 * np.clip((edge + 40 - u) / 20, 0, 1)
    rim *= np.clip(-v / 50, 0, 1)
    front_value = 10 + 8 * grain + 60 * rim
    front = to_image(np.dstack([front_value] * 3), front_f * fade)
    return back, front


CAVE_SEEN_Y = 260  # a cave stops the screen only when it is about as high as he is: in the view
# (Martin: the screen stopped for a cave out of sight, far below or above him)


def cave_base():
    """The ground under a cave made flat and whole, and the air over its floor cleared (lasting
    shapes, settled where the cave is): a mound filled under it, a cut over it, both with sloping
    sides (terrain2d.Shape slope), so that no straight wall shows where they meet a slope
    (Martin, 7 December 2026). Its floor is CAVE_FLAT wide."""
    made = []
    for kind, offset, height, fill, slope in (("cave_floor", 300, 600, True, 1.0),
                                              ("cave_room", -350, 700, False, -1.0)):
        made.append({"name": kind.split("_")[1], "components": {
            "transform2d.Position": {"x": 0, "y": 0},
            # Its width halfway down: CAVE_FLAT at the floor, wider away from it.
            "terrain2d.Shape": {"width": CAVE_FLAT + height, "height": height, "fill": fill,
                                "slope": slope, "layers": ["ground", "back"], "lasting": True},
            "terrain2d.Settle": {"layers": ["ground"], "reach": 8000, "offset_y": offset}}})
    return made


def cave_prefab(side):
    """A cave (prefab), its Position its passage on its floor: a way out on the right (side 1: he
    goes into it walking right) or on the left (-1: its pictures flipped). Its back (the cliff's
    face and the dark of its mouth) is behind him, its near rock in front of him; its passage,
    tall (he cannot jump over it), behind that rock, takes him to another place. It stops the
    screen (camera2d.CameraStop) with its passage CAVE_EDGE inside the edge: walking to it, he
    goes to the edge of a still screen and in."""
    flip = side < 0
    pivot = CLIFF_IN / CLIFF_W

    def picture(atlas, layer):
        return {"atlas": atlas, "width": CLIFF_W, "height": CLIFF_UP + CLIFF_DOWN,
                "layer": layer, "pivot_x": round(1 - pivot if flip else pivot, 4),
                "pivot_y": round(CLIFF_UP / (CLIFF_UP + CLIFF_DOWN), 4), "flip_x": flip,
                "red": 140, "green": 140, "blue": 146}
    return {"schema_version": 1, "name": "cave_left" if flip else "cave_right", "components": {
        "sprite2d.Sprite": picture("cave_back", LAYERS["hero"] - 2),
        # Only beside it: far under it (in a tunnel, a cave of the ground), the screen goes on.
        "camera2d.CameraStop": {"reach": 1400, "margin": CAVE_EDGE, "reach_y": CAVE_SEEN_Y},
        "terrain2d.Settle": {"layers": ["ground"], "reach": 8000, "offset_y": 16,
                             "keep": True, "fall": THING_FALL}},
        # Its passage does not reach under its floor (under a cave, far, nothing took him away:
        # Martin).
        "parts": cave_base() + [
            part_at({"sprite2d.Sprite": picture("cave_front", LAYERS["hero"] + 4)}, 0, 0),
            part_at({"collision2d.Collider": {"width": 24, "height": 900, "layer": ["turn"],
                                              "mask": []}}, 0, -450)]}


def without_position(components):
    return {key: value for key, value in components.items() if key != "transform2d.Position"}


def part_at(components, x, y):
    """A part of a prefab at (x, y) from its middle, following it."""
    return {"components": {**without_position(components),
                           "transform2d.Position": {"x": x, "y": y},
                           "transform2d.Attach": {"offset_x": x, "offset_y": y}}}


def sliding_ground(biome):
    """The ground of a biome (endless, D42): one grid for all of it, that goes with him
    (terrain2d follow, slide: its cells move along as he walks, those that come made from the
    planet's seed), and its back wall, the same, never dug (what is dug shows it). One grid, no
    strips side by side: no seam (Martin, 2 December 2026: water stopped, invisible ground, cut
    pictures where strips met)."""
    numbers = dict(BIOMES[biome]["ground"], world=True, seed=0, hard_rows=8, climb=20,
                   follow="hero", slide=GROUND_SLIDE)
    height = STRIP_BOTTOM - STRIP_TOP
    left = LANDING_X - GROUND_WINDOW / 2
    ground = terrain_entity("ground", left, STRIP_TOP, GROUND_WINDOW, height, GROUND_Y, numbers)
    ground["components"]["terrain2d.Terrain"]["surface"] = GROUND_Y / TERRAIN_CELL
    ground["components"]["tag.Tag"] = {"tag": "ground"}
    back_numbers = {key: value for key, value in numbers.items()
                    if key not in ("caves", "tunnels", "climb")}
    back = terrain_entity("ground_back", left, STRIP_TOP, GROUND_WINDOW, height, GROUND_Y,
                          dict(back_numbers, layer=["back"]))
    back["components"]["terrain2d.Terrain"].update({
        "surface": GROUND_Y / TERRAIN_CELL, "smooth": 0, "stick": False, "crumble": 0})
    back["components"]["terrain2d.Look"].update({
        "layer": LAYERS["ground"] - 6, "pixels": 3, "red": 40, "green": 40, "blue": 45,
        "top_red": 50, "top_green": 50, "top_blue": 56, "lip": 4, "grain": 0.18, "smooth": 3})
    back["components"]["tag.Tag"] = {"tag": "ground_back"}
    # Its look (D45): the biome's ground and back wall, if it has one.
    look = BIOME_LOOKS.get(biome, {})
    ground["components"]["terrain2d.Look"].update(look.get("ground", {}))
    back["components"]["terrain2d.Look"].update(look.get("back", {}))
    # The planet's seed makes its ground (a new seed: another world, made again).
    seeds = [bind(f"{tag}_seeded", "planet_seed", "rules.Number.value", "terrain2d.Terrain.seed",
                  0, PLANET_SEED_MAX, 0, PLANET_SEED_MAX, 1, onto=tag)
             for tag in ("ground", "ground_back")]
    return [ground, back] + seeds


POOL_SIZES = (70, 110)  # the radius of a reservoir's hollow
POOLS_FIELD = "planet_pools"


def pool_prefab(kind, place, radius):
    """A reservoir (prefab): a hollow carved in every strip it is in (lasting), and the liquid
    that lies at its bottom. At the surface, a pond: the hollow's middle a little under the top
    of the ground, the liquid three quarters of what it holds under it; under, a pool in a cave
    (its depth drawn by its field), filled to under half."""
    surface = place == "surface"
    volume = round((1.83 if surface else 1.41) * radius * radius / TERRAIN_CELL ** 2)
    return {"schema_version": 1, "name": f"pool_{kind}_{place}_{radius}", "components": {
        "terrain2d.Shape": {"radius": radius, "fill": False, "layers": ["ground"],
                            "lasting": True},
        "terrain2d.Liquid": dict(LIQUIDS[kind], volume=volume, ground=["ground"]),
        "terrain2d.Settle": {"layers": ["ground"], "reach": 3000,
                             "offset_y": round(0.45 * radius) if surface else 700},
        "scatter2d.Placed": {"room": radius + 80}}}


POOL_PREFABS = [pool_prefab(kind, place, radius) for kind in ("water", "lava")
                for place in ("surface", "under") for radius in POOL_SIZES]


def planet_pools(biome):
    """The reservoirs of a biome (D42): at most one in a strip of the ground (never across two),
    a pond at its surface or a pool in a cave under it."""
    kind, chance, surface, under = BIOMES[biome]["pools"]
    made = [field_of(POOLS_FIELD, STRIP, GROUND_REACH, GROUND_FORGET, chance, PLANET_SEED + 7, 1,
                     SURFACE_SEARCH, flat=True),
            seeded(POOLS_FIELD, 7)]
    for radius in POOL_SIZES:
        made.append(choice(f"pool_surface_{radius}", POOLS_FIELD,
                           f"pool_{kind}_surface_{radius}", surface, room=radius + 80))
        made.append(choice(f"pool_under_{radius}", POOLS_FIELD, f"pool_{kind}_under_{radius}",
                           under, room=radius + 80, field="terrain2d.Settle.offset_y", low=300,
                           high=1500))
    return made


def lying_prefab(name, made, settle_y):
    """A thing laid on (or in) the planet's ground by one of its Scatters: settled on the ground
    when settle_y is given (its middle that far over the top of the ground), left where it is
    otherwise."""
    components = without_position(made["components"])
    components["scatter2d.Placed"] = {"room": 40}
    if settle_y is not None:
        components["terrain2d.Settle"] = {"layers": ["ground"], "reach": 3000,
                                          "offset_y": -settle_y, "keep": True,
                                          "fall": THING_FALL}
    return {"schema_version": 1, "name": name, "components": components}


def cluster_prefab(name, crystals, settle_y, middle_index):
    """Crystals that stay together (a deposit), as one prefab: one of them, the others its
    parts."""
    middle = crystals[middle_index]
    mx = middle["components"]["transform2d.Position"]["x"]
    my = middle["components"]["transform2d.Position"]["y"]
    prefab = lying_prefab(name, middle, settle_y)
    prefab["parts"] = [part_at(made["components"],
                               made["components"]["transform2d.Position"]["x"] - mx,
                               made["components"]["transform2d.Position"]["y"] - my)
                       for made in crystals if made is not middle]
    return prefab


def buried_settled(prefab, cling=True):
    """A buried thing (D43, Martin, 2 December 2026): settled under the top of the ground (its
    depth drawn by its field), following the land; where that is in a cave, it holds to the
    nearest side of it, turned to it (floor, wall or ceiling), or with cling off, goes down into
    the rock."""
    prefab["components"]["terrain2d.Settle"] = {"layers": ["ground"], "reach": 3000,
                                                "offset_y": 200, "embed": not cling,
                                                "cling": cling}
    prefab["components"]["transform2d.Rotation"] = {}
    prefab["components"]["scatter2d.Placed"] = {"room": 20}
    return prefab


BLUE_ORE_SIZE = 46  # bigger than the grey ore: seen for what it is


def buried_prefabs():
    """What is in the ground: a stone of matter, a crystal of carbon, a fossil (just under the
    top, now and then out on it), and the blue ore of the planets that have it (D41): bright
    blue, glowing, sparkling, deep in the rare biome."""
    matter = buried(GROUND_Y, 700)[0]
    carbon = deposit("buried", 0, 0, count=1, amount=20)[0]
    fossil = fossil_entity("fossil", 0, 0)
    for name in ("collision2d.Body", "collision2d.Blocked", "gravity2d.Gravity",
                 "transform2d.Velocity"):
        fossil["components"].pop(name, None)  # in the rock, it stays (dug out: harvested)
    ores = [glowing_ore("blue_ore", "blue", BLUE, BLUE_CRYSTAL_AMOUNT, (150, 200, 255))] + [
        glowing_ore(name, kind, POWER_COLOURS[kind], amount)
        for name, kind, amount, _ in COLOUR_ORES]
    return [buried_settled(lying_prefab("ore_buried", matter, None)),
            buried_settled(lying_prefab("crystal_buried", carbon, None)),
            buried_settled(lying_prefab("fossil_buried", fossil, None), cling=False)] + [
        buried_settled(lying_prefab(ore["name"], ore, None)) for ore in ores]


# The ores of the other colours in the ground of the planets (fiches, "Où la trouver"): the
# unstable matter of the Red in the volcanoes, the exotic matter of the Violet in the rifts of the
# caverns and of the mines. (name, kind, amount of one, the biomes that have it and its weight.)
COLOUR_ORES = [("unstable_ore", "red", 8, {"volcanic": 1.4}),
               ("exotic_ore", "violet", 8, {"caverns": 0.8, "mines": 0.8})]


def glowing_ore(name, kind, tint, amount, spark=None):
    """An ore of a colour in the ground: a crystal of its colour, glowing, sparkling; the harvest
    or a black hole takes it (the Blue with that colour finds it)."""
    spark = spark or tuple(min(255, round(c * 0.6 + 110)) for c in tint)
    made = entity(name, 0, 0, {
        "sprite2d.Sprite": {"atlas": "crystal", "width": BLUE_ORE_SIZE,
                            "height": BLUE_ORE_SIZE, "layer": LAYERS["hero"] - 3,
                            "unlit": True, "red": tint[0], "green": tint[1],
                            "blue": tint[2]},
        "collision2d.Collider": {"width": 26, "height": 26, "layer": ["rock"], "mask": []},
        "attractor2d.Absorbable": {"mass": 10},
        "reserve.Yield": {"kind": kind, "amount": amount},
        "light2d.Light": {"radius": 150, "red": tint[0], "green": tint[1], "blue": tint[2],
                          "intensity": 0.8, "flicker": 0.2, "flicker_speed": 1.4},
        "particles2d.Emitter": {"rate": 3, "lifetime": 1.4, "lifetime_spread": 0.4,
                                "speed": 14, "speed_spread": 8, "spread": 360, "size": 4,
                                "end_size": 1, "red": spark[0], "green": spark[1],
                                "blue": spark[2], "alpha": 230, "fade": True, "additive": True,
                                "unlit": True, "layer": LAYERS["hero"] - 2, "area_width": 30,
                                "area_height": 30, "max": 8}})
    if kind != "blue":
        made["components"]["tag.Tag"] = {"tag": f"seek_{kind}"}
    return made


PLANET_PREFABS = ([cave_prefab(1), cave_prefab(-1)] +
                  POOL_PREFABS +
                  [lying_prefab("rock_lying", rock_entity("rock", 0, 0), 11),
                   lying_prefab("fossil_lying", fossil_entity("fossil", 0, 0), 11)] +
                  buried_prefabs())
PREFAB_LIST += PLANET_PREFABS
PREFAB_LIST += [near_prefab(biome) for biome in sorted(BIOME_LOOKS)]
PREFAB_LIST += [thing_prefab(plane, kind) for plane, kind in THING_PREFABS]
PREFAB_LIST += ([flora_prefab(kind) for kind in FLORA_KINDS] +
                [tree_prefab(kind, "front") for kind in TREES] +
                [tree_piece_prefab("front"), tree_piece_prefab("back"), vent_prefab(),
                                                     mine_prefab()])


def field_of(tag, cell, reach, forget, chance, seed, rows, top, exact=False, flat=False):
    """A Scatter of the planet around him: stable (coming back finds the same), on rows of
    squares from top down."""
    return entity(tag, 0, 0, {
        "tag.Tag": {"tag": tag},
        "scatter2d.Scatter": {"target": "hero", "cell": cell, "reach": reach, "forget": forget,
                              "chance": chance, "seed": seed, "stable": True, "exact": exact,
                              "rows": rows, "top": top, "flat": flat}})


def choice(name, scatter, prefab, weight, room=40, share=None, **numbers):
    """A Choice of a Scatter: numbers may say which field of the thing gets a number between low
    and high (field, low, high)."""
    made = {"scatter": scatter, "prefab": prefab, "weight": weight, "room": room, **numbers}
    if share:
        made["share"] = share
    return {"name": name, "components": {"scatter2d.Choice": made}}


def has_air(biome):
    """Whether a biome has an atmosphere: a sky of its own (without, space shows)."""
    return BIOME_LOOKS[biome]["sky"] is not None


def of_its_air(chance, biome):
    """A Chance for a biome that can only be chosen on a planet of its kind: with an atmosphere
    (planet_air 1) or without (0). The rare biome is chosen by planet_rich instead."""
    weight = BIOMES[biome]["weight"]
    low, high = (0, weight) if has_air(biome) else (weight, 0)
    return bind(f"{chance}_air", "planet_air", "rules.Number.value", "rules.Chance.weight",
                0, 1, low, high, 1, onto=chance)


def planet_holders(biome=None):
    """What a planet is, kept from scene to scene while he is on it (scene_switch.Persistent): its
    seed (drawn as he enters it, again at each turn: another place of it), whether it has the
    rare resource (its rare biome can then be found), whether it has an atmosphere and which of
    its pictures shows it. Played on its own, a biome's scene is on a planet of its kind."""
    air = 1 if biome is None or has_air(biome) else 0
    return [entity("planet_seed", 0, 0, {"tag.Tag": {"tag": "planet_seed"},
                                         "rules.Number": {"value": PLANET_SEED}}),
            entity("planet_rich", 0, 0, {"tag.Tag": {"tag": "planet_rich"},
                                         "rules.Number": {"value": 0}}),
            entity("planet_air", 0, 0, {"tag.Tag": {"tag": "planet_air"},
                                        "rules.Number": {"value": air}}),
            entity("planet_look", 0, 0, {"tag.Tag": {"tag": "planet_look"},
                                         "rules.Number": {"value": 0 if air else 2}}),
            # The way he walks (1 right, -1 left): he comes out of a cave the same way.
            entity("planet_way", 0, 0, {"tag.Tag": {"tag": "planet_way"},
                                        "rules.Number": {"value": 1}}),
            # The biome he leaves by a cave (its place in BIOMES from 1; 0 none yet): the cave he
            # comes out of leads back to it.
            entity("planet_before", 0, 0, {"tag.Tag": {"tag": "planet_before"},
                                           "rules.Number": {"value": 0}})]


def seeded(field, offset):
    """The seed of a Scatter of the planet: the planet's, plus offset (each its own numbers)."""
    return bind(f"{field}_seeded", "planet_seed", "rules.Number.value", "scatter2d.Scatter.seed",
                0, PLANET_SEED_MAX, offset, PLANET_SEED_MAX + offset, 1, onto=field)


def planet_ground(biome):
    """The ground of a planet in a biome (endless, D42) and what is on it and in it, laid as he
    goes from the planet's seed. The blue ore only in the rare biome."""
    made = sliding_ground(biome) + [
            # Now and then a stone or a fossil out on its ground (most are in it).
            # (Fossils half as many as at first: Martin, 3 December 2026; the stones as many.)
            field_of(THINGS_FIELD, 260, GROUND_REACH - 600, GROUND_FORGET, 0.2625,
                     PLANET_SEED + 1, 1, SURFACE_SEARCH),
            choice("things_rock", THINGS_FIELD, "rock_lying", 3),
            choice("things_fossil", THINGS_FIELD, "fossil_lying", 0.5),
            # In it (D43): fossils just under its top; matter, carbon and blue ore deeper, in the
            # rock or on the floor, the walls and the ceilings of its caves. Half as many as at
            # first (Martin, 3 December 2026).
            field_of(BURIED_FIELD, 50, GROUND_REACH - 600, GROUND_FORGET, 0.4, PLANET_SEED + 2,
                     1, SURFACE_SEARCH, flat=True)]
    # The white crystals (carbon) and the blue ore deep down: he has to dig well down for them
    # (Martin, 2 December 2026); the matter's stones from a little under the top.
    buried_kinds = [("buried_ore", "ore_buried", 1.2, 140, 1300),
                    ("buried_crystal", "crystal_buried", 1, DEEP_LOW, DEEP_HIGH),
                    ("buried_fossil", "fossil_buried", 0.6, 20, 90)]
    if BIOMES[biome].get("rare"):
        # The blue ore (D41, D42): plenty, here only.
        buried_kinds.append(("buried_blue", "blue_ore", 1.4, DEEP_LOW, DEEP_HIGH))
    # The ores of the other colours, in their biomes (COLOUR_ORES).
    buried_kinds += [(f"buried_{kind}", name, biomes[biome], DEEP_LOW, DEEP_HIGH)
                     for name, kind, _, biomes in COLOUR_ORES if biome in biomes]
    made += [choice(name, BURIED_FIELD, prefab, weight, room=20,
                    field="terrain2d.Settle.offset_y", low=low, high=high)
             for name, prefab, weight, low, high in buried_kinds]
    # And as many again further down, to the bottom of its ground (Martin: going down, fewer
    # and fewer, then none at all).
    deep_kinds = [(name, prefab, weight, max(low, DEEP_HIGH), DEEPEST)
                  for name, prefab, weight, low, high in buried_kinds if high >= DEEP_LOW]
    made += [field_of(DEEP_FIELD, 50, GROUND_REACH - 600, GROUND_FORGET, 0.4, PLANET_SEED + 4,
                      1, SURFACE_SEARCH, flat=True)]
    made += [choice(f"{name}_deep", DEEP_FIELD, prefab, weight, room=20,
                    field="terrain2d.Settle.offset_y", low=low, high=high)
             for name, prefab, weight, low, high in deep_kinds]
    return made + [seeded(THINGS_FIELD, 1), seeded(BURIED_FIELD, 2), seeded(DEEP_FIELD, 4)]


TURN_TICKS = 40  # hidden behind its rock, this long: the screen going dark, then the next place
TURN_IN_Y = STRIP_TOP + 260  # after a turn, he falls from here, in the dark, to the new ground
TURN_LAYERS = 128  # the bit of turn_near in the layers of his contacts; turn is the next


def raw_watch(name, source, field, action, low=-1e9, high=1e9, once=False, tag=None):
    made = {"name": name, "components": {"rules.Watch": {
        "source": source, "own": False, "field": field, "min": low, "max": high,
        "action": action, "once": once}}}
    if tag:
        made["components"]["tag.Tag"] = {"tag": tag}
    return made


def caves(landing, side):
    """The two caves of a biome (D42): from space (landing), BIOME_LONG on each side of where he
    lands; after a turn (side: the way he walks, 1 right), the one he comes out of just behind
    him, at the edge of the screen, and the next one BIOME_LONG ahead."""
    def cave(name, x, way):
        return {"name": name, "prefab": "cave_right" if way > 0 else "cave_left",
                "components": {"transform2d.Position": {"x": x, "y": TURN_IN_Y},
                               "tag.Tag": {"tag": name}}}
    if landing:
        return [cave("cave_far", LANDING_X + BIOME_LONG, 1),
                cave("cave_far_left", LANDING_X - BIOME_LONG, -1)]
    return [cave("cave_exit", LANDING_X - side * CAVE_EXIT_GAP, -side),
            cave("cave_far", LANDING_X + side * BIOME_LONG, side)]


def turn_out(biome, landing, side):
    """Into a cave (D42; Martin, 7 December 2026): hidden by its near rock, he touches its
    passage; the screen goes dark; then another place of the same planet, from a new seed. The
    way he walks (planet_way) says which cave it is: ahead, a biome at random (a common one, or
    its rare one if it has the rare resource, planet_rich, about one turn in four); behind him
    (the one he came out of), the biome he came from (planet_before), made again. From space,
    both lead on at random. He comes out of the next one walking the same way."""
    here = list(BIOMES).index(biome) + 1
    made = [
        raw_watch("turn_watch", "hero", "collision2d.Contacts.layers", "turning",
                  low=1e9, once=True, tag="turn_watch"),
        # Armed only once he has left the last cave's passage (kept from the last scene, his
        # contacts still hold it for a tick: he would be taken on at once).
        track("turn_watch_armed", "turn_watch", "rules.Watch.min",
              [(0, 1e9), (10, 1e9), (11, 2 * TURN_LAYERS)], smooth=False),
        raw_watch("goes_right_watch", "hero", "transform2d.Velocity.x", "goes_right", low=1),
        raw_watch("goes_left_watch", "hero", "transform2d.Velocity.x", "goes_left", high=-1),
        on("way_right", "goes_right", "planet_way", "rules.Number.value", 1),
        on("way_left", "goes_left", "planet_way", "rules.Number.value", -1),
        track("into_the_dark", "hero", "sprite2d.Sprite.alpha",
              [(0, 255), (TURN_TICKS - 6, 0)], start="turning", let_go=True),
        track("glow_into_the_dark", "hero", "light2d.Light.radius",
              [(0, HERO_GLOW), (TURN_TICKS - 6, 0)], start="turning", let_go=True),
        track("cave_darkens", "cave_dark", "sprite2d.Sprite.alpha",
              [(0, 0), (6, 0), (TURN_TICKS, 255)], start="turning", let_go=True),
        # In, he stops behind the rock: he does not walk on past its passage (the screen would
        # turn to the cave's other side, the one its CameraStop holds it from).
        on("turn_stops", "turning", "hero", "action_control.Controlled.horizontal", 0),
        on("turn_stands", "turning", "hero", "transform2d.Velocity.x", 0)]
    # Into the cave on his right or on his left: only the press of the way he walks counts.
    for way, word, other in (("r", "goes_right", "goes_left"), ("l", "goes_left", "goes_right")):
        made += [
            {"name": f"turn_goes_{way}", "components": {
                "tag.Tag": {"tag": f"turn_goes_{way}"},
                "rules.Press": {"start": "turning", "action": f"turn_pick_{way}",
                                "value": 1 if (way == "r") == (side > 0) else 0,
                                "delay": TURN_TICKS + 4, "ticks": 2}}},
            on(f"turn_goes_{way}_on", word, f"turn_goes_{way}", "rules.Press.value", 1),
            on(f"turn_goes_{way}_off", other, f"turn_goes_{way}", "rules.Press.value", 0),
            {"name": f"turn_reseeds_{way}", "components": {"rules.OnAction": {
                "action": f"turn_pick_{way}", "source": "planet_seed",
                "field": "rules.Number.value", "value": 1, "high": PLANET_SEED_MAX,
                "random": True}}},
            # Where he leaves from, for the cave he comes out of.
            on(f"before_{way}", f"turn_pick_{way}", "planet_before", "rules.Number.value", here)]
    ahead = ["r", "l"] if landing else ["r" if side > 0 else "l"]
    back = None if landing else ("l" if side > 0 else "r")
    for index, to in enumerate(BIOMES, start=1):
        for way in ahead:
            suffix = "" if way == "r" else "_left"
            name = f"turn_to_{to}{suffix}"
            made.append({"name": name, "components": {
                "tag.Tag": {"tag": name},
                "rules.Chance": {"start": f"turn_pick_{way}", "action": f"to_turn_{to}{suffix}",
                                 "weight": BIOMES[to]["weight"]}}})
            if BIOMES[to].get("rare"):
                made.append(bind(f"{name}_rich", "planet_rich", "rules.Number.value",
                                 "rules.Chance.weight", 0, 1, 0, RARE_WEIGHT, 1, onto=name))
            else:
                made.append(of_its_air(name, to))
        if back:
            # Back the way he came: only the biome he came from (his own when none is known).
            # Read as the scene starts, then no more: leaving, planet_before becomes this biome.
            watches = [(f"back_is_{to}_watch", index)]
            if index == here:
                watches.append(("back_none_watch", 0))
            for watch, value in watches:
                made += [raw_watch(watch, "planet_before", "rules.Number.value", f"back_is_{to}",
                                   low=value - 0.5, high=value + 0.5, once=True, tag=watch),
                         track(f"{watch}_read", watch, "rules.Watch.min",
                               [(0, value - 0.5), (10, value - 0.5), (11, 1e9)], smooth=False)]
            made += [
                {"name": f"back_to_{to}", "components": {
                    "tag.Tag": {"tag": f"back_to_{to}"},
                    "rules.Chance": {"start": f"turn_pick_{back}",
                                     "action": f"to_turn_{to}" + ("" if back == "r" else "_left"),
                                     "weight": 0}}},
                on(f"back_is_{to}", f"back_is_{to}", f"back_to_{to}", "rules.Chance.weight", 1)]
        for suffix in ("", "_left"):
            made.append(entity(f"to_turn_{to}{suffix}", 0, 0, {"scene_switch.GoToScene": {
                "scene": f"turn_{to}{suffix}", "use_action": True,
                "action": f"to_turn_{to}{suffix}"}}))
    return made


def turn_in(side):
    """Arriving by a cave: in the dark he comes down behind the near rock of the cave he comes out
    of (cave_exit), at the edge of the screen behind him (its CameraStop holds it there); the
    dark clears, he walks out of it the way he was going, and the screen goes with him."""
    return [
        # The dark clears once he is down (however far he fell).
        track("dark_clears", "cave_dark", "sprite2d.Sprite.alpha", [(0, 255), (30, 0)],
              start="planet_landed"),
        at_start("hidden_in_cave", "hero", "sprite2d.Sprite.alpha", 0),
        at_start("glow_in_cave", "hero", "light2d.Light.radius", 0),
        track("out_of_the_dark", "hero", "sprite2d.Sprite.alpha", [(0, 0), (20, 0), (40, 255)],
              start="planet_landed", let_go=True),
        track("glow_out_of_the_dark", "hero", "light2d.Light.radius",
              [(0, 0), (20, 0), (50, HERO_GLOW)], start="planet_landed", let_go=True),
        # Down, he walks out of the cave the way he was going.
        {"name": "walks_out", "components": {
            "tag.Tag": {"tag": "walks_out"},
            "rules.Press": {"start": "planet_landed", "action": "move_x", "value": side,
                            "delay": 20, "ticks": 80}}}]


def planet_landing(atlas):
    """The opening's pivot again: the planet over the whole screen slides down out of it, growing,
    the sky after it, slower and slower until he lands. (The kept sky is put back where the
    arrival has it: hidden by the planet, it is centred again, D41.)"""
    near_x = (PLANET_NEAR[0] + PLANET_NEAR[2]) / 2 * PLANET_W / 2
    near_y = (PLANET_NEAR[1] + PLANET_NEAR[3]) / 2 * PLANET_W / 2
    near_w = (PLANET_NEAR[2] - PLANET_NEAR[0]) * PLANET_W / 2
    near_h = (PLANET_NEAR[3] - PLANET_NEAR[1]) * PLANET_W / 2
    # (tick, x, y, scale): first as space showed it (its middle on the screen, as big), then as
    # the opening's pivot.
    keys = [(0, 0, 0, 7.0), (90, 0, 380, 7.4), (PLANET_PIVOT, 0, 2700, 10.0)]
    near = atlas.replace("planet", "planet_near")
    made = [
        screen_entity("planet_t", 0, 0, {
            "atlas": atlas, "width": PLANET_W * PLANET_MARGIN,
            "height": PLANET_W * PLANET_MARGIN, "layer": LAYERS["sky"] + 8, "unlit": True}, 7.0),
        screen_entity("planet_near_t", round(near_x * 7, 1), round(near_y * 7, 1), {
            "atlas": near, "width": near_w, "height": near_h, "layer": LAYERS["sky"] + 9,
            "unlit": True}, 7.0),
        at_start("planet_t_gone", "planet_t", "sprite2d.Sprite.alpha", 255),
        track("planet_t_goes", "planet_t", "sprite2d.Sprite.alpha",
              [(PLANET_PIVOT, 255), (PLANET_PIVOT + 1, 0)], smooth=False),
        track("planet_near_t_goes", "planet_near_t", "sprite2d.Sprite.alpha",
              [(PLANET_PIVOT, 255), (PLANET_PIVOT + 1, 0)], smooth=False),
    ]
    for name in ("planet_t", "planet_near_t"):
        dx, dy = (near_x, near_y) if name == "planet_near_t" else (0, 0)
        made += [
            curve(f"{name}_x", name, "transform2d.Position.x",
                  [(t, round(x + dx * scale, 1)) for t, x, y, scale in keys]),
            curve(f"{name}_y", name, "transform2d.Position.y",
                  [(t, round(y + dy * scale, 1)) for t, x, y, scale in keys]),
            curve(f"{name}_grows", name, "transform2d.Scale.factor",
                  [(t, scale) for t, x, y, scale in keys])]
    # (Six keys at most: the curve goes through them.)
    ticks = [0, 150, PLANET_PULL, OPENING_TICKS - SKY_SLIDE_TICKS[0], PLANET_SKY_END - 40,
             PLANET_SKY_END]
    sky_keys = [(tick, sky_slide(SKY_SLIDE_TICKS[0] + tick)) for tick in ticks]
    for tag in ("sky", "veil"):
        made += [at_start(f"{tag}_put_x", tag, "transform2d.Position.x", 0),
                 curve(f"{tag}_lands", tag, "transform2d.Position.y", sky_keys)]
    made += [at_start(f"sky_still_{axis}", "sky", f"sprite2d.Parallax.{axis}", 0)
             for axis in ("x", "y")]
    # The planet he entered, as seen from space (planet_look: with air, blue ore, without air;
    # its pictures follow each other in ATLASES).
    for name, grey in (("planet_t", "planet"), ("planet_near_t", "planet_near")):
        assert ATLASES.index(grey + "_bare") - ATLASES.index(grey) == 2
        made.append(bind(f"{name}_look", "planet_look", "rules.Number.value",
                         "sprite2d.Sprite.atlas", 0, 2, ATLASES.index(grey),
                         ATLASES.index(grey + "_bare"), 1, onto=name))
    return made


PLANET_SAVED_AFTER = 110  # landed this long, he is out of his cave (walks_out): kept there


def walks_again(landing=True, camera_x=None):
    """He as the planet takes him (kept from space or from the last scene, or its own): landing,
    hanging in front of it, then falling; after a turn, falling under the air from high above
    the new ground; landed, he walks and jumps (the planet's rules, the tutorial's numbers)."""
    start_y = PLANET_FALL_Y if landing else TURN_IN_Y
    hold = [("transform2d.Position.x", LANDING_X), ("transform2d.Position.y", start_y),
            ("transform2d.Velocity.x", 0), ("transform2d.Velocity.y", 0),
            ("transform2d.Rotation.angle", 0), ("gravity2d.Gravity.x", 0),
            ("gravity2d.Gravity.wells", 0), ("gravity2d.Gravity.orient", 0),
            ("gravity2d.Gravity.turn", 0), ("collision2d.Collider.width", HERO_W),
            ("collision2d.Collider.height", HERO_H), ("sprite2d.Sprite.pivot_y", 0.5),
            ("action_control.Controlled.horizontal", 0),
            ("action_control.Controlled.vertical", 0), ("action_control.Controlled.local", 0),
            ("action_control.Controlled.speed", 240),
            ("action_control.Controlled.acceleration", 1600),
            ("action_control.Controlled.braking", 2400),
            ("action_control.Controlled.action_x", ACTIONS.index("move_x")),
            ("action_control.Controlled.action_y", ACTIONS.index("move_y")),
            ("jump.Jumper.action", ACTIONS.index("locked")), ("jump.Jumper.local", 0),
            ("collision2d.Body.local", 0)]
    made = [at_start(f"hangs_{index}", "hero", field, value)
            for index, (field, value) in enumerate(hold)]
    # The camera is kept from the last scene, far away after a turn: put where it is to be, it
    # does not sweep across the new place (after a turn, the cave he comes out of at its edge).
    made.append(at_start("camera_put_x", "camera", "transform2d.Position.x",
                         LANDING_X if camera_x is None else camera_x))
    if landing:
        made += [at_start("seen", "hero", "sprite2d.Sprite.alpha", 255),
                 at_start("glows", "hero", "light2d.Light.radius", HERO_GLOW)]
    made.append(at_start("camera_follows_x", "camera", "camera2d.CameraFollow.follow_x", 1))
    pull = PLANET_PULL if landing else 0
    made += [
        # Still in front of the planet as it slides, then pulled down: he falls.
        track("hangs_then_falls", "hero", "gravity2d.Gravity.y",
              [(0, 0), (pull, 0), (pull + 1, 1800)], smooth=False, let_go=True),
        track("falls_as_on_planets", "hero", "sprite2d.Animator.set",
              [(0, 1), (pull, 1), (pull + 1, 0)], smooth=False, let_go=True),
        at_start("camera_put_y", "camera", "transform2d.Position.y",
                 start_y - ARRIVAL_CAMERA_DY),
        at_start("camera_zoom", "camera", "camera2d.Camera.zoom", ZOOM),
        at_start("camera_upright", "camera", "camera2d.Camera.angle", 0),
        at_start("camera_close", "camera", "camera2d.CameraFollow.stiffness", 0.25),
        at_start("camera_bounded", "camera", "camera2d.CameraFollow.bounded", 1),
        at_start("camera_left", "camera", "camera2d.CameraFollow.bound_left", -1e9),
        at_start("camera_right", "camera", "camera2d.CameraFollow.bound_right", 1e9),
        at_start("camera_top", "camera", "camera2d.CameraFollow.bound_top", -3000),
        at_start("camera_bottom", "camera", "camera2d.CameraFollow.bound_bottom",
                 STRIP_BOTTOM)]
    # On a planet his body wears away again.
    made += [at_start(f"{kind}_wears", kind, "reserve.Reserve.drain", LIFE_DRAIN)
             for kind in ("matter", "carbon")]
    # Watched only once he has fallen a little: kept from the last scene, he still stands on
    # its ground for a tick.
    landed = {"name": "planet_landed_watch", "components": {
        "tag.Tag": {"tag": "planet_landed_watch"},
        "rules.Watch": {"source": "hero", "own": False, "field": "collision2d.Blocked.below",
                        "min": 2, "action": "planet_landed", "once": True}}}
    # Fallen into water (D42): landed too, he swims.
    swims = {"name": "planet_swims_watch", "components": {
        "tag.Tag": {"tag": "planet_swims_watch"},
        "rules.Watch": {"source": "hero", "own": False, "field": "terrain2d.Immersed.inside",
                        "min": 2, "action": "planet_landed", "once": True}}}
    armed = [track(f"{name}_armed", name, "rules.Watch.min", [(0, 2), (10, 2), (11, 1)],
                   smooth=False) for name in ("planet_landed_watch", "planet_swims_watch")]
    # Down on the ground or in water, whichever first: he lands once (fallen into a lake after,
    # the planes were put back around the camera again: they jumped, Martin).
    once = [on(f"{name}_done", "planet_landed", name, "rules.Watch.fired", 1)
            for name in ("planet_landed_watch", "planet_swims_watch")]
    return made + armed + once + [
        landed, swims,
        on("planet_walks", "planet_landed", "hero", "action_control.Controlled.horizontal", 1),
        on("planet_jumps", "planet_landed", "hero", "jump.Jumper.action", ACTIONS.index("jump")),
        on("planet_camera_soft", "planet_landed", "camera", "camera2d.CameraFollow.stiffness",
           0.06),
        # The point dying takes him back to (Martin, 7 December 2026: dead on a planet, he came
        # back in space): once he is down, seen, and out of the cave he came by.
        {"name": "planet_saves", "components": {"rules.Press": {
            "start": "planet_landed", "action": "planet_saved", "delay": PLANET_SAVED_AFTER,
            "ticks": 2}}},
    ]


LEAVE_CLEARANCE = 500  # thrown up this far from any ground (a mountain beside him too): weightless
LAUNCHED_SPEED = 1300  # going up faster than any jump but the departure: he was thrown


def leaves_planet():
    """Leaving a planet as the tutorial's departure (D19, D42): the jump held full three seconds
    more, its hole growing, throws him up; only then, once nothing of the ground is near him
    (terrain2d.Clearance: a mountain beside him counts), he is weightless, and goes to space.
    A jump that is not the departure, or thrown up and stopped, he comes down again."""
    return [
        # The clock of the hold (as the tutorial's): full, it starts; let go, it is put back.
        entity("hold", HOLD_OFF, 0, {"tag.Tag": {"tag": "hold"},
                                     "transform2d.Velocity": {"x": 1}}),
        raw_watch("charge_full_watch", "hero", "jump.Jumper.charge", "charge_full", low=0.995),
        on("hold_starts", "charge_full", "hold", "transform2d.Position.x", 0),
        raw_watch("charge_lost_watch", "hero", "jump.Jumper.charge", "charge_lost", high=0.5),
        on("hold_lost", "charge_lost", "hold", "transform2d.Position.x", HOLD_OFF),
        # Thrown (faster up than any other jump): the sky opens, the far ground is watched.
        raw_watch("launched_watch", "hero", "transform2d.Velocity.y", "launched",
                  high=-LAUNCHED_SPEED),
        on("planet_sky_opens", "launched", "camera", "camera2d.CameraFollow.bound_top", -100000),
        raw_watch("planet_left_watch", "hero", "terrain2d.Clearance.distance", "planet_left",
                  low=1e9, once=True, tag="planet_left_watch"),
        on("planet_left_armed", "launched", "planet_left_watch", "rules.Watch.min",
           LEAVE_CLEARANCE),
        # Back on the ground (not thrown out): it is not watched any more.
        raw_watch("touches_ground_watch", "hero", "collision2d.Blocked.below", "touches_ground",
                  low=1),
        on("planet_left_disarmed", "touches_ground", "planet_left_watch", "rules.Watch.min",
           1e9),
        on("planet_weightless", "planet_left", "hero", "gravity2d.Gravity.y", 0),
        on("planet_drifts", "planet_left", "hero", "transform2d.Velocity.y", -ORBIT_SPEED),
        # Out of the air (Martin: not at once): what the biome's look draws fades out (its sky
        # opens on the stars), then space.
        {"name": "to_voyage_soon", "components": {"rules.Press": {
            "start": "planet_left", "action": "to_voyage", "value": 1,
            "delay": LEAVE_FADE, "ticks": 2}}},
        entity("to_voyage", 0, 0, {"scene_switch.GoToScene": {
            "scene": "voyage", "use_action": True, "action": "to_voyage"}}),
    ]


LEAVE_FADE = 75  # the ticks the look of a biome takes to fade out as he leaves the planet


def look_leaves(biome):
    """What a biome's look draws fades out once he has left the ground for space."""
    if biome not in BIOME_LOOKS:
        return []
    return [track(f"{item['name']}_goes", item["name"], "sprite2d.Sprite.alpha",
                  [(0, item["components"]["sprite2d.Sprite"].get("alpha", 255)),
                   (LEAVE_FADE - 5, 0)], start="planet_left", let_go=True)
            for item in look_scenery(GROUND_Y, biome)
            if "sprite2d.Sprite" in item["components"]]


def planet_scene(biome, landing, side=1):
    """A scene of a planet (D41, D42): one biome of it, entered from space (landing, in its
    middle) or by a cave (walking right, side 1, or left), between its two caves; left by a
    cave, or by a jump back to space."""
    planes = scenery(GROUND_Y, biome, landing)
    if landing:
        for item in planes:
            if item["name"] in FAR_PLANES or (item["name"].startswith("look_") and
                                               "sprite2d.Sprite" in item["components"]):
                sprite = item["components"]["sprite2d.Sprite"]
                alpha = sprite.get("alpha", 255)
                sprite["alpha"] = 0
                tag = item["components"].setdefault("tag.Tag", {"tag": item["name"]})["tag"]
                planes = planes + [track(f"{item['name']}_comes", tag, "sprite2d.Sprite.alpha",
                                         [(PLANET_PULL + 30, 0), (PLANET_SKY_END + 10, alpha)],
                                         let_go=True)]
    sky = arrival_sky_end(sky_entity(), False)
    start_y = PLANET_FALL_Y if landing else TURN_IN_Y
    hero = hero_entity(LANDING_X, start_y)
    camera_made = camera(1e9, STRIP_BOTTOM, start_y - ARRIVAL_CAMERA_DY, stiffness=0.25)
    kit = hands() + powers()
    for item in kit:
        if item["name"] == "kit":
            item["components"]["loadout.Kit"]["unlocked"] = ["black", "white"]
    if landing:
        air = [cover("air", 255, PLANET_AIR_COLOUR),
               track("air_clears", "air", "sprite2d.Sprite.alpha",
                     [(0, 255), (15, 255), (75, 0)])]
        arrival = planet_landing("planet")
    else:
        air = [cover("air", 0, PLANET_AIR_COLOUR)]
        arrival = turn_in(side)
    # The dark of the caves (D42): over everything when he goes into one, or comes out of one.
    air.append(cover("cave_dark", 0 if landing else 255, (0, 0, 0)))
    # The fields kept from space lay nothing on a planet (no asteroid over its ground).
    stopped = [at_start(f"{tag}_stops", tag, "scatter2d.Scatter.chance", 0)
               for tag in (SPACE_FIELD_TAG, PLANET_FIELD_TAG)]
    return (sky + planes + air + arrival + stopped + planet_holders(biome) +
            planet_ground(biome) +
            ground_things(biome) + planet_pools(biome) + caves(landing, side) + turn_out(biome, landing, side) +
            burns(biome) +
            [hero, camera_made] + hero_clips() + hero_trail() + kit + inventory() + jump_hole() +
            death(save="planet_saved") + reserves(matter=80, carbon=80) + pause_menu() +
            walks_again(landing, LANDING_X if landing else
                                         LANDING_X - side * CAVE_EXIT_GAP +
                                         side * (VIEW_W / 2 - CAVE_EDGE)) +
            leaves_planet() + blue_points_up() + look_light(biome) + dev_structures() +
            fragments_holder() + colours_unlocked() + blue_power() + green_power() + red_power() + yellow_power() + orange_power() + pink_power() + fusions() + palettes() +
            look_leaves(biome) +
            (look_settles(biome) + look_near_things(biome) if biome in BIOME_LOOKS else []))


def blue_points_up():
    """On a planet, once the blue has called (D37): its glow by him points to the sky, up, the
    way to go on (Martin, 2 December 2026: leave the planet to go on with the story). What it
    points to is a point far above him (the Observatory is in space)."""
    above = entity("observatory", 0, -BLUE_ABOVE, {
        "tag.Tag": {"tag": "observatory"},
        "follow2d.Follow": {"target": "hero", "offset_y": -BLUE_ABOVE, "stiffness": 1}})
    guide = next(item for item in blue_call() if item["name"] == "blue_guide")
    return [above, guide,
            bind("blue_guide_lit", "blue", "reserve.Reserve.gained", "sprite2d.Sprite.alpha",
                 BLUE_CALL - 1, BLUE_CALL, 0, 230, 1, onto="blue_guide"),
            bind("blue_guide_sparks_now", "blue", "reserve.Reserve.gained",
                 "particles2d.Emitter.rate", BLUE_CALL - 1, BLUE_CALL, 0, 14, 1,
                 onto="blue_guide")]


BLUE_ABOVE = 100000  # far above him: straight up


def burns(biome):
    """In lava (D42), his reserves drain fast; out of it, as before."""
    if BIOMES[biome]["pools"][0] != "lava":
        return []
    made = [
        {"name": "lava_watch", "components": {"rules.Watch": {
            "source": "hero", "own": False, "field": "terrain2d.Immersed.inside", "min": 1,
            "action": "burns"}}},
        {"name": "lava_left_watch", "components": {"rules.Watch": {
            "source": "hero", "own": False, "field": "terrain2d.Immersed.inside", "max": 0,
            "action": "cools"}}}]
    for kind in ("matter", "carbon"):
        made += [on(f"{kind}_burns", "burns", kind, "reserve.Reserve.drain", LAVA_DRAIN),
                 on(f"{kind}_cools", "cools", kind, "reserve.Reserve.drain", LIFE_DRAIN)]
    return made


ACTIONS += [name for name in structure_actions() if name not in ACTIONS]
TAGS += [name for name in structure_tags() if name not in TAGS]
ACTIONS += [name for name in FUSION_ACTIONS if name not in ACTIONS]
ACTIONS += [name for name in OBS_ACTIONS if name not in ACTIONS]
ACTIONS += [name for name in FORGE_ACTIONS if name not in ACTIONS]
ACTIONS += [name for name in TEMPLE_ACTIONS if name not in ACTIONS]
ACTIONS += [name for name in CITY_ACTIONS if name not in ACTIONS]
ACTIONS += [name for name in IMPOSSIBLE_ACTIONS if name not in ACTIONS]
ACTIONS += [name for name in WEB_ACTIONS if name not in ACTIONS]
ACTIONS += [f"{colour}_wave" for colour in UNIVERSE_COLOURS if f"{colour}_wave" not in ACTIONS]
ACTIONS += [f"{name}_shows" for name in ("ws_briar_hint", "ws_root_hint", "ws_dark_hint",
                                         "ws_tree_hint")]
ACTIONS += ["all_colours"]
TAGS += [name for name in fusion_tags() if name not in TAGS]

PLANET_SCENES = ([f"planet_{biome}" for biome in COMMON_BIOMES] +
                 [f"turn_{biome}{suffix}" for biome in BIOMES for suffix in ("", "_left")])
SCENE_NAMES = (["title", "opening", "arrival", "tutorial", "space", "voyage", "observatory",
                "observatory_heart", "observatory_far", "observatory_sky", "observatory_low", "observatory_echoes", "world_seed_vine", "world_seed_corridor", "world_seed_roots", "forge_guardian", "forge_ingot", "forge_hopper", "temple_grille", "temple_shadows", "temple_night", "temple_lens", "city_walls", "city_ruins", "city_gears", "impossible_hall", "impossible_corridor", "web_cliff", "web_weight", "web_wind", "web_net", "world_seed", "world_seed_far", "ending"] +
               PLANET_SCENES +
               ["sandbox", "sandbox_low", "sandbox_trees", "sandbox_watchers", "sandbox_sentinel", "sandbox_green", "sandbox_red", "sandbox_yellow", "sandbox_orange", "sandbox_violet", "sandbox_pink"] +
               [name for _, _, scene, _ in STRUCTURES for name in (scene, f"{scene}_far")])


def write_manifest():
    manifest = {
        "schema_version": 1,
        "name": "complete_universe",
        "title": "Complete Universe",
        "description": "A being of black and white ovals crosses a grey universe with two hands "
                       "of power: a black hole and a barrier. Harvest, survive, and give the "
                       "universe its colours back.",
        "modules": [
            "transform2d", "sprite2d", "light2d", "camera2d", "collision2d", "gravity2d",
            "action_control",
            "jump", "tag", "terrain2d", "reserve", "bind", "postfx", "aim2d", "loadout",
            "follow2d", "attractor2d", "sketch2d", "area2d", "toggle", "rules", "checkpoint",
            "spawner2d", "bounds2d", "tween2d", "phase", "text2d", "particles2d",
            "scene_switch", "ui", "host", "settings", "sound", "pickup", "scatter2d", "cellbody2d",
            "plant2d", "rigid2d", "wind2d", "records", "lifetime", "area_effect", "beam2d", "tether2d"],
        "lists": {
            "action": ACTIONS,
            "layer": LAYER_NAMES,
            "tag": list(dict.fromkeys(TAGS)),
            "resource": ["matter", "carbon", "blue", "green", "shard", "red", "yellow", "orange", "violet", "pink"],
            "point": ["hand_white", "hand_black"],
            "phase": STEPS,
            "ability": POWERS,
            "animation_set": ["hero", "hero_space"],
            "menu": ["title", "pause", "options", "controls"],
            "setting": [key for key, *_ in OPTIONS],
            "runtime_list": ["display_sizes", "keys"],
            "record": ["progress", "fragments"] + [f"stock_{kind}" for kind in SAVED_STOCKS] +
                      [f"shown_{colour}" for colour in UNIVERSE_COLOURS],
            "sound": SOUNDS,
        },
        "simulation": {"tick_rate": 60, "seed": 11},
        # He steps up onto a low barrier as onto a low step of ground (D32).
        "params": {"collision2d": {"climb": 20}},
        "window": {"width": SCREEN_W, "height": SCREEN_H},
        "input": "input.json",
        "strings": ["text/fr.json", "text/en.json"],
        "locale": "fr",
        # The player's options start so (docs/SETTINGS.md): a window without border over the
        # whole screen, waiting for its refresh, no limit, music a little under the rest.
        "settings": SETTING_DEFAULTS,
        "atlases": [f"art/{name}.json" for name in ATLASES],
        "prefabs": [f"prefabs/{prefab['name']}.json" for prefab in PREFAB_LIST],
        "scenes": [f"scenes/{name}.json" for name in SCENE_NAMES],
        "scenarios": [f"scenarios/{name}.json" for name in SCENARIOS],
        "start_scene": "title",
    }
    with open(os.path.join(GAME, "game.json"), "w", encoding="utf-8") as out:
        out.write("// Complete Universe: a being made of ovals gathers the fragments of power its "
                  "own explosion\n// scattered, and gives an universe of black and white its "
                  "colours back. The design is in\n// docs/complete_universe. Generated by "
                  "tools/make_assets.py: edit the script, not this file.\n")
        json.dump(manifest, out, indent=2, ensure_ascii=False)
        out.write("\n")


def write_prefabs():
    os.makedirs(PREFABS, exist_ok=True)
    for prefab in PREFAB_LIST:
        tag_seekable(prefab)
        lands_with_a_sound(prefab["components"])
        with open(os.path.join(PREFABS, prefab["name"] + ".json"), "w", encoding="utf-8") as out:
            out.write("// Generated by tools/make_assets.py: edit the script, not this file.\n")
            json.dump(prefab, out, indent=2)
            out.write("\n")


# The words of the menus, in French then in English (the tutorial's are TEXTS and TEXTS_EN).
MENU_WORDS = {
    "menu.title": ("COMPLETE UNIVERSE", "COMPLETE UNIVERSE"),
    "ending.line": ("Il est devenu l'univers.", "He has become the universe."),
    "menu.continue": ("Continuer", "Continue"),
    "menu.new_game": ("Nouvelle partie", "New game"),
    "menu.options": ("Options", "Options"),
    "menu.quit": ("Quitter", "Quit"),
    "menu.pause": ("Pause", "Pause"),
    "menu.resume": ("Reprendre", "Resume"),
    "menu.leave": ("Retour au titre", "Back to title"),
    "options.title": ("Options", "Options"),
    "options.display": ("Affichage", "Display"),
    "options.display.full": ("Plein écran", "Full screen"),
    "options.display.window": ("Fenêtré", "Windowed"),
    "options.display.borderless": ("Sans bordure", "Borderless"),
    "options.size": ("Résolution", "Resolution"),
    "options.vsync": ("Synchronisation verticale", "Vertical sync"),
    "options.off": ("Non", "Off"),
    "options.on": ("Oui", "On"),
    "options.fps": ("Images par seconde", "Frames per second"),
    **{f"options.fps.{rate}": (str(rate), str(rate)) for rate in (30, 60, 120, 144, 240)},
    "options.fps.0": ("Illimitées", "Unlimited"),
    "options.volume_master": ("Volume général", "Master volume"),
    "options.volume_music": ("Musique", "Music"),
    "options.volume_effects": ("Effets sonores", "Sound effects"),
    "options.percent": ("{value} %", "{value} %"),
    "options.language": ("Langue", "Language"),
    "options.language.fr": ("Français", "Français"),
    "options.language.en": ("English", "English"),
    "options.controls": ("Commandes", "Controls"),
    "options.back": ("Retour", "Back"),
    "options.less": ("←", "←"),
    "options.more": ("→", "→"),
    "options.none": ("", ""),
    "controls.title": ("Commandes", "Controls"),
    "controls.left": ("Gauche", "Left"),
    "controls.right": ("Droite", "Right"),
    "controls.up": ("Haut", "Up"),
    "controls.down": ("Bas", "Down"),
    "controls.jump": ("Sauter", "Jump"),
    "controls.hand_left": ("Main gauche (Blanc)", "Left hand (White)"),
    "controls.hand_right": ("Main droite (Noir)", "Right hand (Black)"),
    "controls.change": ("Changer de couleur", "Change colour"),
    "controls.harvest": ("Récolter", "Harvest"),
    "controls.inventory": ("Inventaire", "Inventory"),
    "controls.reset": ("Touches par défaut", "Default keys"),
    # How keys are shown (module settings: "input.<kind>.<name>"); others in capitals.
    "input.key.left": ("←", "←"),
    "input.key.right": ("→", "→"),
    "input.key.up": ("↑", "↑"),
    "input.key.down": ("↓", "↓"),
    "input.key.space": ("Espace", "Space"),
    "input.key.return": ("Entrée", "Enter"),
    "input.key.escape": ("Échap", "Esc"),
    "input.key.tab": ("Tab", "Tab"),
    "input.key.backspace": ("Retour arrière", "Backspace"),
    "input.key.left_shift": ("Maj gauche", "Left Shift"),
    "input.key.right_shift": ("Maj droite", "Right Shift"),
    "input.key.left_ctrl": ("Ctrl gauche", "Left Ctrl"),
    "input.key.right_ctrl": ("Ctrl droit", "Right Ctrl"),
    "input.key.left_alt": ("Alt gauche", "Left Alt"),
    "input.key.right_alt": ("Alt Gr", "Right Alt"),
    "input.mouse.left": ("Clic gauche", "Left click"),
    "input.mouse.right": ("Clic droit", "Right click"),
    "input.mouse.middle": ("Clic milieu", "Middle click"),
    "input.waiting": ("Appuie sur une touche… (Échap : annuler)", "Press a key… (Esc: cancel)"),
    # The Blue and its Observatory (fiche Bleu).
    "observatory.name": ("L'Observatoire", "The Observatory"),
    "observatory.hint": ("Clic gauche : percevoir. La lumière montre ce que le noir cache. "
                         "Trois épreuves gardent trois éclats.",
                         "Left click: perceive. The light shows what the dark hides. "
                         "Three trials keep three shards."),
    "observatory.sky": ("Des étoiles gravées sous la voûte, trop proches pour être lues. "
                        "Noir et Bleu ensemble : voir de loin.",
                        "Stars engraved under the vault, too close to be read. "
                        "Black and Blue together: see from afar."),
    "observatory.guards": ("Quelque chose te repousse sans se montrer. Blanc et Bleu ensemble : "
                           "analyser.",
                           "Something pushes you back, unseen. White and Blue together: "
                           "analyse."),
    "observatory.echoes": ("Les cristaux chantent. Saute dans leurs voûtes pour leur répondre, "
                           "dans le même ordre.",
                           "The crystals sing. Jump into their vaults to answer them, "
                           "in the same order."),
    "observatory.wakes": ("Les trois éclats brillent : le cœur de l'Observatoire s'éveille.",
                          "The three shards shine: the heart of the Observatory wakes."),
    "blue.name": ("LE BLEU", "THE BLUE"),
    "blue.line": ("Perception : la main bleue montre ce que cherche l'autre main.",
                  "Perception: the blue hand shows what the other hand seeks."),
    # The Green and its World-Seed (fiche Vert, a first sketch).
    "world_seed.name": ("La Graine-monde", "The World-Seed"),
    "world_seed.hint": ("Clic droit : le Vert. Ce qui vit pousse sous ta main.",
                        "Right click: the Green. What lives grows under your hand."),
    "world_seed.briars": ("Des ronces. Noir et Vert ensemble : faner ce qui vit.",
                          "Briars. Black and Green together: wither what lives."),
    "world_seed.root": ("La sève se retire dès qu'on la lâche. Blanc et Vert ensemble : une "
                        "bulle-source, qui reste.",
                        "The sap withdraws as soon as it is let go. White and Green together: "
                        "a source, that stays."),
    "world_seed.dark": ("Le noir des racines. Le Bleu cherche la graine.",
                        "The dark of the roots. The Blue seeks the seed."),
    "world_seed.tree": ("L'arbre-monde, encore une pousse.",
                        "The world-tree, still a shoot."),
    "green.name": ("LE VERT", "THE GREEN"),
    "green.line": ("Croissance : la main verte fait pousser ce qu'elle touche.",
                   "Growth: the green hand makes what it touches grow."),
    # The structures of the five other fragments.
    "forge.name": ("La Forge", "The Forge"),
    "forge.guardian": ("Son tir rebondit sur le Blanc.", "Its fire bounces off the White."),
    "temple.grille": ("Trop loin pour votre lumière. Blanc et Jaune ensemble : une lampe dans "
                      "une bulle.",
                      "Too far for your light. White and Yellow together: a lamp in a bubble."),
    "temple.shadows": ("Les ombres de ce temple sont solides.",
                       "The shadows of this temple are solid."),
    "temple.night": ("Ébloui, l'œil garde la porte. Noir et Jaune ensemble : une lumière noire.",
                     "Dazzled, the eye keeps the gate. Black and Yellow together: a black "
                     "light."),
    "temple.lens": ("La lentille renvoie la lumière loin de sa source.",
                    "The lens sends the light away from where it comes."),
    "forge.ingot": ("Trop lourd pour un trou noir. Noir et Rouge ensemble : un trou instable.",
                    "Too heavy for a black hole. Black and Red together: an unstable hole."),
    "forge.hopper": ("Le rayon chauffe la plaque sans l'entamer. Blanc et Rouge ensemble : une "
                     "coupe froide.",
                     "The ray heats the plate without cutting it. White and Red together: a "
                     "cold cut."),
    "forge.hint": ("Clic droit : le Rouge. Vaporisez les sceaux ; la matière instable fait "
                   "fondre la porte.", "Right click: the Red. Vaporise the seals; unstable "
                   "matter melts the gate."),
    "red.name": ("LE ROUGE", "THE RED"),
    "red.line": ("Laser : la main rouge détruit, et rebondit sur les barrières.",
                 "Laser: the red hand destroys, and bounces off barriers."),
    "temple.name": ("Le Temple éteint", "The Extinguished Temple"),
    "temple.hint": ("Votre main jaune éclaire. Rallumez le temple.",
                    "Your yellow hand gives light. Light the temple again."),
    "yellow.name": ("LE JAUNE", "THE YELLOW"),
    "yellow.line": ("Lumière : la main jaune éclaire et réveille les mécanismes anciens.",
                    "Light: the yellow hand lights the dark and wakes ancient mechanisms."),
    "city.name": ("La Cité figée", "The Frozen City"),
    "city.ruins": ("Ce pont tombe depuis trois heures. Noir et Orange ensemble : le temps "
                   "remonte.",
                   "This bridge has been falling for three hours. Black and Orange together: time "
                   "runs back."),
    "city.gears": ("La grille retombe dès que son engrenage s'arrête. Blanc et Orange ensemble : "
                   "une horloge qui travaille seule.",
                   "The gate falls as soon as its gear stops. White and Orange together: a clock "
                   "that works alone."),
    "city.pendulum": ("Dans une bulle du Blanc, le temps ne passe plus.",
                      "In a bubble of the White, time does not pass."),
    "city.guardian": ("Le gardien remonte son temps : ce que vous lui faites s'efface.",
                      "The guardian turns his time back: what you do to him is undone."),
    "city.hint": ("Clic droit : l'Orange. Le temps abat les vieux murs.",
                  "Right click: the Orange. Time brings down the old walls."),
    "orange.name": ("L'ORANGE", "THE ORANGE"),
    "orange.line": ("Temps : la main orange fait passer des heures en quelques secondes.",
                    "Time: the orange hand makes hours pass in seconds."),
    "impossible.name": ("L'Objet impossible", "The Impossible Object"),
    "impossible.hint": ("Clic droit : le Violet. Passez d'un plan à l'autre pour contourner "
                        "les murs.", "Right click: the Violet. Cross from one plane to the "
                        "other to go round the walls."),
    "impossible.transfer": ("Seul un portail fait passer les choses d'un plan à l'autre : "
                            "Blanc et Violet ensemble.", "Only a portal takes things from one "
                            "plane to the other: White and Violet together."),
    "impossible.wanderers": ("Les errants suivent les vivants, jusque par les portails. Noir et "
                             "Violet : le portail se brise.", "The wanderers follow the living, "
                             "even through portals. Black and Violet: the portal breaks."),
    "violet.name": ("LE VIOLET", "THE VIOLET"),
    "violet.line": ("Plans : la main violette fait passer dans l'autre plan.",
                    "Planes: the violet hand takes you into the other plane."),
    "web.name": ("La Toile", "The Web"),
    "web.hint": ("Clic droit : le Rose. Liez les deux nœuds d'un gouffre : un pont de lumière.",
                 "Right click: the Pink. Link the two knots of a chasm: a bridge of light."),
    "web.middle": ("Un seul lien à la fois, mais un pont de lumière reste.",
                   "One link at a time, but a bridge of light stays."),
    "web.grapple": ("Noir et Rose : un lien qui attire.", "Black and Pink: a link that pulls."),
    "web.weight": ("Le gardien repousse les vivants. Liez-le à ce qui est lourd.",
                   "The warden pushes the living back. Link it to something heavy."),
    "web.wind": ("Blanc et Rose : le lien encaisse à votre place.",
                 "White and Pink: the link takes it for you."),
    "web.net": ("Bleu et Rose : la résonance des filaments. Reliez-les tous à vous.",
                "Blue and Pink: the resonance of the filaments. Link them all to you."),
    "pink.name": ("LE ROSE", "THE PINK"),
    "pink.line": ("Lien : la main rose relie deux choses.",
                  "Link: the pink hand links two things."),
}


def write_strings():
    os.makedirs(TEXT, exist_ok=True)
    for locale, texts, praises, words in (("fr", TEXTS, PRAISES, 0),
                                          ("en", TEXTS_EN, PRAISES_EN, 1)):
        entries = {}
        for step, (title, line) in texts.items():
            entries[f"tutorial.{step}.title"] = title
            entries[f"tutorial.{step}.line"] = wrapped(line)
        entries["tutorial.next"] = "À suivre…" if locale == "fr" else "To be continued…"
        entries["tutorial.continue"] = "Passer" if locale == "fr" else "Skip"
        for index, praise in enumerate(praises):
            entries[f"tutorial.praise.{index}"] = praise
        entries.update({key: pair[words] for key, pair in MENU_WORDS.items()})
        with open(os.path.join(TEXT, f"{locale}.json"), "w", encoding="utf-8") as out:
            json.dump({"schema_version": 1, "locale": locale, "entries": entries}, out,
                      indent=2, ensure_ascii=False)
            out.write("\n")


HERO_SMOOTH = {"share": 0.3, "most": 20, "snap": 300}


def smoothed(entities):
    """The hero, and what is drawn on him, drawn gliding after where he is (transform2d.Smooth):
    a stop against a wall, a step climbed, a corner turned show as a short glide."""
    for item in entities:
        components = item["components"]
        follows = components.get("follow2d.Follow", {})
        on_him = follows.get("target") == "hero" and follows.get("stiffness") == 1 and (
            "sprite2d.Sprite" in components) and not follows.get("ahead")
        if item["name"] in ("hero", "pause_hero") or on_him:
            components["transform2d.Smooth"] = dict(HERO_SMOOTH)
    return entities


# ---------------------------------------------------------------------------------------------
# Sounds and music (module sound): the files of sounds/, given by Martin (29 November 2026).



def music_loop(name, sound, volume=1.0, fade=MUSIC_FADE, music=True):
    return {"name": name, "components": {"tag.Tag": {"tag": name}, "sound.Loop": {
        "sound": sound, "music": music, "volume": volume, "fade": fade}}}


def follows(name, source_tag, source, low, high, out_high, power=1.0):
    """A bind that sets the volume of the Loop of its own entity from a number of another."""
    return {"bind.Bind": {"source": source, "from": source_tag, "target": "sound.Loop.volume",
                          "low": low, "high": high, "out_low": 0, "out_high": out_high,
                          "power": power}}


# A stone (or a fossil) that lands: a step's sound for now (Martin, 29 November 2026).
LANDS = {"sound.OnChange": {"sound": "footstep_1", "variants": 5,
                            "field": "collision2d.Blocked.below", "crosses": True, "at": 0.5,
                            "volume": 0.4, "pitch": 0.8, "pitch_spread": 0.1}}


def lands_with_a_sound(components):
    """Gives a stone of the ground the sound of its landing."""
    layers = components.get("collision2d.Collider", {}).get("layer", [])
    if "rock" in layers and "collision2d.Blocked" in components:
        components.update(json.loads(json.dumps(LANDS)))


def scene_sounds(name, entities):
    """What is heard in a scene, found from what is in it: the music, his steps and jumps, the
    holes of the Black (appearing, then humming as big as they are), the barriers raised."""
    made = []
    if name == "title":
        # The title: the far hum of the dark before everything, not yet a music.
        made.append(music_loop("ambience", "ambient_far", volume=0.6, music=False))
    if name in ("space", "voyage", "observatory") or name in PLANET_SCENES:
        # (Kept from the scene he comes from: the same music goes on.)
        made.append(music_loop("space_music", "music_fill", fade=2.5))
        # The music grows with each fragment (GDD §14): the Blue's layer once it is his.
        blue_music = music_loop("blue_music", "music_blue", volume=0, fade=3)
        blue_music["components"].update(follows("blue_music", FRAGMENTS_TAG,
                                                "rules.Number.value", START_POWERS,
                                                START_POWERS | power_bits("blue"), 0.8))
        made.append(blue_music)
    if name in ("arrival", "tutorial"):
        # The music of the tutorial, from the big bang; in space, after the departure, the
        # music of the rest of the game takes over.
        on_planet = [step for step in STEPS if step not in SPACE_STEPS]
        made += [music_loop("music", "music_black_white"),
                 music_loop("space_music", "music_fill", fade=2.5)]
        made[-2]["components"]["phase.ActiveIn"] = {"phases": on_planet}
        made[-1]["components"].update({"phase.ActiveIn": {"phases": SPACE_STEPS},
                                       "transform2d.Disabled": {}})
    tags = {item["components"].get("tag.Tag", {}).get("tag"): item for item in entities}
    for item in entities:
        lands_with_a_sound(item["components"])
    if "hero" in tags:
        made += [
            {"name": "steps", "components": {"sound.Repeat": {
                "sound": "footstep_1", "variants": FOOTSTEPS, "source": "hero",
                "field": "transform2d.Velocity.x", "low": 40, "absolute": True,
                "also": "collision2d.Blocked.below", "also_low": 0.5, "every": 0.34,
                "first": 0.1, "volume": 0.5, "pitch_spread": 0.06}}},
            {"name": "jump_sound", "components": {"sound.OnChange": {
                "sound": "swoosh", "source": "hero", "field": "jump.Jumper.jumps",
                "volume": 0.6, "pitch_spread": 0.05}}},
        ]
    for tag in BLACK_HOLES:
        if tag not in tags:
            continue
        reach = tags[tag]["components"]["attractor2d.Attractor"].get("max_radius", 90)
        made += [
            {"name": f"{tag}_appears", "components": {"sound.OnChange": {
                "sound": "blackhole_spawn", "source": tag, "field": "attractor2d.Attractor.radius",
                "crosses": True, "at": 0.5, "volume": 0.7, "pitch_spread": 0.04}}},
            {"name": f"{tag}_goes", "components": {"sound.OnChange": {
                "sound": "blackhole_despawn", "source": tag,
                "field": "attractor2d.Attractor.radius", "crosses": True, "falls": True,
                "at": 0.5, "volume": 0.7, "pitch_spread": 0.04}}},
            # The hum as recorded is the biggest hole's: a small one is much fainter.
            {"name": f"{tag}_hums", "components": {
                "sound.Loop": {"sound": "blackhole_idle", "volume": 0, "fade": 0.25},
                **follows(f"{tag}_hums", tag, "attractor2d.Attractor.radius", 0, reach, 1.0,
                          power=1.6)}},
        ]
    if "jump_hole" in tags:
        made.append({"name": "jump_hole_hums", "components": {
            "sound.Loop": {"sound": "blackhole_idle", "volume": 0, "fade": 0.25},
            **follows("jump_hole_hums", "jump_hole", "transform2d.Scale.factor", 0, 2.0, 1.0,
                      power=1.6)}})
    for tag in HARVESTS:
        if tag not in tags:
            continue
        # The harvest is the Black and the White at once: their sounds, half as loud; one of the
        # three earth sounds only when it takes in something solid: a stone, a fossil, a deposit
        # (swallowed), or the ground (Martin, 29 November 2026).
        radius = {"source": tag, "field": "attractor2d.Attractor.radius", "crosses": True,
                  "at": 0.5, "pitch_spread": 0.04}
        reach = tags[tag]["components"]["attractor2d.Attractor"].get("max_radius", 80)
        made += [
            {"name": f"{tag}_earth", "components": {"sound.OnChange": {
                "sound": "earth_1", "variants": 3, "source": tag,
                "field": "attractor2d.Attractor.swallowed", "volume": 0.7,
                "pitch_spread": 0.08}}},
            # ... and while it takes in the ground (cells carved this tick), again and again.
            {"name": f"{tag}_ground", "components": {"sound.Repeat": {
                "sound": "earth_1", "variants": 3, "source": tag,
                "field": "terrain2d.Digger.last", "low": 0.5, "every": 0.45,
                "volume": 0.6, "pitch_spread": 0.08}}},
            {"name": f"{tag}_black_appears", "components": {"sound.OnChange": {
                "sound": "blackhole_spawn", "volume": 0.35, **radius}}},
            {"name": f"{tag}_white_appears", "components": {"sound.OnChange": {
                "sound": "barrier_spawn", "volume": 0.3, **radius}}},
            {"name": f"{tag}_goes", "components": {"sound.OnChange": {
                "sound": "blackhole_despawn", "volume": 0.35, "falls": True, **radius}}},
            {"name": f"{tag}_hums", "components": {
                "sound.Loop": {"sound": "blackhole_idle", "volume": 0, "fade": 0.25},
                **follows(f"{tag}_hums", tag, "attractor2d.Attractor.radius", 0, reach, 0.5,
                          power=1.6)}},
        ]
    for item in entities:
        components = item["components"]
        if "collision2d.Shape" in components and "tag.Tag" in components:
            tag = components["tag.Tag"]["tag"]
            made.append({"name": f"{item['name']}_rises", "components": {"sound.OnChange": {
                "sound": "barrier_spawn", "source": tag, "field": "collision2d.Shape.on",
                "crosses": True, "at": 0.5, "volume": 0.6, "pitch_spread": 0.06}}})
    return made


def opening_sounds():
    """The opening: a far hum in the dark before the explosion, and the rumble of bigbang.mp3,
    started so that its explosion (2.8 s in) falls on the tick the point explodes; just after
    it, the music of the tutorial begins (Martin, 29 November 2026), and goes on into the
    tutorial."""
    return [
        entity("bang_sound", 0, 0, {
            "tween2d.Tween": {"field": "transform2d.Position.x", "from": 0, "to": 1,
                              "ticks": BANG - round(BANG_SOUND_AT * 60) - 1, "use_action": True,
                              "action": "bang_sound"},
            "sound.Sound": {"sound": "bigbang", "action": "bang_sound"}}),
        music_loop("ambience", "ambient_far", volume=0.5, fade=0.2, music=False),
        track("ambience_goes", "ambience", "sound.Loop.volume",
              [(0, 0.5), (BANG - 6, 0.5), (BANG, 0)], smooth=False),
        music_loop("music", "music_black_white", volume=0, fade=0.4),
        track("music_comes", "music", "sound.Loop.volume",
              [(0, 0), (BANG + 20, 0), (BANG + 21, 1)], smooth=False),
    ]


def hidden_when_off(entities):
    """An effect switched off keeps its picture and its light (transform2d.Disabled): those
    that would show while off are hidden then (loadout.Ability.hide; Martin, 17 December 2026:
    a pink shield and the dials of the Orange were always there, as if every power were used).
    Those whose picture its size makes (a hole: scale 0 off) show nothing anyway."""
    for item in entities:
        components = item.get("components", {})
        if "loadout.Ability" not in components or "transform2d.Disabled" not in components:
            continue
        sprite = components.get("sprite2d.Sprite")
        light = components.get("light2d.Light")
        drawn = (sprite is not None and sprite.get("alpha", 255) > 0 and
                 "transform2d.Scale" not in components and
                 max(sprite.get("width", 0), sprite.get("height", 0)) > 2)
        lit = light is not None and light.get("radius", 0) > 0 and light.get("intensity", 1) > 0
        if drawn or lit:
            components["loadout.Ability"]["hide"] = True


def write_scene(name, entities):
    smoothed(entities)
    hidden_when_off(entities)
    # After the tutorial, where the fragments are saved, so are the stocks.
    if (name not in ("tutorial", "arrival") and not name.startswith("sandbox") and
            any(item.get("name") == "fragments_saved" for item in entities)):
        entities = entities + stocks_saved()
    entities = entities + scene_sounds(name, entities)
    if name in ("arrival", "tutorial", "space", "voyage", "observatory", "observatory_heart",
                "observatory_far") or name in PLANET_SCENES:
        kept(entities)
    if name == "opening":
        entities += opening_sounds()
    os.makedirs(SCENES, exist_ok=True)
    with open(os.path.join(SCENES, name + ".json"), "w", encoding="utf-8") as out:
        out.write("// Generated by tools/make_assets.py: edit the script, not this file.\n")
        json.dump({"schema_version": 1, "name": name, "entities": entities}, out, indent=2,
                  ensure_ascii=False)
        out.write("\n")


# For the developers: straight into each structure, Ctrl+F1 to Ctrl+F7 (input.json), in the
# order the fragments come (the scene, the action).
DEV_STRUCTURES = [("observatory", "dev_observatory"), ("world_seed", "dev_world_seed"),
                  ("forge", "dev_forge"), ("temple", "dev_temple"),
                  ("frozen_city", "dev_city"), ("impossible", "dev_impossible"),
                  ("web", "dev_web")]


def dev_structures():
    """Ctrl+F1 to Ctrl+F7 (developers): straight into each structure, from anywhere in the
    game."""
    return [entity(f"dev_to_{scene}", 0, 0, {"scene_switch.GoToScene": {
        "scene": scene, "use_action": True, "action": action}})
            for scene, action in DEV_STRUCTURES]


def dev_jumps():
    """For the developers (input.json): F1 to F8, in the order of BIOMES, straight to a scene of
    each biome, as after a cave (on a planet, its caves' own GoToScene do it: turn_out); Ctrl+F1
    to Ctrl+F7, into each structure."""
    return dev_structures() + [entity(f"to_turn_{biome}", 0, 0, {"scene_switch.GoToScene": {
        "scene": f"turn_{biome}", "use_action": True, "action": f"to_turn_{biome}"}})
            for biome in BIOMES]


def write_scenes():
    write_scene("sandbox", sandbox_scene())
    write_scene("sandbox_low", sandbox_scene(matter=20, carbon=8))
    write_scene("sandbox_trees", sandbox_trees())
    write_scene("sandbox_watchers", sandbox_watchers())
    write_scene("sandbox_sentinel", sandbox_sentinel())
    write_scene("sandbox_green", sandbox_green())
    write_scene("sandbox_red", sandbox_red())
    write_scene("sandbox_yellow", sandbox_yellow())
    write_scene("sandbox_orange", sandbox_orange())
    write_scene("sandbox_violet", sandbox_violet())
    write_scene("sandbox_pink", sandbox_pink())
    write_scene("tutorial", tutorial() + fragments_holder() + dev_jumps())
    write_scene("space", space() + dev_jumps())
    write_scene("voyage", space(first=False) + dev_jumps())
    write_scene("observatory", observatory() + dev_jumps())
    write_scene("world_seed", world_seed() + dev_jumps())
    # (For the tests: before the second chasm.)
    write_scene("world_seed_far", world_seed(entry=(6220, WS_LOW - HERO_H / 2 - 2)))
    write_scene("world_seed_vine", world_seed(entry=(2150, WS_FLOOR - HERO_H / 2 - 2)))
    write_scene("world_seed_corridor", world_seed(entry=(3000, WS_HIGH - HERO_H / 2 - 2)))
    write_scene("world_seed_roots", world_seed(entry=(4500, WS_HIGH - HERO_H / 2 - 2)))
    write_scene("forge", forge() + dev_jumps())
    write_scene("forge_far", forge(intro=False, entry=(5000 + FORGE_DX, FORGE_FLOOR - 60)))
    write_scene("forge_guardian", forge(intro=False, entry=(4800, FORGE_FLOOR - 60)))
    write_scene("forge_ingot", forge(intro=False, entry=(6200, FORGE_FLOOR - 60)))
    write_scene("forge_hopper", forge(intro=False, entry=(6980, FORGE_FLOOR - 60)))
    write_scene("temple", temple() + dev_jumps())
    write_scene("temple_far", temple(intro=False, entry=(7500, TEMPLE_FLOOR - 60), awake=3))
    for name, at in (("temple_grille", (2300, TEMPLE_FLOOR - 60)),
                     ("temple_shadows", (3400, TEMPLE_FLOOR - 60)),
                     ("temple_night", (4500, TEMPLE_HIGH - 60)),
                     ("temple_lens", (5700, TEMPLE_HIGH - 60))):
        write_scene(name, temple(intro=False, entry=at))
    write_scene("frozen_city", frozen_city() + dev_jumps())
    for name, at in (("frozen_city_far", (7000, CITY_FLOOR - 60)),
                     ("city_walls", (950, CITY_FLOOR - 60)),
                     ("city_ruins", (2200, CITY_FLOOR - 60)),
                     ("city_gears", (4300, CITY_FLOOR - 60))):
        write_scene(name, frozen_city(intro=False, entry=at))
    write_scene("impossible", impossible() + dev_jumps())
    write_scene("impossible_far", impossible(intro=False, entry=(7850, IMPOSSIBLE_FLOOR - 60),
                                             placed=True))
    write_scene("impossible_hall", impossible(intro=False, entry=(3300, IMPOSSIBLE_FLOOR - 60)))
    write_scene("impossible_corridor", impossible(intro=False,
                                                  entry=(5250, IMPOSSIBLE_FLOOR - 60),
                                                  placed=True))
    write_scene("web", web() + dev_jumps())
    write_scene("web_far", web(intro=False, entry=(9150, WEB_DEEP - 60), whole=True))
    write_scene("web_cliff", web(intro=False, entry=(3900, WEB_FLOOR - 60)))
    write_scene("web_weight", web(intro=False, entry=(4500, WEB_HIGH - 60)))
    write_scene("web_wind", web(intro=False, entry=(6000, WEB_HIGH - 60)))
    write_scene("web_net", web(intro=False, entry=(7150, WEB_DEEP - 60)))
    # (For the tests: at the way to its heart, the three shards found.)
    write_scene("observatory_heart", observatory(entry=(OBS_HEART[0] - 550, 650), found=3,
                                                 intro=False))
    # (For the tests: in the gallery of the veils, its first shards found.)
    write_scene("observatory_far", observatory(entry=(5100 + OBS_DX, 1150), found=2, intro=False))
    write_scene("observatory_sky", observatory(entry=OBS_SKY_BACK, intro=False))
    write_scene("observatory_low", observatory(entry=(OBS_SHARDS[0][0], OBS_LOW - HERO_H / 2 - 2),
                                               found=1, intro=False))
    write_scene("observatory_echoes", observatory(entry=(8200, OBS_LOW - HERO_H / 2 - 2),
                                                  found=2, intro=False))
    for biome in COMMON_BIOMES:
        write_scene(f"planet_{biome}", planet_scene(biome, landing=True))
    for biome in BIOMES:
        write_scene(f"turn_{biome}", planet_scene(biome, landing=False))
        write_scene(f"turn_{biome}_left", planet_scene(biome, landing=False, side=-1))
    write_scene("arrival", tutorial(arrival=True) + fragments_holder() + dev_jumps())
    write_scene("opening", opening())
    write_scene("ending", ending())
    write_scene("title", title())


def write_new_art():
    for name, make in sorted(NEW_ART.items()):
        save(make(), name, cell=NEW_ART_CELLS.get(name))


def write_pictures():
    write_new_art()
    save(watcher_picture(), "watcher")
    save(sentinel_picture(), "sentinel")
    save(fresco_picture(), "fresco")
    save(hero_sheet(), "hero", cell=(CELL_PX, CELL_PX), extra={"points": hero_points()})
    save(hero_curled(), "hero_curled")
    save(sky(), "sky")
    save(sky(coloured=True), "sky_colour")
    save(sky(SKY_WIDE, SKY_TALL), "sky_big")  # the arrival's and after: it slides
    for index, picture in enumerate(star_layers()):
        save(picture, f"stars_{index + 1}")
    save(gas(), "gas")
    save(gas(coloured=True), "gas_colour")
    save(nebula_veil(), "veil")
    save(nebula_veil(coloured=True), "veil_colour")
    save(hills(12, 170, 30, 9, 30), "hills_far")
    save(hills(13, 120, 13, 14, 8), "hills_near")
    save(orbs(), "orb", cell=(ORB, ORB))
    cave_rock, cave_glints = cave_pictures()
    save(cave_rock, "cave")
    save(cave_glints, "cave_glints")
    save(cave_far(), "cave_far")
    save(ore(), "ore")
    save(mountains(), "mountains")
    save(mist(51), "mist")
    save(ground_far(), "ground_far")
    save(foreground(), "front")
    save(black_holes(), "black_hole", cell=(HOLE_CELL, HOLE_CELL))
    # (Its second cell: the same stone made an alloy with the White.)
    save(sheet_of([rock(5), alloy_rock(5)], 2, ROCK_PX, ROCK_PX), "rock", cell=(ROCK_PX, ROCK_PX))
    save(rock(9, colour=(120, 118, 110), light=(226, 224, 214), spiral=True), "fossil")
    save(barriers(), "barrier", cell=(BARRIER, BARRIER))
    save(sheet_of([button(False), button(True)], 2, *BUTTON), "button", cell=BUTTON)
    save(sheet_of([option_row(False), option_row(True)], 2, *ROW), "row", cell=ROW)
    save(harvest(), "harvest")
    save(inventory_bubbles(), "inventory", cell=(INVENTORY, INVENTORY))
    save(Image.new("RGBA", (4, 4), (255, 255, 255, 255)), "plain")
    save(glow(), "glow")
    save(crystal(), "crystal")
    save(crystal_ledge(), "crystal_ledge")
    save(ingot_picture(), "ingot")
    save_plants()
    save(soft_rect(), "soft_rect")
    save(planet(), "planet")
    save(planet_near(), "planet_near")
    save(planet(blue=True), "planet_blue")
    save(planet_near(blue=True), "planet_near_blue")
    save(planet(bare=True), "planet_bare")
    save(planet_near(bare=True), "planet_near_bare")
    cliff_back, cliff_front = cave_cliff()
    save(cliff_back, "cave_back")
    save(cliff_front, "cave_front")
    write_biome_pictures()
    save(bang_rays(), "bang_rays")
    save(bang_core(), "bang_core")
    save(flares(), "flares", cell=(512, 128))
    save(clouds(), "clouds", cell=(CLOUD, CLOUD))
    save(colour_ring(), "colour_ring")
    save(shade_picture(), "shade")
    save(solid_shadow_picture(), "solid_shadow")
    save(temple_mirror_picture(), "temple_mirror")
    save(temple_eye_picture(), "temple_eye", cell=(208, 128))
    save(sunbeam_picture(), "sunbeam")
    save(city_tower_picture(), "city_tower", cell=(192, 640))
    save(gear_picture(), "gear")
    save(dusk_picture(), "dusk")
    save(pendulum_picture(), "pendulum")
    save(great_clock_picture(), "great_clock")
    save(city_guardian_picture(), "city_guardian", cell=(160, 256))
    save(tumbling_blocks_picture(), "tumbling_blocks")
    save(impossible_block_picture(), "impossible_block")
    save(impossible_plate_picture(), "impossible_plate", cell=(220, 48))
    save(wanderer_picture(), "wanderer", cell=(128, 160))
    save(linked_diamonds_picture(), "linked_diamonds")
    save(grille_picture(), "grille")
    save_font()


def write_biome_pictures():
    """The bands and things of the biomes' scenery (D42)."""
    for kind in sorted({bands[0] for bands in BIOME_BANDS.values()}):
        save(far_band(kind, 400 + FAR_KINDS.index(kind)), f"far_{kind}")
    for index, (biome, (_, style, count)) in enumerate(sorted(BIOME_BANDS.items())):
        save(hill_band(500 + index, 170, 30, 9 if style != "reeds" else 14, style, count),
             f"hills_far_{biome}")
        save(hill_band(600 + index, 120, 13, 8, style, count + count // 2),
             f"hills_near_{biome}")
    for kind in PROP_KINDS:
        save(prop_sheet(kind), f"prop_{kind}", cell=PROP_CELL)
    trees = tall_trees()
    save(sheet_of(trees, len(trees), *TALL_CELL), "tree_tall", cell=TALL_CELL)
    save(waterfall(), "waterfall", cell=FALL_CELL)
    look_pictures()
    save(beam(), "beam")
    save(geyser(), "geyser", cell=GEYSER_CELL)


def write_demo_ready():
    """The seconds after which each demonstration may be passed, for the scenario that plays
    the whole tutorial (tutorial_through/generate.py)."""
    ready = {step: ready_at(step, shown) for step, kind, shown, _ in TUTORIAL if kind == "demo"}
    with open(os.path.join(HERE, "tutorial_through", "demo_ready.json"), "w") as out:
        json.dump(ready, out, indent=1)
        out.write("\n")


# Baked trees (ARBRES.md): the trees of the far planes of the looks are drawn from silhouettes of
# trees grown by plant2d, as those of his plane, rather than drawn here. To make them again:
#   python3 tools/make_assets.py --bake            (writes build/bake_trees/, a game of trees)
#   geplay build/bake_trees/game.json --headless --size 7600x3600 --frames 40
#          --screenshot build/bake_trees/shot.bmp
#   python3 tools/make_assets.py --bake-slice      (cuts it into tools/artkit/baked/*.png)
BAKE_DIR = os.path.normpath(os.path.join(GAME, "..", "..", "build", "bake_trees"))
BAKE_CELL = (760, 900)  # each tree's place in the shot, its foot 60 over the bottom
BAKE_COUNT = 10  # trees of each kind
BAKE_KINDS = ["canopy", "dead", "pines", "fronds"]


def write_bake(kinds=None, count=BAKE_COUNT, directory=BAKE_DIR, black=True):
    """A game of nothing but trees grown by plant2d, black on white, count of each kind in
    rows, to be shot (see BAKE_DIR). Not black: as they are in the game (a board of them)."""
    kinds = kinds or BAKE_KINDS
    os.makedirs(os.path.join(directory, "scenes"), exist_ok=True)
    cw, ch = BAKE_CELL
    width, height = cw * count, ch * len(kinds)
    # (Its pictures copied: a game reads only inside its own directory.)
    import shutil
    os.makedirs(os.path.join(directory, "art"), exist_ok=True)
    for name in ("tree_tall", "plain"):
        for extension in ("json", "png"):
            shutil.copy(os.path.join(GAME, "art", f"{name}.{extension}"),
                        os.path.join(directory, "art", f"{name}.{extension}"))
    art = "art"
    game = {"schema_version": 1, "name": "bake_trees", "title": "Baked trees",
            "description": "Trees grown by plant2d, shot for the far planes of the looks.",
            "modules": ["transform2d", "sprite2d", "camera2d", "collision2d", "tag",
                        "cellbody2d", "plant2d"],
            "lists": {"layer": ["wood"]},
            "simulation": {"tick_rate": 60, "seed": 1},
            "window": {"width": width, "height": height},
            "atlases": [f"{art}/tree_tall.json", f"{art}/plain.json"],
            "scenes": ["scenes/bake.json"], "start_scene": "bake"}
    entities = [
        {"name": "camera", "components": {"transform2d.Position": {"x": width / 2,
                                                                   "y": height / 2},
                                          "camera2d.Camera": {"zoom": 1}}},
        {"name": "paper", "components": {
            "transform2d.Position": {"x": width / 2, "y": height / 2},
            "sprite2d.Sprite": {"atlas": "plain", "width": width + 40, "height": height + 40,
                                "layer": -10, "unlit": True}}}]
    ink = 0 if black else 255
    for row, kind in enumerate(kinds):
        for column in range(count):
            plant = {**plant_of(kind, ch * 0.58), "big_chance": 0, "small_chance": 0,
                     "seed": 101 + column * 7919}
            entities.append({"name": f"tree_{kind}_{column}", "components": {
                "transform2d.Position": {"x": column * cw + cw / 2, "y": (row + 1) * ch - 60},
                "sprite2d.Sprite": {"atlas": "tree_tall", "layer": 0, "red": ink, "green": ink,
                                    "blue": ink, "unlit": True},
                "plant2d.Plant": plant}})
    if not black:
        entities[1]["components"]["sprite2d.Sprite"].update({"red": 150, "green": 160,
                                                              "blue": 172})
    with open(os.path.join(directory, "game.json"), "w", encoding="utf-8") as out:
        json.dump(game, out, indent=2)
    with open(os.path.join(directory, "scenes", "bake.json"), "w", encoding="utf-8") as out:
        json.dump({"schema_version": 1, "name": "bake", "entities": entities}, out, indent=2)


def slice_bake():
    """Cuts the shot of the baked trees into one silhouette each (white on black, trimmed, its
    foot at its bottom middle): tools/artkit/baked/<kind>_<n>.png."""
    shot = Image.open(os.path.join(BAKE_DIR, "shot.bmp")).convert("L")
    out_dir = os.path.normpath(os.path.join(GAME, "..", "..", "tools", "artkit", "baked"))
    os.makedirs(out_dir, exist_ok=True)
    cw, ch = BAKE_CELL
    for row, kind in enumerate(BAKE_KINDS):
        for column in range(BAKE_COUNT):
            cell = shot.crop((column * cw, row * ch, (column + 1) * cw, (row + 1) * ch - 60))
            mask = cell.point(lambda v: 255 - v)
            mask = mask.point(lambda v: 0 if v < 8 else v)
            # Only what holds to its foot (not a branch of the next one reaching in).
            solid = mask.point(lambda v: 255 if v >= 40 else 0)
            foot = (cw // 2, ch - 61)
            for dx in range(0, cw // 4):
                if solid.getpixel((cw // 2 + dx, ch - 61)) or solid.getpixel((cw // 2 - dx, ch - 61)):
                    foot = (cw // 2 + dx, ch - 61) if solid.getpixel((cw // 2 + dx, ch - 61)) else (cw // 2 - dx, ch - 61)
                    break
            ImageDraw.floodfill(solid, foot, 128)
            held = solid.point(lambda v: 255 if v == 128 else 0).filter(ImageFilter.MaxFilter(5))
            mask = ImageChops.multiply(mask, held)
            box = mask.getbbox()
            if box is None:
                continue
            # Trimmed on its sides evenly about its foot (the middle), and above.
            half = max(cw // 2 - box[0], box[2] - cw // 2)
            mask = mask.crop((cw // 2 - half, box[1], cw // 2 + half, ch - 60))
            mask.save(os.path.join(out_dir, f"{kind}_{column}.png"), optimize=True)


def main():
    import sys
    if "--bake" in sys.argv:
        write_bake()
        return
    if "--board" in sys.argv:  # every kind of tree, five each, as in the game: build/tree_board
        # (--board kind,kind: only those)
        at = sys.argv.index("--board")
        kinds = sys.argv[at + 1].split(",") if len(sys.argv) > at + 1 else sorted(PLANTS)
        write_bake(kinds, 5, os.path.join(BAKE_DIR, "..", "tree_board"), black=False)
        return
    if "--bake-slice" in sys.argv:
        slice_bake()
        return
    only_scenes = "--scenes" in sys.argv
    if "--voices" in sys.argv:  # the voices of the Watchers (sounds/watcher_voices.wav)
        write_voice_sound()
        return
    if "--new-art" in sys.argv:  # only the pictures of NEW_ART (then the rest)
        write_new_art()
    if "--watchers-art" in sys.argv:  # only the pictures of the Watchers (then the rest)
        save(watcher_picture(), "watcher")
        save(sentinel_picture(), "sentinel")
        save(fresco_picture(), "fresco")
    if not only_scenes:
        write_pictures()
    write_manifest()
    write_prefabs()
    write_strings()
    write_scenes()
    write_demo_ready()


if __name__ == "__main__":
    main()
