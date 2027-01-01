#!/usr/bin/env python3
"""Rebuild the three accepted Vimo's Divorce Lawyer messages from state.json."""

import itertools
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def filing_seal(text):
    lines = text.splitlines()
    cutoff = int(re.search(r"Divorce day (\d+)", lines[0]).group(1))
    offsets = {
        m.group(1): int(m.group(2).replace("−", "-"))
        for m in re.finditer(r"([ABC])\s+([+−-]?\d+)", lines[1])
    }
    rows = []
    for line in lines[2:]:
        m = re.fullmatch(
            r"([0-9A-F]{6}) ([ABC]) (\d+) ([✓✗])(?: VOID ([0-9A-F]{6}))?",
            line.strip(),
        )
        if not m:
            continue
        ident, branch, recorded, stamp, target = m.groups()
        rows.append(
            {
                "id": ident,
                "branch": branch,
                "recorded": int(recorded),
                "sealed": stamp == "✓",
                "void": target,
                "true": int(recorded) - offsets[branch],
            }
        )

    # A timely stamped VOID cancels its target. It is not itself a case.
    voided = set()
    for r in rows:
        if r["sealed"] and r["void"] and r["true"] < cutoff:
            voided.add(r["void"])

    cases = [
        r
        for r in rows
        if r["sealed"]
        and not r["void"]
        and r["true"] < cutoff
        and r["id"] not in voided
    ]
    latest = max(cases, key=lambda r: r["true"])
    return f'{latest["id"]} {latest["true"]}'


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
        ok = True
        for op, a, b, value in checks:
            if op == "~" and abs(pos[a] - pos[b]) != value:
                ok = False
            elif op == "!" and abs(pos[a] - pos[b]) == 1:
                ok = False
            elif op == "<" and pos[a] >= pos[b]:
                ok = False
        if ok:
            solutions.append(order)
    if len(solutions) != 1:
        raise RuntimeError(f"witness order is not unique: {solutions}")
    return "".join(name[0] for name in solutions[0])


def gpu_receipt(text):
    lines = text.splitlines()
    target = int(re.search(r"(\d+) GPUs were bought", lines[0]).group(1))
    latest = {}
    for line in lines:
        m = re.fullmatch(
            r"([0-9A-F]{6}) ([0-9A-F]{6}) (\d+) ([+-]\d+) ([✓✗])", line.strip()
        )
        if not m or m.group(5) != "✓":
            continue
        book, bill, rev, net, _ = m.groups()
        key = (book, bill)
        candidate = {"bill": bill, "rev": int(rev), "net": int(net)}
        if key not in latest or candidate["rev"] > latest[key]["rev"]:
            latest[key] = candidate

    totals = {
        book: sum(r["net"] for (b, _), r in latest.items() if b == book)
        for book in {b for b, _ in latest}
    }
    winners = [book for book, total in totals.items() if total == target]
    if len(winners) != 1:
        raise RuntimeError(f"expected one matching book, got {totals}")
    book = winners[0]
    bills = sorted(
        (r for (b, _), r in latest.items() if b == book),
        key=lambda r: r["net"],
        reverse=True,
    )
    signature = witness_signature(lines)
    return " ".join([r["bill"] for r in bills] + [signature])


def settlement_copy(text):
    rows = {}
    for line in text.splitlines():
        m = re.fullmatch(
            r"([0-9A-F]{6}) ([0-9A-F]{6}|-) ([0-9A-F]{6}) ([0-9A-F]{6}) (SECRET|MID|PUBLIC) ([✓✗])",
            line.strip(),
        )
        if not m:
            continue
        ident, parent, case, annex, cls, stamp = m.groups()
        rows[ident] = {"id": ident, "parent": parent, "case": case,
                       "annex": annex, "cls": cls, "stamp": stamp}

    def trace(rec):
        if rec["cls"] != "PUBLIC" or rec["stamp"] != "✓":
            return None
        path = [rec]
        current = rec
        seen = {rec["id"]}
        while current["parent"] != "-":
            parent = rows.get(current["parent"])
            if parent is None or parent["stamp"] != "✓":
                return None
            if parent["case"] != current["case"] or parent["annex"] != current["annex"]:
                return None
            if parent["id"] in seen:
                return None
            path.append(parent)
            seen.add(parent["id"])
            current = parent
        if current["cls"] != "SECRET":
            return None
        return path

    valid = [path for rec in rows.values() if (path := trace(rec))]
    if len(valid) != 1:
        raise RuntimeError(f"expected one admissible public copy, got {len(valid)}")
    path = valid[0]
    original, public = path[-1], path[0]
    return f'{original["id"]} {public["id"]} {public["case"]}'


def main():
    state = json.loads((HERE / "state.json").read_text(encoding="utf-8"))
    pages = {page[1]: page[2] for page in state["pages"]}
    answers = [
        filing_seal(pages["Filing seal"]),
        gpu_receipt(pages["GPU receipt"]),
        settlement_copy(pages["Settlement copy"]),
    ]
    for label, answer in zip(("Clerk", "Accountant", "Vimo Esq."), answers):
        print(f"{label}: {answer}")

    fragments = state["fragments"]
    if fragments != ["0bdd9317a04d", "aa183b455dc9", "eb1d0ba682be"]:
        raise RuntimeError("unexpected fragments in state.json")
    print("Flag: " + state.get("prefix", "0xV01D{") + "".join(fragments) + "}")


if __name__ == "__main__":
    main()
