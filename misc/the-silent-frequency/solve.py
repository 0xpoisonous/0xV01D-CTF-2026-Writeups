#!/usr/bin/env python3
"""The Silent Frequency: read bits from two FFT magnitude rings and decrypt AES-GCM."""

from pathlib import Path

import numpy as np
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from PIL import Image

HERE = Path(__file__).resolve().parent
N = 1024


def ring_bits(mag, radius, count):
    """Read one bit per angle by comparing magnitude at radius-2 and radius+2."""
    bits = np.zeros(count, dtype=np.uint8)
    for i in range(count):
        theta = np.pi * (i + 0.5) / count
        x1 = int(round((radius - 2) * np.cos(theta)))
        y1 = int(round((radius - 2) * np.sin(theta)))
        x2 = int(round((radius + 2) * np.cos(theta)))
        y2 = int(round((radius + 2) * np.sin(theta)))
        bits[i] = mag[y1 % N, x1 % N] > mag[y2 % N, x2 % N]
    return np.packbits(bits).tobytes()


def main():
    image = np.asarray(
        Image.open(HERE / "beneath_the_surface.png").convert("RGB"),
        dtype=np.float64,
    )
    assert image.shape == (N, N, 3), image.shape

    # fft2 has DC at [0, 0]. The ring bits use that centre without fftshift.
    mag = np.abs(np.fft.fft2(image, axes=(0, 1)))
    key = ring_bits(mag[:, :, 1], 300, 256)   # 256 bits -> 32-byte AES-256 key
    blob = ring_bits(mag[:, :, 0], 420, 512)  # 512 bits -> 64 bytes

    print(f"green ring: {len(key)} bytes")
    print(f"red ring:   {len(blob)} bytes (nonce 12, ciphertext+tag {len(blob) - 12})")

    plain = AESGCM(key).decrypt(blob[:12], blob[12:], None)
    flag = plain.rstrip(b"\x00").decode()
    print(f"plaintext:  {len(plain)} bytes (trailing NUL padding removed)")
    assert flag.startswith("0xV01D{") and flag.endswith("}")
    print(flag)


if __name__ == "__main__":
    main()
