---
title: "The Blind Loom"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: reverse
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{eiysYngdaRhtHWTBVzCjLkqQDMuNoFvEbPcJwUfKSXmGxprA}"
---

# The Blind Loom

**Category:** Reverse — 375 pts — hard  
**Team:** mast3rm1nds · **Writeup by:** 0xpoisonous  
**Flag:** `0xV01D{eiysYngdaRhtHWTBVzCjLkqQDMuNoFvEbPcJwUfKSXmGxprA}`

## Summary

`loom` / `loom.exe` validate a 56-byte flag: `0xV01D{`, 48 characters, `}`. The 48 body characters must be distinct letters from a 48-character alphabet, so they are a permutation of indices 0..47.

The program runs two data-dependent weave passes over that index array. After each pass it builds a canonical 96-byte adjacency list of the permutation taken as a 48-cycle, and finally compares both blocks with a hard-coded target at `0x2060`. That target is two 48-cycles. Undoing the second pass for all 96 directed/rotated versions of the second cycle, then checking the first pass against ring 0, leaves exactly one input permutation. Indexing the alphabet with it gives the flag.

## Input

`main` reads a line, requires length 56, `0xV01D{` and `}`, and checks all 48 body characters against:

```text
abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXY
```

A per-character flag also rejects duplicates, so the inner text is a permutation of the 48 indices. With `P` = those indices, the two passes are:

| pass | scale | top-level records | round constant |
|---|---|---|---|
| 0 | 5 | 0x35cc (index 126) | 8 |
| 1 | 13 | 0x34a6 (index 119) | 31 |

Both passes read the same original `P`. Each top-level record is 6 bytes `f0..f5` and calls `weave(f1+0x60, A, B, f0==0xc0)` with:

```text
A = scale * f2 % 48
B = (scale * f3 + round_constant + A * f4) % 48
```

## The weave

`weave(a0, a1, a2, a3)` walks a group of seven 6-byte records from the table at `0x2120`. When `a0 <= 15` the record is a leaf. Otherwise it recurses into `(a0 & ~15) - 16 + f1` with new `a1`, `a2` and direction. The order of the seven records is reversed when `a3` is set. In the leaf:

```text
A = (a1 * f2) % 48
B = (a1 * f3 + a2) % 48
v0 = P[B],  v1 = P[(B+A) % 48],  v2 = P[(B+2A) % 48]   // control triple
i  = (f4 + 3*v1 + v0 + v2) % 41 + 5
r  = (f5 + 7*v1 + v2*v0) % i
m  = ((v0 < v1) + tag(f0) + f1 + 2*(v1 < v2)) % 5
```

`tag` maps the seven record types to the constants in `tagv[]` in [solve.c](solve.c). The leaf then permutes the `i` entries `P[(B + A*(3+j)) % 48]`, `j = 0..i-1`, with one of five operations chosen by `m`: reverse, rotate by `r`, an even/odd interleave (unshuffle), reverse a prefix of length `r`, or swap adjacent pairs. With `a3` set the direction is reversed (the operations are the inverses of the `a3=0` ones).

The important detail is that the three control-triple positions `B`, `B+A`, `B+2A` are not in the range `B+A*(3+j)`. They keep their values through the leaf operation. Therefore, after a forward leaf you can still compute `i`, `r` and `m` from the current `P`, which makes every leaf invertible.

## The target rings

After a pass, the validator writes, for each position `j` with `v = P[j]`, the two sorted neighbours `P[j-1]`, `P[j+1]` to `adj[2v]`, `adj[2v+1]` (96 bytes). The concatenation of the pass-0 and pass-1 lists is compared with the 192 bytes at `0x2060`. Walking those adjacency lists gives two 48-cycles:

```text
ring0 = 0 6 12 40 19 27 13 20 2 41 38 43 28 15 34 3 18 35 32 24 23 8 4 44 5 9 36 37 26 21 31 14 33 46 29 30 47 17 7 22 1 25 42 11 10 45 39 16
ring1 = 0 18 25 31 1 15 47 3 19 10 45 42 8 44 33 43 7 6 40 30 9 38 17 28 29 41 5 24 20 23 16 12 22 4 14 35 13 21 34 32 26 46 36 2 27 39 11 37
```

An adjacency signature forgets where the cycle starts and which way it runs. So the state after pass 1 can be any of the `48 * 2 = 96` rotations or reversals of `ring1`.

## Inverting the weave

For each of those 96 candidates, set `P` to that oriented cycle and undo pass 1: run its seven top-level record groups in reverse, and inside each group undo the seven record calls in reverse. At every leaf the saved control triple lets us recompute `i`, `r`, `m`, and the same `a3` chooses the inverse of the chosen permutation. No branching is needed. The result is the state before pass 1.

Run pass 0 forward from that state and build its 96-byte adjacency list. Compare it with ring 0. Exactly one candidate (`ci = 82`) matches:

```text
4 8 23 17 47 12 6 3 0 40 7 18 32 45 42 26 44 24 27 9 35 10 15 39 28 36 19 37 13 30 20 29 1 38 2 33 21 43 5 34 41 46 11 31 22 14 16 25
```

The solver checks its inverse first (`INVTEST 1`: forward pass 1 then inverse pass 1 restores the identity), then reports `CAND 0 ci 82`, `NANS 1`, and prints `SOLUTION 0` with exactly this vector.

Mapping each index through the alphabet:

```python
ALPH = "abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXY"
body = ''.join(ALPH[v] for v in solution)
# eiysYngdaRhtHWTBVzCjLkqQDMuNoFvEbPcJwUfKSXmGxprA
```

## Solver

[solve.c](solve.c) is the inverse-weave search (OpenMP). [solve.py](solve.py) compiles it and runs it against the challenge's Linux `loom` file:

```bash
python3 solve.py /path/to/loom
```

The search itself is only 96 candidates; each candidate is one inverse pass 1 plus one forward pass 0.

## Verification

Feeding the complete flag to the original checkers prints `Accepted` and exits 0:

```text
$ printf '%s\n' '0xV01D{eiysYngdaRhtHWTBVzCjLkqQDMuNoFvEbPcJwUfKSXmGxprA}' | ./loom
Accepted
$ printf '%s\n' '0xV01D{eiysYngdaRhtHWTBVzCjLkqQDMuNoFvEbPcJwUfKSXmGxprA}' | ./loom.exe
Accepted
```

## Flag

```text
0xV01D{eiysYngdaRhtHWTBVzCjLkqQDMuNoFvEbPcJwUfKSXmGxprA}
```