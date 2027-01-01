---
title: "The Last Choir"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: reverse
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{QWJ33nW3WJtpWt3JWWt7QJQWJ3J3nnn37QJ3p3pnJQpJ777WnppJQ3W7nWJ7ppQpQnQnWJ37JpQ7tpt}"
---

# The Last Choir

**Category:** Reverse — 500 pts  
**Team:** mast3rm1nds · **Writeup by:** 0xpoisonous  
**Flag:** `0xV01D{QWJ33nW3WJtpWt3JWWt7QJQWJ3J3nnn37QJ3p3pnJQpJ777WnppJQ3W7nWJ7ppQpQnQnWJ37JpQ7tpt}`

## Summary

`choir` / `choir.exe` read one 87-byte line: `0xV01D{`, 79 body characters, `}`. The body uses the alphabet `J7pQ3nWt` (indexed 0..7). Those 79 values drive a removal state machine whose cues depend on earlier choices. I built a subtree DP over `(removal index, depth, cue)`, found the single possible root outcome `(79, 19)`, reconstructed one way to reach it, and replayed the removal indices to get the original seating order.

## Input handling

`main` requires `strlen(s) == 0x57` (87), `memcmp(s, "0xV01D{", 7) == 0` and `s[86] == '}'`. It maps each of the 79 body characters with `strchr("J7pQ3nWt", c)`. The resulting index array (0..7 per seat) is what the validator edits.

## The removal machine

State at a node: removal index `i`, depth `h`, cue `a`, plus the 2048-byte lookup table `TBL` at file offset `0x2040` (79 blocks of 2048 bytes). The root state is `i = 0`, `h = 0`, `a = 5`.

At state 0 with cue `a`:

```text
idx = (a * 11 + i * 7) % (79 - i)
v   = P[idx]
remove P[idx]                       (memmove, the seats close up)
r   = (v + 0xa0 - a - i) % 8
c   = r % 4
```

`r < 4` means a leaf: one lookup is done and the node returns. `r >= 4` means an internal node with two children:

* first child cue: `a1 = (3*a + 5*c + i + h) % 8`, at depth `h+1`;
* after the first child returns state `r1` and removes `n1` seats, second child cue: `a2 = (3*c + a + r1 + q) % 8`, where `q` is the number of completed lookups at that point (`q = i - h + n1`);
* the depth limit is 12 (`h < 12`).

After both children return states `r1`, `r2`, the node does one lookup, whose index includes both children:

```text
block = (i - h) + n1 + n2
index = (73*i + 91*h + 357*a + 491*c + 27*r1 + 41*r2 + 6*r1*r2) % 2048
v = TBL[block * 2048 + index]
```

A leaf uses the same formula without the child terms, in block `i - h`:

```text
index = (73*i + 91*h + 357*a + 491*c) % 2048
v = TBL[(i - h) * 2048 + index]
```

A zero lookup is fatal. A nonzero lookup becomes the state value returned to the parent. At the end the validator accepts only if all 79 seats were removed, all 79 lookups were nonzero, and the final returned state is `19`.

## DP

Let `F(i, h, a)` be the set of `(subtree size, returned state)` pairs reachable by a state-0 subtree whose node starts at removal index `i`, depth `h` and cue `a`. The base is a leaf over `c = 0..3`; the recursive part tries both children and then the lookup. The whole recurrence is:

```python
@lru_cache(None)
def F(i, h, a):
    if i >= 79:
        return frozenset()
    j = i - h                             # completed lookups at this node
    out = set()
    for c in range(4):
        v = TBL[j * 2048 + (i * 73 + h * 91 + a * 357 + c * 491) % 2048]
        if v:
            out.add((1, v))
    if h < 12:
        for c in range(4):
            a1 = (3 * a + 5 * c + i + h) % 8
            for n1, r1 in F(i + 1, h + 1, a1):
                i1 = i + 1 + n1
                if i1 >= 79:
                    continue
                a2 = (3 * c + a + r1 + j + n1) % 8
                for n2, r2 in F(i1, h + 1, a2):
                    idx = (i * 73 + h * 91 + a * 357 + c * 491
                           + r1 * 27 + r2 * 41 + 6 * r1 * r2) % 2048
                    v = TBL[(j + n1 + n2) * 2048 + idx]
                    if v:
                        out.add((1 + n1 + n2, v))
    return frozenset(out)

assert F(0, 0, 5) == frozenset({(79, 19)})
```

`F(0,0,5)` returns exactly one outcome, `(79, 19)`. To reconstruct a valid tree, walk from the root and pick the first `c` whose child outcomes match the required `(n, state)`; an internal choice is stored as `c + 4` so it can be distinguished from a leaf choice `c`.

## Rebuilding the seating order

The validator removes from the current (shrinking) seat list at `idx = (a*11 + i*7) % (79-i)`, where `i` is the preorder removal index. Walk the chosen tree in that same preorder, pop `pos = seats.pop(idx)` from a list of the original positions, and set that original seat to:

```text
value[pos] = (choice + a + i) % 8
```

where `choice` is `c` for a leaf and `c + 4` for an internal node. Mapping each value through `J7pQ3nWt` gives the 79-character body:

```text
QWJ33nW3WJtpWt3JWWt7QJQWJ3J3nnn37QJ3p3pnJQpJ777WnppJQ3W7nWJ7ppQpQnQnWJ37JpQ7tpt
```

## Verification

[solve.py](solve.py) redoes the DP and reconstruction from the `choir` binary's own table. Point it at the Linux build's table carrier:

```bash
python3 solve.py /path/to/choir
```

Feeding the resulting line to the original checkers:

```text
$ printf '%s\n' '0xV01D{QWJ33nW3WJtpWt3JWWt7QJQWJ3J3nnn37QJ3p3pnJQpJ777WnppJQ3W7nWJ7ppQpQnQnWJ37JpQ7tpt}' | ./choir
Accepted
$ printf '%s\n' '0xV01D{QWJ33nW3WJtpWt3JWWt7QJQWJ3J3nnn37QJ3p3pnJQpJ777WnppJQ3W7nWJ7ppQpQnQnWJ37JpQ7tpt}' | ./choir.exe
Accepted
```

Both builds exit 0; a wrong line prints `Rejected` and exits 1.

## Flag

```text
0xV01D{QWJ33nW3WJtpWt3JWWt7QJQWJ3J3nnn37QJ3p3pnJQpJ777WnppJQ3W7nWJ7ppQpQnQnWJ37JpQ7tpt}
```