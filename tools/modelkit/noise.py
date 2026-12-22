"""Deterministic randomness: a seeded generator, value noise in 3D, and colour jitter."""

from __future__ import annotations

import colorsys

import numpy as np


def rng(seed: int) -> np.random.Generator:
    """A generator that gives the same numbers for the same seed on every machine."""
    return np.random.Generator(np.random.PCG64(seed & 0xFFFFFFFFFFFFFFFF))


def _hash(ix: np.ndarray, iy: np.ndarray, iz: np.ndarray, seed: int) -> np.ndarray:
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + iz.astype(np.int64) * 2147483647
         + seed * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return h.astype(np.float64) / 4294967295.0


def value3(p: np.ndarray, seed: int = 0) -> np.ndarray:
    """Smooth value noise in [0, 1] at points p (..., 3)."""
    p = np.asarray(p, dtype=float)
    i = np.floor(p)
    f = p - i
    u = f * f * (3 - 2 * f)
    i = i.astype(np.int64)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = ((u[..., 0] if dx else 1 - u[..., 0]) * (u[..., 1] if dy else 1 - u[..., 1])
                     * (u[..., 2] if dz else 1 - u[..., 2]))
                out = out + w * _hash(i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz, seed)
    return out


def fbm3(p: np.ndarray, seed: int = 0, octaves: int = 3, lacunarity: float = 2.03, gain: float = 0.5) -> np.ndarray:
    """Fractal sum of value noise, in [0, 1]."""
    p = np.asarray(p, dtype=float)
    total, amp, norm = 0.0, 1.0, 0.0
    for o in range(octaves):
        total = total + amp * value3(p * (lacunarity ** o), seed + o * 31)
        norm += amp
        amp *= gain
    return total / norm


def hex_color(value: int | str) -> tuple[float, float, float]:
    """0xRRGGBB or '#rrggbb' to linear-free sRGB floats in [0, 1]."""
    if isinstance(value, str):
        value = int(value.lstrip("#"), 16)
    return ((value >> 16 & 255) / 255.0, (value >> 8 & 255) / 255.0, (value & 255) / 255.0)


def jitter(color, gen: np.random.Generator, hue: float = 0.02, sat: float = 0.1, light: float = 0.08):
    """A colour near color: hue shifted by up to +-hue (turns), saturation and lightness scaled by
    up to +-sat and +-light."""
    r, g, b = color if not isinstance(color, (int, str)) else hex_color(color)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    h = (h + gen.uniform(-hue, hue)) % 1.0
    s = min(1.0, max(0.0, s * (1 + gen.uniform(-sat, sat))))
    l = min(1.0, max(0.0, l * (1 + gen.uniform(-light, light))))
    return colorsys.hls_to_rgb(h, l, s)


def mix(a, b, t: float):
    a = hex_color(a) if isinstance(a, (int, str)) else a
    b = hex_color(b) if isinstance(b, (int, str)) else b
    return tuple(float(x + (y - x) * t) for x, y in zip(a, b))
