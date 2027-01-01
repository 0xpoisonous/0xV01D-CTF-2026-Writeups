import base64
import urllib.parse

b1 = "GM3DGYJRG4ZDKMRTGAZTGMZQMUYTEMJTGI2DEZBSGIZDQMZSGM2Q===="
b2 = "%73%75%30%40%57%36%7C%62%41%49"
b3 = "OBHGO2SRKVKHORKEIUYEITCJKNGHSOCTORTT2PI="

print("Move 1 b32  :", base64.b32decode(b1).decode())
print("Move 2 URL  :", urllib.parse.unquote(b2))
print("Move 2 b85  :", base64.b85decode("su0@W6|bAI").hex())
print("Move 3 b32  :", base64.b32decode(b3).decode())
print("Move 3 b64  :", base64.b64decode(base64.b32decode(b3)).hex())
print()
print("# then: Vigenere with Euwe + Steinitz, stream cipher keyed by f4f5,")
print("# affine shuffle, 4-rail fence with Lasker, XOR with d5f1")
print()
print("Move 1 -> f4f5       Move 2 -> d5f1       Move 3 -> f1g3")
