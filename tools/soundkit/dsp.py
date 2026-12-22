"""What sounds are made of: shaped noise, things that ring, showers of grains and bubbles, voices.

Every signal is an array of floats, one column a channel when it has several. What is made of
noise comes round: its end runs into its start, so a loop never clicks.
"""
import numpy as np

RATE = 32000
TAU = 2 * np.pi


def seconds(count):
    """The time of each of count samples."""
    return np.arange(count) / RATE


def length(time):
    return max(int(round(time * RATE)), 1)


def curve(points, count, smooth=True):
    """A line through (seconds, value) points; smooth rounds its corners."""
    at, values = np.array([p[0] for p in points], float), np.array([p[1] for p in points], float)
    t = seconds(count)
    index = np.clip(np.searchsorted(at, t, "right") - 1, 0, len(at) - 2)
    share = np.clip((t - at[index]) / np.maximum(at[index + 1] - at[index], 1e-9), 0, 1)
    if smooth:
        share = share * share * (3 - 2 * share)
    return values[index] + (values[index + 1] - values[index]) * share


def bump(count, at, rise, fall, power=1.0):
    """Grows for rise seconds up to 1 at at, then dies away in about fall seconds."""
    t = seconds(count) - at
    up = np.clip(1 + t / max(rise, 1e-5), 0, 1) ** 2
    return np.where(t < 0, up, np.exp(-(np.maximum(t, 0) / fall) ** power))


def round_bump(count, at, rise, fall):
    """The same in a loop: what is left at its end goes on at its start."""
    t = (seconds(count) - at) % (count / RATE)
    before = t - count / RATE
    up = np.clip(1 + before / rise, 0, 1) ** 2
    return np.maximum(np.exp(-t / fall), up)


def drift(rng, count, pace=0.3, low=0.0, high=1.0):
    """A number that wanders between low and high, about pace times a second, and comes round."""
    turns = max(int(pace * count / RATE), 1)
    many = min(2 * turns, count // 2 - 1)
    spectrum = np.zeros(count // 2 + 1, complex)
    spectrum[1:many + 1] = np.exp(1j * rng.uniform(0, TAU, many)) * rng.uniform(
        0.4, 1, many) / np.sqrt(np.arange(1, many + 1))
    made = np.fft.irfft(spectrum, count)
    made = (made - made.min()) / max(np.ptp(made), 1e-9)
    return low + (high - low) * made


# --- noise and filters

def shaped(signal, gain):
    """The signal with each of its frequencies times gain(frequencies)."""
    spectrum = np.fft.rfft(signal, axis=0)
    f = np.fft.rfftfreq(len(signal), 1 / RATE)
    g = gain(np.maximum(f, 1e-3))
    return np.fft.irfft(spectrum * (g if signal.ndim == 1 else g[:, None]), len(signal), axis=0)


def low_pass(pitch, slope=2):
    return lambda f: 1 / np.sqrt(1 + (f / pitch) ** (2 * slope))


def high_pass(pitch, slope=2):
    return lambda f: 1 / np.sqrt(1 + (pitch / f) ** (2 * slope))


def band(low, high, slope=2):
    return lambda f: low_pass(high, slope)(f) * high_pass(low, slope)(f)


def around(pitch, octaves=0.5):
    """A hill around a pitch, so many octaves wide on each side."""
    return lambda f: np.exp(-0.5 * (np.log2(f / pitch) / octaves) ** 2)


def noise(rng, count, gain=None, channels=1):
    """Noise of loudness 1 with the colour gain gives it. Two channels are two noises: it is all
    around."""
    made = rng.standard_normal((count, channels))
    if gain is not None:
        made = shaped(made, gain)
    made /= np.sqrt(np.mean(made ** 2, axis=0)) + 1e-12
    return made[:, 0] if channels == 1 else made


def sweep(rng, count, pitches, octaves=0.5, steps=10):
    """Noise around a pitch that moves: pitches is one for each sample."""
    centres = np.geomspace(max(pitches.min(), 20), min(pitches.max() * 1.001, RATE / 2.2), steps)
    apart = max(np.log2(centres[-1] / centres[0]) / (steps - 1), 1e-3)
    made, total = np.zeros(count), np.zeros(count)
    for centre in centres:
        weight = np.exp(-0.5 * (np.log2(pitches / centre) / apart) ** 2)
        made += noise(rng, count, around(centre, octaves)) * weight
        total += weight ** 2
    return made / np.sqrt(np.maximum(total, 1e-9))


# --- things that ring

def ring(count, modes, contact=0.0005, at=0.0):
    """Something struck: modes are (pitch, seconds to die to a third, loudness). contact is how
    long the blow lasts: short is hard and bright, long is soft and dull."""
    t = seconds(count) - at
    on = t >= 0
    made = np.zeros(count)
    for pitch, dies, loud in modes:
        if pitch < RATE * 0.46:
            dull = np.exp(-0.5 * (pitch * contact * 2) ** 2)
            made[on] += np.sin(TAU * pitch * t[on]) * np.exp(-t[on] / dies) * loud * dull
    rise = np.clip(t / max(contact, 1 / RATE), 0, 1)
    return made * rise


def modes_near(rng, modes, spread=0.05):
    """The same thing struck elsewhere: each mode a little off, louder or softer."""
    return [(pitch * (1 + rng.uniform(-spread, spread)), dies * rng.uniform(0.8, 1.2),
             loud * rng.uniform(0.6, 1.3)) for pitch, dies, loud in modes]


def thump(count, pitch, dies, at=0.0, falls=0.5):
    """A deep blow whose pitch falls."""
    t = np.maximum(seconds(count) - at, 0)
    turned = pitch * (falls * t + (1 - falls) * dies * 0.4 * (1 - np.exp(-t / (dies * 0.4))))
    rise = np.clip(t / 0.004, 0, 1)
    return np.sin(TAU * turned) * np.exp(-t / dies) * rise


def slip(rng, count, pulls, modes, rough=0.25):
    """Something that creaks: it sticks and lets go pulls times a second (one number for each
    sample), and each time it rings with its modes."""
    phase = np.cumsum(pulls / RATE * (1 + rough * noise(rng, count, low_pass(40))))
    hits = np.flatnonzero(np.diff(np.floor(phase)) > 0)
    train = np.zeros(count)
    train[hits] = rng.uniform(0.5, 1.0, len(hits))
    body = ring(length(0.12), modes, 0.0003)
    return convolve(train, body)


# --- showers: many small things

def convolve(signal, kernel):
    """Each sample of signal starts a kernel; what goes past the end comes back at the start."""
    count = len(signal)
    if len(kernel) > count:
        kernel = kernel[:count]
    return np.fft.irfft(np.fft.rfft(signal) * np.fft.rfft(kernel, count), count)


def shower(rng, count, kernels, density, heavy=0.8):
    """Kernels that fall at random, density a second (a number, or one for each sample). heavy is
    how uneven they are: 0 all as loud, 1.5 a few big ones among many small."""
    density = np.broadcast_to(np.asarray(density, float), (count,))
    total = np.cumsum(np.maximum(density, 0)) / RATE
    drops = rng.poisson(total[-1])
    made = np.zeros(count)
    if drops == 0:
        return made
    places = np.searchsorted(total, rng.uniform(0, total[-1], drops))
    louds = np.exp(rng.normal(0, heavy, drops)) * rng.choice((-1.0, 1.0), drops)
    which = rng.integers(0, len(kernels), drops)
    for n, kernel in enumerate(kernels):
        mine = which == n
        spots = (places[mine][:, None] + np.arange(len(kernel))) % count
        made += np.bincount(spots.ravel(), (louds[mine][:, None] * kernel).ravel(), count)
    return made


def grains(rng, low, high, shortest=0.0006, longest=0.004, many=24):
    """Kernels for a shower of dry things: sand, splinters, sparks, dry leaves."""
    made = []
    for _ in range(many):
        dies = np.exp(rng.uniform(np.log(shortest), np.log(longest)))
        pitch = np.exp(rng.uniform(np.log(low), np.log(high)))
        count = length(dies * 6)
        t = seconds(count)
        burst = np.sin(TAU * pitch * t + rng.uniform(0, TAU)) + 0.6 * rng.standard_normal(count)
        made.append(burst * np.exp(-t / dies) * np.clip(t / 0.0002, 0, 1))
    return made


def bubble(pitch, dies=0.03, rises=0.6):
    """A bubble that closes in water: a drop's note, which rises as it dies."""
    count = length(dies * 6)
    t = seconds(count)
    turned = pitch * (t + rises * t * t / (2 * dies * 3))
    return np.sin(TAU * turned) * np.exp(-t / dies) * np.clip(t / 0.0015, 0, 1)


def bubbles(rng, low, high, many=24):
    """Kernels for a shower of bubbles: small ones are high and short."""
    pitches = np.exp(rng.uniform(np.log(low), np.log(high), many))
    return [bubble(p, 9 / p + 0.003, rng.uniform(0.2, 1.0)) * (low / p) ** 0.3 for p in pitches]


# --- voices

def voice(pitches, partials=(1.0,), breath=None):
    """A note whose pitch is given for each sample; partials are how loud each multiple of it is
    (numbers, or arrays), breath a noise mixed around it."""
    phase = TAU * np.cumsum(pitches) / RATE
    made = np.zeros(len(pitches))
    for n, loud in enumerate(partials, 1):
        made += np.sin(n * phase) * loud * (pitches * n < RATE * 0.45)
    if breath is not None:
        made += np.sin(phase) * breath
    return made


# --- where it is

def place(signal, pan=0.0):
    """On two channels: pan -1 left, 1 right."""
    turn = (np.clip(pan, -1, 1) + 1) * np.pi / 4
    return np.stack([signal * np.cos(turn), signal * np.sin(turn)], axis=-1)


def surroundings(rng, count, lasts=0.5, dull=3500, first=0.02, channels=2, thickness=1.0):
    """What the place sends back of a sound: an array to use with inside()."""
    t = np.maximum(seconds(count) - first, 0)
    made = noise(rng, count, band(150, dull, 1), channels).reshape(count, channels)
    dense = rng.random((count, channels)) < thickness
    made = made * dense * (np.exp(-t / (lasts / 3)) * (t > 0))[:, None]
    return made / np.sqrt(np.sum(made ** 2, axis=0)).mean()


def inside(signal, answer, share):
    """The signal with share of what the place sends back; in a loop it goes round."""
    wide = signal if signal.ndim == 2 else np.stack([signal] * answer.shape[1], axis=-1)
    wet = np.stack([convolve(wide[:, c], answer[:, c]) for c in range(answer.shape[1])], axis=-1)
    return wide + wet * share


def onto(made, what, at=0.0, gain=1.0):
    """Mixes a sound into a loop, at seconds after its start; past the end, back at the start."""
    first = int(at * RATE)
    index = np.arange(first, first + len(what)) % len(made)
    np.add.at(made, index, what * gain)
    return made


def trimmed(made, floor=0.001, tail=0.02):
    """Without the silence at its end, which is let down gently."""
    loud = np.abs(made).reshape(len(made), -1).max(axis=1)
    last = np.flatnonzero(loud > loud.max() * floor)[-1] + 1
    kept = made[:min(last + length(tail), len(made))].copy()
    fall = np.linspace(1, 0, min(length(tail), len(kept))) ** 2
    kept[-len(fall):] *= fall if kept.ndim == 1 else fall[:, None]
    return kept
