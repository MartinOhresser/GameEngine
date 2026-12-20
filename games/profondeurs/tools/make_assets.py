#!/usr/bin/env python3
"""Writes the game Profondeurs: its pictures, prefabs, scenes, texts, controls and manifest.

    python3 games/profondeurs/tools/make_assets.py            everything
    python3 games/profondeurs/tools/make_assets.py --data     all but the pictures and the sounds
    python3 games/profondeurs/tools/make_assets.py --sounds   the same, and the sounds

balance.py    every number (prices, capacities, how tough the rock is, what the ores are worth),
              and a simulator that plays the whole game: nothing is written while it finds a wall
              or a shortcut in the progression
texts.py      every text, in French and in English
paint.py      the pictures
mine.py       the mine: its layers, what is in them, the rig, the rules of an expedition
front.py      the title, the options, the pause: the common kit (tools/gamekit), as it looks here
noises.py     the sounds and what plays them
camp.py       the scenes around it: the upgrades, the notebook, the results, the end
trials.py     the scenarios, one for each rule, and the small scenes some are played in
parts.py      what the scenes are written with
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "..", "tools")]

import balance  # noqa: E402
import camp  # noqa: E402
import front  # noqa: E402
import mine  # noqa: E402
import noises  # noqa: E402
import paint  # noqa: E402
import trials  # noqa: E402
from parts import GAME, MODULES, lists_of, write  # noqa: E402
from texts import TEXTS  # noqa: E402

CONTROLS = {
    "move_x": {"key:right": 1, "key:d": 1, "key:left": -1, "key:q": -1, "key:a": -1,
               "pad:left_x": 1, "pad:dpad_right": 1, "pad:dpad_left": -1},
    "move_y": {"key:down": 1, "key:s": 1, "key:up": -1, "key:z": -1, "key:w": -1,
               "pad:left_y": 1, "pad:dpad_down": 1, "pad:dpad_up": -1},
    "thrust": {"key:up": 1, "key:z": 1, "key:w": 1, "pad:south": 1, "pad:left_stick_up": 1,
               "pad:dpad_up": 1},
    "drill": {"key:space": 1, "mouse:left": 1, "pad:right_trigger": 1, "pad:west": 1},
    "lamp": {"key:f": 1, "mouse:right": 1, "pad:north": 1},
}


def wrap(sentence, width):
    lines, line = [], ""
    for word in sentence.split():
        if line and len(line) + len(word) + 1 > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return "\n".join([*lines, line])


def texts_of(language):
    return {key: wrap(words[language], 40) if key.startswith("shop.") and key.endswith(".text")
            else words[language] for key, words in TEXTS.items()}


def files(folder):
    """The JSON files of a folder of the game, in order."""
    return sorted(f"{folder}/{name}" for name in os.listdir(os.path.join(GAME, folder))
                  if name.endswith(".json"))


def manifest(scenes, prefabs):
    return {
        "schema_version": 1, "name": "profondeurs", "title": "Profondeurs", "version": "1.0.0",
        "icon": "art/icon_of_the_game.png",
        "description": "Dig a mine that is never the same, carry its ore back up before the fuel "
                       "runs out, and buy a better rig: five layers, five dangers, and what waits "
                       "under them.",
        "modules": MODULES, "simulation": {"tick_rate": 60, "seed": 1},
        "window": {"width": 1280, "height": 720}, "input": "input.json",
        "lists": {**lists_of(scenes, prefabs, CONTROLS), "sound": sorted(
            name[:-4] for name in os.listdir(os.path.join(GAME, "sounds")))},
        "locale": "fr", "strings": ["text/fr.json", "text/en.json"], "atlases": files("art"),
        "prefabs": [f"prefabs/{name}.json" for name in sorted(prefabs)],
        "scenes": [f"scenes/{scene.name}.json" for scene in scenes],
        "scenarios": files("scenarios"), "start_scene": "title",
    }


def main():
    problems = balance.check(*balance.whole_game())
    if problems:
        print("The progression is not right:", *problems, sep="\n  ")
        return 1
    everything = not {"--data", "--sounds"} & set(sys.argv)
    if everything or "--sounds" in sys.argv:
        noises.make()
    if everything:
        paint.everything(os.path.join(GAME, "art"))
    prefabs, scenes = mine.prefabs(), [front.title(), front.opening(), *camp.scenes(), mine.mine(), *trials.benches()]
    for name, components in prefabs.items():
        write(f"prefabs/{name}.json", {"schema_version": 1, "name": name, "components": components})
    for scene in scenes:
        write(f"scenes/{scene.name}.json",
              {"schema_version": 1, "name": scene.name, "entities": scene.entities})
    trials.write_all()
    front.kit.save_art()
    made = front.kit.merge(manifest(scenes, prefabs), [
        *(entity for scene in scenes for entity in scene.entities),
        *({"components": components} for components in prefabs.values())])
    own = {language: texts_of(number) for number, language in enumerate(("fr", "en"))}
    for language, entries in front.kit.texts(own).items():
        write(f"text/{language}.json", {"schema_version": 1, "locale": language, "entries": entries})
    write("input.json", {"schema_version": 1, "bindings": front.kit.bindings(CONTROLS)})
    write("game.json", made)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
