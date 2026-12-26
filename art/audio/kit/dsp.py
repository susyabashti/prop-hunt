"""Sound-shaping tools. Every signal is a float64 array at 48 kHz: (n,) for mono, (n, 2) for stereo."""
import subprocess
from pathlib import Path

import numpy as np
from scipy import signal

SR = 48000


def seconds(s):
    return int(round(s * SR))


def db(v):
    return 10 ** (v / 20)


def to_db(v):
    return 20 * np.log10(np.maximum(v, 1e-9))


# --- Files ---

def read(path, mono=True):
    """Any audio file, converted to 48 kHz."""
    channels = ["-ac", "1"] if mono else ["-ac", "2"]
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), *channels, "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).astype(np.float64)
    return x if mono else x.reshape(-1, 2)


def write(path, x, codec):
    """Saves as .ogg for the game, .mp3 for web pages or .wav for checks."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    channels = 1 if x.ndim == 1 else x.shape[1]
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", str(channels), "-i", "-",
                    "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact", *codec, str(path)],
                   input=np.asarray(x, np.float32).tobytes(), check=True)


OGG = ["-c:a", "libvorbis", "-q:a", "6"]
MP3 = ["-c:a", "libmp3lame", "-b:a", "160k"]
WAV = ["-c:a", "pcm_s16le"]


# --- Building blocks ---

def silence(s):
    return np.zeros(seconds(s))


def clock(s):
    return np.arange(seconds(s)) / SR


def noise(s, rng, colour=0.0):
    """Hiss. colour 0 is white, -3 falls 3 dB per octave (pink), -6 is brown."""
    n = seconds(s)
    if not colour:
        return rng.standard_normal(n)
    spectrum = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    spectrum *= np.maximum(f, 20) ** (colour / 6.0206)
    x = np.fft.irfft(spectrum, n)
    return x / (x.std() + 1e-12)


def tone(freq, s=None, phase=0.0):
    """A sine that follows `freq`, which is a number or one value per sample."""
    f = np.full(seconds(s), float(freq)) if np.isscalar(freq) else np.asarray(freq, float)
    return np.sin(phase + 2 * np.pi * np.cumsum(f) / SR)


def curve(points, s, kind="smooth"):
    """A line through (time, value) points. smooth eases, exp bends for pitch, line is straight."""
    t, times, values = clock(s), np.array([p[0] for p in points], float), np.array([p[1] for p in points], float)
    if kind == "exp":
        return np.exp(np.interp(t, times, np.log(values)))
    if kind == "smooth":
        i = np.clip(np.searchsorted(times, t, side="right") - 1, 0, len(times) - 2)
        u = np.clip((t - times[i]) / np.maximum(times[i + 1] - times[i], 1e-9), 0, 1)
        u = u * u * (3 - 2 * u)
        return values[i] + (values[i + 1] - values[i]) * u
    return np.interp(t, times, values)


def decay(s, t60, attack=0.0005):
    """Rises over `attack` and then falls by 60 dB every `t60` seconds."""
    t = clock(s)
    return np.minimum(t / attack, 1) * np.exp(-6.9078 * np.maximum(t - attack, 0) / t60)


def place(length, *parts):
    """Lays (time, signal, gain) parts over silence. `length` is in seconds."""
    stereo = any(p[1].ndim == 2 for p in parts)
    out = np.zeros((seconds(length), 2) if stereo else seconds(length))
    for at, x, gain in parts:
        i = seconds(at)
        x = x[max(0, -i):]
        i = max(i, 0)
        n = min(len(x), len(out) - i)
        if n <= 0:
            continue
        x = x[:n] * gain
        out[i:i + n] += x[:, None] if stereo and x.ndim == 1 else x
    return out


# --- Filters ---

def _along(sos, x):
    return signal.sosfilt(sos, x, axis=0)


def lowpass(x, f, order=2):
    return _along(signal.butter(order, min(f, SR * 0.49), "low", fs=SR, output="sos"), x)


def highpass(x, f, order=2):
    return _along(signal.butter(order, f, "high", fs=SR, output="sos"), x)


def bandpass(x, lo, hi, order=2):
    return _along(signal.butter(order, [lo, min(hi, SR * 0.49)], "band", fs=SR, output="sos"), x)


def _biquad(b, a, x):
    return signal.lfilter(np.array(b) / a[0], np.array(a) / a[0], x, axis=0)


def bell(x, f, gain_db, q=1.0):
    a, w = 10 ** (gain_db / 40), 2 * np.pi * f / SR
    al, c = np.sin(w) / (2 * q), np.cos(w)
    return _biquad([1 + al * a, -2 * c, 1 - al * a], [1 + al / a, -2 * c, 1 - al / a], x)


def shelf(x, f, gain_db, high=False):
    a, w = 10 ** (gain_db / 40), 2 * np.pi * f / SR
    c, s = np.cos(w), 1 if not high else -1
    al = np.sin(w) / 2 * np.sqrt(2)
    r = 2 * np.sqrt(a) * al
    b = [a * ((a + 1) - s * (a - 1) * c + r), s * 2 * a * ((a - 1) - s * (a + 1) * c), a * ((a + 1) - s * (a - 1) * c - r)]
    d = [(a + 1) + s * (a - 1) * c + r, s * -2 * ((a - 1) + s * (a + 1) * c), (a + 1) + s * (a - 1) * c - r]
    return _biquad(b, d, x)


def resonate(x, f, q):
    """One ringing peak at `f`, unity gain at the peak."""
    b, a = signal.iirpeak(f, q, fs=SR)
    return signal.lfilter(b, a, x, axis=0)


def sweep_band(x, centre, width=0.35, block=256):
    """A band-pass whose centre follows `centre` (one value per sample). Used for breath and swishes."""
    out, n = np.zeros(len(x) + block * 4), len(x)
    window = np.hanning(block * 2)
    f = np.fft.rfftfreq(block * 4, 1 / SR)
    for i in range(0, n, block):
        piece = x[i:i + block * 2]
        c = max(centre[min(i + block, n - 1)], 30)
        shape = np.exp(-0.5 * (np.log2(np.maximum(f, 1) / c) / width) ** 2)
        y = np.fft.irfft(np.fft.rfft(piece * window[:len(piece)], block * 4) * shape)
        m = min(len(y), len(out) - i)
        out[i:i + m] += y[:m]
    return out[:n]


# --- Shape and level ---

def fade(x, begin=0.0, end=0.0):
    x = x.copy()
    a, b = seconds(begin), seconds(end)
    ramp = (lambda r: r[:, None]) if x.ndim == 2 else (lambda r: r)
    if a:
        x[:a] *= ramp(np.sin(np.linspace(0, np.pi / 2, a)) ** 2)
    if b:
        x[-b:] *= ramp(np.cos(np.linspace(0, np.pi / 2, b)) ** 2)
    return x


def varispeed(x, ratio):
    """Plays faster and higher (ratio above 1) or slower and lower, like tape."""
    n = int(len(x) / ratio)
    at = np.arange(n) * ratio
    if ratio > 1:
        x = lowpass(x, 0.46 * SR / ratio, 6)
    i = at.astype(int)
    u = at - i
    p = np.pad(x, [(1, 3)] + [(0, 0)] * (x.ndim - 1))
    if x.ndim == 2:
        u = u[:, None]
    a, b, c, d = p[i], p[i + 1], p[i + 2], p[i + 3]
    return b + 0.5 * u * (c - a + u * (2 * a - 5 * b + 4 * c - d + u * (3 * (b - c) + d - a)))


def semitones(x, n):
    return varispeed(x, 2 ** (n / 12))


def drive(x, amount):
    """Soft saturation. Adds weight and catches peaks. Full scale stays full scale."""
    return np.tanh(x * amount) / np.tanh(amount)


def onset(x, share=0.25):
    """Where a sound begins."""
    return int(np.argmax(np.abs(x) > peak(x) * share))


def follow(x, attack, release):
    """How loud the signal is from moment to moment."""
    m = np.abs(x) if x.ndim == 1 else np.abs(x).max(1)
    step = 32
    m = np.pad(m, (0, -len(m) % step)).reshape(-1, step).max(1)
    up, down = np.exp(-step / (attack * SR)), np.exp(-step / (release * SR))
    out, v = np.empty(len(m)), 0.0
    for i, p in enumerate(m):
        v = p + (v - p) * (up if p > v else down)
        out[i] = v
    n = len(x)
    return np.interp(np.arange(n), np.arange(len(out)) * step + step / 2, out)


def squash(x, threshold_db, ratio, attack=0.002, release=0.08):
    """Turns loud moments down, so the quieter detail can be brought up."""
    over = np.maximum(to_db(follow(x, attack, release)) - threshold_db, 0)
    g = db(-over * (1 - 1 / ratio))
    return x * (g if x.ndim == 1 else g[:, None])


def lift(x, floor_db, amount, release=0.03):
    """Brings up everything quieter than the peak: how recordings of loud things get their body back."""
    level = to_db(follow(x, 0.0005, release))
    under = np.clip(level.max() - level, 0, -floor_db)
    g = db(under * amount)
    return x * (g if x.ndim == 1 else g[:, None])


def peak(x):
    return float(np.abs(x).max()) if len(x) else 0.0


def limit(x, ceiling_db=-1.0, look=0.0015, release=0.05):
    """Holds peaks under the ceiling without clipping."""
    top = db(ceiling_db)
    m = np.abs(x) if x.ndim == 1 else np.abs(x).max(1)
    if m.max() <= top:
        return x
    need = np.minimum(1, top / np.maximum(m, 1e-9))
    n = seconds(look)
    from scipy.ndimage import minimum_filter1d
    held = minimum_filter1d(need, 2 * n + 1)
    k = np.exp(-1 / (release * SR))
    env, v = np.empty(len(held)), 1.0
    for i, g in enumerate(held):
        v = g if g < v else g + (v - g) * k
        env[i] = v
    env = np.minimum(np.convolve(np.pad(env, (n, n), mode="edge"), np.hanning(2 * n + 1) / np.hanning(2 * n + 1).sum(), "valid"), 1)
    y = x * (env if x.ndim == 1 else env[:, None])
    return np.clip(y, -top, top)


# The ear hears highs louder than lows. This is the standard weighting for that (ITU BS.1770).
_K1 = signal.tf2sos([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, 0.73248077421585])
_K2 = signal.tf2sos([1, -2, 1], [1, -1.99004745483398, 0.99007225036621])


def loudness(x, window=0.1):
    """The loudest `window` seconds as the ear hears it, in LUFS. For short sounds."""
    y = _along(np.vstack([_K1, _K2]), np.vstack([x[:, None] if x.ndim == 1 else x, np.zeros((seconds(window), 1 if x.ndim == 1 else 2))]))
    power = (y ** 2).sum(1)
    n = seconds(window)
    total = np.cumsum(np.concatenate([[0], power]))
    return float(-0.691 + 10 * np.log10(max((total[n:] - total[:-n]).max() / n, 1e-12)))


def loudness_overall(x):
    """Average loudness with silence left out, in LUFS. For music and ambience."""
    y = _along(np.vstack([_K1, _K2]), x[:, None] if x.ndim == 1 else x)
    n, hop = seconds(0.4), seconds(0.1)
    p = np.array([(y[i:i + n] ** 2).mean(0).sum() for i in range(0, max(len(y) - n, 1), hop)])
    l = -0.691 + 10 * np.log10(np.maximum(p, 1e-12))
    p = p[l > -70]
    if not len(p):
        return -120.0
    gate = -0.691 + 10 * np.log10(p.mean()) - 10
    return float(-0.691 + 10 * np.log10(p[-0.691 + 10 * np.log10(p) > gate].mean()))


def finish(x, target, window=0.1, ceiling_db=-1.0, tail_db=-66, end=0.012, front=True):
    """Trims, sets the loudness, holds the peaks and fades out. The last step for every short sound."""
    level = np.abs(x) if x.ndim == 1 else np.abs(x).max(1)
    loud = np.where(level > level.max() * db(tail_db))[0]
    x = x[max(loud[0] - 24, 0) if front else 0:loud[-1] + 1]
    x = fade(x, 0.0004, min(end, len(x) / SR / 4))
    for _ in range(3):  # The limiter lowers loudness a little, so ask again.
        x = limit(x * db(target - loudness(x, window)), ceiling_db)
    return x


# --- Space ---

def room(s, t60, rng, bright=6000, early=(), density=1.0, stereo=True, start=0.004):
    """An echo made from decaying noise that darkens as it fades. `early` adds (time, gain) reflections."""
    n = seconds(s)
    t = np.arange(n) / SR
    out = np.zeros((n, 2 if stereo else 1))
    for c in range(out.shape[1]):
        wet = np.zeros(n)
        for lo, hi, k in ((60, 400, 1.15), (400, 1600, 1.0), (1600, bright, 0.72), (bright, min(bright * 2.4, 20000), 0.42)):
            wet += bandpass(rng.standard_normal(n), lo, hi) * np.exp(-6.9078 * t / (t60 * k)) * (0.35 if lo == bright else 1)
        if density < 1:  # Fewer, separate echoes, as outdoors.
            wet *= lowpass((rng.random(n) < density * 0.02).astype(float), 1800, 1) * 12
        wet *= np.clip((t - start) / 0.01, 0, 1)
        wet /= np.sqrt((wet ** 2).sum()) + 1e-12
        for at, g in early:
            i = seconds(at * (1 + (rng.random() - 0.5) * 0.08))
            if i < n - 64:
                wet[i:i + 64] += np.hanning(64) * g * rng.choice([-1, 1]) / 5
        out[:, c] = wet
    return out if stereo else out[:, 0]


def through(x, echo):
    """Plays `x` in the space described by `echo`."""
    if echo.ndim == 2 and x.ndim == 1:
        x = np.stack([x, x], 1)
    if echo.ndim == 1 and x.ndim == 2:
        echo = np.stack([echo, echo], 1)
    return signal.fftconvolve(x, echo, axes=0)
