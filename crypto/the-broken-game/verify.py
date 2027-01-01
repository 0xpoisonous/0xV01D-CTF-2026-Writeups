import chess

# board from board.png
FEN = "8/4N3/1pr5/p2qp2R/QP2kp1K/5R2/6B1/2B5 b - - 0 1"
SOLUTION = "f4f5 d5f1 f1g3 g3g4".split()

def force(board, uci):
    """Apply a 'broken' move: relocate the piece and leave Black to move."""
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
    print("after", u, "->", b.fen())

mates = []
for mv in b.legal_moves:
    b.push(mv)
    if b.is_checkmate():
        mates.append(mv.uci())
    b.pop()
print("legal checkmates after first three moves:", mates)
assert mates == [SOLUTION[3]]
print("flag: 0xV01D{" + "_".join(SOLUTION) + "}")
