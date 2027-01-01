---
title: "The Last Groove"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: misc
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{th3_gr00v3_r3m3mb3rs_th1s_s0ng}"
---

# The Last Groove

**Category:** Misc  
**Team:** mast3rm1nds · **Author:** 0xpoisonous  
**Flag:** `0xV01D{th3_gr00v3_r3m3mb3rs_th1s_s0ng}`

## Summary

The handout has [record.png](record.png), a 2000 x 2000 image of a vinyl disc, and [liner_notes.txt](liner_notes.txt). The notes describe one spiral of 150 turns with 800 marks per turn: 120000 marks, played as 10.0 s of 12000 samples/s mono PCM. The radius of mark `i` is `r(i) = r_base(i) + d(i)`, where `d(i)` is the signal.

We sample the brightness around the expected spiral radius, take a radial centroid to get `d(i)`, subtract the per-angle rendering bias, and make a spectrogram. The spectrogram contains blocky text that reads as the flag.

## Spiral geometry

The liner notes give:

```text
N = 150 turns, M = 800 marks per turn
R0 = 920, R1 = 220 (pixels from center)
theta(i) = 2*pi*i/M
r_base(i) = R0 - (R0-R1)*i/(N*M)
r(i) = r_base(i) + d(i)
x = cx + r(i)*cos(theta(i)), y = cy + r(i)*sin(theta(i))
```

`N*M = 120000`, so `i = 0 .. 119999`. A centre scan over the mean sampled brightness put the centre at `(cx, cy) = (999.5, 999.5)`. The centre matters because the samples are sub-pixel offsets around the radius where the groove sits.

## Step 1 - Recover d(i)

[solve.py](solve.py) converts the RGB image to grayscale (`mean(2)`) and, for every mark, samples a radial strip at `r_base(i) + offset` for `offset = -2.3 .. +2.3` in steps of 0.1. Interpolation is bilinear.

The groove is brighter than its surroundings, so use brightness above 23 as the run weight:

```python
weight = np.clip(profile - 23.0, 0, None)
d = (weight * offset).sum() / np.maximum(weight.sum(), 1e-6)
```

This is a sub-pixel radial centroid, not a pixel lookup. It gives 120000 `d(i)` values: exactly one 10-second waveform at 12000 Hz.

## Step 2 - Remove the per-angle bias

The raw `d(i)` has a large repeating pattern that hides the message. The angles repeat every 800 samples: for a fixed angle index `m`, all 150 turns use the same `theta = 2*pi*m/800`. Reshape `d` to `(150, 800)`, average over the 150 turns for each column, and subtract that column mean from every turn.

This removes a fixed angular rendering bias. The energy in the 0-100 Hz band drops from `0.0177` to `0.00021`, which makes the real signal visible.

## Step 3 - Read the spectrogram

We treat the debiased 120000 values as the 12 kHz PCM waveform and compute an STFT: 512-sample Hann window, hop 8. Restrict the display to 2400-3300 Hz and normalise each frequency row across time with its median and MAD:

```python
z = (magnitude - median) / (1.4826 * MAD)
```

Clipping `z` to 0-8 and expanding the image reveals text at roughly 2537-2880 Hz between 1.50 s and 8.46 s. The generated image is [spectrogram.png](spectrogram.png). It shows five blocky leet words. Four underscore bars separate words of about 3 / 6 / 9 / 4 / 4 letters.

Reading the glyphs left to right gives:

```text
th3_gr00v3_r3m3mb3rs_th1s_s0ng
```

Wrapping it in the challenge format:

```text
0xV01D{th3_gr00v3_r3m3mb3rs_th1s_s0ng}
```

The final transcription is a visual read of the spectrogram; [solve.py](solve.py) produces that image and stops there.

## Reproduce

Requires Python 3 with `numpy` and `Pillow`.

```text
python solve.py

d(i): 120000 samples at 12000 Hz = 10.0 s
0-100 Hz energy: raw 0.01768 -> debiased 0.00021
spectrogram.png: 12781 x 152; time 1.45-8.55 s, band 2400-3300 Hz
read the bright glyphs in spectrogram.png left to right
```
