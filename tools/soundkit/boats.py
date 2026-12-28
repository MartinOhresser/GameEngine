"""The sounds of a small boat: its oars, its planks, the water on its hull, a cloth in the wind.

As in gestures, each call gives one more take of the sound; hull_laps and cloth are loops.
"""
import numpy as np

from .dsp import (RATE, band, bubbles, bump, curve, drift, grains, inside, length, low_pass, noise, onto, place, ring,
                  round_bump, shaped, shower, slip, surroundings, sweep, thump, voice)
from .gestures import IRON, PLANK, STICK, _outside, _strike
from .nature import loop_length

# A hull rings lower than a plank, and for longer: there is air in it.
HULL = ((88, 0.10, 1.0), (151, 0.085, 0.9), (236, 0.06, 0.7), (388, 0.04, 0.45), (640, 0.022, 0.25))
JOINT = ((310, 0.016, 1.0), (640, 0.013, 0.8), (1150, 0.009, 0.45), (2050, 0.005, 0.2))


def oar_in(rng):
    """A blade that goes into the water: a round gulp, hardly a splash."""
    count = length(0.8)
    made = noise(rng, count, band(350, 2600, 1)) * bump(count, 0.05, 0.035, 0.07) * 0.40
    made += thump(count, rng.uniform(105, 130), 0.05, 0.02) * 0.40
    closes = bump(count, 0.12, 0.05, 0.10)
    made += shower(rng, count, bubbles(rng, 240, 900), 75 * closes, 0.6) * 0.30
    drops = bump(count, 0.22, 0.08, 0.14)
    return made + shower(rng, count, bubbles(rng, 900, 2600), 28 * drops, 0.7) * 0.08


def oar_pull(rng, time=1.25, creaks=0.5):
    """The stroke: the water that swirls behind the blade, the oar that works in its lock, then
    the drops that fall from it once out."""
    count = length(time + 0.7)
    pull = bump(count, time * 0.42, time * 0.30, time * 0.24)
    pitches = curve(((0, 320), (time * 0.45, 760), (time, 420), (time + 0.7, 380)), count)
    made = sweep(rng, count, pitches, 0.9) * pull * drift(rng, count, 9, 0.55, 1) * 0.42
    made += shower(rng, count, bubbles(rng, 200, 1000), 62 * np.roll(pull, length(0.08)), 0.7) * 0.22
    at = curve(((0, 0), (0.1, 13), (time * 0.4, 24), (time * 0.8, 12), (time, 0), (time + 0.7, 0)), count)
    made += slip(rng, count, at, JOINT, 0.4) * pull * 0.30 * creaks
    knock = rng.uniform(0.02, 0.06)
    made += _strike(rng, count, STICK, 0.0012, knock, 0.12) * 0.10 * creaks
    out = bump(count, time, 0.05, 0.05)
    made += noise(rng, count, band(500, 3000, 1)) * out * 0.13
    falls = curve(((0, 0), (time, 0), (time + 0.06, 42), (time + 0.35, 14), (time + 0.7, 0)), count)
    return made + shower(rng, count, bubbles(rng, 800, 2600), falls, 0.7) * 0.10


def creak(rng, time=1.1):
    """Planks that work as the boat rolls: one long complaint, slow, then a tick."""
    count = length(time)
    top = rng.uniform(26, 44)
    pulls = curve(((0, 7), (time * 0.35, top), (time * 0.6, top * 0.7), (time * 0.85, 8), (time, 0)), count)
    level = bump(count, time * 0.4, time * 0.28, time * 0.20)
    grain = [(pitch * rng.uniform(0.85, 1.15), dies, loud) for pitch, dies, loud in JOINT]
    made = slip(rng, count, pulls, grain, 0.3) * level * 0.7
    made += slip(rng, count, pulls * 0.5, HULL, 0.3) * level * 0.10
    return _outside(rng, made + _strike(rng, count, PLANK, 0.0016, time * 0.8) * 0.05, 0.15)


def hull_laps(rng, time=20, laps=13):
    """Heard from inside a boat: the water that knocks and gurgles along the planks. A loop."""
    count = loop_length(time)
    made = noise(rng, count, band(110, 520), 2) * (0.05 * drift(rng, count, 0.4, 0.4, 1))[:, None]
    small = bubbles(rng, 210, 950)
    for n in range(laps):
        at = (n + rng.uniform(0.1, 0.9)) * count / RATE / laps
        loud, side = rng.uniform(0.35, 1.0), rng.uniform(-0.7, 0.7)
        level = round_bump(count, at, rng.uniform(0.06, 0.14), rng.uniform(0.14, 0.30)) * loud
        wash = noise(rng, count, band(260, rng.uniform(900, 1700))) * level * 0.17
        late = np.roll(level, length(0.10))
        lap = wash + shower(rng, count, small, 40 * late, 0.3) * 0.13
        blow = np.zeros(count)
        body = ring(length(0.5), [(pitch * rng.uniform(0.94, 1.06), dies, part)
                                  for pitch, dies, part in HULL], 0.0035)
        spots = (length(at) + np.arange(len(body))) % count
        blow[spots] = body * 0.06 * loud
        made += place(lap + blow, side)
    return made


def nail(rng, depth=None):
    """A hammer that drives a nail into a plank: iron first, more and more of the wood as it goes
    in (depth 0 to 1; any without it)."""
    count = length(0.55)
    depth = rng.uniform(0.2, 0.8) if depth is None else depth
    pin = [(pitch * (0.80 + 0.35 * depth), dies * (0.55 - 0.3 * depth), loud) for pitch, dies, loud in IRON]
    made = _strike(rng, count, pin, 0.00012, 0, 0.03) * (1.5 - 0.6 * depth)
    made += _strike(rng, count, PLANK, 0.0006) * (0.40 + 0.30 * depth)
    made += thump(count, 96, 0.045) * 0.15
    made += noise(rng, count, band(1800, 7000, 1)) * bump(count, 0.001, 0.001, 0.004) * 0.45
    return _outside(rng, made, 0.22)


def beached(rng, time=1.7):
    """A hull dragged over sand, in one push: it grates, rumbles, and stops."""
    count = length(time)
    push = curve(((0, 0), (0.16, 0.8), (time * 0.35, 1), (time * 0.62, 0.6), (time * 0.82, 0.12),
                  (time, 0)), count)
    rough = push * drift(rng, count, 16, 0.5, 1)
    made = shower(rng, count, grains(rng, 700, 4200, 0.0008, 0.0035), 5200 * rough, 0.6) * 0.075
    made += noise(rng, count, band(280, 1500)) * rough ** 1.3 * 0.30
    made += noise(rng, count, band(75, 230)) * rough * 0.32
    jolts = shower(rng, count, [ring(length(0.3), HULL, 0.003)], 9 * push, 0.5)
    made += jolts * 0.12
    return made + slip(rng, count, 22 * push, JOINT, 0.5) * push * 0.10


def _snaps(rng, count, times, louds):
    """The folds of a cloth that fill and clap at those times (seconds)."""
    made = np.zeros(count)
    for at, loud in zip(times, louds):
        dull = rng.uniform(1300, 3000) * (0.6 + 0.5 * loud)
        made += noise(rng, count, band(170, dull, 1)) * bump(
            count, at, 0.012, rng.uniform(0.028, 0.055)) * 0.55 * loud
        made += thump(count, rng.uniform(88, 125), 0.035, at) * 0.35 * loud
    return made


def flap(rng, claps=None):
    """A sail or a sheet that a gust shakes: a few claps, one after the other."""
    claps = int(rng.integers(3, 6)) if claps is None else claps
    gaps = rng.uniform(0.09, 0.17, claps)
    times = 0.06 + np.cumsum(gaps) - gaps[0]
    louds = rng.uniform(0.45, 0.8, claps)
    louds[int(rng.integers(0, claps))] = 1.0
    count = length(times[-1] + 0.5)
    made = _snaps(rng, count, times, louds)
    air = bump(count, times[-1] * 0.5 + 0.05, 0.12, 0.16)
    return made + noise(rng, count, band(400, 2600, 1)) * air * 0.07


def cloth(rng, time=18):
    """A cloth left to the wind, close by: it breathes, ripples low and fills now and then. Nothing in it is sharp:
    what claps is heard as static when it never stops. A loop."""
    count = loop_length(time)
    gust = drift(rng, count, 0.25, 0.25, 1.0)
    turns = np.cumsum(drift(rng, count, 0.4, 2.2, 4.5)) / RATE
    ripple = 0.5 + 0.5 * np.sin(2 * np.pi * turns * round(turns[-1]) / turns[-1])      # whole turns: the end meets the start
    made = noise(rng, count, band(130, 620, 2)) * gust * (0.45 + 0.55 * ripple) * 0.16
    made += noise(rng, count, band(500, 1300, 2)) * gust ** 2 * ripple * 0.030
    clock = 0.4
    while clock < count / RATE - 0.4:
        here = gust[int(clock * RATE)]
        fills = round_bump(count, clock, rng.uniform(0.07, 0.13), rng.uniform(0.10, 0.20)) * here
        made += noise(rng, count, band(95, rng.uniform(380, 700), 2)) * fills * rng.uniform(0.10, 0.24)
        clock += rng.uniform(0.7, 1.9)
    return made


def hull_knock(rng):
    """A small boat that leans on wood or stone: one dull blow in its hull, and the water it pushes away."""
    count = length(1.1)
    small = [(pitch * 1.7, dies * 0.8, loud) for pitch, dies, loud in HULL]
    made = _strike(rng, count, small, 0.0025, 0.01, 0.08) * 0.8 + thump(count, rng.uniform(95, 120), 0.05, 0.01) * 0.12
    away = bump(count, 0.16, 0.07, 0.16)
    made += noise(rng, count, band(200, 1100, 2)) * away * 0.14
    made += shower(rng, count, bubbles(rng, 220, 900), 34 * away, 0.4) * 0.14
    return _outside(rng, made, 0.12)


def horn(rng, calls=(1.5, 2.3)):
    """Someone blows in a big shell, far off over the water: a breath that finds its note, and the sea that carries it."""
    count = length(sum(calls) + 0.5 * len(calls) + 2.6)
    made, at = np.zeros(count), 0.05
    for lasts in calls:
        many = length(lasts)
        note = 208 * curve(((0, 0.86), (0.16, 1.0), (lasts * 0.6, 1.012), (lasts - 0.2, 1.0), (lasts, 0.9)), many)
        note *= 1 + 0.004 * drift(rng, many, 5, -1, 1)
        full = curve(((0, 0), (0.14, 0.7), (lasts * 0.45, 1), (lasts - 0.3, 0.75), (lasts, 0)), many)
        sung = voice(note, (1.0, full * 0.55, full ** 2 * 0.34, full ** 2 * 0.16, full ** 3 * 0.07))
        onto(made, (sung + noise(rng, many, band(250, 1500, 1)) * 0.22) * full, at)
        at += lasts + 0.5
    far = shaped(made, low_pass(1300, 1))
    return inside(far, surroundings(rng, length(2.2), 2.0, 1500, 0.09), 0.5)
