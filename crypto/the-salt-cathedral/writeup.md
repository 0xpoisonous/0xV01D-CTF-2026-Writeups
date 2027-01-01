---
title: "The Salt Cathedral"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: crypto
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{the_bells_below_the_tide_3ff04ea03de2a0ec5690cb55}"
---

# The Salt Cathedral

**Category:** Crypto · **Event:** 0xV01D CTF 2026 Qualifiers · **Team:** mast3rm1nds · **Author:** 0xpoisonous

**Flag:** `0xV01D{the_bells_below_the_tide_3ff04ea03de2a0ec5690cb55}`

## Overview

The attachment has `vault.py` and five sealed stages. Each field note determines an exact raw answer string; a correct answer authenticates the next `next.vlt` and reveals the next directory. I solved all five stages and opened `finish/flag.txt` with the final 32-byte answer.

The chain is: pose graph → Ed25519 quorum → polynomial coefficients → L-system range action → X25519 permutation ledger. The full solver is [solve.py](solve.py).

## 01 - Soundings (168 bytes)

`01/choir.json` contains eight stalls, each with 40 integer 3D points, and overlap threshold 12. A local point `p` is installed at `R p + t`, where `R` is a signed coordinate permutation representing a cube symmetry. The builders are right-handed, so only the 24 rotations with `det(R) = +1` are allowed.

For every candidate rotation, I enumerated translations by counting multiplicities of `q - R p` over point pairs from two stalls. With the threshold applied, the proper joins form the unique ring `0-1-2-3-4-5-6-7-0`, with 13 coincident marks per link. Reflections (`det = -1`) produce 12-mark overlaps and are decoys.

Starting from stall 0 at the identity pose, compose the link transforms around the ring to obtain the remaining seven poses. Let an edge transform from stall `i` to `i+1` be `p_next = M p + tau`. The world poses then satisfy `R[i+1] = R[i] M^-1` and `t[i+1] = t[i] - R[i+1] tau`. Pack each pose as nine signed row-major `R` bytes (so `-1` becomes `0xff`), then three signed 32-bit big-endian translation integers. Stall 0 is the identity with zero translation. The result is 8 × 21 = 168 bytes.

## 02 - A quorum below the waterline (1536 bytes)

`02/ballots.json` contains eight raw Ed25519 public keys indexed by stall and 272 slips of the form `[stall, body_hex, signature_hex]`. Verify each signature over:

```python
b"SALT/1\x00" + bytes.fromhex(body_hex)
```

240 slips verify; 32 fail. The valid slips contain 104 distinct 48-byte bodies and 72 distinct coordinate triples (the first 12 bytes of each body, read as three signed big-endian 32-bit integers).

Map all original stall points into world coordinates using the 01 poses. There are 216 distinct coordinates. A place is qualified if at least three distinct stalls saw it; exactly 32 coordinates qualify. For each distinct valid body, count signers that both have a valid signature and actually saw that coordinate. Accept the body when at least two distinct qualified signers remain. Exactly 32 bodies are accepted, one for each qualified coordinate.

Sort the accepted bodies by the signed integer triple `(x, y, z)` in ascending lexicographic order and concatenate the full 48-byte bodies. The answer is 32 × 48 = 1536 bytes.

## 03 - The three watermarks (1152 bytes)

For each accepted body, discard its 12 coordinate bytes. The remaining 36 bytes are twelve unsigned 3-byte big-endian integers, ordered `k=0` lanes `0..3`, then `k=1` lanes `0..3`, then `k=2` lanes `0..3`. Pair the bodies with the 32 abscissae from `03/depths.json` in order.

Each lane is an independent polynomial `F` of degree below 96 over GF(65537). The value for `(x, k)` is the coefficient of `Z^k` in `F(x + Z)`. If `F(Z) = sum c_d Z^d`, then:

```text
measurement(x, k) = sum_{d >= k} c_d * C(d, k) * x^(d-k)  mod 65537
```

For each lane, the 32 abscissae and three `k` values give 96 linear equations in 96 coefficients. Gaussian elimination modulo 65537 gives rank 96 for all four lanes (the systems are full rank and consistent). Output the coefficients in ascending degree order, lanes `0..3` within each degree, with each residue as three big-endian bytes. That is 96 × 4 × 3 = 1152 bytes.

## 04 - One hundred and thirty-seven tides (49 bytes)

Read the 384 coefficients as 24 consecutive row-major 4 × 4 matrices over GF(65537). There are six symbols and four phases, so the matrix for symbol `s` at phase `p` is index `4*s + p`.

`04/tide.json` gives six rewrite rules (three children per symbol), phase transition `shift[s][p]`, root symbol 4, depth 137, initial phase 0, and decimal interval `[start, end)`. The retained interval begins at the supplied phase with accumulator `I`; the discarded prefix does not change that phase.

For each symbol, depth, and incoming phase, memoize the action of its fully expanded subtree: a resulting phase and 4 × 4 matrix. At depth 0 it is `(shift[s][p], matrix[4*s+p])`. For depth `d > 0` compose the three child actions in order. Since each symbol updates `accumulator = matrix * accumulator`, the combined matrix for children `c1, c2, c3` is `M3 * M2 * M1`.

Walk only the requested interval. A subtree fully inside `[start, end)` applies its memoized action; a disjoint subtree is skipped; only partially overlapping subtrees are split. My run applied 250 full blocks. The final phase is 2 and the final matrix is:

```text
3157  63855  13629   6569
2131  65288  34737  18183
24160  18607   3303  23696
18363  52791  30681  22326
```

Submit one phase byte followed by the 16 matrix entries in row-major order, three big-endian bytes each: 1 + 48 = 49 bytes.

## 05 - Who heard the last bell? (32 bytes)

`05/bells.json` has 16 raw X25519 private keys (listeners) and 16 raw X25519 public keys (bells). For listener `i` and bell `j`, compute the standard X25519 shared value `S[i][j]`, then:

```python
digest = hashlib.sha256(b"BELL\x00" + T + bytes([i]) + bytes([j]) + shared).digest()
weight[i][j] = int.from_bytes(digest, "big") % (2**61 - 1)
```

Here `T` is the 49-byte stage-04 answer. The domain-separation bytes and both index bytes are part of the hash input.

Sum over all one-to-one assignments `pi` of bells to listeners. An assignment contributes the product of `weight[i][pi(i)]` to ledger `inversions(pi) mod 4`. To compute it, use DP over `(used_bell_mask, inversion_residue)`. With `i = popcount(mask)` listeners already assigned, adding unused bell `j` increases the inversion count by the number of already-used bells greater than `j`, i.e. `popcount(mask >> (j + 1))`. Update the residue modulo 4 and add the weighted sum modulo `2^61 - 1`.

The four ledgers at the full 16-bit mask are:

```text
[302893146013289633, 1162625627430462270, 1700630227884264664, 417962912818436450]
```

Write ledgers 0, 1, 2, 3 as four unsigned 64-bit big-endian words. The 32-byte answer opens `05/next.vlt` and yields the flag.

## Accepted answer checks

- `01.bin` — 168 bytes — `0b73905e44a3411fa3a2f86e6d89c5a354f86efb9979c9146e22d4f9faa9932d`
- `02.bin` — 1536 bytes — `3cabaf33f25a49356c37ae3d82584600d555d0b2941d2e1b366e9e6b5ab5d5cf`
- `03.bin` — 1152 bytes — `c02610be909b8b804ab2dea61a70048a8999a6ab94f00e3c416989b415341c11`
- `04.bin` — 49 bytes — `73c2e8472bf8a8da1b400ede09e28af1ed3dd19263d72d161873fc3f19526f74`
- `05.bin` — 32 bytes — `c54c381b1e82497d8a2f205e251d4dfe3dce78fe943d453ad262f935ff694a89`

## Reproduce

```sh
python -m pip install cryptography
python solve.py /path/to/The-Salt-Cathedral
```

Extract the original `The-Salt-Cathedral.zip` and pass the folder containing `vault.py` and `01/` to the solver. It computes each answer, authenticates it with `vault.decode`, and calls `vault.unpack` when the next numbered directory is missing, matching the supplied client. The full chain was also rerun from a fresh extraction of the original zip.
