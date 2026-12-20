#!/usr/bin/env python3
"""Plays the whole game, night after night, to see how long it takes.

    python3 games/rallumer_la_nuit/tools/balance.py build/play/runner/gerun.exe [most nights]

Each night is really played by the engine (a scenario, a hand that sweeps the sky); at dawn the
cheapest star of the map that can be bought is bought, again and again. Prints one line a night.
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..", "..")
sys.path[:0] = [HERE, os.path.join(ROOT, "tools")]
import make_assets as game  # noqa: E402
import plays  # noqa: E402
from gamekit import Play  # noqa: E402


def cost(key, level):
    """As reserve.Purchase counts it."""
    price, growth, step = game.price_of(key)
    return round(price * growth ** level / step) * step


def for_sale(levels):
    for name, keys in game.OF.items():
        for i, key in enumerate(keys):
            opener = game.opened_by(name, i)
            if (opener is None or levels[opener] > 0) and levels[key] < game.UPGRADES[key][5]:
                yield cost(key, levels[key]), key


def seconds_of(levels):
    return game.NIGHT + 4 * levels["oil"]


def play_night(runner, folder, state):
    """One night: the stars lit. Refilled oil makes it longer: it is played until it ends."""
    ticks = int(seconds_of(state["levels"]) * 60 * (1.5 if state["levels"]["refill"] else 1)) + 240
    save = {"stars": int(state["stars"]), "dust": int(state["dust"]), "nights": state["nights"],
            **{key: level for key, level in state["levels"].items() if level}}
    play = plays.sweep(Play("bot", "night", "A bot.", save={k: v for k, v in save.items() if v}), 20, ticks)
    play.expect("tonight.rules.Number.value == -1").expect("over.toggle.Toggle.on == true").lasts(ticks)
    with open(os.path.join(folder, "scenarios", "bot.json"), "w", encoding="utf-8") as out:
        json.dump(play.data(), out)
    said = subprocess.run([runner, os.path.relpath(os.path.join(folder, "game.json")), "--test", "--scenario", "bot"],
                          capture_output=True, text=True).stdout
    found = re.search(r"value is ([-+.\de]+)", said)
    if not found and "no longer exists" not in said:
        sys.exit(said)
    if not found:  # the ending came: the last star was lit that night
        return game.GOAL - state["stars"], True
    return float(found.group(1)), "over" not in said


def main():
    runner, most = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 60
    folder = os.path.join(ROOT, "build", "balance")
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(game.GAME, folder, ignore=shutil.ignore_patterns("tools"))
    for name in os.listdir(os.path.join(folder, "scenarios")):
        os.remove(os.path.join(folder, "scenarios", name))
    with open(os.path.join(folder, "game.json"), encoding="utf-8") as text:
        manifest = json.loads("".join(line for line in text if not line.startswith("//")))
    manifest["scenarios"] = ["scenarios/bot.json"]
    with open(os.path.join(folder, "game.json"), "w", encoding="utf-8") as out:
        json.dump(manifest, out)
    state = {"stars": 0, "dust": 0, "nights": 0, "levels": dict.fromkeys(game.UPGRADES, 0)}
    clock = 0.0
    while state["stars"] < game.GOAL and state["nights"] < most:
        lit, ended = play_night(runner, folder, state)
        clock += seconds_of(state["levels"]) + 3
        state["stars"] += lit
        state["dust"] += lit
        state["nights"] += 1
        bought = []
        while True:
            price, key = min(for_sale(state["levels"]), default=(math.inf, ""))
            if price > state["dust"]:
                break
            state["dust"] -= price
            state["levels"][key] += 1
            bought.append(key)
        clock += 6 + 3 * len(bought)
        print(f"{state['nights']:3} {clock / 60:5.1f} min  +{lit:<14,.0f} {state['stars']:<16,.0f}"
              f"{'' if ended else '(not over) '}{' '.join(bought)}", flush=True)
    print({k: v for k, v in state["levels"].items()})


if __name__ == "__main__":
    main()
