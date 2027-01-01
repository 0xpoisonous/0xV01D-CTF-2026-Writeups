#!/usr/bin/env python3
"""Solve Quorum at Midnight.

Usage: python solve.py /path/to/extracted/ath-labset-quorum
"""
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

EXPECTED_FLAG = "0xV01D{09377b3d6e71ac7a337932b19e2cd339}"
PSS = padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32)


def canonical_vote(vote):
    return json.dumps(vote, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def main(base):
    keyring = json.loads((base / "keyring.json").read_text())
    ballots = json.loads((base / "ballots.json").read_text())
    public_keys = {
        name: serialization.load_pem_public_key(pem.encode())
        for name, pem in keyring.items()
    }

    valid = []
    wrong_epoch = bad_signature = 0
    for ballot in ballots:
        vote = ballot["vote"]
        round_number = vote["round"]
        if vote["epoch"] != round_number // 5:
            wrong_epoch += 1
            continue
        key = public_keys[f"{vote['desk']}:{vote['epoch']}"]
        try:
            key.verify(
                bytes.fromhex(ballot["signature"]),
                canonical_vote(vote),
                PSS,
                hashes.SHA256(),
            )
        except Exception:
            bad_signature += 1
            continue
        valid.append(vote)

    assert len(ballots) == 320 and wrong_epoch == 80 and bad_signature == 80
    assert len(valid) == 160

    by_round = defaultdict(lambda: defaultdict(set))
    for vote in valid:
        by_round[vote["round"]][vote["option"]].add(vote["desk"])

    winners = {}
    for round_number in sorted(by_round):
        winning_options = [
            option for option, desks in by_round[round_number].items()
            if len(desks) >= 3
        ]
        assert len(winning_options) == 1
        winners[round_number] = winning_options[0]

    assert sorted(winners) == list(range(20))
    answer = ":".join(winners[r] for r in sorted(winners))
    digest = hashlib.sha256(answer.encode()).hexdigest()
    flag = "0xV01D{" + digest[:32] + "}"

    print("ballots:", len(ballots), "wrong epoch:", wrong_epoch, "bad signature:", bad_signature)
    print("valid ballots:", len(valid), "rounds:", len(by_round))
    print("winning options:", answer)
    print("canonical answer length:", len(answer))
    print("SHA-256:", digest)
    print("flag:", flag)
    assert flag == EXPECTED_FLAG


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(f"usage: python {Path(__file__).name} <ath-labset-quorum-dir>")
    main(Path(sys.argv[1]).resolve())
