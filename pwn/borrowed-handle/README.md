# BORROWED HANDLE

**Category:** Pwn

A native service with an 8-slot object table, stale references and a handle generation that wraps back to an old value. A 1023-byte parcel makes the 16-bit generation cycle after 64 releases.

## Files

- [Full writeup](writeup.md)
- [Flag](flag.txt)
- [exploit.py](exploit.py) — working exploit
- [source/](source/) — the service source from the handout
- [libc.so.6](libc.so.6) — exact libc used for the offset
