#!/usr/bin/env python3
"""Solve Escrow at Low Tide.

Usage: python solve.py /path/to/extracted/ath-labset-escrow
"""
import hashlib
import json
import sys
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

P = 257
EXPECTED_FLAG = "0xV01D{fa1191130c44cb1d01b27298b2b0555d}"


def interpolate_at_zero(xs, ys):
    total = 0
    for i, (xi, yi) in enumerate(zip(xs, ys)):
        numerator = denominator = 1
        for j, xj in enumerate(xs):
            if i == j:
                continue
            numerator = (numerator * -xj) % P
            denominator = (denominator * (xi - xj)) % P
        total = (total + yi * numerator * pow(denominator, -1, P)) % P
    return total


def main(base):
    custodians = json.loads((base / "custodians.json").read_text())
    current = [c for c in custodians if c["status"] == "current"]
    xs = [c["x"] for c in current]
    key_values = [
        interpolate_at_zero(xs, [c["values"][j] for c in current])
        for j in range(32)
    ]
    assert all(0 <= v < 256 for v in key_values)
    key = bytes(key_values)
    print("current custodians:", len(current), "x =", xs)
    print("AES-256-GCM key:", key.hex())

    envelopes = json.loads((base / "envelopes.json").read_text())
    records = []
    for envelope in envelopes:
        nonce = bytes.fromhex(envelope["nonce"])
        payload = bytes.fromhex(envelope["payload"])  # ciphertext || tag
        try:
            plaintext = AESGCM(key).decrypt(nonce, payload, envelope["id"].encode())
        except Exception:
            continue
        records.append((envelope["id"], json.loads(plaintext)))

    manifests = [(eid, rec) for eid, rec in records if rec.get("kind") == "crate-manifest"]
    assert len(records) == 85
    assert len(manifests) == 1
    envelope_id, manifest = manifests[0]
    answer = ":".join(sorted(manifest["crates"]))
    digest = hashlib.sha256(answer.encode()).hexdigest()
    flag = "0xV01D{" + digest[:32] + "}"

    print("authenticated envelopes:", len(records), "/", len(envelopes))
    print("manifest envelope:", envelope_id, "with", len(manifest["crates"]), "crates")
    print("canonical answer:", answer)
    print("SHA-256:", digest)
    print("flag:", flag)
    assert flag == EXPECTED_FLAG


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(f"usage: python {Path(__file__).name} <ath-labset-escrow-dir>")
    main(Path(sys.argv[1]).resolve())
