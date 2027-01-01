---
title: "The Last Observatory"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: misc
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{th3_sky_r3m3mb3rs_7Qw9Nz4Rp2Va}"
---

# The Last Observatory

**Category:** Misc  
**Team:** mast3rm1nds · **Author:** 0xpoisonous  
**Flag:** `0xV01D{th3_sky_r3m3mb3rs_7Qw9Nz4Rp2Va}`

## Summary

We get three shuffled scan decks (`X.json`, `Y.json`, `Z.json`) of a 32 x 24 x 24 binary volume, plus `clock.json`. Rebuilding the volume turns every aligned 4 x 4 x 4 room into a 64-bit word. Bits 54-59 name a character; the low 54 bits hold three doors that push or pop a tag on a stack.
The task is to read characters at 30 tick values along the shortest balanced walk from room 272 to room 117. That shortest walk is 7,453,928,282,108 ticks long, so it has to be found with a pushdown/balanced-path closure rather than a plain BFS.

## Inputs

- [X.json](X.json) - fixed z, row y, scan +x; 24 plates and 24 rows per plate.
- [Y.json](Y.json) - fixed x, row z, scan +y; 32 plates and 24 rows per plate.
- [Z.json](Z.json) - fixed y, row x, scan +z; 24 plates and 32 rows per plate.
- [clock.json](clock.json) - `entry = 272`, `exit = 117`, and 30 tick values.

A row is a list of run lengths. For example `[3,1,2]` means `00111010011`. Empty rows are all zero. Runs are separated by at least one zero, leading and trailing zeros are not stored, and rows inside a plate are in scan order.

## Step 1 - Rebuild the volume

Each plate has a `phase`: its fixed coordinate modulo 13. So a plate can only sit at a fixed coordinate `c` with `c % 13 == phase`. On a 24-cell axis this leaves one or two choices; on the 32-cell x axis it leaves two or three.

The room layout fixes four bits that are always 1: bits 60-63. Bit 60-63 means `z % 4 == 3` and `y % 4 == 3` (with any `x % 4`). In an X plate, that makes rows `y = 3, 7, 11, 15, 19, 23` a single run of 32 ones. Six X plates have exactly this signature. The modulo-13 phase plus `z % 4 == 3` gives each of them one possible coordinate:

```text
z = 3, 7, 11, 15, 19, 23
```

After this filter the X deck has 12 plates with one candidate and 12 with two candidates; the Y deck has 14 plates with two candidates and 18 with three; the Z deck has 2 plates with one candidate and 22 with two.

For the full reconstruction, [solve.py](solve.py) builds a Z3 model:

- one integer variable per plate for its fixed coordinate (with all coordinates in a deck distinct);
- one start variable for every run; `start[j] >= start[j-1] + runs[j-1] + 1`, `start[j] + runs[j] <= axis_length`, and `start[0] >= 0`;
- for every voxel `(x,y,z)`, a bit expression from each deck: inside a row, a position is 1 if any run covers it, and across candidate plates it is 1 if the plate assigned to that fixed coordinate covers it;
- add `bit_X(x,y,z) == bit_Y(x,y,z) == bit_Z(x,y,z)` for all 18432 voxels.

The solver returns `sat`. The volume is saved as [volume.npy](volume.npy) and contains **12014 ones**.

## Step 2 - Turn voxels into rooms

With a volume in hand, each voxel is assigned to a room and a bit position:

```text
u = floor(x/4) + 8*floor(y/4) + 48*floor(z/4)
k = (x % 4) + 4*(y % 4) + 16*(z % 4)
W[u] |= 1 << k   if volume[x,y,z] == 1
```

There are `8 * 6 * 6 = 288` rooms. All 288 words satisfy `(W >> 60) & 15 == 15`. The character for a room is `alphabet[(W >> 54) & 63]`, where the alphabet is exactly:

```text
abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-
```

The low 54 bits contain three independent 18-bit doors at offsets 0, 18, and 36. Skip a door equal to `2^18 - 1`. For any other door:

```text
destination = door & 511
tag         = (door >> 9) & 255
action      = (door >> 17) & 1
```

Action 0 pushes the tag; action 1 requires the same tag on top of the stack and pops it. The volume gives 579 usable doors. The start room 272 is `N` and the exit room 117 is `q`.

## Step 3 - Shortest balanced walk

Let `D[u][v]` be the shortest number of ticks for a path from `u` to `v` that starts and ends with an empty stack and never pops an empty stack. A balanced word is either empty, a balanced word followed by another balanced word, or `push tag`, a balanced word, `pop tag`. That gives two relaxations:

```text
D[u][u] = 0
for every push edge u -> a with tag t and pop edge b -> v with tag t:
    D[u][v] = min(D[u][v], D[a][b] + 2)
for every k:
    D[i][j] = min(D[i][j], D[i][k] + D[k][j])      # min-plus transitive closure
```

[solve.py](solve.py) alternates the wrap relaxation and the min-plus closure until the matrix stops changing. This is the least fixed point of the balanced-path grammar. The answer distance is:

```text
D[272][117] = 7453928282108 ticks
```

The matrix is written to [balanced_dist.npy](balanced_dist.npy). This is why a state-space search over `(room, stack)` is not an option: the shortest accepted walk alone is trillions of ticks.

## Step 4 - Read the ticks

The closure also gives a decomposition. A shortest `D[u][v]` is either a zero-length base path, a wrap `u ->(push)-> a ... balanced ... b ->(pop)-> v` with `D[a][b] + 2 == D[u][v]`, or a split at `w` with `D[u][w] + D[w][v] == D[u][v]`.

To read tick `k` without materialising the path, descend that decomposition:

- for a wrap, the character at `k = 1` is at `a`, the character at `k = 1 + D[a][b]` is at `b`; otherwise continue inside `a -> b` with `k - 1`;
- for a split `w`, compare `k` with `D[u][w]`, then go into the left or right part, subtracting the left length when going right;
- `k = 0` is the character of `u`, and `k = D[u][v]` is the character of `v`.

Finally, read `clock.json` in file order, without sorting:

```python
answer = "".join(char_at(272, 117, t) for t in clock["ticks"])
```

That gives the 30-character string:

```text
th3_sky_r3m3mb3rs_7Qw9Nz4Rp2Va
```

and the flag:

```text
0xV01D{th3_sky_r3m3mb3rs_7Qw9Nz4Rp2Va}
```

## Reproduce

Requires Python 3 with `numpy` and `z3-solver`.

```text
python solve.py

z3 constraints built; solving...
volume solved: (32, 24, 24), 12014 ones
288 rooms; start char=N, exit char=q
579 doors
...
shortest balanced walk 272 -> 117: 7453928282108 ticks
th3_sky_r3m3mb3rs_7Qw9Nz4Rp2Va
0xV01D{th3_sky_r3m3mb3rs_7Qw9Nz4Rp2Va}
```