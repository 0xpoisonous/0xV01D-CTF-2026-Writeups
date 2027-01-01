# The Blind Loom

**Category:** Reverse — 0xV01D CTF 2026 Qualifiers

Two passes of a data-dependent permutation over 48 alphabet indices. The final check is two 48-cycle adjacency signatures; invert pass 1 for each of its 96 dihedral orientations and check pass 0 to recover the thread.

## Files

- [Full writeup](writeup.md)
- [Flag](flag.txt)
- [solve.c](solve.c) — inverse-weave search (OpenMP)
- [solve.py](solve.py) — compiles [solve.c](solve.c) and runs it against `loom`