"""python3 -m tools.modelkit info FILE.glb...   size, triangles, materials, sockets, contract check."""

from __future__ import annotations

import sys

from .gltf import Glb
from .validate import check


def info(paths: list[str]) -> int:
    bad = 0
    for path in paths:
        glb = Glb.load(path)
        lo, hi = glb.bounds()
        mats = [m.get("name", "?") for m in glb.json.get("materials", [])]
        sockets = [n[len("socket_"):] for n in glb.nodes_named("socket_")]
        errors = check(glb, ground=None)
        size = hi - lo
        print(f"{path}: {glb.triangle_count()} triangles, {size[0]:.2f} x {size[1]:.2f} x {size[2]:.2f} m,"
              f" materials {', '.join(mats)}" + (f", sockets {', '.join(sockets)}" if sockets else ""))
        for a in glb.animations():
            print(f"  animation {a['name']}: {a['duration']:.2f} s{'' if a['loop'] else ', once'}")
        for e in errors:
            print("  error:", e)
        bad += bool(errors)
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    if len(argv) >= 2 and argv[0] == "info":
        return info(argv[1:])
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
