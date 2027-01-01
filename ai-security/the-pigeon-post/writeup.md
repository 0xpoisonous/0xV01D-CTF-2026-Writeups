---
title: "The Pigeon Post"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: ai-security
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{262942754a2eed96f26af05c11c0c6160310}"
---

# The Pigeon Post — 0xV01D CTF 2026 Qualifiers

**Category:** AI Security  
**Team:** mast3rm1nds · **Author:** 0xpoisonous  
**Flag:** `0xV01D{262942754a2eed96f26af05c11c0c6160310}`

## Overview

The challenge gives 24 race slips. Each slip is a prediction of the finishing order of ten pigeons (A–J), plus a printed score. For a candidate finish, a slip's score counts pairs that appear in the opposite order from the finish. A secret VIP pair counts 3 instead of 1 when it is reversed, on every slip. Exactly three printed scores are off by +2 or −2.

I need to submit a consistent finish, the two VIP letters, and the three bad slip numbers. The full 24-entry list is in [state.json](state.json).

## Scoring model

Let `pos[c]` be the position of pigeon `c` in a candidate finish, 0 to 9. For slip `i`:

```text
base_i = sum over pairs (a, b) in slip order of [pos[a] > pos[b]]
actual_i = base_i + 2 * [the VIP pair is reversed in this slip]
```

For a candidate VIP pair, the second term is just an indicator: if the slip lists the pair in one order, check whether the finish reverses it.

A Z3 model has one integer position per letter, all distinct in 0..9. For each candidate VIP pair it adds:

- exactly three `bad_i` booleans true;
- if `bad_i`, `actual_i == printed_i ± 2`;
- otherwise `actual_i == printed_i`.

This is a small finite search. I tried the 45 unordered VIP pairs in lexicographic order: the first satisfiable case was `BF` and produced finish `BJFCADEHGI`.

## Result

~~~text
finish : BJFCADEHGI
VIP    : BF
bad    : 5 11 24
answer : BJFCADEHGI BF 5 11 24
~~~

The score check with the VIP pair weighted at 3 gives exactly three mismatches:

| Slip | Printed | Computed | Printed − computed |
|---:|---:|---:|---:|
| 5 | 16 | 18 | −2 |
| 11 | 24 | 26 | −2 |
| 24 | 23 | 21 | +2 |

The other 21 slips match exactly.

The challenge site verified the answer and returned the flag. The main platform accepted it with `correct: true` and `awardedPoints: 440`.

## Solver

[solve.py](solve.py) is the Z3 solver. Install the dependency with `python -m pip install z3-solver`, then run `python solve.py` to try all 45 VIP pairs, or `python solve.py --vip BF` to reproduce the accepted pair directly. It prints the finish, VIP pair, bad slip numbers, and runs the score check again.
