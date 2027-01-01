#!/usr/bin/env python3
"""the loom: recover the torn row of a reversible ring automaton and decode it."""

import itertools
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
W, H = 180, 320


def load_grid():
    rgb = np.asarray(Image.open(HERE / "loom.png").convert("RGB"))
    assert rgb.shape == (H, W, 3), rgb.shape
    colors, grid = np.unique(rgb.reshape(-1, 3), axis=0, return_inverse=True)
    assert len(colors) == 6, len(colors)
    return grid.reshape(H, W).astype(int), colors


def extract_rule(grid):
    """Pool pairs from odd transitions and verify the same map on even transitions."""
    P = {}
    for t in range(1, H - 1, 2):
        for i in range(0, W - 1, 2):
            P[(int(grid[t, i]), int(grid[t, i + 1]))] = (
                int(grid[t + 1, i]),
                int(grid[t + 1, i + 1]),
            )
    assert len(P) == 36 and len(set(P.values())) == 36

    for t in range(0, H - 1, 2):
        for i in range(1, W - 1, 2):
            assert P[(int(grid[t, i]), int(grid[t, i + 1]))] == (
                int(grid[t + 1, i]),
                int(grid[t + 1, i + 1]),
            )
        assert P[(int(grid[t, W - 1]), int(grid[t, 0]))] == (
            int(grid[t + 1, W - 1]),
            int(grid[t + 1, 0]),
        )
    return P


def recover_missing_row(grid, P):
    """The visible row 0 follows the (0,1)-pair phase, so invert that phase on it."""
    inverse = {value: key for key, value in P.items()}
    row = np.empty(W, dtype=int)
    for i in range(0, W, 2):
        row[i], row[i + 1] = inverse[(int(grid[0, i]), int(grid[0, i + 1]))]
    return row


def check_forward(missing, grid, P):
    row = missing.copy()
    for t in range(H):
        new = np.empty(W, dtype=int)
        if t % 2 == 0:
            for i in range(0, W - 1, 2):
                new[i], new[i + 1] = P[(int(row[i]), int(row[i + 1]))]
        else:
            for i in range(1, W - 1, 2):
                new[i], new[i + 1] = P[(int(row[i]), int(row[i + 1]))]
            new[W - 1], new[0] = P[(int(row[W - 1]), int(row[0]))]
        assert np.array_equal(new, grid[t]), t
        row = new


def decode_row(row, perm):
    digits = np.asarray(perm)[row]
    values = digits[0::3] * 36 + digits[1::3] * 6 + digits[2::3]
    return bytes(int(v) for v in values)


def main():
    grid, colors = load_grid()
    print(f"grid: {grid.shape[1]} x {grid.shape[0]}, six colours")
    print("palette (RGB-sorted):", [tuple(map(int, c)) for c in colors])

    P = extract_rule(grid)
    print("pair map P: 36 inputs, 36 distinct outputs; all 319 transitions verified")

    missing = recover_missing_row(grid, P)
    check_forward(missing, grid, P)
    print("recovered row re-encrypts to all 320 visible rows")

    hits = []
    for perm in itertools.permutations(range(6)):
        decoded = decode_row(missing, perm)
        if decoded.startswith(b"0xV01D{") and b"}" in decoded:
            hits.append((perm, decoded))
    assert len(hits) == 1, len(hits)
    perm, decoded = hits[0]
    end = decoded.index(b"}") + 1
    flag = decoded[:end].decode()
    print("digit relabeling:", perm)
    print("decoded bytes:", decoded)
    print("flag:", flag)
    print("tail (hex):", decoded[end:].hex())


if __name__ == "__main__":
    main()
