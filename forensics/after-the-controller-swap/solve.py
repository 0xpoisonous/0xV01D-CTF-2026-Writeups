#!/usr/bin/env python3
"""Reconstruct the Part 4 answer for Night Shift - After the Controller Swap.

Usage: python solve.py RAID_DIR
RAID_DIR must contain quad.raw, linecheck.csv, ddrescue.csv and bench.log.
"""
import csv
import sys
import zlib
from pathlib import Path

READ_ORDER = ["H27", "G10", "C81", "F92"]
INDEX = {name: i for i, name in enumerate(READ_ORDER)}
# bench.log -- pointers saved by the station. G10 factory 215 is ignored.
POINTER = {"H27": 201, "G10": 153, "C81": 193, "F92": 230}
REFERENCE_STRIPE = 184
ROWS = 32768
ZONE_A_END = 16384
# first stripe's list: parity bank followed by the three data banks.
LIST_A = [1, 3, 0, 2]
LIST_B = [2, 1, 0, 3]


def bank_at(stripe, pos):
    """Return read-order bank index at stripe pos (0=parity, 1..3=data)."""
    if stripe < ZONE_A_END:
        return LIST_A[(pos + stripe) % 4]
    else:
        return LIST_B[(pos - (stripe - ZONE_A_END)) % 4]


def stripe_list(stripe):
    return [bank_at(stripe, pos) for pos in range(4)]


def physical_row(stripe, bank_idx):
    return (POINTER[READ_ORDER[bank_idx]] - REFERENCE_STRIPE + stripe) % ROWS


def read_linecheck(raid):
    ok = 0
    total = 0
    with (raid / "quad.raw").open("rb") as f:
        for rec in csv.DictReader((raid / "linecheck.csv").open()):
            sec = int(rec["lsec"])
            stripe, slot = divmod(sec, 3)
            rowlist = stripe_list(stripe)
            bank_idx = rowlist[slot + 1]  # position 0 = parity
            f.seek((bank_idx * ROWS + physical_row(stripe, bank_idx)) * 65536)
            got = zlib.crc32(f.read(65536)) & 0xFFFFFFFF
            total += 1
            ok += got == int(rec["crc32"], 16)
    print(f"linecheck CRC anchors matched: {ok}/{total}")


def damaged_seconds(raid):
    bad = set()
    parity_bad = set()
    with (raid / "ddrescue.csv").open() as f:
        for rec in csv.DictReader(f):
            bank = rec["serial"]
            if bank not in INDEX:
                continue
            phys = int(rec["byte_offset"]) // 65536
            stripe = (phys - POINTER[bank] + REFERENCE_STRIPE) % ROWS
            pos = stripe_list(stripe).index(INDEX[bank])
            if pos == 0:
                parity_bad.add(stripe)
            else:
                bad.add(3 * stripe + pos - 1)
    print(f"bad blocks -> {len(bad)} data seconds, {len(parity_bad)} parity blocks")
    return bad


def main():
    raid = Path(sys.argv[1])
    read_linecheck(raid)
    bad = damaged_seconds(raid)
    # The cart from the previous part covers these four ranges in playback order.
    cart = [range(81271, 81274), range(22171, 22175),
            range(53042, 53044), range(12806, 12809)]
    answer_secs = [sec for part in cart for sec in part if sec in bad]
    print("damaged cart seconds:", ",".join(map(str, answer_secs)))
    print("answer: 0xV01D{1,3,0,2|+1|2,1,0,3|-1|" + ",".join(map(str, answer_secs)) + "}")


if __name__ == "__main__":
    main()
