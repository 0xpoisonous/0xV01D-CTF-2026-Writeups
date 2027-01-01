#!/usr/bin/env python3
"""Solve all five sealed stages of Passenger 625.

Usage: python solve.py /path/to/extracted/Passenger-625
The solver will use vault.py to unlock missing next-stage directories."""
import hashlib
import heapq
import importlib.util
import io
import json
import random
import struct
import sys
import zipfile
from collections import defaultdict, deque
from functools import lru_cache
from pathlib import Path

EXPECTED_FLAG = "0xV01D{the_clock_kept_my_seat_900d4d7f2ae81c0eb90c2a37}"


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


def enumerate_tilings(task):
    height, width = task["height"], task["width"]
    glass = task["glass"]
    position_count = height * width

    placements = []
    for tile_index, tile in enumerate(glass):
        current = list(tile["edges"])
        for rotation in range(4):
            placements.append((tile_index, rotation, tuple(current)))
            current = [current[3], current[0], current[1], current[2]]

    by_value = [defaultdict(int) for _ in range(4)]
    for placement, (_, _, edges) in enumerate(placements):
        for side, value in enumerate(edges):
            by_value[side][value] |= 1 << placement

    def neighbors(position):
        row, col = divmod(position, width)
        result = []
        if row > 0:
            result.append((position - width, 0, 2))
        if col < width - 1:
            result.append((position + 1, 1, 3))
        if row < height - 1:
            result.append((position + width, 2, 0))
        if col > 0:
            result.append((position - 1, 3, 1))
        return result

    domains = []
    for position in range(position_count):
        row, col = divmod(position, width)
        domain = 0
        for placement, (_, _, edges) in enumerate(placements):
            valid = True
            for side, value in enumerate(edges):
                boundary = (
                    (side == 0 and row == 0)
                    or (side == 1 and col == width - 1)
                    or (side == 2 and row == height - 1)
                    or (side == 3 and col == 0)
                )
                if boundary != (value == 0):
                    valid = False
                    break
            if valid:
                domain |= 1 << placement
        domains.append(domain)

    pin_tile = next(i for i, tile in enumerate(glass) if tile["serial"] == task["pin"])
    pin_placements = [
        index for index, (tile_index, _, edges) in enumerate(placements)
        if tile_index == pin_tile and edges[0] == 0 and edges[3] == 0
    ]
    assert len(pin_placements) == 1
    domains[0] &= 1 << pin_placements[0]

    def enforce_arcs(current_domains, queue):
        while queue:
            position, other, side_here, side_there = queue.popleft()
            old_domain = current_domains[position]
            kept = 0
            bits = old_domain
            while bits:
                bit = bits & -bits
                bits -= bit
                placement = bit.bit_length() - 1
                value = placements[placement][2][side_here]
                if current_domains[other] & by_value[side_there].get(-value, 0):
                    kept |= bit
            if kept != old_domain:
                current_domains[position] = kept
                if kept == 0:
                    return False
                for neighbor, neighbor_side, other_side in neighbors(position):
                    if neighbor != other:
                        queue.append((neighbor, position, other_side, neighbor_side))
        return True

    queue = deque()
    for position in range(position_count):
        for neighbor, side_here, side_there in neighbors(position):
            queue.append((position, neighbor, side_here, side_there))
    assert enforce_arcs(domains, queue)

    solutions = []
    nodes = 0

    def search(current_domains):
        nonlocal nodes
        nodes += 1
        chosen = -1
        smallest = 10 ** 9
        for position, domain in enumerate(current_domains):
            count = domain.bit_count()
            if count == 0:
                return
            if 1 < count < smallest:
                smallest = count
                chosen = position
        if chosen == -1:
            solutions.append(tuple((domain & -domain).bit_length() - 1 for domain in current_domains))
            return
        bits = current_domains[chosen]
        while bits:
            bit = bits & -bits
            bits -= bit
            child = current_domains.copy()
            child[chosen] = bit
            next_queue = deque()
            for neighbor, side_here, side_there in neighbors(chosen):
                next_queue.append((neighbor, chosen, side_there, side_here))
            if enforce_arcs(child, next_queue):
                search(child)

    search(domains)
    print(f"stage 01: {len(solutions)} edge-consistent tilings ({nodes} search nodes)")
    assert len(solutions) == 87
    return placements, solutions


def encode_sheet(solution, placements, glass, height, width):
    order = []
    for row in range(height):
        columns = range(width) if row % 2 == 0 else range(width - 1, -1, -1)
        order.extend(row * width + col for col in columns)
    answer = bytearray()
    for position in order:
        tile_index, rotation, _ = placements[solution[position]]
        answer.extend(struct.pack(">H", glass[tile_index]["serial"]))
        answer.append(rotation)
    return bytes(answer)


def solve_contact_sheet(base, vault, task):
    placements, solutions = enumerate_tilings(task)
    glass = task["glass"]
    box = (base / "01" / "next.vlt").read_bytes()
    accepted = []
    for index, solution in enumerate(solutions):
        answer = encode_sheet(solution, placements, glass, task["height"], task["width"])
        try:
            vault.decode(box, answer)
        except Exception:
            continue
        accepted.append((index, answer))
    assert len(accepted) == 1
    index, answer = accepted[0]
    assert index == 20 and len(answer) == 144
    assert hashlib.sha256(answer).hexdigest() == "7cc6651877f3d614cd0c7e55c8d51cac064d47a865ba7ef1a9eccb2dda4ac850"
    pin_rotation = placements[solutions[index][0]][1]
    print(f"stage 01: candidate #{index} authenticates; pin turn {pin_rotation}; 144-byte roll")
    return answer


def solve_checkpoint(answer1, checkpoint):
    strips = {int(serial): list(values) for serial, values in checkpoint["strips"].items()}
    ordered = []
    for index in range(48):
        serial = struct.unpack_from(">H", answer1, 3 * index)[0]
        turn = answer1[3 * index + 2]
        assert serial in strips
        strip = strips[serial]
        if turn & 1:
            strip.reverse()
        ordered.append(strip)

    flat = [ordered[column][row] for row in range(13) for column in range(48)]
    assert len(flat) == 624
    unknown_positions = [index for index, value in enumerate(flat) if value is None]
    assert len(unknown_positions) == 217
    unknown_index = {position: index for index, position in enumerate(unknown_positions)}

    rows = []
    for positions, total in checkpoint["checks"]:
        assert len(positions) == len(set(positions))
        mask = 0
        known = 0
        for position in positions:
            value = flat[position]
            if value is None:
                mask |= 1 << unknown_index[position]
            else:
                known ^= value
        rows.append([mask, total ^ known])

    rank = 0
    where = [-1] * len(unknown_positions)
    for column in range(len(unknown_positions)):
        pivot = next((row for row in range(rank, len(rows)) if (rows[row][0] >> column) & 1), None)
        if pivot is None:
            continue
        rows[rank], rows[pivot] = rows[pivot], rows[rank]
        for row in range(len(rows)):
            if row != rank and ((rows[row][0] >> column) & 1):
                rows[row][0] ^= rows[rank][0]
                rows[row][1] ^= rows[rank][1]
        where[column] = rank
        rank += 1
    assert rank == len(unknown_positions)
    assert not any(mask == 0 and rhs != 0 for mask, rhs in rows)
    solution = [rows[where[column]][1] for column in range(len(unknown_positions))]
    for position, value in zip(unknown_positions, solution):
        flat[position] = value

    for positions, total in checkpoint["checks"]:
        value = 0
        for position in positions:
            value ^= flat[position]
        assert value == total

    output = bytearray()
    for value in flat:
        output.extend(int(value).to_bytes(4, "little"))
    output.extend(int(checkpoint["head"]).to_bytes(2, "little"))
    assert len(output) == 2498
    assert hashlib.sha256(output).hexdigest() == "405d15fc680fd7af78b9247c293cd0d6cd9240042eb43bd1c72d78d6cd217298"
    print(f"stage 02: {len(checkpoint['checks'])} XOR receipts, rank 217; 2498-byte MT state")
    return bytes(output)


def solve_service(answer2, engine):
    words = struct.unpack("<624I", answer2[:2496])
    head = struct.unpack("<H", answer2[2496:2498])[0]
    assert len(answer2) == 2498 and head == 592
    rng = random.Random()
    rng.setstate((3, tuple(words) + (head,), None))

    def B(bits):
        return rng.getrandbits(bits)

    def D(limit):
        bits = limit.bit_length()
        while True:
            value = B(bits)
            if value < limit:
                return value

    assert engine["stations"] == 89
    output = bytearray()
    for station in range(89):
        bag = list(range(station)) + list(range(station + 1, 89))
        for slot in range(6):
            chosen = bag.pop(D(len(bag)))
            duration = 1 + D(9)
            gate = 0
            while gate == 0:
                gate = B(12)
            tone = D(4)
            ticket = B(64)
            output.extend(struct.pack(">BBHBQ", chosen, duration, gate, tone, ticket))
    assert len(output) == 6942
    assert output[:13].hex() == engine["test_first_record_hex"]
    assert hashlib.sha256(output).hexdigest() == "d2ece15979b84dbfbd5b1b5546a1e0a1a1bdc9226b62b2f0f8e638b3d963f8f1"
    print(f"stage 03: 534 records, first {output[:13].hex()} matches engine.json; 6942 bytes")
    return bytes(output)


def make_slots(answer3):
    records = list(struct.iter_unpack(">BBHBQ", answer3))
    assert len(records) == 534
    slots = [[records[station * 6 + slot] for slot in range(6)] for station in range(89)]
    for station in range(89):
        destinations = [record[0] for record in slots[station]]
        assert len(set(destinations)) == 6 and station not in destinations
    return slots


def add_stamp(mask, station, tone, arrival, ink, inspector_index):
    if station in ink and (tone + arrival) % 4 == ink[station]:
        mask |= 1 << inspector_index[station]
    return mask


def earliest_arrival(slots, warrant):
    depot, exit_station = warrant["depot"], warrant["exit"]
    inspectors = warrant["inspectors"]
    ink = {station: value for station, value in inspectors}
    inspector_index = {station: index for index, (station, _) in enumerate(inspectors)}
    full_mask = (1 << len(inspectors)) - 1
    infinity = 10 ** 9
    start = (depot, 0, 0)
    distance = {start: 0}
    heap = [(0, start)]
    while heap:
        minute, state = heapq.heappop(heap)
        if distance.get(state) != minute:
            continue
        station, mask, minute_mod = state
        if station == exit_station and mask == full_mask:
            return minute
        later = minute + 1
        next_state = (station, mask, later % 12)
        if later < distance.get(next_state, infinity):
            distance[next_state] = later
            heapq.heappush(heap, (later, next_state))
        for destination, duration, gate, tone, _ in slots[station]:
            if not ((gate >> minute_mod) & 1):
                continue
            arrival = minute + duration
            next_mask = add_stamp(mask, destination, tone, arrival, ink, inspector_index)
            next_state = (destination, next_mask, arrival % 12)
            if arrival < distance.get(next_state, infinity):
                distance[next_state] = arrival
                heapq.heappush(heap, (arrival, next_state))
    raise RuntimeError("no route reaches the exit with all stamps")


def solve_inspectors(slots, warrant):
    depot, exit_station = warrant["depot"], warrant["exit"]
    inspectors = warrant["inspectors"]
    ink = {station: value for station, value in inspectors}
    inspector_index = {station: index for index, (station, _) in enumerate(inspectors)}
    full_mask = (1 << len(inspectors)) - 1
    latest = earliest_arrival(slots, warrant)
    assert latest == 85

    layers = [{} for _ in range(latest + 1)]
    layers[0][(depot, 0)] = (0, b"")
    for minute in range(latest + 1):
        for (station, mask), (count, sequence) in list(layers[minute].items()):
            if minute < latest:
                key = (station, mask)
                candidate = (count + 1, sequence + b"\x06")
                current = layers[minute + 1].get(key)
                if current is None or candidate < current:
                    layers[minute + 1][key] = candidate
            for slot, (destination, duration, gate, tone, _) in enumerate(slots[station]):
                if not ((gate >> (minute % 12)) & 1):
                    continue
                arrival = minute + duration
                if arrival > latest:
                    continue
                next_mask = add_stamp(mask, destination, tone, arrival, ink, inspector_index)
                key = (destination, next_mask)
                candidate = (count + 1, sequence + bytes([slot]))
                current = layers[arrival].get(key)
                if current is None or candidate < current:
                    layers[arrival][key] = candidate
    result = layers[latest].get((exit_station, full_mask))
    assert result is not None and result[0] == 35
    actions = result[1]
    assert len(actions) == 35
    assert hashlib.sha256(actions).hexdigest() == "f9b100e85a1a82cfcff264cb0e687628e26c22d2306184b81f77bac933874fe2"
    print(f"stage 04: earliest exit minute {latest}; 35 actions; {actions.hex()}")
    return actions


def replay(actions, slots, warrant):
    depot, exit_station = warrant["depot"], warrant["exit"]
    inspectors = warrant["inspectors"]
    ink = {station: value for station, value in inspectors}
    inspector_index = {station: index for index, (station, _) in enumerate(inspectors)}
    station = depot
    minute = 0
    mask = 0
    states = []
    for action_index, action in enumerate(actions):
        states.append((action_index, minute, station, action))
        if action == 6:
            minute += 1
            continue
        destination, duration, gate, tone, _ = slots[station][action]
        assert (gate >> (minute % 12)) & 1
        arrival = minute + duration
        mask = add_stamp(mask, destination, tone, arrival, ink, inspector_index)
        station, minute = destination, arrival
    return states, station, minute, mask


def split_point(size):
    left = 1
    while left * 2 < size:
        left *= 2
    return left


def build_frontier(states, slots, punch, warrant):
    assert len(punch) == 16
    inspector_stations = {station for station, _ in warrant["inspectors"]}
    leaves = []
    for action_index, minute, station, action in states:
        for slot in range(7):
            if slot < 6:
                destination, duration, gate, tone, ticket = slots[station][slot]
            else:
                destination, duration, gate, tone, ticket = station, 1, 4095, 4, 0
            raw = struct.pack(">HIBBBBHBQ", action_index, minute, station, slot,
                              destination, duration, gate, tone, ticket)
            leaves.append(hashlib.sha256(b"\x00" + punch + raw).digest())
    assert len(leaves) == 245

    revealed = set()
    for action_index, _, station, action in states:
        revealed.add(action_index * 7 + action)
        if action == 6 or station in inspector_stations:
            revealed.add(action_index * 7 + ((action + 3) % 7))
    assert len(revealed) == 55

    prefix = [0]
    for index in range(len(leaves)):
        prefix.append(prefix[-1] + (1 if index in revealed else 0))

    @lru_cache(maxsize=None)
    def subtree(low, high):
        if high - low == 1:
            return leaves[low]
        left = split_point(high - low)
        middle = low + left
        return hashlib.sha256(b"\x01" + subtree(low, middle) + subtree(middle, high)).digest()

    frontier = []

    def collect(low, high):
        if prefix[high] == prefix[low]:
            frontier.append(subtree(low, high))
            return
        if high - low == 1:
            return
        left = split_point(high - low)
        middle = low + left
        collect(low, middle)
        collect(middle, high)

    collect(0, len(leaves))
    answer = b"".join(frontier)
    assert len(frontier) == 112 and len(answer) == 3584
    assert hashlib.sha256(answer).hexdigest() == "4b70d5ec40e8c1b94f353178115525ffe8dcd9d88eb0cb14202ed629d91a7824"
    print(f"stage 05: {len(revealed)} revealed leaves; {len(frontier)} frontier hashes; 3584 bytes")
    return answer


def main(base):
    vault = load_vault(base)
    task = json.loads((base / "01" / "negatives.json").read_text())
    answer1 = solve_contact_sheet(base, vault, task)
    unlock_next(vault, base, 1, answer1)

    checkpoint = json.loads((base / "02" / "checkpoint.json").read_text())
    answer2 = solve_checkpoint(answer1, checkpoint)
    unlock_next(vault, base, 2, answer2)

    engine = json.loads((base / "03" / "engine.json").read_text())
    answer3 = solve_service(answer2, engine)
    unlock_next(vault, base, 3, answer3)

    warrant = json.loads((base / "04" / "warrant.json").read_text())
    slots = make_slots(answer3)
    answer4 = solve_inspectors(slots, warrant)
    unlock_next(vault, base, 4, answer4)

    _, final_station, final_minute, final_mask = replay(answer4, slots, warrant)
    assert final_station == warrant["exit"] and final_minute == 85 and final_mask == 127
    states, _, _, _ = replay(answer4, slots, warrant)
    punch = (base / "05" / "punch.bin").read_bytes()
    answer5 = build_frontier(states, slots, punch, warrant)
    plaintext = unlock_next(vault, base, 5, answer5)
    with zipfile.ZipFile(io.BytesIO(plaintext)) as archive:
        flag = archive.read("finish/flag.txt").decode().strip()
    print("flag:", flag)
    assert flag == EXPECTED_FLAG


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(f"usage: python {Path(__file__).name} <Passenger-625-dir>")
    main(Path(sys.argv[1]).resolve())
