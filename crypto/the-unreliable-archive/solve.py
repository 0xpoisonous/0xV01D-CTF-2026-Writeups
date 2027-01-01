#!/usr/bin/env python3
"""Solve The Unreliable Archive.

Usage: python solve.py /path/to/extracted/ath-labset-merkle
"""
import hashlib
import json
import sys
from pathlib import Path

EXPECTED_FLAG = "0xV01D{22d3cd9ca1d662ee21693c932558c1ab}"


def canonical_json(record):
    return json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def computed_root(entry):
    node = hashlib.sha256(b"\x00" + canonical_json(entry["record"])).digest()
    index = entry["index"]
    for level, sibling_hex in enumerate(entry["siblings"]):
        sibling = bytes.fromhex(sibling_hex)
        if (index >> level) & 1:
            node = hashlib.sha256(b"\x01" + sibling + node).digest()
        else:
            node = hashlib.sha256(b"\x01" + node + sibling).digest()
    return node.hex()


def main(base):
    trusted = (base / "root.txt").read_text().strip()
    entries = json.loads((base / "proofs.json").read_text())
    valid = [entry for entry in entries if computed_root(entry) == trusted]
    invalid = len(entries) - len(valid)
    indices = [entry["index"] for entry in valid]
    assert len(valid) == 256 and invalid == 512
    assert len(set(indices)) == 256 and min(indices) == 0 and max(indices) == 255

    selected = [
        entry for entry in valid
        if entry["record"].get("action") == "accept"
        and str(entry["record"].get("case", "")).startswith("M")
    ]
    selected.sort(key=lambda entry: entry["index"])
    assert len(selected) == 28

    answer = ":".join(entry["record"]["parcel"] for entry in selected)
    digest = hashlib.sha256(answer.encode()).hexdigest()
    flag = "0xV01D{" + digest[:32] + "}"

    print("trusted root:", trusted)
    print("valid proofs:", len(valid), "invalid:", invalid)
    print("valid indices cover 0..255 exactly once")
    print("selected accept/M records:", len(selected))
    print("canonical answer length:", len(answer))
    print("SHA-256:", digest)
    print("flag:", flag)
    assert flag == EXPECTED_FLAG


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(f"usage: python {Path(__file__).name} <ath-labset-merkle-dir>")
    main(Path(sys.argv[1]).resolve())
