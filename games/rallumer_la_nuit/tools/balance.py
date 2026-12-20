#!/usr/bin/env python3
"""Plays the whole game to see how long it takes.

    python3 games/rallumer_la_nuit/tools/balance.py build/play/runner/gerun.exe [idle|sweep] [most minutes]

The night is really played by the engine, a minute at a time (a scenario that starts from what is
saved): with sweep a hand goes over the whole sky, with idle the pointer rests in the middle of it.
After each minute, the cheapest star of the map that can be bought is bought, again and again, as a
player who opens the map now and then would. Prints one line a minute.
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

MINUTE = 3600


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


def play_minute(runner, folder, state, how):
    """One minute of the night: the stars lit in it."""
    save = {"stars": int(state["stars"]), "dust": 0, "seconds": int(state["seconds"]) + 1,
            **{key: level for key, level in state["levels"].items() if level}}
    play = Play("bot", "night", "A bot.", save={k: v for k, v in save.items() if v})
    if how == "sweep":
        plays.sweep(play, 2, MINUTE)
    else:
        play.set("pointer_x", 2, 640).set("pointer_y", 2, 250)
    play.expect("kept_dust.reserve.Reserve.amount == -1").lasts(MINUTE)
    with open(os.path.join(folder, "scenarios", "bot.json"), "w", encoding="utf-8") as out:
        json.dump(play.data(), out)
    said = subprocess.run([runner, os.path.relpath(os.path.join(folder, "game.json")), "--test", "--scenario", "bot"],
                          capture_output=True, text=True).stdout
    found = re.search(r"value is ([-+.\de]+)", said)
    if not found and "no longer exists" not in said:
        sys.exit(said)
    if not found:  # the ending came: the last star was lit in that minute
        return game.GOAL - state["stars"]
    return float(found.group(1))


def main():
    runner = sys.argv[1]
    how = sys.argv[2] if len(sys.argv) > 2 else "sweep"
    most = int(sys.argv[3]) if len(sys.argv) > 3 else 240
    folder = os.path.join(ROOT, "build", f"balance_{how}")
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(game.GAME, folder, ignore=shutil.ignore_patterns("tools"))
    for name in os.listdir(os.path.join(folder, "scenarios")):
        os.remove(os.path.join(folder, "scenarios", name))
    with open(os.path.join(folder, "game.json"), encoding="utf-8") as text:
        manifest = json.loads("".join(line for line in text if not line.startswith("//")))
    manifest["scenarios"] = ["scenarios/bot.json"]
    with open(os.path.join(folder, "game.json"), "w", encoding="utf-8") as out:
        json.dump(manifest, out)
    state = {"stars": 0, "dust": 0, "seconds": 0, "levels": dict.fromkeys(game.UPGRADES, 0)}
    minutes = 0
    while state["stars"] < game.GOAL and minutes < most:
        lit = play_minute(runner, folder, state, how)
        minutes += 1
        state["seconds"] += 60
        state["stars"] += lit
        state["dust"] += lit
        bought = []
        while True:
            price, key = min(for_sale(state["levels"]), default=(math.inf, ""))
            if price > state["dust"]:
                break
            state["dust"] -= price
            state["levels"][key] += 1
            bought.append(key)
        print(f"{minutes:4} min  +{lit:<16,.0f} {state['stars']:<18,.0f} {' '.join(bought)}", flush=True)
    print({k: v for k, v in state["levels"].items()})


if __name__ == "__main__":
    main()
