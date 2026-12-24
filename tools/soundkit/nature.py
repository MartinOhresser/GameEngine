"""The sounds of places: water, wind, leaves, rain, fire, insects and birds.

Those that take a duration are loops on two channels. The others are single calls or blows.
"""
import numpy as np

from .dsp import (RATE, TAU, around, band, bubbles, bump, curve, drift, grains, high_pass, inside,
                  length, low_pass, noise, onto, place, ring, round_bump, seconds, shaped, shower,
                  surroundings, thump, voice)
from .wav import whole


def loop_length(time):
    return whole(length(time))


# --- water

def surf(rng, time=24, waves=4, size=1.0, foam=1.0, calm=0.0):
    """The sea that breaks on a beach, heard from the sand: each wave comes, falls, runs up in
    foam and draws back. size: how heavy the waves are; foam: how much they hiss; calm: 0 they
    crash, 1 they only slide up the sand and back (give them time too: 12 seconds each)."""
    count = loop_length(time)
    made = noise(rng, count, band(45, 220), 2) * (0.05 * (1 - 0.8 * calm) * drift(rng, count, 0.4, 0.5, 1))[:, None]
    apart = count / RATE / waves
    # Each band of the noise swells at its own moment: the deep ones as the wave comes, the high
    # ones once it is foam, and they die from the top.
    bands = [(90, 0.28), (180, 0.36), (360, 0.48), (700, 0.58), (1400, 0.54), (2800, 0.40),
             (5600, 0.27), (10500, 0.12)]
    starts = [(n + 0.35 + rng.uniform(-0.13, 0.13)) * apart for n in range(waves)]
    strong = [rng.uniform(0.6, 1.0) * size for _ in range(waves)]
    sides = [rng.uniform(-0.6, 0.6) for _ in range(waves)]
    fizz = np.zeros(count)
    for n, (pitch, loud) in enumerate(bands):
        sound = noise(rng, count, around(pitch / size ** 0.3, 0.55), 2)
        level = np.zeros((count, 2))
        for start, strength, side in zip(starts, strong, sides):
            high = n / (len(bands) - 1)
            at = start + 0.55 * high * apart / 6
            rise = apart * (0.30 - 0.18 * high * (1 - 0.6 * calm))
            fall = apart * (0.15 - 0.02 * high) * (0.7 + 0.5 * strength) * (1 + 0.3 * calm)
            power = strength ** (1 + high)
            for ear, turn in ((0, 1), (1, -1)):
                # The wave breaks from one side to the other.
                level[:, ear] += power * (1 + 0.35 * side * turn) * round_bump(
                    count, at + 0.35 * side * turn, rise, fall)
        gain = loud * (foam if pitch > 2000 else 1)
        gain *= 1 - calm * (0.7 if pitch < 300 else 0.25 if pitch < 600 else 0.35 if pitch > 2000 else 0)
        level = level ** (1 - 0.3 * calm)  # a calm sea never quite falls silent
        made += sound * level * gain * (0.8 + 0.2 * drift(rng, count, 5 - 3.5 * calm))[:, None]
    for start, strength in zip(starts, strong):
        fizz += (1 - 0.6 * calm) * strength * round_bump(count, start + apart * 0.18, apart * 0.12, apart * 0.22)
    dots, drops = grains(rng, 2500, 9000, 0.0005, 0.002), bubbles(rng, 700, 3000)
    for ear in (0, 1):
        made[:, ear] += 0.10 * foam * shower(rng, count, dots, 900 * fizz)
        made[:, ear] += 0.035 * shower(rng, count, drops, 120 * fizz, 0.6)
    return made


def sea_far(rng, time=30):
    """The sea from inland, or a reef at the horizon: a roar without a shape."""
    count = loop_length(time)
    level = drift(rng, count, 0.07, 0.35, 1.0)
    made = noise(rng, count, band(60, 420, 1), 2) * level[:, None]
    hiss = drift(rng, count, 0.07, 0.0, 1.0) ** 2
    return made + noise(rng, count, band(500, 1800, 1), 2) * (0.16 * hiss)[:, None]


def lapping(rng, time=18, laps=11):
    """Calm water against sand, a post or a hull: small laps and their bubbles."""
    count = loop_length(time)
    made = noise(rng, count, band(120, 700), 2) * (0.05 * drift(rng, count, 0.5, 0.4, 1))[:, None]
    small = bubbles(rng, 260, 1300)
    for n in range(laps):
        at = (n + rng.uniform(0.1, 0.9)) * count / RATE / laps
        loud, side = rng.uniform(0.35, 1.0), rng.uniform(-0.7, 0.7)
        level = round_bump(count, at, rng.uniform(0.15, 0.4), rng.uniform(0.18, 0.4)) * loud
        wash = noise(rng, count, band(350, rng.uniform(1300, 2600))) * level * 0.22
        drops = 0.20 * shower(rng, count, small, 26 * np.roll(level, length(0.12)), 0.7)
        made += place(wash + drops, side)
    return made


# --- air

def wind(rng, time=26, howl=0.25):
    """The wind in the open: gusts, and what it makes sing (howl)."""
    count = loop_length(time)
    gust = drift(rng, count, 0.22, 0.15, 1.0)
    made = np.zeros((count, 2))
    for pitch, loud, late in ((110, 0.8, 0), (260, 0.8, 0.1), (560, 0.5, 0.25), (1200, 0.25, 0.4),
                              (2600, 0.10, 0.5)):
        for ear in (0, 1):
            level = np.roll(gust, length(late + 0.2 * ear)) ** (1 + pitch / 900)
            level = level * drift(rng, count, 2.0, 0.6, 1)
            made[:, ear] += noise(rng, count, around(pitch, 0.6)) * level * loud
    for pitch in (430, 610):
        level = gust ** 3 * drift(rng, count, 0.3)
        made += place(noise(rng, count, around(pitch, 0.05)) * level * howl, rng.uniform(-0.6, 0.6))
    return made


def leaves(rng, time=22, dry=0.4):
    """The wind in trees. dry 0 is a soft foliage, 1 the rattle of palms."""
    count = loop_length(time)
    gust = drift(rng, count, 0.25, 0.12, 1.0)
    made = np.zeros((count, 2))
    ticks = grains(rng, 1500, 6500, 0.001, 0.005)
    for ear in (0, 1):
        near = np.roll(gust, length(0.35 * ear)) * drift(rng, count, 1.5, 0.65, 1)
        shiver = drift(rng, count, 9, 0.55, 1)
        made[:, ear] += noise(rng, count, band(280, 900, 1)) * near * 0.22
        made[:, ear] += noise(rng, count, band(1300, 5200, 1)) * near ** 1.7 * shiver * 0.62
        made[:, ear] += shower(rng, count, ticks, 260 * dry * near ** 2 + 2, 0.5) * 0.28 * dry
    return made


def rain(rng, time=20, heavy=0.6):
    """Rain on sand and leaves: heavy 0.2 is a drizzle, 1 a downpour."""
    count = loop_length(time)
    slow = drift(rng, count, 0.2, 0.75, 1.0)
    made = noise(rng, count, band(500, 7500, 1), 2) * (0.30 * heavy * slow)[:, None]
    made += noise(rng, count, band(120, 500), 2) * (0.12 * heavy * heavy * slow)[:, None]
    fine, fat = grains(rng, 2500, 8500, 0.0005, 0.002), grains(rng, 700, 2600, 0.002, 0.006)
    for ear in (0, 1):
        made[:, ear] += 0.13 * shower(rng, count, fine, 1400 * heavy * slow, 0.7)
        made[:, ear] += 0.11 * shower(rng, count, fat, 90 * heavy * slow, 0.8)
    return made


def thunder(rng, time=6.0, near=0.5):
    """A clap (near) or a long roll (far)."""
    count = length(time)
    made = np.zeros(count)
    blows = [(0.05, 1.0)] + [(rng.uniform(0.2, time * 0.5), rng.uniform(0.3, 0.8))
                             for _ in range(7)]
    for at, loud in blows:
        rise, fall = 0.02 + 0.15 * (1 - near), rng.uniform(0.35, 1.1)
        made += noise(rng, count, band(28, 160 + 500 * near, 1)) * bump(count, at, rise, fall) * loud
    tear = noise(rng, count, band(500, 5000, 1)) * bump(count, 0.06, 0.02, 0.18)
    made += tear * near * near * drift(rng, count, 30, 0.1, 1)
    made *= curve(((0, 1), (time * 0.55, 0.8), (time, 0)), count)
    return inside(made, surroundings(rng, length(2.5), 2.5, 900), 0.5)


# --- fire

def fire(rng, time=16, size=1.0):
    """A fire that burns: its breath, its flames that flap, wood that cracks. size 0.5 is embers,
    2 a bonfire."""
    count = loop_length(time)
    flap = drift(rng, count, 3.5, 0.45, 1.0) * drift(rng, count, 0.4, 0.7, 1.0)
    made = noise(rng, count, band(70, 260 * size ** 0.5), 2) * (0.12 * size * flap)[:, None]
    made += noise(rng, count, band(350, 1500, 1), 2) * (0.085 * size * flap ** 2)[:, None]
    made += noise(rng, count, band(3000, 9000, 1), 2) * (0.018 * drift(rng, count, 0.6))[:, None]
    busy = drift(rng, count, 0.7, 0.15, 1.0) ** 2
    dust, snaps = grains(rng, 1800, 9000, 0.0003, 0.0012), grains(rng, 700, 3800, 0.0008, 0.004)
    pops = [ring(length(0.05), [(p, 0.009, 1), (p * 2.3, 0.005, 0.7)], 0.0003)
            for p in rng.uniform(280, 900, 8)]
    for kernels, many, loud, heavy in ((dust, 38, 0.10, 0.9), (snaps, 7, 0.28, 0.8),
                                       (pops, 1.1, 0.40, 0.4)):
        for _ in range(4):  # from four places of the hearth
            made += place(shower(rng, count, kernels, many * busy * size ** 0.8 / 4,
                                 heavy / size ** 0.5) * loud,
                          rng.uniform(-0.5, 0.5))
    return made


# --- insects

def crickets(rng, time=20, near=3, far=9):
    """A night of insects: a few near ones, each with its own pitch, pace and place, over the
    shimmer of all the others."""
    count = loop_length(time)
    made = np.zeros((count, 2))
    t = seconds(count)
    for n in range(near + far):
        close = n < near
        pitch, side = rng.uniform(3300, 4900), rng.uniform(-0.9, 0.9)
        beats, pace = int(rng.integers(3, 6)), rng.uniform(24, 34)
        chirps = max(int(round(rng.uniform(1.1, 2.3) * count / RATE)), 1)
        late = (np.arange(chirps) + rng.uniform(-0.05, 0.05, chirps) + rng.random()) / chirps
        train = np.zeros(count)
        rest = drift(rng, count, 0.15) > (0.25 if close else 0.1)  # it stops, and starts again
        for at in late * count / RATE:
            for beat in range(beats):
                spot = int((at + beat / pace) * RATE) % count
                train[spot] += rest[int(at * RATE) % count] * (0.55 + 0.45 * beat / beats)
        pulse = np.sin(np.pi * np.linspace(0, 1, length(0.62 / pace))) ** 1.5
        level = np.fft.irfft(np.fft.rfft(train) * np.fft.rfft(pulse, count), count)
        turns = round(pitch * count / RATE)
        song = np.sin(TAU * turns * np.arange(count) / count + 0.4 * np.sin(TAU * 60 * t)) * level
        song += 0.12 * np.sin(2 * TAU * turns * np.arange(count) / count) * level
        made += place(song, side) * (rng.uniform(0.35, 0.6) if close else rng.uniform(0.04, 0.14))
    trill = 0.5 + 0.5 * np.sin(TAU * round(38 * count / RATE) * np.arange(count) / count)
    made += noise(rng, count, around(4300, 0.08), 2) * (
        0.05 * trill * drift(rng, count, 0.2, 0.5, 1))[:, None]
    return inside(made, surroundings(rng, length(0.5), 0.4, 6000), 0.25)


# --- birds

def _syllable(points, lasts, partials=(1, 0.10, 0.03), attack=0.25):
    """A note of a bird: its pitch goes through points (share of its time, kHz)."""
    count = length(lasts)
    pitches = curve([(at * lasts, kilohertz * 1000) for at, kilohertz in points], count)
    share = np.linspace(0, 1, count)
    level = np.minimum(share / attack, 1) ** 2 * np.minimum((1 - share) / 0.35, 1) ** 1.5
    return voice(pitches, partials) * level


def _phrase(notes):
    """notes: (starts at, sound, loudness)."""
    count = max(length(at) + len(sound) for at, sound, _ in notes)
    made = np.zeros(count)
    for at, sound, loud in notes:
        first = length(at) - 1
        made[first:first + len(sound)] += sound * loud
    return made


def whistle_bird(rng):
    """Clear whistles, two or three notes that fall: a tune of its own each time."""
    key, notes, at = rng.uniform(2.3, 2.9), [], 0.0
    for step in rng.permutation([1.0, 1.26, 1.5, 0.89])[:int(rng.integers(2, 4))]:
        pitch, lasts = key * step, rng.uniform(0.16, 0.34)
        shape = [(0, pitch * 0.97), (0.25, pitch), (0.8, pitch * rng.uniform(0.9, 1.02)),
                 (1, pitch * 0.86)]
        notes.append((at, _syllable(shape, lasts, (1, 0.06)), rng.uniform(0.7, 1)))
        at += lasts + rng.uniform(0.04, 0.10)
    return _phrase(notes)


def warbler(rng):
    """A quick song: syllables repeated, then a flourish."""
    notes, at = [], 0.0
    for _ in range(int(rng.integers(2, 4))):
        low, high = rng.uniform(2.6, 3.6), rng.uniform(4.2, 5.8)
        shape = [(0, high), (0.4, low), (1, rng.uniform(low, high))]
        lasts, times = rng.uniform(0.045, 0.09), int(rng.integers(3, 7))
        for _ in range(times):
            notes.append((at, _syllable(shape, lasts), rng.uniform(0.6, 1)))
            at += lasts + rng.uniform(0.015, 0.03)
        at += rng.uniform(0.02, 0.07)
    end = [(0, 3.2), (0.3, 5.0), (0.6, 3.4), (1, 4.4)]
    notes.append((at, _syllable(end, rng.uniform(0.14, 0.22)), 0.9))
    return _phrase(notes)


def chirper(rng):
    """Small dry chirps, one to four."""
    pitch, notes, at = rng.uniform(3.2, 4.4), [], 0.0
    for _ in range(int(rng.integers(1, 5))):
        shape = [(0, pitch * 0.8), (0.3, pitch * 1.25), (1, pitch * 0.75)]
        notes.append((at, _syllable(shape, rng.uniform(0.05, 0.08), (1, 0.2, 0.08)),
                      rng.uniform(0.6, 1)))
        at += rng.uniform(0.13, 0.24)
    return _phrase(notes)


def dove(rng):
    """A soft coo, low and full of air, in three notes."""
    pitch, notes, at = rng.uniform(0.40, 0.50), [], 0.0
    for lasts, step, loud in ((0.22, 0.94, 0.6), (0.50, 1.06, 1.0), (0.38, 0.96, 0.75)):
        shape = [(0, pitch * step * 0.93), (0.3, pitch * step), (1, pitch * step * 0.94)]
        sound = _syllable(shape, lasts, (1, 0.12, 0.03), 0.3)
        air = noise(rng, len(sound), around(pitch * 1000, 0.25)) * np.abs(sound).max() * 0.12
        fade = np.sin(np.pi * np.linspace(0, 1, len(sound)))
        notes.append((at, sound + air * fade, loud))
        at += lasts + 0.09
    return _phrase(notes)


def gull(rng, cries=None):
    """A seagull: one long mew, or a call that quickens and falls."""
    cries = int(rng.integers(1, 7)) if cries is None else cries
    base, notes, at = rng.uniform(0.72, 0.88), [], 0.0
    for n in range(cries):
        lasts = rng.uniform(0.55, 0.8) if cries < 3 else 0.36 - 0.03 * n + rng.uniform(-0.02, 0.02)
        count = length(lasts)
        top = base * (1.55 - 0.05 * n)
        pitches = curve([(0, base * 1000), (lasts * 0.25, top * 1000), (lasts * 0.6, top * 920),
                         (lasts, base * 1050)], count)
        pitches = pitches * (1 + 0.012 * noise(rng, count, low_pass(60)))
        # A throat: the multiples of the pitch near 1.7 and 3.2 kHz ring the most.
        partials = [np.exp(-0.5 * ((pitches * k - 1700) / 700) ** 2)
                    + 0.6 * np.exp(-0.5 * ((pitches * k - 3200) / 600) ** 2)
                    + 0.35 / k ** 1.2 for k in range(1, 12)]
        rasp = 1 + 0.35 * np.sin(TAU * np.cumsum(pitches / 2) / RATE)
        share = np.linspace(0, 1, count)
        level = np.minimum(share / 0.12, 1) ** 1.5 * np.minimum((1 - share) / 0.4, 1) ** 1.2
        notes.append((at, voice(pitches, partials) * rasp * level, 1 - 0.07 * n))
        at += lasts + (0.12 if cries < 3 else 0.05)
    return _phrase(notes)


def night_bird(rng):
    """An owl, small: two round notes in the dark."""
    pitch, notes, at = rng.uniform(0.62, 0.74), [], 0.0
    for lasts, loud in ((0.16, 0.7), (0.42, 1.0)):
        shape = [(0, pitch * 0.92), (0.25, pitch), (0.7, pitch * 0.99), (1, pitch * 0.90)]
        notes.append((at, _syllable(shape, lasts, (1, 0.08, 0.05), 0.2), loud))
        at += lasts + 0.14
    return _phrase(notes)


def far_off(rng, call, share=0.45, dull=6000, lasts=0.9):
    """A call as it comes through the trees, on two channels."""
    count = len(call) + length(lasts)
    long = np.concatenate([call / (np.abs(call).max() + 1e-9), np.zeros(count - len(call))])
    return inside(shaped(long, low_pass(dull, 1)), surroundings(rng, length(lasts), lasts, 4500, 0.03),
                  share)


def birds(rng, time=40, calls=16, singers=(whistle_bird, warbler, chirper, chirper, dove)):
    """A wood by day: each bird has its place, its distance and its tune, which it says again; and
    there is silence between them."""
    count = loop_length(time)
    made = np.zeros((count, 2))
    here = []
    for singer in singers:
        tunes = [singer(rng) for _ in range(2)]
        here.append((tunes, rng.uniform(-0.9, 0.9), rng.uniform(0.15, 1.0)))
    for n in range(calls):
        tunes, side, near = here[int(rng.integers(0, len(here)))]
        tune = tunes[int(rng.integers(0, len(tunes)))]
        heard = shaped(tune / np.abs(tune).max(), low_pass(2500 + 5000 * near, 1))
        at = (n + rng.uniform(0, 0.9)) * count / RATE / calls
        onto(made, place(heard, side), at, 0.25 + 0.75 * near)
    return inside(made, surroundings(rng, length(1.0), 0.9, 4500, 0.03), 0.4)


def rumble(rng, time=3.0):
    """Stones and earth that slide."""
    count = length(time)
    level = curve(((0, 0), (0.25, 1), (time * 0.6, 0.6), (time, 0)), count)
    made = noise(rng, count, band(40, 260, 1)) * level * drift(rng, count, 6, 0.4, 1)
    rocks = [ring(length(0.09), [(p, 0.014, 1), (p * 1.7, 0.009, 0.6), (p * 2.9, 0.005, 0.4)], 0.0008)
             for p in rng.uniform(260, 1400, 14)]
    made += 0.6 * shower(rng, count, rocks, 45 * level ** 1.5, 1.0)
    return made + thump(count, 48, 0.4, 0.1) * 0.8


def brook(rng, time=16):
    """A spring: water that runs over stones."""
    count = loop_length(time)
    made = noise(rng, count, band(400, 2600, 1), 2) * (0.07 * drift(rng, count, 1.2, 0.7, 1))[:, None]
    low, high = bubbles(rng, 380, 1100), bubbles(rng, 1000, 3200)
    for _ in range(4):
        side = rng.uniform(-0.7, 0.7)
        run = drift(rng, count, 1.5, 0.3, 1)
        made += place(shower(rng, count, low, 16 * run, 0.6) * 0.16
                      + shower(rng, count, high, 48 * run, 0.7) * 0.09, side)
    return shaped(made, high_pass(120))


# --- under the rain, and after it

def rain_roof(rng, time=18, heavy=0.8):
    """Rain heard from under a roof of leaves: dull taps close overhead, and the downpour outside, veiled."""
    count = loop_length(time)
    slow = drift(rng, count, 0.25, 0.7, 1.0)
    made = noise(rng, count, band(180, 1500, 1), 2) * (0.16 * heavy * slow)[:, None]
    taps = [ring(length(0.05), [(p, 0.007, 1), (p * 1.9, 0.004, 0.5)], 0.0012) for p in rng.uniform(240, 900, 18)]
    fine = grains(rng, 1200, 3600, 0.0008, 0.003)
    for ear in (0, 1):
        made[:, ear] += 0.16 * shower(rng, count, taps, 170 * heavy * slow, 0.7)
        made[:, ear] += 0.07 * shower(rng, count, fine, 420 * heavy * slow, 0.7)
    return made


def drips(rng, time=20, many=2.6):
    """What still falls from the leaves once the rain is over: many drops a second, on leaves and in puddles."""
    count = loop_length(time)
    leaf = [ring(length(0.04), [(p, 0.006, 1), (p * 2.1, 0.003, 0.4)], 0.0009) for p in rng.uniform(420, 1500, 16)]
    puddle = bubbles(rng, 700, 2300, 16)
    made = np.zeros((count, 2))
    for _ in range(5):  # from five places around
        made += place(shower(rng, count, leaf, many * 0.6 / 5, 0.6) * 0.5
                      + shower(rng, count, puddle, many * 0.4 / 5, 0.6) * 0.35, rng.uniform(-0.8, 0.8))
    return inside(made, surroundings(rng, length(0.5), 0.5, 3000), 0.25)


def boil(rng, time=12, hard=0.6):
    """Water that boils in a pot: bubbles that roll and burst, the steam, the pot that trembles. hard 0.2 simmers."""
    count = loop_length(time)
    roll = drift(rng, count, 2.2, 0.55, 1.0)
    made = shower(rng, count, bubbles(rng, 210, 620), 46 * hard * roll, 0.6) * 0.20
    made += shower(rng, count, bubbles(rng, 600, 1700), 60 * hard * roll, 0.7) * 0.09
    made += noise(rng, count, band(1800, 7000, 1)) * 0.022 * drift(rng, count, 0.8, 0.6, 1.0)
    made += noise(rng, count, band(160, 520)) * roll * 0.05
    lid = [ring(length(0.08), [(p, 0.018, 1), (p * 2.4, 0.010, 0.5)], 0.0005) for p in rng.uniform(900, 1500, 6)]
    return made + shower(rng, count, lid, 1.6 * hard * roll, 0.5) * 0.07


def days_pass(rng, time=7.6, days=1):
    """Days gone by in a few seconds: a night of insects sinks under the birds of the morning, day after day, on a breath of wind."""
    count = length(time)
    turn = np.arange(count) / count * days
    day = (0.5 - 0.5 * np.cos(2 * np.pi * turn))[:, None]
    ends = curve(((0, 0), (0.5, 1), (time - 1.3, 1), (time, 0)), count)[:, None]
    insects, singers = crickets(rng, time + 1)[:count], birds(rng, time + 1, 9 * days)[:count]
    air = noise(rng, count, band(140, 900, 1), 2) * (0.35 + 0.65 * day) * drift(rng, count, 0.9, 0.6, 1)[:, None]
    loudest = lambda made: made / (np.abs(made).max() + 1e-9)
    return (loudest(insects) * (1 - day) ** 1.5 * 0.5 + loudest(singers) * day ** 1.5 * 0.8 + loudest(air) * 0.28) * ends
