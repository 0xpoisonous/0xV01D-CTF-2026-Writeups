---
title: "The Unreliable Archive"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: crypto
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{22d3cd9ca1d662ee21693c932558c1ab}"
---

# The Unreliable Archive

**Category:** Crypto · **Event:** 0xV01D CTF 2026 Qualifiers · **Team:** mast3rm1nds · **Author:** 0xpoisonous

**Flag:** `0xV01D{22d3cd9ca1d662ee21693c932558c1ab}`

## Short version

`root.txt` gives the trusted Merkle root and `proofs.json` has 768 candidate leaves. Verifying the proof paths leaves exactly one valid record at each index `0..255`. Filtering those records to `accept` rows whose case starts with `M` gives 28 parcels; the SHA-256 of the colon-joined parcel string is the flag body.

## 1. Rebuild a leaf and check its proof

The trusted root is:

```text
d47d3a0ac341d75115dd1332ae79bac36019bf29d4737ee79bd7bbdf6be998d0
```

Each `proofs.json` entry has `index`, `record`, and eight `siblings` in hex. A leaf is domain-separated:

```python
canon = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
node = hashlib.sha256(b"\x00" + canon).digest()
```

Walk the sibling path bottom-up. The index bits choose the child order; bit 0 is the first level, bit 1 the second, and so on. When the current bit is 1 the accumulated node is the right child:

```python
for bit, sibling_hex in enumerate(entry["siblings"]):
    sibling = bytes.fromhex(sibling_hex)
    if (entry["index"] >> bit) & 1:
        node = hashlib.sha256(b"\x01" + sibling + node).digest()
    else:
        node = hashlib.sha256(b"\x01" + node + sibling).digest()
assert node.hex() == trusted_root
```

Of the 768 candidates, 256 reproduce the root and 512 do not. The 256 valid entries contain exactly one proof for every index in `0..255` (three candidates share each index). The sibling count is 8 because there are 256 leaves; the tree is not padded.

## 2. Filter the valid records

Keep only records satisfying both conditions:

- `record["action"] == "accept"`
- `record["case"].startswith("M")` (case-sensitive)

That leaves 28 valid records. Sort them by their original leaf `index` (not by the order in the JSON file), then join `record["parcel"]` with `:` in that order. The resulting UTF-8 string is 531 bytes long and hashes as:

```text
22d3cd9ca1d662ee21693c932558c1ab560e10c6b8fe312c8f64c6857389e3c0
```

The first 32 lowercase hex digits are the flag body: `22d3cd9ca1d662ee21693c932558c1ab`. The flag is therefore `0xV01D{22d3cd9ca1d662ee21693c932558c1ab}`.

## Reproduce

```sh
python solve.py /path/to/extracted/ath-labset-merkle
```

The solver needs only Python's standard library. It reads `root.txt` and `proofs.json`, verifies all 768 proofs, filters and sorts the 28 valid records, prints the answer length and SHA-256, and asserts the expected flag.
