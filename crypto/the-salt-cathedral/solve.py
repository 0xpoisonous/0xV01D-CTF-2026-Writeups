#!/usr/bin/env python3
"""Solve all five sealed stages of The Salt Cathedral.

Usage: python solve.py /path/to/extracted/The-Salt-Cathedral
The solver will use vault.py to unlock missing next-stage directories.
"""
import hashlib
import importlib.util
import io
import itertools
import json
import math
import struct
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey

P = 65537
EXPECTED_FLAG = "0xV01D{the_bells_below_the_tide_3ff04ea03de2a0ec5690cb55}"


def apply_rotation(rotation, point):
    perm, signs = rotation
    return tuple(signs[i] * point[perm[i]] for i in range(3))


def multiply_rotations(left, right):
    p1, s1 = left
    p2, s2 = right
    return (
        tuple(p2[p1[i]] for i in range(3)),
        tuple(s1[i] * s2[p1[i]] for i in range(3)),
    )


def rotation_det(rotation):
    perm, signs = rotation
    inversions = sum(
        1 for i in range(3) for j in range(i + 1, 3) if perm[i] > perm[j]
    )
    return (-1 if inversions % 2 else 1) * signs[0] * signs[1] * signs[2]


def invert_rotation(rotation):
    perm, signs = rotation
    inverse_perm = [0] * 3
    inverse_signs = [0] * 3
    for i in range(3):
        inverse_perm[perm[i]] = i
        inverse_signs[perm[i]] = signs[i]
    return tuple(inverse_perm), tuple(inverse_signs)


def rotation_row_major(rotation):
    perm, signs = rotation
    rows = [[0, 0, 0] for _ in range(3)]
    for i in range(3):
        rows[i][perm[i]] = signs[i]
    return [value for row in rows for value in row]


def find_edges(a, b, echoes, rotations, overlap):
    hits = []
    for rotation in rotations:
        translations = Counter()
        for point in echoes[a]:
            rotated = apply_rotation(rotation, point)
            for other in echoes[b]:
                translation = tuple(other[k] - rotated[k] for k in range(3))
                translations[translation] += 1
        for translation, count in translations.items():
            if count >= overlap:
                hits.append((rotation, translation, count))
    return hits


def solve_poses(choir):
    echoes = [set(map(tuple, entry)) for entry in choir["echoes"]]
    rotations = []
    for perm in itertools.permutations(range(3)):
        for signs in itertools.product((1, -1), repeat=3):
            candidate = (perm, signs)
            if rotation_det(candidate) == 1:
                rotations.append(candidate)
    assert len(rotations) == 24

    links = []
    for i in range(7):
        hits = find_edges(i, i + 1, echoes, rotations, choir["overlap"])
        assert len(hits) == 1 and hits[0][2] == 13, (i, hits)
        links.append(hits[0])
    wrap = find_edges(7, 0, echoes, rotations, choir["overlap"])
    assert len(wrap) == 1 and wrap[0][2] == 13

    identity = ((0, 1, 2), (1, 1, 1))
    poses = [(identity, (0, 0, 0))]
    for i in range(7):
        rotation, translation, _ = links[i]
        ra, ta = poses[i]
        rb = multiply_rotations(ra, invert_rotation(rotation))
        shifted = apply_rotation(rb, translation)
        tb = tuple(ta[k] - shifted[k] for k in range(3))
        poses.append((rb, tb))

    answer = bytearray()
    for rotation, translation in poses:
        answer.extend(value & 0xFF for value in rotation_row_major(rotation))
        answer.extend(struct.pack(">3i", *translation))
    assert len(answer) == 168
    assert hashlib.sha256(answer).hexdigest() == "0b73905e44a3411fa3a2f86e6d89c5a354f86efb9979c9146e22d4f9faa9932d"
    print("stage 01: 8-stall ring, 13-point joins, 168-byte pose list")
    return bytes(answer)


def world_sets(choir, answer):
    world = []
    for i in range(8):
        chunk = answer[i * 21:(i + 1) * 21]
        matrix = [value if value < 128 else value - 256 for value in chunk[:9]]
        tx, ty, tz = struct.unpack(">3i", chunk[9:21])
        points = set()
        for x, y, z in choir["echoes"][i]:
            points.add((
                matrix[0] * x + matrix[1] * y + matrix[2] * z + tx,
                matrix[3] * x + matrix[4] * y + matrix[5] * z + ty,
                matrix[6] * x + matrix[7] * y + matrix[8] * z + tz,
            ))
        world.append(points)
    return world


def solve_quorum(base, choir, world):
    data = json.loads((base / "02" / "ballots.json").read_text())
    public_keys = [
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(value))
        for value in data["public"]
    ]
    by_body = defaultdict(set)
    valid = invalid = 0
    for stall, body_hex, signature_hex in data["slips"]:
        body = bytes.fromhex(body_hex)
        signature = bytes.fromhex(signature_hex)
        try:
            public_keys[stall].verify(signature, b"SALT/1\x00" + body)
        except Exception:
            invalid += 1
            continue
        valid += 1
        by_body[body].add(stall)
    assert valid == 240 and invalid == 32 and len(by_body) == 104

    places = Counter(coordinate for sounding in world for coordinate in sounding)
    qualified_places = {coordinate for coordinate, count in places.items() if count >= 3}
    assert len(places) == 216 and len(qualified_places) == 32

    accepted = []
    for body, signers in by_body.items():
        coordinate = struct.unpack(">3i", body[:12])
        qualified_signers = {stall for stall in signers if coordinate in world[stall]}
        if places[coordinate] >= 3 and len(qualified_signers) >= 2:
            accepted.append((coordinate, body))
    assert len(accepted) == 32 and len({c for c, _ in accepted}) == 32
    accepted.sort(key=lambda item: item[0])
    answer = b"".join(body for _, body in accepted)
    assert len(answer) == 32 * 48
    assert hashlib.sha256(answer).hexdigest() == "3cabaf33f25a49356c37ae3d82584600d555d0b2941d2e1b366e9e6b5ab5d5cf"
    print(f"stage 02: 240 valid slips, {len(by_body)} bodies, 32 qualified places, 1536-byte quorum")
    return answer


def solve_linear_system(matrix, rhs):
    n = len(matrix)
    augmented = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]
    rank = 0
    for column in range(n):
        pivot = next((row for row in range(rank, n) if augmented[row][column] % P), None)
        if pivot is None:
            continue
        augmented[rank], augmented[pivot] = augmented[pivot], augmented[rank]
        inverse = pow(augmented[rank][column], P - 2, P)
        augmented[rank] = [(value * inverse) % P for value in augmented[rank]]
        for row in range(n):
            if row != rank and augmented[row][column]:
                factor = augmented[row][column]
                augmented[row] = [
                    (augmented[row][col] - factor * augmented[rank][col]) % P
                    for col in range(n + 1)
                ]
        rank += 1
    assert rank == n
    solution = [0] * n
    for row in range(rank):
        pivot_column = next(col for col in range(n) if augmented[row][col])
        solution[pivot_column] = augmented[row][n]
    return solution


def solve_polynomials(base, answer):
    measurements = [[[0] * 3 for _ in range(4)] for _ in range(32)]
    for i in range(32):
        offset = i * 48 + 12
        values = [
            int.from_bytes(answer[offset + 3 * j:offset + 3 * j + 3], "big")
            for j in range(12)
        ]
        assert max(values) < P
        for k in range(3):
            for lane in range(4):
                measurements[i][lane][k] = values[k * 4 + lane]

    abscissae = [int(x) % P for x in json.loads((base / "03" / "depths.json").read_text())["abscissae"]]
    assert len(abscissae) == 32
    degree_count = 96
    binomial = [[0] * (degree_count + 1) for _ in range(degree_count + 1)]
    for n in range(degree_count + 1):
        binomial[n][0] = binomial[n][n] = 1
        for r in range(1, n):
            binomial[n][r] = (binomial[n - 1][r - 1] + binomial[n - 1][r]) % P

    def lane_coefficients(lane):
        rows = []
        rhs = []
        for i in range(32):
            x = abscissae[i]
            powers = [1] * (degree_count + 1)
            for exponent in range(1, degree_count + 1):
                powers[exponent] = powers[exponent - 1] * x % P
            for k in range(3):
                row = [0] * degree_count
                for degree in range(k, degree_count):
                    row[degree] = binomial[degree][k] * powers[degree - k] % P
                rows.append(row)
                rhs.append(measurements[i][lane][k])
        return solve_linear_system(rows, rhs)

    coefficients = [lane_coefficients(lane) for lane in range(4)]
    output = bytearray()
    for degree in range(degree_count):
        for lane in range(4):
            output.extend(coefficients[lane][degree].to_bytes(3, "big"))
    assert len(output) == 1152
    assert hashlib.sha256(output).hexdigest() == "c02610be909b8b804ab2dea61a70048a8999a6ab94f00e3c416989b415341c11"
    print("stage 03: four 96x96 systems full rank, 1152-byte coefficient list")
    return bytes(output)


def multiply_matrices(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) % P for j in range(4)] for i in range(4)]


def solve_tides(base, answer):
    tide = json.loads((base / "04" / "tide.json").read_text())
    values = [int.from_bytes(answer[i * 3:i * 3 + 3], "big") for i in range(len(answer) // 3)]
    assert len(values) == 384
    matrices = [
        [values[k * 16 + row * 4:k * 16 + row * 4 + 4] for row in range(4)]
        for k in range(24)
    ]
    rewrite = tide["rewrite"]
    shift = tide["shift"]
    depth = int(tide["depth"])
    root = int(tide["root"])
    start = int(tide["start"])
    end = int(tide["end"])
    phase = int(tide["phase"])
    power3 = [1] * (depth + 1)
    for i in range(1, depth + 1):
        power3[i] = power3[i - 1] * 3
    assert 0 <= start < end <= power3[depth]

    summaries = []
    for d in range(depth + 1):
        level = [[None] * 4 for _ in range(6)]
        if d == 0:
            for symbol in range(6):
                for initial_phase in range(4):
                    level[symbol][initial_phase] = (
                        shift[symbol][initial_phase],
                        matrices[4 * symbol + initial_phase],
                    )
        else:
            previous = summaries[d - 1]
            for symbol in range(6):
                child1, child2, child3 = rewrite[symbol]
                for initial_phase in range(4):
                    phase1, matrix1 = previous[child1][initial_phase]
                    phase2, matrix2 = previous[child2][phase1]
                    phase3, matrix3 = previous[child3][phase2]
                    level[symbol][initial_phase] = (
                        phase3,
                        multiply_matrices(matrix3, multiply_matrices(matrix2, matrix1)),
                    )
        summaries.append(level)

    accumulator = [[1 if i == j else 0 for j in range(4)] for i in range(4)]
    blocks = 0

    def apply_block(symbol, d):
        nonlocal phase, accumulator, blocks
        new_phase, block_matrix = summaries[d][symbol][phase]
        accumulator = multiply_matrices(block_matrix, accumulator)
        phase = new_phase
        blocks += 1

    def walk(symbol, d, offset):
        length = power3[d]
        if offset + length <= start or offset >= end:
            return
        if start <= offset and offset + length <= end:
            apply_block(symbol, d)
            return
        if d == 0:
            return
        child1, child2, child3 = rewrite[symbol]
        child_length = power3[d - 1]
        walk(child1, d - 1, offset)
        walk(child2, d - 1, offset + child_length)
        walk(child3, d - 1, offset + 2 * child_length)

    walk(root, depth, 0)
    assert phase == 2 and blocks == 250
    print("stage 04: depth-137 rewrite interval in", blocks, "blocks; final phase", phase)
    for row in accumulator:
        print("  ", row)
    output = bytes([phase]) + b"".join(value.to_bytes(3, "big") for row in accumulator for value in row)
    assert len(output) == 49
    assert hashlib.sha256(output).hexdigest() == "73c2e8472bf8a8da1b400ede09e28af1ed3dd19263d72d161873fc3f19526f74"
    return output


def solve_bells(base, previous_answer):
    data = json.loads((base / "05" / "bells.json").read_text())
    private_keys = [X25519PrivateKey.from_private_bytes(bytes.fromhex(value)) for value in data["listeners"]]
    public_keys = [X25519PublicKey.from_public_bytes(bytes.fromhex(value)) for value in data["bells"]]
    assert len(private_keys) == len(public_keys) == 16
    modulus = (1 << 61) - 1
    weights = [[0] * 16 for _ in range(16)]
    for i, private_key in enumerate(private_keys):
        for j, public_key in enumerate(public_keys):
            shared = private_key.exchange(public_key)
            digest = hashlib.sha256(b"BELL\x00" + previous_answer + bytes([i, j]) + shared).digest()
            weights[i][j] = int.from_bytes(digest, "big") % modulus

    full_mask = (1 << 16) - 1
    dp = [[0, 0, 0, 0] for _ in range(1 << 16)]
    dp[0][0] = 1
    for mask in range(1 << 16):
        listener = mask.bit_count()
        if listener == 16 or not any(dp[mask]):
            continue
        remaining = full_mask ^ mask
        while remaining:
            bit = remaining & -remaining
            remaining -= bit
            bell = bit.bit_length() - 1
            added_inversions = (mask >> (bell + 1)).bit_count()
            target = dp[mask | bit]
            for residue in range(4):
                if dp[mask][residue]:
                    index = (residue + added_inversions) & 3
                    target[index] = (target[index] + dp[mask][residue] * weights[listener][bell]) % modulus
    ledger = dp[full_mask]
    print("stage 05: ledger words", ledger)
    output = b"".join(value.to_bytes(8, "big") for value in ledger)
    assert hashlib.sha256(output).hexdigest() == "c54c381b1e82497d8a2f205e251d4dfe3dce78fe943d453ad262f935ff694a89"
    return output


def load_vault(base):
    spec = importlib.util.spec_from_file_location("challenge_vault", base / "vault.py")
    vault = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vault)
    return vault


def unlock_next(vault, base, stage, answer):
    plaintext = vault.decode((base / f"{stage:02d}" / "next.vlt").read_bytes(), answer)
    if stage < 5:
        next_name = f"{stage + 1:02d}"
        next_dir = base / next_name
        if not next_dir.exists():
            vault.unpack(plaintext, base, next_name)
            print(f"stage {stage:02d}: accepted; unlocked {next_name}/")
        else:
            print(f"stage {stage:02d}: accepted")
    return plaintext


def main(base):
    choir = json.loads((base / "01" / "choir.json").read_text())
    vault = load_vault(base)

    answer1 = solve_poses(choir)
    unlock_next(vault, base, 1, answer1)
    world = world_sets(choir, answer1)
    answer2 = solve_quorum(base, choir, world)
    unlock_next(vault, base, 2, answer2)
    answer3 = solve_polynomials(base, answer2)
    unlock_next(vault, base, 3, answer3)
    answer4 = solve_tides(base, answer3)
    unlock_next(vault, base, 4, answer4)
    answer5 = solve_bells(base, answer4)
    plaintext = unlock_next(vault, base, 5, answer5)
    with zipfile.ZipFile(io.BytesIO(plaintext)) as archive:
        flag = archive.read("finish/flag.txt").decode().strip()
    print("stage 05: accepted")
    print("flag:", flag)
    assert flag == EXPECTED_FLAG


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(f"usage: python {Path(__file__).name} <The-Salt-Cathedral-dir>")
    main(Path(sys.argv[1]).resolve())
