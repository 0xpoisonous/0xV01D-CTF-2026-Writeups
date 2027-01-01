---
title: "Heap Cathedral"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: pwn
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{sandy_comb_stays_bitter_arrow_trails_bay}"
---

# Heap Cathedral

**Category:** Pwn  
**Team:** mast3rm1nds · **Author:** 0xpoisonous  
**Flag:** 0xV01D{sandy_comb_stays_bitter_arrow_trails_bay}

## Summary

Heap Cathedral is a scheduling puzzle. We have 64 pages and 96 time ticks, and 585 jobs to place. Every job needs one base page that stays fixed for its whole time range. The rules give alignment, bank-mask and overlap constraints.

The important observation is that the total size of all jobs is exactly 6144 = 64 × 96. A valid placement therefore has to fill every page at every tick. That turns the challenge into an exact-cover problem, which CP-SAT solves in a few seconds.

## The puzzle

Each entry in [puzzle.json](puzzle.json) is [start, end, size, banks]:

- Pages are numbered 0 through 63.
- Time ranges are half open: [start, end).
- The base page x must be a multiple of size.
- x + size must be at most 64.
- The eight banks are eight consecutive pages each. Bit floor(x / 8) of the banks mask must be set; bit 0 is bank 0.
- A job occupies pages x through x + size - 1 for every tick in its range.
- Two jobs cannot occupy the same page at the same tick. A page can be reused immediately after end.
- Submit the 585 base pages in the original job order.

## Why it is an exact cover

There are 64 × 96 = 6144 page-time cells. The total demand is:

```text
sum over all jobs of size × (end - start) = 6144
```

Not a single cell can be left empty if all 585 jobs are placed without overlap. So for every (tick, page) pair we can require exactly one covering job.

For each job I enumerated every legal base. A base x is a candidate when x is a multiple of size, x + size ≤ 64, and (banks >> (x // 8)) & 1 is set. There are 17,356 candidates in total. Most jobs have a lot of choices:

| Candidates per job | Jobs |
|---:|---:|
| 4 | 1 |
| 8 | 13 |
| 16 | 64 |
| 32 | 507 |

That gives one boolean variable x(i, base) per candidate. The model is:

1. For each job: exactly one of its candidate bases is chosen.
2. For each time tick t and page p: the sum of all candidate variables that cover (t, p) is exactly 1.

The first rule is AddExactlyOne; the second is a linear equality over the covering variables. This is a pure feasibility CP-SAT model — no objective is needed.

## Solving

I used OR-Tools CP-SAT (version 9.15, Python 3.11) with 8 workers. The first logged run took 17.5 seconds and reported OPTIMAL with 43,148 conflicts. A clean run of the final script took 8.03 seconds. Wall time varies a little, but the solve is quick.

[Full solver: solve.py](solve.py)

```python
#!/usr/bin/env python3
"""Solve Heap Cathedral with a CP-SAT exact-cover model."""
import json
import time
from pathlib import Path

from ortools.sat.python import cp_model

HERE = Path(__file__).resolve().parent
jobs = json.loads((HERE / "puzzle.json").read_text())["jobs"]

model = cp_model.CpModel()
choice = []
cover = [[[] for _ in range(64)] for _ in range(96)]
candidate_count = 0

for i, (start, end, size, banks) in enumerate(jobs):
    options = [x for x in range(0, 64 - size + 1, size)
               if (banks >> (x // 8)) & 1]
    candidate_count += len(options)
    variants = []
    for x in options:
        v = model.NewBoolVar(f"x_{i}_{x}")
        variants.append((x, v))
        for t in range(start, end):
            for p in range(x, x + size):
                cover[t][p].append(v)
    model.AddExactlyOne([v for _, v in variants])
    choice.append(variants)

# 6144 = 64 * 96 = sum(size * (end-start)), so a valid packing fills every cell.
for t in range(96):
    for p in range(64):
        model.Add(sum(cover[t][p]) == 1)

print("candidate bools:", candidate_count)
solver = cp_model.CpSolver()
solver.parameters.max_time_in_seconds = 300
solver.parameters.num_search_workers = 8
t0 = time.time()
status = solver.Solve(model)
print(solver.StatusName(status), f"{time.time() - t0:.2f}s")
assert status in (cp_model.FEASIBLE, cp_model.OPTIMAL)

answer = [next(x for x, v in choice[i] if solver.Value(v))
          for i in range(len(jobs))]

# Validate independently: alignment, bank mask, and exactly-one occupancy.
occ = [[0] * 64 for _ in range(96)]
for i, (start, end, size, banks) in enumerate(jobs):
    x = answer[i]
    assert x % size == 0 and x + size <= 64
    assert (banks >> (x // 8)) & 1
    for t in range(start, end):
        for p in range(x, x + size):
            occ[t][p] += 1

assert all(v == 1 for row in occ for v in row)
print("verified: 585 placements, 6144/6144 cells covered, 0 conflicts")
with (HERE / "answer.json").open("w") as f:
    json.dump(answer, f, separators=(",", ":"))
print("wrote answer.json")

```

```text
candidate bools: 17356
OPTIMAL 8.03s
verified: 585 placements, 6144/6144 cells covered, 0 conflicts
wrote answer.json
```

The solver returns 585 base pages and writes them to [answer.json](answer.json).

I checked the answer independently from the CP-SAT model:

- every base is a multiple of its size and x + size ≤ 64;
- the bank bit is valid;
- the occupancy table has no value other than 1 (zero gaps and zero conflicts).

The validation is included at the end of solve.py.

## Submitting

The challenge description gives a team-specific TCP endpoint. Read the greeting, then send one newline-terminated JSON array. It must arrive within 30 seconds and be at most 16384 bytes. Our answer is 1656 bytes including the newline.

```bash
python solve.py
python submit.py HOST PORT answer.json
```

The server replied with the flag:

```text
0xV01D{sandy_comb_stays_bitter_arrow_trails_bay}
```
