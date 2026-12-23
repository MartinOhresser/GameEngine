"""A font of the game from a TrueType file, without any library: an atlas of letters that covers
French and English, each letter with its own width ("advances").

    fonts.save_font("games/my_game/art", "font", "DejaVuSerif-Bold", 48)

The letters end up as pictures in the game, so the licence of the font must allow it: DejaVu and
Ubuntu do, so does any font under the Open Font License (give the path of its file). Most fonts of
Windows do not.
"""
import math
import os
import struct

from .pictures import Picture, save_atlas

# What French and English write, with the typographic signs (the last two are the spaces that do
# not break, before ! and ? in French).
GLYPHS = ("".join(chr(code) for code in range(32, 127)) +
          "àâäçéèêëîïôöùûüÿœæÀÂÄÇÉÈÊËÎÏÔÖÙÛÜŸŒÆ«»€°·×…–—‘’“”•\u00a0\u202f")
BLANKS = " \u00a0\u202f"
FOLDERS = ("/usr/share/fonts", "/usr/local/share/fonts", os.path.expanduser("~/.fonts"))


def find_font(name):
    """The file of a font: a path, or the name of a file of the system's fonts."""
    if os.path.exists(name):
        return name
    for folder in FOLDERS:
        for where, _, files in sorted(os.walk(folder)):
            for file in sorted(files):
                if file in (name, name + ".ttf"):
                    return os.path.join(where, file)
    raise FileNotFoundError(f"no font {name!r} (a path, or a file of {', '.join(FOLDERS)})")


class TrueType:
    """The outlines and the widths of the letters of a .ttf file."""

    def __init__(self, path):
        with open(path, "rb") as file:
            self.data = file.read()
        count = struct.unpack_from(">H", self.data, 4)[0]
        self.tables = {}
        for i in range(count):
            tag, _, offset, _ = struct.unpack_from(">4sIII", self.data, 12 + 16 * i)
            self.tables[tag.decode("latin-1")] = offset
        if "glyf" not in self.tables:
            raise ValueError(f"{path} has no TrueType outlines (an .otf file?)")
        head, hhea = self.tables["head"], self.tables["hhea"]
        self.units = struct.unpack_from(">H", self.data, head + 18)[0]
        self.long_places = struct.unpack_from(">h", self.data, head + 50)[0] == 1
        self.ascent, self.descent = struct.unpack_from(">hh", self.data, hhea + 4)
        self.widths = struct.unpack_from(">H", self.data, hhea + 34)[0]
        self.cmap = self._read_cmap()

    def _read_cmap(self):
        data, base = self.data, self.tables["cmap"]
        for i in range(struct.unpack_from(">H", data, base + 2)[0]):
            platform, _, offset = struct.unpack_from(">HHI", data, base + 4 + 8 * i)
            at = base + offset
            if platform in (0, 3) and struct.unpack_from(">H", data, at)[0] == 4:
                return self._read_segments(at)
        raise ValueError("no Unicode table in this font")

    def _read_segments(self, at):
        data = self.data
        n = struct.unpack_from(">H", data, at + 6)[0] // 2
        ends = struct.unpack_from(f">{n}H", data, at + 14)
        starts = struct.unpack_from(f">{n}H", data, at + 16 + 2 * n)
        deltas = struct.unpack_from(f">{n}H", data, at + 16 + 4 * n)
        places = at + 16 + 6 * n
        ranges = struct.unpack_from(f">{n}H", data, places)
        found = {}
        for s in range(n):
            for code in range(starts[s], min(ends[s], 0xFFFE) + 1):
                glyph = code
                if ranges[s]:
                    glyph = struct.unpack_from(
                        ">H", data, places + 2 * s + ranges[s] + 2 * (code - starts[s]))[0]
                    if glyph == 0:
                        continue
                found[code] = (glyph + deltas[s]) & 0xFFFF
        return found

    def glyph(self, character):
        return self.cmap.get(ord(character), 0)

    def advance(self, glyph):
        return struct.unpack_from(">H", self.data,
                                  self.tables["hmtx"] + 4 * min(glyph, self.widths - 1))[0]

    def outline(self, glyph):
        """The closed lines of a glyph, in units of the font, y upwards."""
        data, loca = self.data, self.tables["loca"]
        if self.long_places:
            start, end = struct.unpack_from(">II", data, loca + 4 * glyph)
        else:
            start, end = (2 * v for v in struct.unpack_from(">HH", data, loca + 2 * glyph))
        if start == end:
            return []
        at = self.tables["glyf"] + start
        contours = struct.unpack_from(">h", data, at)[0]
        return self._parts(at + 10) if contours < 0 else self._lines(at + 10, contours)

    def _parts(self, at):
        """A glyph made of others: an e and its accent."""
        made, more = [], True
        while more:
            flags, glyph = struct.unpack_from(">HH", self.data, at)
            at += 4
            dx, dy = struct.unpack_from(">hh" if flags & 1 else ">bb", self.data, at)
            at += 4 if flags & 1 else 2
            a, b, c, d = 1.0, 0.0, 0.0, 1.0
            if flags & 8:
                a = d = struct.unpack_from(">h", self.data, at)[0] / 16384
                at += 2
            elif flags & 0x40:
                a, d = (v / 16384 for v in struct.unpack_from(">hh", self.data, at))
                at += 4
            elif flags & 0x80:
                a, b, c, d = (v / 16384 for v in struct.unpack_from(">4h", self.data, at))
                at += 8
            if not flags & 2:
                dx = dy = 0  # placed by matching points: rare, and never an accent of ours
            made += [[(a * x + c * y + dx, b * x + d * y + dy) for x, y in line]
                     for line in self.outline(glyph)]
            more = flags & 0x20
        return made

    def _lines(self, at, contours):
        data = self.data
        ends = struct.unpack_from(f">{contours}H", data, at)
        at += 2 * contours
        at += 2 + struct.unpack_from(">H", data, at)[0]
        flags = []
        while len(flags) <= ends[-1]:
            flag = data[at]
            at += 1
            times = 1
            if flag & 8:
                times += data[at]
                at += 1
            flags += [flag] * times
        sides = []
        for short, same in ((2, 16), (4, 32)):
            value, values = 0, []
            for flag in flags:
                if flag & short:
                    value += data[at] if flag & same else -data[at]
                    at += 1
                elif not flag & same:
                    value += struct.unpack_from(">h", data, at)[0]
                    at += 2
                values.append(value)
            sides.append(values)
        points = [(x, y, flag & 1) for x, y, flag in zip(*sides, flags)]
        made, start = [], 0
        for end in ends:
            made.append(flat(points[start:end + 1]))
            start = end + 1
        return made


def flat(points, steps=8):
    """A contour of on and off points (quadratic curves) as short straight lines."""
    full = []
    for i, (x, y, on) in enumerate(points):
        px, py, before = points[i - 1]
        if not on and not before:
            full.append(((px + x) / 2, (py + y) / 2, 1))
        full.append((x, y, on))
    first = next((i for i, point in enumerate(full) if point[2]), 0)
    full = full[first:] + full[:first + 1]
    line, i = [full[0][:2]], 1
    while i < len(full):
        x, y, on = full[i]
        if on:
            line.append((x, y))
            i += 1
            continue
        (ax, ay), (bx, by) = line[-1], full[i + 1][:2]
        for s in range(1, steps + 1):
            t = s / steps
            line.append(((1 - t) ** 2 * ax + 2 * t * (1 - t) * x + t * t * bx,
                         (1 - t) ** 2 * ay + 2 * t * (1 - t) * y + t * t * by))
        i += 2
    return line


def coverage(lines, width, height, rows=6):
    """How much of each point the closed lines cover (0 to 1), y downwards: each point is cut in
    a few rows, and each row measured exactly."""
    crossings = {}
    for line in lines:
        for (ax, ay), (bx, by) in zip(line, line[1:] + line[:1]):
            if ay == by:
                continue
            first = max(math.ceil(min(ay, by) * rows - 0.5), 0)
            last = min(math.ceil(max(ay, by) * rows - 0.5), height * rows)
            for row in range(first, last):
                x = ax + ((row + 0.5) / rows - ay) * (bx - ax) / (by - ay)
                crossings.setdefault(row, []).append((x, 1 if by > ay else -1))
    cover = [0.0] * (width * height)
    for row, found in crossings.items():
        found.sort()
        base, winding, start = row // rows * width, 0, 0.0
        for x, turn in found:
            if winding == 0:
                start = x
            winding += turn
            if winding == 0:
                left, right = max(start, 0.0), min(x, float(width))
                for px in range(int(left), min(math.ceil(right), width)):
                    cover[base + px] += max(min(right, px + 1) - max(left, px), 0.0) / rows
    return cover


def _thick(lines, width, height, more):
    """The coverage of the lines, more points thicker on every side."""
    whole = coverage(lines, width, height)
    if more <= 0 or not lines:
        return whole
    for dx, dy in ((-1, 0), (1, 0), (0, -0.7), (0, 0.7), (-0.7, -0.5), (0.7, -0.5), (-0.7, 0.5),
                   (0.7, 0.5)):
        moved = [[(x + dx * more, y + dy * more) for x, y in line] for line in lines]
        whole = [max(a, b) for a, b in zip(whole, coverage(moved, width, height))]
    return whole


def save_font(directory, name, font="DejaVuSans", size=48, glyphs=GLYPHS, bold=0.0):
    """Writes the atlas directory/name.png and .json, its letters drawn for lines size points
    high: texts of that size or smaller are sharp. bold thickens every stroke by that share of the
    height (0.02: a medium weight), for a font that has a single one."""
    face = TrueType(find_font(font))
    missing = [g for g in glyphs if g not in BLANKS and face.glyph(g) == 0]
    if missing:
        raise ValueError(f"the font {font} lacks {''.join(missing)}")
    scale = size / (face.ascent - face.descent)
    baseline = face.ascent * scale + 1
    advances, outlines = [], []
    for character in glyphs:
        glyph = face.glyph(character) or face.glyph(" ")
        advances.append(face.advance(glyph) * scale + bold * size)
        outlines.append([] if character in BLANKS else face.outline(glyph))
    cell_w = math.ceil(max(advances)) + 4
    # A letter may lean out of its own width: the cell has room for the widest of them.
    for advance, lines in zip(advances, outlines):
        for line in lines:
            for x, _ in line:
                cell_w = max(cell_w, math.ceil(2 * abs(x * scale - advance / 2)) + 4)
    cell_h = size + 2
    cells = []
    for advance, lines in zip(advances, outlines):
        left = (cell_w - advance + bold * size) / 2
        placed = [[(left + x * scale, baseline - y * scale) for x, y in line] for line in lines]
        cell = Picture(cell_w, cell_h)
        for i, share in enumerate(_thick(placed, cell_w, cell_h, bold * size / 2)):
            cell.data[4 * i:4 * i + 4] = bytes((255, 255, 255, int(min(share, 1.0) * 255 + 0.5)))
        cells.append(cell)
    save_atlas(directory, name, cells, columns=16, extra={
        "glyphs": glyphs, "advances": [round(advance, 2) for advance in advances]})
