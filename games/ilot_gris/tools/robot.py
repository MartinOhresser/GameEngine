#!/usr/bin/env python3
"""A robot that plays Îlot's grey prototype from the shipwreck to the end of age 3, in the
engine and without a window, and says how long each age lasted.

    python3 games/ilot_gris/tools/robot.py [--gerun build/release/runner/gerun] [--ticks N]
                                      [--from AGE] [--every SECONDS] [--report PATH]

It copies the game into build/ilot_gris_robot/, gives the player a mind of its own (goals.Seeker,
and the goals.Goal entities written below: what a sensible player does next, most urgent
first), writes one long scenario whose checks fail on purpose at regular ticks (each failure
prints the value it read), runs it with gerun and turns the values into a report:

- how long each age lasted, in real time (the robot speeds the game up whenever it has
  nothing to do, as far as the age lets it: clock.Clock.most) against the targets of AGES.md;
- how much of that time the player was busy with their own hands, and when delegation frees
  them (the share of time with nothing to do, age by age);
- the share of each way to a fortune (ownership.Tally) at the end of each age.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.normpath(os.path.join(HERE, ".."))
ROOT = os.path.normpath(os.path.join(GAME, "..", ".."))

TARGET_MINUTES = {0: 45, 1: 90, 2: 120, 3: 150}
AMOUNT = "reserve.Reserve.amount"
BUILT = (0, 1)  # a site's stock of built: wanted while it is 0, until it is 1


def goal(name, priority, place, source=None, field=None, span=(0, 1), hold="work",
         press=None, every=0, gate=None):
    """A goal of the robot: see goals.Goal. gate is (tag, field, min[, max])."""
    made = {"seeker": "player", "priority": int(round(priority * 100)), "place": place,
            "reach": 1.5}
    if field:
        made.update({"source": source, "field": field, "from": span[0], "to": span[1]})
    if hold:
        made["hold"] = hold
    if press:
        made["press"] = press
        made["every"] = every
    if gate:
        made.update({"gate_source": gate[0], "gate_field": gate[1], "gate_min": gate[2]})
        if len(gate) > 3:
            made["gate_max"] = gate[3]
    return ("bot_" + name, {"goals.Goal": made})


def build(name, priority, gate=None):
    """Builds the site tagged name by hand once it has all its materials (its producer is not
    short of anything: blocked 2)."""
    return goal(name, priority, name, name, AMOUNT, BUILT,
                gate=gate or (name, "production.Producer.blocked", 0, 1))


def teach(name, priority, work):
    """Does the first work at a new workplace by hand (le premier, c'est toi)."""
    return goal("teach_" + name, priority, name, name, "jobs.Workplace.taught", (0, work))


def show(name, priority, slots):
    """Shows someone the trade of the workplace tagged name while it has a free slot and
    someone free to be shown is near."""
    return goal("show_" + name, priority, name, name, "jobs.Workplace.taken",
                (slots - 1, slots), hold=None, press="show", every=1.0,
                gate=("player", "jobs.Teacher.free", 1))


def short(site):
    """A gate open while the site lacks some of its materials (its producer is blocked: 2)."""
    return (site, "production.Producer.blocked", 2, 2)


def early(made):
    """A goal of the first two ages only: once the island is organised (age 2), others do it."""
    made[1]["toggle.ActiveBy"] = {"toggle": "bot_organised", "inverse": True}
    return made


def gather(name, priority, kind, low, high, place, gate=None):
    return goal(name, priority, place, "stock_" + kind, AMOUNT, (low, high), gate=gate)


def robot_goals():
    goals = []
    # Age 0: everything by hand. The materials a building lacks are gathered below the
    # building itself in priority, so that it is built as soon as they are all there.
    goals += [
        gather("fish_for_people", 90, "fish", 4, 12, "pools",
               gate=("census", "population.Census.persons", 1, 2)),
        build("fire", 80),
        build("shelter", 75),
        build("boat", 70),
        build("cabin", 65),
        gather("wood_for_bonfire", 62, "wood", 59, 60, "drift", gate=short("bonfire")),
        build("bonfire", 60, gate=("work_0", "toggle.Toggle.on", 1)),
        early(gather("wood", 50, "wood", 44, 45, "drift")),
        early(gather("fiber", 49, "fiber", 24, 25, "palms")),
    ]
    # Age 1: show.
    for name, work, slots in (("lagoon", 30, 4), ("forest", 20, 3), ("quarry", 20, 3),
                              ("orchard", 20, 3)):
        goals.append(teach(name, 86, work))
        goals.append(early(show(name, 84, slots)))
    goals.append(goal("explore_cliff", 72, "cliff", "cliff", AMOUNT, BUILT))
    for index in range(1, 4):
        goals.append(build("wreck_%d" % index, 70 - index))
    goals.append(teach("hut_1", 66, 40))
    for index in range(1, 6):
        goals.append(build("hut_%d" % index, 65 - index))
    goals.append(gather("stone_for_circle", 59, "stone", 79, 80, "quarry",
                        gate=short("circle")))
    goals.append(build("circle", 58, gate=("work_1", "toggle.Toggle.on", 1)))
    goals.append(gather("stone", 45, "stone", 14, 15, "quarry",
                        gate=("age", "rules.Number.value", 1, 1)))
    # Age 2: organise.
    for name, work in (("mine", 30), ("kiln", 20), ("smelter", 40), ("forge", 60),
                       ("sawmill", 20), ("farm", 20), ("bakery", 20)):
        goals.append(teach(name + "_use1", 88, work))
    for index, name in enumerate(("mine", "sawmill", "kiln", "smelter", "farm", "bakery",
                                  "forge")):
        goals.append(build(name, 80 - index))
    for index in range(1, 13):
        goals.append(build("house_%d" % index, 70 - index * 0.1))
    goals.append(goal("deep_vein", 74, "deep_vein", "deep_vein", AMOUNT, BUILT))
    goals.append(build("lighthouse", 60, gate=("work_2", "toggle.Toggle.on", 1)))
    # Age 3: money and the ways.
    goals.append(teach("mint_use1", 88, 40))
    goals.append(teach("trading_house_use1", 87, 60))
    goals.append(build("silver_mine", 82))
    goals.append(build("mint", 81))
    for index in range(1, 4):
        goals.append(build("dock_%d" % index, 79 - index * 0.1))
    goals.append(build("trading_house", 75))
    for index in range(1, 5):
        goals.append(build("garden_%d" % index, 72 - index * 0.1))
    for index in range(1, 17):
        goals.append(build("villa_%d" % index, 68 - index * 0.01))
    goals.append(build("bank", 60, gate=("work_3", "toggle.Toggle.on", 1)))
    return goals


def add_robot(game_dir, start_scene):
    """Gives the player of the copied game a mind, and the rules that speed the game up while
    it has nothing to do."""
    path = os.path.join(game_dir, "scenes", "%s.json" % start_scene)
    scene = read_json(path)
    for entity in scene["entities"]:
        if entity.get("name") == "player":
            entity["components"]["goals.Seeker"] = {"busy_action": "bot_busy",
                                                    "idle_action": "bot_idle"}
    for name, components in robot_goals():
        scene["entities"].append({"name": name, "components": components})
    scene["entities"].append({"name": "bot_fast", "components": {"rules.OnAction": {
        "action": "bot_idle", "source": "clock", "field": "clock.Clock.speed", "value": 8}}})
    scene["entities"].append({"name": "bot_slow", "components": {"rules.OnAction": {
        "action": "bot_busy", "source": "clock", "field": "clock.Clock.speed", "value": 1}}})
    # What the chain of the first coin is doing, read through tags (the places of an age are
    # spawned while playing and carry no name).
    for name, place, field in (
            ("probe_silver_mine", "silver_mine", "reserve.Reserve.amount"),
            ("probe_silver_hands", "silver_mine_use1", "jobs.Workplace.working"),
            ("probe_mint", "mint", "reserve.Reserve.amount"),
            ("probe_mint_hands", "mint_use1", "jobs.Workplace.working")):
        scene["entities"].append({"name": name, "components": {
            "rules.Number": {"value": 0},
            "bind.Bind": {"source": field, "from": place, "target": "rules.Number.value",
                          "copy": True}}})
    scene["entities"].append({"name": "bot_organised", "components": {
        "tag.Tag": {"tag": "bot_organised"},
        "rules.Watch": {"own": False, "source": "age", "field": "rules.Number.value", "min": 2,
                        "action": "bot_organised"},
        "toggle.Toggle": {"turn_on": "bot_organised"}}})
    scene["entities"].append({"name": "bot_done", "components": {
        "rules.Number": {"value": 0},
        "rules.OnAction": {"action": "act_1_done", "own": True,
                           "field": "rules.Number.value", "value": 1}}})
    write_json(path, scene)
    manifest_path = os.path.join(game_dir, "game.json")
    manifest = read_json(manifest_path)
    manifest["lists"]["action"] += ["bot_busy", "bot_idle", "bot_organised"]
    manifest["lists"]["tag"].append("bot_organised")
    return manifest, manifest_path


PROBES = [
    ("age", "age.rules.Number.value"),
    ("real", "clock.clock.Clock.real_seconds"),
    ("game", "clock.clock.Clock.game_seconds"),
    ("busy", "player.goals.Seeker.busy"),
    ("idle", "player.goals.Seeker.idle"),
    ("people", "census.population.Census.people"),
    ("happiness", "census.population.Census.happiness"),
    ("coin", "stock_coin.reserve.Reserve.amount"),
    ("fortune", "world.ownership.Estate.total"),
    ("produce", "way_produce.ownership.Tally.share"),
    ("prestige", "way_prestige.ownership.Tally.share"),
    ("finance", "way_finance.ownership.Tally.share"),
    ("done", "bot_done.rules.Number.value"),
    ("silver_mine", "probe_silver_mine.rules.Number.value"),
    ("silver_hands", "probe_silver_hands.rules.Number.value"),
    ("mint", "probe_mint.rules.Number.value"),
    ("mint_hands", "probe_mint_hands.rules.Number.value"),
    ("silver", "stock_silver.reserve.Reserve.amount"),
    ("wood", "stock_wood.reserve.Reserve.amount"),
    ("stone", "stock_stone.reserve.Reserve.amount"),
    ("plank", "stock_plank.reserve.Reserve.amount"),
    ("fish", "stock_fish.reserve.Reserve.amount"),
    ("tools", "stock_tools.reserve.Reserve.amount"),
    ("bread", "stock_bread.reserve.Reserve.amount"),
]
IMPOSSIBLE = -12345.0


def write_scenario(game_dir, manifest, manifest_path, start_scene, ticks, every_ticks):
    expect = []
    for tick in range(every_ticks, ticks + 1, every_ticks):
        for _, probe in PROBES:
            expect.append({"at": tick, "check": "%s == %g" % (probe, IMPOSSIBLE)})
    scenario = {"schema_version": 1, "name": "robot", "scene": start_scene, "ticks": ticks,
                "expect": expect}
    write_json(os.path.join(game_dir, "scenarios", "robot.json"), scenario)
    manifest["scenarios"] = ["scenarios/robot.json"]
    write_json(manifest_path, manifest)


FAILURE = re.compile(r'tick (\d+): "(.+?) == [-0-9.e]+" is false \(the value is ([^)]+)\)')


def run(gerun, game_dir):
    made = subprocess.run([gerun, os.path.join(game_dir, "game.json"), "--scenario", "robot"],
                          capture_output=True, text=True, check=False)
    samples = {}
    for line in (made.stdout + made.stderr).splitlines():
        found = FAILURE.search(line)
        if not found:
            continue
        tick, probe, value = int(found.group(1)), found.group(2), found.group(3)
        try:
            number = float(value)
        except ValueError:
            number = 1.0 if value == "true" else 0.0
        samples.setdefault(tick, {})[probe] = number
    if not samples:
        sys.stderr.write(made.stdout[-4000:] + made.stderr[-4000:])
    return samples


def rows_of(samples):
    names = dict((probe, name) for name, probe in PROBES)
    rows = []
    for tick in sorted(samples):
        row = {"tick": tick}
        for probe, value in samples[tick].items():
            row[names.get(probe, probe)] = value
        rows.append(row)
    return rows


def report(rows, start_age):
    """The length of each age (from the first sample where the age number shows it to the
    first where it has moved on), its busy share, and the ways at its end."""
    lines = ["| Âge | Durée réelle | Cible | Temps de jeu | Mains occupées | Libre | "
             "Habitants à la fin | Produire / Prestige / Finance |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    ages = {}
    previous = {"real": 0.0, "game": 0.0, "busy": 0.0, "idle": 0.0}
    ended = None
    for row in rows:
        if ended is not None:
            break
        if row.get("done", 0) >= 1:
            ended = row
        age = int(row.get("age", start_age))
        entry = ages.setdefault(age, {"first": dict(previous), "last": row})
        entry["last"] = row
        previous = row
    for age in sorted(ages):
        first, last = ages[age]["first"], ages[age]["last"]
        real = last.get("real", 0.0) - first.get("real", 0.0)
        game = last.get("game", 0.0) - first.get("game", 0.0)
        busy = last.get("busy", 0.0) - first.get("busy", 0.0)
        idle = last.get("idle", 0.0) - first.get("idle", 0.0)
        share = busy / (busy + idle) if busy + idle > 0 else 0.0
        lines.append("| %d | %s | %d min | %s | %d %% | %d %% | %d | %d / %d / %d %% |" % (
            age, minutes(real), TARGET_MINUTES.get(age, 0), minutes(game), round(share * 100),
            round((1 - share) * 100), last.get("people", 0),
            round(last.get("produce", 0) * 100), round(last.get("prestige", 0) * 100),
            round(last.get("finance", 0) * 100)))
    lines.append("")
    lines.append("La banque (fin de l'acte I) est bâtie au bout de %s." % minutes(
        ended.get("real", 0.0)) if ended else "La banque (fin de l'acte I) n'est pas bâtie à "
        "la fin de la partie jouée.")
    return "\n".join(lines)


def minutes(seconds):
    whole = int(round(seconds / 60.0))
    return "%d h %02d" % (whole // 60, whole % 60) if whole >= 60 else "%d min" % whole


def timeline(rows):
    lines = ["| Tick | Âge | Temps réel | Mains occupées (cumul) | Habitants | Pièces | Fortune | "
             "Bois / pierre / planches / poisson / outils / pain | "
             "Mine d'argent, bras / monnaie, bras / argent |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for row in rows:
        busy, idle = row.get("busy", 0.0), row.get("idle", 0.0)
        share = busy / (busy + idle) if busy + idle else 0.0
        stock = " / ".join("%d" % row.get(kind, 0)
                           for kind in ("wood", "stone", "plank", "fish", "tools", "bread"))
        silver = "%d, %d / %d, %d / %d" % tuple(
            row.get(key, 0) for key in ("silver_mine", "silver_hands", "mint", "mint_hands",
                                        "silver"))
        lines.append("| %d | %d | %s | %d %% | %d | %d | %d | %s | %s |" % (
            row["tick"], row.get("age", 0), minutes(row.get("real", 0.0)), round(share * 100),
            row.get("people", 0), row.get("coin", 0), row.get("fortune", 0), stock, silver))
    return "\n".join(lines)


def read_json(path):
    with open(path, encoding="utf-8") as source:
        text = source.read()
    if text.startswith("//"):
        text = text.split("\n", 1)[1]
    return json.loads(text)


def write_json(path, data):
    with open(path, "w", encoding="utf-8", newline="\n") as out:
        json.dump(data, out, indent=1, ensure_ascii=False)


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--gerun", default=os.path.join(ROOT, "build", "release", "runner",
                                                        "gerun"))
    parser.add_argument("--ticks", type=int, default=60 * 60 * 60 * 8)
    parser.add_argument("--from", dest="start", type=int, default=0)
    parser.add_argument("--every", type=int, default=300, help="seconds of play between checks")
    parser.add_argument("--report", default=None)
    args = parser.parse_args(argv)
    game_dir = os.path.join(ROOT, "build", "ilot_gris_robot")
    if os.path.exists(game_dir):
        shutil.rmtree(game_dir)
    shutil.copytree(GAME, game_dir, ignore=shutil.ignore_patterns("tools", "models"))
    start_scene = "age_%d" % args.start
    manifest, manifest_path = add_robot(game_dir, start_scene)
    write_scenario(game_dir, manifest, manifest_path, start_scene, args.ticks,
                   args.every * 60)
    rows = rows_of(run(args.gerun, game_dir))
    text = "## Durée des âges\n\n%s\n\n## Déroulé\n\n%s\n" % (report(rows, args.start),
                                                             timeline(rows))
    print(text)
    if args.report:
        with open(args.report, "w", encoding="utf-8", newline="\n") as out:
            out.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
