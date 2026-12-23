"""Walking without sliding: the path of a foot that stays put while the body goes forward, the leg
that reaches it, and how much the planted feet of an animation read back from a .glb slide.

A walk is made for a speed (the extra "speed" of its clip), and an engine plays it at the pace of
the ground covered. So in the frame of the body, a planted foot must go back at that speed, evenly,
for as long as it is planted.
"""

from __future__ import annotations

import math

import numpy as np

from . import transform as T


def foot_path(phase: float, travel: float, duty: float) -> tuple[float, float]:
    """Where a foot is at phase (0 to 1, it lands at 0): (how far ahead of its middle place, how
    far lifted, from 0 to 1). It is planted while phase < duty and then goes back by travel at an
    even speed; then it swings forward, leaving and landing at the speed of the ground."""
    phase %= 1.0
    if phase < duty:
        return travel * (0.5 - phase / duty), 0.0
    u = (phase - duty) / (1.0 - duty)
    pace = -travel * (1.0 - duty) / duty          # the speed of the ground, over the whole swing
    u2, u3 = u * u, u * u * u
    ahead = (-travel / 2 * (2 * u3 - 3 * u2 + 1) + travel / 2 * (-2 * u3 + 3 * u2)
             + pace * (u3 - 2 * u2 + u) + pace * (u3 - u2))
    return ahead, math.sin(math.pi * u)


def reach(ahead: float, down: float, upper: float, lower: float) -> tuple[float, float]:
    """The angles (degrees, about x) of a two bone leg hanging down -y whose end is ahead (+z) and
    down of its top: (top, joint). The joint bends backwards (joint > 0), a swing forward is top < 0.
    A target too far away gets the leg stretched towards it."""
    far = min(math.hypot(ahead, down), (upper + lower) * 0.9999)
    far = max(far, abs(upper - lower) * 1.0001)
    bend = math.acos((far * far - upper * upper - lower * lower) / (2 * upper * lower))
    inner = math.atan2(lower * math.sin(bend), upper + lower * math.cos(bend))
    top = -(math.atan2(ahead, down) + inner)
    return math.degrees(top), math.degrees(bend)


def _matrix(translation, rotation, scale) -> np.ndarray:
    x, y, z, w = rotation
    r = np.array(((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
                  (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
                  (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y))))
    m = np.eye(4)
    m[:3, :3] = r * np.array(scale)
    m[:3, 3] = translation
    return m


def _between(times, values, t: float, rotation: bool):
    """A sampler at time t, as an engine reads it: straight between two keys, spherical for turns."""
    k = int(np.searchsorted(times, t, side="right")) - 1
    if k < 0:
        return values[0]
    if k >= len(times) - 1:
        return values[-1]
    u = (t - times[k]) / (times[k + 1] - times[k])
    a, b = values[k], values[k + 1]
    if not rotation:
        return a + (b - a) * u
    dot = float(a @ b)
    if dot < 0:
        b, dot = -b, -dot
    if dot > 0.9995:
        q = a + (b - a) * u
        return q / np.linalg.norm(q)
    angle = math.acos(dot)
    return (a * math.sin((1 - u) * angle) + b * math.sin(u * angle)) / math.sin(angle)


class Posed:
    """A clip of a parsed .glb (gltf.Glb), to read the world matrices of its nodes at any time."""

    def __init__(self, glb, clip: str):
        self.glb = glb
        anim = next(a for a in glb.json["animations"] if a.get("name") == clip)
        self.extras = dict(anim.get("extras", {}))
        self.tracks: dict = {}
        self.duration = 0.0
        for channel in anim["channels"]:
            sampler = anim["samplers"][channel["sampler"]]
            times = glb.accessor(sampler["input"]).astype(float)
            values = glb.accessor(sampler["output"]).astype(float)
            self.tracks[(channel["target"]["node"], channel["target"]["path"])] = (times, values)
            self.duration = max(self.duration, float(times[-1]))

    def at(self, t: float) -> dict:
        """{node name: (world matrix, node index)} at time t."""
        nodes = self.glb.json["nodes"]
        out: dict = {}

        def walk(i, parent):
            node = nodes[i]
            trs = {"translation": node.get("translation", (0, 0, 0)), "rotation": node.get("rotation", (0, 0, 0, 1)),
                   "scale": node.get("scale", (1, 1, 1))}
            for path in ("translation", "rotation"):
                if (i, path) in self.tracks:
                    trs[path] = _between(*self.tracks[(i, path)], t, path == "rotation")
            world = parent @ _matrix(trs["translation"], trs["rotation"], trs["scale"])
            out[node.get("name", "")] = (world, i)
            for c in node.get("children", []):
                walk(c, world)

        for root in self.glb.json["scenes"][self.glb.json.get("scene", 0)]["nodes"]:
            walk(root, np.eye(4))
        return out


def slide(glb, clip: str, feet: tuple, samples: int = 400, touching: float = 0.01) -> list[float]:
    """How far, in metres, each planted foot slides over the ground during each of its steps, when
    the clip is played along +z at the speed it announces. A foot is planted while it is the lowest
    of the feet and within touching of the floor."""
    posed = Posed(glb, clip)
    speed = float(posed.extras["speed"])
    soles = {}
    for name in feet:
        node = next(n for n in glb.json["nodes"] if n.get("name") == name)
        soles[name] = np.concatenate([glb.accessor(p["attributes"]["POSITION"]).astype(float)
                                      for p in glb.json["meshes"][node["mesh"]]["primitives"]])
    planted, places = [], []
    for k in range(samples):
        t = posed.duration * k / samples
        worlds = posed.at(t)
        low = {name: float(T.apply(worlds[name][0], soles[name])[:, 1].min()) for name in feet}
        foot = min(low, key=low.get)
        planted.append(foot if low[foot] <= touching else None)
        places.append({name: float(worlds[name][0][2, 3]) + speed * t for name in feet})
    # a loop: start between two steps, and carry the ground covered past the end
    first = next((k for k in range(samples) if planted[k] != planted[k - 1]), 0)
    steps, run, foot = [], [], None
    for k in range(first, first + samples):
        i = k % samples
        if planted[i] != foot:
            if run:
                steps.append(max(run) - min(run))
            run, foot = [], planted[i]
        if foot is not None:
            run.append(places[i][foot] + (speed * posed.duration if k >= samples else 0.0))
    if run:
        steps.append(max(run) - min(run))
    return steps
