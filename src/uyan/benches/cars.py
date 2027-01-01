"""A whole car, from the ``car.json`` that Mirum saved."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path

from ..bench import Bench, DesignError, Report


def knows(design) -> bool:
    return isinstance(design, dict) and isinstance(design.get('plan'), dict) and {'engine', 'numbers'} <= set(design)


def other_engine(path: Path):
    """The engine in an ``engine.json``, or in the folder that has one, proved and ready for a car."""
    from ..cars.motor import known
    file = path / 'engine.json' if path.is_dir() else path
    try:
        return known(json.loads(file.read_text(encoding='utf-8')))
    except OSError as exc:
        raise DesignError(f'{file} cannot be read: {exc.strerror}') from None
    except (ValueError, TypeError, AttributeError) as exc:
        raise DesignError(f'{file}: {exc}' if not isinstance(exc, json.JSONDecodeError) else f'{file} is not an engine') from None


def solver(cores: int | None, say):
    """The 3D air of ``uyan.cars.flow``, or None on a computer without OpenFOAM."""
    if not shutil.which('simpleFoam'):
        return None
    from ..cars import flow

    def solve(car, fast):
        say(f'3D air, {"top speed" if fast else "track"}')
        with tempfile.TemporaryDirectory() as folder:
            return flow.solve(car, Path(folder) / 'air', fast=fast, cores=cores or os.cpu_count() or 2, **flow.SETTLED)
    return solve


def wiring(say):
    """(how to run a circuit, what is in the way). The circuit engine is fetched once."""
    from ..circuits.engine import CircuitError, Engine, find
    try:
        return Engine(find(say)).run, None
    except CircuitError as exc:
        return None, str(exc)


def car(design: dict, folder, say, *, engine: Path | None = None, air: bool = False, cores: int | None = None) -> Report:
    from ..cars import deliver, prove
    from ..cars.car import read
    flow = solver(cores, say) if air else None
    if air and flow is None:
        raise DesignError('--air needs OpenFOAM (the command simpleFoam), which is not on this computer')
    try:
        if engine:
            say('Working out the new engine')
            new = other_engine(engine)  # another engine can change the skin, and with it the air
            design = {k: x for k, x in design.items() if k != 'solved'} | {'plan': {**design['plan'], 'engine': new.key}, 'engine': new.card['engine']}
        if 'engine' not in design:
            raise DesignError('This car names its engine, but the numbers of that are not in it. Give the engine too: --engine engine.json')
        if not isinstance(design['plan'].get('engine'), str):
            raise DesignError('Not a car that Mirum saved: its plan does not name its engine')
        say('Working out its engine')
        read(design)
    except DesignError:
        raise
    except (ValueError, TypeError, AttributeError, KeyError) as exc:
        raise DesignError(str(exc) or 'Not a car that Mirum saved') from None
    circuit, trouble = wiring(say)
    proof = prove.prove(design, circuit=circuit, solver=flow, say=say)
    if circuit is None:
        proof['checks'].append({'name': 'The wiring can be simulated', 'passed': False, 'says': trouble})
    files = []
    if folder:
        files = deliver.write(proof, folder)
        (folder / 'scorecard.md').write_text(deliver.scorecard(proof), encoding='utf-8')
    return Report(deliver.words(proof['car']), deliver.facts(proof), proof['checks'], deliver.NOTE, files=files)


def against(say) -> list[str]:
    from ..cars import published
    lines = ['What the simulator gives for real cars, then what is published of them. What nobody publishes, such as the drag with the wing up, was guessed.', '', f'{"":36s}{"":28s}{"model":>8s}{"real":>8s}']
    for real in published.CARS:
        for what, (found, said) in published.compare(real).items():
            if said is not None:
                lines.append(f'{real.name:36s}{what:28s}{found:8.1f}{said:8.1f}  {found / said - 1:+.1%}')
    return lines


BENCHES = [Bench('car', 'Whole car', 'How fast a car is, round a track and in a straight line, what it weighs, and whether tub, crash tubes, wishbones, body panels, brakes, cooling and wiring stand that.', car, knows, files=('car.json',), against=against,
                 options=(('--engine', {'type': Path, 'metavar': 'FILE', 'help': 'another engine for the car: its engine.json, or the folder that has one'}), ('--air', {'action': 'store_true', 'help': 'solve its air in 3D with OpenFOAM, which takes up to hours'}), ('--cores', {'type': int, 'metavar': 'N', 'help': 'processors for --air'})))]
