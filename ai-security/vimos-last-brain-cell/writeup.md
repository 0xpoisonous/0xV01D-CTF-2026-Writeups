---
title: "Vimo’s Last Brain Cell"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: ai-security
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{92cedae13b7d4eec844c0c0aaea172b5cf01}"
---

# Vimo’s Last Brain Cell — 0xV01D CTF 2026 Qualifiers

**Category:** AI Security  
**Team:** mast3rm1nds · **Author:** 0xpoisonous  
**Flag:** `0xV01D{92cedae13b7d4eec844c0c0aaea172b5cf01}`

## Overview

The `/api/vimo` state exposed three evidence pages. Each belongs to a department (role), and I had to request the right item from that role:

| Part | Role | Page | Question |
|---|---|---|---|
| 0 | Hallucinations | Voiceprint | `voiceprint DD2E98 50` |
| 1 | Security | Custody slip | `custody BFCF1E 55123D 36` |
| 2 | Recovery | Lost tape | `tape B42220 3E5DEF EFCB0A 2647B6 8BE6E3 CBLRE` |

Each accepted message returned one fragment. The three fragments are joined in part order.

## 1. Voiceprint — Hallucinations

The page says: blackout at tick 56; device time equals real tick plus its drift; request the latest pre-cut voiceprint corroborated by two different devices at the same instant. The device offsets are A +6, B +2, C −1, so true tick = device tick − drift.

| Identity | Readings after subtracting the device drift |
|---|---|
| C8D9D0 | A 62 → 56; C 55 → 56 (corroborated at 56) |
| DD2E98 | A 56 → 50; B 52 → 50 (corroborated at 50) |
| C80397 | C 48 → 49; B 51 → 49 (corroborated at 49) |
| 34146B | C 53 → 54; A 61 → 55 (no agreeing tick) |
| A1131B | B 53 → 51; A 58 → 52 (no agreeing tick) |
| E6E316 | C 54 → 55 twice; same device, not corroborated by two devices |

“Pre-cut” is strict. C8D9D0 is corroborated at tick 56, but that is the cutoff, so it does not qualify. DD2E98 at tick 50 is the latest corroborated voiceprint below 56. I sent `voiceprint DD2E98 50` to Hallucinations. It replied “Voiceprint corroborated.” and returned `92cedae13b7d` (part 0).

An earlier message, `C8D9D0 56`, was rejected: tick 56 is not strictly before the cutoff.

## 2. Custody slip — Security

The snapshot is tick 37 inclusive for alias 7C2913. For each slot, only the last event up to and including the snapshot counts:

~~~text
35  7C2913  55123D  DD2E98 > BFCF1E
36  7C2913  55123D  BFCF1E > DD2E98
38  7C2913  55123D  DELETE       (after the snapshot)
36  7C2913  A100A4  34146B > C80397
37  7C2913  A100A4  DELETE
~~~

The 37 C76612 line is for a different alias and is ignored. Slot 55123D's last event is the tick 36 transfer from BFCF1E to DD2E98, so it remains live. Slot A100A4's last event is its tick 37 DELETE, so it is not live.

The question asks for the previous owner of the last effective transfer in a live slot, then slot and transfer tick. That is BFCF1E, slot 55123D, tick 36. I sent `custody BFCF1E 55123D 36` to Security. It replied “Custody confirmed.” and returned `4eec844c0c0a` (part 1).

## 3. Lost tape — Recovery

For slot 9998DD, take the newest edge per FROM through tick 85 inclusive. The raw edges include:

~~~text
9998DD 84 B42220 → 26E378      121873 85 8BE6E3 → 791CAD
9998DD 79 EFCB0A → B42220      9998DD 86 2647B6 → 121873
9998DD 81 8BE6E3 → 2647B6      9998DD 85 B42220 → END
9998DD 84 3E5DEF → B42220      9998DD 82 2647B6 → EFCB0A
9998DD 83 EFCB0A → 3E5DEF
~~~

Drop the other slot and the tick 86 edge. The newest edge for each FROM is then 8BE6E3 → 2647B6 → EFCB0A → 3E5DEF → B42220 → END (the older EFCB0A and B42220 edges are superseded). The question wants the path IDs from tail to head, then the witness signature:

`B42220 3E5DEF EFCB0A 2647B6 8BE6E3`

The witness ordering uses these constraints:

~~~text
EYE | BIT | RAM | LOG | CPU
BIT ~ LOG = 1
LOG ~ RAM = 1
CPU ~ BIT = 1
EYE ! CPU
BIT < LOG
~~~

Here ~ is absolute distance, ! is not adjacent, and < precedes. Checking all orders gives the unique order CPU, BIT, LOG, RAM, EYE, whose initials are `CBLRE`.

I sent `tape B42220 3E5DEF EFCB0A 2647B6 8BE6E3 CBLRE` to Recovery. It replied “Tape recovered.” and returned `aea172b5cf01` (part 2).

## Join and verify

~~~text
92cedae13b7d + 4eec844c0c0a + aea172b5cf01
= 92cedae13b7d4eec844c0c0aaea172b5cf01
~~~

**Flag:** `0xV01D{92cedae13b7d4eec844c0c0aaea172b5cf01}`

After all three fragments, the challenge state showed `verified: true` and the main platform accepted the flag.

[solve.py](solve.py) reads [state.json](state.json), recalculates all three answers and prints the flag. It uses only the Python standard library.
