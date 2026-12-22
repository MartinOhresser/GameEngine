"""A page to hear the sounds of a game, one by one and together, in any browser and without a
server: it holds the very files of the game. And its scenes, mixed as .wav files.

A scene is a list of (sound, volume, when): when is None for a loop, else the seconds at which it
plays; a sound with takes (axe_1, axe_2...) is named without its number, and they take turns.
"""
import base64
import html
import json
import os

import numpy as np

from . import measure, wav
from .dsp import RATE, length


def takes_of(names, name):
    many = sorted((n for n in names if n.rpartition("_")[0] == name and
                   n.rpartition("_")[2].isdigit()), key=lambda n: int(n.rpartition("_")[2]))
    return many or [name]


def mixed(sounds, scene, lasts=24.0):
    """What the scene gives, on two channels. sounds: name -> samples."""
    count = length(lasts)
    made = np.zeros((count, 2))
    for name, volume, when in scene:
        takes = takes_of(sounds, name)
        if when is None:
            sound = sounds[takes[0]]
            made += np.resize(sound, (count, sound.shape[1])) * volume
            continue
        for n, at in enumerate(when):
            sound = sounds[takes[n % len(takes)]] * volume
            first = length(at)
            sound = sound[:max(count - first, 0)]
            made[first:first + len(sound)] += sound
    ends = np.minimum(np.minimum(np.arange(count), np.arange(count)[::-1]) / length(0.4), 1)
    return made * ends[:, None]


def write(directory, out, title, groups, scenes):
    """groups: name -> [(sound, what it is)]; scenes: name -> scene. Returns what each scene
    measures: (peak, loudness)."""
    os.makedirs(out, exist_ok=True)
    names = sorted(f[:-4] for f in os.listdir(directory) if f.endswith(".wav"))
    data = {}
    for name in names:
        with open(os.path.join(directory, name + ".wav"), "rb") as file:
            data[name] = file.read()
    sounds = {name: wav.read(raw) for name, raw in data.items()}
    facts = {}
    for number, (name, scene) in enumerate(scenes.items(), 1):
        made = mixed(sounds, scene)
        facts[name] = (measure.peak(made), measure.loudness(made, True))
        with open(os.path.join(out, f"scene-{number}.wav"), "wb") as file:
            file.write(wav.pcm(made))
    loops = {part for scene in scenes.values() for part, _, when in scene if when is None}
    rows = []
    for group, items in groups.items():
        rows.append(f"<h2>{html.escape(group)}</h2><div class=group>")
        for name, what in items:
            kind = "loop" if name in loops or takes_of(names, name) == [name] and name in data and \
                len(sounds[name]) > 6.5 * RATE else "once"
            rows.append(
                f"<div class=item data-name={name} data-kind={kind}><button class=play>"
                f"{html.escape(what)}</button><button class=mark title='À refaire'>à refaire"
                f"</button></div>")
        rows.append("</div>")
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "listen.html"),
              encoding="utf8") as file:
        page = file.read()
    fill = {
        "TITLE": html.escape(title), "ROWS": "\n".join(rows),
        "SCENES": json.dumps({k: [[n, v, w] for n, v, w in s] for k, s in scenes.items()},
                             ensure_ascii=False),
        "DATA": json.dumps({k: base64.b64encode(v).decode() for k, v in data.items()})}
    for key, value in fill.items():
        page = page.replace("{{" + key + "}}", value)
    with open(os.path.join(out, "index.html"), "w", encoding="utf8", newline="\n") as file:
        file.write(page)
    return facts
