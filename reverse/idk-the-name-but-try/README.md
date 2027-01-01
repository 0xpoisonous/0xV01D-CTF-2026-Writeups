# IDK THE NAME BUT TRY

**Category:** Reverse — 0xV01D CTF 2026 Qualifiers

A stripped Windows chess crackme with a runtime-built session key. The `Chess_*` flags in `.rdata` are decoys; the real 35-byte key sits in writable memory at the first prompt.

## Files

- [Full writeup](writeup.md)
- [Flag](flag.txt)
- [solve.py](solve.py) — runs the binary under Wine, scans `/proc/<pid>/mem`, and feeds the live key back