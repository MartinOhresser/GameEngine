"""The tools of the pictures of lueur: where they are saved, and the colours all of them share."""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from game_files import ATLASES, GAME

sys.path.insert(0, os.path.join(GAME, "..", "..", "tools"))

ART = os.path.join(GAME, "art")
SUPER = 2  # shapes are drawn this many times bigger, then reduced: smooth edges
INK = (4, 6, 8)  # the silhouettes in front: almost black


def save(frames, name):
    """Saves a picture, or the cells of one, left to right then down, as game_files.ATLASES says."""
    frames = [frames] if isinstance(frames, Image.Image) else list(frames)
    width, height, columns, rows = ATLASES[name]
    if len(frames) != columns * rows:
        raise SystemExit(f"{name}: {len(frames)} cells drawn, {columns * rows} wanted")
    sheet = Image.new("RGBA", (width * columns, height * rows), (0, 0, 0, 0))
    for index, frame in enumerate(frames):
        if frame.size != (width, height):
            raise SystemExit(f"{name}: a cell is {frame.size}, not {(width, height)}")
        sheet.paste(frame, (index % columns * width, index // columns * height))
    os.makedirs(ART, exist_ok=True)
    sheet.save(os.path.join(ART, name + ".png"), optimize=True)


class Sketch:
    """A mask to draw on, in the units of the picture it becomes (0, 0: the top left), drawn
    bigger then reduced."""

    def __init__(self, width, height, times=4):
        self.size = (width, height)
        self.times = times
        self.mask = Image.new("L", (width * times, height * times), 0)
        self.draw = ImageDraw.Draw(self.mask)

    def points(self, points):
        return [(x * self.times, y * self.times) for x, y in points]

    def shape(self, points, fill=255):
        self.draw.polygon(self.points(points), fill=fill)

    def disc(self, x, y, rx, ry=None, fill=255):
        ry = rx if ry is None else ry
        s = self.times
        self.draw.ellipse(((x - rx) * s, (y - ry) * s, (x + rx) * s, (y + ry) * s), fill=fill)

    def line(self, points, width, fill=255):
        self.draw.line(self.points(points), fill=fill, width=max(1, round(width * self.times)),
                       joint="curve")

    def stem(self, x0, y0, x1, y1, w0, w1, bend=0.0, steps=10):
        """A tapering stem that bends to one side."""
        dx, dy = x1 - x0, y1 - y0
        before = None
        for step in range(steps + 1):
            t = step / steps
            side = math.sin(t * math.pi) * bend
            length = math.hypot(dx, dy) or 1
            x, y = x0 + dx * t - dy / length * side, y0 + dy * t + dx / length * side
            w = w0 + (w1 - w0) * t
            if before:
                px, py, pw = before
                angle = math.atan2(y - py, x - px)
                nx, ny = -math.sin(angle) / 2, math.cos(angle) / 2
                self.shape([(px + nx * pw, py + ny * pw), (x + nx * w, y + ny * w),
                            (x - nx * w, y - ny * w), (px - nx * pw, py - ny * pw)])
            self.disc(x, y, w / 2)
            before = (x, y, w)

    def done(self, color=INK, blur=0, opacity=1.0):
        mask = self.mask.resize(self.size, Image.LANCZOS)
        if blur:
            mask = mask.filter(ImageFilter.GaussianBlur(blur))
        picture = Image.new("RGBA", self.size, color + (0,))
        picture.putalpha(mask if opacity >= 1 else mask.point(lambda v: int(v * opacity)))
        return picture


def stack(*pictures):
    made = pictures[0]
    for picture in pictures[1:]:
        made = Image.alpha_composite(made, picture)
    return made


def field(alpha, color):
    """A picture of one colour from an array of opacities (0 to 1)."""
    made = np.zeros((*alpha.shape, 4), dtype=np.uint8)
    made[..., :3] = color
    made[..., 3] = (np.clip(alpha, 0, 1) * 255).astype(np.uint8)
    return Image.fromarray(made, "RGBA")


def rimmed(picture, color, strength=0.6, reach=2):
    """The edges of a silhouette that face up, caught by a little light."""
    alpha = np.asarray(picture)[..., 3].astype(float) / 255
    above = np.zeros_like(alpha)
    above[reach:] = alpha[:-reach]
    rim = np.clip(alpha - above, 0, 1) * strength
    return Image.alpha_composite(picture, field(rim, color))
