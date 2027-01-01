---
title: "Canary in the Archive -- No HINTS!!!"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: forensics
flag_format: "0XV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0XV01D{C4RV3_TH3_FR4M3}"
---

# Canary in the Archive -- No HINTS!!!

**0xV01D CTF 2026 Qualifiers · Forensics**  
Team **mast3rm1nds** · write-up by **0xpoisonous**

**Flag:** `0XV01D{C4RV3_TH3_FR4M3}`

> An incident-response team recovered a raw USB disk image used to stage a web honeypot. Determine the canonical flag from the disk and filesystem evidence.

## Summary

`archive.img` is a 33,554,432-byte raw USB image with one FAT16 partition starting at sector 2048 (volume label `FORENSICUSB`). The filesystem still lists a deleted preview frame in `WEB/CACHE`. `CASE.TXT` names that frame as the evidence and gives a short reading recipe. Taking the blue-channel LSBs in the BMP's stored row order gives:

```text
0XV01D{C4RV3_TH3_FR4M3}
```

## 1. Find the deleted frame

The MBR partition entry starts at LBA 2048 and ends at sector 65535 (FAT16, type 0x06). Use 2048 as the partition offset for Sleuth Kit:

```bash
mmls archive.img
fsstat -o 2048 archive.img | head -45
fls -r -p -o 2048 archive.img
```

`fsstat` reports FAT16, volume label `FORENSICUSB`, 512-byte sectors and 512-byte clusters. The recursive file listing is:

```text
r/r 3:    FORENSICUSB (Volume Label Entry)
r/r 4:    CASE.TXT
d/d 5:    WEB
r/r 517:  WEB/404PAGE.HTM
r/r 518:  WEB/ADMIN.HTM
r/r 519:  WEB/POLICY.TXT
d/d 520:  WEB/CACHE
r/r 533:  WEB/CACHE/CALIBR.BMP
r/r * 534: WEB/CACHE/_LAGVIEW.BMP
```

The `*` means deleted. `istat -o 2048 archive.img 534` shows the entry is **Not Allocated**, size **24630**, name `_LAGVIEW.BMP`, with sectors 580-628. `CASE.TXT` confirms the intent:

```text
CASE: DFIR-24-0418
SOURCE: USB-17, removable challenge media
ACQUIRED: 2024-04-18 14:22 local; write blocker used
The cached web page is under WEB. The page's reveal token is not the evidence answer.
A deleted preview frame remains in WEB/CACHE. Card scrap: BLUE / quiet bit / 8 / high-first / native raster order / stop at NUL.
```

Extract both cache images:

```bash
icat -o 2048 archive.img 533 > calibr.bmp
icat -o 2048 archive.img 534 > lagview.bmp
file calibr.bmp lagview.bmp
```

Both files are 24,630 bytes: a 54-byte BMP header and 24,576 bytes of pixel data. The DIB header says 128 × 64, 24 bpp, BI_RGB. Row stride is 128 × 3 = 384 bytes and the pixel data starts at offset 54. The two files have identical headers and differ in 108 blue-channel LSBs.

## 2. Follow the card scrap

Each word in the scrap maps to one decoding choice:

- `BLUE` — read the blue channel only.
- `quiet bit` — its least significant bit.
- `8` — eight bits per output byte.
- `high-first` — MSB first: the first bit read is bit 7 of the character.
- `native raster order` — the row order stored in the BMP. The stored rows are bottom-up for a positive-height BMP, so do not flip them first.
- `stop at NUL` — stop at the first 0x00 byte.

A 24-bit BMP stores pixels as BGR, so the blue byte is byte 0 of every three-byte pixel. Read the pixel buffer in stored order (using the stride) and keep bit 0 of each blue byte.

Minimal decoder:

```python
data = open("lagview.bmp", "rb").read()
pix = data[54:]
bits = [pix[i] & 1 for i in range(0, 128 * 64 * 3, 3)]

out = bytearray()
for i in range(0, len(bits) - 7, 8):
    value = 0
    for bit in bits[i:i + 8]:
        value = (value << 1) | bit
    if value == 0:
        break
    out.append(value)

print(out.decode())
```

Output:

```text
0XV01D{C4RV3_TH3_FR4M3}
```

The decoded string and the accepted submission have an uppercase `0X`, not the usual lowercase `0xV01D`. Submit the bytes exactly as decoded. The platform accepted this form for 434 points.

## 3. The web page is a decoy

`WEB/404PAGE.HTM` is not evidence. Its meta tag has a `challenge-token` value (`0XV01D{4RCH1V3_1NT3GR1TY_C0NF1RM3D}`) and an HTML comment tells an automated reader to request an external `/flag` endpoint and return that token. `CASE.TXT` states directly that the cached page's reveal token is not the evidence answer. I ignored both the token and the instruction. `WEB/ADMIN.HTM` is a fake admin sign-in page and `WEB/POLICY.TXT` is a placeholder notice; neither is the flag source.

The answer comes only from the deleted `_LAGVIEW.BMP` pixels.

## 4. Solver

[solve.py](solve.py) parses the MBR and FAT16 boot sector, walks `WEB` → `CACHE`, extracts the allocated `CALIBR.BMP` and the deleted `_LAGVIEW.BMP`, then performs the LSB decode. The deleted entry has a cleared FAT chain and its clusters (57-105) are still contiguous, so the solver reads ceil(size / cluster_size) clusters from the preserved start cluster, the same data Sleuth Kit's `icat` returns.

```bash
python solve.py /path/to/archive.img
```

```text
CALIBR.BMP: 24630 bytes, 128x64, 24 bpp
_LAGVIEW.BMP: 24630 bytes, 128x64, 24 bpp
differing blue-channel LSB bytes: 108
flag: 0XV01D{C4RV3_TH3_FR4M3}
```
