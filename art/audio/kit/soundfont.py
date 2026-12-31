"""Takes single notes out of a SoundFont, a file that holds a whole band of recorded instruments, and saves them as .wav.

A SoundFont keeps only the start of each note and a stretch of it that may be repeated for as long as the key is held.
Here that stretch is repeated, with soft joins, so every note is long enough to be played like any other recording.
"""
import struct
import wave

import numpy as np

KEYS, LOOPS, SAMPLE, ROOT = 43, 54, 53, 58  # What the numbers in the file stand for.
NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def _tables(data):
    """Where each table of the file starts and ends."""
    out, at = {}, 12
    while at < len(data) - 8:
        size = struct.unpack_from("<I", data, at + 4)[0]
        inside = at + 12
        while inside < at + 8 + size:
            n = struct.unpack_from("<I", data, inside + 4)[0]
            out[bytes(data[inside:inside + 4]).decode()] = (inside + 8, inside + 8 + n)
            inside += 8 + n + (n & 1)
        at += 8 + size + (size & 1)
    return out


def _longer(x, begin, end, rate, wanted, dies):
    """Repeats x[begin:end] until the note lasts `wanted` seconds. `dies` is how long it takes to fall by 60 dB."""
    lap = min(int(0.06 * rate), (end - begin) // 3, begin)
    out, part = [x[:end]], x[begin - lap:end]
    ramp = np.linspace(0, np.pi / 2, lap)
    have = end
    while have < wanted * rate:
        out[-1] = np.concatenate([out[-1][:-lap], out[-1][-lap:] * np.cos(ramp) ** 2 + part[:lap] * np.sin(ramp) ** 2])
        out.append(part[lap:])
        have += len(part) - lap
    y = np.concatenate(out)
    if dies:
        y = y * np.where(np.arange(len(y)) < end, 1, np.exp(-6.9 * np.maximum(np.arange(len(y)) - end, 0) / rate / dies))
    return y[:int(wanted * rate)]


def save_notes(file, wanted, home):
    """`wanted` says which instruments: {folder: (name in the file, seconds, dies)}."""
    data = memoryview(file.read_bytes())
    t = _tables(data)
    rows = lambda name, shape: list(struct.iter_unpack(shape, data[slice(*t[name])]))
    text = lambda b: b.split(b"\0")[0].decode("latin1")
    instruments, samples = rows("inst", "<20sH"), rows("shdr", "<20sIIIIIBbHH")
    zones, settings = rows("ibag", "<HH"), rows("igen", "<H2s")
    sound = np.frombuffer(data[slice(*t["smpl"])], "<i2")
    for folder, (name, length, dies) in wanted.items():
        k = next(k for k, i in enumerate(instruments) if text(i[0]) == name)
        done = set()
        for z in range(instruments[k][1], instruments[k + 1][1]):
            g = dict(settings[zones[z][0]:zones[z + 1][0]])
            if SAMPLE not in g:
                continue
            number = lambda key, other: struct.unpack("<H", g[key])[0] if key in g else other
            called, a, b, begin, end, rate, root = samples[number(SAMPLE, 0)][:7]
            root, side = number(ROOT, root), {"(L)": "left-", "(R)": "right-"}.get(text(called)[-3:], "")
            to = home / folder / f"{side}{NAMES[root % 12]}{root // 12 - 1}.wav"
            if to in done:
                continue
            done.add(to)
            x = sound[a:b].astype(np.float64)
            y = _longer(x, begin - a, end - a, rate, length, dies) if number(LOOPS, 0) & 1 else x
            to.parent.mkdir(parents=True, exist_ok=True)
            with wave.open(str(to), "wb") as w:
                w.setnchannels(1), w.setsampwidth(2), w.setframerate(rate)
                w.writeframes(np.clip(np.round(y), -32768, 32767).astype("<i2").tobytes())
