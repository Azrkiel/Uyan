"""The ``uyan`` command: what there is to test, one design tested, and the simulators set beside measurements."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from . import __version__
from .bench import DesignError, Report, called, every, opened

PASSED, FAILED, REFUSED = 0, 1, 2


def _folder(root: Path, name: str) -> Path:
    stem = f'{name}-{datetime.now():%Y-%m-%d-%H%M%S}'
    for n in range(100):
        path = root / (stem if not n else f'{stem}-{n + 1}')
        try:
            path.mkdir(parents=True)
            return path
        except FileExistsError:
            continue
        except OSError as exc:
            raise DesignError(f'Cannot write to {root}: {exc.strerror}') from None
    raise DesignError(f'Could not find a free folder name in {root}')


def tell(report: Report, folder: Path | None) -> None:
    print(f'\n{report.title}')
    wide = min(max((len(a) for a, _ in report.facts), default=0), 62)
    for name, value in report.facts:
        print(f'  {name:{wide}}  {value}')
    for line in report.lines:
        print(line)
    bad = [c for c in report.checks if not c['passed']]
    print(f'\n  {len(report.checks) - len(bad)} of {len(report.checks)} checks passed')
    for c in bad:
        print(f'  no  {c["name"]}' + (f': {c["says"]}' if c.get('says') else ''))
    if report.note:
        print(f'\n  {report.note}')
    if folder:
        print(f'\nSaved in {folder}')
        for name, what in report.files:
            print(f'  {name}  {what}')


def _own(args, bench) -> dict:
    """The options that this bench takes. One that was given for another kind of design is refused, not left out."""
    own = {name for name, _ in bench.options}
    given = {name: value for b in every() for name, _ in b.options if (value := getattr(args, name.strip('-').replace('-', '_'))) not in (None, False, [])}
    if odd := sorted(set(given) - own):
        raise DesignError(f'{odd[0]} says nothing to the test "{bench.key}"')
    return {name.strip('-').replace('-', '_'): value for name, value in given.items()}


def test(args) -> int:
    worst = PASSED
    told = []
    say = (lambda text: None) if args.json else (lambda text: print(f'  {text}', file=sys.stderr, flush=True))
    for path in args.design:
        bench, design = opened(path.expanduser(), args.bench)
        own = _own(args, bench)
        folder = None if args.no_files else _folder(args.out.expanduser().resolve(), bench.key)
        try:
            report = bench.run(design, folder, say, **own)
        except DesignError:
            if folder:
                folder.rmdir() if not any(folder.iterdir()) else None
            raise
        if folder:
            mine = [('report.json', 'every number, fact and check')]
            (folder / 'report.json').write_text(json.dumps(report.plain(), indent=1, default=float) + '\n', encoding='utf-8')
            if not (folder / 'scorecard.md').exists():
                (folder / 'scorecard.md').write_text(report.scorecard(), encoding='utf-8')
                mine.insert(0, ('scorecard.md', 'the same to read'))
            report.files = mine + report.files
        if args.json:
            told.append({'design': str(path), 'test': bench.key, **report.plain()})
        else:
            tell(report, folder)
        worst = max(worst, PASSED if report.passed else FAILED)
    if args.json:
        print(json.dumps(told, indent=1, default=float))
    return worst


def against(args) -> int:
    """Sets the simulators beside what was measured or published."""
    chosen = [called(k) for k in args.bench] or [b for b in every() if b.against]
    for b in chosen:
        if b.against is None:
            raise DesignError(f'Nothing measured is kept for "{b.key}"')
        print(f'\n{b.title}')
        for line in b.against(lambda text: print(f'  {text}', file=sys.stderr, flush=True)):
            print(f'  {line}')
    return PASSED


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog='uyan', description='The test bench for what Mirum designs.')
    p.add_argument('--version', action='version', version=f'uyan {__version__}')
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('list', help='what there is to test')
    q = sub.add_parser('example', help='writes a design to start from')
    q.add_argument('bench', metavar='NAME')
    q.add_argument('file', nargs='?', type=Path)
    q = sub.add_parser('test', help='tests a design: a file, or the folder that Mirum saved it in')
    q.add_argument('design', nargs='+', type=Path)
    q.add_argument('--as', dest='bench', metavar='NAME', help='which test, where the file does not say it')
    q.add_argument('--out', type=Path, default=Path('uyan-results'), help='where the results go (uyan-results)')
    q.add_argument('--no-files', action='store_true', help='only print them')
    q.add_argument('--json', action='store_true', help='print them as JSON, for another program')
    for b in every():
        for name, how in b.options:
            q.add_argument(name, **{**how, 'help': f'{how["help"]} ({b.key})'})
    q = sub.add_parser('compare', help='sets the simulators beside what was measured or published')
    q.add_argument('bench', nargs='*', metavar='NAME')
    return p


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    args = parser().parse_args(argv)
    try:
        if args.command == 'list':
            for b in every():
                print(f'{b.key:16} {b.title}\n{"":16} {b.tests}')
            return PASSED
        if args.command == 'example':
            b = called(args.bench)
            if b.example is None:
                raise DesignError(f'There is no example for "{b.key}": it tests {", ".join(b.files)}')
            text = json.dumps(b.example, indent=1) + '\n'
            if args.file is None:
                print(text, end='')
            elif args.file.exists():
                raise DesignError(f'{args.file} is there already')
            else:
                args.file.write_text(text, encoding='utf-8')
            return PASSED
        return test(args) if args.command == 'test' else against(args)
    except DesignError as exc:
        print(f'uyan: {exc}', file=sys.stderr)
        return REFUSED
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    sys.exit(main())
