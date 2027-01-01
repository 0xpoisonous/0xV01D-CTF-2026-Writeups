#!/usr/bin/env python3
"""Solve Vimo's Last Brain Cell from the recovered state snapshot."""

import itertools
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def voiceprint(text):
    lines = text.splitlines()
    cutoff = int(re.search(r"tick (\d+)", lines[0]).group(1))
    offset_line = next(line for line in lines if re.search(r"A\s+[+−-]\d+", line))
    drift = {
        m.group(1): int(m.group(2).replace("−", "-"))
        for m in re.finditer(r"([ABC])\s+([+−-]\d+)", offset_line)
    }

    # (identity, true tick) -> set of devices reporting it
    readings = {}
    for line in lines:
        parts = line.split()
        if len(parts) != 3 or not re.fullmatch(r"[0-9A-F]{6}", parts[0]):
            continue
        if parts[1] not in drift or not parts[2].isdigit():
            continue
        ident, device, device_tick = parts[0], parts[1], int(parts[2])
        tick = device_tick - drift[device]  # device time = real tick + drift
        readings.setdefault((ident, tick), set()).add(device)

    candidates = [(ident, tick) for (ident, tick), devices in readings.items()
                  if tick < cutoff and len(devices) >= 2]
    latest_tick = max(tick for _, tick in candidates)
    latest = [(ident, tick) for ident, tick in candidates if tick == latest_tick]
    if len(latest) != 1:
        raise RuntimeError(f"voiceprint is not unique: {latest}")
    ident, tick = latest[0]
    return f"voiceprint {ident} {tick}"


def custody(text):
    lines = text.splitlines()
    snapshot = int(re.search(r"tick (\d+)", lines[0]).group(1))
    alias = re.search(r"alias ([0-9A-F]{6})", lines[0]).group(1)

    last_event = {}
    for line in lines:
        parts = line.split()
        if len(parts) < 4 or not parts[0].isdigit() or parts[1] != alias:
            continue
        tick, slot = int(parts[0]), parts[2]
        if tick > snapshot:
            continue
        rest = " ".join(parts[3:])
        event = {"tick": tick, "delete": rest == "DELETE"}
        if not event["delete"]:
            previous, current = (x.strip() for x in rest.split(">"))
            event["previous"] = previous
        if slot not in last_event or tick > last_event[slot]["tick"]:
            last_event[slot] = event

    live = [(slot, event) for slot, event in last_event.items() if not event["delete"]]
    slot, event = max(live, key=lambda item: item[1]["tick"])
    return f'custody {event["previous"]} {slot} {event["tick"]}'


def witness_signature(lines):
    names = next(
        line.split(" | ")
        for line in lines
        if " | " in line and all(part.isalpha() and part.isupper() for part in line.split(" | "))
    )
    checks = []
    for line in lines:
        line = line.strip()
        m = re.fullmatch(r"([A-Z]+) ~ ([A-Z]+) = (\d+)", line)
        if m:
            checks.append(("~", m.group(1), m.group(2), int(m.group(3))))
            continue
        m = re.fullmatch(r"([A-Z]+) ! ([A-Z]+)", line)
        if m:
            checks.append(("!", m.group(1), m.group(2), None))
            continue
        m = re.fullmatch(r"([A-Z]+) < ([A-Z]+)", line)
        if m:
            checks.append(("<", m.group(1), m.group(2), None))

    solutions = []
    for order in itertools.permutations(names):
        pos = {name: i for i, name in enumerate(order)}
        if all(
            (op == "~" and abs(pos[a] - pos[b]) == value)
            or (op == "!" and abs(pos[a] - pos[b]) != 1)
            or (op == "<" and pos[a] < pos[b])
            for op, a, b, value in checks
        ):
            solutions.append(order)
    if len(solutions) != 1:
        raise RuntimeError(f"witness order is not unique: {solutions}")
    return "".join(name[0] for name in solutions[0])


def lost_tape(text):
    lines = text.splitlines()
    cutoff = int(re.search(r"through tick (\d+)", lines[0]).group(1))
    wanted_slot = re.search(r"In slot ([0-9A-F]{6})", lines[0]).group(1)
    head = re.search(r"HEAD ([0-9A-F]{6})", text).group(1)

    best = {}
    for line in lines:
        parts = line.split()
        if len(parts) != 5 or parts[3] != "→" or not parts[1].isdigit():
            continue
        slot, tick, source, _, target = parts
        if slot != wanted_slot or int(tick) > cutoff:
            continue
        tick = int(tick)
        if source not in best or tick > best[source][0]:
            best[source] = (tick, target)

    path = []
    current = head
    while current != "END":
        if current in path or current not in best:
            raise RuntimeError(f"broken tape path at {current}")
        path.append(current)
        current = best[current][1]

    signature = witness_signature(lines)
    tape = " ".join(reversed(path)) + " " + signature
    return "tape " + tape


def main():
    state = json.loads((HERE / "state.json").read_text(encoding="utf-8"))
    pages = {page[1]: page[2] for page in state["pages"]}
    answers = {
        "Voiceprint": voiceprint(pages["Voiceprint"]),
        "Custody slip": custody(pages["Custody slip"]),
        "Lost tape": lost_tape(pages["Lost tape"]),
    }
    roles = state["roles"]
    role_of = {page[1]: roles[page[0]] for page in state["pages"]}
    for title, answer in answers.items():
        print(f"{role_of[title]} / {title}: {answer}")

    fragments = state["fragments"]
    if fragments != ["92cedae13b7d", "4eec844c0c0a", "aea172b5cf01"]:
        raise RuntimeError("unexpected fragments in state.json")
    print("Flag: 0xV01D{" + "".join(fragments) + "}")


if __name__ == "__main__":
    main()
