---
title: "The Broken Game"
ctf: "0xV01D CTF 2026 Qualifiers"
date: 2026-12-31
category: crypto
flag_format: "0xV01D{move1_move2_move3_move4}"
author: "0xpoisonous"
team: "mast3rm1nds"
flag: "0xV01D{f4f5_d5f1_f1g3_g3g4}"
---

# The Broken Game — 0xV01D CTF 2026 Qualifiers

**Category:** Cryptography  
**Team:** mast3rm1nds  
**Writeup by:** 0xpoisonous

**Flag:** `0xV01D{f4f5_d5f1_f1g3_g3g4}`

## Quick summary

The challenge gives us a chess board and three encrypted strings. The board says it is Black's turn. Black gets to play four moves in a row. The first three moves do not have to be legal chess moves. The fourth move must be a legal checkmate.

I solved the cipher pieces, then used the chess position to check that the moves were right. The accepted sequence is:

`f4f5 → d5f1 → f1g3 → g3g4`

## What we got

The archive contains two files:

- `board.png` — the chess position
- `challenge.txt` — three encrypted blobs and the instructions

The challenge text also explains the keys. They are surnames of three dead World Chess Champions:

| Key | Clue | Name |
|---|---|---|
| Key 1 | Dutch mathematician, champion 1935–1937, later president of FIDE | **Euwe** |
| Key 2 | First official World Champion; lost the title in 1894 after 8 years | **Steinitz** |
| Key 3 | Mathematician-philosopher; held the title for 27 years | **Lasker** |

The three blobs are:

```text
GM3DGYJRG4ZDKMRTGAZTGMZQMUYTEMJTGI2DEZBSGIZDQMZSGM2Q====
%73%75%30%40%57%36%7C%62%41%49
OBHGO2SRKVKHORKEIUYEITCJKNGHSOCTORTT2PI=
```

## Step 1 — Get the board right

My first FEN was wrong: I had the knight on f7 and a rook on d6. That position also has a mate line, so it is easy to follow the wrong answer for a while. After checking the board image again and cropping the squares, the correct FEN is:

```text
8/4N3/1pr5/p2qp2R/QP2kp1K/5R2/6B1/2B5 b - - 0 1
```

The white pieces are: Kh4, Qa4, Rh5, Rf3, Ne7, Bg2, Bc1, pawn b4.  
The black pieces are: Ke4, Qd5, Rc6, pawns a5, b6, e5, f4.

It is Black's turn.

## Step 2 — Decode the three moves

There are five layers on each move, but the hints tell you which tools to use for each one. The blobs use different encodings: Base32, URL encoding, Base85, a Vigenère layer with the champion names, an affine letter shuffle (`a*x+b`), a stream cipher keyed by the previous move, a four-rail rail fence, and XOR.

The ends of those chains are the three UCI moves:

```text
Move 1: f4f5
Move 2: d5f1
Move 3: f1g3
```

A few intermediate values I used to check the decoding:

```text
Move 1 Base32      -> 363a17252303330e1213242d22283235
Move 2 URL decode  -> su0@W6|bAI
Move 2 Base85      -> aa10dadf15af9bb1
Move 3 Base32      -> pNgjQUTwEDE0DLISLy8Stg==
Move 3 next layer  -> a4d8234144f01031340cb2122f2f12b6
Move 3 after rail/XOR -> f1g3
```

To decode the easy layers yourself:

```python
import base64, urllib.parse

b1 = "GM3DGYJRG4ZDKMRTGAZTGMZQMUYTEMJTGI2DEZBSGIZDQMZSGM2Q===="
b2 = "%73%75%30%40%57%36%7C%62%41%49"
b3 = "OBHGO2SRKVKHORKEIUYEITCJKNGHSOCTORTT2PI="

print(base64.b32decode(b1))                       # ascii hex, 363a...
print(urllib.parse.unquote(b2))                   # su0@W6|bAI
print(base64.b85decode("su0@W6|bAI").hex())       # aa10...
print(base64.b32decode(b3))                       # pNgj...
print(base64.b64decode(base64.b32decode(b3)).hex())  # a4d8...
```

## Step 3 — Use the chess board as the check

The first three moves do not follow normal chess rules. I applied them by moving the piece from the source square to the destination square and then setting the turn back to Black. The important rule is: the first three moves are allowed to be illegal; the fourth move is not.

After these three moves:

```text
f4f5
d5f1
f1g3
```

the FEN is:

```text
8/4N3/1pr5/p3pp1R/QP2k2K/5Rq1/6B1/2B5 b - - 0 4
```

Now check every legal move for Black. Exactly one move is checkmate: `g3g4`.

So the final move is `g3g4` and the flag is:

```text
0xV01D{f4f5_d5f1_f1g3_g3g4}
```

## Step 4 — Run the checker

The finished checker is [check_mate.py](check_mate.py). I used `python-chess` to confirm the result:

```python
import chess

FEN = "8/4N3/1pr5/p2qp2R/QP2kp1K/5R2/6B1/2B5 b - - 0 1"
SOLUTION = "f4f5 d5f1 f1g3 g3g4".split()

def force(board, uci):
    m = chess.Move.from_uci(uci)
    piece = board.piece_at(m.from_square)
    board.remove_piece_at(m.from_square)
    board.remove_piece_at(m.to_square)
    if piece is not None:
        board.set_piece_at(m.to_square, piece)
    board.turn = chess.BLACK
    board.ep_square = None
    board.castling_rights = 0
    board.halfmove_clock = 0
    board.fullmove_number += 1

b = chess.Board(FEN)
for u in SOLUTION[:3]:
    force(b, u)

mates = []
for mv in b.legal_moves:
    b.push(mv)
    if b.is_checkmate():
        mates.append(mv.uci())
    b.pop()

print(mates)     # ['g3g4']
print("0xV01D{" + "_".join(SOLUTION) + "}")
```

Output:

```text
['g3g4']
0xV01D{f4f5_d5f1_f1g3_g3g4}
```

## What I learned

- Check the board image twice. One wrong square changes the entire mate line.
- The chess condition — exactly one legal checkmate — is a very useful check for each candidate decryption.
- All three keys came straight from the descriptions. Euwe, Steinitz and Lasker.
- The rules say the first three moves do not matter for legality. Apply them as board changes, then solve the last move with normal chess.
- Always verify the final answer on the platform; the accepted flag returned HTTP 200 again with `correct: true`.
