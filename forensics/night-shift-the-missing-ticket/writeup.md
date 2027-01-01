---
title: "Night Shift — The Missing Ticket"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: forensics
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{91DE1CB6766D5C5C|2|7|3824}"
---

# Night Shift — The Missing Ticket

**0xV01D CTF 2026 Qualifiers · Forensics**  
Team **mast3rm1nds** · write-up by **0xpoisonous**

**Flag:** `0xV01D{91DE1CB6766D5C5C|2|7|3824}`

> **Part 5 of 8 — Night Shift (SIDE B) | DFIR**  
> Recover all twelve seconds. Give the first 16 hex characters of SHA-256 over the raw interleaved PCM in playback order, without a WAV header. Then give the sequence number, roll and job of the last valid print command in broadcast order that was never canceled.
>
> Answer format: `hash16|seq|roll|job`

## Summary

Take the twelve seconds of the cart in playback order, rebuild them from the four-bank RAID stripe map, and use parity to recover the four damaged seconds. Hashing the raw stereo PCM gives a digest beginning `91DE1CB6766D5C5C`.

The return-line signal is carried opposite-polarity in L and R, so it lives in the difference channel. That channel carries a 512 bit/s FSK print-command stream. Decoding it and applying the opcode rules gives the last print command that was never canceled: sequence **2**, roll **7**, job **3824**.

```text
0xV01D{91DE1CB6766D5C5C|2|7|3824}
```

## 1. Inputs from the previous parts

Part 4 established the stripe map. The read-order banks are `H27 G10 C81 F92` (indices 0-3), the saved pointers at reference stripe 184 are `H27=201, G10=153, C81=193, F92=230`, and the zone split is at stripe `0x4000`. For each zone the list begins with the parity bank and continues with the three data banks:

```text
Zone A, first stripe (stripe 0):     [1, 3, 0, 2],  step +1
Zone B, first stripe (stripe 16384): [2, 1, 0, 3],  step -1
```

```python
A = [1, 3, 0, 2]
B = [2, 1, 0, 3]

def bank_at(stripe, pos):          # pos 0 = parity, 1..3 = data seconds 3s..3s+2
    if stripe < 0x4000:
        return A[(pos + stripe) % 4]
    return B[(pos - (stripe - 0x4000)) % 4]

def physical_row(stripe, bank):
    return (POINTER[READ_ORDER[bank]] - 184 + stripe) % 32768
```

Part 3 accepted these four source ranges, in this playback order:

```text
81271 + 3,   22171 + 4,   53042 + 2,   12806 + 3
```

They total `3 + 4 + 2 + 3 = 12` seconds. The ranges are not in ascending order; keep this order when building the cart. For logical second `t`, use `stripe, slot = divmod(t, 3)` and read bank `bank_at(stripe, slot + 1)`. Each block is 65,536 bytes = 16,384 stereo frames of signed 16-bit little-endian samples.

## 2. Recover the four damaged seconds

`raid/ddrescue.csv` lists 118 unreadable 64 KiB blocks. Mapping them through the stripe map and intersecting with the cart leaves four damaged data seconds. Each stripe has exactly one bad block; the parity block is intact.

| logical second | stripe | slot | pos | bank | physical row |
|---:|---:|---:|---:|---|---:|
| 81272 | 27090 | 2 | 3 | G10 (1) | 27059 |
| 22174 | 7391 | 1 | 2 | F92 (3) | 7437 |
| 53042 | 17680 | 2 | 3 | F92 (3) | 17726 |
| 12807 | 4269 | 0 | 1 | H27 (0) | 4286 |

For a damaged data position, XOR the other three blocks of the same stripe. Since parity = data0 XOR data1 XOR data2, the missing block is parity XOR the two intact data blocks. The other eight cart seconds are read directly.

## 3. Hash the recovered PCM

Concatenate the 12 blocks in playback order. The result is 12 × 65,536 = 786,432 bytes, already the raw interleaved stereo PCM (there is no WAV header to strip).

```text
sha256(raw) = 91de1cb6766d5c5c39bd6bbc8f83041daf501684bc9af6700d50ca6122428c5c
first 16   = 91DE1CB6766D5C5C
```

Use the raw stereo bytes, not a mono mix. The first 16 hex digits are the first answer field.

## 4. Find the hidden print-command channel

`raid/field.txt` describes the PCM as signed 16-bit little-endian stereo at 16,384 Hz. It also says the mono send is half the sum, and that the return-line signal is equal and opposite in the two channels. So the normal programme lives in `(L + R) / 2`; the hidden signal is in the difference:

```python
diff = (L.astype("int64") - R.astype("int64")) // 2
```

That channel is FSK. `booth/service.txt` gives the format:

- 512 bit/s; **2048 Hz = 0**, **4096 Hz = 1**.
- Each byte is sent least-significant bit first, with no stop bits.
- Sync is the six bytes `55 55 55 55 D3 91`, followed by `u16 seq, u8 op, u8 roll, u16 job`, then `CRC32 IEEE u32` over those six payload bytes.
- opcode 1 = prepare, 2 = print, 3 = cancel print for the same roll and job. Ignore frames with a bad CRC.

At 16,384 samples/s and 512 bit/s, one bit is exactly 32 samples. The 12 seconds give 196,608 samples = 6,144 bits = 768 bytes. Take the absolute FFT of every 32-sample block and compare the magnitude at 2048 Hz with 4096 Hz. Because the wire byte order is LSB-first, reverse each group of eight bits before packing it into a byte. Trying the eight possible bit phases and checking CRC finds seven distinct frames:

| sync start (sample) | time (s) | seq | op | roll | job | CRC32 |
|---:|---:|---:|---|---:|---:|---|
| 352 | 0.021 | 65533 | 2 print | 4 | 3813 | OK |
| 28608 | 1.746 | 65534 | 1 prepare | 5 | 3815 | OK |
| 53120 | 3.242 | 65535 | 2 print | 5 | 3815 | OK |
| 74976 | 4.576 | 0 | 3 cancel | 5 | 3815 | OK |
| 96512 | 5.891 | 1 | 1 prepare | 7 | 3824 | OK |
| 111392 | 6.799 | 2 | 2 print | 7 | 3824 | OK |
| 132512 | 8.088 | 3 | 2 print | 8 | 3816 | **bad** |

The sequence counter wraps: after 65535 the next frame is sequence 0. The hint says time ordering continues when the counter returns to zero, so order by the sample position, not by numeric sequence. For example, sequence 0 is a cancel frame at 4.576 s, between sequence 65535 and sequence 1.

## 5. Pick the last valid, never-canceled print command

Discard the frame with the bad CRC (seq 3, roll 8, job 3816). Now look at the CRC-valid opcode-2 print commands in time order:

- seq 65533, roll 4, job 3813 at 0.021 s — a print command, never canceled.
- seq 65535, roll 5, job 3815 at 3.242 s — canceled by the seq 0 opcode-3 frame for the same roll/job at 4.576 s.
- seq 2, roll 7, job 3824 at 6.799 s — a print command, never canceled.

The last valid print command that was never canceled is therefore:

```text
seq  = 2
roll = 7
job  = 3824
```

The complete answer content is `91DE1CB6766D5C5C|2|7|3824`. The `START.html` validator confirms the whole string:

```text
sha256("SB26-recut/5/" + "91DE1CB6766D5C5C|2|7|3824")
= 619b0d59c1110af5ec8623dc5329a4fa61ef8ae0b5128d8c61e9c7e8f31fff11
```

This matches the Part 5 key embedded in `START.html`. Wrapped in the platform flag format:

```text
0xV01D{91DE1CB6766D5C5C|2|7|3824}
```

After a platform-side fix, the final team page showed this challenge as solved.

## 6. Solver

[solve.py](solve.py) needs only `raid/quad.raw`, `raid/ddrescue.csv` and the accepted Part 3 ranges and Part 4 stripe constants (all copied into the script). It uses NumPy for the parity XOR and FFT bit decoding.

```bash
python solve.py /path/to/NightShift
```

It repairs the four damaged seconds, prints the full SHA-256 and its 16-character prefix, lists every FSK frame with its time and CRC verdict, then prints:

```text
recovered seconds: 81272,22174,53042,12807
hash16: 91DE1CB6766D5C5C
...
last valid, never-canceled print: seq=2 roll=7 job=3824
answer: 0xV01D{91DE1CB6766D5C5C|2|7|3824}
```
