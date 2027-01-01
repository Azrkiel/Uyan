"""A car engine, from the ``engine.json`` that Mirum saved."""
from __future__ import annotations

import dataclasses
import json
import tempfile
from pathlib import Path

from ..bench import Bench, DesignError, Report


def knows(design) -> bool:
    return isinstance(design, dict) and {'layout', 'turbo', 'fuel', 'numbers'} <= set(design)


def asked(design: dict, duty: str | None = None):
    """What the engine is for, as its file says it. A file that asks for no power is held to none."""
    from ..engines import car, life
    from ..engines.engine import Brief
    duty = duty or design.get('duty', 'sports')
    if duty not in life.DUTIES:
        raise DesignError(f'duty: one of {", ".join(life.DUTIES)}')
    try:
        brief = Brief(power=float(design.get('power_w', 1.0)), most=float(design.get('most_w', 9e9)), fuel=design['fuel'], grade=design.get('grade', 'supercar'), engines=max(1, int(design.get('engines', 1))), goal=design.get('goal', 'all'), weights=tuple(dict(design.get('weights', {})).items()), duty=duty,
                      car=dataclasses.replace(car.Car(), **design.get('car', {})))
        brief.mix  # noqa: B018 - it looks at the names
    except (TypeError, ValueError) as exc:
        raise DesignError(str(exc)) from None
    return brief


def spark(proof: dict, two_stroke: bool, say) -> list[dict]:
    """The ignition in the circuit engine, which is fetched once. Without it that one check is missing, and told."""
    from ..circuits.engine import CircuitError, Engine, find
    from ..engines import control
    say('Running the ignition circuit')
    try:
        return control.check_coil(Engine(find(say)).run, rpm=float(proof['found']['rpm'][0]), two_stroke=two_stroke)
    except CircuitError as exc:
        return [{'name': 'The ignition circuit can be simulated', 'passed': False, 'says': str(exc)}]


def engine(design: dict, folder, say, *, tune: Path | None = None, duty: str | None = None) -> Report:
    from ..engines import control, deliver, prove
    from ..engines import engine as judging
    try:
        v, q, turbo, fuel = judging.read(design)
    except ValueError as exc:
        raise DesignError(str(exc)) from None
    brief, maps = asked(design, duty), None
    if tune:
        try:
            maps = control.Tune.read(tune.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise DesignError(f'{tune}: {exc}') from None
    proof = prove.prove(v, q, turbo, brief, fuel, tune=maps, say=say)
    proof['checks'] += spark(proof, q.two_stroke, say)
    with tempfile.TemporaryDirectory() as spare:
        say('Trying other maps')
        files = deliver.write(proof, v, q, turbo, brief, fuel, folder) if folder else deliver.write(proof, v, q, turbo, brief, fuel, Path(spare))
    return Report(deliver.words(q, turbo, brief.engines), deliver.facts(proof, v, q, brief), proof['checks'], deliver.NOTE, files=files)


def against(say) -> list[str]:
    """What was worked out for real engines and kept (``python -m uyan.engines.published`` does it again)."""
    from ..engines import published
    kept = [json.loads(Path(published.__file__).with_name(name).read_text(encoding='utf-8')) for name in ('checked.json', 'checked_life.json')]
    return ['The model first, then what is published. Engines with a * were not tuned for power.', '', *published.table(kept[0]).splitlines(), '', *published.life_table(kept[1]).splitlines()]


BENCHES = [Bench('engine', 'Car engine', 'What an engine gives, weighs and burns, how long it lasts, and whether it stands its own pressure, heat, oil film, twisting and ringing.', engine, knows, files=('engine.json',), against=against,
                 options=(('--tune', {'type': Path, 'metavar': 'FILE', 'help': 'maps for the control unit in place of those it finds, as tune.json has them'}), ('--duty', {'metavar': 'USE', 'help': 'what the engine does all day: sports, race, road or aircraft'})))]
