"""What a test is, what it reports, and the list of them all.

Each module in ``uyan.benches`` has a list ``BENCHES``. A bench takes one design, as Mirum saved it or as somebody wrote it
down, and gives back a ``Report``: facts, checks that passed or did not, and how far off the numbers can be."""
from __future__ import annotations

import importlib
import json
import pkgutil
from collections.abc import Callable
from dataclasses import KW_ONLY, dataclass, field
from pathlib import Path


class DesignError(ValueError):
    """A design that cannot be tested. The message is for the person who gave it."""


@dataclass
class Report:
    title: str
    facts: list = field(default_factory=list)  # (name, value in words)
    checks: list = field(default_factory=list)  # {'name', 'passed', 'says'}
    note: str = ''  # what was not simulated, and how far off the rest can be
    _: KW_ONLY
    lines: list = field(default_factory=list)  # more to read, as it is
    data: dict = field(default_factory=dict)  # the numbers behind it, for report.json
    files: list = field(default_factory=list)  # (name, what it is): what the bench saved itself

    @property
    def passed(self) -> bool:
        return all(c['passed'] for c in self.checks)

    def plain(self) -> dict:
        return {'title': self.title, 'passed': self.passed, 'facts': [list(f) for f in self.facts], 'checks': [{'name': c['name'], 'passed': bool(c['passed']), 'says': str(c.get('says') or '')} for c in self.checks], 'note': self.note, 'lines': self.lines, 'data': self.data}

    def scorecard(self) -> str:
        good = sum(bool(c['passed']) for c in self.checks)
        cell = lambda text: str(text).replace('|', '\\|').replace('\n', ' ')  # noqa: E731
        return '\n'.join([f'# {self.title}', '', self.note, '', '| | |', '|---|---|', *(f'| {cell(a)} | {cell(b)} |' for a, b in self.facts), '', *(['```text', *self.lines, '```', ''] if self.lines else []), f'## Checks: {good} of {len(self.checks)} passed', '', '| Check | | |', '|---|---|---|',
                          *(f'| {cell(c["name"])} | {"ok" if c["passed"] else "**no**"} | {cell(c.get("says") or "")} |' for c in self.checks), ''])


@dataclass(frozen=True)
class Bench:
    key: str  # what a person types
    title: str
    tests: str  # what it finds out, in a sentence
    run: Callable  # (the design, the folder for its files or None, say, **options) -> Report
    knows: Callable = lambda design: False  # noqa: E731 - whether a design, as read from its file, is one for this bench
    read: Callable | None = None  # (path) -> design, where that is more than reading JSON
    files: tuple = ()  # names and endings of its files, such as 'engine.json' or '.cir'
    options: tuple = ()  # what only this bench takes: (name, what argparse needs of it)
    example: dict | None = None  # a design to start from
    against: Callable | None = None  # (say) -> rows that set the simulator beside what was measured or published


def every() -> list[Bench]:
    from . import benches
    found = []
    for module in sorted(m.name for m in pkgutil.iter_modules(benches.__path__)):
        found += importlib.import_module(f'{benches.__name__}.{module}').BENCHES
    return found


def called(key: str) -> Bench:
    for b in every():
        if b.key == key:
            return b
    raise DesignError(f'There is no test called "{key}". There are: {", ".join(b.key for b in every())}')


def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except OSError as exc:
        raise DesignError(f'{path} cannot be read: {exc.strerror}') from None
    except ValueError:
        raise DesignError(f'{path} is not a design: it is not JSON') from None


def opened(path: Path, key: str | None = None) -> tuple[Bench, object]:
    """(the bench for the design in a file or folder, the design)."""
    benches = [called(key)] if key else every()
    if path.is_dir():
        names = {p.name: p for p in path.iterdir()}
        found = [(b, names[name]) for b in benches for name in b.files if name in names]
        found = found or [(b, p) for b in benches for p in sorted(names.values()) if p.suffix.lower() in b.files]
        if not found:
            raise DesignError(f'There is no design in {path}. Give the file itself')
        b, path = found[0]
        if b.read:
            return b, b.read(path)
        design = _json(path)  # another kind of design can have a file of that name
        return b if key else next((other for other in benches if other.knows(design)), b), design
    for b in benches:
        if b.read and (key or path.name in b.files or path.suffix.lower() in b.files):
            return b, b.read(path)
    design = _json(path)
    if key:
        return benches[0], design
    for b in benches:
        if b.knows(design):
            return b, design
    raise DesignError(f'{path.name} is no design that Uyan knows. "uyan list" says what it tests, and --as NAME says which test you mean')
