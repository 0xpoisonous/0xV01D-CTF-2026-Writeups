# VOIDBREAKER

**Category:** Reverse — 0xV01D CTF 2026 Qualifiers

A Windows game whose VOID CORE has 2,147,483,647 HP. The breach path at `0x140002a91` decrypts five 8-byte blocks at RVA `0x6180` with 32-round XTEA and a key at RVA `0x6220`. Swap each block's dwords back to read the flag.

## Files

- [Full writeup](writeup.md)
- [Flag](flag.txt)
- [solve.py](solve.py) — reads the PE, decrypts the five blocks, fixes the word order and prints the flag