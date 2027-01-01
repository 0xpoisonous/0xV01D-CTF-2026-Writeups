---
title: "0x4sh — Part I"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: osint
flag_format: "0xV01D{artist1_artist2_artist3}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{samara_elgrandetoto_babygang}"
---

# 0x4sh — Part I

**0xV01D CTF 2026 Qualifiers · OSINT**
Team **mast3rm1nds** · write-up by **0xpoisonous**

> Everyone has a soundtrack.
>
> Who are my three favorite artists?
>
> Flag format: `0xV01D{artist1_artist2_artist3}`

**Flag:** `0xV01D{samara_elgrandetoto_babygang}`

## Finding the soundtrack

The author's Discord profile (username `ctf0`, global name `0x4sh`) has a verified connected Spotify account. Its public profile is [open.spotify.com/user/3166z3tmput6wbflgvsxqcwjfgee](https://open.spotify.com/user/3166z3tmput6wbflgvsxqcwjfgee), titled "0x4sh".

The profile has two public playlists:

| Playlist | URL | Tracks |
|---|---|---:|
| 2Pac | [6ksS5vqsntlU8lUoNgTB6y](https://open.spotify.com/playlist/6ksS5vqsntlU8lUoNgTB6y) | 4 |
| Wili | [5Qyi2uMRNDkw2VTKmoVCt6](https://open.spotify.com/playlist/5Qyi2uMRNDkw2VTKmoVCt6) | 32 |

No Spotify login is needed: the public pages and their embed versions both work without an account.

## Reading the complete track list

The normal playlist page renders its rows lazily. My scrape of Wili found only 29 of the 32 rows. The embed page for the same playlist contains the complete list in its `__NEXT_DATA__` JSON:

```text
https://open.spotify.com/embed/playlist/6ksS5vqsntlU8lUoNgTB6y
https://open.spotify.com/embed/playlist/5Qyi2uMRNDkw2VTKmoVCt6
```

The track list is at:

```text
props.pageProps.state.data.entity.trackList
```

and each entry's `subtitle` is the artist credit field. For example, Wili's first rows have `A.L.A`, `Il Ghost, Baby Gang`, `Samara`, and `Morad, ElGrandeToto`. Splitting `subtitle` on commas and counting every credit gives the following totals across both playlists:

| Artist | Wili | 2Pac | Total |
|---|---:|---:|---:|
| Samara | 12 | 4 | **16** |
| ElGrandeToto | 5 | 0 | **5** |
| Baby Gang | 5 | 0 | **5** |
| A.L.A | 3 | 0 | 3 |

No other artist has more than two credits. The 2Pac playlist is just four Samara tracks: "2Pac", "Magic", "Sa7a" and "La Monas". The 32-entry Wili list includes two copies of "Allah 3lik"; both count as credits. Removing the duplicate does not change the top three (Samara 15, ElGrandeToto 5, Baby Gang 5).

## Ordering the top three

Samara is first by a wide margin. ElGrandeToto and Baby Gang are tied at five credited tracks, so raw credits alone do not order them. The accepted flag uses **ElGrandeToto before Baby Gang**:

```text
0xV01D{samara_elgrandetoto_babygang}
```

A second count that resolves the pair is credited runtime from Wili's `duration` field: ElGrandeToto's tracks total 1,132,654 ms and Baby Gang's total 1,079,133 ms. Lowercasing the three names and joining them with underscores gives `samara_elgrandetoto_babygang`.

## Reproduce

[solve.py](solve.py) fetches both embed pages, parses `__NEXT_DATA__`, and prints the artist counts (standard library only):

```bash
python solve.py
```

## Sources

- [0x4sh's Spotify profile](https://open.spotify.com/user/3166z3tmput6wbflgvsxqcwjfgee)
- [2Pac playlist](https://open.spotify.com/playlist/6ksS5vqsntlU8lUoNgTB6y) and [its embed](https://open.spotify.com/embed/playlist/6ksS5vqsntlU8lUoNgTB6y)
- [Wili playlist](https://open.spotify.com/playlist/5Qyi2uMRNDkw2VTKmoVCt6) and [its embed](https://open.spotify.com/embed/playlist/5Qyi2uMRNDkw2VTKmoVCt6)
