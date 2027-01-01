#!/usr/bin/env python3
"""Reconstruct the Part 5 answer for Night Shift — The Missing Ticket.

Usage: python solve.py /path/to/NightShift

NightShift is the extracted challenge folder (it contains raid/quad.raw and
raid/ddrescue.csv). Requires numpy.
"""

import csv
import hashlib
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

READ_ORDER = ("H27", "G10", "C81", "F92")
INDEX = {name: i for i, name in enumerate(READ_ORDER)}
POINTER = {"H27": 201, "G10": 153, "C81": 193, "F92": 230}
REFERENCE_STRIPE = 184
ROWS = 32768
ZONE_A_END = 16384
ZONE_A = [1, 3, 0, 2]
ZONE_B = [2, 1, 0, 3]
BLOCK = 65536
SAMPLE_RATE = 16384
BIT_SAMPLES = 32
# Accepted Part 3 ranges, in playback order.
CART_RANGES = ((81271, 3), (22171, 4), (53042, 2), (12806, 3))
SYNC = bytes.fromhex("55555555d391")


def bank_at(stripe, pos):
    """Read-order bank index at a stripe position (0=parity, 1..3=data)."""
    if stripe < ZONE_A_END:
        return ZONE_A[(pos + stripe) % 4]
    return ZONE_B[(pos - (stripe - ZONE_A_END)) % 4]


def physical_row(stripe, bank):
    return (POINTER[READ_ORDER[bank]] - REFERENCE_STRIPE + stripe) % ROWS


def load_bad_blocks(path):
    bad = set()
    with path.open(newline="") as f:
        for rec in csv.DictReader(f):
            bank = INDEX[rec["serial"]]
            bad.add((bank, int(rec["byte_offset"]) // BLOCK))
    return bad


def read_block(f, bank, row):
    f.seek((bank * ROWS + row) * BLOCK)
    return f.read(BLOCK)


def get_second(f, bad, t):
    """Return (block, was_recovered). Rebuild a bad block from stripe parity."""
    stripe, slot = divmod(t, 3)
    pos = slot + 1
    bank = bank_at(stripe, pos)
    row = physical_row(stripe, bank)
    if (bank, row) not in bad:
        return read_block(f, bank, row), False
    parts = []
    for p in range(4):
        if p == pos:
            continue
        b = bank_at(stripe, p)
        raw = read_block(f, b, physical_row(stripe, b))
        parts.append(np.frombuffer(raw, dtype=np.uint8))
    out = parts[0].copy()
    for arr in parts[1:]:
        out ^= arr
    return out.tobytes(), True


def decode_fsk(raw):
    """Decode the stereo difference channel; return frames by sync sample."""
    pcm = np.frombuffer(raw, dtype="<i2").reshape(-1, 2).astype(np.int64)
    diff = ((pcm[:, 0] - pcm[:, 1]) // 2).astype(np.float64)
    nblocks = len(diff) // BIT_SAMPLES
    spec = np.abs(np.fft.rfft(diff[:nblocks * BIT_SAMPLES].reshape(nblocks, BIT_SAMPLES), axis=1))
    freqs = np.fft.rfftfreq(BIT_SAMPLES, 1.0 / SAMPLE_RATE)
    lo = int(np.argmin(np.abs(freqs - 2048)))
    hi = int(np.argmin(np.abs(freqs - 4096)))
    bits = (spec[:, hi] > spec[:, lo]).astype(np.uint8)

    frames = {}
    for shift in range(8):
        part = bits[shift:]
        part = part[:len(part) // 8 * 8]
        # Wire order is LSB-first; reverse each 8-bit group before packbits.
        packed = np.packbits(part.reshape(-1, 8)[:, ::-1], axis=1).tobytes()
        pos = packed.find(SYNC)
        while pos >= 0:
            tail = packed[pos + 6:pos + 16]
            if len(tail) == 10:
                seq, op, roll, job = struct.unpack("<HBBH", tail[:6])
                crc = struct.unpack("<I", tail[6:10])[0]
                ok = (zlib.crc32(tail[:6]) & 0xFFFFFFFF) == crc
                bitpos = shift + pos * 8
                key = (seq, op, roll, job)
                if key not in frames or bitpos < frames[key][0]:
                    frames[key] = (bitpos, ok)
            pos = packed.find(SYNC, pos + 1)

    rows = [(v[0], k[0], k[1], k[2], k[3], v[1]) for k, v in frames.items()]
    return sorted(rows)


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python solve.py /path/to/NightShift")
    root = Path(sys.argv[1])
    raid = root / "raid" if (root / "raid").is_dir() else root
    bad = load_bad_blocks(raid / "ddrescue.csv")

    raw = bytearray()
    recovered = []
    with (raid / "quad.raw").open("rb") as f:
        for start, count in CART_RANGES:
            for t in range(start, start + count):
                block, was_recovered = get_second(f, bad, t)
                raw += block
                if was_recovered:
                    recovered.append(t)
    raw = bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    hash16 = digest[:16].upper()

    print("recovered seconds:", ",".join(map(str, recovered)))
    print("sha256:", digest)
    print("hash16:", hash16)
    print("frames:")
    print(f"{'time_s':>8} {'sample':>8} {'seq':>5} {'op':<8} {'roll':>4} {'job':>5} crc")

    frames = decode_fsk(raw)
    opname = {1: "prepare", 2: "print", 3: "cancel"}
    for bitpos, seq, op, roll, job, ok in frames:
        print(f"{bitpos * BIT_SAMPLES / SAMPLE_RATE:8.3f} {bitpos * BIT_SAMPLES:8d} "
              f"{seq:5d} {opname.get(op, str(op)):<8} {roll:4d} {job:5d} {'OK' if ok else 'BAD'}")

    canceled = {(roll, job) for _, seq, op, roll, job, ok in frames if ok and op == 3}
    prints = [(b, seq, roll, job) for b, seq, op, roll, job, ok in frames
              if ok and op == 2 and (roll, job) not in canceled]
    bitpos, seq, roll, job = max(prints)
    print(f"last valid, never-canceled print: seq={seq} roll={roll} job={job}")
    print(f"answer: 0xV01D{{{hash16}|{seq}|{roll}|{job}}}")


if __name__ == "__main__":
    main()
