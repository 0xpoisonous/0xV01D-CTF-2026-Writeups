# The Last Choir

**Category:** Reverse — 0xV01D CTF 2026 Qualifiers

A 79-seat removal machine with data-dependent cues. A subtree DP over `(removal index, depth, cue)` has the single accepting outcome `(79, 19)`; following it and replaying the removal indices recovers the original seating order.

## Files

- [Full writeup](writeup.md)
- [Flag](flag.txt)
- [solve.py](solve.py) — DP over the table at `0x2040` in `choir`, then reconstructs and prints the flag