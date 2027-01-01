---
title: "Escrow at Low Tide"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: crypto
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{fa1191130c44cb1d01b27298b2b0555d}"
---

# Escrow at Low Tide

**Category:** Crypto · **Event:** 0xV01D CTF 2026 Qualifiers · **Team:** mast3rm1nds · **Author:** 0xpoisonous

**Flag:** `0xV01D{fa1191130c44cb1d01b27298b2b0555d}`

## Short version

Five current custodian shares reconstruct a 32-byte AES-256-GCM key over GF(257). Decrypting the 128 envelopes authenticates 85 of them, with one crate manifest. Its sorted crate IDs hash to the flag.

## 1. Rebuild the recovery key from the current shares

`custodians.json` has nine records. Only the five with `status == "current"` are used: `x = [102, 231, 133, 47, 5]`. Each has 32 values. For each position `j`, the five points `(x_i, y_i[j])` lie on a degree-4 polynomial `P_j` over GF(257). A degree-4 polynomial is fixed by five points, so the value at zero is:

```text
P_j(0) = sum_i y_i[j] * product(-x_m / (x_i - x_m) for m != i)  mod 257
```

In code, for each `i`, multiply the numerator terms for `m != i`, invert the denominator with `pow(den, -1, 257)`, and sum the five terms modulo 257. The order of the `current` records does not matter; the retired records are not included.

The 32 interpolated values are all in `0..255`: no reduction is needed before `bytes(...)`. They give the AES-256-GCM key:

```text
91746085dec4685902a7e852f31f4d842b8d553ecd459e2ff98fe90c7653df5d
```

## 2. Authenticate the envelopes

`envelopes.json` is a list of 128 records with `id`, `nonce` and `payload` in hex. The payload is ciphertext followed by the 16-byte GCM tag. For each record call:

```python
plaintext = AESGCM(key).decrypt(bytes.fromhex(nonce_hex), bytes.fromhex(payload_hex), id.encode())
```

The envelope ID, encoded as UTF-8, is the AAD. Failed tags are discarded. Exactly 85 envelopes authenticate; the other 43 fail. All 85 plaintexts are JSON: 84 are `inventory` records and one is the only `crate-manifest` record.

That authenticated manifest is in envelope `harbor-0073` and contains 12 crate IDs. Sort those IDs lexicographically, then join them with colons:

```text
059d8ceec1c98f:5514e5d18dc7d3:58606bdded1936:5ea9e739c2d0c5:82f6ebaab25f51:8c9251b269335a:9726a7a5854981:9856068dde62bc:9a79254590d36a:9cf6b064b49b4d:c2426c1562f824:f1f737b4794c80
```

The UTF-8 canonical answer is 179 bytes. Its SHA-256 is:

```text
fa1191130c44cb1d01b27298b2b0555da594860275765ada2a2705fc1a9204d2
```

The flag body is the first 32 lowercase hex digits. Wrapping it gives `0xV01D{fa1191130c44cb1d01b27298b2b0555d}`.

## Reproduce

```sh
python -m pip install cryptography
python solve.py /path/to/extracted/ath-labset-escrow
```

The script prints the interpolated key, `85 / 128` authenticated envelopes, the manifest, the canonical answer and the flag, then asserts the expected flag. It needs no wordlist or server.
