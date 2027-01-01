#!/usr/bin/env python3
"""The Last Choir - recover the 79-char flag body with a subtree DP.

Usage: python3 solve.py [path/to/choir]

The validator reads from the 79*2048-byte table at file offset 0x2040 and
drives a removal state machine.  F(i, h, a) is the set of possible
(subtree size, returned state) pairs for a state-0 node with removal
index i, depth h and cue a.  F(0, 0, 5) has one outcome: (79, 19).
Follow that outcome to recover every cue and choice, then replay the
removal order to map the indices back to their original positions.
"""
import sys
from functools import lru_cache
from pathlib import Path

sys.setrecursionlimit(10000)

N = 79
ALPH = 'J7pQ3nWt'
TABLE_OFF = 0x2040
TABLE_LEN = N * 2048

tbl = b''


@lru_cache(None)
def F(i, h, a):
    if i >= N:
        return frozenset()
    j = i - h
    out = set()
    for c in range(4):
        v = tbl[j * 2048 + (i * 73 + h * 91 + a * 357 + c * 491) % 2048]
        if v:
            out.add((1, v))
    if h < 12:
        for c in range(4):
            a1 = (3 * a + 5 * c + i + h) % 8
            for n1, r1 in F(i + 1, h + 1, a1):
                i1 = i + 1 + n1
                if i1 >= N:
                    continue
                a2 = (3 * c + a + r1 + j + n1) % 8
                for n2, r2 in F(i1, h + 1, a2):
                    if 1 + n1 + n2 > N - i:
                        continue
                    idx = (i * 73 + h * 91 + a * 357 + c * 491
                           + r1 * 27 + r2 * 41 + 6 * r1 * r2) % 2048
                    v = tbl[(j + n1 + n2) * 2048 + idx]
                    if v:
                        out.add((1 + n1 + n2, v))
    return frozenset(out)


def find(i, h, a, n, want):
    """Which of the 4 choices yields subtree size n and returned state want?"""
    j = i - h
    for c in range(4):
        v = tbl[j * 2048 + (i * 73 + h * 91 + a * 357 + c * 491) % 2048]
        if n == 1 and v == want:
            return ('leaf', c)
    if h < 12:
        for c in range(4):
            a1 = (3 * a + 5 * c + i + h) % 8
            for n1, r1 in F(i + 1, h + 1, a1):
                i1 = i + 1 + n1
                if i1 >= N:
                    continue
                a2 = (3 * c + a + r1 + j + n1) % 8
                for n2, r2 in F(i1, h + 1, a2):
                    if 1 + n1 + n2 != n:
                        continue
                    idx = (i * 73 + h * 91 + a * 357 + c * 491
                           + r1 * 27 + r2 * 41 + 6 * r1 * r2) % 2048
                    if tbl[(j + n1 + n2) * 2048 + idx] == want:
                        return ('node', c, n1, r1, n2, r2, a1, a2)
    raise RuntimeError((i, h, a, n, want))


def main():
    global tbl
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('choir')
    data = path.read_bytes()
    tbl = data[TABLE_OFF:TABLE_OFF + TABLE_LEN]
    assert len(tbl) == TABLE_LEN

    root = F(0, 0, 5)
    assert root == frozenset({(79, 19)}), root

    cue = [0] * N
    choice = [0] * N

    def walk(i, h, a, n, want):
        cue[i] = a
        got = find(i, h, a, n, want)
        if got[0] == 'leaf':
            choice[i] = got[1]
            return
        _, c, n1, r1, n2, r2, a1, a2 = got
        choice[i] = c + 4
        walk(i + 1, h + 1, a1, n1, r1)
        walk(i + 1 + n1, h + 1, a2, n2, r2)

    walk(0, 0, 5, 79, 19)

    order = list(range(N))
    value = [0] * N
    for i in range(N):
        idx = (cue[i] * 11 + i * 7) % (N - i)
        pos = order.pop(idx)
        value[pos] = (choice[i] + cue[i] + i) % 8

    flag = '0xV01D{' + ''.join(ALPH[v] for v in value) + '}'
    print(flag)


if __name__ == '__main__':
    main()