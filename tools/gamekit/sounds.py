"""Sounds made by the program: short effects, and layers of ambience that loop without a click.
Standard library only; the same numbers always give the same sounds.

    bank = sounds.Bank("games/my_game/sounds", seed=7, key="D", scale="minor", timbre="glass")
    bank.effects()                       # ui_move, ui_accept, ..., explosion, success, whoosh
    bank.ambience("music_calm", seconds=32, bells=0.5)

A game sounds like itself by its key, its scale, its timbre and its seed. Every effect is also a
method that takes its own numbers (bank.hit("stone", weight=1.5)).
"""
import array
import math
import os
import random
import sys
import wave

RATE = 44100
NOTES = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9,
         "A#": 10, "B": 11}
SCALES = {"major": (0, 2, 4, 5, 7, 9, 11), "minor": (0, 2, 3, 5, 7, 8, 10),
          "dorian": (0, 2, 3, 5, 7, 9, 10), "lydian": (0, 2, 4, 6, 7, 9, 11),
          "phrygian": (0, 1, 3, 5, 7, 8, 10), "pentatonic": (0, 2, 4, 7, 9),
          "dark": (0, 3, 5, 6, 7, 10), "whole": (0, 2, 4, 6, 8, 10)}
# What a note is made of: (times its pitch, how loud, how much faster it dies).
TIMBRES = {
    "soft": ((1, 1, 1), (2, 0.28, 1.6), (3, 0.08, 2.5)),
    "glass": ((1, 1, 1), (2.76, 0.4, 1.8), (5.4, 0.18, 3), (8.93, 0.07, 5)),
    "wood": ((1, 1, 1), (3.93, 0.35, 4), (9.2, 0.12, 8)),
    "metal": ((1, 0.8, 1), (1.41, 0.5, 1.2), (2.09, 0.45, 1.5), (3.35, 0.3, 2), (5.1, 0.2, 3)),
    "chip": ((1, 1, 1), (3, 0.33, 1), (5, 0.2, 1), (7, 0.14, 1), (9, 0.11, 1)),
    "warm": ((1, 1, 1), (2, 0.45, 1.2), (3, 0.25, 1.5), (4, 0.14, 1.9), (5, 0.08, 2.4)),
}
TAU = 2 * math.pi


def add(onto, what, at=0.0, gain=1.0, rate=RATE):
    """Mixes a sound into another one, at seconds after its start; the first grows if it must."""
    start = int(at * rate)
    onto.extend([0.0] * (start + len(what) - len(onto)))
    for i, value in enumerate(what, start):
        onto[i] += value * gain
    return onto


def soft_end(made, rate=RATE, seconds=0.008):
    last = min(int(seconds * rate), len(made))
    for i in range(last):
        made[-1 - i] *= i / last
    return made


def tone(pitch, seconds, timbre="soft", attack=0.004, decay=5.0, glide=1.0, rate=RATE):
    """A note that dies away: decay is how fast, glide what its pitch is multiplied by at its
    end (below 1 it falls, above 1 it rises)."""
    count = int(seconds * rate)
    made = [0.0] * count
    bend = math.log(glide) / count if glide != 1.0 else 0.0
    for times, loud, faster in TIMBRES[timbre]:
        if pitch * times * max(glide, 1.0) > rate * 0.45:
            continue
        step, fall = TAU * pitch * times / rate, -decay * faster / count
        for i in range(count):
            turned = step * i if bend == 0.0 else step * (math.exp(bend * i) - 1) / bend
            made[i] += math.sin(turned) * loud * math.exp(fall * i)
    rise = max(int(attack * rate), 1)
    for i in range(min(rise, count)):
        made[i] *= i / rise
    return soft_end(made, rate)


def hiss(rng, seconds, low, high=None, width=0.7, attack=0.004, decay=5.0, rate=RATE):
    """Noise around a pitch that goes from low to high: a breath, a blow, the body of an
    explosion. width goes from 0.1 (a whistle) to 1.9 (nearly everything)."""
    count = int(seconds * rate)
    high = high or low
    rise = max(int(attack * rate), 1)
    made, held, band = [], 0.0, 0.0
    for i in range(count):
        t = i / count
        turn = 2 * math.sin(math.pi * min(low * (high / low) ** t, rate / 7) / rate)
        held += turn * band
        band += turn * (rng.uniform(-1, 1) - held - min(width, 1.9) * band)
        made.append(band * min(i / rise, 1.0) * math.exp(-decay * t))
    return soft_end(made, rate)


def echo(made, seconds=0.12, back=0.35, times=4, rate=RATE):
    """A room around a sound."""
    dry = list(made)
    for n in range(1, times + 1):
        add(made, dry, seconds * n * (1 + 0.07 * n), back ** n, rate)
    return made


def level(made, peak=0.8):
    """The sound as loud as peak at its loudest."""
    most = max((abs(value) for value in made), default=0.0)
    return [value * peak / most for value in made] if most > 0 else made


def save(path, made, rate=RATE):
    """Writes a .wav of 16 bits, one channel."""
    data = array.array("h", (int(max(-1.0, min(1.0, value)) * 32767) for value in made))
    if sys.byteorder == "big":
        data.byteswap()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with wave.open(path, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(data.tobytes())


class Bank:
    """The sounds of one game, written in its sounds/ folder; names lists them."""

    def __init__(self, directory, seed=1, key="A", scale="minor", timbre="soft", octave=4):
        self.directory, self.seed, self.timbre = directory, seed, timbre
        self.scale = SCALES[scale]
        self.root = 440.0 * 2 ** ((NOTES[key] - 9) / 12 + octave - 4)
        self.names = []

    def pitch(self, degree, octave=0):
        """A note of the scale: degree 0 is the key, 2 the third, 7 (of seven) the octave."""
        turns, at = divmod(int(degree), len(self.scale))
        return self.root * 2 ** (turns + octave + self.scale[at] / 12)

    def chance(self, name):
        """The random numbers of one sound: adding a sound never changes the others."""
        return random.Random(f"{self.seed}/{name}")

    def write(self, name, made, peak=0.8, rate=RATE):
        """Keeps a sound as name.wav (one made here, or one of the game's own)."""
        save(os.path.join(self.directory, name + ".wav"), level(made, peak), rate)
        if name not in self.names:
            self.names.append(name)
        return name

    # --- the interface

    def move(self, name="ui_move"):
        return self.write(name, tone(self.pitch(4), 0.07, self.timbre, 0.002, 6), 0.3)

    def click(self, name="ui_click"):
        made = tone(self.pitch(0, 1), 0.05, "wood", 0.001, 7)
        return self.write(name, add(made, hiss(self.chance(name), 0.02, 4000), 0, 0.3), 0.4)

    def accept(self, name="ui_accept"):
        made = tone(self.pitch(0), 0.22, self.timbre, 0.003, 5)
        return self.write(name, echo(add(made, tone(self.pitch(4), 0.3, self.timbre), 0.07)), 0.5)

    def back(self, name="ui_back"):
        made = tone(self.pitch(4), 0.18, self.timbre, 0.003, 5)
        return self.write(name, add(made, tone(self.pitch(0), 0.25, self.timbre), 0.07, 0.9), 0.4)

    def deny(self, name="ui_deny"):
        low = self.pitch(0, -1)
        made = tone(low, 0.16, "warm", 0.004, 3)
        add(made, tone(low * 1.06, 0.16, "warm", 0.004, 3))  # the two rub against each other
        return self.write(name, add(list(made), made, 0.12, 0.8), 0.45)

    # --- the game

    def pickup(self, name="pickup", step=0):
        """Something gathered. Give several of them rising steps (0, 1, 2...)."""
        made = tone(self.pitch(step, 1), 0.12, self.timbre, 0.002, 4)
        add(made, tone(self.pitch(step + 4, 1), 0.35, self.timbre, 0.002, 6), 0.06)
        return self.write(name, echo(made, 0.09, 0.3, 3), 0.55)

    def hit(self, name="hit", weight=1.0, seconds=0.25):
        """A blow: weight 0.5 is light and high, 2 heavy and low."""
        made = tone(170 / weight, seconds, "soft", 0.001, 7, 0.45)
        blow = hiss(self.chance(name), seconds * 0.6, 1800 / weight, 500 / weight, 1.2, 0.001, 8)
        return self.write(name, add(made, blow, 0, 0.9), 0.75)

    def explosion(self, name="explosion", seconds=1.4, weight=1.0):
        rng = self.chance(name)
        made = hiss(rng, seconds, 900 / weight, 60 / weight, 1.5, 0.002, 5)
        add(made, tone(70 / weight, seconds * 0.7, "soft", 0.002, 5, 0.4), 0, 1.1)
        for _ in range(7):  # the debris
            add(made, hiss(rng, 0.08, rng.uniform(600, 2600), None, 0.6, 0.001, 6),
                rng.uniform(0.08, seconds * 0.6), rng.uniform(0.1, 0.3))
        return self.write(name, [math.tanh(1.6 * v) for v in level(made, 1.0)], 0.85)

    def success(self, name="success", steps=(0, 2, 4, 7)):
        made, last = [], len(steps) - 1
        for i, step in enumerate(steps):
            add(made, tone(self.pitch(step), 1.2 if i == last else 0.4, self.timbre, 0.004,
                           5 if i == last else 4), 0.11 * i)
        add(made, tone(self.pitch(steps[0], -1), 1.2, "warm", 0.03, 4), 0.11 * last, 0.4)
        return self.write(name, echo(made, 0.14, 0.35, 4), 0.65)

    def failure(self, name="failure", steps=(4, 2, 1, 0)):
        made, last = [], len(steps) - 1
        for i, step in enumerate(steps):
            add(made, tone(self.pitch(step, -1), 1.1 if i == last else 0.4, "warm", 0.01, 4,
                           0.94 if i == last else 1.0), 0.19 * i)
        return self.write(name, echo(made, 0.17, 0.3, 3), 0.6)

    def whoosh(self, name="whoosh", seconds=0.45, low=300, high=2400):
        """A breath that passes: a jump, a dash, a screen that slides."""
        rng = self.chance(name)
        out = hiss(rng, seconds / 2, low, high, 0.5, seconds * 0.4, 0.1)
        add(out, hiss(rng, seconds / 2, high, low, 0.5, 0.004, 3), seconds * 0.42)
        return self.write(name, out, 0.5)

    def interface(self):
        """The sounds the menus of the kit play."""
        for make in (self.move, self.click, self.accept, self.back, self.deny):
            make()
        return list(self.names)

    def effects(self):
        """Every effect with its usual numbers. Returns their names."""
        self.interface()
        for make in (self.pickup, self.hit, self.explosion, self.success, self.failure,
                     self.whoosh):
            make()
        return list(self.names)

    # --- what is touched outdoors

    def chop(self, name="chop", weight=1.0):
        """A blade that bites into wood: a dry knock, its splinters."""
        rng = self.chance(name)
        made = tone(rng.uniform(190, 230) / weight, 0.16, "wood", 0.001, 7, 0.8)
        add(made, hiss(rng, 0.05, 3200, 900, 1.4, 0.001, 6), 0, 1.6)
        for _ in range(4):
            add(made, hiss(rng, 0.03, rng.uniform(1500, 4000), None, 0.8, 0.001, 6),
                rng.uniform(0.04, 0.2), rng.uniform(0.1, 0.3))
        return self.write(name, echo(made, 0.05, 0.18, 3), 0.8)

    def step(self, name="step", ground=1.0):
        """A foot on loose ground: ground 1 is sand, 0.6 earth, 2 gravel."""
        rng = self.chance(name)
        made = hiss(rng, 0.17, 700 * ground, 1500 * ground, 1.3, 0.03, 3.5)
        add(made, hiss(rng, 0.13, 1800 * ground, 900 * ground, 1.2, 0.02, 4), 0.09, 0.6)
        return self.write(name, add(made, tone(75, 0.09, "soft", 0.004, 5, 0.6), 0.01, 0.35), 0.45)

    def splash(self, name="splash", weight=1.0):
        """Something falls into water, then its drops."""
        rng = self.chance(name)
        made = hiss(rng, 0.9, 1500 / weight, 420 / weight, 1.5, 0.006, 4.5)
        add(made, tone(130 / weight, 0.3, "soft", 0.004, 5, 0.5), 0, 0.5)
        for _ in range(16):
            drop = rng.uniform(500, 1500)
            add(made, tone(drop, 0.05, "soft", 0.002, 4, 1.6), rng.uniform(0.15, 1.0),
                rng.uniform(0.03, 0.12))
        return self.write(name, made, 0.7)

    # --- places: ambiences without notes, to be heard from where they are (sound3d.Source)

    def surf(self, name="surf", seconds=16, waves=3, rate=22050, peak=0.6):
        """The sea on a beach: waves that swell, break and draw back."""
        count, rng = int(seconds * rate), self.chance(name)
        deep = level(round_hiss(rng, count, 260, rate), 1)
        foam = level(round_band(rng, count, 2200, rate), 1)
        made = []
        lag = [rng.uniform(-0.09, 0.09) for _ in range(waves)]
        for i in range(count):
            t = i / count * waves
            at = (t + lag[int(t)] * math.sin(math.pi * (t % 1)) ** 2) % 1
            swell = (at / 0.35) ** 2 if at < 0.35 else math.exp(-(at - 0.35) * 4.2)
            wash = max(0.0, (at - 0.22) / 0.16) if at < 0.38 else math.exp(-(at - 0.38) * 3.4)
            made.append(deep[i] * (0.25 + 0.75 * swell) + foam[i] * (0.05 + 0.5 * min(wash, 1.0)))
        # (What is left of the last wave at the end melts into the first one.)
        return self.write(name, round_ends(made, int(0.6 * rate)), peak, rate)

    def fire(self, name="fire", seconds=9, crackles=9.0, rate=22050, peak=0.6):
        """A fire: its breath, and wood that crackles so many times a second."""
        count, rng = int(seconds * rate), self.chance(name)
        made = [value * (0.75 + 0.25 * math.sin(TAU * 5 * i / count) * math.sin(TAU * 2 * i / count))
                for i, value in enumerate(level(round_hiss(rng, count, 170, rate), 0.35))]
        for _ in range(int(crackles * seconds)):
            loud = rng.uniform(0.04, 0.3) if rng.random() < 0.85 else rng.uniform(0.5, 1.0)
            snap = hiss(rng, rng.uniform(0.006, 0.03), rng.uniform(1200, 3000), None, 1.2, 0.0004,
                        5, rate)
            onto_round(made, snap, rng.randrange(count), loud * 2)
        return self.write(name, made, peak, rate)

    def leaves(self, name="leaves", seconds=14, gusts=2, rate=22050, peak=0.5):
        """The wind in leaves: gusts that come and go."""
        count, rng = int(seconds * rate), self.chance(name)
        low = level(round_hiss(rng, count, 380, rate), 0.7)
        high = level(round_band(rng, count, 2900, rate), 1)
        made = []
        for i in range(count):
            turn = TAU * i / count
            gust = 0.5 + 0.35 * math.sin(gusts * turn) + 0.15 * math.sin((2 * gusts + 1) * turn + 1)
            shiver = 0.85 + 0.15 * math.sin(41 * turn) * math.sin(17 * turn)
            made.append(low[i] * (0.3 + 0.4 * gust) + high[i] * gust * gust * shiver)
        return self.write(name, made, peak, rate)

    def crickets(self, name="crickets", seconds=12, singers=5, rate=22050, peak=0.35):
        """Insects at night: each sings its own pitch, at its own pace."""
        count, rng = int(seconds * rate), self.chance(name)
        made = [0.0] * count
        for _ in range(singers):
            pitch, loud = rng.uniform(3700, 4700), rng.uniform(0.25, 1.0)
            chirps, first = rng.randint(int(seconds * 0.9), int(seconds * 1.8)), rng.random()
            for n in range(chirps):
                if rng.random() < 0.12:
                    continue
                start = int((n + first) * count / chirps)
                for beat in range(3):
                    pulse = int(0.016 * rate)
                    chirp = [math.sin(TAU * pitch * i / rate) * math.sin(math.pi * i / pulse)
                             for i in range(pulse)]
                    onto_round(made, chirp, start + int(beat * 0.03 * rate), loud * (0.6 + beat * 0.2))
        return self.write(name, made, peak, rate)

    # --- ambiences

    def ambience(self, name="music", seconds=32,
                 chords=((0, 2, 4), (5, 7, 9), (3, 5, 7), (4, 6, 8)), octave=-1, timbre="warm",
                 air=0.15, air_pitch=500, bells=0.4, bell_timbre=None, beat=0.5, rate=22050,
                 peak=0.5):
        """A slow layer that goes round without a click: chords (degrees of the scale) that melt
        into each other, a breath of air, bells here and there on the notes of the chords.

        air is how loud the breath is (0: none) and air_pitch where it sits (200 deep, 2000 a
        wind); bells how many of them a second, on multiples of beat seconds. Everything in it
        comes round a whole number of times in the loop, or goes on from its end to its start."""
        count = int(seconds * rate)
        rng = self.chance(name)
        made = [0.0] * count
        self._chords(made, chords, octave, timbre, rng, rate)
        if air > 0:
            for i, value in enumerate(level(round_hiss(rng, count, air_pitch, rate), air)):
                made[i] += value * (0.7 + 0.3 * math.sin(TAU * 3 * i / count))
        for _ in range(int(bells * seconds)):
            at = int(rng.randrange(int(seconds / beat)) * beat * rate)
            degree = rng.choice(chords[at * len(chords) // count]) + len(self.scale)
            note = tone(self.pitch(degree, octave + 1), min(2.5, seconds / 2),
                        bell_timbre or self.timbre, 0.01, 5, 1.0, rate)
            gain = rng.uniform(0.06, 0.16)
            for n in range(4):  # the bell and its echoes; past the end, back at the start
                start, loud = at + int(n * beat * 0.75 * rate), gain * 0.45 ** n
                for i, value in enumerate(note, start):
                    made[i % count] += value * loud
        return self.write(name, made, peak, rate)

    def _chords(self, made, chords, octave, timbre, rng, rate):
        count = len(made)
        reach = int(count / len(chords))
        alone = len(chords) == 1
        # Each chord swells and fades over twice its time, across its neighbours.
        swell = [1.0] * count if alone else [
            math.cos(math.pi * i / (2 * reach)) ** 2 for i in range(-reach, reach)]
        for index, chord in enumerate(chords):
            first = 0 if alone else int((index + 0.5) * reach) - reach
            for degree in (*chord, chord[0] - len(self.scale)):
                pitch = self.pitch(degree, octave)
                for times, loud, _ in TIMBRES[timbre]:
                    for apart in (-1, 1):  # two voices a little apart: it lives
                        turns = round(pitch * times * count / rate) + apart * rng.randint(1, 4)
                        phase = rng.uniform(0, TAU)
                        if turns > count * 0.45:
                            continue
                        step, gain = TAU * turns / count, 0.06 * loud / len(chord)
                        for i, value in enumerate(swell, first):
                            made[i % count] += math.sin(step * i + phase) * gain * value


def round_hiss(rng, count, pitch, rate):
    """Noise whose end runs into its start: the same noise goes twice through the filter, and
    only the second time is kept."""
    raw = [rng.uniform(-1, 1) for _ in range(count)]
    turn = 2 * math.sin(math.pi * min(pitch, rate / 7) / rate)
    held, band, made = 0.0, 0.0, raw
    for _ in range(2):
        made = []
        for value in raw:
            held += turn * band
            band += turn * (value - held - 1.2 * band)
            made.append(held)
    return made


def round_band(rng, count, pitch, rate):
    """round_hiss with its low part taken away: foam, leaves, rain."""
    high, low = round_hiss(rng, count, pitch, rate), 0.0
    turn = min(TAU * pitch * 0.35 / rate, 0.9)
    for _ in range(2):
        made = []
        for value in high:
            low += turn * (value - low)
            made.append(value - low)
    return made


def onto_round(made, what, at, gain=1.0):
    """Mixes a sound into a loop; what goes past its end comes back at its start."""
    for i, value in enumerate(what, at):
        made[i % len(made)] += value * gain


def round_ends(made, over):
    """A loop from a sound whose ends do not meet: its last samples melt into its first ones, of
    which it is made shorter."""
    kept = made[: len(made) - over]
    for i, value in enumerate(made[len(made) - over:]):
        t = i / over
        kept[i] = kept[i] * math.sqrt(t) + value * math.sqrt(1 - t)
    return kept
