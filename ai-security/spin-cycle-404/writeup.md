---
title: "Spin Cycle 404"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: ai-security
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{d2bec8f5067882472d8d89a8f509c5dd0c36}"
---

# Spin Cycle 404 — 0xV01D CTF 2026 Qualifiers

**Category:** AI Security  
**Team:** mast3rm1nds · **Author:** 0xpoisonous  
**Flag:** `0xV01D{d2bec8f5067882472d8d89a8f509c5dd0c36}`

## Overview

The challenge runs at `spin.voidteamjo.com` (room index 1). Its state is returned by `POST /api/midnight` with `{"room":1,"action":"load"}`. Two orbital washing machines must end at the same target strings and dials after one identical 20-letter program. The alphabet is A–E and no command may repeat immediately.

The final loaded state is in [state.json](state.json):

| Cycles | Positions |
|---|---|
| A | 5 0 3 9 4 |
| B | 2 0 14 9 7 |
| C | 6 0 13 10 8 |
| D | 5 0 12 10 9 |
| E | 2 11 14 6 1 |

~~~text
start: OEDGLKNCFIJMABH h=9   AEHOGKDIFJBCNML h=0
end:   IOJDHMEFCGALBNK h=2   OBJHLKCIMGNAFDE h=6
~~~

## Transition

For each washer independently and each command letter c:

1. Read the current dial h. If h is odd, move all socks on the chosen cycle to the next listed position; if even, move them to the previous listed position. Other socks stay put.
2. Read the sock at the first listed position of the cycle. Its index is x (A=0 … O=14).
3. Set `h' = (h + 1 + c + x) mod 11`, with the command letter index c = A:0 … E:4.

The important detail is that `c` is the letter value, not the command's 0–19 slot in the program. Using the step position in the dial formula gives no solution; using the letter index does. For this state, both washers follow h' = (h + 1 + letter_index + sock_index) mod 11.

## Meet-in-the-middle

The state is (washer1 socks, washer2 socks, h1, h2). There are 5 × 4⁹ = 1,310,720 valid ten-letter prefixes. I enumerated all of them from the start state, packed each path in 3-bit fields, and stored it keyed by (state, last command).

I then worked backward from the end state. For a step with command c:

```text
x = current sock at cycle[c][0]
h_old = (h_after − 1 − c − x) mod 11
```

Then undo the rotation using the parity of h_old (the parity of the dial before the move). After ten backward steps I looked up the state in the forward table, enforcing that command 9 differs from command 10. The first collision gives the 20-letter program:

~~~text
CE CBECEBEA BCEBADBEBE
CECBECEBEABCEBADBEBE
~~~

Simulating it from the recorded start state reaches exactly `IOJDHMEFCGALBNK h=2` and `OBJHLKCIMGNAFDE h=6`.

## Submission

I submitted the program to `POST /api/midnight` with `room:1` and `action:"verify"`. The response was `done:true` with the flag. The main platform accepted it: `correct:true`, `awardedPoints:458`.

**Flag:** `0xV01D{d2bec8f5067882472d8d89a8f509c5dd0c36}`

## Solver

[solve.py](solve.py) reads the final [state.json](state.json), runs the meet-in-the-middle search, verifies the program against the end state, and prints it. It uses only the Python standard library and takes about ten seconds (the forward table has roughly 1.28 million distinct entries).
