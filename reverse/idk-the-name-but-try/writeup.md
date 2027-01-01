---
title: "IDK THE NAME BUT TRY"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: reverse
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{chess_staticboard_checkmate}"
---

# IDK THE NAME BUT TRY

**Category:** Reverse  
**Team:** mast3rm1nds · **Writeup by:** 0xpoisonous  
**Flag:** `0xV01D{chess_staticboard_checkmate}`

## Summary

`idk.exe` is a stripped 64-bit Windows chess crackme. It prints a transcript and asks for an access key up to three times. Every attempt is compared with the same 35-byte session key by a constant-time memcmp. The many `0xV01D{Chess_...}` strings in the binary are decoys.

The live key is on the stack before the first prompt. I ran the binary under Wine, read its writable memory through `/proc/<pid>/mem`, and fed the candidate back to the same process. It printed `Access granted. The board is yours.`

## The static flags are bait

`strings idk.exe` lists a table of chess-themed flags such as `Chess_KnightRider_Decoy_Flag`, `Chess_CastleLong_NotTheKey` and `Chess_EnPassant_BaitFlag`. They are not accidental strings: `main` (fcn.140003420) calls fcn.1400024e0 after each input, which walks the pointer table at 0x1400060a0 and compares the input with every string. A match only prints:

```text
Decoy gate signature recognised. Live session still required.
```

Execution then continues, as the message says. After the decoy check, the game calls fcn.140002340 (a stack of anti-debug and timing checks). If that returns false it prints `The session is no longer stable.` and exits. Otherwise the real comparison is:

```c
fcn.1400023f0(input, &var_2cch + 4);   // -> "Access granted. The board is yours."
```

fcn.1400023f0 is a constant-time equality function. It first requires `strlen(input) == strlen(expected)`, then ORs the XOR of 16-byte chunks and folds the result down to a byte. There is no early exit, so three wrong tries tell you nothing new. The expected 35-byte buffer is a local (`var_2cch + 4`) that is filled before the prompt.

The code that builds it is fcn.140002520. It decrypts 88 bytes of bytecode with a 64-bit LCG XOR mask, checks an FNV-style hash, then runs a small four-register interpreter with opcodes 0x10–0x1b. Inverting that VM is the long path. By the time `access key (1/3) >` is on screen the answer is already in plain view in memory.

## Recover the live key

Environment: Kali WSL with Wine. The binary was started from a normal Python parent process, so `/proc/<pid>/mem` is readable without a debugger (and without tripping the anti-debug checks).

1. Start `wine idk.exe` and read stdout until `access key (1/3) >`.
2. Read `/proc/<pid>/maps`. Keep only readable, writable mappings; the decoys sit in the read-only image mapping.
3. Read those mappings through `/proc/<pid>/mem` and search for `0xV01D{...}`.
4. Write the candidate to the child's stdin and look for `Access granted`.

A scan of all readable maps gave 26 hits: 24 are the `Chess_*` strings in the image, and two copies of the live key are in one writable mapping (`7ffffe102000-7ffffe300000` in that run). The first copy was at `0x7ffffe2ffc00`:

```text
0xV01D{chess_staticboard_checkmate}
```

Feeding it to the waiting process gives:

```text
access key (1/3) > 
Access granted. The board is yours.
session key: 0xV01D{chess_staticboard_checkmate}
```

Do not look for a `Chess_`-prefixed answer: those strings only trip the decoy message. The live key has lowercase `chess_` and is 35 bytes long.

## Solver

[solve.py](solve.py) automates steps 1–4. Run it on Linux or in WSL (Wine is required) and pass the challenge binary; the default is `idk.exe` in the script's folder:

```bash
python3 solve.py /path/to/idk.exe
```

The core is the `/proc` scan:

```python
def writable_flag_candidates(pid):
    with open(f"/proc/{pid}/maps", encoding="ascii", errors="replace") as fp:
        maps = fp.read().splitlines()
    found = []
    for line in maps:
        cols = line.split()
        if len(cols) < 2 or "r" not in cols[1] or "w" not in cols[1]:
            continue
        lo, hi = (int(x, 16) for x in cols[0].split("-"))
        if hi - lo > 256 * 1024 * 1024:
            continue
        with open(f"/proc/{pid}/mem", "rb", buffering=0) as mem:
            mem.seek(lo)
            blob = mem.read(hi - lo)
        for m in FLAG_RE.finditer(blob):
            if m.group() not in found:
                found.append(m.group())
    return found
```

## Flag

```text
0xV01D{chess_staticboard_checkmate}
```