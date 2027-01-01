---
title: "0x4sh — Part III"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: osint
flag_format: "0xV01D{song_name}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{serenata_gangster}"
---

# 0x4sh — Part III

**0xV01D CTF 2026 Qualifiers · OSINT**
Team **mast3rm1nds** · write-up by **0xpoisonous**

> Mi son svegliato e non c'eri
>
> Flag format: `0xV01D{song_name}`

**Flag:** `0xV01D{serenata_gangster}`

## Finding the song

The clue is an Italian lyric line. An exact-phrase search returns **Baby Gang — Serenata Gangster**, from the 2024 album **L'Angelo del Male**. The lyric pages show the line in context:

```text
Ho fatto un sogno l'altro ieri
Mi son svegliato e non c'eri, ma
Sono perso nel tunnel-el-el
```

## Normalizing the title

The flag asks for `song_name`. Lowercase the title and replace spaces with underscores: `Serenata Gangster` becomes `serenata_gangster`.

```text
0xV01D{serenata_gangster}
```

The platform accepted it.

## Sources

- [Baby Gang — Serenata Gangster lyrics (Daletra)](https://daletra.online/baby-gang/testi/serenata-gangster.html)
- [Baby Gang — Serenata Gangster lyrics (AngoloTesti)](https://www.angolotesti.it/B/testi_canzoni_baby_gang_190343/testo_canzone_serenata_gangster_2715862.html)
- [songsear.ch — Serenata Gangster / L'Angelo del Male (2024)](https://songsear.ch/song/Babys-Gang/Serenata-Gangster/6097160)
