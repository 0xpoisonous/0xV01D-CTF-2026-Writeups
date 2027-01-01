# Kebab FM

**Category:** AI Security

A 7×7 Latin height grid with two swapped edge readings and two exchanged value weights. A Z3 model over every weight pair recovers the grid and the four DJ totals.

## Files

- [Full writeup](writeup.md)
- [Flag](flag.txt)
- [solve.py](solve.py) — Z3 solver (try all 21 height pairs)
- [state.json](state.json) — row/column readings and DJ checks

Run `python solve.py` (requires `z3-solver`); the accepted answer starts with `36`.
