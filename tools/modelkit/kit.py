"""A kit: the models of a game, each with its variants and levels of detail, built into a folder
of .glb files and a manifest (models.json).

    kit = Kit("demo", Path("build/modelkit-demo"))

    @kit.model("arbre", variants=3, lods=3)
    def arbre(v: Variant) -> Model:
        ...                                  # v.gen, v.letter, v.lod, v.sides(8)

    if __name__ == "__main__":
        kit.main()                           # --out DIR, --only NAME..., --check

File names: <name>.glb (one variant) or <name>_a.glb, <name>_b.glb... (several), and for each
level of detail past the first, <name>[_x].lod1.glb, .lod2.glb.
"""

from __future__ import annotations

import argparse
import json
import string
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np

from . import noise
from .gltf import Glb, to_glb
from .model import Model
from .validate import check


@dataclass
class Variant:
    """What a builder receives: which variant and level of detail to make."""
    name: str
    index: int
    lod: int
    seed: int
    gen: np.random.Generator = field(repr=False)

    @property
    def letter(self) -> str:
        return string.ascii_lowercase[self.index]

    def sides(self, n: int, minimum: int = 3) -> int:
        """n sides at full detail, fewer for each level of detail (8 -> 6 -> 4)."""
        return max(minimum, round(n * (1.0, 0.7, 0.5, 0.35)[min(self.lod, 3)]))

    def detail(self, *levels):
        """The value for this level of detail: detail(2, 1, 0) gives 2 at lod 0, 1 at lod 1..."""
        return levels[min(self.lod, len(levels) - 1)]


@dataclass
class Entry:
    name: str
    build: Callable[[Variant], Model]
    variants: int = 1
    lods: int = 1
    ground: float | None = 0.02
    seed: int = 1
    tags: tuple[str, ...] = ()
    about: str = ""

    def file(self, index: int, lod: int) -> str:
        base = self.name if self.variants == 1 else f"{self.name}_{string.ascii_lowercase[index]}"
        return f"{base}.glb" if lod == 0 else f"{base}.lod{lod}.glb"


class Kit:
    def __init__(self, name: str, out: Path | str | None = None):
        self.name = name
        self.out = Path(out) if out is not None else None
        self.entries: dict[str, Entry] = {}

    def model(self, name: str, variants: int = 1, lods: int = 1, ground: float | None = 0.02, seed: int | None = None,
              tags: tuple[str, ...] = (), about: str = ""):
        """Registers a builder. ground: how far below y = 0 the model may go (None: no check,
        for something meant to float or hang). seed: the first variant's seed (by default from the name)."""
        def deco(fn):
            if name in self.entries:
                raise ValueError(f"model {name!r} defined twice")
            s = seed if seed is not None else sum((i + 1) * ord(c) for i, c in enumerate(name))
            self.entries[name] = Entry(name, fn, variants, lods, ground, s, tuple(tags), about or (fn.__doc__ or "").strip())
            return fn
        return deco

    def make(self, entry: Entry, index: int, lod: int) -> Model:
        seed = entry.seed * 7919 + index * 104729
        v = Variant(entry.name, index, lod, seed, noise.rng(seed))
        model = entry.build(v)
        model.root.name = Path(entry.file(index, lod)).name[:-4]
        return model

    def build(self, out: Path | str | None = None, only: list[str] | None = None, check_only: bool = False,
              log=print) -> list[str]:
        """Writes (or with check_only, compares) every file and the manifest. Returns the problems."""
        out = Path(out) if out is not None else self.out
        if out is None:
            raise ValueError("no output folder")
        problems: list[str] = []
        manifest = {"kit": self.name, "models": []}
        expected = {"models.json"}
        for entry in self.entries.values():
            if only and entry.name not in only:
                continue
            record = {"name": entry.name, "about": entry.about, "tags": list(entry.tags), "variants": []}
            for index in range(entry.variants):
                files = []
                for lod in range(entry.lods):
                    model = self.make(entry, index, lod)
                    data = to_glb(model)
                    file = entry.file(index, lod)
                    expected.add(file)
                    errors = check(Glb(data), ground=entry.ground)
                    problems += [f"{file}: {e}" for e in errors]
                    path = out / file
                    if check_only:
                        if not path.exists() or path.read_bytes() != data:
                            problems.append(f"{file}: not up to date (run the kit again)")
                    else:
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(data)
                    lo, hi = model.bounds()
                    files.append({"file": file, "triangles": model.triangle_count()})
                    if lod == 0:
                        info = {"min": [round(float(x), 3) for x in lo], "max": [round(float(x), 3) for x in hi],
                                "sockets": sorted(model.sockets())}
                        if model.clips:
                            info["animations"] = Glb(data).animations()
                record["variants"].append({"files": files, **info})
                log(f"  {entry.file(index, 0):28} {files[0]['triangles']:6} tri"
                    + "".join(f" / {f['triangles']}" for f in files[1:]))
            manifest["models"].append(record)
        text = json.dumps(manifest, indent=1, ensure_ascii=False) + "\n"
        if only:
            return problems
        mpath = out / "models.json"
        if check_only:
            if not mpath.exists() or mpath.read_text(encoding="utf-8") != text:
                problems.append("models.json: not up to date")
            extra = sorted(p.name for p in out.glob("*.glb") if p.name not in expected)
            problems += [f"{name}: no longer made by the kit (delete it)" for name in extra]
        else:
            out.mkdir(parents=True, exist_ok=True)
            mpath.write_text(text, encoding="utf-8", newline="\n")
        return problems

    def main(self, argv: list[str] | None = None) -> int:
        parser = argparse.ArgumentParser(description=f"Builds the models of the kit {self.name}.")
        parser.add_argument("--out", type=Path, default=self.out, help="output folder")
        parser.add_argument("--only", nargs="*", help="only these models (the manifest is left alone)")
        parser.add_argument("--check", action="store_true", help="compare with the files instead of writing")
        args = parser.parse_args(argv)
        problems = self.build(args.out, args.only, args.check)
        for p in problems:
            print("error:", p, file=sys.stderr)
        return 1 if problems else 0
