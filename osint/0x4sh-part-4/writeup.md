---
title: "0x4sh — Part IV"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: osint
flag_format: "0xV01D{song_name}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{mani_kifhom}"
---

# 0x4sh — Part IV

**0xV01D CTF 2026 Qualifiers · OSINT**
Team **mast3rm1nds** · write-up by **0xpoisonous**

> Ana 9albi fikom ay ay
>
> Flag format: `0xV01D{song_name}`

**Flag:** `0xV01D{mani_kifhom}`

## Where the lyric comes from

The clue is a Latin-script rendering of an Arabic lyric. Exact text searches on lyric sites did not find it. I went through Samara's catalogue and took the tracks that had no indexed lyrics. I downloaded those tracks with `yt-dlp` and transcribed them with `faster-whisper` (base model).

The matching audio is the official YouTube upload **Samara - Mani Kifhom (Demo)** (`gCiTMYOvGdM`). The transcript has this segment at 58.5–62.5 seconds:

```text
[58.5-62.5]  أنا قلبي فيك وما يايي
```

That is the sung line rendered in the clue as "Ana 9albi fikom ay ay". The line repeats later in the same song.

The track is credited to Samara. Shazam lists it as released on 1 November 2025 by UM MENA, and the YouTube title includes "(Demo)". The accepted flag uses the base song name, without the parenthetical: `mani_kifhom`.

## Reproduce

Download the audio and print the transcript:

```bash
python -m yt_dlp -f bestaudio -o "gCiTMYOvGdM.%(ext)s" \
  "https://www.youtube.com/watch?v=gCiTMYOvGdM"
python transcribe.py gCiTMYOvGdM.webm
```

[transcribe.py](transcribe.py) uses `faster-whisper`'s `base` model with a CPU int8 configuration. [transcript.txt](transcript.txt) is the transcript from the accepted run. The other unlyriced Samara tracks transcribed during the search did not contain the clue.

## Sources

- [Samara — Mani Kifhom (Demo) on YouTube](https://www.youtube.com/watch?v=gCiTMYOvGdM)
- [Shazam — Mani Kifhom (Demo), Samara](https://www.shazam.com/en-gb/song/1850468199/mani-kifhom-demo)
- [Qobuz — Samara discography entry (1 Nov 2025)](https://www.qobuz.com/fi-en/interpreter/samara/398892/page/5)

## Flag

```text
0xV01D{mani_kifhom}
```
