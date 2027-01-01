---
title: "The Silent Frequency"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: misc
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{b3l0w_th3_v1s1bl3_5p3ctrum}"
---

# The Silent Frequency

**Category:** Misc  
**Team:** mast3rm1nds · **Author:** 0xpoisonous  
**Flag:** `0xV01D{b3l0w_th3_v1s1bl3_5p3ctrum}`

## Summary

We get one file: [beneath_the_surface.png](beneath_the_surface.png), a 1024 x 1024 RGB ocean image. The description says the author "stopped looking at the colors and started examining the frequencies" and left the findings "somewhere beneath the surface". That points at the 2D Fourier transform, not the pixel values.

Two rings in the FFT magnitude carry data. The green ring gives a 32-byte AES-256 key. The red ring gives a 12-byte nonce, ciphertext, and a 16-byte GCM tag. AES-GCM decrypts to the flag.

## Finding the rings

Compute a 2D FFT for each colour channel and take the magnitude:

```python
mag = np.abs(np.fft.fft2(image, axes=(0, 1)))
```

No `fftshift` is needed: the DC term is at index `[0, 0]`. The informative structures are circular:

- green channel, radius 300, 256 samples;
- red channel, radius 420, 512 samples.

For a ring with radius `r` and `n` samples, take `theta_i = pi * (i + 0.5) / n` for `i = 0 .. n-1`. At each angle, compare the magnitude at `r - 2` with the magnitude at `r + 2`:

```python
x1 = int(round((r - 2) * np.cos(theta)))
y1 = int(round((r - 2) * np.sin(theta)))
x2 = int(round((r + 2) * np.cos(theta)))
y2 = int(round((r + 2) * np.sin(theta)))
bit = int(mag[y1 % 1024, x1 % 1024] > mag[y2 % 1024, x2 % 1024])
```

`np.packbits` turns each 8 bits into one byte (MSB first). The half circle is enough because the FFT of a real image has a symmetric magnitude spectrum.

## Decoding the rings

The full sampler and decryption are in [solve.py](solve.py).

- Green ring: 256 bits -> 32 bytes -> the AES-256 key.
- Red ring: 512 bits -> 64 bytes -> `nonce(12) || ciphertext(36) || tag(16)`.

Decrypt with `cryptography.hazmat.primitives.ciphers.aead.AESGCM`:

```python
key = ring_bits(mag[:, :, 1], 300, 256)
blob = ring_bits(mag[:, :, 0], 420, 512)
plain = AESGCM(key).decrypt(blob[:12], blob[12:], None)
flag = plain.rstrip(b"\x00").decode()
```

The plaintext is 36 bytes: the 34-character flag followed by two NUL padding bytes. Removing those leaves:

```text
0xV01D{b3l0w_th3_v1s1bl3_5p3ctrum}
```

## Reproduce

Requires Python 3 with `numpy`, `Pillow`, and `cryptography`.

```text
python solve.py

green ring: 32 bytes
red ring:   64 bytes (nonce 12, ciphertext+tag 52)
plaintext:  36 bytes (trailing NUL padding removed)
0xV01D{b3l0w_th3_v1s1bl3_5p3ctrum}
```
