#!/usr/bin/env python3
"""Plays whole nights without a window, with a simple player, to see how the numbers of
make_assets.py hold: it flees what is near, goes to what was left, and takes the first card.

    python3 games/derniere_lueur/tools/balance.py --gerun build/release/runner/gerun [--seeds 1 2 3]
        [--weapon spark ...] [--hero 0] [--place glade] [--minutes 15] [--bought 0] [--out build/nights]

--weapon compares the weapons: beside the one the hero starts with, that one alone is carried, its
levels come at the same hours for all (GIVEN) and the cards only offer strengths; --reach is how near the player lets a shadow come; --bought gives every
upgrade of the workshop that many levels. The copies of the game it plays are written in --out.
"""
import argparse
import concurrent.futures
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_assets as game  # noqa: E402
from gamekit import Play  # noqa: E402

SEEN = {"life": "hero.health.Health.amount", "level": "ladder.reserve.Ladder.step",
        "fallen": "fallen.rules.Number.value", "alive": "night.waves.WaveController.alive",
        "wax": "kept_wax.reserve.Reserve.amount", "time": "clock.text2d.Text.value", "dawn": "kept_dawns.rules.Number.value",
        **{f"w_{w}": f"w_{w}.stats.Level.level" for w in game.WEAPONS},
        **{f"b_{w}": f"w_{w}_best.stats.Level.level" for w in game.WEAPONS}}


GIVEN = (15, 45, 85, 130, 180)  # seconds at which a weapon compared gets a level
BECOMES = 300                   # ... and at which it is transformed


def prepare(args, name, seed, weapon):
    """A copy of the game played by the bot, and its one scenario."""
    folder = os.path.join(args.out, name)
    for part in ("art", "sounds"):
        shutil.copytree(os.path.join(game.GAME, part), os.path.join(folder, part), dirs_exist_ok=True)
    ticks = round(args.minutes * 3600) + 1800
    play = Play("night", args.place, save={key: min(args.bought, spec[2]) for key, spec in game.WORKSHOP.items()
                                           if args.bought} or None)
    for tick in range(30, ticks, 24):
        play.press("card_1", tick)
    if weapon:
        for at in GIVEN[1 if weapon == "spark" else 0:]:
            play.press(f"up_{weapon}", at * 60)
        play.press(f"best_{weapon}", BECOMES * 60)
    for at in [*range(1800, ticks, 1800), ticks]:
        for what in SEEN.values():
            play.expect(f"{what} == -12345", at)
    play.lasts(ticks)
    game.build(folder, bot=True, only=[] if weapon else None, seed=seed, scenarios=[play], hero=args.hero)
    return folder


def run(args, name, folder):
    made = subprocess.run([args.gerun, os.path.relpath(os.path.join(folder, "game.json")), "--scenario", "night"],
                          capture_output=True, text=True, check=False).stdout
    rows = {}
    back = {path: what for what, path in SEEN.items()}
    for tick, path, value in re.findall(r'tick (\d+): "(\S+) == -12345" is false \(the value is ([-\d.e+]+)\)', made):
        rows.setdefault(int(tick), {})[back[path]] = float(value)
    return name, rows, made


def tell(name, rows, args):
    print(f"\n{name}")
    for tick, row in sorted(rows.items()):
        if tick % 3600 and tick != max(rows) and not args.all:
            continue
        arms = " ".join(f"{w}{int(row[f'w_{w}']) or ''}{'*' if row[f'b_{w}'] else ''}" for w in game.WEAPONS
                        if row[f"w_{w}"] or row[f"b_{w}"])
        print(f"  {tick / 3600:5.1f} min  life {row['life']:4.0f}  level {row['level']:3.0f}  fallen "
              f"{row['fallen']:5.0f}  alive {row['alive']:4.0f}  wax {row['wax']:4.0f}  watch {row['time']:4.0f} s  {'DAWN ' if row['dawn'] else ''}{arms}")


def main():
    ask = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ask.add_argument("--gerun", required=True)
    ask.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    ask.add_argument("--weapon", nargs="+", default=[])
    ask.add_argument("--hero", type=int, default=0)
    ask.add_argument("--place", default="glade")
    ask.add_argument("--minutes", type=float, default=15)
    ask.add_argument("--bought", type=int, default=0)
    ask.add_argument("--out", default="build/nights")
    ask.add_argument("--jobs", type=int, default=3)
    ask.add_argument("--all", action="store_true", help="a line every half minute")
    ask.add_argument("--reach", type=int, default=game.BOT_REACH)
    args = ask.parse_args()
    game.BOT_REACH = args.reach
    nights = {}
    for weapon in args.weapon or [None]:
        for seed in args.seeds:
            name = f"{weapon or 'all'}_{args.place}_{seed}"
            nights[name] = prepare(args, name, seed, weapon)
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        for name, rows, said in pool.map(lambda item: run(args, *item), nights.items()):
            if rows:
                tell(name, rows, args)
            else:
                print(f"\n{name}: {said[:400]}")


if __name__ == "__main__":
    main()
