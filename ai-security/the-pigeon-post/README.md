# The Pigeon Post

**Category:** AI Security

24 race slips, a weighted VIP pair and exactly three corrupted scores. Solve the weighted inversion constraints to recover the finish, the VIP letters and the bad slips.

## Files

- [Full writeup](writeup.md)
- [Flag](flag.txt)
- [solve.py](solve.py) — Z3 solver (try all 45 VIP pairs)
- [state.json](state.json) — the 24 slips and printed scores

Run `python solve.py` (requires `z3-solver`); the accepted answer is `BJFCADEHGI BF 5 11 24`.
