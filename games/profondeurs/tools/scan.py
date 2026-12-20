#!/usr/bin/env python3
"""Plays many expeditions of Profondeurs without a window, to check what no scenario can: that a
mine is never blocked from the start, whatever its number.

    python3 games/profondeurs/tools/scan.py GERUN [first last]

A beginner's rig, driven blind, leaves the pad on either side, digs down, then goes to and fro; a
full rig dives. Each must get away from the camp, and the beginner stay in one piece. What a blind
rig picks up is luck, a couple of ores: it is printed, not judged. Last, a full rig with the five
seals goes the whole way, from the camp to the gate and the end (too long for a scenario, which every
check of the repository plays)."""
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "..", "tools")]

from parts import GAME  # noqa: E402
from trials import BEST, SEALS, down, holds  # noqa: E402

WORK = os.path.join(GAME, "..", "..", "build", "scan")


def snake(side, ticks):
    """Down, then to and fro, the drill let to rest now and then."""
    spans = [(10, 66, "move_x", side), (70, 150, "move_y", 1)]
    spans += [(tick, tick + 330, "drill", 1) for tick in range(70, ticks, 540)]
    at, way = 150, side
    while at < ticks:
        spans += [(at, at + 330, "move_x", way), (at + 330, at + 390, "move_y", 1)]
        at, way = at + 390, -way
    return spans


def runs(number):
    start = {"expeditions": number}
    never = " == -987"  # false whatever happens: the message gives the number
    for side in (-1, 1):
        yield f"beginner_{number}_{'left' if side < 0 else 'right'}", {
            "ticks": 2000, "inputs": snake(side, 2000), "save": start, "expect": [
                {"at": 400, "check": "depth.rules.Number.value" + never},
                {"at": 2000, "check": "haul.reserve.Reserve.amount" + never},
                {"at": 2000, "check": "rig.reserve.Reserve.amount" + never}]}
    yield f"expert_{number}", {
        "ticks": 1500, "inputs": [(10, 66, "move_x", 1), *down(70, 1500)], "save": {**start, **BEST},
        "expect": [{"at": 700, "check": "depth.rules.Number.value" + never},
                   {"at": 1500, "check": "depth.rules.Number.value" + never},
                   {"at": 1500, "check": "rig.reserve.Reserve.amount" + never}]}


# Expedition 13 is one that a straight shaft gets through.
WHOLE_WAY = {"ticks": 3600, "save": {**BEST, **SEALS, "expeditions": 13},
             "inputs": [(10, 66, "move_x", 1), *down(70, 2500), (2560, 2612, "move_x", -1)],
             "expect": [{"at": 2500, "check": "depth.rules.Number.value > 1150"},
                        "scene is ending"]}


def main():
    gerun = os.path.abspath(sys.argv[1])
    first, last = (int(value) for value in sys.argv[2:4]) if len(sys.argv) > 3 else (1, 60)
    shutil.copytree(GAME, WORK, dirs_exist_ok=True)
    with open(os.path.join(WORK, "game.json"), encoding="utf-8") as file:
        game = json.loads("\n".join(line for line in file if not line.startswith("//")))
    plays = dict(play for number in range(first, last + 1) for play in runs(number))
    plays["whole_way"] = WHOLE_WAY
    game["scenarios"] = [f"scenarios/{name}.json" for name in plays]
    for name, fields in plays.items():
        fields = {**fields, "inputs": [item for item in holds(*fields["inputs"])
                                       if item["tick"] < fields["ticks"]]}
        with open(os.path.join(WORK, "scenarios", name + ".json"), "w", encoding="utf-8") as out:
            json.dump({"schema_version": 1, "name": name, "scene": "mine", **fields}, out)
    with open(os.path.join(WORK, "game.json"), "w", encoding="utf-8") as out:
        json.dump(game, out)
    said = subprocess.run([gerun, "game.json", "--test"], cwd=WORK, capture_output=True, text=True,
                          check=False).stdout
    found, name = {}, None
    for line in said.splitlines():
        if line.startswith(("FAIL", "PASS")):
            name = line.split("/")[1].split()[0]
        elif name and (value := re.search(r"the value is ([-\d.e+]+)", line)):
            found.setdefault(name, []).append(float(value[1]))
        elif name and "no longer exists" in line:
            found.setdefault(name, []).append(-1)
    problems, hauls = [], []
    if "PASS profondeurs/whole_way" not in said:
        problems.append("a full rig does not get from the camp to the end")
    del plays["whole_way"]
    for name in plays:
        values = found.get(name, [])
        print(name, *(f"{value:.0f}" for value in values))
        if len(values) < 3:
            problems.append(f"{name}: nothing came back")
        elif name.startswith("beginner"):
            hauls.append(values[1])
            if values[2] <= 0:
                problems.append(f"{name}: lost")
            if values[0] < 12:
                problems.append(f"{name}: still at the camp ({values[0]:.0f} m)")
        elif values[0] < 150:
            problems.append(f"{name}: stopped at {values[0]:.0f} m")
    kept = sorted(haul for haul in hauls if haul >= 0)
    print(f"{len(plays)} expeditions; a beginner, blind, in 33 seconds: median "
          f"{kept[len(kept) // 2]:.0f} credits, from {kept[0]:.0f} to {kept[-1]:.0f}; "
          f"{len(hauls) - len(kept)} lost")
    print(*problems, sep="\n")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
