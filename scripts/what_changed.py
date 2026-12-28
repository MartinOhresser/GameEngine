#!/usr/bin/env python3
"""Says what a branch changes, so that only that is checked: the CI (.github/workflows/ci.yml) and scripts/check.sh both ask it.

    python3 scripts/what_changed.py [BASE]      since the point where the branch left BASE (origin/dev), committed or not
    python3 scripts/what_changed.py --all       as if everything had changed
    python3 scripts/what_changed.py --test      checks its own rules

Prints one `key=value` a line:

    engine          the engine, the platforms, the export or the build changed: every game may play differently
    code            something that is compiled changed (engine is one case, a module another)
    launcher        what opens the launcher changed
    build           there is something to build and play at all (not for a page of docs)
    games           the games to play, by name: those changed, those that use a changed module, all of them after the engine
    skip_scenarios  the tests of CTest to leave out (ctest -E): the scenarios of the other games
    models          the games whose scripts of 3D models changed (tests in games/<name>/tools/models/tests)
    kits            the kits of Python tools that changed and have tests
    builds          for the CI, the machines that build and test, in JSON, each with what it skips: the games are played
                    on the first, in Release; the others run the unit tests (with --all, every game too)

A file no rule knows counts as the engine: a new folder is checked too much until it has a rule here, never too little.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTED_KITS = ("modelkit", "soundkit")

# Never compiled nor played: text, the tools that draw and model (what they make is in the games), local scripts.
ASIDE = re.compile(
    r"^(docs/|\.claude/|\.vscode/|tools/(modelkit|soundkit|artkit|gamekit)/|scripts/(check|tidy|setup_linux|make_)"
    r"|\.github/(?!workflows/ci\.yml|actions/)|LICENSE|\.gitignore|\.gitattributes|\.editorconfig|\.clang-(format|tidy))|\.md$")
CODE = re.compile(r"^(modules/|tests/|examples/|schemas/)")
LAUNCHER = re.compile(r"^(gameEngine\.|scripts/launcher|tools/launcher/|platform/sdl/src/launcher\.cpp)")
LAUNCHER_DATA = re.compile(r"^(gameEngine\.|scripts/launcher|tools/launcher/)")


def modules_of(manifest):
    """The modules a game lists. (A manifest has comments and trailing commas: json does not read it.)"""
    text = re.sub(r"^\s*//.*$", "", manifest, flags=re.M)
    listed = re.search(r'"modules"\s*:\s*\[(.*?)\]', text, re.S)
    return set(re.findall(r'"([a-z0-9_]+)"', listed.group(1))) if listed else set()


def judge(files, games):
    """files: the paths that changed. games: {name: the modules it lists}, those that exist."""
    engine = code = launcher = False
    played, used, models, kits = set(), set(), set(), set()
    for path in files:
        parts = path.split("/")
        launcher |= bool(LAUNCHER.search(path))
        if parts[0] == "games" and len(parts) > 2:
            if not path.endswith(".md"):
                played.add(parts[1])
            if parts[2:4] == ["tools", "models"]:
                models.add(parts[1])
            continue
        if parts[0] == "tools" and len(parts) > 2 and parts[1] in TESTED_KITS:
            kits.add(parts[1])
        if ASIDE.search(path) or LAUNCHER_DATA.search(path):
            continue
        code = True
        if not CODE.search(path):
            engine = True
        elif parts[0] == "modules" and len(parts) > 2:
            used.add(parts[1])
    if engine:
        played = set(games)
    played |= {name for name, modules in games.items() if modules & used}
    played &= set(games)
    others = sorted(set(games) - played)
    return {
        "engine": engine, "code": code, "launcher": launcher, "build": code or launcher or bool(played),
        "games": sorted(played), "skip_scenarios": f"^scenarios_({'|'.join(others)})_[0-9]+$" if others else "^$",
        "models": sorted(models), "kits": sorted(kits)}


def builds_of(said, everywhere):
    """The matrix of the job `build-test`."""
    elsewhere = said["skip_scenarios"] if everywhere else "^scenarios_"
    machines = [("Linux GCC 13 Release", "ubuntu-24.04", "g++-13", "release", said["skip_scenarios"])]
    if said["code"]:
        machines += [("Linux Clang 18 Debug", "ubuntu-24.04", "clang++-18", "dev", elsewhere),
                     ("macOS AppleClang Debug", "macos-latest", "clang++", "dev", elsewhere),
                     ("Windows MSVC Release", "windows-latest", "cl", "release", elsewhere)]
    return json.dumps([dict(zip(("name", "os", "cxx", "preset", "skip"), one)) for one in machines], separators=(",", ":"))


def git(*command):
    return subprocess.run(["git", *command], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def changed_since(base):
    fork = git("merge-base", base, "HEAD").strip()
    return sorted({*git("diff", "--name-only", "--no-renames", fork).splitlines(),
                   *git("ls-files", "-o", "--exclude-standard").splitlines()} - {""})


def check_rules():
    games = {"ilot": {"recipes", "build3d"}, "lueur": {"jump"}, "derniere_lueur": {"combat2d"}}
    cases = [
        # what changed, and what must come out of it
        (["docs/GAMES.md", "README.md", "games/ilot/README.md"], {"build": False, "code": False, "games": []}),
        (["games/ilot/models/cabane_c.glb", "games/ilot/tools/models/age0.py"],
         {"build": True, "code": False, "games": ["ilot"], "models": ["ilot"], "skip_scenarios": "^scenarios_(derniere_lueur|lueur)_[0-9]+$"}),
        (["modules/recipes/src/recipes.cpp"], {"code": True, "engine": False, "games": ["ilot"]}),
        (["modules/jump/module.json", "games/ilot/game.json"], {"code": True, "engine": False, "games": ["ilot", "lueur"]}),
        (["src/ecs/world.cpp"], {"code": True, "engine": True, "games": sorted(games), "skip_scenarios": "^$"}),
        (["tools/modelkit/mesh.py"], {"build": False, "kits": ["modelkit"]}),
        (["tools/launcher/game.json"], {"build": True, "code": False, "launcher": True, "games": []}),
        (["platform/sdl/src/launcher.cpp"], {"engine": True, "launcher": True}),
        ([".github/workflows/ci.yml"], {"engine": True}),
        ([".github/workflows/promote.yml"], {"build": False}),
        (["something_new/file.txt"], {"engine": True}),
        (["games/gone/game.json"], {"games": [], "build": False}),
        ([], {"build": False, "code": False, "engine": False}),
    ]
    for files, expected in cases:
        said = judge(files, games)
        wrong = {key: said[key] for key, value in expected.items() if said[key] != value}
        if wrong:
            sys.exit(f"what_changed: {files} gives {wrong}, expected {expected}")
    for files, everywhere, skips in ((["games/ilot/game.json"], False, ["^scenarios_(derniere_lueur|lueur)_[0-9]+$"]),
                                     (["src/ecs/world.cpp"], False, ["^$"] + ["^scenarios_"] * 3),
                                     (["src/ecs/world.cpp"], True, ["^$"] * 4)):
        if [one["skip"] for one in json.loads(builds_of(judge(files, games), everywhere))] != skips:
            sys.exit(f"what_changed: the wrong machines for {files}, everywhere: {everywhere}")
    if modules_of('// "modules": ["no"]\n{ "modules": ["a", "b_2d",\n  // "c",\n ], "x": ["d"] }') != {"a", "b_2d"}:
        sys.exit("what_changed: the modules of a manifest are misread")
    print(f"what_changed: {len(cases) + 4} rules hold")


def main():
    argument = sys.argv[1] if len(sys.argv) > 1 else "origin/dev"
    if argument == "--test":
        return check_rules()
    games = {one.parent.name: modules_of(one.read_text(encoding="utf-8")) for one in sorted(ROOT.glob("games/*/game.json"))}
    if argument == "--all":
        said = judge(["CMakeLists.txt", "gameEngine.sh"], games)
        said["kits"] = list(TESTED_KITS)
        said["models"] = sorted(one.parts[-4] for one in ROOT.glob("games/*/tools/models/tests"))
    else:
        files = changed_since(argument)
        print(f"what_changed: {len(files)} file(s) since {argument}", file=sys.stderr)
        said = judge(files, games)
    said["builds"] = builds_of(said, argument == "--all")
    for key, value in said.items():
        print(f"{key}={' '.join(value) if isinstance(value, list) else str(value).lower() if isinstance(value, bool) else value}")


if __name__ == "__main__":
    main()
