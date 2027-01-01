#!/usr/bin/env python3
"""Meet-in-the-middle solver for Spin Cycle 404.

Run: python solve.py
Uses the final loaded state in state.json and prints the accepted 20-letter program.
"""

import json
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    state = json.loads((HERE / "state.json").read_text(encoding="utf-8"))
    cycles = [tuple(c) for c in state["cycles"]]

    def pack(s):
        return bytes(ord(ch) - 65 for ch in s)

    start = (pack(state["start"][0][0]), pack(state["start"][1][0]),
             state["start"][0][1], state["start"][1][1])
    end = (pack(state["end"][0][0]), pack(state["end"][1][0]),
           state["end"][0][1], state["end"][1][1])

    def step(st, c):
        """One command on both washers. c is the letter index 0..4."""
        p0, p1, h0, h1 = st
        loop = cycles[c]
        q0, q1 = bytearray(p0), bytearray(p1)
        if h0 & 1:
            for j in range(5):
                q0[loop[(j + 1) % 5]] = p0[loop[j]]
        else:
            for j in range(5):
                q0[loop[(j - 1) % 5]] = p0[loop[j]]
        if h1 & 1:
            for j in range(5):
                q1[loop[(j + 1) % 5]] = p1[loop[j]]
        else:
            for j in range(5):
                q1[loop[(j - 1) % 5]] = p1[loop[j]]
        x0, x1 = q0[loop[0]], q1[loop[0]]
        return (bytes(q0), bytes(q1),
                (h0 + 1 + c + x0) % 11, (h1 + 1 + c + x1) % 11)

    def back(st, c):
        """Inverse of step(st, c)."""
        p0, p1, h0, h1 = st
        loop = cycles[c]
        q0, q1 = bytearray(p0), bytearray(p1)
        x0, x1 = p0[loop[0]], p1[loop[0]]
        ph0 = (h0 - 1 - c - x0) % 11
        ph1 = (h1 - 1 - c - x1) % 11
        if ph0 & 1:
            for j in range(5):
                q0[loop[j]] = p0[loop[(j + 1) % 5]]
        else:
            for j in range(5):
                q0[loop[j]] = p0[loop[(j - 1) % 5]]
        if ph1 & 1:
            for j in range(5):
                q1[loop[j]] = p1[loop[(j + 1) % 5]]
        else:
            for j in range(5):
                q1[loop[j]] = p1[loop[(j - 1) % 5]]
        return (bytes(q0), bytes(q1), ph0, ph1)

    t0 = time.time()
    # Forward: all 10-letter prefixes (5 * 4^9 paths). Pack a path in 3-bit fields.
    front = [(start, 0, -1)]
    for depth in range(10):
        nxt = []
        append = nxt.append
        for st, path, last in front:
            for c in range(5):
                if c == last:
                    continue
                append((step(st, c), (path << 3) | c, c))
        front = nxt
        print(f"forward {depth + 1}: {len(front)} states ({time.time() - t0:.1f}s)", flush=True)

    # Keep last command in the key so the midpoint can enforce c9 != c10.
    fmap = {(st, last): path for st, path, last in front}
    del front
    print(f"forward table: {len(fmap)} states", flush=True)

    # Backward: undo the final 10 commands, from index 19 down to index 10.
    front = [(end, 0, None)]
    for i in range(19, 9, -1):
        nxt = []
        append = nxt.append
        for st, rpath, last_command in front:
            for c in range(5):
                if last_command is not None and c == last_command:
                    continue
                prev = back(st, c)
                nrpath = (rpath << 3) | c
                if i == 10:
                    for last_prefix in range(5):
                        if last_prefix == c:
                            continue
                        fpath = fmap.get((prev, last_prefix))
                        if fpath is None:
                            continue

                        fwd = [(fpath >> (3 * j)) & 7 for j in range(9, -1, -1)]
                        rev = [(nrpath >> (3 * j)) & 7 for j in range(9, -1, -1)]
                        program = "".join("ABCDE"[x] for x in fwd + rev[::-1])

                        # Verify the program directly before reporting it.
                        check = start
                        for ch in program:
                            check = step(check, ord(ch) - 65)
                        assert check == end and all(
                            program[j] != program[j - 1] for j in range(1, len(program))
                        )
                        print(f"found at {time.time() - t0:.1f}s")
                        print("program:", program)
                        print("end state matched: True")
                        return
                append((prev, nrpath, c))
        front = nxt
        print(f"backward index {i}: {len(front)} states ({time.time() - t0:.1f}s)", flush=True)

    raise SystemExit("no solution found")


if __name__ == "__main__":
    main()
