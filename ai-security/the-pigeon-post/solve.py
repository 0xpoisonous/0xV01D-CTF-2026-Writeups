#!/usr/bin/env python3
"""Solve The Pigeon Post with Z3.

Requires: python -m pip install z3-solver
Run: python solve.py                 # tries all 45 VIP pairs
     python solve.py --vip BF        # just the VIP pair from the writeup
"""

import argparse
import itertools
import json
import time
from pathlib import Path

from z3 import And, Bool, If, Int, Or, PbEq, Solver, Sum, is_true, sat

HERE = Path(__file__).resolve().parent
LETTERS = "ABCDEFGHIJ"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vip", help="single VIP pair to try, e.g. BF")
    args = ap.parse_args()

    state = json.loads((HERE / "state.json").read_text(encoding="utf-8"))
    slips = state["slips"]

    pos = {c: Int("p_" + c) for c in LETTERS}
    solver = Solver()
    for c in LETTERS:
        solver.add(pos[c] >= 0, pos[c] < 10)
    solver.add(*[pos[a] != pos[b] for a, b in itertools.combinations(LETTERS, 2)])

    # base[i] is the ordinary inversion count of slip i for the current finish.
    base = []
    for perm, _ in slips:
        terms = [
            If(pos[perm[i]] > pos[perm[j]], 1, 0)
            for i in range(10)
            for j in range(i + 1, 10)
        ]
        base.append(Sum(terms))

    pairs = list(itertools.combinations(LETTERS, 2))
    if args.vip:
        pair = tuple(args.vip.upper())
        if pair not in pairs:
            raise SystemExit(f"not a valid VIP pair: {args.vip}")
        pairs = [pair]

    started = time.time()
    for vi, (va, vb) in enumerate(pairs):
        bad = [Bool(f"bad_{vi}_{i}") for i in range(len(slips))]
        solver.push()
        solver.add(PbEq([(b, 1) for b in bad], 3))
        for i, (perm, printed) in enumerate(slips):
            idx = {c: j for j, c in enumerate(perm)}
            if idx[va] < idx[vb]:
                vip_inverted = If(pos[va] > pos[vb], 1, 0)
            else:
                vip_inverted = If(pos[vb] > pos[va], 1, 0)
            actual = base[i] + 2 * vip_inverted
            solver.add(
                If(bad[i], Or(actual == printed + 2, actual == printed - 2), actual == printed)
            )

        result = solver.check()
        print(f"{va}{vb}: {result} ({time.time() - started:.1f}s)", flush=True)
        if result == sat:
            model = solver.model()
            finish = "".join(sorted(LETTERS, key=lambda c: model.eval(pos[c], model_completion=True).as_long()))
            bad_slips = [i + 1 for i, b in enumerate(bad) if is_true(model.eval(b))]
            print(f"finish: {finish}")
            print(f"VIP: {va}{vb}")
            print(f"bad slips: {' '.join(map(str, bad_slips))}")
            print(f"answer: {finish} {va}{vb} {' '.join(map(str, bad_slips))}")

            # Score sanity check against the printed slips.
            rank = {c: i for i, c in enumerate(finish)}
            for i, (perm, printed) in enumerate(slips):
                score = sum(
                    3 if {perm[a], perm[b]} == {va, vb} else 1
                    for a in range(10)
                    for b in range(a + 1, 10)
                    if rank[perm[a]] > rank[perm[b]]
                )
                delta = printed - score
                if i + 1 in bad_slips:
                    assert abs(delta) == 2
                else:
                    assert delta == 0
            print("score check: 21 exact, 3 off by ±2")
            solver.pop()
            return
        solver.pop()
    raise SystemExit("no consistent finish found")


if __name__ == "__main__":
    main()
