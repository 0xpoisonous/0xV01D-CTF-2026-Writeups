#!/usr/bin/env python3
"""The Blind Loom - compile and run the inverse-weave solver.

Usage: python3 solve.py [path/to/loom]

Requires gcc with OpenMP.  solve.c loads the 192-byte ring target at
0x2060 and the 128*7 six-byte weave records at 0x2120, inverts pass 1
for all 96 dihedral orientations of ring 1, then checks pass 0 against
ring 0.  One candidate remains; it is an index vector into the 48-char
alphabet and is printed as the final flag.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / 'loom'
    if not target.is_file():
        sys.exit(f'challenge binary not found: {target}')

    with tempfile.TemporaryDirectory() as tmp:
        solver = Path(tmp) / 'loom_solve'
        subprocess.run(['gcc', '-O2', '-fopenmp', '-o', str(solver),
                        str(HERE / 'solve.c')], check=True)
        p = subprocess.run([str(solver), str(target)], text=True,
                           capture_output=True, timeout=600)

    for line in p.stdout.splitlines():
        if line.startswith(('CAND ', 'SOLUTION ')):
            print(line)
    if p.returncode != 0:
        sys.stderr.write(p.stderr)
        sys.exit(p.returncode)
    flags = re.findall(r'^FLAG (.+)$', p.stdout, re.M)
    if not flags:
        sys.exit('solver produced no flag')
    print('FLAG ' + flags[0])


if __name__ == '__main__':
    main()