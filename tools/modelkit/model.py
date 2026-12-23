"""A model: a tree of nodes, each holding pieces of mesh with their material, and sockets."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import transform as T
from .geometry import Mesh
from .noise import hex_color


def to_linear(c: float) -> float:
    """sRGB (what colour pickers and hex codes give) to the linear values glTF stores."""
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def srgb(color) -> tuple[float, ...]:
    if isinstance(color, (int, str)):
        return hex_color(color)
    return tuple(float(c) for c in color)


@dataclass(frozen=True)
class Material:
    """A pbrMetallicRoughness material. color is sRGB (0xRRGGBB, '#rrggbb' or floats), with an
    optional fourth value for the alpha that alpha_cutoff tests."""
    name: str
    color: object = 0xCCCCCC
    roughness: float = 0.85
    metallic: float = 0.0
    emissive: object = None            # sRGB colour of the glow, or None
    emissive_strength: float = 1.0     # > 1 writes KHR_materials_emissive_strength
    double_sided: bool = False
    alpha_cutoff: float | None = None  # MASK when set
    tint: bool = False                 # extras.tint: the engine may recolour it (variants)
    through: float = 0.0               # light let through (leaves, cloth): diffuse transmission

    def base(self) -> tuple[float, float, float, float]:
        c = srgb(self.color)
        alpha = c[3] if len(c) > 3 else 1.0
        return (to_linear(c[0]), to_linear(c[1]), to_linear(c[2]), alpha)

    def glow(self) -> tuple[float, float, float] | None:
        if self.emissive is None:
            return None
        c = srgb(self.emissive)
        return (to_linear(c[0]), to_linear(c[1]), to_linear(c[2]))


@dataclass
class Node:
    name: str
    matrix: np.ndarray = field(default_factory=T.identity)
    parts: list[tuple[Mesh, Material]] = field(default_factory=list)
    children: list[Node] = field(default_factory=list)

    def add(self, mesh: Mesh | list[Mesh], material: Material, *at: T.Matrix) -> Node:
        """Adds a mesh (or several) in this material, moved by compose(*at) when given."""
        for m in mesh if isinstance(mesh, list) else [mesh]:
            if m is None or len(m.faces) == 0:
                continue
            self.parts.append((m.transformed(T.compose(*at)) if at else m, material))
        return self

    def child(self, name: str, *at: T.Matrix) -> Node:
        """A child node that can move on its own (a door, the sails of a mill)."""
        node = Node(name, T.compose(*at) if at else T.identity())
        self.children.append(node)
        return node

    def socket(self, name: str, *at: T.Matrix) -> Node:
        """A point where something attaches (socket_<name>: a hand, a lantern, a flag)."""
        return self.child(f"socket_{name}", *at)

    def walk(self, parent: np.ndarray | None = None):
        """(node, world matrix) for this node and all below it."""
        world = self.matrix if parent is None else parent @ self.matrix
        yield self, world
        for c in self.children:
            yield from c.walk(world)


@dataclass
class Clip:
    """An animation of nodes (no skin, no deformation: each node moves as a whole). extras goes with
    it in the file (the speed a walk is made for, for instance)."""
    name: str
    loop: bool = True
    extras: dict = field(default_factory=dict)
    tracks: list = field(default_factory=list)        # (node name, "rotation" | "translation", times, values)

    def rotate(self, node: str, times, matrices) -> Clip:
        """The orientation of a node (in its parent) at each time, as rotation matrices."""
        values = [T.quaternion(m) for m in matrices]
        for k in range(1, len(values)):              # the short way from one key to the next
            if sum(a * b for a, b in zip(values[k - 1], values[k])) < 0:
                values[k] = tuple(-v for v in values[k])
        self.tracks.append((node, "rotation", [float(t) for t in times], values))
        return self

    def move(self, node: str, times, positions) -> Clip:
        """The position of a node (in its parent) at each time."""
        values = [tuple(float(v) for v in p) for p in positions]
        self.tracks.append((node, "translation", [float(t) for t in times], values))
        return self

    @property
    def duration(self) -> float:
        return max((track[2][-1] for track in self.tracks), default=0.0)


class Model:
    """The root of a model: its origin is the centre of its base (1 unit = 1 metre, Y up)."""

    def __init__(self, name: str):
        self.root = Node(name)
        self.clips: list[Clip] = []

    def clip(self, name: str, loop: bool = True, **extras) -> Clip:
        """A new animation of the model, to fill with rotate() and move()."""
        clip = Clip(name, loop, dict(extras))
        self.clips.append(clip)
        return clip

    @property
    def name(self) -> str:
        return self.root.name

    def add(self, mesh, material: Material, *at: T.Matrix) -> Model:
        self.root.add(mesh, material, *at)
        return self

    def child(self, name: str, *at: T.Matrix) -> Node:
        return self.root.child(name, *at)

    def socket(self, name: str, *at: T.Matrix) -> Node:
        return self.root.socket(name, *at)

    def rest(self, sink: float = 0.0, centre: bool = False) -> Model:
        """Moves everything so that the lowest point is at y = -sink (and, with centre, the middle
        of the footprint on the origin): the origin becomes the centre of the base."""
        lo, hi = self.bounds()
        d = np.array((-(lo[0] + hi[0]) / 2 if centre else 0.0, -lo[1] - sink, -(lo[2] + hi[2]) / 2 if centre else 0.0))
        self.root.parts = [(m.moved(*d), mat) for m, mat in self.root.parts]
        for c in self.root.children:
            c.matrix = T.translate(*d) @ c.matrix
        return self

    # ------------------------------------------------------------------ queries
    def world_vertices(self) -> np.ndarray:
        pts = [T.apply(w, m.vertices) for node, w in self.root.walk() for m, _ in node.parts]
        return np.concatenate(pts) if pts else np.zeros((0, 3))

    def bounds(self) -> tuple[np.ndarray, np.ndarray]:
        v = self.world_vertices()
        return v.min(axis=0), v.max(axis=0)

    def triangle_count(self) -> int:
        return sum(m.triangle_count() for node, _ in self.root.walk() for m, _ in node.parts)

    def sockets(self) -> dict[str, np.ndarray]:
        return {n.name[len("socket_"):]: w for n, w in self.root.walk() if n.name.startswith("socket_")}

    def save(self, path) -> None:
        from .gltf import write_glb
        write_glb(self, path)
