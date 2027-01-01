---
title: "Quorum at Midnight"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: crypto
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{09377b3d6e71ac7a337932b19e2cd339}"
---

# Quorum at Midnight

**Category:** Crypto · **Event:** 0xV01D CTF 2026 Qualifiers · **Team:** mast3rm1nds · **Author:** 0xpoisonous

**Flag:** `0xV01D{09377b3d6e71ac7a337932b19e2cd339}`

## Short version

Verify the 320 RSA-PSS ballots against the epoch keyring. After epoch and signature checks, 160 votes are valid. Grouping by round and counting distinct desks per option gives one three-desk winner in each of the 20 rounds. Joining the 20 winning option IDs and hashing the result gives the flag.

## 1. Validate the ballots

`keyring.json` contains 16 PEM public keys, named `DESK:epoch` for desks `A`-`D` and epochs `0`-`3`. A round `r` is valid only with epoch `r // 5`; so rounds 0-4 use epoch 0, rounds 5-9 use epoch 1, and so on. Look up the key for `vote["desk"]` at that epoch.

The signed message is the canonical JSON of the `vote` object: sorted keys, compact separators and ASCII escapes. The signature scheme is RSA-PSS with SHA-256, MGF1-SHA-256 and a 32-byte salt:

```python
msg = json.dumps(vote, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
pss = padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32)
key.verify(bytes.fromhex(signature_hex), msg, pss, hashes.SHA256())
```

From the 320 ballots:

- 80 have `epoch != round // 5` and are ignored;
- of the remaining 240, 80 fail RSA-PSS verification;
- 160 are valid, exactly 8 per round, with all four desks represented in every round.

## 2. Count desks, not redundant approvals

For each round, collect valid votes as `option -> set(desk)`. A set prevents a second signed ballot from the same desk from being counted twice. An option wins when at least three distinct desks support it. In every round 0-19 there is exactly one such option: desks `A`, `B` and `C` support it, while the other option only has desk `D`.

Taking the 20 winning option IDs in increasing round order and joining them with colons gives the 339-character canonical answer:

```text
d1e9c18f8d7a690b:c4a3e3de3a7964be:5661bd122ee9cfd9:3924e7118e4280db:774799984668f709:4fb999f52a97e651:215981b7e5d43e0c:3d8b31fb9a206803:7f934ac6a07e2b87:09fc060d9a7c31d1:264615b419e8ef39:49eb396ad5f8b0fc:52e619c19408eecb:b526dfb96eca49df:dc121f59c9f6b03a:d553fab2708d21dd:19a54f259caeadd0:3c59051871fb7172:1af64914eebfbb6a:68645d185c0bd469
```

Its SHA-256 is:

```text
09377b3d6e71ac7a337932b19e2cd339a8610f5d4f7cb14d50fd256e9f0dbae9
```

The first 32 lowercase hex digits are the flag body, so the flag is `0xV01D{09377b3d6e71ac7a337932b19e2cd339}`.

## Reproduce

```sh
python -m pip install cryptography
python solve.py /path/to/extracted/ath-labset-quorum
```

The script prints the epoch failures, bad signatures, valid ballot count, winning option sequence, answer length, SHA-256 and flag. It asserts 80 epoch failures, 80 bad signatures, 160 valid ballots, 20 rounds and the expected flag.
