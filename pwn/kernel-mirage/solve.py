#!/usr/bin/env python3
"""Solve Kernel Mirage (0xV01D CTF 2026) with meet-in-the-middle."""
import json
from pathlib import Path

MOD = 65521
HERE = Path(__file__).resolve().parent
puzzle = json.loads((HERE / "puzzle.json").read_text())


def solve_round(start, ops, target):
    # Forward half: (state, counts after 10 moves) -> base-4 sequence code.
    fwd = {}

    def forward(depth, r0, r1, r2, c, code):
        if depth == 10:
            packed = c[0] | (c[1] << 3) | (c[2] << 6) | (c[3] << 9)
            fwd[((r0 * MOD + r1) * MOD + r2) * 4096 + packed] = code
            return
        for q in range(4):
            if c[q] < 5:
                i, j, a, b = ops[q][c[q]]
                c[q] += 1
                r = [r0, r1, r2]
                r[i] = (r[i] + a * r[j] + b) % MOD
                forward(depth + 1, r[0], r[1], r[2], c, code * 4 + q)
                c[q] -= 1

    forward(0, start[0], start[1], start[2], [0, 0, 0, 0], 0)

    # Backward half: undo the last queue instruction first.
    path = [0] * 10

    def backward(depth, r0, r1, r2, c):
        if depth == 10:
            packed = (5 - c[0]) | ((5 - c[1]) << 3) | ((5 - c[2]) << 6) | ((5 - c[3]) << 9)
            hit = fwd.get(((r0 * MOD + r1) * MOD + r2) * 4096 + packed)
            if hit is not None:
                return hit, list(path[:10])
            return None
        for q in range(4):
            if c[q] < 5:
                i, j, a, b = ops[q][4 - c[q]]
                c[q] += 1
                path[depth] = q
                r = [r0, r1, r2]
                r[i] = (r[i] - a * r[j] - b) % MOD
                got = backward(depth + 1, r[0], r[1], r[2], c)
                c[q] -= 1
                if got is not None:
                    return got
        return None

    hit = backward(0, target[0], target[1], target[2], [0, 0, 0, 0])
    assert hit is not None, "no solution for round"
    code, back = hit
    front = [0] * 10
    for i in range(9, -1, -1):
        front[i] = code % 4
        code //= 4
    return front + back[::-1]


def main():
    state = [7, 11, 13]
    schedule = []
    for rn, rnd in enumerate(puzzle["rounds"]):
        seq = solve_round(state, rnd["ops"], rnd["target"])
        check = state[:]
        cnt = [0, 0, 0, 0]
        for q in seq:
            i, j, a, b = rnd["ops"][q][cnt[q]]
            cnt[q] += 1
            check[i] = (check[i] + a * check[j] + b) % MOD
        assert check == rnd["target"] and cnt == [5, 5, 5, 5]
        print("round", rn, "len", len(seq), "state", state, "->", check)
        schedule.extend(seq)
        state = check
    assert len(schedule) == 240
    (HERE / "schedule.json").write_text(json.dumps(schedule, separators=(",", ":")))
    print("wrote schedule.json; length", len(schedule))


if __name__ == "__main__":
    main()
