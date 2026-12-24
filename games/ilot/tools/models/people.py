"""The islanders: one skeleton of rigid parts (a node per bone, no skin), shared by adults and children,
and its animations, computed here. See docs/adr/0020-modeles-generes.md.

    habitant > hanches > torse > tete
                                 bras_g > avant_bras_g > socket_main_gauche
                                 bras_d > avant_bras_d > socket_main_droite
                                 socket_charge
                         jambe_g > tibia_g > pied_g
                         jambe_d > tibia_d > pied_d

A person faces +z: their right (bras_d, jambe_d) is towards -x. Every model carries the animations:
repos, marche, course, porter, frapper, pecher, saluer (loops) and asseoir (once, ends seated on the
ground); epuise (loop, slumped on the ground), redresser (once, from there to standing, eyes far off),
appeler (loop, both arms waved overhead), embarquer (once, over a side and down on a bench) and assis
(loop, on a bench)."""

from __future__ import annotations

import math

import numpy as np

from common import CUIR, M, PEAU, SKINS, VETEMENT, Model, T, kit, lin, merge, pieces
from modelkit import gait

# One material for a whole person, coloured per vertex: one draw per moving part instead of three or four.
HABITANT = M("habitant", 0xFFFFFF, 0.85)
CHEVEUX = M("cheveux", 0xFFFFFF, 0.8)
PAILLE = M("paille", 0xD8BC78, 0.9)
COIFFE = M("chapeau", 0xFFFFFF, 0.85, tint=True)

HAIRS = (0x2A1E16, 0x6A4428, 0xC8A060, 0x1A1410, 0xC4C0B8, 0xA0502A)

# height (metres of the adult skeleton, before scale)
HIPS, WAIST, NECK = 0.92, 0.04, 0.50
SHOULDER, ELBOW, HAND = (0.218, 0.396), (0.04, -0.275), (0.01, -0.29, 0.018)
HIP_SIDE, THIGH, SHIN, SOLE = (0.095, -0.03), 0.42, 0.39, 0.08

# looks: skin, hair colour, hair style, top, legs, skirt, hat, beard, barefoot
LOOKS = (
    dict(skin=0, hair=0, style="court", top=0xB8402E, low=0x6E5A44, skirt=False, hat=None, beard=False, bare=False),
    dict(skin=1, hair=1, style="queue", top=0x2F6A8A, low=0xD8CCB0, skirt=True, hat=None, beard=False, bare=False),
    dict(skin=2, hair=3, style="court", top=0xD9A640, low=0x4E3E30, skirt=False, hat="paille", beard=True, bare=True),
    dict(skin=3, hair=5, style="chignon", top=0x6C8A3C, low=0x8A5A8A, skirt=True, hat="foulard", beard=False, bare=False),
    dict(skin=4, hair=3, style="touffes", top=0xE6DCC8, low=0x5A6A7A, skirt=False, hat=None, beard=False, bare=False),
    dict(skin=5, hair=2, style="queue", top=0x8A5A8A, low=0x3A3A44, skirt=True, hat="paille", beard=False, bare=True),
)
MAELLE = dict(skin=0, hair=5, style="queue", top=0xE6DCC8, low=0x2F5A6A, skirt=False, hat="foulard", beard=False,
              bare=True, scarf=0xC8483C)
JOSS = dict(skin=1, hair=4, style="court", top=0x35566A, low=0x5A4A38, skirt=False, hat="bonnet", beard=True,
            bare=False, scarf=0xD8CCB0)
# A ship's clerk: a long plum coat over pale breeches, spectacles, a moustache and the satchel of his accounts.
BASILE = dict(skin=1, hair=0, style="court", top=0x5A3458, low=0xB4A488, skirt=False, hat=None, beard=False,
              bare=False, coat=True, glasses=True, satchel=True)


def limb(path, radii, sides: int = 9, flat: float = 1.0):
    return pieces.sweep(path, radii, sides=sides, scale_xy=(1.0, flat))


def ball(radius: float, at, scale=(1.0, 1.0, 1.0), detail: int = 1):
    return pieces.icosphere(1.0, detail).at(T.translate(*at), T.scale(radius * scale[0], radius * scale[1], radius * scale[2]))


def head_parts(gen, look: dict, r: float, face: bool = True):
    """The head around the neck pivot: (skin, hair, dark, hat, hat material). r is its radius. Without
    face, it has no eyes, mouth nor brows: the portraits draw their own."""
    y = 0.075 + r * 1.02                       # centre of the skull
    skin = [pieces.cylinder(0.048, 0.11, 8).moved(0, -0.02, 0), ball(r, (0, y, 0), (0.93, 1.12, 0.98), 2)]
    skin.append(pieces.hull([(0, y + 0.012, r * 0.9), (-0.018, y - 0.032, r * 0.92), (0.018, y - 0.032, r * 0.92),
                             (0, y - 0.026, r * 1.17), (0, y - 0.01, r * 0.8), (0, y - 0.04, r * 0.82)]))
    skin += [ball(r * 0.19, (s * r * 0.92, y - 0.005, 0.0), (0.55, 1.0, 0.8)) for s in (-1, 1)]
    dark = [ball(0.0135, (s * r * 0.34, y + 0.012, r * 0.9), (1.0, 1.25, 0.7)) for s in (-1, 1)]
    dark.append(pieces.box(r * 0.34, 0.009, 0.012).moved(0, y - r * 0.54, r * 0.83))
    hair = []
    brows = [pieces.box(r * 0.34, 0.012, 0.016).moved(s * r * 0.35, y + 0.038, r * 0.9) for s in (-1, 1)]
    hair += brows if face else []
    cap = ball(1.0, (0, y + 0.018, -0.012), (r * 1.02, r * 1.08, r * 1.06), 2)
    front = y + r * 0.56
    nape = y - r * 0.45
    # squeezed, not flattened: points stay apart, so no triangle degenerates
    cap = cap.displaced(lambda p: np.where(
        (p[:, 2:3] > r * 0.45) & (p[:, 1:2] < front), p * (1, 0.12, 0.6) + (0, front * 0.88, 0),
        np.where(p[:, 1:2] < nape, p * (1, 0.12, 1) + (0, nape * 0.88, 0), p)))
    hair.append(cap)
    style = look["style"]
    if style == "queue":
        hair.append(limb([(0, y + 0.02, -r * 0.95), (0, y - 0.09, -r * 1.3), (0.01, y - 0.25, -r * 1.05)],
                         (0.052, 0.046, 0.012), 7))
    elif style == "chignon":
        hair.append(ball(r * 0.5, (0, y + r * 0.45, -r * 0.92)))
    elif style == "touffes":
        for k in range(14):
            a, b = gen.uniform(0, math.tau), gen.uniform(0.15, 1.1)
            d = np.array((math.sin(a) * math.sin(b), math.cos(b), math.cos(a) * math.sin(b) - 0.25))
            if d[2] > 0.45 and d[1] < 0.7:
                continue
            hair.append(ball(r * gen.uniform(0.3, 0.44), (d[0] * r, y + d[1] * r * 1.05, d[2] * r)))
    if look["beard"]:
        beard = [(s * r * 0.78, y - r * 0.28, r * 0.5) for s in (-1, 1)]
        beard += [(s * r * 0.42, y - r * 0.5, r * 0.93) for s in (-1, 1)]
        beard += [(s * r * 0.45, y - r * 1.25, r * 0.55) for s in (-1, 1)]
        beard += [(0, y - r * 0.46, r * 1.0), (0, y - r * 1.42, r * 0.66), (0, y - r * 0.9, r * 0.25)]
        hair.append(pieces.hull(beard))
        hair += [limb([(0, y - r * 0.36, r * 1.02), (s * r * 0.34, y - r * 0.46, r * 0.97),
                       (s * r * 0.56, y - r * 0.66, r * 0.8)], (r * 0.11, r * 0.085, 0.003), 6) for s in (-1, 1)]
        dark = dark[:2]
    dark = dark if face else []
    hat, material = [], COIFFE
    if look["hat"] == "paille":
        hat = [pieces.lathe([(r * 2.05, -0.012), (r * 1.95, 0.008), (r * 1.08, 0.022), (r * 1.0, 0.085), (0.0, 0.11)], 16)
               .at(T.translate(0, y + r * 0.66, -0.005), T.rotate_x(-0.1))]
        material = PAILLE
    elif look["hat"] in ("foulard", "bonnet"):
        tied = look["hat"] == "foulard"
        cloth = ball(1.0, (0, y + 0.028, -0.012), (r * 1.1, r * 1.09, r * 1.13), 2)
        edge, slope = (y + r * 0.2, 0.62) if tied else (y + r * 0.42, 0.1)
        cloth = cloth.displaced(lambda p: np.where(
            p[:, 1:2] < edge + slope * p[:, 2:3],
            p * (1, 0.08, 1) + 0.92 * (np.array((0, edge, 0)) + p[:, 2:3] * (0, slope, 0)), p))
        hat = [cloth]
        if tied:
            knot = (0, y - r * 0.28, -r * 1.12)
            hat.append(ball(0.028, knot))
            hat += [limb([knot, (s * 0.04, y - r * 0.9, -r * 1.3), (s * 0.055, y - r * 1.55, -r * 1.12)],
                         (0.022, 0.026, 0.003), 5) for s in (-1, 1)]
        else:
            hat.append(pieces.torus(r * 1.03, 0.017, 14, 5).moved(0, edge + 0.008, -0.012))
    return skin, hair, dark, hat, material


def person(gen, look: dict, scale: float = 1.0, child: bool = False, face: bool = True) -> Model:
    """A stylised islander of the shared skeleton, about 1.75 m for an adult."""
    skin = lin(SKINS[look["skin"]])
    hair = lin(HAIRS[look["hair"]])
    top, low = lin(look["top"]), lin(look["low"])
    trim = tuple(c * 0.62 for c in low)
    head_r = 0.155 if child else 0.115
    m = Model("habitant")

    def part(node, mesh_list, material, colour=None, shade=0.06):
        if not mesh_list:
            return
        mesh = merge(*mesh_list)
        if colour is not None:
            mesh = mesh.painted(colour)
        mesh = mesh.copy()
        mesh.colors = mesh.face_colors() * np.asarray(material.base()[:3])
        node.add(mesh.shaded(gen, shade).transformed(T.scale(scale)), HABITANT)

    def child_node(parent, name, at):
        return parent.child(name, T.translate(*(np.array(at, dtype=float) * scale)))

    hips = child_node(m.root, "hanches", (0, HIPS, 0))
    part(hips, [pieces.lathe([(0.0, -0.12), (0.125, -0.085), (0.168, -0.005), (0.165, 0.075), (0.0, 0.085)], 10)
                .at(T.scale(1.0, 1.0, 0.76))], VETEMENT, low)
    part(hips, [pieces.torus(0.168, 0.026, 12, 5).at(T.translate(0, 0.055, 0), T.scale(1.0, 1.0, 0.77))], CUIR)
    if look["skirt"]:
        folds = pieces.lathe([(0.27, -0.46), (0.238, -0.24), (0.198, -0.03), (0.172, 0.048)], 12)
        part(hips, [folds.at(T.scale(1.0, 1.0, 0.82))], VETEMENT,
             lambda c, n: low if int((math.atan2(c[2], c[0]) + 4) * 12 / math.tau) % 2 else tuple(v * 0.86 for v in low), 0.04)

    torso = child_node(hips, "torse", (0, WAIST, 0))
    chest = pieces.lathe([(0.0, -0.01), (0.158, 0.0), (0.17, 0.12), (0.2, 0.28), (0.22, 0.38), (0.202, 0.452),
                          (0.09, 0.505), (0.0, 0.51)], 12).at(T.scale(1.0, 1.0, 0.72))
    part(torso, [chest], VETEMENT, top, 0.07)
    part(torso, [pieces.torus(0.066, 0.017, 12, 5).at(T.translate(0, 0.497, 0.004), T.rotate_x(0.12))], VETEMENT,
         tuple(min(1.0, v * 1.25) for v in top))
    if "scarf" in look:
        part(torso, [pieces.torus(0.075, 0.027, 12, 5).at(T.translate(0, 0.49, 0.0), T.rotate_x(0.25)),
                     limb([(0.03, 0.485, 0.082), (0.055, 0.4, 0.158), (0.06, 0.3, 0.155)], (0.026, 0.02, 0.006), 5, 0.5)],
             VETEMENT, lin(look["scarf"]))
    if look.get("coat"):
        lapel = tuple(min(1.0, v * 1.0) for v in lin(0xE6DCC8))
        for side in (-1, 1):
            tail = [(side * x, y, z + dz) for x, y, z in ((0.02, 0.06, -0.135), (0.175, 0.06, -0.07), (0.03, -0.42, -0.19),
                                                          (0.2, -0.4, -0.11)) for dz in (0.0, -0.016)]
            part(hips, [pieces.hull(tail)], VETEMENT, top)
            part(torso, [limb([(side * 0.055, 0.475, 0.1), (side * 0.012, 0.24, 0.15)], (0.03, 0.012), 5, 0.4)], VETEMENT, lapel)
    if look.get("satchel"):
        leather = lin(0x8A5A30)
        part(torso, [limb([(-0.16, 0.45, 0.03), (-0.06, 0.34, 0.155), (0.09, 0.14, 0.15), (0.19, -0.01, 0.07)],
                          (0.017, 0.017, 0.017, 0.017), 5, 0.5)], VETEMENT, leather)
        part(hips, [pieces.box(0.08, 0.19, 0.23, bevel=0.02).moved(0.215, -0.17, 0.02)], VETEMENT, leather)
        part(hips, [pieces.box(0.09, 0.07, 0.24, bevel=0.012).moved(0.217, -0.045, 0.02)], VETEMENT,
             tuple(v * 0.7 for v in leather))
    torso.socket("charge", T.translate(0.0, 0.1 * scale, 0.34 * scale))

    head = child_node(torso, "tete", (0, NECK, 0))
    skin_parts, hair_parts, dark, hat, hat_material = head_parts(gen, look, head_r, face)
    part(head, skin_parts, PEAU, skin, 0.03)
    part(head, hair_parts, CHEVEUX, hair, 0.14)
    part(head, dark, CUIR, None, 0.0)
    if look.get("glasses"):
        eye_y, front = 0.075 + head_r * 1.02 + 0.012, head_r * 1.04
        rims = [pieces.torus(head_r * 0.25, 0.0065, 12, 4).at(T.translate(x * head_r * 0.34, eye_y, front),
                                                             T.rotate_x(math.pi / 2)) for x in (-1, 1)]
        rims.append(pieces.box(head_r * 0.2, 0.008, 0.008).moved(0, eye_y, front))
        part(head, rims, CUIR, None, 0.0)
        part(head, [limb([(0, eye_y - head_r * 0.46, head_r * 0.98), (x * head_r * 0.42, eye_y - head_r * 0.62, head_r * 0.86)],
                         (head_r * 0.085, 0.004), 5) for x in (-1, 1)], CHEVEUX, hair, 0.1)
    hat_colour = None if hat_material is PAILLE else lin(look.get("scarf", look["top"]) if look["hat"] != "bonnet" else 0x8A3A30)
    part(head, hat, hat_material, hat_colour, 0.1)
    head.socket("tete", T.translate(0, (0.11 + head_r * 2.2) * scale, 0))

    for suffix, side, full in (("g", 1, "gauche"), ("d", -1, "droite")):
        arm = child_node(torso, f"bras_{suffix}", (side * SHOULDER[0], SHOULDER[1], 0))
        part(arm, [ball(0.064, (-side * 0.006, -0.006, 0), (1.0, 1.0, 0.95)),
                   limb([(0, 0, 0), (side * 0.028, -0.14, 0), (side * ELBOW[0], ELBOW[1], 0)], (0.064, 0.055, 0.047))],
             VETEMENT, top)
        fore = child_node(arm, f"avant_bras_{suffix}", (side * ELBOW[0], ELBOW[1], 0))
        part(fore, [ball(0.05, (0, 0, 0)), limb([(0, 0, 0), (side * 0.003, -0.08, 0.004)], (0.05, 0.047))], VETEMENT, top)
        part(fore, [pieces.torus(0.043, 0.013, 10, 5).moved(side * 0.003, -0.085, 0.004)], VETEMENT,
             tuple(min(1.0, v * 1.25) for v in top))
        part(fore, [limb([(side * 0.003, -0.075, 0.004), (side * 0.006, -0.17, 0.008), (side * 0.008, -0.245, 0.014)],
                         (0.04, 0.036, 0.026))], PEAU, skin, 0.03)
        hx, hy, hz = side * HAND[0], HAND[1], HAND[2]
        part(fore, [ball(1.0, (hx, hy, hz), (0.027, 0.048, 0.04), 1),
                    ball(1.0, (hx - side * 0.004, hy - 0.042, hz + 0.004), (0.022, 0.03, 0.034), 1),
                    limb([(hx - side * 0.008, hy + 0.022, hz + 0.022), (hx - side * 0.016, hy - 0.014, hz + 0.044)],
                         (0.015, 0.01), 6)], PEAU, skin, 0.03)
        fore.socket(f"main_{full}", T.translate(hx * scale, (hy - 0.012) * scale, hz * scale), T.rotate_x(math.radians(115)))

        bare_leg = look["skirt"]
        leg = child_node(hips, f"jambe_{suffix}", (side * HIP_SIDE[0], HIP_SIDE[1], 0))
        part(leg, [limb([(0, 0.02, 0), (side * 0.004, -0.2, 0.004), (0, -THIGH, 0)], (0.085, 0.074, 0.058))],
             PEAU if bare_leg else VETEMENT, skin if bare_leg else low)
        shin = child_node(leg, f"tibia_{suffix}", (0, -THIGH, 0))
        part(shin, [ball(0.059, (0, 0, 0)), limb([(0, 0, 0), (0, -0.1, -0.008), (0, -0.19, -0.004)], (0.058, 0.061, 0.052))],
             PEAU if bare_leg else VETEMENT, skin if bare_leg else low)
        if not bare_leg:
            part(shin, [pieces.torus(0.05, 0.016, 10, 5).moved(0, -0.2, -0.004)], VETEMENT, trim)
        part(shin, [limb([(0, -0.18, -0.004), (0, -0.3, -0.004), (0, -SHIN, 0)], (0.048, 0.038, 0.036))], PEAU, skin, 0.03)
        foot = child_node(shin, f"pied_{suffix}", (0, -SHIN, 0))
        sole = [(sx * w, y, z) for sx in (-1, 1) for w, y, z in
                ((0.052, -SOLE, -0.055), (0.064, -SOLE, 0.1), (0.04, -SOLE, 0.175), (0.048, -0.03, -0.05),
                 (0.05, -0.02, 0.04), (0.036, -0.052, 0.168))]
        part(foot, [pieces.hull(sole), ball(0.042, (0, -0.006, -0.008))], PEAU if look["bare"] else CUIR,
             skin if look["bare"] else None, 0.04)
    animate(m, scale)
    return m


# ---------------------------------------------------------------------- animations
# A pose is {node: (rx, ry, rz)} in degrees, about the node's own pivot. Signs, for a person facing +z:
# a hanging limb swings forward with rx < 0 and a knee bends with rx > 0; the chest and head lean
# forward with rx > 0; an arm rises sideways with rz > 0 on the left (g), rz < 0 on the right (d).
NODES = ("hanches", "torse", "tete", "bras_g", "avant_bras_g", "bras_d", "avant_bras_d", "jambe_g", "tibia_g", "pied_g",
         "jambe_d", "tibia_d", "pied_d")


def turn(angles) -> np.ndarray:
    rx, ry, rz = (math.radians(a) for a in angles)
    return T.compose(T.rotate_y(ry), T.rotate_z(rz), T.rotate_x(rx))


def flat_feet(pose: dict) -> dict:
    """Keeps each foot level with the ground, whatever the hip and the knee do."""
    for s in ("g", "d"):
        hip = pose.get(f"jambe_{s}", (0, 0, 0))[0]
        knee = pose.get(f"tibia_{s}", (0, 0, 0))[0]
        pose.setdefault(f"pied_{s}", (-(hip + knee) - pose.get("hanches", (0, 0, 0))[0], 0, 0))
    return pose


def lowest_sole(model: Model, pose: dict, scale: float) -> float:
    """How low the feet reach in this pose, the hips at their rest height."""
    worlds: dict = {}

    def walk(node, parent):
        local = node.matrix.copy()
        if node.name in pose:
            local = T.translate(*local[:3, 3]) @ turn(pose[node.name])
        world = parent @ local
        worlds[node.name] = world
        for c in node.children:
            walk(c, world)

    walk(model.root, T.identity())
    corners = np.array([(sx * 0.05, -SOLE, z) for sx in (-1, 1) for z in (-0.055, 0.17)]) * scale
    return float(min(T.apply(worlds[f"pied_{s}"], corners)[:, 1].min() for s in ("g", "d")))


def add_clip(model: Model, scale: float, name: str, times, poses, loop: bool = True, heights=None, **extras) -> None:
    """A clip from poses at times: rotations of every bone, and the hips' height that keeps the lower
    foot on the ground (or heights[k], of the unscaled skeleton, when the clip knows better)."""
    clip = model.clip(name, loop, **extras)
    poses = [flat_feet(dict(p)) for p in poses]
    for node in NODES:
        angles = [p.get(node, (0, 0, 0)) for p in poses]
        if any(any(abs(a) > 1e-9 for a in key) for key in angles):
            clip.rotate(node, times, [turn(a) for a in angles])
    if heights is None:
        heights = [(HIPS * scale - lowest_sole(model, pose, scale)) / scale for pose in poses]
    clip.move("hanches", times, [(0.0, round(y * scale, 4), 0.0) for y in heights])


def cycle(duration: float, keys: int):
    """Times and phases (radians) of a loop: the last key closes on the first."""
    times = [round(duration * k / keys, 4) for k in range(keys + 1)]
    return times, [math.tau * (k % keys) / keys for k in range(keys + 1)]


def keyed(duration: float, steps: list, count: int):
    """Poses sampled smoothly between steps [(time, pose)], count intervals over duration."""
    times = [round(duration * k / count, 4) for k in range(count + 1)]
    poses = []
    for t in times:
        k = max(i for i, (at, _) in enumerate(steps) if at <= t + 1e-9)
        if k == len(steps) - 1:
            poses.append(dict(steps[k][1]))
            continue
        (t0, a), (t1, b) = steps[k], steps[k + 1]
        u = (t - t0) / (t1 - t0)
        u = u * u * (3 - 2 * u)
        pose = {}
        for node in set(a) | set(b):
            x, y = a.get(node, (0, 0, 0)), b.get(node, (0, 0, 0))
            pose[node] = tuple(x[i] + (y[i] - x[i]) * u for i in range(3))
        poses.append(pose)
    return times, poses


def gait_cycle(duration: float, speed: float, duty: float, clearance: float, height, keys: int = 32):
    """Times, phases, leg poses and hips heights of a walk. Each foot stays put on the ground for the
    part duty of the cycle, going back under the body at speed (of the unscaled skeleton), and is
    lifted by clearance on its way forward. height(q) is how high the hips' joint stands above the
    ankle of a planted foot, q going from 0 to 1 over each step. The left foot lands at phase pi/2."""
    times, phases = cycle(duration, keys)
    legs, heights = [], []
    for p in phases:
        over = height((p / math.tau - 0.25) % 0.5 * 2)
        pose = {}
        for side, shift in (("g", 0.0), ("d", 0.5)):
            ahead, lifted = gait.foot_path(p / math.tau - 0.25 + shift, speed * duty * duration, duty)
            hip, knee = gait.reach(ahead, over - clearance * lifted, THIGH, SHIN)
            pose[f"jambe_{side}"], pose[f"tibia_{side}"] = (hip, 0, 0), (knee, 0, 0)
        legs.append(pose)
        heights.append(over + SOLE - HIP_SIDE[1])
    return times, phases, legs, heights


def walk_height(speed: float, duration: float):
    """The hips of a walk: lowest as a foot lands, the leg nearly straight, highest half way."""
    low = math.sqrt(((THIGH + SHIN) * 0.995) ** 2 - (speed * duration / 4) ** 2)
    high = min(low + 0.04, (THIGH + SHIN) * 0.995)
    return lambda q: low + (high - low) * math.sin(math.pi * q) ** 2


def animate(m: Model, scale: float) -> None:
    rest_arms = {"bras_g": (0, 0, 7), "bras_d": (0, 0, -7), "avant_bras_g": (-10, 0, -3), "avant_bras_d": (-10, 0, 3)}

    times, phases = cycle(4.0, 16)
    poses = []
    for p in phases:
        breath = math.sin(2 * p)
        poses.append({"torse": (1.3 * breath, 2.0 * math.sin(p), 0), "tete": (-1.0 * breath, 14 * math.sin(p), 0),
                      "bras_g": (2 * math.sin(p), 0, 7 + 1.5 * breath), "bras_d": (-2 * math.sin(p), 0, -7 - 1.5 * breath),
                      "avant_bras_g": (-10 - 2 * breath, 0, -3), "avant_bras_d": (-10 - 2 * breath, 0, 3)})
    add_clip(m, scale, "repos", times, poses)

    # The speeds announced are rounded: the legs walk at exactly those, once scaled.
    speed = round(1.25 * scale, 2)
    times, phases, legs, heights = gait_cycle(1.0, speed / scale, 0.5, 0.11, walk_height(speed / scale, 1.0))
    poses = [{**leg, "torse": (4, 6 * math.sin(p), 0), "tete": (-2, -5 * math.sin(p), 0),
              "bras_g": (24 * math.sin(p), 0, 6), "bras_d": (-24 * math.sin(p), 0, -6),
              "avant_bras_g": (-14 - 10 * max(0.0, -math.sin(p)), 0, 0),
              "avant_bras_d": (-14 - 10 * max(0.0, math.sin(p)), 0, 0)} for p, leg in zip(phases, legs)]
    add_clip(m, scale, "marche", times, poses, heights=heights, speed=speed)

    speed = round(3.4 * scale, 2)
    # a run: each foot on the ground 0.3 of the cycle, then a flight
    times, phases, legs, heights = gait_cycle(
        0.64, speed / scale, 0.3, 0.3,
        lambda q: 0.725 - 0.02 * math.sin(math.pi * q / 0.6) if q < 0.6 else 0.725 + 0.06 * math.sin(math.pi * (q - 0.6) / 0.4))
    poses = [{**leg, "torse": (14, 9 * math.sin(p), 0), "tete": (-9, -7 * math.sin(p), 0),
              "bras_g": (48 * math.sin(p), 0, 9), "bras_d": (-48 * math.sin(p), 0, -9),
              "avant_bras_g": (-86, 0, 0), "avant_bras_d": (-86, 0, 0)} for p, leg in zip(phases, legs)]
    add_clip(m, scale, "course", times, poses, heights=heights, speed=speed)

    speed = round(0.95 * scale, 2)
    times, phases, legs, heights = gait_cycle(1.1, speed / scale, 0.5, 0.08, walk_height(speed / scale, 1.1))
    poses = [{**leg, "torse": (-5, 3 * math.sin(p), 0), "tete": (3, 0, 0),
              "bras_g": (-24 + 2 * math.sin(2 * p), 0, -3), "bras_d": (-24 + 2 * math.sin(2 * p), 0, 3),
              "avant_bras_g": (-74, 0, -8), "avant_bras_d": (-74, 0, 8)} for p, leg in zip(phases, legs)]
    add_clip(m, scale, "porter", times, poses, heights=heights, speed=speed)

    stance = {"jambe_g": (-20, 0, 3), "tibia_g": (22, 0, 0), "jambe_d": (13, 0, -3), "tibia_d": (7, 0, 0)}
    ready = {**stance, "torse": (8, 0, 0), "tete": (8, 0, 0), "bras_d": (-38, 0, -6), "avant_bras_d": (-58, 0, 0),
             "bras_g": (-34, 0, 2), "avant_bras_g": (-52, 0, -14)}
    raised = {**ready, "torse": (-11, -18, 0), "tete": (10, 12, 0), "bras_d": (-165, 0, -12), "avant_bras_d": (-48, 0, 0)}
    strike = {**ready, "torse": (25, 12, 0), "tete": (6, -6, 0), "bras_d": (-44, 0, -4), "avant_bras_d": (-14, 0, 0),
              "tibia_g": (32, 0, 0), "jambe_g": (-27, 0, 3)}
    recoil = {**strike, "torse": (19, 9, 0), "bras_d": (-58, 0, -5), "avant_bras_d": (-28, 0, 0)}
    times, poses = keyed(1.2, [(0.0, ready), (0.48, raised), (0.54, raised), (0.72, strike), (0.84, recoil), (1.2, ready)], 30)
    add_clip(m, scale, "frapper", times, poses, hit=0.72)

    hold = {"jambe_g": (-12, 0, 5), "tibia_g": (12, 0, 0), "jambe_d": (7, 0, -5), "tibia_d": (6, 0, 0),
            "torse": (3, -8, 0), "tete": (9, 6, 0), "bras_d": (-32, 0, -4), "avant_bras_d": (-60, 0, 4),
            "bras_g": (-48, 0, -16), "avant_bras_g": (-46, 0, -34)}
    calm = {**hold, "torse": (4.5, -8, 0), "bras_d": (-30, 0, -4), "tete": (11, 9, 0)}
    lift = {**hold, "torse": (-7, -6, 0), "bras_d": (-52, 0, -4), "avant_bras_d": (-78, 0, 4), "tete": (2, 2, 0),
            "bras_g": (-64, 0, -14)}
    times, poses = keyed(3.6, [(0.0, hold), (1.2, calm), (2.3, hold), (2.7, lift), (3.0, lift), (3.6, hold)], 36)
    add_clip(m, scale, "pecher", times, poses)

    # A hand up in the leaves, a pull, and what came goes into the crook of the other arm.
    under = {"jambe_g": (-8, 0, 4), "tibia_g": (8, 0, 0), "jambe_d": (5, 0, -4), "tibia_d": (4, 0, 0), "torse": (2, 0, 0),
             "tete": (-6, 0, 0), "bras_g": (-26, 0, -4), "avant_bras_g": (-78, 0, -22), "bras_d": (-60, 0, -8), "avant_bras_d": (-50, 0, 0)}
    up_there = {**under, "torse": (-7, 8, 0), "tete": (-20, -4, 0), "bras_d": (-158, 0, -10), "avant_bras_d": (-14, 0, 0)}
    pulls = {**up_there, "torse": (-1, 4, 0), "tete": (-14, -2, 0), "bras_d": (-128, 0, -8), "avant_bras_d": (-48, 0, 0)}
    lays = {**under, "torse": (9, 10, 0), "tete": (14, 8, 0), "bras_d": (-38, 0, 10), "avant_bras_d": (-70, 0, 34)}
    times, poses = keyed(2.8, [(0.0, under), (0.7, up_there), (0.95, up_there), (1.2, pulls), (1.8, lays), (2.15, lays), (2.8, under)], 36)
    add_clip(m, scale, "cueillir", times, poses)

    times, phases = cycle(1.6, 24)
    poses = [{**rest_arms, "torse": (-2, 0, 3), "tete": (-4, -6, 6), "bras_d": (-14, 0, -132 - 6 * math.sin(2 * p)),
              "avant_bras_d": (0, 0, -30 - 30 * math.sin(2 * p))} for p in phases]
    add_clip(m, scale, "saluer", times, poses)

    stand = {**rest_arms}
    crouch = {"torse": (34, 0, 0), "tete": (-12, 0, 0), "jambe_g": (-78, 0, 6), "tibia_g": (104, 0, 0),
              "jambe_d": (-78, 0, -6), "tibia_d": (104, 0, 0), "bras_g": (-40, 0, 14), "bras_d": (-40, 0, -14),
              "avant_bras_g": (-30, 0, 0), "avant_bras_d": (-30, 0, 0)}
    seated = {"torse": (16, 0, 0), "tete": (-10, 0, 0), "jambe_g": (-134, 0, 9), "tibia_g": (94, 0, 0),
              "jambe_d": (-134, 0, -9), "tibia_d": (94, 0, 0), "bras_g": (-52, 0, 8), "bras_d": (-52, 0, -8),
              "avant_bras_g": (-34, 0, -16), "avant_bras_d": (-34, 0, 16)}
    times, poses = keyed(1.5, [(0.0, stand), (0.65, crouch), (1.5, seated)], 24)
    add_clip(m, scale, "asseoir", times, poses, loop=False)

    # Slumped on the ground, arms over the knees: only the breath, and the head that nods now and then.
    slumped = {**seated, "torse": (34, 0, 3), "tete": (30, 0, 4), "bras_g": (-74, 0, 4), "bras_d": (-72, 0, -6),
               "avant_bras_g": (-16, 0, -22), "avant_bras_d": (-14, 0, 24)}
    times, phases = cycle(5.2, 20)
    poses = [{**slumped, "torse": (34 - 3.2 * math.sin(2 * p), 0, 3), "tete": (30 + 4 * math.sin(p) + 1.5 * math.sin(2 * p), 0, 4),
              "bras_g": (-74 + 2.6 * math.sin(2 * p), 0, 4), "bras_d": (-72 + 2.6 * math.sin(2 * p), 0, -6)}
             for p in phases]
    add_clip(m, scale, "epuise", times, poses)

    # The head comes up first, then the body: something was seen far away.
    noticed = {**seated, "torse": (18, 0, 0), "tete": (-14, 0, 0), "bras_g": (-60, 0, 6), "bras_d": (-60, 0, -6)}
    shaded = {**noticed, "torse": (8, 0, 0), "tete": (-8, 0, 0), "bras_d": (-112, 0, -34), "avant_bras_d": (-104, 0, 38)}
    apart = {"jambe_g": (-6, 0, 9), "tibia_g": (10, 0, 0), "pied_g": (-4, 0, -9), "jambe_d": (-6, 0, -9),
             "tibia_d": (10, 0, 0), "pied_d": (-4, 0, 9)}
    up = {**apart, "torse": (-3, 0, 0), "tete": (-4, 0, 0), "bras_g": (-20, 0, 150), "bras_d": (-20, 0, -150),
          "avant_bras_g": (0, 0, 14), "avant_bras_d": (0, 0, -14)}
    times, poses = keyed(3.0, [(0.0, slumped), (0.6, noticed), (1.1, shaded), (1.7, shaded), (2.25, crouch), (3.0, up)], 40)
    add_clip(m, scale, "redresser", times, poses, loop=False)

    # Both arms crossed and opened overhead, the whole body in it.
    times, phases = cycle(1.3, 24)
    poses = []
    for p in phases:
        wide = math.cos(p)                     # 1 open, -1 crossed
        bend = 8 + 7 * math.sin(p) ** 2
        poses.append({"torse": (-4 + 2 * wide, 0, 3 * math.sin(p)), "tete": (-5, 0, -2 * math.sin(p)),
                      "bras_g": (-20, 0, 152 - 20 * wide), "bras_d": (-20, 0, -152 + 20 * wide),
                      "avant_bras_g": (0, 0, 14 - 26 * wide), "avant_bras_d": (0, 0, -14 + 26 * wide),
                      "jambe_g": (-bend * 0.6, 0, 9), "tibia_g": (bend, 0, 0), "pied_g": (-bend * 0.4, 0, -9),
                      "jambe_d": (-bend * 0.6, 0, -9), "tibia_d": (bend, 0, 0), "pied_d": (-bend * 0.4, 0, 9)})
    add_clip(m, scale, "appeler", times, poses)

    # On a low bench (its top 0.37 m over the feet), hands on the knees.
    bench = {"torse": (7, 0, 0), "tete": (-4, 0, 0), "jambe_g": (-92, 0, 7), "tibia_g": (88, 0, 0),
             "jambe_d": (-92, 0, -7), "tibia_d": (88, 0, 0), "bras_g": (-24, 0, 9), "bras_d": (-24, 0, -9),
             "avant_bras_g": (-36, 0, -12), "avant_bras_d": (-36, 0, 12)}
    # One leg over the side, then the other, a hand out for balance, then down.
    over = {"torse": (16, 0, 0), "tete": (4, 0, 0), "jambe_d": (-96, 0, -8), "tibia_d": (84, 0, 0),
            "jambe_g": (4, 0, 2), "tibia_g": (4, 0, 0), "bras_g": (-30, 0, 48), "avant_bras_g": (-14, 0, 0),
            "bras_d": (-50, 0, -20), "avant_bras_d": (-24, 0, 0)}
    inside = {"torse": (22, 0, 0), "tete": (2, 0, 0), "jambe_d": (-38, 0, -4), "tibia_d": (40, 0, 0),
              "jambe_g": (18, 0, 4), "tibia_g": (24, 0, 0), "bras_g": (-26, 0, 52), "avant_bras_g": (-16, 0, 0),
              "bras_d": (-40, 0, -34), "avant_bras_d": (-20, 0, 0)}
    follow = {"torse": (18, 0, 0), "tete": (2, 0, 0), "jambe_d": (4, 0, -3), "tibia_d": (14, 0, 0),
              "jambe_g": (-80, 0, 8), "tibia_g": (92, 0, 0), "bras_g": (-22, 0, 40), "avant_bras_g": (-20, 0, 0),
              "bras_d": (-30, 0, -44), "avant_bras_d": (-16, 0, 0)}
    settling = {**bench, "torse": (30, 0, 0), "tete": (-8, 0, 0), "bras_g": (-40, 0, 22), "bras_d": (-40, 0, -22)}
    times, poses = keyed(2.8, [(0.0, stand), (0.6, over), (1.05, inside), (1.6, follow), (2.2, settling), (2.8, bench)], 40)
    add_clip(m, scale, "embarquer", times, poses, loop=False)

    times, phases = cycle(4.4, 16)
    poses = [{**bench, "torse": (7 + 1.4 * math.sin(2 * p), 1.5 * math.sin(p), 0),
              "tete": (-4 - 1.2 * math.sin(2 * p), 9 * math.sin(p), 0)} for p in phases]
    add_clip(m, scale, "assis", times, poses)


# ---------------------------------------------------------------------- the islanders
@kit.model("habitant", variants=6, tags=("age1", "habitant"))
def habitant(v):
    """An islander: one skeleton, six looks (skin, hair, clothes, skirt or trousers, hat, beard)."""
    return person(v.gen, LOOKS[v.index], scale=round(float(v.gen.uniform(0.95, 1.05)), 3))


@kit.model("enfant", variants=2, tags=("age1", "habitant"))
def enfant(v):
    """A child: the same skeleton at a smaller scale, with a larger head."""
    return person(v.gen, LOOKS[(4, 1)[v.index]], scale=0.64, child=True)


@kit.model("maelle", tags=("age0", "habitant"))
def maelle(v):
    """Maelle, the first castaway, found on a raft: red hair, a red scarf, barefoot."""
    return person(v.gen, MAELLE, scale=0.96)


@kit.model("basile", tags=("age0", "habitant"))
def basile(v):
    """Basile, who landed on the second raft: he kept the accounts of a ship and can do nothing with his hands."""
    return person(v.gen, BASILE, scale=1.04)


@kit.model("joss", tags=("age1", "habitant"))
def joss(v):
    """Joss, the old sailor who knows how to mend hulls: grey beard, a woollen cap."""
    return person(v.gen, JOSS, scale=1.02)


MATELOT = dict(skin=4, hair=0, style="queue", top=0x8FA8B4, low=0xC2B090, skirt=False, hat="foulard", beard=False,
               bare=True, scarf=0x243A66)


@kit.model("matelot", tags=("age1", "habitant"))
def matelot(v):
    """The sailor who comes with Joss: a navy headscarf, canvas trousers, barefoot."""
    return person(v.gen, MATELOT, scale=1.0)
