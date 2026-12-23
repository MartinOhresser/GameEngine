"""Sounds made by a script, with numpy: places (water, wind, rain, fire, insects, birds),
gestures (steps, tools, things taken, fishing), boats (oars, hull, cloth) and crafts (stone, earth,
clay, a net, goats), measured and written as small .wav files.

    from soundkit import Bank, gestures, nature
    bank = Bank("games/my_game/sounds", seed=7)
    bank.loop("surf", nature.surf, loud=-26, waves=4)
    bank.takes("step_sand", gestures.step_sand, 5, loud=-30)
    bank.write()
    bank.report()

It knows no game: a game keeps the list of its sounds, with their loudness, in its own tools/.
"""
import multiprocessing
import os
import zlib

import numpy as np

from . import boats, crafts, dsp, gestures, measure, nature, wav
from .dsp import RATE

__all__ = ["Bank", "RATE", "boats", "crafts", "dsp", "gestures", "measure", "nature", "wav"]


_bank = None  # in the processes that make the sounds


def _share(bank):
    global _bank
    _bank = bank


def _make(number):
    name, make, numbers, loud, loops, flat = _bank.asked[number]
    made = make(_bank.chance(name), **numbers)
    if flat and made.ndim == 2:
        made = made.mean(axis=1)
    return (name, *_bank.finished(made, loud, loops))


class Bank:
    """The sounds of a game. Each has its own random numbers, from the seed and its name: to add
    or change one leaves the others as they are."""

    def __init__(self, directory, seed=1, highest=-5.0, cleanest=12.0):
        """highest: no sound goes above that peak (dB); cleanest: a sound under which
        the compression would add a hiss louder than that (dB under it) is written whole. Only
        what is itself a hiss (rain, sand) comes near it, and it hides the other."""
        self.directory, self.seed = directory, seed
        self.highest, self.cleanest = highest, cleanest
        self.asked = []  # what write() is to make
        self.facts = {}  # name: measures

    def chance(self, name):
        return np.random.default_rng([self.seed, zlib.crc32(name.encode())])

    def loop(self, name, make, loud=-26.0, flat=False, **numbers):
        """A sound that goes round, as loud as that all along. flat: on one channel, for what
        comes from one spot of the world."""
        self.asked.append((name, make, numbers, loud, True, flat))

    def one(self, name, make, loud=-22.0, flat=False, **numbers):
        """A sound that is heard once, as loud as that at its loudest."""
        self.asked.append((name, make, numbers, loud, False, flat))

    def takes(self, name, make, many, loud=-22.0, **numbers):
        """The same sound many times over, never twice the same: name_1, name_2..."""
        for n in range(1, many + 1):
            self.one(f"{name}_{n}", make, loud, **numbers)

    def write(self, processes=4, only=()):
        """Makes the sounds asked for, and writes them; only those whose names start with one of
        only, when there are some."""
        if only:
            self.asked = [job for job in self.asked if job[0].startswith(tuple(only))]
        os.makedirs(self.directory, exist_ok=True)
        with multiprocessing.get_context("fork").Pool(processes, _share, (self,)) as pool:
            for name, data, fact in pool.imap(_make, range(len(self.asked))):
                self.facts[name] = fact
                with open(os.path.join(self.directory, name + ".wav"), "wb") as out:
                    out.write(data)
        self.asked = []

    def finished(self, made, loud, loops=False):
        """A sound at its loudness (LUFS): the bytes of its file, and its measures."""
        made = dsp.shaped(made, dsp.high_pass(35))
        if not loops:
            made = dsp.trimmed(made)
        made = made * 10 ** ((loud - measure.loudness(made, loops)) / 20)
        over = max(measure.peak(made) - self.highest, 0.0)
        if over > 0:  # its few highest points are rounded, not cut
            top = 10 ** (self.highest / 20)
            knee, size = top * 0.6, np.abs(made)
            made = np.where(size > knee, np.sign(made) * (
                knee + (top - knee) * np.tanh((size - knee) / (top - knee))), made)
        data = wav.adpcm(made)
        added = measure.noise_of(made, wav.read(data))
        small = added >= self.cleanest
        if not small:
            data = wav.pcm(made)
        kept = wav.read(data)
        octaves, centre = measure.spectrum(kept)
        return data, {
            "seconds": len(kept) / RATE, "channels": kept.shape[1], "loops": loops,
            "loudness": measure.loudness(kept, loops), "peak": measure.peak(kept),
            "centre": centre, "octaves": octaves, "bytes": len(data), "small": small,
            "added": added, "over": over, "steady": measure.steadiness(kept) if loops else None,
            "seam": measure.seam(kept) if loops else None}

    def report(self):
        print(f"{'sound':<18}{'s':>6}{'ch':>3}{'LUFS':>7}{'peak':>7}{'Hz':>7}{'KB':>6}"
              f"{'added':>7}{'over':>6}{'seam':>6}{'moves':>7}")
        for name, fact in self.facts.items():
            seam = "" if fact["seam"] is None else f"{fact['seam']:.2f}"
            moves = "" if fact["steady"] is None else f"{fact['steady']:.0f}"
            print(f"{name:<18}{fact['seconds']:>6.2f}{fact['channels']:>3}{fact['loudness']:>7.1f}"
                  f"{fact['peak']:>7.1f}{fact['centre']:>7.0f}{fact['bytes'] / 1024:>6.0f}"
                  f"{fact['added'] if fact['small'] else 99:>7.0f}{fact['over']:>6.1f}{seam:>6}{moves:>7}")
        total = sum(fact["bytes"] for fact in self.facts.values())
        print(f"{len(self.facts)} sounds, {total / 1024 / 1024:.2f} MB")
