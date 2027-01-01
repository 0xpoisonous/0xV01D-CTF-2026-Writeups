---
title: "Night Shift — After the Controller Swap"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: forensics
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{1,3,0,2|+1|2,1,0,3|-1|81272,22174,53042,12807}"
---

# Night Shift — After the Controller Swap

**Category:** Forensics  
**Team:** mast3rm1nds · **Author:** 0xpoisonous  
**Flag:** 0xV01D{1,3,0,2|+1|2,1,0,3|-1|81272,22174,53042,12807}

## Summary

This is Part 4 of the 0xV01D Night Shift DFIR series. The recorder image is a four-bank striped volume. Every logical stripe has three seconds of PCM audio and one XOR parity block. The controller was swapped during the recording, and zone B has an independent stripe map.

The task asks three things:

1. Zone A's first stripe: the parity bank and its three data banks, then the parity step.
2. The same for zone B.
3. Every logical second of the cart that had to be recovered, in playback order.

The answer is:

~~~text
1,3,0,2|+1|2,1,0,3|-1|81272,22174,53042,12807
~~~

## Inputs

The small metadata files are in [context/](context/). The 8 GiB raw image (quad.raw) is not copied here.

- quad.raw: four banks, each 2 GiB, 32768 blocks of 65536 bytes per bank.
- bench.log: read order, pointers and the zone split.
- linecheck.csv: 13 CRC32 anchors for known logical seconds.
- ddrescue.csv: 118 unreadable blocks with their offsets.
- field.txt: the disk layout rules.

From field.txt: the four banks are stored one after another in read order. One logical stripe s contains seconds 3s, 3s+1, 3s+2 plus the XOR of the three. The four data/parity positions rotate by one position per stripe. Each zone has its own start order and direction. The bank number in the answer is its index in read order. The pointer in bench.log is the reference-stripe location inside that bank, in rows. It advances by one per stripe and wraps at the full bank length.

## Step 1 — bank indices and pointer base

bench.log gives:

~~~text
read order: H27 G10 C81 F92
H27  0201  0184  saved
C81  0193  0184  saved
F92  0230  0184  saved
G10  0215  0184  factory
G10  0153  0184  saved
zone split: 0x4000 stripes. import B from spare controller. independent map.
~~~

So the bank indices are:

~~~text
0 = H27
1 = G10
2 = C81
3 = F92
~~~

The saved pointers are H27=201, G10=153, C81=193, F92=230. The factory pointer for G10 (215) is ignored because field.txt says to use the saved pointers only. The reference stripe is 184.

For a logical stripe s, the physical row in bank b is:

~~~text
phys = (saved_ptr[b] - 184 + s) mod 32768
~~~

A bank's physical block row occupies 65536 bytes in quad.raw at:

~~~text
offset = (bank_index * 32768 + phys) * 65536
~~~

## Step 2 — recover the stripe map from CRC anchors

At each stripe there are four positions: position 0 is the parity block and positions 1, 2 and 3 hold logical seconds 3s, 3s+1 and 3s+2. The order rotates every stripe.

The linecheck file gave two clusters of CRC32 values, one near the beginning and one in zone B:

- 980, 981, 982, 983, 984, 985, 986
- 61284, 61285, 61286, 61287, 61288, 61289

For each candidate layout I hashed the 64 KiB block at the computed physical row with zlib.crc32 and compared it with linecheck.csv. The mismatch was obvious. For example, the accepted map gives:

| lsec | stripe | slot | bank | physical row |
|---:|---:|---:|---:|---:|
| 980 | 326 | 2 | F92 (3) | 372 |
| 981 | 327 | 0 | G10 (1) | 296 |
| 982 | 327 | 1 | F92 (3) | 373 |
| 983 | 327 | 2 | H27 (0) | 344 |
| 61284 | 20428 | 0 | G10 (1) | 20397 |
| 61285 | 20428 | 1 | H27 (0) | 20445 |
| 61286 | 20428 | 2 | F92 (3) | 20474 |
| 61287 | 20429 | 0 | C81 (2) | 20438 |

All 13 CRC32 anchors match. The two working orders are:

~~~text
Zone A, first stripe (s=0):      [1, 3, 0, 2], step +1
Zone B, first stripe (s=16384):  [2, 1, 0, 3], step -1
~~~

Each list starts with the parity bank, then the three data banks in read order. The values are bank indices from the read order. As a function:

~~~python
LA = [1, 3, 0, 2]
LB = [2, 1, 0, 3]

def bank_at(stripe, pos):
    # pos 0 = parity; pos 1, 2, 3 = data for 3s, 3s+1, 3s+2
    if stripe < 0x4000:
        return LA[(pos + stripe) % 4]
    return LB[(pos - (stripe - 0x4000)) % 4]
~~~

So for zone A the answer's bank list is 1,3,0,2 and the step is +1. For zone B it is 2,1,0,3 and the step is -1.

## Step 3 — map bad blocks to logical seconds

ddrescue.csv has 118 bad blocks. The byte_offset is local to the named bank, and every row here has length 65536. For each bad block:

~~~text
phys = byte_offset // 65536
stripe = (phys - saved_ptr[bank] + 184) mod 32768
pos = stripe_map(stripe).index(bank_index)
~~~

If pos is 0 the damaged block is a parity block, not a data second. If pos is 1, 2 or 3 the logical second is 3*stripe + pos - 1. This gives 92 data seconds and 26 damaged parity blocks.

Now "the cart" matters. It is the 12 seconds uploaded in the previous part; the accepted Part 3 answer ended with these source ranges in playback order:

~~~text
81271 + 3    22171 + 4    53042 + 2    12806 + 3
~~~

I took the union of those ranges and intersected it with the 92 damaged seconds. Exactly four survive:

| piece | seconds | damaged |
|---:|---|---:|
| 81271 + 3 | 81271, 81272, 81273 | 81272 |
| 22171 + 4 | 22171, 22172, 22173, 22174 | 22174 |
| 53042 + 2 | 53042, 53043 | 53042 |
| 12806 + 3 | 12806, 12807, 12808 | 12807 |

In playback order the list is:

~~~text
81272,22174,53042,12807
~~~

## Step 4 — final answer

Combine the zone maps and the damaged seconds in the requested field order:

~~~text
1,3,0,2|+1|2,1,0,3|-1|81272,22174,53042,12807
~~~

Wrapped in the flag format:

~~~text
0xV01D{1,3,0,2|+1|2,1,0,3|-1|81272,22174,53042,12807}
~~~

The platform accepted it at 11:21:45Z (HTTP 200, correct true, awarded 201 points).

## Solver

[solve.py](solve.py) checks all 13 CRC32 anchors, counts the 92 data seconds and 26 parity blocks, intersects the damaged set with the cart and prints the final answer.

~~~bash
python solve.py /path/to/NightShift/raid
~~~

Output:

~~~text
linecheck CRC anchors matched: 13/13
bad blocks -> 92 data seconds, 26 parity blocks
damaged cart seconds: 81272,22174,53042,12807
answer: 0xV01D{1,3,0,2|+1|2,1,0,3|-1|81272,22174,53042,12807}
~~~

The important challenge-specific detail was the phrase "the cart": not every damaged sector in the image belongs in this answer. Only the four damaged seconds inside that cart do.
