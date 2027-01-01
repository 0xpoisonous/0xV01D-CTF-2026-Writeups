---
title: "VOIDBREAKER"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: reverse
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{c0r3_br34ch_n0_c0d3_t00_d33p}"
---

# VOIDBREAKER

**Category:** Reverse — 359 pts — hard  
**Challenge author:** 0xCicada  
**Team:** mast3rm1nds · **Writeup by:** 0xpoisonous  
**Flag:** `0xV01D{c0r3_br34ch_n0_c0d3_t00_d33p}`

## Summary

`voidbreaker.exe` is a self-contained 64-bit Windows game drawn with GDI. Its `VOID CORE` has 2,147,483,647 hit points, so shooting it down is not the intended path. The breach branch at `0x140002482` jumps to `0x140002a91`, which decrypts five 8-byte blocks from `.rdata` with 32-round XTEA. The decrypted bytes are the flag.

The plaintext is stored with the two 32-bit halves of every block swapped by the routine's store order. Swapping them back and dropping the trailing `0x04` padding gives the flag.

## The decrypt data

The ciphertext is 40 bytes at RVA `0x6180` (file offset `0x4380`). The 16-byte key is at RVA `0x6220` (file offset `0x4420`).

```text
ciphertext: 6403632a03217add 7ee2d0f403b85859 9a03d305b708cfc8 1f1282cf76a9aab5 5bce6e2c99b9a0c7
key:        24bb19483fb99a71c9e51b6376ac2be4
```

The key is parsed as four big-endian dwords: `0x24bb1948, 0x3fb99a71, 0xc9e51b63, 0x76ac2be4`.

## The XTEA loop

At `0x140002a91` the routine copies the key to the stack and converts it to four dwords. It then loops over the five blocks. For each block it loads the two dwords with `bswap` (big-endian words) and runs 32 rounds:

```c
s = 0xC6EF3720;                  // 32 * 0x9E3779B9 (mod 2^32)
for (int i = 0; i < 32; i++) {
    v1 -= (((v0 << 4) ^ (v0 >> 5)) + v0) ^ (s + key[(s >> 11) & 3]);
    s  -= 0x9E3779B9;
    v0 -= (((v1 << 4) ^ (v1 >> 5)) + v1) ^ (s + key[s & 3]);
}
```

This is standard XTEA decryption. The disassembly increments the round variable by `0x61C88647` (`-0x9E3779B9`) and uses `(sum >> 11) & 3` then `sum & 3` for the key index, so the two halves are the usual halves.

After the loop the routine builds its 8-byte store from `eax` (v1) first and `ecx` (v0) second, each in big-endian order. Read that raw output and the start looks like `1D{c0xV0...`. Swap the two 4-byte halves of each block:

```text
block 0 raw : 31447b63 30785630   -> 30785630 31447b63   "0xV0" + "1D{c"
all blocks  : 0xV01D{c0r3_br34ch_n0_c0d3_t00_d33p}\x04\x04\x04\x04
```

The real flag is the text up to `}`; the final block has four `0x04` bytes of padding.

## Solver

[solve.py](solve.py) parses the PE section table to map the two RVAs to file offsets, decrypts the five blocks, swaps each block's dwords back, strips the `0x04` padding and prints the flag.

```bash
python3 solve.py /path/to/voidbreaker.exe
```

The core loop:

```python
for off in range(0, 40, 8):
    v0, v1 = struct.unpack(">2I", ciphertext[off:off + 8])
    s = 0xC6EF3720
    for _ in range(32):
        v1 = (v1 - ((((v0 << 4) & 0xFFFFFFFF) ^ (v0 >> 5)) + v0
                     ^ (s + key[(s >> 11) & 3]))) & 0xFFFFFFFF
        s = (s - 0x9E3779B9) & 0xFFFFFFFF
        v0 = (v0 - ((((v1 << 4) & 0xFFFFFFFF) ^ (v1 >> 5)) + v1
                     ^ (s + key[s & 3]))) & 0xFFFFFFFF
    plain += struct.pack(">2I", v0, v1)   # undo the (v1, v0) store order
print(plain.rstrip(b"\x04").decode())
```

The script reads the ciphertext and key with `rva_to_file`, so it does not rely on the image base being fixed.

## Flag

```text
0xV01D{c0r3_br34ch_n0_c0d3_t00_d33p}
```