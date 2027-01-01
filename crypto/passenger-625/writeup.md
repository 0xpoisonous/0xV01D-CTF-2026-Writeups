---
title: "Passenger 625"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: crypto
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{the_clock_kept_my_seat_900d4d7f2ae81c0eb90c2a37}"
---

# Passenger 625

**Category:** Crypto · **Event:** 0xV01D CTF 2026 Qualifiers · **Team:** mast3rm1nds · **Author:** 0xpoisonous

**Flag:** `0xV01D{the_clock_kept_my_seat_900d4d7f2ae81c0eb90c2a37}`

## Overview

The challenge is five sealed stages. `vault.py` authenticates an exact raw answer byte string and then reveals the next stage. I rebuilt the accepted answers for stages 01-05, opened each next seal with the supplied client, and read `finish/flag.txt` after stage 05.

The five answers are 144, 2498, 6942, 35 and 3584 bytes. The full solver is [solve.py](solve.py); it starts from the original zip, calls `vault.py` to unlock missing directories, and prints the flag.

## 01 - The contact sheet (144 bytes)

`01/negatives.json` gives a 6 × 8 grid, pin serial `45008`, and 48 glass records. Each record has a `serial` and four `edges` in clockwise order `[N, E, S, W]`.

The constraints are:

- zero edges occur only on the outer boundary;
- edges that touch must sum to zero;
- plates may be rotated but not reflected;
- serial 45008 is pinned at the top-left corner.

Each plate has four possible rotations. I built placement domains, fixed the top-left plate, and ran AC-3: a candidate survives only if every neighbour has a placement whose touching edge is its negation. A backtracking search splits on the smallest remaining domain. This produced **87 edge-consistent 6 × 8 tilings** in 2556 search nodes, so the geometry alone is not unique.

The seal resolves the ambiguity. For each tiling, the collector starts at the pin and walks the rows in serpentine order: row 0 left to right, row 1 right to left, and so on. Each plate is recorded as its serial in unsigned 16-bit big-endian, followed by one byte giving the clockwise turn count `0..3`:

```python
answer += serial.to_bytes(2, "big") + bytes([rotation])
```

That gives 48 × 3 = 144 bytes. Passing each candidate to `vault.decode` for `01/next.vlt` leaves exactly one valid candidate: index 20 (zero-based), with the pin installed at clockwise turn 2. The accepted file has SHA-256 `7cc6651877f3d614cd0c7e55c8d51cac064d47a865ba7ef1a9eccb2dda4ac850`.

## 02 - A torn MT19937 checkpoint (2498 bytes)

`02/checkpoint.json` has 48 strips of 13 cells, a detached head of 592, and 245 XOR receipts. Use the 48 `(serial, turn)` records from stage 01 in collector order. For each record, look up its 13-cell strip in `checkpoint.json`. If the installed turn count is odd, reverse the strip end-for-end. Then read the first cell from all 48 strips, the second cell from all 48, and continue through all 13 rows.

That produces 624 words with **217 null cells**. Each receipt is `[positions, total]`, where `total` is the XOR of the original 32-bit words at those positions. Build one GF(2) equation per receipt: the coefficient bits mark which null positions occur, and the right-hand side is `total XOR (all known values at those positions)`.

Gaussian elimination over GF(2), using a 217-bit coefficient mask and a 32-bit integer right-hand side, reaches rank 217 with no inconsistency. The system is full rank, so the 217 missing words are unique. Recomputing all 245 receipts after filling them succeeds.

Write the 624 words as little-endian `uint32`, then the head as a little-endian `uint16`. The result is 2496 + 2 = 2498 bytes and has SHA-256 `405d15fc680fd7af78b9247c293cd0d6cd9240042eb43bd1c72d78d6cd217298`.

## 03 - The midnight service (6942 bytes)

Restore CPython's MT19937 state exactly:

```python
rng = random.Random()
rng.setstate((3, tuple(words) + (head,), None))
```

Let `B(k)` be `rng.getrandbits(k)`. The challenge's `D(n)` draws `B(n.bit_length())` repeatedly until the result is below `n`; even an exact power of two uses the extra bit. Keep one continuous RNG for the whole schedule.

For each station `u = 0..88`, make a fresh ascending bag containing every station except `u`. For each of its six slots draw, in this order:

1. `chosen = bag.pop(D(len(bag)))`
2. `duration = 1 + D(9)`
3. `gate = B(12)` repeatedly until it is nonzero
4. `tone = D(4)`
5. `ticket = B(64)`

Pack each record with `struct.pack(">BBHBQ", chosen, duration, gate, tone, ticket)`: 13 bytes. There are 89 × 6 = 534 records, hence 6942 bytes. The first record is `3f010a15021496889cc31ff6f9` and matches `03/engine.json` exactly.

## 04 - Seven inspectors (35 bytes)

Use the stage-03 records and `04/warrant.json`: depot 0, exit station 88, and seven inspector stations with required ink residues `(43,1), (49,2), (40,3), (54,2), (18,3), (23,0), (30,3)`.

At absolute minute `t`:

- action bytes `0..5` choose one of the six train slots at the current station; the slot is usable only if bit `t % 12` of its gate mask is set;
- arrival is at `t + duration`;
- a train arrival stamps the inspector at the destination only when `(tone + arrival) % 4 == ink`; stamps persist;
- action byte `6` waits one minute in place;
- the exit may be visited early; the goal is to be at station 88 at the final arrival time with all seven stamp bits set.

A Dijkstra search over `(station, stamp_mask, t % 12)` finds the earliest goal time: minute **85**. The modulo-12 part is sufficient because the gate cycle depends on it and 12 is a multiple of 4, so the arrival residue for the stamp check is also determined.

I then ran a time-layered DP over `(minute, station, stamp_mask)` up to minute 85. Each state keeps the best pair `(action_count, lexicographic_action_bytes)`, with wait byte 6 participating in both criteria. The first goal at minute 85 has 35 actions:

```text
0006020606010206020106030405060200060603000605010606020604000100020605
```

All gates are open at their chosen minutes on this path, and the replay reaches exit 88 at minute 85 with stamp mask 127. The file has SHA-256 `f9b100e85a1a82cfcff264cb0e687628e26c22d2306184b81f77bac933874fe2`.

## 05 - The punch that was never made (3584 bytes)

Replay the 35 actions to obtain `(action_index, minute_before, station_before, action)` for every step. For each step generate seven leaves, one for each slot `0..6`, including closed train gates. Slots `0..5` use the stage-03 record for that station and slot. The waiting slot 6 is the fixed tuple `(current station, 1, 4095, 4, 0)` for destination, duration, mask, tone and ticket.

The leaf preimage is 21 raw bytes in this order: action index (2), minute before (4), station before (1), slot (1), destination (1), duration (1), gate mask (2), tone (1), ticket (8):

```python
raw = struct.pack(">HIBBBBHBQ", action_index, minute, station, slot,
                  destination, duration, gate, tone, ticket)
```

`05/punch.bin` is a 16-byte salt, `0320a993333f4d4957e21932cf68acab`. Leaves include it:

```python
leaf = hashlib.sha256(b"\x00" + punch + raw).digest()
internal = hashlib.sha256(b"\x01" + left + right).digest()
```

For a range of `n > 1` leaves, split after the largest power of two strictly below `n`: `left = 1; while left * 2 < n: left *= 2`. Do not pad the tree. There are 35 × 7 = 245 leaves.

Reveal the taken slot in every row. Also reveal `(taken_slot + 3) % 7` when the action is a wait or the pre-action station is one of the seven inspector stations, regardless of whether a stamp was awarded. This marks 55 distinct leaves (35 taken slots plus 20 companion reveals).

Walk the tree from its root. If a range contains no revealed leaf, append that subtree's hash and stop; otherwise split it and recurse left then right. This gives the maximal uncovered subtrees in left-to-right order: **112 hashes**, concatenated without positions, exposed data or the root, for 112 × 32 = 3584 bytes. This answer opens `05/next.vlt` and reveals the flag.

## Accepted answer checks

| Stage | Size (bytes) | SHA-256 |
| --- | ---: | --- |
| `01.bin` | 144 | `7cc6651877f3d614cd0c7e55c8d51cac064d47a865ba7ef1a9eccb2dda4ac850` |
| `02.bin` | 2498 | `405d15fc680fd7af78b9247c293cd0d6cd9240042eb43bd1c72d78d6cd217298` |
| `03.bin` | 6942 | `d2ece15979b84dbfbd5b1b5546a1e0a1a1bdc9226b62b2f0f8e638b3d963f8f1` |
| `04.bin` | 35 | `f9b100e85a1a82cfcff264cb0e687628e26c22d2306184b81f77bac933874fe2` |
| `05.bin` | 3584 | `4b70d5ec40e8c1b94f353178115525ffe8dcd9d88eb0cb14202ed629d91a7824` |

## Reproduce

```sh
python -m pip install cryptography
python solve.py /path/to/Passenger-625
```

Extract the original `Passenger-625.zip` to get the folder with `vault.py` and `01/`. The solver computes `01` first, authenticates it with `vault.decode`, and calls `vault.unpack` to create each missing next-stage directory, just like the supplied client. It then repeats through all five stages and prints the flag.
