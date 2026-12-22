"""4x4 transforms (column vectors: p' = M @ p), and quaternions for glTF nodes."""

from __future__ import annotations

import math

import numpy as np

Matrix = np.ndarray


def identity() -> Matrix:
    return np.eye(4)


def translate(x: float = 0.0, y: float = 0.0, z: float = 0.0) -> Matrix:
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


def scale(x: float, y: float | None = None, z: float | None = None) -> Matrix:
    y = x if y is None else y
    z = x if z is None else z
    return np.diag((x, y, z, 1.0))


def rotate_x(a: float) -> Matrix:
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    m[1:3, 1:3] = ((c, -s), (s, c))
    return m


def rotate_y(a: float) -> Matrix:
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    return m


def rotate_z(a: float) -> Matrix:
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    m[0:2, 0:2] = ((c, -s), (s, c))
    return m


def rotate_axis(axis, a: float) -> Matrix:
    """Rotation of angle a (radians) around a unit axis."""
    x, y, z = np.asarray(axis, dtype=float) / np.linalg.norm(axis)
    c, s, t = math.cos(a), math.sin(a), 1.0 - math.cos(a)
    m = np.eye(4)
    m[:3, :3] = (
        (t * x * x + c, t * x * y - s * z, t * x * z + s * y),
        (t * x * y + s * z, t * y * y + c, t * y * z - s * x),
        (t * x * z - s * y, t * y * z + s * x, t * z * z + c),
    )
    return m


def align(frm, to) -> Matrix:
    """The shortest rotation that turns direction frm into direction to."""
    a = np.asarray(frm, dtype=float)
    b = np.asarray(to, dtype=float)
    a = a / np.linalg.norm(a)
    b = b / np.linalg.norm(b)
    axis = np.cross(a, b)
    s = np.linalg.norm(axis)
    c = float(np.dot(a, b))
    if s < 1e-9:
        if c > 0:
            return np.eye(4)
        # Opposite: turn half a turn around any axis perpendicular to a.
        other = (1.0, 0.0, 0.0) if abs(a[0]) < 0.9 else (0.0, 1.0, 0.0)
        return rotate_axis(np.cross(a, other), math.pi)
    return rotate_axis(axis, math.atan2(s, c))


def compose(*ms: Matrix) -> Matrix:
    """compose(a, b, c) applies c first, then b, then a (like a @ b @ c)."""
    out = np.eye(4)
    for m in ms:
        out = out @ m
    return out


def apply(m: Matrix, points: np.ndarray) -> np.ndarray:
    p = np.asarray(points, dtype=float)
    return p @ m[:3, :3].T + m[:3, 3]


def apply_normal(m: Matrix, normals: np.ndarray) -> np.ndarray:
    n = np.asarray(normals, dtype=float) @ np.linalg.inv(m[:3, :3])
    length = np.linalg.norm(n, axis=-1, keepdims=True)
    return n / np.where(length > 0, length, 1.0)


def quaternion(m: Matrix) -> tuple[float, float, float, float]:
    """The rotation part of m as a glTF quaternion (x, y, z, w). m must have no shear."""
    r = np.array(m[:3, :3], dtype=float)
    r = r / np.linalg.norm(r, axis=0)
    trace = r[0, 0] + r[1, 1] + r[2, 2]
    if trace > 0:
        s = math.sqrt(trace + 1.0) * 2
        w, x, y, z = 0.25 * s, (r[2, 1] - r[1, 2]) / s, (r[0, 2] - r[2, 0]) / s, (r[1, 0] - r[0, 1]) / s
    elif r[0, 0] > r[1, 1] and r[0, 0] > r[2, 2]:
        s = math.sqrt(1.0 + r[0, 0] - r[1, 1] - r[2, 2]) * 2
        w, x, y, z = (r[2, 1] - r[1, 2]) / s, 0.25 * s, (r[0, 1] + r[1, 0]) / s, (r[0, 2] + r[2, 0]) / s
    elif r[1, 1] > r[2, 2]:
        s = math.sqrt(1.0 + r[1, 1] - r[0, 0] - r[2, 2]) * 2
        w, x, y, z = (r[0, 2] - r[2, 0]) / s, (r[0, 1] + r[1, 0]) / s, 0.25 * s, (r[1, 2] + r[2, 1]) / s
    else:
        s = math.sqrt(1.0 + r[2, 2] - r[0, 0] - r[1, 1]) * 2
        w, x, y, z = (r[1, 0] - r[0, 1]) / s, (r[0, 2] + r[2, 0]) / s, (r[1, 2] + r[2, 1]) / s, 0.25 * s
    q = np.array((x, y, z, w))
    q /= np.linalg.norm(q)
    if q[3] < 0:
        q = -q
    return tuple(float(v) for v in q)


def decompose(m: Matrix) -> tuple[tuple, tuple, tuple]:
    """Translation, rotation (quaternion) and scale of a matrix without shear."""
    t = tuple(float(v) for v in m[:3, 3])
    s = tuple(float(v) for v in np.linalg.norm(m[:3, :3], axis=0))
    return t, quaternion(m), s
