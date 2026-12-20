"""The sounds of prisme: glass, and slow chords behind it (see tools/gamekit/sounds.py)."""
import os

from gamekit import sounds
from gamekit.sounds import add, echo, hiss, tone

NAMES = ("ui_move", "ui_click", "ui_accept", "ui_back", "ui_deny", "turn", "slide", "crystal",
         "hint", "star", "success", "whole", "dawn", "ember", "deep")


def make(folder, again):
    """Writes every sound, unless they are all there."""
    if not again and all(os.path.exists(os.path.join(folder, f"{n}.wav")) for n in NAMES):
        return
    bank = sounds.Bank(folder, seed=11, key="E", scale="lydian", timbre="glass")
    bank.interface()
    # A mirror clicks from notch to notch; a rail runs.
    click = tone(bank.pitch(0, 1), 0.05, "wood", 0.001, 7)
    add(click, tone(bank.pitch(4, 1), 0.09, "soft", 0.002, 6), 0.012, 0.35)
    bank.write("turn", click, 0.42)
    run = hiss(bank.chance("slide"), 0.2, 900, 1900, 0.5, 0.03, 4)
    bank.write("slide", add(run, tone(bank.pitch(0, 1), 0.06, "wood", 0.001, 7), 0.17, 0.9), 0.4)
    # A crystal sings; each of a level has its own pitch (scenes.NOTES).
    note = tone(bank.pitch(0, 0), 1.5, "glass", 0.006, 5)
    add(note, tone(bank.pitch(0, 1), 1.2, "soft", 0.02, 4), 0.02, 0.5)
    bank.write("crystal", echo(note, 0.16, 0.35, 4), 0.5)
    bank.pickup("hint", 2)
    bank.pickup("star", 4)
    bank.success("success", (0, 2, 4, 6, 7))
    whole = []
    for index, degree in enumerate((0, 4, 7, 9, 11, 14)):
        add(whole, tone(bank.pitch(degree, -1), 4.0, "warm", 0.5, 3), 0.09 * index, 0.6)
        add(whole, tone(bank.pitch(degree), 2.5, "glass", 0.01, 4), 0.14 * index, 0.5)
    bank.write("whole", echo(whole, 0.22, 0.4, 4), 0.75)
    bank.ambience("dawn", seconds=24, chords=((0, 2, 4), (4, 6, 8), (3, 5, 7), (1, 3, 5)),
                  air=0.08, air_pitch=900, bells=0.5)
    warm = sounds.Bank(folder, seed=12, key="A", scale="dorian", timbre="glass")
    warm.ambience("ember", seconds=24, chords=((0, 2, 4), (3, 5, 7), (5, 7, 9), (4, 6, 8)),
                  air=0.14, air_pitch=420, bells=0.4)
    low = sounds.Bank(folder, seed=13, key="C#", scale="minor", timbre="glass")
    low.ambience("deep", seconds=24, chords=((0, 2, 4), (5, 7, 9), (2, 4, 6), (4, 6, 8)),
                 air=0.12, air_pitch=250, bells=0.45)
