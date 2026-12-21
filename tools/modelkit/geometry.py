"""A polygon mesh: vertices, faces (counter-clockwise seen from outside) and a colour per face.

Faces are kept as polygons until the export, which triangulates them (ear clipping) and gives
each face its own flat normal, unless the mesh asks for smooth shading.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

import numpy as np

from . import transform as T


@dataclass
class Mesh:
    vertices: np.ndarray                      # (N, 3) float
    faces: list[tuple[int, ...]]              # vertex indices, counter-clockwise from outside
    colors: np.ndarray | None = None          # (F, 3) multipliers of the material colour, or None
    smooth: bool = False                      # shared, averaged normals instead of flat faces
    closed: bool = True                       # a solid (every edge shared by two faces)
    uv_scale: float = 0.0                     # > 0: TEXCOORD_0 projected from the faces, in metres * scale
    _tri_cache: dict = field(default_factory=dict, repr=False, compare=False)

    def __post_init__(self) -> None:
        self.vertices = np.asarray(self.vertices, dtype=float).reshape(-1, 3)
        self.faces = [tuple(int(i) for i in f) for f in self.faces]
        if self.colors is not None:
            self.colors = np.asarray(self.colors, dtype=float).reshape(-1, 3)

    # ------------------------------------------------------------------ shape
    def copy(self) -> Mesh:
        return Mesh(self.vertices.copy(), list(self.faces), None if self.colors is None else self.colors.copy(),
                    self.smooth, self.closed, self.uv_scale)

    def transformed(self, m: T.Matrix) -> Mesh:
        out = self.copy()
        out.vertices = T.apply(m, self.vertices)
        if np.linalg.det(m[:3, :3]) < 0:
            out.faces = [tuple(reversed(f)) for f in out.faces]
        return out

    def at(self, *ms: T.Matrix) -> Mesh:
        """The mesh transformed by compose(*ms)."""
        return self.transformed(T.compose(*ms))

    def moved(self, x: float = 0.0, y: float = 0.0, z: float = 0.0) -> Mesh:
        return self.transformed(T.translate(x, y, z))

    def displaced(self, fn) -> Mesh:
        """Every vertex p becomes fn(p) (fn takes and returns an (N, 3) array)."""
        out = self.copy()
        out.vertices = np.asarray(fn(self.vertices.copy()), dtype=float)
        return out

    def jittered(self, amount, gen: np.random.Generator) -> Mesh:
        """Moves each vertex by a random offset up to +-amount (a number or one per axis). Faces are
        split into triangles first, since moved corners no longer lie in one plane."""
        out = self.triangulated()
        out.vertices = self.vertices + gen.uniform(-1, 1, self.vertices.shape) * np.asarray(amount, dtype=float)
        return out

    def triangulated(self) -> Mesh:
        """The same surface with only triangles (each keeps the colour of its face)."""
        tris, owner = self.triangles()
        colors = None if self.colors is None else self.colors[owner]
        return Mesh(self.vertices.copy(), [tuple(t) for t in tris], colors, self.smooth, self.closed, self.uv_scale)

    def flipped(self) -> Mesh:
        out = self.copy()
        out.faces = [tuple(reversed(f)) for f in out.faces]
        return out

    def with_smooth(self, smooth: bool = True) -> Mesh:
        out = self.copy()
        out.smooth = smooth
        return out

    # ------------------------------------------------------------------ colour
    def face_colors(self) -> np.ndarray:
        if self.colors is None:
            return np.ones((len(self.faces), 3))
        return self.colors

    def painted(self, color) -> Mesh:
        """Every face takes this multiplier (r, g, b), or fn(centre, normal) -> (r, g, b)."""
        out = self.copy()
        if callable(color):
            centres = self.face_centres()
            normals = self.face_normals()
            out.colors = np.array([color(c, n) for c, n in zip(centres, normals)], dtype=float).reshape(-1, 3)
        else:
            out.colors = np.tile(np.asarray(color, dtype=float), (len(self.faces), 1))
        return out

    def shaded(self, gen: np.random.Generator, amount: float = 0.12) -> Mesh:
        """Darkens each face by a random amount up to amount: the faceted look of hand-cut low poly."""
        out = self.copy()
        k = 1.0 - gen.uniform(0.0, amount, (len(self.faces), 1))
        out.colors = self.face_colors() * k
        return out

    # ------------------------------------------------------------------ queries
    def face_centres(self) -> np.ndarray:
        return np.array([self.vertices[list(f)].mean(axis=0) for f in self.faces]).reshape(-1, 3)

    def face_normals(self) -> np.ndarray:
        """Newell normals: robust for any planar or nearly planar polygon."""
        out = np.zeros((len(self.faces), 3))
        for k, f in enumerate(self.faces):
            p = self.vertices[list(f)]
            q = np.roll(p, -1, axis=0)
            n = np.array((np.sum((p[:, 1] - q[:, 1]) * (p[:, 2] + q[:, 2])),
                          np.sum((p[:, 2] - q[:, 2]) * (p[:, 0] + q[:, 0])),
                          np.sum((p[:, 0] - q[:, 0]) * (p[:, 1] + q[:, 1]))))
            length = np.linalg.norm(n)
            out[k] = n / length if length > 1e-12 else (0.0, 1.0, 0.0)
        return out

    def bounds(self) -> tuple[np.ndarray, np.ndarray]:
        return self.vertices.min(axis=0), self.vertices.max(axis=0)

    def triangles(self) -> tuple[np.ndarray, np.ndarray]:
        """(T, 3) vertex indices and the face each triangle comes from."""
        if "tri" not in self._tri_cache:
            normals = self.face_normals()
            tris, owner = [], []
            for k, f in enumerate(self.faces):
                for t in triangulate(self.vertices, f, normals[k]):
                    tris.append(t)
                    owner.append(k)
            self._tri_cache["tri"] = (np.array(tris, dtype=np.int64).reshape(-1, 3), np.array(owner, dtype=np.int64))
        return self._tri_cache["tri"]

    def triangle_count(self) -> int:
        return sum(len(f) - 2 for f in self.faces)

    def volume(self) -> float:
        """Signed volume: positive for a closed mesh whose faces point outwards."""
        tris, _ = self.triangles()
        a, b, c = (self.vertices[tris[:, i]] for i in range(3))
        return float(np.sum(np.einsum("ij,ij->i", a, np.cross(b, c))) / 6.0)

    def open_edges(self) -> int:
        """Edges not matched by the same edge in the opposite direction (0 for a clean solid)."""
        edges = Counter()
        for f in self.faces:
            for i in range(len(f)):
                edges[(f[i], f[(i + 1) % len(f)])] += 1
        return sum(n for (a, b), n in edges.items() if edges.get((b, a), 0) != n)


def merge(*meshes: Mesh) -> Mesh:
    """One mesh from several (they must share smooth, closed and uv_scale)."""
    meshes = [m for m in meshes if m is not None and len(m.faces) > 0]
    if not meshes:
        return Mesh(np.zeros((0, 3)), [])
    verts, faces, colors, base = [], [], [], 0
    for m in meshes:
        verts.append(m.vertices)
        faces.extend(tuple(i + base for i in f) for f in m.faces)
        colors.append(m.face_colors())
        base += len(m.vertices)
    first = meshes[0]
    any_color = any(m.colors is not None for m in meshes)
    return Mesh(np.concatenate(verts), faces, np.concatenate(colors) if any_color else None,
                first.smooth, all(m.closed for m in meshes), first.uv_scale)


def weld(mesh: Mesh, tolerance: float = 1e-6) -> Mesh:
    """Merges vertices closer than tolerance (useful after building faces from separate points)."""
    keys = np.round(mesh.vertices / tolerance).astype(np.int64)
    _, first, inverse = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    inverse = inverse.reshape(-1)
    faces = []
    keep = []
    for k, f in enumerate(mesh.faces):
        g = [int(inverse[i]) for i in f]
        g = [v for i, v in enumerate(g) if v != g[i - 1]]
        if len(g) >= 3:
            faces.append(tuple(g))
            keep.append(k)
    out = Mesh(mesh.vertices[first], faces, None if mesh.colors is None else mesh.colors[keep],
               mesh.smooth, mesh.closed, mesh.uv_scale)
    return out


# ---------------------------------------------------------------------- triangulation
def triangulate(vertices: np.ndarray, face: tuple[int, ...], normal: np.ndarray) -> list[tuple[int, int, int]]:
    """Ear clipping of a planar polygon, in the face's own winding."""
    n = len(face)
    if n == 3:
        return [tuple(face)]
    p = vertices[list(face)]
    axis = int(np.argmax(np.abs(normal)))
    u, v = [(1, 2), (2, 0), (0, 1)][axis]
    pts = p[:, (u, v)]
    if normal[axis] < 0:
        pts = pts[:, ::-1]
    idx = list(range(n))
    if n == 4 and _convex(pts):
        return [(face[0], face[1], face[2]), (face[0], face[2], face[3])]
    out = []
    guard = 0
    while len(idx) > 3 and guard < 10 * n:
        guard += 1
        m = len(idx)
        for k in range(m):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % m]
            if _cross(pts[a], pts[b], pts[c]) <= 1e-12:
                continue
            if any(_inside(pts[j], pts[a], pts[b], pts[c]) for j in idx if j not in (a, b, c)):
                continue
            out.append((face[a], face[b], face[c]))
            idx.pop(k)
            break
        else:
            break                                       # degenerate: fan what is left
    for k in range(1, len(idx) - 1):
        out.append((face[idx[0]], face[idx[k]], face[idx[k + 1]]))
    return out


def _cross(a, b, c) -> float:
    return float((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))


def _inside(p, a, b, c) -> bool:
    return _cross(a, b, p) >= 0 and _cross(b, c, p) >= 0 and _cross(c, a, p) >= 0


def _convex(pts: np.ndarray) -> bool:
    m = len(pts)
    return all(_cross(pts[k - 1], pts[k], pts[(k + 1) % m]) > 0 for k in range(m))
