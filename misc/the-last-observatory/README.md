# The Last Observatory

**Category:** Misc

Three shuffled scan decks describe a 32 x 24 x 24 volume. Each 4 x 4 x 4 room becomes a 64-bit word holding a character and three push/pop doors. Read characters along the shortest balanced walk from room 272 to room 117 at the ticks in `clock.json`.

## Files

- [Full writeup](writeup.md)
- [Flag](flag.txt)
- [solve.py](solve.py) — rebuilds the volume with Z3, computes the balanced-walk closure, and reads the ticks
- [X.json](X.json), [Y.json](Y.json), [Z.json](Z.json) — scan decks
- [clock.json](clock.json) — entry, exit, and tick list