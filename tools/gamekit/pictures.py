"""Pictures drawn point by point with the standard library only: the skins of the menus, and what
a small game needs (discs, rounded boxes, stars, glows)."""
import functools
import glob
import hashlib
import json
import math
import os
import shutil
import struct
import tempfile
import zlib


def clamp(value, low=0.0, high=1.0):
    return low if value < low else high if value > high else value


def mix(a, b, t):
    """Between two colours (or two numbers), t from 0 to 1."""
    if isinstance(a, (int, float)):
        return a + (b - a) * t
    return tuple(x + (y - x) * t for x, y in zip(a, b))


class Picture:
    """A picture of width by height points, each red, green, blue, alpha from 0 to 255, clear at
    first."""

    def __init__(self, width, height):
        self.width, self.height = int(width), int(height)
        self.data = bytearray(self.width * self.height * 4)

    def paint(self, colour_at):
        """Lays over the picture what colour_at(x, y) gives at the middle of each point: None, or
        (red, green, blue, share), the share covered from 0 to 1."""
        data = self.data
        at = 0
        for y in range(self.height):
            for x in range(self.width):
                colour = colour_at(x + 0.5, y + 0.5)
                if colour is not None and colour[3] > 0:
                    over = min(colour[3], 1.0)
                    under = data[at + 3] / 255.0 * (1 - over)
                    total = over + under
                    for i in range(3):
                        shown = (colour[i] * over + data[at + i] * under) / total
                        data[at + i] = int(clamp(shown, 0, 255) + 0.5)
                    data[at + 3] = int(total * 255 + 0.5)
                at += 4
        return self

    def fill(self, distance, colour, alpha=1.0):
        """Fills a shape: distance(x, y) is how far a point is from its edge, negative inside."""
        return self.paint(lambda x, y: (*colour[:3], clamp(0.5 - distance(x, y)) * alpha))

    def stroke(self, distance, colour, thickness=2.0, alpha=1.0):
        """Draws the edge of a shape, inside it."""
        half = thickness / 2
        return self.paint(lambda x, y: (*colour[:3], clamp(
            0.5 - (abs(distance(x, y) + half) - half)) * alpha))

    def glow(self, distance, colour, reach, alpha=0.6):
        """Light around a shape, gone at reach points from its edge."""
        def light(x, y):
            d = distance(x, y)
            return None if d <= -1 or d >= reach else (
                *colour[:3], alpha * (1 - max(d, 0.0) / reach) ** 2)
        return self.paint(light)

    def put(self, other, x, y):
        """Copies another picture at (x, y), in place of what is there."""
        for row in range(other.height):
            to = ((y + row) * self.width + x) * 4
            start = row * other.width * 4
            self.data[to:to + other.width * 4] = other.data[start:start + other.width * 4]
        return self

    @classmethod
    def load(cls, path):
        """A picture from a PNG of 8 bits, red, green, blue and alpha, in one pass: what the scripts here write."""
        with open(path, "rb") as source:
            read = source.read()
        packed, at, width, height = b"", 8, 0, 0
        while at < len(read):
            length, kind = struct.unpack(">I4s", read[at:at + 8])
            body = read[at + 8:at + 8 + length]
            if kind == b"IHDR":
                width, height, *form = struct.unpack(">IIBBBBB", body)
                if form != [8, 6, 0, 0, 0]:
                    raise ValueError(f"{path}: 8 bits, red, green, blue and alpha, not interlaced, please")
            elif kind == b"IDAT":
                packed += body
            at += 12 + length
        made, raw, row = cls(width, height), zlib.decompress(packed), width * 4
        above = bytearray(row)
        for y in range(height):
            way, line = raw[y * (row + 1)], bytearray(raw[y * (row + 1) + 1:(y + 1) * (row + 1)])
            if way:
                for i in range(row):
                    left, up = line[i - 4] if i > 3 else 0, above[i]
                    if way == 1:
                        guess = left
                    elif way == 2:
                        guess = up
                    elif way == 3:
                        guess = (left + up) // 2
                    else:
                        corner = above[i - 4] if i > 3 else 0
                        far = abs(up - corner), abs(left - corner), abs(left + up - 2 * corner)
                        guess = left if far[0] <= far[1] and far[0] <= far[2] else up if far[1] <= far[2] else corner
                    line[i] = (line[i] + guess) & 255
            made.data[y * row:(y + 1) * row] = line
            above = line
        return made

    def smaller(self, times):
        """The picture a whole number of times smaller, each point the mean of those it covers."""
        made = Picture(self.width // times, self.height // times)
        for y in range(made.height):
            for x in range(made.width):
                points = [self.data[at:at + 4] for row in range(times) for at in range(
                    ((y * times + row) * self.width + x * times) * 4,
                    ((y * times + row) * self.width + (x + 1) * times) * 4, 4)]
                solid = sum(point[3] for point in points)
                to = (y * made.width + x) * 4
                made.data[to:to + 4] = bytes([*(round(sum(p[i] * p[3] for p in points) / solid) if solid else 0
                                                for i in range(3)), round(solid / len(points))])
        return made

    def save(self, path):
        row = self.width * 4
        raw = b"".join(b"\0" + bytes(self.data[y * row:(y + 1) * row])
                       for y in range(self.height))

        def chunk(kind, body):
            return (struct.pack(">I", len(body)) + kind + body +
                    struct.pack(">I", zlib.crc32(kind + body)))

        header = struct.pack(">IIBBBBB", self.width, self.height, 8, 6, 0, 0, 0)
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "wb") as out:
            out.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
                      chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


# --- shapes: how far a point is from the edge, negative inside ---------------------------------

def box(cx, cy, width, height, radius=0.0):
    """A box with rounded corners (a radius of half its height makes a pill)."""
    radius = min(radius, width / 2, height / 2)

    def distance(x, y):
        dx = abs(x - cx) - width / 2 + radius
        dy = abs(y - cy) - height / 2 + radius
        return math.hypot(max(dx, 0.0), max(dy, 0.0)) + min(max(dx, dy), 0.0) - radius
    return distance


def cut_box(cx, cy, width, height, cut):
    """A box whose corners are cut off."""
    def distance(x, y):
        dx, dy = abs(x - cx) - width / 2, abs(y - cy) - height / 2
        return max(dx, dy, (dx + dy + cut) / math.sqrt(2))
    return distance


def disc(cx, cy, radius):
    return lambda x, y: math.hypot(x - cx, y - cy) - radius


def polygon(points):
    """Any closed shape given by its corners."""
    edges = list(zip(points, points[1:] + points[:1]))

    def distance(x, y):
        nearest, inside = 1e9, False
        for (ax, ay), (bx, by) in edges:
            ex, ey = bx - ax, by - ay
            t = clamp(((x - ax) * ex + (y - ay) * ey) / (ex * ex + ey * ey or 1.0))
            nearest = min(nearest, math.hypot(x - ax - ex * t, y - ay - ey * t))
            if (ay > y) != (by > y) and x < ax + (y - ay) * ex / ey:
                inside = not inside
        return -nearest if inside else nearest
    return distance


def star(cx, cy, radius, branches=5, inner=0.45):
    return polygon([(cx + math.sin(math.pi * i / branches) * radius * (inner if i % 2 else 1),
                     cy - math.cos(math.pi * i / branches) * radius * (inner if i % 2 else 1))
                    for i in range(2 * branches)])


def sheet(cells, columns=None):
    """Several pictures of one size side by side, row by row: the picture of an atlas."""
    columns = columns or len(cells)
    width, height = cells[0].width, cells[0].height
    whole = Picture(width * columns, height * math.ceil(len(cells) / columns))
    for index, cell in enumerate(cells):
        whole.put(cell, index % columns * width, index // columns * height)
    return whole


KEPT = os.path.join(os.path.expanduser("~"), ".cache", "gamekit-art")


@functools.lru_cache(maxsize=1)
def _how():
    """The scripts that paint: what they made is of no use once one of them changes."""
    found = hashlib.sha256()
    for path in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "*.py"))):
        with open(path, "rb") as source:
            found.update(source.read())
    return found.hexdigest()


def kept_atlas(directory, name, of, cells, columns=None):
    """As save_atlas, with cells a function without arguments, called only when this atlas was never painted from the
    same of (whatever the cells depend on, as plain values: their repr tells them apart) by the same scripts. The
    pictures are kept in the user's own cache, which can be deleted at any time."""
    key = hashlib.sha256(repr((_how(), name, columns, of)).encode()).hexdigest()[:32]
    there = os.path.join(KEPT, key)
    if not os.path.isdir(there):
        os.makedirs(KEPT, exist_ok=True)
        made = tempfile.mkdtemp(dir=KEPT)
        save_atlas(made, name, cells(), columns)
        try:
            os.rename(made, there)
        except OSError:     # (another run has just put it there)
            shutil.rmtree(made, ignore_errors=True)
    os.makedirs(directory, exist_ok=True)
    for file in (name + ".png", name + ".json"):
        shutil.copyfile(os.path.join(there, file), os.path.join(directory, file))


def save_atlas(directory, name, cells, columns=None, extra=None, smooth=True):
    """Writes directory/name.png and name.json, the atlas the game names in its "atlases"."""
    if isinstance(cells, Picture):
        cells = [cells]
    sheet(cells, columns).save(os.path.join(directory, name + ".png"))
    atlas = {"schema_version": 1, "name": name, "image": name + ".png",
             "cell_width": cells[0].width, "cell_height": cells[0].height,
             **({"filter": "linear"} if smooth else {}), **(extra or {})}
    path = os.path.join(directory, name + ".json")
    with open(path, "w", encoding="utf-8", newline="\n") as out:
        json.dump(atlas, out, ensure_ascii=False, indent=2)
        out.write("\n")
