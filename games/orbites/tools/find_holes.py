"""Draws holes at random for each system and keeps the ones worth playing: `find_holes.py FILE`
writes them to FILE, one a line, for holes.py to be picked from. Slow (tens of minutes)."""

import json
import math
import random
import sys
from multiprocessing import Pool

from flight import COMET, GOAL, Sky
from solve import FIRST, bend, fly, look, solve, stars


def apart(discs, x, y, r, room):
    return all(math.hypot(x - a, y - b) > r + c + room for a, b, c in discs)


def place(rng, discs, r, room, wide=700, high=320):
    for _ in range(60):
        x, y = rng.uniform(-wide + r, wide - r), rng.uniform(-high + r * 0.6, high - r * 0.6)
        if apart(discs, x, y, r, room):
            return round(x), round(y)
    return None


def draw(system, rng):
    """A hole of a system, drawn at random, or None when it did not fit."""
    tee_r = rng.choice([40, 46, 52])
    tee = (round(rng.uniform(-700, -560)), round(rng.uniform(-240, 240)), tee_r)
    if rng.random() < 0.25:
        tee = (round(rng.uniform(-120, 120)), round(rng.choice([-1, 1]) * rng.uniform(220, 300)),
               tee_r)
    hole = {"planets": [tee]}
    discs = [tee]
    goal = None
    for _ in range(40):
        x, y = round(rng.uniform(-690, 690)), round(rng.uniform(-300, 300))
        if math.hypot(x - tee[0], y - tee[1]) > 780:
            goal = (x, y)
            break
    if goal is None:
        return None
    if system == 2 and rng.random() < 0.3:
        hole["goal"] = (goal[0] * 0.85 // 1, goal[1] * 0.6 // 1, rng.choice([70, 90, 110]),
                        rng.choice([7, 9, -8]), rng.randrange(0, 360, 30))
        discs.append((hole["goal"][0], hole["goal"][1], GOAL + hole["goal"][2]))
    else:
        hole["goal"] = goal
        discs.append((*goal, GOAL))

    def add(kind, r, room):
        at = place(rng, discs, r, room)
        if at is None:
            return False
        hole.setdefault(kind, []).append((*at, r))
        discs.append((*at, r))
        return True

    most = {1: (1, 4), 2: (1, 3), 3: (1, 3), 4: (1, 3), 5: (1, 3)}[system]
    for _ in range(rng.randint(*most)):
        add("planets", rng.choice([58, 70, 84, 100, 120]), 62)
    if system in (2, 5) or (system == 3 and rng.random() < 0.3):
        for _ in range(rng.randint(1, 2 if system == 2 else 1)):
            around = rng.randrange(1, len(hole["planets"])) if len(hole["planets"]) > 1 else 0
            x, y, r = hole["planets"][around]
            size = rng.choice([22, 26, 32])
            far = r + size + rng.choice([48, 70, 100])
            others = [d for d in discs if d[:2] != (x, y)]
            if any(m[0] == around for m in hole.get("moons", [])) or not apart(
                    others, x, y, far + size, 34) or abs(y) + far + size > 380:
                continue
            hole.setdefault("moons", []).append(
                (around, far, size, rng.choice([6, 8, 10, -7, -9]), rng.randrange(0, 360, 15)))
            discs = others + [(x, y, far + size)]
        if system == 2 and "moons" not in hole and len(hole["goal"]) == 2:
            return None
    if system == 3 or (system == 5 and rng.random() < 0.5):
        for _ in range(rng.randint(1, 3) if system == 3 else 1):
            add("voids", rng.choice([20, 24, 28]), 110)
        if "voids" not in hole:
            return None
    if system == 4 or (system == 5 and rng.random() < 0.5):
        for _ in range(rng.randint(3, 9) if system == 4 else rng.randint(2, 4)):
            r = rng.choice([20, 26, 32, 40])
            if rng.random() < 0.25:
                far = rng.choice([60, 90, 120])
                at = place(rng, discs, far + r, 30)
                if at:
                    hole.setdefault("rocks", []).append(
                        (*at, r, far, rng.choice([4, 5, 6]), rng.randrange(0, 360, 45),
                         rng.choice([0, 90, 45, 135])))
                    discs.append((*at, far + r))
            else:
                add("rocks", r, 2 * COMET + 14)
        if system == 4 and len(hole.get("rocks", [])) < 3:
            return None
    if system == 5:
        for _ in range(rng.randint(1, 3)):
            w, h = rng.choice([220, 300, 380]), rng.choice([240, 340, 800])
            x, y = round(rng.uniform(-380, 560)), 0 if h == 800 else round(rng.uniform(-220, 220))
            if any(abs(x - a[0]) < (w + a[2]) / 2 + 20 and abs(y - a[1]) < (h + a[3]) / 2 + 20
                   for a in hole.get("winds", [])):
                continue
            force = rng.choice([260, 380, 520])
            px, py = rng.choice([(0, -1), (0, 1), (0, -1), (0, 1), (-1, 0), (0.7, 0.7),
                                 (0.7, -0.7)])
            hole.setdefault("winds", []).append((x, y, w, h, round(px * force), round(py * force)))
        if "winds" not in hole:
            return None
    toward = math.degrees(math.atan2(hole["goal"][1] - tee[1], hole["goal"][0] - tee[0]))
    hole["tee"] = round(toward + rng.uniform(-50, 50))
    return hole


def straight(hole):
    """Whether simply aiming at the goal, at full power or near, gets there."""
    sky = Sky(hole)
    x, y = sky.rest(sky.tee(), FIRST)
    gx, gy = sky.places(FIRST)[sky.goal]
    angle = math.degrees(math.atan2(gy - y, gx - x))
    return sum(sky.throw(sky.tee(), FIRST, angle + a, p)[0] == "goal"
               for a in (-2, 0, 2) for p in (1.0, 0.85))


def bends(hole):
    """How much the straightest of the throws that reach the goal from the tee turns, in degrees."""
    sky = Sky(hole)
    least = 360.0
    for tick, angle, power, _ in look(sky, sky.tee(), FIRST)[0]:
        path = []
        sky.throw(sky.tee(), tick, angle, power, path)
        least = min(least, bend(path))
    return round(least)


def worth(seed):
    """A hole drawn from a seed, solved, with its stars; None when it is not worth playing."""
    rng = random.Random(seed)
    system = 1 + seed % 5
    hole = draw(system, rng)
    if hole is None:
        return None
    direct = straight(hole)
    if direct and rng.random() < 0.93:
        return None
    found = solve(hole, most=3)
    if found is None:
        return None
    least = bends(hole)
    if least < 30 and rng.random() < 0.85:
        return None  # no need to look at what pulls
    hole["stars"] = stars(hole, found)
    if len(hole["stars"]) < 3:
        return None
    return {"system": system, "seed": seed, "hole": hole, "direct": direct, "bends": least,
            "turns": round(sum(bend(path) for path in fly(hole, found["throws"])[0])), **found}


def main():
    first, count = int(sys.argv[2]), int(sys.argv[3])
    with open(sys.argv[1], "a", encoding="utf-8") as out, Pool(int(sys.argv[4])) as pool:
        for one in pool.imap_unordered(worth, range(first, first + count), 4):
            if one:
                out.write(json.dumps(one) + "\n")
                out.flush()


if __name__ == "__main__":
    main()
