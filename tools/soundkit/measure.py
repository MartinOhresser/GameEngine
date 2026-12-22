"""What an ear would say, in numbers: how loud (ITU-R BS.1770), the highest peak, where its
frequencies are, whether a loop clicks where it comes round."""
import numpy as np

from .dsp import RATE, length, shaped


def _k_weight(f):
    """How loud the ear finds each frequency: deep ones less, high ones a little more."""
    def biquad(b, a, rate=48000):
        z = np.exp(-2j * np.pi * np.minimum(f, rate / 2.001) / rate)
        return np.abs((b[0] + b[1] * z + b[2] * z * z) / (1 + a[0] * z + a[1] * z * z))
    shelf = biquad((1.53512485958697, -2.69169618940638, 1.19839281085285),
                   (-1.69065929318241, 0.73248077421585))
    high = biquad((1.0, -2.0, 1.0), (-1.99004745483398, 0.99007225036621))
    return shelf * high


def _db(power):
    return 10 * np.log10(np.maximum(power, 1e-12))


def loudness(made, whole=False):
    """In LUFS: of all of it (an ambience), or of its loudest 0.4 seconds (an effect)."""
    made = made.reshape(len(made), -1)
    window = length(0.4)
    if not whole:
        made = np.concatenate([made, np.zeros((window, made.shape[1]))])
    power = np.sum(shaped(made, _k_weight) ** 2, axis=1)
    if whole:
        return float(_db(power.mean()) - 0.691)
    total = np.concatenate([[0], np.cumsum(power)])
    return float(_db((total[window:] - total[:-window]).max() / window) - 0.691)


def peak(made):
    """The highest point, in dB under full scale."""
    return float(20 * np.log10(np.abs(made).max() + 1e-12))


def steadiness(made):
    """How many dB between the quietest and the loudest second (between tenths of them)."""
    power = (shaped(made.reshape(len(made), -1), _k_weight) ** 2).sum(axis=1)
    parts = power[:len(power) // RATE * RATE].reshape(-1, RATE).mean(axis=1)
    return float(_db(np.percentile(parts, 90)) - _db(np.percentile(parts, 10)))


def spectrum(made):
    """The share of its power in each octave from 63 Hz to 8 kHz, and its centre in Hz."""
    made = made.reshape(len(made), -1)
    power = (np.abs(np.fft.rfft(made, axis=0)) ** 2).sum(axis=1)
    f = np.fft.rfftfreq(len(made), 1 / RATE)
    total = power.sum() + 1e-20
    octaves = {c: float(power[(f >= c / 2 ** 0.5) & (f < c * 2 ** 0.5)].sum() / total)
               for c in (63, 125, 250, 500, 1000, 2000, 4000, 8000)}
    return octaves, float(np.exp((np.log(np.maximum(f, 20)) * power).sum() / total))


def seam(made):
    """The jump from the end of a loop to its start, against the biggest jumps inside it (their
    99.9th centile): about 1 or less is not heard."""
    made = made.reshape(len(made), -1)
    jumps = np.abs(np.diff(made, 2, axis=0)).max(axis=1)
    around = np.concatenate([made[-2:], made[:2]])
    across = np.abs(np.diff(around, 2, axis=0)).max()
    return float(across / (np.percentile(jumps, 99.9) + 1e-12))


def noise_of(made, kept):
    """How far under the sound what the compression added is, in dB."""
    made = made.reshape(len(made), -1)
    off = kept[:len(made)] - made
    return float(_db(np.mean(made ** 2)) - _db(np.mean(off ** 2)))


def pitch(made, low=60, high=5000):
    """The strongest pitch, in Hz, between low and high."""
    made = made.reshape(len(made), -1).sum(axis=1)
    count = max(len(made) * 4, RATE)
    power = np.abs(np.fft.rfft(made * np.hanning(len(made)), count))
    f = np.fft.rfftfreq(count, 1 / RATE)
    power[(f < low) | (f > high)] = 0
    return float(f[power.argmax()])
