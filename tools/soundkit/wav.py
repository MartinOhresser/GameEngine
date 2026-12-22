"""Writes and reads .wav files: 16 bits as they are, or IMA ADPCM, four times smaller, which the
engine reads as it reads any .wav (SDL decodes it when the game loads)."""
import struct

import numpy as np

from .dsp import RATE

STEPS = np.array([
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66,
    73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449,
    494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272,
    2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493,
    10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767])
MOVES = np.array([-1, -1, -1, -1, 2, 4, 6, 8])
BLOCK = 476                          # bytes of a block, for each channel
BLOCK_SAMPLES = (BLOCK - 4) * 2 + 1  # what it holds, 945: a loop is a whole number of these


def whole(count):
    """The nearest length that fills its blocks: the one to give a loop. (A product of small
    numbers, so that its Fourier transform is quick.)"""
    def rough(blocks):
        for factor in (2, 3, 5, 7):
            while blocks % factor == 0:
                blocks //= factor
        return blocks > 1
    blocks = max(round(count / BLOCK_SAMPLES), 1)
    while rough(blocks):
        blocks += 1
    return blocks * BLOCK_SAMPLES


def _grow(codes, at, index):
    """One step of the decoder, on arrays."""
    step, size = STEPS[index], codes & 7
    change = (step >> 3) + ((size & 1) * (step >> 2)) + (((size >> 1) & 1) * (step >> 1)) + (
        (size >> 2) * step)
    at = np.clip(np.where(codes & 8, at - change, at + change), -32768, 32767)
    return at, np.clip(index + MOVES[size], 0, 88)


def _encode(samples):
    """samples: (blocks, channels, BLOCK_SAMPLES) of 16 bits. The start step of each block is the
    best of several tries. Returns (first index, codes)."""
    tries = np.arange(0, 89, 8)
    shape = (len(tries),) + samples.shape[:2]
    at = np.broadcast_to(samples[None, :, :, 0], shape).astype(np.int64)
    index = np.broadcast_to(tries[:, None, None], shape).copy()
    codes = np.zeros(shape + (BLOCK_SAMPLES - 1,), np.uint8)
    wrong = np.zeros(shape)
    for n in range(1, BLOCK_SAMPLES):
        off = samples[None, :, :, n] - at
        size = np.minimum(np.abs(off) * 8 // STEPS[index] // 2, 7)
        code = np.where(off < 0, 8, 0) + size
        at, index = _grow(code, at, index)
        codes[..., n - 1] = code
        wrong += (samples[None, :, :, n] - at) ** 2.0
    best = wrong.argmin(axis=0)
    rows, columns = np.indices(best.shape)
    return tries[best], codes[best, rows, columns]


def _chunk(name, data):
    return name + struct.pack("<I", len(data)) + data + b"\0" * (len(data) % 2)


def _file(form, data):
    body = b"WAVE" + b"".join((_chunk(b"fmt ", form[0]), *form[1:], _chunk(b"data", data)))
    return b"RIFF" + struct.pack("<I", len(body)) + body


def pcm(made):
    """The bytes of a .wav of 16 bits."""
    made = made.reshape(len(made), -1)
    channels = made.shape[1]
    data = np.round(np.clip(made, -1, 1) * 32767).astype("<i2").tobytes()
    form = struct.pack("<HHIIHH", 1, channels, RATE, RATE * channels * 2, channels * 2, 16)
    return _file((form,), data)


def adpcm(made):
    """The bytes of a .wav of 4 bits a sample. Its end is filled with silence up to a whole
    block."""
    made = made.reshape(len(made), -1)
    channels = made.shape[1]
    blocks = -(-len(made) // BLOCK_SAMPLES)
    filled = np.zeros((blocks * BLOCK_SAMPLES, channels))
    filled[:len(made)] = made
    samples = np.round(np.clip(filled, -1, 1) * 32767).astype(np.int64)
    samples = samples.reshape(blocks, BLOCK_SAMPLES, channels).transpose(0, 2, 1)
    index, codes = _encode(samples)
    heads = np.zeros((blocks, channels, 4), np.uint8)
    heads[..., :2] = samples[..., 0].astype("<i2")[..., None].view(np.uint8)
    heads[..., 2] = index
    pairs = codes[..., ::2] | (codes[..., 1::2] << 4)
    # Four bytes of one channel, then four of the next.
    words = pairs.reshape(blocks, channels, -1, 4).transpose(0, 2, 1, 3).reshape(blocks, -1)
    data = np.concatenate([heads.reshape(blocks, -1), words], axis=1).tobytes()
    align = BLOCK * channels
    form = struct.pack("<HHIIHHHH", 0x11, channels, RATE, RATE * align // BLOCK_SAMPLES, align, 4,
                       2, BLOCK_SAMPLES)
    fact = _chunk(b"fact", struct.pack("<I", blocks * BLOCK_SAMPLES))
    return _file((form, fact), data)


def read(data):
    """The samples of a .wav made here: (count, channels)."""
    at, form, body = 12, b"", b""
    while at + 8 <= len(data):
        name, size = data[at:at + 4], struct.unpack_from("<I", data, at + 4)[0]
        if name == b"fmt ":
            form = data[at + 8:at + 8 + size]
        elif name == b"data":
            body = data[at + 8:at + 8 + size]
        at += 8 + size + size % 2
    kind, channels = struct.unpack_from("<HH", form)
    if kind == 1:
        return np.frombuffer(body, "<i2").reshape(-1, channels) / 32767
    blocks = np.frombuffer(body, np.uint8).reshape(-1, BLOCK * channels)
    heads = blocks[:, :4 * channels].reshape(-1, channels, 4)
    at = heads[..., :2].copy().view("<i2")[..., 0].astype(np.int64)
    index = heads[..., 2].astype(np.int64)
    pairs = blocks[:, 4 * channels:].reshape(len(blocks), -1, channels, 4)
    pairs = pairs.transpose(0, 2, 1, 3).reshape(len(blocks), channels, -1)
    made = np.zeros((len(blocks), channels, BLOCK_SAMPLES))
    made[..., 0] = at
    for n in range(1, BLOCK_SAMPLES):
        code = (pairs[..., (n - 1) // 2] >> (4 * ((n - 1) % 2))) & 15
        at, index = _grow(code.astype(np.int64), at, index)
        made[..., n] = at
    return made.transpose(0, 2, 1).reshape(-1, channels) / 32767
