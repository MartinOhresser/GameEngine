#!/usr/bin/env python3
"""Looks for boards of prisme: an aid to the author, not a part of the game.

    python3 games/prisme/tools/find_levels.py [SEED] > found.txt

Each slot of SLOTS says what a level is made of and how hard it should be. Boards are made
backwards: the light is walked across an empty board, a piece put wherever it turns, and only
then are the pieces disturbed. `board.solve` then says how few taps undo it, how many choices
that takes to see, and whether there is another way: the best board found for the slot is kept.
The levels of the game (levels.txt) were chosen among what this prints.
"""
import multiprocessing
import random
import sys

from board import COLORS, MIRRORS, STEPS, parse, solve, taps, trace, won

ARROW = ">v<^"
MARK = {value: key for key, value in MIRRORS.items()}
LETTER = {value: key for key, value in COLORS.items()}


class Stuck(Exception):
    pass


class Maker:
    """A board being made. words: what stands on each cell; way: the cells the light goes
    through in the solution."""

    def __init__(self, rng, columns, rows):
        self.rng, self.columns, self.rows = rng, columns, rows
        self.words, self.way, self.solved = {}, {}, {}
        self.rails, self.labels = [], 0

    def inside(self, at):
        return 0 <= at[0] < self.columns and 0 <= at[1] < self.rows

    def free(self, at):
        return self.inside(at) and at not in self.words

    def room(self, at, direction):
        """How many cells are free in a row from at, in a direction."""
        count = 0
        while True:
            at = (at[0] + STEPS[direction][0], at[1] + STEPS[direction][1])
            if not self.free(at):
                return count
            count += 1

    def lamp(self, color, turns):
        cells = [(c, r) for c in range(self.columns) for r in range(self.rows)
                 if self.free((c, r)) and (c, r) not in self.way
                 and (c in (0, self.columns - 1) or r in (0, self.rows - 1))]
        self.rng.shuffle(cells)
        for at in cells:
            ways = [d for d in range(4) if self.room(at, d) >= 2]
            if ways:
                direction = self.rng.choice(ways)
                self.words[at] = ("@" if turns else "") + ARROW[direction] + suffix(color)
                if turns:
                    self.solved[at] = direction
                return at, direction
        raise Stuck

    def walk(self, at, direction, bends, color, ending):
        """Takes the light from a cell to a new crystal, bending it bends times."""
        for turn in range(bends + 1):
            at, direction = self.straight(at, direction, last=turn == bends)
            if turn == bends:
                break
            if at in self.words:
                continue
            sides = [d for d in ((direction + 1) % 4, (direction + 3) % 4)
                     if self.room(at, d) >= 1]
            if not sides:
                raise Stuck
            side = self.rng.choice(sides)
            # (\\ joins right and down, left and up; / joins right and up, left and down)
            state = 1 if {direction, side} in ({0, 1}, {2, 3}) else 3
            self.words[at] = "M"
            self.solved[at] = state
            direction = side
        self.words[at] = ending
        self.way.setdefault(at, set()).add(direction)
        return at, direction

    def straight(self, at, direction, last):
        """Goes on a few cells; crosses what light has already crossed, and goes round the
        mirrors it meets."""
        length = self.rng.randint(1, 5)
        for _ in range(40):
            at = (at[0] + STEPS[direction][0], at[1] + STEPS[direction][1])
            if not self.inside(at):
                raise Stuck
            if self.words.get(at) == "M":
                state = self.solved[at]
                direction = ({0: 1, 1: 0, 2: 3, 3: 2} if state == 1
                             else {0: 3, 3: 0, 2: 1, 1: 2})[direction]
                self.way[at].add(direction)
                continue
            if at in self.words:
                raise Stuck
            length -= 1
            ahead = (at[0] + STEPS[direction][0], at[1] + STEPS[direction][1])
            blocked = not self.inside(ahead) or (ahead in self.words
                                                 and self.words[ahead] != "M")
            if (length <= 0 or blocked) and at not in self.way:
                self.way[at] = {direction}
                return at, direction
            self.way.setdefault(at, set()).add(direction)
        raise Stuck

    def plain(self):
        """The cells only crossed by light, one way: {cell: direction}."""
        return {at: next(iter(ways)) for at, ways in self.way.items()
                if at not in self.words and len(ways) == 1}

    def empty(self):
        return [(c, r) for c in range(self.columns) for r in range(self.rows)
                if (c, r) not in self.words and (c, r) not in self.way]

    def crop(self):
        """Takes off the empty rows and columns at the edges of the board, down to 5 by 6."""
        used = set(self.way) | set(self.words)
        for axis, least in ((0, 5), (1, 6)):
            size = (self.columns, self.rows)[axis]
            while size > least and not any(at[axis] == size - 1 for at in used):
                size -= 1
            while size > least and not any(at[axis] == 0 for at in used):
                def back(at, axis=axis):
                    return (at[0] - 1, at[1]) if axis == 0 else (at[0], at[1] - 1)
                self.words = {back(at): word for at, word in self.words.items()}
                self.way = {back(at): ways for at, ways in self.way.items()}
                self.solved = {back(at): state for at, state in self.solved.items()}
                used = {back(at) for at in used}
                size -= 1
            if axis == 0:
                self.columns = size
            else:
                self.rows = size

    def text(self):
        lines = []
        for row in range(self.rows):
            lines.append(" ".join(self.words.get((col, row), ".")
                                  for col in range(self.columns)))
        width = max(len(w) for w in self.words.values())
        lines = [" ".join(w.ljust(width) for w in line.split()).rstrip() for line in lines]
        return "\n".join(lines + self.rails)


def suffix(color):
    return "" if color == 7 else LETTER[color]


def make(rng, slot):
    """One board for a slot, or Stuck."""
    m = Maker(rng, *slot["size"])
    tips = []  # (cell, direction, colour): where light can go on from
    for color in slot.get("lamps", "w"):
        at, direction = m.lamp(COLORS[color], rng.random() < slot.get("turning", 0))
        tips.append((at, direction, COLORS[color]))
    bends = slot["bends"]
    crystals = []
    for _ in range(slot.get("prisms", 0)):
        at, direction, color = tips.pop(0)
        heading = rng.randrange(4)
        at, _ = m.walk(at, direction, rng.randint(0, 2), color, "P" + ARROW[heading])
        for part, side in ((1, 3), (2, 0), (4, 1)):
            if color & part:
                tips.append((at, (heading + side) % 4, part))
    for _ in range(slot.get("relays", 0)):
        index = rng.randrange(len(tips))
        at, direction, color = tips.pop(index)
        heading = rng.randrange(4)
        at, _ = m.walk(at, direction, rng.randint(*bends), color,
                       "o" + ARROW[heading] + suffix(color))
        crystals.append(at)
        tips.append((at, heading, color))
    for _ in range(slot.get("glass", 0)):
        mixed = [i for i, tip in enumerate(tips) if tip[2] in (3, 5, 6, 7)]
        at, direction, color = tips.pop(rng.choice(mixed))
        kept = rng.choice([part for part in range(1, 7) if 0 < part & color < color])
        at, direction = m.walk(at, direction, rng.randint(0, 1), color, "f" + LETTER[kept])
        tips.append((at, direction, color & kept))
    for at, direction, color in tips:
        crystals.append(m.walk(at, direction, rng.randint(*bends), color,
                               "o" + suffix(color))[0])
    for _ in range(slot.get("doors", 0)):
        spots = list(m.plain().items())
        at, _ = rng.choice(spots or [None])
        key = rng.choice(crystals)
        if ":" not in m.words[key]:
            m.words[key] += ":" + "abcdef"[m.labels]
            m.labels += 1
        m.words[at] = "D:" + m.words[key].split(":")[1]
    for _ in range(slot.get("decoys", 0)):
        spots = m.plain()
        if rng.random() < 0.5 and spots:  # on the way of the light: to be put edge on
            at = rng.choice(sorted(spots))
            m.words[at], m.solved[at] = "M", spots[at] % 2 * 2
        elif m.empty():
            at = rng.choice(m.empty())
            m.words[at], m.solved[at] = "M", rng.randrange(4)
    m.crop()
    mirrors = [at for at, word in m.words.items() if word == "M"]
    rng.shuffle(mirrors)
    sliding = mirrors[: slot.get("rails", 0)]
    for at in sliding:
        slide(m, at, rng.choice(slot.get("stops", (2,))))
    walls = m.empty()
    rng.shuffle(walls)
    for at in walls[: rng.randint(*slot.get("walls", (0, 0)))]:
        m.words[at] = "#"
    for at in mirrors[len(sliding):]:
        if rng.random() < slot.get("fixed", 0):
            m.words[at] = MARK[m.solved[at]]
        else:
            away = 1 if rng.random() < 0.35 else rng.choice((1, 2, 3))
            m.words[at] = str((m.solved[at] - away) % 4)
    for at, word in list(m.words.items()):
        if word[0] == "@":
            m.words[at] = "@" + ARROW[(ARROW.index(word[1]) - rng.randint(1, 3)) % 4] + word[2:]
    return m.text()


def slide(m, at, stops):
    """Puts a mirror on a rail: its place is one of the stops, and it starts on another."""
    across = m.rng.random() < 0.5
    free = [cell for cell in m.empty() if cell[1 if across else 0] == at[1 if across else 0]
            and abs(cell[0] - at[0]) + abs(cell[1] - at[1]) <= 4]
    free = [cell for cell in free if clear(m, at, cell)]
    if len(free) < stops - 1:
        raise Stuck
    others = m.rng.sample(free, stops - 1)
    line = sorted(others + [at])
    turn = line.index(at)
    first = m.rng.choice([i for i in range(len(line)) if i != turn])
    line = line[first:] + line[:first]
    mark = MARK[m.solved[at]]
    del m.words[at]
    for col in range(line_of(line, 0)[0], line_of(line, 0)[1] + 1):
        for row in range(line_of(line, 1)[0], line_of(line, 1)[1] + 1):
            m.way.setdefault((col, row), set()).update((0, 1))  # (nothing more goes there)
    m.rails.append(f"rail {mark} " + " ".join(f"{c},{r}" for c, r in line))


def line_of(cells, axis):
    """From where to where cells go, across or down."""
    return min(cell[axis] for cell in cells), max(cell[axis] for cell in cells)


def clear(m, a, b):
    """No piece stands between two cells of a row or a column."""
    dx = (b[0] > a[0]) - (b[0] < a[0])
    dy = (b[1] > a[1]) - (b[1] < a[1])
    at = (a[0] + dx, a[1] + dy)
    while at != b:
        if at in m.words:
            return False
        at = (at[0] + dx, at[1] + dy)
    return True


def judge(text, slot):
    """How good a board is for its slot (higher is better), with what was measured."""
    level = parse(text)
    if any(s in level.cells for p in level.of("slider") for s in p["stops"]):
        return None
    start = tuple(p["start"] for p in level.movers)
    first = trace(level, start)
    if first is None or won(level, first):
        return None
    best, rivals = solve(level, 30000, rivals=True)
    if best is None:
        return None
    moved = len(taps(level, best.states))
    low, high = slot["par"]
    if not low <= best.par <= high:
        return None
    needed = sum(1 for s in best.states if s is not None)
    idle = len(level.movers) - needed
    doors = sum(1 for d in level.of("door"))
    if doors and not doors_matter(level, best):
        return None
    record = set()
    trace(level, tuple(p["start"] if s is None else s for p, s in zip(level.movers, best.states)),
          record)
    filled = len({at for at, _ in record} | set(level.cells)) / (level.columns * level.rows)
    score = (filled * 6 + min(best.explored, slot["hard"]) / slot["hard"] * 10 + moved * 0.6
             - rivals * 1.2 - idle * 0.5 - len(first) * 0.8)
    return score, best.par, best.explored, rivals, moved


def doors_matter(level, best):
    """Every door is gone through by the light of the solution."""
    record = set()
    states = tuple(p["start"] if s is None else s for p, s in zip(level.movers, best.states))
    trace(level, states, record)
    cells = {at for at, _ in record}
    return all(d["at"] in cells for d in level.of("door"))


# What each level is made of. The first of each world is written by hand in levels.txt.
SLOTS = {
    1: [
        {"size": (5, 6), "bends": (2, 2), "par": (3, 3), "hard": 12},
        {"size": (5, 6), "bends": (3, 3), "par": (4, 5), "hard": 25, "walls": (1, 2)},
        {"size": (5, 7), "bends": (2, 2), "lamps": "ww", "par": (4, 6), "hard": 30},
        {"size": (5, 7), "bends": (3, 4), "par": (5, 7), "hard": 40, "walls": (1, 3),
         "fixed": 0.2},
        {"size": (6, 7), "bends": (2, 3), "lamps": "ww", "par": (6, 8), "hard": 60,
         "walls": (1, 3)},
        {"size": (6, 7), "bends": (4, 5), "par": (6, 9), "hard": 90, "walls": (2, 4),
         "decoys": 1},
        {"size": (6, 7), "bends": (2, 3), "lamps": "ww", "par": (7, 10), "hard": 130,
         "walls": (1, 3), "decoys": 2},
        {"size": (6, 8), "bends": (3, 4), "lamps": "ww", "par": (8, 11), "hard": 200,
         "walls": (2, 4), "decoys": 1},
        {"size": (6, 8), "bends": (5, 6), "par": (8, 12), "hard": 250, "walls": (2, 4),
         "decoys": 3},
        {"size": (6, 8), "bends": (2, 3), "lamps": "www", "par": (9, 13), "hard": 350,
         "walls": (1, 3), "decoys": 1},
        {"size": (7, 8), "bends": (3, 4), "lamps": "www", "par": (11, 15), "hard": 600,
         "walls": (2, 4), "decoys": 2},
    ],
    2: [
        {"size": (5, 6), "bends": (1, 1), "relays": 1, "par": (2, 4), "hard": 12},
        {"size": (5, 7), "bends": (1, 2), "relays": 1, "par": (4, 6), "hard": 30,
         "walls": (0, 2)},
        {"size": (6, 7), "bends": (1, 2), "relays": 2, "par": (5, 7), "hard": 50,
         "walls": (1, 2)},
        {"size": (6, 7), "bends": (1, 2), "relays": 2, "par": (6, 8), "hard": 80,
         "walls": (1, 3), "decoys": 1},
        {"size": (6, 7), "bends": (1, 2), "relays": 1, "lamps": "ww", "par": (6, 9), "hard": 110,
         "walls": (1, 3)},
        {"size": (6, 8), "bends": (1, 2), "relays": 3, "par": (7, 10), "hard": 160,
         "walls": (1, 3)},
        {"size": (6, 8), "bends": (2, 2), "relays": 2, "par": (8, 11), "hard": 220,
         "walls": (1, 3), "decoys": 1},
        {"size": (6, 8), "bends": (1, 2), "relays": 2, "lamps": "ww", "par": (8, 12),
         "hard": 300, "walls": (1, 3), "decoys": 1},
        {"size": (7, 8), "bends": (1, 3), "relays": 3, "par": (9, 13), "hard": 450,
         "walls": (2, 4), "decoys": 1},
        {"size": (7, 8), "bends": (1, 2), "relays": 4, "par": (10, 14), "hard": 600,
         "walls": (2, 4), "decoys": 1},
        {"size": (7, 8), "bends": (1, 3), "relays": 3, "lamps": "ww", "par": (11, 16),
         "hard": 900, "walls": (2, 4), "decoys": 1},
    ],
    3: [
        {"size": (5, 6), "bends": (1, 1), "lamps": "rb", "par": (2, 4), "hard": 12},
        {"size": (6, 7), "bends": (1, 2), "lamps": "rgb", "par": (5, 8), "hard": 60},
        {"size": (6, 7), "bends": (1, 1), "lamps": "ww", "glass": 2, "par": (4, 6), "hard": 30},
        {"size": (6, 7), "bends": (0, 1), "prisms": 1, "par": (3, 5), "hard": 25},
        {"size": (6, 7), "bends": (1, 2), "prisms": 1, "par": (5, 8), "hard": 70,
         "walls": (0, 2)},
        {"size": (6, 8), "bends": (1, 2), "prisms": 1, "relays": 1, "par": (6, 9), "hard": 110,
         "walls": (1, 2)},
        {"size": (6, 8), "bends": (1, 2), "lamps": "wym", "glass": 3, "par": (7, 10),
         "hard": 160, "walls": (1, 2)},
        {"size": (7, 8), "bends": (1, 2), "prisms": 1, "relays": 2, "par": (8, 11), "hard": 250,
         "walls": (1, 3)},
        {"size": (7, 8), "bends": (1, 2), "prisms": 1, "par": (8, 12), "lamps": "wy", "glass": 1,
         "hard": 300, "walls": (1, 3)},
        {"size": (7, 9), "bends": (1, 2), "prisms": 2, "lamps": "ww", "par": (9, 14),
         "hard": 600, "walls": (1, 3)},
        {"size": (7, 9), "bends": (1, 2), "prisms": 1, "relays": 3, "par": (11, 16),
         "hard": 900, "walls": (1, 3), "decoys": 1},
    ],
    4: [
        {"size": (6, 7), "bends": (1, 1), "lamps": "ww", "doors": 1, "par": (3, 5), "hard": 20,
         "walls": (1, 3)},
        {"size": (6, 7), "bends": (1, 2), "lamps": "ww", "doors": 1, "par": (5, 7), "hard": 50,
         "walls": (2, 4)},
        {"size": (6, 8), "bends": (1, 2), "relays": 1, "lamps": "ww", "doors": 1, "par": (6, 9),
         "hard": 100, "walls": (2, 4)},
        {"size": (6, 8), "bends": (1, 2), "lamps": "www", "doors": 2, "par": (6, 10),
         "hard": 140, "walls": (2, 4)},
        {"size": (6, 8), "bends": (1, 2), "lamps": "rb", "doors": 2, "relays": 1, "par": (7, 10),
         "hard": 180, "walls": (2, 4), "decoys": 1},
        {"size": (7, 8), "bends": (1, 3), "lamps": "ww", "doors": 2, "relays": 1, "par": (8, 12),
         "hard": 260, "walls": (3, 5)},
        {"size": (7, 8), "bends": (1, 2), "prisms": 1, "doors": 2, "par": (8, 12), "hard": 300,
         "walls": (3, 5)},
        {"size": (7, 8), "bends": (1, 2), "lamps": "www", "doors": 3, "relays": 1,
         "par": (9, 13), "hard": 450, "walls": (3, 5)},
        {"size": (7, 9), "bends": (2, 3), "lamps": "ww", "doors": 2, "relays": 2,
         "par": (10, 15), "hard": 600, "walls": (3, 6)},
        {"size": (7, 9), "bends": (1, 2), "prisms": 1, "relays": 1, "doors": 3, "par": (10, 15),
         "hard": 700, "walls": (3, 6), "decoys": 1},
        {"size": (7, 9), "bends": (1, 3), "lamps": "rgb", "relays": 2, "doors": 3,
         "par": (12, 17), "hard": 1000, "walls": (3, 6)},
    ],
    5: [
        {"size": (5, 7), "bends": (1, 2), "rails": 1, "par": (2, 4), "hard": 12},
        {"size": (6, 7), "bends": (2, 3), "rails": 2, "stops": (2, 3), "par": (4, 7), "hard": 40,
         "walls": (0, 2)},
        {"size": (6, 7), "bends": (1, 2), "lamps": "ww", "rails": 2, "stops": (2, 3),
         "par": (5, 8), "hard": 80, "walls": (1, 3)},
        {"size": (6, 8), "bends": (1, 2), "relays": 2, "rails": 2, "stops": (2, 3),
         "par": (6, 9), "hard": 130, "walls": (1, 3)},
        {"size": (6, 8), "bends": (1, 2), "lamps": "ww", "turning": 1, "rails": 1,
         "stops": (3,), "par": (7, 10), "hard": 180, "walls": (1, 3)},
        {"size": (7, 8), "bends": (1, 2), "prisms": 1, "rails": 2, "stops": (2, 3),
         "par": (7, 11), "hard": 260, "walls": (1, 3)},
        {"size": (7, 8), "bends": (1, 2), "lamps": "ww", "doors": 2, "rails": 2,
         "stops": (2, 3), "par": (8, 12), "hard": 350, "walls": (2, 4), "relays": 1},
        {"size": (7, 9), "bends": (1, 2), "relays": 3, "rails": 3, "stops": (2, 3),
         "par": (9, 13), "hard": 500, "walls": (2, 4)},
        {"size": (7, 9), "bends": (1, 2), "lamps": "rgb", "turning": 0.5, "rails": 2,
         "stops": (3,), "par": (10, 15), "hard": 700, "walls": (2, 4), "relays": 1},
        {"size": (7, 9), "bends": (1, 2), "prisms": 1, "relays": 1, "doors": 2, "rails": 2,
         "stops": (2, 3), "par": (11, 16), "hard": 900, "walls": (2, 4)},
        {"size": (7, 9), "bends": (2, 2), "prisms": 1, "relays": 2, "doors": 2, "rails": 2,
         "stops": (2, 3), "turning": 1, "par": (13, 20), "hard": 1500, "walls": (2, 4)},
    ],
}


def best_for(job):
    world, index, seed, tries = job
    slot = SLOTS[world][index]
    rng = random.Random(f"{seed}/{world}/{index}")
    best = None
    made = 0
    for _ in range(tries * 40):
        if made >= tries:
            break
        try:
            text = make(rng, slot)
        except (Stuck, TypeError, IndexError):
            continue
        made += 1
        found = judge(text, slot)
        if found and (best is None or found[0] > best[0][0]):
            best = (found, text)
    return world, index, best


def main():
    seed = sys.argv[1] if len(sys.argv) > 1 else "1"
    tries = int(sys.argv[2]) if len(sys.argv) > 2 else 1500
    worlds = [int(w) for w in sys.argv[3].split(",")] if len(sys.argv) > 3 else list(SLOTS)
    jobs = [(w, i, seed, tries) for w in worlds for i in range(len(SLOTS[w]))]
    with multiprocessing.Pool(3) as pool:
        for world, index, best in pool.imap(best_for, jobs, chunksize=1):
            if best is None:
                print(f"== {world}-{index + 2}  (nothing found)\n", flush=True)
                continue
            (score, par, explored, rivals, moved), text = best
            print(f"== {world}-{index + 2}  # par {par}, {explored} choices, {rivals} other ways,"
                  f" {moved} pieces, score {score:.1f}\n{text}\n", flush=True)


if __name__ == "__main__":
    main()
