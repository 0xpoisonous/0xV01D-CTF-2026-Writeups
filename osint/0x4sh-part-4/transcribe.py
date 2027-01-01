#!/usr/bin/env python3
"""Print a faster-whisper transcript for an audio file."""

import sys


def main():
    if len(sys.argv) != 2:
        print("usage: python transcribe.py <audio-file>", file=sys.stderr)
        return 2

    from faster_whisper import WhisperModel

    model = WhisperModel("base", device="cpu", compute_type="int8")
    segments, _info = model.transcribe(sys.argv[1], vad_filter=False)
    for segment in segments:
        print(f"[{segment.start:.1f}-{segment.end:.1f}] {segment.text.strip()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
