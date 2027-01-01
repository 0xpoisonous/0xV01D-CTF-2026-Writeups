#!/usr/bin/env python3
"""VOIDBREAKER - decrypt the five XTEA blocks in voidbreaker.exe.

Usage: python3 solve.py [path/to/voidbreaker.exe]

The 32-round XTEA routine is at 0x140002a91.  The ciphertext is 40 bytes
at RVA 0x6180 and the 16-byte key is at RVA 0x6220.  The routine bswaps
both dwords of every block on load and stores the decrypted pair as
(v1, v0) big-endian; swapping those two dwords back gives the plaintext.
Four trailing 0x04 padding bytes are dropped.
"""
import struct
import sys
from pathlib import Path

IMAGE_BASE = 0x140000000
DATA_RVA = 0x6180
KEY_RVA = 0x6220
DELTA = 0x9E3779B9
MASK = 0xFFFFFFFF


def rva_to_file(data, rva):
    pe_off = struct.unpack_from('<I', data, 0x3C)[0]
    nsec = struct.unpack_from('<H', data, pe_off + 6)[0]
    opt_size = struct.unpack_from('<H', data, pe_off + 20)[0]
    sec = pe_off + 24 + opt_size
    for i in range(nsec):
        h = sec + i * 40
        vsize, vaddr, rawsize, rawptr = struct.unpack_from('<IIII', data, h + 8)
        if vaddr <= rva < vaddr + max(vsize, rawsize):
            return rawptr + rva - vaddr
    raise ValueError(f'RVA {rva:#x} is not mapped by any section')


def xtea_decrypt(v0, v1, key):
    s = (DELTA * 32) & MASK
    for _ in range(32):
        v1 = (v1 - ((((v0 << 4) & MASK) ^ (v0 >> 5)) + v0 ^ (s + key[(s >> 11) & 3]))) & MASK
        s = (s - DELTA) & MASK
        v0 = (v0 - ((((v1 << 4) & MASK) ^ (v1 >> 5)) + v1 ^ (s + key[s & 3]))) & MASK
    return v0, v1


def main():
    exe = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('voidbreaker.exe')
    data = exe.read_bytes()
    ct = data[rva_to_file(data, DATA_RVA):]
    ct = ct[:40]
    key = list(struct.unpack('>4I', data[rva_to_file(data, KEY_RVA):][:16]))

    plain = bytearray()
    for off in range(0, len(ct), 8):
        v0, v1 = struct.unpack('>2I', ct[off:off + 8])
        v0, v1 = xtea_decrypt(v0, v1, key)
        plain += struct.pack('>2I', v0, v1)

    plain = plain.rstrip(b'\x04')
    print(plain.decode('ascii'))
    assert plain.startswith(b'0xV01D{') and plain.endswith(b'}')


if __name__ == '__main__':
    main()