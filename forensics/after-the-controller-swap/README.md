# Night Shift — After the Controller Swap

**Category:** Forensics

Part 4 of the Night Shift DFIR series. The recorder is a four-bank striped image. After the controller swap, zone B uses a different stripe order from zone A. Use the saved pointers and CRC anchors to map both zones, then find the damaged seconds of the cart.

## Files

- [Full writeup](writeup.md)
- [Flag](flag.txt)
- [solve.py](solve.py) — verifies the mapping and reproduces the answer
- [context/](context/) — the small raid metadata files (field, bench, linecheck, ddrescue)
