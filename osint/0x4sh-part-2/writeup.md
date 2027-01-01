---
title: "0x4sh — Part II"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: osint
flag_format: "0xV01D{song_name}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{zeros}"
---

# 0x4sh — Part II

**0xV01D CTF 2026 Qualifiers · OSINT**
Team **mast3rm1nds** · write-up by **0xpoisonous**

> Ra machi l'khatri kan'verifier les failles
>
> Flag format: `0xV01D{song_name}`

**Flag:** `0xV01D{zeros}`

## Finding the song

The description is a lyric line written in Latin script. A quoted exact-phrase search returns lyrics pages for **ElGrandeToto — ZÉROS**, from the album **SALGOAT (Vol. 2 - Extension)**. Both lyric sites show the line in the song:

```text
Ra machi l'khatri kan'verifier les failles
```

The phrase also produces a search hit for "MACHI LKHATRI" by Figoshin x NorfAfrica, but the full line is not from that song. The exact match points to ZÉROS.

## Normalizing the title

The flag asks for `song_name`. The song title is `ZÉROS`. Lowercase it and drop the accent to get `zeros`, so the flag is:

```text
0xV01D{zeros}
```

The platform accepted it.

## Sources

- [ElGrandeToto — ZÉROS lyrics (paroles2chansons)](https://paroles2chansons.lemonde.fr/paroles-toto-el-grande/paroles-zeros.html)
- [ElGrandeToto — ZÉROS lyrics (LyricsTell)](https://lyricstelling.com/lyrics/z%C3%A9ros-elgrandetoto/)
- [SALGOAT (Vol. 2 - Extension) on Genius](https://genius.com/albums/Elgrandetoto/Salgoat-vol-2-extension)
