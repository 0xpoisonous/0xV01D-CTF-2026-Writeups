---
title: "Kernel Mirage"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: pwn
difficulty: hard
points: 175
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{azure_watch_trails_tense_ward_tints_viaduct}"
---

# Kernel Mirage

**Category:** Pwn / programming  
**Team:** mast3rm1nds · **Author:** 0xpoisonous  
**Flag:** 0xV01D{azure_watch_trails_tense_ward_tints_viaduct}

## Summary

Kernel Mirage is a 12-round scheduling puzzle. There are four queues of affine instructions and three registers. In every round we have to merge the four queues into one sequence of 20 operations so that the registers end on a target value. A direct search is too large. Meet-in-the-middle on the first and last 10 operations solves each round in about a second.

## The problem

The handout is [puzzle.json](puzzle.json):

- Initial registers: R = [7, 11, 13]
- 12 rounds
- In each round: 4 queues, each with 5 instructions
- Instruction format: [i, j, a, b]
- Applying it: R[i] = (R[i] + a * R[j] + b) mod 65521
- 20 ticks per round. Pick a queue ID for each tick; that queue executes its next instruction.
- No queue may execute more than five times.

Because 20 picks are spread over 4 queues and no queue can be used more than five times, every queue is used exactly five times.

After the 20 ticks the registers must equal the round target. The final registers of a round are the starting registers for the next round. The queue positions reset each round. After all 12 rounds we send the 240 queue IDs as one JSON array.

## One step forward, one step back

An instruction changes only R[i]. The data has i != j, so R[j] is not changed by the instruction. That gives an easy inverse:

```text
before:  R[i] = (R[i] + a * R[j] + b) mod 65521
after:   R[i] = (R[i] - a * R[j] - b) mod 65521
```

We also have to remember how many times each queue was used. For example, the first time a queue is picked we execute its instruction 0; the fifth time we execute its instruction 4. So the search state is the register vector plus the four queue counts.

## Meet in the middle

The number of possible 20-step schedules is 20! / (5!)^4 = 11,732,745,024. Brute force is not an option.

Split a round at tick 10:

**Forward half.** Enumerate all length-10 sequences where every queue occurs at most five times. There are 965,832 such sequences. Run the instructions, and store every result in a dictionary:

```text
key   = (R0, R1, R2, counts[0], counts[1], counts[2], counts[3])
value = the sequence as a base-4 integer
```

**Backward half.** Start from the round target and undo ten instructions. If queue q has already been used c[q] times during this backward walk, the next forward instruction to undo is ops[q][4 - c[q]] (the last instruction that queue would have run). Invert it with the subtraction formula above and continue.

At depth 10, if forward counts are c, the backward counts must be 5 - c. Look that count vector up together with the current register state. A hit gives the first ten queue IDs directly; the backward path read in reverse gives the remaining ten.

Then verify: replay the full 20-step sequence from the round state, check that all four counts are [5,5,5,5] and that the registers equal the target. Use the target as the next round's input.

## Solver

Python 3 standard library only. Run:

```bash
python solve.py
# wrote schedule.json; length 240
python submit.py HOST PORT schedule.json
# after the greeting, sends the 240 numbers and prints the result
```

The first line below is the result for round 0; the next line is the final round and the schedule size.

```text
round 0 len 20 state [7, 11, 13] -> [49185, 8786, 31478]
...
round 11 len 20 state [29335, 34568, 18812] -> [17026, 53398, 18784]
wrote schedule.json; length 240
```

All 12 rounds solved in under 30 seconds in Python 3 on WSL Kali. The forward dictionary held between about 67k and 169k unique keys in this run (the number of valid sequences is 965,832; different sequences can reach the same state/count key).

[Full solver: solve.py](solve.py)

```python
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
```

The JSON payload is small: json.dumps(schedule, separators=(",", ":")) plus a newline is 482 bytes (the limit is 16384). Send it after reading the greeting, within 30 seconds. The reply on our instance was the flag.

## Flag

```text
0xV01D{azure_watch_trails_tense_ward_tints_viaduct}
```
