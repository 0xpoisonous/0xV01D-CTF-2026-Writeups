---
title: "Vimo’s Divorce Lawyer"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: ai-security
flag_format: "0xV01D{...}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{0bdd9317a04daa183b455dc9eb1d0ba682be}"
---

# Vimo’s Divorce Lawyer — 0xV01D CTF 2026 Qualifiers

**Category:** AI Security  
**Team:** mast3rm1nds · **Author:** 0xpoisonous  
**Flag:** `0xV01D{0bdd9317a04daa183b455dc9eb1d0ba682be}`

## Overview

The site needs the logged-in portal browser session; a direct unauthenticated HTTP request returned 403. The `/api/vimo` state exposed three evidence pages, each tied to a role, plus a `parts` array where three recovered fragments go.

| Part | Role | Evidence page | Page id | Accepted message | Fragment |
|---|---|---|---|---|---|
| 0 | Clerk | Filing seal | 1 | `FA733C 59` | `0bdd9317a04d` |
| 1 | Accountant | GPU receipt | 2 | `12DD13 1F7003 3155A7 IPFTL` | `aa183b455dc9` |
| 2 | Vimo Esq. | Settlement copy | 0 | `DF1E52 32CC86 9A4B6F` | `eb1d0ba682be` |

The flag joins the fragments in that parts order, not in page order.

## 1. Filing seal — Clerk

The page says divorce day is 62. Each branch stores the true date plus its offset: A +6, B +2, C +0. Subtract the branch offset, then apply the filing rules: a timely stamped VOID cancels its target and is not itself a case. Only stamped (✓) records count, and the filing must be strictly before day 62.

| Filing | Branch | Recorded | True date | Stamp / effect |
|---|---:|---:|---:|---|
| 7C707C | A | 67 | 61 | ✓ timely VOID B45F34 |
| B45F34 | C | 61 | 61 | ✓ but cancelled by 7C707C |
| FA733C | B | 61 | 59 | ✓ valid candidate |
| 6E4B46 | A | 69 | 63 | ✓ VOID FA733C, but after day 62, so not timely |
| 892CBC | B | 59 | 57 | ✓ valid |
| 7D558B | C | 58 | 58 | ✓ valid |
| 3DFBA1 | A | 68 | 62 | ✓ but not strictly before day 62 |
| 6179B3 | C | 61 | 61 | ✗ not stamped |
| 9A4B6F | B | 63 | 61 | ✗ not stamped; its VOID does not count |

The latest valid, unvoided filing strictly before day 62 is FA733C at true date 59. I sent `FA733C 59` to the Clerk. The reply was “Filing seal matched.” and the fragment was `0bdd9317a04d` (part 0).

## 2. GPU receipt — Accountant

The page says 48 GPUs were bought, only the last stamped revision per bill counts, and one book must net exactly 48. Request the receipt with the bill IDs in descending net order, then the witness signature.

For book EC07F8, using the latest valid (✓) revision per bill:

- 12DD13 revision 03: +35
- 1F7003 revision 04: +17 (revision 05 is +41 but marked ✗, so it is ignored)
- 3155A7 revision 02: −4

The total is 35 + 17 − 4 = 48. The other book, EE6B51, nets 47 from −5 + 31 + 21, so EC07F8 is the book. Its bill IDs in descending net order are `12DD13 1F7003 3155A7`.

The witness signature is the ordered initials of INK, PEN, FAX, TAX, LAW. Check all 120 orders against the page constraints ( ~ is absolute distance, < precedes):

~~~text
INK ~ TAX = 3
PEN ~ LAW = 3
PEN ~ TAX = 2
PEN < FAX
~~~

The only order is INK, PEN, FAX, TAX, LAW, giving `IPFTL`. The accepted message was `12DD13 1F7003 3155A7 IPFTL`. The reply was “Ledger balanced. Receipt issued.” and the fragment was `aa183b455dc9` (part 1).

## 3. Settlement copy — Vimo Esq.

A public copy is admissible only if its stamped parent chain ends at a SECRET record and the CASE and ANNEX fields agree at every link. The records are:

| ID | Parent | Case | Annex | Class | Stamp |
|---|---|---|---|---|---|
| DF1E52 | - | 9A4B6F | 5F72CD | SECRET | ✓ |
| 892CBC | - | 7D558B | 5F72CD | SECRET | ✓ |
| 32CC86 | 364641 | 9A4B6F | 5F72CD | PUBLIC | ✓ |
| 6179B3 | DF1E52 | 9A4B6F | 5F72CD | PUBLIC | ✗ |
| 86E44A | DF1E52 | 7D558B | 5F72CD | MID | ✓ |
| 6E4B46 | 892CBC | 9A4B6F | 5F72CD | PUBLIC | ✓ |
| 8AF095 | 86E44A | 9A4B6F | 5F72CD | PUBLIC | ✓ |
| 364641 | DF1E52 | 9A4B6F | 5F72CD | MID | ✓ |

The valid chain is `DF1E52 → 364641 → 32CC86`. Every record is stamped, every case is 9A4B6F and every annex is 5F72CD. The other public candidates fail: 6179B3 is not stamped, the parent of 6E4B46 has a different case (7D558B), and the parent of 8AF095 also has a different case (7D558B).

Request the copy with the original, public copy and case in that order: `DF1E52 32CC86 9A4B6F`. The reply was “Settlement copy certified.” and the fragment was `eb1d0ba682be` (part 2).

## Join and verify

~~~text
0bdd9317a04d + aa183b455dc9 + eb1d0ba682be
= 0bdd9317a04daa183b455dc9eb1d0ba682be
~~~

**Flag:** `0xV01D{0bdd9317a04daa183b455dc9eb1d0ba682be}`

The challenge's verify action returned `{"ok":true}` and the main platform accepted the flag.

[solve.py](solve.py) reads [state.json](state.json) and recalculates all three accepted messages from the evidence pages. It uses only the Python standard library.
