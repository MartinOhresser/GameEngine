"""Searches a hole for throws that reach its goal: fewest strokes first, and only throws that stay
good when the hand shakes a little. What it finds sets the par, and becomes the scenario that plays
the hole in the real engine."""

import math
import sys

from flight import MIN_POWER, Sky

FIRST = 60  # the tick of the first throw looked at
PAUSE = 50  # ticks between a landing and the next throw

SHAKES = [(da, dp) for da in (-1.2, -0.6, 0.0, 0.6, 1.2) for dp in (-0.025, 0.0, 0.025)]


def times(sky, tick):
    return [tick, tick + 80, tick + 170] if sky.moves else [tick]


def grid(step_angle, step_power):
    angles = [i * step_angle for i in range(int(360 / step_angle))]
    count = round((1.0 - 0.16) / step_power)
    return [(a, 0.16 + step_power * p) for a in angles for p in range(count + 1)]


COARSE = grid(3.0, 0.07)


def steady(sky, place, tick, angle, power, wanted):
    """The share of slightly shaken throws that end the same way: at the goal, or on the disc."""
    same = 0
    for da, dp in SHAKES:
        end, _, at = sky.throw(place, tick, angle + da, min(max(power + dp, MIN_POWER), 1.0))
        if wanted == "goal":
            same += end == "goal"
        else:
            same += end == "land" and at[0] == wanted and True
    return same / len(SHAKES)


def look(sky, place, tick):
    """Every throw of the coarse grid from a place: goals [(tick, angle, power)], landings by disc,
    and the share of throws that reach the goal."""
    goals, landings, made = [], {}, 0
    for when in times(sky, tick):
        for angle, power in COARSE:
            end, at_tick, at = sky.throw(place, when, angle, power)
            if end == "refused":
                continue
            made += 1
            if end == "goal":
                goals.append((when, angle, power, at_tick))
            elif end == "land" and at[0] != place[0]:
                landings.setdefault(at[0], []).append((when, angle, power, at_tick, at))
    return goals, landings, len(goals) / max(made, 1)


def best(sky, place, throws, wanted, floor, limit=40):
    """The steadiest of some throws, or None when none is steady enough."""
    found = None
    stride = max(1, len(throws) // limit)
    for throw in throws[::stride]:
        share = steady(sky, place, throw[0], throw[1], throw[2], wanted)
        if share >= floor and (found is None or share > found[0]):
            found = (share, throw)
            if share == 1.0:
                break
    return found


def solve(hole, most=3, floor=0.8):
    """{"strokes": k, "throws": [(tick, angle, power)], "ease": share, "steady": share}, or None
    when no steady way of at most `most` strokes was found."""
    sky = Sky(hole)
    states = [(sky.tee(), FIRST, [])]
    seen = {0}
    for stroke in range(1, most + 1):
        following, found = [], None
        for place, tick, before in states:
            goals, landings, ease = look(sky, place, tick)
            good = best(sky, place, goals, "goal", floor)
            if good and (found is None or good[0] > found["steady"]):
                found = {"strokes": stroke, "throws": before + [good[1][:3]], "ease": ease,
                         "steady": good[0]}
            for disc, throws in landings.items():
                if disc in seen:
                    continue
                landed = best(sky, place, throws, disc, 0.9, 12)
                if landed:
                    throw = landed[1]
                    following.append((throw[4], throw[3] + PAUSE, before + [throw[:3]]))
        if found:
            return found
        seen.update(place[0] for place, _, _ in following)
        states = following[:8]
    return None


def bend(path):
    """How much a flight turns, in degrees: 0 for one that goes straight."""
    total, last = 0.0, None
    for (ax, ay), (bx, by) in zip(path[::3], path[3::3]):
        way = math.atan2(by - ay, bx - ax)
        if last is not None:
            total += abs((way - last + math.pi) % (2 * math.pi) - math.pi)
        last = way
    return math.degrees(total)


def fly(hole, throws):
    """The paths of throws made one after the other, and how the last one ends."""
    sky = Sky(hole)
    place, paths, end = sky.tee(), [], None
    for tick, angle, power in throws:
        path = []
        end, _, at = sky.throw(place, tick, angle, power, path)
        paths.append(path)
        if end == "land":
            place = at
    return paths, end


def clear(hole, x, y, room):
    """Whether a star at (x, y) is seen, and apart from everything."""
    if abs(x) > 740 or abs(y) > 345:
        return False
    sky = Sky(hole)
    for tick in range(0, 1200, 40) if sky.moves else (0,):
        for (px, py), disc in zip(sky.places(tick), sky.discs):
            if math.hypot(x - px, y - py) < disc[1] + room:
                return False
    return True


def stars(hole, solution):
    """Three stars: two along the way found, one along another throw from the tee, off that way."""
    paths, _ = fly(hole, solution["throws"])
    way = [point for path in paths for point in path]
    placed = []

    def put(points, apart):
        for x, y in points:
            if clear(hole, x, y, 46) and all(math.hypot(x - a, y - b) > apart for a, b in placed):
                placed.append((round(x), round(y)))
                return True
        return False

    count = len(way)
    put(way[int(count * 0.3):] + way[:int(count * 0.3)], 150)
    put(way[int(count * 0.65):] + way, 150)
    sky = Sky(hole)
    for far in (170, 110):
        if len(placed) >= 3:
            break
        for angle in range(0, 360, 7):
            for power in (0.9, 0.6, 0.75, 0.45):
                path = []
                end, _, _ = sky.throw(sky.tee(), FIRST, angle, power, path)
                if end not in ("goal", "land"):
                    continue
                off = [p for p in path[10:] if all(math.hypot(p[0] - a, p[1] - b) > far
                                                   for a, b in way[::6])]
                if off and put(off[len(off) // 2:], 150):
                    break
            if len(placed) >= 3:
                break
    return placed


def check(holes):
    """Proves that every hole can be made within its par by the throws written with it, and says
    how hard it is. Returns whether all of them hold."""
    good = True
    for number, hole in enumerate(holes, 1):
        paths, end = fly(hole, hole["way"])
        sky = Sky(hole)
        place = sky.tee()
        for throw in hole["way"][:-1]:
            place = sky.throw(place, *throw)[2]
        share = steady(sky, place, *hole["way"][-1], "goal") if place else 0.0
        under = hole["par"] - len(hole["way"])
        fine = end == "goal" and under >= 0 and share >= 0.8 and len(hole["stars"]) == 3
        good = good and fine
        print(f"{number:2} {'ok' if fine else 'NO'}  par {hole['par']}, made in {len(hole['way'])}, "
              f"holds {share:4.0%} of shakes, turns {sum(map(bend, paths)):4.0f} degrees")
    return good


if __name__ == "__main__":
    from holes import HOLES
    sys.exit(0 if check(HOLES) else 1)
