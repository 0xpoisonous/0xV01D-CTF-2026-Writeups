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
