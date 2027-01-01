---
title: "Vesper"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: web
points: 500
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{echo_hammer_sweeps_frost_row_crosses_glade}"
---

# Vesper — The Oath at the Edge of the Board

**0xV01D CTF 2026 Qualifiers · Web**
Team **mast3rm1nds** · write-up by **0xpoisonous**

> The king has outlived every blade. Four bells toll for the fallen. What oath will end his reign?

---

## TL;DR

Vesper looks like a pixel-art boss game, but the real challenge is the protocol behind it.

1. After each death, **game.js** calls `/bell/0` … `/bell/3` and receives a witness: an 8×8 glass bitmap plus a margin.
2. The response headers leak two pieces of metadata: `Link: </vestry>; rel="appendix"` and `X-True-North`.
3. The `/vestry` endpoint gives an 8×8 stone grid and an epitaph explaining the rules.
4. Rotate the glass whose true north is `W`, keep cells covered by **exactly two** panes, then find the unique 23-cell orthogonal path from `(0,0)` to `(7,7)` matching the row and column quotas.
5. Read the stone letters along the path. **At every bend, read the transposed cell** — the reflection across the NW–SE diagonal.
6. The resulting 23-letter oath is accepted by `POST /oath`, which returns the flag.

**Flag:** `0xV01D{echo_hammer_sweeps_frost_row_crosses_glade}`

---

## 1. Reading the game

The instance opened on a page titled **VESPER • The Undying King** — a tiny side-view boss fight. The only obvious input was the **OATH** button. Its dialog had a `maxlength=23` field and the hint:

> Four falls. Four witnesses.  
> Listen where the bells return.

That hint was literal. The client code in `game.js` contains this in its damage handler:

~~~js
if (hp <= 0) {
  mode = 'dead';
  fetch('/bell/' + (falls++ % 4)).then(r => r.json()).catch(() => {})
}
~~~

Every death advances through four bell endpoints. No special access was needed to query them:

~~~bash
curl -si "$HOST/bell/0"
curl -si "$HOST/bell/1"
curl -si "$HOST/bell/2"
curl -si "$HOST/bell/3"
~~~

## 2. The response headers were part of the puzzle

A body-only request is not enough here. The headers of the bell responses carry:

- `X-True-North` — an orientation for that witness's glass
- `Link: </vestry>; rel="appendix"` — the next endpoint

The four witnesses returned:

| Bell | Witness | X-True-North | margin |
|---|---|---|---:|
| 0 | 1 | `N` | `[2,2,3,1,3,5,2,5]` |
| 1 | 2 | `W` | `[5,4,4,4,3,1,1,1]` |
| 2 | 3 | `N` | `"From west to east the second choir counts columns."` |
| 3 | 4 | `N` | `"The first counts rows from the north."` |

The two string margins explain the two numeric arrays:

- the **first** numeric margin — witness 1's `[2,2,3,1,3,5,2,5]` — is the number of path cells in each row, north to south;
- the **second** numeric margin — witness 2's `[5,4,4,4,3,1,1,1]` — is the number of path cells in each column, west to east.

Fetching the linked appendix gives `/vestry`:

~~~json
{
  "stone": ["DMNEJNJB","RUGJUXUV","JRSRUZMK","URQXUJPA",
            "JRUKVXRX","APHUKJTK","EXDQKFDC","WLDEEEZU"],
  "epitaph": [
    "Four panes. Turn each until its true north faces the sky.",
    "Only the stones seen by exactly two may bear your weight.",
    "From the northwest corner to the southeast, visit 23 distinct stones. Never step diagonally. Obey both choirs.",
    "Speak each letter on your road, including both gates. At every bend read instead its reflection across the line joining the gates."
  ]
}
~~~

The four glass bitmaps behind those margins:

~~~text
W1 (N)             W2 (W)             W3 (N)             W4 (N)
...###..           #.#.#..#           .###...#           ####..#.
#.#.#.#.           ..#.##.#           ...##.##           .#......
####.#..           ##.#####           ..##..##           #..####.
####...#           ...##.##           .#.##.#.           .#.#.##.
###.....           ......#.           ##.##.#.           .#.#...#
####.###           .#.##.#.           #..###.#           .##.#.##
#.#.###.           .###...#           .#......           .###..##
#..#....           #..#..##           .#.###.#           #.....#.
~~~

## 3. Turn north, then count the panes

Witness 2 says `X-True-North: W`. Its grid is rotated; rotate the glass 90° clockwise so north is up again:

~~~python
def rot_cw(g):
    return [''.join(g[7-c][r] for c in range(8)) for r in range(8)]
~~~

With all four glasses upright, `#` is a pane that covers a cell. Keep a stone only when **exactly two** of the four glasses cover it. That gives the allowed-walk grid:

~~~text
###..#.#
.##.#.#.
###..#.#
#.#.###.
#.###.##
#####...
##.####.
.#.#####
~~~

## 4. Finding the 23-cell path

The constraints from the epitaph and the margins are:

- start at `(0,0)` and finish at `(7,7)`;
- visit exactly 23 distinct cells;
- move orthogonally only;
- each row uses its quota from witness 1;
- each column uses its quota from witness 2.

A small DFS with row/column pruning finds the path. The numbering below is the visit order:

~~~text
01 02 .. .. .. .. .. ..
.. 03 04 .. .. .. .. ..
07 06 05 .. .. .. .. ..
08 .. .. .. .. .. .. ..
09 .. 13 14 .. .. .. ..
10 11 12 15 16 .. .. ..
.. .. .. 18 17 .. .. ..
.. .. .. 19 20 21 22 23
~~~

Coordinate sequence:

~~~text
00 01 11 12 22 21 20 30 40 50 51 52
42 43 53 54 64 63 73 74 75 76 77
~~~

## 5. Reading the oath

Read the stone at each cell of the path. There is one twist:

> At every bend read instead its reflection across the line joining the gates.

The gates are the NW start `(0,0)` and SE finish `(7,7)`, so the line joining them is the main diagonal. Reflecting a cell across that line means **swap row and column**: `(r,c) → (c,r)`.

For example, the path goes from `(0,1)` to `(1,1)` to `(1,2)`; `(0,1)` is a bend, so read `stone[1][0] = R` instead of `stone[0][1]`. Straight steps read normally, and both gate cells are included.

Applying that rule to all 23 cells produces:

~~~text
DRURSRNUJNPZUUJXRPAEEZU
~~~

That string reads like an oath; the naive, un-reflected reading does not.

## 6. Submitting the oath

The client submits the field directly as the request body — not as JSON:

~~~js
fetch('/oath', { method: 'POST', body: $('#input').value })
~~~

So the final request is:

~~~bash
curl -s -X POST -H 'Content-Type: text/plain' --data 'DRURSRNUJNPZUUJXRPAEEZU' "$HOST/oath"
~~~

Response:

~~~json
{"flag":"0xV01D{echo_hammer_sweeps_frost_row_crosses_glade}"}
~~~

**Flag:** `0xV01D{echo_hammer_sweeps_frost_row_crosses_glade}`

### Evidence snapshot

The header from witness 2 — the response that tells us to rotate its glass:

~~~text
HTTP/1.1 200 OK
X-True-North: W
Link: </vestry>; rel="appendix"
Content-Type: application/json

{"witness":2,"glass":[...],"margin":[5,4,4,4,3,1,1,1]}
~~~

The solver confirms that the resulting 23 coordinates satisfy both quotas and prints:

~~~text
path: 00 01 11 12 22 21 20 30 40 50 51 52 42 43 53 54 64 63 73 74 75 76 77
oath: DRURSRNUJNPZUUJXRPAEEZU
~~~

And the final submission returned HTTP 200:

~~~json
{"flag":"0xV01D{echo_hammer_sweeps_frost_row_crosses_glade}"}
~~~

## 7. What was worth taking away

- **Response headers are attack surface.** `Link` found `/vestry`; `X-True-North` supplied the missing rotation rule. Use `curl -i`, not just the JSON body.
- **Read client JavaScript when something "just works".** The `/bell/` route was visible only in the death handler.
- **Treat the prose as formal constraints.** "Exactly two", "23 distinct", "never diagonally", "both choirs" and "at every bend" each remove a large part of the search space.
- **The witness margin fields can change type.** Two witnesses gave arrays, two gave sentences that explain how those arrays are interpreted.
- **Turn "reflection across the line between the gates" into a concrete operation.** The line is the main diagonal, so the reflection is just `(r,c) → (c,r)`.
- The intended answer is not a guessable phrase. It falls out of solving the grid; the final check is whether the oath reads as a sentence.

---

## Appendix — clean solver

~~~python
# Vesper / 0xV01D CTF 2026 qualifiers — solver for the captured witness data
G = [
 ["...###..","#.#.#.#.","####.#..","####...#","###.....","####.###","#.#.###.","#..#...."],
 ["#.#.#..#","..#.##.#","##.#####","...##.##","......#.",".#.##.#.",".###...#","#..#..##"],
 [".###...#","...##.##","..##..##",".#.##.#.","##.##.#.","#..###.#",".#......",".#.###.#"],
 ["####..#.",".#......","#..####.",".#.#.##.",".#.#...#",".##.#.##",".###..##","#.....#."],
]
ROWS = [2,2,3,1,3,5,2,5]
COLS = [5,4,4,4,3,1,1,1]
STONES = ["DMNEJNJB","RUGJUXUV","JRSRUZMK","URQXUJPA",
          "JRUKVXRX","APHUKJTK","EXDQKFDC","WLDEEEZU"]

def rotcw(g):
    return ["".join(g[7-c][r] for c in range(8)) for r in range(8)]

# X-True-North: W for witness 2 — rotate clockwise.
g = [G[0], rotcw(G[1]), G[2], G[3]]
allowed = {(r,c) for r in range(8) for c in range(8)
           if sum(gg[r][c] == '#' for gg in g) == 2}

row_left, col_left = ROWS[:], COLS[:]
path, seen = [(0,0)], {(0,0)}
row_left[0] -= 1
col_left[0] -= 1

def dfs(r, c):
    if len(path) == 23:
        return (r,c) == (7,7) and not any(row_left) and not any(col_left)
    for dr, dc in ((1,0),(-1,0),(0,1),(0,-1)):
        nr, nc = r+dr, c+dc
        if (nr,nc) not in allowed or (nr,nc) in seen: continue
        if row_left[nr] <= 0 or col_left[nc] <= 0: continue
        seen.add((nr,nc)); path.append((nr,nc))
        row_left[nr] -= 1; col_left[nc] -= 1
        if dfs(nr,nc): return True
        row_left[nr] += 1; col_left[nc] += 1
        path.pop(); seen.remove((nr,nc))
    return False

assert dfs(0,0)

oath = ""
for i,(r,c) in enumerate(path):
    bend = 0 < i < len(path)-1 and (
        (r-path[i-1][0]) != (path[i+1][0]-r) or
        (c-path[i-1][1]) != (path[i+1][1]-c)
    )
    rr, cc = (c,r) if bend else (r,c)   # reflect across the main diagonal
    oath += STONES[rr][cc]

print("path:", " ".join(f"{r}{c}" for r,c in path))
print("oath:", oath)
# oath: DRURSRNUJNPZUUJXRPAEEZU
~~~

*The witness data above is instance-specific; use the data returned by your own instance when replaying it.*
