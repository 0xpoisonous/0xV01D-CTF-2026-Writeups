#!/usr/bin/env python3
"""Decode the Canary in the Archive flag from archive.img.

Usage: python solve.py /path/to/archive.img
"""

import struct
import sys
from pathlib import Path

SECTOR = 512


def u16(buf, off):
    return struct.unpack_from("<H", buf, off)[0]


def u32(buf, off):
    return struct.unpack_from("<I", buf, off)[0]


class Fat16Image:
    def __init__(self, data):
        self.data = data
        self.part_lba = self._find_partition()
        boot = self.part_lba * SECTOR
        if data[boot + 510:boot + 512] != b"\x55\xaa":
            raise ValueError("partition boot sector signature missing")
        self.bps = u16(data, boot + 11)
        self.spc = data[boot + 13]
        self.reserved = u16(data, boot + 14)
        self.nfats = data[boot + 16]
        self.root_entries = u16(data, boot + 17)
        self.fat_sectors = u16(data, boot + 22) or u32(data, boot + 36)
        self.fat_off = boot + self.reserved * self.bps
        self.root_off = self.fat_off + self.nfats * self.fat_sectors * self.bps
        self.root_size = self.root_entries * 32
        self.data_off = self.root_off + (self.root_size + self.bps - 1) // self.bps * self.bps
        self.cluster_size = self.spc * self.bps

    def _find_partition(self):
        for i in range(4):
            ent = self.data[446 + 16 * i:446 + 16 * (i + 1)]
            if ent[4] != 0:
                return u32(ent, 8)
        raise ValueError("no MBR partition")

    def fat_next(self, cluster):
        return u16(self.data, self.fat_off + cluster * 2)

    def cluster(self, cluster):
        off = self.data_off + (cluster - 2) * self.cluster_size
        return self.data[off:off + self.cluster_size]

    def chain(self, start):
        cluster = start
        seen = set()
        while 2 <= cluster < 0xFFF8 and cluster not in seen:
            seen.add(cluster)
            yield cluster
            cluster = self.fat_next(cluster)

    def read_chain(self, start):
        return b"".join(self.cluster(c) for c in self.chain(start))

    @staticmethod
    def entries(raw):
        for i in range(0, len(raw), 32):
            e = raw[i:i + 32]
            if len(e) < 32 or e[0] == 0:
                break
            if e[11] == 0x0F or e[11] & 0x08:  # LFN slot or volume label
                continue
            yield e

    @staticmethod
    def short_name(e):
        name = bytearray(e[:11])
        if name[0] == 0xE5:  # deleted slot; the real name starts after this byte
            name[0] = ord("_")
        base = name[:8].decode("ascii", "replace").rstrip()
        ext = name[8:11].decode("ascii", "replace").rstrip()
        return base + ("." + ext if ext else "")

    @staticmethod
    def start_cluster(e):
        return u16(e, 26)

    @staticmethod
    def file_size(e):
        return u32(e, 28)

    def read_file(self, e, deleted=False):
        size = self.file_size(e)
        start = self.start_cluster(e)
        if deleted and self.fat_next(start) == 0:
            # The FAT chain is gone after deletion. The clusters are unchanged
            # and contiguous, so take the number of clusters the size needs.
            n = (size + self.cluster_size - 1) // self.cluster_size
            raw = b"".join(self.cluster(start + i) for i in range(n))
        else:
            raw = bytearray()
            for c in self.chain(start):
                raw += self.cluster(c)
                if len(raw) >= size:
                    break
            raw = bytes(raw)
        return raw[:size]

    def root_dir(self):
        return self.data[self.root_off:self.root_off + self.root_size]


def find_dir(img, raw, wanted):
    for e in img.entries(raw):
        if (e[11] & 0x10) and img.short_name(e) == wanted:
            return e
    raise KeyError("directory not found: " + wanted)


def bmp_dimensions(bmp):
    if bmp[:2] != b"BM":
        raise ValueError("not a BMP")
    width = struct.unpack_from("<i", bmp, 18)[0]
    height = struct.unpack_from("<i", bmp, 22)[0]
    bpp = u16(bmp, 28)
    return width, height, bpp


def decode_blue_lsb(bmp):
    off = u32(bmp, 10)
    width, height, bpp = bmp_dimensions(bmp)
    if bpp != 24:
        raise ValueError("expected a 24-bit BMP")
    stride = ((width * 3 + 3) // 4) * 4
    bits = []
    # Stored row order = native raster order for this BMP (bottom-up rows).
    for row in range(abs(height)):
        line = bmp[off + row * stride:off + row * stride + width * 3]
        for x in range(width):
            bits.append(line[x * 3] & 1)  # BGR: blue is byte 0 of the pixel
    out = bytearray()
    for i in range(0, len(bits) - 7, 8):
        value = 0
        for bit in bits[i:i + 8]:
            value = (value << 1) | bit  # high-first
        if value == 0:                  # stop at NUL
            break
        out.append(value)
    return out.decode("ascii")


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python solve.py /path/to/archive.img")
    img = Fat16Image(Path(sys.argv[1]).read_bytes())
    root = img.root_dir()
    web = find_dir(img, root, "WEB")
    cache = find_dir(img, img.read_chain(img.start_cluster(web)), "CACHE")
    cache_entries = img.read_chain(img.start_cluster(cache))
    calibr = next(e for e in img.entries(cache_entries) if img.short_name(e) == "CALIBR.BMP")
    lagview = next(e for e in img.entries(cache_entries)
                   if e[0] == 0xE5 and img.short_name(e) == "_LAGVIEW.BMP")
    cal = img.read_file(calibr)
    lag = img.read_file(lagview, deleted=True)
    for label, name in (("CALIBR.BMP", cal), ("_LAGVIEW.BMP", lag)):
        w, h, bpp = bmp_dimensions(name)
        print(f"{label}: {len(name)} bytes, {w}x{abs(h)}, {bpp} bpp")
    diff = sum(1 for i in range(54, min(len(cal), len(lag)))
               if (i - 54) % 3 == 0 and cal[i] != lag[i] and abs(cal[i] - lag[i]) == 1)
    print(f"differing blue-channel LSB bytes: {diff}")
    print("flag:", decode_blue_lsb(lag))


if __name__ == "__main__":
    main()
