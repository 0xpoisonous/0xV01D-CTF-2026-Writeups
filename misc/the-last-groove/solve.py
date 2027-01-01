#!/usr/bin/env python3
"""The Last Groove: sample the spiral's radial displacement and build its spectrogram."""

import time
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
N, M = 150, 800
R0, R1 = 920.0, 220.0
TOTAL = N * M
FS = 12000
CX = CY = 999.5


def bilinear(gray, x, y):
    x0 = np.floor(x).astype(np.int32)
    y0 = np.floor(y).astype(np.int32)
    fx = (x - x0).astype(np.float32)
    fy = (y - y0).astype(np.float32)
    return (
        gray[y0, x0] * (1 - fx) * (1 - fy)
        + gray[y0, x0 + 1] * fx * (1 - fy)
        + gray[y0 + 1, x0] * (1 - fx) * fy
        + gray[y0 + 1, x0 + 1] * fx * fy
    )


def radial_displacement(gray):
    """Return d(i) for every mark of the spiral in liner_notes.txt."""
    i = np.arange(TOTAL, dtype=np.float64)
    theta = 2 * np.pi * i / M
    r_base = R0 - (R0 - R1) * i / TOTAL
    offsets = np.arange(-2.3, 2.301, 0.1, dtype=np.float32)
    radius = r_base[:, None] + offsets[None, :]
    x = CX + radius * np.cos(theta)[:, None]
    y = CY + radius * np.sin(theta)[:, None]
    profile = bilinear(gray, x, y)
    weight = np.clip(profile - 23.0, 0.0, None)
    return (weight * offsets[None, :]).sum(1) / np.maximum(weight.sum(1), 1e-6)


def band_energy(signal, lo, hi):
    power = np.abs(np.fft.rfft(signal)) ** 2
    freq = np.fft.rfftfreq(len(signal), 1 / FS)
    return float(power[(freq >= lo) & (freq < hi)].sum() / len(signal) ** 2)


def make_spectrogram(signal):
    nfft, hop = 512, 8
    window = np.hanning(nfft)
    frames = np.lib.stride_tricks.sliding_window_view(signal, nfft)[::hop]
    spec = np.abs(np.fft.rfft(frames * window, axis=1)).T
    freq = np.fft.rfftfreq(nfft, 1 / FS)
    band = (freq >= 2400) & (freq <= 3300)
    spec = spec[band]

    median = np.median(spec, axis=1, keepdims=True)
    mad = np.median(np.abs(spec - median), axis=1, keepdims=True)
    zscore = np.clip((spec - median) / (1.4826 * mad + 1e-9), 0, 8) / 8.0

    times = (np.arange(zscore.shape[1]) * hop + nfft / 2) / FS
    keep = (times >= 1.45) & (times <= 8.55)
    image = (zscore[::-1, keep] * 255).astype(np.uint8)
    im = Image.fromarray(image, "L")
    im = im.resize((int(im.width * 1.2), im.height * 4), Image.Resampling.BICUBIC)
    im.save(HERE / "spectrogram.png")
    print(f"spectrogram.png: {im.width} x {im.height}; time 1.45-8.55 s, band 2400-3300 Hz")


def main():
    start = time.time()
    rgb = np.asarray(Image.open(HERE / "record.png").convert("RGB"), dtype=np.float32)
    assert rgb.shape == (2000, 2000, 3), rgb.shape
    gray = rgb.mean(2)

    d = radial_displacement(gray).astype(np.float64)
    print(f"d(i): {len(d)} samples at {FS} Hz = {len(d) / FS:.1f} s (took {time.time() - start:.1f}s)")

    matrix = d.reshape(N, M)
    bias = matrix.mean(axis=0)
    clean = (matrix - bias).reshape(-1)
    print(f"0-100 Hz energy: raw {band_energy(d, 0, 100):.5f} -> debiased {band_energy(clean, 0, 100):.5f}")

    make_spectrogram(clean)
    print("read the bright glyphs in spectrogram.png left to right")


if __name__ == "__main__":
    main()
