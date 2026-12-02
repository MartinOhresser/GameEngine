"""Measures where each step of the tutorial starts when tutorial_through plays it, and moves its
inputs there (all_starts.json, starts.json), then writes the scenario. Run from the repository's
root in WSL; it uses the Release gerun when built (build/launcher), else the dev one.

Each pass plays the scenario with a probe (the phase every 5 ticks), finds the first step that
starts elsewhere than expected, and moves it and every step after it by as much (later steps
measured with misplaced inputs are not to be trusted). It stops once every step starts where
expected."""
import json
import os
import re
import subprocess
import sys

# The repository: this file is four folders under it.
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..",
                                    ".."))
HERE = "games/complete_universe/tools/tutorial_through"
STEPS = ["landing", "entity_show", "entity_black", "entity_white", "entity_balance",
         "black_show", "black", "black_charge", "black_charge_test", "white_show", "white",
         "white_cost", "white_protect_show", "white_protect", "harvest_show", "harvest",
         "inventory", "walk_show", "walk", "jump_show", "jump", "obstacles", "obstacles_test",
         "lack_white", "lack_white_test", "lack_black", "lack_black_test", "death",
         "after_death", "departure", "orbit", "orbit_test"]
TESTS = ["black", "black_charge_test", "white", "white_protect", "harvest", "walk", "jump",
         "obstacles_test", "lack_white_test", "lack_black_test", "departure", "orbit_test"]
RELEASE = f"{ROOT}/build/launcher/runner/Release/gerun.exe"
GERUN = os.environ.get("GERUN") or (RELEASE if os.path.exists(RELEASE)
                                     else f"{ROOT}/build/dev/runner/gerun.exe")


def write(known, probe):
    json.dump({step: known[step] for step in TESTS}, open(f"{ROOT}/{HERE}/starts.json", "w"),
              indent=1)
    json.dump(known, open(f"{ROOT}/{HERE}/all_starts.json", "w"), indent=1)
    subprocess.run(["python3", f"{HERE}/generate.py", f"{HERE}/starts.json",
                    "games/complete_universe/scenarios/tutorial_through.json",
                    *(["--probe"] if probe else [])], cwd=ROOT, check=True)


known = json.load(open(f"{ROOT}/{HERE}/all_starts.json"))
for attempt in range(int(sys.argv[1]) if len(sys.argv) > 1 else 40):
    write(known, probe=True)
    run = subprocess.run([GERUN, "games/complete_universe/game.json", "--test", "--scenario",
                          "tutorial_through"], cwd=ROOT, capture_output=True, text=True)
    open(f"{ROOT}/build/tutorial_through_probe.log", "w").write(run.stdout + run.stderr)
    seen = {}
    for match in re.finditer(r"tick (\d+): \"story.phase.Phase.current == 99\" is false "
                             r"\(the value is (\d+)\)", run.stdout):
        seen.setdefault(int(match.group(2)), int(match.group(1)))
    first = None
    for index, step in enumerate(STEPS[1:], start=1):
        if index not in seen:
            print(attempt, "stuck before", step, flush=True)
            first = -1
            break
        if abs(seen[index] - known[step]) > 3:
            first = index
            break
    if first is None:
        print(attempt, "settled", flush=True)
        break
    if first < 0:
        break
    delta = seen[first] - known[STEPS[first]]
    for step in STEPS[first:]:
        known[step] += delta
    print(attempt, STEPS[first], f"{delta:+d}", flush=True)
write(known, probe=False)
run = subprocess.run([GERUN, "games/complete_universe/game.json", "--test", "--scenario",
                      "tutorial_through"], cwd=ROOT, capture_output=True, text=True)
print(run.stdout + run.stderr)
