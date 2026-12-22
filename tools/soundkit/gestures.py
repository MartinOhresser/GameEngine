"""The sounds of what hands and feet do: steps, tools, things taken and laid down, fishing.

Each function gives one sound; called again with the same rng, it gives another take of it.
"""
import numpy as np

from .dsp import (RATE, band, bubble, bubbles, bump, curve, drift, grains, high_pass, inside,
                  length, low_pass, modes_near, noise, place, ring, seconds, shaped, shower, slip,
                  surroundings, sweep, thump, voice)
from .wav import whole

# What things ring like when struck: (pitch, seconds to die to a third, loudness).
TRUNK = ((118, 0.055, 1.0), (205, 0.045, 0.9), (342, 0.035, 0.8), (560, 0.022, 0.6),
         (910, 0.014, 0.45), (1480, 0.009, 0.3))
PLANK = ((142, 0.05, 0.7), (262, 0.05, 0.9), (425, 0.045, 0.9), (720, 0.03, 0.65),
         (1180, 0.018, 0.45), (1950, 0.010, 0.25))
STICK = ((480, 0.028, 1.0), (1130, 0.02, 0.6), (1960, 0.012, 0.4), (3050, 0.007, 0.25))
STONE = ((430, 0.018, 0.6), (790, 0.020, 0.9), (1320, 0.018, 1.0), (2150, 0.012, 0.7), (3600, 0.007, 0.4))
PEBBLE = ((1900, 0.008, 1.0), (3300, 0.006, 0.7), (5200, 0.004, 0.5))
IRON = ((1730, 0.10, 0.5), (2870, 0.12, 0.7), (4390, 0.08, 0.6), (6350, 0.05, 0.4))
SHELL = ((2300, 0.016, 0.8), (3700, 0.018, 1.0), (5900, 0.010, 0.6))
HUSK = ((210, 0.03, 1.0), (395, 0.022, 0.7), (720, 0.012, 0.35))


def _strike(rng, count, modes, contact, at=0.0, spread=0.05):
    return ring(count, modes_near(rng, modes, spread), contact, at)


def _outside(rng, made, share=0.10, lasts=0.35):
    """A little of the place around it, so that it is not dead. Stays on one channel."""
    answer = surroundings(rng, length(lasts), lasts, 2500, 0.025, 1)
    long = np.concatenate([made, np.zeros(length(lasts))])
    return inside(long[:, None], answer, share)[:, 0]


# --- steps

def step_sand(rng, wet=0.0):
    """A foot in sand: it sinks, then pushes. wet: darker, firmer."""
    count = length(0.5)
    heel, toe = rng.uniform(0.045, 0.06), rng.uniform(0.17, 0.21)
    level = bump(count, heel, 0.04, 0.05) + rng.uniform(0.5, 0.8) * bump(count, toe, 0.07, 0.06)
    dots = grains(rng, 900 - 400 * wet, 5200 - 2500 * wet, 0.0008, 0.0035)
    made = shower(rng, count, dots, 5200 * level, 0.6) * 0.09
    made += noise(rng, count, band(260, 1300 - 500 * wet)) * level ** 1.5 * 0.30
    return made + thump(count, 78, 0.035, 0.012) * 0.45


def step_grass(rng):
    """A foot in grass: blades that brush and bend."""
    count = length(0.5)
    heel, toe = rng.uniform(0.05, 0.07), rng.uniform(0.19, 0.24)
    level = bump(count, heel, 0.05, 0.05) + rng.uniform(0.6, 0.9) * bump(count, toe, 0.09, 0.07)
    made = noise(rng, count, band(1500, 6000, 1)) * level ** 1.4 * drift(rng, count, 45, 0.4, 1) * 0.4
    blades = grains(rng, 2000, 7000, 0.0008, 0.003)
    made += shower(rng, count, blades, 600 * level, 0.6) * 0.15
    return made + thump(count, 88, 0.04, 0.012) * 0.28


def step_wood(rng, creaks=0.0):
    """A foot on planks: hollow, the heel then the toe."""
    count = length(0.6)
    toe = rng.uniform(0.085, 0.12)
    made = _strike(rng, count, PLANK, 0.0007) + 0.45 * _strike(rng, count, PLANK, 0.0009, toe, 0.09)
    made += thump(count, 92, 0.04) * 0.3
    made += noise(rng, count, band(900, 4500, 1)) * bump(count, 0.03, 0.02, 0.05) * 0.05
    if creaks > 0:
        pulls = curve(((0, 0), (0.12, 45), (0.3, 80), (0.45, 40), (0.6, 0)), count)
        made += slip(rng, count, pulls, ((520, 0.012, 1), (1240, 0.008, 0.6))) * 0.12 * creaks
    return made


def step_stone(rng):
    count = length(0.4)
    toe = rng.uniform(0.08, 0.11)
    made = _strike(rng, count, STONE, 0.0005) * 0.45 + thump(count, 105, 0.03) * 0.35
    made += 0.25 * _strike(rng, count, STONE, 0.0006, toe, 0.1)
    grit = bump(count, toe, 0.06, 0.05)
    return made + shower(rng, count, grains(rng, 1800, 7000), 700 * grit, 0.7) * 0.07


def step_water(rng):
    """Wading: the foot goes in, the water closes, drops fall back."""
    count = length(0.8)
    level = bump(count, 0.05, 0.03, 0.09) + 0.5 * bump(count, 0.24, 0.10, 0.12)
    made = noise(rng, count, band(350, 2600, 1)) * level ** 1.3 * 0.35
    made += shower(rng, count, bubbles(rng, 380, 1900), 90 * np.roll(level, length(0.05)), 0.6) * 0.22
    return made + thump(count, 95, 0.05, 0.02) * 0.3


# --- tools

def axe(rng):
    """A blade that bites into a trunk, and its splinters."""
    count = length(0.8)
    made = _strike(rng, count, TRUNK, 0.0006) + 0.5 * thump(count, 96, 0.06)
    made += noise(rng, count, band(1200, 7000, 1)) * bump(count, 0.001, 0.001, 0.008) * 0.55
    made += 0.10 * _strike(rng, count, IRON, 0.0003)
    chips = grains(rng, 1600, 6000, 0.001, 0.005)
    made += shower(rng, count, chips, 260 * bump(count, 0.05, 0.03, 0.09), 0.9) * 0.22
    return _outside(rng, made, 0.35, 0.5)


def pickaxe(rng):
    """A point of iron on rock: it rings, and small stones fall."""
    count = length(1.0)
    made = _strike(rng, count, STONE, 0.0004) * 1.1 + 0.34 * _strike(rng, count, IRON, 0.0002)
    made += 0.45 * thump(count, 120, 0.05)
    made += noise(rng, count, band(2000, 11000, 1)) * bump(count, 0.001, 0.001, 0.007) * 0.32
    stones = [ring(length(0.04), modes_near(rng, PEBBLE, 0.3), 0.0004) for _ in range(12)]
    made += shower(rng, count, stones, 55 * bump(count, 0.13, 0.06, 0.17), 0.9) * 0.20
    return _outside(rng, made, 0.35, 0.5)


def hammer(rng):
    """A mallet on a peg: dry, wooden."""
    count = length(0.5)
    made = _strike(rng, count, PLANK, 0.0007) + 0.5 * _strike(rng, count, STICK, 0.0004)
    made += noise(rng, count, band(1500, 6000, 1)) * bump(count, 0.001, 0.001, 0.004) * 0.6
    return _outside(rng, made, 0.25)


def tree_falls(rng, time=4.2):
    """It cracks, creaks as it leans, whistles down and hits the ground."""
    count = length(time)
    lands = time * 0.55
    pulls = curve(((0, 8), (0.5, 26), (lands * 0.7, 62), (lands, 100), (lands + 0.05, 0), (time, 0)),
                  count)
    made = slip(rng, count, pulls, TRUNK, 0.5) * curve(
        ((0, 0.2), (0.6, 0.6), (lands, 0.5), (lands + 0.1, 0), (time, 0)), count) * 0.8
    for at in (0.05, 0.42, 0.95, 1.2):
        made += _strike(rng, count, TRUNK, 0.0005, at, 0.15) * rng.uniform(0.5, 0.9)
        snap = grains(rng, 1200, 6000, 0.001, 0.006)
        made += shower(rng, count, snap, 320 * bump(count, at, 0.004, 0.05), 0.9) * 0.3
    fall = bump(count, lands, lands * 0.4, 0.5)
    made += noise(rng, count, band(900, 5000, 1)) * fall ** 1.3 * drift(rng, count, 14, 0.4, 1) * 0.55
    made += thump(count, 46, 0.28, lands) * 2.2 + noise(rng, count, band(40, 240)) * bump(
        count, lands + 0.01, 0.01, 0.22) * 1.1
    twigs = grains(rng, 900, 5200, 0.0015, 0.007)
    made += shower(rng, count, twigs, 420 * bump(count, lands + 0.08, 0.05, 0.4), 1.0) * 0.28
    return _outside(rng, made, 0.35, 0.9)


def stone_breaks(rng):
    """A block that gives way and falls in pieces."""
    count = length(1.5)
    made = _strike(rng, count, STONE, 0.0004) + thump(count, 74, 0.12) * 0.5
    rocks = [ring(length(0.09), [(p, 0.014, 1), (p * 1.7, 0.009, 0.7), (p * 2.8, 0.005, 0.5)], 0.0006)
             for p in rng.uniform(380, 1900, 16)]
    made += shower(rng, count, rocks, 60 * bump(count, 0.14, 0.10, 0.30), 0.7) * 0.6
    grit = grains(rng, 1500, 7000)
    made += shower(rng, count, grit, 900 * bump(count, 0.10, 0.08, 0.28), 0.8) * 0.06
    return _outside(rng, made, 0.3, 0.5)


# --- things taken, laid down, used

def _brush(rng, count, at=0.05, low=700, high=4200):
    """A hand, or cloth, that passes."""
    return noise(rng, count, band(low, high, 1)) * bump(count, at, 0.05, 0.045) * drift(
        rng, count, 40, 0.5, 1)


def take(rng, what=STICK, contact=0.0006, brush=0.12):
    """Something picked up: the hand passes, the thing knocks against another."""
    count = length(0.45)
    at = rng.uniform(0.06, 0.08)
    made = _brush(rng, count, 0.05) * brush + 0.55 * _strike(rng, count, what, contact, at, 0.10)
    return made + 0.28 * _strike(rng, count, what, contact, at + rng.uniform(0.05, 0.08), 0.15)


def pluck(rng):
    """Leaves or fibres torn off."""
    count = length(0.5)
    level = bump(count, 0.13, 0.11, 0.05)
    made = shower(rng, count, grains(rng, 1200, 6000, 0.0008, 0.004), 1500 * level ** 1.5, 0.6) * 0.14
    made += noise(rng, count, band(1400, 6500, 1)) * level ** 2 * 0.22
    return made + 0.25 * _strike(rng, count, STICK, 0.001, 0.135, 0.2)


def put_down(rng, what=PLANK, contact=0.0009):
    """Something laid on the ground: heavy, then it settles."""
    count = length(0.6)
    made = _strike(rng, count, what, contact) + 0.3 * thump(count, 82, 0.05)
    made += 0.35 * _strike(rng, count, what, contact, rng.uniform(0.09, 0.14), 0.1)
    return made + shower(rng, count, grains(rng, 1000, 4500),
                         900 * bump(count, 0.03, 0.02, 0.07), 0.7) * 0.05


def page(rng):
    """A leaf of paper that turns."""
    count = length(0.6)
    level = 0.5 * bump(count, 0.08, 0.06, 0.05) + bump(count, 0.27, 0.12, 0.06)
    made = noise(rng, count, band(900, 7000, 1)) * level * drift(rng, count, 60, 0.15, 1) * 0.35
    return made + shower(rng, count, grains(rng, 1500, 7500), 500 * level, 0.9) * 0.10


def drink(rng, gulps=3):
    count = length(0.28 * gulps + 0.4)
    made = np.zeros(count)
    for n in range(gulps):
        at, pitch = 0.08 + 0.28 * n + rng.uniform(-0.02, 0.02), rng.uniform(240, 300)
        for part, later in ((bubble(pitch, 0.035, 1.6), 0), (bubble(pitch * 1.7, 0.02, 1.2), 0.05)):
            first = length(at + later)
            made[first:first + len(part)] += part * (0.8 if later == 0 else 0.4)
        made += noise(rng, count, band(500, 2400, 1)) * bump(count, at - 0.02, 0.04, 0.03) * 0.07
    return made


def eat(rng, bites=3):
    count = length(0.3 * bites + 0.3)
    made = np.zeros(count)
    for n in range(bites):
        level = bump(count, 0.05 + 0.29 * n + rng.uniform(-0.02, 0.02), 0.025, 0.045)
        crunch = grains(rng, 700, 4200, 0.001, 0.005)
        made += shower(rng, count, crunch, 900 * level, 0.9) * 0.16 * (1 - 0.2 * n)
        made += noise(rng, count, band(250, 900)) * level * 0.14
    return made


def ignite(rng):
    """A fire that takes: a breath, then the first cracks."""
    count = length(1.8)
    level = bump(count, 0.35, 0.32, 0.4)
    made = noise(rng, count, band(60, 420, 1)) * level * drift(rng, count, 9, 0.5, 1) * 0.9
    made += noise(rng, count, band(500, 3000, 1)) * level ** 2 * 0.2
    snaps = grains(rng, 900, 5000, 0.0006, 0.004)
    return made + shower(rng, count, snaps, curve(((0, 6), (0.5, 40), (1.8, 8)), count), 1.0) * 0.28


def quench(rng):
    """Water on embers, or a fish on a hot stone: it hisses and dies."""
    count = length(1.8)
    level = bump(count, 0.05, 0.03, 0.45)
    made = noise(rng, count, band(2200, 10000, 1)) * level * drift(rng, count, 25, 0.5, 1) * 0.5
    spit = grains(rng, 1500, 7000, 0.0005, 0.002)
    return made + shower(rng, count, spit, 260 * level, 1.0) * 0.15


# --- water and fishing

def cast(rng, line=1.0):
    """A rod that whips the air, then the line that runs out for line seconds."""
    count = length(0.45 + line)
    pitches = curve(((0, 320), (0.17, 1500), (0.32, 700), (0.45, 500), (0.45 + line, 450)), count)
    made = sweep(rng, count, pitches, 0.32) * bump(count, 0.18, 0.15, 0.055) * 0.9
    run = bump(count, 0.30, 0.08, line * 0.45, 1.4)
    turns = np.cumsum(curve(((0, 55), (0.3, 55), (0.45 + line, 16)), count)) / RATE
    flutter = 0.45 + 0.55 * np.abs(np.sin(np.pi * turns))
    return made + noise(rng, count, band(2600, 7500, 1)) * run * flutter * 0.10


def splash(rng, size=0.5):
    """Something falls into water: size 0.05 is a float, 1 a diver."""
    count = length(0.5 + 1.1 * size ** 0.5)
    low, falls = 1100 - 700 * size ** 0.5, 0.03 + 0.24 * size
    made = noise(rng, count, band(low, 6500 - 2000 * size, 1)) * bump(
        count, 0.004 + 0.05 * size, 0.003 + 0.05 * size, falls) * (0.25 + 0.35 * size)
    made += thump(count, 130 - 60 * size, 0.03 + 0.10 * size) * 0.8 * size
    closes = bubble(rng.uniform(0.92, 1.08) * (620 - 440 * size ** 0.5), 0.022 + 0.05 * size, 1.4)
    first = length(0.045 + 0.10 * size)
    made[first:first + len(closes)] += closes[:count - first] * 0.75
    drops = bubbles(rng, 600, 2600)
    late = bump(count, 0.12 + 0.2 * size, 0.08, 0.10 + 0.25 * size)
    return made + shower(rng, count, drops, (25 + 90 * size) * late, 0.7) * 0.16


def bite(rng):
    """The float goes under: two round notes from below, and a swirl."""
    count = length(0.8)
    made = np.zeros(count)
    for at, pitch, loud in ((0.02, 300, 1.0), (0.13, 230, 0.9), (0.24, 420, 0.4)):
        part = bubble(pitch * rng.uniform(0.94, 1.06), 0.05, 1.5)
        made[length(at):length(at) + len(part)] += part * loud
    swirl = bump(count, 0.10, 0.07, 0.12)
    made += noise(rng, count, band(300, 1800, 1)) * swirl * 0.16
    return made + shower(rng, count, bubbles(rng, 500, 1700), 60 * swirl, 0.6) * 0.16


def reel(rng, clicks=24, pace=13.0):
    """A line wound in, click by click: a loop."""
    count = whole(length(clicks / pace))
    train = np.zeros((count, 2))
    for n in range(clicks):
        at = int((n + rng.uniform(-0.03, 0.03)) * count / clicks) % count
        train[at, 0 if n % 2 else 1] = rng.uniform(0.75, 1)
    tick = [ring(length(0.05), [(p, 0.006, 1), (p * 1.62, 0.005, 0.7), (p * 0.31, 0.012, 0.5)], 0.0003)
            for p in (1750, 1980)]
    made = sum(np.fft.irfft(np.fft.rfft(train[:, k]) * np.fft.rfft(tick[k], count), count)
               for k in (0, 1))
    return made + noise(rng, count, band(1500, 5000, 1)) * 0.012


def strain(rng, time=3.0):
    """A line and a rod about to give: a loop to turn up with the pull."""
    count = whole(length(time))
    pulls = drift(rng, count, 1.2, 34, 58)
    made = slip(rng, count, pulls, ((410, 0.02, 1), (760, 0.014, 0.7), (1530, 0.008, 0.4)), 0.35)
    hum = noise(rng, count, band(190, 240, 6)) * 0.10
    return made * drift(rng, count, 1.5, 0.5, 1) * 0.6 + hum


def snap(rng):
    """The line breaks."""
    count = length(0.5)
    made = noise(rng, count, band(1800, 10000, 1)) * bump(count, 0.002, 0.001, 0.005) * 1.2
    pitches = curve(((0, 1500), (0.05, 700), (0.5, 420)), count)
    made += voice(pitches, (1, 0.5, 0.3)) * bump(count, 0.003, 0.002, 0.05) * 0.4
    whip = curve(((0, 3500), (0.2, 900), (0.5, 700)), count)
    return made + sweep(rng, count, whip, 0.3) * bump(count, 0.05, 0.04, 0.06) * 0.35


def catch(rng, slaps=7):
    """A fish out of the water: it splashes, flaps, drips."""
    first = splash(rng, 0.35)
    count = length(1.9)
    made = np.zeros(count)
    made[:min(len(first), count)] += first[:count] * 0.8
    at = 0.30
    for n in range(slaps):
        loud = (1 - 0.1 * n) * rng.uniform(0.6, 1)
        made += noise(rng, count, band(500, 3800, 1)) * bump(count, at, 0.004, 0.018) * 0.55 * loud
        made += thump(count, 170, 0.018, at) * 0.45 * loud
        at += rng.uniform(0.07, 0.15) * (1 + 0.12 * n)
    drip = curve(((0, 0), (0.3, 40), (1.0, 22), (1.6, 3), (1.9, 0)), count)
    return made + shower(rng, count, bubbles(rng, 800, 2800), drip, 0.7) * 0.13


def swim(rng):
    """An arm through the water."""
    count = length(1.1)
    level = bump(count, 0.30, 0.24, 0.20)
    pitches = curve(((0, 500), (0.3, 1100), (1.1, 420)), count)
    made = sweep(rng, count, pitches, 0.8) * level * 0.45
    return made + shower(rng, count, bubbles(rng, 260, 1300), 70 * np.roll(level, length(0.12)),
                         0.7) * 0.20


def wide(rng, made, share=0.3, lasts=0.6):
    """On two channels, with the place around it: for a sound that is not placed in the world."""
    long = np.concatenate([made, np.zeros(length(lasts))])
    return inside(place(long), surroundings(rng, length(lasts), lasts, 3000), share)


def softened(made, pitch=6000):
    return shaped(made, low_pass(pitch, 1))


def without_depth(made, pitch=60):
    """Without what is too deep to be heard, which only takes room in the mix."""
    return shaped(made, high_pass(pitch))


__all__ = [name for name in dir() if not name.startswith("_") and name not in ("np", "seconds")]
