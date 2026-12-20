"""How far and how high the child goes, worked out from the numbers of his jump (world.py), tick by
tick as the engine does. Every leap that a level asks for is checked against it while the level is
written (path.py): one out of reach, or too close to the limit, stops the script."""
from world import FALL, JUMP, WALK

TICK = 1 / 60
EASY = 0.9  # the share of his reach that a leap may ask for


def flight(rise, twice=None):
    """How far he has gone when he comes down to `rise` above where he left the ground, running;
    twice: the second leap, so many ticks after the first. None: he never gets that high."""
    height, speed, best, ticks = 0.0, JUMP, 0.0, 0
    while ticks < 400:
        ticks += 1
        if twice is not None and ticks == twice:
            speed = JUMP
        speed -= FALL * TICK
        height += speed * TICK
        best = max(best, height)
        if speed < 0 and height <= rise and (twice is None or ticks > twice):
            return ticks * TICK * WALK if best >= rise else None
    return None


def farthest(rise, leaps=1):
    """The widest void he can cross to ground `rise` higher."""
    tries = [None] if leaps == 1 else list(range(14, 40))
    return max((reach for reach in (flight(rise, twice) for twice in tries) if reach), default=0)


def highest(leaps=1):
    one = JUMP * JUMP / (2 * FALL)
    return one * leaps


def check(where, width, rise, leaps):
    """Stops when a void of width, to ground rise higher, asks too much."""
    if rise > EASY * highest(leaps) or width > EASY * farthest(rise, leaps):
        raise SystemExit(f"{where}: a leap of {width:g} across and {rise:g} up is too much: "
                         f"{farthest(rise, leaps):.0f} across is the most he can do there")


def landing(rise, near, far, leaps=2):
    """When to leap again to come down between near and far units ahead, `rise` higher: ("one
    leap") None, or a number of ticks. The middle of the place is best."""
    middle = (near + far) / 2
    choices = []
    for twice in ([None] if leaps == 1 else [None, *range(12, 34)]):
        reach = flight(rise, twice)
        if reach is not None and near <= reach <= far:
            choices.append((abs(reach - middle), twice))
    if not choices:
        return False
    return min(choices, key=lambda one: one[0])[1]


if __name__ == "__main__":
    for leaps in (1, 2):
        print(f"{leaps} leap(s): {highest(leaps):.0f} up;",
              ", ".join(f"{farthest(rise, leaps):.0f} across at {rise:+d}"
                        for rise in (-100, 0, 60, 100, 200) if rise < highest(leaps)))
