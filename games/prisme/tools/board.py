"""The boards of prisme: how a level is written, and what light does on it.

A level is a few lines of text, one cell a word (see `parse`). `trace` follows the light exactly
as the engine does (modules beam2d and collision2d), so that `solve` can prove a level has a
solution and find the fewest taps it takes. Plain Python: no package is needed.
"""
import heapq
import itertools

# Directions, clockwise from the right (y goes down): dx, dy. The angle of a ray is 90 * index.
STEPS = [(1, 0), (0, 1), (-1, 0), (0, -1)]
ARROWS = {">": 0, "v": 1, "<": 2, "^": 3}
# The colours of light, as sets of red (1), green (2) and blue (4).
COLORS = {"r": 1, "g": 2, "b": 4, "y": 3, "m": 5, "c": 6, "w": 7}
# A mirror in state s is turned by 45 * s degrees: - \ | /. Where it sends a ray that goes in
# direction d; None: along its edge, it goes past.
MIRRORS = {"-": 0, "\\": 1, "|": 2, "/": 3}


def reflect(direction, state):
    if state == 0:
        return None if direction in (0, 2) else (direction + 2) % 4
    if state == 2:
        return None if direction in (1, 3) else (direction + 2) % 4
    if state == 1:
        return {0: 1, 1: 0, 2: 3, 3: 2}[direction]
    return {0: 3, 3: 0, 2: 1, 1: 2}[direction]


class Level:
    """One board. cells: {(col, row): piece}; movers: the pieces a tap changes."""

    def __init__(self, columns, rows):
        self.columns, self.rows = columns, rows
        self.cells = {}
        self.movers = []  # pieces with "states" and "start"
        self.name = ""

    def add(self, at, piece):
        piece["at"] = at
        if piece["kind"] != "slider":
            self.cells[at] = piece
        if piece.get("states", 1) > 1:
            piece["mover"] = len(self.movers)
            self.movers.append(piece)
        return piece

    def of(self, *kinds):
        found = [p for p in self.cells.values() if p["kind"] in kinds]
        found += [p for p in self.movers if p["kind"] in kinds and p["kind"] == "slider"]
        return found


def parse_piece(word):
    """The piece a word of a board stands for."""
    if word == "#":
        return {"kind": "wall"}
    if word in "0123":
        return {"kind": "mirror", "states": 4, "start": int(word)}
    if word in MIRRORS:
        return {"kind": "fixed", "state": MIRRORS[word]}
    word, _, label = word.partition(":")
    head, rest = word[0], word[1:]
    if head in ARROWS:  # a lamp: >, >r
        return {"kind": "lamp", "dir": ARROWS[head], "color": COLORS[rest or "w"]}
    if head == "@":  # a lamp that turns a quarter at each tap: @>, @>r
        return {"kind": "lamp", "dir": 0, "states": 4, "start": ARROWS[rest[0]],
                "color": COLORS[rest[1:] or "w"]}
    if head == "o":  # a crystal: o, or, o>, orv (takes red, shines down), o:a (opens a)
        piece = {"kind": "crystal", "color": COLORS["w"], "emits": None, "label": label}
        for letter in rest:
            if letter in ARROWS:
                piece["emits"] = ARROWS[letter]
            else:
                piece["color"] = COLORS[letter]
        return piece
    if head == "f":  # coloured glass: fr
        return {"kind": "filter", "lets": COLORS[rest]}
    if head == "P":  # a prism: green goes out at the arrow, red to its left, blue to its right
        return {"kind": "prism", "dir": ARROWS[rest]}
    if head == "D":  # a door that opens while the crystals with its label are lit
        return {"kind": "door", "label": label}
    raise ValueError("unknown piece: " + word)


def parse(text):
    """A board from its lines. "." is an empty cell. A line "rail X a b c" after the board says
    that the mirror or wall X (one of - \\ | / #) slides between the cells a, b, c (col,row) and
    starts on the first one."""
    lines = [line.split() for line in text.strip().splitlines() if line.strip()]
    board = [line for line in lines if line[0] != "rail"]
    level = Level(len(board[0]), len(board))
    for row, line in enumerate(board):
        if len(line) != level.columns:
            raise ValueError(f"row {row} has {len(line)} cells, not {level.columns}: {line}")
        for col, word in enumerate(line):
            if word != ".":
                level.add((col, row), parse_piece(word))
    for line in lines:
        if line[0] == "rail":
            stops = [tuple(int(n) for n in stop.split(",")) for stop in line[2:]]
            for col in range(min(stops)[0], max(stops)[0] + 1):
                for row in range(min(s[1] for s in stops), max(s[1] for s in stops) + 1):
                    if (col, row) in level.cells:
                        raise ValueError(f"the rail {' '.join(line)} goes through {col},{row}")
            level.add(stops[0], {"kind": "slider", "stops": stops, "states": len(stops),
                                 "start": 0, "state": MIRRORS.get(line[1])})
    return level


class Needs(Exception):
    """The light meets a piece whose state is not chosen yet."""

    def __init__(self, mover):
        super().__init__()
        self.mover = mover


def trace(level, states, record=None):
    """The crystals lit once the light has settled, or None when it never does. states: the state
    of each mover, None when not chosen (raises Needs if the light depends on it). record: a set
    that receives every (cell, direction) the light goes through."""
    sliders = {}
    for piece in level.movers:
        if piece["kind"] == "slider":
            for index, stop in enumerate(piece["stops"]):
                sliders.setdefault(stop, []).append((piece, index))
    crystals = level.of("crystal")
    lit = frozenset()
    seen = set()
    while True:
        if lit in seen:
            return None
        seen.add(lit)
        labels = {c["label"] for c in crystals if c["label"]}
        powered = {name for name in labels
                   if all(c["at"] in lit for c in crystals if c["label"] == name)}
        rays = []
        for piece in level.of("lamp"):
            turn = piece["dir"]
            if "mover" in piece:
                turn = states[piece["mover"]]
                if turn is None:
                    raise Needs(piece["mover"])
            rays.append((piece["at"], turn, piece["color"]))
        for piece in crystals:
            if piece["emits"] is not None and piece["at"] in lit:
                rays.append((piece["at"], piece["emits"], piece["color"]))
        received = {}
        sent = set()
        while rays:
            at, direction, color = rays.pop()
            if (at, direction, color) in sent:
                continue
            sent.add((at, direction, color))
            end, color = follow(level, sliders, states, powered, at, direction, color, record)
            if end is None or (end == at and level.cells[end]["kind"] == "crystal"):
                continue  # (its own light does not keep a crystal lit)
            received[end] = received.get(end, 0) | color
            piece = level.cells[end]
            if piece["kind"] == "prism":
                for part, side in ((1, 3), (2, 0), (4, 1)):
                    if received[end] & part:
                        rays.append((end, (piece["dir"] + side) % 4, part))
        now = frozenset(c["at"] for c in crystals if received.get(c["at"], 0) == c["color"])
        if now == lit:
            return lit
        lit = now


def follow(level, sliders, states, powered, at, direction, color, record):
    """Follows one ray to what stops it: the cell of a crystal or a prism (None: anything else),
    and the colour it has there."""
    for _ in range(400):
        at = (at[0] + STEPS[direction][0], at[1] + STEPS[direction][1])
        if not (0 <= at[0] < level.columns and 0 <= at[1] < level.rows):
            return None, color
        if record is not None:
            record.add((at, direction))
        for piece, index in sliders.get(at, ()):
            if states[piece["mover"]] is None:
                raise Needs(piece["mover"])
            if states[piece["mover"]] == index:
                if piece["state"] is None:
                    return None, color
                turned = reflect(direction, piece["state"])
                direction = direction if turned is None else turned
        piece = level.cells.get(at)
        if piece is None:
            continue
        kind = piece["kind"]
        if kind in ("crystal", "prism"):
            return at, color
        if kind in ("wall", "lamp"):
            return None, color
        if kind == "door":
            if piece["label"] not in powered:
                return None, color
        elif kind == "filter":
            color &= piece["lets"]
            if color == 0:
                return None, color
        else:
            state = piece.get("state")
            if kind == "mirror":
                state = states[piece["mover"]]
                if state is None:
                    raise Needs(piece["mover"])
            turned = reflect(direction, state)
            direction = direction if turned is None else turned
    return None, color  # (round and round between mirrors: the range of a ray is finite)


def won(level, lit):
    return lit is not None and len(lit) == len(level.of("crystal"))


class Solution:
    def __init__(self, par, states, explored):
        self.par, self.states, self.explored = par, states, explored


def solve(level, limit=40000, rivals=False):
    """The fewest taps that light every crystal, and the states they lead to (None for the pieces
    that do not matter); None when there is no solution. Pieces are chosen in the order the light
    meets them, the cheapest choices first, so the first solution found is the shortest. With
    rivals, also says how many other ways there are with as few taps."""
    count = itertools.count()
    queue = [(0, next(count), tuple([None] * len(level.movers)))]
    explored = 0
    best, others = None, 0
    while queue:
        cost, _, states = heapq.heappop(queue)
        if best is not None and cost > best.par:
            break
        explored += 1
        if explored > limit:
            return (best, others) if rivals else best
        try:
            lit = trace(level, states)
        except Needs as need:
            piece = level.movers[need.mover]
            for taps in range(piece["states"]):
                chosen = list(states)
                chosen[need.mover] = (piece["start"] + taps) % piece["states"]
                heapq.heappush(queue, (cost + taps, next(count), tuple(chosen)))
            continue
        if won(level, lit):
            if best is None:
                best = Solution(cost, states, explored)
                if not rivals:
                    return best
            else:
                others += 1
    return (best, others) if rivals else best


def taps(level, states):
    """The taps that lead to these states: [(piece, how many)], the pieces to tap only."""
    found = []
    for piece, state in zip(level.movers, states):
        if state is not None and state != piece["start"]:
            found.append((piece, (state - piece["start"]) % piece["states"]))
    return found
