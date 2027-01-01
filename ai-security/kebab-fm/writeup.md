---
title: "Kebab FM"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: ai-security
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{f74ad3a5c46ca97b43438b409b3e65ac5a11}"
---

# Kebab FM — 0xV01D CTF 2026 Qualifiers

**Category:** AI Security  
**Team:** mast3rm1nds · **Author:** 0xpoisonous  
**Flag:** `0xV01D{f74ad3a5c46ca97b43438b409b3e65ac5a11}`

## Overview

Kebab FM gives a 7×7 grid of heights. Every row and column must contain the numbers 1 through 7 once. A skewer is visible from an end only if it is taller than everything before it. Each reading is “visible count / sum of visible heights”.

There are three twists:

- exactly one row and one column have their two different readings swapped;
- two different heights swap their weights in all visible sums (visibility and DJ totals still use the real heights);
- four DJ totals use offsets k = 0, 2, 4, 6 and directions d = +1, −1, +1, −1: sum `(i+1) × grid[i][(k+d×i) mod 7]` for rows i = 0…6.

The raw readings are in [state.json](state.json). In compact form (each entry is `count/sum`):

| Line | Left / Top | Right / Bottom |
|---|---|---|
| Row 0 | 3/15 | 2/8 |
| Row 1 | 3/14 | 1/7 |
| Row 2 | 3/16 | 3/14 |
| Row 3 | 3/15 | 3/15 |
| Row 4 | 4/16 | 1/7 |
| Row 5 | 2/11 | 2/10 |
| Row 6 | 2/10 | 2/13 |
| Col 0 | 2/12 | 2/10 |
| Col 1 | 2/11 | 3/12 |
| Col 2 | 2/11 | 3/15 |
| Col 3 | 4/21 | 1/7 |
| Col 4 | 2/10 | 3/13 |
| Col 5 | 1/7 | 6/27 |
| Col 6 | 4/17 | 3/16 |

The DJ checks are `[88, 134, 118, 172]`.

## Z3 model

For each candidate pair of exchanged weights (a, b), I built 49 integer variables `g[i][j]` in 1..7 and constrained every row and column to be a permutation. A weight function `wt(h)` returns b when h is a, a when h is b, and h otherwise. Visibility is determined from the real height; only the sum adds `wt(h)` for visible skewers.

For every row I allowed either its left/right readings as given or swapped, using a boolean `swrow[i]`, and required exactly one swapped row. Equal reading pairs cannot be “swapped” and are forced to match normally. The same is done for columns with `swcol[j]`. Finally the four DJ sums are constrained to the check values.

The pair search gave:

~~~text
pair 3 6: sat
grid
5 2 4 3 6 7 1
7 1 3 5 2 6 4
3 6 1 4 7 5 2
2 3 7 6 4 1 5
1 5 6 2 3 4 7
4 7 2 1 5 3 6
6 4 5 7 1 2 3

swapped row: [1]   (0-based; the second row)
swapped col: [1]   (0-based; the second column)
answer: 36 5243671 7135264 3614752 2376415 1562347 4721536 6457123
~~~

For the second row the true left/right readings are 1/7 and 3/14, while the table shows them in the swapped order. The second column's true top/bottom readings are 3/12 and 2/11, also swapped in the table. With weights 3 and 6 exchanged, the visible sums agree, and the four DJ sums equal 88, 134, 118 and 172.

## Submission

The accepted answer is the exchanged digits `36` followed by the seven rows separated by spaces:

```text
36 5243671 7135264 3614752 2376415 1562347 4721536 6457123
```

The challenge's midnight verify endpoint returned `done:true` and the flag. The main platform later showed `ai-kebab-fm` as solved for the team.

**Flag:** `0xV01D{f74ad3a5c46ca97b43438b409b3e65ac5a11}`

## Solver

[solve.py](solve.py) is the Z3 solver. Install `z3-solver` (or run `python -m pip install z3-solver`), then run `python solve.py` to try all 21 weight pairs, or `python solve.py --pair 3 6` for the accepted pair. It prints the grid, the swapped row and column indices, and the answer string.
