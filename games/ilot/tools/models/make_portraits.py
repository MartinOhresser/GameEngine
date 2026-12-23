"""Draws the portraits of the dialogue boxes from the islanders' models: the bust, on a transparent
background, with a face for each mood.

    python3 games/ilot/tools/models/make_portraits.py

A small software renderer (numpy, Pillow): flat faces under a warm key light, like the game, the same
picture on every machine.
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image

from common import OUT, SKINS, T, lin, noise, pieces
from people import CHEVEUX, HABITANT, HAIRS, MAELLE, person

SIZE, SUPER = 512, 4
MOODS = ("neutre", "contente", "inquiete")


# ---------------------------------------------------------------------- the face
def face(mood: str, look: dict, r: float) -> list:
    """(mesh, colour) pieces of a face in the frame of the head node."""
    y = 0.075 + r * 1.02
    skin = np.array(lin(SKINS[look["skin"]]))
    hair = lin(HAIRS[look["hair"]])
    ink, white, lips = lin(0x2A1A14), lin(0xFFF6E8), lin(0x9A4A40)

    def front(x: float, dy: float, out: float = 0.0025) -> tuple:
        """The point of the face at x, dy from the middle of the skull, out in front of it."""
        k = 1.0 - (x / (0.93 * r)) ** 2 - (dy / (1.12 * r)) ** 2
        return (x, y + dy, 0.98 * r * math.sqrt(max(k, 0.0)) + out)

    def stroke(points, radii):
        path = pieces.curve(points, 6)
        return pieces.sweep(path, np.interp(np.linspace(0, 1, len(path)), np.linspace(0, 1, len(radii)), radii), sides=6)

    made = []
    for s in (-1, 1):
        ex, ey = s * r * 0.35, 0.012
        brow = pieces.box(r * 0.38, 0.0085, 0.01)
        tilt = {"neutre": 0.0, "contente": s * 0.08, "inquiete": -s * 0.38}[mood]
        lift = {"neutre": 0.038, "contente": 0.047, "inquiete": 0.046}[mood]
        made.append((brow.at(T.translate(*front(ex, lift, 0.004)), T.rotate_y(s * 0.3), T.rotate_z(tilt)), tuple(c * 0.55 for c in hair)))
        if mood == "contente":
            arc = [front(ex - 0.017, ey - 0.005, 0.004), front(ex, ey + 0.009, 0.006), front(ex + 0.017, ey - 0.005, 0.004)]
            made.append((stroke(arc, (0.0028, 0.0058, 0.0028)), ink))
        else:
            big = 1.12 if mood == "inquiete" else 1.0
            eye = front(ex, ey, -0.002)
            made.append((pieces.icosphere(1.0, 2).at(T.translate(*eye), T.scale(0.0125 * big, 0.0165 * big, 0.009)), ink))
            made.append((pieces.icosphere(0.0038, 1).moved(eye[0] + 0.0045, eye[1] + 0.006, eye[2] + 0.009), white))
    my = -r * 0.52
    if mood == "neutre":
        mouth = [front(-r * 0.19, my), front(0, my - 0.002), front(r * 0.19, my)]
        made.append((stroke(mouth, (0.0028, 0.0048, 0.0028)), lips))
    elif mood == "contente":
        mouth = [front(-r * 0.29, my + 0.012), front(-r * 0.14, my - 0.006), front(0, my - 0.011),
                 front(r * 0.14, my - 0.006), front(r * 0.29, my + 0.012)]
        made.append((stroke(mouth, (0.0025, 0.0062, 0.0075, 0.0062, 0.0025)), lips))
        for s in (-1, 1):
            cheek = front(s * r * 0.55, -r * 0.24, -0.0035)
            made.append((pieces.icosphere(1.0, 1).at(T.translate(*cheek), T.rotate_y(s * 0.6), T.scale(0.017, 0.010, 0.005)),
                         tuple(skin * (1.0, 0.62, 0.62))))
    else:
        mouth = [front(-r * 0.2, my - 0.012), front(0, my + 0.001), front(r * 0.2, my - 0.012)]
        made.append((stroke(mouth, (0.0026, 0.0052, 0.0026)), lips))
    return made


def bust(mood: str) -> tuple:
    """The triangles (vertices, linear colours) of Maelle's model posed for the mood, and the middle
    of her skull."""
    model = person(noise.rng(20260), MAELLE, scale=0.96, face=False)
    nodes = {n.name: n for n, _ in model.root.walk()}
    head = nodes["tete"]
    nod, roll = {"neutre": (0.0, 0.0), "contente": (-0.04, 0.09), "inquiete": (0.13, -0.05)}[mood]
    head.matrix = head.matrix @ T.compose(T.rotate_y(0.2), T.rotate_x(nod), T.rotate_z(roll))
    for mesh, colour in face(mood, MAELLE, 0.115):
        head.add(mesh.painted(colour).transformed(T.scale(0.96)), HABITANT)
    triangles, colours, middle = [], [], None
    for node, world in model.root.walk(T.rotate_y(-0.34)):
        if node is head:
            middle = T.apply(world, np.array([(0.0, (0.075 + 0.115 * 1.02) * 0.96, 0.0)]))[0]
        for mesh, material in node.parts:
            tris, owner = mesh.triangles()
            triangles.append(T.apply(world, mesh.vertices)[tris])
            colours.append((mesh.face_colors() * np.asarray(material.base()[:3]))[owner])
    return np.concatenate(triangles), np.concatenate(colours), middle


# ---------------------------------------------------------------------- the picture
def shade(normals: np.ndarray, towards: np.ndarray) -> np.ndarray:
    """The light each face receives, (n, 3) linear: sky and sand, a warm key, a cool fill, a rim."""
    def unit(v):
        return np.array(v, dtype=float) / np.linalg.norm(v)

    up = (normals[:, 1:2] + 1) / 2
    light = np.array((0.30, 0.22, 0.17)) * (1 - up) + np.array((0.42, 0.46, 0.56)) * up
    light += np.array((1.05, 0.86, 0.66)) * np.clip(normals @ unit((-0.55, 0.5, 0.75)), 0, None)[:, None]
    light += np.array((0.18, 0.24, 0.34)) * np.clip(normals @ unit((0.9, 0.1, 0.35)), 0, None)[:, None]
    grazing = (1 - np.clip((normals * towards).sum(axis=1), 0, 1)) ** 2
    rim = np.clip(normals @ unit((0.7, 0.45, -0.55)), 0, None) * grazing
    return light + np.array((1.1, 0.7, 0.4)) * rim[:, None]


def draw(triangles: np.ndarray, colours: np.ndarray, middle: np.ndarray) -> Image.Image:
    side = SIZE * SUPER
    tall = 0.50                                             # metres seen from top to bottom
    fov = math.radians(20)
    distance = tall / 2 / math.tan(fov / 2)
    target = middle + (0.0, 0.175 - tall / 2, 0.0)
    eye = target + (0.0, 0.05, distance)
    back = (eye - target) / np.linalg.norm(eye - target)
    right = np.cross((0.0, 1.0, 0.0), back)
    right /= np.linalg.norm(right)
    basis = np.stack((right, np.cross(back, right), back))

    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    length = np.linalg.norm(normals, axis=1)
    keep = length > 1e-12
    triangles, colours, normals = triangles[keep], colours[keep], normals[keep] / length[keep, None]
    towards = eye - triangles.mean(axis=1)
    towards /= np.linalg.norm(towards, axis=1)[:, None]
    facing = (normals * towards).sum(axis=1) > 0
    triangles, colours, normals, towards = triangles[facing], colours[facing], normals[facing], towards[facing]
    lit = colours * shade(normals, towards)

    seen = (triangles - eye) @ basis.T                      # x right, y up, z towards the eye
    depth = -seen[:, :, 2]
    focal = side / 2 / math.tan(fov / 2)
    px = side / 2 + focal * seen[:, :, 0] / depth
    py = side / 2 - focal * seen[:, :, 1] / depth
    inverse = 1.0 / depth

    nearest = np.zeros((side, side))                        # 1 / depth, 0: nothing there
    colour = np.zeros((side, side, 3))
    for x, y, w, value in zip(px, py, inverse, lit):
        x0, x1 = max(int(x.min()), 0), min(int(x.max()) + 1, side)
        y0, y1 = max(int(y.min()), 0), min(int(y.max()) + 1, side)
        area = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
        if x0 >= x1 or y0 >= y1 or abs(area) < 1e-9:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        u = ((x[1] - gx) * (y[2] - gy) - (x[2] - gx) * (y[1] - gy)) / area
        v = ((x[2] - gx) * (y[0] - gy) - (x[0] - gx) * (y[2] - gy)) / area
        t = 1 - u - v
        here = u * w[0] + v * w[1] + t * w[2]
        front = (u >= -1e-9) & (v >= -1e-9) & (t >= -1e-9) & (here > nearest[y0:y1, x0:x1])
        nearest[y0:y1, x0:x1][front] = here[front]
        colour[y0:y1, x0:x1][front] = value

    # A soft shoulder for the highlights, then sRGB; averaged with its coverage, the edges stay clean.
    colour = np.where(colour > 0.8, 0.8 + 0.2 * np.tanh((colour - 0.8) / 0.2), colour)
    colour = np.where(colour <= 0.0031308, colour * 12.92, 1.055 * np.clip(colour, 0, None) ** (1 / 2.4) - 0.055)
    cover = (nearest > 0).astype(float)

    def small(a):
        return a.reshape((SIZE, SUPER, SIZE, SUPER) + a.shape[2:]).mean(axis=(1, 3))

    alpha = small(cover)
    rgb = small(colour * cover[:, :, None]) / np.maximum(alpha, 1e-6)[:, :, None]
    alpha *= np.clip((SIZE - np.arange(SIZE)) / (SIZE * 0.14), 0, 1)[:, None]      # the bust fades out
    pixels = np.dstack((np.clip(rgb, 0, 1), alpha))
    return Image.fromarray(np.round(pixels * 255).astype(np.uint8), "RGBA")


def write() -> None:
    folder = OUT / "portraits"
    folder.mkdir(exist_ok=True)
    for mood in MOODS:
        picture = draw(*bust(mood))
        picture.save(folder / f"maelle_{mood}.png", optimize=True)
        print(f"portraits/maelle_{mood}.png")


if __name__ == "__main__":
    write()
