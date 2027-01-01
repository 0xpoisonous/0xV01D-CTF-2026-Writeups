#!/usr/bin/env python3
"""Solve Kebab FM with Z3.

Requires: python -m pip install z3-solver
Run: python solve.py             # tries all height pairs
     python solve.py --pair 3 6  # the pair from the writeup
"""

import argparse
import json
import time
from pathlib import Path

from z3 import And, Bool, Distinct, If, Implies, Int, Not, Or, Solver, Sum, is_true, sat

HERE = Path(__file__).resolve().parent


def solve_pair(data, a, b, timeout=60000):
    rows, cols, checks = data["rows"], data["cols"], data["checks"]
    g = [[Int(f"g_{i}_{j}") for j in range(7)] for i in range(7)]
    sol = Solver()
    sol.set(timeout=timeout)

    for i in range(7):
        for j in range(7):
            sol.add(g[i][j] >= 1, g[i][j] <= 7)
        sol.add(Distinct(g[i]))
    for j in range(7):
        sol.add(Distinct([g[i][j] for i in range(7)]))

    def wt(h):
        return If(h == a, b, If(h == b, a, h))

    def vis(seq):
        count, total, highest = 0, 0, 0
        for h in seq:
            visible = h > highest
            count = count + If(visible, 1, 0)
            total = total + If(visible, wt(h), 0)
            highest = If(visible, h, highest)
        return count, total

    L = [vis(g[i]) for i in range(7)]
    R = [vis(list(reversed(g[i]))) for i in range(7)]
    T = [vis([g[i][j] for i in range(7)]) for j in range(7)]
    B = [vis([g[i][j] for i in reversed(range(7))]) for j in range(7)]

    swrow = [Bool(f"sr{i}") for i in range(7)]
    swcol = [Bool(f"sc{j}") for j in range(7)]

    for i in range(7):
        lc, ls = L[i]
        rc, rs = R[i]
        dlc, dls = rows[i][0]
        drc, drs = rows[i][1]
        normal = And(lc == dlc, ls == dls, rc == drc, rs == drs)
        swapped = And(lc == drc, ls == drs, rc == dlc, rs == dls)
        if rows[i][0] == rows[i][1]:
            sol.add(swrow[i] == False)
            sol.add(normal)
        else:
            sol.add(Or(normal, swapped))
            sol.add(swrow[i] == swapped)
            sol.add(Implies(swrow[i], Not(normal)))

    for j in range(7):
        tc, ts = T[j]
        bc, bs = B[j]
        dtc, dts = cols[j][0]
        dbc, dbs = cols[j][1]
        normal = And(tc == dtc, ts == dts, bc == dbc, bs == dbs)
        swapped = And(tc == dbc, ts == dbs, bc == dtc, bs == dts)
        if cols[j][0] == cols[j][1]:
            sol.add(swcol[j] == False)
            sol.add(normal)
        else:
            sol.add(Or(normal, swapped))
            sol.add(swcol[j] == swapped)
            sol.add(Implies(swcol[j], Not(normal)))

    sol.add(Sum([If(swrow[i], 1, 0) for i in range(7)]) == 1)
    sol.add(Sum([If(swcol[j], 1, 0) for j in range(7)]) == 1)

    # Four DJ totals: offsets 0,2,4,6 and directions +1,-1,+1,-1.
    for t, k in enumerate([0, 2, 4, 6]):
        d = 1 if t % 2 == 0 else -1
        sol.add(Sum([(i + 1) * g[i][(k + d * i) % 7] for i in range(7)]) == checks[t])

    t0 = time.time()
    result = sol.check()
    print(f"pair {a} {b}: {result} ({time.time() - t0:.1f}s)", flush=True)
    if result != sat:
        return None

    model = sol.model()
    grid = [[model.eval(g[i][j]).as_long() for j in range(7)] for i in range(7)]
    print("grid:")
    for row in grid:
        print(" " + " ".join(map(str, row)))
    print("swapped row:", [i for i in range(7) if is_true(model.eval(swrow[i]))])
    print("swapped col:", [j for j in range(7) if is_true(model.eval(swcol[j]))])
    answer = str(a) + str(b) + " " + " ".join("".join(map(str, r)) for r in grid)
    print("answer:", answer)
    return answer


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pair", nargs=2, type=int, metavar=("A", "B"))
    args = ap.parse_args()
    data = json.loads((HERE / "state.json").read_text(encoding="utf-8"))

    if args.pair:
        pairs = [tuple(args.pair)]
    else:
        pairs = [(a, b) for a in range(1, 8) for b in range(a + 1, 8)]

    for a, b in pairs:
        if solve_pair(data, a, b) is not None:
            return
    raise SystemExit("no solution found")


if __name__ == "__main__":
    main()
