"""The flight of the comet, step for step as the engine makes it (modules gravity2d, area2d and
launch2d), so that a throw can be searched for without running the game. The scenarios written from
what is found here are then played by the real engine: they are the proof.

A hole is a small dictionary (see holes.py). Lengths are world units, times are ticks (60 a second).
"""

import math

TICK = 1.0 / 60.0
COMET = 14.0  # its radius
SPEED = 720.0  # at full power
MIN_POWER = 0.04
BOUNCE = 0.9
GOAL = 36.0  # the radius of the ring
GOAL_PULL = (260.0, 150.0, 1.0)  # strength at its edge, reach, fade
FLIGHT = 480  # ticks: a comet that flies longer is lost (flight_max)
WIDTH, HEIGHT = 1600.0, 800.0  # the sky that is seen, centred on 0, 0
MARGIN = 260.0  # how far outside it the comet may go

PLANET_PULL = 8.5  # strength at the surface, per unit of radius: a big planet pulls harder
HOLE_PULL = 24.0  # the same for a black hole, whose radius is the one that swallows


def orbit_place(orbit, ticks):
    """Where something that goes round is after so many ticks: as gravity2d.Orbit."""
    cx, cy, radius, period, angle, flat, tilt = orbit
    a = math.radians(angle + 360.0 * ticks * TICK / period)
    along, across = math.cos(a) * radius, math.sin(a) * radius * flat
    t = math.radians(tilt)
    return (cx + along * math.cos(t) - across * math.sin(t),
            cy + along * math.sin(t) + across * math.cos(t))


class Sky:
    """A hole made ready to fly in: every disc with what it does, every wind."""

    def __init__(self, hole):
        self.hole = hole
        self.discs = []  # (kind, radius, pull, reach, fade, place or None, orbit or None)
        for x, y, r, *_ in hole["planets"]:
            self.discs.append(("land", r, PLANET_PULL * r, 0.0, 2.0, (x, y), None))
        for around, distance, r, period, angle in hole.get("moons", []):
            x, y = hole["planets"][around][:2]
            self.discs.append(("land", r, PLANET_PULL * r, 0.0, 2.0, None,
                               (x, y, distance, period, angle, 1.0, 0.0)))
        for x, y, r in hole.get("voids", []):
            self.discs.append(("lost", r, HOLE_PULL * r, 0.0, 2.0, (x, y), None))
        for rock in hole.get("rocks", []):
            x, y, r = rock[:3]
            if len(rock) > 3:  # drifts: (x, y, r, how far, period, angle, tilt)
                far, period, angle, tilt = rock[3:]
                self.discs.append(("bounce", r, 0.0, 0.0, 0.0, None,
                                   (x, y, far, period, angle, 0.0, tilt)))
            else:
                self.discs.append(("bounce", r, 0.0, 0.0, 0.0, (x, y), None))
        strength, reach, fade = GOAL_PULL
        goal = hole["goal"]
        self.goal = len(self.discs)
        if len(goal) > 2:  # goes round: (x, y, distance, period, angle)
            self.discs.append(("goal", GOAL, strength, reach, fade, None, (*goal, 1.0, 0.0)))
        else:
            self.discs.append(("goal", GOAL, strength, reach, fade, tuple(goal), None))
        self.winds = [(x, y, w / 2, h / 2, px, py) for x, y, w, h, px, py in hole.get("winds", [])]
        self.moves = any(disc[6] for disc in self.discs)
        self.cache = {}
        self.bounces = 0  # of the last throw

    def places(self, tick):
        """Where every disc is once tick ticks have run."""
        if not self.moves:
            tick = 0
        found = self.cache.get(tick)
        if found is None:
            found = [disc[5] if disc[5] else orbit_place(disc[6], tick) for disc in self.discs]
            self.cache[tick] = found
        return found

    def rest(self, place, tick):
        """Where a comet at rest is: place is (disc, angle in degrees) on its surface."""
        disc, angle = place
        x, y = self.places(tick)[disc]
        far = self.discs[disc][1] + COMET
        return x + far * math.cos(math.radians(angle)), y + far * math.sin(math.radians(angle))

    def tee(self):
        return 0, self.hole["tee"]

    def throw(self, place, tick, angle, power, path=None):
        """A throw made on the tick number tick (from 0), from a place of rest: how it ends
        ("goal", "land", "lost"), on what tick, and where it lands."""
        self.bounces = 0
        x, y = self.rest(place, tick)
        a = math.radians(angle)
        if math.cos(a - math.radians(place[1])) <= 0.06:
            return "refused", tick, None
        vx, vy = math.cos(a) * SPEED * power, math.sin(a) * SPEED * power
        discs, winds = self.discs, self.winds
        pulls = [(i, d[1], d[2], d[3], d[4]) for i, d in enumerate(discs) if d[2] > 0.0]
        still = None if self.moves else self.places(0)
        left, right = -WIDTH / 2 - MARGIN, WIDTH / 2 + MARGIN
        top, bottom = -HEIGHT / 2 - MARGIN, HEIGHT / 2 + MARGIN
        sqrt = math.sqrt
        for step in range(FLIGHT):
            places = still or self.places(tick + step + 1)
            if step:
                ax = ay = 0.0
                for i, body, pull, reach, fade in pulls:
                    px, py = places[i]
                    dx, dy = px - x, py - y
                    d = sqrt(dx * dx + dy * dy)
                    if d <= 0.0 or (reach and d > reach):
                        continue
                    if d < body:
                        share = d / body
                    elif fade == 2.0:
                        share = body / d
                        share *= share
                    else:
                        share = body / d
                    share *= pull / d
                    ax += dx * share
                    ay += dy * share
                vx += ax * TICK
                vy += ay * TICK
            x += vx * TICK
            y += vy * TICK
            for wx, wy, hw, hh, px, py in winds:
                if abs(x - wx) <= hw and abs(y - wy) <= hh:
                    vx += px * TICK
                    vy += py * TICK
            for i, (px, py) in enumerate(places):
                dx, dy = x - px, y - py
                kind, radius = discs[i][0], discs[i][1]
                reach = radius + COMET
                squared = dx * dx + dy * dy
                if squared >= reach * reach:
                    continue
                if kind == "goal":
                    return "goal", tick + step + 1, None
                if kind == "lost":
                    return "lost", tick + step + 1, None
                d = sqrt(squared)
                nx, ny = dx / d, dy / d
                into = vx * nx + vy * ny
                if into >= 0.0 and reach - d < COMET * 0.5:
                    continue
                if kind == "land":
                    return "land", tick + step + 1, (i, math.degrees(math.atan2(dy, dx)))
                self.bounces += 1
                x, y = px + nx * reach, py + ny * reach
                if into < 0.0:
                    vx -= (1.0 + BOUNCE) * into * nx
                    vy -= (1.0 + BOUNCE) * into * ny
            if path is not None:
                path.append((x, y))
            if x < left or x > right or y < top or y > bottom:
                return "lost", tick + step + 1, None
        return "lost", tick + FLIGHT, None
