"""Copies Mirum's simulations into Uyan, and checks that the copies are still what Mirum has.

    python tools/from_mirum.py MIRUM            writes every copied file again from a checkout of Mirum
    python tools/from_mirum.py MIRUM --check    only compares; fails where a copy differs

``from_mirum.json`` names the commit of Mirum and every file. A copy is Mirum's file with three kinds of change, all made
here and none by hand: the names of packages (``engines`` is ``uyan.engines``) and of folders, parts that Uyan has no use
for (``drop``: functions and values; ``cut``: from one text up to another; ``until``: all from that text on), and pieces of
text: ``swap``, which has to be there exactly once, and ``all``, which is changed wherever it is."""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
LIST = Path(__file__).with_suffix('.json')


def renamed(text: str, packages: dict) -> str:
    """``from engines import x`` becomes ``from uyan.engines import x``, in imports only."""
    for old, new in sorted(packages.items(), key=lambda p: -len(p[0])):
        text = re.sub(rf'^(\s*(?:from|import) ){re.escape(old)}(?=[\s.])', rf'\g<1>{new}', text, flags=re.M)
    return text


def without(text: str, names: list, path: str) -> str:
    """The module without these functions, classes and values, and without the lines above them that belong to them."""
    lines, cut, left = text.splitlines(keepends=True), set(), set(names)
    for node in ast.parse(text).body:
        called = {node.name} if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else {t.id for t in getattr(node, 'targets', ()) if isinstance(t, ast.Name)}
        if not called & left:
            continue
        left -= called
        first = min([node.lineno, *(d.lineno for d in getattr(node, 'decorator_list', ()))]) - 1
        while first and lines[first - 1].startswith('#'):
            first -= 1
        last = node.end_lineno
        if last < len(lines) and not lines[last].strip():  # the empty lines after it go too, so that two stay between what is left
            while last < len(lines) and not lines[last].strip():
                last += 1
        cut |= set(range(first, last))
    if left:
        raise SystemExit(f'{path}: {", ".join(sorted(left))} to drop, but not there')
    return ''.join(line for n, line in enumerate(lines) if n not in cut).rstrip('\n') + '\n'


def made(data: bytes, path: str, change: dict, known: dict) -> bytes:
    if not path.endswith(('.py', '.md', '.json', '.html', '.csv', '.jsonl', '.cir', '.js', '.toml', '.mir')):
        return data
    text = data.decode('utf-8').replace('\r\n', '\n')
    if end := change.get('until'):
        if text.count(end) != 1:
            raise SystemExit(f'{path}: {end!r} is there {text.count(end)} times, not once')
        text = text[:text.index(end)].rstrip('\n') + '\n'
    for start, end in change.get('cut', ()):
        if text.count(start) != 1 or end not in text[text.index(start):]:
            raise SystemExit(f'{path}: {start!r} up to {end!r} is not there once')
        first = text.index(start)
        text = text[:first] + text[text.index(end, first):]
    if path.endswith('.py'):
        text = renamed(without(text, change.get('drop', []), path), known['packages'])
    if path.endswith(('.py', '.md')):
        for old, new in known['places']:
            text = text.replace(old, new)
    for old, new in change.get('all', ()):
        if old not in text:
            raise SystemExit(f'{path}: {old!r} is not there')
        text = text.replace(old, new)
    for old, new in change.get('swap', ()):
        if text.count(old) != 1:
            raise SystemExit(f'{path}: {old!r} is there {text.count(old)} times, not once')
        text = text.replace(old, new)
    return text.encode('utf-8')


def files(known: dict) -> dict:
    """Every copy: where it is here, and where it came from in Mirum."""
    out = {}
    for group in known['copies']:
        for name in group['files']:
            old, new = name if isinstance(name, list) else (name, name)
            out[f'{group["to"]}/{new}'] = f'{group["from"]}/{old}'
    return out


def main(argv: list) -> int:
    check = '--check' in argv
    where = [a for a in argv if not a.startswith('-')]
    if len(where) != 1:
        print(__doc__)
        return 2
    mirum, known = Path(where[0]).resolve(), json.loads(LIST.read_text(encoding='utf-8'))
    head = subprocess.run(['git', '-C', str(mirum), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
    if check and head != known['commit']:
        print(f'{mirum} is at {head}, the copies are of {known["commit"]}')
        return 2
    changes, wrong, every = known['changes'], [], files(known)
    if lost := set(changes) - set(every):
        raise SystemExit(f'Changes for files that are not copied: {", ".join(sorted(lost))}')
    for to, came in every.items():
        new, file = made((mirum / came).read_bytes(), to, changes.get(to, {}), known), HERE / to
        if check:
            there = file.read_bytes().replace(b'\r\n', b'\n') if file.is_file() else None
            if there != new.replace(b'\r\n', b'\n'):
                wrong.append(to)
        else:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(new)
    plain = sum(to not in changes for to in every)
    print(f'{len(every)} files from Mirum {head[:8]}: {plain} with new package names at the most, {len(every) - plain} with changes that {LIST.name} lists.')
    for to in wrong:
        print(f'  {to} is not what Mirum has')
    return 1 if wrong else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
