#!/usr/bin/env python3
"""The Last Observatory: rebuild the volume, solve the pushdown walk, read the clock ticks."""

import json
import sys
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np
from z3 import And, BoolVal, Distinct, Int, Or, Solver, sat

HERE = Path(__file__).resolve().parent
NX, NY, NZ = 32, 24, 24
ROOMS = 288
ALPHABET = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
INF = 10**18


def load_inputs():
    return (
        json.loads((HERE / "X.json").read_text()),
        json.loads((HERE / "Y.json").read_text()),
        json.loads((HERE / "Z.json").read_text()),
        json.loads((HERE / "clock.json").read_text()),
    )


def solve_volume(X, Y, Z):
    def candidates(deck, length, is_x=False):
        out = []
        for p in deck:
            cs = [c for c in range(length) if c % 13 == p["phase"]]
            if is_x:
                full = all(len(r) == 1 and r[0] == NX for r in p["rows"][3::4])
                cs = [c for c in cs if ((c % 4 == 3) == full)]
            out.append(cs)
        return out

    cx = candidates(X, NZ, is_x=True)
    cy = candidates(Y, NX)
    cz = candidates(Z, NY)

    solver = Solver()
    solver.set("timeout", 600000)
    px = [Int(f"px_{i}") for i in range(len(X))]
    py = [Int(f"py_{i}") for i in range(len(Y))]
    pz = [Int(f"pz_{i}") for i in range(len(Z))]
    for variables, choices in ((px, cx), (py, cy), (pz, cz)):
        for value, allowed in zip(variables, choices):
            solver.add(Or([value == c for c in allowed]))
        solver.add(Distinct(variables))

    def make_starts(deck, lengths, prefix):
        out = []
        for pi, plate in enumerate(deck):
            rows = []
            for ri, runs in enumerate(plate["rows"]):
                starts = [Int(f"{prefix}_{pi}_{ri}_{j}") for j in range(len(runs))]
                for j, (start, run) in enumerate(zip(starts, runs)):
                    if j == 0:
                        solver.add(start >= 0)
                    else:
                        solver.add(start >= starts[j - 1] + runs[j - 1] + 1)
                    solver.add(start + run <= lengths)
                rows.append(starts)
            out.append(rows)
        return out

    sx = make_starts(X, NX, "sx")
    sy = make_starts(Y, NY, "sy")
    sz = make_starts(Z, NZ, "sz")

    def bit_expr(starts, runs, coord):
        if not runs:
            return BoolVal(False)
        return Or([And(starts[j] <= coord, coord < starts[j] + runs[j]) for j in range(len(runs))])

    gx = [[] for _ in range(NZ)]
    gy = [[] for _ in range(NX)]
    gz = [[] for _ in range(NY)]
    for p, cs in enumerate(cx):
        for c in cs:
            gx[c].append(p)
    for p, cs in enumerate(cy):
        for c in cs:
            gy[c].append(p)
    for p, cs in enumerate(cz):
        for c in cs:
            gz[c].append(p)

    for z in range(NZ):
        for y in range(NY):
            for x in range(NX):
                xb = Or([And(px[p] == z, bit_expr(sx[p][y], X[p]["rows"][y], x)) for p in gx[z]])
                yb = Or([And(py[p] == x, bit_expr(sy[p][z], Y[p]["rows"][z], y)) for p in gy[x]])
                zb = Or([And(pz[p] == y, bit_expr(sz[p][x], Z[p]["rows"][x], z)) for p in gz[y]])
                solver.add(xb == yb, yb == zb)

    print("z3 constraints built; solving...", flush=True)
    assert solver.check() == sat
    model = solver.model()
    volume = np.zeros((NX, NY, NZ), dtype=np.uint8)
    for p in range(len(X)):
        z = model.eval(px[p]).as_long()
        for y in range(NY):
            for i, run in enumerate(X[p]["rows"][y]):
                start = model.eval(sx[p][y][i]).as_long()
                volume[start:start + run, y, z] = 1
    print(f"volume solved: {volume.shape}, {int(volume.sum())} ones")
    np.save(HERE / "volume.npy", volume)
    return volume


def make_words(volume):
    words = [0] * ROOMS
    for x in range(NX):
        for y in range(NY):
            for z in range(NZ):
                if volume[x, y, z]:
                    u = (x // 4) + 8 * (y // 4) + 48 * (z // 4)
                    k = (x % 4) + 4 * (y % 4) + 16 * (z % 4)
                    words[u] |= 1 << k
    assert all(((w >> 60) & 0xF) == 0xF for w in words)
    return words


def make_doors(words):
    doors = []
    for word in words:
        room = []
        for offset in (0, 18, 36):
            door = (word >> offset) & ((1 << 18) - 1)
            if door == (1 << 18) - 1:
                continue
            room.append((door & 511, (door >> 9) & 255, (door >> 17) & 1))
        doors.append(room)
    return doors


def balanced_distances(doors):
    pushes = []
    pops_by_tag = defaultdict(list)
    for u, room in enumerate(doors):
        for to, tag, action in room:
            if action == 0:
                pushes.append((u, to, tag))
            else:
                pops_by_tag[tag].append((u, to))

    dist = np.full((ROOMS, ROOMS), INF, dtype=np.int64)
    np.fill_diagonal(dist, 0)
    for iteration in range(100):
        before = dist.copy()
        for u, a, tag in pushes:
            for b, v in pops_by_tag[tag]:
                value = int(dist[a, b]) + 2
                if value < dist[u, v]:
                    dist[u, v] = value
        for k in range(ROOMS):
            dist = np.minimum(dist, dist[:, k][:, None] + dist[k, :][None, :])
        changed = int((dist != before).sum())
        print(f"iteration {iteration}: {changed} changed cells; d(start,exit)={dist[272, 117]}")
        if changed == 0:
            break
    np.save(HERE / "balanced_dist.npy", dist)
    return dist


def read_ticks(words, doors, dist, clock):
    alpha = ALPHABET
    chars = [alpha[(w >> 54) & 63] for w in words]
    push = [[] for _ in range(ROOMS)]
    pop = defaultdict(list)
    for u, room in enumerate(doors):
        for to, tag, action in room:
            if action == 0:
                push[u].append((to, tag))
            else:
                pop[tag].append((u, to))
    pop_to = defaultdict(list)
    for tag, entries in pop.items():
        for b, v in entries:
            pop_to[v].append((b, tag))

    @lru_cache(None)
    def decompose(u, v):
        d = int(dist[u, v])
        if d == 0:
            return ("base",)
        for a, tag in push[u]:
            for b, other in pop_to[v]:
                if tag == other and int(dist[a, b]) + 2 == d:
                    return ("wrap", a, b)
        for w in range(ROOMS):
            if w != u and w != v and int(dist[u, w]) < INF and int(dist[w, v]) < INF:
                if int(dist[u, w]) + int(dist[w, v]) == d:
                    return ("split", w)
        raise RuntimeError((u, v, d))

    def char_at(u, v, k):
        while True:
            d = int(dist[u, v])
            if k == 0:
                return chars[u]
            if k == d:
                return chars[v]
            kind = decompose(u, v)[0]
            if kind == "base":
                return chars[u]
            if kind == "wrap":
                _, a, b = decompose(u, v)
                if k == 1:
                    return chars[a]
                if k == 1 + int(dist[a, b]):
                    return chars[b]
                u, v, k = a, b, k - 1
            elif kind == "split":
                w = decompose(u, v)[1]
                left = int(dist[u, w])
                if k < left:
                    v = w
                elif k == left:
                    return chars[w]
                else:
                    u = w
                    k -= left
            else:
                raise RuntimeError((u, v, k))

    start, goal = clock["entry"], clock["exit"]
    answer = "".join(char_at(start, goal, t) for t in clock["ticks"])
    return answer


def main():
    sys.setrecursionlimit(100000)
    X, Y, Z, clock = load_inputs()
    volume = solve_volume(X, Y, Z)
    words = make_words(volume)
    print(f"288 rooms; start char={ALPHABET[(words[272] >> 54) & 63]}, exit char={ALPHABET[(words[117] >> 54) & 63]}")
    doors = make_doors(words)
    print(f"{sum(len(d) for d in doors)} doors")
    dist = balanced_distances(doors)
    print(f"shortest balanced walk 272 -> 117: {int(dist[272, 117])} ticks")
    answer = read_ticks(words, doors, dist, clock)
    print(answer)
    print(f"0xV01D{{{answer}}}")


if __name__ == "__main__":
    main()
