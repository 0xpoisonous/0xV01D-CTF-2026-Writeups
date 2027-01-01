#!/usr/bin/env python3
"""IDK THE NAME BUT TRY - recover the live session key from a running idk.exe.

Run this on Linux (or in WSL) where Wine is installed:

    python3 solve.py [path/to/idk.exe]

The Windows binary is started as a child, so /proc/<pid>/mem is readable.
Only writable mappings are scanned: the 24 `Chess_*` flags in .rdata are
static decoys.  After the prompt appears the real key is already sitting
in writable memory (twice in the same stack mapping).  Send it back to
stdin and the binary prints `Access granted. The board is yours.`
"""
import os
import re
import select
import subprocess
import sys
import time
from pathlib import Path

PROMPT = b"access key (1/3)"
FLAG_RE = re.compile(rb"0xV01D\{[ -~]{1,80}?\}")
MAX_REGION = 256 * 1024 * 1024


def pump_until(fd, needles, timeout):
    buf = b''
    stop = time.monotonic() + timeout
    while not any(n in buf for n in needles) and time.monotonic() < stop:
        ready, _, _ = select.select([fd], [], [], 0.2)
        if not ready:
            continue
        chunk = os.read(fd, 65536)
        if not chunk:
            break
        buf += chunk
    return buf


def writable_flag_candidates(pid):
    with open(f"/proc/{pid}/maps", encoding="ascii", errors="replace") as fp:
        maps = fp.read().splitlines()
    found = []
    for line in maps:
        cols = line.split()
        if len(cols) < 2 or "r" not in cols[1] or "w" not in cols[1]:
            continue
        lo, hi = (int(x, 16) for x in cols[0].split("-"))
        if hi - lo > MAX_REGION:
            continue
        try:
            with open(f"/proc/{pid}/mem", "rb", buffering=0) as mem:
                mem.seek(lo)
                blob = mem.read(hi - lo)
        except OSError:
            continue
        for m in FLAG_RE.finditer(blob):
            flag = m.group()
            if flag not in found:
                print(f"[+] candidate @ 0x{lo + m.start():x}: {flag.decode()}", flush=True)
                found.append(flag)
    return found


def main():
    exe = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('idk.exe')
    if not Path('/proc').is_dir():
        sys.exit('run this in Linux/WSL (it needs /proc/<pid>/mem)')
    if not exe.is_file():
        sys.exit(f'challenge binary not found: {exe}')

    proc = subprocess.Popen(['wine', str(exe)], cwd=str(exe.parent),
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT)
    try:
        fd = proc.stdout.fileno()
        out = pump_until(fd, [PROMPT], 40)
        sys.stdout.buffer.write(out)
        sys.stdout.buffer.flush()
        if PROMPT not in out:
            sys.exit('did not reach the access-key prompt')

        for flag in writable_flag_candidates(proc.pid):
            proc.stdin.write(flag + b'\n')
            proc.stdin.flush()
            reply = pump_until(fd, [b'Access granted', b'Access denied'], 15)
            sys.stdout.buffer.write(reply)
            sys.stdout.buffer.flush()
            if b'Access granted' in reply:
                rest = proc.stdout.read()
                sys.stdout.buffer.write(rest)
                sys.stdout.buffer.flush()
                print('\nFLAG: ' + flag.decode())
                proc.wait(timeout=5)
                return 0
        print('[-] no writable-memory candidate was accepted')
        return 1
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()


if __name__ == '__main__':
    raise SystemExit(main())