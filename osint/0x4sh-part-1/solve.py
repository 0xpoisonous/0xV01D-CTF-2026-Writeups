#!/usr/bin/env python3
"""Recount artist credits for 0x4sh — Part I from public Spotify embeds."""

import json
import re
import urllib.request
from collections import Counter

PLAYLISTS = {
    "6ksS5vqsntlU8lUoNgTB6y": "2Pac",
    "5Qyi2uMRNDkw2VTKmoVCt6": "Wili",
}
EMBED = "https://open.spotify.com/embed/playlist/{}"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"


def get_entity(playlist_id):
    req = urllib.request.Request(EMBED.format(playlist_id), headers={"User-Agent": UA})
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
    m = re.search(
        r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
        html,
        re.S,
    )
    if not m:
        raise SystemExit("no __NEXT_DATA__ in the embed page")
    data = json.loads(m.group(1))
    return data["props"]["pageProps"]["state"]["data"]["entity"]


def main():
    credits = Counter()
    runtime = Counter()
    for playlist_id, label in PLAYLISTS.items():
        entity = get_entity(playlist_id)
        print(f"{label}: {len(entity['trackList'])} tracks")
        for track in entity["trackList"]:
            for artist in (a.strip() for a in track["subtitle"].split(",")):
                if artist:
                    credits[artist] += 1
                    runtime[artist] += track.get("duration", 0)

    print("\nartist credits (both playlists):")
    for artist, n in sorted(credits.items(), key=lambda kv: (-kv[1], kv[0]))[:10]:
        print(f"{n:2}  {artist}")

    print("\ncredited runtime (Wili, milliseconds):")
    wili_runtime = Counter()
    for track in get_entity("5Qyi2uMRNDkw2VTKmoVCt6")["trackList"]:
        for artist in (a.strip() for a in track["subtitle"].split(",")):
            if artist:
                wili_runtime[artist] += track.get("duration", 0)
    for artist in ("Samara", "ElGrandeToto", "Baby Gang"):
        print(f"{artist}: {wili_runtime[artist]}")

    print("\naccepted order: samara_elgrandetoto_babygang")
    print("0xV01D{samara_elgrandetoto_babygang}")


if __name__ == "__main__":
    main()
