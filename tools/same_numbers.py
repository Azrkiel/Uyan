"""Runs the same designs through Mirum's own code and through Uyan's, and compares every number.

    python tools/same_numbers.py MIRUM            all groups, side by side on this computer's cores
    python tools/same_numbers.py MIRUM beams      only some

MIRUM is a checkout of the commit that ``from_mirum.json`` names. The cases are in ``same_cases.py``. Each runs in two
processes of its own, one that can only see Mirum and one that can only see Uyan. Two numbers are the same when all of
their bits are."""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
HASH = re.compile(r'[0-9a-f]{64}')


def plain(x):
    """Results as JSON has them; a float keeps every bit."""
    if hasattr(x, 'tolist'):
        x = x.tolist()
    if isinstance(x, dict):
        return {str(k): plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [plain(v) for v in x]
    if isinstance(x, (str, bool, int, type(None))):
        return x
    if isinstance(x, float):
        return x if math.isfinite(x) else repr(x)
    if hasattr(x, '__dataclass_fields__'):
        return {k: plain(getattr(x, k)) for k in x.__dataclass_fields__}
    return type(x).__name__


def leaves(x, at=''):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from leaves(v, f'{at}.{k}')
    elif isinstance(x, list):
        for n, v in enumerate(x):
            yield from leaves(v, f'{at}[{n}]')
    else:
        yield at, x


def child(side: str, root: str, case: str) -> None:
    import importlib
    sys.path[:0] = [str(HERE / 'tools')]
    import same_cases
    known = json.loads((HERE / 'tools/from_mirum.json').read_text(encoding='utf-8'))['packages']
    sys.path[:0] = [f'{root}/backend', root] if side == 'mirum' else [str(HERE / 'src')]

    def get(name: str):
        """The module that Mirum calls ``name``, here or there."""
        if side == 'uyan':
            old = max((k for k in known if name == k or name.startswith(k + '.')), key=len)
            name = known[old] + name[len(old):]
        return importlib.import_module(name)
    out = plain(same_cases.CASES[case](get))
    there = Path(root).resolve() if side == 'uyan' else HERE / 'src'
    if other := [m for m, mod in sys.modules.items() if (file := getattr(mod, '__file__', None)) and Path(file).resolve().is_relative_to(there)]:
        raise SystemExit(f'{case} on the side of {side} used {other[0]} of the other one')
    print('\n' + json.dumps(out))


def compared(mirum: str, case: str) -> tuple[str, list, int]:
    env = {**os.environ, 'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1', 'PYTHONHASHSEED': '0', 'PYTHONDONTWRITEBYTECODE': '1'}
    ends = []
    for side in ('mirum', 'uyan'):
        done = subprocess.run([sys.executable, '-I', __file__, '--child', side, mirum, case], capture_output=True, text=True, encoding='utf-8', env=env)
        if done.returncode:
            return case, [f'{side} stopped: {done.stderr.strip()[-1500:]}'], 0
        ends.append(dict(leaves(json.loads(done.stdout.strip().splitlines()[-1]))))
    a, b = ends
    wrong = [f'{k} is only there on one side' for k in sorted(set(a) ^ set(b))]
    count = 0
    for k in a.keys() & b.keys():
        if isinstance(a[k], str) and HASH.fullmatch(a[k]):  # of a source file, which has other names in it
            continue
        count += isinstance(a[k], (int, float)) and not isinstance(a[k], bool)
        if a[k] != b[k] or type(a[k]) is not type(b[k]):
            wrong.append(f'{k}: {a[k]} in Mirum, {b[k]} in Uyan')
    return case, wrong, count


def main(argv: list) -> int:
    if argv[:1] == ['--child']:
        child(*argv[1:])
        return 0
    if not argv:
        print(__doc__)
        return 2
    sys.path[:0] = [str(HERE / 'tools')]
    from same_cases import CASES
    mirum, groups = str(Path(argv[0]).resolve()), argv[1:]
    cases = [c for c in CASES if not groups or c.split(':')[0] in groups]
    bad = total = 0
    print('| Case | Numbers compared | |\n|---|---|---|')
    with ThreadPoolExecutor(os.cpu_count() or 2) as pool:
        for case, wrong, count in pool.map(lambda c: compared(mirum, c), cases):
            print(f'| {case.replace(":", ": ")} | {count:,} | {"all the same" if not wrong else f"{len(wrong)} differ"} |', flush=True)
            for line in wrong[:10]:
                print(f'    {line}')
            bad, total = bad + bool(wrong), total + count
    print(f'\n{total:,} numbers in {len(cases)} cases. ' + ('Every one is the same in Mirum and in Uyan, to the last bit.' if not bad else f'{bad} cases differ.'))
    return 1 if bad or not total else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
