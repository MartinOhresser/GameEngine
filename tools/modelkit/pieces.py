"""Parameterised pieces: the building blocks of every model.

Conventions: Y up, metres, and unless said otherwise a piece stands on y = 0, centred on x = z = 0.
Every closed piece has its faces turned outwards (checked by the tests).
"""

from __future__ import annotations

import itertools
import math

import numpy as np

from . import noise
from . import transform as T
from .geometry import Mesh, merge, weld

TAU = 2 * math.pi


def _outwards(mesh: Mesh) -> Mesh:
    """Turns a closed mesh inside out if its faces point inwards."""
    return mesh.flipped() if mesh.volume() < 0 else mesh


# ---------------------------------------------------------------------- convex shapes
def hull(points, tolerance: float = 1e-7) -> Mesh:
    """The convex hull of a few points (4 to 96): coplanar faces become one polygon."""
    p = np.asarray(points, dtype=float).reshape(-1, 3)
    n = len(p)
    if n < 4 or n > 96:
        raise ValueError("hull takes 4 to 96 points")
    eps = tolerance * max(1.0, float(np.abs(p).max()))
    triples = np.array(list(itertools.combinations(range(n), 3)))
    a, b, c = p[triples[:, 0]], p[triples[:, 1]], p[triples[:, 2]]
    normals = np.cross(b - a, c - a)
    length = np.linalg.norm(normals, axis=1)
    ok = length > 1e-12
    a, normals = a[ok], normals[ok] / length[ok, None]
    side = np.einsum("tk,nk->tn", normals, p) - np.einsum("tk,tk->t", normals, a)[:, None]
    above = (side > eps).any(axis=1)
    below = (side < -eps).any(axis=1)
    support = above ^ below
    normals = np.where(above[:, None], -normals, normals)[support]
    side = np.where(above[:, None], -side, side)[support]
    faces, seen = [], set()
    for nrm, dist in zip(normals, side):
        on = np.where(dist > -eps)[0]
        key = frozenset(on.tolist())
        if len(on) < 3 or key in seen:
            continue
        seen.add(key)
        fc = p[on].mean(axis=0)
        u = p[on[0]] - fc
        u /= np.linalg.norm(u)
        v = np.cross(nrm, u)
        ring = _convex_ring(((p[on] - fc) @ u, (p[on] - fc) @ v), eps)
        if len(ring) >= 3:
            faces.append(tuple(int(on[i]) for i in ring))
    used = sorted({i for f in faces for i in f})
    remap = {old: new for new, old in enumerate(used)}
    return _outwards(Mesh(p[used], [tuple(remap[i] for i in f) for f in faces]))


def _convex_ring(uv, eps: float) -> list[int]:
    """Indices of the corners of the 2D convex hull of points (u, v), counter-clockwise; points
    inside or on an edge are left out (monotone chain)."""
    u, v = (np.asarray(c, dtype=float) for c in uv)
    order = sorted(range(len(u)), key=lambda i: (u[i], v[i]))

    def turn(o, a, b):
        return (u[a] - u[o]) * (v[b] - v[o]) - (v[a] - v[o]) * (u[b] - u[o])

    def chain(seq):
        out: list[int] = []
        for i in seq:
            while len(out) >= 2 and turn(out[-2], out[-1], i) <= eps * eps * 10:
                out.pop()
            out.append(i)
        return out

    lower, upper = chain(order), chain(list(reversed(order)))
    return lower[:-1] + upper[:-1]


def box(w: float, h: float, d: float, bevel: float = 0.0) -> Mesh:
    """A box standing on y = 0; bevel > 0 cuts its edges and corners (a chamfer)."""
    hx, hz = w / 2, d / 2
    b = min(bevel, hx * 0.9, h * 0.45, hz * 0.9)
    if b <= 0:
        pts = [(x, y, z) for x in (-hx, hx) for y in (0.0, h) for z in (-hz, hz)]
    else:
        pts = []
        for sx, sy, sz in itertools.product((-1, 1), repeat=3):
            y0 = 0.0 if sy < 0 else h
            yb = b if sy < 0 else h - b
            pts += [(sx * hx, yb, sz * (hz - b)), (sx * (hx - b), y0, sz * (hz - b)), (sx * (hx - b), yb, sz * hz)]
    return hull(pts)


def plank(length: float, width: float, thickness: float, gen: np.random.Generator | None = None,
          bevel: float = 0.012, wobble: float = 0.0) -> Mesh:
    """A board along x, standing on y = 0, a little irregular when gen is given."""
    m = box(length, thickness, width, bevel=min(bevel, thickness * 0.4))
    if gen is not None and wobble > 0:
        k = gen.uniform(-1, 1, 4) * wobble
        def bend(v):
            t = v[:, 0] / length
            v[:, 2] += (k[0] * t + k[1] * t * t) * width
            v[:, 1] += k[2] * t * t * thickness
            v[:, 2] *= 1 + k[3] * t
            return v
        m = m.displaced(bend)
    return m


def beam(a, b, width: float, height: float | None = None, sides: int = 4, up=(0.0, 1.0, 0.0),
         top_scale: float = 1.0) -> Mesh:
    """A post or a beam from point a to point b: square (sides = 4) or round (sides > 4)."""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    axis = b - a
    length = float(np.linalg.norm(axis))
    if sides == 4:
        piece = box(width, length, height if height is not None else width)
        if top_scale != 1.0:
            piece = piece.displaced(lambda v: v * np.where(
                np.isclose(v[:, 1:2], length), (top_scale, 1, top_scale), 1.0))
    else:
        piece = cylinder(width / 2, length, sides=sides, top=width / 2 * top_scale)
    direction = axis / length
    rot = T.align((0, 1, 0), direction)
    # Keep the piece's +z facing up as much as possible (beams lying flat stay flat).
    z_now = T.apply(rot, np.array([[0.0, 0.0, 1.0]]))[0] - T.apply(rot, np.zeros((1, 3)))[0]
    upv = np.asarray(up, dtype=float)
    upv = upv - direction * np.dot(upv, direction)
    if np.linalg.norm(upv) > 1e-6:
        upv /= np.linalg.norm(upv)
        ang = math.atan2(np.dot(np.cross(z_now, upv), direction), np.dot(z_now, upv))
        rot = T.rotate_axis(direction, ang) @ rot
    return piece.transformed(T.translate(*a) @ rot)


# ---------------------------------------------------------------------- round shapes
def _ring(radius: float, y: float, sides: int, start: float = 0.0) -> np.ndarray:
    ang = start + np.arange(sides) * TAU / sides
    return np.stack((radius * np.cos(ang), np.full(sides, y), -radius * np.sin(ang)), axis=1)


def loft(rings: list[np.ndarray], cap_start: bool = True, cap_end: bool = True) -> Mesh:
    """Joins rings of the same number of points; a ring may shrink to a single point (all points
    equal). Caps close the ends. The result is turned outwards when it is closed."""
    k = len(rings[0])
    verts = np.concatenate([np.asarray(r, dtype=float) for r in rings])
    faces = []
    for i in range(len(rings) - 1):
        for j in range(k):
            a, b = i * k + j, i * k + (j + 1) % k
            faces.append((a, a + k, b + k, b))
    if cap_start:
        faces.append(tuple(range(k)))
    if cap_end:
        last = (len(rings) - 1) * k
        faces.append(tuple(last + j for j in reversed(range(k))))
    point = [np.ptp(np.asarray(r, dtype=float), axis=0).max() < 1e-9 for r in (rings[0], rings[-1])]
    closed = (cap_start or point[0]) and (cap_end or point[1])
    if point[0] and cap_start:
        faces.remove(tuple(range(k)))
    if point[1] and cap_end:
        faces.pop()
    mesh = weld(Mesh(verts, faces, closed=closed))
    return _outwards(mesh) if mesh.closed else mesh


def cylinder(radius: float, height: float, sides: int = 8, top: float | None = None, caps: bool = True,
             start: float = 0.0) -> Mesh:
    """A faceted cylinder (or a cone frustum when top differs) standing on y = 0. Without caps it
    is its side only (a bark, its cut ends drawn apart), facing outwards as the solid does."""
    top = radius if top is None else top
    rings = [_ring(radius, 0.0, sides, start), _ring(top, height, sides, start)]
    mesh = loft(rings, caps, caps)
    return mesh if caps else mesh.flipped()          # an open loft is not turned by itself


def cone(radius: float, height: float, sides: int = 8, start: float = 0.0) -> Mesh:
    return cylinder(radius, height, sides, top=0.0, start=start)


def lathe(profile, sides: int = 10, start: float = 0.0) -> Mesh:
    """Revolves a profile [(radius, y), ...] from bottom to top around the y axis. A radius of 0
    closes the shape at that end."""
    rings = [_ring(r, y, sides, start) for r, y in profile]
    return loft(rings, True, True)


def icosphere(radius: float = 1.0, subdivisions: int = 1) -> Mesh:
    t = (1 + 5 ** 0.5) / 2
    v = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
         (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2),
         (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11),
         (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    verts = [np.array(p, dtype=float) / np.linalg.norm(p) for p in v]
    for _ in range(subdivisions):
        cache = {}
        def mid(i, j):
            key = (min(i, j), max(i, j))
            if key not in cache:
                m = verts[i] + verts[j]
                verts.append(m / np.linalg.norm(m))
                cache[key] = len(verts) - 1
            return cache[key]
        nf = []
        for a, b, c in f:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            nf += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        f = nf
    return _outwards(Mesh(np.array(verts) * radius, f))


def sweep(path, radius, sides: int = 6, caps: bool = True, closed_path: bool = False, start: float = 0.0,
          scale_xy=(1.0, 1.0)) -> Mesh:
    """A tube along a path of points, its radius one number or one per point (0 makes a tip).
    The rings follow the path without twisting (rotation-minimising frames)."""
    path = np.asarray(path, dtype=float)
    n = len(path)
    radii = np.broadcast_to(np.asarray(radius, dtype=float), (n,))
    if closed_path:
        tang = np.roll(path, -1, axis=0) - np.roll(path, 1, axis=0)
    else:
        tang = np.gradient(path, axis=0)
    tang /= np.linalg.norm(tang, axis=1, keepdims=True)
    ref = np.array((0.0, 0.0, 1.0)) if abs(tang[0, 2]) < 0.9 else np.array((1.0, 0.0, 0.0))
    normal = ref - tang[0] * np.dot(ref, tang[0])
    normal /= np.linalg.norm(normal)
    rings = []
    ang = start + np.arange(sides) * TAU / sides
    for i in range(n):
        if i > 0:
            normal = normal - tang[i] * np.dot(normal, tang[i])
            normal /= np.linalg.norm(normal)
        bin_ = np.cross(tang[i], normal)
        ring = path[i] + radii[i] * (np.cos(ang)[:, None] * normal * scale_xy[0]
                                     + np.sin(ang)[:, None] * bin_ * scale_xy[1])
        rings.append(ring)
    if closed_path:
        rings.append(rings[0])
        mesh = loft(rings, False, False)
        mesh = weld(mesh)
        mesh.closed = True
        return _outwards(mesh)
    mesh = loft(rings, caps or radii[0] == 0, caps or radii[-1] == 0)
    return mesh if mesh.closed else mesh.flipped()   # an open loft is not turned by itself


def torus(radius: float, tube: float, segments: int = 12, sides: int = 5, arc: float = TAU) -> Mesh:
    """A ring in the x-z plane (a hoop, a coil of rope); arc < 2 pi gives an open bow."""
    closed = arc >= TAU - 1e-9
    count = segments if closed else segments + 1
    a = np.arange(count) * arc / segments
    path = np.stack((radius * np.cos(a), np.zeros(count), -radius * np.sin(a)), axis=1)
    return sweep(path, tube, sides, caps=True, closed_path=closed)


def curve(points, samples: int = 12) -> np.ndarray:
    """A smooth path through control points (Catmull-Rom), with samples points per span."""
    p = np.asarray(points, dtype=float)
    p = np.concatenate([2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]])
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for t in np.linspace(0, 1, samples, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(p[-2])
    return np.array(out)


# ---------------------------------------------------------------------- extrusions and roofs
def extrude(outline, depth: float) -> Mesh:
    """A prism: a 2D outline [(x, z), ...] (any simple polygon) raised from y = 0 to y = depth."""
    o = np.asarray(outline, dtype=float)
    k = len(o)
    bottom = np.stack((o[:, 0], np.zeros(k), o[:, 1]), axis=1)
    top = bottom + (0.0, depth, 0.0)
    faces = [tuple(range(k)), tuple(k + j for j in reversed(range(k)))]
    faces += [((j + 1) % k, j, k + j, k + (j + 1) % k) for j in range(k)]
    return _outwards(Mesh(np.concatenate([bottom, top]), faces))


def section(profile, length: float) -> Mesh:
    """A profile [(z, y), ...] drawn in the side view and pulled along x, centred on x = 0
    (a gable wall, a roof, a moulding)."""
    o = np.asarray(profile, dtype=float)
    k = len(o)
    left = np.stack((np.full(k, -length / 2), o[:, 1], o[:, 0]), axis=1)
    right = left + (length, 0.0, 0.0)
    faces = [tuple(range(k)), tuple(k + j for j in reversed(range(k)))]
    faces += [((j + 1) % k, j, k + j, k + (j + 1) % k) for j in range(k)]
    return _outwards(Mesh(np.concatenate([left, right]), faces))


def gable_roof(width: float, depth: float, height: float, overhang: float = 0.3, thickness: float = 0.12) -> Mesh:
    """Two slopes meeting at a ridge along x, height above the eaves. The top of the roof passes
    through y = 0 at z = +-depth / 2 (the top of the walls) and runs on by overhang beyond the walls."""
    d = depth / 2 + overhang
    e = -overhang * height / (depth / 2)
    t = thickness
    profile = [(-d, e), (0.0, height), (d, e), (d, e - t), (0.0, height - t), (-d, e - t)]
    return section(profile, width + 2 * overhang)


def hip_roof(width: float, depth: float, height: float, overhang: float = 0.3) -> Mesh:
    """Four slopes (a hip roof, or a pyramid when width == depth), eaves at y = 0."""
    hx, hz = width / 2 + overhang, depth / 2 + overhang
    run = min(hx, hz)
    rise = height * run / min(width / 2, depth / 2)
    rx = hx - run
    rz = hz - run
    pts = [(sx * hx, 0.0, sz * hz) for sx in (-1, 1) for sz in (-1, 1)]
    if rx > 1e-6:
        pts += [(-rx, rise, 0.0), (rx, rise, 0.0)]
    elif rz > 1e-6:
        pts += [(0.0, rise, -rz), (0.0, rise, rz)]
    else:
        pts += [(0.0, rise, 0.0)]
    return hull(pts)


def shed_roof(width: float, depth: float, low: float, high: float, thickness: float = 0.1,
              overhang: float = 0.25) -> Mesh:
    """One slope rising from the front (+z, at y = low) to the back (-z, at y = high)."""
    d = depth / 2 + overhang
    k = (high - low) / depth
    y0, y1 = low - k * overhang, high + k * overhang
    profile = [(d, y0), (-d, y1), (-d, y1 + thickness), (d, y0 + thickness)]
    return section(profile, width + 2 * overhang)


# ---------------------------------------------------------------------- organic shapes
def rock(size=(1.0, 0.7, 0.9), gen: np.random.Generator | None = None, points: int = 22, flat: float = 0.3,
         sink: float = 0.0) -> Mesh:
    """A faceted stone of about size (x, y, z): the hull of random points on a squashed sphere,
    its base cut flat (flat is the part of a sphere cut away). sink pushes it into the ground."""
    gen = gen or noise.rng(1)
    d = gen.normal(size=(points, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    d *= gen.uniform(0.8, 1.0, (points, 1))
    ry = size[1] / (2 * (1 - flat))
    p = d * (size[0] / 2, ry, size[2] / 2)
    p[:, 1] = np.maximum(p[:, 1], -ry + 2 * ry * flat)
    m = hull(p)
    return m.moved(0, -m.bounds()[0][1] - sink, 0)


def blob(radius: float = 1.0, gen: np.random.Generator | None = None, subdivisions: int = 1,
         lumpiness: float = 0.25, squash: float = 0.85, seed: int = 0) -> Mesh:
    """A lumpy ball (a canopy of leaves, a bush), centred on its middle."""
    m = icosphere(1.0, subdivisions)
    off = (gen.integers(0, 1000) if gen is not None else seed)
    def bump(v):
        n = noise.fbm3(v * 1.7 + off, seed=int(off), octaves=2)
        return v * (1 + lumpiness * (n[:, None] - 0.5) * 2) * (radius, radius * squash, radius)
    return m.displaced(bump)


def sheet(width: float, height: float, cols: int = 4, rows: int = 4, bend=None) -> Mesh:
    """A flat rectangle in the x-y plane (x centred, y from 0 to height), facing +z, open.
    bend(u, v) -> (dx, dy, dz) in metres, with u and v in [0, 1], shapes it (a sail, a cloth)."""
    u = np.linspace(0, 1, cols + 1)
    v = np.linspace(0, 1, rows + 1)
    uu, vv = np.meshgrid(u, v)
    pts = np.stack(((uu - 0.5) * width, vv * height, np.zeros_like(uu)), axis=-1).reshape(-1, 3)
    if bend is not None:
        pts = pts + np.array([bend(a, b) for a, b in zip(uu.ravel(), vv.ravel())], dtype=float)
    faces = []
    for r in range(rows):
        for c in range(cols):
            a = r * (cols + 1) + c
            faces.append((a, a + 1, a + cols + 2, a + cols + 1))
    return Mesh(pts, faces, closed=False)


def sail(width: float, height: float, belly: float = 0.4, cols: int = 6, rows: int = 5, top: float | None = None,
         gen: np.random.Generator | None = None, sag: float = 0.0, torn: float = 0.0) -> Mesh:
    """A square sail hanging from y = height down to 0 in the x-y plane, filled towards +z by belly
    metres. top < width narrows the top (a lug or a lateen look); torn cuts ragged holes in the
    lower edge (a wreck)."""
    top = width if top is None else top
    def bend(u, v):
        w = top + (width - top) * (1 - v)
        dx = (u - 0.5) * (w - width)
        dz = belly * math.sin(math.pi * u) * (0.35 + 0.65 * math.sin(math.pi * min(1.0, v * 0.9 + 0.1)))
        dy = -sag * math.sin(math.pi * u) * (1 - v)
        if gen is not None:
            dz += gen.uniform(-0.04, 0.04) * belly
        return (dx, dy, dz)
    m = sheet(width, height, cols, rows, bend)
    if torn > 0 and gen is not None:
        keep = [f for k, f in enumerate(m.faces) if not (k < cols * 2 and gen.random() < torn)]
        m = Mesh(m.vertices, keep, closed=False)
    return m


def frond(length: float = 3.5, width: float = 0.9, droop: float = 1.4, segments: int = 8,
          gen: np.random.Generator | None = None, rise: float = 0.5, fold: float = 0.35,
          rachis: float = 0.025) -> Mesh:
    """A palm leaf along +x from the origin: a drooping spine with leaflets swept forward on both
    sides, folded into a V. Open (give it a double-sided material)."""
    gen = gen or noise.rng(3)
    t = np.linspace(0, 1, segments + 1)
    x = length * t * (1 - 0.15 * t)
    y = rise * t - droop * t * t
    spine = np.stack((x, y, np.zeros_like(x)), axis=1)
    pts, faces = [tuple(p) for p in spine], []
    for i in range(segments):
        tt = (i + 0.5) / segments
        w = width * math.sin(math.pi * min(1.0, 0.15 + tt * 0.95)) * (1 - 0.35 * tt)
        sweep_fwd = 0.55 * length / segments
        if w < 0.06 * width:
            continue
        for side in (-1, 1):
            j = gen.uniform(0.85, 1.15)
            tip = spine[i] + (sweep_fwd * 1.3, -fold * w * j, side * w * j)
            pts.append(tuple(tip))
            k = len(pts) - 1
            faces.append((i, i + 1, k))
    v = np.array(pts)
    m = Mesh(v, [f if _faces_up(v, f) else tuple(reversed(f)) for f in faces], closed=False)
    if rachis > 0:
        m = merge(m, sweep(spine, np.linspace(rachis, rachis * 0.3, len(spine)), sides=3, caps=False))
        m.closed = False
    return m


def _faces_up(v: np.ndarray, f) -> bool:
    a, b, c = v[list(f)]
    return np.cross(b - a, c - a)[1] >= 0


def blade(length: float, width: float, bend: float = 0.3, segments: int = 3) -> Mesh:
    """A narrow pointed leaf (grass, reed, a fern frond) rising from the origin along +y and bending
    towards +x. Open."""
    pts, faces = [], []
    for i in range(segments + 1):
        t = i / segments
        w = width * (1 - t) / 2
        y = length * t
        x = bend * length * t * t
        pts += [(x, y, -w), (x, y, w)] if i < segments else [(x, y, 0.0)]
    for i in range(segments - 1):
        a = 2 * i
        faces.append((a, a + 1, a + 3, a + 2))
    a = 2 * (segments - 1)
    faces.append((a, a + 1, a + 2))
    return Mesh(np.array(pts), faces, closed=False)


def branches(gen: np.random.Generator, height: float = 3.0, radius: float = 0.18, levels: int = 2,
             children: tuple[int, int] = (2, 3), spread: float = 0.6, ratio: float = 0.62, sides: int = 6,
             lean=(0.0, 0.0)) -> tuple[Mesh, list[tuple[np.ndarray, float]]]:
    """A trunk and its branches grown by simple rules: each branch ends in children branches,
    turned away by spread radians around a random direction and shortened by ratio. Returns the wood
    and the tips (position, size) where the foliage goes."""
    wood, tips = [], []

    def grow(start, direction, length, r, level):
        bend = gen.normal(scale=0.12, size=3)
        bend[1] = abs(bend[1])
        mid = start + direction * length * 0.5 + bend * length * 0.3
        end = start + direction * length + bend * length * 0.2
        path = curve([start, mid, end], samples=3)
        wood.append(sweep(path, np.linspace(r, r * ratio, len(path)), sides=max(3, sides - level), caps=False))
        if level >= levels:
            tips.append((end, length))
            return
        count = int(gen.integers(children[0], children[1] + 1))
        az0 = gen.uniform(0, TAU)
        for k in range(count):
            az = az0 + k * TAU / count + gen.uniform(-0.4, 0.4)
            axis = np.cross(direction, (math.cos(az), 0.0, math.sin(az)))
            if np.linalg.norm(axis) < 1e-6:
                axis = np.array((1.0, 0.0, 0.0))
            new = T.apply(T.rotate_axis(axis, spread * gen.uniform(0.7, 1.2)), direction[None])[0]
            new = new + (0, 0.25, 0)
            new /= np.linalg.norm(new)
            grow(end - direction * length * 0.05, new, length * ratio * gen.uniform(0.85, 1.1), r * ratio, level + 1)

    d0 = np.array((lean[0], 1.0, lean[1]))
    grow(np.zeros(3), d0 / np.linalg.norm(d0), height, radius, 0)
    m = merge(*wood).displaced(lambda v: np.where(v[:, 1:2] < 0, v * (1, 0, 1), v))   # the foot stays on the ground
    m.closed = False
    return m, tips


# ---------------------------------------------------------------------- boats
def hull_shape(length: float, beam: float, depth: float, bow: float = 2.2, stern: float = 0.45,
               sheer: float = 0.25, bottom: float = 2.2):
    """The lines of a hull along x (bow at +x): half-beam and gunwale height at x, and the shape
    of a section (s in [-1, 1] across): y = depth_at(x) * |s| ** bottom."""
    def half_beam(x):
        t = 2 * x / length
        if t >= 0:
            return beam / 2 * max(0.0, 1 - min(t, 1.0) ** bow) ** 0.75
        return beam / 2 * (1 - stern * min(-t, 1.0) ** 3)

    def gunwale(x):
        t = 2 * x / length
        return depth + sheer * depth * t * t * (1.4 if t > 0 else 1.0)

    return half_beam, gunwale


def boat_hull(length: float, beam: float, depth: float, stations: int = 14, across: int = 8,
              thickness: float = 0.06, start: float = -0.5, end: float = 0.5, bow: float = 2.2, stern: float = 0.45,
              sheer: float = 0.25, bottom: float = 2.2) -> Mesh:
    """A hull with its thickness, bow towards +x, keel on y = 0: a closed solid whose inside is
    hollow, so that it reads from above. start and end (in [-0.5, 0.5] of the length) keep only a
    part of it (a hull being built, or broken)."""
    half_beam, gunwale = hull_shape(length, beam, depth, bow, stern, sheer, bottom)
    s = np.linspace(-1, 1, 2 * across + 1)
    rings = []
    for x in np.linspace(start * length, end * length, stations + 1):
        b = max(half_beam(x), thickness * 1.2)
        g = gunwale(x)
        outer = np.stack((np.full_like(s, x), g * np.abs(s) ** bottom, b * s), axis=1)
        bi = b - thickness
        inner_y = thickness + (g - thickness) * np.abs(s) ** bottom
        inner = np.stack((np.full_like(s, x), np.minimum(inner_y, g), bi * s), axis=1)[::-1]
        rings.append(np.concatenate([outer, inner]))
    return loft(rings, True, True)


# ---------------------------------------------------------------------- planking, thatch, ropes
def strake(length: float, beam: float, depth: float, s0: float, s1: float, start: float = -0.5, end: float = 0.5,
           thickness: float = 0.04, stations: int = 10, lap: float = 0.0, splinter: float = 0.0,
           gen: np.random.Generator | None = None, bow: float = 2.2, stern: float = 0.45, sheer: float = 0.25,
           bottom: float = 2.2) -> Mesh:
    """One plank of a hull with the lines of hull_shape, from section position s0 to s1 (in [-1, 1]
    across: 0 is the keel, -1 and 1 the gunwales), between start and end (fractions of the length).
    lap pushes its lower edge out (clinker planking), splinter makes its two ends jagged."""
    half_beam, gunwale = hull_shape(length, beam, depth, bow, stern, sheer, bottom)
    gen = gen if gen is not None else noise.rng(0)
    mid = (s0 + s1) / 2
    low = s0 if abs(s0) <= abs(s1) else s1
    xs = np.linspace(start * length, end * length, stations + 1)
    rings = []
    for i, x in enumerate(xs):
        b = max(half_beam(x), thickness * 1.2)
        g = gunwale(x)
        outer, inner = [], []
        for s in (s0, mid, s1):
            slope = g * bottom * abs(s) ** (bottom - 1) * math.copysign(1.0, s) if s != 0 else 0.0
            nz, ny = slope, -b
            norm = math.hypot(nz, ny)
            nz, ny = nz / norm, ny / norm
            p = np.array((x, g * abs(s) ** bottom, b * s))
            out = lap if s == low else 0.0
            outer.append(p + (0.0, ny * out, nz * out))
            inner.append(p - (0.0, ny * thickness, nz * thickness))
        ring = np.array(outer + inner[::-1])
        if splinter > 0 and i in (0, len(xs) - 1):
            ring = ring + np.outer(gen.uniform(-splinter, splinter, len(ring)), (1.0, 0.0, 0.0))
        rings.append(ring)
    return _outwards(loft(rings, True, True).triangulated())


def thatch(width: float, run: float, rise: float, rows: int = 6, bundle: float = 0.22, thickness: float = 0.12,
           straws: int = 0, stems: int = 0, gen: np.random.Generator | None = None) -> Mesh:
    """One slope of a thatched roof made of overlapping bundles: the eaves along x at z = run and
    y = 0, the ridge at z = 0 and y = rise. stems lays that many loose stems over each bundle and
    straws adds that many hanging at the eaves (single triangles: use a double sided material)."""
    gen = gen if gen is not None else noise.rng(0)
    length = math.hypot(run, rise)
    cos, sin = run / length, rise / length

    def point(u, v, n):
        return (u, rise - v * sin + n * cos, v * cos + n * sin)

    def sliver(u, v0, v1, width, lean, n0, n1, shade):
        # wound so that the face looks away from the roof
        points = [point(u + width, v0, n0), point(u - width, v0, n0), point(u + lean, v1, n1)]
        return Mesh(np.array(points), [(0, 1, 2)], closed=False).painted((shade,) * 3)

    parts = []
    step = length / rows
    for r in range(rows):
        count = max(2, int(round(width / bundle)))
        w = width / count
        shift = 0.5 * w if r % 2 else 0.0
        for k in range(count + (1 if r % 2 else 0)):
            u = -width / 2 + (k + 0.5) * w - shift
            u = min(max(u, -width / 2 + w * 0.3), width / 2 - w * 0.3)
            v0 = max(0.0, r * step - step * 0.35)
            v1 = min(length, (r + 1) * step + step * 0.12) + gen.uniform(-0.05, 0.09)
            t = thickness * gen.uniform(0.75, 1.25)
            pts = [point(u - w * 0.34, v0, 0.0), point(u + w * 0.34, v0, 0.0), point(u, v0, t * 0.45),
                   point(u - w * 0.56, v1 + gen.uniform(-0.06, 0.04), 0.02),
                   point(u + w * 0.56, v1 + gen.uniform(-0.06, 0.04), 0.02),
                   point(u + gen.uniform(-0.3, 0.3) * w, v1 + gen.uniform(0.02, 0.1), t * 0.4),
                   point(u - w * 0.42, v1 - 0.04, t), point(u + w * 0.42, v1 - 0.04, t)]
            k_ = float(gen.uniform(0.78, 1.12))
            parts.append(hull(pts).painted((k_, k_, k_)))
            for _ in range(stems):
                at = u + gen.uniform(-0.42, 0.42) * w
                parts.append(sliver(at, v0 + gen.uniform(0.0, 0.12), v1 + gen.uniform(-0.02, 0.14), 0.009,
                                    gen.uniform(-0.05, 0.05), t * 0.62 + 0.012, t + 0.014,
                                    float(gen.uniform(0.62, 1.22))))
    for _ in range(straws):
        u = gen.uniform(-width / 2, width / 2)
        v = length + gen.uniform(-0.12, 0.02)
        tip = v + gen.uniform(0.1, 0.24)
        parts.append(sliver(u, v, tip, 0.012, gen.uniform(-0.04, 0.04), 0.05, 0.0, float(gen.uniform(0.7, 1.15))))
    mesh = merge(*parts)
    mesh.closed = straws == 0 and stems == 0
    return mesh


def rope(a, b, radius: float = 0.02, sag: float = 0.0, segments: int = 8, sides: int = 5) -> Mesh:
    """A rope from a to b, hanging sag metres below the straight line at its middle."""
    t = np.linspace(0, 1, segments + 1)[:, None]
    path = np.asarray(a, dtype=float) * (1 - t) + np.asarray(b, dtype=float) * t
    path[:, 1] -= sag * 4 * t[:, 0] * (1 - t[:, 0])
    return sweep(path, radius, sides=sides)
