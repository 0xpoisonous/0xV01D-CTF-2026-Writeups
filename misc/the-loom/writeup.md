---
title: "the loom"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: misc
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{th3_l00m_r3m3mb3rs_th1s_d4wn}"
---

# the loom

**Category:** Misc  
**Team:** mast3rm1nds · **Author:** 0xpoisonous  
**Flag:** `0xV01D{th3_l00m_r3m3mb3rs_th1s_d4wn}`

## Summary

We get [loom.png](loom.png): a 180 x 320 image with exactly six colours. The text says the first row that carried the message was torn away and that the loom's rule was "simple, local, and perfectly reversible".

The rows are states of a 180-cell ring. At each step, adjacent cells are paired and one fixed bijection `P` is applied to every pair. The pairing offset alternates each step. Recover `P` from the visible rows, invert it to rebuild the missing first row, then read the recovered row as base-6 digits.

## The grid and its palette

Index each pixel by its row in the RGB-sorted unique palette:

| index | RGB |
|---:|---|
| 0 | (10, 10, 30) |
| 1 | (45, 180, 170) |
| 2 | (90, 220, 120) |
| 3 | (120, 120, 255) |
| 4 | (180, 60, 120) |
| 5 | (240, 200, 80) |

This gives a 180 x 320 grid of values 0..5. The labels come from `np.unique` ordering, not from the puzzle.

## Step 1 - Recover the pair map P

A row transition partitions the ring into adjacent pairs and applies the same map `P(pair) -> pair` to every pair. The partition alternates:

- transition `t -> t+1` for odd `t`: (0,1), (2,3), ..., (178,179);
- transition `t -> t+1` for even `t`: (1,2), (3,4), ..., (177,178), plus the wrap pair (179,0).

Pooling all pair observations from the odd transitions gives 36 inputs and 36 distinct outputs. That is a bijection on the 36 possible pairs. Checking the even transitions, including the wrapped pair, gives no conflicts: the same `P` is used in both phases and all 319 visible transitions agree.

[solve.py](solve.py) does this extraction and asserts both the 36-for-36 bijection and every transition. The full mapping is not copied here; it is derived from the image.

## Step 2 - Rebuild the torn first row

The first visible row is the input to an even transition (its pairs are (1,2), ... plus the wrap). Therefore the missing step into row 0 used the other partition, (0,1), (2,3), ..., (178,179). Apply `P^-1` to each of those pairs in row 0:

```python
row = [0] * 180
for i in range(0, 180, 2):
    row[i:i+2] = inverse[(grid[0][i], grid[0][i+1])]
```

This produces one 180-value row. Re-encrypting from it with the alternating partitions reproduces all 320 visible rows exactly, so the torn row has been recovered correctly.

## Step 3 - Decode the base-6 row

Read the recovered 180 values as 60 triples of base-6 digits, most significant digit first. Each triple becomes one byte:

```python
value = d[0] * 36 + d[1] * 6 + d[2]
```

The palette indices are arbitrary digit labels, so try all 6! = 720 relabellings. Exactly one gives readable text and the flag prefix: old palette index -> digit = `(0, 1, 4, 5, 3, 2)`.

The 60 bytes are:

```text
b"0xV01D{th3_l00m_r3m3mb3rs_th1s_d4wn}" + 24 tail bytes
```

The tail after the closing `}` is 24 non-text bytes; it is not part of the flag. The flag is:

```text
0xV01D{th3_l00m_r3m3mb3rs_th1s_d4wn}
```

## Reproduce

Requires Python 3 with `numpy` and `Pillow`.

```text
python solve.py

grid: 180 x 320, six colours
pair map P: 36 inputs, 36 distinct outputs; all 319 transitions verified
recovered row re-encrypts to all 320 visible rows
digit relabeling: (0, 1, 4, 5, 3, 2)
flag: 0xV01D{th3_l00m_r3m3mb3rs_th1s_d4wn}
tail (hex): a9057481d4bdc8b60d36413a7f440451ba54950152194a0d
```
